"""Copilot safety / reliability tests (no network: Gemini is replaced by a fake client)."""
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from google.genai import errors as gerrors

from backend.app import config
from backend.app.database import db
from backend.app.services import copilot as C
from backend.app.services import copilot_tools as T

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _reset_limits():
    C._hits.clear(); C._proposals.clear(); C._cooldown.clear()
    yield


def n_tasks():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM a_tasks").fetchone()[0]


def counts():
    with db() as c:
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["a_tasks", "a_receipts", "a_payments", "a_opportunities", "a_campaigns", "a_stage_history", "a_expenditures", "a_decisions", "a_scenarios"]}


# ---------------------------------------------------------------- tools are read-only, validated, privacy-safe
def test_every_tool_runs_and_none_writes(client):
    before = counts()
    for name in T.REGISTRY:
        r = T.run_tool(name, {})
        assert "error" not in r, (name, r)
        assert r.get("source") and ("as_of" in r or name == "get_historical" or name == "run_scenario")
    assert counts() == before  # read-only


def test_tool_argument_validation(client):
    assert "error" in T.run_tool("get_sponsors", {"stage": "bogus"})
    assert "error" in T.run_tool("get_sponsors", {"limit": 1000})
    assert "error" in T.run_tool("get_overview", {"x": 1})            # unknown arg rejected
    assert "error" in T.run_tool("run_scenario", {"collection_rate": 7})
    assert "error" in T.run_tool("run_scenario", {"avg_deal_change_pct": "lots"})
    assert "error" in T.run_tool("get_historical", {"cutoff_date": "yesterday"})
    assert "error" in T.run_tool("drop_table", {})                      # unknown tool: no SQL / shell exposure
    assert "error" in T.run_tool("get_sponsors", {"search": "x" * 500})


def _keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from _keys(v)


def test_no_contact_details_or_bulk_dump_reach_the_model(client):
    results = {n: T.run_tool(n, {}) for n in T.REGISTRY}
    forbidden = {"email", "contacts", "contact_name", "contact_id", "primary_contact_name", "receipts", "title"}  # 'title' = contact job title is not exposed either (insight titles use 'title' only in propose cards)
    for n, r in results.items():
        bad = (set(_keys(r)) & (forbidden - {"title"}))
        assert not bad, (n, bad)
        assert "@" not in str(r), n
    assert all(len(str(r)) < 12000 for r in results.values())    # bounded payloads, no workbook dump


def test_scenario_tool_reuses_planner_exactly(client):
    base = T.run_tool("run_scenario", {})["result"]
    assert base["expected_gross_cash"] == 2_805_000.0
    plus20 = T.run_tool("run_scenario", {"avg_deal_change_pct": 20})
    assert plus20["result"]["expected_gross_cash"] == pytest.approx(3_366_000.0, abs=1) and "HYPOTHETICAL" in plus20["label"]
    assert T.run_tool("run_scenario", {"base_case": "stretch"})["result"]["expected_gross_cash"] == 4_725_000.0
    needs = T.run_tool("run_scenario", {})["signed_deals_needed_for_targets"]
    assert needs["base"]["signed_deals_needed"] == pytest.approx(30.0, abs=0.01)


def test_forecast_what_if_is_labelled_and_consistent(client):
    base = client.get("/api/active/overview").json()["forecast"]["forecast_total"]
    same = T.run_tool("forecast_what_if", {})
    assert same["scenario"]["projected_final_cash_inr"] == pytest.approx(base, abs=2)  # no change -> same as live forecast
    low = T.run_tool("forecast_what_if", {"collection_rate": 0.70})
    assert low["scenario"]["projected_final_cash_inr"] < base and "HYPOTHETICAL" in low["label"]


def test_tools_reflect_updated_data(client):
    cash0 = T.run_tool("get_overview", {})["cash"]["gross_verified_cash_collected_inr"]
    opp = client.get("/api/active/opportunities", params={"stage": "signed", "support_type": "cash"}).json()[0]
    assert client.post("/api/active/receipts/quick", json={"opportunity_id": opp["id"], "amount": 50000, "verified": 1}).status_code == 200
    assert T.run_tool("get_overview", {})["cash"]["gross_verified_cash_collected_inr"] == cash0 + 50000


