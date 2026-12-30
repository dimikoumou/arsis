"""Reading rekordbox's library directly. The library here is made by the test, locked the way rekordbox locks it."""
import os
import sqlite3
import struct

import pytest

from arsis import rbdb, rekordbox

sqlcipher3 = pytest.importorskip("sqlcipher3")
C = "ID text, rb_local_deleted int default 0"
TABLES = {
    "djmdContent": C + ", FolderPath, Title, ArtistID, AlbumID, GenreID, KeyID, LabelID, RemixerID, ComposerID, BPM int, Length int, FileType int, "
                       "FileSize int, Rating int, ReleaseYear int, StockDate, ColorID, DJPlayCount, BitRate int, SampleRate int, DiscNo int, TrackNo int, "
                       "Commnt, Subtitle, AnalysisDataPath",
    "djmdArtist": C + ", Name", "djmdAlbum": C + ", Name", "djmdGenre": C + ", Name", "djmdLabel": C + ", Name", "djmdKey": C + ", ScaleName",
    "djmdCue": C + ", ContentID, InMsec int, OutMsec int, Kind int, Comment, ColorTableIndex int",
    "djmdPlaylist": C + ", Seq int, Name, Attribute int, ParentID", "djmdSongPlaylist": C + ", PlaylistID, ContentID, TrackNo int"}


def part(name, head, body):
    return name + struct.pack(">2I", 12 + len(head), 12 + len(head) + len(body)) + head + body


def analysis(path, beats, pads=()):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    top = b"PMAI" + struct.pack(">6I", 28, 0, 0, 0, 0, 0)
    grid = part(b"PQTZ", struct.pack(">3I", 0, 0x80000, len(beats)), b"".join(struct.pack(">HHI", *b) for b in beats))
    open(path, "wb").write(top + grid)
    cues = b""
    for hot, ms, name, rgb in pads:
        t = (name + "\0").encode("utf-16-be")
        size = 48 + len(t)
        cues += b"PCP2" + struct.pack(">3I", 16, size, hot) + b"\1\0\0\0" + struct.pack(">2I", ms, 0xFFFFFFFF) + bytes(12) + struct.pack(">I", len(t)) + t + bytes([1, *rgb])
    open(path[:-3] + "EXT", "wb").write(top + part(b"PCO2", struct.pack(">I2H", 1, len(pads), 0), cues))


def steady(bpm100, first, n):
    return [(i % 4 + 1, bpm100, round(first + i * 6e6 / bpm100)) for i in range(n)]


@pytest.fixture
def lib(tmp_path):
    p = str(tmp_path / "master.db")
    d = sqlcipher3.connect(p)
    d.execute(f"PRAGMA key='{rbdb.PASS.decode()}'")
    d.execute("PRAGMA journal_mode=WAL")
    d.execute("PRAGMA wal_autocheckpoint=0")
    for t, cols in TABLES.items():
        d.execute(f"create table {t} ({cols})")
    add(d, "djmdArtist", ID="1", Name="Tom & Jo")
    add(d, "djmdKey", ID="k", ScaleName="Fm")
    add(d, "djmdContent", ID="10", FolderPath="/Users/x/Música/A (Mix) #1.mp3", Title="A", ArtistID="1", KeyID="k", BPM=12800, Length=200, FileType=1,
        Rating=3, ColorID="2", StockDate="2026-12-01", AnalysisDataPath="/PIONEER/USBANLZ/a/ANLZ0000.DAT", Commnt="mine")
    add(d, "djmdContent", ID="11", FolderPath="tidal:tracks:5", Title="Streamed")
    add(d, "djmdContent", ID="12", FolderPath="/Users/x/gone.mp3", Title="Deleted", rb_local_deleted=1)
    add(d, "djmdContent", ID="13", FolderPath="/Users/x/new.wav", Title="Not analysed", FileType=11)
    for kind, ms, end, name in ((0, 500, -1, "mem"), (1, 25, -1, "Start"), (5, 30025, -1, "Drop"), (6, 60025, 62025, "Loop"), (10, 5, -1, "bank two")):
        add(d, "djmdCue", ID=f"c{kind}", ContentID="10", InMsec=ms, OutMsec=end, Kind=kind, Comment=name)
    add(d, "djmdPlaylist", ID="f", Seq=1, Name="Folder", Attribute=1, ParentID="root")
    add(d, "djmdPlaylist", ID="p", Seq=1, Name="Warm up", Attribute=0, ParentID="f")
    add(d, "djmdPlaylist", ID="s", Seq=2, Name="Smart", Attribute=4, ParentID="root")
    for i, x in enumerate(("13", "10", "11")):
        add(d, "djmdSongPlaylist", ID=f"q{i}", PlaylistID="p", ContentID=x, TrackNo=i)
    d.commit()
    analysis(str(tmp_path / "share/PIONEER/USBANLZ/a/ANLZ0000.DAT"), steady(12800, 25, 400), [(1, 25, "Start", (255, 55, 111)), (4, 30025, "Drop", (230, 40, 40))])
    yield p, d, tmp_path
    d.close()


