"""Centralized active-campaign calculations. All KPI formulas live here (and in forecasting/experiments);
the frontend only displays what these functions return. Every figure derives from database records."""
from __future__ import annotations

import json
from datetime import date, timedelta

from ..config import campaign_start, default_as_of, festival_start, strategy
from ..database import cached_rows, cached_rows_many, get_meta, rows, set_meta

STAGE_ORDER = {"prospecting": 0, "contacted": 1, "discovery": 2, "proposal_sent": 3, "negotiating": 4, "signed": 5}
OPEN_STAGES = ["prospecting", "contacted", "discovery", "proposal_sent", "negotiating"]
TERMINAL = ["signed", "lost", "withdrawn"]


def d(s):
    return date.fromisoformat(str(s)[:10]) if s else None


def inr(x) -> str:
    """Indian digit grouping: 2212275 -> '22,12,275'."""
    n = int(round(float(x or 0)))
    s, neg = str(abs(n)), n < 0
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = head + "," + tail
    return ("-" if neg else "") + s


def safe_div(a, b):
    """Zero-denominator safe ratio; returns None (rendered as N/A) rather than 0."""
    return None if not b else a / b


# ------------------------------------------------------------------ settings
def get_settings(conn) -> dict:
    cfg = strategy()
    as_of = get_meta(conn, "as_of_date") or default_as_of().isoformat()
    probs = {s["key"]: s["probability"] for s in cfg["pipeline_stages"]}
    probs.update(json.loads(get_meta(conn, "stage_probabilities") or "{}"))
    return {
        "as_of_date": as_of,
        "target_case": get_meta(conn, "target_case") or "base",
        "commission_default_rate": float(get_meta(conn, "commission_default_rate") or cfg["budget"]["commission_default_rate"]),
        "stage_probabilities": probs,
        "campaign_start": cfg["dates"]["campaign_start"],
        "festival_start": cfg["dates"]["festival_start"],
        "campaign_days": cfg["dates"]["campaign_days"],
    }


def save_settings(conn, patch: dict) -> dict:
    if "as_of_date" in patch and patch["as_of_date"]:
        d(patch["as_of_date"])  # validates format
        set_meta(conn, "as_of_date", patch["as_of_date"])
    if patch.get("target_case") in ("base", "stretch"):
        set_meta(conn, "target_case", patch["target_case"])
    if patch.get("commission_default_rate") is not None:
        r = float(patch["commission_default_rate"])
        if not 0 <= r <= 0.5:
            raise ValueError("commission rate must be between 0 and 0.5")
        set_meta(conn, "commission_default_rate", r)
    if patch.get("stage_probabilities"):
        cur = json.loads(get_meta(conn, "stage_probabilities") or "{}")
        for k, v in patch["stage_probabilities"].items():
            if not 0 <= float(v) <= 1:
                raise ValueError("stage probabilities must be between 0 and 1")
            cur[k] = float(v)
        set_meta(conn, "stage_probabilities", json.dumps(cur))
    return get_settings(conn)


