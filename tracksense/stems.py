"""Per-bar arrangement features from the Demucs stems (HANDOFF Part 8.2).

The allin1 backend already leaves drums / bass / other / vocals stems in cache/demix/htdemucs/<track>/.
From those: is the kick in, is the bass in, how busy are the snares and hats, do the highs rise.
All levels are dB relative to the stem's own loud level (90th percentile bar), so 0 = "fully in",
-20 = practically gone, whatever the track's loudness.
"""
from __future__ import annotations

import os

import numpy as np
import scipy.signal

FLOOR = -60.0
STEMS = ("drums", "bass", "other", "vocals")


def stems_dir(cache_dir: str, track_path: str) -> str | None:
    from .allin1_backend import cache_name
    d = os.path.join(cache_dir, "demix", "htdemucs", cache_name(track_path))
    return d if all(os.path.exists(os.path.join(d, f"{s}.wav")) for s in STEMS) else None


def _load(path: str) -> tuple[np.ndarray, int]:
    import soundfile as sf
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    return x, sr


def _bar_ms(x: np.ndarray, sr: int, edges: np.ndarray) -> np.ndarray:
    """Mean square per interval between `edges` (s)."""
    c = np.r_[0.0, np.cumsum(np.square(x, dtype=np.float64))]
    i = np.clip((edges * sr).astype(int), 0, len(x))
    n = np.diff(i)
    return np.where(n > 0, (c[i[1:]] - c[i[:-1]]) / np.maximum(n, 1), 0.0)


def _db(p) -> np.ndarray:
    return 10 * np.log10(np.asarray(p) + 1e-12)


def _rel(db: np.ndarray) -> np.ndarray:
    return np.maximum(db - np.percentile(db, 90), FLOOR)


def bar_stems(d: str, bar_times: np.ndarray, bar: float) -> dict:
    """Arrays of one value per bar (see module docstring)."""
    n = len(bar_times)
    edges = np.r_[bar_times, bar_times[-1] + bar]
    out, mix, power = {}, None, {}
    for s in STEMS:
        x, sr = _load(os.path.join(d, f"{s}.wav"))
        mono = x.mean(axis=1)
        mix = x if mix is None else mix[:min(len(mix), len(x))] + x[:min(len(mix), len(x))]
        power[s] = _bar_ms(mono, sr, edges)
        out[s] = _rel(_db(power[s]))
        if s == "drums":
            drums = mono
    mono = mix.mean(axis=1)
    out["rms"] = _rel(_db(_bar_ms(mono, sr, edges)))
    total = sum(power.values()) + 1e-12
    for s in STEMS:
        out[f"{s}_share"] = power[s] / total

    # --- kick: low end of the drums stem, per beat (attack window just after each beat line)
    lowp = scipy.signal.sosfiltfilt(scipy.signal.butter(4, 110, "low", fs=sr, output="sos"), drums)
    beats = (bar_times[:, None] + np.arange(4)[None, :] * bar / 4).ravel()
    w = 0.40 * bar / 4
    kb = np.array([_db(np.mean(np.square(lowp[max(0, int((t - 0.03) * sr)):max(1, int((t + w) * sr))]) + 0.0))
                   if t * sr < len(lowp) else -120.0 for t in beats])
    kref = np.percentile(kb, 85)
    out["kick_beats"] = (kb > kref - 12).reshape(n, 4).sum(axis=1).astype(float)    # 0..4
    out["kick"] = np.maximum(_bar_db_beats(kb, n) - kref, FLOOR)

    # --- snare / clap / hat activity: drums above 200 Hz, onsets per bar and level
    high = scipy.signal.sosfilt(scipy.signal.butter(4, 200, "high", fs=sr, output="sos"), drums)
    hop = 441                                                        # 10 ms at 44.1 kHz
    m = len(high) // hop
    env = _db(np.square(high[:m * hop]).reshape(m, hop).mean(axis=1))
    env = np.maximum(env, np.percentile(env, 95) - 45)
    rise = np.maximum(env[2:] - env[:-2], 0)
    pk, _ = scipy.signal.find_peaks(rise, height=6, distance=5)
    tpk = (pk + 1) * hop / sr
    out["onsets"] = np.histogram(tpk, bins=edges)[0].astype(float)
    out["perc"] = _rel(_db(_bar_ms(high, sr, edges)))

    # --- mix bands: sub/kick/bass, air (risers, noise), brightness, stereo width
    lo = scipy.signal.sosfilt(scipy.signal.butter(4, 120, "low", fs=sr, output="sos"), mono)
    hi = scipy.signal.sosfilt(scipy.signal.butter(4, 4000, "high", fs=sr, output="sos"), mono)
    md = scipy.signal.sosfilt(scipy.signal.butter(2, [200, 4000], "band", fs=sr, output="sos"), mono)
    out["low"], out["high"] = _rel(_db(_bar_ms(lo, sr, edges))), _rel(_db(_bar_ms(hi, sr, edges)))
    out["mid"] = _rel(_db(_bar_ms(md, sr, edges)))
    out["air"] = out["high"] - out["mid"]                            # brightness, independent of level
    side = (mix[:, 0] - mix[:, 1]) / 2
    out["width"] = _db(_bar_ms(side, sr, edges)) - _db(_bar_ms(mono, sr, edges))
    return {k: v[:n] for k, v in out.items()}


def _bar_db_beats(kb: np.ndarray, n: int) -> np.ndarray:
    return _db(np.power(10, kb.reshape(n, 4) / 10).mean(axis=1))
