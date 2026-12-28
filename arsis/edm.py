"""EDM section labels from the per-bar measurements of mixbars.py.

The one fact everything hangs on is whether the KICK AND LOW END ARE PLAYING, bar by bar. That gives "thin runs" (kick out or filtered away) and the exact bar where the beat returns:

  Drop   the beat (kick + bass) returns after a thin run
  Build  the end of that thin run: all of it if <= 16 bars, else its last 8 (up to 16 while it rises).
         A run of 9-16 bars is split only when a flat breakdown audibly turns into a riser / snare roll
  Break  the flat part before the Build, or a long (> 8 bars) thin run that leads nowhere
  Groove everything with the beat in, including thin dips <= 8 bars that don't lead to a Drop
  Intro  the first section + following drums-only sections; Outro the stripped tail
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

EDGE_MAX = 34           # bars: longest Intro / Outro (32 + a ring-out bar or two)
GAP_MAX = 4             # a kick gap this short is a fill, not a section
ISLAND_MIN = 6          # the beat must play this many bars to count as "back"
BUILD, BUILD_MAX = 8, 16
THINNER = 1.0            # dB: how much melody and voice step back where an Outro begins
AWAY = 5.0               # dB: how far the lows must have dropped before a Drop (measured on the mix)


@dataclass(frozen=True)
class Limits:
    kick: float = -5.0          # dB below the track's own full kick
    low: float = -4.5           # the same for everything under 120 Hz


# the second / third opinion: a Drop that only exists at one exact threshold is not trustworthy
VARIANTS = (Limits(-4.0, -3.7), Limits(-7.0, -6.0))


def _runs(v: np.ndarray, value: bool) -> list[tuple[int, int]]:
    out, k = [], 0
    while k < len(v):
        j = k
        while j < len(v) and v[j] == v[k]:
            j += 1
        if v[k] == value:
            out.append((k, j))
        k = j
    return out


def beat_playing(B: dict, lim: Limits = Limits()) -> np.ndarray:
    """Per bar: kick on (nearly) every beat at its normal level, with the low end there."""
    on = (B["kick_beats"] >= 3) & (B["kick"] >= lim.kick) & (B["low"] >= lim.low)
    n = len(on)
    for a, b in _runs(on, False):
        if b - a <= GAP_MAX and a > 0 and b < n:
            on[a:b] = True
    for a, b in _runs(on, True):
        if b - a < ISLAND_MIN and a > 0 and b < n:
            on[a:b] = False
    return on


def _change(v: np.ndarray) -> float:
    """Total change along v by a straight-line fit."""
    return 0.0 if len(v) < 4 else float(np.polyfit(np.arange(len(v)), v, 1)[0] * (len(v) - 1))


def rising(B: dict, a: int, b: int) -> bool:
    """Tension rises over [a, b): highs open up, percussion gets denser, or the low end is swept out.
    The last bar (often a gap before the drop) is not judged."""
    b = max(a + 4, b - 1)
    return (_change(B["high"][a:b]) >= 6 or _change(B["onsets"][a:b]) >= 4 or _change(B["low"][a:b]) <= -8)


def _turns(B: dict, a: int, s: int, d: int) -> bool:
    """A flat breakdown [a, s) turns into a build [s, d): percussion comes in, or the highs start rising."""
    m = lambda k, x, y: float(B[k][x:y].mean())
    return (m("onsets", s, d) - m("onsets", a, s) >= 4
            or m("high", s, d - 1) - m("high", a, s - 1) >= 10
            or (_change(B["high"][s:d]) >= 6 and _change(B["high"][a:s]) < 3))


def _leaves_at(f: int, bounds: list[int], anchor: int) -> int:
    """Phrase line for a kick that goes out at bar f (often a fill 1-4 bars before the line)."""
    near = [b for b in bounds if f - 1 <= b <= f + GAP_MAX]
    if near:
        return min(near, key=lambda b: ((anchor - b) % 8 != 0, abs(b - f)))
    for step in (8, 4):
        for b in range(f, f + GAP_MAX + 1):
            if (anchor - b) % step == 0:
                return b
    return f


def _stripped(B: dict, a: int, b: int) -> bool:
    """Melody and vocals gone: an outro / DJ-tool passage."""
    return B["other"][a:b].mean() <= -15 and B["vocals"][a:b].mean() <= -15


def _thin_runs(B, bounds, on, first):
    """[(start, drop bar, stripped)] of inner thin runs, starts on a phrase line. stripped: the kick stays
    in, but melody and hats are gone."""
    n, out = len(on), []
    for a, d in _runs(on, False):
        if a <= first or d >= n:
            continue
        # the beat may creep back in for a bar or two, stop, and only then hit (a fill before the drop)
        d = next((k for k in range(d + 1, min(d + 4, n)) if B["kick_beats"][k - 1] < 3 and B["kick_beats"][k] >= 3
                  and B["kick"][k] >= B["kick"][d] + 1.5), d)
        near = [b for b in bounds if abs(b - d) <= 1]
        d = near[0] if near else d
        a = _leaves_at(a, bounds, d)
        if d - a >= 4:
            out.append((a, d, False))
    # the same thing without the kick going out: melody and hats drop away for >= 8 bars under a vocal,
    # then a short gap, then everything slams back in (Stardust)
    raw_gap = (B["kick_beats"] < 3) | (B["kick"] < -8)
    for a, d in _runs(raw_gap, True):
        if not (1 <= d - a <= GAP_MAX) or d + 8 > n or any(x <= a < y for x, y, _ in out):
            continue
        back = B["other"][d:d + 8].mean()
        k = a
        while k > first and B["other"][k - 1] <= back - 10:
            k -= 1
        if a - k >= 8 and B["other"][k:a].mean() <= back - 18 \
                and B["onsets"][d:d + 8].mean() >= B["onsets"][k:a].mean():
            out.append((_leaves_at(k, bounds, d), d, True))
    return sorted(out)


def _was_away(B, a, d) -> bool:
    """The low end really left before the beat came back: not just a lighter groove. (Measured on the whole mix,
    where a bass line can hide a missing kick, a thin run alone does not prove a breakdown.)"""
    low, back = B["low"][a:d], B["low"][d:d + 4].mean()
    gone = back - np.sort(low)[: max(2, (d - a) // 2)].mean()
    return gone >= AWAY and (B["kick_beats"][a:d].mean() < 2 or back - low[-4:].mean() >= 4)


def _is_drop(B, on, d, a=None) -> bool:
    n, e = len(on), min(len(on), d + 8)
    if a is not None and "own" in B and not _was_away(B, a, d):
        return False
    return (n - d >= 8 and on[d:e].sum() >= 6 and B["bass"][d:e].mean() >= -10 and not _stripped(B, d, e))


def label(bounds: list[int], B: dict, first: int = 0, lim: Limits = Limits()) -> tuple[list[int], list[str], dict]:
    """bounds: section starts + end from the segmentation. Returns (bounds, labels, info); info["sure"] =
    bars where the stems themselves prove a boundary, info["guess"] = the Drop is a fallback guess."""
    n = bounds[-1]
    on = beat_playing(B, lim)
    fixed: dict[int, str] = {}          # start bar -> label, boundaries that must exist
    ends: dict[int, int] = {}
    spans: list[tuple[int, int, str]] = []
    inner = [b for b in bounds if first < b < n]

    # a track that opens with >= 16 beatless bars: intro, then the lead-in to the first drop
    lead = _runs(on, False)[0] if not on[first] and not on.all() else None
    if lead and lead[0] <= first and lead[1] < n and B["kick_beats"][first:lead[1]].mean() < 2:
        d = min((b for b in inner if abs(b - lead[1]) <= 1), default=lead[1])
        cut = [b for b in inner if first + 4 <= b <= d - 4]
        if d - first >= 16 and _is_drop(B, on, d):
            s = max(cut) if cut else d - 8
            spans.append((s, d, "Build" if rising(B, s, d) else "Break"))
            fixed[d] = "Drop"

    for a, d, strip in _thin_runs(B, inner, on, first):
        L = d - a
        if not _is_drop(B, on, d, None if strip else a):
            if L > 8 and (strip or "own" not in B or B["low"][a:d].mean() <= -6):
                spans.append((a, d, "Break"))
            continue
        # the kick is out but the low end still carries on: not a breakdown yet
        while not strip and L > 16 and (nx := [b for b in inner if a + 4 <= b <= d - 8]) and B["low"][a:nx[0]].mean() > -4:
            spans.append((a, nx[0], "Groove"))
            a, L = nx[0], d - nx[0]
        s = a
        if L > BUILD_MAX:
            s = d - BUILD
            # longer only if the first part already rises, or a beat that is still in gets swept out
            longer = [b for b in inner if BUILD < d - b <= BUILD_MAX and rising(B, b, d) and
                      (rising(B, b, d - BUILD) or B["low"][b:b + 2].mean() >= -4)]
            if longer:
                s = max(longer)
        elif L >= 12 and _turns(B, a, d - BUILD, d):
            s = d - BUILD
        if s > a:
            spans.append((a, s, "Break"))
        spans.append((s, d, "Build"))
        fixed[d] = "Drop"

    must = sorted({x for a, b, _ in spans for x in (a, b)} | set(fixed))
    keep = [b for b in inner if all(abs(b - m) >= 4 for m in must)
            and not any(a < b < e and lab != "Groove" for a, e, lab in spans)
            and not any(0 < b - d < 8 for d in fixed)]
    bs = sorted({bounds[0], n} | ({first} if first else set()) | set(must) | set(keep))
    bs = [b for b in bs if bounds[0] <= b <= n]
    labels = []
    for a, b in zip(bs[:-1], bs[1:]):
        lab = fixed.get(a) or next((l for x, y, l in spans if x <= a < y), "Groove")
        labels.append(lab)

    m = len(labels)
    i0 = bs.index(first)
    if m - i0 >= 3 and bs[i0 + 1] - first <= EDGE_MAX and labels[i0] == "Groove":
        k = i0                              # Intro: + drums-only sections before the bass comes in
        while k < m - 1 and labels[k] == "Groove" and bs[k + 1] - first <= EDGE_MAX and \
                (k == i0 or (B["bass"][bs[k]:bs[k + 1]].mean() <= -20 and on[bs[k]:bs[k + 1]].mean() > 0.5)):
            labels[k] = "Intro"
            k += 1
    if first:
        labels[0] = "Intro"
    if m >= 3 and n - bs[-2] <= EDGE_MAX and labels[-1] in ("Groove", "Break"):
        k = m - 1                           # Outro: + stripped sections before it
        labels[k] = "Outro"
        while k > 1 and labels[k - 1] == "Groove" and n - bs[k - 1] <= EDGE_MAX and _stripped(B, bs[k - 1], bs[k]):
            k -= 1
            labels[k] = "Outro"

    if "own" in B and m >= 3:           # measured on the mix: the Outro starts where melody and voice thin out
        def thinner(c):
            return float(B["mid"][max(0, c - 8):c].mean() - B["mid"][c:max(c + 8, n - 2)].mean())
        last = next((k for k in range(m - 1, 0, -1) if labels[k] in ("Drop", "Build", "Break")), 0)
        # where a section starts; if none fits, a 4-bar line after the last Drop with a clear step down
        fits = lambda c, least: 8 <= n - c <= EDGE_MAX and B["kick_beats"][c:c + 4].mean() >= 2 and thinner(c) >= least
        cand = [c for c in bs[last + 1:m] if fits(c, THINNER)] or \
            [c for c in range(bs[last] + 8, n - 7, 4) if fits(c, 2 * THINNER)]
        if cand:
            c = max(cand, key=lambda c: (thinner(c), -c))
            if c not in bs:
                k = max(i for i in range(m) if bs[i] < c)
                bs.insert(k + 1, c)
                labels.insert(k + 1, "Outro")
                m += 1
            for k in range(last + 1, m):
                labels[k] = "Outro" if bs[k] >= c else "Groove"

    guess = False
    if "Drop" not in labels:                # the beat never leaves: the biggest arrangement step up
        full = lambda a, b: B["other"][a:b].mean() + B["mid"][a:b].mean()
        jumps = [(full(bs[k], bs[k + 1]) - full(bs[k - 1], bs[k]), k) for k in range(1, m)
                 if labels[k] == "Groove" and bs[k + 1] - bs[k] >= 8]
        if jumps and max(jumps)[0] >= 4:
            labels[max(jumps)[1]] = "Drop"
            guess = True
    # a "Break" that keeps its kick (only melody and hats leave) is worth no pad
    soft = [a for a, b, l in zip(bs[:-1], bs[1:], labels) if l == "Break" and B["kick_beats"][a:b].mean() > 2]
    return bs, labels, {"sure": must, "guess": guess, "soft": soft}
