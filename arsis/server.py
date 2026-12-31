"""The local server behind the app window. 127.0.0.1 only, never online. It never writes to
rekordbox's database: it makes Arsis.xml, and you import that in rekordbox."""
from __future__ import annotations

import argparse
import base64
import dataclasses
import hashlib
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

from . import __version__, analysis, check, config, finder, gridfix, habits, library, licence, lists, presets, rbdb, rekordbox, serato, sets, viewer, workflow
from . import genre as G
from .files import AUDIO, _collect
from .pipeline import Options, again
from .rekordbox import norm_path, read_tracks

HERE = os.path.dirname(os.path.abspath(__file__))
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
        self.stopping = False

    def start(self, dry_run, playlist, all_tracks, preset=None, only=None, write_only=False, among=None):
        return self.job("run", self._run, dry_run, playlist, all_tracks, preset, only, write_only, among)

    def job(self, kind, fn, *args):
        with self.lock:
            if self.running or not BUSY.acquire(timeout=20):      # the list may be refreshing: wait for it
                return False
            self.events, self.running, self.summary, self.error, self.kind = [], True, None, None, kind
            self.stopping = False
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

    def _run(self, dry_run, playlist, all_tracks, preset, only, write_only=False, among=None):
        if preset and not dry_run:
            prefs = workflow._load(workflow.PREFS, {})
            prefs["run_preset"] = preset
            workflow._dump(prefs, workflow.PREFS)
        s = workflow.run(xml=None, all_tracks=all_tracks, dry_run=dry_run, playlist=playlist or None,
                         opt=Options(), progress=self._event, preset=preset or None, only=only,
                         stop=lambda: self.stopping, write_only=write_only, among=among)
        s["finished"] = time.strftime("%Y-%m-%d %H:%M")
        s["playlist"] = playlist or ""
        s["preset"] = preset or presets.DEFAULT
        self.summary = s
        if not dry_run:
            save_copy()
            s["out"] = share_result(s["out"])
            workflow._dump(s, LAST())

    def _event(self, e):
        e = dict(e)
        e.pop("summary", None)
        e["t"] = time.time()
        self.events.append(e)


RUN = Runner()


# --------------------------------------------------------------------------- state for the page

_READ = {"at": 0.0}
SENDING = {"on": False, "i": 0, "n": 0}
LIVE_EVERY = 10.0             # s: rekordbox writes to its library all the time while it plays


def _xml():
    p = workflow._load(workflow.PREFS, {}).get("xml")
    if workflow.is_live(p) and time.time() - _READ["at"] > LIVE_EVERY:
        try:
            rbdb.refresh(p)
        except (rbdb.Unreadable, OSError) as e:
            log().warning("rekordbox library: %s", e)
        _READ["at"] = time.time()
    if workflow.is_serato(p) and time.time() - _READ["at"] > LIVE_EVERY and not SENDING["on"]:
        try:
            serato.refresh(p, config.library_folders(config.load(None)))
        except (OSError, ValueError) as e:
            log().warning("Serato library: %s", e)
        _READ["at"] = time.time()
    return p if p and os.path.exists(p) else None


def pulse(again: bool = False) -> dict:
    """Changes when there are other songs in his folders or in his library: asked every few seconds, so new songs show up by
    themselves. again: also read the library when it looks the same (a beat grid is a file of its own, next to it)."""
    if again:
        rbdb.forget()
    xml = _xml()
    roots = [norm_path(r) for r in config.library_folders(config.load(None))]
    return {"now": _songs_now(roots, _rb_tracks_cached(xml) if xml else {})}


def _songs_now(roots, rb) -> str:
    """Every song in his folders, and whether the library has it and its beat, in one word."""
    L = sorted((p, p in rb, p in rb and rb[p].grid is not None) for f in _collect(roots) if f.lower().endswith(AUDIO) for p in [norm_path(f)])
    return hashlib.sha1(json.dumps(L).encode()).hexdigest()[:12]


def show_songs(paths: list) -> dict:
    """These songs in Finder, all selected, ready to be dragged. Only songs in his own music folders."""
    roots = [norm_path(r) for r in config.library_folders(config.load(None))]
    P = [p for p in dict.fromkeys(norm_path(str(p)) for p in paths) if workflow.within(p, roots) and p.lower().endswith(AUDIO) and os.path.isfile(p)][:500]
    if P:
        subprocess.run(["open", "-R", *P])
    return {"shown": len(P)}


def _history(files, rb_tracks):
    """Per-track history, following files that were moved (not while a job runs: it owns the files)."""
    h = workflow.open_history(workflow.OUT)
    if h.unknown(files) > 40:                # a big library, first time: don't make the window wait
        _identify_later(files)
        return h
    if BUSY.acquire(blocking=False):
        try:
            moved = h.sync(files, workflow._sizes(rb_tracks))
            if workflow.settle_takes(h, rb_tracks, config.rules_hash(None)) or moved or h.dirty:
                h.save()
        finally:
            BUSY.release()
    return h


_IDENTIFYING = threading.Event()


def _identify_later(files) -> None:
    """Fingerprint the audio files a few at a time, so that a run can start in between."""
    if _IDENTIFYING.is_set():
        return
    _IDENTIFYING.set()

    def go():
        try:
            for i in range(0, len(files), 16):
                with BUSY:
                    h = workflow.open_history(workflow.OUT)
                    if h.unknown(files[i:i + 16]):
                        h.identify(files[i:i + 16])
                        h.save()
                time.sleep(0.05)
        except Exception:
            log().exception("identifying files")
        finally:
            _IDENTIFYING.clear()
    threading.Thread(target=go, daemon=True).start()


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


def doubt(c: dict, js: dict) -> str:
    """Why the app isn't sure about this cue, in words; "" = sure."""
    if c.get("conf") is None:                   # he put it there himself
        return ""
    k = js.get("confidence") or {}
    if c.get("label") == "Drop" and c.get("hot", c.get("pad")) is not None:
        if k.get("drop_guess"):
            return "The beat never stops in this song, so this drop is a guess."
        at = c.get("was") if c.get("was") is not None else c.get("time", c.get("t"))
        if round(at or 0, 3) in (k.get("shaky_drops") or []) if "shaky_drops" in k else k.get("labels_stable") is False:
            return "This could be the drop or a build. Have a listen."
    if c.get("label") in ("Drop", "Build", "Break") and c.get("conf") is not None and c["conf"] < presets.WEAK:
        return "The change here is subtle. Have a listen."
    return ""


