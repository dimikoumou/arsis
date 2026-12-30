"""Arsis core analysis: grid -> bar features -> novelty -> phrase-constrained segmentation -> labels -> cues.

Everything after the grid works in BARS, not audio frames.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import collections
import dataclasses
import librosa
import numpy as np
import scipy.ndimage

from . import gridfix, presets
from .presets import NEVER, Candidate, pick, slot_pick, vocal_style

SR = 22050
HOP = 512
N_FFT = 2048


# --------------------------------------------------------------------------- data

@dataclass
class Grid:
    bpm: float
    first_beat: float          # time (s) of beat 0 of the fitted grid
    downbeat: float            # time (s) of the first downbeat (bar 1, beat 1)
    downbeat_confidence: float # margin of the winning phase over the runner-up (0..1-ish)
    source: str                # "estimated" | "rekordbox" | "user"
    kick_error_ms: dict | None = None   # how well the grid sits on the kick attacks

    @property
    def beat_period(self) -> float:
        return 60.0 / self.bpm

    @property
    def bar_period(self) -> float:
        return 4 * self.beat_period


@dataclass
class Section:
    start_bar: int
    end_bar: int
    start: float
    end: float
    label: str
    intensity: float


@dataclass
class Cue:
    time: float
    name: str
    label: str
    hot: int | None            # 0..7 = pad A..H, None = memory cue only
    end: float | None = None   # set = a loop (memory loop if hot is None)
    conf: float | None = None  # confidence 0..1 (boundary strength at a section start); None on a pad = he put it there
    was: float | None = None   # where it was before a habit moved it

    @property
    def heard(self) -> float:
        return self.time if self.was is None else self.was


@dataclass
class ExternalStructure:
    """Section structure from another analyser , in seconds.
    boundaries: section start times; segments: (start, end, label) in Arsis vocabulary or None."""
    boundaries: list
    segments: list
    source: str
    labels: str = "model"        # "model": keep the external labels | "rules": relabel with label_sections
    strengths: list | None = None  # per boundary, 0..1 (e.g. 1.0 where the label changes); default 1.0


@dataclass
class Analysis:
    path: str
    duration: float
    grid: Grid
    n_bars: int
    bar_times: list
    sections: list = field(default_factory=list)
    cues: list = field(default_factory=list)
    phrase_phase: int = 0
    backend: str = "rules"
    # arrays kept for plotting / debugging (not serialised)
    vocals: list = field(default_factory=list)   # [(start_bar, end_bar, start_s, end_s)] vocal passages
    key: str | None = None            # e.g. "Fm" (rekordbox notation)
    camelot: str | None = None        # e.g. "4A"
    key_margin: float = 0.0           # winner - runner-up correlation (confidence)
    beat_clarity: float = 0.0         # how clearly the onsets follow the grid (steady beat; ~1 = none)
    flags: list = field(default_factory=list)       # reasons to check this track ("Check cues")
    refused: str | None = None        # why Arsis wrote no cues for this track
    confidence: dict = field(default_factory=dict)  # per-aspect numbers behind the flags
    candidates: list = field(default_factory=list)  # every point that can get a pad (presets.Candidate)
    memory_all: list = field(default_factory=list)  # every memory cue before the limit, to cue again without listening
    vocal_style: str = ""             # "festival" (vocals in breaks/builds) | "vocal" (in the drops) | ""
    novelty: np.ndarray | None = None
    ssm: np.ndarray | None = None
    bar_feats: dict | None = None

    def to_dict(self):
        return {
            "path": self.path,
            "backend": self.backend,
            "duration": self.duration,
            "grid": asdict(self.grid) if self.grid is not None else None,
            "n_bars": self.n_bars,
            "phrase_phase": self.phrase_phase,
            "sections": [asdict(s) for s in self.sections],
            "cues": [asdict(c) for c in self.cues],
            "vocals": self.vocals,
            "key": self.key, "camelot": self.camelot, "key_margin": self.key_margin,
            "beat_clarity": self.beat_clarity, "flags": self.flags, "refused": self.refused,
            "confidence": self.confidence,
            "candidates": [asdict(c) for c in self.candidates], "vocal_style": self.vocal_style,
            "memory_all": self.memory_all,
        }


# --------------------------------------------------------------------------- 1. grid

def _fold_bpm(bpm: float, lo: float = 88.0, hi: float = 176.0) -> float:
    while bpm < lo:
        bpm *= 2
    while bpm >= hi:
        bpm /= 2
    return bpm


def _fold(env: np.ndarray, frame_t: np.ndarray, period: float, phase0: float, nbins: int = 48) -> np.ndarray:
    """Mean of env per position within the beat (nbins bins), for a grid of the given period."""
    b = (((frame_t - phase0) / period) % 1 * nbins).astype(int) % nbins
    return np.bincount(b, weights=env, minlength=nbins) / np.maximum(np.bincount(b, minlength=nbins), 1)


def _scan_tempo(oenv: np.ndarray, frame_t: np.ndarray, lo: float = 88.0, hi: float = 176.0) -> float:
    """BPM whose beat-folded onset profile is sharpest (max of the 3-bin smoothed profile / mean)."""
    def sharp(b):
        prof = _fold(oenv, frame_t, 60.0 / b, 0.0, 32)
        sm = np.convolve(np.r_[prof[-1], prof, prof[0]], np.ones(3) / 3, "valid")
        return sm.max() / (prof.mean() + 1e-9)
    coarse = np.arange(lo, hi, 0.05)
    best = float(coarse[int(np.argmax([sharp(b) for b in coarse]))])
    fine = np.arange(best - 0.06, best + 0.0601, 0.002)
    sc = np.array([sharp(b) for b in fine])
    bpm = float(fine[int(np.argmax(sc))])
    for tidy in (round(bpm), round(bpm, 1), round(bpm, 2)):  # most dance music is made at a tidy tempo
        if abs(tidy - bpm) <= 0.06 and sharp(tidy) >= 0.97 * sc.max():
            return float(tidy)
    return round(bpm, 3)


def estimate_grid(y: np.ndarray, sr: int, S_pow: np.ndarray, oenv: np.ndarray) -> Grid:
    """Constant-tempo beat grid + downbeat phase. Assumes a 4/4 track at steady tempo (house, most pop edits)."""
    duration = len(y) / sr
    frame_t = librosa.frames_to_time(np.arange(len(oenv)), sr=sr, hop_length=HOP)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    low_env = np.log1p(S_pow[freqs < 200].sum(axis=0))
    low_env = np.maximum(0, np.diff(low_env, prepend=low_env[0]))          # low-band (kick/bass) onsets

    # 1. Tempo: the BPM at which the onsets, folded onto one beat, form the sharpest peak, scanned over
    #    88-176 BPM (no dependence on a beat tracker's first guess, which was 3 BPM off on a 120 track).
    bpm = _scan_tempo(oenv, frame_t)
    period = 60.0 / bpm

    # 2. Beat phase: the broadband onset peak can be the OFF-beat (open hi-hats in house are louder
    #    than the kick in broadband flux). Keep the broadband phase or move it half a beat, whichever
    #    puts more LOW-band onset energy (kick, bass) on the beat. Then re-centre within ±0.12 beat.
    prof_b = _fold(oenv, frame_t, period, 0.0)
    prof_l = _fold(low_env, frame_t, period, 0.0)
    nb = len(prof_b)
    i0 = int(np.argmax(np.convolve(np.r_[prof_b[-1], prof_b, prof_b[0]], np.ones(3), "valid")))
    near = lambda prof, i: prof[[(i - 1) % nb, i % nb, (i + 1) % nb]].max()
    if near(prof_l, i0 + nb // 2) > near(prof_l, i0):
        i0 = (i0 + nb // 2) % nb
    w = int(round(0.12 * nb))
    cand = [(i0 + d) % nb for d in range(-w, w + 1)]
    both = prof_b / prof_b.mean() + prof_l / prof_l.mean()
    i0 = max(cand, key=lambda i: both[i])
    offset = (i0 + 0.5) / nb * period

    # Millisecond refinement against the kick drum. The onset curve above has 23 ms frames and
    # lags the true attack; here we find each kick's attack at ~1.5 ms resolution and fit the grid
    # t_k = offset + k*period to those attack times directly (robust least squares).
    bpm, offset, kick_stats = _fit_grid_to_kicks(y, sr, 60.0 / period, offset)
    period = 60.0 / bpm
    beat_times = np.arange(offset, duration, period)

    # Downbeat phase (which of every 4 beats is "1"):
    # harmony and the bass tend to change on the downbeat, so score each phase by
    # beat-to-beat chroma change + low-band onset at those beats.
    beat_frames = librosa.time_to_frames(beat_times, sr=sr, hop_length=HOP)
    chroma = librosa.feature.chroma_stft(S=S_pow, sr=sr)
    # pad=False -> column i is the span [beat i, beat i+1)
    cb = librosa.util.sync(chroma, beat_frames, aggregate=np.mean, pad=False)
    cb = cb / (np.linalg.norm(cb, axis=0, keepdims=True) + 1e-9)
    chroma_change = np.r_[0, 1 - np.sum(cb[:, 1:] * cb[:, :-1], axis=0)]

    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    low = np.log1p(S_pow[freqs < 150].sum(axis=0))
    low_on = np.maximum(0, np.diff(low, prepend=low[0]))
    # low-band onset AT each beat: a window centred on the beat line (the onset curve peaks slightly
    # before the attack, so a span starting at the beat would credit the kick to the previous beat)
    half = max(1, int(round(0.125 * period * sr / HOP)))
    lb = np.array([low_on[max(0, f - half):f + half + 1].max() if f < len(low_on) else 0.0
                   for f in beat_frames])[:-1]

    n = min(len(chroma_change), len(lb))
    z = lambda v: (v - v.mean()) / (v.std() + 1e-9)
    score = z(chroma_change[:n]) + 0.5 * z(lb[:n])
    phase_scores = np.array([score[p::4].mean() for p in range(4)])
    order = np.argsort(phase_scores)[::-1]
    p = int(order[0])
    conf = float(phase_scores[order[0]] - phase_scores[order[1]])

    return Grid(bpm=round(float(bpm), 3), first_beat=float(offset),
                downbeat=float(beat_times[p]), downbeat_confidence=round(conf, 3), source="estimated",
                kick_error_ms=kick_stats)


def from_the_top(y, sr, grid: Grid) -> Grid:
    """A song that starts on its first kick has that kick at 0:00, half a window too early to be counted as a beat. The
    first bar then looks like a pickup. If the music is already going there, bar 1 is that bar."""
    def level(t):
        x = y[max(0, int(t * sr)):int((t + grid.bar_period) * sr)]
        return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0
    if grid.downbeat_confidence < .5 and grid.first_beat % grid.beat_period < .15 or \
            grid.downbeat_confidence < .5 and grid.beat_period - grid.first_beat % grid.beat_period < .06:
        # not sure which beat is the 1, and the song starts on a beat: then it starts on the 1, as dance music does
        first = grid.first_beat % grid.beat_period
        first -= grid.beat_period if grid.beat_period - first < .06 else 0
        if level(max(0, first)) > .5 * level(grid.downbeat):
            grid = dataclasses.replace(grid, downbeat=first)
    while grid.downbeat - grid.bar_period > -0.06 and \
            level(grid.downbeat - grid.bar_period) > .5 * level(grid.downbeat):
        grid = dataclasses.replace(grid, downbeat=grid.downbeat - grid.bar_period)
    return grid


def kick_onsets(y: np.ndarray, sr: int, hop: int = 32) -> tuple[np.ndarray, np.ndarray]:
    """Kick-attack curve at hop/sr resolution (~1.5 ms): rise of log energy below ~120 Hz."""
    import scipy.signal
    sos = scipy.signal.butter(4, 120, btype="low", fs=sr, output="sos")
    lowp = scipy.signal.sosfiltfilt(sos, y)       # zero-phase: no filter delay
    n = len(lowp) // hop
    e = np.log(np.square(lowp[: n * hop]).reshape(n, hop).mean(axis=1) + 1e-10)
    e = scipy.ndimage.uniform_filter1d(e, 3)
    rise = np.maximum(np.diff(e, prepend=e[0]), 0)
    t = (np.arange(n) + 0.5) * hop / sr
    return t, rise


def _fit_grid_to_kicks(y, sr, bpm, offset, win=0.06):
    t, rise = kick_onsets(y, sr)
    period = 60.0 / bpm
    beats = np.arange(offset % period, t[-1] - win, period)
    thr = np.percentile(rise, 90)
    k_idx, k_t = [], []
    for k, b in enumerate(beats):
        m = (t > b - win) & (t < b + win)
        if m.any() and rise[m].max() > thr:
            k_idx.append(k)
            k_t.append(t[m][np.argmax(rise[m])])
    k_idx, k_t = np.array(k_idx, float), np.array(k_t)
    if len(k_t) < 32:                              # no steady kick: keep the coarse grid
        return bpm, offset, None
    A = np.vstack([k_idx, np.ones_like(k_idx)]).T
    keep = np.ones(len(k_t), bool)
    for _ in range(3):
        sol = np.linalg.lstsq(A[keep], k_t[keep], rcond=None)[0]
        res = k_t - A @ sol
        mad = np.median(np.abs(res[keep] - np.median(res[keep]))) + 1e-4
        keep = np.abs(res) < 4 * mad + 0.003
    p_fit, off_fit = sol
    bpm_fit = 60.0 / p_fit
    snap = round(bpm_fit) if abs(bpm_fit - round(bpm_fit)) < 0.01 else (
        round(bpm_fit, 1) if abs(bpm_fit - round(bpm_fit, 1)) < 0.004 else None)
    if snap is not None:                           # tidy value if the fit is that close to it
        bpm_fit = float(snap)
        p_fit = 60.0 / bpm_fit
        off_fit = np.median(k_t[keep] - k_idx[keep] * p_fit)
    res_ms = (k_t[keep] - (off_fit + k_idx[keep] * p_fit)) * 1000
    n3 = max(1, len(res_ms) // 3)
    stats = {"median": round(float(np.median(res_ms)), 1),
             "abs_p90": round(float(np.percentile(np.abs(res_ms), 90)), 1),
             "drift_first_last_third": [round(float(np.median(res_ms[:n3])), 1),
                                        round(float(np.median(res_ms[-n3:])), 1)],
             "kicks_used": int(keep.sum())}
    return float(bpm_fit), float(off_fit % p_fit), stats


# --------------------------------------------------------------------------- 2. bar features

def bar_features(S_pow: np.ndarray, sr: int, bar_times: np.ndarray) -> dict:
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    frames = librosa.time_to_frames(np.maximum(bar_times, 0), sr=sr, hop_length=HOP)
    lead = 1 if frames[0] > 0 else 0      # sync() adds a column for the audio before the first bar line, if any

    def band(lo, hi):
        return 10 * np.log10(S_pow[(freqs >= lo) & (freqs < hi)].sum(axis=0) + 1e-10)

    rms_db = 10 * np.log10(S_pow.sum(axis=0) + 1e-10)
    low_db = band(20, 150)       # kick + bass
    mid_db = band(150, 4000)     # vocals, chords, leads
    high_db = band(4000, 11000)  # hats, risers, noise sweeps
    mel = librosa.feature.melspectrogram(S=S_pow, sr=sr, n_mels=64)
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(mel), n_mfcc=13)[1:]   # drop c0 (= loudness)
    chroma = librosa.feature.chroma_stft(S=S_pow, sr=sr)
    flux = librosa.onset.onset_strength(S=librosa.power_to_db(mel), sr=sr)

    def sync(x):
        x = np.atleast_2d(x)
        out = librosa.util.sync(x, frames, aggregate=np.mean)
        # util.sync yields segments [0,f0),[f0,f1),...,[fN-1,end); keep the bars themselves
        out = out[:, lead:lead + len(bar_times) - 1]
        # a bar line past the end of the audio is dropped by sync: repeat the last bar instead
        short = len(bar_times) - 1 - out.shape[1]
        return np.pad(out, ((0, 0), (0, short)), mode="edge") if short > 0 else out

    return {
        "rms": sync(rms_db)[0], "low": sync(low_db)[0], "mid": sync(mid_db)[0],
        "high": sync(high_db)[0], "flux": sync(flux)[0],
        "mfcc": sync(mfcc), "chroma": sync(chroma),
    }


def _z(x, axis=-1):
    return (x - x.mean(axis=axis, keepdims=True)) / (x.std(axis=axis, keepdims=True) + 1e-9)


# --------------------------------------------------------------------------- 3. novelty

def novelty_curve(F: dict, kernel_bars: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Foote novelty on a bar self-similarity matrix, plus an energy-jump term (drops/breakdowns)."""
    energy = np.vstack([F["rms"], F["low"], F["high"]])
    groups = [_z(F["chroma"]), _z(F["mfcc"]), _z(energy)]
    # equal weight per group regardless of its dimensionality
    X = np.vstack([g / np.sqrt(g.shape[0]) for g in groups]).T          # (bars, d)
    # 2-bar lag embedding smooths out single-bar fills
    Xe = np.hstack([X, np.vstack([X[1:], X[-1:]])])
    Xn = Xe / (np.linalg.norm(Xe, axis=1, keepdims=True) + 1e-9)
    ssm = Xn @ Xn.T

    L = kernel_bars
    g = np.exp(-0.5 * (np.linspace(-1, 1, 2 * L) / 0.5) ** 2)
    sign = np.sign(np.arange(2 * L) - L + 0.5)
    K = np.outer(g, g) * np.outer(sign, sign)                          # checkerboard
    n = ssm.shape[0]
    P = np.pad(ssm, L, mode="reflect")
    foote = np.array([np.sum(P[i:i + 2 * L, i:i + 2 * L] * K) for i in range(n)])
    # foote[i] measures a change between bar i-1 and bar i
    foote = np.maximum(foote, 0)

    inten = 0.6 * _z(F["low"]) + 0.4 * _z(F["rms"])
    w = L
    jump = np.zeros(n)
    for i in range(n):
        a = inten[max(0, i - w):i]
        b = inten[i:i + w]
        if len(a) and len(b):
            jump[i] = abs(b.mean() - a.mean())

    # Remove the slowly varying floor (busy tracks have high novelty everywhere), so only
    # *local* peaks count; then compress with sqrt so subtle phrase changes (hats entering)
    # are not drowned out by the one huge breakdown.
    def peaky(v):
        v = np.maximum(v - scipy.ndimage.median_filter(v, size=17, mode="nearest"), 0)
        return v / (np.percentile(v, 98) + 1e-9)
    nov = np.sqrt(np.clip(0.6 * peaky(foote) + 0.4 * peaky(jump), 0, 1.5))
    return nov, ssm


