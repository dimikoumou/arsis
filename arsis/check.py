"""Library check: files that only pretend to be lossless, the same song twice, and songs whose file is gone.
Only looks. Nothing is moved, changed or deleted."""
from __future__ import annotations

import os
import re
import subprocess
import threading
import unicodedata

import numpy as np

from . import library
from .pipeline import duration_of

LOSSLESS = (".wav", ".aif", ".aiff", ".flac")
SR = 44100
WALLS = ((17300, 128), (18300, 160), (19350, 192))      # an encoder cuts everything above this; higher than that says too little


def wall(path: str, dur: float | None = None) -> float | None:
    """Hz above which there is suddenly nothing left, or None when the top is open."""
    dur = dur or duration_of(path) or 0
    P = []
    for at in ((.3, .5, .7) if dur > 60 else (0,)):
        try:
            raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{dur * at:.2f}", "-t", "12", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                 capture_output=True, timeout=60).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        y = np.frombuffer(raw[:len(raw) // 4 * 4], np.float32)
        n = len(y) // 4096
        if n < 20:
            continue
        F = np.abs(np.fft.rfft(y[:n * 4096].reshape(n, 4096) * np.hanning(4096), axis=1)) ** 2
        P.append(F[np.argsort(F.sum(1))[n // 2:]])                  # the louder half
    if not P:
        return None
    f, db = np.fft.rfftfreq(4096, 1 / SR), 10 * np.log10(np.concatenate(P).mean(0) + 1e-14)
    db = np.convolve(db, np.ones(9) / 9, "same")
    w = int(500 / (SR / 4096))
    best, at = 0.0, None
    for i in range(int(14000 / (SR / 4096)), int(20400 / (SR / 4096))):
        fall = db[i - w:i].mean() - db[i + w // 2:i + w // 2 + w].mean()
        if fall > best:
            best, at = fall, i + w // 4
    if at is None or best < 18 or db[at + w:int(21500 / (SR / 4096))].max() > db[at - w:at].mean() - 15:      # a slope, or something above it: a normal master
        return None
    return float(f[at])


def looks_like(path: str, dur: float | None = None) -> int | None:
    """The bitrate of the mp3 a lossless file seems to be made from, or None."""
    h = wall(path, dur) if path.lower().endswith(LOSSLESS) else None
    return next((k for top, k in WALLS if h and h <= top), None)


def _name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(original|extended)( mix)?\b|\b(feat|ft)\b\.?.*|\.(mp3|wav|aiff?|flac|m4a)$", lambda m: "ext" if "extended" in m.group(0) else "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def rank(r: dict) -> tuple:
    ext = os.path.splitext(r["path"])[1].lower()
    return (not r.get("fake"), ext in LOSSLESS, r["size"])


def twins(rows: list[dict]) -> list[list[dict]]:
    """Groups of files that hold the same song, the best one first."""
    by: dict = {}
    for r in rows:
        if r.get("id"):
            by.setdefault(("id", r["id"]), []).append(r)
        if len(n := _name(r["title"])) > 2:
            by.setdefault(("name", n, _name(r["artist"])), []).append(r)
    out, seen = [], set()
    for k, L in sorted(by.items(), key=lambda x: x[0][0]):
        L = [r for r in L if r["path"] not in seen]
        if k[0] == "name" and len(L) > 1:                           # the same name, but only when they are as long
            L.sort(key=lambda r: r["dur"] or 0)
            L = [r for r in L if abs((r["dur"] or 0) - (L[len(L) // 2]["dur"] or 0)) < 2]
        if len(L) > 1:
            seen |= {r["path"] for r in L}
            out.append(sorted(L, key=rank, reverse=True))
    return out


class Check:
    def __init__(self):
        self.on, self.i, self.n, self.out, self.stop, self.error = False, 0, 0, None, False, ""

    def start(self, songs: list[dict], missing: list[dict], cache: str) -> bool:
        if self.on:
            return False
        self.on, self.i, self.n, self.out, self.stop, self.error = True, 0, len(songs), None, False, ""
        threading.Thread(target=self._go, args=(songs, missing, cache), daemon=True).start()
        return True

    def _go(self, songs, missing, cache):
        try:
            known, rows = library.load(cache, {}), []
            for self.i, s in enumerate(songs):
                if self.stop:
                    break
                p = s["path"]
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                k = f"{st.st_size}-{int(st.st_mtime)}"
                c = known.get(p)
                if not c or c.get("k") != k:
                    dur = duration_of(p)
                    c = known[p] = {"k": k, "dur": dur, "fake": looks_like(p, dur), "id": library.audio_id(p)}
                    if self.i % 25 == 0:
                        library.dump(known, cache)
                rows.append({**s, "size": st.st_size, "dur": c["dur"], "fake": c["fake"], "id": c["id"]})
            library.dump(known, cache)
            pub = lambda r: {k: r.get(k) for k in ("path", "title", "artist", "fake", "size")}
            self.out = {"songs": len(rows), "fake": [pub(r) for r in rows if r["fake"]], "twins": [[pub(r) for r in L] for L in twins(rows)], "missing": missing, "stopped": self.stop}
        except Exception as e:
            self.error = str(e)
        finally:
            self.on = False

    def state(self) -> dict:
        return {"on": self.on, "i": self.i, "n": self.n, "out": self.out, "error": self.error}