def his_changes(xml, rb_tracks) -> list[dict]:
    """What he did with the pads the app chose, song by song (for habits.look)."""
    h, out = workflow.open_history(workflow.OUT), []
    presets.PLAIN.on = True                     # for this thread only: a run going on keeps his habits
    try:
        for p, rb in rb_tracks.items():
            mine = ((h.settings.get(p) or {}).get("cues") or {})
            wrote = {(n, nm): t for n, t, nm in rb.ledger if n >= 0}
            hand = {}
            for m in rb.user_marks:
                k = (int(m.get("Num", "-1")), m.get("Name", ""))
                if k in wrote and abs(float(m.get("Start", 0)) - wrote[k]) > rekordbox.LEDGER_MS:
                    hand[k[0]] = float(m["Start"])
            if not mine.get("place") and not hand:
                continue
            js = workflow._load(os.path.join(workflow.OUT, h.page(p) + ".json"), None) or {}
            if norm_path(js.get("path") or "/") != p or not (js.get("grid") or {}).get("bpm"):
                continue
            view = dataclasses.replace(rb, marks=[m for m in rb.marks if int(m.get("Num", "-1")) not in hand])
            auto = live_pads(js, view, None)
            if auto is None:
                continue
            a = {c["pad"]: (c["t"], c["label"]) for c in auto}
            bar = 240 / js["grid"]["bpm"]
            named = ["Build 1", "Build 2", "Break 1", "Break 2"]
            which = {named[k]: c.time for k, c in presets.slot_pick(workflow._from_json(js).candidates, {"slots": named + ["Free"] * 4}, range(8), (), bar)}
            role = lambda t: next((r for r, u in which.items() if abs(u - t) < .03), "")
            his = {k: (t, a[k][1], role(t)) for k, t in hand.items() if k in a}
            his.update({int(k): (v["t"], v["label"], role(v["t"])) for k, v in presets.clean_place(mine.get("place")).items() if v})
            out.append({"song": p, "bar": bar, "auto": a, "his": his})
    finally:
        presets.PLAIN.on = False
    return out


def habits_json() -> dict:
    """What he keeps doing, minus what is done already or what he said no to."""
    xml = _xml()
    if not xml:
        return {"habits": []}
    config.load(None)
    no = workflow._load(workflow.PREFS, {}).get("habits_no", [])
    L = habits.look(his_changes(xml, _rb_tracks_cached(xml)), presets.PADS)
    return {"habits": [x for x in L if x["id"] not in no and not (x["kind"] == "shift" and presets.HABITS.get(x["role"]) == x["bars"])],
            "on": dict(presets.HABITS)}


def answer_habit(d: dict) -> dict:
    hid, yes = str(d.get("id", "")), bool(d.get("yes"))
    if d.get("forget") in presets.ROLES:
        cfg = config.read(None)
        cfg.get("habits", {}).pop(d["forget"], None)
        if not cfg.get("habits"):
            cfg.pop("habits", None)
        _write(cfg)
        return habits_json()
    x = next((x for x in habits_json()["habits"] if x["id"] == hid), None)
    if x and yes:
        cfg = config.read(None)
        if x["kind"] == "shift":
            cfg.setdefault("habits", {})[x["role"]] = x["bars"]
        else:
            pads = list(presets.PADS)
            pads[x["pad"]] = x["role"]
            cfg["layout"] = {"pads": pads}
        _write(cfg)
    elif x:
        prefs = workflow._load(workflow.PREFS, {})
        prefs["habits_no"] = [*prefs.get("habits_no", []), hid][-200:]
        workflow._dump(prefs, workflow.PREFS)
    return habits_json()


GEAR, LEVEL = ("pads8", "cdj8", "cdj3"), ("new", "mixing", "gigs")


def save_you(d: dict) -> dict:
    """What he answered: his gear, where he is, how careful to be, and his layout."""
    cfg = config.read(None)
    you = dict(cfg.get("you", {}))
    for k, ok in (("gear", GEAR), ("level", LEVEL)):
        if d.get(k) in ok:
            you[k] = d[k]
    if d.get("done"):
        you["done"] = True
    if "in3d" in d:
        you["in3d"] = bool(d["in3d"])
    if you:
        cfg["you"] = you
    if "sure_only" in d:
        if d["sure_only"]:
            cfg["careful"] = {"sure_only": True}
        else:
            cfg.pop("careful", None)
    _write(cfg)
    if d.get("pads"):
        save_layout(d["pads"])
    return settings_json()


def learn_json() -> dict:
    """What there is to practise with: his own songs that were listened to. Plus how far he got."""
    out, xml = [], _xml()
    if xml:
        cfg = config.load(None)
        h = workflow.open_history(workflow.OUT)
        roots = [norm_path(r) for r in config.library_folders(cfg)]
        try:
            heat = {s.path: round(float(s.energy), 2) for s in set_songs()}
        except Exception:                               # only the lesson about energy needs it
            log().exception("energy of the songs")
            heat = {}
        for p, rb in _rb_tracks_cached(xml).items():
            if not workflow.within(p, roots) or not os.path.exists(p):
                continue
            js = _brief(os.path.join(workflow.OUT, h.page(p) + ".json"))
            if not js or js.get("refused") or norm_path(js.get("path") or "/") != p or not js.get("sections"):
                continue
            S, g = js["sections"], js["grid"]
            out.append({"id": p, "title": rb.name or os.path.basename(p), "artist": rb.attrs.get("Artist", ""), "bpm": g["bpm"], "key": sets.setlist.camelot(rb.tonality),
                        "first": S[0]["start"], "duration": js.get("duration") or S[-1]["end"], "audio": "/pcm/" + _token(p),
                        "sections": [{"label": s["label"], "start": s["start"], "end": s["end"], "bars": s["end_bar"] - s["start_bar"]} for s in S],
                        "e": heat.get(p), "sure": not js.get("flags")})
    out.sort(key=lambda s: (not s["sure"], s["title"].lower()))
    return {"songs": out, **_learnt(workflow._load(LEARNT(), {})), "teachers": _teachers()}


LEARNT = lambda: os.path.join(workflow.OUT, "learnt.json")