# --------------------------------------------------------------------------- 4. phrase-constrained segmentation

# log-prior over section length in bars (DJ music is built from 8/16/32-bar phrases)
_LEN_PRIOR = {4: -0.7, 8: 0.0, 12: -0.9, 16: 0.0, 24: -0.5, 32: 0.0, 48: -0.6, 64: -0.6}
# Piecewise phrase phase: between "resets" every boundary sits on one 4-bar lattice. A section whose
# length is not a multiple of 4 moves the lattice (an extended loop, a 2-bar fill, an edit); that is
# allowed only next to a strong boundary (novelty >= RESET_MIN_NOV) and costs RESET_COST.
RESET_COST = -1.5
RESET_MIN_NOV = 0.6
AUDIO_CONFIRM = 0.5      # external boundaries: weight of the audio novelty that confirms them


def _len_logp(L: int, edge: bool) -> float:
    if L <= 0:
        return -np.inf
    if L in _LEN_PRIOR:
        return _LEN_PRIOR[L]
    if edge and L < 8:            # a short pickup at the start / fade at the end may be off-lattice
        return -0.4
    if edge:                      # a long edge section is a real section: judge it like one
        return -1.2 if L < 64 else -2.0
    if L % 4 == 0:
        return -1.2 if L < 64 else -2.0
    return -np.inf


