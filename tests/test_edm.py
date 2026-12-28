"""The Part 8 / Feedback round 2 rules, on made-up per-bar stem features (no audio, instant), plus the
two bar-1 bugs found on the real tracks (20 Dec)."""
from __future__ import annotations

import numpy as np

from tracksense import edm
from tracksense.analysis import SR, Section, bar_features, choose_cues

# part -> kick beats, kick, low, bass, other, vocals, high, onsets
P = {"drums": (4, 0, -2, -50, -40, -50, 0, 12), "full": (4, 0, 0, 0, -2, -50, 0, 12),
     "flat": (0, -50, -30, -50, 0, -5, -15, 0), "roll": (0, -40, -30, -50, 0, -5, -5, 16),
     "tool": (4, 0, 0, 0, -35, -50, 0, 12)}
KEYS = ("kick_beats", "kick", "low", "bass", "other", "vocals", "high", "onsets")


def song(*parts):
    rows, bounds = [], [0]
    for p, n in parts:
        rows += [P[p]] * n
        bounds.append(bounds[-1] + n)
    B = {k: np.array([r[i] for r in rows], float) for i, k in enumerate(KEYS)}
    B["mid"] = B["other"]
    return bounds, B


def lab(*parts):
    bs, l, info = edm.label(*song(*parts))
    return [(x, b - a) for x, a, b in zip(l, bs[:-1], bs[1:])], info


def test_thin_section_before_drop_is_a_build_even_without_a_riser():
    s, _ = lab(("drums", 16), ("full", 16), ("flat", 16), ("full", 16), ("full", 16), ("drums", 16))
    assert s == [("Intro", 16), ("Groove", 16), ("Build", 16), ("Drop", 16), ("Groove", 16), ("Outro", 16)]


def test_long_breakdown_splits_into_break_and_build():
    s, _ = lab(("drums", 16), ("full", 16), ("flat", 32), ("full", 32), ("drums", 16))
    assert s[2:5] == [("Break", 24), ("Build", 8), ("Drop", 32)]


def test_flat_break_then_snare_roll_is_split():
    s, _ = lab(("drums", 16), ("full", 16), ("flat", 8), ("roll", 8), ("full", 32), ("drums", 16))
    assert s[2:5] == [("Break", 8), ("Build", 8), ("Drop", 32)]


def test_short_dip_and_fill_stay_groove():
    s, info = lab(("drums", 16), ("full", 16), ("flat", 2), ("full", 14), ("flat", 8), ("tool", 24), ("drums", 8))
    assert all(x not in ("Break", "Build") for x, _ in s), s
    assert info["guess"]           # no real drop in this song: whatever is called Drop must be flagged


def test_outro_is_the_stripped_tail():
    s, _ = lab(("drums", 16), ("full", 16), ("flat", 16), ("full", 32), ("tool", 16), ("drums", 16))
    assert [x for x, _ in s][-2:] == ["Outro", "Outro"]


def test_no_kick_drop_is_a_marked_guess():
    s, info = lab(("tool", 8), ("tool", 24), ("full", 24), ("drums", 8))
    assert info["guess"]


def secs(*parts):
    out, k = [], 0
    for l, n in parts:
        out.append(Section(k, k + n, k * 2.0, (k + n) * 2.0, l, 0.0))
        k += n
    return out


def test_pads_prefer_builds_and_skip_tiny_outros():
    s = secs(("Intro", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Outro", 16))
    hot = [c.name for c in choose_cues(s, pads=range(1, 8), taken=[0.0], bar_period=2.0) if c.hot is not None]
    assert hot == ["Build 1", "Drop 1", "Build 2", "Drop 2", "Outro"]
    cs = [c for c in choose_cues(s, pads=[1, 2, 4, 5, 6, 7], taken=[0.0, 90.0], bar_period=2.0) if c.hot is not None]
    assert [c.hot for c in cs] == [1, 2, 4, 7] and [c.time for c in cs] == sorted(c.time for c in cs)
    s[-1].end_bar = s[-1].start_bar + 7
    hot = [c.name for c in choose_cues(s, pads=range(1, 8), taken=[0.0], bar_period=2.0) if c.hot is not None]
    assert "Outro" not in hot and "Break 1" in hot


def test_users_bar_one_cue_on_the_second_bar_counts_as_the_mix_in():
    s = secs(("Intro", 16), ("Groove", 16), ("Outro", 16))
    hot = [c.name for c in choose_cues(s, pads=range(1, 8), taken=[2.0], bar_period=2.0) if c.hot is not None]
    assert "Intro" not in hot


def test_bar_features_not_shifted_when_bar_one_is_at_zero():
    S = np.full((1025, 400), 1e-6)
    S[:, 200:] = 1.0                      # loud from frame 200 on
    for t0 in (-0.0005, 0.0, 0.05):       # four bars of 100 frames
        F = bar_features(S, SR, t0 + np.arange(5) * 100 * 512 / SR)
        assert len(F["rms"]) == 4 and F["rms"][1] < -20 and F["rms"][2] > 0, (t0, F["rms"])


def test_first_bar_line_just_before_zero_is_kept(tmp_path):
    from tracksense.rekordbox import read_tracks
    x = tmp_path / "x.xml"
    row = lambda i, ini, bat: (f'<TRACK TrackID="{i}" Name="t" Location="file://localhost/t{i}.mp3">'
                               f'<TEMPO Inizio="{ini}" Bpm="130.00" Metro="4/4" Battito="{bat}"/></TRACK>')
    x.write_text(f'<DJ_PLAYLISTS><COLLECTION>{row(1, "0.460", 2)}{row(2, "5.000", 1)}{row(3, "0.000", 4)}'
                 '</COLLECTION></DJ_PLAYLISTS>')
    d = {p[-6:]: r.grid.downbeat for p, r in read_tracks(str(x)).items()}
    assert abs(d["t1.mp3"[-6:]]) < 0.003 and d["t2.mp3"] == 5.0 and abs(d["t3.mp3"] - 60 / 130) < 1e-6
