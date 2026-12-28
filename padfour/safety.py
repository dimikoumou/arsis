"""Part 4.2: never be silently wrong.

precheck(): before any analysis, from the file + rekordbox's entry -> a SKIP (track not touched) or a
REFUSE (track written back with no Pad Four cues and "Check cues") reason, or None.
assess(): after analysis -> refuse (not music / no steady beat) or flags (Check cues, cues still written).

Thresholds were set on the golden tracks (Stardust, Demo Track 1/2), synthetic songs with an exact
grid, and non-music test files (speech, noise, a beatless pad); see tests/.
"""
from __future__ import annotations

import os

MAX_MINUTES = 15.0        # longer = a DJ mix / live set: refused
MIN_SECONDS = 60.0        # shorter = a loop / jingle / sample: refused
MIN_BARS = 32             # at the track's tempo
MIN_CLARITY = 1.45        # beat_clarity below this: no steady beat (speech, ambient, noise): refused
LOW_CLARITY = 1.8         # below this: flagged (weak beat; cues may be off)
KICK_MEDIAN_MS = 20.0     # rekordbox's grid vs the kick attacks: median offset beyond this -> flag
DRIFT_MS = 30.0           # the beat moves this far against rekordbox's grid over the track -> flag
# allin1 vs audio-only boundary agreement (confidence["rules_agreement"]) is recorded but NOT a flag:
# it was 30% on Stardust, whose cues the user confirmed correct (the audio-only rules are the weak side).
WEAK_CUE = 0.35           # a Drop / Build / Break pad whose boundary strength is below this -> flag


class Skip(Exception):
    """Track not touched at all (not in rekordbox, file missing, no grid)."""


def precheck(path: str, rb, duration: float | None) -> str | None:
    """Raise Skip for tracks that must not be written; return a refusal reason or None."""
    if not os.path.exists(path):
        raise Skip("file not found (moved or deleted?)")
    if rb is None:
        raise Skip("not in the exported rekordbox collection (add it to rekordbox, let it analyse, export again)")
    if duration is None:
        raise Skip("could not read the audio file")
    if rb.grid is None:
        if rb.grid_problem.startswith("no beatgrid"):
            raise Skip(rb.grid_problem)
        return rb.grid_problem                     # tempo change / not 4/4: refuse
    if duration > MAX_MINUTES * 60:
        return f"longer than {MAX_MINUTES:.0f} min ({duration / 60:.0f} min): a DJ mix or set?"
    if duration < MIN_SECONDS or duration / rb.grid.bar_period < MIN_BARS:
        return f"too short ({duration:.0f} s) for phrase analysis"
    return None


def assess(a, rb=None, ai_grid=None) -> tuple[str | None, list[str]]:
    """(refusal reason or None, flags). Also fills a.confidence."""
    conf = a.confidence
    conf["beat_clarity"] = a.beat_clarity
    near_bpm, near_c = conf.get("near_bpm"), conf.get("near_clarity") or 0.0
    if max(a.beat_clarity, near_c) < MIN_CLARITY:
        return (f"no steady beat (beat clarity {a.beat_clarity:.2f}): speech, ambient or not a DJ track?",
                [])
    flags = []
    if near_bpm and near_c >= LOW_CLARITY and near_c > 1.4 * a.beat_clarity:
        # a clear beat just next to the grid's tempo: the grid's BPM is slightly off
        flags.append(f"BPM looks off: steady beat at ~{near_bpm:.2f} BPM, the grid says {a.grid.bpm:.2f} "
                     "(cues drift off the beat; fix the grid in rekordbox)")
    if a.beat_clarity < LOW_CLARITY:
        flags.append(f"weak beat (clarity {a.beat_clarity:.2f})")
    k = a.grid.kick_error_ms
    if k:
        conf["kick_median_ms"] = k["median"]
        if abs(k["median"]) > KICK_MEDIAN_MS:
            flags.append(f"rekordbox grid sits {k['median']:+.0f} ms off the kicks")
    if conf.get("other_tempo"):
        flags.append(f"part of the track runs at ~{conf['other_tempo']:.0f} BPM, rekordbox's grid says "
                     f"{a.grid.bpm:.2f}: tempo change? (cues after it may be off the beat)")
    drift = conf.get("grid_drift_ms", 0.0)
    if drift > DRIFT_MS:
        flags.append(f"beat drifts {drift:.0f} ms against rekordbox's grid (tempo not steady, or wrong BPM?)")
    if ai_grid is not None and a.grid is not None:
        g = a.grid
        ratio = ai_grid.bpm / g.bpm
        conf["allin1_bpm"] = round(ai_grid.bpm, 2)
        if min(abs(ratio - r) for r in (0.5, 1.0, 2.0)) > 0.01:
            flags.append(f"BPM: rekordbox {g.bpm:.2f}, allin1 {ai_grid.bpm:.2f}")
        elif abs(ratio - 1.0) < 0.01:
            # where does allin1's downbeat fall on rekordbox's grid? (in beats, 0 = same bar line)
            off = ((ai_grid.downbeat - g.downbeat) / g.beat_period) % 4
            off_beats = round(off) % 4
            conf["downbeat_offset_beats"] = round(off if off < 2 else off - 4, 2)
            if off_beats != 0 and abs(off - round(off)) < 0.25:
                flags.append(f"downbeat: allin1 puts beat 1 {off_beats} beat(s) after rekordbox's "
                             f"(check the grid's bar lines in rekordbox)")
    if conf.get("drop_guess"):
        flags.append("the beat never drops out: the Drop pad is a guess (biggest change in the arrangement)")
    return None, flags + pad_flags(a)


PAD_FLAGS = ("unsure where the drop is", "weak boundary under", "no hot cues found")


def pad_flags(a) -> list[str]:
    """The doubts that depend on which points got a pad."""
    flags = []
    if a.confidence.get("labels_stable") is False:
        flags.append("unsure where the drop is: check the Drop pads")
    weak = [c for c in a.cues if c.hot is not None and c.label in ("Drop", "Build", "Break")
            and c.conf is not None and c.conf < WEAK_CUE]
    if weak:
        flags.append("weak boundary under " + ", ".join(c.name for c in weak))
    if not any(c.hot is not None for c in a.cues):
        flags.append("no hot cues found")
    return flags
