"""Which points of a track get a pad (Feedback round 3, items 1-7).

A track has candidates (candidates(): every Drop, Build, vocal entry, loop, ... with a stable id such as
"Drop#2"). A spec says which of them get pads:

    {"name": "Standard", "pads": 4, "labels": ["Build", "Drop", "Break", "Outro"]}
        labels in order of importance: the first of every type, then the second of every type, ...
        "every": ["Build"]  -> all Builds count as firsts
    {"name": "Custom", "cues": ["Build#2", "Drop#2"]}         exactly these (per-track ticks)
    {"name": "Full"}                                          the rules from Settings (settings.toml)

"pads" is the most Arsis places; "keep_free" (default: Settings) pads always stay empty. Which cues
win is decided here; analysis then lays them out in time order around the user's own pads. Memory cues
never depend on a spec.
"""
from __future__ import annotations

import dataclasses
import threading
from dataclasses import dataclass

TYPES = ["Intro", "Mix in", "Groove", "Verse", "Build", "Drop", "Break", "Outro", "Mix out",
         "Vocal in", "Vocal out", "Vocal section", "Acapella", "Instrumental",
         "Key change", "Intro loop", "Outro loop"]
LOOPS = ("Intro loop", "Outro loop")
VOCAL = ("Vocal in", "Vocal out", "Vocal section", "Acapella", "Instrumental")
JOIN = VOCAL + ("Mix in", "Mix out")      # these join the name of a pad at the same point
FAR_END = 8                   # bars a habit may go past the last known point
SAME = 0.05                   # s: two cues closer than this are the same point

FULL = "Full"
LAYOUT = "Same pads"
DEFAULT = LAYOUT              # the run preset when none was chosen (Feedback round 4)
NEVER = (5, 6)                # pads 6 and 7 (F, G): never written by Arsis, in any preset
# Feedback round 4: fixed pad slots (pad n = Num n-1). top row 1 2 3 4, bottom row 5 6 7 8 on the FLX4
# What a pad can hold in the layout editor. "Best" = the app picks a build, a break or a vocal entry.
ROLES = ["Intro", "Drop 1", "Drop 2", "Drop 3", "Build 1", "Build 2", "Break 1", "Break 2", "Mix out",
         "Outro", "Best", "Free"]
DEFAULT_PADS = ["Intro", "Best", "Best", "Drop 1", "Outro", "Free", "Free", "Drop 2"]
PADS = list(DEFAULT_PADS)     # the user's layout; config.load sets it
HABITS: dict[str, float] = {}  # {"Drop 1": -1.0}: he always wants this pad a bar earlier (habits.py); config.load sets it
PLAIN = threading.local()      # PLAIN.on: this thread wants the pads without habits and care (to see what he changes)
SURE_ONLY = False             # leave a pad empty when the app isn't sure about it
WEAK = 0.35                   # a boundary weaker than this is one to check
LABELS = ("Intro", "Groove", "Break", "Build", "Drop", "Verse", "Vocal", "Outro")        # colours a cue can have
FAV = ("Build", "Break", "Vocal in", "Vocal section")     # what may go on pads 2 / 3, best first
BUILTIN = {
    LAYOUT: {"layout": True, "note": "Same pads on every track: 1 Intro, 2-3 Builds/Breaks, 4 Drop 1, "
                                     "5 Outro, 8 Drop 2; 6 and 7 free. An empty slot stays empty."},
    "Minimal": {"pads": 2, "labels": ["Drop", "Outro", "Mix out"],
                "note": "First Drop + Outro (Mix out if the track has no real outro)"},
    "Standard": {"pads": 4, "labels": ["Build", "Drop", "Break", "Outro"], "note": "One of each"},
    FULL: {"note": "All strong points, by the priorities in Settings"},
    "Build-ups first": {"pads": 6, "note": "First Drop, then every Build, before second Drops and Breaks",
                        "score": {"Intro": (100, 0), "Build": (90, 1), "Drop": (95, 35), "Outro": (70, 0),
                                  "Break": (40, 15)}},
}


@dataclass
class Candidate:
    id: str                   # "<type>#<n>", n counted through the track
    type: str
    time: float
    name: str
    label: str                # colour / section vocabulary
    n: int = 1
    order: int = 1            # preference among the same type (usually = n)
    bars: int = 0
    end: float | None = None  # set = a loop
    conf: float | None = None
    ok: bool = True           # False: only when ticked for this track (tiny outro, a break that keeps its kick)
    first: bool = False       # the track's first section
    was: float | None = None  # where it was before a habit moved it


def clean_pads(pads) -> list[str] | None:
    """Eight valid roles, or None."""
    pads = list(pads or [])
    pads = ["Best" if p == "Vocal" else p for p in pads]      # until 1.2 a pad could hold the first vocal
    return pads if len(pads) == 8 and all(p in ROLES for p in pads) else None


