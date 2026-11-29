"""Read-only, validated tools exposed to the AI copilot (Gemini function calling).

Design rules
* Every tool wraps an EXISTING service (analytics / forecasting / experiments / recommendations / historical / planner);
  no calculation is duplicated here, and no tool can write to the database. Tasks are only *proposed* (see copilot.py).
* Arguments are validated against the declared JSON schema (types, ranges, enums, unknown keys rejected).
* No raw SQL, no shell, no workbook dump. Contact e-mails / names are never returned.
* Strings are clipped and every result is labelled with its source module and the simulated as-of date.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Callable

from ..config import strategy
from ..database import db
from . import analytics as A
from . import experiments as EX
from . import forecasting as FC
from . import historical as H
from . import recommendations as RC


class ToolArgError(ValueError):
    pass


STR_MAX = 160
FORBIDDEN_KEYS = {"email", "contacts", "contact_name", "contact_id", "primary_contact_name", "receipts", "evidence", "lines"}


def money(v: float) -> str:
    """Indian-format rupees plus a lakh form, e.g. '₹1,42,500 (₹1.43 lakh)'. Precomputed so the model never reformats raw numbers."""
    s = f"₹{A.inr(v)}"
    return s + (f" (₹{abs(v) / 1e5:.2f} lakh)" if abs(v) >= 1e5 else "")


def clip(x: Any, depth: int = 0) -> Any:
    """Recursively shorten strings, drop contact / bulk fields and add *_display strings for every *_inr amount."""
    if isinstance(x, str):
        return x if len(x) <= STR_MAX else x[: STR_MAX - 1] + "…"
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        out = {k: clip(v, depth + 1) for k, v in x.items() if k not in FORBIDDEN_KEYS}
        for k, v in list(out.items()):
            if k.endswith("_inr") and isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k[:-4] + "_display"] = money(v)
        return out
    if isinstance(x, (list, tuple)):
        return [clip(v, depth + 1) for v in x[:60]]
    return x


# ----------------------------------------------------------------------------- validation
def validate_args(args: dict | None, schema: dict) -> dict:
    args = dict(args or {})
    props = schema.get("properties", {})
    unknown = set(args) - set(props)
    if unknown:
        raise ToolArgError(f"unknown argument(s): {', '.join(sorted(unknown))}")
    out: dict[str, Any] = {}
    for k, spec in props.items():
        if k not in args or args[k] is None:
            continue
        v, t = args[k], spec["type"]
        if t == "string":
            lim = spec.get("maxLength", 120)
            if not isinstance(v, str) or len(v) > lim:
                raise ToolArgError(f"{k} must be a string up to {lim} characters")
            if "enum" in spec and v not in spec["enum"]:
                raise ToolArgError(f"{k} must be one of {spec['enum']}")
        elif t in ("integer", "number"):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ToolArgError(f"{k} must be a number")
            if t == "integer":
                if float(v) != int(v):
                    raise ToolArgError(f"{k} must be a whole number")
                v = int(v)
            if "minimum" in spec and v < spec["minimum"] or "maximum" in spec and v > spec["maximum"]:
                raise ToolArgError(f"{k} must be between {spec.get('minimum')} and {spec.get('maximum')}")
        elif t == "boolean":
            if not isinstance(v, bool):
                raise ToolArgError(f"{k} must be true or false")
        out[k] = v
    for r in schema.get("required", []):
        if r not in out:
            raise ToolArgError(f"missing required argument: {r}")
    return out


def _s(desc: str, enum: list[str] | None = None) -> dict:
    d: dict = {"type": "string", "description": desc}
    if enum:
        d["enum"] = enum
    return d


def _n(desc: str, lo: float | None = None, hi: float | None = None, integer: bool = False) -> dict:
    d: dict = {"type": "integer" if integer else "number", "description": desc}
    if lo is not None:
        d["minimum"] = lo
    if hi is not None:
        d["maximum"] = hi
    return d


STRATEGY_KEYS = ["alumni", "aggregators", "inkind", "talent", "inbound", "support"]
STRAT_DESC = "Growth strategy key: alumni (1 Alumni & Faculty), aggregators (2 Commission aggregators), inkind (3 In-kind), talent (4 Talent & Creators), inbound (5 Inbound), support (supporting outreach)"


def _meta(ctx: A.Ctx, source: str) -> dict:
    return {"source": source, "as_of": ctx.as_of.isoformat(), "campaign_day": ctx.campaign_day, "days_to_festival": ctx.days_to_festival,
            "data_type": "simulated CampusFest Mumbai campaign (database records)", "target_case": ctx.case}


def _find_strategy(ctx: A.Ctx, key: str | None) -> dict | None:
    if not key:
        return None
    c = ctx.camp_key.get(key)
    if not c:
        raise ToolArgError(f"unknown strategy '{key}'")
    return c


# ----------------------------------------------------------------------------- tools
def t_get_overview(ctx: A.Ctx, a: dict) -> dict:
    fin, fc, fn = A.finance_summary(ctx), FC.forecast(ctx), A.funnel(ctx)
    tgt = ctx.cfg["cases"][ctx.case]["target_cash_inr"]
    return {**_meta(ctx, "Overview analytics (analytics.finance_summary / forecasting.forecast)"),
            "targets": {"base_cash_inr": ctx.cfg["cases"]["base"]["target_cash_inr"], "stretch_cash_inr": ctx.cfg["cases"]["stretch"]["target_cash_inr"], "selected_target_inr": tgt},
            "cash": {"gross_verified_cash_collected_inr": fin["gross_verified_cash"], "signed_cash_value_inr": fin["signed_cash_value"], "outstanding_receivables_inr": fin["outstanding_receivables"],
                     "overdue_payments": fin["overdue_payment_count"], "overdue_amount_inr": fin["overdue_amount"], "commission_accrued_inr": fin["commission_accrued"], "commission_paid_inr": fin["commission_paid"],
                     "net_cash_after_commission_inr": fin["net_cash_after_commission"], "direct_campaign_spend_inr": fin["direct_campaign_spend"],
                     "target_achievement": A.safe_div(fin["gross_verified_cash"], tgt)},
            "forecast": {"projected_final_cash_inr": fc["forecast_total"], "gap_to_selected_target_inr": fc["gap_to_target"], "vs_base_target": fc["vs_base"], "pipeline_health_alarm": fc["pipeline_health_breached"],
                         "alarm_threshold_inr": fc["pipeline_health_threshold"]},
            "in_kind_not_cash": {"committed_savings_inr": fin["inkind_committed"], "realized_savings_inr": fin["inkind_realized"], "target_inr": ctx.cfg["cases"][ctx.case]["inkind_savings_inr"]},
            "bottleneck": A.bottleneck(fn),
            "definitions": "Cash = verified receipts dated on/before as-of and before festival opening. Signed value and scheduled payments are not cash. In-kind savings are not cash."}


def t_get_funnel(ctx: A.Ctx, a: dict) -> dict:
    fn = A.funnel(ctx)
    return {**_meta(ctx, "Funnel analytics (analytics.funnel)"), "stages": fn["stages"], "cash_collected_inr": fn["cash_collected"], "cash_plan_inr": fn["cash_plan"], "bottleneck": A.bottleneck(fn),
            "note": "conv_plan is the exact planned stage ratio; plan counts are for the full 90-day campaign, so actuals mid-campaign are naturally below plan."}


def t_get_strategies(ctx: A.Ctx, a: dict) -> dict:
    perf = A.campaign_performance(ctx)
    key = a.get("strategy")
    _find_strategy(ctx, key)
    rows = []
    for p in perf:
        if key and p["key"] != key:
            continue
        inkind = p["type"] == "in_kind"
        spent = p["spent"]
        row = {"key": p["key"], "rank": p["rank"], "name": p["name"], "type": "in-kind (cost saved, NOT cash)" if inkind else "cash", "status": p["status"], "owner": p["owner"],
               "days": f"{p['start_day']}-{p['end_day']}", "base_target_inr": p["base_target"], "stretch_target_inr": p["stretch_target"], "selected_target_inr": p["target"],
               "budget_inr": p["budget"], "spent_inr": spent, "budget_utilization": p["budget_utilization"], "qualified_opportunities": p["qualified_opportunities"], "open_opportunities": p["open_opportunities"],
               "signed_deals": p["signed_deals"], "primary_kpi": p["primary_kpi"], "leading_kpi": p["leading_kpi"], "decision": p["recommendation"], "decision_status": p["experiment_status"], "risk": p["risk"], "resources": p["resources"]}
        if inkind:
            row.update({"committed_savings_inr": p["committed_savings"], "realized_savings_inr": p["realized_savings"], "savings_per_rupee_spent": A.safe_div(p["committed_savings"], spent)})
        else:
            row.update({"cash_collected_inr": p["cash_collected"], "signed_value_inr": p["signed_value"], "commission_accrued_inr": p["commission_accrued"], "net_cash_inr": p["net_cash"],
                        "target_achievement": p["achievement"], "projected_cash_inr": p["forecast"], "projected_achievement": p.get("forecast_achievement"),
                        "cash_collected_per_rupee_spent": A.safe_div(p["cash_collected"], spent), "projected_cash_per_rupee_budget": A.safe_div(p["forecast"], p["budget"])})
        rows.append(row)
    sort = a.get("sort_by", "rank")
    keyf = {"rank": lambda r: (r["rank"] or 99), "cash_collected": lambda r: -(r.get("cash_collected_inr") or 0), "projected_cash": lambda r: -(r.get("projected_cash_inr") or 0),
            "cash_per_rupee": lambda r: -(r.get("cash_collected_per_rupee_spent") or -1), "achievement": lambda r: -(r.get("target_achievement") or 0)}[sort]
    return {**_meta(ctx, "Growth strategy analytics (analytics.campaign_performance)"), "sorted_by": sort, "strategies": sorted(rows, key=keyf),
            "total_budget_cap_inr": ctx.cfg["budget"]["direct_total_inr"], "note": "Cash and in-kind are never added together. Early in a campaign, cash per rupee is low because most payments are scheduled later."}


def t_get_experiments(ctx: A.Ctx, a: dict) -> dict:
    key = a.get("strategy")
    _find_strategy(ctx, key)
    out = []
    for e in EX.evaluate_all(ctx):
        if key and e["campaign_key"] != key:
            continue
        out.append({"strategy": e["campaign_name"], "key": e["campaign_key"], "hypothesis": e["hypothesis"], "metric": e["metric_name"], "current_value": e["value_display"], "sample_size": e["sample_size"],
                    "evaluated_or_matured": e["matured_sample"], "minimum_sample": e["min_sample"], "thresholds": e["thresholds"], "decision": e["recommendation"], "decision_status": e["status"],
                    "why": e["explanation"], "recommended_action": e["action"], "must_validate_before_scaling": e["validate"], "guardrail_checks": e["guardrails"], "segments": e["breakdown"],
                    "partners": [{k: p[k] for k in ("partner", "qualified", "status", "note", "window_end", "blocked") if k in p} | {"guardrails": p.get("guardrails")} for p in e["partners"]],
                    "start_date": e["start_date"], "review_date": e["review_date"], "decision_due": e["needs_decision"], "last_logged_decision": e["last_decision"]})
    return {**_meta(ctx, "Experiment engine (experiments.evaluate_all) - thresholds from the strategy presentation, Slide 3"), "experiments": out,
            "rules": "Thresholds apply only after the review day/window and with the minimum sample; one weak partner never stops a whole strategy."}


def t_get_sponsors(ctx: A.Ctx, a: dict) -> dict:
    from ..api import active as API
    sp_scores = {s["id"]: API._score(s) for s in ctx.sponsors.values()}
    key = a.get("strategy")
    camp = _find_strategy(ctx, key)
    search = (a.get("search") or "").lower()
    rows = []
    for o in ctx.opps:
        r = API._opp_row(ctx, o)
        if camp and o["campaign_id"] != camp["id"]: continue
        if a.get("stage") and o["stage"] != a["stage"]: continue
        if a.get("owner") and a["owner"].lower() not in (r["owner"] or "").lower(): continue
        if a.get("industry") and a["industry"].lower() not in (r["industry"] or "").lower(): continue
        if a.get("support_type") and o["support_type"] != a["support_type"]: continue
        if a.get("stalled_only") and not r["stalled"]: continue
        if search and search not in (r["sponsor"] or "").lower(): continue
        v = (o["signed_value"] if o["stage"] == "signed" else o["proposed_value"]) or 0
        if "min_value_inr" in a and v < a["min_value_inr"]: continue
        sc = sp_scores.get(o["sponsor_id"], {})
        rows.append({"opportunity_id": o["id"], "sponsor": r["sponsor"], "industry": r["industry"], "strategy": r["campaign"], "stage": o["stage"], "support_type": o["support_type"], "value_inr": v,
                     "owner": r["owner"], "stage_age_days": r["stage_age_days"], "stalled_over_14_days": r["stalled"], "next_action": o["next_action"], "expected_close": o["expected_close"],
                     "priority_score": sc.get("score"), "priority_class": sc.get("class"), "agency": r["agency"], "talent_partner": r["talent"]})
    sort = a.get("sort_by", "value")
    rows.sort(key={"value": lambda r: -r["value_inr"], "stage_age": lambda r: -(r["stage_age_days"] or 0), "score": lambda r: -(r["priority_score"] or -1)}[sort])
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["stage"]] = counts.get(r["stage"], 0) + 1
    lim = a.get("limit", 10)
    return {**_meta(ctx, "Sponsor pipeline (opportunity records; contact details are never shared)"), "matching_deals": len(rows), "count_by_stage": counts, "deals": rows[:lim], "sorted_by": sort,
            "note": "priority_score is the weighted 1-5 qualification model (0-100); scores flagged simulated are placeholders."}


def t_get_payments(ctx: A.Ctx, a: dict) -> dict:
    f = a.get("filter", "all")
    pays = ctx.payment_rows()
    sel = [p for p in pays if f == "all" or (f == "overdue" and p["overdue"]) or (f == "upcoming" and not p["overdue"] and p["status"] != "paid" and not p["due_after_festival"])
           or (f == "at_risk" and p["at_risk"]) or (f == "awaiting_verification" and p["status"] == "pending_verification")]
    sel.sort(key=lambda p: p["due_date"])
    fin = A.finance_summary(ctx)
    return {**_meta(ctx, "Collections (analytics.payment_rows)"), "filter": f, "matching_payments": len(sel), "matching_outstanding_inr": sum(p["outstanding"] for p in sel),
            "payments": [{"payment_id": p["id"], "sponsor": p["sponsor"], "strategy": p["campaign"], "scheduled_inr": p["scheduled_amount"], "due_date": p["due_date"], "verified_received_inr": p["verified_received"],
                          "outstanding_inr": p["outstanding"], "status": p["status"], "days_overdue": p["days_overdue"], "due_after_festival": p["due_after_festival"], "note": p["note"]} for p in sel[: a.get("limit", 10)]],
            "totals": {"gross_verified_cash_inr": fin["gross_verified_cash"], "outstanding_receivables_inr": fin["outstanding_receivables"], "overdue_amount_inr": fin["overdue_amount"],
                       "unscheduled_signed_value_inr": fin["unscheduled_signed_value"]}}


def t_get_agencies(ctx: A.Ctx, a: dict) -> dict:
    from ..api import active as API
    f = API.finance()
    exp = next((e for e in EX.evaluate_all(ctx) if e["campaign_key"] == "aggregators"), None)
    part = {p["partner_id"]: p for p in (exp["partners"] if exp else [])}
    out = []
    for ag in f["agencies"]:
        p = part.get(ag["id"], {})
        out.append({"agency": ag["name"], "commission_rate": ag["rate"], "opportunities": ag["opportunities"], "signed_value_inr": ag["signed_value"], "verified_cash_brought_inr": ag["attributable_verified"],
                    "commission_accrued_inr": ag["accrued"], "commission_paid_inr": ag["paid"], "commission_owed_inr": ag["owed"], "net_cash_after_commission_inr": ag["net_cash"],
                    "duplicate_attribution_flag": bool(ag["duplicate_attribution_flag"]), "onboarded": ag["onboarded_date"], "qualified_opportunities_in_first_14_days": p.get("qualified"),
                    "pilot_decision": p.get("status"), "pilot_note": p.get("note"), "guardrails": p.get("guardrails")})
    talent = []
    texp = next((e for e in EX.evaluate_all(ctx) if e["campaign_key"] == "talent"), None)
    for p in (texp["partners"] if texp else []):
        talent.append({"talent_partner": p["partner"], "qualified_referrals_14_days": p["qualified"], "decision": p["status"], "note": p.get("note")})
    return {**_meta(ctx, "Aggregator commissions (api.finance) + pilot results (experiments)"), "agencies": out, "talent_partners": talent,
            "rules": "Commission is calculated only on verified cash receipts of agency-sourced deals (default 12.5%, ceiling 15%). Thresholds: Scale >=5 qualified opportunities in 14 days, Change 2-4, Stop 0-1."}


def t_get_tasks(ctx: A.Ctx, a: dict) -> dict:
    from ..api import active as API
    t = API.tasks(status=a.get("status"), owner_id=None, campaign_id=None, priority=a.get("priority"), search="")
    rows = t["tasks"]
    if a.get("overdue_only"):
        rows = [r for r in rows if r["overdue"]]
    if a.get("owner"):
        rows = [r for r in rows if a["owner"].lower() in (r["owner"] or "").lower()]
    if a.get("strategy"):
        c = _find_strategy(ctx, a["strategy"])
        rows = [r for r in rows if r["campaign_id"] == c["id"]]
    return {**_meta(ctx, "Task management (a_tasks)"), "stats": t["stats"], "matching_tasks": len(rows),
            "tasks": [{"task_id": r["id"], "title": r["title"], "owner": r["owner"], "strategy": r["campaign"], "priority": r["priority"], "due_date": r["due_date"], "status": r["status"],
                       "overdue": r["overdue"], "from_recommendation": bool(r["insight_key"])} for r in rows[: a.get("limit", 15)]]}


def t_get_forecast(ctx: A.Ctx, a: dict) -> dict:
    fc = FC.forecast(ctx)
    signed = ctx.signed_cash_opps()
    avg = A.safe_div(sum(o["signed_value"] for o in signed), len(signed))
    gap_base = fc["base_target"] - fc["forecast_total"]
    est = None
    if avg and gap_base > 0:
        est = gap_base / (avg * fc["collection_rate"])
    per = {cid: {k: round(v) for k, v in d.items()} for cid, d in FC.by_campaign(ctx).items()}
    names = {c["id"]: c["name"] for c in ctx.campaigns}
    return {**_meta(ctx, "Forecast (forecasting.forecast)"), "verified_cash_collected_inr": fc["actual"], "expected_from_signed_outstanding_inr": fc["expected_signed_outstanding"], "expected_from_open_pipeline_inr": fc["expected_pipeline"],
            "projected_final_cash_inr": fc["forecast_total"], "selected_target_inr": fc["target"], "gap_to_selected_target_inr": fc["gap_to_target"], "base_target_inr": fc["base_target"], "gap_to_base_inr": gap_base,
            "projected_vs_base": fc["vs_base"], "pipeline_health_alarm": fc["pipeline_health_breached"], "excluded_because_due_after_festival_inr": fc["excluded_after_festival"],
            "assumptions": {"collection_rate": fc["collection_rate"], "stage_probabilities": fc["stage_probabilities"], "note": "Proposed planning assumptions, not historical rates."},
            "expected_open_pipeline_by_stage_inr": fc["by_stage"], "by_strategy": {names.get(k, k): v for k, v in per.items()},
            "estimate_additional_signed_deals_needed_for_base": None if est is None else {"deals": round(est, 1), "assumes_average_signed_deal_inr": round(avg), "label": "rough estimate (ignores timing)"},
            "definition": fc["definition"]}


def t_get_budget(ctx: A.Ctx, a: dict) -> dict:
    perf = A.campaign_performance(ctx)
    rows = [{"strategy": p["name"], "key": p["key"], "owner": p["owner"], "resources": p["resources"], "days": f"{p['start_day']}-{p['end_day']}", "budget_inr": p["budget"], "spent_inr": p["spent"],
             "remaining_inr": (p["budget"] or 0) - p["spent"], "utilization": p["budget_utilization"], "over_budget": p["spent"] > (p["budget"] or 0)} for p in perf]
    cap = ctx.cfg["budget"]["direct_total_inr"]
    return {**_meta(ctx, "Budget and resources (campaign records)"), "strategies": rows, "total_allocated_inr": sum(r["budget_inr"] or 0 for r in rows), "total_spent_inr": sum(r["spent_inr"] for r in rows), "budget_cap_inr": cap,
            "team": {"sponsorship_executives": 6, "marketing_head": 1, "finance_coordinator": 1, "design_support": 1}, "commission_note": "Agency commission is separate from the direct budget (default 12.5%, range 10-15%)."}


def t_get_inkind(ctx: A.Ctx, a: dict) -> dict:
    rows = ctx.inkind_rows()
    planned = sum(p["amount"] for p in ctx.planned.values())
    ex = next((e for e in EX.evaluate_all(ctx) if e["campaign_key"] == "inkind"), None)
    return {**_meta(ctx, "In-kind tracker (a_inkind, a_planned_expenses)"), "label": "IN-KIND COST SAVINGS - NOT CASH SPONSORSHIP REVENUE",
            "committed_savings_inr": sum(r["committed_value"] for r in rows), "realized_savings_inr": sum(r["realized_value"] for r in rows), "target_inr": ctx.cfg["cases"][ctx.case]["inkind_savings_inr"],
            "planned_expenses_targeted_inr": planned, "coverage": ex["value_display"] if ex else None, "decision": ex["recommendation"] if ex else None,
            "commitments": [{"sponsor": r["sponsor"], "category": r["category"], "planned_expense_inr": r["planned_expense"], "validated_value_inr": r["validated_value"], "committed_saving_inr": r["committed_value"],
                             "status": r["status"], "usable": bool(r["usable"]), "delivery_deadline": r["delivery_deadline"], "days_to_deadline": r["days_to_deadline"], "realized_inr": r["realized_value"], "note": r["notes"]} for r in rows],
            "rules": "Savings are capped at the planned expense they replace; unusable items count as zero; committed is not realized until delivered."}


def t_get_insights(ctx: A.Ctx, a: dict) -> dict:
    ins = RC.generate(ctx)
    if a.get("severity"):
        ins = [i for i in ins if i["severity"] == a["severity"]]
    if a.get("kind"):
        ins = [i for i in ins if i["kind"] == a["kind"]]
    return {**_meta(ctx, "Performance Insights engine (recommendations.generate) - deterministic rules, not AI"), "total_matching": len(ins),
            "insights": [{"insight_key": i["key"], "kind": i["kind"], "severity": i["severity"], "title": i["title"], "observed": i["observed"], "rule": i["threshold"], "why": i["why"],
                          "suggested_action": i["action"], "task_already_exists": i["task_exists"], "existing_task_id": i["existing_task_id"], "opportunity_id": i["opportunity_id"], "strategy_id": i["campaign_id"]} for i in ins[: a.get("limit", 10)]]}


def t_get_historical(ctx: A.Ctx, a: dict) -> dict:
    cut = a.get("cutoff_date")
    if cut:
        try:
            date.fromisoformat(cut)
        except ValueError:
            raise ToolArgError("cutoff_date must be YYYY-MM-DD")
    s = H.summary(cut)
    k = s["kpis"]
    return {"source": "Original dataset Sponsor Dataset.xlsx (CampusFest 2025, fictional) - read-only", "data_type": "HISTORICAL OBSERVATIONS, not the simulated Mumbai campaign", "snapshot_end_of_day_IST": s["cutoff"],
            "funnel": s["funnel"], "kpis": {"confirmed_cash_deals": k["confirmed_cash_deals"], "confirmed_cash_value_inr": k["confirmed_cash_value_inr"], "avg_confirmed_cash_deal_inr": k["avg_confirmed_cash_deal_inr"],
                                           "max_confirmed_cash_deal_inr": k["max_confirmed_cash_deal_inr"], "confirmed_inkind_deals": k["confirmed_inkind_deals"], "confirmed_inkind_value_inr": k["confirmed_inkind_value_inr"],
                                           "median_days_to_confirm": k["median_confirmation_days"], "window_days": k["window_days"], "brands": k["brands"], "opportunities": k["opportunities"],
                                           "verified_cash_received_inr": "UNKNOWN - the dataset contains no payment receipts"},
            "targets": s["targets"], "campaigns": [{k2: c[k2] for k2 in ("name", "channel", "brands_reached", "positive_reply_brands", "meetings_held", "opportunities", "proposals", "confirmed_all", "confirmed_cash",
                                                                          "confirmed_cash_value_inr", "confirmed_inkind_value_inr", "opp_to_confirmed_rate")} for c in H.campaigns(cut)],
            "deprioritized_channels_check": H.deprioritized_check(cut),
            "limitations": ["Confirmed value is a reported partnership amount, NOT cash received; the dataset has no payment receipts.", "Funnel mixes brand-level and opportunity-level counts (directional).",
                            "Campaign association is observational, not proof of causation."]}


def t_get_prospect_directory(ctx: A.Ctx, a: dict) -> dict:
    """Sponsor directory incl. prospects that have no deal yet, ranked by the weighted qualification score."""
    from ..api import active as API
    with db() as c:
        rows_ = API._sponsor_rows(c, ctx, a.get("search", ""), a.get("industry"), None, a.get("priority_class"))
    strat = _find_strategy(ctx, a.get("strategy"))
    if strat:
        rows_ = [r for r in rows_ if r["campaign_id"] == strat["id"]]
    if a.get("without_deals_only"):
        rows_ = [r for r in rows_ if r["opportunity_count"] == 0]
    rows_.sort(key=lambda r: -(r["score"] if r["score"] is not None else -1))
    cnt: dict[str, int] = {}
    for r in rows_:
        cnt[r["class"]] = cnt.get(r["class"], 0) + 1
    return {**_meta(ctx, "Sponsor directory (a_sponsors + weighted qualification model; contacts are never shared)"), "matching_sponsors": len(rows_), "count_by_priority_class": cnt,
            "sponsors": [{"sponsor": r["name"], "industry": r["industry"], "strategy": r["campaign"], "owner": r["owner"], "priority_score": r["score"], "priority_class": r["class"],
                          "score_is_simulated_placeholder": bool(r["scores_simulated"]) if r["score"] is not None else None, "deals": r["opportunity_count"], "open_deal_value_inr": r["open_value"],
                          "next_follow_up": r["next_followup"], "last_interaction": r["last_interaction"]} for r in rows_[: a.get("limit", 10)]],
            "model": "Weighted 1-5 scores: audience fit 25%, pre-festival payment probability 25%, budget potential 20%, decision-maker access 15%, feasibility 10%, compliance 5%. High >=75, Medium 50-74, Low <50 (planning assumption)."}


def _scenario_inputs(a: dict) -> dict:
    inp = dict(FC.preset(a.get("base_case", "base")))
    for k in ("prospects", "prospect_to_conversation", "conversation_to_proposal", "proposal_to_signed", "avg_deal_inr", "collection_rate", "direct_budget_inr", "commission_rate", "aggregator_share"):
        if k in a:
            inp[k] = a[k]
    if "avg_deal_change_pct" in a:
        inp["avg_deal_inr"] = inp["avg_deal_inr"] * (1 + a["avg_deal_change_pct"] / 100)
    if "prospects_change_pct" in a:
        inp["prospects"] = inp["prospects"] * (1 + a["prospects_change_pct"] / 100)
    if "collection_rate_change_pct" in a:
        inp["collection_rate"] = min(1.0, max(0.0, inp["collection_rate"] * (1 + a["collection_rate_change_pct"] / 100)))
    return inp


def t_run_scenario(ctx: A.Ctx, a: dict) -> dict:
    inp = _scenario_inputs(a)
    res = FC.scenario(inp)
    per_deal = inp["avg_deal_inr"] * inp["collection_rate"]
    needs = {}
    for name, tgt in (("base", res["base_target"]), ("stretch", res["stretch_target"])):
        d = A.safe_div(tgt, per_deal)
        needs[name] = {"target_inr": tgt, "signed_deals_needed": None if d is None else round(d, 2), "additional_deals_vs_scenario": None if d is None else round(d - res["expected_signed_deals"], 2)}
    return {"source": "Revenue Planner model (forecasting.scenario) - Slide 1 formula", "label": "HYPOTHETICAL SCENARIO - not actual results", "starting_preset": a.get("base_case", "base"),
            "inputs_used": inp, "result": res, "signed_deals_needed_for_targets": needs,
            "formula": "prospects x conversion x proposal x signing x average deal x collection rate; gap = target - expected cash (positive = shortfall)"}


def t_forecast_what_if(ctx: A.Ctx, a: dict) -> dict:
    fc = FC.forecast(ctx)
    rate0 = fc["collection_rate"]
    rate = a.get("collection_rate", rate0)
    vm = 1 + a.get("deal_value_change_pct", 0) / 100
    pm = 1 + a.get("stage_probability_change_pct", 0) / 100
    probs = ctx.settings["stage_probabilities"]
    signed = pipe = 0.0
    for l in FC._lines(ctx):
        if l["kind"] == "signed_outstanding":
            signed += l["eligible"] * rate   # signed contract values are fixed; only the collection rate changes
        else:
            p = min(1.0, probs.get(l["stage"], 0) * pm)
            pipe += l["eligible"] * vm * p * rate
    total = fc["actual"] + signed + pipe
    return {**_meta(ctx, "Forecast what-if (re-weights the live forecast lines from forecasting.forecast)"), "label": "HYPOTHETICAL - not actual results",
            "baseline": {"projected_final_cash_inr": fc["forecast_total"], "collection_rate": rate0}, "scenario": {"collection_rate": rate, "open_deal_value_change_pct": a.get("deal_value_change_pct", 0),
                                                                                                               "stage_probability_change_pct": a.get("stage_probability_change_pct", 0), "projected_final_cash_inr": round(total)},
            "change_vs_baseline_inr": round(total - fc["forecast_total"]), "gap_to_base_inr": round(fc["base_target"] - total), "gap_to_stretch_inr": round(ctx.cfg["cases"]["stretch"]["target_cash_inr"] - total),
            "note": "Verified cash already collected is unchanged; signed contract values are fixed."}


# ----------------------------------------------------------------------------- registry
def _schema(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or []}


LIMIT = _n("Max rows to return (default 10)", 1, 25, integer=True)
STAGES = ["prospecting", "contacted", "discovery", "proposal_sent", "negotiating", "signed", "lost", "withdrawn"]

REGISTRY: dict[str, tuple[Callable, str, dict]] = {
    "get_overview": (t_get_overview, "Current campaign status: verified cash collected, targets (base ₹28.05L / stretch ₹47.25L), projected cash, forecast gap, receivables, commission, net cash, in-kind savings, bottleneck. Use for 'how are we doing' questions.", _schema({})),
    "get_funnel": (t_get_funnel, "Sponsorship funnel: prospects → conversations → proposals → signed deals, actual vs plan with exact conversion rates and the biggest bottleneck.", _schema({})),
    "get_strategies": (t_get_strategies, "Performance of the five growth strategies (plus supporting outreach): targets, cash/savings achieved, budget used, cash per rupee, projected cash, leading KPI and scale/change/stop decision. Use to compare strategies.",
                       _schema({"strategy": _s(STRAT_DESC, STRATEGY_KEYS), "sort_by": _s("Sort order", ["rank", "cash_collected", "projected_cash", "cash_per_rupee", "achievement"])})),
    "get_experiments": (t_get_experiments, "Experiment results vs the Slide-3 scale/change/stop thresholds, sample sizes, guardrails, per-agency / per-talent-partner results and explanations. Use to diagnose why a strategy or agency is underperforming.",
                        _schema({"strategy": _s(STRAT_DESC, STRATEGY_KEYS)})),
    "get_sponsors": (t_get_sponsors, "Sponsor deals in the pipeline with flexible filters (stage, strategy, owner, industry, stalled, minimum value). Returns stage, value, owner, stage age, next action, priority score. No contact details.",
                     _schema({"stage": _s("Pipeline stage", STAGES), "strategy": _s(STRAT_DESC, STRATEGY_KEYS), "owner": _s("Owner name (partial match)"), "industry": _s("Industry (partial match)"),
                              "support_type": _s("cash or in_kind", ["cash", "in_kind"]), "stalled_only": {"type": "boolean", "description": "Only deals stuck >14 days in their stage"}, "search": _s("Sponsor name contains"),
                              "min_value_inr": _n("Minimum deal value in rupees", 0, 10**8), "sort_by": _s("Sort order", ["value", "stage_age", "score"]), "limit": LIMIT})),
    "get_prospect_directory": (t_get_prospect_directory, "Sponsor directory including prospects that have NO deal yet, ranked by the weighted qualification score (priority class high/medium/low). Use for 'which sponsors should we prioritize / approach' questions.",
                               _schema({"priority_class": _s("Priority class", ["high", "medium", "low", "unscored"]), "industry": _s("Industry (exact: Banking & FinTech, Electronics & Technology, FMCG & Beverages, Hospitality & Travel, AI & Software)"),
                                        "strategy": _s(STRAT_DESC, STRATEGY_KEYS), "search": _s("Sponsor name contains"), "without_deals_only": {"type": "boolean", "description": "Only sponsors with no deal yet"}, "limit": LIMIT})),
    "get_payments": (t_get_payments, "Payments and collections: scheduled, overdue, upcoming, at-risk or awaiting-verification payments with totals.", _schema({"filter": _s("Which payments", ["all", "overdue", "upcoming", "at_risk", "awaiting_verification"]), "limit": LIMIT})),
    "get_agencies": (t_get_agencies, "Aggregator agency and talent-partner performance, commission rates, commission accrued/paid/owed, net cash and pilot decisions.", _schema({})),
    "get_tasks": (t_get_tasks, "Existing tasks with owners, deadlines, priority, status and overdue flags. Use before proposing a task to avoid duplicates.",
                  _schema({"status": _s("Task status", ["todo", "in_progress", "blocked", "completed"]), "priority": _s("Priority", ["high", "medium", "low"]), "owner": _s("Owner name (partial match)"),
                           "strategy": _s(STRAT_DESC, STRATEGY_KEYS), "overdue_only": {"type": "boolean", "description": "Only overdue tasks"}, "limit": _n("Max rows (default 15)", 1, 30, integer=True)})),
    "get_forecast": (t_get_forecast, "Forecast breakdown: verified cash + expected from signed outstanding + probability-weighted open pipeline, gap to targets, assumptions, per-strategy projection and a rough estimate of extra deals needed.", _schema({})),
    "get_budget": (t_get_budget, "Budget and resource allocation per strategy (₹1.5L total), spend to date, utilization, owners, executives and timelines.", _schema({})),
    "get_inkind": (t_get_inkind, "In-kind (barter) savings: commitments, delivery deadlines, committed vs realized savings, coverage of planned expenses. This is cost saved, NOT cash.", _schema({})),
    "get_insights": (t_get_insights, "Rule-based Performance Insights / recommendations from the decision engine (stalled deals, overdue payments, pipeline-health alarm, overspend, partner decisions, in-kind deadlines), each with a suggested action.",
                     _schema({"severity": _s("Severity", ["high", "medium", "low"]), "kind": _s("Insight kind", ["experiment", "partner", "guardrail", "velocity", "payment", "budget", "inkind", "commission", "hygiene", "campaign"]), "limit": LIMIT})),
    "get_historical": (t_get_historical, "Original CampusFest 2025 dataset analysis (HISTORICAL, not the Mumbai simulation): funnel, confirmed cash value, average deal, campaign comparison, deprioritized-channel check. The dataset has NO payment receipts.",
                       _schema({"cutoff_date": _s("Optional snapshot date YYYY-MM-DD (end of that day IST)")})),
    "run_scenario": (t_run_scenario, "Financial what-if using the Revenue Planner model (Slide 1 formula). Start from the base or stretch preset and override inputs or apply percentage changes. Also returns signed deals needed for base/stretch targets. Result is HYPOTHETICAL.",
                     _schema({"base_case": _s("Starting preset", ["base", "stretch"]), "prospects": _n("Sponsor prospects", 0, 100000), "prospect_to_conversation": _n("Rate 0-1", 0, 1), "conversation_to_proposal": _n("Rate 0-1", 0, 1),
                              "proposal_to_signed": _n("Rate 0-1", 0, 1), "avg_deal_inr": _n("Average deal in rupees", 0, 10**7), "collection_rate": _n("Share collected before festival, 0-1", 0, 1),
                              "avg_deal_change_pct": _n("Percent change to average deal size, e.g. 20 for +20%", -100, 1000), "prospects_change_pct": _n("Percent change to prospects", -100, 1000),
                              "collection_rate_change_pct": _n("Percent change to collection rate", -100, 1000), "direct_budget_inr": _n("Direct budget", 0, 10**8), "commission_rate": _n("Agency commission 0-0.5", 0, 0.5), "aggregator_share": _n("Share of cash via agencies 0-1", 0, 1)})),
    "forecast_what_if": (t_forecast_what_if, "What-if on the LIVE forecast (current pipeline): change collection rate, open-deal values or stage close probabilities. Result is HYPOTHETICAL.",
                         _schema({"collection_rate": _n("Collection rate 0-1", 0, 1), "deal_value_change_pct": _n("Percent change in open deal values", -100, 500), "stage_probability_change_pct": _n("Percent change in stage close probabilities", -100, 500)})),
}


def declarations() -> list[dict]:
    return [{"name": n, "description": d, "parameters": sch} for n, (_f, d, sch) in REGISTRY.items()]


def run_tool(name: str, args: dict | None) -> dict:
    """Validate and execute one read-only tool. Always returns a dict (errors are returned to the model, never raised)."""
    if name not in REGISTRY:
        return {"error": f"unknown tool '{name}'"}
    fn, _d, schema = REGISTRY[name]
    try:
        clean = validate_args(args, schema)
        with db() as c:
            ctx = A.Ctx(c)
            return clip(fn(ctx, clean))
    except ToolArgError as e:
        return {"error": f"invalid arguments: {e}"}
    except Exception as e:  # never leak internals or stack traces to the model/user
        return {"error": f"tool failed: {type(e).__name__}"}
