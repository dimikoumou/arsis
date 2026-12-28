"""allin1 backend (Kim & Nam 2023, "All-In-One Metrical and Functional Structure Analysis"):
beats, downbeats and labelled segments from a model trained on the Harmonix Set (pop).

Runs natively on macOS: Demucs stem separation + the allin1 model on the Apple GPU (MPS) when
available. The legacy NATTEN ops allin1 needs are provided by padfour.natten_shim.

What we take from allin1: the grid (constant-tempo fit to its downbeats) and the segment
boundaries + labels. What we keep from Pad Four: phrase snapping (boundaries go through the
same 8/16/32-bar lattice DP) and cue picking.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import numpy as np

from .analysis import ExternalStructure, Grid

SAME_LABEL_STRENGTH = 0.6   # boundary between two segments allin1 gives the same label

# allin1 (Harmonix) vocabulary -> Pad Four vocabulary. "chorus" is resolved by run (see map_labels).
LABEL_MAP = {"intro": "Intro", "outro": "Outro", "break": "Break", "verse": "Verse",
             "inst": "Groove", "solo": "Groove", "bridge": "Groove", "chorus": "Drop"}


def default_device() -> str:
    import torch
    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def cache_name(path: str) -> str:
    """Cache key for a track: ASCII-safe short title + hash of (path, size, mtime). Two files with the
    same name in different folders, or a file replaced in place, never share cached stems/results;
    unicode / emoji / very long names never reach Demucs or allin1."""
    st = os.stat(path)
    return cache_key(path, st.st_size, int(st.st_mtime))


def cache_key(path: str, size: int, mtime: int) -> str:
    import hashlib
    import re
    import unicodedata
    p = unicodedata.normalize("NFC", os.path.abspath(path))
    h = hashlib.sha1(f"{p}|{size}|{mtime}".encode()).hexdigest()[:10]
    title = unicodedata.normalize("NFKD", Path(path).stem).encode("ascii", "ignore").decode()
    title = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")[:40] or "track"
    return f"{title}-{h}"


def rename_cache(cache_dir: str, old: str, new: str, size: int, mtime: int) -> None:
    """A track was moved: its stems and results stay valid (_migrate fixes the path inside the JSON)."""
    c, a, b = Path(cache_dir), cache_key(old, size, mtime), cache_key(new, size, mtime)
    for d, ext in (("wav", ".wav"), ("spec", ".npy"), ("allin1", ".json"), ("demix/htdemucs", "")):
        x, y = c / d / (a + ext), c / d / (b + ext)
        if x.exists() and not y.exists():
            x.rename(y)


def _migrate(path: str, cache_dir: str, name: str) -> None:
    """Reuse results cached under the old naming (track stem) instead of recomputing them."""
    c, old = Path(cache_dir), Path(path).stem
    for a, b in ((c / "wav" / f"{old}.wav", c / "wav" / f"{name}.wav"),
                 (c / "spec" / f"{old}.npy", c / "spec" / f"{name}.npy"),
                 (c / "allin1" / f"{old}.json", c / "allin1" / f"{name}.json"),
                 (c / "demix" / "htdemucs" / old, c / "demix" / "htdemucs" / name)):
        if a.exists() and not b.exists() and a.stat().st_mtime >= os.path.getmtime(path):
            a.rename(b)
    res = c / "allin1" / f"{name}.json"
    if res.exists():                     # allin1 matches a cached result to its input by "path"
        import json
        d = json.loads(res.read_text())
        want = str((c / "wav" / f"{name}.wav").resolve())
        if d.get("path") != want:
            d["path"] = want
            res.write_text(json.dumps(d, indent=2))


def to_wav(path: str, cache_dir: str) -> str:
    """allin1 docs: MP3 decoders differ by 20-40 ms, so decode once with ffmpeg to a 44.1 kHz stereo
    WAV (every format, so sample rate / bit depth / channels never matter downstream)."""
    name = cache_name(path)
    _migrate(path, cache_dir, name)
    out = Path(cache_dir) / "wav" / f"{name}.wav"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".part.wav")
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", path, "-vn",
                        "-ar", "44100", "-ac", "2", str(tmp)], check=True)
        tmp.rename(out)
    return str(out)


_KEPT: dict = {}


def keep_models_loaded() -> None:
    """allin1 loads its eight models and starts a new Demucs process for every track. In a run over a
    library that is most of the wait, so both stay in memory here. Same models, same settings."""
    import sys
    m = sys.modules["allin1.analyze"]                 # allin1.analyze itself is the function
    if getattr(m, "_kept", False):
        return
    load, demix = m.load_pretrained_model, m.demix

    def load_once(model_name=None, cache_dir=None, device=None):
        k = ("allin1", model_name, str(device))
        if k not in _KEPT:
            _KEPT[k] = load(model_name=model_name, cache_dir=cache_dir, device=device)
        return _KEPT[k]

    def demix_here(paths, demix_dir, device):
        from demucs.separate import Separator, get_parser, save_audio
        k = ("demucs", str(device))
        if k not in _KEPT:
            a = get_parser().parse_args(["--name", "htdemucs", "--device", str(device), "x"])
            _KEPT[k] = (a, Separator(model=a.name, repo=a.repo, device=a.device, shifts=a.shifts, split=a.split,
                                     overlap=a.overlap, progress=False, jobs=a.jobs, segment=a.segment))
        a, sep = _KEPT[k]
        out = []
        for p in paths:
            d = demix_dir / "htdemucs" / p.stem
            out.append(d)
            if all((d / f"{s}.wav").is_file() for s in ("bass", "drums", "other", "vocals")):
                continue
            _, res = sep.separate_audio_file(p)
            d.mkdir(parents=True, exist_ok=True)
            for name, x in res.items():
                save_audio(x, str(d / f"{name}.wav"), samplerate=sep.samplerate, bitrate=a.mp3_bitrate,
                           preset=a.mp3_preset, clip=a.clip_mode, as_float=a.float32, bits_per_sample=16)
        return out

    def demix_safe(paths, demix_dir, device):
        try:
            return demix_here(paths, demix_dir, device)
        except Exception:                             # the slow way still works
            from .workflow import log
            log().exception("fast separation failed, using a separate process")
            m.demix = demix
            return demix(paths, demix_dir, device)
    m.load_pretrained_model, m.demix, m._kept = load_once, demix_safe, True


def run_allin1(path: str, cache_dir: str, device: str | None = None):
    """allin1.analyze with results, stems and spectrograms cached under cache_dir (re-runs are instant)."""
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")   # in case an op lacks an MPS kernel
    from .natten_shim import install
    install()
    import allin1
    keep_models_loaded()
    wav = to_wav(path, cache_dir)
    c = Path(cache_dir)
    return allin1.analyze(wav, out_dir=c / "allin1", device=device or default_device(),
                          demix_dir=c / "demix", spec_dir=c / "spec", keep_byproducts=True,
                          multiprocess=False)


def grid_from_downbeats(downbeats) -> Grid:
    """Constant-tempo grid: robust least-squares line through allin1's downbeats."""
    d = np.asarray(downbeats, float)
    if len(d) < 8:
        raise RuntimeError("allin1 found too few downbeats for a grid.")
    period = float(np.median(np.diff(d)))
    idx = np.round((d - d[0]) / period)
    A = np.vstack([idx, np.ones_like(idx)]).T
    keep = np.ones(len(d), bool)
    for _ in range(3):
        sol = np.linalg.lstsq(A[keep], d[keep], rcond=None)[0]
        res = d - A @ sol
        mad = np.median(np.abs(res[keep] - np.median(res[keep]))) + 1e-4
        keep = np.abs(res) < 4 * mad + 0.02
    bar, off = sol
    bpm = 240.0 / bar
    snap = round(bpm) if abs(bpm - round(bpm)) < 0.01 else (
        round(bpm, 1) if abs(bpm - round(bpm, 1)) < 0.004 else None)
    if snap is not None:
        bpm, bar = float(snap), 240.0 / snap
        off = float(np.median(d[keep] - idx[keep] * bar))
    beat = bar / 4
    downbeat = off % bar
    return Grid(bpm=round(float(bpm), 3), first_beat=float(downbeat % beat), downbeat=float(downbeat),
                # share of allin1 downbeats within 70 ms of the fitted grid
                downbeat_confidence=round(float(np.mean(np.abs(res) < 0.07)), 3), source="allin1")


