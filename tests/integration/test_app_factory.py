"""DEF-08: importing the API module must have no side effects; the app is built by a factory."""

import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def test_importing_the_api_module_touches_no_files(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    subprocess.run([sys.executable, "-c", "import hisaab.api.app"], cwd=tmp_path, env=env,
                   check=True)
    assert not (tmp_path / "data").exists()


def test_factory_builds_a_working_sqlite_app_on_startup(tmp_path, monkeypatch):
    from hisaab.api.app import create_app

    db = tmp_path / "nested" / "hisaab.db"
    monkeypatch.setenv("HISAAB_DB", str(db))
    with TestClient(create_app()) as client:
        r = client.post("/users", json={"name": "Ali", "email": "ali@example.com"})
        assert r.status_code == 201
    assert db.exists()
