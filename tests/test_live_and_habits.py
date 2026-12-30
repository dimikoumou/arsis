"""rekordbox's own library as the source, what the app learns from moved cues, and what he answered at the start."""
import dataclasses

import pytest

from arsis import habits, presets, rbdb, server, workflow
from arsis.presets import Candidate


def cand(label, n, t, bar, conf=1.0, length=16):
    return Candidate(label, n, t, f"{label} {n}", bar, length, True, conf)


def test_habit_only_after_the_same_move_on_most_songs():
    pads = ["Intro", "Best", "Free", "Drop 1", "Free", "Free", "Free", "Free"]
    x = lambda i, d: {"song": str(i), "bar": 2.0, "auto": {0: (0.0, "Intro"), 1: (40.0, "Build"), 3: (64.0, "Drop")}, "his": {3: (64.0 + d, "Drop")}}
    assert habits.look([x(1, -2), x(2, -2)], pads) == []                                  # twice is not a habit
    assert habits.look([x(1, -2), x(2, -2), x(3, -2)], pads) == [{"kind": "shift", "id": "shift Drop 1 -1.0", "role": "Drop 1", "bars": -1.0, "songs": 3}]
    assert habits.look([x(1, -2), x(2, -2), x(3, -2), x(4, 6), x(5, 1), x(6, 40)], pads) == []      # he does all sorts of things
    assert habits.look([x(i, .73) for i in range(5)], pads) == []                          # off the beat: a slip, not a rule


def test_habit_of_choosing_another_kind():
    pads = ["Free", "Best"] + ["Free"] * 6
    T = [{"song": str(i), "bar": 2.0, "auto": {1: (40.0, "Build")}, "his": {1: (32.0, "Break")}} for i in range(3)]
    assert habits.look(T, pads) == [{"kind": "swap", "id": "swap 1 Break", "pad": 1, "role": "Break 1", "songs": 3}]


@pytest.fixture
def rules():
    yield
    presets.HABITS.clear()
    presets.SURE_ONLY = False


def names():
    return [f.name for f in dataclasses.fields(Candidate)]


def test_config_reads_habits_and_care(tmp_path, rules):
    from arsis import config
    p = tmp_path / "s.toml"
    config.save({"habits": {"Drop 1": -1.0, "Nonsense": 3.0}, "careful": {"sure_only": True}, "you": {"gear": "cdj3"}}, str(p))
    a = config.rules_hash(str(p))
    config.load(str(p))
    assert presets.HABITS == {"Drop 1": -1.0} and presets.SURE_ONLY
    config.save({"habits": {"Drop 1": -1.0, "Nonsense": 3.0}, "careful": {"sure_only": True}, "you": {"gear": "pads8"}}, str(p))
    assert config.rules_hash(str(p)) == a                      # another answer about the gear redoes nothing
    config.load(str(tmp_path / "none.toml")) if (tmp_path / "none.toml").exists() else config.reset()
    assert presets.HABITS == {} and not presets.SURE_ONLY


def test_doubt_is_said_in_words():
    assert server.doubt({"label": "Drop", "hot": 3, "conf": .9}, {"confidence": {"labels_stable": True}}) == ""
    assert "guess" in server.doubt({"label": "Drop", "hot": 3, "conf": .9}, {"confidence": {"drop_guess": True}})
    assert "subtle" in server.doubt({"label": "Build", "hot": 1, "conf": .1}, {})
    assert server.doubt({"label": "Intro", "hot": 0, "conf": 0}, {}) == ""


def test_a_library_that_cant_be_read_is_said_and_keeps_the_last_one(monkeypatch, tmp_path):
    live = tmp_path / "live.xml"
    monkeypatch.setattr(workflow, "LIVE", str(live))
    monkeypatch.setattr(rbdb, "library", lambda: None)
    r = server.read_library()
    assert r["ok"] is False and r["why"] and not live.exists()