# ------------------------------------------------------------------ context
class Ctx:
    """Loads active data once per request and exposes derived views."""

    def __init__(self, conn, as_of: date | None = None, case: str | None = None):
        self.conn = conn
        self.cfg = strategy()
        self.settings = get_settings(conn)
        self.as_of = as_of or d(self.settings["as_of_date"])
        self.case = case or self.settings["target_case"]
        self.festival = festival_start()
        self.cstart = campaign_start()
        (team, campaigns, sponsors, opps, stage_hist, payments, receipts, agencies, talent, comm_pay, planned, inkind, spend, inter, tasks, experiments, decisions) = cached_rows_many(conn, [
            "SELECT * FROM a_team", "SELECT * FROM a_campaigns ORDER BY COALESCE(rank, 99), id", "SELECT * FROM a_sponsors", "SELECT * FROM a_opportunities",
            "SELECT * FROM a_stage_history ORDER BY entered_date, id", "SELECT * FROM a_payments", "SELECT * FROM a_receipts", "SELECT * FROM a_agencies", "SELECT * FROM a_talent",
            "SELECT * FROM a_commission_payments", "SELECT * FROM a_planned_expenses", "SELECT * FROM a_inkind", "SELECT * FROM a_expenditures", "SELECT * FROM a_interactions",
            "SELECT * FROM a_tasks", "SELECT * FROM a_experiments", "SELECT * FROM a_decisions ORDER BY decided_date DESC, logged_at DESC"])  # snapshot-cached; parallel on PostgreSQL
        self.team = {t["id"]: t for t in team}
        self.campaigns = campaigns
        self.camp = {c["id"]: c for c in self.campaigns}
        self.camp_key = {c["config_key"]: c for c in self.campaigns}
        self.sponsors = {s["id"]: s for s in sponsors}
        self.opps = opps
        self.opp = {o["id"]: o for o in self.opps}
        self.stage_hist = stage_hist
        self.payments = payments
        self.receipts = receipts
        self.agencies = {a["id"]: a for a in agencies}
        self.talent = {t["id"]: t for t in talent}
        self.comm_pay = comm_pay
        self.planned = {p["id"]: p for p in planned}
        self.inkind = inkind
        self.spend = spend
        self.inter = inter
        self.tasks = tasks
        self.experiments = experiments
        self.decisions = decisions
        self.ever_reached: dict[str, int] = {}
        for h in self.stage_hist:
            if d(h["entered_date"]) <= self.as_of and h["stage"] in STAGE_ORDER:
                self.ever_reached[h["opportunity_id"]] = max(self.ever_reached.get(h["opportunity_id"], -1), STAGE_ORDER[h["stage"]])

    # -- helpers
    def day(self, dt: date) -> int:
        return (dt - self.cstart).days + 1

    @property
    def campaign_day(self) -> int:
        return self.day(self.as_of)

    @property
    def days_to_festival(self) -> int:
        return (self.festival - self.as_of).days

    def date_of_day(self, n: int) -> date:
        return self.cstart + timedelta(days=n - 1)

    def owner(self, oid):
        t = self.team.get(oid)
        return t["name"] if t else None

    def commission_rate(self, opp) -> float:
        a = self.agencies.get(opp.get("agency_id")) if opp.get("agency_id") else None
        if not a:
            return 0.0
        return a["commission_rate"] if a["commission_rate"] is not None else self.settings["commission_default_rate"]

    def target_for(self, camp) -> float:
        return float(camp["stretch_target"] if self.case == "stretch" else camp["base_target"] or 0)

    def counted_receipt(self, r) -> bool:
        """Primary cash KPI rule: verified, dated on/before as-of AND before festival opening."""
        rd = d(r["receipt_date"])
        return bool(r["verified"]) and rd <= self.as_of and rd < self.festival

    # -- payment / finance views
    def payment_rows(self):
        out = []
        by_pay: dict[str, list] = {}
        for r in self.receipts:
            if d(r["receipt_date"]) <= self.as_of:  # no future leakage
                by_pay.setdefault(r["payment_id"], []).append(r)
        for p in self.payments:
            o = self.opp.get(p["opportunity_id"]) or {}
            sp = self.sponsors.get(o.get("sponsor_id")) or {}
            rec = by_pay.get(p["id"], [])
            received = sum(r["amount"] for r in rec)
            verified = sum(r["amount"] for r in rec if self.counted_receipt(r))
            due = d(p["due_date"])
            sched = p["scheduled_amount"]
            if verified >= sched - 1e-9:
                status = "paid"
            elif received >= sched - 1e-9:
                status = "pending_verification"
            elif received > 0:
                status = "partial"
            else:
                status = "scheduled"
            overdue = due < self.as_of and verified < sched - 1e-9 and status != "paid"
            if overdue and status == "scheduled":
                status = "overdue"
            after_festival = due >= self.festival
            soon = (not overdue) and verified < sched and 0 <= (due - self.as_of).days <= self.cfg["guardrails"]["payment_realization"]["at_risk_days_before_due"]
            camp = self.camp.get(o.get("campaign_id")) or {}
            out.append({
                **p, "sponsor_id": o.get("sponsor_id"), "sponsor": sp.get("name"), "opportunity_name": o.get("name"),
                "campaign_id": o.get("campaign_id"), "campaign": camp.get("name"), "received": received, "verified_received": verified,
                "outstanding": max(0.0, sched - verified), "status": status, "overdue": overdue,
                "days_overdue": (self.as_of - due).days if overdue else 0, "due_after_festival": after_festival, "due_soon": soon,
                "at_risk": bool(overdue or after_festival), "receipts": rec,
                "last_receipt_date": max((r["receipt_date"] for r in rec), default=None),
                "verification": "verified" if rec and all(r["verified"] for r in rec) else ("unverified" if rec else "n/a"),
            })
        return out

    def signed_cash_opps(self):
        return [o for o in self.opps if o["stage"] == "signed" and o["support_type"] == "cash"]

    def verified_by_opp(self):
        pay_opp = {p["id"]: p["opportunity_id"] for p in self.payments}
        m: dict[str, float] = {}
        for r in self.receipts:
            if self.counted_receipt(r) and r["payment_id"] in pay_opp:
                m[pay_opp[r["payment_id"]]] = m.get(pay_opp[r["payment_id"]], 0) + r["amount"]
        return m

    def inkind_rows(self):
        out = []
        by_exp: dict[str, list] = {}
        for k in self.inkind:
            by_exp.setdefault(k["expense_id"], []).append(k)
        committed_status = {"confirmed", "in_transit", "delivered"}
        capped = {}
        for eid, ks in by_exp.items():
            planned = (self.planned.get(eid) or {}).get("amount", 0)
            running = 0.0
            for k in sorted(ks, key=lambda x: x["id"]):
                ok = k["status"] in committed_status and k["usable"]
                val = min(k["validated_value"] or 0, max(0.0, planned - running)) if ok else 0.0
                running += val
                capped[k["id"]] = val
        for k in self.inkind:
            sp = self.sponsors.get(k["sponsor_id"]) or {}
            ex = self.planned.get(k["expense_id"]) or {}
            committed = capped.get(k["id"], 0.0)
            realized = min(k["actual_avoided"] or 0, committed) if k["status"] == "delivered" and k["usable"] else 0.0
            dl = d(k["delivery_deadline"])
            out.append({**k, "sponsor": sp.get("name"), "category": ex.get("category"), "planned_expense": ex.get("amount"),
                        "committed_value": committed, "realized_value": realized,
                        "days_to_deadline": (dl - self.as_of).days if dl else None,
                        "deadline_soon": bool(dl and k["status"] in ("confirmed", "in_transit") and 0 <= (dl - self.as_of).days <= self.cfg["guardrails"]["inkind_delivery"]["warn_days_before_deadline"]),
                        "deadline_missed": bool(dl and k["status"] in ("confirmed", "in_transit") and dl < self.as_of)})
        return out