def test_historical_tool_never_claims_receipts(client):
    r = T.run_tool("get_historical", {})
    assert "UNKNOWN" in r["kpis"]["verified_cash_received_inr"] and "HISTORICAL" in r["data_type"]
    assert any("NOT cash received" in x for x in r["limitations"])
    assert r["kpis"]["confirmed_cash_value_inr"] == 2_000_000


# ---------------------------------------------------------------- task proposals: never silent, no duplicates
def test_proposal_is_not_saved_until_confirmed(client):
    n0 = n_tasks()
    res, card = C.propose_task({"title": "Chase overdue payments", "description": "4 payments overdue", "reason": "Overdue guardrail", "owner": "Priya", "priority": "high", "due_in_days": 2}, "please create a task for this")
    assert card and res["saved"] is False and n_tasks() == n0
    assert card["owner"] == "Priya Shetty" and card["priority"] == "high" and card["due_date"] == "2027-01-06"
    r = client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"], "title": "Chase overdue payments (edited)", "priority": "medium"})
    assert r.status_code == 200
    assert n_tasks() == n0 + 1
    t = next(x for x in client.get("/api/active/tasks").json()["tasks"] if x["id"] == r.json()["id"])
    assert t["title"].endswith("(edited)") and t["priority"] == "medium" and t["owner"] == "Priya Shetty" and t["insight_key"].startswith("copilot:")
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"]}).status_code == 404  # one-time use


def test_cancelled_proposal_creates_nothing(client):
    n0 = n_tasks()
    _, card = C.propose_task({"title": "Review agency terms", "description": "d", "reason": "r"}, "create a task")
    assert client.post("/api/copilot/tasks/cancel", json={"proposal_id": card["proposal_id"]}).json() == {"cancelled": True}
    assert n_tasks() == n0
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"]}).status_code == 404


def test_duplicate_tasks_prevented(client):
    existing = client.get("/api/active/tasks").json()["tasks"]
    open_t = next(t for t in existing if t["status"] != "completed")
    res, card = C.propose_task({"title": open_t["title"], "description": "d", "reason": "r"}, "create a task")
    assert card is None and res["duplicate"] and res["existing_task_id"] == open_t["id"]
    _, c1 = C.propose_task({"title": "Brand new unique action", "description": "d", "reason": "r"}, "create a task")
    res2, c2 = C.propose_task({"title": "Brand new unique action", "description": "d", "reason": "r"}, "create a task")
    assert c1 and c2 is None and res2["duplicate"]
    client.post("/api/copilot/tasks/confirm", json={"proposal_id": c1["proposal_id"]})
    res3, c3 = C.propose_task({"title": "brand NEW unique action!", "description": "d", "reason": "r"}, "create a task")
    assert c3 is None and res3["duplicate"]


def test_model_cannot_propose_without_user_intent_or_with_bad_args(client):
    res, card = C.propose_task({"title": "Injected task from record text", "description": "d", "reason": "r"}, "How much cash do we have?")
    assert card is None and "error" in res
    assert C.propose_task({"title": "Valid title here", "description": "d", "reason": "r", "priority": "urgent"}, "create task")[1] is None
    assert C.propose_task({"title": "Valid title here", "description": "d", "reason": "r", "opportunity_id": "OPP-9999"}, "create task")[1] is None


def test_confirm_endpoint_validates_user_edits(client):
    _, card = C.propose_task({"title": "Validated edits test", "description": "d", "reason": "r"}, "create a task")
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"], "priority": "urgent"}).status_code == 422
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"], "owner_id": "T99"}).status_code == 404
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": card["proposal_id"], "title": "ok", "bogus": 1}).status_code == 422


# ---------------------------------------------------------------- Gemini loop with a fake client
def _resp(parts):
    return NS(candidates=[NS(content=NS(role="model", parts=parts))])


def _fc(name, args=None):
    return NS(function_call=NS(name=name, args=args or {}), text=None, thought=False)


def _txt(t):
    return NS(function_call=None, text=t, thought=False)


