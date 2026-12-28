"""What the packaged app adds: clean-up, stop, resume, no weak fallback, the player and the converter."""
import json
import os

import numpy as np
import pytest

from padfour import pipeline, server, workflow
from padfour.rekordbox import read_tracks

TWO = ["Synth Main", "Synth Odd Phrases"]


def test_working_files_are_deleted(tmp_path, info):
    from padfour.allin1_backend import cache_name
    p = info["Synth Main"]["path"]
    n = cache_name(p)
    for d, e in (("wav", ".wav"), ("spec", ".npy"), ("allin1", ".json")):
        (tmp_path / d).mkdir()
        (tmp_path / d / (n + e)).write_text("x")
        (tmp_path / d / ("other" + e)).write_text("x")
    (tmp_path / "demix/htdemucs" / n).mkdir(parents=True)
    pipeline.clean_working(str(tmp_path), p)
    left = sorted(f for _, _, fs in os.walk(tmp_path) for f in fs)
    assert left == ["other.json", "other.npy", "other.wav"]
    assert not (tmp_path / "demix/htdemucs" / n).exists()


def test_never_falls_back_to_weaker_analysis(monkeypatch, env, info):
    monkeypatch.delenv("PADFOUR_DEV", raising=False)
    monkeypatch.setattr(pipeline, "allin1_available", lambda: False)
    s = env.run(env.xml(info, include=TWO[:1]))
    assert not s["done"] and not s["flagged"] and any("engine is missing" in w for _, w in s["skipped"])


def test_stop_keeps_what_is_finished(env, info):
    seen = []
    s = env.run(env.xml(info, include=TWO), progress=lambda e: seen.append(e.get("state")),
                stop=lambda: "done" in seen or "flagged" in seen)
    assert s["stopped"] == 1 and len(env.tracks()) == 1
    s = env.run(env.xml(info, include=TWO))
    assert "stopped" not in s and len(env.tracks()) == 2          # carries on, first one still offered


def test_resume_after_a_crash_does_not_redo(env, info, monkeypatch):
    xml = env.xml(info, include=TWO)
    monkeypatch.setattr(workflow, "write_xml", lambda *a, **k: (_ for _ in ()).throw(OSError("power cut")))
    with pytest.raises(OSError):
        env.run(xml)
    monkeypatch.undo()
    monkeypatch.setenv("PADFOUR_DEV", "1")
    monkeypatch.setattr(workflow, "BACKUPS", str(env.root / "backups"))
    monkeypatch.setattr(workflow, "PREFS", str(env.root / "prefs.json"))
    monkeypatch.setattr(workflow, "process", lambda *a, **k: pytest.fail("analysed again"))
    env.run(xml)
    assert len(env.tracks()) == 2


def test_pads_6_and_7_stay_free_and_drop_is_on_4(env, info):
    env.run(env.xml(info, include=TWO))
    for rb in read_tracks(os.path.join(env.out, "PadFour.xml")).values():
        pads = {int(m["Num"]): m["Name"] for m in rb.marks if int(m["Num"]) >= 0}
        assert pads[3].startswith("Drop") and not {5, 6} & set(pads)


def test_player_data(env, info):
    env.run(env.xml(info, include=TWO[:1]))
    f = next(f for f in os.listdir(env.out) if f.endswith(".wave"))
    d = json.load(open(os.path.join(env.out, f)))
    import base64
    amp = np.frombuffer(base64.b64decode(d["wave"]["amp"]), np.uint8)
    assert amp.max() == 255 and abs(len(amp) / d["wave"]["pps"] - d["duration"]) < 1
    assert os.path.getsize(os.path.join(env.out, f)) < 200_000


@pytest.mark.parametrize("name", ["fmt 320.mp3", "fmt.aiff", "fmt.flac", "fmt aac.m4a", "fmt alac.m4a", "fmt 48k.wav"])
def test_every_format_decodes(info, name):
    from padfour.analysis import load_audio
    from padfour.library import audio_id
    p = info[name]["path"]
    assert abs(len(load_audio(p)) / 22050 - pipeline.duration_of(p)) < .2
    assert not audio_id(p).startswith("file-")


def test_server_only_serves_music_in_your_folders(tmp_path):
    (tmp_path / "x.mp3").write_text("x")
    assert not server._allowed_audio(str(tmp_path / "x.mp3")) and not server._allowed_audio("/etc/passwd")
