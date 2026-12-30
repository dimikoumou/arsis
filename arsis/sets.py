"""Sets in the app: the library as setlist.py needs it, and saved sets.

Everything happens on this Mac. A set reaches rekordbox the way the pads do: as a playlist in Arsis.xml."""
from __future__ import annotations

import base64
import collections
import dataclasses
import functools
import os
import re
import threading
import time

import numpy as np

from . import byear, config, licence, lists, setlist, workflow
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


STARTERS = ["House", "Tech House", "Deep House", "Bass House", "Techno", "Disco", "Drum and Bass",
            "Afro House", "Melodic House", "UK Garage", "Trance"]


def sort_songs(d: dict, get) -> dict:
    """The page where he puts his songs in genres by ear. d: {"id", "genre"} to file one song, {"tags": bool} to trust rekordbox's."""
    with workflow.HIS:
        G, mine = lists.genres(), lists.chosen()
        change = False
        if isinstance(d.get("tags"), bool):
            G["tags"], change = d["tags"], True
        if d.get("id"):
            if d["id"] not in {s.path for s in get()}:
                raise ValueError("That song is not in your library any more.")
            g = lists._clean(d.get("genre"))[:40].strip()
            same = next((x for x in [*mine.values(), *STARTERS] if x and setlist.tagid(x) == setlist.tagid(g)), g)     # "tech house" is "Tech House"
            mine[d["id"]] = same
            change = True
        if change:
            lists.write_genres({**G, "songs": mine})
    S = get()
    mine = {p: g for p, g in mine.items() if g}
    byear.EAR.open(_sound_file(), workflow._load)
    used = [g for g, _ in sorted(collections.Counter(mine.values()).items(), key=lambda x: (-x[1], x[0]))]
    order, hint = byear.EAR.plan(S, mine)
    tags = sum(bool(byear.useful(s.tag)) for s in S)
    by = {s.path: s for s in S}
    return {"genres": used + [g for g in STARTERS if g not in used][:max(0, 12 - len(used))], "done": sum(p in by for p in mine),
            "songs": [{"id": p, "name": by[p].title, "by": by[p].artist, "e": by[p].energy, "bpm": round(by[p].bpm, 1), "genre": mine.get(p, ""), "hint": hint.get(p, ""),
                       "at": round(next((x["start"] for x in by[p].parts if x["label"] == "Drop"), by[p].length * .4), 2)} for p in order],
            "tags": {"on": lists.trusted({s.path: s.tag for s in S}), "n": tags, "of": len(S)}}


def songs(rb_tracks: dict, playlists: dict, stars: bool = False) -> list[setlist.Song]:
    """Every song that rekordbox knows, that is a file on this Mac, in his music folders and with a beat grid."""
    out = workflow.OUT
    stamp = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in
                  (os.path.join(out, n) for n in ("state.json", "track_settings.json", "written.json", "my_genres.json", "genres.json", "playlists.json", "sets.json")))
    roots = [norm_path(r) for r in config.library_folders(config.load(None))]
    key = (id(rb_tracks), len(rb_tracks), stamp, stars, out, tuple(roots))
    with _LOCK:
        if _CACHE.get("key") == key:
            return _CACHE["songs"]
    where: dict[str, list] = {}
    home: dict[str, list] = {}
    for x in [*lists.read(), *workflow.read_sets(out)]:
        for p in x["paths"]:
            home.setdefault(p, []).append(x["name"])
    hist = workflow.open_history(out)
    memo_f = os.path.join(out, "energy.json")
    memo = workflow._load(memo_f, {})
    before = len(memo), str(sorted((k, str(v)) for k, v in memo.items()))
    L, rows = [], []
    here = {p: rb for p, rb in rb_tracks.items() if rb.grid is not None and workflow.within(p, roots) and os.path.exists(p)}
    tag = {p: (rb.attrs.get("Genre") or "").strip() for p, rb in here.items()}
    said, own, filed = lists.genre_of(tag, hist.settings), lists.own(hist.settings), lists.filed(tag, hist.settings)
    back = lists.echoes(playlists, lists.every(filed, {}))
    for name, paths in playlists.items():
        if name not in back:
            for p in paths:
                where.setdefault(p, []).append(name)
    for p, rb in here.items():
        a = rb.attrs
        page = hist.page(p)
        js = workflow._load(os.path.join(out, page + ".json"), None) or {}
        if norm_path(js.get("path") or "/") != p or js.get("refused"):
            js = {}
        num = lambda k: int(float(a.get(k) or 0)) if re.fullmatch(r"\s*\d+(\.\d+)?\s*", a.get(k) or "") else 0
        folder = os.path.relpath(os.path.dirname(p), next(r for r in roots if workflow.within(p, [r])))
        genre = said[p]
        # " | " between the sources: "house" as a whole tag counts more than inside "tech house"
        tags = " | ".join(setlist.tagid(x) for x in [*([genre] if p in own else re.split(r"[;,/|]", genre)), *(x for x in folder.split(os.sep) if x != "."), *where.get(p, [])] if x.strip())
        s = setlist.Song(p, (rb.name or os.path.splitext(os.path.basename(p))[0]).strip(), (a.get("Artist") or "").strip(), rb.grid.bpm,
                         setlist.camelot(rb.tonality or (js.get("key") or "" if (js.get("key_margin") or 0) >= .1 else "")),
                         js.get("duration") or num("TotalTime") or 300, tags, genre, heard=bool(js.get("sections")))
        s.tag, s.own, s.filed = tag[p], p in own, filed[p]
        s.lists = [n for n in dict.fromkeys([*home.get(p, []), *where.get(p, [])]) if n and n.strip()]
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