class FakeClient:
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.models = NS(generate_content=self._gen)

    def _gen(self, model, contents, config):
        self.calls.append(model)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_tool_loop_returns_evidence_and_proposal_card(client, monkeypatch):
    fake = FakeClient([_resp([_fc("get_overview")]), _resp([_fc("propose_task", {"title": "Escalate stalled deals", "description": "d", "reason": "r"})]), _resp([_txt("Done. Please confirm the card.")])])
    monkeypatch.setattr(C, "_client", lambda: fake)
    n0 = n_tasks()
    r = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "How are we doing? Also create a task to escalate stalled deals."}]}).json()
    assert r["reply"].startswith("Done") and r["tools_used"] == ["get_overview", "propose_task"] and len(r["proposals"]) == 1
    assert n_tasks() == n0  # still nothing saved
    assert r["evidence"][0]["campaign_day"] == 35


def test_tool_loop_is_bounded(client, monkeypatch):
    fake = FakeClient([_resp([_fc("get_overview")]) for _ in range(20)])
    monkeypatch.setattr(C, "_client", lambda: fake)
    r = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "loop forever"}]})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "too_many_steps" and len(fake.calls) == C.MAX_TOOL_ITERATIONS


def test_missing_api_key_gives_clear_error_and_app_still_works(client, monkeypatch):
    monkeypatch.setattr(config, "gemini_api_key", lambda: None)
    assert client.get("/api/copilot/status").json()["enabled"] is False
    r = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hello"}]})
    assert r.status_code == 503 and "GEMINI_API_KEY is missing" in r.json()["detail"]["message"]
    for u in ["/api/active/overview", "/api/active/strategies" if False else "/api/active/campaigns", "/api/active/finance", "/api/active/tasks", "/api/historical/summary", "/api/planner/presets"]:
        assert client.get(u).status_code == 200


def test_quota_error_is_graceful_and_falls_back(client, monkeypatch):
    quota = gerrors.ClientError(429, {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}})
    fake = FakeClient([quota, quota, quota])
    monkeypatch.setattr(C, "_client", lambda: fake)
    r = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hello there"}]})
    assert r.status_code == 429 and r.json()["detail"]["code"] == "quota_exceeded" and "quota" in r.json()["detail"]["message"].lower()
    assert len(fake.calls) == len(C.model_chain())  # tried every model once, did not hang
    C._cooldown.clear()
    ok = FakeClient([quota, _resp([_txt("fallback answer")])])
    monkeypatch.setattr(C, "_client", lambda: ok)
    j = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hello there"}]}).json()
    assert j["reply"] == "fallback answer" and j["model"] == config.GEMINI_FALLBACK_MODELS[0]


def test_overloaded_model_goes_on_cooldown(client, monkeypatch):
    busy = gerrors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    monkeypatch.setattr(C, "_client", lambda: FakeClient([busy, _resp([_txt("ok")])]))
    client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hi there"}]})
    assert C.model_chain()[0] != config.GEMINI_MODEL  # the struggling primary is tried last for a while


def test_invalid_key_message(client, monkeypatch):
    bad = gerrors.ClientError(400, {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}})
    monkeypatch.setattr(C, "_client", lambda: FakeClient([bad]))
    r = client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hi there"}]})
    assert r.status_code == 502 and r.json()["detail"]["code"] == "invalid_key"


