"""Sets: the sentence, the order, the way into rekordbox."""
import os
import random
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from arsis import licence, rekordbox, sets, workflow
from arsis import setlist as T


def library(n=300, seed=3):
    r, out = random.Random(seed), []
    kinds = [("House", 122), ("Tech House", 126), ("Deep House", 119), ("Techno", 134), ("Drum & Bass", 174), ("Hip Hop", 92), ("", 125)]
    for i in range(n):
        g, b = kinds[i % 7]
        out.append(T.Song(f"/x/{i}.mp3", f"Song {i} name", f"Artist {r.randint(0, 80)}", b + r.randint(-4, 4), f"{r.randint(1, 12)}{r.choice('AB')}",
                          r.randint(180, 400), T.plain(g) + " | dj songs", g))
    out[5].title, out[5].artist, out[9].title, out[9].artist = "Glue", "Bicep", "House Every Weekend", "David Zowie"
    for s, e in zip(out, T.energies([dict(bpm=s.bpm, tags=s.tags) for s in out])):
        s.energy = min(1, max(0, e + r.uniform(-.2, .2)))
    return out


LIB = library()


def make(text, **k):
    w = T.wish(text, LIB)
    return w, T.build(w, LIB, **k)


@pytest.mark.parametrize("text,minutes", [("2 hours of house", 120), ("90 min techno", 90), ("1h30 house", 90), ("an hour and a half", 90), ("house", 60),
                                          ("1:45 of house", 105), ("half an hour", 30), ("two hours", 120), ("three hours", 180)])
def test_length(text, minutes):
    w, L = make(text)
    assert w.minutes == minutes
    assert abs(sum(T.on_air(s) for s in L) / 60 - minutes) < 6


@pytest.mark.parametrize("text,start,end", [("start chill, peak at the end", "low", "high"), ("build up slowly", "low", "high"), ("chill all night", "low", "low"),
                                            ("bangers", "high", "high"), ("techno, wind down", "high", "low"), ("start mellow, then hype", "low", "high"),
                                            ("warm up set", "low", "mid"), ("chill house for dinner, then wind down", "low", "low")])
def test_energy_words(text, start, end):
    c = T.wish(text, LIB).curve
    of = lambda v: "low" if v < .36 else "mid" if v < .7 else "high"
    assert (of(c[0]), of(c[-1])) == (start, end), c


def test_the_set_follows_the_curve():
    w, L = make("2 hours, start chill, peak at the end")
    e = [T._en(w, s) for s in L]
    assert np.mean(e[-5:]) - np.mean(e[:5]) > .45
    assert np.mean([abs(r["energy"] - r["goal"]) for r in T.check(w, L)["rows"]]) < .12


def test_genres():
    w, L = make("2 hours house, no tech house")
    assert w.genres == ["house"] and w.no == ["tech house"] and {s.genre for s in L} <= {"House", "Deep House"}
    w, L = make("20 songs, deep house then techno")
    assert w.phases and len(L) == 20 and L[0].genre == "Deep House" and L[-1].genre == "Techno"
    assert T.wish("dnb set", LIB).genres == ["drum and bass"]
    assert T.wish("3 hours for a house party", LIB).genres == []          # a place, not the music
    w, L = make("an hour of gabber and polka")
    assert L and {"gabber", "polka"} <= set(w.unused)                      # said, not guessed
    w, L = make("one hour of afro house")
    assert L and any("Afro House" in n for n in w.notes)


def test_tempo():
    _, L = make("1 hour, 124-128 bpm")
    assert all(123.5 <= s.bpm <= 128.5 for s in L)
    w, L = make("2 hours from 118 to 134 bpm")
    assert w.bpm_line == (118, 134) and L[-1].bpm > L[0].bpm + 8


def test_named_songs():
    w, L = make("start with Glue, end with House Every Weekend, an hour")
    assert L[0].title == "Glue" and L[-1].title == "House Every Weekend" and w.genres == []
    assert any(s.artist == "Bicep" for s in make("play some Bicep, half an hour")[1])
    assert all(s.artist != "Bicep" for seed in range(6) for s in make("2 hours, no Bicep", seed=seed)[1])


