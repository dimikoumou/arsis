"""Sets in the app: the library as setlist.py needs it, and saved sets.

Everything happens on this Mac. A set reaches rekordbox the way the pads do: as a playlist in Arsis.xml."""
from __future__ import annotations

import base64
import os
import re
import threading
import time

import numpy as np

from . import config, licence, setlist, workflow
from .rekordbox import norm_path

_CACHE: dict = {}
_LOCK = threading.Lock()


def _loudness(page: str, js: dict, known: dict, path: str) -> dict:
    """How dense the loud parts are and how much of the song has the beat: from the waveform the app drew."""
    f = os.path.join(workflow.OUT, page + ".wave")
    try:
        stamp = [int(os.path.getmtime(f)), len(js.get("sections", []))]
    except OSError:
        return {}
    k = known.get(path)
    if k and k.get("stamp") == stamp:
        return k
    w = (workflow._load(f, None) or {}).get("wave") or {}
    try:
        amp = np.frombuffer(base64.b64decode(w["amp"]), np.uint8) / 255
        low = np.frombuffer(base64.b64decode(w["low"]), np.uint8) / 255
        pps = float(w["pps"])
    except (KeyError, ValueError, TypeError):
        return {}
    secs = js.get("sections", [])
    loud = [s for s in secs if s["label"] == "Drop"] or [s for s in secs if s["label"] in ("Groove", "Verse", "Vocal")] or secs
    mask = np.zeros(len(amp), bool)
    for s in loud:
        mask[int(s["start"] * pps):int(s["end"] * pps)] = True
    if not mask.any():
        mask[:] = True
    bars = sum(s["end_bar"] - s["start_bar"] for s in secs) or 1
    beat = sum(s["end_bar"] - s["start_bar"] for s in secs if s["label"] in ("Drop", "Groove", "Verse", "Vocal")) / bars
    known[path] = {"stamp": stamp, "dense": round(float(amp[mask].mean() * .8 + low[mask].mean() * .2), 4), "beat": round(beat, 3)}
    return known[path]


def songs(rb_tracks: dict, playlists: dict, stars: bool = False) -> list[setlist.Song]:
    """Every song that rekordbox knows, that is a file on this Mac, in his music folders and with a beat grid."""
    out = workflow.OUT
    stamp = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in
                  (os.path.join(out, n) for n in ("state.json", "track_settings.json", "written.json")))
    roots = [norm_path(r) for r in config.library_folders(config.load(None))]
    key = (id(rb_tracks), len(rb_tracks), stamp, stars, out, tuple(roots))
    with _LOCK:
        if _CACHE.get("key") == key:
            return _CACHE["songs"]
    where: dict[str, list] = {}
    for name, paths in playlists.items():
        for p in paths:
            where.setdefault(p, []).append(name)
    hist = workflow.open_history(out)
    memo_f = os.path.join(out, "energy.json")
    memo = workflow._load(memo_f, {})
    before = len(memo), str(sorted((k, str(v)) for k, v in memo.items()))
    L, rows = [], []
    for p, rb in rb_tracks.items():
        if rb.grid is None or not workflow.within(p, roots) or not os.path.exists(p):
            continue
        a = rb.attrs
        page = hist.page(p)
        js = workflow._load(os.path.join(out, page + ".json"), None) or {}
        if norm_path(js.get("path") or "/") != p or js.get("refused"):
            js = {}
        num = lambda k: int(float(a.get(k) or 0)) if re.fullmatch(r"\s*\d+(\.\d+)?\s*", a.get(k) or "") else 0
        folder = os.path.relpath(os.path.dirname(p), next(r for r in roots if workflow.within(p, [r])))
        genre = (a.get("Genre") or "").strip() or ((hist.settings.get(p) or {}).get("genre") or "")
        # " | " between the sources: "house" as a whole tag counts more than inside "tech house"
        tags = " | ".join(setlist.plain(x) for x in [*re.split(r"[;,/|]", genre), *(x for x in folder.split(os.sep) if x != "."), *where.get(p, [])] if x.strip())
        s = setlist.Song(p, (rb.name or os.path.splitext(os.path.basename(p))[0]).strip(), (a.get("Artist") or "").strip(), rb.grid.bpm,
                         setlist.camelot(rb.tonality or (js.get("key") or "" if (js.get("key_margin") or 0) >= .1 else "")),
                         js.get("duration") or num("TotalTime") or 300, tags, genre, heard=bool(js.get("sections")))
        s.stars, s.year, s.added = round(num("Rating") / 51), num("Year"), a.get("DateAdded") or ""
        s.beat0 = js["grid"]["downbeat"] if js.get("grid") else rb.grid.downbeat     # the one the cues were set on
        if js.get("grid") and abs(js["grid"]["bpm"] / s.bpm - 1) < .03:
            s.bpm = js["grid"]["bpm"]                     # a grid the app corrected
        s.plays = num("PlayCount") if a.get("PlayCount") else None
        s.parts = [{"label": x["label"], "start": x["start"], "end": x["end"], "bars": x["end_bar"] - x["start_bar"]} for x in js.get("sections", [])]
        for c in js.get("cues", []):
            if c.get("hot") is not None and not c.get("end"):
                s.pads[c["name"]], s.times[c["name"]] = c["hot"], c["time"]
        for m in rb.user_marks:                           # his own pads count as well
            try:
                n, t = int(m.get("Num", "-1")), float(m["Start"])
            except (KeyError, ValueError):
                continue
            if 0 <= n < 8:
                s.pads[f"his {n}"], s.times[f"his {n}"] = n, t
        s.vocals = [tuple(v[2:4]) for v in js.get("vocals", []) if len(v) >= 4]
        L.append(s)
        rows.append({"bpm": s.bpm, "tags": tags, "stars": s.stars, **(_loudness(page, js, memo, p) if js else {})})
    for s, e in zip(L, setlist.energies(rows, stars)):
        s.energy = e
    if before != (len(memo), str(sorted((k, str(v)) for k, v in memo.items()))):
        try:
            workflow._dump(memo, memo_f)
        except OSError:
            pass
    with _LOCK:
        _CACHE.update(key=key, songs=L, hold=rb_tracks)
    return L