# ------------------------------------------------------------------ KPI blocks
def finance_summary(ctx: Ctx) -> dict:
    ver = ctx.verified_by_opp()
    signed = ctx.signed_cash_opps()
    signed_value = sum(o["signed_value"] for o in signed)
    gross = sum(v for k, v in ver.items())  # all verified, eligible receipts (cash opps only have payments)
    gross_signed_opps = sum(ver.get(o["id"], 0) for o in signed)
    accrued = 0.0
    by_agency: dict[str, dict] = {}
    for o in ctx.opps:
        if o.get("agency_id") and o["id"] in ver:
            rate = ctx.commission_rate(o)
            acc = ver[o["id"]] * rate
            accrued += acc
            a = by_agency.setdefault(o["agency_id"], {"verified": 0.0, "accrued": 0.0})
            a["verified"] += ver[o["id"]]
            a["accrued"] += acc
    paid = sum(c["amount"] for c in ctx.comm_pay if d(c["paid_date"]) <= ctx.as_of)
    spend = sum(s["amount"] for s in ctx.spend if d(s["date"]) <= ctx.as_of)
    pays = ctx.payment_rows()
    overdue = [p for p in pays if p["overdue"]]
    ik = ctx.inkind_rows()
    scheduled_unpaid = sum(p["outstanding"] for p in pays)
    return {
        "signed_cash_value": signed_value,
        "gross_verified_cash": gross,
        "outstanding_receivables": max(0.0, signed_value - gross_signed_opps),
        "overdue_payment_count": len(overdue),
        "overdue_amount": sum(p["outstanding"] for p in overdue),
        "scheduled_unpaid": scheduled_unpaid,
        "commission_accrued": accrued,
        "commission_paid": paid,
        "commission_outstanding": accrued - paid,
        "net_cash_after_commission": gross - accrued,
        "direct_campaign_spend": spend,
        "net_cash_after_commission_and_spend": gross - accrued - spend,
        "inkind_committed": sum(r["committed_value"] for r in ik),
        "inkind_realized": sum(r["realized_value"] for r in ik),
        "agencies": by_agency,
        "unscheduled_signed_value": sum(max(0.0, o["signed_value"] - sum(p["scheduled_amount"] for p in ctx.payments if p["opportunity_id"] == o["id"])) for o in signed),
    }


