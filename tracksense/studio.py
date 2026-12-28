"""TrackSense Studio: the local back end of "TrackSense Studio.app" (HANDOFF Part 5).

A small HTTP server on 127.0.0.1 only. It serves one self-contained page (all CSS/JS inline, system
fonts, no network) and a JSON API; the native app shows it in its own window and stops this process
when the window is closed. Never imports into rekordbox, never touches master.db: it runs the same
workflow as ./tracksense-rb and shows the import steps.

    .venv/bin/python -m tracksense.studio [--port N]
"""
from __future__ import annotations

import argparse
import base64
import json
import logging
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import tomllib
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, analysis, config, library, presets, rekordbox, viewer, workflow
from . import genre as G
from .cli import AUDIO, _collect
from .pipeline import Options
from .rekordbox import norm_path, playlist_names, read_tracks

HOME = workflow.HOME
LAST = lambda: os.path.join(workflow.OUT, "last_run.json")   # noqa: E731
LABELS = ["Intro", "Build", "Drop", "Break", "Outro", "Verse", "Groove"]
BUSY = threading.Lock()          # one job at a time touches the library: a run, a sort or an undo


def log():
    return workflow.log()


# --------------------------------------------------------------------------- run state

class Runner:
    """One background job at a time (a run, or a sort preview), with progress events for the page."""

    def __init__(self):
        self.lock = threading.Lock()
        self.events, self.running, self.summary, self.error, self.kind = [], False, None, None, None

    def start(self, dry_run, playlist, all_tracks, preset=None, only=None):
        return self.job("run", self._run, dry_run, playlist, all_tracks, preset, only)

    def job(self, kind, fn, *args):
        with self.lock:
            if self.running or not BUSY.acquire(blocking=False):
                return False
            self.events, self.running, self.summary, self.error, self.kind = [], True, None, None, kind
        def go():
            try:
                fn(*args)
            except Exception as e:
                log().exception("studio %s failed", kind)
                self.error = str(e).strip("'\"")
            finally:
                BUSY.release()
                self.running = False
        threading.Thread(target=go, daemon=True).start()
        return True

    def _run(self, dry_run, playlist, all_tracks, preset, only):
        if preset and not dry_run:
            prefs = workflow._load(workflow.PREFS, {})
            prefs["run_preset"] = preset
            workflow._dump(prefs, workflow.PREFS)
        s = workflow.run(xml=None, all_tracks=all_tracks, dry_run=dry_run, playlist=playlist or None,
                         opt=Options(), progress=self._event, preset=preset or None, only=only)
        s["finished"] = time.strftime("%Y-%m-%d %H:%M")
        s["playlist"] = playlist or ""
        s["preset"] = preset or presets.DEFAULT
        self.summary = s
        if not dry_run:
            workflow._dump(s, LAST())

    def _event(self, e):
        e = dict(e)
        e.pop("summary", None)
        e["t"] = time.time()
        self.events.append(e)


RUN = Runner()


# --------------------------------------------------------------------------- state for the page

def _xml():
    p = workflow._load(workflow.PREFS, {}).get("xml")
    return p if p and os.path.exists(p) else None


def _history(files, rb_tracks):
    """Per-track history, following files that were moved (not while a job runs: it owns the files)."""
    h = workflow.open_history(workflow.OUT, Options().cache)
    if BUSY.acquire(blocking=False):
        try:
            if h.sync(files, workflow._sizes(rb_tracks)) or h.dirty:
                h.save()
        finally:
            BUSY.release()
    return h


