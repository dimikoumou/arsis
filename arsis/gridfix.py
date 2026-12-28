"""Is rekordbox's beat grid on the kicks, and if not, where should it be?

Timed on the click of the kick (mids and highs), averaged over many beats: the bass of a modern kick comes 30-60 ms
after its click, so timing the lows calls good grids wrong. A grid is only moved when the click is sharp, the same
all through the song and clearly off the grid; every doubt leaves it alone."""
from __future__ import annotations

import dataclasses

import numpy as np

FIX = True          # [grid] fix = false: only say that a grid is off
REACH = 60          # ms either side of the line that are looked at
OFF_MS = 10.0       # closer than this everywhere: the grid is right
SURE = 5            # parts of the song that must have a clear click


def _smooth(x, n):
    c = np.cumsum(np.r_[np.zeros(n // 2 + 1), x, np.zeros(n // 2)])
    return (c[n:] - c[:-n]) / n


def _envelopes(y, sr):
    y = np.asarray(y, dtype=np.float64)
    top = np.abs(np.diff(y, n=2, prepend=y[:1], append=y[-1:]))
    mid = np.abs(_smooth(y, 5) - _smooth(y, 55))
    h = max(1, round(sr / 1000))
    n = len(y) // h * h
    return [e[:n].reshape(-1, h).mean(axis=1) for e in (mid, top)], h / sr


def _click(envs, at, reach):
    """Where the averaged hit starts, in steps from the beats `at`; None when that is not clear."""
    w = np.arange(-reach - 12, reach + 13)
    at = at[(at + w[0] >= 0) & (at + w[-1] < len(envs[0]))]
    if len(at) < 16:
        return None
    total = 0
    for e in envs:
        m = e[at[:, None] + w]
        m = m / (m.mean(axis=1, keepdims=True) + 1e-9)
        m = np.median(m, axis=0)
        total = total + m / (m.max() + 1e-9)
    total = total / len(envs)
    d = total[5:] - total[:-5]                       # the rise over 5 ms, centred 2.5 ms on
    d = d[10:-10]
    k = int(np.argmax(d))
    away = np.abs(np.arange(len(d)) - k) > 14
    if d[k] < .5 or d[k] < 1.4 * d[away].max(initial=0) or k < 2 or k > len(d) - 3:
        return None
    near = d[k - 2:k + 3].clip(0)
    return w[0] + 10 + 2.5 + k - 2 + float((near * np.arange(5)).sum() / near.sum())


def measure(y, sr, grid, parts: int = 16):
    """[(time, how far the click is after the grid's line, in ms)] for each part of the song where it is clear."""
    envs, dt = _envelopes(y, sr)
    beats = np.arange(grid.first_beat % grid.beat_period, len(y) / sr - .5, grid.beat_period)
    out, last = [], 0.0
    for b in np.array_split(beats, parts):
        c = _click(envs, np.round((b + last) / dt).astype(int), REACH)
        if c is not None:
            err = last + c * dt
            out.append((float(b.mean()), err * 1000))
            last = err
    return out


def look(y, sr, grid):
    """(offset in ms or None when unclear, the corrected grid or None when it should stay as it is)."""
    m = measure(y, sr, grid)
    if len(m) < SURE:
        return None, None
    t, e = np.array(m).T
    keep = np.ones(len(t), bool)
    for _ in range(3):
        b, a = np.polyfit(t[keep], e[keep], 1)
        r = np.abs(e - (a + b * t))
        keep = r < 5
        if keep.sum() < max(SURE, .6 * len(t)):
            return None, None
    span = t[keep].max() - t[keep].min()
    if span < 60:
        return None, None
    off = float(np.median(e[keep]))
    end = float(max(t))
    if max(abs(a), abs(a + b * end)) < OFF_MS:
        return off, None
    bpm = grid.bpm
    if abs(b) * end >= 6:                             # it runs away: the tempo is a hair wrong
        exact = grid.bpm / (1 + b / 1000)
        ok = [v for v in (round(exact, 0), round(exact, 1), round(exact, 2)) if abs(exact / v - 1) * end < .008]
        if not ok:
            return off, None                          # rekordbox writes two decimals: not good enough here
        bpm = ok[0]
    # the best line for this tempo through the clicks
    period = 60.0 / bpm
    n = np.round((t - grid.first_beat) / grid.beat_period)
    first = float(np.median((grid.first_beat + n * grid.beat_period + (a + b * t) / 1000 - n * period)[keep]))
    back = round((grid.downbeat - grid.first_beat) / grid.beat_period)
    return off, dataclasses.replace(grid, bpm=float(bpm), first_beat=first, downbeat=first + back * period, source="fixed",
                                    kick_error_ms=None)
