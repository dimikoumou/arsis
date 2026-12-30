"""The files side of the library (Feedback round 3, items 9 and 10): which audio is which, wherever it lives.

- audio_id: a fingerprint of the audio itself (tags, file name and folder don't matter).
- History: everything Arsis remembers per track (state, ledger, settings, player pages, cached
  stems) follows a file that was moved or renamed.
- Sort: _Inbox -> genre folders. Always a plan first; only confirmed rows move; nothing is overwritten;
  every move is logged BEFORE it happens and the last sort can be undone.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from . import genre as G
from .rekordbox import norm_path

FILES = ("state.json", "ledger.json", "track_settings.json", "pages.json")   # all keyed by file path


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except ValueError as e:
        raise RuntimeError(f"{path} is damaged: restore the newest copy from the backups folder") from e


_OWNERS: dict = {}


def _owner(f: str) -> str:
    """Whose result this file holds, read once per change ("" = nobody's)."""
    try:
        s = os.stat(f)
    except OSError:
        return ""
    k = (s.st_mtime_ns, s.st_size)
    if (_OWNERS.get(f) or (0,))[0] != k:
        js = load(f, None)
        _OWNERS[f] = (k, norm_path(js["path"]) if isinstance(js, dict) and js.get("path") else "")
    return _OWNERS[f][1]


def dump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def audio_id(path: str) -> str:
    """MD5 of the audio packets only: rekordbox or a tag editor changing the tags keeps the id."""
    try:
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-map", "0:a:0", "-c", "copy",
                            "-f", "md5", "-"], capture_output=True, text=True, timeout=300)
        if r.returncode == 0 and r.stdout.startswith("MD5="):
            return r.stdout.strip()[4:]
    except Exception:
        pass
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return "file-" + h.hexdigest()


class History:
    """Per-track memory in out_dir, loaded once per use. sync() makes it follow moved files."""

    def __init__(self, out_dir: str):
        self._stems = ({}, set())
        self.out = out_dir
        p = lambda n: os.path.join(out_dir, n)
        self.ids = load(p("ids.json"), {})                 # path -> {"id", "size", "mtime"}; gone files stay
        self.state, self.ledger = load(p("state.json"), {}), load(p("ledger.json"), {})
        self.settings, self.pages = load(p("track_settings.json"), {}), load(p("pages.json"), {})
        self.moves: list[tuple[str, str]] = []
        self.dirty = False                                 # new ids worth saving

    def save(self):
        os.makedirs(self.out, exist_ok=True)
        for n, d in (("ids.json", self.ids), ("state.json", self.state), ("ledger.json", self.ledger),
                     ("track_settings.json", self.settings), ("pages.json", self.pages)):
            f = os.path.join(self.out, n)
            if d or os.path.exists(f):
                dump(d, f)

    def unknown(self, files: list[str]) -> int:
        """How many files have no up-to-date id yet."""
        n = 0
        for p in files:
            try:
                st = os.stat(p)
            except OSError:
                continue
            k = self.ids.get(p)
            n += not k or k["size"] != st.st_size or k["mtime"] != int(st.st_mtime)
        return n

    def identify(self, files: list[str]) -> None:
        """Make sure every file has an up-to-date id (cached by size + mtime)."""
        todo = []
        for p in files:
            try:
                st = os.stat(p)
            except OSError:
                continue
            k = self.ids.get(p)
            if not k or k["size"] != st.st_size or k["mtime"] != int(st.st_mtime):
                todo.append((p, st))
        if todo:
            with ThreadPoolExecutor(8) as ex:
                for (p, st), i in zip(todo, ex.map(lambda x: audio_id(x[0]), todo)):
                    self.ids[p] = {"id": i, "size": st.st_size, "mtime": int(st.st_mtime)}
            self.dirty = True

    def keys(self) -> set:
        return set(self.state) | set(self.ledger) | set(self.settings) | set(self.pages)

    def sync(self, files: list[str], sizes: dict | None = None) -> list[tuple[str, str]]:
        """files: the audio files that exist now. History of a file that is gone goes to the same audio at
        its new place. sizes: rekordbox's file size per (old) path, for files moved before they had an id."""
        # on a big new library only the files whose history could have moved matter; the rest get their id later
        gone = any(os.path.isabs(o) and not os.path.exists(o) for o in self.keys())
        if gone or self.unknown(files) <= 200:
            self.identify(files)
        by_id: dict[str, list] = {}
        for p in files:
            if p in self.ids:
                by_id.setdefault(self.ids[p]["id"], []).append(p)
        done = []
        for old in sorted(self.keys()):
            if not os.path.isabs(old) or os.path.exists(old):
                continue
            new = self._find(old, files, by_id, sizes or {})
            if new and new not in self.state and new not in self.ledger:
                self.rename(old, new)
                done.append((old, new))
        self.moves += done
        return done

    def _find(self, old, files, by_id, sizes):
        base = os.path.basename(old)
        k = self.ids.get(old)
        if k:
            c = by_id.get(k["id"], [])
        else:
            c = [p for p in files if os.path.basename(p) == base and
                 (not sizes.get(old) or os.path.getsize(p) == sizes[old])]
            if len(c) > 1:
                return None
        return next((p for p in c if os.path.basename(p) == base), c[0] if c else None)

    def locate(self, old: str, files: list[str], size: int = 0) -> str | None:
        """Where the audio of a missing file is now, if it is in `files`."""
        by_id: dict[str, list] = {}
        for p in files:
            if p in self.ids:
                by_id.setdefault(self.ids[p]["id"], []).append(p)
        return self._find(old, files, by_id, {old: size})

    def rename(self, old: str, new: str) -> None:
        for d in (self.state, self.ledger, self.settings, self.pages):
            if old in d:
                d[new] = d.pop(old)
        if old in self.ids and new not in self.ids:
            self.ids[new] = dict(self.ids[old])
        page = self.pages.get(new) or os.path.splitext(os.path.basename(old))[0]
        f = os.path.join(self.out, page + ".json")
        try:
            js = load(f, None)
        except RuntimeError:
            js = None
        if isinstance(js, dict) and norm_path(js.get("path", "")) == old:
            js["path"] = new
            dump(js, f)
            self.pages[new] = page

    def page(self, path: str) -> str:
        """Base name of the track's result files in out/. Same file name in two folders: two pages."""
        if path in self.pages:
            return self.pages[path]
        stem = os.path.splitext(os.path.basename(path))[0]
        owner = _owner(os.path.join(self.out, stem + ".json")) or path
        if len(self._stems[0]) != len(self.pages):
            self._stems = (dict(self.pages), set(self.pages.values()))
        if stem in self._stems[1] or (owner != path and os.path.exists(owner)):
            stem += "-" + hashlib.sha1(path.encode()).hexdigest()[:6]
        self.pages[path] = stem
        self._stems[0][path] = stem
        self._stems[1].add(stem)
        return stem


