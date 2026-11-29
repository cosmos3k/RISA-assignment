"""PostgreSQL integration tests (skipped unless SPONSOROS_TEST_DATABASE_URL is set).
   SPONSOROS_TEST_DATABASE_URL=postgresql://... pytest tests/test_postgres_integration.py
Each test uses its own throw-away schema which is dropped afterwards, so real data is never touched."""
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

URL = os.environ.get("SPONSOROS_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="SPONSOROS_TEST_DATABASE_URL not set (PostgreSQL integration tests)")
ROOT = Path(__file__).resolve().parents[1]
SQLITE_SRC = ROOT / "data" / "database" / "sponsoros.db"


def run(args, env_extra=None, check=False):
    env = {**os.environ, "ACCESS_CODE": "", "COPILOT_ACCESS_CODE": "", "SPONSOROS_PG_SCHEMA": "", **(env_extra or {})}
    return subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True, check=check)


@pytest.fixture()
def schema():
    s = "it_" + uuid.uuid4().hex[:8]
    yield s
    import psycopg
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute(f'DROP SCHEMA IF EXISTS "{s}" CASCADE')


@pytest.fixture(scope="module")
def sqlite_source(tmp_path_factory):
    """A fresh seeded SQLite file, so the test does not depend on the developer's own database."""
    p = tmp_path_factory.mktemp("src") / "src.db"
    r = run(["scripts/import_data.py"], {"SPONSOROS_DB": str(p), "DATABASE_URL": ""})
    assert r.returncode == 0, r.stderr[-500:]
    r = run(["scripts/seed_demo.py"], {"SPONSOROS_DB": str(p), "DATABASE_URL": ""})
    assert r.returncode == 0, r.stderr[-500:]
    return p


def migrate(src, schema, *extra):
    return run(["scripts/migrate_sqlite_to_postgres.py", "--source", str(src), "--target-url", URL, "--schema", schema, *extra])


def test_migration_copies_everything_and_is_idempotent(sqlite_source, schema):
    r = migrate(sqlite_source, schema)
    assert r.returncode == 0 and "VERIFIED: 31 tables" in r.stdout, r.stdout + r.stderr
    again = migrate(sqlite_source, schema)
    assert again.returncode == 0 and "nothing to do" in again.stdout         # repeat run: no duplicates, no changes
    import psycopg
    with psycopg.connect(URL) as c:
        assert c.execute(f'SELECT COUNT(*) FROM "{schema}".a_opportunities').fetchone()[0] == 82
        assert c.execute(f'SELECT COUNT(*) FROM "{schema}".h_interactions').fetchone()[0] == 950      # de-duplicated historical rows


def test_migration_refuses_to_overwrite_different_data_without_force(sqlite_source, schema):
    assert migrate(sqlite_source, schema).returncode == 0
    import psycopg
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute(f"INSERT INTO \"{schema}\".a_tasks (id, title) VALUES ('TSK-9999', 'user edit that must survive')")
    r = migrate(sqlite_source, schema)
    assert r.returncode == 4 and "ABORTED" in r.stdout
    with psycopg.connect(URL) as c:
        assert c.execute(f"SELECT COUNT(*) FROM \"{schema}\".a_tasks WHERE id='TSK-9999'").fetchone()[0] == 1   # untouched
    assert migrate(sqlite_source, schema, "--force").returncode == 0                                          # explicit replace works


def test_analytics_identical_on_sqlite_and_postgres(sqlite_source, schema):
    assert migrate(sqlite_source, schema).returncode == 0
    r = run(["scripts/compare_backends.py", "--sqlite", str(sqlite_source), "--pg-url", URL, "--schema", schema])
    assert r.returncode == 0 and "IDENTICAL" in r.stdout, r.stdout[-1500:] + r.stderr[-800:]


def test_restart_keeps_data_and_does_not_reseed(sqlite_source, schema):
    """Simulates a Render restart: a brand-new process starts against the same database."""
    assert migrate(sqlite_source, schema).returncode == 0
    code = """
import json, sys
from fastapi.testclient import TestClient
from backend.app.main import app
with TestClient(app) as c:
    if sys.argv[1] == 'write':
        r = c.post('/api/active/tasks', json={'title': 'persistence probe ZZ'}); assert r.status_code == 200
        r = c.post('/api/planner/scenarios', json={'name': 'ZZ probe', 'inputs': c.get('/api/planner/presets').json()['base']}); assert r.status_code == 200
    t = c.get('/api/active/tasks').json()
    print(json.dumps({'tasks': t['stats']['total'], 'has_probe': any(x['title'] == 'persistence probe ZZ' for x in t['tasks']),
                      'scenarios': len(c.get('/api/planner/scenarios').json()), 'opps': len(c.get('/api/active/opportunities').json()), 'health': c.get('/api/health').json()}))
"""
    env = {"DATABASE_URL": URL, "SPONSOROS_PG_SCHEMA": schema}
    w = run(["-c", code, "write"], env); assert w.returncode == 0, w.stderr[-800:]
    first = json.loads(w.stdout.strip().splitlines()[-1])
    assert first["tasks"] == 15 and first["has_probe"] and first["scenarios"] == 1 and first["health"]["database"] == "postgresql"
    for _ in range(2):                                           # two more "restarts": data stays, nothing duplicated or reset
        r = run(["-c", code, "read"], env); assert r.returncode == 0, r.stderr[-800:]
        j = json.loads(r.stdout.strip().splitlines()[-1])
        assert j["tasks"] == 15 and j["has_probe"] and j["scenarios"] == 1 and j["opps"] == 82 and j["health"]["database_ok"] is True


def test_fresh_empty_database_bootstraps_once(schema):
    """First boot of an empty Supabase project: tables, historical import and demo seed are created exactly once."""
    code = """
import json
from fastapi.testclient import TestClient
from backend.app.main import app
with TestClient(app) as c:
    print(json.dumps({'opps': len(c.get('/api/active/opportunities').json()), 'brands': len(c.get('/api/historical/brands').json())}))
"""
    env = {"DATABASE_URL": URL, "SPONSOROS_PG_SCHEMA": schema}
    outs = []
    for _ in range(2):
        r = run(["-c", code], env); assert r.returncode == 0, r.stderr[-800:]
        outs.append(json.loads(r.stdout.strip().splitlines()[-1]))
    assert outs[0] == outs[1] == {"opps": 82, "brands": 180}


def test_bad_url_fails_fast_with_clear_message():
    r = run(["-c", "import backend.app.config"], {"DATABASE_URL": "postgresql://postgres.x:[pw]@h.supabase.com:6543/postgres"})
    assert r.returncode != 0 and "square brackets" in r.stderr and "pw" not in r.stderr.replace("password", "")
