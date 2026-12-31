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
    g = lists.filed({p: "" for p in SONGS}, {})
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
    have = lambda: lists.every(lists.filed(tag, {}), {})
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
    his = {"Arsis": [], "House": SONGS[:4], "Friday": SONGS[8:12], "friday": SONGS[1:3]}
    assert lists.echoes(his, now()) == {"Arsis", "House", "friday"}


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


def test_a_damaged_file_is_put_aside_not_written_over(out):
    do(do="new", kind="mine", name="A", paths=SONGS[:3])
    f = out / "playlists.json"
    f.write_text(f.read_text()[:-20])
    bad = f.read_text()
    do(do="new", kind="mine", name="B")
    assert set(names("mine")) == {"B"} and [x.read_text() for x in out.glob("playlists.json.damaged-*")] == [bad] and workflow.DAMAGED
    workflow.DAMAGED.clear()
    f.write_text(json.dumps([{"id": "1", "name": 7, "paths": []}, {"id": "2", "name": "C", "paths": SONGS[:1]}]))
    assert set(names("mine")) == {"C"}


def test_his_words_stay_whole():
    for i, g in enumerate(["Party/Pop", "🎉🎉", "Dance", "Drum, Bass", "a|b"]):
        do(do="add", kind="genre", id="", name=g, paths=[SONGS[i]])
    assert names("genre") == {"Party/Pop": [SONGS[0]], "🎉🎉": [SONGS[1]], "Dance": [SONGS[2]], "Drum, Bass": [SONGS[3]], "a/b": [SONGS[4]]}
    s = setlist.Song("/x", "x", genre="🎉🎉", own=True, bpm=120, length=200, tags=setlist.tagid("🎉🎉") + " | dj songs")
    assert setlist.picked({"genres": ["🎉🎉"]}, [s]).pool == [s]


def test_changes_at_the_same_moment():
    import threading
    a = do(do="new", kind="mine", name="All")["id"]
    def add(p):
        with workflow.HIS:
            do(do="add", kind="mine", id=a, paths=[p])
    T = [threading.Thread(target=add, args=(p,)) for p in SONGS]
    [t.start() for t in T], [t.join() for t in T]
    assert sorted(names("mine")["All"]) == sorted(SONGS)


def test_our_own_folder_is_not_read_back(tmp_path):
    from arsis import rekordbox
    x = tmp_path / "x.xml"
    x.write_text('<DJ_PLAYLISTS><COLLECTION><TRACK TrackID="1" Location="file://localhost/a.mp3"/></COLLECTION><PLAYLISTS><NODE Type="0" Name="ROOT">'
                 '<NODE Type="0" Name="Arsis playlists"><NODE Type="0" Name="Genres"><NODE Type="1" Name="House" KeyType="0"><TRACK Key="1"/></NODE></NODE></NODE>'
                 '<NODE Type="0" Name="Mine"><NODE Type="1" Name="Friday" KeyType="0"><TRACK Key="1"/></NODE></NODE></NODE></PLAYLISTS></DJ_PLAYLISTS>')
    assert list(rekordbox.all_playlists(str(x))) == ["Friday"]


# ---------------------------------------------------------------------------- as files, for rekordbox's own Import Playlist

def tree():
    return lists.tree(now(), lambda p: p != "/m/gone.mp3")


def rows(f):
    b = open(f, "rb").read()
    assert not b.startswith(b"\xef\xbb\xbf") and b.endswith(b"\n") and b"\r" not in b
    L = b.decode("utf-8").splitlines()
    assert L[0] == "#EXTM3U" and all(x.startswith("#EXTINF:") for x in L[1::2]) and all(x.startswith("/") for x in L[2::2])
    return L[2::2]


def seen(L, there):
    lists.arrived(L, there)
    return {f"{x['part']}/{x['name']}": x["state"] for x in L}


def test_a_file_for_every_playlist(tmp_path):
    odd = {"AC/DC: live\\1": "AC DC live 1.m3u8", "..hidden": "hidden.m3u8", "Λαϊκά 🎉 <&>": "Λαϊκά 🎉 <&>.m3u8", "Fred again..": "Fred again.m3u8", "...": "Playlist.m3u8"}
    for n in odd:
        do(do="new", kind="mine", name=n, paths=[SONGS[3], SONGS[0]])
    do(do="new", kind="mine", name="Empty")
    d = str(tmp_path / "P")
    L = lists.files(tree(), d)
    assert {x["name"]: x["file"].split("/")[-1] for x in L} == odd and all(rows(x["file"]) == [SONGS[3], SONGS[0]] for x in L)
    assert sorted(f.name for f in (tmp_path / "P").iterdir()) == sorted([*odd.values(), ".arsis.json"])