def candidates_of(js: dict) -> list[dict]:
    """Every point of a track that can get a pad (saved since 0.7; rebuilt from older results)."""
    if js.get("candidates"):
        return js["candidates"]
    from dataclasses import asdict
    secs = [analysis.Section(**x) for x in js.get("sections", [])]
    if not secs:
        return []
    bar = js["grid"]["bpm"] and 240.0 / js["grid"]["bpm"]
    c = analysis.section_candidates(secs, bar)
    c += [presets.Candidate("Mix out#1", "Mix out", m["time"], "Mix out", "Outro")
          for m in js.get("cues", []) if m["name"] == "Mix out"]
    runs = [tuple(v[:2]) for v in js.get("vocals", [])]
    t = lambda b: next((s_.start for s_ in secs if s_.start_bar == b), None) or (secs[0].start + b * bar)
    c += presets.vocal_candidates(secs, runs, None, t, secs[-1].end_bar,
                                  secs[0].end_bar if secs[0].label == "Intro" else 0,
                                  secs[-1].start_bar if secs[-1].label == "Outro" else secs[-1].end_bar)
    return [asdict(x) for x in c]


def track_rows(cfg, xml, rb_tracks):
    roots = [norm_path(r) for r in config.library_folders(cfg)]
    files = sorted({norm_path(p) for p in _collect(roots) if p.lower().endswith(AUDIO)})
    hist = _history(files, rb_tracks)
    state, settings = hist.state, hist.settings
    last = workflow._load(LAST(), {})
    failed = {p: w for p, w in last.get("skipped", []) if str(w).startswith("failed")}
    rules = config.rules_hash(None)
    known = library.load(os.path.join(workflow.OUT, "genres.json"), {})
    gone = [p for p in rb_tracks if workflow.within(p, roots) and not os.path.exists(p)]
    moved = {}
    for o in gone:
        n = hist.locate(o, [f for f in files if f not in rb_tracks], workflow._sizes(rb_tracks).get(o, 0))
        if n:
            moved[n] = o
    own = config.user_presets(cfg)
    rows = []
    for p in files:
        rb = rb_tracks.get(p)
        page = hist.page(p)
        js = workflow._load(os.path.join(workflow.OUT, page + ".json"), None)
        if js and norm_path(js.get("path", "")) != p:
            js = None
        st = state.get(p)
        st = st if isinstance(st, dict) else ({"fp": st, "wrote": "cues"} if st else None)
        mine = settings.get(p) or {}
        inbox = os.path.dirname(p).endswith("/" + G.INBOX) or ("/" + G.INBOX + "/") in p
        cs = workflow.cue_status(rb, st) if rb is not None else ""
        if rb is not None and cs == "imported" and st and st.get("user") and st["user"] != workflow._user_hash(rb):
            cs = "hand"
        if rb is None and p in moved:
            status, why = "moved", f"moved from {os.path.relpath(moved[p], roots[0])}: relocate it in rekordbox " \
                                   "(File > Display All Missing Files > Relocate), then export again"
        elif rb is None:
            status, why = ("inbox", "in the inbox: press Sort, then add it to rekordbox") if inbox else \
                ("absent", "not in rekordbox yet (add it, let rekordbox analyse, export again)")
        elif p in failed:
            status, why = "failed", failed[p]
        elif cs == "hand":
            status, why = "hand", "Hand-finished (skipped): you changed TrackSense's cues. Redo to cue it again."
        elif st is None:
            status, why = "new", "not processed yet"
        elif js and js.get("refused"):
            status, why = "refused", js["refused"]
        elif st.get("fp") != workflow.fingerprint(p, rb, rules, mine.get("cues")):
            status, why = "changed", "changed since the last run (audio, grid, your cues or the rules)"
        elif js and js.get("flags"):
            status, why = "flagged", "; ".join(js["flags"])
        else:
            status, why = "done", "" if cs in ("imported", "redo") else "written, not imported yet"
        secs = [{"l": s["label"], "b": s["end_bar"] - s["start_bar"]} for s in (js or {}).get("sections", [])]
        pads = [{"p": "ABCDEFGH"[c["hot"]], "n": c["name"], "l": c["label"]}
                for c in (js or {}).get("cues", []) if c.get("hot") is not None]
        tag = (rb.attrs.get("Genre", "") if rb else "").strip()
        k = hist.ids.get(p, {}).get("id")
        g = G.judge(known[k]) if k in known else None
        spec = presets.resolve(None, mine.get("cues"), own)
        sections = [analysis.Section(**x) for x in (js or {}).get("sections", [])]
        rows.append(dict(path=p, file=os.path.basename(p), title=(rb.name if rb else "") or os.path.splitext(os.path.basename(p))[0],
                         artist=(rb.attrs.get("Artist", "") if rb else ""),
                         folder=os.path.relpath(os.path.dirname(p), roots[0]) if p.startswith(roots[0] + "/") else "",
                         genre=tag, genre_guess=(None if tag else
                                                 {"genre": mine.get("genre") or (g or {}).get("genre", ""),
                                                  "sure": bool(mine.get("genre") or (g or {}).get("confident")),
                                                  "mine": bool(mine.get("genre")), "why": (g or {}).get("why", "")}),
                         style=presets.vocal_style(sections, (js or {}).get("vocals", [])) if js else "",
                         preset=spec["name"] if mine.get("cues") else (st or {}).get("preset", ""),
                         own=bool(mine.get("cues")),
                         bpm=(rb.grid.bpm if rb and rb.grid else None), key=(rb.tonality if rb else ""),
                         status=status, why=why, sections=secs, pads=pads,
                         user_pads=[{"p": "ABCDEFGH"[int(m["Num"])], "n": m.get("Name", ""),
                                     "c": "rgb(%s,%s,%s)" % (m.get("Red", "120"), m.get("Green", "120"), m.get("Blue", "120"))}
                                    for m in (rb.user_marks if rb else []) if 0 <= int(m.get("Num", "-1")) < 8],
                         page=("/view/" + _token(p)) if js and not js.get("refused") and
                         os.path.exists(os.path.join(workflow.OUT, page + ".html")) else None))
    return rows


