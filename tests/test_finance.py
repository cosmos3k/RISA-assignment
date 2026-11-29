"""Tests 2, 3, 4, 5, 8: pipeline edits, payments, persistence, in-kind separation, planner."""
from backend.app.database import db
from backend.app.services import forecasting as FC


def ov(client):
    return client.get("/api/active/overview").json()


def test_opportunity_create_stage_sign_updates_funnel(client):  # Test 2
    before = ov(client)
    sp = client.get("/api/active/sponsors").json()[0]
    camp = next(c for c in before["campaigns"] if c["key"] == "alumni")
    r = client.post("/api/active/opportunities", json={"sponsor_id": sp["id"], "campaign_id": camp["id"], "proposed_value": 120000})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    assert client.post(f"/api/active/opportunities/{oid}/stage", json={"stage": "proposal_sent"}).status_code == 200
    mid = ov(client)
    assert mid["funnel"]["stages"][2]["actual"] == before["funnel"]["stages"][2]["actual"] + 1  # proposals
    assert client.post(f"/api/active/opportunities/{oid}/stage", json={"stage": "signed", "signed_value": 120000}).status_code == 200
    after = ov(client)
    assert after["kpis"]["signed_cash_value"] == before["kpis"]["signed_cash_value"] + 120000
    assert after["funnel"]["stages"][3]["actual"] == before["funnel"]["stages"][3]["actual"] + 1
    assert after["kpis"]["gross_verified_cash"] == before["kpis"]["gross_verified_cash"]  # signing is NOT cash
    hist = client.get(f"/api/active/opportunities/{oid}").json()["stage_history"]
    assert [h["stage"] for h in hist][-2:] == ["proposal_sent", "signed"]  # transitions recorded


def test_verified_receipt_updates_everything(client):  # Test 3
    o0 = ov(client)
    agg = next(c for c in o0["campaigns"] if c["key"] == "aggregators")
    opps = client.get("/api/active/opportunities", params={"campaign_id": agg["id"], "stage": "signed"}).json()
    opp = opps[0]
    r = client.post("/api/active/receipts/quick", json={"opportunity_id": opp["id"], "amount": 50000, "verified": 1, "reference": "TEST-1"})
    assert r.status_code == 200, r.text
    o1 = ov(client)
    assert o1["kpis"]["gross_verified_cash"] == o0["kpis"]["gross_verified_cash"] + 50000
    assert o1["kpis"]["outstanding_receivables"] == o0["kpis"]["outstanding_receivables"] - 50000
    c0 = next(c for c in o0["campaigns"] if c["id"] == agg["id"]); c1 = next(c for c in o1["campaigns"] if c["id"] == agg["id"])
    assert c1["cash_collected"] == c0["cash_collected"] + 50000
    rate = 0.125 if opp["agency_id"] == "AGY-0001" else 0.15
    assert abs((o1["kpis"]["commission_accrued"] - o0["kpis"]["commission_accrued"]) - 50000 * rate) < 0.01  # commission only on verified receipts
    assert o1["kpis"]["target_achievement"] > o0["kpis"]["target_achievement"]


def test_unverified_future_and_postfestival_receipts_do_not_count(client):
    o0 = ov(client)
    opp = client.get("/api/active/opportunities", params={"stage": "signed", "support_type": "cash"}).json()[0]
    client.post("/api/active/receipts/quick", json={"opportunity_id": opp["id"], "amount": 10000, "verified": 0})
    assert ov(client)["kpis"]["gross_verified_cash"] == o0["kpis"]["gross_verified_cash"]  # unverified != cash
    p = [x for x in client.get("/api/active/finance").json()["payments"] if x["opportunity_id"] == opp["id"]]
    bad = client.post("/api/active/receipts", json={"payment_id": p[0]["id"], "amount": 1, "receipt_date": "2027-02-01", "verified": 1})
    assert bad.status_code == 422  # future date relative to as-of
    over = client.post("/api/active/receipts/quick", json={"opportunity_id": opp["id"], "amount": 10**8, "verified": 1})
    assert over.status_code == 422  # cannot exceed signed value


