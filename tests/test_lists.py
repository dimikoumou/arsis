"""His playlists: genres, his own and sets, in the app and in one folder for rekordbox."""
import json

import pytest

from arsis import lists, setlist, workflow

SONGS = [f"/m/{i}.mp3" for i in range(12)]


@pytest.fixture(autouse=True)
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(workflow, "OUT", str(tmp_path))
    return tmp_path


def now():
    g = lists.genre_of({p: "" for p in SONGS}, {})
    return lists.every(g, {p: 120 + i for i, p in enumerate(SONGS)})


def do(**d):
    return lists.do(d, now(), set(SONGS))


def names(kind):
    return {x["name"]: x["paths"] for x in now() if x["kind"] == kind}


def test_own_playlists():
    a = do(do="new", kind="mine", name=" Boat  party ", paths=SONGS[:3] + ["/not/mine"])["id"]
    assert names("mine") == {"Boat party": SONGS[:3]}
    do(do="add", kind="mine", id=a, paths=[SONGS[1], SONGS[5]])
    do(do="move", kind="mine", id=a, paths=[SONGS[5]], to=SONGS[0])
    assert names("mine")["Boat party"] == [SONGS[5], *SONGS[:3]]
    do(do="move", kind="mine", id=a, paths=[SONGS[5]], to="")
    do(do="remove", kind="mine", id=a, paths=[SONGS[1]])
    assert names("mine")["Boat party"] == [SONGS[0], SONGS[2], SONGS[5]]
    b = do(do="new", kind="mine", name="boat party")["id"]
    assert set(names("mine")) == {"Boat party", "boat party 2"}
    with pytest.raises(ValueError):
        do(do="rename", kind="mine", id=b, name="Boat Party")
    do(do="rename", kind="mine", id=b, name="Λαϊκά <&>")
    do(do="delete", kind="mine", id=a)
    assert set(names("mine")) == {"Λαϊκά <&>"}
    with pytest.raises(ValueError):
        do(do="add", kind="mine", id=a, paths=SONGS[:1])


def test_every_genre_is_a_playlist():
    do(do="add", kind="genre", id="", name="House", paths=SONGS[:4])
    do(do="add", kind="genre", id="house", paths=[SONGS[4]])
    do(do="add", kind="genre", id="", name="Late night", paths=SONGS[6:8])
    assert names("genre") == {"House": SONGS[:5], "Late night": SONGS[6:8]}
    do(do="add", kind="genre", id="late night", paths=[SONGS[0]])                    # one genre per song
    assert names("genre") == {"House": SONGS[1:5], "Late night": [SONGS[0], *SONGS[6:8]]}
    do(do="rename", kind="genre", id="late night", name="house")
    assert names("genre") == {"House": [*SONGS[:5], *SONGS[6:8]]}
    do(do="delete", kind="genre", id="house")
    assert names("genre") == {}


def test_a_genre_from_rekordbox_can_be_taken_off():
    tag = {p: "House; Disco" for p in SONGS}
    have = lambda: lists.every(lists.genre_of(tag, {}), {})
    assert [x["name"] for x in have()] == ["House"]
    lists.do({"do": "remove", "kind": "genre", "id": "house", "paths": SONGS[:2]}, have(), set(SONGS))
    assert set(have()[0]["paths"]) == set(SONGS[2:])


def test_the_sorting_of_1_11_is_kept(out):
    (out / "genres.json").write_text(json.dumps({"songs": {SONGS[0]: "House"}, "tags": False}))
    assert names("genre") == {"House": [SONGS[0]]}
    do(do="add", kind="genre", id="house", paths=[SONGS[1]])
    assert names("genre") == {"House": SONGS[:2]} and lists.genres()["tags"] is False
    (out / "genres.json").write_text(json.dumps({"abc123": {"House": .5}}))              # another program's file by that name
    (out / "my_genres.json").unlink()
    assert lists.chosen() == {}


def test_the_folder_for_rekordbox():
    do(do="new", kind="mine", name="Empty")
    do(do="new", kind="mine", name="House", paths=SONGS[:2])
    do(do="add", kind="genre", id="", name="House", paths=SONGS[:4])
    workflow._dump([{"name": "Friday", "paths": SONGS[:3]}, {"name": "friday", "paths": SONGS[1:3]}], str(workflow.OUT) + "/sets.json")
    t = lists.tree(now(), lambda p: p != SONGS[0])
    assert {k: {n: v["tracks"] for n, v in f["folders"].items()} for k, f in t["folders"].items()} == {
        "Genres": {"House": SONGS[1:4]}, "My playlists": {"House": [SONGS[1]]}, "Sets": {"Friday": SONGS[1:3], "friday 2": SONGS[1:3]}}
    assert lists.sign(t) != lists.sign(lists.tree(now(), lambda p: True)) and lists.tree([], lambda p: True) is None
    assert {"house", "friday", "arsis"} <= lists.names()


def test_an_energy_line_he_drew():
    assert setlist.line([0, .5, 2]) == [0, .5, 1] and setlist.line([1]) is None and setlist.line(["a", 1]) is None and setlist.line([float("nan"), 1]) is None
    w = setlist.picked({"curve": [.1, .9, .1], "shapeName": "Peak"}, [])
    assert w.curve == [.1, .9, .1] and w.shape == "Peak"
    from arsis import sets
    r = sets.shape({"name": "Two peaks", "curve": [.1, .9, .2, .9]})
    r = sets.shape({"name": "two  peaks", "curve": [.1, .9]})
    own = [x for x in r["shapes"] if x.get("own")]
    assert len(own) == 1 and own[0]["curve"] == [.1, .9]
    assert not [x for x in sets.shape({"id": own[0]["id"]})["shapes"] if x.get("own")]
    with pytest.raises(ValueError):
        sets.shape({"name": " ", "curve": [.1, .9]})