def track_detail(path: str) -> dict:
    """For the track panel: what can get a pad, what this track is set to."""
    p = norm_path(path)
    cfg = config.load(None)
    if not workflow.within(p, [norm_path(r) for r in config.library_folders(cfg)]):
        raise PermissionError("not a track in your DJ folders")
    h = workflow.open_history(workflow.OUT)
    js = workflow._load(os.path.join(workflow.OUT, h.page(p) + ".json"), None) or {}
    if norm_path(js.get("path") or "/") != p:
        js = {}
    rb = _rb_track(p)
    st = h.state.get(p) if isinstance(h.state.get(p), dict) else {}
    used = {int(m["Num"]) for m in (rb.user_marks if rb else []) if 0 <= int(m.get("Num", "-1")) < 8}
    hand = bool(rb is not None and workflow.cue_status(rb, st) == "hand")
    return {"path": p, "candidates": candidates_of(js), "setting": (h.settings.get(p) or {}).get("cues"),
            "user_pads": sorted(used), "hand": hand, "analysed": bool(js), "vocal_style":
            presets.vocal_style([analysis.Section(**x) for x in js.get("sections", [])], js.get("vocals", [])) if js else "",
            "keep_free": analysis.PADS_FREE, "hot_max": analysis.HOT_MAX}


def save_track(path: str, setting, genre=None) -> dict:
    p = norm_path(path)
    cfg = config.load(None)
    if not workflow.within(p, [norm_path(r) for r in config.library_folders(cfg)]):
        raise PermissionError("not a track in your DJ folders")
    with BUSY:
        h = workflow.open_history(workflow.OUT)
        cur = dict(h.settings.get(p) or {})
        if setting is not None:
            if setting == {} or setting.get("preset") == "":
                cur.pop("cues", None)
            elif setting.get("preset") in presets.all_presets(config.user_presets(cfg)):
                cur["cues"] = {"preset": setting["preset"],
                               **({"keep_free": int(setting["keep_free"])} if setting.get("keep_free") is not None else {}),
                               **({"fav": presets.clean({"fav": setting["fav"]})["fav"]} if setting.get("fav") else {})}
            else:
                cur["cues"] = presets.clean(setting)
                cur["cues"].pop("name", None)
        if genre is not None:
            if genre.strip():
                cur["genre"] = genre.strip()[:40]
            else:
                cur.pop("genre", None)
        if cur:
            h.settings[p] = cur
        else:
            h.settings.pop(p, None)
        h.save()
    return {"ok": True, "setting": cur}