def add(d, t, **k):
    d.execute(f"insert into {t} ({','.join(k)}) values ({','.join('?' * len(k))})", list(k.values()))


def read(lib):
    out = str(lib[2] / "o.xml")
    said = rbdb.to_xml(lib[0], out)
    return said, rekordbox.read_tracks(out), out


def test_reads_changes_that_are_still_in_the_side_file(lib):
    assert os.path.getsize(lib[0] + "-wal") > 0          # rekordbox is open: nothing was folded in yet
    said, T, _ = read(lib)
    assert said["tracks"] == 2 and said["cues"] == 4 and said["no_grid"] == 1
    assert set(T) == {"/Users/x/Música/A (Mix) #1.mp3", "/Users/x/new.wav"}      # no streamed, no deleted


def test_after_rekordbox_closed(lib):
    lib[1].execute("PRAGMA wal_checkpoint(TRUNCATE)")
    assert read(lib)[0]["tracks"] == 2


def test_an_unfinished_change_does_not_count(lib):
    lib[1].execute("PRAGMA wal_checkpoint(TRUNCATE)")
    add(lib[1], "djmdContent", ID="14", FolderPath="/Users/x/late.mp3", Title="Late")
    lib[1].commit()
    assert read(lib)[0]["tracks"] == 3
    w = lib[0] + "-wal"
    d = open(w, "rb").read()
    open(w, "wb").write(d[:-100])                        # cut off in the middle of the last page
    assert read(lib)[0]["tracks"] == 2


def test_tags_grid_and_cues(lib):
    t = read(lib)[1]["/Users/x/Música/A (Mix) #1.mp3"]
    assert (t.attrs["Artist"], t.tonality, t.attrs["Rating"], t.attrs["Colour"], t.comments) == ("Tom & Jo", "Fm", "153", "0xFF0000", "mine")
    assert t.grid.bpm == 128 and t.grid.first_beat == 0.025 and not t.grid_problem and len(t.tempos) == 1
    m = {x["Name"]: x for x in t.marks}
    assert "bank two" not in m and m["mem"]["Num"] == "-1"
    assert (m["Start"]["Num"], m["Start"]["Red"], m["Drop"]["Num"], m["Drop"]["Blue"]) == ("0", "255", "3", "40")
    assert (m["Loop"]["Type"], m["Loop"]["End"], m["Loop"]["Num"]) == ("4", "62.025", "4")


def test_playlists_keep_their_order_and_folder(lib):
    out = read(lib)[2]
    assert rekordbox.all_playlists(out) == {"Warm up": ["/Users/x/new.wav", "/Users/x/Música/A (Mix) #1.mp3"]}


def test_a_tempo_change_is_seen(lib):
    b = steady(12800, 25, 64)
    analysis(str(lib[2] / "share/PIONEER/USBANLZ/a/ANLZ0000.DAT"), b + [(i % 4 + 1, 13000, round(b[-1][2] + 468.75 + i * 6e6 / 13000)) for i in range(64)])
    assert "tempo change" in read(lib)[1]["/Users/x/Música/A (Mix) #1.mp3"].grid_problem