def _pick(d: dict, S: list) -> list:
    by = {s.path: s for s in S}
    return [by[p] for p in d.get("paths") or [] if p in by]


def build(d: dict, S: list) -> dict:
    if not S:
        raise ValueError("There are no songs to choose from yet. Connect rekordbox first.")
    w = setlist.wish(str(d.get("text") or "")[:400], S)
    keep = {int(k): v for k, v in (d.get("keep") or {}).items()}
    seq = setlist.build(w, S, keep, int(d.get("seed") or 0))
    if not seq:
        raise ValueError("None of your songs fit that. Try asking for less.")
    return _whole(w, seq, S)


def _whole(w, seq, S, lost=()) -> dict:
    return {"lost": [{"path": p, "title": os.path.splitext(os.path.basename(p))[0]} for p in lost], **setlist.check(w, seq), "library": len(S), "heard": sum(s.heard for s in S), "starred": sum(s.stars > 0 for s in S) >= max(4, len(S) / 2)}


def check(d: dict, S: list) -> dict:
    w = setlist.wish(str(d.get("text") or "")[:400], S)
    have = {s.path for s in S}
    return _whole(w, _pick(d, S), S, [p for p in dict.fromkeys([*(d.get("paths") or []), *(d.get("lost") or [])]) if p not in have])


def others(d: dict, S: list) -> dict:
    w, seq, i = setlist.wish(str(d.get("text") or "")[:400], S), _pick(d, S), int(d.get("i") or 0)
    if not 0 <= i < len(seq):
        raise ValueError("That song isn’t in the set any more.")
    return {"others": setlist.others(w, seq, i)}


# --- saved sets

def clean(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\x20-\ud7ff\ue000-\ufdcf\ufdf0-\ufffd\U00010000-\U0001fffd]", "", str(name or ""))).strip()[:80] or "My set"


def may_save(name: str) -> bool:
    """Free: one set. After that a key, like the songs."""
    if licence.licensed():
        return True
    mine = licence._read("free.json", {}).get("set")
    return mine is None or mine.lower() == name.lower()


def save(d: dict, S: list) -> tuple[list, list]:
    """Remember the set; returns (its paths, the ones without pads)."""
    seq, name = _pick(d, S), clean(d.get("name"))
    if not seq:
        raise ValueError("The set is empty.")
    if not may_save(name):
        raise licence.Refused("Your free set is used. A key unlocks as many as you like.")
    L = [x for x in workflow.read_sets(workflow.OUT) if x["name"].lower() != name.lower()]
    os.makedirs(workflow.OUT, exist_ok=True)
    workflow._dump([{"name": name, "text": str(d.get("text") or "")[:400], "paths": [s.path for s in seq], "lost": [str(p) for p in d.get("lost") or []][:200], "at": time.time()}] + L[:49],
                   os.path.join(workflow.OUT, "sets.json"))
    if not licence.licensed():
        with licence.LOCK:
            f = licence._read("free.json", {})
            f.setdefault("songs", [])
            licence._write("free.json", dict(f, set=name))
    return [s.path for s in seq], [s.path for s in seq if not s.heard]


def forget(name: str) -> dict:
    L = [x for x in workflow.read_sets(workflow.OUT) if x["name"] != name]
    workflow._dump(L, os.path.join(workflow.OUT, "sets.json"))
    return saved()


def saved() -> dict:
    return {"sets": [{"name": x["name"], "text": x.get("text", ""), "paths": x["paths"], "lost": x.get("lost", []), "songs": len(x["paths"]),
                      "gone": sum(not os.path.exists(p) for p in [*x["paths"], *x.get("lost", [])]), "at": x.get("at", 0)} for x in workflow.read_sets(workflow.OUT)]}
