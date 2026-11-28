"""Shared pytest fixtures: isolated temporary data dir and AppContext."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setenv("WECH_DM_DATA", str(tmp_path))
    # reset cached engine so each test gets a fresh DB
    import services.database as db

    db._engine = None
    db._SessionLocal = None
    yield tmp_path
    db._engine = None
    db._SessionLocal = None


@pytest.fixture()
def ctx(tmp_data):
    from app.context import AppContext

    return AppContext()