def clean_place(place) -> dict:
    """What the user put on single pads of one track: {"3": {"t": s, "name", "label"}, "6": None (left empty)}."""
    out = {}
    for k, v in (place or {}).items():
        if str(k) not in "01234567" or len(str(k)) != 1:
            continue
        if v is None:
            out[str(k)] = None
        else:
            t = float(v["t"])
            if not 0 <= t < 36000:                            # also refuses nan
                raise ValueError("that is not a place in the song")
            name = "".join(c for c in str(v.get("name") or "") if c.isprintable()).strip()[:40]
            out[str(k)] = {"t": round(t, 3), "name": name or "Cue",
                           "label": v.get("label") if v.get("label") in LABELS else "Groove"}
            if v.get("end") is not None and t < float(v["end"]) < 36000:
                out[str(k)]["end"] = round(float(v["end"]), 3)
    return out


def clean_take(take) -> dict:
    """The user's own rekordbox cues he replaced on this track: {"3": [start, name]}."""
    return {str(k): [round(float(v[0]), 3), str(v[1])] for k, v in (take or {}).items()
            if len(str(k)) == 1 and str(k) in "01234567" and 0 <= float(v[0]) < 36000}


def clean(spec: dict | None) -> dict:
    """A spec with only valid content (from the page, a TOML file or an old settings file)."""
    s = dict(spec or {})
    out = {"name": str(s.get("name") or FULL)[:40]}
    if s.get("cues") is not None:
        out["cues"] = [str(c) for c in s["cues"] if str(c).split("#")[0] in TYPES][:8]
    if s.get("labels"):
        out["labels"] = [x for x in dict.fromkeys(s["labels"]) if x in TYPES]
    if s.get("every"):
        out["every"] = [x for x in dict.fromkeys(s["every"]) if x in out.get("labels", [])]
        if not out["every"]:
            del out["every"]
    if s.get("layout"):
        out["layout"] = True
    if s.get("fav") is not None:
        out["fav"] = [str(c) for c in s["fav"] if str(c).split("#")[0] in FAV][:8]
    if s.get("place"):
        out["place"] = clean_place(s["place"])
        if not out["place"]:
            del out["place"]
    for k in ("pads", "keep_free"):
        if s.get(k) is not None:
            out[k] = max(0, min(8, int(s[k])))
    return out


def all_presets(user: dict | None = None) -> dict[str, dict]:
    """Built-in presets + the user's own ([presets.<name>] in settings.toml)."""
    out = {k: dict(v, name=k) for k, v in BUILTIN.items()}
    for k, v in (user or {}).items():
        if k not in BUILTIN:
            out[k] = dict(clean(v), name=k)
    return out


def resolve(run_preset: str | None, track: dict | None, user: dict | None = None) -> dict:
    """The spec for one track: its own setting wins over the preset chosen for the run."""
    ps = all_presets(user)
    if track:
        if track.get("preset") in ps:
            s = dict(ps[track["preset"]])
            if track.get("keep_free") is not None:
                s["keep_free"] = track["keep_free"]
            if track.get("fav") is not None and s.get("layout"):
                s["fav"] = clean({"fav": track["fav"]})["fav"]
            if track.get("place") and s.get("layout"):
                s["place"] = clean_place(track["place"])
        else:
            s = clean({**track, "name": "Custom"})
    else:
        s = dict(ps.get(run_preset or DEFAULT, ps[DEFAULT]))
    s.pop("note", None)
    if s.get("layout") and PADS != DEFAULT_PADS:
        s["slots"] = list(PADS)
    return s