# --------------------------------------------------------------------------- genre guesses, cached per audio

def guesses(out_dir: str, hist: History, files: list[str], say=None) -> dict[str, dict]:
    """{path: judged guess}, computed once per audio file (~1.5 s each) and kept in out/genres.json."""
    f = os.path.join(out_dir, "genres.json")
    known = load(f, {})
    hist.identify(files)
    out, new = {}, False
    for i, p in enumerate(files):
        k = hist.ids.get(p, {}).get("id")
        if k is None:
            continue
        if k not in known and G.available():
            if say:
                say(i, p)
            try:
                known[k] = G.styles(p)
            except Exception:
                known[k] = {}
            new = True
        if k in known:
            out[p] = G.judge(known[k])
    if new:
        os.makedirs(out_dir, exist_ok=True)
        dump(known, f)
    return out


# --------------------------------------------------------------------------- sort

def log_path(out_dir):
    return os.path.join(out_dir, "sort_log.json")


def sort_plan(root: str, files: list[str], rb_tracks: dict, guess: dict, settings: dict, folders, merges) -> list[dict]:
    """What Sort would do. Inbox files come first and are pre-selected; files lying loose in the DJ folder
    are offered but not selected. Files already in a folder are left alone. Moves nothing."""
    root = norm_path(root)
    inbox = os.path.join(root, G.INBOX)
    rows = []
    for p in files:
        in_box = p.startswith(inbox + "/")
        if not in_box and os.path.dirname(p) != root:
            continue
        rb = rb_tracks.get(p)
        mine = (settings.get(p) or {}).get("genre", "")
        tag = (rb.attrs.get("Genre", "") if rb is not None else "").strip() or G.file_genre(p)
        g = guess.get(p) or {"genre": "", "confident": False, "score": 0, "why": "no guess"}
        name, src = (mine, "yours") if mine else (tag, "tag") if tag else (g["genre"], "audio")
        sure = bool(mine or tag or g["confident"])
        folder = (G.folder_for(name, folders, merges) or (G.OTHER if G.OTHER in folders else G.UNSORTED)) \
            if sure and name else G.UNSORTED
        rows.append(dict(path=p, name=os.path.basename(p), inbox=in_box, genre=name, source=src, sure=sure,
                         why=g["why"] if src == "audio" else "", folder=folder, in_rekordbox=rb is not None))
    return sorted(rows, key=lambda r: (not r["inbox"], r["name"].lower()))


def _free(path: str) -> str:
    stem, ext = os.path.splitext(path)
    k, out = 1, path
    while os.path.lexists(out):
        k += 1
        out = f"{stem} ({k}){ext}"
    return out


