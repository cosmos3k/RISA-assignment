"""The in-memory snapshot cache must never serve stale data (works on SQLite and PostgreSQL)."""
from backend.app import database
from backend.app.database import cached_rows, cached_rows_many, db, get_meta, rows, set_meta


def test_committed_write_invalidates_snapshot(client):
    with db() as c:
        before = len(cached_rows(c, "SELECT * FROM a_tasks"))
    r = client.post("/api/active/tasks", json={"title": "cache probe one"})
    assert r.status_code == 200
    with db() as c:
        assert len(cached_rows(c, "SELECT * FROM a_tasks")) == before + 1
    assert client.get("/api/active/tasks").json()["stats"]["total"] == before + 1


def test_read_your_own_uncommitted_write_in_same_transaction(client):
    with db() as c:
        cached_rows(c, "SELECT * FROM meta")                       # warm the cache
        set_meta(c, "cache_probe", "v1")
        assert get_meta(c, "cache_probe") == "v1"                  # not hidden by a stale snapshot
        set_meta(c, "cache_probe", "v2")
        assert get_meta(c, "cache_probe") == "v2"
    with db() as c:
        assert get_meta(c, "cache_probe") == "v2"


def test_rolled_back_write_is_not_visible_and_does_not_poison_cache(client):
    with db() as c:
        n = len(cached_rows(c, "SELECT * FROM a_tasks"))
    try:
        with db() as c:
            c.execute("INSERT INTO a_tasks (id, title) VALUES ('TSK-8888', 'rolled back')")
            assert len(cached_rows(c, "SELECT * FROM a_tasks")) == n + 1
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass
    with db() as c:
        assert len(cached_rows(c, "SELECT * FROM a_tasks")) == n


def test_parallel_loader_equals_sequential_reads(client):
    sqls = ["SELECT * FROM a_team", "SELECT * FROM a_campaigns ORDER BY COALESCE(rank, 99), id", "SELECT * FROM a_sponsors", "SELECT * FROM a_opportunities",
            "SELECT * FROM a_payments", "SELECT * FROM a_receipts", "SELECT * FROM a_tasks", "SELECT * FROM h_brands"]
    database.bump_version()                                        # force cache misses so the (parallel) loader really runs
    with db() as c:
        many = cached_rows_many(c, sqls)
        direct = [rows(c, q) for q in sqls]
    assert many == direct


def test_ui_visible_numbers_change_immediately_after_a_write(client):
    cash0 = client.get("/api/active/overview").json()["kpis"]["gross_verified_cash"]
    opp = client.get("/api/active/opportunities", params={"stage": "signed", "support_type": "cash"}).json()[0]
    assert client.post("/api/active/receipts/quick", json={"opportunity_id": opp["id"], "amount": 12345, "verified": 1}).status_code == 200
    assert client.get("/api/active/overview").json()["kpis"]["gross_verified_cash"] == cash0 + 12345   # no stale cache
    client.put("/api/active/settings", json={"target_case": "stretch"})
    assert client.get("/api/active/overview").json()["target_cash"] == 4_725_000