def pick(cands: list[Candidate], spec: dict | None, n_pads: int, taken, bar: float,
         default_score, default_max: int, default_free: int, cap: int | None = None) -> list[Candidate]:
    """The candidates that get a pad, in time order. n_pads: pads the user has not used (keep_free counts
    from these); cap: the most pads Arsis may fill (the free ones minus pads 6 / 7)."""
    spec = spec or {"name": FULL}
    exact = spec.get("cues")
    keep = spec.get("keep_free", default_free)
    room = max(0, n_pads - keep if cap is None else min(n_pads - keep, cap))
    room = min(room, len(exact) if exact is not None else spec.get("pads", default_max))
    score = spec.get("score")
    labels, every = spec.get("labels"), spec.get("every", [])

    def rank(c: Candidate):
        if exact is not None:
            return (exact.index(c.id),) if c.id in exact else None
        if not c.ok:
            return None
        if score:
            if c.type not in score:
                return None
            p, rep = score[c.type]
            return (-(p - rep * (c.order - 1)),)
        if labels is not None:
            if c.type not in labels:
                return None
            return (1 if c.type in every else c.order, labels.index(c.type), c.order)
        p = default_score(c)
        return None if p is None else (-p,)
    ranked = sorted(((r, i, c) for i, c in enumerate(cands) if (r := rank(c)) is not None), key=lambda x: x[:2])
    chosen: list[Candidate] = []
    for _, _, c in ranked:
        # the user's own cue already marks this point (rekordbox can count bar 1 from the 2nd bar: a cue
        # there is the user's mix-in)
        near = SAME + (bar if c.first else 0.0)      # whatever the first section is called
        if c.type not in LOOPS and any(abs(c.time - t) <= near for t in taken):
            continue
        twin = next((x for x in chosen if c.type not in LOOPS and x.type not in LOOPS
                     and abs(x.time - c.time) <= SAME), None)
        if twin is not None:                    # one pad is enough; its name says both
            if twin.type in JOIN and c.type not in JOIN:          # the section names the pad
                old = dataclasses.replace(twin)
                twin.name, twin.type, twin.label, twin.id = c.name, c.type, c.label, c.id
                c = old
            if c.type in JOIN and c.type != twin.type and f"+ {c.type}" not in twin.name:
                twin.name = f"{twin.name} + {c.type}"
            continue
        if len(chosen) < room:
            chosen.append(c)
    return sorted(chosen, key=lambda c: (c.time, c.end is not None))


def slot_pick(cands: list[Candidate], spec: dict, free, taken, bar: float) -> list[tuple[int, Candidate]]:
    """[(pad, candidate)] for a layout: every pad has a role (ROLES). free: the pads the user has not used.
    An empty slot stays empty; a pad holding the user's own cue is his (ours is not moved elsewhere)."""
    slots, plain = clean_pads(spec.get("slots")) or DEFAULT_PADS, getattr(PLAIN, "on", False)
    free = set(free)
    by_t = lambda xs: sorted(xs, key=lambda c: c.time)
    mine = lambda c: any(abs(c.time - t) <= SAME + (bar if c.first else 0.0) for t in taken)
    real = [c for c in cands if c.ok and c.end is None]
    ok = [c for c in real if not mine(c)]
    of = lambda t: by_t(c for c in real if c.type == t)
    nth = lambda xs, n: xs[n - 1] if len(xs) >= n else None
    drops = of("Drop")                     # Drop 2 stays Drop 2 even if Drop 1 is his

    def before(d, lo):
        return max((c for c in real if c.type == "Build" and lo < c.time < d.time - SAME), key=lambda c: c.time,
                   default=None)
    lead = [before(d, drops[i - 1].time if i else -1.0) for i, d in enumerate(drops[:2])]
    point = {"Intro": next((c for c in real if c.type == "Intro" and c.first), None),
             "Outro": next((c for c in reversed(real) if c.type == "Outro"), None),
             "Drop 1": nth(drops, 1), "Drop 2": nth(drops, 2), "Drop 3": nth(drops, 3),
             "Build 1": nth(lead, 1), "Build 2": nth(lead, 2), "Break 1": nth(of("Break"), 1),
             "Break 2": nth(of("Break"), 2), "Vocal": nth(of("Vocal in"), 1), "Mix out": nth(of("Mix out"), 1)}
    out: list[tuple[int, Candidate]] = []

    def put(pad, c):                       # the slot of a point the user already marked stays empty
        if SURE_ONLY and not plain and c is not None and c.conf is not None and c.conf < WEAK and c.label in ("Drop", "Build", "Break"):
            return
        if c is not None and pad in free and not mine(c):
            out.append((pad, c))
    end, habits = max((c.time for c in real), default=0.0), {} if plain else HABITS
    for pad, role in enumerate(slots):
        c = point.get(role)
        if c is not None and habits.get(role) and bar and 0 <= c.time + habits[role] * bar <= end + FAR_END * bar:
            c = dataclasses.replace(c, time=c.time + habits[role] * bar, first=False, was=c.time)
        put(pad, c)
    fixed = [c for pad, c in out]

    # "Best" pads: Builds (the one right before Drop 1, then before Drop 2), Breaks, vocal entries
    best = [pad for pad, role in enumerate(slots) if role == "Best"]
    if spec.get("fav") is not None:
        ids = spec["fav"]
        pool = sorted((c for c in cands if c.id in ids and c.end is None and not mine(c)), key=lambda c: ids.index(c.id))
    else:
        rank = lambda c: (0 if c in lead and c is not None else 1, FAV.index(c.type), c.order, c.time)
        pool = sorted((c for c in ok if c.type in FAV), key=rank)
    favs: list[Candidate] = []
    for c in pool if best else []:
        twin = next((x for x in fixed + favs if abs(x.time - c.time) <= SAME), None)
        if twin is not None:
            if c.type in VOCAL and "+ Vocal in" not in twin.name and twin.type not in VOCAL:
                twin.name = f"{twin.name} + Vocal in"       # one cue, both names
            continue
        if len(favs) < len(best):
            favs.append(c)
    for pad, c in zip(best, by_t(favs)):
        put(pad, c)
    # a vocal entry exactly at a chosen point still joins its name, also when it got no pad of its own
    for c in ok:
        if c.type in ("Vocal in",):
            twin = next((x for _, x in out if abs(x.time - c.time) <= SAME and x.type not in VOCAL), None)
            if twin is not None and "+ Vocal in" not in twin.name:
                twin.name = f"{twin.name} + Vocal in"
    # pads the user set himself on this track, any pad; his own rekordbox cues (not in free) still win
    place = {int(k): v for k, v in (spec.get("place") or {}).items()}
    out = [(p, c) for p, c in out if p not in place]
    out += [(p, Candidate(f"Yours#{p + 1}", "Yours", v["t"], v["name"], v["label"], end=v.get("end")))
            for p, v in place.items() if v and p in free]
    return sorted(out, key=lambda x: x[0])


