"""What the review before the first release found."""
import os

from arsis import licence as L
from arsis import library, rekordbox, server, workflow
from arsis.rekordbox import read_tracks

from tests.test_own_cues import mark

TWO = ["Synth Main", "Synth Odd Phrases"]


def test_an_export_older_than_rekordbox_is_called_old(tmp_path, monkeypatch):
    x, db = tmp_path / "e.xml", tmp_path / "master.db"
    x.write_text("x")
    monkeypatch.setattr(workflow, "RB_DB", str(db))
    t = os.path.getmtime(x)
    assert workflow.xml_freshness(str(x), [], t - 5) == []
    assert "already used" in workflow.xml_freshness(str(x), [], t + 5)[0]     # rekordbox's own date isn't known
    db.write_text("x")
    os.utime(db, (t + 30, t + 30))                                             # the export itself touches it
    assert workflow.xml_freshness(str(x), [], t + 5) == []
    (tmp_path / "master.db-wal").write_text("x")
    os.utime(tmp_path / "master.db-wal", (t + 600, t + 600))
    assert "has changed" in workflow.xml_freshness(str(x), [], t + 5)[0]


def test_our_memory_cues_never_sit_on_his(env, info):
    xml = env.xml(info, include=TWO[:1])
    env.run(xml)
    ours = [m for m in next(iter(read_tracks(os.path.join(env.out, "Arsis.xml")).values())).marks if m["Num"] == "-1"]
    at = ours[len(ours) // 2]["Start"]
    import shutil
    shutil.rmtree(env.out)
    for quick in (False, True):
        env.run(env.xml(info, include=TWO[:1], user_marks={TWO[0]: [mark(-1, float(at), "MY NOTE")] + ([mark(6, 9.0, "x")] if quick else [])}))
        m = [m for m in next(iter(read_tracks(os.path.join(env.out, "Arsis.xml")).values())).marks
             if m["Num"] == "-1" and abs(float(m["Start"]) - float(at)) < .05]
        assert [x["Name"] for x in m] == ["MY NOTE"]


def test_songs_waiting_for_import_stay_in_the_file(env, info):
    xml = env.xml(info, include=TWO, playlists={"A": TWO[:1], "B": TWO[1:]})
    env.run(xml, playlist="A")
    env.run(xml, playlist="B")
    assert len(env.tracks()) == 2
    seen = []
    s = env.run(xml, all_tracks=True, progress=lambda e: seen.append(e.get("state")), stop=lambda: bool(seen[1:]))
    assert s["stopped"] and len(env.tracks()) == 2


def test_playlists_are_read_in_one_go(env, info):
    xml = env.xml(info, include=TWO, playlists={"A": TWO[:1], "Both": TWO})
    assert rekordbox.all_playlists(xml) == {n: rekordbox.playlist_paths(xml, n) for n in ("A", "Both")}


def test_a_lost_answer_costs_no_try_and_a_quiet_mac_locks_nobody_out(tmp_path, monkeypatch):
    monkeypatch.setenv("ARSIS_CUSTOMER", "1")
    monkeypatch.setattr(L, "DATA", str(tmp_path))
    monkeypatch.setitem(L.SHOP, "gumroad_product_id", "p")
    monkeypatch.setattr(L, "_hardware", lambda: "mac-1")

    def post(d):
        if d["increment_uses_count"] == "true":
            raise L.Refused("Couldn’t reach the shop.")
        return {"success": True, "uses": 2, "purchase": {}}
    monkeypatch.setattr(L, "_post", post)
    assert L.activate("K")["licensed"]
    monkeypatch.setattr(L, "_hardware", lambda: "")
    assert L.licensed()


def test_a_big_library_is_identified_in_the_background(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(workflow, "OUT", str(tmp_path / "out"))
    monkeypatch.setattr(library, "audio_id", lambda p: "id-" + os.path.basename(p))
    fs = []
    for i in range(60):
        (tmp_path / f"{i}.mp3").write_text(str(i))
        fs.append(str(tmp_path / f"{i}.mp3"))
    server._history(fs, {})
    for _ in range(100):
        if not workflow.open_history(workflow.OUT).unknown(fs):
            break
        time.sleep(.1)
    assert not workflow.open_history(workflow.OUT).unknown(fs)


def test_a_grid_that_starts_late_is_flagged(env, info):
    b = 60 / 126
    s = env.run(env.xml(info, include=TWO[:1], tempos={TWO[0]: [dict(Inizio=f"{b * 4 * 20:.3f}", Bpm="126.00", Metro="4/4", Battito="1")]}))
    assert any("starts late" in f for _, fl in s["flagged"] for f in fl)


def test_comments_are_left_alone_unless_asked(env, info):
    cfg = open(env.config).read()
    open(env.config, "w").write(cfg.replace("write = true", "write = false"))
    xml = env.xml(info, include=TWO + ["White Noise.wav"], extra_attrs={TWO[0]: {"Comments": "mine | I16 D32 | Check cues"}})
    env.run(xml)
    got = {t.get("Name"): t.get("Comments") for t in env.tracks().values()}
    assert got == {"Title of Synth Main": "mine", "Title of Synth Odd Phrases": "my comment"}     # refused: not in it at all
    s = env.run(xml)
    assert not s["refused"] and s["unchanged"] == 1       # and it isn't offered again


def test_a_song_without_a_drop_says_so(env, info):
    from arsis import safety
    from arsis.analysis import Analysis, Grid, Section
    a = Analysis(path="x", duration=99, grid=Grid(126, 0, 0, 1.0, "rekordbox"), n_bars=50, bar_times=[],
                 sections=[Section(0, 50, 0, 95, "Groove", 0.0)], cues=[], beat_clarity=3.0)
    assert "no clear drop in this song" in safety.assess(a)[1]


def test_a_chosen_handful_of_songs(env, info):
    xml = env.xml(info, include=TWO + ["Synth Fade"])
    env.run(xml, only=[info[TWO[1]]["path"], info["Synth Fade"]["path"]])
    assert sorted(t.get("Name") for t in env.tracks().values()) == ["Title of Synth Fade", "Title of Synth Odd Phrases"]


def test_a_loop_he_made_from_our_cue_is_his(env, info):
    from arsis import rekordbox
    t = rekordbox.RBTrack(grid=None, ledger=[(3, 91.429, "Drop 1")])
    m = dict(Name="Drop 1", Num="3", Start="91.429", Type="0")
    assert t.is_ours(m) and not t.is_ours(dict(m, Type="4", End="95.0"))


def test_the_main_screen_shows_the_pads_the_editor_shows(env, info, monkeypatch):
    """Heard while all eight pads were his, cleared in rekordbox since: the pads are there, not "Empty"."""
    import time
    p = info[TWO[0]]["path"]
    env.run(env.xml(info, include=TWO[:1], user_marks={TWO[0]: [mark(i, 5.0 + i, "HIS") for i in range(8)]}))
    monkeypatch.setattr(workflow, "OUT", env.out)
    xml = env.xml(info, include=TWO[:1])
    tracks = read_tracks(xml)
    rb = next(iter(tracks.values()))
    monkeypatch.setattr(server, "_rb_track", lambda _: rb)
    monkeypatch.setattr(server, "_allowed_audio", lambda _: True)
    shown = server.player(p)["cues"]
    assert any(c["label"] == "Drop" for c in shown)
    js = workflow._load(os.path.join(env.out, workflow.open_history(env.out).page(workflow.norm_path(p)) + ".json"), None)
    t = time.time()
    now = server.pads_now(js, rb, None)["pads"]
    print("pads_now %.4f" % (time.time() - t))
    assert [(c["pad"], c["t"], c["name"]) for c in shown] == [(c["pad"], c["t"], c["name"]) for c in now]
