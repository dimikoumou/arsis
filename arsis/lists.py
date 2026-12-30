"""His playlists: one for every genre he sorted songs into, the ones he makes himself, and his sets. They live in the app
and go to rekordbox together, in one folder, so one import brings them all."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import uuid

from . import byear, setlist, workflow

FOLDER, PARTS = "Arsis playlists", {"genre": "Genres", "mine": "My playlists", "set": "Sets"}


def _f(out, name):
    return os.path.join(out or workflow.OUT, name)


# ---------------------------------------------------------------------------- genres

def genres(out=None) -> dict:
    d = workflow.his(_f(out, "my_genres.json"), {})
    if not d:
        d = workflow._load(_f(out, "genres.json"), {})            # where 1.11.0 kept them
        d = d if isinstance(d, dict) and isinstance(d.get("songs"), dict) else {}
    return d if isinstance(d, dict) else {}


def write_genres(d: dict, out=None) -> None:
    os.makedirs(out or workflow.OUT, exist_ok=True)
    workflow._dump(d, _f(out, "my_genres.json"))


def chosen(out=None) -> dict:
    """{path: genre} as he sorted them; "" where he took a genre from rekordbox away."""
    d = genres(out).get("songs")
    return {p: g for p, g in d.items() if isinstance(g, str)} if isinstance(d, dict) else {}


def trusted(tag: dict, out=None) -> bool:
    """Whether the genres in rekordbox count. They come with the download or from another program, so a library where only
    a few songs have one was never sorted by its owner: they count from three in five on, or when he says so."""
    on = genres(out).get("tags")
    if isinstance(on, bool):
        return on
    return bool(tag) and sum(bool(byear.useful(g)) for g in tag.values()) >= .6 * len(tag)


def own(settings: dict, out=None) -> dict:
    return {p: x["genre"] for p, x in settings.items() if isinstance(x, dict) and x.get("genre")} | chosen(out)


def genre_of(tag: dict, settings: dict, out=None) -> dict:
    """{path: genre} for all of `tag` ({path: what rekordbox says}): his own word first."""
    mine = own(settings, out)
    ok = trusted(tag, out)
    return {p: mine[p] if p in mine else g if ok else "" for p, g in tag.items()}


def first(g: str) -> str:
    """The genre a song is filed under, when rekordbox has several for it."""
    return next((x.strip() for x in re.split(r"[;,/|]", g or "") if byear.useful(x)), "")


# ---------------------------------------------------------------------------- his own playlists

def read(out=None) -> list[dict]:
    return [x for x in workflow.his(_f(out, "playlists.json"), []) if isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k] for k in ("id", "name"))
            and isinstance(x.get("paths"), list) and all(isinstance(p, str) for p in x["paths"])]


def _write(L, out=None) -> None:
    os.makedirs(out or workflow.OUT, exist_ok=True)
    workflow._dump(L, _f(out, "playlists.json"))


def filed(tag: dict, settings: dict, out=None) -> dict:
    """{path: the one genre it is filed under}: his own words whole, the first useful one of rekordbox's."""
    mine = own(settings, out)
    return {p: g if p in mine else first(g) for p, g in genre_of(tag, settings, out).items()}


def echoes(playlists: dict, have: list[dict]) -> set:
    """Playlists in rekordbox that are ours come back: same name, mostly the same songs. (Those still in our folder are never
    read.) They would show twice, and act as a genre he has since changed. His own "Friday" with other songs is not one."""
    ours: dict[str, list] = {}
    for x in have:
        ours.setdefault(setlist.tagid(x["name"]), []).append(set(x["paths"]))
    return {n for n, P in playlists.items() if n == "Arsis" or any(len(set(P) & S) >= .6 * max(1, min(len(set(P)), len(S))) and P for S in ours.get(setlist.tagid(n), []))}


def every(genre: dict, bpm: dict, out=None) -> list[dict]:
    """genre: filed(). [{"kind", "id", "name", "paths"}]: genres with the most songs first, then his own, then his sets."""
    G: dict[str, list] = {}
    for p, g in genre.items():
        if g:
            G.setdefault(setlist.tagid(g), []).append((g, p))
    L = [{"kind": "genre", "id": k, "name": max({n for n, _ in x}, key=[n for n, _ in x].count), "paths": [p for _, p in sorted(x, key=lambda y: (bpm.get(y[1], 0), y[1]))]}
         for k, x in sorted(G.items(), key=lambda y: (-len(y[1]), y[0]))]
    L += [{"kind": "mine", "id": x["id"], "name": x["name"], "paths": x["paths"]} for x in read(out)]
    return L + [{"kind": "set", "id": x["name"], "name": x["name"], "paths": x["paths"]} for x in workflow.read_sets(out or workflow.OUT)]


def tree(L: list[dict], fine) -> dict | None:
    """The folder for rekordbox. No two on the same level may have the same name there."""
    top = {}
    for x in L:
        P = [p for p in x["paths"] if fine(p)]
        if not P:
            continue
        d, name, n = top.setdefault(PARTS[x["kind"]], {}), x["name"], 2
        while name.lower() in {k.lower() for k in d}:
            name, n = f"{x['name']} {n}", n + 1
        d[name] = {"name": name, "tracks": P, "folders": {}}
    return {"name": FOLDER, "tracks": [], "folders": {k: {"name": k, "tracks": [], "folders": v} for k, v in top.items()}} if top else None