def test_never_writes_next_to_the_library(lib):
    look = lambda: {f: (os.stat(os.path.join(r, f)).st_mtime_ns, os.path.getsize(os.path.join(r, f))) for r, _, F in os.walk(lib[2]) for f in F if not f.startswith("o.xml")}
    a = look()
    read(lib)
    assert look() == a


def test_refuses_what_it_does_not_know(tmp_path):
    p = tmp_path / "master.db"
    p.write_bytes(os.urandom(4096 * 3))
    with pytest.raises(rbdb.Unreadable, match="locks its library"):
        rbdb.to_xml(str(p), str(tmp_path / "o.xml"))
    p.unlink()
    d = sqlite3.connect(p)
    d.execute("create table x (a)")
    d.commit()
    d.close()
    with pytest.raises(rbdb.Unreadable, match="rekordbox 6 or 7"):
        rbdb.to_xml(str(p), str(tmp_path / "o.xml"))


def test_reads_again_only_after_a_change(lib, monkeypatch):
    monkeypatch.setattr(rbdb, "library", lambda: lib[0])
    out = str(lib[2] / "r.xml")
    assert rbdb.refresh(out) and not rbdb.refresh(out)
    lib[1].execute("update djmdContent set Title='B' where ID='10'")
    lib[1].commit()
    assert rbdb.refresh(out)


# ---- found by a reviewer in 2.0: each of these could have cost somebody his cues

def test_one_odd_letter_hides_nothing(lib):
    lib[1].execute("update djmdCue set Comment = cast(x'ff41' as text) where ID = 'c5'")
    lib[1].commit()
    assert read(lib)[0]["cues"] == 4


def test_a_library_with_other_cue_columns_is_refused(lib):
    lib[1].execute("alter table djmdCue drop column rb_local_deleted")
    lib[1].commit()
    with pytest.raises(rbdb.Unreadable):
        read(lib)


def test_second_bank_is_named(lib):
    _, _, out = read(lib)
    assert rbdb.more_pads(out) == {"/Users/x/Música/A (Mix) #1.mp3": 1}


def test_a_colour_that_cant_be_read_once_stays(lib):
    a = read(lib)[1]["/Users/x/Música/A (Mix) #1.mp3"].marks
    os.remove(lib[2] / "share/PIONEER/USBANLZ/a/ANLZ0000.EXT")
    assert read(lib)[1]["/Users/x/Música/A (Mix) #1.mp3"].marks == a


def test_coming_from_an_export_changes_nothing(lib):
    """rekordbox rounds and colours a little differently in its export: a finished song must not look changed."""
    import re
    _, T, out = read(lib)
    export = str(lib[2] / "export.xml")
    x = open(out, encoding="utf-8").read().replace('Start="30.025"', 'Start="30.026"').replace('Red="255"', 'Red="254"')
    x = re.sub(r'Inizio="0.025"', 'Inizio="0.026"', x)
    open(export, "w", encoding="utf-8").write(x)
    p = "/Users/x/Música/A (Mix) #1.mp3"
    old = rekordbox.read_tracks(export)[p]
    assert rbdb.adopt(export, out) == 1
    new = read(lib)[1][p]
    assert (new.marks, new.tempos) == (old.marks, old.tempos)
    lib[1].execute("update djmdCue set InMsec = 31000 where ID = 'c5'")          # and a real change is one
    lib[1].commit()
    assert any(m["Start"] == "31.000" for m in read(lib)[1][p].marks)


def test_the_colour_kept_in_the_library_wins(lib):
    """On a real Mac the analysis files hold no colours: only the library does, as a number (seen 30 Dec 2026)."""
    os.remove(lib[2] / "share/PIONEER/USBANLZ/a/ANLZ0000.EXT")
    lib[1].execute("update djmdCue set ColorTableIndex = 38 where ID = 'c5'")
    lib[1].commit()
    m = {x["Name"]: x for x in read(lib)[1]["/Users/x/Música/A (Mix) #1.mp3"].marks}
    assert (m["Drop"]["Red"], m["Drop"]["Green"], m["Drop"]["Blue"]) == ("224", "100", "27") and "Red" not in m["Start"]
    assert len(rbdb.PALETTE) == 62 and rbdb.PALETTE[42] == (255, 55, 111)