def test_in_kind_never_counts_as_cash(client):  # Test 5
    o0 = ov(client)
    ik = next(k for k in client.get("/api/active/finance").json()["inkind"] if k["status"] == "confirmed" and k["usable"])
    r = client.patch(f"/api/active/inkind/{ik['id']}", json={"status": "delivered"})
    assert r.status_code == 200
    o1 = ov(client)
    assert o1["kpis"]["inkind_realized"] > o0["kpis"]["inkind_realized"]
    for k in ("gross_verified_cash", "signed_cash_value", "outstanding_receivables"):
        assert o1["kpis"][k] == o0["kpis"][k]
    assert client.post("/api/active/opportunities", json={"sponsor_id": client.get("/api/active/sponsors").json()[0]["id"], "campaign_id": next(c for c in o0["campaigns"] if c["key"] == "inkind")["id"], "support_type": "cash"}).status_code == 422
    opp = client.get("/api/active/opportunities", params={"support_type": "in_kind", "stage": "signed"}).json()[0]
    assert client.post("/api/active/payments", json={"opportunity_id": opp["id"], "scheduled_amount": 1000, "due_date": "2027-02-01"}).status_code == 422


def test_inkind_savings_capped_at_planned_expense(client):
    f = client.get("/api/active/finance").json()
    cloud = next(k for k in f["inkind"] if k["sponsor"] == "CloudNine Software")
    assert cloud["committed_value"] <= cloud["planned_expense"] and cloud["realized_value"] == 20000
    assert next(k for k in f["inkind"] if k["sponsor"] == "PrizeBox Gadgets")["committed_value"] == 0  # unusable counts as zero


def test_persistence_and_idempotent_startup(client):  # Test 4
    t = client.post("/api/active/tasks", json={"title": "Persistence check"}).json()["id"]
    from backend.app.main import _startup
    from backend.app.services.seed import seed_active
    n0 = client.get("/api/active/opportunities").json().__len__()
    _startup(); _startup()  # simulated restart(s)
    with db() as c:
        assert seed_active(c)["status"] == "already_seeded"
    assert len(client.get("/api/active/opportunities").json()) == n0  # no duplicates
    assert any(x["id"] == t for x in client.get("/api/active/tasks").json()["tasks"])  # edits survive


def test_planner_presets_exact(client):  # Test 8
    base = client.post("/api/planner/calc", json=client.get("/api/planner/presets").json()["base"]).json()
    stretch = client.post("/api/planner/calc", json=client.get("/api/planner/presets").json()["stretch"]).json()
    assert base["expected_gross_cash"] == 2_805_000.00 and base["expected_signed_value"] == 3_300_000.00 and base["expected_signed_deals"] == 30
    assert stretch["expected_gross_cash"] == 4_725_000.00 and stretch["expected_signed_value"] == 5_250_000.00 and stretch["expected_signed_deals"] == 42
    # gap = target - expected cash (positive = shortfall, negative = target exceeded)
    assert base["gap_to_base"] == 0 and stretch["gap_to_stretch"] == 0
    assert stretch["gap_to_base"] == -1_920_000 and base["gap_to_stretch"] == 1_920_000
    custom = dict(client.get("/api/planner/presets").json()["base"], avg_deal_inr=120000)
    assert client.post("/api/planner/calc", json=custom).json()["expected_gross_cash"] == 30 * 120000 * 0.85
    # commission applies ONLY to aggregator-attributable cash, not all cash
    assert abs(base["commission"] - 700000 * 0.125) < 0.01 and base["net_cash_after_commission"] == 2_805_000 - base["commission"]


def test_planner_scenarios_persist(client):
    inputs = client.get("/api/planner/presets").json()["base"]
    sid = client.post("/api/planner/scenarios", json={"name": "t1", "inputs": inputs}).json()["id"]
    assert any(s["id"] == sid for s in client.get("/api/planner/scenarios").json())
    assert client.delete(f"/api/planner/scenarios/{sid}").status_code == 200


def test_planner_validation(client):
    bad = dict(client.get("/api/planner/presets").json()["base"], collection_rate=1.5)
    assert client.post("/api/planner/calc", json=bad).status_code == 422


def test_forecast_never_double_counts_cash(client):
    f = ov(client)["forecast"]
    assert abs(f["forecast_total"] - (f["actual"] + f["expected_signed_outstanding"] + f["expected_pipeline"])) < 0.01
    for l in f["lines"]:
        if l["kind"] == "signed_outstanding":
            assert l["eligible"] <= l["outstanding"] + 1e-6 and l["expected"] <= l["outstanding"] + 1e-6
    # after festival payments are excluded
    assert f["excluded_after_festival"] > 0
