"""Picture of one analysis: coloured section waveform with hot cues, bar features + novelty, and the self-similarity matrix."""
from __future__ import annotations

import os

import librosa
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .analysis import SR, Analysis
from .rekordbox import COLORS

PADS = "ABCDEFGH"


def plot(a: Analysis, out_png: str) -> None:
    y, _ = librosa.load(a.path, sr=SR, mono=True)
    hop = 256
    env = np.array([np.abs(y[i:i + hop]).max() for i in range(0, len(y), hop)])
    t = np.arange(len(env)) * hop / SR

    fig = plt.figure(figsize=(15, 9), constrained_layout=True)
    gs = fig.add_gridspec(3, 2, width_ratios=[3.2, 1], height_ratios=[1.3, 1, 1])
    ax_w = fig.add_subplot(gs[0, :])
    ax_f = fig.add_subplot(gs[1, 0], sharex=ax_w)
    ax_n = fig.add_subplot(gs[2, 0], sharex=ax_w)
    ax_s = fig.add_subplot(gs[1:, 1])

    # 1. waveform coloured by section
    for s in a.sections:
        m = (t >= s.start) & (t < s.end)
        c = np.array(COLORS.get(s.label, (150, 150, 150))) / 255
        ax_w.fill_between(t[m], -env[m], env[m], color=c, lw=0)
        bars = s.end_bar - s.start_bar
        ax_w.text((s.start + s.end) / 2, 1.04, f"{s.label}\n{bars} bars", ha="center", va="bottom",
                  fontsize=8, transform=ax_w.get_xaxis_transform())
    for c in a.cues:
        if c.hot is None:
            continue
        ax_w.axvline(c.time, color="k", lw=0.8)
        ax_w.text(c.time, -1.0, f" {PADS[c.hot]}", fontsize=9, fontweight="bold", va="bottom")
    ax_w.set_ylim(-1.05, 1.05)
    ax_w.set_yticks([])
    ax_w.set_title(f"{os.path.basename(a.path)}   ·   {a.grid.bpm:.2f} BPM   ·   first downbeat "
                   f"{a.grid.downbeat:.2f}s ({a.grid.source}, conf {a.grid.downbeat_confidence:.2f})",
                   loc="left", fontsize=10, pad=30)

    # 2. bar features
    bt = np.array(a.bar_times) + 0.5 * a.grid.bar_period
    F = a.bar_feats
    z = lambda v: (v - v.mean()) / (v.std() + 1e-9)
    for key, col in [("low", "#c0392b"), ("rms", "#333333"), ("high", "#2980b9"), ("mid", "#27ae60")]:
        ax_f.plot(bt, z(F[key]), color=col, lw=1.2, label={"low": "low <150 Hz", "rms": "loudness",
                                                           "high": "high >4 kHz", "mid": "mid"}[key])
    ax_f.set_ylabel("per-bar level (z)")
    ax_f.legend(loc="upper right", fontsize=8, ncol=4, frameon=False)

    # 3. novelty + boundaries + 8-bar lattice
    ax_n.bar(np.array(a.bar_times), a.novelty, width=a.grid.bar_period * 0.9, align="edge", color="#888")
    for s in a.sections[1:]:
        ax_n.axvline(s.start, color="#e74c3c", lw=1.2)
    for b in range(a.phrase_phase, a.n_bars, 8):
        ax_n.axvline(a.bar_times[b], color="#bbb", lw=0.5, ls=":", zorder=0)
    ax_n.set_ylabel("novelty")
    ax_n.set_xlabel("time (s)   —   red: chosen boundaries · dotted: 8-bar lattice")
    ax_w.set_xlim(0, a.duration)

    # 4. self-similarity matrix
    ax_s.imshow(a.ssm, cmap="magma", origin="lower", interpolation="nearest")
    for s in a.sections[1:]:
        ax_s.axhline(s.start_bar - 0.5, color="w", lw=0.6)
        ax_s.axvline(s.start_bar - 0.5, color="w", lw=0.6)
    ax_s.set_title("bar self-similarity", fontsize=9)
    ax_s.set_xlabel("bar")
    ax_s.set_ylabel("bar")

    fig.savefig(out_png, dpi=110)
    plt.close(fig)
