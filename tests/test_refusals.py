"""HANDOFF 4.2 + 4.3: never silently wrong, never crash. Unsure -> TS:check; can't -> no cues."""
from __future__ import annotations

import pytest

from tests import fixtures as F
from tests.conftest import loc
from tracksense.rekordbox import CHECK, OURS

EDGE = ["Voice Memo.m4a", "White Noise.wav", "Ambient Pad.wav", "Short Loop.wav", "DJ Mix 16min.mp3",
        "Corrupt.mp3"]


@pytest.fixture(scope="module")
def batch(info, tmp_path_factory):
    """One batch run over every edge file + a good track + broken grids: the batch must finish."""
    import tracksense.workflow as wf
    from tracksense.pipeline import Options
    d = tmp_path_factory.mktemp("batch")
    wf_prefs, wf_back = wf.PREFS, wf.BACKUPS
    wf.PREFS, wf.BACKUPS = str(d / "prefs.json"), str(d / "backups")
    cfg = d / "t.toml"
    cfg.write_text(f'[library]\nfolders = ["{F.LIB}"]\n')
    b = 60 / F.BPM
    tempos = {
        "Synth Tempo Change": [dict(Inizio="0.000", Bpm="126.00", Metro="4/4", Battito="1"),
                               dict(Inizio=f"{40 * 4 * b:.3f}", Bpm="140.00", Metro="4/4", Battito="1")],
        "Synth Silence Start": [],                                       # not analysed in rekordbox
        "fmt 48k.wav": [dict(Inizio="0.000", Bpm="126.00", Metro="3/4", Battito="1")],
    }
    names = EDGE + ["Synth Main", "Synth Tempo Change", "Synth Silence Start", "fmt 48k.wav"]
    xml = F.collection_xml(info, str(d / "rb.xml"), include=names, tempos=tempos)
    # a track in the collection whose file is gone
    import xml.etree.ElementTree as ET
    root = ET.parse(xml).getroot()
    gone = ET.SubElement(root.find("COLLECTION"), "TRACK", TrackID="9", Name="Gone",
                         Location=F.location(F.LIB + "/Gone.mp3"))
    ET.SubElement(gone, "TEMPO", Inizio="0", Bpm="126.00", Metro="4/4", Battito="1")
    ET.ElementTree(root).write(xml, encoding="UTF-8", xml_declaration=True)
    events = []
    s = wf.run(xml=xml, config_path=str(cfg), out_dir=str(d / "out"), opt=Options(), progress=events.append)
    out = {t.get("Location"): t for t in ET.parse(str(d / "out" / "TrackSense.xml")).getroot()
           .find("COLLECTION").findall("TRACK")}
    yield s, out, events
    wf.PREFS, wf.BACKUPS = wf_prefs, wf_back


def why(s, name, kind):
    for p, w in s[kind]:
        if p.endswith(name):
            return w if isinstance(w, str) else "; ".join(w)
    return None


@pytest.mark.parametrize("name,expect", [
    ("Voice Memo.m4a", "no steady beat"),
    ("White Noise.wav", "no steady beat"),
    ("Ambient Pad.wav", "no steady beat"),
    ("Short Loop.wav", "too short"),
    ("DJ Mix 16min.mp3", "longer than 15 min"),
    ("Synth Tempo Change", "tempo change"),
    ("fmt 48k.wav", "not in 4/4"),
])
def test_refused_get_no_cues_and_ts_check(batch, info, name, expect):
    s, out, _ = batch
    w = why(s, name if "." in name else name + ".mp3", "refused")
    assert w and expect in w, f"{name}: {w}"
    t = out[loc(info, name)]
    assert not any(OURS.match(m.get("Name", "")) for m in t.findall("POSITION_MARK"))
    assert t.get("Comments").endswith(CHECK)


@pytest.mark.parametrize("name,expect", [
    ("Corrupt.mp3", "could not read"),
    ("Synth Silence Start.mp3", "no beatgrid"),
    ("Gone.mp3", "file not found"),
])
def test_skipped_not_written(batch, info, name, expect):
    s, out, _ = batch
    w = why(s, name, "skipped")
    assert w and expect in w, f"{name}: {w}"
    assert F.location(F.LIB + "/" + name) not in out


def test_good_track_still_done(batch, info):
    s, out, events = batch
    assert any(p.endswith("Synth Main.mp3") for p in s["done"])
    assert any(OURS.match(m.get("Name", "")) for m in out[loc(info, "Synth Main")].findall("POSITION_MARK"))
    assert events[0]["type"] == "start" and events[-1]["type"] == "end"


def test_not_in_rekordbox_listed(batch):
    s, _, _ = batch
    assert why(s, "Synth Odd Phrases.mp3", "skipped").startswith("not in the exported rekordbox collection")


def test_tempo_change_without_grid_entry_is_flagged(env, info):
    """rekordbox gave a single grid to a track whose tempo changes: cues would drift -> TS:check."""
    xml = env.xml(info, include=["Synth Tempo Change"])
    s = env.run(xml)
    w = why(s, "Synth Tempo Change.mp3", "flagged") or why(s, "Synth Tempo Change.mp3", "refused")
    assert w and ("BPM" in w or "drift" in w), w
    assert env.tracks()[loc(info, "Synth Tempo Change")].get("Comments").endswith(CHECK)


def test_wrong_downbeat_is_flagged(env, info):
    """rekordbox's bar 1 one beat late (a common rekordbox error) -> flagged, not silently used."""
    b = 60 / F.BPM
    xml = env.xml(info, include=["Synth Main"],
                  tempos={"Synth Main": [dict(Inizio=f"{b:.3f}", Bpm="126.00", Metro="4/4", Battito="1")]})
    s = env.run(xml)
    w = why(s, "Synth Main.mp3", "flagged")
    assert w and "downbeat" in w, w