_RB_CACHE: dict = {}



def _rb_tracks_cached(xml: str) -> dict:
    """read_tracks, re-read only when the XML file changes (it is large for big libraries)."""
    key = (xml, os.path.getmtime(xml), os.path.getsize(xml))
    if _RB_CACHE.get("key") != key:
        _RB_CACHE.clear()
        _RB_CACHE.update(key=key, tracks=read_tracks(xml), playlists=playlist_names(xml))
    # which cues are ours can change with every run, the XML does not
    rekordbox.apply_ledger(_RB_CACHE["tracks"], workflow.load_ledger(workflow.OUT),
                           workflow._load(os.path.join(workflow.OUT, "legacy.json"), []))
    return _RB_CACHE["tracks"]


def _rb_track(p: str):
    xml = _xml()
    try:
        return _rb_tracks_cached(xml).get(norm_path(p)) if xml else None
    except Exception:
        return None


def state_json():
    cfg = config.load(None)
    xml = _xml()
    rb_tracks, playlists, warnings, xml_info = {}, [], [], None
    if xml:
        try:
            rb_tracks = _rb_tracks_cached(xml)
            playlists = _RB_CACHE["playlists"]
            t = os.path.getmtime(xml)
            xml_info = {"path": xml, "date": time.strftime("%a %d %b %Y, %H:%M", time.localtime(t)),
                        "age_h": round((time.time() - t) / 3600, 1)}
        except Exception as e:
            warnings.append(f"could not read the XML: {e}")
    rows = track_rows(cfg, xml, rb_tracks)
    if xml:
        warnings += workflow.xml_freshness(xml, [r["path"] for r in rows])
    roots = config.library_folders(cfg)
    in_pl = {}
    if xml:
        for name in playlists:
            ps = rekordbox.playlist_paths(xml, name) or []
            in_pl[name] = [norm_path(p) for p in ps]
    return {"version": __version__, "xml": xml_info, "warnings": warnings, "playlists": playlists,
            "playlist_tracks": in_pl, "roots": roots, "tracks": rows, "testbatch": testbatch_rows(), "running": RUN.running,
            "last": workflow._load(LAST(), None), "out": os.path.join(workflow.OUT, "TrackSense.xml"),
            "colors": {k: "rgb(%d,%d,%d)" % v for k, v in rekordbox.COLORS.items()},
            "settings": settings_json(), "last_sort": library.last_sort(workflow.OUT), "inbox": os.path.join(roots[0], G.INBOX) if roots else None}


# --------------------------------------------------------------------------- settings (tracksense.toml)

def settings_json():
    config.load(None)
    cfg = config.read(None)
    lib = cfg.get("library", {})
    return {"hot_max": analysis.HOT_MAX, "keep_free": analysis.PADS_FREE, "memory_max": analysis.MEMORY_MAX,
            "presets": presets.all_presets(config.user_presets(cfg)), "builtin": list(presets.BUILTIN),
            "types": presets.TYPES, "last_preset": workflow._load(workflow.PREFS, {}).get("run_preset") or presets.DEFAULT,
            "slots": presets.SLOTS, "never": presets.NEVER,
            "sort_folders": config.sort_folders(cfg), "merges": config.sort_merges(cfg),
            "genre_playlists": lib.get("genre_playlists", True), "fill_tags": lib.get("fill_tags", True),
            "genre_model": G.available(),
            "labels": sorted(analysis.HOT_LABELS if analysis.HOT_LABELS is not None else analysis._PRIORITY),
            "all_labels": LABELS, "priority": dict(analysis._PRIORITY),
            "colors": {k: "#%02x%02x%02x" % v for k, v in rekordbox.COLORS.items()},
            "folders": _raw_folders(),
            "custom": os.path.exists(config.DEFAULT)}


