"""Forecast, planned trajectory and the Growth Planner what-if model."""
from __future__ import annotations

from fractions import Fraction

from ..config import strategy
from .analytics import OPEN_STAGES, Ctx, d, finance_summary, safe_div


def _curve(points, day):
    pts = sorted(points)
    if day <= pts[0][0]:
        return pts[0][1]
    for (d0, v0), (d1, v1) in zip(pts, pts[1:]):
        if day <= d1:
            return v0 + (v1 - v0) * (day - d0) / (d1 - d0)
    return pts[-1][1]


def _lines(ctx: Ctx):
    """Per-opportunity expected additional pre-festival collections. Never re-counts cash already received."""
    probs = ctx.settings["stage_probabilities"]
    rate = ctx.cfg["cases"][ctx.case]["collection_rate"]
    ver = ctx.verified_by_opp()
    pay_after: dict[str, float] = {}
    pay_total: dict[str, float] = {}
    for p in ctx.payments:
        pay_total[p["opportunity_id"]] = pay_total.get(p["opportunity_id"], 0) + p["scheduled_amount"]
        if d(p["due_date"]) >= ctx.festival:
            pay_after[p["opportunity_id"]] = pay_after.get(p["opportunity_id"], 0) + p["scheduled_amount"]
    out = []
    for o in ctx.opps:
        if o["support_type"] != "cash":
            continue
        cid = o["campaign_id"]
        received = ver.get(o["id"], 0.0)
        if o["stage"] == "signed":
            outstanding = max(0.0, o["signed_value"] - received)
            late = min(outstanding, pay_after.get(o["id"], 0.0))
            eligible = outstanding - late
            out.append({"opportunity_id": o["id"], "campaign_id": cid, "kind": "signed_outstanding", "stage": "signed", "received": received,
                        "outstanding": outstanding, "excluded_after_festival": late, "eligible": eligible, "probability": 1.0,
                        "collection_rate": rate, "expected": eligible * rate})
        elif o["stage"] in OPEN_STAGES:
            value = o["signed_value"] or o["proposed_value"] or 0.0
            close = d(o["expected_close"])
            late = bool(close and close >= ctx.festival)
            p = probs.get(o["stage"], 0.0)
            out.append({"opportunity_id": o["id"], "campaign_id": cid, "kind": "open_pipeline", "stage": o["stage"], "received": 0.0,
                        "outstanding": value, "excluded_after_festival": value if late else 0.0, "eligible": 0.0 if late else value,
                        "probability": p, "collection_rate": rate, "expected": 0.0 if late else value * p * rate,
                        "missing_close_date": close is None})
    return out


def forecast(ctx: Ctx) -> dict:
    fin = finance_summary(ctx)
    lines = _lines(ctx)
    signed = sum(l["expected"] for l in lines if l["kind"] == "signed_outstanding")
    pipe = sum(l["expected"] for l in lines if l["kind"] == "open_pipeline")
    by_stage: dict[str, float] = {}
    for l in lines:
        if l["kind"] == "open_pipeline":
            by_stage[l["stage"]] = by_stage.get(l["stage"], 0) + l["expected"]
    actual = fin["gross_verified_cash"]
    total = actual + signed + pipe
    target = ctx.cfg["cases"][ctx.case]["target_cash_inr"]
    base = ctx.cfg["cases"]["base"]["target_cash_inr"]
    return {
        "actual": actual, "expected_signed_outstanding": signed, "expected_pipeline": pipe, "expected_remaining": signed + pipe,
        "forecast_total": total, "target": target, "gap_to_target": target - total, "base_target": base,
        "vs_base": safe_div(total, base),
        "pipeline_health_breached": total < ctx.cfg["guardrails"]["pipeline_health"]["forecast_vs_base_min"] * base,
        "pipeline_health_threshold": ctx.cfg["guardrails"]["pipeline_health"]["forecast_vs_base_min"] * base,
        "by_stage": by_stage, "excluded_after_festival": sum(l["excluded_after_festival"] for l in lines),
        "collection_rate": ctx.cfg["cases"][ctx.case]["collection_rate"], "stage_probabilities": ctx.settings["stage_probabilities"],
        "definition": "Forecast = verified cash to date + expected remaining collections from the CURRENT pipeline (signed outstanding x collection rate, plus open deal value x stage probability x collection rate). "
                      "Excludes in-kind, payments/deals expected on/after festival opening, and anything already received. This is the current-pipeline forecast, distinct from the full-campaign target model in the Growth Planner.",
        "lines": lines,
    }


