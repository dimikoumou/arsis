"""The finished songs -> what the website needs: mp3, the pads the app finds in them, and the colours of the waveform.

    python3 site/songs/pack.py "/tmp/remix/house.wav=House Demo" "/tmp/remix/dnb.wav=Drum and Bass Demo" "/tmp/remix/techno.wav=Techno Demo"
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../src")
sys.path.insert(0, os.path.join(HERE, "../.."))
import librosa  # noqa: E402
import scipy.signal as ss  # noqa: E402

from arsis import pipeline, presets  # noqa: E402

presets.PADS[:] = ["Intro", "Build 1", "Build 2", "Drop 1", "Outro", "Break 1", "Break 2", "Drop 2"]


def bands(y, R=22050, rate=150):                       # the same as bands() in demo.js
    f = lambda k, q: ss.butter(2, q, k, fs=R, output="sos")
    n, out = int(len(y) / R * rate), []
    e = (np.arange(n + 1) * R / rate).astype(int)
    for g, F in ((1, [f("low", 160)] * 2), (.72, [f("high", 180), f("low", 2600)]), (.5, [f("high", 3200)] * 2)):
        d = y
        for s in F:
            d = ss.sosfilt(s, d)
        v = np.maximum.reduceat(np.abs(d), e[:-1])[:n]
        out.append(np.minimum(255, v / (np.sort(v)[int(n * .985)] or 1) * 255 * g))
    return np.stack(out, 1).astype(np.uint8).tobytes()


def levels(y, n=600):                                  # the same as _levels() in engine/web.py
    e, out = np.linspace(0, len(y), n + 1).astype(int), []
    for x in (y, ss.sosfiltfilt(ss.butter(4, 150, "low", fs=22050, output="sos"), y)):
        r = np.sqrt(np.add.reduceat(np.square(x, dtype=float), e[:-1]) / np.diff(e))
        out.append([int(v) for v in np.clip(r / (np.percentile(r, 98) + 1e-9) * 235, 0, 255)])
    return dict(zip(("amp", "low"), out))


songs = []
for arg in sys.argv[1:]:
    path, name = arg.split("=")
    file = os.path.splitext(os.path.basename(path))[0]
    mp3 = os.path.join(SRC, file + ".mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "128k", mp3], check=True)
    y, _ = librosa.load(mp3, sr=22050, mono=True)
    a = pipeline.process(mp3, None, pipeline.Options(standalone=True), presets.resolve(None, None))
    assert not a.refused and not a.flags, (a.refused, a.flags)
    parts = json.load(open(path[:-3] + "json"))                       # where the parts really start: a wrong pad must not go online
    for c in a.cues:
        if c.hot is not None:
            assert any(n == c.label and abs(t - c.time) < .02 for n, t in parts), (name, c.name, c.time, parts)
    cues = [dict(t=round(c.time, 3), name=c.name, label=c.label, pad=c.hot) for c in a.cues if c.hot is not None]
    songs.append(dict(file=file, name=name, duration=round(len(y) / 22050, 2), bpm=round(a.grid.bpm, 2), cues=cues, **levels(y),
                      sections=[dict(start=round(s.start, 3), end=round(s.end, 3), label=s.label) for s in a.sections]))
    open(os.path.join(SRC, file + ".bin"), "wb").write(bands(y))
    print(name, round(os.path.getsize(mp3) / 1e6, 1), "MB", [(c["pad"] + 1, c["name"], c["t"]) for c in cues])
json.dump(songs, open(os.path.join(SRC, "demo.json"), "w"))
