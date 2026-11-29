"""Tests 6 and 7: experiment logic and insight-to-task."""
from backend.app.database import db


def exps(client):
    return {e["campaign_key"]: e for e in client.get("/api/active/experiments").json()["experiments"]}


def agency(e, aid):
    return next(p for p in e["partners"] if p["partner_id"] == aid)


def test_aggregator_stop_then_scale(client):  # Test 6
    e = exps(client)["aggregators"]
    weak = agency(e, "AGY-0002")
    assert weak["qualified"] == 1 and weak["status"] == "stop"  # 1 qualified after 14 days -> Stop
    # change the underlying records: make it 5 qualified inside its window
    with db() as c:
        opps = c.execute("SELECT id FROM a_opportunities WHERE agency_id='AGY-0002' ORDER BY id").fetchall()
        for i in range(4):
            c.execute("INSERT INTO a_sponsors (id,name,industry,pursuit,owner_id,campaign_id,simulated) VALUES (?,?,?,?,?,?,1)", (f"SPN-9{i}", f"Extra {i}", "FMCG & Beverages", "cash", "T03", "CMP-02"))
            c.execute("INSERT INTO a_opportunities (id,sponsor_id,campaign_id,name,support_type,stage,proposed_value,owner_id,created_date,stage_entered_date,qualified_date,agency_id,simulated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)",
                      (f"OPP-9{i}", f"SPN-9{i}", "CMP-02", f"Extra {i}", "cash", "discovery", 60000, "T03", "2026-12-10", "2026-12-10", "2026-12-10", "AGY-0002"))
    again = agency(exps(client)["aggregators"], "AGY-0002")
    assert again["qualified"] == 5 and again["status"] == "scale"
    # ...but commercial guardrails can block scaling: duplicate attribution flagged
    client.patch("/api/active/agencies/AGY-0002", json={"duplicate_attribution_flag": 1})
    blocked = agency(exps(client)["aggregators"], "AGY-0002")
    assert blocked["status"] == "change" and blocked["blocked"] and "Duplicate" in " ".join(g["name"] for g in blocked["guardrails"])


def test_one_weak_partner_does_not_stop_strategy(client):
    e = exps(client)["aggregators"]
    assert e["status"] in ("change", "scale") and e["status"] != "stop"
    t = exps(client)["talent"]
    assert agency(t, "TAL-0003")["status"] == "stop" and t["status"] != "stop"


def test_thresholds_use_exact_values(client):
    assert exps(client)["alumni"]["current_value"] == 11 / 19  # no rounding
    from backend.app.services.experiments import _classify
    assert _classify(0.5, 0.5, 0.25) == "scale" and _classify(0.4999999, 0.5, 0.25) == "change" and _classify(0.25, 0.5, 0.25) == "change" and _classify(0.2499, 0.5, 0.25) == "stop"
    assert _classify(5, 5, 2) == "scale" and _classify(4, 5, 2) == "change" and _classify(2, 5, 2) == "change" and _classify(1, 5, 2) == "stop" and _classify(0, 5, 2) == "stop"
    assert _classify(3, 3, 1) == "scale" and _classify(2, 3, 1) == "change" and _classify(0, 3, 1) == "stop"


def test_insufficient_sample_does_not_decide(client):
    with db() as c:  # drop matured introductions below the minimum of 10
        c.execute("DELETE FROM a_interactions WHERE type='introduction' AND id IN (SELECT id FROM a_interactions WHERE type='introduction' ORDER BY id LIMIT 12)")
    e = exps(client)["alumni"]
    assert e["status"] == "insufficient_evidence" and e["matured_sample"] < 10


def test_no_decision_before_review_day(client):
    client.put("/api/active/settings", json={"as_of_date": "2026-12-10"})  # Day 10 < review Day 14
    e = exps(client)["alumni"]
    assert e["status"] == "collecting_data"
    client.put("/api/active/settings", json={"as_of_date": "2026-12-03"})
    assert exps(client)["inkind"]["status"] == "collecting_data"


def test_inkind_is_coverage_not_cash(client):
    e = exps(client)["inkind"]
    assert abs(e["current_value"] - 270000 / 700000) < 1e-9 and e["status"] == "change"


def test_insight_to_task_workflow(client):  # Test 7
    ins = client.get("/api/active/insights").json()["insights"]
    stop = next(i for i in ins if i["kind"] == "partner" and "STOP" in i["title"])
    assert stop["task"]["title"] and stop["task"]["due_date"] and stop["task"]["priority"]
    assert stop["observed"] and stop["threshold"] and stop["why"] and stop["records"]
    n0 = len(client.get("/api/active/tasks").json()["tasks"])
    r = client.post("/api/active/tasks", json={**stop["task"], "insight_key": stop["key"]})
    assert r.status_code == 200
    tid = r.json()["id"]
    assert len(client.get("/api/active/tasks").json()["tasks"]) == n0 + 1
    again = next(i for i in client.get("/api/active/insights").json()["insights"] if i["key"] == stop["key"])
    assert again["task_exists"] and again["existing_task_id"] == tid
    assert client.post("/api/active/tasks", json={**stop["task"], "insight_key": stop["key"]}).status_code == 409  # no duplicates
    before = client.get("/api/active/overview").json()["kpis"]
    assert client.patch(f"/api/active/tasks/{tid}", json={"status": "completed"}).status_code == 200
    t = next(x for x in client.get("/api/active/tasks").json()["tasks"] if x["id"] == tid)
    assert t["status"] == "completed" and t["completed_date"]
    assert client.get("/api/active/overview").json()["kpis"]["gross_verified_cash"] == before["gross_verified_cash"]  # completing a task never changes revenue


def test_guardrails_fire(client):
    kinds = {i["kind"] for i in client.get("/api/active/insights").json()["insights"]}
    assert {"guardrail", "velocity", "payment", "inkind", "budget"} <= kinds
    ov = client.get("/api/active/overview").json()
    assert ov["forecast"]["pipeline_health_breached"] == (ov["kpis"]["projected_final_cash"] < 0.9 * 2_805_000)


def test_decision_logging(client):
    camp = client.get("/api/active/campaigns").json()["campaigns"][0]
    r = client.post("/api/active/decisions", json={"campaign_id": camp["id"], "decision": "scale", "reasoning": "Meets Day-14 threshold with 19 matured intros"})
    assert r.status_code == 200
    assert any(d["decision"] == "scale" for d in client.get("/api/active/campaigns").json()["decisions"])
    assert client.post("/api/active/decisions", json={"campaign_id": camp["id"], "decision": "scale", "reasoning": ""}).status_code == 422


def test_budget_warning_and_campaign_edit(client):
    camp = client.get("/api/active/campaigns").json()["campaigns"][0]
    assert client.get("/api/active/campaigns").json()["over_cap"] is False
    client.patch(f"/api/active/campaigns/{camp['id']}", json={"budget": 80000})
    d = client.get("/api/active/campaigns").json()
    assert d["over_cap"] is True and d["warnings"]
    client.patch(f"/api/active/campaigns/{camp['id']}", json={"status": "paused"})
    assert next(c for c in client.get("/api/active/campaigns").json()["campaigns"] if c["id"] == camp["id"])["status"] == "paused"
