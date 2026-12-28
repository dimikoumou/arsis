"""Run at the end of a build: one made-up song through the whole engine, offline."""
import os
import shutil
import sys
import tempfile
import time

import numpy as np
import soundfile as sf

from . import pipeline
from .analysis import Grid
from .rekordbox import RBTrack

SR, BPM = 44100, 126.0
BAR = int(240 * SR / BPM)
PLAN = [("drums", 16), ("full", 16), ("thin", 8), ("rise", 8), ("full", 16), ("drums", 8)]


def song():
    r, t, out = np.random.default_rng(0), np.arange(BAR) / SR, []
    drums = np.zeros(BAR)
    for b in range(4):
        s = b * BAR // 4
        k = np.arange(SR // 4) / SR
        drums[s:s + len(k)] += .8 * np.sin(2 * np.pi * (45 * k + 3.2 * (1 - np.exp(-k / .04)))) * np.exp(-k / .12)
        h = s + BAR // 8
        drums[h:h + 2000] += .25 * r.standard_normal(2000) * np.exp(-np.arange(2000) / 600)
    for part, n in PLAN:
        for i in range(n):
            x = drums.copy() if part in ("drums", "full") else np.zeros(BAR)
            f = 440 * 2 ** ((57 + (0, -4, 3, -2)[i % 4] - 69) / 12)
            if part != "drums":
                x += .12 * sum(np.sin(2 * np.pi * f * m * t) for m in (1, 1.25, 1.5))
            if part == "full":
                x += .4 * np.sin(2 * np.pi * f / 4 * t) * (np.sin(2 * np.pi * BPM / 60 * t) < 0)
            if part == "rise":
                x += r.standard_normal(BAR) * .25 * (i + t / t[-1]) / n
            out.append(x)
    y = np.concatenate(out)
    return .8 * y / np.abs(y).max()


def main():
    for tool in ("ffmpeg", "ffprobe"):
        assert shutil.which(tool), f"{tool} is missing"
    assert pipeline.allin1_available(), "the analysis engine is missing"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "check.wav")
        sf.write(p, song(), SR)
        opt = pipeline.Options(cache=os.path.join(d, "work"))
        rb = RBTrack(grid=Grid(bpm=BPM, first_beat=0.0, downbeat=0.0, downbeat_confidence=1.0, source="rekordbox"))
        for i in (1, 2):                      # the second one is faster: the models are loaded by then
            t = time.time()
            a = pipeline.process(p, rb, opt)
            pads = ", ".join(f"{c.hot + 1} {c.name}" for c in a.cues if c.hot is not None)
            print(f"     song {i}: {time.time() - t:.0f} s. {a.refused or pads}")
        left = [f for _, _, fs in os.walk(opt.cache) for f in fs]
        assert not left, f"working files left behind: {left}"


if __name__ == "__main__":
    sys.exit(main())