def _move(src: str, dst: str) -> str:
    """Move without ever replacing a file, also if one appears at the last moment. Returns the real target."""
    while True:
        dst = _free(dst)
        try:
            os.link(src, dst)              # fails if dst exists: atomic
        except FileExistsError:
            continue
        except OSError:                    # a disk without hard links
            os.rename(src, dst)
            return dst
        os.unlink(src)
        return dst


def sort_apply(root: str, rows: list[dict], plan: list[dict], out_dir: str, hist: History, folders) -> dict:
    """Move the confirmed rows [{"path", "folder"}]. Only files of the shown plan, only to the user's folders."""
    root = norm_path(root)
    known = {r["path"]: r for r in plan}
    allowed = set(folders) | {G.UNSORTED}
    for r in rows:
        if r["path"] not in known or r["folder"] not in allowed or "/" in r["folder"] or r["folder"].startswith("."):
            raise ValueError(f"not in the preview: {r.get('path')} -> {r.get('folder')}")
    hist.identify([r["path"] for r in rows])
    batches = load(log_path(out_dir), [])
    batch = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "moves": [], "made": [], "undone": False}
    batches.append(batch)
    os.makedirs(out_dir, exist_ok=True)
    failed = []
    for r in rows:
        src = r["path"]
        if not os.path.isfile(src):
            failed.append((src, "file is gone"))
            continue
        d = os.path.join(root, r["folder"])
        if not os.path.isdir(d):
            os.makedirs(d)
            batch["made"].append(d)
        m = {"from": src, "to": _free(os.path.join(d, os.path.basename(src))), "done": False,
             "id": hist.ids.get(src, {}).get("id")}
        batch["moves"].append(m)
        dump(batches, log_path(out_dir))              # the log knows the move before it happens
        try:
            m["to"] = _move(src, m["to"])
        except OSError as e:
            batch["moves"].remove(m)
            failed.append((src, str(e)))
            continue
        m["done"] = True
        dump(batches, log_path(out_dir))
        new = unicodedata.normalize("NFC", m["to"])
        hist.rename(src, new)
        plan_row = known[src]
        if r["folder"] not in (G.UNSORTED, G.OTHER) and plan_row["source"] != "tag":
            hist.settings.setdefault(new, {})["genre"] = r["folder"]     # confirmed by the user
    if not batch["moves"]:
        batches.remove(batch)
    dump(batches, log_path(out_dir))
    hist.save()
    return {"moved": [(m["from"], m["to"]) for m in batch["moves"]], "failed": failed}


def last_sort(out_dir: str) -> dict | None:
    return next((b for b in reversed(load(log_path(out_dir), [])) if not b["undone"] and b["moves"]), None)


def sort_undo(out_dir: str, hist: History) -> dict:
    """Put the files of the last sort back where they were (as "name (2)" if that place is taken)."""
    batches = load(log_path(out_dir), [])
    b = next((b for b in reversed(batches) if not b["undone"] and b["moves"]), None)
    if b is None:
        return {"moved": [], "failed": []}
    back, failed = [], []
    for m in reversed(b["moves"]):
        if not os.path.isfile(m["to"]):
            if not os.path.isfile(m["from"]):
                failed.append((m["to"], "file is not there any more"))
            continue
        os.makedirs(os.path.dirname(m["from"]), exist_ok=True)
        dst = _move(m["to"], m["from"])
        src = unicodedata.normalize("NFC", m["to"])
        hist.rename(src, unicodedata.normalize("NFC", dst))
        s = hist.settings.get(unicodedata.normalize("NFC", dst))
        if s and s.get("genre") == os.path.basename(os.path.dirname(m["to"])):
            s.pop("genre")
            if not s:
                hist.settings.pop(unicodedata.normalize("NFC", dst))
        back.append((m["to"], dst))
    for d in b["made"]:
        try:
            os.rmdir(d)                               # only if empty
        except OSError:
            pass
    b["undone"] = True
    dump(batches, log_path(out_dir))
    hist.save()
    return {"moved": back, "failed": failed}


# --------------------------------------------------------------------------- playlists that follow the folders

def folder_tree(root: str, files: list[str], in_rekordbox) -> dict | None:
    """{"name", "tracks": [paths], "folders": [...]} for the subfolders of root; the inbox, files loose in
    root and files rekordbox does not know (at this place) are left out. None when there is nothing."""
    root = norm_path(root)
    top = {"name": os.path.basename(root), "tracks": [], "folders": {}}
    for p in sorted(files, key=lambda x: x.lower()):
        rel = os.path.relpath(p, root).split(os.sep)
        if rel[0] in ("..", G.INBOX) or len(rel) < 2 or not in_rekordbox(p):
            continue
        node = top
        for part in rel[:-1]:
            node = node["folders"].setdefault(part, {"name": part, "tracks": [], "folders": {}})
        node["tracks"].append(p)
    return top if top["folders"] else None