def test_no_song_twice_and_kept_songs_stay():
    twin = T.Song("/x/twin.mp3", "Song 40 name (Extended Mix)", LIB[40].artist, LIB[40].bpm, LIB[40].key, 300, LIB[40].tags, LIB[40].genre, LIB[40].energy)
    lib = LIB + [twin]
    w = T.wish("8 hours", lib)
    L = T.build(w, lib)
    names = [T.base_title(s.title) for s in L]
    assert len(names) == len(set(names))
    _, a = make("2 hours of house")
    _, b = make("2 hours of house", keep={3: a[7].path, 9: a[1].path}, seed=4)
    assert b[3].path == a[7].path and b[9].path == a[1].path and len({s.path for s in b}) == len(b)
    assert [s.path for s in a] != [s.path for s in b]


def test_keys_and_tempo():
    assert T.key_cost("8A", "8A") == 0 and T.key_cost("8A", "9A") < .1 and T.key_cost("12A", "1A") < .1 and T.key_cost("8A", "8B") <= .1
    assert T.key_cost("8A", "2A") == 1 and T.camelot("Am") == T.camelot("08A") == T.camelot("1m") == "8A" and T.camelot("nonsense") == ""
    pct, f = T.tempo_step(174, 87)
    assert abs(pct) < .01 and f == 2.0
    w, L = make("3 hours, in key")
    assert sum(T.key_cost(a.key, b.key) > .2 for a, b in zip(L, L[1:])) <= 1


@pytest.mark.parametrize("text", ["", "   ", "!!!???", "(((", "200 songs of 90s [polka]", "0 minutes", "2 hours \\d+ $^", "999 bpm", "🔥🔥 techno", "no house no techno no nothing", "a" * 400])
def test_odd_sentences_never_break(text):
    w = T.wish(text, LIB)
    T.check(w, T.build(w, LIB))


def test_tiny_libraries():
    for n in (0, 1, 2):
        w = T.wish("2 hours of house, start with Glue", LIB[:n])
        L = T.build(w, LIB[:n])
        assert len(L) == n and T.check(w, L)["rows"] is not None


def _part(l, a, b, bpm):
    bar = 240 / bpm
    return {"label": l, "start": a * bar, "end": b * bar, "bars": b - a}


def heard(name, bpm, key, energy=.5):
    s = T.Song(f"/h/{name}", name, name, bpm, key, 180, "house", "House", energy, True, beat0=0.0)
    s.parts = [_part("Intro", 0, 16, bpm), _part("Build", 16, 24, bpm), _part("Drop", 24, 40, bpm), _part("Break", 40, 48, bpm), _part("Drop", 48, 64, bpm), _part("Outro", 64, 80, bpm)]
    s.pads = {"Intro": 0, "Drop 1": 3, "Outro": 4}
    s.times = {"Intro": 0.0, "Drop 1": 24 * 240 / bpm, "Outro": 64 * 240 / bpm}
    return s


def test_hand_over_names_the_pads():
    a, b = heard("a", 126, "8A"), heard("b", 124, "9A")
    h = T.hand_over(a, b)
    assert (h["pad_out"], h["pad_in"], h["bars"], h["ok"]) == (5, 1, 16, True) and h["pct"] == pytest.approx(1.613) and h["to"] == 126
    assert T.hand_over(a, heard("c", 140, "2A"))["bad"] == ["keys clash", "big tempo jump"]
    a.vocals, b.vocals = [(64 * 240 / 126, 80 * 240 / 126)], [(0, 32)]
    assert "both have vocals here" in T.hand_over(a, b)["bad"]
    a.beat0 = .31                                     # his grid starts later: the mix starts on a bar line of it
    assert abs(((T.hand_over(a, b)["out"] - .31) / (240 / 126)) % 1) in (pytest.approx(0, abs=2e-3), pytest.approx(1, abs=2e-3))


# --- into rekordbox

def _songs(xml):
    return sets.songs(rekordbox.read_tracks(xml), rekordbox.all_playlists(xml))


@pytest.fixture
def ready(env, info, monkeypatch, tmp_path):
    from arsis import config
    xml = env.xml(info)
    monkeypatch.setattr(workflow, "OUT", env.out)
    monkeypatch.setattr(config, "DEFAULT", env.config)
    config.load(None)
    monkeypatch.setattr(licence, "DATA", str(tmp_path))
    sets._CACHE.clear()
    env.run(xml)
    return env, xml


