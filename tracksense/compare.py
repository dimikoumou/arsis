"""Compare TrackSense outputs (or references) for the same track on one timeline.

  python -m tracksense.compare out_rules/X.json out_allin1_model/X.json [--ref name=0,31.0,62.5,...]

Prints a table of section starts in seconds and bars (on the first file's grid) and the pairwise
boundary F-measure at a ±1-bar window (mir_eval.segment.detection). Without hand labels this is
agreement between methods, not accuracy.
"""
from __future__ import annotations

import argparse
import json
import os

import mir_eval
import numpy as np


def load(path):
    a = json.load(open(path))
    name = a.get("backend") or os.path.basename(os.path.dirname(path))
    starts = [s["start"] for s in a["sections"]]
    labels = [s["label"] for s in a["sections"]]
    return name, a, np.array(starts), labels


def f_measure(ref, est, window, end):
    """Boundary F at ±window s; track start/end are not counted as boundaries."""
    iv = lambda b: np.c_[np.r_[0.0, b], np.r_[b, end]]
    ref, est = np.unique(ref[ref > window]), np.unique(est[est > window])
    if len(ref) == 0 or len(est) == 0:
        return 0.0, 0.0, 0.0
    p, r, f = mir_eval.segment.detection(iv(ref), iv(est), window=window, trim=False)
    return f, p, r


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("jsons", nargs="+")
    ap.add_argument("--ref", action="append", default=[], help="name=t1,t2,... extra boundary list (s)")
    args = ap.parse_args(argv)

    runs = [load(p) for p in args.jsons]
    base = runs[0][1]
    bar = 240.0 / base["grid"]["bpm"]
    d0 = base["grid"]["downbeat"]
    end = base["duration"]
    rows = [(n, st, lab) for n, _, st, lab in runs]
    for r in args.ref:
        n, ts = r.split("=", 1)
        rows.append((n, np.array([float(x) for x in ts.split(",")]), None))
    # 16-bar baseline on the first file's grid
    rows.append(("every-16-bars", d0 + bar * np.arange(0, (end - d0) / bar, 16), None))

    print(f"timeline: bars on {rows[0][0]}'s grid ({base['grid']['bpm']} BPM, downbeat {d0:.3f}s)\n")
    for n, st, lab in rows:
        cells = [f"{(t - d0) / bar:5.1f}" + (f" {lab[i][:2]}" if lab else "") for i, t in enumerate(st)]
        print(f"{n:28s} " + " ".join(cells))
    w = bar
    print(f"\nboundary F-measure, ±1 bar ({w:.2f}s)  [row = reference, column = estimate]")
    names = [r[0] for r in rows]
    print(" " * 28 + "".join(f"{n[:14]:>15s}" for n in names))
    for rn, rs, _ in rows:
        print(f"{rn:28s}" + "".join(f"{f_measure(rs, es, w, end)[0]:15.2f}" for _, es, _ in rows))


if __name__ == "__main__":
    main()
