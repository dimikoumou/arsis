"""Key and key changes (build list C8): Krumhansl-Kessler key profiles against the track's chroma,
globally and in sliding windows of KEY_WINDOW_BARS. Names follow rekordbox ("Fm", "Db"), plus Camelot.
"""
from __future__ import annotations

import librosa
import numpy as np

_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_NAMES = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
_MIN_NAMES = ["Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm"]
# Camelot: major = "B", minor = "A"; C major = 8B, A minor = 8A, a fifth up = +1
_CAM_MAJ = {(7 * i) % 12: f"{(8 + i - 1) % 12 + 1}B" for i in range(12)}
_CAM_MIN = {(9 + 7 * i) % 12: f"{(8 + i - 1) % 12 + 1}A" for i in range(12)}

KEY_WINDOW_BARS = 32
MIN_CHANGE_BARS = 32          # a different key must hold this long to count as a key change
MIN_MARGIN = 0.05             # winner must beat the runner-up correlation by this much


def _scores(chroma_mean: np.ndarray) -> np.ndarray:
    """24 correlations: 0-11 major (tonic C..B), 12-23 minor."""
    c = chroma_mean - chroma_mean.mean()
    out = []
    for prof in (_MAJ, _MIN):
        for t in range(12):
            p = np.roll(prof, t)
            p = p - p.mean()
            out.append(float(c @ p / (np.linalg.norm(c) * np.linalg.norm(p) + 1e-9)))
    return np.array(out)


def name(k: int) -> tuple[str, str]:
    return (_NAMES[k], _CAM_MAJ[k]) if k < 12 else (_MIN_NAMES[k - 12], _CAM_MIN[k - 12])


def chroma(y: np.ndarray, sr: int, hop: int = 2048) -> tuple[np.ndarray, np.ndarray]:
    import scipy.ndimage
    n, h = 4096, 1024
    S = librosa.stft(y, n_fft=n, hop_length=h)              # drums out: keep what is steady in time
    top = int(5000 * n / sr)                                # the notes that matter for the key are below this
    M = np.abs(S[:top]).astype(np.float32)
    tone = scipy.ndimage.median_filter(M, size=(1, 9), mode="nearest")
    hits = scipy.ndimage.median_filter(M, size=(9, 1), mode="nearest")
    S[:top] *= tone > hits
    S[top:] = 0
    yh = librosa.istft(S, hop_length=h, n_fft=n, length=len(y))
    C = librosa.feature.chroma_cqt(y=yh, sr=sr, hop_length=hop)
    return C, librosa.frames_to_time(np.arange(C.shape[1]), sr=sr, hop_length=hop)


def estimate(C: np.ndarray, t: np.ndarray, bar_times: np.ndarray, bar: float):
    """-> (global key index, confidence margin, [(bar, key index)] key changes after the start)."""
    sc = _scores(C.mean(axis=1))
    order = np.argsort(sc)[::-1]
    g, margin = int(order[0]), float(sc[order[0]] - sc[order[1]])
    # windowed keys every 8 bars, then keep only changes that hold MIN_CHANGE_BARS
    win = []
    for b0 in range(0, max(1, len(bar_times) - KEY_WINDOW_BARS // 2), 8):
        a, e = bar_times[b0], bar_times[b0] + KEY_WINDOW_BARS * bar
        m = (t >= a) & (t < e)
        if m.sum() < 8:
            continue
        s = _scores(C[:, m].mean(axis=1))
        o = np.argsort(s)[::-1]
        win.append((b0, int(o[0]) if s[o[0]] - s[o[1]] >= MIN_MARGIN else None))
    changes, cur, run_start, run_key = [], g, None, None
    for b0, k in win:
        if k is None or k == cur:
            run_key = None
            continue
        if k != run_key:
            run_key, run_start = k, b0
        if b0 + KEY_WINDOW_BARS - run_start >= MIN_CHANGE_BARS + KEY_WINDOW_BARS - 8:
            changes.append((run_start, k))
            cur, run_key = k, None
    return g, margin, changes


_ENH = {"C#": "Db", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb", "Cb": "B", "Fb": "E", "E#": "F", "B#": "C"}


def camelot_of(key_name: str) -> str | None:
    """Camelot code for a key name as rekordbox writes it ("Fm", "F#m", "Gbm", "Db", ...)."""
    k = key_name.strip()
    minor = k.endswith("m")
    root = k[:-1] if minor else k
    root = _ENH.get(root, root)
    if root not in _NAMES:
        return None
    i = _NAMES.index(root)
    return _CAM_MIN[i] if minor else _CAM_MAJ[i]
