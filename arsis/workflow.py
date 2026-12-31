"""One-command rekordbox workflow (build list C10, made safe in Part 4):

    arsis [FOLDER ...] [--xml COLLECTION.xml] [--playlist NAME] [--all] [--dry-run]

1. Tracks must already be in rekordbox and analysed there (rekordbox makes the beatgrid).
2. COLLECTION.xml = rekordbox: File > Export Collection in xml format. The path is remembered.
3. Writes out/Arsis.xml with ONLY the tracks that are new or changed since the last run (audio
   file, rekordbox grid, your own cues, Arsis version or cue rules changed) or written last time
   but not imported yet. --all: every track. --playlist: only that rekordbox playlist's tracks.
4. You import that file in rekordbox (steps printed at the end). Nothing ever writes to master.db.

Safety (HANDOFF Part 4): only tracks inside your DJ folders (settings.toml [library] folders,
default ~/DJ Songs) are ever written; your cues and tags go back unchanged; the input XML and the
previous Arsis.xml are copied to backups/ first; unsure tracks get "Check cues" in Comments;
tracks Arsis can't handle get no cues at all. --dry-run shows what would change, writes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
import threading
import time

from . import gridfix, __version__, config, library, licence, presets, rbdb, rekordbox, serato
from . import genre as G
from .files import AUDIO, _collect
from .pipeline import Options, Skip, again, process
from .rekordbox import (CHECK, STRUCT, apply_ledger, marked, structure_string, norm_path, playlist_paths,
                        read_tracks, write_xml)

from .brand import DATA as HOME, LOGS as LOG_DIR  # noqa: E402
PREFS = os.path.join(HOME, "prefs.json")
LIVE = os.path.join(HOME, "rekordbox library.xml")     # what rbdb.py read from rekordbox itself; not an export of the user's
SLIVE = os.path.join(HOME, "serato library.xml")       # the same for Serato, made by serato.py
OUT = os.path.join(HOME, "out")
BACKUPS = os.path.join(HOME, "backups")
KEEP_BACKUPS = 20
PAD = "ABCDEFGH"
# Part of every track's fingerprint: raise it ONLY when finished tracks should be cued again because the
# default cues got better. 0.7 added choices, the default cues are those of 0.6 (user: "it did it").
RULES_VERSION = "1.4"           # 0.8: fixed pad slots (Feedback round 4): every track gets the new layout


def _load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


HIS = threading.RLock()                       # his own files (genres, playlists, sets, energy lines): one change at a time
DAMAGED: list[str] = []


def his(path, default):
    """One of his own files. A damaged one is put aside, never read as empty and written over."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, type(default)):
            return d
    except FileNotFoundError:
        return default
    except ValueError:
        pass
    with HIS:
        if os.path.exists(path):
            aside = f"{path}.damaged-{time.strftime('%Y%m%d-%H%M%S')}"
            os.replace(path, aside)
            DAMAGED.append(os.path.basename(aside))
    return default


def _dump(obj, path):
    tmp = f"{path}.{os.getpid()}-{threading.get_ident()}.tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def load_ledger(out_dir: str) -> dict:
    """{path: [[pad, start, name], ...]}: every cue Arsis ever wrote, the only record of which cues
    are ours. An unreadable file stops the run: carrying on would make Arsis's own cues look like
    the user's."""
    p = os.path.join(out_dir, "ledger.json")
    if not os.path.exists(p):
        return {}
    try:
        with open(p) as f:
            return json.load(f)
    except ValueError as e:
        raise RuntimeError(f"{p} is damaged: restore the newest copy from the backups folder") from e


def known_cues(ledger: dict) -> dict:
    """The ledger plus what TrackSense, the app this one grew out of, wrote on this Mac: those cues came from
    the same rules, so they are replaced like our own. A cue moved or renamed since then is the user's."""
    old = _load(os.path.expanduser("~/Music/TrackSense/out/ledger.json"), {})
    if not isinstance(old, dict) or not old:
        return ledger
    out = {norm_path(p): list(rows) for p, rows in old.items() if isinstance(rows, list)}
    for p, rows in ledger.items():
        out[p] = out.get(p, []) + list(rows)
    return out


def record(ledger: dict, results: list, rb_tracks: dict, offset_ms: float = 0.0) -> None:
    """Add the cues about to be written to the ledger (nothing is ever removed from it)."""
    for a in results:
        if a.refused:
            continue
        p = norm_path(a.path)
        rb = rb_tracks.get(p)
        seen = {tuple(x) for x in ledger.get(p, [])} | set(rb.ledger if rb else ())
        his = _rows(m for m in rb.marks if not rb.is_ours(m)) if rb else []
        for c in a.cues:
            if _has(his, [c.hot if c.hot is not None else -1, max(0.0, c.time + offset_ms / 1000), marked(c.name)]):
                continue                       # exactly a cue he made himself: it stays his
            seen.add((c.hot if c.hot is not None else -1, round(max(0.0, c.time + offset_ms / 1000), 3),
                      marked(c.name)))
        ledger[p] = sorted(seen)


