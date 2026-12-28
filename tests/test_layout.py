"""Feedback round 4: fixed pad slots ("My layout", the default). Pad n = Num n-1.
1 Intro · 2/3 Builds, Breaks, vocals (time order) · 4 Drop 1 · 5 Outro · 6/7 never · 8 Drop 2."""
from __future__ import annotations

import pytest

from tests import fixtures as F
from tests.conftest import loc
from tracksense import presets, workflow
from tracksense.analysis import Section, choose_cues

LAY = presets.resolve(None, None)


def secs(*parts):
    out, k = [], 0
    for l, n in parts:
        out.append(Section(k, k + n, k * 2.0, (k + n) * 2.0, l, 0.0))
        k += n
    return out


def pads(s, free=range(8), taken=(), extra=(), spec=LAY):
    return {c.hot + 1: c.name for c in choose_cues(s, pads=free, taken=taken, bar_period=2.0, spec=spec, extra=extra)
            if c.hot is not None}


EDM = secs(("Intro", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Groove", 16), ("Break", 16), ("Build", 8),
           ("Drop", 16), ("Outro", 16))


def test_my_layout_is_the_default():
    assert LAY["name"] == "My layout" and presets.DEFAULT == "My layout"


def test_the_slots():
    assert pads(EDM) == {1: "Intro", 2: "Build 1", 3: "Build 2", 4: "Drop 1", 5: "Outro", 8: "Drop 2"}


def test_one_drop_leaves_pad_8_empty():
    s = secs(("Intro", 16), ("Break", 16), ("Build", 8), ("Drop", 32), ("Outro", 16))
    assert pads(s) == {1: "Intro", 2: "Break", 3: "Build", 4: "Drop", 5: "Outro"}


def test_no_intro_and_no_real_outro_leave_1_and_5_empty():
    s = secs(("Build", 16), ("Drop", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Outro", 4))
    got = pads(s)
    assert 1 not in got and 5 not in got, got
    assert got == {2: "Build 1", 3: "Build 2", 4: "Drop 1", 8: "Drop 2"}


def test_three_drops_first_two_on_4_and_8():
    s = secs(("Intro", 16), ("Build", 8), ("Drop", 16), ("Build", 8), ("Drop", 16), ("Break", 16), ("Build", 8),
             ("Drop", 16), ("Outro", 16))
    got = pads(s)
    assert got[4] == "Drop 1" and got[8] == "Drop 2" and "Drop 3" not in got.values()
    assert (got[2], got[3]) == ("Build 1", "Build 2"), "the Builds right before Drop 1 and Drop 2"


def test_favourites_prefer_builds_then_breaks_then_vocals_in_time_order():
    v = presets.Candidate("Vocal in#1", "Vocal in", 20.0, "Vocal in (Groove)", "Vocal")
    s = secs(("Intro", 8), ("Groove", 8), ("Break", 16), ("Drop", 16), ("Outro", 16))
    assert pads(s, extra=[v]) == {1: "Intro", 2: "Vocal in (Groove)", 3: "Break", 4: "Drop", 5: "Outro"}
    one = secs(("Intro", 16), ("Drop", 16), ("Outro", 16))
    assert pads(one) == {1: "Intro", 4: "Drop", 5: "Outro"}, "nothing for 2/3: both stay empty, no filler"


def test_a_twin_stays_one_cue():
    v = presets.Candidate("Vocal in#1", "Vocal in", 32.0, "Vocal in (Break)", "Vocal")
    got = pads(EDM, extra=[v])
    assert "Vocal in (Break)" not in got.values()
    w = presets.Candidate("Vocal in#1", "Vocal in", 64.0, "Vocal in (Build)", "Vocal")    # Build 1: bar 32
    assert pads(EDM, extra=[w])[2] == "Build 1 + Vocal in"
    d = presets.Candidate("Vocal in#2", "Vocal in", 80.0, "Vocal in (Drop)", "Vocal")
    assert pads(EDM, extra=[d])[4] == "Drop 1 + Vocal in"


def test_user_cue_on_a_slot_pad_wins_and_ours_is_not_moved():
    got = pads(EDM, free=[p for p in range(8) if p != 3], taken=(200.0,))
    assert 4 not in got and "Drop 1" not in got.values() and got[8] == "Drop 2"
    # his 1.1Bars one bar in on pad 1: pad 1 is his, the Intro is not put anywhere else
    got = pads(EDM, free=range(1, 8), taken=(2.0,))
    assert 1 not in got and "Intro" not in got.values() and got[4] == "Drop 1"
    # his cue at the Drop's time, on another pad: that point is his, pad 4 stays empty
    got = pads(EDM, free=[p for p in range(8) if p != 7], taken=(80.0,))     # Drop 1 starts at bar 40
    assert 4 not in got and 8 not in got


def test_per_track_choice_for_2_and_3():
    spec = presets.resolve(None, {"preset": "My layout", "fav": ["Break#2", "Break#1"]})
    got = pads(EDM, spec=spec)
    assert (got[2], got[3]) == ("Break 1", "Break 2") and got[4] == "Drop 1"


@pytest.mark.parametrize("name", [None, "My layout", "Minimal", "Standard", "Full", "Build-ups first"])
def test_pads_6_and_7_always_empty(name):
    spec = presets.resolve(name, None) if name else None
    for free in (range(8), range(1, 8), [0, 1, 5, 6, 7]):
        got = pads(EDM, free=free, spec=spec)
        assert 6 not in got and 7 not in got, (name, got)
    custom = presets.resolve(None, {"cues": ["Intro#1", "Break#1", "Build#1", "Drop#1", "Groove#1", "Break#2",
                                             "Build#2", "Drop#2"], "keep_free": 0})
    assert not {6, 7} & set(pads(EDM, spec=custom))


def test_memory_cues_do_not_depend_on_the_layout():
    mem = lambda spec: [(c.time, c.name) for c in choose_cues(EDM, bar_period=2.0, spec=spec) if c.hot is None]
    assert mem(LAY) == mem(None)


def test_existing_tracks_get_the_new_layout_same_times(env, info):
    """Rule 8: a finished track is re-cued with the new pads (same times); a hand-finished one is not."""
    main = "Synth Main"
    env.run(env.xml(info, include=[main]), preset="Full")
    ms = [dict(m.attrib) for m in env.tracks()[loc(info, main)].findall("POSITION_MARK")]
    old = {(m["Name"], m["Start"]) for m in ms if m["Num"] != "-1"}
    led = workflow.load_ledger(env.out)
    state = workflow._load(f"{env.out}/state.json", {})
    for p in state:                                       # as if written by 0.7
        state[p]["fp"] = "0.7-" + str(state[p]["fp"])
    workflow._dump(state, f"{env.out}/state.json")
    s = env.run(env.xml(info, include=[main], user_marks={main: ms}))
    assert s["done"] or s["flagged"]
    new = [dict(m.attrib) for m in env.tracks()[loc(info, main)].findall("POSITION_MARK") if m.get("Num") != "-1"]
    assert {(m["Name"], m["Start"]) for m in new} <= old | {(n + " + Vocal in", t) for n, t in old}
    assert not {"5", "6"} & {m["Num"] for m in new}
    assert len(new) == len({m["Num"] for m in new}), "two cues on one pad"
    assert led


def test_never_two_memory_cues_at_one_time():
    """rekordbox keeps one memory cue per position (21 Dec): ours are merged before writing."""
    v = presets.Candidate("Vocal in#1", "Vocal in", 64.0, "Vocal in (Build)", "Vocal")
    from tracksense.analysis import Cue, cap_memory
    cues = choose_cues(EDM, bar_period=2.0, spec=LAY, extra=[v])
    vm = Cue(time=64.0, name="Vocal in (Build)", label="Vocal", hot=None)
    vm.rank = 900
    mem = [c for c in cap_memory(cues + [vm], EDM) if c.hot is None and c.end is None]
    times = [c.time for c in mem]
    assert len(times) == len(set(times)), [(c.time, c.name) for c in mem]
    assert any(c.name == "Build 1, 8 bars + Vocal in" for c in mem)


def test_a_memory_cue_rekordbox_merged_is_not_a_hand_edit():
    rows = lambda ms: [{"Num": str(a), "Start": f"{b:.3f}", "Name": c} for a, b, c in ms]
    batch = [[-1, 45.794, "Build 1, 8 bars"], [-1, 45.794, "Vocal in (Build)"], [1, 45.794, "Build 1"]]

    class RB:
        marks = rows([(-1, 45.794, "Vocal in (Build)"), (1, 45.794, "Build 1")])
        comments = ""
        ours_marks = True
    assert workflow.cue_status(RB, {"batches": [batch]}) == "imported"
    RB.marks = rows([(-1, 45.794, "Build 1, 8 bars"), (-1, 45.794, "Vocal in (Build)")])     # pad deleted
    assert workflow.cue_status(RB, {"batches": [batch]}) == "hand"
    RB.marks = rows([(1, 45.794, "Build 1")])                           # both memory cues gone: his doing
    assert workflow.cue_status(RB, {"batches": [batch]}) == "hand"
