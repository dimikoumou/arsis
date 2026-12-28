"""What the packaged app adds: clean-up, stop, resume, no weak fallback, the player and the converter."""
import json
import os

import numpy as np
import pytest

from arsis import pipeline, server, workflow
from arsis.rekordbox import read_tracks

TWO = ["Synth Main", "Synth Odd Phrases"]


def test_working_files_are_deleted(tmp_path, info):
    from arsis.allin1_backend import cache_name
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
    monkeypatch.delenv("ARSIS_DEV", raising=False)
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
    monkeypatch.setenv("ARSIS_DEV", "1")
    monkeypatch.setattr(workflow, "BACKUPS", str(env.root / "backups"))
    monkeypatch.setattr(workflow, "PREFS", str(env.root / "prefs.json"))
    monkeypatch.setattr(workflow, "process", lambda *a, **k: pytest.fail("analysed again"))
    env.run(xml)
    assert len(env.tracks()) == 2


def test_pads_6_and_7_stay_free_and_drop_is_on_4(env, info):
    env.run(env.xml(info, include=TWO))
    for rb in read_tracks(os.path.join(env.out, "Arsis.xml")).values():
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
    from arsis.analysis import load_audio
    from arsis.library import audio_id
    p = info[name]["path"]
    assert abs(len(load_audio(p)) / 22050 - pipeline.duration_of(p)) < .2
    assert not audio_id(p).startswith("file-")


def test_server_only_serves_music_in_your_folders(tmp_path):
    (tmp_path / "x.mp3").write_text("x")
    assert not server._allowed_audio(str(tmp_path / "x.mp3")) and not server._allowed_audio("/etc/passwd")


def test_history_from_the_old_name_comes_along_once(tmp_path):
    from arsis.brand import _bring_history
    old, new = tmp_path / "Pad Four", tmp_path / "Arsis"
    (old / "out").mkdir(parents=True)
    (old / "working").mkdir()
    (old / "working/big.wav").write_text("x")
    (old / "out/ledger.json").write_text("{}")
    (old / "out/PadFour.xml").write_text("x")
    _bring_history(str(new), str(old))
    assert sorted(os.listdir(new / "out")) == ["Arsis.xml", "ledger.json"] and not (new / "working").exists()
    assert (old / "out/ledger.json").exists()                  # the old one is left alone
    (new / "out/ledger.json").write_text("newer")
    _bring_history(str(new), str(old))
    assert (new / "out/ledger.json").read_text() == "newer"


def test_a_run_waits_for_the_list_to_finish_refreshing():
    import threading
    from arsis import server
    r, done = server.Runner(), threading.Event()
    server.BUSY.acquire()
    threading.Timer(0.3, server.BUSY.release).start()
    assert r.job("run", done.set) and done.wait(5)
