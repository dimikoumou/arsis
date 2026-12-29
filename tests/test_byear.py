"""Genre by ear: the drum pattern shows whatever the tempo, and it only guesses where its own check came out well."""
import numpy as np
import soundfile as sf

from arsis import byear
from arsis.setlist import Song

SR = 44100


def loop(path, bpm, kicks, bars=24, sr=SR):
    bar = 240 / bpm
    y, t = np.zeros(int(sr * bar * bars) + sr), np.arange(int(sr * .2)) / sr
    k = np.sin(2 * np.pi * 52 * t) * np.exp(-t * 18)
    h = np.random.default_rng(0).standard_normal(int(sr * .04)) * np.exp(-np.arange(int(sr * .04)) / sr * 90)
    for b in range(bars):
        for i in range(16):
            a = int((b * bar + i * bar / 16) * sr)
            if i in kicks:
                y[a:a + len(k)] += k
            if i % 2 == 0:
                y[a:a + len(h)] += h * .2
    sf.write(path, y[:int(sr * bar * bars)] * .7, sr)
    return byear.hear(str(path), bpm, 0.0, bar * bars)


def kick_per_bar(v):
    return v[48:48 + byear.HARM].argmax() + 1


def test_a_kick_four_times_a_bar_shows_at_any_tempo(tmp_path):
    for bpm in (100, 126, 174):
        assert kick_per_bar(loop(tmp_path / f"{bpm}.wav", bpm, (0, 4, 8, 12))) in (4, 8, 12)
    a, b, c = (loop(tmp_path / f"{n}.wav", 126, k) for n, k in (("four", (0, 4, 8, 12)), ("again", (0, 4, 8, 12)), ("two", (0, 10))))
    r = slice(48, 48 + byear.HARM)
    assert np.allclose(a, b) and a[r][3] > 3 * a[r][1] and c[r][1] > a[r][1] * 2


def test_short_or_broken_files(tmp_path):
    assert loop(tmp_path / "s.wav", 126, (0,), bars=6) is None


def rows(nonsense=False):
    r = np.random.default_rng(3)
    mid = {g: r.normal(0, 1, byear.SIZE) for g in ("house", "techno", "drum and bass")}
    out = [(f"/{g}{i}", (m + r.normal(0, .9, byear.SIZE)).astype(np.float32), g, f"{g} {i % 8}") for g, m in mid.items() for i in range(24)]
    names = [x[2] for x in out]
    r.shuffle(names)
    return [(p, v, "" if i % 4 == 0 else names[i] if nonsense else g, a) for i, (p, v, g, a) in enumerate(out)]


def test_learns_from_his_tags_and_checks_itself():
    d = byear.learn(rows())
    assert len(d["guess"]) >= 14 and d["right"] > .9 and all(p[1:].startswith(g) for p, g in d["guess"].items())
    assert byear.learn(rows(nonsense=True))["guess"] == {}                       # tags that mean nothing teach nothing
    assert byear.learn([(p, v, "", a) for p, v, _, a in rows()])["guess"] == {}


def test_labels():
    lab = lambda g, t="": byear.label(Song("/x", "x", genre=g, tags=t))
    assert lab("Tech House") == "tech house" and lab("Drum & Bass") == "drum and bass" == lab("DnB")
    assert lab("Dance") == "" == lab("Electronic") and lab("Dance", "dance | techno") == "techno"
