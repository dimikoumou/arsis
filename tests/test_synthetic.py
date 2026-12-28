"""HANDOFF 4.4: synthetic songs with exact ground truth (tests/fixtures.py), and 4.3 format / file-name
variants (all must give the same cues as the original)."""
from __future__ import annotations

import pytest

from tests import fixtures as F
from tracksense.pipeline import Options, process
from tracksense.rekordbox import norm_path, read_tracks


@pytest.fixture(scope="module")
def rb(info, tmp_path_factory):
    xml = F.collection_xml(info, str(tmp_path_factory.mktemp("x") / "rb.xml"))
    return read_tracks(xml)


def run(info, rb, name):
    a = process(info[name]["path"], rb[norm_path(info[name]["path"])], Options())
    b0, bar = a.grid.downbeat, a.grid.bar_period
    at = lambda c: round((c.time - b0) / bar)
    pads = {c.name: at(c) for c in a.cues if c.hot is not None}
    return a, pads, at


# song -> pads that must be there (name: bar); the drop and the build are what a DJ needs
EXPECT = {
    "Synth Main": {"Intro": 0, "Break": 32, "Build": 40, "Drop": 48, "Outro": 64},
    "Synth Pickup": {"Intro": 0, "Break": 36, "Build": 44, "Drop": 52, "Outro": 68},
    "Synth Odd Phrases": {"Intro": 0, "Drop": 48, "Outro": 68},
    "Synth Silence Start": {"Intro": 0, "Break": 32, "Drop": 48, "Outro": 64},
}


@pytest.mark.parametrize("name", list(EXPECT))
def test_structure(info, rb, name):
    a, pads, _ = run(info, rb, name)
    assert not a.flags and not a.refused
    for k, v in EXPECT[name].items():
        assert pads.get(k) == v, f"{name}: {k} expected at bar {v}, got {pads}"
    assert "Drop 2" not in pads, f"{name}: a second Drop where there is none: {pads}"


def test_fade_labels(info, rb):
    """A track ending on a long fading drop (failed until the stem labeller of 20 Dec)."""
    a, pads, _ = run(info, rb, "Synth Fade")
    assert pads.get("Break") == 32 and pads.get("Build") == 40 and pads.get("Drop") == 48, pads
    assert not a.flags


def test_fade_mix_out(info, rb):
    a, pads, at = run(info, rb, "Synth Fade")
    # fade over the last 12 bars (68-80): last full 16-bar phrase before the volume drop starts at 48
    assert [at(c) for c in a.cues if c.hot is None and (c.name == "Mix out" or c.name.endswith("+ Mix out"))] == [48]


def test_no_vocals_in_instrumentals(info, rb):
    for n in ("Synth Main", "Synth Fade"):
        a, _, _ = run(info, rb, n)
        assert not a.vocals, f"{n}: vocals found in an instrumental"


VARIANTS = list(F.FORMATS) + ["fmt with art.mp3"] + F.NAMES


@pytest.mark.parametrize("name", VARIANTS)
def test_formats_and_names_same_cues(info, rb, name):
    _, ref, _ = run(info, rb, "Synth Main")
    a, pads, _ = run(info, rb, name)
    assert not a.refused, a.refused
    # same cues as the original, or (if the labels came out different) flagged TS:check: never silently wrong
    assert pads == ref or any("unsure" in f for f in a.flags), f"{name}: {pads} vs {ref}, flags {a.flags}"
