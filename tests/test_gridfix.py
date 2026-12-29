"""A grid that is off the kicks is moved onto them; one that is right stays exactly as it was."""
import os
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from arsis import gridfix, workflow
from arsis.analysis import Grid

SR = 22050


def song(bpm=126.0, first=.2, dur=240, tail=.045):
    """Kicks as they are made now: a short click, and the bass of it a good 40 ms later."""
    y, r = np.zeros(int(dur * SR)), np.random.default_rng(1)
    t = np.arange(int(.2 * SR)) / SR
    hit = r.normal(size=len(t)) * np.exp(-t / .004) * .5 + np.sin(2 * np.pi * 50 * t) * np.clip(t / tail - .4, 0, 1) * np.exp(-t / .2)
    for b in np.arange(first, dur - .3, 60 / bpm):
        i = int(b * SR)
        y[i:i + len(hit)] += hit
    return y + r.normal(size=len(y)) * .01


def grid(bpm=126.0, first=.2):
    return Grid(bpm, first, first, 1.0, "rekordbox")


def test_a_good_grid_stays_although_the_bass_comes_late():
    off, new = gridfix.look(song(), SR, grid())
    assert abs(off) < 4 and new is None


@pytest.mark.parametrize("bpm,first", [(126.0, .23), (126.0, .165), (126.03, .2), (125.97, .21)])
def test_a_grid_that_is_off_lands_on_the_kicks(bpm, first):
    _, new = gridfix.look(song(), SR, grid(bpm, first))
    n = np.arange(500)
    assert np.abs(new.first_beat + n * new.beat_period - (.2 + n * 60 / 126)).max() < .006 and new.bpm == 126


def test_no_beat_no_change():
    y = np.random.default_rng(2).normal(size=200 * SR)
    assert gridfix.look(y, SR, grid()) == (None, None)


def test_the_file_for_rekordbox_carries_the_new_grid_and_the_cues_on_it(env, info, monkeypatch):
    name = "Synth Main"
    d = info[name]
    keep = env.xml(info, include=[name])
    env.run(keep)
    good = next(iter(env.tracks().values()))
    was = [(m.get("Num"), float(m.get("Start"))) for m in good.findall("POSITION_MARK")]
    env.run(env.xml(info, include=[name], tempos={name: [dict(Inizio=f"{d['inizio'] + .03:.3f}", Bpm=f"{d['bpm']:.2f}", Metro="4/4", Battito="1")]}))
    t = next(iter(env.tracks().values()))
    beat = 60 / d["bpm"]
    g = t.findall("TEMPO")
    off = (float(g[0].get("Inizio")) - d["inizio"]) / beat
    assert len(g) == 1 and abs(off - round(off)) * beat < .008
    now = [(m.get("Num"), float(m.get("Start"))) for m in t.findall("POSITION_MARK")]
    assert [n for n, _ in now] == [n for n, _ in was]
    assert max(abs(a[1] - b[1]) for a, b in zip(was, now)) < .02
    assert (int(g[0].get("Battito")) - 1 - round(off)) % 4 == 0


@pytest.mark.parametrize("db", [.2 + 60 / 126 * 4, .2 + 60 / 126 * 2])
def test_a_song_that_starts_on_the_kick_starts_on_bar_one(db):
    from arsis.analysis import from_the_top
    beat = 60 / 126
    y = song(first=0.0)
    g = from_the_top(y, SR, Grid(126.0, beat, db - .2, .1, "estimated"))
    assert abs(g.downbeat) < .06
