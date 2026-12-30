"""Serato: reading a library, and putting hot cues where Serato keeps them.

rekordbox has one database; Serato writes hot cues and beat grids inside the song file itself, in a few small fields next to
the title and artist. So Arsis writes there too, and only there: the sound is never touched. Every file is made anew next to
the old one, compared with it, and only then takes its place. What the fields held before is kept, and can be put back.
The library is turned into the same xml rbdb.py makes, so the rest of Arsis doesn't need to know which program it's for.
Field layouts: https://github.com/Holzhaus/serato-tags (documentation only, no code taken over)."""
from __future__ import annotations

import base64
import binascii
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

from . import rbdb
from .files import AUDIO

HOME = os.path.expanduser("~")
M2, M1, GRID, AUTO = "Serato Markers2", "Serato Markers_", "Serato BeatGrid", "Serato Autotags"
VORBIS = {"SERATO_MARKERS_V2": M2, "SERATO_BEATGRID": GRID, "SERATO_AUTOGAIN": AUTO}
ATOMS = {"markersv2": M2, "markers": M1, "beatgrid": GRID, "autgain": AUTO}
KINDS = (".mp3", ".aif", ".aiff", ".flac", ".m4a")
_LOCK = threading.Lock()


class Cannot(Exception):
    """This file is left alone; the text says why."""


# ---------- the fields ----------
def _un64(b: bytes) -> bytes:
    b = re.sub(rb"[^A-Za-z0-9+/]", b"", b)
    b = b[:-1] + b"AA" if len(b) % 4 == 1 else b                    # Serato sometimes leaves one letter too many
    return base64.b64decode(b + b"=" * (-len(b) % 4))


def _64(b: bytes) -> bytes:
    s = base64.b64encode(b).rstrip(b"=")
    return b"\n".join(s[i:i + 72] for i in range(0, len(s), 72))


def entries(m2: bytes | None) -> list[tuple[str, bytes]]:
    if not m2 or m2[:2] != b"\x01\x01":
        return []
    d, out, i = _un64(m2[2:].split(b"\0")[0]), [], 2
    while i < len(d) and d[i]:
        j = d.index(b"\0", i)
        n = struct.unpack(">I", d[j + 1:j + 5])[0]
        if j + 5 + n > len(d):
            raise ValueError("cut off")
        out.append((d[i:j].decode("latin-1"), d[j + 5:j + 5 + n]))
        i = j + 5 + n
    return out


def cues(m2: bytes | None) -> list[dict]:
    out = []
    for k, d in entries(m2):
        if k == "CUE" and len(d) >= 13:
            out.append({"num": d[1], "ms": struct.unpack(">I", d[2:6])[0], "rgb": tuple(d[7:10]), "name": d[12:].split(b"\0")[0].decode("utf-8", "replace")})
    return sorted(out, key=lambda c: c["num"])


def _cue(c: dict) -> tuple[str, bytes]:
    name = c["name"].encode()[:50].decode("utf-8", "ignore").encode()
    return "CUE", struct.pack(">BBIB3sH", 0, c["num"], c["ms"], 0, bytes(c["rgb"]), 0) + name + b"\0"


def with_cues(m2: bytes | None, new: list[dict]) -> bytes:
    """The same field with other hot cues. Loops, flips, the song's colour and the grid lock stay as they are."""
    old = entries(m2)
    rest = [e for e in old if e[0] != "CUE"] or [("COLOR", b"\0\xff\xff\xff"), ("BPMLOCK", b"\0")]
    at = next((i for i, e in enumerate(rest) if e[0] != "COLOR"), len(rest))
    rest[at:at] = [_cue(c) for c in sorted(new, key=lambda c: c["num"])]
    body = b"\x01\x01" + b"".join(k.encode("latin-1") + b"\0" + struct.pack(">I", len(d)) + d for k, d in rest) + b"\0"
    return (b"\x01\x01" + _64(body)).ljust(470, b"\0")


def _s32(b: bytes) -> bytes:
    a, b_, c = b
    return bytes((a >> 5, (b_ >> 6 | a << 2) & 127, (c >> 7 | b_ << 1) & 127, c & 127))


