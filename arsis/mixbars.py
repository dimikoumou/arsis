"""Per-bar arrangement features measured straight from the song: no stem separation, no AI models.

The same questions as before (is the kick in, is the bass in, how busy are the hats, do the highs rise),
answered with ordinary signal processing: the spectrogram is split into hits (percussive) and tones (harmonic)
by median filtering, and the kick is looked for in the lows of the hits, right after every beat of the grid.
All levels are dB relative to the song's own loud level (90th percentile bar), so 0 = "fully in"."""
from __future__ import annotations

import librosa
import numpy as np
import scipy.ndimage
import scipy.signal

FLOOR, NFFT, HOP = -60.0, 2048, 256
KICK_DOWN = 9.0


def _db(p):
    return 10 * np.log10(np.asarray(p) + 1e-12)


def _rel(db):
    return np.maximum(db - np.percentile(db, 90), FLOOR)


def _bars(p, t, edges):
    """Mean of p (per frame) per interval between edges."""
    c = np.r_[0.0, np.cumsum(p, dtype=np.float64)]
    i = np.searchsorted(t, edges)
    n = np.diff(i)
    return np.where(n > 0, (c[i[1:]] - c[i[:-1]]) / np.maximum(n, 1), 0.0)


def bar_mix(y, sr, bar_times, bar):
    n = len(bar_times)
    edges = np.r_[bar_times, bar_times[-1] + bar]
    S = np.square(np.abs(librosa.stft(y, n_fft=NFFT, hop_length=HOP)), dtype=np.float32)
    f0 = librosa.fft_frequencies(sr=sr, n_fft=NFFT)
    t = np.arange(S.shape[1]) * HOP / sr
    # narrow bands first (every bin in the lows, a sixth of an octave above): the split below gets 50 times faster
    cuts = np.r_[0:24, np.round(24 * 2 ** (np.arange(0, 33) / 6)).astype(int)]
    cuts = np.unique(np.r_[cuts[cuts < len(f0)], len(f0)])
    f = f0[cuts[:-1]]
    S = np.add.reduceat(S, cuts[:-1], axis=0)
    tone = scipy.ndimage.median_filter(S, size=(1, 15), mode="nearest")          # steady in time
    hits = scipy.ndimage.median_filter(S, size=(9, 1), mode="nearest")           # wide in pitch
    share = tone / (tone + hits + 1e-12)
    H, P = S * share, S * (1 - share)
    band = lambda X, lo, hi: X[(f >= lo) & (f < hi)].sum(axis=0, dtype=np.float64)
    out = {}
    for k, X, lo, hi in (("rms", S, 0, 1e9), ("low", S, 20, 120), ("mid", S, 200, 4000), ("high", S, 4000, 1e9),
                         ("bass", H, 30, 250), ("other", H, 250, 8000), ("perc", P, 200, 1e9)):
        out[k] = _rel(_db(_bars(band(X, lo, hi), t, edges)))
    out["vocals"] = out["other"]
    out["air"] = out["high"] - out["mid"]
    # kick: how much the lows jump at each beat line, on the raw samples (sharper in time than a spectrogram)
    lowp = scipy.signal.sosfiltfilt(scipy.signal.butter(4, [35, 130], "band", fs=sr, output="sos"), y)
    env = np.convolve(np.square(lowp), np.ones(int(.02 * sr)) / int(.02 * sr), "same")
    beats = (bar_times[:, None] + np.arange(4)[None, :] * bar / 4).ravel()
    beat = bar / 4

    def at(a, b, how):
        i, j = max(0, int(a * sr)), max(1, int(b * sr))
        return how(env[i:j]) if i < len(env) and j > i else 0.0
    peak = np.array([at(b - .02, b + .30 * beat, np.max) for b in beats])
    before = np.array([at(b - .30 * beat, b - .03, np.min) for b in beats])
    after = np.array([at(b + .35 * beat, b + .7 * beat, np.min) for b in beats])
    hit = _db(np.maximum(peak - np.minimum(before, after), 0))
    ref = np.percentile(hit, 85)
    out["kick_beats"] = (hit > ref - KICK_DOWN).reshape(n, 4).sum(axis=1).astype(float)
    out["kick"] = np.maximum(_db(np.power(10, hit.reshape(n, 4) / 10).mean(axis=1)) - ref, FLOOR)
    # busyness of snares and hats
    e = _db(band(P, 200, 1e9))
    e = np.maximum(e, np.percentile(e, 95) - 45)
    rise = np.maximum(e[2:] - e[:-2], 0)
    pk, _ = scipy.signal.find_peaks(rise, height=6, distance=5)
    out["onsets"] = np.histogram(t[pk + 1], bins=edges)[0].astype(float)
    out["own"] = np.ones(n)                 # tells the labeller these are measured on the whole mix
    return {k: v[:n] for k, v in out.items()}


def impacts(B: dict) -> dict[int, float]:
    """{bar: strength 0..1}: bars where the beat slams back in after being away. The most reliable phrase line a
    dance track has, so the segmentation is told about them (it decides which 8-bar grid the song is on)."""
    full = (B["kick_beats"] >= 3) & (B["kick"] >= -4) & (B["low"] >= -4)
    out, away = {}, 0
    for k in range(len(full)):
        if full[k]:
            jump = B["low"][k] - B["low"][k - 1] if k else 0.0
            if away and jump >= 3 and full[k:k + 4].mean() >= .75:
                out[k] = min(1.0, .55 + .15 * min(away, 3))
            away = 0
        else:
            away += 1
    return out


def exits(B: dict) -> dict[int, float]:
    """{bar: strength}: near the end, bars where melody and voice step back while the beat goes on: the outro."""
    m, out = B["mid"], {}
    step = np.array([m[max(0, k - 4):k].mean() - m[k:k + 4].mean() if 4 <= k <= len(m) - 4 else 0.0 for k in range(len(m))])
    for k in range(4, len(m) - 4):
        if len(m) - k <= 40 and step[k] >= 2 and step[k] == step[max(0, k - 3):k + 4].max() and B["kick_beats"][k:k + 4].mean() >= 3:
            out[k] = min(.8, .3 + step[k] / 10)
    return out


def lead_novelty(nov: np.ndarray, hits: dict[int, float]) -> np.ndarray:
    """The change curve with the impacts on top, and nothing right beside them."""
    nov = nov.copy()
    top = max(float(np.percentile(nov, 98)), 1e-6)
    for k, v in hits.items():
        if k < len(nov):
            nov[max(0, k - 2):k + 3] *= .3
            nov[k] = 1.6 * v * top
    return nov
