"""Reads the rekordbox 6/7 library where it is, so nobody has to export it first.

Only reads. The library is locked the same way on every computer; it is opened here in memory, from a copy of
its bytes, and nothing is ever written to rekordbox's folder. What comes out is the same text file that
rekordbox's own "Export Collection in xml format" makes, so everything else in the app works as before.
The layout of the library is known from the pyrekordbox project (MIT) and Deep Symmetry's notes."""
from __future__ import annotations

import ctypes
import glob
import hashlib
import hmac
import json
import os
import re
import sqlite3
import struct
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET

HOME = os.path.expanduser("~")
PASS = b"402fd482c38817c35ffa8ffb8c7d93143b749e7d315df7a81732a1ff43608497"      # the same in every rekordbox
PAGE, TAIL = 4096, 80                    # every page ends with 16 bytes of iv and a 64-byte seal
KINDS = {1: "MP3 File", 4: "M4A File", 5: "FLAC File", 11: "WAV File", 12: "AIFF File"}
COLOURS = {1: "0xFF007F", 2: "0xFF0000", 3: "0xFFA500", 4: "0xFFFF00", 5: "0x00FF00", 6: "0x25FDE9", 7: "0x0000FF", 8: "0x660099"}
PADS = {1: 0, 2: 1, 3: 2, 5: 3, 6: 4, 7: 5, 8: 6, 9: 7}        # 4 is not used; 10-17 are the second bank, I to P
_SAFE = "/()!$&'*+,;=:@~"
_LOCK = threading.Lock()


class Unreadable(Exception):
    """This library can't be read; the message is for the person."""


# ---------------------------------------------------------------- opening it