def funnel(ctx: Ctx) -> dict:
    cash_opps = [o for o in ctx.opps if o["support_type"] == "cash"]
    cash_sp = {sid for sid, s in ctx.sponsors.items() if s["pursuit"] in ("cash", "both")}
    reach = lambda o: ctx.ever_reached.get(o["id"], STAGE_ORDER.get(o["stage"], -1) if o["stage"] in STAGE_ORDER else -1)
    contacted = {o["sponsor_id"] for o in cash_opps if reach(o) >= 1}
    conv = {o["sponsor_id"] for o in cash_opps if reach(o) >= 2}
    proposals = [o for o in cash_opps if reach(o) >= 3]
    signed = ctx.signed_cash_opps()
    fin = finance_summary(ctx)
    plan = ctx.cfg["cases"][ctx.case]
    stages = [
        {"key": "prospects", "label": "Prospects", "actual": len(cash_sp), "plan": plan["prospects"]},
        {"key": "conversations", "label": "Conversations", "actual": len(conv), "plan": plan["conversations"]},
        {"key": "proposals", "label": "Customized proposals", "actual": len(proposals), "plan": plan["proposals"]},
        {"key": "signed", "label": "Signed cash deals", "actual": len(signed), "plan": plan["signed_deals"]},
    ]
    for i, s in enumerate(stages):
        prev = stages[i - 1] if i else None
        s["conv_actual"] = safe_div(s["actual"], prev["actual"]) if prev else None
        s["conv_plan"] = (s["plan"] / prev["plan"]) if prev else None  # exact internal ratio, not the rounded display %
        s["pct_of_plan"] = safe_div(s["actual"], s["plan"])
    return {"stages": stages, "contacted_sponsors": len(contacted), "cash_collected": fin["gross_verified_cash"],
            "cash_plan": plan["target_cash_inr"], "case": ctx.case}


def bottleneck(fn: dict) -> dict | None:
    """Largest observable bottleneck = the transition with the lowest actual/plan conversion ratio (denominator >= 5)."""
    worst = None
    for s in fn["stages"][1:]:
        if s["conv_actual"] is None or s["conv_plan"] in (None, 0):
            continue
        prev_n = next(x["actual"] for x in fn["stages"] if x["key"] == _prev_key(fn, s["key"]))
        if prev_n < 5:
            continue
        ratio = s["conv_actual"] / s["conv_plan"]
        if worst is None or ratio < worst["ratio"]:
            worst = {"stage": s["label"], "key": s["key"], "conv_actual": s["conv_actual"], "conv_plan": s["conv_plan"], "ratio": ratio}
    return worst


def _prev_key(fn, key):
    ks = [s["key"] for s in fn["stages"]]
    return ks[ks.index(key) - 1]