def with_cues_old(m1: bytes | None, new: list[dict], mp4: bool) -> bytes | None:
    """The older field with the first five. Serato believes it over the new one, so the two must agree."""
    size, none = (19, b"\xff" * 4) if mp4 else (22, b"\x7f" * 4)
    if m1 is None and not mp4:
        return None
    if m1 is None:
        blank = lambda kind: none * 2 + b"\0\xff\xff\xff\xff\0" + b"\0\0\0" + bytes((kind, 0))
        m1 = b"\x02\x05" + struct.pack(">I", 14) + blank(0) * 5 + blank(3) * 9 + b"\0\xff\xff\xff"
    if m1[:6] != b"\x02\x05\0\0\0\x0e" or len(m1) < 6 + 14 * size:
        raise Cannot("its older Serato field looks different from what Arsis knows")
    out, by = bytearray(m1), {c["num"]: c for c in new}
    for i in range(5):
        c, p = by.get(i), 6 + i * size
        if mp4:
            e = (struct.pack(">I", c["ms"]) + none + b"\0\xff\xff\xff\xff\0" + bytes(c["rgb"]) if c else none * 2 + b"\0\xff\xff\xff\xff\0" + b"\0\0\0") + bytes((1 if c else 0, 0))
        else:
            ms = _s32(struct.pack(">I", c["ms"])[1:]) if c else none
            e = (b"\0" if c else b"\x7f") + ms + b"\x7f" * 5 + b"\0" + b"\x7f" * 5 + (_s32(bytes(c["rgb"])) if c else b"\0" * 4) + bytes((1 if c else 0, 0))
        out[p:p + size] = e
    return bytes(out)


def grid(b: bytes | None) -> list[tuple[float, float, int]]:
    """[(second, bpm, beats since the first line)]"""
    if not b or b[:2] != b"\x01\0" or len(b) < 14:
        return []
    n, out, beat = struct.unpack(">I", b[2:6])[0], [], 0
    if not n or len(b) < 6 + 8 * n:
        return []
    rows = [b[6 + 8 * i:14 + 8 * i] for i in range(n)]
    pos = [struct.unpack(">f", r[:4])[0] for r in rows]
    for i, r in enumerate(rows):
        k = struct.unpack(">I", r[4:])[0]
        bpm = struct.unpack(">f", r[4:])[0] if i == n - 1 else 60 * k / max(.001, pos[i + 1] - pos[i])
        out.append((pos[i], bpm, beat))
        beat += k if i < n - 1 else 0
    return out if all(20 < x[1] < 400 for x in out) else []


# ---------- where each kind of file keeps them ----------
def _sync(b: bytes) -> int:
    return b[0] << 21 | b[1] << 14 | b[2] << 7 | b[3]


def _unsync(n: int) -> bytes:
    return bytes((n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127))


def _id3(d: bytes) -> tuple[int, int, list[tuple[bytes, bytes]]]:
    """(version, length of the whole tag, [(id, the frame with its header)])"""
    if d[:3] != b"ID3":
        raise Cannot("it has no tags yet: open it in Serato once")
    v, flags, n = d[3], d[5], _sync(d[6:10])
    if v not in (3, 4) or flags & 0xC0:
        raise Cannot("its tags are of an unusual kind")
    if len(d) < 10 + n:
        raise Cannot("its tags are cut off")
    i, end, out = 10, 10 + n, []
    while i + 10 <= end and d[i]:
        k = d[i:i + 4]
        size = _sync(d[i + 4:i + 8]) if v == 4 else struct.unpack(">I", d[i + 4:i + 8])[0]
        if not re.match(rb"^[A-Z0-9]{4}$", k) or i + 10 + size > end or (v == 4 and max(d[i + 4:i + 8]) > 127):
            raise Cannot("its tags can’t be read safely")
        out.append((k, d[i:i + 10 + size]))
        i += 10 + size
    if d[i:end].strip(b"\0"):
        raise Cannot("its tags can’t be read safely")
    return v, 10 + n + (10 if flags & 16 else 0), out


def _geob(f: bytes) -> tuple[str, bytes] | None:
    if f[:4] != b"GEOB":
        return None
    if f[9]:
        if b"Serato" in f or "Serato".encode("utf-16-le") in f:
            raise Cannot("its Serato fields are packed in an unusual way")
        return None
    b, enc = f[11:], f[10]
    mime, b = b.split(b"\0", 1)
    if enc in (1, 2):                                               # written by another program: two bytes a letter

        def cut(x):
            i = next((i for i in range(0, len(x) - 1, 2) if x[i:i + 2] == b"\0\0"), len(x))
            return x[:i], x[i + 2:]
        _, b = cut(b)
        desc, data = cut(b)
        return desc.decode("utf-16-be" if enc == 2 else "utf-16", "replace"), data
    name, desc, data = b.split(b"\0", 2)
    return desc.decode("latin-1"), data


def _frame(v: int, name: str, data: bytes) -> bytes:
    b = b"\0application/octet-stream\0\0" + name.encode() + b"\0" + data
    return b"GEOB" + (_unsync(len(b)) if v == 4 else struct.pack(">I", len(b))) + b"\0\0" + b


