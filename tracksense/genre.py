"""Genre from the audio, and Artist / Title from the file name (Feedback round 3, item 8).

Model: Essentia's Discogs-EffNet (400 Discogs styles), run offline with onnxruntime from models/genre/.
Licence of the model file: CC BY-NC-SA 4.0 = personal use only. Without the model file everything else
still works, there is just no guess.

Only EMPTY fields are ever filled, and only from a confident guess: the strongest style must map to a
genre, reach MIN_SCORE and be MIN_LEAD times stronger than the best style of any other genre. The model
does not know today's tech-house edits (it hears "Bassline" / "Electro House"): those stay blank on purpose.
"""
from __future__ import annotations

import json
import os
import re
import subprocess

import numpy as np

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(HOME, "models", "genre")
MODEL = "discogs-effnet-bsdynamic-1"
MIN_SCORE, MIN_LEAD = 0.40, 1.5
UNSORTED, OTHER, INBOX = "Unsorted", "Other", "_Inbox"

FOLDERS = ["House", "Tech House", "Deep House", "Progressive House", "Trance", "Eurodance", "Electro House",
           "Big Room", "Afro House", OTHER]
MERGES = {"Electro Tech House": "Tech House"}

# Discogs style -> short genre (a style that is not here keeps its own name)
STYLES = {
    "Garage House": "House", "Italo House": "House", "Ghetto House": "House", "Acid House": "House",
    "Hip-House": "House", "Tropical House": "House", "Tribal House": "House", "Hard House": "House",
    "Progressive Trance": "Trance", "Tech Trance": "Trance", "Hard Trance": "Trance", "Goa Trance": "Trance",
    "Psy-Trance": "Trance", "Euro House": "Eurodance", "Italodance": "Eurodance", "Hands Up": "Eurodance",
    "Eurobeat": "Eurodance", "Minimal Techno": "Techno", "Deep Techno": "Techno", "Hard Techno": "Techno",
    "Dub Techno": "Techno", "Euro-Disco": "Disco", "Italo-Disco": "Disco", "Nu-Disco": "Nu Disco",
}

_SESSION = None


def available() -> bool:
    import importlib.util
    return importlib.util.find_spec("onnxruntime") is not None and \
        all(os.path.exists(os.path.join(MODEL_DIR, MODEL + e)) for e in (".onnx", ".json"))


def _session():
    global _SESSION
    if _SESSION is None:
        import onnxruntime
        with open(os.path.join(MODEL_DIR, MODEL + ".json")) as f:
            classes = [c.split("---")[1] for c in json.load(f)["classes"]]
        _SESSION = (onnxruntime.InferenceSession(os.path.join(MODEL_DIR, MODEL + ".onnx"),
                                                 providers=["CPUExecutionProvider"]), classes)
    return _SESSION


def styles(path: str) -> dict[str, float]:
    """{Discogs style: mean activation over the track}, the 12 strongest."""
    import librosa
    sess, classes = _session()
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar",
                          "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype="<f4")
    if len(y) < 16000 * 10:
        raise RuntimeError("too short for a genre guess")
    # the model's input: 96 mel bands, 16 ms hop, log10(1 + 10000 x), patches of 128 frames (~2 s)
    m = librosa.feature.melspectrogram(y=y, sr=16000, n_fft=512, hop_length=256, n_mels=96, fmin=0, fmax=8000)
    m = np.log10(1 + 10000 * m).T.astype(np.float32)
    x = np.stack([m[i:i + 128] for i in range(0, len(m) - 128, 64)])
    act = np.concatenate([sess.run(["activations"], {"melspectrogram": x[i:i + 64]})[0]
                          for i in range(0, len(x), 64)]).mean(axis=0)
    out: dict[str, float] = {}
    for i in np.argsort(act)[::-1][:12]:
        out.setdefault(classes[i], round(float(act[i]), 3))
    return out


def judge(st: dict[str, float]) -> dict:
    """{"genre", "score", "confident", "why"} from style activations."""
    if not st:
        return {"genre": "", "score": 0.0, "confident": False, "why": "no guess"}
    of = lambda s: STYLES.get(s, s)
    (top, score), g = max(st.items(), key=lambda kv: kv[1]), None
    g = of(top)
    rival = max(((v, s) for s, v in st.items() if of(s) != g), default=(0.0, ""))
    # "Bassline" is what the model calls the bass of modern house / tech-house edits: never a safe answer
    ok = score >= MIN_SCORE and score >= MIN_LEAD * rival[0] and top != "Bassline"
    return {"genre": g, "score": score, "confident": ok,
            "why": f"{top} {score:.2f}" + (f", {rival[1]} {rival[0]:.2f}" if rival[1] else "")}


def folder_for(genre: str, folders=None, merges=None) -> str | None:
    """The user's folder for a genre name; None when nothing fits."""
    folders = list(folders if folders is not None else FOLDERS)
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    g = norm(genre)
    if not g:
        return None
    for a, b in (MERGES if merges is None else merges).items():
        if norm(a) == g and b in folders:
            return b
    for f in folders:
        if norm(f) == g:
            return f
    # "Melodic Deep House" -> Deep House; the longest folder name found inside the genre wins
    inside = [f for f in folders if f != OTHER and f" {norm(f)} " in f" {g} "]
    return max(inside, key=len) if inside else None


def file_genre(path: str) -> str:
    """The Genre tag inside the audio file ("" if none)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=genre:stream_tags=genre",
                            "-of", "json", path], capture_output=True, text=True, timeout=30)
        d = json.loads(r.stdout or "{}")
        for t in [d.get("format", {})] + d.get("streams", []):
            for k, v in (t.get("tags") or {}).items():
                if k.lower() == "genre" and v.strip():
                    return v.strip()
    except Exception:
        pass
    return ""


def _calm(s: str) -> str:
    """"DAFT PUNK" -> "Daft Punk"; short tokens (DJ, MK) stay."""
    return re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)?",
                  lambda m: m.group() if len(m.group()) <= 2 else m.group()[0] + m.group()[1:].lower(), s)


def from_filename(path: str) -> tuple[str, str]:
    """("Artist", "Title") from "Artist - Title (Remix).wav"; ("", "") when the name is not like that."""
    stem = re.sub(r"\s+", " ", os.path.splitext(os.path.basename(path))[0]).strip()
    stem = re.sub(r"^\d{1,3}(\.\s+|\s+-\s+)", "", stem)                 # "01 - ", "07. " track numbers
    m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", stem)
    if not m:
        return "", ""
    artist, title = m.group(1).strip(), m.group(2).strip()
    if not re.search(r"[^\W\d_]", artist) or not title:
        return "", ""
    letters = [c for c in stem if c.isalpha()]
    if letters and all(c.isupper() for c in letters):                  # the whole name is shouted
        artist, title = _calm(artist), _calm(title)
    return artist, title


def fills(attrs: dict, path: str, guess: dict | None, accepted: str = "") -> dict:
    """Tags to fill in for a track: only fields that are EMPTY in rekordbox."""
    out = {}
    if not (attrs.get("Genre") or "").strip():
        g = accepted or ((guess or {}).get("genre", "") if (guess or {}).get("confident") else "")
        if g:
            out["Genre"] = g
    artist, title = from_filename(path)
    if artist and not (attrs.get("Artist") or "").strip():
        out["Artist"] = artist
        if not (attrs.get("Name") or "").strip():
            out["Name"] = title
    return out