def files(t: dict | None, folder: str) -> list[dict]:
    """Each playlist as a file of its own (m3u8), which rekordbox takes in with File, Import, Import Playlist: nothing to set
    up first. Only files we wrote ourselves are ever replaced or taken away."""
    os.makedirs(folder, exist_ok=True)
    book = os.path.join(folder, ".arsis.json")
    old = [f for f in workflow._load(book, []) if isinstance(f, str) and os.path.basename(f) == f]
    out, used = [], {f.lower() for f in os.listdir(folder)} - {f.lower() for f in old}
    for part, d in ((t or {}).get("folders") or {}).items():
        for name, x in d["folders"].items():
            safe, n = re.sub(r'[/:\\\0-\x1f]+', " ", name).strip(" .")[:80] or "Playlist", 2
            f = safe
            while (f + ".m3u8").lower() in used:
                f, n = f"{safe} {n}", n + 1
            used.add((f + ".m3u8").lower())
            p = os.path.join(folder, f + ".m3u8")
            with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as h:
                h.write("#EXTM3U\n" + "".join(q + "\n" for q in x["tracks"]))
            os.replace(p + ".tmp", p)
            out.append({"name": name, "part": part, "file": p, "paths": x["tracks"]})
    for f in set(old) - {os.path.basename(x["file"]) for x in out}:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass
    workflow._dump([os.path.basename(x["file"]) for x in out], book)
    return out


def sign(t: dict | None) -> str:
    """Changes when the playlists do: tells whether rekordbox's file has the latest."""
    if not t:
        return ""
    # the order inside a genre is only by tempo, which the app may have corrected since
    rows = sorted([k, n, sorted(v["tracks"]) if k == PARTS["genre"] else v["tracks"]] for k, f in t["folders"].items() for n, v in f["folders"].items())
    return hashlib.sha1(json.dumps(rows).encode()).hexdigest()[:12]


# ---------------------------------------------------------------------------- changing them

def _clean(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\x20-\ud7ff\ue000-\ufdcf\ufdf0-\ufffd\U00010000-\U0001fffd]", " ", str(s or "")).replace("|", "/")).strip()[:80]


def do(d: dict, have: list[dict], known: set) -> dict:
    """One change, with workflow.HIS held since `have` was read: d = {"do", "kind", "id", "paths", "name", "to"}. have: every() as it is now; known: songs in his library.
    Returns {"id"} of the playlist it is about."""
    kind, act = d.get("kind"), d.get("do")
    P = [p for p in dict.fromkeys(str(p) for p in d.get("paths") or []) if p in known][:5000]
    name = _clean(d.get("name"))
    if act == "new":
        L = read()
        base, n = name or "New playlist", 2
        name = base
        while name.lower() in {x["name"].lower() for x in L}:
            name, n = f"{base} {n}", n + 1
        x = {"id": uuid.uuid4().hex[:10], "name": name, "paths": P, "at": time.time()}
        _write([x] + L)
        return {"id": x["id"]}
    cur = next((x for x in have if x["kind"] == kind and x["id"] == d.get("id")), None)
    if kind == "genre":
        G = genres()
        songs = dict(chosen())
        if act == "add" and (cur or name):
            songs |= {p: cur["name"] if cur else name for p in P}
        elif cur is None:
            raise ValueError("That genre is gone.")
        elif act in ("remove", "delete"):
            songs |= {p: "" for p in (cur["paths"] if act == "delete" else P) if p in cur["paths"]}
        elif act == "rename" and name:
            into = next((x["name"] for x in have if x["kind"] == "genre" and x["id"] == setlist.tagid(name) != cur["id"]), name)
            songs |= {p: into for p in cur["paths"]}
        else:
            raise ValueError("Nothing to change.")
        write_genres({**G, "songs": songs})
        return {"id": setlist.tagid(name) if act == "rename" else cur["id"] if cur else setlist.tagid(name)}
    if cur is None or kind not in ("mine", "set"):
        raise ValueError("That playlist is gone.")
    L = read() if kind == "mine" else workflow.read_sets(workflow.OUT)
    key = "id" if kind == "mine" else "name"
    x = next(x for x in L if x[key] == cur["id"])
    if act == "add":
        x["paths"] = x["paths"] + [p for p in P if p not in x["paths"]]
    elif act == "remove":
        x["paths"] = [p for p in x["paths"] if p not in P]
    elif act == "move":                                # one song to another place in the order
        if len(P) == 1 and P[0] in x["paths"]:
            rest = [p for p in x["paths"] if p != P[0]]
            to = str(d.get("to") or "")
            i = rest.index(to) if to in rest else len(rest)
            x["paths"] = rest[:i] + P + rest[i:]
    elif act == "rename" and name:
        if any(y is not x and y["name"].lower() == name.lower() for y in L):
            raise ValueError("You already have one called that.")
        x["name"] = name
    elif act == "delete":
        L.remove(x)
    else:
        raise ValueError("Nothing to change.")
    _write(L) if kind == "mine" else workflow._dump(L, _f(None, "sets.json"))
    return {"id": x[key]}