def numbered(label: str, k: int, total: int) -> str:
    """"Drop 1", "Drop 2" when the track has several, plain "Drop" when it has one."""
    return label if total < 2 else f"{label} {k}"


def vocal_style(sections, runs) -> str:
    """HANDOFF 8.5: "festival" = vocals in the breaks / builds, drops instrumental; "vocal" = the drops
    carry vocals; "" = no vocals or unclear. runs: [(start_bar, end_bar, ...)]."""
    def share(labels):
        bars = [b for s in sections if s.label in labels for b in range(s.start_bar, s.end_bar)]
        return sum(any(r[0] <= b < r[1] for r in runs) for b in bars) / len(bars) if bars else None
    if not runs:
        return ""
    drop, thin = share(("Drop",)), share(("Break", "Build"))
    if drop is None:
        return ""
    if drop >= 0.4:
        return "vocal"
    return "festival" if drop <= 0.15 and (thin or 0) >= 0.3 else ""


def section_at(sections, bar: int, end: int | None = None) -> str:
    """The section a passage belongs to: where most of its first 4 bars are."""
    end = min(end or bar + 4, bar + 4)
    best = max(sections, key=lambda s: min(end, s.end_bar) - max(bar, s.start_bar), default=None)
    return best.label if best else "Groove"


def vocal_candidates(sections, runs, acapella, t_of, n_bars: int, drums_from: int, drums_to: int) -> list[Candidate]:
    """Vocal in / out / section for every passage, the best acapella, instrumental stretches (>= 16 bars
    between the intro and the outro). runs: [(start, end)] in bars."""
    out = []
    names = [f"Vocal in ({section_at(sections, a, b)})" for a, b in runs]
    fest = vocal_style(sections, runs) == "festival"
    home = [fest and section_at(sections, a, b) not in ("Break", "Build") for a, b in runs]
    order = {i: k for k, i in enumerate(sorted(range(len(runs)), key=lambda i: (home[i], i)), start=1)}
    for i, (a, b) in enumerate(runs):
        n = names[:i + 1].count(names[i])
        nm = names[i] + (f" {n}" if names.count(names[i]) > 1 else "")
        c = dict(label="Vocal", n=i + 1, order=order[i], bars=b - a)
        out.append(Candidate(f"Vocal in#{i + 1}", "Vocal in", t_of(a), nm, **c))
        out.append(Candidate(f"Vocal section#{i + 1}", "Vocal section", t_of(a),
                             f"{numbered('Vocals', i + 1, len(runs))}, {b - a} bars", **c))
        if b < n_bars:
            out.append(Candidate(f"Vocal out#{i + 1}", "Vocal out", t_of(b),
                                 numbered("Vocal out", i + 1, len(runs)), **c))
    if acapella:
        a, b = acapella
        out.append(Candidate("Acapella#1", "Acapella", t_of(a), f"Acapella, {b - a} bars", "Vocal", bars=b - a))
    if runs:                                 # a track without any vocals is instrumental everywhere
        edges = [drums_from] + [x for a, b in runs for x in (a, b)] + [drums_to]
        gaps = [(max(a, drums_from), min(b, drums_to)) for a, b in zip(edges[::2], edges[1::2])]
        gaps = [(drums_from + 4 * -((drums_from - a) // 4), b) for a, b in gaps]      # up to the next 4-bar line
        gaps = [(a, b) for a, b in gaps if b - a >= 16]
        by_len = sorted(range(len(gaps)), key=lambda i: gaps[i][0] - gaps[i][1])
        for i, (a, b) in enumerate(gaps):
            out.append(Candidate(f"Instrumental#{i + 1}", "Instrumental", t_of(a),
                                 f"{numbered('Instrumental', i + 1, len(gaps))}, {b - a} bars", "Groove", n=i + 1,
                                 order=by_len.index(i) + 1, bars=b - a))
    return out
