"""Cross-checks of analytics definitions."""
from backend.app.database import db


def ov(client):
    return client.get("/api/active/overview").json()


def test_kpis_are_derived_from_records(client):
    o = ov(client)
    with db() as c:
        verified = c.execute("SELECT COALESCE(SUM(amount),0) FROM a_receipts WHERE verified=1 AND receipt_date<='2027-01-04'").fetchone()[0]
        signed = c.execute("SELECT COALESCE(SUM(signed_value),0) FROM a_opportunities WHERE stage='signed' AND support_type='cash'").fetchone()[0]
    assert o["kpis"]["gross_verified_cash"] == verified and o["kpis"]["signed_cash_value"] == signed
    assert o["kpis"]["outstanding_receivables"] == signed - verified


def test_as_of_date_controls_state_not_computer_clock(client):
    client.put("/api/active/settings", json={"as_of_date": "2026-12-20"})
    early = ov(client)
    assert early["campaign_day"] == 20 and early["kpis"]["gross_verified_cash"] < 290000  # later receipts not leaked
    assert early["kpis"]["overdue_payment_count"] <= 4
    client.put("/api/active/settings", json={"as_of_date": "2027-01-04"})
    assert ov(client)["campaign_day"] == 35


def test_target_case_switch(client):
    assert ov(client)["target_cash"] == 2_805_000
    client.put("/api/active/settings", json={"target_case": "stretch"})
    o = ov(client)
    assert o["target_cash"] == 4_725_000 and o["target_reconciles"] and o["inkind_target"] == 500000
    assert o["funnel"]["stages"][0]["plan"] == 300


def test_funnel_uses_exact_plan_ratios(client):
    s = ov(client)["funnel"]["stages"]
    assert s[1]["conv_plan"] == 100 / 240 and s[2]["conv_plan"] == 60 / 100 and s[3]["conv_plan"] == 30 / 60


def test_historical_and_active_not_mixed(client):
    h = client.get("/api/historical/summary").json()["kpis"]
    a = ov(client)["kpis"]
    assert h["confirmed_cash_value_inr"] == 2_000_000 and a["signed_cash_value"] != h["confirmed_cash_value_inr"]
    assert h["verified_cash_received_inr"] is None


def test_validation_errors(client):
    assert client.post("/api/active/tasks", json={"title": ""}).status_code == 422
    assert client.post("/api/active/opportunities", json={"sponsor_id": "NOPE", "campaign_id": "CMP-01"}).status_code == 404
    assert client.patch("/api/active/opportunities/OPP-0001", json={"proposed_value": -5}).status_code == 422
    assert client.put("/api/active/settings", json={"as_of_date": "not-a-date"}).status_code == 422


def test_qualification_score(client):
    cs = client.get("/api/active/sponsors").json()
    sid = cs[0]["id"]
    client.patch(f"/api/active/sponsors/{sid}", json={"s_alignment": 5, "s_payment_probability": 5, "s_budget_potential": 5, "s_accessibility": 5, "s_feasibility": 5, "s_compliance": 5})
    s = client.get(f"/api/active/sponsors/{sid}").json()["sponsor"]
    assert s["score"] == 100.0 and s["class"] == "high" and s["scores_simulated"] == 0
    client.patch(f"/api/active/sponsors/{sid}", json={"s_alignment": 1, "s_payment_probability": 1, "s_budget_potential": 1, "s_accessibility": 1, "s_feasibility": 1, "s_compliance": 1})
    assert client.get(f"/api/active/sponsors/{sid}").json()["sponsor"]["score"] == 20.0
