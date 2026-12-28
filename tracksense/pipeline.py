"""One track, end to end, with the Part 4 safety rules:

    precheck (file, rekordbox entry, grid, length)  -> Skip (not touched) or refuse (no cues, TS:check)
    analysis on rekordbox's grid (never an estimated grid when writing for import)
    assess (beat clarity, grid vs kicks, allin1 vs rekordbox, structure agreement, weak cues)
                                                     -> refuse, or flags (cues written + TS:check)
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import subprocess
import sys

from . import safety
from .analysis import Analysis, analyze
from .safety import Skip

DEFAULT_CACHE = os.path.expanduser("~/Music/TrackSense/cache")


@dataclasses.dataclass
class Options:
    backend: str = "allin1"           # "allin1" | "rules"
    allin1_labels: str = "rules"
    device: str | None = None
    cache: str = DEFAULT_CACHE
    w: float = 3.0
    beta: float = 1.3
    standalone: bool = False          # True: no rekordbox entry needed, TrackSense may estimate the grid


def allin1_available() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("torch", "allin1", "madmom"))


def duration_of(path: str) -> float | None:
    try:
        import soundfile as sf
        return float(sf.info(path).duration)
    except Exception:
        pass
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                              "default=nw=1:nk=1", path], capture_output=True, text=True, timeout=60).stdout
        return float(out.strip())
    except Exception:
        return None


def refused(path: str, duration: float | None, rb, reason: str) -> Analysis:
    return Analysis(path=path, duration=round(duration or 0.0, 3), grid=rb.grid if rb else None, n_bars=0,
                    bar_times=[], refused=reason, flags=[reason])


def process(path: str, rb, opt: Options, spec: dict | None = None) -> Analysis:
    """Raises Skip when the track must not be written at all. spec: which points get pads (presets.py)."""
    dur = duration_of(path)
    if opt.standalone and rb is None:
        if dur is None:
            raise Skip("could not read the audio file")
        reason = None
        if dur > safety.MAX_MINUTES * 60:
            reason = f"longer than {safety.MAX_MINUTES:.0f} min: a DJ mix or set?"
        elif dur < safety.MIN_SECONDS:
            reason = f"too short ({dur:.0f} s) for phrase analysis"
    else:
        reason = safety.precheck(path, rb, dur)
    if reason:
        return refused(path, dur, rb, reason)
    grid = dataclasses.replace(rb.grid) if rb is not None and rb.grid is not None else None
    backend = opt.backend if opt.backend != "allin1" or allin1_available() else "rules"
    if backend != opt.backend:
        print("allin1 backend not available (run with .venv/bin/python, see README); using rules",
              file=sys.stderr)
    ext = ai_grid = None
    if backend == "allin1":
        from .allin1_backend import structure
        try:
            ai_grid, ext, _ = structure(path, opt.cache, opt.device, labels=opt.allin1_labels)
        except RuntimeError as e:
            if "too few downbeats" in str(e):    # allin1 hears no bars at all: not a DJ track
                return refused(path, dur, rb, "no steady beat (allin1 found no bars): not a DJ track?")
            raise
        if grid is None:                      # standalone only: rekordbox's grid always wins
            grid = ai_grid
    from .stems import stems_dir
    from .vocals import stem_path
    a = analyze(path, grid=grid, w=opt.w, beta=opt.beta, external=ext,
                pads=[p for p in range(8) if rb is None or p not in rb.user_pads],
                taken=rb.user_hot_times if rb else (),
                vocals_wav=stem_path(opt.cache, path) if backend == "allin1" else None,
                user_memory=rb.user_memory if rb else 0,
                stems=stems_dir(opt.cache, path) if backend == "allin1" and opt.allin1_labels == "rules" else None,
                spec=spec)
    if rb is not None and rb.tonality:        # rekordbox's key is the one written: show the same
        from .key import camelot_of
        a.key, a.camelot = rb.tonality, camelot_of(rb.tonality)
    reason, flags = safety.assess(a, rb, ai_grid if rb is not None and rb.grid is not None else None)
    if reason:
        a.refused, a.cues, a.flags = reason, [], [reason]
    else:
        a.flags = flags
    return a
