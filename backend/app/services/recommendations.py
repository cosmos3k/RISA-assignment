"""Performance Insights / Decision Engine (deterministic, rule-based - NOT AI).
Implements the Slide-3 workflow: Monitor -> Diagnose -> Recommend -> Execute -> Reassess.
Every insight carries: observed metric, threshold, explanation, record references, a corrective action and a prefilled task."""
from __future__ import annotations

from datetime import timedelta

from . import analytics as A
from .analytics import OPEN_STAGES, Ctx, d, inr


def _task(ctx: Ctx, title, desc, campaign_id=None, opp_id=None, sponsor_id=None, owner_id=None, due_in=3, priority="medium"):
    return {"title": title, "description": desc, "campaign_id": campaign_id, "opportunity_id": opp_id, "sponsor_id": sponsor_id,
            "owner_id": owner_id, "due_date": (ctx.as_of + timedelta(days=due_in)).isoformat(), "priority": priority}


def _ins(key, kind, severity, title, observed, threshold, why, action, records, task, campaign_id=None, opp_id=None):
    return {"key": key, "kind": kind, "severity": severity, "title": title, "observed": observed, "threshold": threshold,
            "why": why, "action": action, "records": records, "task": task, "campaign_id": campaign_id, "opportunity_id": opp_id}


