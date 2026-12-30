"""Serato, checked against real fields from Serato itself (tests/serato, MIT, Jan Holthuis) and an independent tag reader."""
import base64
import glob
import os
import struct
import subprocess

import pytest

from arsis import rbdb, serato as S

D = os.path.join(os.path.dirname(__file__), "serato")
CUES = [{"num": 0, "ms": 26, "rgb": (204, 0, 0), "name": "Intro"}, {"num": 2, "ms": 30976, "rgb": (0, 204, 0), "name": "Drop é"}, {"num": 7, "ms": 201000, "rgb": (1, 2, 3), "name": "Outro"}]


def real(name):
    return {os.path.basename(f).split(".octet")[0]: open(f, "rb").read() for f in glob.glob(os.path.join(D, name, "*"))}


def test_reads_what_serato_wrote():
    c = S.cues(real("hotcues-with-names")[S.M2])
    assert c and all(x["name"] for x in c)
    p = {x["num"]: x["ms"] for x in S.cues(real("hotcue-positions-00m00s0-03m38s4-01m00s0-00m00s1-00m01s0")[S.M2])}
    assert p[0] == 0 and abs(p[1] - 218400) < 300 and abs(p[2] - 60000) < 300
    g = S.grid(real("analyzed")[S.GRID])
    assert g[0][1] == 115.0 and 0 < g[0][0] < 1


@pytest.mark.parametrize("name", sorted(os.listdir(D)))
def test_the_same_cues_give_the_same_bytes(name):
    f = real(name)
    c = S.cues(f[S.M2])
    assert S.entries(S.with_cues(f[S.M2], c)) == S.entries(f[S.M2]), "loops, flips and colours must survive"
    if S.M1 in f:
        assert S.with_cues_old(f[S.M1], c, False) == f[S.M1], "the older field, byte for byte"


def test_the_older_field_in_an_m4a():
    M = os.path.join(os.path.dirname(__file__), "serato-m4a")
    for n in os.listdir(M):
        f = {os.path.basename(x).split(".octet")[0]: open(x, "rb").read() for x in glob.glob(os.path.join(M, n, "*"))}
        assert S.with_cues_old(f[S.M1], S.cues(f[S.M2]), True) == f[S.M1]


def sound(ext, tmp_path):
    p = str(tmp_path / f"a song é{ext}")
    codec = {".mp3": ["-c:a", "libmp3lame", "-write_id3v2", "1", "-id3v2_version", "4"], ".aiff": ["-write_id3v2", "1"], ".flac": [], ".m4a": ["-c:a", "aac"]}[ext]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:duration=3", "-metadata", "title=Tëst", *codec, p], check=True)
    return p


def pcm(p):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "md5", "-"], capture_output=True, text=True, check=True).stdout


@pytest.mark.parametrize("ext", [".mp3", ".aiff", ".flac", ".m4a"])
def test_writes_into_a_song_and_puts_it_back(ext, tmp_path):
    mutagen = pytest.importorskip("mutagen")
    p = sound(ext, tmp_path)
    os.chmod(p, 0o640)
    was, before = pcm(p), open(p, "rb").read()
    old = S.write(p, CUES)
    assert S._one(p)["cues"] == CUES
    assert pcm(p) == was, "the sound is the same"
    assert os.stat(p).st_mode & 0o777 == 0o640 and len(os.listdir(tmp_path)) == 1
    m = mutagen.File(p)
    title = {".mp3": "TIT2", ".aiff": "TIT2", ".flac": "title", ".m4a": "\xa9nam"}[ext]
    assert "Tëst" in str(m[title])
    if ext in (".mp3", ".aiff"):
        assert S.cues(m["GEOB:Serato Markers2"].data) == CUES
    S.write(p, CUES[:1])
    S.write(p, CUES)
    assert S._one(p)["cues"] == CUES and pcm(p) == was
    if ext == ".m4a":
        one = S.fields(p)[S.M1]
        assert struct.unpack(">I", one[6:10])[0] == 26 and one[6 + 19:6 + 23] == b"\xff" * 4
    S._swap(p, old, lambda g: S.M2 not in g)
    assert S.fields(p) == {} and pcm(p) == was
    if ext == ".flac":
        assert open(p, "rb").read()[-1000:] == before[-1000:]