def _raw_folders():
    """The folders as written in tracksense.toml (with ~), default ~/DJ Songs."""
    if os.path.exists(config.DEFAULT):
        with open(config.DEFAULT, "rb") as f:
            return tomllib.load(f).get("library", {}).get("folders", ["~/DJ Songs"])
    return ["~/DJ Songs"]


def _toml_str(s):
    return json.dumps(s, ensure_ascii=False)


def save_settings(d):
    """Settings dialog -> tracksense.toml. Everything the dialog doesn't show (presets) is kept."""
    cfg = config.read(None)
    labels = [x for x in d["labels"] if x in LABELS]
    cfg["hot_cues"] = {"labels": labels, "max": max(0, min(8, int(d["hot_max"]))),
                       "keep_free": max(0, min(8, int(d["keep_free"])))}
    cfg["memory_cues"] = {"max": max(0, min(10, int(d["memory_max"])))}
    cfg["priority"] = {k: int(v) for k, v in d.get("priority", {}).items() if k in LABELS}
    cfg["colors"] = {k: [int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16)] for k, v in d.get("colors", {}).items()
                     if re.fullmatch(r"#[0-9a-fA-F]{6}", v) and re.fullmatch(r"[A-Za-z ]+", k)}
    lib = cfg.setdefault("library", {})
    lib["folders"] = [f for f in d.get("folders", []) if f.strip()] or ["~/DJ Songs"]
    for k in ("genre_playlists", "fill_tags"):
        if k in d:
            lib[k] = bool(d[k])
    if "sort_folders" in d:
        fs = [f.strip() for f in d["sort_folders"] if f.strip() and "/" not in f and not f.startswith(".")]
        cfg.setdefault("sort", {})["folders"] = list(dict.fromkeys(fs))
    if "merges" in d:
        cfg.setdefault("sort", {})["merges"] = {k.strip(): v.strip() for k, v in d["merges"].items() if k.strip() and v.strip()}
    _write(cfg)


def _write(cfg):
    if os.path.exists(config.DEFAULT):
        workflow.backup([config.DEFAULT])
    config.save(cfg)
    config.load(None)


def save_preset(name: str, spec: dict | None) -> dict:
    """Save as preset (spec None = delete). Built-in presets can't be replaced."""
    name = (name or "").strip()[:40]
    if not name or name in presets.BUILTIN or not re.fullmatch(r"[^\x00-\x1f\"\\]+", name):
        raise ValueError("choose another name")
    cfg = config.read(None)
    ps = cfg.setdefault("presets", {})
    if spec is None:
        ps.pop(name, None)
    else:
        c = presets.clean(spec)
        c.pop("name", None)
        c.pop("cues", None)
        if not c.get("labels"):
            raise ValueError("tick at least one kind of cue")
        ps[name] = c
    if not ps:
        cfg.pop("presets")
    _write(cfg)
    return settings_json()


def reset_settings():
    """Defaults again; your own presets are kept."""
    keep = {k: v for k, v in config.read(None).items() if k == "presets"}
    if os.path.exists(config.DEFAULT):
        workflow.backup([config.DEFAULT])
        os.remove(config.DEFAULT)
    if keep:
        config.save(keep)
    config.load(None)


# --------------------------------------------------------------------------- sort

SORT: dict = {}


