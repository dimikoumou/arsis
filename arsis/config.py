"""Cue placement rules (build list C5), from an optional TOML file:

    # settings.toml
    [hot_cues]
    labels = ["Build", "Drop", "Break", "Outro"]   # strong points allowed on pads (the default);
                                                   # the first beat (mix-in) always qualifies
    max = 6                                        # Arsis pads per track (default 6)
    keep_free = 2                                  # pads always left empty for you (default 2)

    [memory_cues]
    max = 10                                       # rekordbox's limit, your own memory cues included

    [habits]
    "Drop 1" = -1                                  # bars: he always moves this pad, so the app does it (habits.py)

    [careful]
    sure_only = false                              # true: a pad stays empty when the app isn't sure

    [you]                                          # what he answered at the start
    gear = "pads8"                                 # pads8, cdj8 or cdj3 (older players: only pads 1 to 3)
    level = "mixing"                               # new, mixing or gigs

    [comments]
    write = false                                  # true: a structure line and "Check cues" in Comments

    [grid]
    fix = true                                     # move a beat grid that is clearly off the kicks

    [priority]          # higher = more likely to get a pad; repeats lose 15 per occurrence
    Drop = 90           # defaults: Drop 90, Build 80, Outro 70, Break 40

    [colors]            # RGB for hot + memory cues
    Drop = [255, 0, 0]

    [library]
    folders = ["~/DJ Songs"]       # the only folders Arsis ever writes cues for

    genre_playlists = true         # playlists in Arsis.xml that follow your subfolders
    fill_tags = true               # fill EMPTY Genre / Artist fields (never replaces one)

    [sort]                         # the Sort button
    folders = ["House", "Tech House", "Trance"]
    [sort.merges]
    "Electro Tech House" = "Tech House"

    [presets."My set"]             # written by "Save as preset"
    pads = 4
    labels = ["Build", "Drop", "Vocal in"]   # in order of importance
    every = ["Build"]                        # all Builds before any second Drop

    [names]
    marker = ""                    # optional text after every cue name (default none; out/ledger.json
                                   # is how Arsis knows its own cues)

Loaded from --config, else ./settings.toml next to the project, else defaults.
"""
from __future__ import annotations

import os
import re
import tomllib

from . import analysis, gridfix, presets, rekordbox

from .brand import DATA  # noqa: E402

DEFAULT = os.path.join(DATA, "settings.toml")


_DEFAULTS = None


def _snapshot():
    global _DEFAULTS
    if _DEFAULTS is None:
        _DEFAULTS = (dict(analysis._PRIORITY), dict(rekordbox.COLORS), analysis.HOT_LABELS, analysis.HOT_MAX,
                     analysis.PADS_FREE, analysis.MEMORY_MAX, rekordbox.MARKER)


def reset() -> None:
    """Back to the built-in rules (so loading a second config never mixes with the first)."""
    _snapshot()
    pr, co, hl, hm, pf, mm, mk = _DEFAULTS
    analysis._PRIORITY.clear(); analysis._PRIORITY.update(pr)
    rekordbox.COLORS.clear(); rekordbox.COLORS.update(co)
    analysis.HOT_LABELS, analysis.HOT_MAX, analysis.PADS_FREE, analysis.MEMORY_MAX = hl, hm, pf, mm
    rekordbox.MARKER = mk
    rekordbox.WRITE_COMMENTS, gridfix.FIX = False, True
    presets.PADS[:] = presets.DEFAULT_PADS
    presets.HABITS.clear()
    presets.SURE_ONLY = False
    analysis.WARN = 0


def resolve(path: str | None = None) -> str | None:
    return path or (DEFAULT if os.path.exists(DEFAULT) else None)


NOT_RULES = ("presets", "sort", "library", "comments", "you")      # changing these never redoes a finished track


def read(path: str | None = None) -> dict:
    path = resolve(path)
    if not path:
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def rules_hash(path: str | None = None) -> str:
    """Changes when the global cue rules change (so those tracks are redone)."""
    import hashlib
    import json
    cfg = {k: v for k, v in read(path).items() if k not in NOT_RULES}
    data = json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode() if cfg else b""
    return hashlib.sha1(data).hexdigest()[:12]