def map_labels(segments) -> list[tuple[float, float, str]]:
    """allin1 segments -> (start, end, Pad Four label). 'start'/'end' (silence) are dropped.
    A run of consecutive 'chorus' segments is one Drop followed by Groove: in house the model calls
    most full sections 'chorus', and only the first one after a change is a drop."""
    out, prev = [], None
    for s in segments:
        if s.label in ("start", "end"):
            continue
        lab = LABEL_MAP.get(s.label, "Groove")
        if s.label == "chorus" and prev == "chorus":
            lab = "Groove"
        out.append((float(s.start), float(s.end), lab))
        prev = s.label
    return out


def structure(path: str, cache_dir: str, device: str | None = None, labels: str = "model"):
    """-> (Grid from allin1, ExternalStructure, raw allin1 result)"""
    r = run_allin1(path, cache_dir, device)
    grid = grid_from_downbeats(r.downbeats)
    segs = [s for s in r.segments if s.label not in ("start", "end")]
    bounds = [float(s.start) for s in segs[1:]]          # internal boundaries
    # a change of function (verse -> chorus) is a stronger boundary than chorus -> chorus
    strengths = [1.0 if b.label != a.label else SAME_LABEL_STRENGTH for a, b in zip(segs[:-1], segs[1:])]
    if r.segments and r.segments[-1].label == "end":     # trailing silence starts here
        bounds.append(float(r.segments[-1].start))
        strengths.append(1.0)
    ext = ExternalStructure(boundaries=bounds, segments=map_labels(r.segments), source="allin1", labels=labels,
                            strengths=strengths)
    return grid, ext, r
