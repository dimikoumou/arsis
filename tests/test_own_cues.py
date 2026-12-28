"""Songs that already have cues in rekordbox: locked until he changes them, then replaced, and only those."""
import json
import os

import pytest

from arsis import presets, server, workflow
from arsis.rekordbox import apply_ledger, read_tracks

N = "Synth Main"


def mark(num, start, name, **kw):
    return dict(Name=name, Type="0", Start=f"{start:.3f}", Num=str(num), Red="1", Green="2", Blue="3", **kw)


def hot(env, src="Arsis.xml"):
    rb = next(iter(read_tracks(os.path.join(env.out, src)).values()))
    return {int(m["Num"]) + 1: (m["Name"], float(m["Start"])) for m in rb.marks if int(m["Num"]) >= 0}


def save(env, monkeypatch, path, setting):
    monkeypatch.setattr(workflow, "OUT", env.out)
    h = workflow.open_history(env.out)
    h.settings[path] = {"cues": {"preset": "Same pads", "take": presets.clean_take(setting.get("take")),
                                 "place": presets.clean_place(setting["place"])}}
    h.save()


MINE = [mark(3, 20.0, "my four"), mark(6, 30.0, "my seven"), mark(-1, 5.0, "my memory")]


def test_own_cues_stay_until_one_is_changed_and_then_only_that_one_goes(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    s = env.run(xml)
    path = next(iter(read_tracks(xml)))
    assert hot(env)[4] == ("my four", 20.0) and hot(env)[7] == ("my seven", 30.0)
    assert not s["flagged"] or "no hot cues found" not in s["flagged"][0][1]
    save(env, monkeypatch, path, {"take": {"3": [20.0, "my four"]}, "place": {"3": {"t": 40, "name": "New", "label": "Drop"}}})
    env.run(xml, only=[path])
    now = hot(env)
    assert now[4] == ("New", 40.0) and now[7] == ("my seven", 30.0)
    marks = next(iter(read_tracks(os.path.join(env.out, "Arsis.xml")).values())).marks
    assert "my memory" in [m["Name"] for m in marks]
    # imported: rekordbox holds what we wrote. Done, not "edited by you", and nothing left to do
    xml2 = env.xml(info, include=[N], user_marks={N: marks})
    s = env.run(xml2)
    assert s["hand"] == [] and s["unchanged"] == 1
    # a new cue of his on that pad later is his again
    later = [m for m in marks if m["Num"] != "3"] + [mark(3, 50.0, "later")]
    env.run(env.xml(info, include=[N], user_marks={N: later}))
    assert hot(env)[4] == ("later", 50.0) and hot(env)[7] == ("my seven", 30.0)


def test_a_song_with_every_pad_taken_is_not_called_empty(env, info):
    s = env.run(env.xml(info, include=[N], user_marks={N: [mark(i, 5.0 + i, f"c{i}") for i in range(8)]}))
    assert not any("no hot cues" in f for _, fl in s["flagged"] for f in fl)


def test_pending_song_is_not_called_edited(env, info):
    """His cue has the name and time of one of ours on another pad: still his, still pending on the next run."""
    xml = env.xml(info, include=[N])
    env.run(xml)
    name, t = hot(env)[4]
    env2 = env.xml(info, include=[N], user_marks={N: [mark(1, t, name)]})
    import shutil
    shutil.rmtree(env.out)
    env.run(env2)
    assert hot(env)[2] == (name, t)
    s = env.run(env2)
    assert s["hand"] == [] and hot(env)[2] == (name, t)


def test_tracksense_cues_are_ours_but_not_what_he_changed(env, info, tmp_path, monkeypatch):
    xml = env.xml(info, include=[N])
    env.run(xml)
    ours = hot(env)
    path = next(iter(read_tracks(xml)))
    home = tmp_path / "home"
    (home / "Music/TrackSense/out").mkdir(parents=True)
    (home / "Music/TrackSense/out/ledger.json").write_text(json.dumps({path: [[3, 20.0, "Drop 1"], [7, 30.0, "Drop 2"], [-1, 9.0, "Break"]]}))
    monkeypatch.setenv("HOME", str(home))
    import shutil
    shutil.rmtree(env.out)
    env.run(env.xml(info, include=[N], user_marks={N: [mark(3, 20.0, "Drop 1"), mark(7, 31.0, "Drop 2"), mark(-1, 9.0, "Break")]}))
    now = hot(env)
    assert now[4] == ours[4] and now[8] == ("Drop 2", 31.0)
    (home / "Music/TrackSense/out/ledger.json").write_text("broken")
    assert workflow.known_cues({"a": []}) == {"a": []}


def test_the_song_window_gets_every_view(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    env.run(xml)
    path = next(iter(read_tracks(xml)))
    js = next(json.load(open(os.path.join(env.out, f))) for f in os.listdir(env.out) if f.endswith(".json")
              and "sections" in open(os.path.join(env.out, f)).read())
    tr = read_tracks(xml)
    setting = {"preset": "Same pads", "take": {"3": [20.0, "my four"]}, "place": {"3": None}}
    apply_ledger(tr, {}, (), {path: {"cues": setting}})
    d = server.pads_now(js, tr[path], setting)
    pads = lambda k: {c["pad"] for c in d[k]}
    assert pads("own") == {3, 6} and d["taken"] == [3]
    assert 3 not in pads("auto") and 3 in pads("fresh") and 3 not in pads("pads") and 6 not in pads("pads")


# --- what a review found: ways a cue of his could disappear

def _path(xml):
    return next(iter(read_tracks(xml)))


def test_swap_then_put_back_loses_nothing(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    env.run(xml)
    p = _path(xml)
    save(env, monkeypatch, p, {"take": {"3": [20.0, "my four"], "6": [30.0, "my seven"]},
                               "place": {"3": {"t": 30, "name": "my seven", "label": "Drop"}, "6": {"t": 20, "name": "my four", "label": "Drop"}}})
    env.run(xml, only=[p])
    assert hot(env)[4] == ("my seven", 30.0) and hot(env)[7] == ("my four", 20.0)
    save(env, monkeypatch, p, {"place": {}})
    env.run(xml, only=[p])
    assert hot(env)[4] == ("my four", 20.0) and hot(env)[7] == ("my seven", 30.0)


def test_a_cue_changed_and_changed_back_stays_his(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    p = _path(xml)
    os.makedirs(env.out, exist_ok=True)
    save(env, monkeypatch, p, {"take": {"3": [20.0, "my four"]}, "place": {"3": {"t": 20, "name": "my four", "label": "Drop"}}})
    env.run(xml, only=[p])
    save(env, monkeypatch, p, {"place": {}})
    env.run(xml, all_tracks=True)
    assert hot(env)[4] == ("my four", 20.0)


def test_our_cue_he_moved_survives_an_edit_on_another_pad(env, info, monkeypatch):
    xml = env.xml(info, include=[N])
    env.run(xml)
    name, t = hot(env)[4]
    marks = next(iter(read_tracks(os.path.join(env.out, "Arsis.xml")).values())).marks
    moved = [dict(m, Num="6") if m["Num"] == "3" else m for m in marks]
    xml = env.xml(info, include=[N], user_marks={N: moved})
    p = _path(xml)
    save(env, monkeypatch, p, {"place": {"1": {"t": 12, "name": "New", "label": "Build"}}})
    env.run(xml, only=[p])
    assert hot(env)[7] == (name, t) and hot(env)[2] == ("New", 12.0)


def test_same_cue_set_again_after_the_import_is_his(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    env.run(xml)
    p = _path(xml)
    save(env, monkeypatch, p, {"take": {"3": [20.0, "my four"]}, "place": {"3": None}})
    env.run(xml, only=[p])
    assert 4 not in hot(env)
    marks = next(iter(read_tracks(os.path.join(env.out, "Arsis.xml")).values())).marks
    s = env.run(env.xml(info, include=[N], user_marks={N: marks}))
    assert s["unchanged"] == 1 and s["hand"] == []
    assert "take" not in workflow.open_history(env.out).settings[p]["cues"]
    again = env.xml(info, include=[N], user_marks={N: marks + [MINE[0]]})
    env.run(again)
    env.run(again, only=[p])
    assert hot(env)[4] == ("my four", 20.0)


def test_a_refused_song_gets_every_cue_back(env, info, monkeypatch):
    xml = env.xml(info, include=[N], user_marks={N: MINE})
    env.run(xml)
    p = _path(xml)
    save(env, monkeypatch, p, {"take": {"3": [20.0, "my four"]}, "place": {"3": {"t": 40, "name": "New", "label": "Drop"}}})
    from arsis import pipeline
    monkeypatch.setattr(workflow, "again", lambda a, rb, spec: pipeline.refused(p, 100.0, rb, "no"))
    env.run(xml, only=[p])
    assert hot(env) == {4: ("my four", 20.0), 7: ("my seven", 30.0)}


def test_a_loop_stays_a_loop_on_another_pad(env, info, monkeypatch):
    loop = dict(mark(3, 20.0, "loop"), Type="4", End="24.000")
    xml = env.xml(info, include=[N], user_marks={N: [loop]})
    env.run(xml)
    from arsis.viewer import user_cues
    p = _path(xml)
    assert user_cues(read_tracks(xml)[p])[0]["end"] == 24.0
    save(env, monkeypatch, p, {"take": {"3": [20.0, "loop"]}, "place": {"3": None, "6": {"t": 20, "end": 24, "name": "loop", "label": "Drop"}}})
    env.run(xml, only=[p])
    m = [m for m in read_tracks(os.path.join(env.out, "Arsis.xml"))[p].marks if m["Num"] == "6"][0]
    assert (m["Type"], m["Start"], m["End"]) == ("4", "20.000", "24.000")