def log() -> logging.Logger:
    lg = logging.getLogger("arsis")
    if not lg.handlers:
        os.makedirs(LOG_DIR, exist_ok=True)
        h = logging.FileHandler(os.path.join(LOG_DIR, "arsis.log"), encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        lg.addHandler(h)
        lg.setLevel(logging.INFO)
    return lg


def fingerprint(path: str, rb, rules: str, setting: dict | None = None) -> str:
    st = os.stat(path)
    g = rb.grid
    grid = [g.bpm, round(g.first_beat, 4), round(g.downbeat, 4)] if g else [rb.grid_problem]
    user = sorted(tuple(sorted(m.items())) for m in rb.user_marks)
    blob = [RULES_VERSION, rules, st.st_size, int(st.st_mtime), grid, user]
    if setting:                          # this track's own pad choice
        blob.append(setting)
    return hashlib.sha1(json.dumps(blob, sort_keys=bool(setting)).encode()).hexdigest()[:16]


def audio_print(path: str, rb) -> str:
    """Changes only when the track has to be listened to again: other audio, another grid, better analysis."""
    st, g = os.stat(path), rb.grid
    grid = [g.bpm, round(g.first_beat, 4), round(g.downbeat, 4)] if g else [rb.grid_problem]
    return hashlib.sha1(json.dumps([RULES_VERSION, gridfix.FIX, st.st_size, int(st.st_mtime), grid]).encode()).hexdigest()[:16]


# --- hand-finished tracks (Feedback round 2, item 11)
# state[path]["batches"]: every set of cues Arsis wrote for the track. After an import the track holds
# one of these sets completely. If it holds only part of one, the user moved, deleted or renamed something:
# the track is his now and is never cued again, unless he asks for that track.

def _rows(marks) -> list[list]:
    out = []
    for m in marks:
        try:
            out.append([int(m.get("Num", "-1")), round(float(m.get("Start", "nan")), 3), m.get("Name", "")])
        except ValueError:
            pass
    return out


def _has(rows, x, any_pad=False) -> bool:
    return any((any_pad or r[0] == x[0]) and r[2] == x[2] and abs(r[1] - x[1]) <= 0.003 for r in rows)


def _merged(rows, x, batch) -> bool:
    """rekordbox keeps one memory cue per position on import (seen 21 Dec: of two memory cues at the
    same time, one was gone on exactly the tracks that had such pairs). A memory cue missing that way is
    not the user's doing, as long as its twin is there."""
    return x[0] == -1 and any(y is not x and y[0] == -1 and abs(y[1] - x[1]) <= 0.003 and _has(rows, y)
                              for y in batch)


def _user_hash(rb) -> str:
    return hashlib.sha1(json.dumps(sorted(tuple(sorted(m.items())) for m in rb.user_marks)).encode()).hexdigest()[:16]


def _marks_hash(rb) -> str:
    return hashlib.sha1(json.dumps(sorted(tuple(sorted(m.items())) for m in rb.marks)).encode()).hexdigest()[:16]


def edited(rb, st: dict) -> bool:
    """He added or changed cues of his own after we wrote. Only certain when we know how the track looked then
    (since 1.2.2): before that, cues of TrackSense counted as his."""
    return bool(st.get("seen")) and st["seen"] != _marks_hash(rb) and st.get("user", _user_hash(rb)) != _user_hash(rb)


def settle_takes(hist, rb_tracks: dict, rules: str) -> bool:
    """Once an export shows that a track was imported, the cues he replaced are gone from rekordbox. Forget
    them: if he ever sets the same cue again, it is a new cue of his and must not disappear."""
    changed = False
    for p, s in hist.settings.items():
        mine, rb, st = s.get("cues") or {}, rb_tracks.get(p), hist.state.get(p)
        if not mine.get("take") or rb is None or not isinstance(st, dict) or not os.path.exists(p):
            continue
        if not st.get("seen") or st["seen"] == _marks_hash(rb) or cue_status(rb, st) != "imported":
            continue
        same = st.get("fp") == fingerprint(p, rb, rules, mine)
        s["cues"] = {k: v for k, v in mine.items() if k != "take"}
        rb.taken = []
        if same:
            st["fp"] = fingerprint(p, rb, rules, s["cues"])
        changed = True
    return changed


def cue_status(rb, st: dict | None) -> str:
    """"hand" (hand-finished), "redo" (redone, not imported yet), "imported" (holds the last set
    Arsis wrote), "old" (an earlier set) or "" (no Arsis cues in rekordbox)."""
    st = st if isinstance(st, dict) else {}
    if st.get("base") and st["base"] == _marks_hash(rb):
        return "redo"
    if st.get("hand"):
        return "hand"
    batches = st.get("batches") or []
    rows = _rows(rb.marks)
    whole = [all(_has(rows, x) or _merged(rows, x, b) for x in b) for b in batches]
    if whole and whole[-1]:
        return "imported"
    if st.get("seen") and st["seen"] == _marks_hash(rb):
        return ""                              # as it was when we wrote: nobody touched it, just not imported yet
    if any(whole):
        return "old"
    if not batches:
        return "imported" if rb.ours_marks else ""
    touched = any(_has(b, r, any_pad=True) for r in rows for b in batches) or \
        any(STRUCT.match(c) for c in (rb.comments or "").split(" | "))
    return "hand" if touched else ""


def seed_batches(state: dict, ledger: dict, out_dir: str) -> None:
    """Tracks processed before 0.7 have no batches: take them from the Arsis.xml files that were
    written (out/ and backups/) and the saved analyses. Only cues in the ledger count."""
    import glob
    need = {p for p, st in state.items() if os.path.isabs(p) and isinstance(st, dict)
            and "batches" not in st and st.get("wrote") != "refused"}
    if not need:
        return
    found: dict[str, list] = {p: [] for p in need}

    def add(p, rows):
        led = ledger.get(p, [])
        b = sorted(r for r in rows if _has(led, r))
        if b and b not in found[p]:
            found[p].append(b)
    for f in sorted(glob.glob(os.path.join(BACKUPS, "* Arsis.xml"))) + [os.path.join(out_dir, "Arsis.xml")]:
        try:
            for p, rb in read_tracks(f).items():
                if p in need:
                    add(p, _rows(rb.marks))
        except Exception:
            continue
    for p in need:
        js = _load(os.path.join(out_dir, os.path.splitext(os.path.basename(p))[0] + ".json"), None) or {}
        if norm_path(js.get("path") or "/") == p:
            add(p, [[c["hot"] if c["hot"] is not None else -1, round(max(0.0, c["time"]), 3), marked(c["name"])]
                    for c in js.get("cues", [])])
        if found[p]:
            state[p]["batches"] = found[p]


def open_history(out_dir: str) -> library.History:
    h = library.History(out_dir)
    seed_batches(h.state, h.ledger, out_dir)
    return h


def _from_json(js: dict):
    """The saved result of a track, enough to write its cues again without analysing it."""
    from .analysis import Analysis, Cue, Grid, Section
    a = Analysis(path=js["path"], duration=js["duration"], grid=Grid(**js["grid"]) if js.get("grid") else None,
                 n_bars=js["n_bars"], bar_times=[], sections=[Section(**x) for x in js["sections"]],
                 cues=[Cue(**x) for x in js["cues"]])
    a.candidates = [presets.Candidate(**x) for x in js.get("candidates", [])]
    for k in ("key", "camelot", "key_margin", "flags", "refused", "vocals", "confidence", "backend", "vocal_style",
              "beat_clarity", "phrase_phase", "memory_all"):
        setattr(a, k, js.get(k, getattr(a, k)))
    return a


def within(path: str, roots: list[str]) -> bool:
    p = norm_path(path)
    return any(p == r or p.startswith(r.rstrip("/") + "/") for r in roots)


def backup(paths: list[str], dest: str | None = None, keep: int = KEEP_BACKUPS) -> list[str]:
    """Timestamped copies; the newest `keep` per original file name are kept."""
    dest = dest or BACKUPS
    os.makedirs(dest, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = []
    for p in paths:
        if p and os.path.exists(p):
            base = os.path.basename(p)
            b = os.path.join(dest, f"{stamp} {base}")
            k = 1
            while os.path.exists(b):
                k += 1
                b = os.path.join(dest, f"{stamp}-{k} {base}")
            shutil.copy2(p, b)
            out.append(b)
            old = sorted(f for f in os.listdir(dest) if f.endswith(" " + base))
            for f in old[:-keep]:
                os.remove(os.path.join(dest, f))
    return out


def keep_copy(xml: str, folder: str, keep: int = 20) -> str | None:
    """rekordbox's library as it is right now (cues, grids, tags, playlists), as a file rekordbox can import. Made before
    anything of ours goes in, and only when something changed since the last copy."""
    if not is_live(xml) or not os.path.exists(xml):
        return None
    os.makedirs(folder, exist_ok=True)
    old = sorted(f for f in os.listdir(folder) if f.startswith(COPY) and f.endswith(".xml"))
    with open(xml, "rb") as f:
        now = f.read()
    if old:
        last = os.path.join(folder, old[-1])
        if os.path.getsize(last) == len(now) and open(last, "rb").read() == now:
            return last
    dst = os.path.join(folder, COPY + time.strftime("%Y-%m-%d %H.%M.%S") + ".xml")
    with open(dst + ".tmp", "wb") as f:
        f.write(now)
    os.replace(dst + ".tmp", dst)
    for f in old[1:max(1, len(old) + 2 - keep)]:                 # the very first one stays: before Arsis
        os.remove(os.path.join(folder, f))
    return dst


COPY = "rekordbox before "
RB_DB = os.path.expanduser("~/Library/Pioneer/rekordbox/master.db")     # only its date is looked at


def _rb_touched() -> float:
    """When rekordbox last wrote to its database (0: not known)."""
    return max((os.path.getmtime(p) for p in (RB_DB, RB_DB + "-wal") if os.path.exists(p)), default=0.0)


MORE = "it has hot cues on the second bank (I to P), and an import could remove those"


def is_live(xml) -> bool:
    return bool(xml) and norm_path(xml) == norm_path(LIVE)


def is_serato(xml) -> bool:
    return bool(xml) and norm_path(xml) == norm_path(SLIVE)


def xml_freshness(xml: str, tracks: list[str], last_run: float = 0.0) -> list[str]:
    """Warnings if the exported XML is probably stale. An import brings back the cues as they were in the
    export: anything set in rekordbox after it would be lost. last_run: when Arsis.xml was last written."""
    if is_serato(xml):
        return []
    if is_live(xml):
        why = rbdb.trouble()                     # read a moment ago; a run and an import look again themselves
        return [f"rekordbox could not be read just now ({why}): what you see is from before"] if why else []
    w = []
    t = os.path.getmtime(xml)
    rb = _rb_touched()
    if rb > t + 120:
        w.append("rekordbox has changed since this export: cues you set there since then would be lost on import. "
                 "Export again (File > Export Collection in xml format)")
    elif not rb and last_run > t:                # can't tell: an import may have happened in between
        w.append("you already used this export: if you imported or changed cues since then, export again")
    newest = max((os.path.getmtime(p) for p in tracks if os.path.exists(p)), default=0)
    if newest > t:
        w.append("the XML is older than your newest track: export it again from rekordbox")
    if time.time() - t > 86400:
        days = (time.time() - t) / 86400
        w.append(f"the XML was exported {days:.0f} day(s) ago: cues you set in rekordbox since then "
                 f"would be lost on import. Export a fresh one (File > Export Collection in xml format)")
    return w


def as_it_is(rb) -> str:
    """Everything of a song that an import would put back the way it was when the file was written."""
    skip = ("PlayCount", "TrackID")
    return hashlib.sha1(json.dumps([sorted((k, v) for k, v in rb.attrs.items() if k not in skip), sorted(sorted(m.items()) for m in rb.user_marks),
                                    [sorted(t.items()) for t in rb.tempos]]).encode()).hexdigest()[:16]


def late(out_dir: str = OUT) -> list[str]:
    """Songs in the written file that changed in rekordbox since: importing them would undo that."""
    was = _load(os.path.join(out_dir, "written.json"), {}).get("was") or {}
    if not was:
        return []
    rbdb.refresh(LIVE, force=True)
    now = read_tracks(LIVE)
    h = open_history(out_dir)
    apply_ledger(now, known_cues(h.ledger), _load(os.path.join(out_dir, "legacy.json"), []), h.settings)
    return [p for p, x in was.items() if p in now and as_it_is(now[p]) != x]


def read_sets(out_dir: str) -> list[dict]:
    """The sets he saved: [{"name", "paths", "text", "at"}], newest first."""
    return [x for x in his(os.path.join(out_dir, "sets.json"), []) if isinstance(x, dict) and x.get("name") and isinstance(x["name"], str)
            and isinstance(x.get("paths"), list) and all(isinstance(p, str) for p in x["paths"])]


def last_written(out_dir: str) -> float:
    try:
        return float(_load(os.path.join(out_dir, "written.json"), {}).get("at", 0))
    except (TypeError, ValueError, AttributeError):
        return 0.0


def describe(a, rb) -> str:
    """Dry-run / summary line: what importing this track would change."""
    if a.refused:
        return f"no cues (refused: {a.refused}); Check cues"
    hot = [c for c in a.cues if c.hot is not None]
    mem = [c for c in a.cues if c.hot is None]
    s = f"+{len(hot)} hot cue(s) ({', '.join(PAD[c.hot] + '=' + c.name for c in hot)}), {len(mem)} memory"
    if rb is not None:
        ours = rb.ours_marks
        if ours:
            s += f", replaces {len(ours)} Arsis cue(s) from before"
        user = [m.get("Name") or f"pad {PAD[int(m['Num'])]}" if int(m.get("Num", -1)) >= 0 else
                (m.get("Name") or "memory cue") for m in rb.user_marks]
        if user:
            s += f", keeps yours: {', '.join(user)}"
    if a.flags:
        s += "; Check cues: " + "; ".join(a.flags)
    return s


def tag_line(f: dict) -> str:
    return "fills " + ", ".join(f"{k} = {v}" for k, v in f.items()) if f else ""


def run(folders=None, xml=None, all_tracks=False, dry_run=False, playlist=None, config_path=None,
        opt: Options | None = None, progress=None, out_dir: str = OUT, preset: str | None = None,
        only: list[str] | None = None, stop=lambda: False, write_only: bool = False, among: list[str] | None = None) -> dict:
    """The whole workflow. progress(event: dict) is called per track (for the Studio app).
    preset: which points get pads on the tracks of this run (default: Same pads; a track's own setting wins).
    only: "Redo this track": just these files, hand-finished or not. among: of the songs that would be done, only
    these: what the list on the screen shows. write_only: listen to nothing, just write the file again (a new set). Returns a summary dict."""
    say = progress or (lambda e: None)
    cfg = config.load(config_path)
    rules = config.rules_hash(config_path)
    roots = [norm_path(r) for r in config.library_folders(cfg)]
    folders = folders or roots
    lg = log()
    summary = {"done": [], "flagged": [], "refused": [], "skipped": [], "unchanged": 0, "warnings": [],
               "hand": [], "moved": [], "tags": [], "playlists": [], "presets": {}, "drops3": [],
               "xml": None, "dry_run": dry_run, "locked": [], "out": os.path.join(out_dir, "Arsis.xml")}
    own = config.user_presets(cfg)
    if preset and preset not in presets.all_presets(own):
        raise KeyError(f'no preset "{preset}"')

    prefs = _load(PREFS, {})
    xml = norm_path(xml) if xml else prefs.get("xml")
    if is_serato(xml):
        serato.refresh(xml, roots)
    if is_live(xml):
        try:
            rbdb.refresh(xml)
        except (rbdb.Unreadable, OSError) as e:       # never write from an old picture of his library
            raise RuntimeError(f"rekordbox could not be read ({e}). Nothing was changed. Try again in a moment, or connect with an export file.") from e
    if not xml or not os.path.exists(xml):
        raise FileNotFoundError("Need your rekordbox collection XML: in rekordbox, File > Export Collection "
                                "in xml format, then pass it with --xml (remembered afterwards).")
    if not dry_run:
        prefs["xml"] = xml
        _dump(prefs, PREFS)
    summary["xml"] = xml

    only = [norm_path(p) for p in only] if only else None
    outside = [f for f in list(folders) + (only or []) if not within(f, roots)]
    if outside:
        raise PermissionError(f"{', '.join(outside)} is outside your DJ folders ({', '.join(roots)}). "
                              f"Add it under [library] folders in settings.toml to allow it.")
    rb_tracks = read_tracks(xml)
    os.makedirs(out_dir, exist_ok=True)
    opt = opt or Options()
    hist = open_history(out_dir)
    ledger_p, legacy_p = (os.path.join(out_dir, n) for n in ("ledger.json", "legacy.json"))
    state, ledger, settings = hist.state, hist.ledger, hist.settings
    if not os.path.exists(legacy_p):          # tracks processed by <= 0.4 (cues without the marker)
        legacy = sorted(norm_path(p) for p in state)
        if not dry_run:
            _dump(legacy, legacy_p)
    else:
        legacy = _load(legacy_p, [])

    lib = sorted({norm_path(p) for p in _collect(roots) if p.lower().endswith(AUDIO)})
    # files that were moved or renamed keep their history (a dry run only looks: nothing is saved)
    if dry_run:
        rename, hist.rename = hist.rename, None
        renamed = _peek_moves(hist, lib, rb_tracks, rename)
    else:
        renamed = hist.sync(lib, _sizes(rb_tracks))
        hist.save()
    for old, new in renamed:
        lg.info("moved: %s -> %s (history kept)", old, new)
    apply_ledger(rb_tracks, known_cues(ledger), legacy, settings)
    settle_takes(hist, rb_tracks, rules)

    files = sorted({norm_path(p) for f in folders for p in _collect([f]) if p.lower().endswith(AUDIO)})
    # rekordbox still points to the old place of a file that was moved
    moved_to = {}
    for p in sorted(rb_tracks):
        if within(p, roots) and not os.path.exists(p):
            new = hist.locate(p, [f for f in lib if f not in rb_tracks], _sizes(rb_tracks).get(p, 0))
            if new:
                moved_to[new] = p
    if only:
        files = only
    elif playlist:
        pl = playlist_paths(xml, playlist)
        if pl is None:
            raise KeyError(f'no playlist "{playlist}" in {os.path.basename(xml)}')
        back = {o: n for n, o in moved_to.items()}
        for p in pl:
            if not within(p, roots):
                summary["skipped"].append((p, "outside your DJ folders"))
        files = [back.get(p, p) for p in pl if within(p, roots)]
    else:   # tracks rekordbox has in your folders whose file is gone (deleted / renamed)
        for p in sorted(rb_tracks):
            if within(p, roots) and any(within(p, [norm_path(f)]) for f in folders) and not os.path.exists(p) \
                    and p not in moved_to.values():
                summary["skipped"].append((p, "file not found (moved, renamed or deleted?)"))
    if among is not None:
        those = {norm_path(p) for p in among}
        files = [f for f in files if f in those]
    summary["warnings"] += xml_freshness(xml, files, last_written(out_dir))

    more = rbdb.more_pads(xml) if is_live(xml) else {}
    todo, ready = [], []
    for p in files:
        rb = rb_tracks.get(p)
        if p in more:
            summary["skipped"].append((p, MORE))
            continue
        if rb is None:
            if p in moved_to:
                summary["moved"].append((moved_to[p], p))
                summary["skipped"].append((p, "moved: relocate it in rekordbox, then export again"))
            else:
                summary["skipped"].append((p, "not in the exported rekordbox collection (add it to rekordbox, "
                                              "let it analyse, export again)"))
            continue
        if not os.path.exists(p):
            summary["skipped"].append((p, "file not found"))
            continue
        st = state.get(p)
        st = st if isinstance(st, dict) else {"fp": st, "wrote": "cues"}
        cs = cue_status(rb, st)
        if cs == "redo" or only:
            rb.redo = True
        elif cs == "imported" and edited(rb, st):
            cs = "hand"                        # he added or changed cues of his own on a finished track
        if cs == "imported" and "user" not in st and isinstance(state.get(p), dict):
            state[p]["user"] = _user_hash(rb)  # tracks of <= 0.6: their cues as exported now
        if cs == "hand" and not rb.redo:
            summary["hand"].append(p)
            if not st.get("hand"):
                st["hand"] = time.strftime("%Y-%m-%d")
                state[p] = st
            continue
        if st.get("wrote") == "refused":
            imported = not rekordbox.WRITE_COMMENTS or CHECK in (rb.comments or "").split(" | ")
        else:
            imported = cs == "imported"
        mine = (settings.get(p) or {}).get("cues")
        spec = presets.resolve(preset, mine, own)
        same = st.get("fp") == fingerprint(p, rb, rules, mine)
        if all_tracks or only or not same:
            todo.append((p, spec))
        elif not imported:
            js = _load(os.path.join(out_dir, hist.page(p) + ".json"), None) or {}
            if js.get("fp") == st.get("fp") and js.get("spec") == json.loads(json.dumps(spec)):
                ready.append((p, js))              # written last time, not imported yet: same cues again
            else:
                todo.append((p, spec))
        else:
            summary["unchanged"] += 1
    if write_only:
        todo = []
    say({"type": "start", "todo": [os.path.basename(p) for p, _ in todo], "total": len(todo)})

    results, specs = [], {}
    for i, (p, spec) in enumerate(todo):
        if stop():                     # what is finished gets written; the rest stays "new"
            summary["stopped"] = len(todo) - i
            break
        name = os.path.basename(p)
        rb = rb_tracks[p]
        # a run that was cut off (power, crash) left finished results behind: take them, don't redo them
        js = {} if all_tracks or only else _load(os.path.join(out_dir, hist.page(p) + ".json"), None) or {}
        if js.get("fp") and norm_path(js.get("path") or "/") == p and js.get("spec") == json.loads(json.dumps(spec)) \
                and js["fp"] == fingerprint(p, rb, rules, (settings.get(p) or {}).get("cues")):
            ready.append((p, js))
            continue
        hist.identify([p])
        song = hist.ids.get(p, {}).get("id") or p
        if not dry_run and not licence.may(song):          # the free songs are used up
            summary["locked"].append(p)
            continue
        old = _load(os.path.join(out_dir, hist.page(p) + ".json"), None) or {}
        known = old.get("heard") == audio_print(p, rb) and old.get("memory_all") and not old.get("refused") \
            and norm_path(old.get("path") or "/") == p
        say({"type": "track", "i": i, "name": name, "path": p, "state": "analysing", "quick": bool(known)})
        try:
            a = again(_from_json(old), rb, spec) if known else process(p, rb, opt, spec)
        except Skip as e:
            summary["skipped"].append((p, str(e)))
            say({"type": "track", "i": i, "name": name, "path": p, "state": "skipped", "why": str(e)})
            continue
        except Exception as e:  # one bad file never stops the batch
            lg.exception("failed: %s", p)
            summary["skipped"].append((p, f"failed: {e}"))
            say({"type": "track", "i": i, "name": name, "path": p, "state": "failed", "why": str(e)})
            continue
        results.append(a)
        if not dry_run and not a.refused:
            licence.count(song)
        specs[p] = spec
        summary["presets"][p] = spec["name"]
        line = f"[{spec['name']}] " + describe(a, rb)
        if a.refused:
            summary["refused"].append((p, a.refused))
            st_ = "refused"
        elif a.flags:
            summary["flagged"].append((p, a.flags))
            st_ = "flagged"
        else:
            summary["done"].append(p)
            st_ = "done"
        say({"type": "track", "i": i, "name": name, "path": p, "state": st_, "why": line,
             "structure": structure_string(a)})
        if not dry_run:
            mine = (settings.get(p) or {}).get("cues")
            _write_track_pages(a, out_dir, rb, hist.page(p), fingerprint(p, rb, rules, mine), spec)
    # the file is written new every time: songs finished earlier that nobody imported yet stay in it, whatever
    # this run was about (one song, another playlist, or stopped half-way)
    have = {norm_path(a.path) for a in results} | {p for p, _ in ready} | set(only or [])
    for p, st in sorted(state.items()):
        rb = rb_tracks.get(p)
        if p in have or p in more or rb is None or not isinstance(st, dict) or st.get("wrote") != "cues" \
                or not os.path.exists(p) or not within(p, roots):
            continue
        cs = cue_status(rb, st)
        js = _load(os.path.join(out_dir, hist.page(p) + ".json"), None) or {}
        if cs in ("", "old", "redo") and js.get("fp") and js["fp"] == st.get("fp") == _fp_as(p, rb, rules, settings, cs):
            ready.append((p, js))
    for p, js in ready:
        a = _from_json(js)
        a.path = p
        results.append(a)
        specs[p] = js["spec"]
        summary["presets"][p] = js["spec"]["name"]
        summary["refused" if a.refused else "flagged" if a.flags else "done"].append(
            (p, a.refused) if a.refused else (p, a.flags) if a.flags else p)
        say({"type": "track", "i": -1, "name": os.path.basename(p), "path": p, "state": "flagged" if a.flags else "done",
             "why": "not imported yet: the same cues again"})

    if is_serato(xml):                            # it has no memory cues
        for a in results:
            a.cues = [c for c in a.cues if c.hot is not None]

    # Feedback round 4 rule 4: 3+ drops, only the first two have pads: the user checks those by ear
    for a in results:
        n = sum(s_.label == "Drop" for s_ in a.sections)
        if n >= 3 and not a.refused:
            summary["drops3"].append((a.path, n))

    # tags: only empty fields, never on hand-finished tracks (they go back exactly as they are)
    mine_ = {p for p, st in state.items() if isinstance(st, dict) and st.get("hand")} - set(only or [])
    fills = {}
    if cfg.get("library", {}).get("fill_tags", False):
        # the file is written new every run: a Redo of one track keeps the other tracks' fills too
        cand = [p for p in (files if not only else sorted(set(lib) | set(only)))
                if p in rb_tracks and os.path.exists(p) and p not in mine_]
        blank = [p for p in cand if not (rb_tracks[p].attrs.get("Genre") or "").strip()
                 and not (settings.get(p) or {}).get("genre")]
        listen = [p for p in blank if not only or p in only]
        guess = library.guesses(out_dir, hist, listen) if not dry_run else {}
        guess.update(_known_guesses(out_dir, hist, [p for p in blank if p not in guess]))
        for p in cand:
            f = G.fills(rb_tracks[p].attrs, p, guess.get(p), (settings.get(p) or {}).get("genre", ""))
            if f:
                fills[p] = f
                summary["tags"].append((p, tag_line(f)))

    summary["changes"] = [(a.path, f"[{summary['presets'][norm_path(a.path)]}] " + describe(a, rb_tracks.get(norm_path(a.path))) +
                           ("; " + tag_line(fills[a.path]) if a.path in fills else "")) for a in results]
    summary["changes"] += [(p, tag_line(f) + "; cues stay as they are") for p, f in fills.items()
                           if p not in {a.path for a in results}]
    trees = []
    if cfg.get("library", {}).get("genre_playlists", False):
        skipped = {p for p, _ in summary["skipped"]}
        ok = lambda p: p in rb_tracks and rb_tracks[p].grid is not None and p not in skipped and os.path.exists(p)
        trees = [t for r in roots if (t := library.folder_tree(r, lib, ok))]

    fine = lambda p: p in rb_tracks and rb_tracks[p].grid is not None and os.path.exists(p) and within(p, roots)
    from . import lists
    here = {p: rb for p, rb in rb_tracks.items() if fine(p)}
    # from the first time he sends them, or saves a set, they are in every file: a run for new pads must not drop them
    ours = None
    if write_only is True or _load(os.path.join(out_dir, "written.json"), {}).get("lists") or read_sets(out_dir):
        ours = lists.tree(lists.every(lists.filed({p: (rb.attrs.get("Genre") or "").strip() for p, rb in here.items()}, settings, out_dir),
                                      {p: rb.grid.bpm for p, rb in here.items()}, out_dir), fine)
    if ours:
        trees.append(ours)

    def flat(t, prefix=""):
        if t["tracks"]:
            yield (prefix + t["name"], len(t["tracks"]))
        for x in t["folders"].values():
            yield from flat(x, prefix + t["name"] + " / ")
    summary["playlists"] = [x for t in trees for x in flat(t)]
    if dry_run:
        say({"type": "end", "summary": summary})
        return summary

    summary["late"] = []
    if is_live(xml):                              # a run can take an hour: what did he do in rekordbox meanwhile?
        try:
            changed = rbdb.refresh(xml)
        except (rbdb.Unreadable, OSError) as e:
            raise RuntimeError(f"rekordbox could not be read ({e}), so nothing was written. The pads that were found are kept: start again in a moment.") from e
        if changed:
            now = read_tracks(xml)
            apply_ledger(now, known_cues(ledger), legacy, settings)
            mine_now = {norm_path(a.path) for a in results}
            gone = {p for p in rb_tracks if p not in now}
            moved_on = {p for p in now if p in rb_tracks and as_it_is(now[p]) != as_it_is(rb_tracks[p])}
            summary["late"] = sorted(mine_now & (gone | moved_on | set(rbdb.more_pads(xml))))
            results = [a for a in results if norm_path(a.path) not in summary["late"]]
            for k in ("done", "flagged", "refused", "changes"):
                summary[k] = [x for x in summary[k] if (x if isinstance(x, str) else x[0]) not in summary["late"]]
            fills = {p: f for p, f in fills.items() if p not in gone | moved_on}
            for p in now:
                if p not in mine_now or p in summary["late"]:
                    rb_tracks[p] = now[p]
            for p in gone:
                rb_tracks.pop(p, None)
    out = os.path.join(out_dir, "Arsis.xml")
    summary["backups"] = backup([xml, out, ledger_p, os.path.join(out_dir, "state.json"),
                                 os.path.join(out_dir, "track_settings.json"),
                                 *(os.path.join(out_dir, n) for n in ("my_genres.json", "playlists.json", "sets.json", "shapes.json"))])
    # the ledger is the only record of which cues are ours: saved BEFORE the cues can reach rekordbox
    record(ledger, results, rb_tracks)
    hist.save()
    done = {norm_path(a.path) for a in results}
    in_tree = [p for t in trees for p in _tree_paths(t)]
    as_is = sorted({p for p in list(fills) + in_tree if p not in done and p in rb_tracks})
    was = {p: as_it_is(rb_tracks[p]) for p in [*done, *as_is] if p in rb_tracks}
    # always rewritten, even with no tracks: an old Arsis.xml left in rekordbox's xml view could
    # otherwise be imported again and undo cues set since
    # a refused song only goes in for its "Check cues" note
    write_xml([a for a in results if rekordbox.WRITE_COMMENTS or not a.refused], out, existing=rb_tracks, fills=fills, as_is=as_is, trees=trees)
    _dump({"at": time.time(), "lists": lists.sign(ours), "was": was}, os.path.join(out_dir, "written.json"))
    for a in results:
        p = norm_path(a.path)
        rb = rb_tracks[p]
        old = state.get(p) if isinstance(state.get(p), dict) else {}
        mine = (settings.get(p) or {}).get("cues")
        st = {"fp": fingerprint(p, rb, rules, mine), "wrote": "refused" if a.refused else "cues",
              "preset": summary["presets"][p], "batches": old.get("batches", [])}
        st["user"], st["seen"] = _user_hash(rb), _marks_hash(rb)
        if rb.redo:                                # until the next import rekordbox still shows the old cues
            st["base"] = _marks_hash(rb)
        if not a.refused:
            b = sorted([c.hot if c.hot is not None else -1, round(max(0.0, c.time), 3), marked(c.name)] for c in a.cues)
            st["batches"] = [x for x in st["batches"] if x != b] + [b]
        state[p] = st
    hist.save()
    lg.info("run: %d done, %d flagged, %d refused, %d skipped, %d unchanged, %d hand-finished, %d tags -> %s",
            len(summary["done"]), len(summary["flagged"]), len(summary["refused"]),
            len(summary["skipped"]), summary["unchanged"], len(summary["hand"]), len(summary["tags"]), out)
    for p, why in summary["skipped"]:
        lg.info("skipped %s: %s", p, why)
    say({"type": "end", "summary": summary})
    return summary


def _sizes(rb_tracks) -> dict:
    out = {}
    for p, rb in rb_tracks.items():
        try:
            out[p] = int(rb.attrs.get("Size") or 0)
        except ValueError:
            pass
    return out


def _fp_as(p, rb, rules, settings, cs) -> str:
    """The track's fingerprint, seen the way the last run saw it."""
    rb.redo = cs == "redo"
    return fingerprint(p, rb, rules, (settings.get(p) or {}).get("cues"))


def _tree_paths(t):
    yield from t["tracks"]
    for x in t["folders"].values():
        yield from _tree_paths(x)


def _known_guesses(out_dir, hist, files) -> dict:
    known = library.load(os.path.join(out_dir, "genres.json"), {})
    return {p: G.judge(known[i]) for p in files if (i := hist.ids.get(p, {}).get("id")) in known}


def _peek_moves(hist, lib, rb_tracks, _rename) -> list:
    """hist.sync for a dry run: the same result in memory, no file is touched."""
    def rename(old, new):
        for d in (hist.state, hist.ledger, hist.settings):
            if old in d:
                d[new] = d.pop(old)
    hist.rename = rename
    return hist.sync(lib, _sizes(rb_tracks))


def _write_track_pages(a, out_dir, rb=None, page=None, fp=None, spec=None):
    from .viewer import write_viewer
    stem = page or os.path.splitext(os.path.basename(a.path))[0]
    with open(os.path.join(out_dir, stem + ".json"), "w") as f:
        json.dump({**a.to_dict(), "fp": fp, "spec": spec, "heard": audio_print(a.path, rb) if rb else None}, f, indent=2, ensure_ascii=False)
    if a.refused:
        return
    try:
        write_viewer(a, os.path.join(out_dir, stem + ".wave"))
    except Exception:
        log().exception("pages failed: %s", a.path)


def _heard_as_before(hist, out_dir, rb_tracks, rules, paths) -> list:
    """Songs whose results still count: writing tags must not make Arsis listen to them again."""
    return [p for p in paths if p in rb_tracks and isinstance(hist.state.get(p), dict) and os.path.exists(p)
            and hist.state[p].get("fp") == fingerprint(p, rb_tracks[p], rules, (hist.settings.get(p) or {}).get("cues"))]


def _known(out_dir, hist, xml):
    t = read_tracks(xml)
    apply_ledger(t, known_cues(hist.ledger), _load(os.path.join(out_dir, "legacy.json"), []), hist.settings)
    return t


def into_serato(out_dir: str = OUT, config_path=None, undo=False, progress=lambda i, n: None) -> dict:
    """The last step for Serato: the cues of Arsis.xml go into the songs themselves. undo: the way they were before the last time."""
    if serato.running():
        raise RuntimeError("Close Serato first. It writes to the same songs.")
    roots = config.library_folders(config.load(config_path))
    rules, keep = config.rules_hash(config_path), os.path.join(BACKUPS, "serato")
    serato.refresh(SLIVE, roots)
    hist = open_history(out_dir)
    rb = _known(out_dir, hist, SLIVE)
    was = _load(os.path.join(out_dir, "written.json"), {}).get("was") or {}
    todo = [p for p, st in hist.state.items() if p in rb and p in was and isinstance(st, dict) and st.get("wrote") == "cues" and cue_status(rb[p], st) in ("", "old", "redo")]
    changed = [p for p in todo if as_it_is(rb[p]) != was[p]]
    good = _heard_as_before(hist, out_dir, rb, rules, list(hist.state))
    if undo:
        said = serato.put_back(keep)
    else:
        said = serato.send(os.path.join(out_dir, "Arsis.xml"), set(todo) - set(changed), keep, progress)
        said["left"] += [[os.path.basename(p), "you changed it in Serato since. Press Set my pads again"] for p in changed]
        said["crates"] = serato.send_crates(os.path.join(out_dir, "Arsis.xml"))
    serato.refresh(SLIVE, roots)
    now = _known(out_dir, hist, SLIVE)
    for p in good:
        if p not in now:
            continue
        st, page = hist.state[p], os.path.join(out_dir, hist.page(p) + ".json")
        fp = fingerprint(p, now[p], rules, (hist.settings.get(p) or {}).get("cues"))
        if fp != st["fp"]:
            js = _load(page, None)
            if js and js.get("fp") == st["fp"]:
                js.update(fp=fp, heard=audio_print(p, now[p]))
                _dump(js, page)
            st["fp"] = fp
    hist.save()
    return said


IMPORT_STEPS = """In rekordbox:
  0. Back up first: File > Library > Backup Library.
  1. Once: Preferences > Advanced > Database > rekordbox xml > Imported Library: {out}
  2. In the browser tree: "rekordbox xml" > Playlists > Arsis (refresh the tree if it was open).
  3. Select all tracks > right-click > Import To Collection > Yes.
     Your own cues, tags and grid are inside the file too, so they stay; Arsis's earlier cues are replaced."""
PLAYLIST_STEPS = """  4. Genre playlists: same place, right-click the folder "{name}" > Import Playlist. If rekordbox asks to
     replace a playlist of the same name: Yes (they follow your folders, so the new one is complete)."""
MOVED_STEPS = """These files were moved; rekordbox still looks in the old place. In rekordbox: File > Display All Missing
Files > select them > Auto Relocate (once: Preferences > Advanced > Database > Auto Relocate Search Folders: add
~/DJ Songs), then export the collection again."""


def main(argv=None):
    ap = argparse.ArgumentParser(prog="arsis", description=__doc__.split("\n\n")[0])
    ap.add_argument("folders", nargs="*", help="default: your DJ folders (settings.toml, ~/DJ Songs)")
    ap.add_argument("--xml", help="rekordbox collection XML (remembered after the first run)")
    ap.add_argument("--playlist", help="only the tracks of this rekordbox playlist")
    ap.add_argument("--all", action="store_true", help="redo every track")
    ap.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    ap.add_argument("--config", help="cue rules TOML")
    ap.add_argument("--preset", help="Same pads (default), Minimal, Standard, Full, Build-ups first, or your own")
    ap.add_argument("--redo", metavar="FILE", action="append", help="redo just this track, also if hand-finished")
    args = ap.parse_args(argv)

    def show(e):
        if e["type"] == "track" and e["state"] != "analysing":
            print(f"  [{e['state']}] {e['name']}: {e.get('why', '')}")
        elif e["type"] == "start":
            print(f"{e['total']} track(s) to do")
    try:
        s = run([os.path.expanduser(f) for f in args.folders] or None, args.xml, args.all, args.dry_run,
                args.playlist, args.config, Options(), show, preset=args.preset, only=args.redo)
    except (FileNotFoundError, PermissionError, KeyError) as e:
        sys.exit(str(e).strip("'\""))
    for w in s["warnings"]:
        print("WARNING:", w)
    for p, why in s["skipped"]:
        print(f"  skipped {os.path.basename(p)}: {why}")
    n = len(s["done"]) + len(s["flagged"]) + len(s["refused"])
    print(f"\n{len(s['done'])} done, {len(s['flagged'])} flagged (Check cues), {len(s['refused'])} refused "
          f"(no cues, Check cues), {len(s['skipped'])} skipped, {s['unchanged']} unchanged, "
          f"{len(s['hand'])} hand-finished (never touched), {len(s['tags'])} with empty tags filled.")
    for p, n in s.get("drops3", []):
        print(f"  {n} drops (pads 4 and 8 hold the first two, check by ear): {os.path.basename(p)}")
    if s["moved"]:
        print(MOVED_STEPS)
    if args.dry_run:
        print("Dry run: nothing written.")
        return s
    print(f"Wrote {s['out']} ({n} track(s)); backups in {BACKUPS}.")
    if n or s["tags"]:
        print(IMPORT_STEPS.format(out=s["out"]))
    if s["playlists"]:
        print(PLAYLIST_STEPS.format(name=s["playlists"][0][0].split(" / ")[0]))
    return s


if __name__ == "__main__":
    main()
