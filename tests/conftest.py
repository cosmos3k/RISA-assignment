import os
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ---- Test isolation: never read the developer's real .env database settings -------------------------------------------
# Default: a throw-away SQLite file.  PostgreSQL mode:  SPONSOROS_TEST_DATABASE_URL=postgresql://... pytest
# (each session gets its own schema, dropped at the end, so no real data is ever touched).
_tmp = tempfile.mkdtemp(prefix="sponsoros_test_")
os.environ["SPONSOROS_DB"] = str(Path(_tmp) / "test.db")
PG_URL = os.environ.get("SPONSOROS_TEST_DATABASE_URL", "")
os.environ["DATABASE_URL"] = PG_URL
PG_SCHEMA = ""
if PG_URL:
    PG_SCHEMA = "t_" + uuid.uuid4().hex[:10]
    os.environ["SPONSOROS_PG_SCHEMA"] = PG_SCHEMA
else:
    os.environ["SPONSOROS_PG_SCHEMA"] = ""
os.environ["ACCESS_CODE"] = ""            # tests that exercise protection set it explicitly
os.environ["COPILOT_ACCESS_CODE"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def _app_client():
    with TestClient(app) as c:
        yield c
    if PG_SCHEMA:
        from backend.app import database
        with database.db() as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{PG_SCHEMA}" CASCADE')
        database.close_pool()


@pytest.fixture()
def client(_app_client):
    """Fresh simulated workspace for each test (historical data stays untouched)."""
    r = _app_client.post("/api/active/reset-demo", json={"confirm": "RESET"})
    assert r.status_code == 200
    return _app_client
