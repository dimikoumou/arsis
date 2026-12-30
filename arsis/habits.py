"""Learns from the cues you move. If you keep putting the same pad the same distance from where the app puts it, in the
app or in rekordbox, it offers to do that by itself. It never changes anything without being told to."""
from __future__ import annotations

MIN_SONGS = 3           # the same change on this many songs
SHARE = .6              # and on this share of the songs where that pad was looked at
FAR = 16.0              # bars: further than this he picked another moment, not another place for the same one


def _bars(dt: float, bar: float) -> float | None:
    """The distance in bars if it is a whole number of beats, else None."""
    b = round(dt / bar * 4) / 4
    return b if b and abs(b) <= FAR and abs(b * bar - dt) < max(.03, .03 * bar) else None


def look(tracks: list[dict], pads: list[str]) -> list[dict]:
    """tracks: [{"song", "bar", "auto": {pad: (t, label)}, "his": {pad: (t, label[, role])}}], only songs he looked after.
    auto = without any habit. Returns [{"kind": "shift", "role", "bars", "songs"} or {"kind": "swap", "pad", "role", "songs"}]."""
    moved, seen, instead = {}, {}, {}
    for x in tracks:
        for pad, (t, label) in x["auto"].items():
            role = pads[pad]
            if role == "Free":
                continue
            key = role if role != "Best" else f"Best {pad}"
            seen[key] = seen.get(key, 0) + 1
            if pad not in x["his"]:
                continue
            u, l2, *r2 = x["his"][pad]          # r2: which one it is, "Build 2"
            if abs(u - t) < .02:
                continue
            b = _bars(u - t, x["bar"])
            if b is not None and role != "Best":
                moved.setdefault((role, b), set()).add(x["song"])
            elif role == "Best" and r2 and r2[0] and r2[0] not in pads:
                instead.setdefault((pad, r2[0]), set()).add(x["song"])
    out = [{"kind": "shift", "id": f"shift {role} {b}", "role": role, "bars": b, "songs": len(s)}
           for (role, b), s in moved.items() if len(s) >= MIN_SONGS and len(s) >= SHARE * seen[role]]
    out += [{"kind": "swap", "id": f"swap {pad} {label}", "pad": pad, "role": label, "songs": len(s)}
            for (pad, label), s in instead.items() if len(s) >= MIN_SONGS and len(s) >= SHARE * seen[f"Best {pad}"]]
    return sorted(out, key=lambda x: (-x["songs"], x["id"]))
