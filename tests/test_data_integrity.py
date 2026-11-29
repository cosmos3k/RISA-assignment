"""Test 1 (historical data) and Test 9 (integrity)."""
from backend.app.database import db, rows
from backend.app.services import historical as H


def test_import_counts_and_dedup(client):
    v = {r["sheet"]: r for r in H.validation_report()}
    assert v["Brands"]["raw_rows"] == 180 and v["Sponsor contacts"]["raw_rows"] == 270 and v["Sponsor campaigns"]["raw_rows"] == 6
    assert v["Sponsor interactions"]["raw_rows"] == 953 and v["Sponsor interactions"]["unique_rows"] == 950
    assert v["Brand qualification"]["raw_rows"] == 434 and v["Partner opportunities"]["raw_rows"] == 58
    assert v["Opportunity history"]["raw_rows"] == 230 and v["Opportunity history"]["unique_rows"] == 228
    assert v["Sponsor activations"]["raw_rows"] == 3


def test_slide1_benchmarks_recomputed_from_workbook(client):
    s = H.summary()
    k = {f["stage"]: f["count"] for f in s["funnel"]}
    assert k["Brands (prospects)"] == 180
    assert k["Conversations (positive reply)"] == 74
    assert k["Cash proposals (proposal stage or later)"] == 42
    assert k["Confirmed cash deals"] == 20
    kp = s["kpis"]
    assert kp["confirmed_cash_value_inr"] == 2_000_000 and kp["avg_confirmed_cash_deal_inr"] == 100_000 and kp["max_confirmed_cash_deal_inr"] == 200_000
    assert round(kp["median_confirmation_days"], 1) == 10.1 and kp["window_days"] == 87


def test_cash_received_is_not_invented(client):
    assert H.summary()["kpis"]["verified_cash_received_inr"] is None  # N/A, not 0
    assert H.summary()["kpis"]["confirmed_all_support_value_inr"] > H.summary()["kpis"]["confirmed_cash_value_inr"]  # in-kind kept separate


def test_deprioritized_claim_verified(client):
    chk = H.deprioritized_check()
    assert chk["opportunities"] == 33 and chk["confirmed"] == 0 and chk["verified"]


def test_no_future_leakage_in_snapshots(client):
    early = H.summary("2025-02-10")
    final = H.summary()
    assert early["kpis"]["confirmed_partnerships_all"] < final["kpis"]["confirmed_partnerships_all"]
    assert early["kpis"]["brands"] <= final["kpis"]["brands"]
    # snapshot must not include any interaction/state after cutoff
    with db() as c:
        assert all(r["effective_at"] <= "2025-02-10 23:59:59" for r in H.opportunity_history("O001", "2025-02-10"))


def test_historical_and_active_are_separate_stores(client):
    with db() as c:
        assert c.execute("SELECT COUNT(*) FROM h_opportunities").fetchone()[0] == 58
        assert c.execute("SELECT COUNT(*) FROM a_opportunities WHERE simulated=0").fetchone()[0] == 0  # every active record flagged simulated


def test_active_reset_never_touches_historical(client):
    before = H.summary()["kpis"]
    client.post("/api/active/reset-demo", json={"confirm": "RESET"})
    assert H.summary()["kpis"] == before


def test_reset_requires_confirmation(client):
    assert client.post("/api/active/reset-demo", json={"confirm": "no"}).status_code == 400


def test_zero_denominators_do_not_crash(client):
    from backend.app.services import analytics as A
    assert A.safe_div(5, 0) is None
    with db() as c:
        for t in ["a_opportunities", "a_payments", "a_receipts", "a_inkind", "a_interactions", "a_agencies", "a_talent", "a_tasks"]:
            c.execute(f"DELETE FROM {t}")
    r = client.get("/api/active/overview")
    assert r.status_code == 200 and r.json()["kpis"]["gross_verified_cash"] == 0
    assert client.get("/api/active/experiments").status_code == 200 and client.get("/api/active/insights").status_code == 200
    assert client.get("/api/active/tasks").json()["stats"]["completion_rate"] is None  # N/A not 0


def test_config_reconciles_to_targets():
    from backend.app.config import strategy
    s = strategy()
    for case, key in (("base", "base_target_inr"), ("stretch", "stretch_target_inr")):
        cash = sum(c[key] for c in s["campaigns"] if c["type"] == "cash" and c["rank"])
        assert cash == s["cases"][case]["target_cash_inr"]
    assert sum(c["budget_inr"] for c in s["campaigns"]) == s["budget"]["direct_total_inr"]
    assert abs(sum(c["weight"] for c in s["qualification"]["criteria"]) - 1) < 1e-9
