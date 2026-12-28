"""Feedback round 3 (21 Dec): presets and per-track pad choices, every cue type, vocals named by section,
hand-finished tracks, moved files keeping their history, Sort with preview / confirm / undo, genre and
missing tags, playlists that follow the folders. Plus a round trip of the user's real rekordbox export."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from tests import fixtures as F
from tests.conftest import loc
from tracksense import config, genre as G, library, presets, workflow
from tracksense.analysis import Section, choose_cues, numbered
from tracksense.rekordbox import OURS, read_tracks, write_xml

MAIN = "Synth Main"
USER = [{"Name": "1.1Bars", "Type": "0", "Start": "0.000", "Num": "0", "Red": "40", "Green": "226", "Blue": "20"}]


def secs(*parts):
    out, k = [], 0
    for l, n in parts:
        out.append(Section(k, k + n, k * 2.0, (k + n) * 2.0, l, 0.0))
        k += n
    return out


EDM = secs(("Intro", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Groove", 16), ("Break", 16), ("Build", 8),
           ("Drop", 16), ("Outro", 16))


def hot(spec, pads=range(1, 8), taken=(0.0,), extra=(), s=EDM):
    return [(c.hot, c.name) for c in choose_cues(s, pads=pads, taken=taken, bar_period=2.0, spec=spec, extra=extra)
            if c.hot is not None]


# ---------------------------------------------------------------- presets (items 1-3, 7)

def test_full_is_the_settings_rules():
    assert [n for _, n in hot(None)] == ["Build 1", "Drop 1", "Build 2", "Drop 2", "Outro"]
    assert hot(None) == hot(presets.resolve("Full", None))


def test_minimal_standard_buildups():
    assert [n for _, n in hot(presets.resolve("Minimal", None))] == ["Drop 1", "Outro"]
    no_outro = EDM[:-1] + [Section(160, 164, 320.0, 328.0, "Outro", 0.0)]          # 4-bar outro
    mo = presets.Candidate("Mix out#1", "Mix out", 300.0, "Mix out", "Outro")
    assert [n for _, n in hot(presets.resolve("Minimal", None), s=no_outro, extra=[mo])] == ["Drop 1", "Mix out"]
    assert [n for _, n in hot(presets.resolve("Standard", None))] == ["Break 1", "Build 1", "Drop 1", "Outro"]
    b = [n for _, n in hot(presets.resolve("Build-ups first", None), pads=range(1, 6))]
    assert b == ["Build 1", "Drop 1", "Build 2"], b      # 3 pads: the first Drop, then both Builds before Drop 2
    b = [n for _, n in hot(presets.resolve("Build-ups first", None))]
    assert b == ["Build 1", "Drop 1", "Build 2", "Drop 2", "Outro"], b


def test_pads_in_time_order_around_user_pads_and_keep_free():
    got = hot(None, pads=[1, 2, 4, 5, 6, 7], taken=(0.0, 90.0))
    assert [p for p, _ in got] == [1, 2, 4, 7]                  # pads 6 / 7 (5, 6) are never ours
    t = [c.time for c in choose_cues(EDM, pads=[1, 2, 4, 5, 6, 7], taken=(0.0,), bar_period=2.0) if c.hot is not None]
    assert t == sorted(t)
    assert len(hot({"name": "x", "labels": ["Drop", "Build", "Break"], "pads": 8, "keep_free": 0})) == 5
    assert len(hot({"name": "x", "labels": ["Drop", "Build", "Break"], "pads": 8})) == 5        # 7 free - 6/7


def test_user_cue_one_bar_in_covers_a_first_build():
    """Kettama (21 Dec): the track opens with a Build and the user's 1.1Bars sits one bar in. That point
    is his: no "Build 1" at 0:00 next to it."""
    s = secs(("Build", 16), ("Drop", 16), ("Break", 16), ("Build", 8), ("Drop", 16), ("Outro", 16))
    got = hot(None, taken=(2.0,), s=s)
    assert "Build 1" not in [n for _, n in got] and got[0] == (1, "Drop 1"), got


def test_exact_ticks_and_names_joined():
    v = presets.Candidate("Vocal in#1", "Vocal in", 32.0, "Vocal in (Break)", "Vocal")
    got = hot({"name": "Custom", "cues": ["Drop#2", "Build#2", "Vocal in#1", "Break#1"]}, extra=[v])
    assert got == [(1, "Break 1 + Vocal in"), (2, "Build 2"), (3, "Drop 2")], got
    assert all(OURS.match(n) for _, n in got)


def test_user_preset_order_and_every():
    spec = presets.clean({"labels": ["Drop", "Break", "Build"], "every": ["Build"], "pads": 4})
    assert [n for _, n in hot(dict(spec, name="mine"))] == ["Break 1", "Build 1", "Drop 1", "Build 2"]


def test_every_type_has_a_candidate_name_we_recognise():
    for n in ["Vocal in (Break)", "Vocal in (Groove) 2", "Vocal out 2", "Vocals 2, 16 bars", "Acapella, 4 bars",
              "Instrumental 1, 32 bars", "Mix in", "Mix out", "Key → 5A", "Loop Intro 8", "Drop 2 + Vocal in",
              "Vocal in (Break) + Acapella"]:
        assert OURS.match(n), n
    assert numbered("Drop", 2, 2) == "Drop 2" and numbered("Drop", 1, 1) == "Drop"


def test_per_track_setting_wins_and_changes_the_fingerprint(env, info):
    a = presets.resolve("Full", {"preset": "Minimal"})
    assert a["name"] == "Minimal" and a["pads"] == 2
    assert presets.resolve("Minimal", None)["name"] == "Minimal"
    rb = list(read_tracks(env.xml(info, include=[MAIN])).values())[0]
    p = info[MAIN]["path"]
    assert workflow.fingerprint(p, rb, "") != workflow.fingerprint(p, rb, "", {"preset": "Minimal"})
    assert workflow.fingerprint(p, rb, "") == workflow.fingerprint(p, rb, "", None)


# ---------------------------------------------------------------- vocals (item 7 + Part 8.5)

def test_vocal_song(info):
    from tracksense.pipeline import Options, process
    xml = F.collection_xml(info, os.path.join(os.path.dirname(F.LIB), "v.xml"), include=["Synth Vocal"])
    rb = list(read_tracks(xml).values())[0]
    spec = {"name": "V", "labels": ["Vocal in", "Acapella", "Instrumental", "Drop"], "pads": 6, "keep_free": 1}
    a = process(info["Synth Vocal"]["path"], rb, Options(), spec)
    bar = 240 / 126
    at = {c.name: round(c.time / bar) for c in a.cues if c.hot is not None}
    assert a.vocals and a.vocals[0][:2] == (32, 48), a.vocals          # the voice: bars 32-48
    assert at.get("Vocal in (Break) + Acapella") == 32, at
    assert at.get("Instrumental 1, 16 bars") == 16 and at.get("Instrumental 2, 32 bars") == 48, at
    assert a.vocal_style == "festival"                                # voice in the break, drop instrumental
    pads = sorted((c.hot, c.time) for c in a.cues if c.hot is not None)
    assert [t for _, t in pads] == sorted(t for _, t in pads)
    full = process(info["Synth Vocal"]["path"], rb, Options())
    # memory cue at the Break's start: one cue with both names (rekordbox keeps one per position)
    assert "Break, 16 bars + Vocal in" in [c.name for c in full.cues if c.hot is None]


def test_vocal_style_rules():
    s = secs(("Intro", 16), ("Break", 16), ("Drop", 16), ("Outro", 8))
    assert presets.vocal_style(s, [(16, 32)]) == "festival"
    assert presets.vocal_style(s, [(32, 48)]) == "vocal"
    assert presets.vocal_style(s, []) == ""


# ---------------------------------------------------------------- genre + tags (item 8)

def test_artist_title_from_file_name():
    f = G.from_filename
    assert f("/x/DAFT PUNK - AROUND THE WORLD (WESTEND EDIT).wav") == ("Daft Punk", "Around The World (Westend Edit)")
    assert f("/x/ANOTR, 54 Ultra - Talk To You (Trashock Remix).wav") == ("ANOTR, 54 Ultra", "Talk To You (Trashock Remix)")
    assert f("/x/01 - Stardust - Music Sounds Better.mp3") == ("Stardust", "Music Sounds Better")
    assert f("/x/Get Lucky (Twin Diplomacy Extended Remix) V3.wav") == ("", "")
    assert f("/x/Café Déjà Vu – Über (Original Mix).mp3") == ("Café Déjà Vu", "Über (Original Mix)")


def test_tags_fill_only_empty_fields():
    g = {"genre": "House", "confident": True}
    p = "/x/Peggy Gou - Nanana.mp3"
    assert G.fills({"Genre": "", "Artist": "", "Name": "Peggy Gou - Nanana"}, p, g) == {"Genre": "House", "Artist": "Peggy Gou"}
    assert G.fills({"Genre": "Techno", "Artist": "PG", "Name": "x"}, p, g) == {}
    assert G.fills({"Genre": ""}, p, {"genre": "House", "confident": False}) == {"Artist": "Peggy Gou", "Name": "Nanana"}
    assert G.fills({"Genre": ""}, p, {"genre": "House", "confident": False}, accepted="Tech House")["Genre"] == "Tech House"


def test_genre_judge_and_folders():
    assert G.judge({"House": 0.81, "Nu-Disco": 0.38, "Deep House": 0.25})["confident"]
    assert not G.judge({"Bassline": 0.70, "Electro House": 0.27})["confident"]          # tech-house edits
    assert not G.judge({"Electro House": 0.41, "House": 0.29})["confident"]             # too close
    assert G.judge({"Goa Trance": 0.59, "Psy-Trance": 0.57})["genre"] == "Trance"
    assert G.folder_for("Electro Tech House") == "Tech House"
    assert G.folder_for("Melodic Deep House") == "Deep House" and G.folder_for("Pop") is None


@pytest.mark.skipif(not G.available(), reason="genre model not installed")
def test_genre_model_offline_on_a_real_track(info):
    st = G.styles(info[MAIN]["path"])
    assert st and all(0 <= v <= 1 for v in st.values())


# ---------------------------------------------------------------- settings file

def test_config_roundtrip_and_presets_never_redo(tmp_path):
    cfg = {"hot_cues": {"max": 5, "labels": ["Drop", "Build"]}, "colors": {"Drop": [255, 0, 0]},
           "presets": {"My \"set\"": {"pads": 3, "labels": ["Build"], "every": ["Build"]}},
           "sort": {"folders": ["House", "Tech House"], "merges": {"Electro Tech House": "Tech House"}},
           "library": {"folders": ["~/DJ Songs"], "genre_playlists": False}}
    f = str(tmp_path / "t.toml")
    config.save(cfg, f)
    assert config.read(f) == cfg
    h = config.rules_hash(f)
    cfg["presets"]["other"] = {"pads": 2, "labels": ["Drop"]}
    cfg["sort"]["folders"].append("Trance")
    config.save(cfg, f)
    assert config.rules_hash(f) == h, "saving a preset or a folder must not redo every track"
    cfg["hot_cues"]["max"] = 4
    config.save(cfg, f)
    assert config.rules_hash(f) != h
    config.load(None)


# ---------------------------------------------------------------- library: ids, history, sort (items 9-10)

def _copy(info, name, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(info[name]["path"], dst)
    return dst


def test_audio_id_ignores_tags(tmp_path, info):
    a = _copy(info, MAIN, str(tmp_path / "a.mp3"))
    b = str(tmp_path / "b.mp3")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", a, "-c", "copy", "-metadata", "genre=Trance",
                    "-metadata", "artist=Someone", b], check=True)
    assert library.audio_id(a) == library.audio_id(b)
    assert library.audio_id(a) != library.audio_id(info["Synth Fade"]["path"])


def test_history_follows_a_moved_file(tmp_path, info):
    out = str(tmp_path / "out")
    os.makedirs(out)
    a = _copy(info, MAIN, str(tmp_path / "lib" / "Track.mp3"))
    h = library.History(out)
    h.identify([a])
    h.state[a] = {"fp": "x", "hand": "2026-12-21"}
    h.ledger[a] = [[1, 2.0, "Drop"]]
    h.settings[a] = {"cues": {"preset": "Minimal"}}
    h.save()
    b = str(tmp_path / "lib" / "House" / "Track.mp3")
    os.makedirs(os.path.dirname(b))
    os.rename(a, b)
    h = library.History(out)
    assert h.sync([b]) == [(a, b)]
    assert h.state[b]["hand"] and h.ledger[b] and h.settings[b]["cues"]["preset"] == "Minimal" and a not in h.state


def test_sort_preview_confirm_undo(tmp_path, info):
    root = str(tmp_path / "DJ Songs")
    out = str(tmp_path / "out")
    os.makedirs(out)
    inbox = os.path.join(root, G.INBOX)
    a = _copy(info, MAIN, os.path.join(inbox, "Ελληνικά – Café.mp3"))
    b = _copy(info, "Synth Fade", os.path.join(inbox, "Fade.mp3"))
    clash = _copy(info, "Synth Odd Phrases", os.path.join(root, "House", "Fade.mp3"))
    loose = _copy(info, "Synth Pickup", os.path.join(root, "Loose.mp3"))
    files = [library.norm_path(x) for x in (a, b, clash, loose)]
    h = library.History(out)
    guess = {files[0]: {"genre": "House", "confident": True, "why": ""}, files[1]: {"genre": "House", "confident": False, "why": ""}}
    plan = library.sort_plan(root, files, {}, guess, {}, G.FOLDERS, G.MERGES)
    by = {os.path.basename(r["path"]): r for r in plan}
    assert set(by) == {"Ελληνικά – Café.mp3", "Fade.mp3", "Loose.mp3"}             # files in a folder stay
    assert by["Ελληνικά – Café.mp3"]["folder"] == "House" and by["Fade.mp3"]["folder"] == G.UNSORTED
    assert by["Loose.mp3"]["inbox"] is False
    assert all(os.path.exists(x) for x in files), "a preview moves nothing"
    with pytest.raises(ValueError):
        library.sort_apply(root, [{"path": str(tmp_path / "x.mp3"), "folder": "House"}], plan, out, h, G.FOLDERS)
    with pytest.raises(ValueError):
        library.sort_apply(root, [{"path": files[0], "folder": "../../etc"}], plan, out, h, G.FOLDERS)
    h.state[files[1]] = {"fp": "x", "hand": "2026-12-21"}            # a hand-finished track
    r = library.sort_apply(root, [{"path": files[0], "folder": "House"}, {"path": files[1], "folder": "House"}],
                           plan, out, h, G.FOLDERS)
    moved = dict(r["moved"])
    assert moved[files[1]].endswith("House/Fade (2).mp3"), "never overwrite: the clash gets (2)"
    assert os.path.exists(clash) and open(clash, "rb").read() == open(info["Synth Odd Phrases"]["path"], "rb").read()
    new = library.norm_path(moved[files[1]])
    assert library.History(out).state[new]["hand"], "hand-finished stays hand-finished"
    assert os.path.exists(loose), "not ticked: not moved"
    r = library.sort_undo(out, library.History(out))
    assert sorted(x for _, x in r["moved"]) == sorted([a, b]) and os.path.exists(a) and os.path.exists(b)
    assert library.History(out).state[files[1]]["hand"]
    assert not os.path.exists(os.path.join(root, "Unsorted"))


def test_folder_tree():
    t = library.folder_tree("/L", ["/L/House/a.mp3", "/L/House/Deep/b.mp3", "/L/c.mp3", "/L/_Inbox/d.mp3",
                                   "/L/Trance/e.mp3"], lambda p: not p.endswith("e.mp3"))
    assert sorted(t["folders"]) == ["House"] and t["folders"]["House"]["tracks"] == ["/L/House/a.mp3"]
    assert t["folders"]["House"]["folders"]["Deep"]["tracks"] == ["/L/House/Deep/b.mp3"]


# ---------------------------------------------------------------- the workflow end to end

def marks(t):
    return [dict(m.attrib) for m in t.findall("POSITION_MARK")]


def imported(env, info, name, ms, **kw):
    """The export after the user imported TrackSense.xml (and maybe changed cues by hand)."""
    return env.xml(info, include=[name], user_marks={name: ms}, **kw)


def test_hand_finished_never_touched_then_redo(env, info):
    env.run(env.xml(info, include=[MAIN], user_marks={MAIN: USER}))
    ms = marks(env.tracks()[loc(info, MAIN)])
    ours = [m for m in ms if m not in USER and int(m["Num"]) >= 0]
    moved = dict(ours[0], Start=f'{float(ours[0]["Start"]) + 0.5:.3f}')          # dragged in time
    swapped = dict(ours[1], Num="7")                                              # put on another pad
    edited = [m for m in ms if m not in (ours[0], ours[1])] + [moved, swapped]
    xml = imported(env, info, MAIN, edited)
    s = env.run(xml, all_tracks=True)
    assert any(p.endswith("Synth Main.mp3") for p in s["hand"]) and not s["done"]
    assert loc(info, MAIN) not in env.tracks(), "a hand-finished track is never written, also with Redo all"
    s = env.run(xml)
    assert s["hand"] and loc(info, MAIN) not in env.tracks()
    # Redo this track: TrackSense cues are replaced, the moved one is his now, nothing doubles
    s = env.run(xml, only=[info[MAIN]["path"]])
    after = marks(env.tracks()[loc(info, MAIN)])
    assert moved in after and USER[0] in after and swapped not in after
    pads = [m["Num"] for m in after if m["Num"] != "-1"]
    assert len(pads) == len(set(pads)) and "7" not in pads


def test_adding_an_own_cue_makes_it_hand_finished(env, info):
    env.run(env.xml(info, include=[MAIN]))
    ms = marks(env.tracks()[loc(info, MAIN)])
    mine = {"Name": "my stab", "Type": "0", "Start": "50.000", "Num": "7"}
    s = env.run(imported(env, info, MAIN, ms + [mine]))
    assert s["hand"] and loc(info, MAIN) not in env.tracks()


def test_untouched_import_stays_unchanged_and_pending_is_rewritten(env, info):
    xml = env.xml(info, include=[MAIN])
    env.run(xml)
    first = open(os.path.join(env.out, "TrackSense.xml"), "rb").read()
    s = env.run(xml)                                    # not imported yet: the same cues again, no analysis
    assert open(os.path.join(env.out, "TrackSense.xml"), "rb").read() == first and not s["hand"]
    s = env.run(imported(env, info, MAIN, marks(env.tracks()[loc(info, MAIN)])))
    assert s["unchanged"] == 1 and not s["hand"]


def test_moved_file_keeps_history_and_is_not_recued(env, info):
    env.run(env.xml(info, include=[MAIN]))
    ms = marks(env.tracks()[loc(info, MAIN)])
    src = info[MAIN]["path"]
    dst = os.path.join(F.LIB, "House", "Synth Main.mp3")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.rename(src, dst)
    try:
        s = env.run(imported(env, info, MAIN, ms))       # the export still has the old place
        assert [n for _, n in s["moved"]] == [library.norm_path(dst)]
        assert not s["done"] and loc(info, MAIN) not in env.tracks(), "never cues for the old place"
        info2 = dict(info, **{MAIN: dict(info[MAIN], path=dst)})
        s = env.run(imported(env, info2, MAIN, ms))      # relocated in rekordbox + exported again
        assert s["unchanged"] == 1 and not s["done"] and not s["hand"]
        assert [p.get("Name") for p in env.tracks()[F.location(dst)].findall("POSITION_MARK")] == [m["Name"] for m in ms]
        tree = ET.parse(os.path.join(env.out, "TrackSense.xml")).getroot()
        names = [n.get("Name") for n in tree.iter("NODE")]
        assert "House" in names, "the genre folder became a playlist"
    finally:
        os.rename(dst, src)
        os.rmdir(os.path.dirname(dst))


def test_presets_per_run_and_per_track(env, info):
    xml = env.xml(info, include=[MAIN], user_marks={MAIN: USER})
    s = env.run(xml, preset="Minimal")
    hot_ = [m for m in marks(env.tracks()[loc(info, MAIN)]) if m not in USER and m["Num"] != "-1"]
    # the Drop is also this track's mix-out point (16 bars before its 8-bar outro): one pad, both names
    assert [m["Name"] for m in hot_] == ["Drop + Mix out", "Outro"] and s["presets"]
    h = library.History(env.out)
    h.settings[library.norm_path(info[MAIN]["path"])] = {"cues": {"cues": ["Build#1", "Drop#1", "Break#1"]}}
    h.save()
    env.run(xml, preset="Minimal")
    hot_ = [m for m in marks(env.tracks()[loc(info, MAIN)]) if m not in USER and m["Num"] != "-1"]
    assert [m["Name"] for m in hot_] == ["Break", "Build", "Drop"], "the track's own choice wins"
    assert [int(m["Num"]) for m in hot_] == [1, 2, 3]


def test_empty_genre_and_artist_filled_others_untouched(env, info):
    xml = env.xml(info, include=[MAIN, "Synth Fade"],
                  extra_attrs={MAIN: {"Genre": "", "Artist": "", "Name": "Café – Night Drive"}})
    h = library.History(env.out)
    h.settings[library.norm_path(info[MAIN]["path"])] = {"genre": "Tech House"}
    h.save()
    s = env.run(xml)
    t = env.tracks()
    assert t[loc(info, MAIN)].get("Genre") == "Tech House" and t[loc(info, MAIN)].get("Name") == "Café – Night Drive"
    assert t[loc(info, "Synth Fade")].get("Genre") == "House" and t[loc(info, "Synth Fade")].get("Artist") == "Test Artist"
    assert s["tags"]


def test_redo_one_track_keeps_the_other_tracks_fills(env, info):
    xml = env.xml(info, include=[MAIN, "Synth Fade"], extra_attrs={"Synth Fade": {"Genre": ""}})
    h = library.History(env.out)
    h.settings[library.norm_path(info["Synth Fade"]["path"])] = {"genre": "Deep House"}     # accepted in Studio
    h.save()
    env.run(xml)
    assert env.tracks()[loc(info, "Synth Fade")].get("Genre") == "Deep House"
    env.run(xml, only=[info[MAIN]["path"]])
    assert env.tracks()[loc(info, "Synth Fade")].get("Genre") == "Deep House", "a redo dropped another track's fill"


def test_dry_run_changes_nothing_even_with_moves(env, info):
    env.run(env.xml(info, include=[MAIN]))
    before = {f: open(os.path.join(env.out, f), "rb").read() for f in os.listdir(env.out) if f.endswith(".json")}
    env.run(env.xml(info, include=[MAIN], extra_attrs={MAIN: {"Genre": ""}}), dry_run=True)
    after = {f: open(os.path.join(env.out, f), "rb").read() for f in os.listdir(env.out) if f.endswith(".json")}
    assert before == after


# ---------------------------------------------------------------- the user's real export

REAL = os.path.expanduser("~/Music/TrackSense/rekordbox.xml")


@pytest.mark.skipif(not os.path.exists(REAL), reason="no rekordbox export on this machine")
def test_real_export_round_trip(tmp_path):
    """Every track of the real export written back as it is (what genre playlists do): identical tags,
    grid and cues, byte for byte per attribute; and reading our file gives the same tracks."""
    src = read_tracks(REAL)
    out = str(tmp_path / "TrackSense.xml")
    write_xml([], out, existing=src, as_is=sorted(src),
              trees=[{"name": "DJ Songs", "tracks": [], "folders": {"House": {"name": "House", "tracks": sorted(src)[:3], "folders": {}}}}])
    a = {t.get("Location"): t for t in ET.parse(REAL).getroot().find("COLLECTION")}
    b = {t.get("Location"): t for t in ET.parse(out).getroot().find("COLLECTION")}
    assert set(a) == set(b)
    for k, t in a.items():
        u = b[k]
        assert {x: y for x, y in t.attrib.items() if x != "TrackID"} == {x: y for x, y in u.attrib.items() if x != "TrackID"}
        assert [(c.tag, c.attrib) for c in t] == [(c.tag, c.attrib) for c in u]
    again = read_tracks(out)
    assert {p: (r.marks, r.tempos, {k: v for k, v in r.attrs.items() if k != "TrackID"}) for p, r in again.items()} == \
           {p: (r.marks, r.tempos, {k: v for k, v in r.attrs.items() if k != "TrackID"}) for p, r in src.items()}
    pl = ET.parse(out).getroot().find("PLAYLISTS")
    house = [n for n in pl.iter("NODE") if n.get("Name") == "House"][0]
    ids = {t.get("TrackID"): t.get("Location") for t in ET.parse(out).getroot().find("COLLECTION")}
    assert all(ids[x.get("Key")] for x in house) and len(house) == 3


def test_studio_saves_a_preset_and_keeps_the_rest(tmp_path, monkeypatch):
    from tracksense import studio
    f = str(tmp_path / "tracksense.toml")
    config.save({"hot_cues": {"max": 6}, "colors": {"Drop": [230, 40, 40]}}, f)
    monkeypatch.setattr(config, "DEFAULT", f)
    monkeypatch.setattr(workflow, "backup", lambda files: [])
    h = config.rules_hash(f)
    s = studio.save_preset("Warm-up", {"pads": 3, "labels": ["Intro", "Build", "Drop"], "every": ["Build"]})
    assert s["presets"]["Warm-up"]["pads"] == 3 and config.read(f)["hot_cues"] == {"max": 6}
    assert config.rules_hash(f) == h
    with pytest.raises(ValueError):
        studio.save_preset("Full", {"labels": ["Drop"]})
    with pytest.raises(ValueError):
        studio.save_preset("Empty", {"labels": []})
    studio.save_preset("Warm-up", None)
    assert "presets" not in config.read(f) and config.read(f)["colors"] == {"Drop": [230, 40, 40]}
    config.load(None)


def test_run_with_a_saved_preset(env, info):
    xml = env.xml(info, include=[MAIN], user_marks={MAIN: USER})
    cfg = config.read(env.config)
    cfg["presets"] = {"Drops only": {"pads": 2, "labels": ["Drop"], "every": ["Drop"]}}
    config.save(cfg, env.config)
    env.run(xml, preset="Drops only")
    hot_ = [m["Name"] for m in marks(env.tracks()[loc(info, MAIN)]) if m not in USER and m["Num"] != "-1"]
    assert hot_ and all(n.startswith("Drop") for n in hot_) and len(hot_) <= 2, hot_
    with pytest.raises(KeyError):
        env.run(xml, preset="No such preset", dry_run=True)
    config.load(None)