def _aes(key: bytes):
    """A function (iv, data) -> data that unlocks one page."""
    if sys.platform == "darwin":
        lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        lib.CCCrypt.argtypes = [ctypes.c_uint32] * 3 + [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_char_p,
                                ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        lib.CCCrypt.restype = ctypes.c_int32

        def go(iv, data):
            out, n = ctypes.create_string_buffer(len(data)), ctypes.c_size_t(0)
            if lib.CCCrypt(1, 0, 0, key, 32, iv, data, len(data), out, len(data), ctypes.byref(n)) or n.value != len(data):
                raise Unreadable("this Mac could not open the library")
            return out.raw
        return go
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes       # tests, not on a Mac

    def go(iv, data):
        d = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        return d.update(data) + d.finalize()
    return go


def _snapshot(path: str) -> tuple[bytes, bytes]:
    """The library and the changes rekordbox has not folded into it yet, from one and the same moment."""
    wal = path + "-wal"

    def mark():
        return [(s.st_mtime_ns, s.st_size) if (s := (os.stat(p) if os.path.exists(p) else None)) else None for p in (path, wal)]
    for i in range(8):
        a = mark()
        with open(path, "rb") as f:
            db = f.read()
        w = b""
        if a[1]:
            with open(wal, "rb") as f:
                w = f.read()
        if mark() == a:
            return db, w
        time.sleep(0.15 * (i + 1))
    raise Unreadable("rekordbox is busy changing its library. Try again in a moment")


def _sum(data: bytes, s: tuple[int, int], order: str) -> tuple[int, int]:
    a, b = s
    v = struct.unpack(f"{order}{len(data) // 4}I", data)
    for i in range(0, len(v), 2):
        a = (a + v[i] + b) & 0xFFFFFFFF
        b = (b + v[i + 1] + a) & 0xFFFFFFFF
    return a, b


def _changes(wal: bytes) -> tuple[dict[int, bytes], int]:
    """{page: its newest finished version}, pages in the library then (0: no changes)."""
    if len(wal) < 32 or struct.unpack(">I", wal[:4])[0] not in (0x377F0682, 0x377F0683):
        return {}, 0
    order = ">" if wal[3] & 1 else "<"
    if struct.unpack(">I", wal[8:12])[0] != PAGE:
        return {}, 0
    salt, s = wal[16:24], _sum(wal[:24], (0, 0), order)
    if s != struct.unpack(">2I", wal[24:32]):
        return {}, 0
    done, open_, size, at = {}, {}, 0, 32
    while at + 24 + PAGE <= len(wal):
        h, page = wal[at:at + 24], wal[at + 24:at + 24 + PAGE]
        no, commit = struct.unpack(">2I", h[:8])
        s = _sum(page, _sum(h[:8], s, order), order)
        if h[8:16] != salt or s != struct.unpack(">2I", h[16:24]):
            break                                          # left over from before, or not finished
        open_[no] = page
        if commit:
            done.update(open_)
            open_, size = {}, commit
        at += 24 + PAGE
    return done, size


def _plain(path: str) -> bytes:
    """The library as an ordinary database, in memory only."""
    db, wal = _snapshot(path)
    new, size = _changes(wal)
    pages = [new.get(i // PAGE + 1, db[i:i + PAGE]) for i in range(0, len(db) - PAGE + 1, PAGE)]
    if size:
        pages = pages[:size] + [new.get(i + 1, bytes(PAGE)) for i in range(len(pages), size)]
    if not pages:
        raise Unreadable("the library is empty")
    if pages[0][:16] == b"SQLite format 3\0":
        out = bytearray(b"".join(pages))
    else:
        salt = pages[0][:16]
        key = hashlib.pbkdf2_hmac("sha512", PASS, salt, 256000, 32)
        seal = hashlib.pbkdf2_hmac("sha512", key, bytes(b ^ 0x3A for b in salt), 2, 32)

        def good(i):
            p, a = pages[i], 16 if i == 0 else 0
            return hmac.compare_digest(hmac.new(seal, p[a:PAGE - 64] + struct.pack("<I", i + 1), "sha512").digest(), p[PAGE - 64:])
        if not good(0):
            raise Unreadable("this version of rekordbox locks its library in a way Arsis doesn't know yet")
        aes, out = _aes(key), bytearray()
        for i, p in enumerate(pages):
            if not any(p):
                out += p
                continue
            if not good(i):
                raise Unreadable("part of the library could not be read. Try again in a moment")
            a = 16 if i == 0 else 0
            out += (b"SQLite format 3\0" if i == 0 else b"") + aes(p[PAGE - TAIL:PAGE - 64], p[a:PAGE - TAIL]) + bytes(TAIL)
    out[18] = out[19] = 1                                  # its changes are in already
    return bytes(out)


def _open(path: str) -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.deserialize(_plain(path))
    c.row_factory = sqlite3.Row
    try:
        c.execute("select count(*) from djmdContent").fetchone()
    except sqlite3.DatabaseError as e:
        raise Unreadable("this doesn't look like a rekordbox 6 or 7 library") from e
    return c


# ---------------------------------------------------------------- the analysis files next to it

def _tags(path: str):
    """(name, the whole part) of an analysis file."""
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] != b"PMAI":
        return
    at = struct.unpack(">I", d[4:8])[0]
    while at + 12 <= len(d):
        head, size = struct.unpack(">2I", d[at + 4:at + 12])
        if size < 12:
            return
        yield d[at:at + 4], head, d[at:at + size]
        at += size


def _beats(dat: str) -> list[tuple[int, int, int]]:
    """[(beat in the bar, bpm x 100, ms)]"""
    for name, head, d in _tags(dat):
        if name == b"PQTZ":
            n = struct.unpack(">I", d[20:24])[0]
            return [struct.unpack(">HHI", d[head + 8 * i:head + 8 * i + 8]) for i in range(min(n, (len(d) - head) // 8))]
    return []


def _pad_colours(ext: str) -> dict[tuple[int, int], tuple[int, int, int]]:
    """{(pad, ms): its colour}"""
    out = {}
    for name, head, d in _tags(ext):
        if name != b"PCO2":
            continue
        at = head
        while at + 44 <= len(d) and d[at:at + 4] == b"PCP2":
            size, hot = struct.unpack(">2I", d[at + 8:at + 16])
            ms, n = struct.unpack(">I", d[at + 20:at + 24])[0], struct.unpack(">I", d[at + 40:at + 44])[0]
            c = d[at + 44 + n:at + 48 + n]
            if hot and len(c) == 4 and any(c[1:]):
                out[hot - 1, ms] = tuple(c[1:])
            if size < 44:
                break
            at += size
    return out


def _tempos(beats) -> list[dict]:
    """The grid as rekordbox writes it: a new line wherever the beats stop following the last one."""
    out, t0, k, bpm, b0 = [], 0.0, 0, 0, 0
    for i, (b, t, ms) in enumerate(beats):
        ok = out and t == bpm and (b0 + k) % 4 + 1 == b and abs(t0 + k * 6000000 / bpm - ms) <= 1.5 if t else False
        if not ok:
            if not t:
                continue
            out.append({"Inizio": f"{ms / 1000:.3f}", "Bpm": f"{t / 100:.2f}", "Metro": "4/4", "Battito": str(b)})
            t0, k, bpm, b0 = ms, 0, t, b - 1
        k += 1
    return out


# ---------------------------------------------------------------- where it is

def library() -> str | None:
    """rekordbox's library on this Mac, or None."""
    for f in glob.glob(os.path.join(HOME, "Library/Application Support/Pioneer/rekordboxAgent/storage/options.json")):
        try:
            with open(f, encoding="utf-8") as h:
                for x in json.load(h).get("options", []):
                    if x and x[0] == "db-path" and os.path.isfile(x[1]):
                        return x[1]
        except (OSError, ValueError, IndexError, AttributeError, TypeError):
            pass
    p = os.path.join(HOME, "Library/Pioneer/rekordbox/master.db")
    return p if os.path.isfile(p) else None


def touched(path: str) -> tuple:
    """Changes whenever rekordbox writes to its library."""
    return tuple((s.st_mtime_ns, s.st_size) if (s := (os.stat(p) if os.path.exists(p) else None)) else None
                 for p in (path, path + "-wal"))


# ---------------------------------------------------------------- into the app's format

def _rows(c, sql) -> list:
    try:
        return c.execute(sql).fetchall()
    except sqlite3.OperationalError:                       # a table this version doesn't have
        return []


def _n(x) -> int:
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def _text(x) -> str:
    return re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(x or ""))


def _location(p: str) -> str:
    return "file://localhost" + ("" if p.startswith("/") else "/") + urllib.parse.quote(p, safe=_SAFE)


def to_xml(path: str, out: str) -> dict:
    """Write what is in the library now to `out`. Returns {"tracks", "cues", "playlists", "no_grid"}."""
    c, share = _open(path), os.path.join(os.path.dirname(path), "share")
    alive = "coalesce(rb_local_deleted, 0) = 0"
    name = {t: {r["ID"]: _text(r[col]) for r in _rows(c, f"select ID, {col} from {t}")}
            for t, col in (("djmdArtist", "Name"), ("djmdAlbum", "Name"), ("djmdGenre", "Name"), ("djmdLabel", "Name"), ("djmdKey", "ScaleName"))}
    cues: dict[str, list] = {}
    for r in _rows(c, f"select * from djmdCue where {alive} order by InMsec"):
        cues.setdefault(str(r["ContentID"]), []).append(r)
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", Name="rekordbox", Version="library", Company="AlphaTheta")
    coll = ET.SubElement(root, "COLLECTION")
    ids, said = set(), dict(tracks=0, cues=0, playlists=0, no_grid=0)
    for r in c.execute(f"select * from djmdContent where {alive} order by rowid"):
        g = lambda k: r[k] if k in r.keys() else None
        p = _text(g("FolderPath"))
        if not p or re.match(r"^[a-z]+:", p, re.I) and not re.match(r"^[A-Z]:/", p):      # streamed: there is no file
            continue
        one = lambda t, k: name[t].get(g(k), "")
        a = {"TrackID": str(g("ID")), "Name": _text(g("Title")), "Artist": one("djmdArtist", "ArtistID"), "Composer": one("djmdArtist", "ComposerID"),
             "Album": one("djmdAlbum", "AlbumID"), "Grouping": "", "Genre": one("djmdGenre", "GenreID"), "Kind": KINDS.get(_n(g("FileType")), "Unknown"),
             "Size": str(_n(g("FileSize"))), "TotalTime": str(_n(g("Length"))), "DiscNumber": str(_n(g("DiscNo"))), "TrackNumber": str(_n(g("TrackNo"))),
             "Year": str(_n(g("ReleaseYear"))), "AverageBpm": f"{_n(g('BPM')) / 100:.2f}", "DateAdded": _text(g("StockDate"))[:10], "BitRate": str(_n(g("BitRate"))),
             "SampleRate": str(_n(g("SampleRate"))), "Comments": _text(g("Commnt")), "PlayCount": str(_n(g("DJPlayCount"))), "Rating": str(min(5, _n(g("Rating"))) * 51),
             "Location": _location(p), "Remixer": one("djmdArtist", "RemixerID"), "Tonality": one("djmdKey", "KeyID"), "Label": one("djmdLabel", "LabelID"),
             "Mix": _text(g("Subtitle"))}
        if _n(g("ColorID")) in COLOURS:
            a["Colour"] = COLOURS[_n(g("ColorID"))]
        t = ET.SubElement(coll, "TRACK", a)
        dat = os.path.join(share, _text(g("AnalysisDataPath")).lstrip("/"))
        tempos, colour = [], {}
        mine = cues.get(str(g("ID")), [])
        try:
            if os.path.isfile(dat):
                tempos = _tempos(_beats(dat))
                if any(_n(q["Kind"]) in PADS for q in mine) and os.path.isfile(ext := os.path.splitext(dat)[0] + ".EXT"):
                    colour = _pad_colours(ext)
        except (OSError, struct.error):
            pass
        for x in tempos:
            ET.SubElement(t, "TEMPO", x)
        said["no_grid"] += not tempos
        for q in sorted(mine, key=lambda q: PADS.get(_n(q["Kind"]), 99)):
            k = _n(q["Kind"])
            if k and k not in PADS:
                continue
            m = {"Name": _text(q["Comment"]), "Type": "0", "Start": f"{_n(q['InMsec']) / 1000:.3f}"}
            if _n(q["OutMsec"]) > _n(q["InMsec"]):
                m.update(Type="4", End=f"{_n(q['OutMsec']) / 1000:.3f}")
            m["Num"] = str(PADS[k]) if k else "-1"
            if k and (rgb := colour.get((PADS[k], _n(q["InMsec"])))):
                m.update(zip(("Red", "Green", "Blue"), map(str, rgb)))
            ET.SubElement(t, "POSITION_MARK", m)
            said["cues"] += 1
        ids.add(str(g("ID")))
        said["tracks"] += 1
    coll.set("Entries", str(said["tracks"]))
    kids: dict[str, list] = {}
    for r in _rows(c, f"select * from djmdPlaylist where {alive} order by Seq"):
        if _n(r["Attribute"]) in (0, 1):                   # lists and folders; not the smart ones, their songs aren't stored
            kids.setdefault(str(r["ParentID"]), []).append(r)
    songs: dict[str, list] = {}
    for r in _rows(c, f"select PlaylistID, ContentID from djmdSongPlaylist where {alive} order by TrackNo"):
        if str(r["ContentID"]) in ids:
            songs.setdefault(str(r["PlaylistID"]), []).append(str(r["ContentID"]))

    def fill(node, parent, depth=0):
        L = kids.get(parent, []) if depth < 30 else []
        node.set("Count", str(len(L)))
        for r in L:
            i = str(r["ID"])
            if _n(r["Attribute"]) == 1:
                fill(ET.SubElement(node, "NODE", Name=_text(r["Name"]), Type="0"), i, depth + 1)
            else:
                n = ET.SubElement(node, "NODE", Name=_text(r["Name"]), Type="1", KeyType="0", Entries=str(len(songs.get(i, []))))
                for s in songs.get(i, []):
                    ET.SubElement(n, "TRACK", Key=s)
                said["playlists"] += 1
    fill(ET.SubElement(ET.SubElement(root, "PLAYLISTS"), "NODE", Type="0", Name="ROOT"), "root")
    c.close()
    ET.indent(root)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ET.ElementTree(root).write(out + ".tmp", encoding="UTF-8", xml_declaration=True)
    os.replace(out + ".tmp", out)
    return said


_SEEN: dict = {}


def refresh(out: str, force: bool = False) -> bool:
    """Bring `out` up to date if rekordbox changed anything since. True: it was written again."""
    path = library()
    if not path:
        raise Unreadable("rekordbox's library isn't on this Mac")
    with _LOCK:
        now = (path, touched(path))
        if not force and os.path.exists(out) and _SEEN.get(out) == now:
            return False
        said = to_xml(path, out)
        _SEEN[out] = now
        _SEEN["said"] = said
        return True


def said() -> dict:
    return _SEEN.get("said") or {}
