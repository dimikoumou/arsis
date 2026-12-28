"""Command line:

  python -m tracksense TRACK_OR_FOLDER [...] -o out/ [--rb-xml collection.xml] [--write-grid]

Writes per track: <name>.json and <name>.png, and one TrackSense.xml for rekordbox.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .analysis import analyze
from .plot import plot
from .rekordbox import read_tracks, write_xml
from .viewer import write_viewer

AUDIO = (".mp3", ".wav", ".aiff", ".aif", ".flac", ".m4a")


def _collect(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith(AUDIO):
                        yield os.path.join(root, f)
        else:
            yield p


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tracksense", description="Phrase/section analysis -> rekordbox hot cues")
    ap.add_argument("inputs", nargs="+", help="audio files or folders")
    ap.add_argument("-o", "--out", default="tracksense_out")
    ap.add_argument("--rb-xml", help="rekordbox collection XML to take BPM/beatgrid from")
    ap.add_argument("--write-grid", action="store_true",
                    help="also write TrackSense's beatgrid into the XML (off: rekordbox keeps its own grid)")
    ap.add_argument("--map", nargs=2, metavar=("FROM", "TO"),
                    help="rewrite file paths in the XML (e.g. when analysing from another machine)")
    ap.add_argument("--offset-ms", type=float, default=0.0,
                    help="shift all cues by this many ms in the XML (MP3 decoder calibration)")
    ap.add_argument("--max-minutes", type=float, default=15, help="skip files longer than this (DJ sets)")
    ap.add_argument("--no-plot", action="store_true")
    ap.add_argument("-w", type=float, default=3.0, help="weight of novelty at a boundary")
    ap.add_argument("--beta", type=float, default=1.3, help="cost per boundary (higher = fewer sections)")
    ap.add_argument("--backend", choices=("rules", "allin1"), default="allin1",
                    help="allin1 (default): allin1's grid + boundaries, snapped to phrases (needs the .venv, "
                         "see README; falls back to rules if allin1 is not installed); rules: TrackSense's own")
    ap.add_argument("--allin1-labels", choices=("model", "rules"), default="rules",
                    help="with --backend allin1: keep allin1's labels (model) or relabel with TrackSense's rules")
    ap.add_argument("--device", help="allin1 device (default: mps if available, else cuda, else cpu)")
    ap.add_argument("--cache", default=os.path.expanduser("~/Music/TrackSense/cache"),
                    help="allin1 cache (WAVs, stems, spectrograms, results)")
    ap.add_argument("--config", help="cue rules TOML (default: tracksense.toml in the project, if present)")
    args = ap.parse_args(argv)
    from . import config
    config.load(args.config)

    os.makedirs(args.out, exist_ok=True)
    rb_tracks = read_tracks(args.rb_xml) if args.rb_xml else {}
    results = []
    from . import safety, workflow
    from .rekordbox import apply_ledger
    ledger = workflow.load_ledger(workflow.OUT)
    apply_ledger(rb_tracks, ledger, workflow._load(os.path.join(workflow.OUT, "legacy.json"), []))
    from .pipeline import Options, Skip, process
    from .rekordbox import norm_path
    safety.MAX_MINUTES = args.max_minutes
    opt = Options(backend=args.backend, allin1_labels=args.allin1_labels, device=args.device, cache=args.cache,
                  w=args.w, beta=args.beta, standalone=not args.rb_xml)
    for path in _collect(args.inputs):
        try:
            key = norm_path(path)
            if args.map and key.startswith(args.map[0]):          # look up under the real Mac path
                key = args.map[1] + key[len(args.map[0]):]
            rb = rb_tracks.get(key)
            a = process(path, rb, opt)
            if a.refused:
                print(f"refused {path}: {a.refused}")
                continue
        except Skip as e:
            print(f"skip {path}: {e}")
            continue
        except Exception as e:  # keep going through a folder
            print(f"FAILED {path}: {e}", file=sys.stderr)
            continue
        stem = os.path.splitext(os.path.basename(path))[0]
        with open(os.path.join(args.out, stem + ".json"), "w") as f:
            json.dump(a.to_dict(), f, indent=2)
        if not args.no_plot:
            plot(a, os.path.join(args.out, stem + ".png"))
        write_viewer(a, os.path.join(args.out, stem + ".html"))
        results.append(a)
        secs = " | ".join(f"{s.label} {s.end_bar - s.start_bar}" for s in a.sections)
        print(f"{stem} [{a.backend}]: {a.grid.bpm:.2f} BPM ({a.grid.source}), downbeat {a.grid.downbeat:.3f}s"
              f", kicks {a.grid.kick_error_ms} -> {secs}" + (f"  TS:check: {'; '.join(a.flags)}" if a.flags else ""))
    if results:
        xml = os.path.join(args.out, "TrackSense.xml")
        for a in results:
            a.path = args.map[1] + a.path[len(args.map[0]):] if args.map and a.path.startswith(args.map[0]) else a.path
        workflow.record(ledger, results, rb_tracks, args.offset_ms)      # before the cues can be imported
        os.makedirs(workflow.OUT, exist_ok=True)
        workflow._dump(ledger, os.path.join(workflow.OUT, "ledger.json"))
        write_xml(results, xml, write_grid=args.write_grid, path_map=tuple(args.map) if args.map else None,
                  offset_ms=args.offset_ms, existing=rb_tracks)
        print(f"rekordbox XML: {xml}")
    return results


if __name__ == "__main__":
    main()