def _sort_preview():
    cfg = config.load(None)
    root = norm_path(config.library_folders(cfg)[0])
    xml = _xml()
    rbt = _rb_tracks_cached(xml) if xml else {}
    files = sorted({norm_path(p) for p in _collect([root]) if p.lower().endswith(AUDIO)})
    h = workflow.open_history(workflow.OUT, Options().cache)
    loose = [p for p in files if os.path.dirname(p) in (root, os.path.join(root, G.INBOX))]
    need = [p for p in loose if not ((rbt.get(p).attrs.get("Genre", "") if rbt.get(p) else "").strip()
                                     or (h.settings.get(p) or {}).get("genre"))]
    total = len(need)
    RUN._event({"type": "start", "total": total, "todo": [os.path.basename(p) for p in need]})
    g = library.guesses(workflow.OUT, h, need,
                        say=lambda i, p: RUN._event({"type": "track", "i": i, "name": os.path.basename(p),
                                                    "path": p, "state": "listening"}))
    h.save()
    plan = library.sort_plan(root, files, rbt, g, h.settings, config.sort_folders(cfg), config.sort_merges(cfg))
    SORT.clear()
    SORT.update(plan=plan, root=root, folders=config.sort_folders(cfg),
                stamp={r["path"]: (os.path.getsize(r["path"]), os.path.getmtime(r["path"])) for r in plan})
    RUN.summary = {"sort": plan, "folders": SORT["folders"] + [G.UNSORTED], "genre_model": G.available(),
                   "root": root}


def sort_apply(rows) -> dict:
    if not SORT.get("plan"):
        raise ValueError("make a preview first")
    with BUSY:
        if RUN.running:
            raise RuntimeError("a run is going on")
        for r in rows:
            p = r["path"]
            if SORT["stamp"].get(p) != (os.path.getsize(p), os.path.getmtime(p)) if os.path.exists(p) else False:
                raise ValueError(f"{os.path.basename(p)} changed since the preview: preview again")
        h = workflow.open_history(workflow.OUT, Options().cache)
        out = library.sort_apply(SORT["root"], rows, SORT["plan"], workflow.OUT, h, SORT["folders"])
        SORT.clear()
    log().info("sort: %d moved, %d failed", len(out["moved"]), len(out["failed"]))
    return out


def sort_undo() -> dict:
    with BUSY:
        h = workflow.open_history(workflow.OUT, Options().cache)
        out = library.sort_undo(workflow.OUT, h)
    log().info("sort undone: %d moved back", len(out["moved"]))
    return out




# --------------------------------------------------------------------------- files

def _token(path):
    return base64.urlsafe_b64encode(path.encode()).decode().rstrip("=")


def _untoken(tok):
    return base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4)).decode()


TESTBATCH = os.path.join(workflow.HOME, "TestBatch")    # the overnight test tracks: view only, never run


def _allowed_audio(p):
    cfg = config.load(None)
    roots = [norm_path(r) for r in config.library_folders(cfg)] + [norm_path(TESTBATCH)]
    return os.path.isfile(p) and workflow.within(p, roots)


def add_to_library(path: str) -> dict:
    """Copy ONE test-batch track into the first DJ folder, on the user's request. Copy, never move;
    never overwrites. It then shows under Library (rekordbox still has to analyse it before a run)."""
    import shutil
    p = norm_path(path)
    if not (os.path.isfile(p) and workflow.within(p, [norm_path(TESTBATCH)])) or "/out/" in p:
        return {"ok": False, "error": "only tracks of the test batch can be added here"}
    dest_dir = config.library_folders(config.load(None))[0]
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(p))
    if os.path.exists(dest):
        same = os.path.getsize(dest) == os.path.getsize(p)
        return {"ok": same, "dest": dest, "error": None if same else "a different file with this name is already in DJ Songs"}
    tmp = dest + ".part"
    shutil.copy2(p, tmp)
    os.replace(tmp, dest)
    log().info("added test track to the library: %s -> %s", p, dest)
    return {"ok": True, "dest": dest}


