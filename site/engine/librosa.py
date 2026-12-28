"""The few librosa functions the engine uses, in plain numpy, so it can run inside a web page.
Same results as librosa (tests/test_web.py compares them). Rewritten from librosa, ISC licence,
Copyright (c) 2013-2026 librosa development team."""
import sys
import types

import numpy as np

_BLOCK = 512


def fft_frequencies(*, sr=22050, n_fft=2048):
    return np.fft.rfftfreq(n_fft, 1.0 / sr)


def frames_to_time(frames, *, sr=22050, hop_length=512):
    return np.asarray(frames) * hop_length / float(sr)


def time_to_frames(times, *, sr=22050, hop_length=512):
    return np.floor((np.asarray(times) * sr).astype(int) // hop_length).astype(int)


def stft(y, *, n_fft=2048, hop_length=512):
    w = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n_fft) / n_fft)).astype(np.float32)
    y = np.pad(np.asarray(y, np.float32), n_fft // 2)
    f = np.lib.stride_tricks.as_strided(y, (1 + (len(y) - n_fft) // hop_length, n_fft),    # a full sliding view is
                                        (hop_length * y.itemsize, y.itemsize), writeable=False)   # too big for a 32-bit browser
    out = np.empty((1 + n_fft // 2, len(f)), np.complex64)
    for i in range(0, len(f), _BLOCK):
        out[:, i:i + _BLOCK] = np.fft.rfft(f[i:i + _BLOCK] * w, axis=1).T
    return out


def power_to_db(S, *, amin=1e-10, top_db=80.0):
    db = 10.0 * np.log10(np.maximum(amin, S))
    return np.maximum(db, db.max() - top_db)


def _norm(S, p):
    length = np.abs(S).max(axis=0, keepdims=True) if p == np.inf else np.sqrt(np.square(S).sum(axis=0, keepdims=True))
    return S / np.where(length < np.finfo(np.float32).tiny, 1.0, length)


def _octs(f, tuning=0.0):
    return np.log2(f / (440.0 * 2.0 ** (tuning / 12) / 16))


def _tuning(S, sr, n_fft):
    f = fft_frequencies(sr=sr, n_fft=n_fft)
    ks = np.nonzero((f >= 150.0) & (f < min(4000.0, sr / 2)))[0]
    lo, hi = ks[0], ks[-1] + 1
    mid, down, up = S[lo:hi], S[lo - 1:hi - 1], S[lo + 1:hi + 1]
    k, t = np.nonzero((mid > down) & (mid >= up) & (mid > 0.1 * S.max(axis=0)))
    if not len(k):
        return 0.0
    c, a_, b_ = mid[k, t], up[k, t], down[k, t]
    a, b = a_ + b_ - 2 * c, 0.5 * (a_ - b_)
    ok = np.abs(b) < np.abs(a)
    shift = np.zeros_like(b)
    np.divide(-b, a, out=shift, where=ok)
    pitch, mag = (k + lo + shift) * float(sr) / n_fft, c + 0.5 * b * shift
    pitch = pitch[mag >= np.median(mag)]
    res = np.mod(12 * _octs(pitch), 1.0)
    res[res >= 0.5] -= 1.0
    n, edges = np.histogram(res, np.linspace(-0.5, 0.5, 101))
    return float(edges[np.argmax(n)])


def _chroma_bank(sr, n_fft, tuning):
    b = 12 * _octs(np.linspace(0, sr, n_fft, endpoint=False)[1:], tuning)
    b = np.r_[b[0] - 18, b]
    width = np.r_[np.maximum(np.diff(b), 1.0), 1]
    D = np.remainder(np.subtract.outer(b, np.arange(12.0)).T + 126, 12) - 6
    w = _norm(np.exp(-0.5 * (2 * D / width) ** 2), 2) * np.exp(-0.5 * ((b / 12 - 5) / 2) ** 2)
    return np.roll(w, -3, axis=0)[:, :1 + n_fft // 2].astype(np.float32)


def chroma_stft(*, S, sr=22050):
    n_fft = 2 * (S.shape[0] - 1)
    return _norm(_chroma_bank(sr, n_fft, _tuning(S, sr, n_fft)) @ S, np.inf)


def _mel(hz):
    hz = np.asarray(hz, float)
    return np.where(hz >= 1000, 15 + np.log(np.maximum(hz, 1e-9) / 1000) / (np.log(6.4) / 27), hz * 3 / 200)


def _hz(mel):
    return np.where(mel >= 15, 1000 * np.exp(np.log(6.4) / 27 * (mel - 15)), mel * 200 / 3)


def melspectrogram(*, S, sr=22050, n_mels=128):
    f = fft_frequencies(sr=sr, n_fft=2 * (S.shape[0] - 1))
    m = _hz(np.linspace(_mel(0), _mel(sr / 2), n_mels + 2))
    d, r = np.diff(m), np.subtract.outer(m, f)
    w = np.maximum(0, np.minimum(-r[:-2] / d[:-1, None], r[2:] / d[1:, None]))
    return (w * (2 / (m[2:] - m[:-2]))[:, None]).astype(np.float32) @ S


def mfcc(*, S, n_mfcc=20):
    n = S.shape[0]
    M = np.cos(np.pi * np.outer(np.arange(n_mfcc), 2 * np.arange(n) + 1) / (2 * n)) * np.sqrt(2 / n)
    M[0] /= np.sqrt(2)
    return M @ S


def onset_strength(*, S, sr=22050, n_fft=2048, hop_length=512):
    e = np.maximum(0.0, S[:, 1:] - S[:, :-1]).mean(axis=0)
    return np.pad(e, (1 + n_fft // (2 * hop_length), 0))[:S.shape[1]]


def sync(data, idx, *, aggregate=np.mean, pad=True, axis=-1):
    n, idx = data.shape[1], np.asarray(idx)
    idx = np.unique(np.r_[0, n, np.clip(idx, 0, n)]) if pad else np.unique(idx[(idx >= 0) & (idx <= n)])
    return np.stack([aggregate(data[:, a:b], axis=1) for a, b in zip(idx[:-1], idx[1:])], axis=1)


for _n, _f in (("feature", (chroma_stft, melspectrogram, mfcc)), ("onset", (onset_strength,)), ("util", (sync,))):
    _m = types.ModuleType("librosa." + _n)
    for _x in _f:
        setattr(_m, _x.__name__, _x)
    globals()[_n] = sys.modules["librosa." + _n] = _m
