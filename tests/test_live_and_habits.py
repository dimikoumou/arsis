"""rekordbox's own library as the source, what the app learns from moved cues, and what he answered at the start."""
import pytest

from arsis import habits, presets, rbdb, server, workflow
from arsis.presets import Candidate


def test_habit_only_after_the_same_move_on_most_songs():
    pads = ["Intro", "Best", "Free", "Drop 1", "Free", "Free", "Free", "Free"]
    x = lambda i, d: {"song": str(i), "bar": 2.0, "auto": {0: (0.0, "Intro"), 1: (40.0, "Build"), 3: (64.0, "Drop")}, "his": {3: (64.0 + d, "Drop")}}
    assert habits.look([x(1, -2), x(2, -2)], pads) == []                                  # twice is not a habit
    assert habits.look([x(1, -2), x(2, -2), x(3, -2)], pads) == [{"kind": "shift", "id": "shift Drop 1 -1.0", "role": "Drop 1", "bars": -1.0, "songs": 3}]
    assert habits.look([x(1, -2), x(2, -2), x(3, -2), x(4, 6), x(5, 1), x(6, 40)], pads) == []      # he does all sorts of things
    assert habits.look([x(i, .73) for i in range(5)], pads) == []                          # off the beat: a slip, not a rule


def test_habit_of_choosing_another_kind():
    pads = ["Free", "Best"] + ["Free"] * 6
    T = [{"song": str(i), "bar": 2.0, "auto": {1: (40.0, "Build")}, "his": {1: (32.0, "Break", "Break 2")}} for i in range(3)]
    assert habits.look(T, pads) == [{"kind": "swap", "id": "swap 1 Break 2", "pad": 1, "role": "Break 2", "songs": 3}]


@pytest.fixture
def rules():
    yield
    presets.HABITS.clear()
    presets.SURE_ONLY = False


def test_config_reads_habits_and_care(tmp_path, rules):
    from arsis import config
    p = tmp_path / "s.toml"
    config.save({"habits": {"Drop 1": -1.0, "Nonsense": 3.0}, "careful": {"sure_only": True}, "you": {"gear": "cdj3"}}, str(p))
    a = config.rules_hash(str(p))
    config.load(str(p))
    assert presets.HABITS == {"Drop 1": -1.0} and presets.SURE_ONLY
    config.save({"habits": {"Drop 1": -1.0, "Nonsense": 3.0}, "careful": {"sure_only": True}, "you": {"gear": "pads8"}}, str(p))
    assert config.rules_hash(str(p)) == a                      # another answer about the gear redoes nothing
    config.load(str(tmp_path / "none.toml")) if (tmp_path / "none.toml").exists() else config.reset()
    assert presets.HABITS == {} and not presets.SURE_ONLY


def test_doubt_is_said_in_words():
    assert server.doubt({"label": "Drop", "hot": 3, "conf": .9, "time": 1.0}, {"confidence": {"labels_stable": True}}) == ""
    assert "guess" in server.doubt({"label": "Drop", "hot": 3, "conf": .9}, {"confidence": {"drop_guess": True}})
    assert "subtle" in server.doubt({"label": "Build", "hot": 1, "conf": .1}, {})
    assert server.doubt({"label": "Intro", "hot": 0, "conf": 0}, {}) == ""


def test_a_library_that_cant_be_read_is_said_and_keeps_the_last_one(monkeypatch, tmp_path):
    live = tmp_path / "live.xml"
    monkeypatch.setattr(workflow, "LIVE", str(live))
    monkeypatch.setattr(rbdb, "library", lambda: None)
    r = server.read_library()
    assert r["ok"] is False and r["why"] and not live.exists()


def test_careful_leaves_guessed_drops_empty_but_not_his(rules):
    from arsis.analysis import Analysis, Cue, careful
    mk = lambda **k: Analysis(path="x", duration=9, grid=None, n_bars=1, bar_times=[], confidence=k,
                              cues=[Cue(64.0, "Drop 1", "Drop", 3, conf=.9), Cue(96.0, "Mine", "Drop", 7), Cue(64.0, "Drop", "Drop", None, conf=.9)])
    presets.SURE_ONLY = True
    for k in ({"drop_guess": True}, {"shaky_drops": [64.0], "labels_stable": False}):
        a = mk(**k)
        careful(a)
        assert [(c.hot, c.name) for c in a.cues] == [(7, "Mine"), (None, "Drop")]
    a = mk(shaky_drops=[])
    careful(a)
    assert len(a.cues) == 3


def test_a_habit_does_not_hide_a_doubt(rules):
    js = {"confidence": {"shaky_drops": [64.0], "labels_stable": True}}
    assert server.doubt({"label": "Drop", "hot": 3, "conf": .9, "time": 62.0, "was": 64.0}, js)
    assert not server.doubt({"label": "Drop", "hot": 3, "conf": .9, "time": 96.0, "was": None}, js)
    assert not server.doubt({"label": "Drop", "hot": 3, "conf": None, "time": 64.0}, js)          # he put it there


