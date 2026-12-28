"""HANDOFF 4.1: never harm the library."""
from __future__ import annotations

import os
import unicodedata

import pytest

from tests import fixtures as F
from tests.conftest import loc
from arsis import workflow
from arsis.rekordbox import (CHECK, OURS, RBTrack, comments_for, has_marker, location_to_path, marked,
                                  norm_path, path_to_location)

MAIN = "Synth Main"
USER = [  # the user's own cues: a named hot cue on pad A, an unnamed one on pad D, a cue literally
          # named "Drop" (no marker) on pad H, a memory cue and a memory loop
    dict(Name="1.1Bars", Type="0", Start="0.000", Num="0", Red="255", Green="55", Blue="111"),
    dict(Name="", Type="0", Start="30.476", Num="3", Red="40", Green="226", Blue="20"),
    dict(Name="Drop", Type="0", Start="91.429", Num="7", Red="230", Green="40", Blue="40"),
    dict(Name="my memory", Type="0", Start="15.238", Num="-1"),
    dict(Name="", Type="4", Start="60.952", End="68.571", Num="-1"),
]


def marks(t):
    return [dict(m.attrib) for m in t.findall("POSITION_MARK")]


@pytest.fixture
def one(env, info):
    xml = env.xml(info, include=[MAIN], user_marks={MAIN: USER})
    s = env.run(xml)
    return env, info, xml, s


def test_user_cues_kept_verbatim(one):
    env, info, xml, s = one
    t = env.tracks()[loc(info, MAIN)]
    ms = marks(t)
    for u in USER:
        assert u in ms, f"user cue changed or lost: {u}"
    ours = [m for m in ms if m not in USER]
    assert ours and all(OURS.match(m["Name"]) and "·" not in m["Name"] for m in ours)      # clean names
    pads = [int(m["Num"]) for m in ours if int(m["Num"]) >= 0]
    assert not set(pads) & {0, 3, 7}, "Arsis used one of the user's pads"


def test_pads_budget_and_memory_cap(one):
    env, info, xml, s = one
    ms = marks(env.tracks()[loc(info, MAIN)])
    used = {int(m["Num"]) for m in ms if int(m["Num"]) >= 0}
    ours_hot = [m for m in ms if m not in USER and int(m["Num"]) >= 0]
    assert len(ours_hot) <= 6
    assert 8 - len(used) >= 2, "fewer than 2 pads left free"
    mem = [m for m in ms if int(m["Num"]) < 0]
    assert len(mem) <= 10, "more than 10 memory cues (user's own included)"


def test_tags_and_grid_pass_through(one, info):
    env, _, xml, s = one
    import xml.etree.ElementTree as ET
    src = {t.get("Location"): t for t in ET.parse(xml).getroot().find("COLLECTION").findall("TRACK")}
    a, b = src[loc(info, MAIN)], env.tracks()[loc(info, MAIN)]
    for k, v in a.attrib.items():
        if k in ("TrackID", "Comments"):
            continue
        assert b.get(k) == v, f"tag {k} changed: {v!r} -> {b.get(k)!r}"
    assert b.get("Rating") == "204"          # the user's energy rating
    assert b.get("Comments").startswith("my comment | ")
    assert [dict(t.attrib) for t in a.findall("TEMPO")] == [dict(t.attrib) for t in b.findall("TEMPO")]


def test_rerun_replaces_not_duplicates(env, info):
    """Second run on a collection that already holds our cues (as after an import): ours are replaced,
    the user's kept, nothing piles up (Comments, cues)."""
    xml = env.xml(info, include=[MAIN], user_marks={MAIN: USER})
    env.run(xml)
    first = marks(env.tracks()[loc(info, MAIN)])
    imported = env.xml(info, include=[MAIN], user_marks={MAIN: first},
                       extra_attrs={MAIN: {"Comments": env.tracks()[loc(info, MAIN)].get("Comments")}})
    s = env.run(imported, all_tracks=True)
    second = env.tracks()[loc(info, MAIN)]
    assert sorted(map(str, marks(second))) == sorted(map(str, first))
    assert second.get("Comments").count("my comment") == 1


def test_imported_track_is_skipped_next_time(env, info):
    xml = env.xml(info, include=[MAIN])
    env.run(xml)
    imported = env.xml(info, include=[MAIN], user_marks={MAIN: marks(env.tracks()[loc(info, MAIN)])})
    s = env.run(imported)
    assert s["unchanged"] == 1 and not s["done"] and not s["flagged"]
    assert env.tracks() == {}, "Arsis.xml must be rewritten empty when nothing changed"


def test_idempotent_bytes(env, info):
    xml = env.xml(info, include=[MAIN, "Synth Fade"], user_marks={MAIN: USER})
    env.run(xml, all_tracks=True)
    one = open(os.path.join(env.out, "Arsis.xml"), "rb").read()
    env.run(xml, all_tracks=True)
    two = open(os.path.join(env.out, "Arsis.xml"), "rb").read()
    assert one == two


def test_backups_kept_and_pruned(env, info, tmp_path):
    xml = env.xml(info, include=[MAIN])
    env.run(xml)
    files = os.listdir(workflow.BACKUPS)
    assert any(f.endswith(" rekordbox.xml") for f in files)
    d = tmp_path / "b"
    src = tmp_path / "x.xml"
    src.write_text("x")
    for _ in range(25):
        workflow.backup([str(src)], str(d), keep=20)
    assert len(os.listdir(d)) == 20