def test_real_serato_file_keeps_everything_else(tmp_path):
    from mutagen.id3 import GEOB, ID3
    p, f = sound(".mp3", tmp_path), real("saved-loops")
    t = ID3(p)
    for k, v in f.items():
        t.add(GEOB(encoding=0, mime="application/octet-stream", filename="", desc=k, data=v))
    t.save(v2_version=3 if struct.pack("=H", 1)[0] else 4)
    S.write(p, CUES)
    g = {x.desc: x.data for x in ID3(p).getall("GEOB")}
    assert {k: v for k, v in g.items() if k not in (S.M1, S.M2)} == {k: v for k, v in f.items() if k not in (S.M1, S.M2)}
    assert [e for e in S.entries(g[S.M2]) if e[0] != "CUE"] == [e for e in S.entries(f[S.M2]) if e[0] != "CUE"]


def test_odd_files_are_left_alone(tmp_path):
    p = tmp_path / "x.mp3"
    p.write_bytes(b"\xff\xfb" + b"\0" * 5000)
    with pytest.raises(S.Cannot):
        S.write(str(p), CUES)
    assert p.read_bytes() == b"\xff\xfb" + b"\0" * 5000
    w = tmp_path / "x.wav"
    w.write_bytes(b"RIFF")
    with pytest.raises(S.Cannot):
        S.write(str(w), CUES)


def field(k, v):
    return k.encode() + struct.pack(">I", len(v)) + v


def test_library_crates_and_undo(tmp_path, monkeypatch):
    home = tmp_path / "home"
    d = home / "Music" / "_Serato_" / "Subcrates"
    d.mkdir(parents=True)
    p = sound(".mp3", tmp_path)
    from mutagen.id3 import GEOB, ID3
    t = ID3(p)
    grid = b"\x01\0" + struct.pack(">I", 1) + struct.pack(">ff", .5 + S.late(p), 120.0) + b"\0"
    t.add(GEOB(encoding=0, mime="application/octet-stream", filename="", desc=S.GRID, data=grid))
    t.save()
    u = lambda s: s.encode("utf-16-be")
    db = field("vrsn", u("2.0/Serato Scratch LIVE Database")) + field("otrk", field("pfil", u(p.lstrip("/"))) + field("tsng", u("Tëst")) + field("tkey", u("Am")) + field("tsmp", u("44.1k")))
    (home / "Music" / "_Serato_" / "database V2").write_bytes(db)
    (d / "House%%Deep.crate").write_bytes(field("vrsn", u("1.0")) + field("otrk", field("ptrk", u(p.lstrip("/")))))
    monkeypatch.setattr(S, "HOME", str(home))
    out = str(tmp_path / "s" / "lib.xml")
    assert S.refresh(out, [])["tracks"] == 1
    from arsis.rekordbox import all_playlists, norm_path, read_tracks
    rb = read_tracks(out)[norm_path(p)]
    assert abs(rb.grid.downbeat - .5) < .002 and rb.grid.bpm == 120 and rb.tonality == "Am" and not rb.grid_problem
    assert any("Deep" in k for k in all_playlists(out))
    # Arsis.xml with one cue on the beat, into the song, and back out again
    import xml.etree.ElementTree as ET
    x = ET.parse(out)
    e = next(x.getroot().iter("TRACK"))
    ET.SubElement(e, "POSITION_MARK", Name="Drop", Type="0", Start="0.500", Num="1", Red="40", Green="226", Blue="20")
    x.write(str(tmp_path / "Arsis.xml"))
    keep = str(tmp_path / "keep")
    said = S.send(str(tmp_path / "Arsis.xml"), {rbdb._path(e.get("Location"))}, keep)
    assert said == {"done": 1, "same": 0, "left": []}
    S.refresh(out, [])
    m = read_tracks(out)[norm_path(p)].marks
    assert [(a["Name"], a["Num"]) for a in m] == [("Drop", "1")] and abs(float(m[0]["Start"]) - .5) < .0011
    assert S.send(str(tmp_path / "Arsis.xml"), {p}, keep)["same"] == 1
    assert S.put_back(keep)["done"] == 1 and S._one(p)["cues"] == []


