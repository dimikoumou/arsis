"""Vocal line (build list C7): where the vocals are, per bar, from the Demucs vocal stem that the
allin1 backend already computes (cache/demix/htdemucs/<track>/vocals.wav).

A bar has vocals when the vocal stem is loud relative to the mix (REL_DB) and relative to the stem's own
loudest bar (FLOOR_DB): both, so neither stem bleed in a loud mix nor a quiet ad-lib in a sparse
intro counts. Gaps up to FILL_BARS are filled (a sung hook with a 1-bar pause is one vocal passage),
runs shorter than MIN_BARS are dropped.
"""
from __future__ import annotations

import os

import librosa
import numpy as np

REL_DB = -22.0
# Track gate: a real vocal comes up front somewhere (Stardust: -7 dB under the mix). Synth leads that
# leak into the vocal stem stay far below (Demo Track 2, user-confirmed no vocals: -20 dB). The 2nd
# loudest bar must reach this, else the track has no vocals at all.
TRACK_MIN_REL_DB = -16.0
FLOOR_DB = -20.0
FILL_BARS = 2
MIN_BARS = 2


def stem_path(cache_dir: str, track_path: str) -> str | None:
    from .allin1_backend import cache_name
    p = os.path.join(cache_dir, "demix", "htdemucs", cache_name(track_path), "vocals.wav")
    return p if os.path.exists(p) else None


def vocal_bars(vocals_wav: str, mix: np.ndarray, sr: int, bar_times: np.ndarray, bar: float) -> np.ndarray:
    v, _ = librosa.load(vocals_wav, sr=sr, mono=True)
    n = min(len(v), len(mix))

    def db(x):
        return np.array([10 * np.log10(np.mean(x[int(a * sr):min(n, int((a + bar) * sr))] ** 2) + 1e-12)
                         if int(a * sr) < n else -120.0 for a in bar_times])
    vd, md = db(v[:n]), db(mix[:n])
    rel = vd - md
    loud = md > md.max() - 12            # judge only where the track plays (not in fades / silence)
    if loud.sum() < 2 or np.sort(rel[loud])[-2] < TRACK_MIN_REL_DB:
        return np.zeros(len(bar_times), bool)
    on = (rel > REL_DB) & (vd > vd.max() + FLOOR_DB)
    # fill short gaps, then drop short runs
    idx = np.nonzero(on)[0]
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= FILL_BARS + 1:
            on[a:b] = True
    out = on.copy()
    k = 0
    while k < len(on):
        if on[k]:
            j = k
            while j < len(on) and on[j]:
                j += 1
            if j - k < MIN_BARS:
                out[k:j] = False
            k = j
        else:
            k += 1
    return out


def regions(on: np.ndarray) -> list[tuple[int, int]]:
    """[(start_bar, end_bar)) runs of True."""
    r, k = [], 0
    while k < len(on):
        if on[k]:
            j = k
            while j < len(on) and on[j]:
                j += 1
            r.append((k, j))
            k = j
        else:
            k += 1
    return r


PICKUP_DB = -14.0       # a beat this close to the passage's level already belongs to the vocal


def entry_bars(runs, vocals_wav: str, bar_times: np.ndarray, bar: float, bounds, first_bar: int = 0):
    """Vocal passages with their start moved to where a DJ would press the pad: first back to the bar in
    which the voice really starts (never mid-word), then back to the phrase line if that is at most 2 bars
    earlier. Phrase lines: every 4 bars, counted from the start of the section. Ends stay."""
    if not runs:
        return []
    v, sr = librosa.load(vocals_wav, sr=11025, mono=True)

    def db(t0, t1):
        x = v[max(0, int(t0 * sr)):max(0, int(t1 * sr))]
        return 10 * np.log10(np.mean(x ** 2) + 1e-12) if len(x) else -120.0
    out, prev = [], first_bar
    for a, b in runs:
        t = float(bar_times[a])
        level = np.percentile([db(bar_times[k], bar_times[k] + bar) for k in range(a, b)], 75)
        if a > prev and db(t - bar / 4, t) > level + PICKUP_DB:       # sung into the bar line
            a -= 1
        line = max((x for x in list(bounds) + [first_bar] if x <= a), default=first_bar)
        off = (a - line) % 4
        if off in (1, 2) and a - off >= prev:
            a -= off
        out.append((a, b))
        prev = b
    return out


def best_acapella(on: np.ndarray, share: np.ndarray, sections, min_share: float = 0.8) -> tuple[int, int] | None:
    """The best run of >= 2 bars where the voice is (almost) alone: vocals >= 80% of the power, i.e. 6 dB over
    everything else. Longer is better; breaks and builds are where producers put them, so they win ties."""
    n = min(len(on), len(share))
    best, score = None, 0.0
    for a, b in regions((share[:n] >= min_share) & on[:n]):
        if b - a < 2:
            continue
        thin = any(s.label in ("Break", "Build") and s.start_bar <= a < s.end_bar for s in sections)
        q = min(b - a, 16) * float(share[a:b].mean()) * (1.5 if thin else 1.0)
        if q > score:
            best, score = (int(a), int(b)), q
    return best