def _teachers() -> dict:
    """{lesson: [{"name", "title", "url"}]}: videos by DJs who said yes to being linked."""
    try:
        with open(os.path.join(HERE, "teachers.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def learnt(d: dict) -> dict:
    """Keeps the best result of a set, how many he did today, and which stages he skips."""
    done = workflow._load(LEARNT(), {})
    if isinstance(d.get("skip"), list):
        done["_skip"] = [str(x)[:12] for x in d["skip"]][:12]
    k = re.sub(r"[^a-z0-9.]", "", str(d.get("lesson", "")))[:24]
    if k:
        v = max(0, min(100, int(d.get("score", 0))))
        if v >= (done.get(k) or {}).get("best", -1):
            done[k] = {"best": v, "at": round(time.time())}
        days = done.setdefault("_days", {})
        t = time.strftime("%Y-%m-%d")
        days[t] = int(days.get(t, 0)) + 1
        done["_days"] = dict(sorted(days.items())[-60:])
    workflow._dump(done, LEARNT())
    return _learnt(done)


def _learnt(done: dict) -> dict:
    return {"done": {k: v for k, v in done.items() if not k.startswith("_")}, "days": done.get("_days", {}), "skip": done.get("_skip")}


def video(d: dict) -> dict:
    """Opens one of the videos on our own list, in his browser. Nothing else can be opened this way."""
    v = next((v for v in _teachers().get(str(d.get("lesson")), []) if v["id"] == d.get("id")), None)
    if v:
        subprocess.run(["open", "https://www.youtube.com/watch?v=" + v["id"] + (f"&t={int(v['at'])}s" if v.get("at") else "")])
    return {"ok": bool(v)}


_BRIEF: dict = {}
_KEEP = ("path", "refused", "flags", "sections", "cues", "confidence", "heard", "vocals", "duration", "grid")


def _brief(f: str):
    """What the lists need of a saved song, read once per change: thousands of these files are looked at every time."""
    try:
        s = os.stat(f)
    except OSError:
        return None
    k = (s.st_mtime_ns, s.st_size)
    if (_BRIEF.get(f) or (0,))[0] != k:
        js = workflow._load(f, None)
        b = {x: js[x] for x in _KEEP if x in js} if js else None
        if b:
            b["memory_all"] = bool(js.get("memory_all"))
            b["cues"] = [c for c in b.get("cues", []) if c.get("hot") is not None]
        _BRIEF[f] = (k, b, {})
    return _BRIEF[f][1]


def _pads_cached(f: str, rb, mine):
    if not _brief(f):
        return None
    k = json.dumps([workflow._marks_hash(rb), rb.tonality, mine, presets.PADS, sorted(presets.HABITS.items()), presets.SURE_ONLY], sort_keys=True, default=str)
    got = _BRIEF[f][2]
    if k not in got:
        got.clear()
        got[k] = live_pads(workflow._load(f, None) or {}, rb, mine)
    return got[k]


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
    more = rbdb.more_pads(xml) if workflow.is_live(xml) else {}
    rows = []
    for p in files:
        rb = rb_tracks.get(p)
        page = hist.page(p)
        js = _brief(os.path.join(workflow.OUT, page + ".json"))
        if js and norm_path(js.get("path", "")) != p:
            js = None
        st = state.get(p)
        st = st if isinstance(st, dict) else ({"fp": st, "wrote": "cues"} if st else None)
        mine = settings.get(p) or {}
        inbox = os.path.dirname(p).endswith("/" + G.INBOX) or ("/" + G.INBOX + "/") in p
        cs = workflow.cue_status(rb, st) if rb is not None else ""
        if rb is not None and cs == "imported" and st and workflow.edited(rb, st):
            cs = "hand"
        if rb is None and p in moved:
            status, why = "moved", f"moved from {os.path.relpath(moved[p], roots[0])}: relocate it in rekordbox " \
                                   "(File > Display All Missing Files > Relocate), then export again"
        elif p in more:
            status, why = "refused", workflow.MORE
        elif rb is None:
            status, why = ("inbox", "in the inbox: press Sort, then add it to rekordbox") if inbox else \
                ("absent", "not in rekordbox yet (add it, let rekordbox analyse, export again)")
        elif p in failed:
            status, why = "failed", failed[p]
        elif cs == "hand":
            status, why = "hand", "Hand-finished (skipped): you changed Arsis's cues. Redo to cue it again."
        elif rb.grid is None and not rb.tempos and not js:      # in the library, but nobody has looked for its beat yet
            status, why = ("refused", "Arsis can’t do WAV files with Serato yet") if workflow.is_serato(xml) and p.lower().endswith(".wav") else \
                ("raw", "not analysed yet, so it has no beat grid")
        elif st is None:
            status, why = "new", "not processed yet"
        elif js and js.get("refused"):
            status, why = "refused", js["refused"]
        elif st.get("fp") != workflow.fingerprint(p, rb, rules, mine.get("cues")):
            status, why = "changed", "changed since the last run (audio, grid, your cues or the rules)"
        elif js and (fl := [f for f in js.get("flags") or [] if not (f == "no hot cues found" and rb.user_pads)]):
            status, why = "flagged", "; ".join(fl)
        else:
            status, why = "done", "" if cs in ("imported", "redo") else "written, not imported yet"
        secs = [{"l": s["label"], "b": s["end_bar"] - s["start_bar"]} for s in (js or {}).get("sections", [])]
        pads = [{"p": "ABCDEFGH"[c["hot"]], "n": c["name"], "l": c["label"], **({"w": w} if (w := doubt(c, js)) else {})}
                for c in (js or {}).get("cues", []) if c.get("hot") is not None]
        if status == "changed" and js and (now := _pads_cached(os.path.join(workflow.OUT, page + ".json"), rb, mine.get("cues"))) is not None:
            pads = [{"p": "ABCDEFGH"[c["pad"]], "n": c["name"], "l": c["label"], **({"w": w} if (w := doubt(c, js)) else {})} for c in now]
        tag = (rb.attrs.get("Genre", "") if rb else "").strip()
        k = hist.ids.get(p, {}).get("id")
        g = G.judge(known[k]) if k in known else None
        spec = presets.resolve(None, mine.get("cues"), own)
        sections = [analysis.Section(**x) for x in (js or {}).get("sections", [])]
        rows.append(dict(path=p, file=os.path.basename(p), title=(rb.name if rb else "") or os.path.splitext(os.path.basename(p))[0],
                         artist=(rb.attrs.get("Artist", "") if rb else ""),
                         folder=("" if (f := os.path.relpath(os.path.dirname(p), roots[0])) == "." else f) if p.startswith(roots[0] + "/") else "",
                         genre=tag, genre_guess=(None if tag else
                                                 {"genre": mine.get("genre") or (g or {}).get("genre", ""),
                                                  "sure": bool(mine.get("genre") or (g or {}).get("confident")),
                                                  "mine": bool(mine.get("genre")), "why": (g or {}).get("why", "")}),
                         style=presets.vocal_style(sections, (js or {}).get("vocals", [])) if js else "",
                         preset=spec["name"] if mine.get("cues") else (st or {}).get("preset", ""),
                         own=bool(mine.get("cues")),
                         bpm=(rb.grid.bpm if rb and rb.grid else None), key=(rb.tonality if rb else ""),
                         status=status, why=why, sections=secs, pads=pads, audio="/audio/" + _token(p),
                         drop=next((round(s.start, 2) for s in sections if s.label == "Drop"), 0),
                         user_pads=[{"p": "ABCDEFGH"[int(m["Num"])], "n": m.get("Name", ""),
                                     "c": "rgb(%s,%s,%s)" % (m.get("Red", "120"), m.get("Green", "120"), m.get("Blue", "120"))}
                                    for m in (rb.user_marks if rb else []) if 0 <= int(m.get("Num", "-1")) < 8],
                         imported=cs == "imported",
                         quick=bool(js and rb is not None and js.get("memory_all") and
                                    js.get("heard") == workflow.audio_print(p, rb)),
                         playable=bool(js) and not js.get("refused") and
                         os.path.exists(os.path.join(workflow.OUT, page + ".wave"))))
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
    return {"path": p, "why": {c["pad"]: w for c in live_pads(js, rb, None) or [] if (w := doubt(c, js))}, "candidates": candidates_of(js), "setting": (h.settings.get(p) or {}).get("cues"),
            "user_pads": sorted(used), "hand": hand, "analysed": bool(js), "vocal_style":
            presets.vocal_style([analysis.Section(**x) for x in js.get("sections", [])], js.get("vocals", [])) if js else "",
            "keep_free": analysis.PADS_FREE, "hot_max": analysis.HOT_MAX,
            **pads_now(js, rb, (h.settings.get(p) or {}).get("cues"))}


def live_pads(js: dict, rb, mine) -> list | None:
    """The pads this track gets as things are now (his cues, his layout). None: it was not heard yet."""
    if not js.get("sections") or not js.get("memory_all") or js.get("refused") or rb is None:
        return None
    a = again(workflow._from_json(json.loads(json.dumps(js))), rb, presets.resolve(None, mine))
    return [{"pad": c.hot, "t": c.time, "name": c.name, "label": c.label, "conf": c.conf, "was": c.was} for c in a.cues if c.hot is not None]


def pads_now(js: dict, rb, mine) -> dict:
    """The pads this track gets: "auto" = the layout around his own cues, "pads" = with what was set on this
    track, "fresh" = the layout as if he had no cues. own = his rekordbox cues, taken = the ones he replaced."""
    if not js.get("sections") or js.get("refused") or rb is None:
        return {"auto": [], "pads": [], "fresh": [], "own": [], "taken": []}

    def cues(setting, view):
        a = again(workflow._from_json(json.loads(json.dumps(js))), view, presets.resolve(None, setting))
        return [{"pad": c.hot, "t": c.time, "name": c.name, "label": c.label,
                 **({"end": c.end} if c.end is not None else {})} for c in a.cues if c.hot is not None]
    plain = dataclasses.replace(rb, taken=[])
    own = viewer.user_cues(plain)
    without = dataclasses.replace(rb, taken=[(c["pad"], c["t"], c["name"]) for c in own])
    return {"auto": cues(None, plain), "pads": cues(mine, rb), "fresh": cues(None, without), "own": own,
            "taken": [c["pad"] for c in own if rb.is_taken({"Num": c["pad"], "Start": c["t"], "Name": c["name"]})]}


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
                               **({"fav": presets.clean({"fav": setting["fav"]})["fav"]} if setting.get("fav") else {}),
                               **({"take": tk} if (tk := presets.clean_take(setting.get("take"))) else {}),
                               **({"place": pl} if (pl := presets.clean_place(setting.get("place"))) else {})}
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
        _RB_CACHE.update(key=key, tracks=read_tracks(xml), playlists=(pl := rekordbox.all_playlists(xml)) and list(pl), in_pl=pl)
    # which cues are ours can change with every run, the XML does not
    rekordbox.apply_ledger(_RB_CACHE["tracks"], workflow.known_cues(workflow.load_ledger(workflow.OUT)),
                           workflow._load(os.path.join(workflow.OUT, "legacy.json"), []),
                           workflow._load(os.path.join(workflow.OUT, "track_settings.json"), {}))
    return _RB_CACHE["tracks"]


def set_songs(stars=False) -> list:
    """The library for making sets."""
    xml = _xml()
    if not xml:
        raise ValueError("Connect rekordbox first.")
    t = _rb_tracks_cached(xml)
    return sets.songs(t, _RB_CACHE.get("in_pl") or {}, bool(stars))


def lists_json() -> dict:
    """His playlists, with every song they can hold."""
    S = set_songs()
    by = {s.path: s for s in S}
    L = lists.every({s.path: s.filed for s in S}, {s.path: s.bpm for s in S})
    now = lists.sign(lists.tree(L, lambda p: p in by))
    rb = _RB_CACHE.get("in_pl") or {}
    ours = lists.echoes(rb, L)
    L += [{"kind": "rb", "id": n, "name": n, "paths": list(P)} for n, P in rb.items() if n not in ours and any(p in by for p in P)]
    for x in L:
        x["gone"] = sum(p not in by for p in x["paths"])
        x["paths"] = [p for p in x["paths"] if p in by]
    told, workflow.DAMAGED[:] = list(workflow.DAMAGED), []
    there = os.path.exists((workflow._load(LAST(), None) or {}).get("out") or "")
    return {"lists": L, "damaged": told, "sent": there and now == workflow._load(os.path.join(workflow.OUT, "written.json"), {}).get("lists", ""), "any": bool(now),
            "songs": {s.path: {"path": s.path, "title": s.title, "artist": s.artist, "bpm": round(s.bpm, 1), "key": s.key, "e": s.energy, "length": s.length,
                               "genre": s.filed, "audio": "/audio/" + _token(s.path)} for s in S}}


def list_files() -> dict:
    """His playlists as files for rekordbox, and which of them rekordbox has by now."""
    with workflow.HIS:
        S = {s.path: s for s in set_songs()}
        rb = _RB_CACHE.get("tracks") or {}
        spelt = lambda p: urllib.parse.unquote(rb[p].attrs["Location"].replace("file://localhost", "", 1)) if p in rb else p
        say = {p: (s.length, f"{s.artist} - {s.title}" if s.artist else s.title, spelt(p)) for p, s in S.items()}
        L = lists.files(lists.tree(lists.every({p: s.filed for p, s in S.items()}, {p: s.bpm for p, s in S.items()}), lambda p: p in S), os.path.join(SHARED, "Playlists"), say)
    live = workflow.is_live(_xml())
    if live:
        lists.arrived(L, rekordbox.there(_xml()))
    return {"files": [{"name": x["name"], "part": x["part"], "file": x["file"], "songs": len(x["paths"]), "state": x.get("state", "")} for x in L], "live": live}


def change_lists(d: dict) -> dict:
    with workflow.HIS:
        S = set_songs()
        old = d.get("id")
        r = lists.do(d, lists.every({s.path: s.filed for s in S}, {s.path: s.bpm for s in S}), {s.path for s in S})
        if d.get("kind") == "set" and d.get("do") == "rename":
            licence.renamed(old, r["id"])
    return {**lists_json(), **r}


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
                        "t": t, "age_h": round((time.time() - t) / 3600, 1), "live": workflow.is_live(xml) or workflow.is_serato(xml), "app": "serato" if workflow.is_serato(xml) else "rekordbox"}
        except Exception as e:
            warnings.append(f"could not read the XML: {e}")
    now = _songs_now([norm_path(r) for r in config.library_folders(cfg)], rb_tracks)
    rows = track_rows(cfg, xml, rb_tracks)
    if xml:
        warnings += workflow.xml_freshness(xml, [r["path"] for r in rows], workflow.last_written(workflow.OUT))
    roots = config.library_folders(cfg)
    in_pl = _RB_CACHE.get("in_pl", {}) if xml_info else {}
    return {"version": __version__, "shop": licence.status(), "xml": xml_info, "direct": not (xml_info and xml_info["live"]) and bool(rbdb.library()), "warnings": warnings, "playlists": playlists,
            "playlist_tracks": in_pl, "roots": roots, "tracks": rows, "pulse": now, "running": RUN.running,
            "last": workflow._load(LAST(), None),
            "out": next((f for f in (os.path.join(SHARED, "Arsis.xml"),) if os.path.exists(f)), os.path.join(workflow.OUT, "Arsis.xml")),
            "colors": {k: "rgb(%d,%d,%d)" % v for k, v in rekordbox.COLORS.items()},
            "settings": settings_json()}