def _sound_file() -> str:
    return os.path.join(workflow.OUT, "sound.json")


def listen(S: list, busy=lambda: False) -> None:
    byear.EAR.open(_sound_file(), workflow._load)
    os.makedirs(workflow.OUT, exist_ok=True)
    byear.EAR.start(S, workflow._dump, busy)


def by_ear(d: dict, S: list) -> list:
    """His songs, with a genre by ear on those he hasn't sorted, unless he switched that off."""
    if d.get("ear") is False or byear.EAR.file != _sound_file():
        return S
    G = byear.EAR.study(S).get("guess") or {}
    return [dataclasses.replace(s, tags=f"{s.tags} | {G[s.path]}", ear=G[s.path]) if s.path in G else s for s in S] if G else S


def _mine(f):
    @functools.wraps(f)
    def g(*a, **k):
        with workflow.HIS:
            return f(*a, **k)
    return g


def shapes() -> list[dict]:
    """The energy lines he drew and named."""
    L = workflow.his(os.path.join(workflow.OUT, "shapes.json"), [])
    return [{"id": x["id"], "name": x["name"], "curve": c, "own": True} for x in L if isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k] for k in ("id", "name")) and (c := setlist.line(x.get("curve")))]


@_mine
def shape(d: dict) -> dict:
    """Keep one ({"name", "curve"}; the same name replaces it) or forget one ({"id"})."""
    L = [{k: x[k] for k in ("id", "name", "curve")} for x in shapes()]
    if d.get("id"):
        L = [x for x in L if x["id"] != d["id"]]
    else:
        c, name = setlist.line(d.get("curve")), clean(d.get("name"))[:40].strip()
        if not c or not str(d.get("name") or "").strip():
            raise ValueError("Give it a name first.")
        L = [{"id": "own " + setlist.tagid(name), "name": name, "curve": c}] + [x for x in L if setlist.tagid(x["name"]) != setlist.tagid(name)][:39]
    os.makedirs(workflow.OUT, exist_ok=True)
    workflow._dump(L, os.path.join(workflow.OUT, "shapes.json"))
    return {"shapes": [{"id": k, "name": n, "curve": c} for k, (n, c) in setlist.SHAPES.items()] + shapes()}


def choices(d: dict, S: list) -> dict:
    """What there is to choose from: his own genres, artists, playlists, tempos and songs, with how many of each."""
    S = [s for s in by_ear(d, S) if s.bpm]
    G, A, P = {}, {}, {}
    for s in S:
        for g in dict.fromkeys(setlist.SAME.get(x, x).replace(" & ", " and ") for x in (setlist.kinds(s) + [s.ear] + [x.strip() for x in s.tags.split("|") if x.strip() in setlist.GENRES])):
            if g:
                G.setdefault(g, [])
        for i, a in enumerate(setlist.names_of(s.artist)):
            A.setdefault(a, [[], ""])[0].append(s)
            if i == 0:
                A[a][1] = A[a][1] or s.artist.strip()
        for n in s.lists:
            P.setdefault(n, []).append(s)
    for g in G:
        G[g] = [s for s in S if setlist._has(s.tags, g)]
    one = lambda name, L, **k: {"name": name, "n": len(L), "e": round(sum(s.energy for s in L) / max(1, len(L)), 3), **k}
    whole = {setlist.plain(s.artist) for s in S}
    E = byear.EAR
    st = E.learned if E.file == _sound_file() else {}
    return {"genres": sorted((one(setlist._name(g), L, id=g, ear=sum(bool(s.ear) for s in L)) for g, L in G.items() if L), key=lambda x: (-x["n"], x["name"])),
            "artists": sorted((one(n, L, id=a) for a, (L, n) in A.items() if a in whole), key=lambda x: x["name"].lower()),
            "lists": [one(n, L, id=n) for n, L in P.items()],
            "songs": sorted(({"id": s.path, "name": s.title, "by": s.artist, "e": s.energy, "bpm": round(s.bpm, 1), "key": s.key, "heard": s.path in E.mem} for s in S), key=lambda x: x["name"].lower()),
            "bpm": [round(s.bpm, 1) for s in S], "shapes": [{"id": k, "name": n, "curve": c} for k, (n, c) in setlist.SHAPES.items()] + shapes(),
            "ear": {"busy": E.busy(), "done": E.done, "total": E.total, "guessed": len(st.get("guess") or {}), "open": st.get("open", 0), "from": st.get("from", 0), "sure": st.get("sure", 0)}}