def _id3_put(d: bytes, new: dict) -> bytes:
    v, n, frames = _id3(d)
    if d[5] & 16:
        raise Cannot("its tags are of an unusual kind")
    keep = [f for _, f in frames if (_geob(f) or ("",))[0] not in new]
    body = b"".join(keep) + b"".join(_frame(v, k, x) for k, x in new.items() if x is not None)
    room = n - 10 if len(body) <= n - 10 else len(body) + 4096
    return d[:5] + b"\0" + _unsync(room) + body.ljust(room, b"\0")


def _chunks(d: bytes) -> list[tuple[bytes, int, int]]:
    if d[:4] != b"FORM" or d[8:12] not in (b"AIFF", b"AIFC"):
        raise Cannot("it isn’t really an AIFF file")
    i, out = 12, []
    while i + 8 <= len(d):
        n = struct.unpack(">I", d[i + 4:i + 8])[0]
        if not re.match(rb"^[ -~]{4}$", d[i:i + 4]) or i + 8 + n > len(d):
            raise Cannot("it isn’t a clean AIFF file")
        out.append((d[i:i + 4], i + 8, n))
        i += 8 + n + n % 2
    if d[i:].strip(b"\0"):
        raise Cannot("it isn’t a clean AIFF file")
    return out


def _blocks(d: bytes) -> tuple[list[tuple[int, bytes]], int]:
    if d[:4] != b"fLaC":
        raise Cannot("it isn’t a plain FLAC file")
    i, out = 4, []
    while True:
        h, n = d[i], int.from_bytes(d[i + 1:i + 4], "big")
        out.append((h & 127, d[i + 4:i + 4 + n]))
        i += 4 + n
        if h & 128:
            return out, i


def _comments(b: bytes) -> tuple[bytes, list[bytes]]:
    n = struct.unpack("<I", b[:4])[0]
    vendor, i, out = b[4:4 + n], 8 + n, []
    for _ in range(struct.unpack("<I", b[4 + n:8 + n])[0]):
        k = struct.unpack("<I", b[i:i + 4])[0]
        out.append(b[i + 4:i + 4 + k])
        i += 4 + k
    return vendor, out


def _wrap(name: str, data: bytes) -> bytes:
    return _64(b"application/octet-stream\0\0" + name.encode() + b"\0" + data)


def _unwrap(b: bytes) -> bytes | None:
    try:
        x = _un64(b).split(b"\0", 3)
        return x[3] if len(x) == 4 and x[0] == b"application/octet-stream" else None
    except (binascii.Error, ValueError):
        return None


def _atoms(d: bytes, i: int, end: int) -> list[tuple[bytes, int, int, int]]:
    """[(name, start, start of what's inside, end)]"""
    out = []
    while i + 8 <= end:
        n, k, h = struct.unpack(">I", d[i:i + 4])[0], d[i + 4:i + 8], 8
        if n == 1:
            n, h = struct.unpack(">Q", d[i + 8:i + 16])[0], 16
        n = n or end - i
        if n < h or i + n > end:
            raise Cannot("its tags can’t be read safely")
        out.append((k, i, i + h, i + n))
        i += n
    return out


def _ilst(d: bytes):
    """The way down to the tags in an m4a: [moov, udta, meta, ilst], each (name, start, inside, end)."""
    way, at, end = [], 0, len(d)
    for k in (b"moov", b"udta", b"meta", b"ilst"):
        a = next((x for x in _atoms(d, at, end) if x[0] == k), None)
        if a is None:
            raise Cannot("it has no tags yet: open it in Serato once")
        way.append(a)
        at, end = a[2] + (4 if k == b"meta" else 0), a[3]
    return way


def _free(d: bytes, a) -> tuple[str, bytes] | None:
    if a[0] != b"----":
        return None
    p = {k: d[i + 4:e] for k, _, i, e in _atoms(d, a[2], a[3])}
    return (p.get(b"name", b"").decode("latin-1"), p.get(b"data", b"    ")[4:]) if p.get(b"mean") == b"com.serato.dj" else None


def _fields(d: bytes, ext: str) -> dict[str, bytes]:
    out = {}
    if ext in (".aif", ".aiff"):
        c = next((x for x in _chunks(d) if x[0] == b"ID3 "), None)
        if not c:
            return {}
        d, ext = d[c[1]:c[1] + c[2]], ".mp3"
    if ext == ".mp3":
        for _, f in _id3(d)[2]:
            if (g := _geob(f)) and g[0].startswith("Serato"):
                out[g[0]] = g[1]
    elif ext == ".flac":
        for k, b in _blocks(d)[0]:
            for c in _comments(b)[1] if k == 4 else ():
                name, _, v = c.partition(b"=")
                if (n := VORBIS.get(name.decode("latin-1").upper())) and (v := _unwrap(v)) is not None:
                    out[n] = v
    elif ext == ".m4a":
        i = _ilst(d)[-1]
        for a in _atoms(d, i[2], i[3]):
            if (f := _free(d, a)) and f[0] in ATOMS and (v := _unwrap(f[1])) is not None:
                out[ATOMS[f[0]]] = v
    return out


