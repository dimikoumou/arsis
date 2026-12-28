"""The engine inside the website must find what the app finds, without librosa and scipy."""
import json
import os
import subprocess
import sys

import librosa
import numpy as np
import pytest

from arsis import analysis, pipeline, presets, rekordbox

ENGINE = os.path.join(os.path.dirname(__file__), "..", "site", "engine")
RUN = """
import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[2]]
import web, librosa, scipy
assert "engine" in librosa.__file__ and "engine" in scipy.__file__
job = json.load(open(sys.argv[3])); out = {"tracks": json.loads(web.collection(open(job["xml"], encoding="utf-8").read(), json.dumps(job.get("ledger", {}))))}
out["got"] = {n: json.loads(web.track(open(f, "rb").read(), p)) for n, (f, p) in job["songs"].items()}
out["free"] = {n: json.loads(web.song(open(f, "rb").read(), n)) for n, (f, p) in job["songs"].items()}
out["file"] = json.loads(web.export())
json.dump(out, open(sys.argv[4], "w"))
"""


def web(tmp_path, xml, songs, ledger=None):
    job = {"xml": xml, "ledger": ledger or {}, "songs": {}}
    for i, (n, path) in enumerate(songs.items()):
        f = str(tmp_path / f"{i}.f32")
        analysis.load_audio(path).astype("<f4").tofile(f)
        job["songs"][n] = (f, rekordbox.norm_path(path))
    (tmp_path / "job.json").write_text(json.dumps(job))
    e = dict(os.environ, ARSIS_DATA=str(tmp_path / "d"), ARSIS_LOGS=str(tmp_path / "d"))
    subprocess.run([sys.executable, "-c", RUN, ENGINE, os.path.join(ENGINE, "../.."), str(tmp_path / "job.json"), str(tmp_path / "out.json")],
                   check=True, env=e)
    return json.loads((tmp_path / "out.json").read_text())


def test_same_pads_as_the_app(env, info, tmp_path):
    names = [n for n in info if n.startswith("Synth") and "Tempo" not in n and "Silence" not in n][:6]
    xml = env.xml(info, include=names)
    rb = rekordbox.read_tracks(xml)
    out = web(tmp_path, xml, {n: info[n]["path"] for n in names})
    for n in names:
        p = rekordbox.norm_path(info[n]["path"])
        a = pipeline.process(p, rb[p], pipeline.Options(), presets.resolve(None, None))
        w = out["got"][n]
        assert w["refused"] == (a.refused or ""), n
        assert [(s["start"], s["label"]) for s in w["sections"]] == [(s.start, s.label) for s in a.sections], n
        assert sorted((c["pad"], c["t"], c["name"]) for c in w["cues"]) == \
            sorted((c.hot, round(c.time, 3), c.name) for c in a.cues if c.hot is not None), n


def test_own_cues_survive_and_ours_are_known_again(env, info, tmp_path):
    n = "Synth Main"
    mine = dict(Name="My loop", Type="4", Start="20.000", End="24.000", Num="5")
    xml = env.xml(info, include=[n], user_marks={n: [mine]})
    one = web(tmp_path, xml, {n: info[n]["path"]})["file"]
    assert 'Name="My loop"' in one["xml"] and 'End="24.000"' in one["xml"] and 'Name="Drop' in one["xml"]
    again = tmp_path / "again.xml"
    again.write_text(one["xml"], encoding="utf-8")                      # imported, then exported again
    two = web(tmp_path, str(again), {n: info[n]["path"]}, one["ledger"])["file"]
    assert two["xml"].count("POSITION_MARK") == one["xml"].count("POSITION_MARK")


def test_the_replacements_match_the_originals():
    sys.path.insert(0, ENGINE)
    import importlib.util as U
    s = U.spec_from_file_location("weblib", os.path.join(ENGINE, "librosa.py"))
    keep = {k: sys.modules.get(k) for k in ("librosa.feature", "librosa.onset", "librosa.util")}
    m = U.module_from_spec(s)
    s.loader.exec_module(m)
    sys.modules.update({k: v for k, v in keep.items() if v})
    sys.path.remove(ENGINE)
    rng = np.random.default_rng(1)
    t = np.arange(22050 * 20) / 22050
    y = (np.sin(2 * np.pi * 223 * t) * (t % .5 < .2) + .4 * np.sin(2 * np.pi * 672 * t) + .1 * rng.normal(size=len(t))).astype(np.float32)
    S = np.abs(librosa.stft(y)) ** 2
    near = lambda a, b, tol=1e-3: np.allclose(a, b, atol=tol, rtol=1e-3)
    assert near(np.abs(m.stft(y)) ** 2, S)
    db = librosa.power_to_db(S)
    assert near(m.power_to_db(S), db)
    assert near(m.onset_strength(S=db), librosa.onset.onset_strength(S=db, sr=22050))
    mel = librosa.feature.melspectrogram(S=S, sr=22050, n_mels=64)
    assert near(m.melspectrogram(S=S, n_mels=64), mel)
    assert near(m.mfcc(S=librosa.power_to_db(mel), n_mfcc=13), librosa.feature.mfcc(S=librosa.power_to_db(mel), n_mfcc=13))
    assert near(m.chroma_stft(S=S), librosa.feature.chroma_stft(S=S, sr=22050))
    ix = np.array([0, 40, 100, 300])
    for pad in (True, False):
        assert near(m.sync(S, ix, pad=pad), librosa.util.sync(S, ix, aggregate=np.mean, pad=pad))