def dumps(cfg: dict) -> str:
    """TOML text for the settings above (strings, numbers, booleans, lists, nested tables)."""
    import json
    key = lambda k: k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k, ensure_ascii=False)

    def val(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return str(v)
        if isinstance(v, (list, tuple)):
            return "[" + ", ".join(val(x) for x in v) + "]"
        return json.dumps(str(v), ensure_ascii=False).replace("\x7f", "\\u007f")
    lines = []

    def table(d, name):
        flat = {k: v for k, v in d.items() if not isinstance(v, dict)}
        if name and (flat or not d):
            lines.append(f"[{name}]")
        lines.extend(f"{key(k)} = {val(v)}" for k, v in flat.items())
        if flat or (name and not d):
            lines.append("")
        for k, v in d.items():
            if isinstance(v, dict):
                table(v, f"{name}.{key(k)}" if name else key(k))
    table(cfg, "")
    return "\n".join(lines)


def save(cfg: dict, path: str | None = None) -> None:
    text = "# Arsis settings (written by Arsis; see arsis/config.py)\n\n" + dumps(cfg)
    if tomllib.loads(text) != cfg:                # never write a file that doesn't read back the same
        raise ValueError("these settings can't be saved")
    path = path or DEFAULT
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def user_presets(cfg: dict) -> dict:
    return cfg.get("presets", {})


def sort_folders(cfg: dict) -> list[str]:
    from .genre import FOLDERS
    return [f for f in cfg.get("sort", {}).get("folders", FOLDERS) if f.strip()]


def sort_merges(cfg: dict) -> dict:
    from .genre import MERGES
    return dict(cfg.get("sort", {}).get("merges", MERGES))


def library_folders(cfg: dict) -> list[str]:
    fs = [os.path.expanduser(f) for f in cfg.get("library", {}).get("folders", ["~/DJ Songs"])]
    return fs or [os.path.expanduser("~/DJ Songs")]


def load(path: str | None = None) -> dict:
    cfg = _load(path)
    from . import workflow
    if workflow.is_serato(workflow._load(workflow.PREFS, {}).get("xml")):     # it has no memory cues, and its grid stays Serato's
        analysis.MEMORY_MAX, gridfix.FIX, rekordbox.WRITE_COMMENTS = 0, False, False
    return cfg


def _load(path: str | None = None) -> dict:
    reset()
    path = resolve(path)
    if not path:
        return {}
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    if "marker" in cfg.get("names", {}):
        m = str(cfg["names"]["marker"])
        rekordbox.MARKER = m
    analysis._PRIORITY.update({k: int(v) for k, v in cfg.get("priority", {}).items()})
    rekordbox.COLORS.update({k: tuple(int(c) for c in v) for k, v in cfg.get("colors", {}).items()})
    presets.PADS[:] = presets.clean_pads(cfg.get("layout", {}).get("pads")) or presets.DEFAULT_PADS
    presets.HABITS.update({k: float(v) for k, v in cfg.get("habits", {}).items() if k in presets.ROLES and v})
    presets.SURE_ONLY = bool(cfg.get("careful", {}).get("sure_only", False))
    gridfix.FIX = bool(cfg.get("grid", {}).get("fix", True))
    rekordbox.WRITE_COMMENTS = bool(cfg.get("comments", {}).get("write", False))
    hc = cfg.get("hot_cues", {})
    if "labels" in hc:
        analysis.HOT_LABELS = set(hc["labels"])
    if "max" in hc or "max_pads" in hc:
        analysis.HOT_MAX = max(0, min(8, int(hc.get("max", hc.get("max_pads")))))
    if "keep_free" in hc:
        analysis.PADS_FREE = max(0, min(8, int(hc["keep_free"])))
    if "max" in cfg.get("memory_cues", {}):
        analysis.MEMORY_MAX = max(0, int(cfg["memory_cues"]["max"]))
    if cfg.get("memory_cues", {}).get("warn") in (8, 16):
        analysis.WARN = cfg["memory_cues"]["warn"]
    return cfg