def _wish(d: dict, S: list):
    p = d.get("pick")
    if isinstance(p, dict):
        near = byear.EAR.near(str(p["like"]), S) if p.get("like") and byear.EAR.file == _sound_file() else None
        return setlist.picked(p, S, near)
    return setlist.wish(str(d.get("text") or "")[:400], S)


def fit(d: dict, S: list) -> dict:
    """How many songs the choices leave."""
    w = _wish(d, by_ear(d, S))
    return {"n": len(w.pool), "min": round(sum(setlist.on_air(s) for s in w.pool) / 60)}


def _pick(d: dict, S: list) -> list:
    by = {s.path: s for s in S}
    return [by[p] for p in d.get("paths") or [] if p in by]


def build(d: dict, S: list) -> dict:
    if not S:
        raise ValueError("There are no songs to choose from yet. Connect rekordbox first.")
    S = by_ear(d, S)
    w = _wish(d, S)
    keep = {int(k): v for k, v in (d.get("keep") or {}).items()}
    seq = setlist.build(w, S, keep, int(d.get("seed") or 0))
    if not seq:
        raise ValueError("None of your songs fit that. Try asking for less.")
    return _whole(w, seq, S)


def _whole(w, seq, S, lost=()) -> dict:
    return {"lost": [{"path": p, "title": os.path.splitext(os.path.basename(p))[0]} for p in lost], **setlist.check(w, seq), "library": len(S), "heard": sum(s.heard for s in S), "starred": sum(s.stars > 0 for s in S) >= max(4, len(S) / 2)}


def check(d: dict, S: list) -> dict:
    S = by_ear(d, S)
    w = _wish(d, S)
    have = {s.path for s in S}
    return _whole(w, _pick(d, S), S, [p for p in dict.fromkeys([*(d.get("paths") or []), *(d.get("lost") or [])]) if p not in have])


def others(d: dict, S: list) -> dict:
    S = by_ear(d, S)
    w, seq, i = _wish(d, S), _pick(d, S), int(d.get("i") or 0)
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


@_mine
def save(d: dict, S: list) -> tuple[list, list]:
    """Remember the set; returns (its paths, the ones without pads)."""
    seq, name = _pick(d, S), clean(d.get("name"))
    if not seq:
        raise ValueError("The set is empty.")
    if not may_save(name):
        raise licence.Refused("Your free set is used. A key unlocks as many as you like.")
    L = [x for x in workflow.read_sets(workflow.OUT) if x["name"].lower() != name.lower()]
    os.makedirs(workflow.OUT, exist_ok=True)
    workflow._dump([{"name": name, "text": str(d.get("text") or "")[:400], "pick": d["pick"] if isinstance(d.get("pick"), dict) else None, "paths": [s.path for s in seq], "lost": [str(p) for p in d.get("lost") or []][:200], "at": time.time()}] + L[:49],
                   os.path.join(workflow.OUT, "sets.json"))
    if not licence.licensed():
        with licence.LOCK:
            f = licence._read("free.json", {})
            f.setdefault("songs", [])
            licence._write("free.json", dict(f, set=name))
    return [s.path for s in seq], [s.path for s in seq if not s.heard]


@_mine
def forget(name: str) -> dict:
    L = [x for x in workflow.read_sets(workflow.OUT) if x["name"] != name]
    workflow._dump(L, os.path.join(workflow.OUT, "sets.json"))
    return saved()


def saved() -> dict:
    return {"sets": [{"name": x["name"], "text": x.get("text", ""), "pick": x.get("pick"), "paths": x["paths"], "lost": x.get("lost", []), "songs": len(x["paths"]),
                      "gone": sum(not os.path.exists(p) for p in [*x["paths"], *x.get("lost", [])]), "at": x.get("at", 0)} for x in workflow.read_sets(workflow.OUT)]}
