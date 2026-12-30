"""Finds what a DJ would otherwise have to look for: the rekordbox export, the folders the music is in and
the rekordbox app. Only looks: nothing found here is opened for writing or sent anywhere."""
from __future__ import annotations

import glob
import os
import re
import subprocess
import time
import urllib.parse

from .files import AUDIO

HOME = os.path.expanduser("~")
COMMON = ("Music", "Desktop", "Documents", "Downloads")        # where people save things
SKIP = ("/Arsis/Backups/", "/node_modules/", "/site-packages/", "/.git/", "/Library/", "/.Trash/", ".app/")
NOT_MUSIC = ("/rekordbox/Sampler/", "/PioneerDJ/Demo Tracks/", "/PioneerDJ/Sampler/")
_SEEN: dict = {}


def look_at(path: str) -> dict | None:
    """{"path", "tracks", "mtime"} if this is a collection exported by rekordbox itself, else None."""
    try:
        st = os.stat(path)
        key = (path, st.st_mtime, st.st_size)
        if key not in _SEEN:
            with open(path, "rb") as f:
                head = f.read(4096).decode("utf-8", "ignore")
            ok = "<DJ_PLAYLISTS" in head and re.search(r'<PRODUCT\s+Name="(?:rekordbox|Serato)"', head)
            n = re.search(r'<COLLECTION\s+Entries="(\d+)"', head)
            _SEEN[key] = dict(path=path, tracks=int(n.group(1)), mtime=st.st_mtime) if ok and n else None
        return _SEEN[key]
    except OSError:                          # no permission, or gone again
        return None


def _spotlight() -> list[str]:
    try:
        r = subprocess.run(["mdfind", "-onlyin", HOME, 'kMDItemFSName == "*.xml"c'], capture_output=True, text=True,
                           timeout=8)
        return r.stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return []


def _nearby(also=()) -> list[str]:
    """The usual places by hand: Spotlight can be off, or a few seconds behind a file saved just now."""
    out = []
    for top, depth in [(HOME, 1)] + [(os.path.join(HOME, d), 3) for d in COMMON] + [(d, 1) for d in also]:
        for root, dirs, files in os.walk(top):
            if root[len(top):].count(os.sep) >= depth - 1:
                dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".") and not d.endswith((".app", ".photoslibrary"))
                       and d not in ("node_modules", "Library", "site-packages")]
            out += [os.path.join(root, f) for f in files if f.lower().endswith(".xml")]
    return out


def exports(also=()) -> list[dict]:
    """rekordbox exports on this Mac, newest first."""
    paths = {os.path.normpath(p) for p in _nearby(also) + _spotlight() if not any(s in p for s in SKIP)}
    found = [x for p in paths if (x := look_at(p))]
    return sorted(found, key=lambda x: -x["mtime"])[:8]


def _place(path: str) -> str | None:
    """The folder a DJ would name for this file: ~/DJ Songs, ~/Music/Beatport, /Volumes/USB/Tracks."""
    d = os.path.dirname(path)
    if path.startswith("/Volumes/"):
        parts, base = d.split("/"), 4
    elif d == HOME or not d.startswith(HOME + "/"):
        return None
    else:
        parts, base = d.split("/"), HOME.count("/") + 2
        if len(parts) > base - 1 and parts[base - 1] in COMMON:
            base += 1
    return "/".join(parts[:base])


def music_folders(xml: str) -> list[dict]:
    """Where the tracks of an export are: [{"path", "tracks"}], most tracks first. Files that are gone,
    streaming tracks and rekordbox's own samples don't count."""
    n: dict[str, int] = {}
    with open(xml, encoding="utf-8", errors="ignore") as f:
        for m in re.finditer(r'Location="file://localhost(/[^"]+)"', f.read()):
            p = urllib.parse.unquote(m.group(1).replace("&amp;", "&").replace("&apos;", "'"))
            if p.lower().endswith(AUDIO) and not any(s in p for s in NOT_MUSIC) and os.path.exists(p):
                d = _place(p)
                if d:
                    n[d] = n.get(d, 0) + 1
    return [dict(path=d, tracks=k) for d, k in sorted(n.items(), key=lambda x: (-x[1], x[0]))][:12]


def rekordbox_app() -> str | None:
    apps = glob.glob("/Applications/rekordbox*/rekordbox.app") + glob.glob("/Applications/rekordbox*.app")
    return max(apps, key=os.path.getmtime) if apps else None


def when(t: float) -> str:
    s = time.time() - t
    if s < 90:
        return "just now"
    if s < 5400:
        return f"{round(s / 60)} minutes ago"
    if s < 86400:
        return f"{round(s / 3600)} hour{'s' if round(s / 3600) != 1 else ''} ago"
    return time.strftime("%-d %B", time.localtime(t))
