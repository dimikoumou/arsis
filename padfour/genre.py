"""Genre tags and names from the file: tags already there, and "Artist - Title" file names. No audio model."""
from __future__ import annotations

import json
import os
import re
import subprocess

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


def available() -> bool:
    """No genre-from-audio model ships with the app: the good free ones are licensed for personal use only."""
    return False


def styles(path: str) -> dict[str, float]:
    raise RuntimeError("no genre model in this app")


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