def _put(d: bytes, ext: str, new: dict[str, bytes | None]) -> tuple[bytes, bytes, bytes]:
    """(the new file, the sound in the old one, the sound in the new one)"""
    if ext == ".mp3":
        n, t = _id3(d)[1], _id3_put(d, new)
        return t + d[n:], d[n:], (t + d[n:])[len(t):]
    if ext in (".aif", ".aiff"):
        C = _chunks(d)
        c = next((x for x in C if x[0] == b"ID3 "), None)
        if not c:
            raise Cannot("it has no tags yet: open it in Serato once")
        t = _id3_put(d[c[1]:c[1] + c[2]], new)
        parts = [(k, d[i:i + n]) for k, i, n in C if k != b"ID3 "] + [(b"ID3 ", t)]
        body = d[8:12] + b"".join(k + struct.pack(">I", len(x)) + x + b"\0" * (len(x) % 2) for k, x in parts)
        out = b"FORM" + struct.pack(">I", len(body)) + body
        sound = lambda z: b"".join(k + z[i:i + n] for k, i, n in _chunks(z) if k != b"ID3 ")
        return out, sound(d), sound(out)
    if ext == ".flac":
        B, at = _blocks(d)
        back = {v: k for k, v in VORBIS.items()}
        names = {back[n].encode() for n in new if n in back}
        i = next((i for i, b in enumerate(B) if b[0] == 4), None)
        if i is None:
            raise Cannot("it has no tags yet: open it in Serato once")
        vendor, L = _comments(B[i][1])
        L = [c for c in L if c.partition(b"=")[0].upper() not in names]
        L += [back[n].encode() + b"=" + _wrap(n, x) for n, x in new.items() if n in back and x is not None]
        B[i] = (4, struct.pack("<I", len(vendor)) + vendor + struct.pack("<I", len(L)) + b"".join(struct.pack("<I", len(c)) + c for c in L))
        if any(len(b) >= 1 << 24 for _, b in B):
            raise Cannot("its tags are full")
        out = b"fLaC" + b"".join(bytes((k | (128 if j == len(B) - 1 else 0),)) + len(b).to_bytes(3, "big") + b for j, (k, b) in enumerate(B)) + d[at:]
        info = lambda z: b"".join(b for k, b in _blocks(z)[0] if k not in (1, 4)) + z[_blocks(z)[1]:]
        return out, info(d), info(out)
    if ext == ".m4a":
        way = _ilst(d)
        back = {v: k for k, v in ATOMS.items()}
        names = {back[n] for n in new}
        L = b"".join(d[a[1]:a[3]] for a in _atoms(d, way[3][2], way[3][3]) if (_free(d, a) or ("",))[0] not in names)
        atom = lambda k, x: struct.pack(">I", 8 + len(x)) + k + x
        for n, x in new.items():
            if x is not None:
                L += atom(b"----", atom(b"mean", b"\0\0\0\0com.serato.dj") + atom(b"name", b"\0\0\0\0" + back[n].encode()) + atom(b"data", b"\0\0\0\1\0\0\0\0" + _wrap(n, x)))
        i = way[3]
        grow = len(L) - (i[3] - i[2])
        head = bytearray(d[:i[2]])
        for k, s, inside, _e in way:
            if inside - s != 8 or struct.unpack(">I", d[s:s + 4])[0] == 0:
                raise Cannot("its tags are of an unusual kind")
            head[s:s + 4] = struct.pack(">I", struct.unpack(">I", d[s:s + 4])[0] + grow)
        out = bytearray(bytes(head) + L + d[i[3]:])
        moov = way[0]
        after = [a for a in _atoms(d, 0, len(d)) if a[0] == b"mdat" and a[1] > moov[1]]
        if any(a[0] == b"moof" for a in _atoms(d, 0, len(d))):
            raise Cannot("it is a file in pieces")
        if after:                                                   # the sound moved: its table of contents must follow
            _shift(out, moov[2], moov[3] + grow, moov[1], grow)
        sound = lambda z: b"".join(z[a[2]:a[3]] for a in _atoms(z, 0, len(z)) if a[0] == b"mdat") + _where(z)
        return bytes(out), sound(d), sound(bytes(out))
    raise Cannot("Serato keeps no cues in this kind of file that Arsis can write")


def _tables(d, i, end):
    for k, s, inside, e in _atoms(bytes(d[:end]) if i == 0 else d, i, end):
        if k in (b"trak", b"mdia", b"minf", b"stbl"):
            yield from _tables(d, inside, e)
        elif k in (b"stco", b"co64"):
            yield inside, 4 if k == b"stco" else 8