def segment(nov: np.ndarray, w: float = 3.0, beta: float = 1.3, reset_cost: float = RESET_COST,
            reset_min: float = RESET_MIN_NOV) -> tuple[list[int], int]:
    """Choose boundaries (any bar) maximising
         sum_j [ w * nov[b_j] - beta ]  +  sum_segments logP(length)  +  reset_cost * #resets
    where an inner section of off-lattice length (not a multiple of 4, >= 4 bars) is a phase reset,
    allowed only if a boundary at either end has nov >= reset_min. Exact dynamic programme.
    Returns (bounds, phase of the first inner boundary mod 4)."""
    n = len(nov)
    score = np.full(n + 1, -np.inf)
    back = np.zeros(n + 1, dtype=int)
    score[0] = 0.0
    strong = lambda k: 0 < k < n and nov[k] >= reset_min
    for j in range(1, n + 1):
        gain = 0.0 if j == n else w * nov[j] - beta
        for i in range(j):
            L = j - i
            edge = i == 0 or j == n
            lp = _len_logp(L, edge)
            if lp == -np.inf:
                if L < 4 or not (strong(i) or strong(j)):
                    continue
                lp = (-1.2 if L < 64 else -2.0) + reset_cost
            s = score[i] + lp + gain
            if s > score[j]:
                score[j], back[j] = s, i
    bounds, j = [n], n
    while j:
        j = int(back[j])
        bounds.append(j)
    bounds = bounds[::-1]
    return bounds, int(bounds[1] % 4 if len(bounds) > 2 else 0)


