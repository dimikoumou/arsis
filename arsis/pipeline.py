"""One track, end to end, with the safety rules:

    precheck (file, rekordbox entry, grid, length)  -> Skip (not touched) or refuse (no cues, Check cues)
    analysis on rekordbox's grid (never an estimated grid when writing for import)
    assess (beat clarity, grid vs kicks, weak cues) -> refuse, or flags (cues written + Check cues)

The analysis is ordinary signal processing (mixbars.py + edm.py): no AI models, nothing to download.
"""
from __future__ import annotations

import dataclasses
import os
import subprocess

from . import safety
from .analysis import Analysis, analyze
from .safety import Skip



@dataclasses.dataclass
class Options:
    w: float = 3.0
    beta: float = 1.3
    standalone: bool = False          # True: no rekordbox entry needed, Arsis may estimate the grid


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


def again(a: Analysis, rb, spec: dict | None) -> Analysis:
    """Cue an analysed track again from its saved points (another layout, other picks, new cues of yours)."""
    from .analysis import careful, cue_again
    from .key import camelot_of
    cue_again(a, [p for p in range(8) if p not in rb.user_pads], rb.user_hot_times, rb.user_memory, spec,
              rb.user_memory_times)
    careful(a)
    if rb.tonality:
        a.key, a.camelot = rb.tonality, camelot_of(rb.tonality)
    a.flags = [f for f in a.flags if not f.startswith(safety.PAD_FLAGS)] + safety.pad_flags(a, rb)
    return a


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
    a = analyze(path, grid=grid, w=opt.w, beta=opt.beta, pads=[p for p in range(8) if rb is None or p not in rb.user_pads],
                taken=rb.user_hot_times if rb else (), user_memory=rb.user_memory if rb else 0, spec=spec,
                memory_at=rb.user_memory_times if rb else ())
    if rb is not None and rb.tonality:        # rekordbox's key is the one written: show the same
        from .key import camelot_of
        a.key, a.camelot = rb.tonality, camelot_of(rb.tonality)
    from .analysis import careful
    careful(a)
    reason, flags = safety.assess(a, rb)
    if reason:
        a.refused, a.cues, a.flags = reason, [], [reason]
    else:
        a.flags = [f for f in flags if not f.startswith(safety.PAD_FLAGS)] + safety.pad_flags(a, rb)
    return a
