"""Compare TrackSense grids (from output JSONs) with rekordbox's grid (collection XML).

  python -m tracksense.gridcheck rekordbox.xml out_rules out_allin1_rules

Per track and output dir: BPM difference, beat-line offset at the start and at the end of the track
(ms, wrapped to ±half a beat; + = TrackSense's beat line is later than rekordbox's), and the downbeat
offset in beats (0 = same bar line; 2 = a half-bar off, etc.).
"""
from __future__ import annotations

import argparse
import glob
import json
import os

from .rekordbox import read_grids


def offsets(g: dict, rb, duration: float) -> dict:
    p_rb = rb.beat_period
    p = 60.0 / g["bpm"]

    def beat_off(t):                    # TrackSense beat line nearest to rekordbox beat at ~t
        k_rb = round((t - rb.first_beat) / p_rb)
        t_rb = rb.first_beat + k_rb * p_rb
        k = round((t_rb - g["first_beat"]) / p)
        d = g["first_beat"] + k * p - t_rb
        return d
    d0, d1 = beat_off(5.0), beat_off(duration - 5.0)
    # downbeat: rekordbox downbeat vs TrackSense downbeat, in beats mod 4
    db = ((g["downbeat"] - rb.downbeat) / p_rb) % 4
    return {"bpm_diff": round(g["bpm"] - rb.bpm, 3),
            "beat_ms_start": round(d0 * 1000, 1), "beat_ms_end": round(d1 * 1000, 1),
            "downbeat_beats": round(db if db <= 2 else db - 4, 2)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tracksense.gridcheck")
    ap.add_argument("xml")
    ap.add_argument("out_dirs", nargs="+")
    a = ap.parse_args(argv)
    grids = read_grids(a.xml)
    print(f"{'track':28s} {'output':18s} {'BPM':>7s} {'dBPM':>7s} {'beat@start':>11s} {'beat@end':>9s} {'downbeat':>9s}")
    for d in a.out_dirs:
        for j in sorted(glob.glob(os.path.join(d, "*.json"))):
            an = json.load(open(j))
            rb = grids.get(os.path.abspath(an["path"]))
            if rb is None:
                continue
            o = offsets(an["grid"], rb, an["duration"])
            print(f"{os.path.basename(j)[:28]:28s} {os.path.basename(os.path.normpath(d))[:18]:18s} "
                  f"{an['grid']['bpm']:7.2f} {o['bpm_diff']:+7.3f} {o['beat_ms_start']:+9.1f}ms "
                  f"{o['beat_ms_end']:+7.1f}ms {o['downbeat_beats']:+8.2f}b")


if __name__ == "__main__":
    main()