# --------------------------------------------------------------------------- 5. labels

def label_sections(bounds: list[int], F: dict, ref_mode: str = "sections") -> list[tuple[str, float]]:
    """djay-style vocabulary: Intro / Groove / Break / Build / Drop / Outro.

    Reference = the track's own "full groove" (median of the middle sections), so labels are
    relative to the track, not absolute loudness.
      Break  -> clearly thinner than the groove: bass gone, or highs/mids filtered down
      Build  -> thinner section whose highs/onsets rise towards a full section
      Drop   -> first full section after a Break/Build (energy returns)
      Groove -> any other full section
    """
    segs = list(zip(bounds[:-1], bounds[1:]))
    mean = lambda v: np.array([v[a:b].mean() for a, b in segs])
    LOW, RMS = mean(_z(F["low"])), mean(_z(F["rms"]))
    BRIGHT = mean(0.5 * _z(F["high"]) + 0.5 * _z(F["mid"]))
    HIGH = mean(_z(F["high"]))
    I = 0.45 * LOW + 0.25 * RMS + 0.30 * BRIGHT
    lift_bar = _z(F["high"]) + _z(F["flux"])

    def slope(a, b):
        v = lift_bar[a:b]
        return 0.0 if len(v) < 3 else float(np.polyfit(np.arange(len(v)), v, 1)[0] * len(v))
    SL = np.array([slope(a, b) for a, b in segs])

    n = len(segs)
    if ref_mode == "bars":        # second opinion: the median over bars (independent of the section set)
        a0, b0 = segs[0][0], segs[-1][1]
        zl, zh, zm, zr = _z(F["low"])[a0:b0], _z(F["high"])[a0:b0], _z(F["mid"])[a0:b0], _z(F["rms"])[a0:b0]
        ref_I = float(np.median(0.45 * zl + 0.25 * zr + 0.30 * (0.5 * zh + 0.5 * zm)))
        ref_low, ref_br, ref_hi = float(np.median(zl)), float(np.median(0.5 * zh + 0.5 * zm)), float(np.median(zh))
    else:
        mid = slice(1, n - 1) if n >= 4 else slice(None)
        ref_I, ref_low, ref_br = np.median(I[mid]), np.median(LOW[mid]), np.median(BRIGHT[mid])
        ref_hi = np.median(HIGH[mid])
    # thin = bass gone, overall energy down, or a low-pass filter closed over the groove (highs drop)
    thin = (I < ref_I - 0.5) | (LOW < ref_low - 0.8) | (BRIGHT < ref_br - 0.8) | (HIGH < ref_hi - 0.7)

    short = lambda k: segs[k][1] - segs[k][0] <= 32
    labels = ["Groove"] * n
    for k in range(n):
        if thin[k]:
            labels[k] = "Break"
    if (n >= 3 and (short(0) or thin[0])) or (n == 2 and thin[0]):
        labels[0] = "Intro"
    if n >= 3 and (short(n - 1) or thin[n - 1]):
        labels[-1] = "Outro"
    for k in range(1, n - 1):                    # thin section rising into a full one
        if labels[k] == "Break" and labels[k + 1] == "Groove" and SL[k] > 0.8:
            labels[k] = "Build"
    for k in range(1, n):                        # energy returns after a break/build
        if labels[k] == "Groove" and labels[k - 1] in ("Break", "Build"):
            labels[k] = "Drop"
    if n >= 3 and labels[-1] == "Outro" and labels[-2] == "Build" and not thin[-1]:
        labels[-1] = "Drop"                      # a build always leads into a drop (track ends on it)
    return list(zip(labels, I.round(3).tolist()))


# --------------------------------------------------------------------------- 6. cues

HOT_LABELS: set | None = None    # labels allowed on hot-cue pads (None = the strong points); see config.py
HOT_MAX = 6                      # Arsis hot cues per track: 4-6 strong points, fewer if the track has fewer
PADS_FREE = 2                    # pads always left empty for the user's own loops / stabs
WARN = 0                         # bars before a drop that get a memory cue of their own; 0 = none (config.py sets it)
SAME_BAR = 0.02
MEMORY_MAX = 10                  # rekordbox keeps 10 memory cues (+ loops) per track, the user's own included
LOOP_MAX_BARS = 32
# Hot cues only go to strong points: the first beat (mix-in), Build starts (the pre-drop cue), Drops,
# Breaks and the Outro (mix-out). Never Groove / Verse / a later Intro (filler).
# priority of the k-th occurrence: _PRIORITY[label] - _REPEAT * (k - 1)
# (Feedback round 2: a second Build is worth more than a Break)
_PRIORITY = {"Drop": 90, "Build": 80, "Outro": 70, "Break": 40}
_REPEAT = 15                     # Drop 90, Build 80, Drop 2 75, Outro 70, Build 2 65, Drop 3 60, ... Break 40
OUTRO_PAD_MIN = 8                # a shorter Outro gets no pad (the "Mix out" memory cue covers it)


def numbered(label: str, k: int, total: int) -> str:
    """"Drop 1", "Drop 2" when the track has several, plain "Drop" when it has one. The mix-in and
    mix-out points are never numbered."""
    return label if total < 2 or label in ("Intro", "Outro") else f"{label} {k}"


def full_score(c: Candidate) -> int | None:
    """The "Full" preset: the strong points, by the priorities in Settings."""
    allowed = HOT_LABELS if HOT_LABELS is not None else set(_PRIORITY)
    if c.first and c.type in SECTION_TYPES:
        return 100                                           # first beat / mix-in
    if c.type not in SECTION_TYPES or c.type not in allowed:
        return None
    return _PRIORITY.get(c.type, 10) - _REPEAT * (c.n - 1)


SECTION_TYPES = ("Intro", "Groove", "Verse", "Build", "Drop", "Break", "Outro")