def test_a_set_reaches_rekordbox_in_order(ready):
    env, xml = ready
    S = _songs(xml)
    assert len(S) >= 3
    order = [s.path for s in S][::-1][:5]
    before = {l: [dict(m.attrib) for m in t.findall("POSITION_MARK")] for l, t in env.tracks().items()}
    paths, _ = sets.save({"name": "Friday / night", "text": "x", "paths": order}, S)
    s = env.run(xml, write_only=True)
    assert paths == order
    root = ET.parse(os.path.join(env.out, "Arsis.xml")).getroot()
    by = {t.get("TrackID"): rekordbox.location_to_path(t.get("Location")) for t in root.find("COLLECTION")}
    node = next(n for n in root.find("PLAYLISTS").iter("NODE") if n.get("Name") == "Friday / night")
    assert [by[t.get("Key")] for t in node.findall("TRACK")] == order
    after = {l: [dict(m.attrib) for m in t.findall("POSITION_MARK")] for l, t in env.tracks().items()}
    assert all(after[k] == v for k, v in before.items() if k in after)          # nobody's cues change because of a set


def test_writing_a_set_listens_to_nothing(ready, monkeypatch):
    env, xml = ready
    S = _songs(xml)
    sets.save({"name": "a", "paths": [S[0].path]}, S)
    monkeypatch.setattr(workflow, "process", lambda *a, **k: pytest.fail("listened"))
    env.run(xml, write_only=True, all_tracks=True)


def test_one_free_set(ready, monkeypatch):
    env, xml = ready
    S = _songs(xml)
    monkeypatch.setattr(licence, "licensed", lambda: False)
    licence.count("song-1")
    d = {"paths": [S[0].path]}
    sets.save({**d, "name": "first"}, S)
    sets.save({**d, "name": "first"}, S)                    # the same one may change
    licence.count("song-2")
    assert licence.used() == ["song-1", "song-2"]
    with pytest.raises(licence.Refused):
        sets.save({**d, "name": "second"}, S)
    assert [x["name"] for x in workflow.read_sets(env.out)] == ["first"]


@pytest.mark.parametrize("text,has,no,genres", [
    ("dont play any techno", "No Techno", None, []), ("anything but hip hop", "No Hip Hop", None, []), ("less techno more house", "No Techno", None, ["house"]),
    ("house, nothing above 128", "Under 128 BPM", "Over 128 BPM", ["house"]), ("not too hard, techno", "Nothing too hard", None, ["techno"]),
    ("nothing slow", "Nothing slow", "Chill all the way", []), ("tech hosue", None, None, ["tech house"]), ("124-130 techno", "124 to 130 BPM", None, ["techno"]),
    ("140+ techno", "Over 140 BPM", None, ["techno"]), ("chill to hype", "Chill to high energy", None, []), ("start at 120 end at 128", "From 120 up to 128 BPM", None, [])])
def test_what_people_mean(text, has, no, genres):
    w = T.read(text, LIB)
    assert w.genres == genres and (not has or has in w.said) and no not in w.said, w.said


@pytest.mark.parametrize("text,minutes", [("10pm to 1am", 180), ("22:00-01:00", 180), ("9 till midnight", 180), ("11-2", 180), ("two and a half hours", 150),
                                          ("half hour of trance", 30), ("a couple hours", 120), ("90m", 90), ("one hour fifteen", 75),
                                          ("1 hour house then 1 hour techno", 120), ("first hour deep house, second hour tech house", 120)])
def test_times_of_the_night(text, minutes):
    assert T.read(text, LIB).minutes == minutes


def test_one_genre_after_another_by_the_hour():
    assert T.read("first hour deep house, second hour tech house", LIB).phases


def test_a_lost_song_is_remembered(ready):
    S = sets.songs(*ready.args) if hasattr(ready, "args") else None
    r = sets.check({"text": "x", "paths": ["/gone/Old song.mp3"], "lost": []}, S or LIB)
    assert r["lost"][0]["title"] == "Old song"


def test_names_are_safe():
    assert "\ufffe" not in sets.clean("a\ufffeb")