def _shift(d: bytearray, i: int, end: int, moov: int, by: int) -> None:
    for p, w in _tables(d, i, end):
        for j in range(struct.unpack(">I", d[p + 4:p + 8])[0]):
            q = p + 8 + j * w
            v = int.from_bytes(d[q:q + w], "big")
            if v > moov:
                d[q:q + w] = (v + by).to_bytes(w, "big")


def _where(d: bytes) -> bytes:
    """The first bytes of every piece of sound, found through the table: the same before and after."""
    m = next(a for a in _atoms(d, 0, len(d)) if a[0] == b"moov")
    out = b""
    for p, w in _tables(d, m[2], m[3]):
        for j in range(struct.unpack(">I", d[p + 4:p + 8])[0]):
            v = int.from_bytes(d[p + 8 + j * w:p + 8 + j * w + w], "big")
            out += d[v:v + 16]
    return out


def _top(path: str) -> bytes:
    """Enough of a file to read its tags, without loading the sound."""
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        h = f.read(10)
        if ext == ".mp3":
            return h + f.read(_sync(h[6:10])) if h[:3] == b"ID3" else h
        if ext in (".aif", ".aiff"):
            f.seek(12)
            while len(c := f.read(8)) == 8:
                n = struct.unpack(">I", c[4:])[0]
                if c[:4] == b"ID3 ":
                    return b"FORM\0\0\0\0AIFF" + c + f.read(n)
                f.seek(n + n % 2, 1)
            return b"FORM\0\0\0\0AIFF"
        if ext == ".flac":
            out, f = [h[:4]], (f.seek(4), f)[1]
            while len(c := f.read(4)) == 4:
                n = int.from_bytes(c[1:], "big")
                out += [c, f.read(n)]
                if c[0] & 128:
                    break
            return b"".join(out)
        f.seek(0, 2)
        size, i = f.tell(), 0
        while i + 8 <= size:
            f.seek(i)
            c = f.read(16)
            n = struct.unpack(">I", c[:4])[0]
            n = struct.unpack(">Q", c[8:16])[0] if n == 1 else n or size - i
            if c[4:8] == b"moov":
                f.seek(i)
                return f.read(n)
            if n < 8:
                break
            i += n
    return b""


def fields(path: str) -> dict[str, bytes]:
    try:
        return _fields(_top(path), os.path.splitext(path)[1].lower())
    except (Cannot, ValueError, IndexError, struct.error, binascii.Error):
        return {}


# ---------- the library ----------
def _tree(b: bytes) -> list[tuple[str, bytes]]:
    i, out = 0, []
    while i + 8 <= len(b):
        n = struct.unpack(">I", b[i + 4:i + 8])[0]
        out.append((b[i:i + 4].decode("latin-1"), b[i + 8:i + 8 + n]))
        i += 8 + n
    return out


def _txt(b: bytes | None) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", (b or b"").decode("utf-16-be", "replace"))


def places() -> list[tuple[str, str]]:
    """Every Serato folder: [(folder, what its paths start from)]"""
    out = [(d, "/") for d in (os.path.join(HOME, "Music", "_Serato_"),) if os.path.isdir(d)]
    return out + [(d, os.path.dirname(d)) for d in sorted(glob.glob("/Volumes/*/_Serato_")) if not os.path.islink(os.path.dirname(d))]


def found() -> bool:
    return bool(places())