# --------------------------------------------------------------------------- settings (settings.toml)

def settings_json():
    config.load(None)
    cfg = config.read(None)
    lib = cfg.get("library", {})
    return {"hot_max": analysis.HOT_MAX, "keep_free": analysis.PADS_FREE, "memory_max": analysis.MEMORY_MAX, "warn": analysis.WARN, "comments": rekordbox.WRITE_COMMENTS, "grid": gridfix.FIX,
            "presets": presets.all_presets(config.user_presets(cfg)), "builtin": list(presets.BUILTIN),
            "types": presets.TYPES, "last_preset": workflow._load(workflow.PREFS, {}).get("run_preset") or presets.DEFAULT,
            "pads": list(presets.PADS), "default_pads": presets.DEFAULT_PADS,
            "sort_folders": config.sort_folders(cfg), "merges": config.sort_merges(cfg),
            "genre_playlists": lib.get("genre_playlists", True), "fill_tags": lib.get("fill_tags", True),
            "genre_model": G.available(),
            "labels": sorted(analysis.HOT_LABELS if analysis.HOT_LABELS is not None else analysis._PRIORITY),
            "all_labels": LABELS, "priority": dict(analysis._PRIORITY),
            "colors": {k: "#%02x%02x%02x" % v for k, v in rekordbox.COLORS.items()},
            "folders": _raw_folders(),
            "you": cfg.get("you", {}), "sure_only": presets.SURE_ONLY, "habits": dict(presets.HABITS),
            "custom": os.path.exists(config.DEFAULT)}


