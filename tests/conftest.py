import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp(prefix="sponsoros_test_")
os.environ["SPONSOROS_DB"] = str(Path(_tmp) / "test.db")  # isolated DB: tests never touch real data

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def _app_client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def client(_app_client):
    """Fresh simulated workspace for each test (historical data stays untouched)."""
    r = _app_client.post("/api/active/reset-demo", json={"confirm": "RESET"})
    assert r.status_code == 200
    return _app_client