def test_picked_from_the_lists():
    L = library()
    for s in L[:40]:
        s.lists = ["Friday"]
    w = T.picked({"minutes": 60, "genres": ["house"], "shape": "rise"}, L)
    assert w.pool and all(T._has(s.tags, "house") for s in w.pool) and w.curve[0] < w.curve[-1]
    assert 50 <= sum(T.on_air(s) for s in T.build(w, L)) / 60 <= 70
    assert {s.path for s in T.picked({"lists": ["Friday"]}, L).pool} == {s.path for s in L[:40]}
    w = T.picked({"artists": ["bicep"], "songs": [L[9].path], "count": 5}, L)
    assert {s.path for s in w.pool} == {s.path for s in L if s.artist == "Bicep"} | {L[9].path}
    assert L[9].path in [s.path for s in T.build(w, L)]
    assert all(124 <= s.bpm <= 128 for s in T.picked({"bpm": [128, 124]}, L).pool)
    w = T.picked({"genres": ["house", "techno"], "turns": True, "minutes": 120}, L)
    S = T.build(w, L)
    assert T._has(S[0].tags, "house") and T._has(S[-1].tags, "techno")
    for junk in ({}, {"minutes": 1e9, "count": -4, "shape": "x", "bpm": [0, 9999], "songs": ["/no"], "like": "/no", "genres": [5]}):
        T.build(T.picked(junk, L), L)


def test_artists_that_play_together():
    assert "bicep" in T.names_of("Bicep feat. Clara La San") and T.names_of("Above & Beyond")[0] == "above & beyond"
    L = library(20)
    for i, a in enumerate(["Above & Beyond"] * 3 + ["Bicep", "Bicep feat. Clara"]):
        L[i].artist = a
    c = {x["name"]: x["n"] for x in sets.choices({"ear": False}, L)["artists"]}
    assert c["Bicep"] == 3 and c["Above & Beyond"] == 3 and "Above" not in c and "Beyond" not in c


def test_like_a_song():
    L = library()
    w = T.picked({"like": L[0].path, "count": 10}, L, [(i, s.path) for i, s in enumerate(L[1:])])
    assert {s.path for s in w.pool} == {s.path for s in L[:21]}
    assert "listened" in T.picked({"like": L[0].path}, L).notes[0]


def test_any_script():
    L = library(20)
    for i in range(3):
        L[i].artist, L[i].genre, L[i].tags = "Γιώργος Μαζωνάκης", "Λαϊκά", T.plain("Λαϊκά")
    c = sets.choices({"ear": False}, L)
    a = next(x for x in c["artists"] if x["name"].startswith("Γι"))
    g = next(x for x in c["genres"] if x["name"].startswith("Λ"))
    assert a["n"] == g["n"] == 3
    assert len(T.picked({"artists": [a["id"]]}, L).pool) == len(T.picked({"genres": [g["id"]]}, L).pool) == 3


def test_a_kept_song_stays_in_a_shorter_set():
    w = T.picked({"count": 5}, LIB)
    assert LIB[3].path in [s.path for s in T.build(w, LIB, keep={15: LIB[3].path})]


def test_a_few_downloaded_tags_do_not_count(tmp_path, monkeypatch):
    monkeypatch.setattr(sets.workflow, "OUT", str(tmp_path))
    few = {f"/{i}": "Techno" if i < 8 else "" for i in range(38)}
    assert not sets.lists.trusted(few) and not sets.lists.trusted({}) and not sets.lists.trusted({f"/{i}": "Dance" for i in range(9)})
    assert sets.lists.trusted({f"/{i}": "House" if i < 30 else "" for i in range(38)})
    L = library(12)
    r = sets.sort_songs({"tags": True}, lambda: L)
    assert r["tags"]["on"] and sets.lists.trusted(few)
    r = sets.sort_songs({"id": L[0].path, "genre": "tech  house"}, lambda: L)
    assert {p: g for p, g in sets.lists.chosen().items() if g} == {L[0].path: "Tech House"} and r["done"] == 1 and r["genres"][0] == "Tech House"
    sets.sort_songs({"id": L[1].path, "genre": "Λαϊκά <b>"}, lambda: L)
    r = sets.sort_songs({"id": L[0].path, "genre": ""}, lambda: L)
    assert [p for p, g in sets.lists.chosen().items() if g] == [L[1].path] and len(r["songs"]) == len({x["id"] for x in r["songs"]}) == 12
    with pytest.raises(ValueError):
        sets.sort_songs({"id": "/not/mine", "genre": "House"}, lambda: L)


def test_a_set_can_be_heard(songs=None):
    """Every row says how long the song is and where its drop starts, so the page can play it."""
    from arsis import setlist
    s = setlist.Song("/a.mp3", "A", length=200.0, parts=[{"label": "Intro", "start": 0}, {"label": "Drop", "start": 61.5}])
    assert setlist.brief(s)["length"] == 200.0 and setlist.brief(s)["drop"] == 61.5
    assert setlist.brief(setlist.Song("/b.mp3", "B", length=200.0))["drop"] == 80.0