def _raw_folders():
    """The folders as written in settings.toml (with ~), default ~/DJ Songs."""
    if os.path.exists(config.DEFAULT):
        with open(config.DEFAULT, "rb") as f:
            return tomllib.load(f).get("library", {}).get("folders", ["~/DJ Songs"])
    return ["~/DJ Songs"]


def _write(cfg):
    if os.path.exists(config.DEFAULT):
        workflow.backup([config.DEFAULT])
    config.save(cfg)
    config.load(None)


# --------------------------------------------------------------------------- files

def _token(path):
    return base64.urlsafe_b64encode(path.encode()).decode().rstrip("=")


def _untoken(tok):
    return base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4)).decode()


def _allowed_audio(p):
    roots = [norm_path(r) for r in config.library_folders(config.load(None))]
    return os.path.isfile(p) and p.lower().endswith(AUDIO) and workflow.within(p, roots)


def player(path: str) -> dict:
    """Waveform, sections and pads of one track, with your own cues as they are now."""
    p = norm_path(path)
    if not _allowed_audio(p):
        raise PermissionError("not a track in your music folders")
    h = workflow.open_history(workflow.OUT)
    d = workflow._load(os.path.join(workflow.OUT, h.page(p) + ".wave"), None)
    if not d:
        raise FileNotFoundError("not analysed yet")
    rb = _rb_track(p)
    d["audio"], d["user"] = "/audio/" + _token(p), viewer.user_cues(rb)
    js = workflow._load(os.path.join(workflow.OUT, h.page(p) + ".json"), None) or {}
    if norm_path(js.get("path") or "/") == p and (now := live_pads(js, rb, (h.settings.get(p) or {}).get("cues"))) is not None:
        d["cues"] = [{**c, "why": doubt(c, js)} for c in now]                 # what the editor shows, not what an older run wrote down
    return d


def pcm(path: str, longest: float = 15 * 60) -> bytes | None:
    """The whole song decoded (a WAV), so a pad plays the moment it is hit: no seeking in a file. By the same
    decoder the cues were found with, so they land where they were put. None: too long to keep in memory."""
    import io

    import soundfile as sf
    out = io.BytesIO()
    try:
        if sf.info(path).duration > longest:
            return None
        y, sr = sf.read(path, dtype="int16", always_2d=True)
        sf.write(out, y[:, :2], sr, format="WAV", subtype="PCM_16")
        return out.getvalue()
    except sf.LibsndfileError:
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-vn", "-t", str(int(longest) + 1),
                            "-ac", "2", "-ar", "44100", "-f", "s16le", "-"], capture_output=True, check=True).stdout
        if not r or len(r) > longest * 44100 * 4:
            return None
        import numpy as np
        sf.write(out, np.frombuffer(r, dtype="<i2").reshape(-1, 2), 44100, format="WAV", subtype="PCM_16")
        return out.getvalue()