def test_from_a_serato_library_to_pads_in_the_songs(tmp_path, monkeypatch, info):
    """The whole way: read, listen, send, see them as sent without listening again, and undo."""
    from mutagen.id3 import GEOB, ID3
    from arsis import config, workflow as W
    home, dj = tmp_path / "home", tmp_path / "DJ"
    (home / "Music" / "_Serato_").mkdir(parents=True)
    dj.mkdir()
    song, p = info["Synth Main"], str(dj / "a.mp3")
    bpm, first = song["bpm"], song["inizio"]
    __import__("shutil").copy(song["path"], p)
    t = ID3(p)
    t.add(GEOB(encoding=0, mime="application/octet-stream", filename="", desc=S.GRID, data=b"\x01\0" + struct.pack(">I", 1) + struct.pack(">ff", first + S.late(p), bpm) + b"\0"))
    beat = 60000 / bpm
    mine = {"num": 7, "ms": round(1000 * (first + S.late(p)) + 9 * beat), "rgb": (10, 20, 30), "name": "mine"}
    t.add(GEOB(encoding=0, mime="application/octet-stream", filename="", desc=S.M2, data=S.with_cues(None, [mine])))
    t.save()
    was = pcm(p)
    cfg = tmp_path / "settings.toml"
    cfg.write_text(f'[library]\nfolders = ["{dj}"]\n')
    monkeypatch.setattr(S, "HOME", str(home))
    monkeypatch.setattr(S, "running", lambda: False)
    for k, v in {"PREFS": "prefs.json", "SLIVE": "s.xml", "BACKUPS": "backups"}.items():
        monkeypatch.setattr(W, k, str(tmp_path / v))
    out = str(tmp_path / "out")
    W._dump({"xml": W.SLIVE}, W.PREFS)
    S.refresh(W.SLIVE, [str(dj)])
    try:
        s = W.run(out_dir=out, config_path=str(cfg))
        assert len(s["done"]) + len(s["flagged"]) == 1, s
        assert S.cues(S.fields(p)[S.M2]) == [mine], "a run writes nothing into the songs"
        r = W.into_serato(out, str(cfg))
        assert r["done"] == 1 and not r["left"], r
        c = S.cues(S.fields(p)[S.M2])
        assert len(c) > 2 and mine in c and pcm(p) == was
        for x in c:
            off = (x["ms"] - 1000 * (first + S.late(p))) / beat
            assert abs(off - round(off)) * beat < 2, "on Serato's own grid"
        s = W.run(out_dir=out, config_path=str(cfg))
        assert s["unchanged"] == 1 and not s["done"], "sent, and not heard again"
        assert W.into_serato(out, str(cfg))["done"] == 0
        assert W.into_serato(out, str(cfg), undo=True)["done"] == 1
        assert S.cues(S.fields(p)[S.M2]) == [mine]
    finally:
        config.load(None)


def test_crates_only_touches_its_own(tmp_path, monkeypatch):
    d = tmp_path / "home" / "Music" / "_Serato_" / "Subcrates"
    d.mkdir(parents=True)
    (d / "Mine.crate").write_bytes(b"x")
    (d / "Arsis playlists%%Old.crate").write_bytes(b"x")
    monkeypatch.setattr(S, "HOME", str(tmp_path / "home"))
    x = tmp_path / "a.xml"
    x.write_text('''<DJ_PLAYLISTS><COLLECTION><TRACK TrackID="1" Location="file://localhost/M/%C3%A9.mp3"/></COLLECTION><PLAYLISTS><NODE Type="0" Name="ROOT">
      <NODE Type="0" Name="Arsis playlists"><NODE Type="0" Name="Sets"><NODE Type="1" Name="Fri/day"><TRACK Key="1"/></NODE></NODE></NODE></NODE></PLAYLISTS></DJ_PLAYLISTS>''')
    assert S.send_crates(str(x)) == 1
    assert sorted(os.listdir(d)) == ["Arsis playlists%%Sets%%Fri-day.crate", "Arsis playlists%%Sets.crate", "Arsis playlists.crate", "Mine.crate"]
    b = dict(S._tree((d / "Arsis playlists%%Sets%%Fri-day.crate").read_bytes()))
    assert S._txt(dict(S._tree(b["otrk"]))["ptrk"]) == "M/é.mp3"