def test_dry_run_writes_nothing(env, info):
    xml = env.xml(info, include=[MAIN], user_marks={MAIN: USER})
    s = env.run(xml, dry_run=True)
    assert not os.path.exists(os.path.join(env.out, "Arsis.xml"))
    assert not os.path.exists(workflow.PREFS)
    assert not os.path.exists(workflow.BACKUPS)
    (path, line), = s["changes"]
    assert "hot cue" in line and "keeps yours: 1.1Bars" in line


def test_only_dj_folders(env, info):
    xml = env.xml(info, include=[MAIN, "Outside Track.mp3"],
                  playlists={"Mixed": [MAIN, "Outside Track.mp3"]})
    with pytest.raises(PermissionError):
        env.run(xml, folders=[F.OUTSIDE])
    s = env.run(xml, playlist="Mixed")
    assert loc(info, "Outside Track.mp3") not in env.tracks()
    assert any("outside" in why for _, why in s["skipped"])
    assert loc(info, MAIN) in env.tracks()


def test_playlist_only(env, info):
    xml = env.xml(info, include=[MAIN, "Synth Fade"], playlists={"Eurodance": ["Synth Fade"]})
    env.run(xml, playlist="Eurodance")
    assert set(env.tracks()) == {loc(info, "Synth Fade")}
    with pytest.raises(KeyError):
        env.run(xml, playlist="Nope")


def test_ownership_rules():
    rb = RBTrack(grid=None)
    assert marked("Drop 2") == "Drop 2"                                            # nothing visible added
    assert has_marker("Drop ·") and has_marker("Groove 16 #2 ·") and has_marker("Mix out ·")     # 0.5 cues
    assert not has_marker("Drop") and not has_marker("My thing ·")
    assert rb.is_ours({"Name": "Drop ·", "Num": "2", "Start": "1"})
    assert not rb.is_ours({"Name": "Drop", "Num": "2", "Start": "1.000"})          # user's "Drop"
    rb.ledger = [(2, 1.0, "Drop")]
    assert rb.is_ours({"Name": "Drop", "Num": "2", "Start": "1.001"})              # exactly what we wrote
    assert not rb.is_ours({"Name": "Drop", "Num": "3", "Start": "1.000"})
    rb2 = RBTrack(grid=None, legacy=True)
    assert rb2.is_ours({"Name": "Groove 16 #2", "Num": "-1", "Start": "5"})        # <= 0.4 cue
    assert not rb2.is_ours({"Name": "1.1Bars", "Num": "0", "Start": "0"})


def test_moved_or_renamed_cue_becomes_the_users(env, info):
    """After an import the user drags one Arsis cue and renames another: the track is hand-finished
    (never written again), and when he redoes it, both cues are his and stay."""
    xml = env.xml(info, include=[MAIN])
    env.run(xml)
    ms = marks(env.tracks()[loc(info, MAIN)])
    hot = [m for m in ms if int(m["Num"]) >= 0]
    hot[0]["Start"] = f'{float(hot[0]["Start"]) + 0.5:.3f}'
    hot[1]["Name"] = "my drop"
    edited = env.xml(info, include=[MAIN], user_marks={MAIN: ms})
    s = env.run(edited, all_tracks=True)
    assert s["hand"] and loc(info, MAIN) not in env.tracks()
    env.run(edited, only=[info[MAIN]["path"]])
    after = marks(env.tracks()[loc(info, MAIN)])
    assert hot[0] in after and hot[1] in after
    assert sorted({m["Num"] for m in after if m["Num"] != "-1"}) == sorted(
        m["Num"] for m in after if m["Num"] != "-1"), "two cues on one pad"


def test_old_marked_cues_are_replaced(env, info):
    old = [{"Name": "Drop ·", "Type": "0", "Start": "11.000", "Num": "1"},
           {"Name": "Groove 16 #2 ·", "Type": "0", "Start": "12.000", "Num": "-1"}]
    env.run(env.xml(info, include=[MAIN], user_marks={MAIN: old}))
    assert not any("·" in m["Name"] for m in marks(env.tracks()[loc(info, MAIN)]))


def test_damaged_ledger_stops_the_run(env, info):
    os.makedirs(env.out, exist_ok=True)
    with open(os.path.join(env.out, "ledger.json"), "w") as f:
        f.write("{broken")
    with pytest.raises(RuntimeError, match="ledger"):
        env.run(env.xml(info, include=[MAIN]))


def test_comments_never_pile_up(monkeypatch):
    monkeypatch.setattr('arsis.rekordbox.WRITE_COMMENTS', True)
    c = comments_for("my comment | I8 G16 | Check cues", "I8 D16", False)
    assert c == "my comment | I8 D16"
    assert comments_for("", "I8", True) == f"I8 | {CHECK}"


@pytest.mark.parametrize("name", F.NAMES + ["Café (Remix) & Co's #1.mp3"])
def test_location_round_trip(name):
    p = "/Users/x/DJ Songs/" + name
    assert location_to_path(path_to_location(p)) == norm_path(p)
    nfd = unicodedata.normalize("NFD", p)
    assert norm_path(nfd) == norm_path(p)           # é composed or decomposed: same track
    assert "(" in path_to_location("/a/(Original Mix).mp3")   # rekordbox writes "(" not "%28"