def choose_folder():
    r = subprocess.run(["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose the folder your '
                        'DJ tracks are in")'], capture_output=True, text=True)
    p = r.stdout.strip().rstrip("/")
    if not p or not os.path.isdir(p):
        return None
    if p in ("/", os.path.expanduser("~")):
        raise ValueError("that is your whole disk: choose just the folder with your tracks")
    cfg = config.read(None)
    lib = cfg.setdefault("library", {})
    have = [f for f in lib.get("folders", []) if os.path.isdir(os.path.expanduser(f))]
    lib["folders"] = list(dict.fromkeys(have + [p]))
    _write(cfg)
    return p


def connect(xml: str, folders: list[str] | None = None) -> dict:
    """Use this export (or "live": rekordbox's own library), and these music folders (None: keep the ones there are)."""
    p = norm_path({"live": workflow.LIVE, "serato": workflow.SLIVE}.get(xml, xml))
    if workflow.is_serato(p):
        serato.refresh(p, folders if folders is not None else config.library_folders(config.load(None)))
    if workflow.is_live(p):
        rbdb.refresh(p)
        old = workflow._load(workflow.PREFS, {}).get("xml")
        if old and not workflow.is_live(old) and os.path.exists(old):
            try:
                log().info("same as the export: %d songs", rbdb.adopt(old, p))
                rbdb.refresh(p, force=True)
            except Exception:
                log().exception("comparing with the old export")
    if not finder.look_at(p):
        raise ValueError("that file is not a rekordbox export")
    if folders is not None:
        ok = [f for f in folders if os.path.isdir(f) and norm_path(f) not in ("/", norm_path(finder.HOME))]
        if not ok:
            raise ValueError("choose at least one music folder")
        cfg = config.read(None)
        cfg.setdefault("library", {})["folders"] = ok
        _write(cfg)
    prefs = workflow._load(workflow.PREFS, {})
    prefs["xml"] = p
    workflow._dump(prefs, workflow.PREFS)
    return {"ok": True}


def find() -> dict:
    now = _xml()
    out = []
    for x in finder.exports([os.path.dirname(now)] if now else []):
        out.append(dict(x, when=finder.when(x["mtime"]), now=norm_path(x["path"]) == now))
    return {"exports": out, "app": bool(finder.rekordbox_app()), "library": bool(rbdb.library()), "serato": serato.found()}


def ready() -> dict:
    """Before he imports: did a song in the file change in rekordbox since it was written? Then the file is written again without it."""
    if RUN.running:
        return {"late": 0}
    if os.path.exists(ours := os.path.join(workflow.OUT, "Arsis.xml")):      # an earlier copy may be lying in its place
        share_result(ours)
    if not workflow.is_live(workflow._load(workflow.PREFS, {}).get("xml")):
        return {"late": 0}
    try:
        n = len(workflow.late(workflow.OUT))
    except (rbdb.Unreadable, OSError) as e:
        return {"error": f"rekordbox could not be read ({e}). Don’t import yet: try again in a moment."}
    save_copy()
    return {"late": n, "started": bool(n) and RUN.start(False, None, False, presets.DEFAULT, None, "again")}


def read_library() -> dict:
    """Read rekordbox's own library, and say what is in it. Nothing is changed there."""
    try:
        rbdb.refresh(workflow.LIVE, force=True)
    except (rbdb.Unreadable, OSError) as e:
        return {"ok": False, "why": str(e)}
    except Exception:                       # whatever a version we never saw does: the export always works
        log().exception("reading the rekordbox library")
        return {"ok": False, "why": "this library looks different from the ones Arsis knows"}
    _READ["at"] = time.time()
    return {"ok": True, **rbdb.said(), "folders": finder.music_folders(workflow.LIVE)}


def read_serato() -> dict:
    """What is in Serato's library. Nothing is changed."""
    try:
        r = serato.refresh(workflow.SLIVE, [os.path.join(finder.HOME, "Music")])
    except (OSError, ValueError) as e:
        log().exception("reading the Serato library")
        return {"ok": False, "why": str(e)}
    _READ["at"] = time.time()
    return {"ok": True, **r, "folders": finder.music_folders(workflow.SLIVE)}


CHECK = check.Check()


def start_check() -> dict:
    xml = _xml()
    if not xml:
        raise ValueError("Connect your library first.")
    row = lambda p, rb: {"path": p, "title": rb.name or os.path.splitext(os.path.basename(p))[0], "artist": rb.attrs.get("Artist", "")}
    t = {p: rb for p, rb in _rb_tracks_cached(xml).items() if not re.match(r"^/(spotify|tidal|soundcloud|beatport)", p, re.I)}
    here = {p for p in t if os.path.exists(p)}
    return {"started": CHECK.start([row(p, t[p]) for p in sorted(here)], [row(p, t[p]) for p in sorted(t) if p not in here], os.path.join(workflow.OUT, "check.json"))}


def to_serato(undo: bool) -> dict:
    if RUN.running or not BUSY.acquire(timeout=5):
        raise RuntimeError("Wait for the run to finish first.")
    try:
        SENDING.update(on=True, i=0, n=0)
        return workflow.into_serato(undo=undo, progress=lambda i, n: SENDING.update(i=i, n=n))
    finally:
        SENDING["on"] = False
        _READ["at"] = time.time()
        BUSY.release()


def save_layout(pads: list) -> dict:
    good = presets.clean_pads(pads)
    if not good:
        raise ValueError("a layout needs eight pads")
    if all(p == "Free" for p in good):
        raise ValueError("every pad is free: give at least one something to do")
    cfg = config.read(None)
    if good == presets.DEFAULT_PADS:
        cfg.pop("layout", None)
    else:
        cfg["layout"] = {"pads": good}
    _write(cfg)
    return settings_json()


SHARED = os.path.join(finder.HOME, "Music", "Arsis")


COPIES = os.path.join(SHARED, "Backups")


