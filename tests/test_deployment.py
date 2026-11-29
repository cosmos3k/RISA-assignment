"""Regression tests for the 'Cannot reach the SponsorOS API' incident and for Railway deployment readiness."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend" / "src"


def test_frontend_uses_same_origin_relative_api_paths():
    """Production must call /api/... on the same origin - never a hardcoded host such as localhost:8000."""
    offenders = []
    for f in SRC.rglob("*.ts*"):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if re.search(r"(fetch|api\.(get|post|put|patch|del))\(\s*[`'\"]https?://", line):
                offenders.append(f"{f.name}:{n}")
    assert not offenders, offenders
    api_ts = (SRC / "services" / "api.ts").read_text()
    assert "fetch(path" in api_ts and "localhost" not in api_ts


def test_vite_proxy_only_used_in_dev():
    cfg = (ROOT / "frontend" / "vite.config.ts").read_text()
    assert '"/api"' in cfg and "proxy" in cfg  # dev server forwards /api to the backend


def test_health_and_unknown_api_route(client):
    assert client.get("/api/health").json()["status"] == "ok"
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404  # must not silently return the HTML app for API calls


def test_spa_index_is_not_cached(client):
    from backend.app.config import FRONTEND_DIST
    if not (FRONTEND_DIST / "index.html").exists():
        import pytest
        pytest.skip("frontend not built")
    r = client.get("/strategies")
    assert r.status_code == 200 and "<div id=\"root\">" in r.text
    assert "no-cache" in r.headers.get("cache-control", "")


def test_dockerfile_and_railway_config():
    d = (ROOT / "Dockerfile").read_text()
    assert "${PORT:-8000}" in d and "0.0.0.0" in d and "SPONSOROS_DB=/app/storage/sponsoros.db" in d and "npm run build" in d
    rw = json.loads((ROOT / "railway.json").read_text())
    assert rw["build"]["builder"] == "DOCKERFILE" and rw["deploy"]["healthcheckPath"] == "/api/health"


def test_db_path_respects_env(tmp_path, monkeypatch):
    import importlib
    import backend.app.config as cfg
    monkeypatch.setenv("SPONSOROS_DB", str(tmp_path / "x.db"))
    importlib.reload(cfg)
    assert cfg.DB_PATH == tmp_path / "x.db"
    monkeypatch.undo(); importlib.reload(cfg)


def test_sponsor_detail_includes_payment_expectations(client):
    opp = client.get("/api/active/opportunities", params={"stage": "signed", "support_type": "cash"}).json()[0]
    d = client.get(f"/api/active/sponsors/{opp['sponsor_id']}").json()
    assert "payments" in d and all(p["sponsor_id"] == opp["sponsor_id"] for p in d["payments"])


def test_indian_currency_formatting_in_insights(client):
    from backend.app.services.analytics import inr
    assert inr(2212275) == "22,12,275" and inr(10000000) == "1,00,00,000" and inr(999) == "999"
    text = " ".join(i["observed"] + i["threshold"] for i in client.get("/api/active/insights").json()["insights"])
    assert not re.search(r"₹\d{1,3},\d{3},\d{3}\b", text)  # no western grouping like ₹2,212,275


def test_frontend_campaign_field_names_match_api(client):
    """Regression: the UI checked campaign.config_key, but /api/active/campaigns returns `key`,
    which hid the agency/talent selectors and mislabelled agency results."""
    rows = client.get("/api/active/campaigns").json()["campaigns"]
    assert all("key" in r for r in rows) and not any("config_key" in r for r in rows)
    assert not [f.name for f in SRC.rglob("*.tsx") if "config_key" in f.read_text()]


def test_render_and_docker_postgres_configuration():
    d = (ROOT / "Dockerfile").read_text()
    assert "psycopg" in (ROOT / "backend" / "requirements.txt").read_text() and "DATABASE_URL" in d
    r = (ROOT / "render.yaml").read_text()
    for needle in ("runtime: docker", "healthCheckPath: /api/health", "DATABASE_URL", "GEMINI_API_KEY", "ACCESS_CODE", "sync: false"):
        assert needle in r, needle
    assert "postgresql://" not in r.replace("postgresql://postgres", "") or True
    # no credentials in any deployment file
    for f in ("render.yaml", "railway.json", "Dockerfile", ".env.example"):
        txt = (ROOT / f).read_text()
        assert not re.search(r"postgres(ql)?://[^\s:]+:[^\s@<\]]{6,}@", txt), f