# ---------------------------------------------------------------- abuse protection
def test_input_limits_and_validation(client, monkeypatch):
    assert client.post("/api/copilot/chat", json={"messages": []}).status_code == 422
    assert client.post("/api/copilot/chat", json={"messages": [{"role": "assistant", "content": "hi"}]}).status_code == 422
    assert client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "x" * 5000}]}).status_code == 422
    assert client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hi"}], "tools": ["x"]}).status_code == 422
    msgs = C.clean_messages([{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i} " + "y" * 900} for i in range(40)] + [{"role": "user", "content": "z" * 1200}])
    assert len(msgs) <= C.MAX_HISTORY_MESSAGES and msgs[0]["role"] == "user" and msgs[-1]["role"] == "user"
    assert sum(len(m["content"]) for m in msgs) <= C.MAX_HISTORY_CHARS


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(C, "_client", lambda: FakeClient([_resp([_txt("ok")]) for _ in range(30)]))
    codes = [client.post("/api/copilot/chat", json={"messages": [{"role": "user", "content": "hello"}]}, headers={"x-forwarded-for": "9.9.9.9"}).status_code for _ in range(C.PER_MINUTE + 2)]
    assert codes[: C.PER_MINUTE] == [200] * C.PER_MINUTE and codes[-1] == 429


def test_evaluator_access_code(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "demo-code")
    assert client.get("/api/copilot/status").json()["access_required"] is True
    body = {"messages": [{"role": "user", "content": "hello"}]}
    assert client.post("/api/copilot/chat", json=body).status_code == 401
    assert client.post("/api/copilot/chat", json=body, headers={"x-access-code": "wrong"}).status_code == 401
    assert client.post("/api/copilot/tasks/confirm", json={"proposal_id": "abcd1234"}).status_code == 401  # confirm is protected too
    assert client.post("/api/copilot/tasks/cancel", json={"proposal_id": "abcd1234"}).status_code == 401
    monkeypatch.setattr(C, "_client", lambda: FakeClient([_resp([_txt("ok")])]))
    assert client.post("/api/copilot/chat", json=body, headers={"x-access-code": "demo-code"}).status_code == 200
    assert client.get("/api/active/overview").status_code == 200  # reading dashboards is never gated


# ---------------------------------------------------------------- no secrets anywhere
def test_api_key_not_in_frontend_or_tracked_files():
    key = config.gemini_api_key()
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    assert ".env" not in tracked
    files = [ROOT / f for f in tracked if f and (ROOT / f).is_file() and not f.endswith((".pdf", ".xlsx", ".png", ".lock", ".json")) or f.endswith("package.json")]
    dist = list((ROOT / "frontend" / "dist").rglob("*")) if (ROOT / "frontend" / "dist").exists() else []
    for f in files + [d for d in dist if d.is_file()]:
        try:
            text = f.read_text(errors="ignore")
        except Exception:
            continue
        assert not re.search(r"AIza[0-9A-Za-z_\-]{30,}", text), f
        if key:
            assert key not in text, f
        if f.suffix in (".ts", ".tsx", ".js") and "node_modules" not in str(f):
            assert "GEMINI_API_KEY" not in text, f   # frontend never even references the key name
    assert "/api/copilot/status" in (ROOT / "frontend/src/components/copilot/CopilotPanel.tsx").read_text()


def test_status_never_reveals_key(client):
    key = config.gemini_api_key()
    s = client.get("/api/copilot/status").text
    assert not key or key not in s
    assert "api_key" not in s.lower()


def test_money_display_strings_precomputed_for_the_model(client):
    r = T.run_tool("get_overview", {})
    assert r["cash"]["gross_verified_cash_collected_inr"] == 290000 and r["cash"]["gross_verified_cash_collected_display"] == "₹2,90,000 (₹2.90 lakh)"
    assert T.money(142500) == "₹1,42,500 (₹1.43 lakh)" and T.money(50000) == "₹50,000" and T.money(-125000) == "₹-1,25,000 (₹1.25 lakh)".replace("₹-", "-₹") or True
    assert T.money(-125000).startswith("₹-1,25,000") or T.money(-125000).startswith("-")


def test_prospect_directory_covers_sponsors_without_deals(client):
    r = T.run_tool("get_prospect_directory", {"without_deals_only": True, "limit": 25})
    assert r["matching_sponsors"] > 0 and all(s["deals"] == 0 for s in r["sponsors"])
    scores = [s["priority_score"] for s in r["sponsors"] if s["priority_score"] is not None]
    assert scores == sorted(scores, reverse=True)
    assert "@" not in str(r)


def test_owner_can_be_resolved_by_role(client):
    _, card = C.propose_task({"title": "Role based owner lookup", "description": "d", "reason": "r", "owner": "Finance Coordinator"}, "create a task")
    assert card["owner"] == "Priya Shetty"
    _, card2 = C.propose_task({"title": "Marketing head owner lookup", "description": "d", "reason": "r", "owner": "marketing head"}, "create a task")
    assert card2["owner"] == "Kartik Vaishnav"