def save_copy() -> None:
    """Before anything goes into rekordbox: how it was. Trouble here never stops a run."""
    try:
        workflow.keep_copy(workflow._load(workflow.PREFS, {}).get("xml") or "", COPIES)
    except OSError:
        log().exception("no copy of the library")


def copies() -> list[dict]:
    out = []
    for f in sorted(os.listdir(COPIES), reverse=True) if os.path.isdir(COPIES) else []:
        x = finder.look_at(os.path.join(COPIES, f)) if f.startswith(workflow.COPY) and f.endswith(".xml") else None
        if x:
            out.append({"name": f, "tracks": x["tracks"], "when": finder.when(x["mtime"])})
    return out


def go_back(name: str) -> dict:
    """Puts an earlier copy where rekordbox looks for our file. He imports it himself, like everything else."""
    if name not in {c["name"] for c in copies()}:
        raise ValueError("That copy isn’t there any more.")
    save_copy()
    import shutil
    dst = os.path.join(SHARED, "Arsis.xml")
    shutil.copyfile(os.path.join(COPIES, name), dst + ".tmp")
    os.replace(dst + ".tmp", dst)
    return {"out": dst}


def share_result(src: str) -> str:
    """rekordbox can't easily be pointed at a file in the hidden Library folder: keep a copy in Music."""
    import shutil
    try:
        os.makedirs(SHARED, exist_ok=True)
        dst = os.path.join(SHARED, os.path.basename(src))
        shutil.copyfile(src, dst + ".tmp")
        os.replace(dst + ".tmp", dst)
        return dst
    except OSError:
        log().exception("no copy in Music")
        return src


def update(d: dict) -> dict:
    """The few settings the app shows."""
    cfg = config.read(None)
    if "folders" in d:
        cfg.setdefault("library", {})["folders"] = [str(f) for f in d["folders"] if str(f).strip()]
    if "comments" in d:
        cfg["comments"] = {"write": bool(d["comments"])}
    if "grid" in d:
        cfg["grid"] = {"fix": bool(d["grid"])}
    if "memory_max" in d:
        cfg.setdefault("memory_cues", {})["max"] = max(0, min(10, int(d["memory_max"])))
    if "warn" in d:
        cfg.setdefault("memory_cues", {})["warn"] = int(d["warn"]) if int(d["warn"]) in (8, 16) else 0
    _write(cfg)
    return settings_json()


def choose_xml():
    """Native file dialog. Only looks: connect() makes the choice stick."""
    r = subprocess.run(["osascript", "-e", 'POSIX path of (choose file with prompt "Choose your rekordbox '
                        'export" of type {"public.xml", "xml"})'], capture_output=True, text=True)
    p = r.stdout.strip()
    if not p:
        return None
    if not finder.look_at(p):
        raise ValueError("that file is not a rekordbox export")
    return norm_path(p)