def test_what_the_file_says_about_a_song(tmp_path):
    import unicodedata
    p = "/m/Beyoncé.mp3"
    t = {"folders": {"Sets": {"folders": {"A": {"tracks": [p, "/m/x.mp3"]}}}}}
    f = lists.files(t, str(tmp_path / "P"), {p: (201.6, "Beyoncé - Déjà\nVu", unicodedata.normalize("NFD", p))})[0]["file"]
    assert open(f, encoding="utf-8").read() == f"#EXTM3U\n#EXTINF:201,Beyoncé - Déjà Vu\n{unicodedata.normalize('NFD', p)}\n#EXTINF:-1,x\n/m/x.mp3\n"


def test_two_with_the_same_name(tmp_path):
    do(do="new", kind="mine", name="House", paths=SONGS[:2])
    do(do="add", kind="genre", id="", name="House", paths=SONGS[4:8])
    L = lists.files(tree(), str(tmp_path / "P"))
    assert [(x["part"], x["file"].split("/")[-1]) for x in L] == [("Genres", "House.m3u8"), ("My playlists", "House 2.m3u8")]
    # one of them arrived: the other is not an older one of it
    assert seen(L, [("House", SONGS[4:8])]) == {"Genres/House": "in", "My playlists/House": "no"}
    assert seen(L, [("House", SONGS[4:8]), ("House 2", SONGS[:2])]) == {"Genres/House": "in", "My playlists/House": "in"}
    assert lists.echoes({"House": SONGS[4:8], "House 2": SONGS[:2], "House 3": SONGS[9:]}, now()) == {"House", "House 2"}


def test_a_long_name_still_makes_a_file(tmp_path):
    a = do(do="new", kind="mine", name="🎉" * 80, paths=SONGS[:1])["id"]
    f = lists.files(tree(), str(tmp_path / "P"))[0]["file"].split("/")[-1]
    assert a and len(f.encode()) < 250 and set(f[:-5]) == {"🎉"}


def test_whether_rekordbox_has_it(tmp_path):
    do(do="add", kind="genre", id="", name="Déjà", paths=SONGS[:4])
    do(do="new", kind="mine", name="Friday", paths=SONGS[:4])
    L = lists.files(tree(), str(tmp_path / "P"))
    nfd = __import__("unicodedata").normalize("NFD", "déjà")
    assert seen(L, []) == {"Genres/Déjà": "no", "My playlists/Friday": "no"}
    assert seen(L, [(nfd, SONGS[3::-1]), ("friday", SONGS[3::-1])]) == {"Genres/Déjà": "in", "My playlists/Friday": "old"}      # the order counts in his own
    assert seen(L, [("Friday", SONGS[:3])])["My playlists/Friday"] == "old"                      # changed after it went in
    assert seen(L, [("Friday", SONGS[:3]), ("Friday", SONGS[:4])])["My playlists/Friday"] == "in"
    assert seen(L, [("Friday", SONGS[8:])])["My playlists/Friday"] == "no"                       # one of his own by that name


def test_only_our_files_are_touched(tmp_path):
    d = tmp_path / "P"
    d.mkdir()
    (d / "Friday.m3u8").write_text("his own")
    a = do(do="new", kind="mine", name="Friday", paths=SONGS[:3])["id"]
    f = lists.files(tree(), str(d))[0]["file"]
    assert f.endswith("Friday 2.m3u8") and lists.files(tree(), str(d))[0]["file"] == f            # the same name every time
    import os
    os.utime(f, (1, 1))
    lists.files(tree(), str(d))
    assert os.path.getmtime(f) == 1                                                              # nothing new: not written again
    do(do="add", kind="mine", id=a, paths=[SONGS[5]])
    lists.files(tree(), str(d))
    assert rows(f) == [*SONGS[:3], SONGS[5]]
    do(do="rename", kind="mine", id=a, name="Saturday")
    assert [x["file"].split("/")[-1] for x in lists.files(tree(), str(d))] == ["Saturday.m3u8"] and sorted(x.name for x in d.glob("*.m3u8")) == ["Friday.m3u8", "Saturday.m3u8"]
    do(do="delete", kind="mine", id=a)
    assert lists.files(tree(), str(d)) == [] and [x.name for x in d.glob("*.m3u8")] == ["Friday.m3u8"] and (d / "Friday.m3u8").read_text() == "his own"


def test_songs_that_are_gone(tmp_path):
    workflow._dump([{"id": "1", "name": "A", "paths": ["/m/gone.mp3", SONGS[1]]}, {"id": "2", "name": "B", "paths": ["/m/gone.mp3"]}], str(workflow.OUT) + "/playlists.json")
    L = lists.files(tree(), str(tmp_path / "P"))
    assert [x["name"] for x in L] == ["A"] and rows(L[0]["file"]) == [SONGS[1]]


def test_a_damaged_list_of_our_files(tmp_path):
    do(do="new", kind="mine", name="A", paths=SONGS[:1])
    d = tmp_path / "P"
    lists.files(tree(), str(d))
    for bad in ("{", '{"a": 1}', '["../../x", 3]', "null"):
        (d / ".arsis.json").write_text(bad)
        assert rows(lists.files(tree(), str(d))[0]["file"]) == SONGS[:1]
