"""Public-deployment protection: writes need the evaluator access code; reading stays open."""
import pytest

from backend.app import config
from backend.app.api import access


@pytest.fixture()
def locked(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "eval-code-123")
    access._writes.clear()
    return client


H = {"x-access-code": "eval-code-123"}


def test_reads_stay_open_without_code(locked):
    for u in ["/api/health", "/api/active/overview", "/api/active/finance", "/api/active/tasks", "/api/active/sponsors", "/api/historical/summary", "/api/planner/presets", "/api/methodology", "/api/config"]:
        assert locked.get(u).status_code == 200, u
    assert locked.get("/api/access/status").json() == {"write_protected": True, "authorized": False}
    assert locked.get("/api/access/status", headers=H).json() == {"write_protected": True, "authorized": True}


@pytest.mark.parametrize("method,url,body", [
    ("post", "/api/active/tasks", {"title": "intruder task"}),
    ("post", "/api/active/receipts/quick", {"opportunity_id": "OPP-0001", "amount": 100}),
    ("post", "/api/active/reset-demo", {"confirm": "RESET"}),
    ("post", "/api/active/opportunities", {"sponsor_id": "SPN-0001", "campaign_id": "CMP-01"}),
    ("put", "/api/active/settings", {"as_of_date": "2027-01-10"}),
    ("patch", "/api/active/campaigns/CMP-01", {"budget": 1}),
    ("delete", "/api/active/tasks/TSK-0001", None),
    ("post", "/api/planner/scenarios", {"name": "x", "inputs": {}}),
    ("post", "/api/active/decisions", {"campaign_id": "CMP-01", "decision": "stop", "reasoning": "nope"}),
    ("post", "/api/copilot/tasks/confirm", {"proposal_id": "abcd1234"}),
])
def test_every_write_is_blocked_without_or_with_wrong_code(locked, method, url, body):
    call = getattr(locked, method)
    kw = {} if body is None else {"json": body}
    assert call(url, **kw).status_code == 401
    r = call(url, headers={"x-access-code": "wrong"}, **kw)
    assert r.status_code == 401 and r.json()["detail"]["code"] == "access_required"


def test_blocked_writes_change_nothing(locked):
    before = locked.get("/api/active/tasks").json()["stats"]["total"], locked.get("/api/active/overview").json()["kpis"]["gross_verified_cash"]
    locked.post("/api/active/tasks", json={"title": "intruder task"})
    locked.post("/api/active/reset-demo", json={"confirm": "RESET"})
    locked.put("/api/active/settings", json={"as_of_date": "2027-02-01"})
    assert (locked.get("/api/active/tasks").json()["stats"]["total"], locked.get("/api/active/overview").json()["kpis"]["gross_verified_cash"]) == before
    assert locked.get("/api/active/settings").json()["as_of_date"] == "2027-01-04"


def test_correct_code_allows_writes(locked):
    r = locked.post("/api/active/tasks", json={"title": "evaluator task"}, headers=H)
    assert r.status_code == 200
    assert locked.delete(f"/api/active/tasks/{r.json()['id']}", headers=H).status_code == 200


def test_pure_calculator_is_exempt(locked):
    p = locked.get("/api/planner/presets").json()["base"]
    assert locked.post("/api/planner/calc", json=p).status_code == 200  # stores nothing


def test_copilot_needs_code_too(locked):
    assert locked.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hello"}]}).status_code == 401


def test_write_rate_limit(locked, monkeypatch):
    monkeypatch.setattr(access, "WRITES_PER_MINUTE", 5)
    codes = [locked.put("/api/active/settings", json={"target_case": "base"}, headers={**H, "x-forwarded-for": "7.7.7.7"}).status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[-1] == 429


def test_no_code_configured_means_open_for_local_dev(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "")
    assert client.get("/api/access/status").json() == {"write_protected": False, "authorized": True}
    assert client.post("/api/active/tasks", json={"title": "local task"}).status_code == 200


def test_health_reports_backend_without_secrets(client):
    j = client.get("/api/health").json()
    assert j["status"] == "ok" and j["database"] in ("sqlite", "postgresql") and j["database_ok"] is True
    assert set(j) == {"status", "database", "database_ok"}   # no host / user / url


def test_malformed_database_url_gives_clear_error_without_leaking_it():
    from backend.app.config import DatabaseConfigError, _clean_database_url
    with pytest.raises(DatabaseConfigError) as e:
        _clean_database_url("postgresql://postgres.abc:[Sup3rSecret]@aws-0-x.pooler.supabase.com:5432/postgres")
    assert "square brackets" in str(e.value) and "Sup3rSecret" not in str(e.value)
    with pytest.raises(DatabaseConfigError):
        _clean_database_url("mysql://x:y@h/db")
    assert _clean_database_url("postgres://u:p@h:6543/postgres").startswith("postgresql://")
    assert _clean_database_url("") == ""
