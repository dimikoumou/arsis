"""Hand labels from rekordbox memory cues, and boundary scoring against them (build list C12).

  extract:  python -m tracksense.labels extract COLLECTION.xml [-p "TS Labels"] [-o labels.csv]
  score:    python -m tracksense.labels score labels.csv out_rules out_allin1_rules [...]

Labelling convention (in rekordbox, see README "Hand labels"): put every track to label in the playlist
"TS Labels"; set a MEMORY cue at each section start and name it with one letter:
  I Intro   G Groove   V Verse   B Break   U bUild   D Drop   O Outro
An unnamed memory cue counts as a boundary without a label. Hot cues and cues with other names
(e.g. the "Groove 16" cues TrackSense writes) are ignored.

labels.csv columns: file, time (s), bar (on rekordbox's grid, 0 = first downbeat), label
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

import numpy as np

from .rekordbox import location_to_path

CODES = {"I": "Intro", "G": "Groove", "V": "Verse", "B": "Break", "U": "Build", "D": "Drop", "O": "Outro"}


def _playlist_ids(root, name):
    for node in root.iter("NODE"):
        if node.get("Type") == "1" and node.get("Name") == name:
            return [t.get("Key") for t in node.findall("TRACK")]
    return None


def extract(xml_path: str, playlist: str = "TS Labels") -> list[dict]:
    root = ET.parse(xml_path).getroot()
    ids = _playlist_ids(root, playlist)
    if ids is None:
        sys.exit(f'No playlist named "{playlist}" in {xml_path}.')
    tracks = {t.get("TrackID"): t for t in root.find("COLLECTION").findall("TRACK")}
    rows = []
    for tid in ids:
        tr = tracks.get(tid)
        if tr is None:
            continue
        path = location_to_path(tr.get("Location", ""))
        tempo = tr.find("TEMPO")
        bar = db = None
        if tempo is not None:
            beat = 60.0 / float(tempo.get("Bpm"))
            db = float(tempo.get("Inizio")) + ((5 - int(tempo.get("Battito", "1"))) % 4) * beat
            bar = 4 * beat
        n = 0
        for pm in tr.findall("POSITION_MARK"):
            if pm.get("Num") != "-1" or pm.get("Type") != "0":     # memory cues only, no loops
                continue
            name = (pm.get("Name") or "").strip()
            if name and name.upper() not in CODES:
                continue
            t = float(pm.get("Start"))
            rows.append({"file": path, "time": round(t, 3),
                         "bar": round((t - db) / bar, 2) if bar else "",
                         "label": CODES.get(name.upper(), "")})
            n += 1
        if n == 0:
            print(f"  (no label cues on {os.path.basename(path)})", file=sys.stderr)
    rows.sort(key=lambda r: (r["file"], r["time"]))
    return rows


def read_labels(csv_path: str) -> dict[str, list[dict]]:
    by = defaultdict(list)
    for r in csv.DictReader(open(csv_path)):
        by[os.path.splitext(os.path.basename(r["file"]))[0]].append(r)
    return by


def score(csv_path: str, out_dirs: list[str], window_bars: float = 1.0) -> None:
    """Boundary F-measure (±window_bars) per track and pooled, for each output dir + a 16-bar baseline.
    The first labelled cue and the track start are not counted as boundaries (every method has them)."""
    import mir_eval
    labels = read_labels(csv_path)
    methods = [os.path.basename(os.path.normpath(d)) for d in out_dirs] + ["every-16-bars"]
    tot = {m: [0, 0, 0] for m in methods}               # hits, n_est, n_ref (pooled)
    print(f"{'track':40s}" + "".join(f"{m[:16]:>17s}" for m in methods))
    for stem, rows in sorted(labels.items()):
        ref = np.array(sorted(float(r["time"]) for r in rows))
        jsons = [os.path.join(d, stem + ".json") for d in out_dirs]
        if not all(os.path.exists(j) for j in jsons):
            print(f"{stem[:40]:40s}  (missing output in {[d for d, j in zip(out_dirs, jsons) if not os.path.exists(j)]})")
            continue
        an = [json.load(open(j)) for j in jsons]
        end = an[0]["duration"]
        g = an[0]["grid"]
        w = window_bars * 240.0 / g["bpm"]
        ests = [np.array([s["start"] for s in a["sections"]]) for a in an]
        ests.append(ref[0] + 240.0 / g["bpm"] * np.arange(0, (end - ref[0]) * g["bpm"] / 240.0, 16))
        cells = []
        for m, est in zip(methods, ests):
            r_in, e_in = ref[ref > ref[0] + w], est[est > ref[0] + w]     # drop the shared first boundary
            e_in = e_in[e_in < end - w]                                    # and the track end
            hits = len(mir_eval.util.match_events(r_in, e_in, w)) if len(r_in) and len(e_in) else 0
            tot[m][0] += hits; tot[m][1] += len(e_in); tot[m][2] += len(r_in)
            f = 2 * hits / (len(r_in) + len(e_in)) if len(r_in) + len(e_in) else 0.0
            cells.append(f"{f:17.2f}")
        print(f"{stem[:40]:40s}" + "".join(cells))
    print(f"{'POOLED F':40s}" + "".join(
        f"{(2 * h / (ne + nr) if ne + nr else 0):17.2f}" for h, ne, nr in tot.values()))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tracksense.labels")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("xml")
    e.add_argument("-p", "--playlist", default="TS Labels")
    e.add_argument("-o", "--out", default="labels.csv")
    s = sub.add_parser("score")
    s.add_argument("labels")
    s.add_argument("out_dirs", nargs="+")
    s.add_argument("--window-bars", type=float, default=1.0)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        rows = extract(a.xml, a.playlist)
        with open(a.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["file", "time", "bar", "label"])
            w.writeheader(); w.writerows(rows)
        print(f"{len(rows)} labels for {len({r['file'] for r in rows})} tracks -> {a.out}")
    else:
        score(a.labels, a.out_dirs, a.window_bars)


if __name__ == "__main__":
    main()
