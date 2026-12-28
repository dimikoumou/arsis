"""The pad layout editor, cueing again without listening, and the rekordbox finder."""
import json
import os
import shutil
import time

import pytest

from arsis import config, finder, pipeline, presets, server, workflow
from arsis.presets import Candidate as C
from arsis.rekordbox import read_tracks

TRACK = [C("Intro#1", "Intro", 0, "Intro", "Intro", first=True), C("Build#1", "Build", 40, "Build 1", "Build"),
         C("Drop#1", "Drop", 60, "Drop 1", "Drop"), C("Break#1", "Break", 90, "Break 1", "Break"),
         C("Build#2", "Build", 110, "Build 2", "Build", n=2, order=2), C("Drop#2", "Drop", 130, "Drop 2", "Drop", n=2),
         C("Vocal in#1", "Vocal in", 95, "Vocal in", "Vocal"), C("Outro#1", "Outro", 180, "Outro", "Outro")]


def pads(slots, **kw):
    import dataclasses
    a = dict(free=range(8), taken=(), bar=2.0)
    a.update(kw)
    return {p + 1: c.name for p, c in presets.slot_pick([dataclasses.replace(c) for c in TRACK],
                                                        {"layout": True, "slots": slots}, **a)}


def test_any_layout():
    order = ["Intro", "Build 1", "Drop 1", "Break 1", "Build 2", "Drop 2", "Outro", "Free"]
    assert pads(order) == {1: "Intro", 2: "Build 1", 3: "Drop 1", 4: "Break 1", 5: "Build 2", 6: "Drop 2", 7: "Outro"}
    assert pads(["Drop 2", "Drop 1"] + ["Free"] * 6) == {1: "Drop 2", 2: "Drop 1"}
    assert pads(["Drop 3", "Drop 1"] + ["Free"] * 6) == {2: "Drop 1"}               # no third drop: stays empty
    assert presets.clean_pads(["Vocal"] + ["Drop 1"] * 7)[0] == "Best"


def test_best_pads_never_repeat_a_fixed_one_and_run_in_time_order():
    p = pads(["Build 1", "Best", "Best", "Drop 1"] + ["Free"] * 4)
    assert p[1] == "Build 1" and [p[2], p[3]] == ["Break 1", "Build 2"]


def test_your_own_cue_keeps_its_pad():
    assert 4 not in pads(presets.DEFAULT_PADS, free=[0, 1, 2, 4, 7])


def test_bad_layouts_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT", str(tmp_path / "s.toml"))
    for bad in (None, ["Drop 1"], ["Nope"] * 8, ["Free"] * 8):
        with pytest.raises(ValueError):
            server.save_layout(bad)


