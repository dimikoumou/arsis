"""Library check, the warning before a drop, and what a key opens."""
import subprocess

import numpy as np
import soundfile as sf

from arsis import analysis, check, licence as L


def test_a_wav_made_from_a_small_mp3_is_found(tmp_path):
    w = str(tmp_path / "a.wav")
    sf.write(w, np.random.default_rng(1).standard_normal((44100 * 20, 2)) * .1, 44100)
    assert check.looks_like(w) is None
    for cut, kbps in ((16000, 128), (17500, 160), (18600, 192), (20500, None)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", w, "-cutoff", str(cut), "-b:a", "192k", str(tmp_path / "a.mp3")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "a.mp3"), str(tmp_path / "b.wav")], check=True)
        assert check.looks_like(str(tmp_path / "b.wav")) == kbps
    assert check.looks_like(str(tmp_path / "a.mp3")) is None, "an mp3 doesn't pretend"


def test_dull_but_real_masters_are_not_accused(tmp_path):
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(1).standard_normal(44100 * 20) * .1
    for order in (2, 4):
        sf.write(str(tmp_path / "a.wav"), sosfilt(butter(order, 12000, fs=44100, output="sos"), x), 44100)
        assert check.looks_like(str(tmp_path / "a.wav")) is None


def test_twins():
    r = lambda p, t, d, i, size=1, a="X", fake=None: dict(path=p, title=t, artist=a, dur=d, id=i, size=size, fake=fake)
    G = check.twins([r("/a.mp3", "Song", 200, "1"), r("/b.wav", "Song (Original Mix)", 200.5, "2", 9), r("/c.mp3", "Song (Extended Mix)", 330, "3"),
                     r("/d.mp3", "Other", 200, "4"), r("/e.mp3", "Whatever", 200, "4"), r("/f.mp3", "Song", 260, "5"), r("/g.mp3", "Song", 200, "6", a="Y")])
    assert [[x["path"] for x in g] for g in G] == [["/d.mp3", "/e.mp3"], ["/b.wav", "/a.mp3"]] or [sorted(x["path"] for x in g) for g in G] == [["/d.mp3", "/e.mp3"], ["/a.mp3", "/b.wav"]]
    assert check.twins([r("/a.wav", "S.o.n.g", 10, "1", 9, fake=128), r("/a.mp3", "Song", 10, "2", 5)])[0][0]["path"] == "/a.mp3", "a fake is not the best one"


def test_warning_before_a_drop(monkeypatch):
    S = lambda l, a, b: analysis.Section(label=l, start_bar=a, end_bar=b, start=a * 2., end=b * 2., intensity=.5)
    secs = [S("Intro", 0, 16), S("Build", 16, 24), S("Drop", 24, 40), S("Break", 40, 48), S("Drop", 48, 64)]
    assert analysis.ahead_of_drops(secs, 2.) == []
    monkeypatch.setattr(analysis, "WARN", 16)
    assert [(c.name, c.time) for c in analysis.ahead_of_drops(secs, 2.)] == [("Drop in 16", 16.), ("Drop in 16", 64.)]


def test_a_key_opens_the_lessons_only_when_it_says_so():
    assert L._with_learn({"price": 4900, "variants": "(Arsis + Learn)"}) and L._with_learn({"price": 0})
    assert not L._with_learn({"price": 2900, "variants": "(Arsis)"}) and not L._with_learn({"price": 2900})


def test_a_copy_of_the_library_before_every_import(tmp_path, monkeypatch):
    from arsis import finder, workflow as W
    live, d = tmp_path / "live.xml", tmp_path / "Arsis" / "Backups"
    monkeypatch.setattr(W, "LIVE", str(live))
    live.write_text("one")
    a = W.keep_copy(str(live), str(d))
    assert open(a).read() == "one" and W.keep_copy(str(live), str(d)) == a, "nothing changed: no second copy"
    for i in range(25):
        monkeypatch.setattr(W.time, "strftime", lambda f, i=i: f"2027-01-01 00.00.{i:02}")
        live.write_text(f"{i}")
        W.keep_copy(str(live), str(d))
    L = sorted(d.iterdir())
    assert len(L) == 20 and L[-1].read_text() == "24" and any(x.read_text() == "one" for x in L), "the first one is never thrown away"
    assert W.keep_copy(str(tmp_path / "an export.xml"), str(d)) is None
    assert any(s in str(L[0]) for s in finder.SKIP), "never offered as an export of his"