def test_habits_off_only_for_the_one_who_asks(rules):
    import threading
    C = [Candidate("Drop#1", "Drop", 64.0, "Drop 1", "Drop", conf=1.0), Candidate("Outro#1", "Outro", 128.0, "Outro", "Outro", conf=1.0)]
    presets.HABITS["Drop 1"] = -1.0
    spec, got = {"slots": ["Drop 1"] + ["Free"] * 7}, []
    presets.PLAIN.on = True
    try:
        t = threading.Thread(target=lambda: got.append(presets.slot_pick(C, spec, range(8), (), 2.0)[0][1].time))
        t.start()
        t.join()
        assert got == [62.0] and presets.slot_pick(C, spec, range(8), (), 2.0)[0][1].time == 64.0
    finally:
        presets.PLAIN.on = False


# ---------------------------------------------------------------------------- new songs

@pytest.fixture
def house(tmp_path, monkeypatch):
    """His music folder with four songs, and what the library says about them: nothing, no beat grid, all there."""
    from arsis import config
    from arsis.rekordbox import Grid, RBTrack
    d = tmp_path / "DJ Songs"
    (d / "Loose").mkdir(parents=True)
    for n in ("a.mp3", "b.mp3", "c.wav", "Loose/d.mp3"):
        (d / n).write_bytes(n.encode() * 99)
    monkeypatch.setattr(workflow, "OUT", str(tmp_path / "out"))
    cfg = {"library": {"folders": [str(d)]}}
    monkeypatch.setattr(config, "read", lambda p=None: cfg)
    p = lambda n: rbdb.unicodedata.normalize("NFC", str(d / n))
    rb = {p("b.mp3"): RBTrack(grid=None, grid_problem="no beatgrid in rekordbox", attrs={}),
          p("c.wav"): RBTrack(grid=None, attrs={}),
          p("Loose/d.mp3"): RBTrack(grid=Grid(120.0, 0.0, 0.0, 1.0, "rekordbox"), tempos=[{"Bpm": "120.00"}], attrs={})}
    return d, cfg, rb


def rows(house, xml="/x.xml"):
    d, cfg, rb = house
    return {r["file"]: r for r in server.track_rows(cfg, xml, rb)}


def test_what_a_new_song_still_needs(house):
    r = rows(house)
    assert {k: v["status"] for k, v in r.items()} == {"a.mp3": "absent", "b.mp3": "raw", "c.wav": "raw", "d.mp3": "new"}
    assert r["a.mp3"]["folder"] == "" and r["d.mp3"]["folder"] == "Loose"                 # no lone dot under the title
    r = rows(house, workflow.SLIVE)
    assert r["b.mp3"]["status"] == "raw" and r["c.wav"]["status"] == "refused" and "WAV" in r["c.wav"]["why"]      # that one would never arrive


def test_the_pulse_changes_when_songs_do(house, monkeypatch):
    d, cfg, rb = house
    monkeypatch.setattr(server, "_xml", lambda: "/x.xml")
    monkeypatch.setattr(server, "_rb_tracks_cached", lambda x: rb)
    monkeypatch.setattr(server.config, "load", lambda p=None: cfg)
    a = server.pulse()
    assert server.pulse() == a
    (d / "e.mp3").write_bytes(b"e")
    b = server.pulse()
    rb[str(d / "b.mp3")].grid = rb[str(d / "Loose/d.mp3")].grid
    assert len({x["now"] for x in (a, b, server.pulse())}) == 3


def test_only_his_songs_are_shown_in_finder(house, monkeypatch):
    d, cfg, rb = house
    ran = []
    monkeypatch.setattr(server.config, "load", lambda p=None: cfg)
    monkeypatch.setattr(server.subprocess, "run", lambda a, **k: ran.append(a))
    (d / "note.txt").write_text("x")
    assert server.show_songs([str(d / "a.mp3"), str(d / "b.mp3"), str(d / "a.mp3"), str(d / "gone.mp3"), str(d / "note.txt"), str(d / "../out"), "/etc/passwd", "-a"]) == {"shown": 2}
    assert ran == [["open", "-R", str(d / "a.mp3"), str(d / "b.mp3")]]
    assert server.show_songs([]) == {"shown": 0} and len(ran) == 1


def test_a_run_among_songs_leaves_the_others(env, info):
    A, B = info["Synth Main"]["path"], info["Synth Fade"]["path"]
    x = env.xml(info)
    s = env.run(x, among=[A])
    did = lambda s: {p if isinstance(p, str) else p[0] for k in ("done", "flagged", "refused") for p in s[k]}
    assert did(s) == {A}
    s = env.run(x, among=[A, B])
    assert did(s) == {A, B} and not s["locked"]