# --------------------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "Arsis"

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

    def _ours(self) -> bool:
        """Only this app's own window may talk to us: not a web page in a browser that guessed the port."""
        me = {f"{h}:{self.server.server_address[1]}" for h in ("127.0.0.1", "localhost")}
        o = self.headers.get("Origin")
        return self.headers.get("Host") in me and (o is None or urllib.parse.urlparse(o).netloc in me)

    def do_GET(self):
        if not self._ours():
            return self._send(403, "no", "text/plain")
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path == "/":
                with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if u.path == "/api/state":
                return self._send(200, state_json())
            if u.path == "/api/pulse":
                return self._send(200, pulse("again" in q))
            if u.path == "/api/progress":
                since = int(q.get("since", ["0"])[0])
                return self._send(200, {"events": RUN.events[since:], "n": len(RUN.events), "running": RUN.running,
                                        "summary": RUN.summary, "error": RUN.error, "kind": RUN.kind})
            if u.path == "/api/track":
                return self._send(200, track_detail(q.get("path", [""])[0]))
            if u.path == "/api/find":
                try:
                    os.makedirs(SHARED, exist_ok=True)       # the folder the guide says to save in
                except OSError:
                    log().exception("no folder in Music")
                return self._send(200, find())
            if u.path == "/api/folders":
                p = norm_path(q.get("xml", [""])[0])
                return self._send(200, {"folders": finder.music_folders(p) if finder.look_at(p) else []})
            if u.path == "/api/player":
                return self._send(200, player(q.get("path", [""])[0]))
            if u.path == "/api/library":
                return self._send(200, read_library())
            if u.path == "/api/serato":
                return self._send(200, read_serato())
            if u.path == "/api/check":
                return self._send(200, CHECK.state())
            if u.path == "/api/copies":
                return self._send(200, {"copies": copies()})
            if u.path == "/api/sending":
                return self._send(200, dict(SENDING))
            if u.path == "/api/habits":
                return self._send(200, habits_json())
            if u.path == "/api/learn":
                return self._send(200, learn_json())
            if u.path in ("/font.woff2", "/vinyl.js", "/learn.js", "/lessons.js", "/gear.js", "/room.js", "/three.js"):
                name, kind = ("mona.woff2", "font/woff2") if u.path == "/font.woff2" else (u.path[1:], "text/javascript; charset=utf-8")
                with open(os.path.join(HERE, name), "rb") as f:
                    return self._send(200, f.read(), kind)
            if u.path == "/api/lists":
                try:
                    return self._send(200, lists_json())
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path == "/api/sets":
                return self._send(200, sets.saved())
            if u.path.startswith("/audio/"):
                return self._audio(_untoken(u.path[7:]))
            if u.path.startswith("/pcm/"):
                p = _untoken(u.path[5:])
                if not _allowed_audio(p):
                    return self._send(403, "not a track in your DJ folders", "text/plain")
                w = pcm(p)
                return self._send(200, w, "audio/wav") if w else self._send(404, "too long", "text/plain")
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
        if not self._ours() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._send(403, {"error": "no"})
        u = urllib.parse.urlparse(self.path)
        try:
            d = self._body()
            if u.path == "/api/run":
                only = d.get("only") or None
                only = [only] if isinstance(only, str) else only
                ok = RUN.start(bool(d.get("dry_run")), d.get("playlist") or None, bool(d.get("all")),
                               d.get("preset") or None, only, False, d.get("among") if isinstance(d.get("among"), list) else None)
                return self._send(200 if ok else 409, {"started": ok})
            if u.path in ("/api/set/build", "/api/set/check", "/api/set/others"):
                try:
                    r = {"build": sets.build, "check": sets.check, "others": sets.others}[u.path[9:]](d, set_songs(d.get("stars")))
                    for x in [*r.get("rows", []), *r.get("others", [])]:
                        x["audio"] = "/audio/" + _token(x["path"])
                    return self._send(200, r)
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path in ("/api/set/choices", "/api/set/fit"):
                try:
                    L = set_songs()
                    if u.path.endswith("fit"):
                        return self._send(200, sets.fit(d, L))
                    sets.listen(L, lambda: RUN.running)
                    return self._send(200, sets.choices(d, L))
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path in ("/api/lists/do", "/api/lists/send"):
                try:
                    if u.path.endswith("do"):
                        return self._send(200, change_lists(d))
                    if RUN.running:
                        return self._send(200, {"started": False})
                    if workflow.xml_freshness(_xml(), [s.path for s in set_songs()], workflow.last_written(workflow.OUT)):
                        return self._send(200, {"stale": True})
                    return self._send(200, {"started": RUN.start(False, None, False, presets.DEFAULT, None, True)})
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path == "/api/set/shape":
                try:
                    return self._send(200, sets.shape(d))
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path == "/api/set/sort":
                try:
                    L = set_songs()
                    sets.listen(L, lambda: RUN.running)
                    r = sets.sort_songs(d, set_songs)
                    for x in r["songs"]:
                        x["audio"] = "/audio/" + _token(x["id"])
                    return self._send(200, r)
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            if u.path == "/api/set/ear":
                E = sets.byear.EAR
                return self._send(200, {"busy": E.busy(), "done": E.done, "total": E.total})
            if u.path == "/api/set/save":
                if RUN.running:
                    return self._send(200, {"started": False})
                L = set_songs(d.get("stars"))
                if workflow.xml_freshness(_xml(), [s.path for s in L], workflow.last_written(workflow.OUT)):
                    return self._send(200, {"stale": True})          # it could bring old cues back
                try:
                    paths, bare = sets.save(d, L)
                except licence.Refused:
                    return self._send(200, {"locked": True})
                go = bare if d.get("pads") else []
                return self._send(200, {"started": RUN.start(False, None, False, presets.DEFAULT, go or None, not go), "songs": len(paths), "bare": len(bare), "name": sets.clean(d.get("name"))})
            if u.path == "/api/set/forget":
                return self._send(200, sets.forget(str(d.get("name", ""))))
            if u.path == "/api/stop":
                RUN.stopping = True
                return self._send(200, {"ok": True})
            if u.path == "/api/note":
                log().info("sound: %s", str(d.get("t", ""))[:200])
                return self._send(200, {"ok": True})
            if u.path == "/api/settings":
                return self._send(200, update(d))
            if u.path == "/api/track":
                return self._send(200, save_track(d.get("path", ""), d.get("setting"), d.get("genre")))
            if u.path == "/api/choose-xml":
                return self._send(200, {"path": choose_xml()})
            if u.path == "/api/you":
                return self._send(200, save_you(d))
            if u.path == "/api/habits":
                return self._send(200, answer_habit(d))
            if u.path == "/api/check":
                if d.get("stop"):
                    CHECK.stop = True
                    return self._send(200, {"ok": True})
                return self._send(200, start_check())
            if u.path == "/api/lists/files":
                return self._send(200, list_files())
            if u.path == "/api/show-list":                # one of the files we just wrote, in Finder
                f = os.path.join(SHARED, "Playlists", os.path.basename(str(d.get("file") or "x")))
                if f.endswith(".m3u8") and os.path.isfile(f):
                    subprocess.run(["open", "-R", f])
                return self._send(200, {"ok": os.path.isfile(f)})
            if u.path == "/api/show-songs":
                return self._send(200, show_songs(d.get("paths") if isinstance(d.get("paths"), list) else []))
            if u.path == "/api/show":                     # a file of his library, in Finder
                p = _rb_track(d.get("path", "")) and norm_path(d["path"])
                if p:
                    subprocess.run(["open", "-R", p])
                return self._send(200, {"ok": bool(p)})
            if u.path == "/api/go-back":
                return self._send(200, go_back(str(d.get("name"))))
            if u.path == "/api/to-serato":
                return self._send(200, to_serato(bool(d.get("undo"))))
            if u.path == "/api/video":
                return self._send(200, video(d))
            if u.path == "/api/ready":
                return self._send(200, ready())
            if u.path == "/api/learnt":
                return self._send(200, learnt(d))
            if u.path == "/api/connect":
                return self._send(200, connect(d.get("xml", ""), d.get("folders")))
            if u.path == "/api/layout":
                return self._send(200, save_layout(d.get("pads")))
            if u.path == "/api/unlock":
                try:
                    return self._send(200, licence.activate(str(d.get("key", ""))))
                except licence.Refused as e:
                    return self._send(200, {"error": str(e)})
            if u.path == "/api/shop":                     # the browser, but only our own pages
                url = {"buy": licence.buy_url(), "site": licence.SHOP["site"],
                       "mail": "mailto:" + licence.SHOP["support_email"] if licence.SHOP["support_email"] else ""}.get(d.get("what"))
                if url:
                    subprocess.run(["open", url])
                return self._send(200, {"ok": bool(url)})
            if u.path == "/api/open-rekordbox":
                app = finder.rekordbox_app()
                if app:
                    subprocess.run(["open", app])
                return self._send(200, {"ok": bool(app)})
            if u.path == "/api/choose-folder":
                return self._send(200, {"path": choose_folder()})
            if u.path == "/api/open":
                cfg = config.load(None)
                target = {"dj": config.library_folders(cfg)[0],
                          "out": SHARED if os.path.isdir(SHARED) else workflow.OUT,
                          "backups": COPIES if os.path.isdir(COPIES) and not workflow.is_serato(workflow._load(workflow.PREFS, {}).get("xml")) else workflow.BACKUPS, "logs": workflow.LOG_DIR}.get(d.get("what"))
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
    ap = argparse.ArgumentParser(prog="arsis-studio")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--port-file", help="write the chosen port here (for the app)")
    ap.add_argument("--keep-alive", action="store_true", help="do not quit with the parent (development)")
    args = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    port = srv.server_address[1]
    if args.port_file:
        with open(args.port_file, "w") as f:
            f.write(str(port))
    if not args.keep_alive:
        threading.Thread(target=_watch_parent, args=(os.getppid(),), daemon=True).start()
    licence.background()
    log().info("studio %s on 127.0.0.1:%d", __version__, port)
    print(f"Arsis on http://127.0.0.1:{port}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