def generate(ctx: Ctx) -> list[dict]:
    from . import experiments, forecasting
    g = ctx.cfg["guardrails"]
    out: list[dict] = []
    marketing_head = next((t["id"] for t in ctx.team.values() if t["role"] == "Marketing Head"), None)
    finance = next((t["id"] for t in ctx.team.values() if t["role"] == "Finance Coordinator"), None)
    cname = lambda cid: (ctx.camp.get(cid) or {}).get("name", "—")

    # 1. Experiment decisions
    for e in experiments.evaluate_all(ctx):
        if e["completed"]:
            continue
        if e["status"] in ("scale", "change", "stop", "insufficient_evidence"):
            sev = {"stop": "high", "change": "medium", "scale": "low", "insufficient_evidence": "medium"}[e["status"]]
            base = f"{e['campaign_name']}: {e['recommendation']}"
            out.append(_ins(
                f"exp:{e['id']}:{e['status']}", "experiment", sev, base,
                f"{e['metric_name']}: {e['value_display']} (n={e['matured_sample']})",
                f"Scale {e['thresholds']['scale']} · Change {e['thresholds']['change']} · Stop {e['thresholds']['stop']}",
                " ".join(e["explanation"]), e["action"], [x for x in e["evidence"]][:8],
                _task(ctx, f"{e['recommendation']} decision: {e['campaign_name']}",
                      f"Pilot review. Observed {e['metric_name']} = {e['value_display']}. " + " ".join(e["explanation"][:2]) + f" Next step: {e['action']}",
                      campaign_id=e["campaign_id"], owner_id=marketing_head, due_in=2, priority="high" if e["status"] == "stop" else "medium"),
                campaign_id=e["campaign_id"]))
        for p in e.get("partners", []):
            if p["status"] in ("stop", "change", "scale"):
                sev = {"stop": "high", "change": "medium", "scale": "low"}[p["status"]]
                out.append(_ins(
                    f"partner:{e['id']}:{p['partner_id']}:{p['status']}", "partner", sev,
                    f"{p['partner']}: {p['status'].upper()} ({e['campaign_name']})",
                    f"{p['qualified']} qualified in 14-day window ({p['onboarded']} → {p['window_end']})", f"Scale {e['thresholds']['scale']} · Change {e['thresholds']['change']} · Stop {e['thresholds']['stop']}",
                    p.get("note", ""), e["action"], p["evidence"][:8],
                    _task(ctx, f"{p['status'].capitalize()} review: {p['partner']}", p.get("note", "") + f" Action: {e['action']}",
                          campaign_id=e["campaign_id"], owner_id=e["owner_id"], due_in=2, priority="high" if p["status"] == "stop" else "medium"),
                    campaign_id=e["campaign_id"]))

    # 2. Pipeline health (campaign-wide)
    fc = forecasting.forecast(ctx)
    if fc["pipeline_health_breached"]:
        fn = A.funnel(ctx)
        bn = A.bottleneck(fn)
        perf = {c["id"]: c for c in A.campaign_performance(ctx)}
        cash_c = [c for c in perf.values() if c["type"] == "cash" and c["target"]]
        strong = sorted(cash_c, key=lambda c: (c.get("forecast_achievement") or 0), reverse=True)
        weak = strong[-1] if strong else None
        top = strong[0] if strong else None
        bn_txt = f"largest observable bottleneck is {bn['stage']} (actual conversion {bn['conv_actual']*100:.1f}% vs plan {bn['conv_plan']*100:.1f}%)" if bn else "no stage has enough volume to isolate a bottleneck yet"
        out.append(_ins(
            "guardrail:pipeline_health", "guardrail", "high", "Pipeline health: forecast below 90% of base target",
            f"Forecast ₹{inr(fc['forecast_total'])} = {fc['vs_base']*100:.1f}% of base target ₹{inr(fc['base_target'])}",
            f"Trigger: forecast < {g['pipeline_health']['forecast_vs_base_min']*100:.0f}% of base (₹{inr(fc['pipeline_health_threshold'])})",
            f"Current-pipeline forecast is short; {bn_txt}.",
            g["pipeline_health"]["action"] + (f" Strongest channel: {top['name']} ({top['forecast_achievement']*100:.0f}% of its target); weakest: {weak['name']} ({weak['forecast_achievement']*100:.0f}%)." if top and weak and top is not weak and top.get('forecast_achievement') is not None and weak.get('forecast_achievement') is not None else ""),
            [{"type": "metric", "id": "forecast", "label": f"Forecast ₹{inr(fc['forecast_total'])}"}],
            _task(ctx, "Pipeline recovery plan: fix top funnel bottleneck", f"Forecast ₹{inr(fc['forecast_total'])} vs trigger ₹{inr(fc['pipeline_health_threshold'])}. {bn_txt}. Shift executive time toward stronger channels.",
                  owner_id=marketing_head, due_in=2, priority="high")))

    # 3. Deal velocity
    for o in ctx.opps:
        if o["stage"] in OPEN_STAGES and o["stage_entered_date"]:
            age = (ctx.as_of - d(o["stage_entered_date"])).days
            if age > g["deal_velocity"]["max_stage_age_days"]:
                sp = ctx.sponsors.get(o["sponsor_id"], {})
                out.append(_ins(
                    f"velocity:{o['id']}", "velocity", "high" if age > 21 else "medium", f"Stalled: {sp.get('name', o['name'])} in {o['stage'].replace('_',' ')} for {age} days",
                    f"{age} days in stage", f"Trigger: > {g['deal_velocity']['max_stage_age_days']} days in one stage",
                    f"Opportunity {o['id']} entered '{o['stage']}' on {o['stage_entered_date']}. (Reference only: historical median confirmation cycle {g['deal_velocity']['historical_median_cycle_days']} days is a different metric.)",
                    g["deal_velocity"]["action"], [{"type": "opportunity", "id": o["id"], "label": f"{o['id']} · {o['name']}"}],
                    _task(ctx, f"Unblock {sp.get('name', o['name'])} ({o['stage'].replace('_',' ')}, {age}d)", f"Escalate to marketing head and agree a follow-up. Opportunity {o['id']}, stage age {age} days, value ₹{inr((o['proposed_value'] or 0))}.",
                          campaign_id=o["campaign_id"], opp_id=o["id"], sponsor_id=o["sponsor_id"], owner_id=o["owner_id"], due_in=1, priority="high"),
                    campaign_id=o["campaign_id"], opp_id=o["id"]))

    # 4. Payments
    for p in ctx.payment_rows():
        if p["overdue"]:
            out.append(_ins(
                f"payment:overdue:{p['id']}", "payment", "high" if p["days_overdue"] > 7 else "medium", f"Overdue payment: {p['sponsor']} ₹{inr(p['outstanding'])}",
                f"₹{inr(p['outstanding'])} outstanding, {p['days_overdue']} days overdue", "Trigger: payment overdue",
                f"Payment {p['id']} was due {p['due_date']}; verified received ₹{inr(p['verified_received'])} of ₹{inr(p['scheduled_amount'])}.",
                g["payment_realization"]["action"], [{"type": "payment", "id": p["id"], "label": f"{p['id']} · {p['sponsor']}"}],
                _task(ctx, f"Chase payment {p['id']} — {p['sponsor']}", f"₹{inr(p['outstanding'])} overdue by {p['days_overdue']} days. Finance follow-up, escalate if no response in 48h, then revise forecast.",
                      campaign_id=p["campaign_id"], opp_id=p["opportunity_id"], sponsor_id=p["sponsor_id"], owner_id=finance, due_in=1, priority="high"),
                campaign_id=p["campaign_id"], opp_id=p["opportunity_id"]))
        elif p["due_after_festival"] and p["outstanding"] > 0:
            out.append(_ins(
                f"payment:late:{p['id']}", "payment", "high", f"At risk: {p['sponsor']} payment scheduled after festival opening",
                f"₹{inr(p['outstanding'])} due {p['due_date']} (festival opens {ctx.festival})", "Trigger: payment at risk of missing the festival",
                "Payments dated on/after festival opening do not count toward the pre-festival cash KPI and are excluded from the forecast.",
                "Negotiate an earlier instalment; revise forecast.", [{"type": "payment", "id": p["id"], "label": f"{p['id']} · {p['sponsor']}"}],
                _task(ctx, f"Pull forward payment {p['id']} — {p['sponsor']}", f"Scheduled {p['due_date']}, after festival opening {ctx.festival}. Ask sponsor to pay before the festival.",
                      campaign_id=p["campaign_id"], opp_id=p["opportunity_id"], sponsor_id=p["sponsor_id"], owner_id=finance, due_in=3, priority="high"),
                campaign_id=p["campaign_id"], opp_id=p["opportunity_id"]))
    for o in ctx.signed_cash_opps():
        if not any(p["opportunity_id"] == o["id"] for p in ctx.payments):
            sp = ctx.sponsors.get(o["sponsor_id"], {})
            out.append(_ins(
                f"payment:noschedule:{o['id']}", "payment", "medium", f"Signed but no payment schedule: {sp.get('name')}",
                f"₹{inr(o['signed_value'])} signed, ₹0 scheduled", "Trigger: signed value without a payment schedule is at risk",
                "Without a schedule the amount cannot be tracked or forecast reliably.", "Create the payment schedule and issue the invoice.",
                [{"type": "opportunity", "id": o["id"], "label": f"{o['id']} · {o['name']}"}],
                _task(ctx, f"Create payment schedule: {sp.get('name')}", f"Signed ₹{inr(o['signed_value'])} with no schedule. Agree instalments before festival opening.", campaign_id=o["campaign_id"], opp_id=o["id"],
                      sponsor_id=o["sponsor_id"], owner_id=finance, due_in=2, priority="high"), campaign_id=o["campaign_id"], opp_id=o["id"]))

    # 5. Budget overspend
    perf = A.campaign_performance(ctx)
    for c in perf:
        if c["budget"] and c["spent"] > c["budget"]:
            out.append(_ins(
                f"budget:{c['id']}", "budget", "medium", f"Budget exceeded: {c['name']}", f"₹{inr(c['spent'])} spent of ₹{inr(c['budget'])} ({c['spent']/c['budget']*100:.0f}%)",
                "Trigger: spend > allocated budget", "Campaign spend is above its allocation; the shared pool is ₹1.5L in total.", "Reallocate from contingency or pause discretionary spend.",
                [{"type": "campaign", "id": c["id"], "label": c["name"]}],
                _task(ctx, f"Review overspend: {c['name']}", f"Spent ₹{inr(c['spent'])} vs budget ₹{inr(c['budget'])}. Decide: reallocate from contingency or cut spend.", campaign_id=c["id"], owner_id=marketing_head, due_in=2),
                campaign_id=c["id"]))
    total_alloc = sum(c["budget"] or 0 for c in ctx.campaigns)
    if total_alloc > ctx.cfg["budget"]["direct_total_inr"]:
        out.append(_ins("budget:total", "budget", "high", "Allocated budgets exceed ₹1.5L total", f"₹{inr(total_alloc)} allocated", f"Cap ₹{inr(ctx.cfg['budget']['direct_total_inr'])}", "Sum of campaign budgets exceeds the direct campaign budget.", "Trim an allocation or approve an increase.",
                        [], _task(ctx, "Resolve total budget overallocation", f"Allocated ₹{inr(total_alloc)} vs cap ₹{inr(ctx.cfg['budget']['direct_total_inr'])}.", owner_id=marketing_head, due_in=2, priority="high")))

    # 6. In-kind delivery deadlines
    for r in ctx.inkind_rows():
        if r["deadline_soon"] or r["deadline_missed"]:
            out.append(_ins(
                f"inkind:{r['id']}", "inkind", "high" if r["deadline_missed"] else "medium", f"In-kind delivery {'missed' if r['deadline_missed'] else 'due soon'}: {r['sponsor']}",
                f"{r['category']} · ₹{inr(r['committed_value'])} · deadline {r['delivery_deadline']} ({r['days_to_deadline']} days)", f"Trigger: delivery within {g['inkind_delivery']['warn_days_before_deadline']} days and not delivered",
                "Late delivery would force the festival to buy the item in cash, erasing the saving.", "Confirm dispatch; activate a backup supplier if delayed.",
                [{"type": "inkind", "id": r["id"], "label": f"{r['id']} · {r['sponsor']}"}],
                _task(ctx, f"Confirm in-kind delivery: {r['sponsor']}", f"{r['agreed_items']} due {r['delivery_deadline']}. Confirm dispatch and quality; line up backup supplier if at risk.", campaign_id=ctx.camp_key.get("inkind", {}).get("id"),
                      sponsor_id=r["sponsor_id"], owner_id=(ctx.camp_key.get("inkind") or {}).get("owner_id"), due_in=2, priority="high")))

    # 7. Excessive commission
    for a in ctx.agencies.values():
        rate = a["commission_rate"] if a["commission_rate"] is not None else ctx.settings["commission_default_rate"]
        if rate > g["commission"]["max_effective_rate"]:
            out.append(_ins(f"commission:{a['id']}", "commission", "medium", f"Excessive commission: {a['name']}", f"{rate*100:.1f}%", f"Ceiling {g['commission']['max_effective_rate']*100:.0f}%", "Agency commission exceeds the 15% ceiling in the plan.", "Renegotiate before scaling.",
                            [{"type": "agency", "id": a["id"], "label": a["name"]}], _task(ctx, f"Renegotiate commission: {a['name']}", f"Current {rate*100:.1f}% vs ceiling 15%.", owner_id=marketing_head, due_in=3)))

    # 8. Missing next actions
    miss = [o for o in ctx.opps if o["stage"] in OPEN_STAGES and not (o["next_action"] or "").strip()]
    if miss:
        out.append(_ins("hygiene:next_action", "hygiene", "low", f"{len(miss)} open opportunities have no next action", f"{len(miss)} records", "Every open opportunity needs a next action", "Missing next actions are how deals stall silently.",
                        "Assign next actions in the Pipeline.", [{"type": "opportunity", "id": o["id"], "label": f"{o['id']} · {o['name']}"} for o in miss[:10]],
                        _task(ctx, "Fill missing next actions in the pipeline", f"{len(miss)} open opportunities have no next action: " + ", ".join(o["id"] for o in miss[:10]), owner_id=marketing_head, due_in=2, priority="low")))

    # 9. Underperforming cash campaigns (forecast achievement < 90% of campaign target, once the campaign is past its first third)
    for c in perf:
        if c["type"] == "cash" and c["target"] and c.get("forecast_achievement") is not None and c["start_day"] and ctx.campaign_day >= c["start_day"] + 14:
            if c["forecast_achievement"] < g["pipeline_health"]["forecast_vs_base_min"]:
                out.append(_ins(f"underperf:{c['id']}", "campaign", "medium", f"Underperforming: {c['name']}", f"Forecast ₹{inr(c['forecast'])} = {c['forecast_achievement']*100:.0f}% of ₹{inr(c['target'])} target",
                                f"< {g['pipeline_health']['forecast_vs_base_min']*100:.0f}% of campaign target", "Campaign-level forecast (collected + expected from its own pipeline) is behind its allocated target.",
                                "Diagnose its funnel; consider reallocating executive time.", [{"type": "campaign", "id": c["id"], "label": c["name"]}],
                                _task(ctx, f"Diagnose campaign shortfall: {c['name']}", f"Forecast {c['forecast_achievement']*100:.0f}% of target. Review its funnel and decide where to reallocate.", campaign_id=c["id"], owner_id=marketing_head, due_in=3),
                                campaign_id=c["id"]))

    # mark existing tasks
    open_tasks = {t["insight_key"]: t for t in ctx.tasks if t["insight_key"] and t["status"] != "completed"}
    for i in out:
        t = open_tasks.get(i["key"])
        i["task_exists"] = bool(t)
        i["existing_task_id"] = t["id"] if t else None
    order = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda i: (order[i["severity"]], i["kind"]))
    return out