def campaign_performance(ctx: Ctx) -> list[dict]:
    from . import experiments, forecasting
    ver = ctx.verified_by_opp()
    exps = {e["campaign_id"]: e for e in experiments.evaluate_all(ctx)}
    fc = forecasting.by_campaign(ctx)
    ik = ctx.inkind_rows()
    out = []
    for c in ctx.campaigns:
        opps = [o for o in ctx.opps if o["campaign_id"] == c["id"]]
        spent = sum(s["amount"] for s in ctx.spend if s["campaign_id"] == c["id"] and d(s["date"]) <= ctx.as_of)
        target = ctx.target_for(c)
        row = {
            "id": c["id"], "key": c["config_key"], "rank": c["rank"], "name": c["name"], "type": c["type"], "status": c["status"],
            "owner_id": c["owner_id"], "owner": ctx.owner(c["owner_id"]), "start_day": c["start_day"], "end_day": c["end_day"],
            "base_target": c["base_target"], "stretch_target": c["stretch_target"], "target": target,
            "budget": c["budget"], "spent": spent, "budget_utilization": safe_div(spent, c["budget"]),
            "primary_kpi": c["primary_kpi"], "objective": c["objective"], "pilot": c["pilot"], "risk": c["risk"], "resources": c["resources"],
            "allocation": c["allocation"], "opportunities": len(opps),
            "qualified_opportunities": sum(1 for o in opps if o["qualified_date"] and d(o["qualified_date"]) <= ctx.as_of),
            "open_opportunities": sum(1 for o in opps if o["stage"] in OPEN_STAGES),
        }
        e = exps.get(c["id"])
        row["leading_kpi"] = {"name": e["metric_name"], "value": e["current_value"], "display": e["value_display"], "status": e["status"]} if e else None
        row["recommendation"] = e["recommendation"] if e else None
        row["experiment_status"] = e["status"] if e else None
        if c["type"] == "in_kind":
            rows_ = [r for r in ik]
            committed = sum(r["committed_value"] for r in rows_)
            realized = sum(r["realized_value"] for r in rows_)
            row.update({"signed_deals": sum(1 for o in opps if o["stage"] == "signed"), "cash_collected": 0.0, "signed_value": 0.0,
                        "committed_savings": committed, "realized_savings": realized,
                        "achievement": safe_div(committed, target), "achievement_realized": safe_div(realized, target),
                        "commission_accrued": 0.0, "net_cash": 0.0, "forecast": committed, "forecast_note": "Committed savings (not cash)"})
        else:
            signed = [o for o in opps if o["stage"] == "signed" and o["support_type"] == "cash"]
            cash = sum(ver.get(o["id"], 0) for o in opps if o["support_type"] == "cash")
            comm = sum(ver.get(o["id"], 0) * ctx.commission_rate(o) for o in opps)
            f = fc.get(c["id"], {})
            row.update({"signed_deals": len(signed), "signed_value": sum(o["signed_value"] for o in signed), "cash_collected": cash,
                        "commission_accrued": comm, "net_cash": cash - comm, "net_cash_after_spend": cash - comm - spent,
                        "achievement": safe_div(cash, target), "forecast": f.get("forecast"),
                        "forecast_achievement": safe_div(f.get("forecast", 0), target) if target else None})
        out.append(row)
    return out


def overview(ctx: Ctx) -> dict:
    from . import forecasting, recommendations
    fin = finance_summary(ctx)
    fn = funnel(ctx)
    fc = forecasting.forecast(ctx)
    cash_camps = [c for c in ctx.campaigns if c["type"] == "cash"]
    target = ctx.cfg["cases"][ctx.case]["target_cash_inr"]
    perf = campaign_performance(ctx)
    inkind_target = ctx.cfg["cases"][ctx.case]["inkind_savings_inr"]
    ins = recommendations.generate(ctx)
    return {
        "mode": "active", "simulated": True, "settings": ctx.settings,
        "campaign_day": ctx.campaign_day, "campaign_days": ctx.cfg["dates"]["campaign_days"],
        "days_to_festival": ctx.days_to_festival, "as_of": ctx.as_of.isoformat(), "festival_start": ctx.festival.isoformat(),
        "case": ctx.case, "target_cash": target, "inkind_target": inkind_target,
        "target_reconciles": abs(sum((c["stretch_target"] if ctx.case == "stretch" else c["base_target"]) for c in cash_camps) - target) < 1,
        "kpis": {**fin, "target_achievement": safe_div(fin["gross_verified_cash"], target),
                 "projected_final_cash": fc["forecast_total"], "gap_to_target": target - fc["forecast_total"],
                 "projected_vs_target": safe_div(fc["forecast_total"], target)},
        "forecast": fc, "funnel": fn, "bottleneck": bottleneck(fn),
        "trajectory": forecasting.trajectory(ctx, fc),
        "campaigns": perf,
        "insights": ins,
    }