def _sent(tmp_path, n=2):
    P = []
    for i in range(n):
        d = tmp_path / str(i)
        d.mkdir()
        P.append(sound(".mp3", d))
    x = tmp_path / "Arsis.xml"
    x.write_text("<DJ_PLAYLISTS><COLLECTION>" + "".join(f'<TRACK TrackID="{i}" Location="{rbdb._location(p)}"><POSITION_MARK Name="Drop" Type="0" Start="1.0" Num="3" Red="1" Green="2" Blue="3"/></TRACK>' for i, p in enumerate(P)) + "</COLLECTION></DJ_PLAYLISTS>", encoding="utf-8")
    keep = str(tmp_path / "keep")
    assert S.send(str(x), set(P), keep)["done"] == n
    return P, keep


def test_undo_waits_for_a_file_that_is_away_and_happens_once(tmp_path):
    P, keep = _sent(tmp_path)
    os.rename(P[0], P[0] + ".away")
    r = S.put_back(keep)
    assert r["done"] == 1 and len(r["left"]) == 1
    os.rename(P[0] + ".away", P[0])
    with open(glob.glob(os.path.join(keep, "serato *.jsonl"))[0], "a") as f:
        f.write('{"path": "/cut o')
    assert S.put_back(keep) == {"done": 1, "left": []}
    assert not S._one(P[0])["cues"] and not S._one(P[1])["cues"]
    assert S.put_back(keep)["done"] == 0


def test_undo_keeps_what_he_added_since(tmp_path):
    P, keep = _sent(tmp_path, 1)
    m2 = S.fields(P[0])[S.M2]
    his = {"num": 5, "ms": 777, "rgb": (9, 9, 9), "name": "mine"}
    S._swap(P[0], {S.M2: S.with_cues(m2, S.cues(m2) + [his])}, lambda g: True)
    assert S.put_back(keep)["done"] == 1 and S._one(P[0])["cues"] == [his]


def test_links(tmp_path):
    p = sound(".mp3", tmp_path)
    os.symlink(p, tmp_path / "l.mp3")
    S.write(str(tmp_path / "l.mp3"), CUES)
    assert os.path.islink(tmp_path / "l.mp3") and S._one(p)["cues"] == CUES
    os.link(p, tmp_path / "h.mp3")
    with pytest.raises(S.Cannot):
        S.write(p, CUES[:1])


def test_a_field_written_in_utf16_is_found_not_doubled(tmp_path):
    from mutagen.id3 import GEOB, ID3
    p = sound(".mp3", tmp_path)
    t = ID3(p)
    t.add(GEOB(encoding=1, mime="application/octet-stream", filename="", desc=S.M2, data=real("saved-loops")[S.M2]))
    t.save()
    assert S.fields(p)[S.M2] == real("saved-loops")[S.M2]
    S.write(p, CUES)
    g = [x for x in ID3(p).getall("GEOB") if x.desc == S.M2]
    assert len(g) == 1 and [e for e in S.entries(g[0].data) if e[0] == "LOOP"]


def test_a_broken_aiff_is_left_alone(tmp_path):
    p = sound(".aiff", tmp_path)
    d = open(p, "rb").read()
    bad = d[:12] + b"NAME" + struct.pack(">I", 3) + b"abc" + d[12:]
    open(p, "wb").write(b"FORM" + struct.pack(">I", len(bad) - 8) + bad[8:])
    with pytest.raises(S.Cannot):
        S.write(p, CUES)