def running() -> bool:
    try:
        return "/Serato DJ" in subprocess.run(["ps", "-axo", "comm"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False


_READ: dict = {}


def _one(p: str) -> dict:
    s = os.stat(p)
    k = (s.st_mtime_ns, s.st_size)
    if (_READ.get(p) or (None,))[0] != k:
        f = fields(p)
        try:
            c = cues(f.get(M2))
        except (ValueError, IndexError, struct.error, binascii.Error):
            c = []
            f = {}
        _READ[p] = (k, {"cues": c, "grid": grid(f.get(GRID)), "known": bool(f), "auto": f.get(AUTO, b"")})
    return _READ[p][1]


def late(path: str, rate: int = 44100) -> float:
    """Seconds Serato's clock is ahead of ours: it plays the silence an mp3 starts with (one block of 1152 samples)."""
    return 1152 / (rate or 44100) if path.lower().endswith(".mp3") else 0.0


def _library(extra: list[str]) -> tuple[dict[str, dict], list[tuple[str, list[str]]]]:
    songs, crates = {}, []
    for d, root in places():
        full = lambda b, root=root: os.path.join(root, _txt(b).lstrip("/"))
        try:
            with open(os.path.join(d, "database V2"), "rb") as f:
                for k, v in _tree(f.read()):
                    if k == "otrk" and "pfil" in (t := dict(_tree(v))):
                        songs[full(t["pfil"])] = t
        except OSError:
            pass
        for c in sorted(glob.glob(os.path.join(glob.escape(d), "Subcrates", "*.crate"))):
            with open(c, "rb") as f:
                L = [full(p) for k, v in _tree(f.read()) if k == "otrk" for kk, p in _tree(v) if kk == "ptrk"]
            crates.append((os.path.basename(c)[:-6], L))
            for p in L:
                songs.setdefault(p, {})
    for r in extra:                                                 # newer versions keep the list elsewhere, but still mark the files
        for b, ds, fs in os.walk(r):
            ds[:] = [x for x in ds if not x.startswith((".", "_Serato"))]
            for x in fs:
                p = os.path.join(b, x)
                if p.lower().endswith(KINDS) and not x.startswith(".") and p not in songs:
                    songs[p] = {}
    return songs, crates


def to_xml(out: str, extra: list[str]) -> dict:
    songs, crates = _library(extra)
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", Name="Serato", Version="library", Company="Serato")
    coll, ids, said = ET.SubElement(root, "COLLECTION"), {}, dict(tracks=0, cues=0, playlists=0, no_grid=0, more=0)
    for p, t in songs.items():
        if not p.lower().endswith(tuple(AUDIO)) or not os.path.isfile(p):
            continue
        f = _one(p)
        if not t and not f["known"]:
            continue
        num = lambda s: (re.findall(r"[\d.]+", s) or ["0"])[0]
        rate = _txt(t.get("tsmp"))
        sr = int(float(num(rate)) * (1000 if "k" in rate.lower() else 1)) or 44100
        shift, g = late(p, sr), f["grid"]
        bpm = g[0][1] if g else float(num(_txt(t.get("tbpm"))))
        name = _txt(t.get("tsng")) or os.path.splitext(os.path.basename(p))[0]
        ids[p] = str(len(ids) + 1)
        a = {"TrackID": ids[p], "Name": name, "Artist": _txt(t.get("tart")), "Album": _txt(t.get("talb")), "Genre": _txt(t.get("tgen")), "Kind": "", "Size": str(os.path.getsize(p)),
             "TotalTime": "0", "AverageBpm": f"{bpm:.2f}", "SampleRate": str(sr), "Comments": _txt(t.get("tcom")), "Location": rbdb._location(p), "Tonality": _txt(t.get("tkey"))}
        e = ET.SubElement(coll, "TRACK", a)
        for s, b, n in g:
            ET.SubElement(e, "TEMPO", Inizio=f"{s - shift:.3f}", Bpm=f"{b:.2f}", Metro="4/4", Battito=str(n % 4 + 1))
        for c in f["cues"]:
            if c["num"] < 8:
                ET.SubElement(e, "POSITION_MARK", Name=c["name"], Type="0", Start=f"{c['ms'] / 1000 - shift:.3f}", Num=str(c["num"]), **dict(zip(("Red", "Green", "Blue"), map(str, c["rgb"]))))
                said["cues"] += 1
        said["tracks"] += 1
        said["no_grid"] += not g
    coll.set("Entries", str(said["tracks"]))
    top = ET.SubElement(ET.SubElement(root, "PLAYLISTS"), "NODE", Type="0", Name="ROOT")
    nodes: dict[tuple, ET.Element] = {(): top}
    parents = {tuple(n.split("%%")[:i]) for n, _ in crates for i in range(1, n.count("%%") + 1)}
    for n, L in crates:
        way = tuple(n.split("%%"))
        for i in range(1, len(way)):
            if way[:i] not in nodes:
                nodes[way[:i]] = ET.SubElement(nodes[way[:i - 1]], "NODE", Name=way[i - 1], Type="0")
        L = [ids[p] for p in dict.fromkeys(L) if p in ids]
        if way in parents and way not in nodes:                     # a crate with crates in it: a folder, and a list for its own songs
            nodes[way] = ET.SubElement(nodes[way[:-1]], "NODE", Name=way[-1], Type="0")
        if L:
            e = ET.SubElement(nodes[way if way in parents else way[:-1]], "NODE", Name=way[-1], Type="1", KeyType="0", Entries=str(len(L)))
            for i in L:
                ET.SubElement(e, "TRACK", Key=i)
            said["playlists"] += 1
    for e in nodes.values():
        e.set("Count", str(len(e)))
    ET.indent(root)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ET.ElementTree(root).write(out + ".tmp", encoding="UTF-8", xml_declaration=True)
    with open(out + ".tmp", "rb") as a_, open(out, "rb") if os.path.exists(out) else open(os.devnull, "rb") as b_:
        same = a_.read() == b_.read()
    if same:
        os.remove(out + ".tmp")
    else:
        os.replace(out + ".tmp", out)
    return said


_SAID: dict = {}


def refresh(out: str, extra: list[str]) -> dict:
    with _LOCK:
        _SAID.clear()
        _SAID.update(to_xml(out, extra))
        return dict(_SAID)


def said() -> dict:
    return dict(_SAID)


# ---------- writing ----------
def write(path: str, new: list[dict]) -> dict:
    """Give a song these hot cues. Returns what the fields held before, for put_back()."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in KINDS:
        raise Cannot("Serato keeps no cues in this kind of file that Arsis can write")
    f = fields(path)
    try:
        change = {M2: with_cues(f.get(M2), new)}
        if (old := with_cues_old(f.get(M1), new, ext == ".m4a")) is not None:
            change[M1] = old
    except (ValueError, IndexError, struct.error, binascii.Error) as e:
        raise Cannot("its Serato fields can’t be read safely") from e
    if ext == ".flac":
        change.pop(M1, None)
    _swap(path, change, lambda g: cues(g.get(M2)) == cues(change[M2]))
    return {k: f.get(k) for k in change}


def _swap(path: str, change: dict, good) -> None:
    ext, path = os.path.splitext(path)[1].lower(), os.path.realpath(path)      # a link stays a link
    was = os.stat(path)
    if was.st_nlink > 1:
        raise Cannot("the same file is in two places at once (a hard link)")
    with open(path, "rb") as f:
        d = f.read()
    try:
        out, a, b = _put(d, ext, change)
        if a != b or not a:
            raise Cannot("the sound would not have stayed the same")
        now, then = _fields(out, ext), _fields(d, ext)
        if not good(now) or any(now.get(k) != v for k, v in then.items() if k not in change):
            raise Cannot("it did not read back the way it was written")
    except (ValueError, IndexError, struct.error, binascii.Error, StopIteration) as e:
        raise Cannot("its tags can’t be read safely") from e
    if shutil.disk_usage(os.path.dirname(path)).free < len(out) + 50_000_000:
        raise Cannot("the drive is full")
    tmp = os.path.join(os.path.dirname(path), f".arsis-{os.getpid()}-{threading.get_ident()}{ext}")
    try:
        subprocess.run(["cp", "-p", path, tmp], check=True, capture_output=True)      # with its Finder tags and rights
        with open(tmp, "r+b") as f:
            f.write(out)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
        s = os.stat(path)
        if (s.st_mtime_ns, s.st_size) != (was.st_mtime_ns, was.st_size):
            raise Cannot("another program was changing it")
        os.replace(tmp, path)
    except (OSError, subprocess.SubprocessError) as e:
        raise Cannot("it could not be written (is the drive locked?)") from e
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def wanted(xml: str) -> dict[str, list[dict]]:
    """The hot cues in Arsis.xml, as Serato wants them."""
    out = {}
    for t in ET.parse(xml).getroot().iter("TRACK"):
        if not t.get("Location"):
            continue
        p = rbdb._path(t.get("Location"))
        shift, L = late(p, int(t.get("SampleRate") or 44100)), []
        for m in t.iter("POSITION_MARK"):
            n = int(m.get("Num", "-1"))
            if 0 <= n < 8:
                rgb = tuple(int(m.get(k, "204" if k == "Red" else "0")) for k in ("Red", "Green", "Blue"))
                L.append({"num": n, "ms": max(0, round((float(m.get("Start")) + shift) * 1000)), "rgb": rgb, "name": m.get("Name", "")})
        out[p] = sorted(L, key=lambda c: c["num"])
    return out


def _log(p: str, row: dict) -> None:
    with open(p, "a", encoding="utf-8") as g:
        g.write(json.dumps(row) + "\n")
        g.flush()
        os.fsync(g.fileno())


def _asis(f: dict) -> dict:
    return {k: base64.b64encode(f[k]).decode() if k in f else None for k in (M2, M1)}


def _tidy(paths) -> None:
    """Half-made copies of ours from a run that was cut off (power, crash)."""
    for d in {os.path.dirname(os.path.realpath(p)) for p in paths}:
        for f in glob.glob(os.path.join(glob.escape(d), ".arsis-*")):
            if time.time() - os.path.getmtime(f) > 3600:
                os.remove(f)


def send(xml: str, only: set[str], keep: str, progress=lambda i, n: None) -> dict:
    """Write the cues of these songs into them. What was there goes to `keep` first, song by song."""
    todo = {p: L for p, L in wanted(xml).items() if p in only and L}
    said = {"done": 0, "same": 0, "left": []}
    os.makedirs(keep, exist_ok=True)
    log = os.path.join(keep, time.strftime("serato %Y-%m-%d %H%M%S.jsonl"))
    for i, (p, L) in enumerate(todo.items()):
        progress(i, len(todo))
        try:
            if _one(p)["cues"] == [{**c, "name": c["name"].encode()[:50].decode("utf-8", "ignore")} for c in L]:
                said["same"] += 1
                continue
            _log(log, {"path": p, "before": _asis(fields(p))})
            write(p, L)
            _log(log, {"path": p, "after": _asis(fields(p))})
            said["done"] += 1
        except (Cannot, OSError) as e:
            said["left"].append([os.path.basename(p), str(e)])
    _tidy(todo)
    for old in sorted(glob.glob(os.path.join(glob.escape(keep), "serato *")))[:-20]:
        os.remove(old)
    return said


OURS = "Arsis playlists"


def send_crates(xml: str) -> int:
    """The playlists made in Arsis, as crates under one crate of their own. Only crates with that name are ever written or taken away."""
    root = ET.parse(xml).getroot()
    path = {t.get("TrackID"): rbdb._path(t.get("Location")) for t in root.iter("TRACK") if t.get("Location")}
    top = next((n for n in root.iter("NODE") if n.get("Name") == OURS and n.get("Type") == "0"), None)
    if top is None:
        return 0
    lists: dict[str, list[str]] = {}

    def walk(n, way):
        lists.setdefault("%%".join(way), [])
        for x in n.findall("NODE"):
            name = re.sub(r"[/:%\x00-\x1f]", "-", x.get("Name", "")).strip(". ")[:80] or "List"
            if x.get("Type") == "0":
                walk(x, [*way, name])
            else:
                lists["%%".join([*way, name])] = [path[t.get("Key")] for t in x.findall("TRACK") if t.get("Key") in path]
    walk(top, [OURS])
    f_ = lambda k, v: k.encode() + struct.pack(">I", len(v)) + v
    u = lambda s: s.encode("utf-16-be")
    P = sorted(places(), key=lambda x: -len(x[1]))
    home = lambda p: next(d for d, r in P if p.startswith(r.rstrip("/") + "/")) if P else None
    for d, r in P:
        sub, want = os.path.join(d, "Subcrates"), {}
        for name, L in lists.items():
            mine = [p for p in L if home(p) == d]
            if mine or not L and r == "/":
                want[name + ".crate"] = f_("vrsn", u("1.0/Serato ScratchLive Crate")) + b"".join(f_("otrk", f_("ptrk", u(os.path.relpath(p, r)))) for p in mine)
        os.makedirs(sub, exist_ok=True)
        for old in glob.glob(os.path.join(glob.escape(sub), OURS + "*.crate")):
            n = os.path.basename(old)
            if n not in want and (n == OURS + ".crate" or n.startswith(OURS + "%%")):
                os.remove(old)
        for n, b in want.items():
            p = os.path.join(sub, n)
            if not os.path.exists(p) or open(p, "rb").read() != b:
                with open(p + ".tmp", "wb") as f:
                    f.write(b)
                os.replace(p + ".tmp", p)
    return sum(bool(L) for L in lists.values())


def put_back(keep: str) -> dict:
    """Undo the last send(), once. What he did in Serato since stays: then only our cues go, and his old ones come back."""
    logs = sorted(glob.glob(os.path.join(glob.escape(keep), "serato *")))
    said = {"done": 0, "left": []}
    if not logs or not logs[-1].endswith(".jsonl"):
        return said
    rows: dict[str, dict] = {}
    with open(logs[-1], encoding="utf-8", errors="replace") as f:
        for x in f:
            try:
                r = json.loads(x)
                rows.setdefault(r["path"], {}).update(r)
            except (ValueError, KeyError, TypeError):                # the line a crash cut off
                pass
    raw = lambda d: {k: base64.b64decode(v) if v else None for k, v in (d or {}).items()}
    again = []
    for p, r in rows.items():
        was, ours = raw(r.get("before")), raw(r.get("after"))
        try:
            with open(p, "rb"):                                       # gone or locked is not the same as empty
                pass
            f = fields(p)
            now = {k: f.get(k) for k in (M2, M1)}
            if now == was:
                continue
            if not ours or now == ours:
                b = {k: v for k, v in was.items() if k == M2 or not (p.lower().endswith(".flac") or v is None and M1 not in f)}
                _swap(p, b, lambda g, b=b: all(g.get(k) == v for k, v in b.items()))
            else:
                old, mine = cues(was.get(M2)), cues(ours.get(M2))
                his = [c for c in cues(now[M2]) if c not in mine or c in old]
                write(p, his + [c for c in old if c["num"] not in {x["num"] for x in his}])
            said["done"] += 1
        except (Cannot, OSError, ValueError, IndexError, struct.error, binascii.Error) as e:
            said["left"].append([os.path.basename(p), str(e) if isinstance(e, Cannot) else "the file isn’t there or can’t be opened"])
            again.append(r)
    if again:                                                         # these can still be put back later
        with open(logs[-1] + ".tmp", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in again)
        os.replace(logs[-1] + ".tmp", logs[-1])
    else:
        os.replace(logs[-1], logs[-1] + ".undone")
    return said