def test_layout_is_saved_and_default_leaves_no_trace(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT", str(tmp_path / "s.toml"))
    clean = config.rules_hash()
    new = ["Drop 1"] + ["Free"] * 7
    assert server.save_layout(new)["pads"] == new and presets.resolve(None, None)["slots"] == new
    assert config.rules_hash() != clean
    server.save_layout(presets.DEFAULT_PADS)
    assert config.rules_hash() == clean and "slots" not in presets.resolve(None, None)


def _cues(env):
    return {p: sorted((m["Num"], m["Start"], m["Name"]) for m in rb.marks)
            for p, rb in read_tracks(os.path.join(env.out, "Arsis.xml")).items()}


def test_new_layout_needs_no_listening_and_gives_the_same_as_listening(env, info, monkeypatch):
    xml = env.xml(info, include=["Synth Main", "Synth Odd Phrases"])
    env.run(xml)
    before = _cues(env)
    with open(env.config, "a") as f:
        f.write('\n[layout]\npads = ["Drop 1", "Outro", "Best", "Free", "Free", "Intro", "Free", "Break 1"]\n')
    real = workflow.process
    monkeypatch.setattr(workflow, "process", lambda *a, **k: pytest.fail("listened again"))
    env.run(xml)
    quick = _cues(env)
    assert quick != before
    waves = [f for f in os.listdir(env.out) if f.endswith(".wave")]
    assert all(json.load(open(os.path.join(env.out, f)))["wave"]["amp"] for f in waves)
    monkeypatch.setattr(workflow, "process", real)
    shutil.rmtree(env.out)
    env.run(xml)
    assert _cues(env) == quick                 # the short way and the long way agree on every cue


def test_changed_audio_is_heard_again(env, info, monkeypatch):
    xml = env.xml(info, include=["Synth Main"])
    env.run(xml)
    n = []
    real = workflow.process
    monkeypatch.setattr(workflow, "process", lambda *a, **k: (n.append(1), real(*a, **k))[1])
    monkeypatch.setattr(workflow, "RULES_VERSION", "next")
    env.run(xml)
    assert n


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(finder, "HOME", str(tmp_path))
    monkeypatch.setattr(finder, "_spotlight", lambda: [])
    return tmp_path


def export(path, tracks, product="rekordbox"):
    path.parent.mkdir(parents=True, exist_ok=True)
    from tests.fixtures import location
    path.write_text(f'<?xml version="1.0"?>\n<DJ_PLAYLISTS Version="1.0.0">\n<PRODUCT Name="{product}" Version="7"/>\n'
                    f'<COLLECTION Entries="{len(tracks)}">' +
                    "".join(f'<TRACK Name="x" Location="{location(str(t)).replace("&", "&amp;")}"/>' for t in tracks) +
                    "</COLLECTION></DJ_PLAYLISTS>")


def test_finds_exports_newest_first_and_only_real_ones(home):
    export(home / "Desktop/old.xml", [])
    os.utime(home / "Desktop/old.xml", (1, 1))
    export(home / "Music/Sets/new one.xml", ["/a.mp3"])
    export(home / "Music/Arsis/Arsis.xml", [], "Arsis")          # our own file is not an export
    (home / "Documents").mkdir()
    (home / "Documents/other.xml").write_text("<plist/>")
    export(home / "Library/hidden.xml", [])
    assert [os.path.basename(x["path"]) for x in finder.exports()] == ["new one.xml", "old.xml"]
    assert finder.exports()[0]["tracks"] == 1


def test_a_file_saved_while_waiting_shows_up(home):
    assert finder.exports() == []
    export(home / "Desktop/rekordbox.xml", [])
    assert len(finder.exports()) == 1


def test_suggests_the_folders_the_music_is_in(home):
    files = [home / "DJ Songs/House/a & b.mp3", home / "DJ Songs/c.wav", home / "Music/Beatport/d.aiff",
             home / "Music/rekordbox/Sampler/s.wav"]
    for f in files:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    export(home / "e.xml", files + [home / "DJ Songs/gone.mp3"])
    got = {os.path.basename(d["path"]): d["tracks"] for d in finder.music_folders(str(home / "e.xml"))}
    assert got == {"DJ Songs": 2, "Beatport": 1}


def test_connect_refuses_the_whole_home_folder_and_other_files(home, monkeypatch):
    monkeypatch.setattr(config, "DEFAULT", str(home / "s.toml"))
    monkeypatch.setattr(workflow, "PREFS", str(home / "p.json"))
    export(home / "e.xml", [])
    with pytest.raises(ValueError):
        server.connect(str(home / "e.xml"), [str(home)])
    (home / "x.xml").write_text("<plist/>")
    with pytest.raises(ValueError):
        server.connect(str(home / "x.xml"))
    (home / "DJ Songs").mkdir()
    assert server.connect(str(home / "e.xml"), [str(home / "DJ Songs")])["ok"]


def test_the_result_lands_where_rekordbox_can_reach_it(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "SHARED", str(tmp_path / "Music/Arsis"))
    (tmp_path / "Arsis.xml").write_text("one")
    p = server.share_result(str(tmp_path / "Arsis.xml"))
    assert open(p).read() == "one" and "Music/Arsis" in p


def test_pads_set_on_one_song():
    d = {"layout": True, "slots": presets.DEFAULT_PADS}
    get = lambda place, free=range(8): {p + 1: (c.name, c.time) for p, c in presets.slot_pick(
        TRACK, dict(d, place=place), free, (), 2.0)}
    auto = get({})
    p = get({"3": {"t": 64.0, "name": "Mine", "label": "Drop"}, "6": {"t": 5.0, "name": "Hey", "label": "Vocal"}, "0": None})
    assert p[4] == ("Mine", 64.0) and p[7] == ("Hey", 5.0) and 1 not in p
    assert {k: p[k] for k in (2, 3, 5, 8)} == {k: auto[k] for k in (2, 3, 5, 8)}       # the rest stays put
    assert 4 not in get({"3": {"t": 64.0, "name": "Mine", "label": "Drop"}}, free=[0, 1, 2, 4, 7])   # his rekordbox cue wins


def test_bad_places_are_cleaned():
    assert presets.clean_place({"9": None, "x": None, "1": {"t": 1, "name": "\n ", "label": "zzz"}}) == \
        {"1": {"t": 1.0, "name": "Cue", "label": "Groove"}}
    for t in (float("nan"), -1):
        with pytest.raises(ValueError):
            presets.clean_place({"1": {"t": t}})


def test_a_song_edit_reaches_rekordbox_without_listening_and_can_be_undone(env, info, monkeypatch):
    xml = env.xml(info, include=["Synth Main", "Synth Odd Phrases"])
    env.run(xml)
    before = _cues(env)
    path = next(p for p in before if "Main" in p)
    monkeypatch.setattr(workflow, "process", lambda *a, **k: pytest.fail("listened again"))
    monkeypatch.setattr(workflow, "OUT", env.out)
    from arsis import library
    h = workflow.open_history(env.out)
    h.settings[path] = {"cues": {"preset": "Same pads", "place": {"6": {"t": 12.5, "name": "Mine", "label": "Vocal"}}}}
    h.save()
    env.run(xml, only=[path])
    now = _cues(env)
    assert [x[1] for x in now[path] if x[0] == "6"] == ["12.500"]
    assert [x for x in now[path] if x[0] not in ("6", "-1")] == [x for x in before[path] if x[0] != "-1"]
    assert {k: v for k, v in now.items() if k != path} == {k: v for k, v in before.items() if k != path}
    h = workflow.open_history(env.out)
    h.settings.pop(path)
    h.save()
    env.run(xml)
    assert _cues(env) == before
