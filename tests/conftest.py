"""Shared test setup. Run:  .venv/bin/python -m pytest tests -q

Fixture audio is generated once into tests/data (see fixtures.py); allin1 results are cached in the
normal cache, so only the first run is slow (~30 s per new fixture on the Apple GPU)."""
from __future__ import annotations

import os
import shutil
import xml.etree.ElementTree as ET

import pytest

from tests import fixtures as F
from arsis import config, workflow
from arsis.pipeline import Options


@pytest.fixture(scope="session")
def info():
    return F.build()


@pytest.fixture
def env(tmp_path, monkeypatch):
    """An isolated workflow: own out/, backups/, prefs and a config whose only DJ folder is the
    fixture library. Returns a helper with .xml(...) and .run(...)."""
    monkeypatch.setattr(workflow, "PREFS", str(tmp_path / "prefs.json"))
    monkeypatch.setattr(workflow, "BACKUPS", str(tmp_path / "backups"))
    cfg = tmp_path / "settings.toml"
    cfg.write_text(f'[library]\nfolders = ["{F.LIB}"]\ngenre_playlists = true\nfill_tags = true\n[comments]\nwrite = true\n')

    class Env:
        root = tmp_path
        out = str(tmp_path / "out")
        config = str(cfg)

        def xml(self, info, **kw):
            return F.collection_xml(info, str(tmp_path / "rekordbox.xml"), **kw)

        def run(self, xml, folders=None, **kw):
            kw.setdefault("opt", Options())
            return workflow.run(folders=folders, xml=xml, config_path=str(cfg), out_dir=self.out, **kw)

        def tracks(self):
            root = ET.parse(os.path.join(self.out, "Arsis.xml")).getroot()
            return {t.get("Location"): t for t in root.find("COLLECTION").findall("TRACK")}
    yield Env()
    config.load(None)          # back to the project's rules


def loc(info, name):
    return F.location(info[name]["path"])


@pytest.fixture(autouse=True, scope="session")
def _private_log(tmp_path_factory):
    """Tests never write into the user's ~/Library/Logs/Arsis."""
    import logging
    from arsis import workflow
    d = tmp_path_factory.mktemp("logs")
    workflow.LOG_DIR = str(d)
    lg = logging.getLogger("arsis")
    for h in list(lg.handlers):
        lg.removeHandler(h)
    yield