def section_candidates(sections: list[Section], bar_period: float | None = None, strength=None,
                       no_pad=()) -> list[Candidate]:
    """Every section start, "Mix in" (first phrase after the intro) and the intro / outro loops."""
    out, seen = [], {}
    total = collections.Counter(s.label for s in sections)
    for i, s in enumerate(sections):
        k = seen[s.label] = seen.get(s.label, 0) + 1
        bars = s.end_bar - s.start_bar
        ok = i == 0 or (s.start_bar not in no_pad and not (s.label == "Outro" and (
            i != len(sections) - 1 or bars < OUTRO_PAD_MIN)))
        conf = None if i == 0 or strength is None else round(min(1.0, strength(s.start_bar)), 3)
        out.append(Candidate(f"{s.label}#{k}", s.label, s.start, numbered(s.label, k, total[s.label]), s.label,
                             n=k, order=k, bars=bars, conf=conf, ok=ok, first=i == 0))
    if len(sections) > 1 and sections[0].label == "Intro":
        s = sections[1]
        out.append(Candidate("Mix in#1", "Mix in", s.start, "Mix in", "Intro", bars=s.end_bar - s.start_bar))
    # loops over the intro and the outro (djay's "loop = whole section"; the mix-in/out tools)
    for s in (sections[0], sections[-1]) if len(sections) > 1 else ():
        if s.label in ("Intro", "Outro"):
            bp = bar_period or (s.end - s.start) / max(1, s.end_bar - s.start_bar)
            n = min(int((s.end - s.start) / bp + 1e-6), LOOP_MAX_BARS)   # whole bars inside the track
            if n >= 1:
                n = 1 << (n.bit_length() - 1)          # DJ loop lengths: 1, 2, 4, 8, 16, 32 bars
                out.append(Candidate(f"{s.label} loop#1", f"{s.label} loop", s.start, f"Loop {s.label} {n}", s.label,
                                     bars=n, end=round(s.start + n * bp, 3)))
    return out


def hot_cues(cands: list[Candidate], pads=range(8), taken=(), bar_period: float | None = None, spec=None) -> list[Cue]:
    """The picked candidates (presets.pick) on the free pads, left to right through the track."""
    cands = [dataclasses.replace(c) for c in cands]
    if spec and spec.get("layout"):                       # Feedback round 4: fixed slots
        return [Cue(time=round(c.time, 3), name=c.name, label=c.label, hot=pad, conf=c.conf, end=c.end, was=c.was)
                for pad, c in slot_pick(cands, spec, pads, taken, bar_period or 0.0)]
    n_free = len(set(pads))
    pads = [p for p in sorted(pads) if p not in NEVER]   # pads 6 / 7 are never ours, in any preset
    chosen = pick(cands, spec, n_free, taken, bar_period or 0.0, full_score, HOT_MAX, PADS_FREE, cap=len(pads))
    return [Cue(time=round(c.time, 3), name=c.name, label=c.label, hot=pad, conf=c.conf, end=c.end)
            for pad, c in zip(pads, chosen)]


def memory_cues(sections: list[Section], cands: list[Candidate], strength=None) -> list[Cue]:
    """The section map: every section start + the intro / outro loops, each with a `rank` for cap_memory
    (strong points first, then Groove / Verse by boundary strength, then loops)."""
    allowed = HOT_LABELS if HOT_LABELS is not None else set(_PRIORITY)
    mem = []
    for i, (s, c) in enumerate(zip(sections, cands)):
        if i == 0:
            rank = 1100
        elif c.ok and s.label in allowed:
            rank = 1000 + _PRIORITY.get(s.label, 10) - _REPEAT * (c.n - 1)
        else:
            st = strength(s.start_bar) if strength else 0.0
            rank = 500 + 50 * (s.label == "Verse") + 100 * min(1.0, st) + 0.1 * (s.end_bar - s.start_bar)
        m = Cue(time=round(s.start, 3), name=c.name, label=s.label, hot=None, conf=c.conf)
        m.rank, m.section, m.title = rank, i, c.name
        mem.append(m)
    for c in cands:
        if c.end is not None:
            m = Cue(time=round(c.time, 3), name=c.name, label=c.label, hot=None, end=c.end)
            m.rank = 200 + (c.type == "Intro loop")
            mem.append(m)
    return mem


def choose_cues(sections: list[Section], pads=range(8), taken=(), bar_period: float | None = None,
                strength=None, no_pad=(), spec=None, extra=()) -> list[Cue]:
    """Hot cues on the free `pads` (pad numbers 0..7, in time order) + ranked memory cues.

    pads: the pads the user has not used. taken: times (s) of the user's own hot cues: a point that
    already has one gets no second cue. no_pad: start bars of sections that only get a memory cue
    (unless ticked for this track). spec: which points get pads (presets.py; None = the "Full" rules).
    extra: further candidates (vocals, key changes, mix out). strength: bar -> boundary strength."""
    cands = section_candidates(sections, bar_period, strength, no_pad)
    return hot_cues(cands + list(extra), pads, taken, bar_period, spec) + memory_cues(sections, cands, strength)


FADE_DB = 6.0        # a bar this far below the track's loud level (90th pct of bar levels) is "quiet"
FADE_MIN_BARS = 2    # quiet bars at the end needed to call it a fade / volume drop
MIX_OUT_BARS = 16    # the mix-out phrase length
SHORT_OUTRO = 16     # an Outro shorter than this gets a "Mix out" cue


def ahead_of_drops(sections: list[Section], bar: float) -> list[Cue]:
    """A memory cue WARN bars before each drop, so nobody has to count while mixing."""
    out = []
    for a, b in zip(sections, sections[1:]):
        t = b.start - WARN * bar
        if WARN and b.label == "Drop" and a.label != "Drop" and t >= sections[0].start - SAME_BAR * bar:
            c = Cue(time=round(max(0.0, t), 3), name=f"Drop in {WARN}", label="Drop", hot=None, conf=None, end=None)
            c.rank = 1070
            out.append(c)
    return out


def clear_of(cues: list, times) -> list:
    """Without our memory cues that would sit on one of the user's own."""
    return [c for c in cues if c.hot is not None or not any(abs(c.time - t) <= 0.05 for t in times)]


def careful(a: Analysis) -> None:
    """He said: rather empty than a guess. The Drop pads the app isn't sure of go; the ones he set himself stay."""
    k = a.confidence
    if presets.SURE_ONLY and not getattr(presets.PLAIN, "on", False):
        shaky = k.get("shaky_drops") or []
        a.cues = [c for c in a.cues if not (c.hot is not None and c.label == "Drop" and c.conf is not None
                                            and (k.get("drop_guess") or round(c.heard, 3) in shaky))]
        if any(c.hot is not None for c in a.cues) and "labels_stable" in k:
            k["labels_stable"] = True


