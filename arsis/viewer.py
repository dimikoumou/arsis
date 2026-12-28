"""The waveform and cues of one analysed track, as the app's player draws them."""
from __future__ import annotations

import base64
import json

import librosa
import numpy as np

from .analysis import N_FFT, SR, Analysis, load_audio

PPS = 50  # waveform points per second


def _peaks(path: str) -> dict:
    y = load_audio(path)
    hop = SR // PPS
    n = len(y) // hop
    amp = np.abs(y[: n * hop]).reshape(n, hop).max(axis=1)
    S = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=hop))[:, :n] ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    low = S[(f >= 20) & (f < 200)].sum(axis=0) / (S.sum(axis=0) + 1e-12)
    q = lambda v: base64.b64encode(np.clip(np.round(v * 255), 0, 255).astype(np.uint8).tobytes()).decode()
    amp = amp / (amp.max() + 1e-9)
    return {"pps": SR / hop, "amp": q(amp), "low": q(amp * np.sqrt(low))}


def user_cues(rb) -> list[dict]:
    """The user's own hot cues, for display."""
    out = []
    for m in (rb.user_marks if rb is not None else []):
        try:
            num, t = int(m.get("Num", "-1")), float(m.get("Start", "0"))
        except ValueError:
            continue
        if 0 <= num < 8:
            c = [m.get(k) or d for k, d in (("Red", "200"), ("Green", "200"), ("Blue", "210"))]
            out.append({"t": t, "name": m.get("Name", ""), "pad": num, "color": "rgb(%s)" % ",".join(c)})
            try:
                if m.get("Type") == "4" and float(m["End"]) > t:
                    out[-1]["end"] = float(m["End"])              # a loop
            except (KeyError, ValueError):
                pass
    return out


def viewer_data(a: Analysis, wave: dict | None = None) -> dict:
    return {"path": a.path, "bpm": a.grid.bpm, "duration": a.duration, "first": a.grid.downbeat, "moved": a.confidence.get("grid_moved"),
            "sections": [{"start": s.start, "end": s.end, "label": s.label, "bars": s.end_bar - s.start_bar}
                         for s in a.sections],
            "cues": [{"t": c.time, "name": c.name, "label": c.label, "pad": c.hot} for c in a.cues
                     if c.hot is not None],
            "wave": wave or _peaks(a.path)}


def write_viewer(a: Analysis, out: str) -> None:
    wave = None
    if not a.bar_times:                        # cued again from saved points: the waveform is the same
        try:
            with open(out) as f:
                wave = json.load(f)["wave"]
        except (OSError, ValueError, KeyError):
            pass
    data = viewer_data(a, wave)
    with open(out, "w") as f:
        json.dump(data, f, separators=(",", ":"))