def by_campaign(ctx: Ctx) -> dict:
    ver = ctx.verified_by_opp()
    res: dict[str, dict] = {}
    for c in ctx.campaigns:
        if c["type"] != "cash":
            continue
        actual = sum(ver.get(o["id"], 0) for o in ctx.opps if o["campaign_id"] == c["id"] and o["support_type"] == "cash")
        res[c["id"]] = {"actual": actual, "expected": 0.0}
    for l in _lines(ctx):
        if l["campaign_id"] in res:
            res[l["campaign_id"]]["expected"] += l["expected"]
    for v in res.values():
        v["forecast"] = v["actual"] + v["expected"]
    return res


def trajectory(ctx: Ctx, fc: dict) -> list[dict]:
    n = ctx.cfg["dates"]["campaign_days"]
    target = ctx.cfg["cases"][ctx.case]["target_cash_inr"]
    curve = ctx.cfg["forecast"]["collection_curve"]
    pay_opp = {p["id"]: p["opportunity_id"] for p in ctx.payments}
    cum = {}
    for r in ctx.receipts:
        if ctx.counted_receipt(r) and r["payment_id"] in pay_opp:
            cum[ctx.day(d(r["receipt_date"]))] = cum.get(ctx.day(d(r["receipt_date"])), 0) + r["amount"]
    out, run = [], 0.0
    today = ctx.campaign_day
    final_day = n - 1
    for day in range(0, n + 1):
        run += cum.get(day, 0) if day > 0 else sum(v for k, v in cum.items() if k <= 0)
        row = {"day": day, "date": ctx.date_of_day(day).isoformat() if day else ctx.date_of_day(1).isoformat(),
               "planned": round(target * _curve(curve, day)), "actual": round(run) if day <= today else None, "projected": None}
        if day >= today and today <= final_day:
            actual_now = fc["actual"]
            row["projected"] = round(actual_now + (fc["forecast_total"] - actual_now) * min(1.0, (day - today) / max(1, final_day - today)))
        out.append(row)
    return out


# ------------------------------------------------------------------ Growth Planner
def preset(case: str) -> dict:
    c = strategy()["cases"][case]
    P, C, R, S = Fraction(c["prospects"]), Fraction(c["conversations"]), Fraction(c["proposals"]), Fraction(c["signed_deals"])
    agg = strategy()["campaigns"]
    agg_t = next(x for x in agg if x["key"] == "aggregators")["base_target_inr" if case == "base" else "stretch_target_inr"]
    return {
        "prospects": c["prospects"], "prospect_to_conversation": float(C / P), "conversation_to_proposal": float(R / C),
        "proposal_to_signed": float(S / R), "avg_deal_inr": c["avg_deal_inr"], "collection_rate": c["collection_rate"],
        "direct_budget_inr": strategy()["budget"]["direct_total_inr"], "commission_rate": strategy()["budget"]["commission_default_rate"],
        "aggregator_share": agg_t / c["target_cash_inr"],
    }


def scenario(i: dict) -> dict:
    """Expected cash = prospects x conv x proposal x signing x avg deal x collection. Exact fractions internally."""
    F = lambda x: Fraction(x).limit_denominator(10**7)
    P = F(i["prospects"])
    r1, r2, r3 = F(i["prospect_to_conversation"]), F(i["conversation_to_proposal"]), F(i["proposal_to_signed"])
    avg, coll = F(i["avg_deal_inr"]), F(i["collection_rate"])
    conv, prop, signed = P * r1, P * r1 * r2, P * r1 * r2 * r3
    signed_value = signed * avg
    cash = signed_value * coll
    share = F(i.get("aggregator_share", 0))
    commission = cash * share * F(i["commission_rate"])  # applies ONLY to the aggregator-attributable portion
    cfg = strategy()["cases"]
    rnd = lambda f: round(float(f), 2)
    return {
        "expected_conversations": rnd(conv), "expected_proposals": rnd(prop), "expected_signed_deals": rnd(signed),
        "expected_signed_value": rnd(signed_value), "expected_gross_cash": rnd(cash),
        "aggregator_attributable_cash": rnd(cash * share), "commission": rnd(commission), "net_cash_after_commission": rnd(cash - commission),
        "direct_budget": rnd(F(i["direct_budget_inr"])), "net_cash_after_commission_and_budget": rnd(cash - commission - F(i["direct_budget_inr"])),
        "gap_to_base": rnd(cfg["base"]["target_cash_inr"] - cash), "gap_to_stretch": rnd(cfg["stretch"]["target_cash_inr"] - cash),
        "base_target": cfg["base"]["target_cash_inr"], "stretch_target": cfg["stretch"]["target_cash_inr"],
        "formula": "prospects × conversation × proposal × signing × average deal × collection rate",
    }