def testbatch_rows() -> list[dict]:
    """The test batch (tools/run_testbatch.py results), least sure first. Read-only in Studio."""
    import csv
    res = workflow._load(os.path.join(TESTBATCH, "out", "results.json"), {}) or {}
    meta = {}
    try:
        with open(os.path.join(TESTBATCH, "manifest.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                meta[norm_path(os.path.join(TESTBATCH, r["file"]))] = r
    except OSError:
        pass
    lib = config.library_folders(config.load(None))[0]
    rows = []
    for p, r in res.items():
        p = norm_path(p)
        stem = os.path.splitext(os.path.basename(p))[0]
        js = workflow._load(os.path.join(TESTBATCH, "out", stem + ".json"), {}) or {}
        m = meta.get(p, {})
        state = r.get("state", "")
        status = "refused" if state == "refused" else "failed" if state == "crashed" else \
            "flagged" if r.get("flags") else "done"
        why = js.get("refused") or "; ".join(dict.fromkeys(r.get("why") or r.get("flags") or []))
        rows.append(dict(
            path=p, file=os.path.basename(p), title=m.get("title") or stem, artist=m.get("artist", ""),
            genre=r.get("genre", ""), score=r.get("score", 0), license=m.get("license", ""),
            source=m.get("source", ""), bpm=r.get("bpm"), key=js.get("camelot") or "",
            status=status, why=why,
            sections=[{"l": x["label"], "b": x["end_bar"] - x["start_bar"]} for x in js.get("sections", [])],
            pads=[{"p": "ABCDEFGH"[c["hot"]], "n": c["name"], "l": c["label"]}
                  for c in js.get("cues", []) if c.get("hot") is not None],
            user_pads=[], in_library=os.path.exists(os.path.join(lib, os.path.basename(p))),
            page=("/tview/" + _token(p)) if status != "refused" and
            os.path.exists(os.path.join(TESTBATCH, "out", stem + ".html")) else None))
    rows.sort(key=lambda r: (r["status"] == "refused", -(r["score"] or 0)))
    return rows


def choose_xml():
    """Native file dialog (AppleScript), offline."""
    r = subprocess.run(["osascript", "-e", 'POSIX path of (choose file with prompt "Choose your exported '
                        'rekordbox collection XML" of type {"public.xml", "xml"} default location '
                        '(path to music folder))'], capture_output=True, text=True)
    p = r.stdout.strip()
    if p and os.path.exists(p):
        prefs = workflow._load(workflow.PREFS, {})
        prefs["xml"] = norm_path(p)
        workflow._dump(prefs, workflow.PREFS)
        return p
    return None


# --------------------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "TrackSenseStudio"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/":
                return self._send(200, PAGE, "text/html; charset=utf-8")
            if u.path == "/api/state":
                return self._send(200, state_json())
            if u.path == "/api/progress":
                since = int(q.get("since", ["0"])[0])
                return self._send(200, {"events": RUN.events[since:], "n": len(RUN.events), "running": RUN.running,
                                        "summary": RUN.summary, "error": RUN.error, "kind": RUN.kind})
            if u.path == "/api/track":
                return self._send(200, track_detail(q.get("path", [""])[0]))
            if u.path.startswith("/view/") or u.path.startswith("/tview/"):
                test = u.path.startswith("/tview/")
                p = _untoken(u.path[7 if test else 6:])
                stem = os.path.splitext(os.path.basename(p))[0]
                outd = os.path.join(TESTBATCH, "out") if test else workflow.OUT
                f = os.path.join(outd, stem + ".html")
                if not os.path.exists(f):
                    return self._send(404, "no player page yet", "text/plain")
                html = open(f, encoding="utf-8").read()
                data = viewer.data_from_html(html)
                if data is None:
                    return self._send(500, "player page unreadable: run TrackSense again", "text/plain")
                # always the current player template, the audio served from here, your cues as they are now
                data["audio"] = "/audio/" + _token(p)
                if "mem" not in data:                 # pages from before 0.5.1: memory cues from the analysis
                    js = workflow._load(os.path.join(outd, stem + ".json"), {}) or {}
                    data["mem"] = [{"t": c["time"], "name": c["name"], "label": c["label"]}
                                   for c in js.get("cues", []) if c.get("hot") is None]
                rb = None if test else _rb_track(p)
                if rb is not None:
                    data["user"] = viewer.user_cues(rb)
                html = viewer.render(data)
                back = ('<a href="/" style="position:fixed;bottom:12px;right:16px;z-index:9;color:#9ab;'
                        'font:12px -apple-system;text-decoration:none">&larr; Back to TrackSense Studio</a>')
                html = html.replace("<body>", "<body>" + back, 1)
                return self._send(200, html, "text/html; charset=utf-8")
            if u.path.startswith("/audio/"):
                return self._audio(_untoken(u.path[7:]))
            return self._send(404, "not found", "text/plain")
        except Exception as e:
            log().exception("GET %s", self.path)
            return self._send(500, {"error": str(e)})

    do_HEAD = do_GET

    def _audio(self, p):
        if not _allowed_audio(p):
            return self._send(403, "not a track in your DJ folders", "text/plain")
        size = os.path.getsize(p)
        ctype = mimetypes.guess_type(p)[0] or "audio/mpeg"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, size - int(b))
            end = int(b) if a and b else size - 1
            end = min(end, size - 1)
        n = end - start + 1
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(n))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(p, "rb") as f:
            f.seek(start)
            left = n
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        try:
            d = self._body()
            if u.path == "/api/run":
                only = [d["only"]] if d.get("only") else None
                ok = RUN.start(bool(d.get("dry_run")), d.get("playlist") or None, bool(d.get("all")),
                               d.get("preset") or None, only)
                return self._send(200 if ok else 409, {"started": ok})
            if u.path == "/api/settings":
                save_settings(d)
                return self._send(200, settings_json())
            if u.path == "/api/settings/reset":
                reset_settings()
                return self._send(200, settings_json())
            if u.path == "/api/track":
                return self._send(200, save_track(d.get("path", ""), d.get("setting"), d.get("genre")))
            if u.path == "/api/preset":
                return self._send(200, save_preset(d.get("name", ""), d.get("spec")))
            if u.path == "/api/sort/preview":
                ok = RUN.job("sort", _sort_preview)
                return self._send(200 if ok else 409, {"started": ok})
            if u.path == "/api/sort/apply":
                return self._send(200, sort_apply(d.get("rows", [])))
            if u.path == "/api/sort/undo":
                return self._send(200, sort_undo())
            if u.path == "/api/choose-xml":
                return self._send(200, {"path": choose_xml()})
            if u.path == "/api/add-to-library":
                return self._send(200, add_to_library(d.get("path", "")))
            if u.path == "/api/open":
                cfg = config.load(None)
                target = {"dj": config.library_folders(cfg)[0],
                          "inbox": os.path.join(config.library_folders(cfg)[0], G.INBOX), "project": HOME, "out": workflow.OUT,
                          "backups": workflow.BACKUPS, "logs": workflow.LOG_DIR}.get(d.get("what"))
                if target:
                    os.makedirs(target, exist_ok=True)
                    subprocess.run(["open", target])
                return self._send(200, {"ok": bool(target)})
            return self._send(404, {"error": "not found"})
        except Exception as e:
            log().exception("POST %s", self.path)
            return self._send(500, {"error": str(e), "trace": traceback.format_exc()[-800:]})


def _watch_parent(ppid):
    """Quit when the app that started us is gone (the window was closed or the app crashed)."""
    while True:
        time.sleep(2)
        if os.getppid() != ppid:
            os._exit(0)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tracksense-studio")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--port-file", help="write the chosen port here (for the app)")
    args = ap.parse_args(argv)
    for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):   # never go online
        os.environ.setdefault(k, "1")
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    port = srv.server_address[1]
    if args.port_file:
        with open(args.port_file, "w") as f:
            f.write(str(port))
    threading.Thread(target=_watch_parent, args=(os.getppid(),), daemon=True).start()
    log().info("studio %s on 127.0.0.1:%d", __version__, port)
    print(f"TrackSense Studio on http://127.0.0.1:{port}/", flush=True)
    srv.serve_forever()


from .studio_page import PAGE  # noqa: E402

if __name__ == "__main__":
    main()