def cue_again(a: Analysis, pads, taken, user_memory: int, spec, memory_at=()) -> None:
    """Other pads, a new layout or new cues of the user's own on a track that was analysed before: the
    points are all saved, so nothing has to be listened to again."""
    bar = a.grid.bar_period
    mem = []
    for m in a.memory_all:
        c = Cue(time=m["time"], name=m["name"], label=m["label"], hot=None, conf=m["conf"], end=m["end"])
        c.rank = m["rank"]
        if "section" in m:
            c.section, c.title = m["section"], m["title"]
        mem.append(c)
    a.cues = cap_memory(hot_cues(a.candidates, pads, taken, bar, spec) + clear_of(mem + ahead_of_drops(a.sections, bar), memory_at), a.sections, MEMORY_MAX - user_memory)
    shaky = a.confidence.get("shaky_drops", [])
    if "shaky_drops" in a.confidence and a.backend.endswith("rules-labels"):
        a.confidence["labels_stable"] = not any(round(c.heard, 3) in shaky and c.conf is not None for c in a.cues if c.hot is not None and c.label == "Drop")


def mix_out_bar(sections: list[Section], bar_db: np.ndarray, first_bar: int = 0):
    """Start bar of the last full MIX_OUT_BARS phrase before the volume drop, or None.

    Only when the track fades out (>= FADE_MIN_BARS quiet bars at the end) or its Outro is shorter
    than SHORT_OUTRO bars. The volume drop is the first bar of the quiet tail, else the Outro start.
    Phrases are counted in MIX_OUT_BARS steps from the latest section start that leaves room, so the
    cue lands on the track's own phrase lattice. Returns (bar, drop_bar, reason)."""
    if not sections:
        return None
    n = len(bar_db)
    ref = np.percentile(bar_db[first_bar:], 90)
    loud = np.nonzero(bar_db[first_bar:] >= ref - FADE_DB)[0]
    drop = first_bar + int(loud[-1]) + 1 if len(loud) else n
    last = sections[-1]
    short = last.label == "Outro" and last.end_bar - last.start_bar < SHORT_OUTRO
    if n - drop >= FADE_MIN_BARS:
        reason = "fade-out"
    elif short:
        drop, reason = last.start_bar, f"Outro {last.end_bar - last.start_bar} bars"
    else:
        return None
    anchors = [s_.start_bar for s_ in sections if s_.start_bar <= drop - MIX_OUT_BARS]
    if not anchors:
        return None
    a = anchors[-1]
    return a + MIX_OUT_BARS * ((drop - MIX_OUT_BARS - a) // MIX_OUT_BARS), drop, reason


def cap_memory(cues: list[Cue], sections: list[Section], limit: int = MEMORY_MAX) -> list[Cue]:
    """Keep the `limit` best-ranked memory cues (rekordbox stores 10 per track) and name the kept
    section cues by their own section: "Drop 2, 16 bars" (the 2nd Drop). The full map is
    still in the Comments structure string."""
    hot = [c for c in cues if c.hot is not None]
    mem = sorted((c for c in cues if c.hot is None), key=lambda c: getattr(c, "rank", 0), reverse=True)
    # rekordbox keeps one memory cue per position: two at the same time become one with both names
    one, plus = [], {}
    for c in mem:
        twin = next((x for x in one if x.end is None and c.end is None and abs(x.time - c.time) <= 0.003), None)
        if twin is None:
            one.append(c)
        else:
            if hasattr(c, "section") and not hasattr(twin, "section"):   # the section names the cue
                i = one.index(twin)
                c.rank = max(getattr(c, "rank", 0), getattr(twin, "rank", 0))
                plus[id(c)] = plus.pop(id(twin), [])
                one[i], c, twin = c, twin, c
            tag = "Vocal in" if c.name.startswith("Vocal in") else "Mix out" if c.name == "Mix out" else c.name
            if tag not in plus.setdefault(id(twin), []) and not twin.name.startswith(tag):
                plus[id(twin)].append(tag)
    keep = sorted(one[:max(0, limit)], key=lambda c: (c.time, c.end is not None))
    for c in keep:
        if hasattr(c, "section"):
            s = sections[c.section]
            c.name = f"{c.title}, {s.end_bar - s.start_bar} bars"
        for t in plus.get(id(c), []):
            c.name += f" + {t}"
    return sorted(hot, key=lambda c: c.time) + keep


# --------------------------------------------------------------------------- pipeline

def boundary_novelty(times: list, bar_times: np.ndarray, n: int, strengths: list | None = None,
                     audio_nov: np.ndarray | None = None, spread_bars: float = 0.5) -> np.ndarray:
    """Turn external boundary times into a novelty curve on the bar lattice: a Gaussian bump per
    boundary of height = its strength (max-combined), so segment() snaps each to the nearest bar and
    drops weak ones that would break the phrase lattice. Where the audio itself changes (audio_nov),
    the boundary is confirmed: height x (1 + AUDIO_CONFIRM * audio_nov)."""
    bar = float(np.median(np.diff(bar_times)))
    k = np.arange(n)
    nov = np.zeros(n)
    for i, t in enumerate(times):
        b = (t - bar_times[0]) / bar
        h = 1.0 if strengths is None else float(strengths[i])
        nov = np.maximum(nov, h * np.exp(-0.5 * ((k - b) / spread_bars) ** 2))
    if audio_nov is not None:
        nov = nov * (1 + AUDIO_CONFIRM * audio_nov[:n])
    return nov


def _overlap_label(a: float, b: float, segments: list) -> str:
    """Label covering most of [a, b), overlap summed per label."""
    tot = {}
    for s, e, l in segments:
        ov = min(b, e) - max(a, s)
        if ov > 0:
            tot[l] = tot.get(l, 0.0) + ov
    return max(tot, key=tot.get) if tot else "Groove"


def load_audio(path: str, sr: int = SR) -> np.ndarray:
    """Mono audio at sr. libsndfile first (mp3/wav/aiff/flac); anything it can't read (m4a/aac/alac,
    odd headers) is decoded by ffmpeg instead."""
    try:
        y, _ = librosa.load(path, sr=sr, mono=True)
        if len(y):
            return y
    except Exception:
        pass
    import subprocess
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-vn", "-ac", "1",
                          "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype="<f4").astype(np.float32)
    if not len(y):
        raise RuntimeError("could not decode any audio")
    return y


def beat_clarity(oenv: np.ndarray, sr: int, grid: Grid) -> float:
    """How clearly the onsets follow the grid's beat: peak / mean of the beat-folded onset profile
    (3-bin smoothed). Steady drums ~2-4; speech, noise, beatless ambient ~1.0-1.3."""
    frame_t = librosa.frames_to_time(np.arange(len(oenv)), sr=sr, hop_length=HOP)
    prof = _fold(oenv, frame_t, grid.beat_period, grid.first_beat)
    prof = np.convolve(np.r_[prof[-1], prof, prof[0]], np.ones(3) / 3, mode="valid")
    return round(float(prof.max() / (prof.mean() + 1e-9)), 3)


def best_nearby_bpm(oenv: np.ndarray, sr: int, grid: Grid, span: float = 0.01) -> tuple[float, float]:
    """(bpm, clarity) of the clearest beat within +-span of the grid's BPM. A grid only 0.3% off
    smears the beat-fold over a whole track, so a clear beat can look like none."""
    best = (grid.bpm, beat_clarity(oenv, sr, grid))
    for b in np.arange(grid.bpm * (1 - span), grid.bpm * (1 + span), 0.01):
        c = beat_clarity(oenv, sr, dataclasses.replace(grid, bpm=float(b)))
        if c > best[1]:
            best = (round(float(b), 2), c)
    return best


def grid_drift_ms(oenv: np.ndarray, sr: int, grid: Grid, parts: int = 4) -> float:
    """How far the beat moves against the grid over the track: the peak of the beat-folded onset
    profile, per quarter of the track; returns the largest circular difference between quarters
    (ms). A steady grid on a steady track ~0-10 ms; a drifting live track or a wrong BPM: large."""
    frame_t = librosa.frames_to_time(np.arange(len(oenv)), sr=sr, hop_length=HOP)
    nb = 96
    pos = []
    for q in np.array_split(np.arange(len(oenv)), parts):
        if len(q) < 50:
            continue
        prof = _fold(oenv[q], frame_t[q], grid.beat_period, grid.first_beat, nbins=nb)
        prof = np.convolve(np.r_[prof[-2:], prof, prof[:2]], np.ones(5) / 5, mode="valid")
        if prof.max() / (prof.mean() + 1e-9) < 1.3:     # no clear beat in this part (a break): skip
            continue
        # peak within +-1/4 beat of the grid's beat (an off-beat hat section must not look like drift)
        win = np.r_[np.arange(nb - nb // 4, nb), np.arange(0, nb // 4 + 1)]
        k = win[int(np.argmax(prof[win]))]
        pos.append(k - nb if k > nb // 2 else k)
    if len(pos) < 2:
        return 0.0
    return float(round((max(pos) - min(pos)) / nb * grid.beat_period * 1000, 1))


def tempo_mismatch(oenv: np.ndarray, sr: int, grid: Grid, parts: int = 4) -> float | None:
    """A part of the track whose beat is clearly at another tempo than the grid (a tempo change the
    grid doesn't have, or a wrong BPM): returns that tempo, else None. Per quarter: sharpness of the
    beat-folded onsets at the grid's period vs the best period within +-15% (excluding +-1.5%)."""
    frame_t = librosa.frames_to_time(np.arange(len(oenv)), sr=sr, hop_length=HOP)

    def sharp(env, ft, bpm):
        prof = _fold(env, ft, 60.0 / bpm, 0.0)
        prof = np.convolve(np.r_[prof[-1], prof, prof[0]], np.ones(3) / 3, mode="valid")
        return prof.max() / (prof.mean() + 1e-9)
    for q in np.array_split(np.arange(len(oenv)), parts):
        if len(q) < 200:
            continue
        env, ft = oenv[q], frame_t[q]
        at_grid = max(sharp(env, ft, grid.bpm * r) for r in (0.998, 1.0, 1.002))
        cands = [grid.bpm * r for r in np.arange(0.85, 1.15, 0.002) if abs(r - 1) > 0.015]
        scores = [sharp(env, ft, b) for b in cands]
        k = int(np.argmax(scores))
        if scores[k] > 1.6 and scores[k] > 1.3 * at_grid:
            return round(float(cands[k]), 1)
    return None


def boundary_agreement(a: list, b: list, tol: int = 1) -> float:
    """F-measure of two inner-boundary lists (bars), a match within tol bars (greedy, one-to-one)."""
    a, b = sorted(set(a)), sorted(set(b))
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    used, hit = set(), 0
    for x in a:
        cand = [j for j, y in enumerate(b) if j not in used and abs(x - y) <= tol]
        if cand:
            used.add(min(cand, key=lambda j: abs(b[j] - x)))
            hit += 1
    return round(2 * hit / (len(a) + len(b)), 3)


def analyze(path: str, grid: Grid | None = None, w: float = 3.0, beta: float = 1.3,
            external: ExternalStructure | None = None, pads=range(8), taken=(),
            detect_key: bool = True, user_memory: int = 0, spec: dict | None = None, memory_at=()) -> Analysis:
    """pads / taken: free hot-cue pads and the times of the user's own hot cues (see choose_cues).
    user_memory: how many memory cues the user already has (they share rekordbox's 10).
    spec: which points get pads (presets.py)."""
    y, sr = load_audio(path), SR
    duration = len(y) / sr
    S_pow = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP)) ** 2
    oenv = librosa.onset.onset_strength(S=librosa.power_to_db(S_pow), sr=sr)

    if grid is None:
        grid = estimate_grid(y, sr, S_pow, oenv)
        grid = from_the_top(y, sr, gridfix.look(y, sr, grid)[1] or grid)
        grid.source = "estimated"
        moved = None
    else:                                      # rekordbox's grid: is it on the kicks?
        off, better = gridfix.look(y, sr, grid)
        moved = {"ms": round(off), "bpm": [grid.bpm, better.bpm], "done": gridfix.FIX} if better else None
        if better and gridfix.FIX:
            grid = better
    bar = grid.bar_period
    # step back from the downbeat to the earliest bar line still inside the track
    # (a bar line a few ms before 0:00 counts as 0:00, else the whole first bar would be lost)
    start = grid.downbeat - bar * np.floor((grid.downbeat + (0.06 if grid.source == "estimated" else 0.03)) / bar)
    bar_times = np.arange(start, duration - 0.5 * bar, bar)
    if len(bar_times) < 16:
        raise RuntimeError("Track too short for phrase analysis.")
    clarity = beat_clarity(oenv, sr, grid)
    near_bpm, near_clarity = best_nearby_bpm(oenv, sr, grid)
    drift = grid_drift_ms(oenv, sr, grid)
    other_tempo = tempo_mismatch(oenv, sr, grid)
    first_db_bar = int(round((grid.downbeat - start) / bar))

    F = bar_features(S_pow, sr, np.r_[bar_times, bar_times[-1] + bar])
    nov, ssm = novelty_curve(F)
    # nothing before the first real downbeat can be a phrase boundary
    nov[:first_db_bar + 1] = 0
    from . import edm
    from .mixbars import bar_mix, exits, impacts, lead_novelty
    B = bar_mix(y, sr, bar_times, bar)          # is the kick in, is the bass in, ... per bar
    nov = lead_novelty(nov, {k: v for k, v in {**exits(B), **impacts(B)}.items() if k > first_db_bar})
    if external is None:
        bounds, phi = segment(nov, w=w, beta=beta)
    else:
        ext_nov = boundary_novelty(external.boundaries, bar_times, len(nov), external.strengths, nov)
        ext_nov[:first_db_bar + 1] = 0
        bounds, phi = segment(ext_nov, w=w, beta=beta)
        rules_bounds, _ = segment(nov, w=w, beta=beta)       # the audio-only view, for the agreement check
    if first_db_bar > 0 and first_db_bar not in bounds:
        bounds = sorted(set(bounds) | {first_db_bar})

    def _label(mode):
        if first_db_bar > 0 and len(bounds) > 2 and bounds[1] == first_db_bar:
            # the pickup before the first downbeat is no phrase: label the track from bar 1 on
            sub = label_sections(bounds[1:], F, mode)
            return [("Intro", sub[0][1])] + sub
        return label_sections(bounds, F, mode)
    labs = _label("sections")
    # second opinion with a reference independent of the section set: if the two disagree on where
    # the drops are, the labels are unstable -> flagged (safety.assess), never silently trusted
    alt = _label("bars")
    drops = lambda L: {b for b, (l, _) in zip(bounds, L) if l == "Drop"}
    label_stable = drops(labs) == drops(alt)
    drop_guess, sure, soft = False, [], []
    if external is None or external.labels == "rules":
        base = bounds
        bounds, names, info = edm.label(base, B, first_db_bar)
        inten = 0.6 * _z(F["low"]) + 0.4 * _z(F["rms"])
        labs = [(l, round(float(inten[a:b].mean()), 3)) for l, a, b in zip(names, bounds[:-1], bounds[1:])]
        drop_guess, sure = info["guess"], info["sure"]
        soft = info["soft"]
        others = []
        for lim in edm.VARIANTS:
            b2, l2, _ = edm.label(base, B, first_db_bar, lim)
            others.append({b for b, l in zip(b2, l2) if l == "Drop"})
    if external is not None and external.labels == "model":
        t_b = lambda b: float(bar_times[b]) if b < len(bar_times) else duration
        labs = [(_overlap_label(t_b(a), t_b(b), external.segments), inten)
                for (a, b), (_, inten) in zip(zip(bounds[:-1], bounds[1:]), labs)]
    # consecutive Breaks (or Intros / Outros) are one section (the inner boundary stays a memory cue)
    inner = []
    k = 1
    while k < len(labs):
        lab = labs[k][0]
        if lab in ("Break", "Intro", "Outro") and labs[k - 1][0] == lab and bounds[k] != first_db_bar:
            inner.append((bounds[k], lab))
            bounds = bounds[:k] + bounds[k + 1:]
            labs = labs[:k - 1] + [(lab, round((labs[k - 1][1] + labs[k][1]) / 2, 3))] + labs[k + 1:]
        else:
            k += 1
    t_of = lambda b: max(0.0, float(bar_times[b])) if b < len(bar_times) else duration
    sections = [Section(a, b, round(t_of(a), 3), round(t_of(b), 3), lab, inten)
                for (a, b), (lab, inten) in zip(zip(bounds[:-1], bounds[1:]), labs)]
    # drop a pre-downbeat pickup section from the cue list (it is not a phrase)
    cue_secs = [s for s in sections if s.start_bar >= first_db_bar]
    seg_nov = nov if external is None else ext_nov
    strength = lambda b_: 1.0 if b_ in sure else float(seg_nov[b_]) if 0 <= b_ < len(seg_nov) else 0.0
    extra_mem, extra = [], []           # memory cues; candidates for pads

    def mem_cue(t, name, label, rank):
        c = Cue(time=round(max(0.0, t), 3), name=name, label=label, hot=None)
        c.rank = rank
        extra_mem.append(c)
    vocal_runs = []
    key_name = cam = None
    margin = 0.0
    if detect_key:           # key + key changes ("Key → 5A" memory cues)
        from . import key as K
        C, ct = K.chroma(y, sr)
        k, margin, changes = K.estimate(C, ct, bar_times, bar)
        key_name, cam = K.name(k)
        for b_, k2 in changes:
            if b_ >= first_db_bar:
                mem_cue(t_of(b_), f"Key → {K.name(k2)[1]}", "Key", 150)
                n_ = 1 + sum(c.type == "Key change" for c in extra)
                extra.append(Candidate(f"Key change#{n_}", "Key change", t_of(b_), f"Key → {K.name(k2)[1]}", "Key",
                                       n=n_, order=n_))
    for b, lab in inner:     # keep merged-away boundaries as unlabeled memory cues
        mem_cue(t_of(b), "Phrase", lab, 50)
    # "Mix out": start of the last full 16-bar phrase before a fade-out / short outro
    bar_db = np.array([10 * np.log10(np.mean(y[max(0, int(t * sr)):max(max(0, int(t * sr)) + 1, min(len(y), int((t + bar) * sr)))] ** 2) + 1e-12)
                       for t in bar_times])
    mo = mix_out_bar(cue_secs, bar_db, first_db_bar)
    if mo is not None:
        mem_cue(t_of(mo[0]), "Mix out", "Outro", 1065)   # with the strong points: Outro 70 > it > Break 60
        extra.append(Candidate("Mix out#1", "Mix out", t_of(mo[0]), "Mix out", "Outro", bars=MIX_OUT_BARS))
    cands = section_candidates(cue_secs, bar, strength, soft)
    mem = memory_cues(cue_secs, cands, strength) + extra_mem
    first_sec = len(sections) - len(cue_secs)
    memory_all = [dict(asdict(c), rank=c.rank, **({"section": c.section + first_sec, "title": c.title}
                                                  if hasattr(c, "section") else {})) for c in mem]
    cues = hot_cues(cands + extra, pads, taken, bar, spec) + mem
    shaky = []
    if external is None or external.labels == "rules":    # only a doubt that would move a Drop PAD counts (Feedback round 2, item 3)
        at = {round(t_of(b_), 3): b_ for b_ in bounds}
        shaky = [round(c.time, 3) for c in cands if c.type == "Drop"
                 and not all(any(abs(at.get(round(c.time, 3), -9) - x) <= 1 for x in o) for o in others)]
        label_stable = not any(round(c.heard, 3) in shaky and c.conf is not None for c in cues if c.hot is not None and c.label == "Drop")

    cues = cap_memory(clear_of(cues + ahead_of_drops(cue_secs, bar), memory_at), cue_secs, MEMORY_MAX - user_memory)

    return Analysis(path=path, duration=round(duration, 3), grid=grid, n_bars=len(bar_times),
                    bar_times=[round(float(t), 3) for t in bar_times], sections=sections, cues=cues,
                    phrase_phase=phi, novelty=nov, ssm=ssm, bar_feats=F, vocals=vocal_runs,
                    candidates=cands + extra, memory_all=memory_all, vocal_style=vocal_style(cue_secs, vocal_runs),
                    key=key_name, camelot=cam, key_margin=round(float(margin), 3), beat_clarity=clarity,
                    confidence={**({"grid_moved": moved} if moved else {}), "grid_drift_ms": drift, "other_tempo": other_tempo,
                                "near_bpm": near_bpm, "near_clarity": near_clarity,
                                "first_bar": first_db_bar, "drop_guess": drop_guess, "shaky_drops": shaky, "labels_stable": label_stable if (external is None or external.labels == "rules") else True, **({"rules_agreement": boundary_agreement(
                        bounds[1:-1], rules_bounds[1:-1])} if external is not None else {})},
                    backend="own+rules-labels" if external is None else f"{external.source}+{external.labels}-labels")
