"""Active-campaign (simulated) API. All writes persist to SQLite; all analytics are recomputed from records on read."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException

from ..config import strategy, today_iso
from ..database import cached_rows, db, next_id, one, rows, set_meta
from ..schemas import models as S
from ..services import analytics as A
from ..services import experiments as EX
from ..services import forecasting as FC
from ..services import recommendations as RC
from ..services import seed
from . import crud

router = APIRouter(prefix="/api/active", tags=["active"])
ORDER = A.STAGE_ORDER


def _ctx(conn) -> A.Ctx:
    return A.Ctx(conn)


def _today(conn) -> str:
    return A.get_settings(conn)["as_of_date"]


def _check_date(v, name):
    if v:
        try:
            A.d(v)
        except ValueError:
            raise HTTPException(422, f"{name} must be YYYY-MM-DD")


# ------------------------------------------------------------------ meta
@router.get("/overview")
def overview():
    with db() as c:
        return A.overview(_ctx(c))


@router.get("/settings")
def get_settings():
    with db() as c:
        return A.get_settings(c)


@router.put("/settings")
def put_settings(body: S.Settings):
    with db() as c:
        try:
            return A.save_settings(c, body.model_dump(exclude_unset=True))
        except ValueError as e:
            raise HTTPException(422, str(e))


@router.get("/team")
def team():
    with db() as c:
        return rows(c, "SELECT * FROM a_team ORDER BY id")


@router.post("/reset-demo")
def reset_demo(body: S.ResetRequest):
    """Explicit, user-initiated reset of ACTIVE simulated data only. Historical data is untouched."""
    if body.confirm != "RESET":
        raise HTTPException(400, "Send {\"confirm\": \"RESET\"} to reset the simulated active workspace.")
    with db() as c:
        return seed.seed_active(c, reset=True)


# ------------------------------------------------------------------ sponsors / CRM
def _score(s: dict) -> dict:
    crit = strategy()["qualification"]["criteria"]
    keymap = {"alignment": "s_alignment", "payment_probability": "s_payment_probability", "budget_potential": "s_budget_potential",
              "accessibility": "s_accessibility", "feasibility": "s_feasibility", "compliance": "s_compliance"}
    vals = [s.get(keymap[c["key"]]) for c in crit]
    if any(v is None for v in vals):
        return {"score": None, "class": "unscored"}
    score = sum(c["weight"] * v / 5 for c, v in zip(crit, vals)) * 100
    cl = strategy()["qualification"]["classification"]
    return {"score": round(score, 1), "class": "high" if score >= cl["high_min"] else "medium" if score >= cl["medium_min"] else "low"}


def _sponsor_rows(conn, ctx, search="", industry=None, owner=None, klass=None):
    out = []
    contacts: dict[str, list] = {}
    for k in cached_rows(conn, "SELECT * FROM a_contacts"):
        contacts.setdefault(k["sponsor_id"], []).append(k)
    for s in ctx.sponsors.values():
        opps = [o for o in ctx.opps if o["sponsor_id"] == s["id"]]
        last = max((i["date"] for i in ctx.inter if i["sponsor_id"] == s["id"]), default=None)
        sc = _score(s)
        row = {**s, **sc, "contacts": contacts.get(s["id"], []), "contact_count": len(contacts.get(s["id"], [])), "opportunity_count": len(opps),
               "open_value": sum(o["proposed_value"] or 0 for o in opps if o["stage"] in A.OPEN_STAGES and o["support_type"] == "cash"),
               "owner": ctx.owner(s["owner_id"]), "campaign": (ctx.camp.get(s["campaign_id"]) or {}).get("name"), "last_interaction": last,
               "stages": sorted({o["stage"] for o in opps})}
        if search and search.lower() not in (s["name"] + " " + (s["industry"] or "") + " " + (s["id"])).lower():
            continue
        if industry and s["industry"] != industry:
            continue
        if owner and s["owner_id"] != owner:
            continue
        if klass and sc["class"] != klass:
            continue
        out.append(row)
    return sorted(out, key=lambda r: r["name"])


@router.get("/sponsors")
def list_sponsors(search: str = "", industry: str | None = None, owner: str | None = None, klass: str | None = None):
    with db() as c:
        ctx = _ctx(c)
        return _sponsor_rows(c, ctx, search, industry, owner, klass)


@router.get("/sponsors/{sid}")
def sponsor_detail(sid: str):
    with db() as c:
        ctx = _ctx(c)
        s = crud.need(c, "a_sponsors", sid, "sponsor")
        row = next(r for r in _sponsor_rows(c, ctx) if r["id"] == sid)
        return {"sponsor": row, "interactions": sorted([i for i in ctx.inter if i["sponsor_id"] == sid], key=lambda i: i["date"] or "", reverse=True),
                "opportunities": [_opp_row(ctx, o) for o in ctx.opps if o["sponsor_id"] == sid],
                "payments": [p for p in ctx.payment_rows() if p["sponsor_id"] == sid],
                "tasks": [t for t in ctx.tasks if t["sponsor_id"] == sid]}


@router.post("/sponsors")
def create_sponsor(body: S.Sponsor):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "name")
    with db() as c:
        if one(c, "SELECT 1 FROM a_sponsors WHERE lower(name)=lower(?)", (data["name"],)):
            raise HTTPException(409, f"A sponsor named '{data['name']}' already exists")
        data.update(id=next_id(c, "a_sponsors", "SPN"), simulated=1, created_at=_today(c), pursuit=data.get("pursuit", "cash"))
        data.setdefault("scores_simulated", 0 if any(k.startswith("s_") for k in data) else 1)
        crud.insert(c, "a_sponsors", data)
        return {"id": data["id"]}


@router.patch("/sponsors/{sid}")
def patch_sponsor(sid: str, body: S.Sponsor):
    with db() as c:
        crud.need(c, "a_sponsors", sid, "sponsor")
        data = body.model_dump(exclude_unset=True)
        if any(k.startswith("s_") for k in data):
            data["scores_simulated"] = 0  # user-entered scores replace simulated ones
        crud.update(c, "a_sponsors", sid, data)
        return {"ok": True}


@router.post("/contacts")
def create_contact(body: S.Contact):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "sponsor_id", "name")
    with db() as c:
        crud.need(c, "a_sponsors", data["sponsor_id"], "sponsor")
        data.update(id=next_id(c, "a_contacts", "CON"), simulated=1)
        crud.insert(c, "a_contacts", data)
        return {"id": data["id"]}


@router.patch("/contacts/{cid}")
def patch_contact(cid: str, body: S.Contact):
    with db() as c:
        crud.need(c, "a_contacts", cid, "contact")
        crud.update(c, "a_contacts", cid, body.model_dump(exclude_unset=True))
        return {"ok": True}


@router.post("/interactions")
def create_interaction(body: S.Interaction):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "sponsor_id", "type")
    with db() as c:
        crud.need(c, "a_sponsors", data["sponsor_id"], "sponsor")
        _check_date(data.get("date"), "date"); _check_date(data.get("meeting_date"), "meeting_date")
        data.setdefault("date", _today(c))
        if not data.get("campaign_id"):
            data["campaign_id"] = (one(c, "SELECT campaign_id FROM a_sponsors WHERE id=?", (data["sponsor_id"],)) or {}).get("campaign_id")
        data.update(id=next_id(c, "a_interactions", "INT"), simulated=1)
        crud.insert(c, "a_interactions", data)
        return {"id": data["id"]}


@router.patch("/interactions/{iid}")
def patch_interaction(iid: str, body: S.Interaction):
    with db() as c:
        crud.need(c, "a_interactions", iid, "interaction")
        crud.update(c, "a_interactions", iid, body.model_dump(exclude_unset=True))
        return {"ok": True}


# ------------------------------------------------------------------ opportunities / pipeline
def _opp_row(ctx: A.Ctx, o: dict) -> dict:
    sp = ctx.sponsors.get(o["sponsor_id"], {})
    ver = ctx.verified_by_opp().get(o["id"], 0.0)
    age = (ctx.as_of - A.d(o["stage_entered_date"])).days if o["stage_entered_date"] else None
    opened = o["stage"] in A.OPEN_STAGES
    return {**o, "sponsor": sp.get("name"), "industry": sp.get("industry"), "campaign": (ctx.camp.get(o["campaign_id"]) or {}).get("name"),
            "owner": ctx.owner(o["owner_id"]), "stage_age_days": age,
            "stalled": bool(opened and age is not None and age > ctx.cfg["guardrails"]["deal_velocity"]["max_stage_age_days"]),
            "verified_received": ver, "outstanding": max(0.0, (o["signed_value"] or 0) - ver) if o["stage"] == "signed" and o["support_type"] == "cash" else 0.0,
            "agency": (ctx.agencies.get(o["agency_id"]) or {}).get("name") if o["agency_id"] else None,
            "talent": (ctx.talent.get(o["talent_id"]) or {}).get("name") if o["talent_id"] else None}


@router.get("/opportunities")
def list_opps(search: str = "", stage: str | None = None, campaign_id: str | None = None, owner_id: str | None = None, support_type: str | None = None):
    with db() as c:
        ctx = _ctx(c)
        out = []
        for o in ctx.opps:
            r = _opp_row(ctx, o)
            if stage and o["stage"] != stage: continue
            if campaign_id and o["campaign_id"] != campaign_id: continue
            if owner_id and o["owner_id"] != owner_id: continue
            if support_type and o["support_type"] != support_type: continue
            if search and search.lower() not in f"{r['sponsor']} {o['name']} {o['id']} {r['industry']}".lower(): continue
            out.append(r)
        return sorted(out, key=lambda r: (-(ORDER.get(r["stage"], -1)), r["sponsor"] or ""))


@router.get("/opportunities/{oid}")
def opp_detail(oid: str):
    with db() as c:
        ctx = _ctx(c)
        o = crud.need(c, "a_opportunities", oid, "opportunity")
        pays = [p for p in ctx.payment_rows() if p["opportunity_id"] == oid]
        return {"opportunity": _opp_row(ctx, o), "stage_history": rows(c, "SELECT * FROM a_stage_history WHERE opportunity_id=? ORDER BY entered_date, id", (oid,)),
                "payments": pays, "interactions": [i for i in ctx.inter if i["sponsor_id"] == o["sponsor_id"]][:20], "tasks": [t for t in ctx.tasks if t["opportunity_id"] == oid]}


def _log_stage(c, oid, stage, date_, note):
    c.execute("INSERT INTO a_stage_history (opportunity_id, stage, entered_date, note, logged_at) VALUES (?,?,?,?,?)", (oid, stage, date_, note, today_iso()))


def _apply_stage(c, opp: dict, new_stage: str, note: str | None, signed_value: float | None = None) -> dict:
    today = _today(c)
    patch = {"stage": new_stage, "stage_entered_date": today}
    if new_stage == "signed":
        sv = signed_value if signed_value else (opp["signed_value"] or opp["proposed_value"])
        if not sv or sv <= 0:
            raise HTTPException(422, "A signed opportunity needs a signed value > 0")
        patch["signed_value"] = sv
        patch["next_action"] = None
        patch["expected_close"] = None
    elif new_stage in ("lost", "withdrawn"):
        patch["signed_value"] = 0
    if ORDER.get(new_stage, -1) >= 2 and not opp.get("qualified_date"):
        patch["qualified_date"] = today
    crud.update(c, "a_opportunities", opp["id"], patch)
    _log_stage(c, opp["id"], new_stage, today, note)
    return patch


@router.post("/opportunities")
def create_opp(body: S.Opportunity):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "sponsor_id", "campaign_id")
    with db() as c:
        sp = crud.need(c, "a_sponsors", data["sponsor_id"], "sponsor")
        camp = crud.need(c, "a_campaigns", data["campaign_id"], "campaign")
        today = _today(c)
        data.setdefault("support_type", "in_kind" if camp["type"] == "in_kind" else "cash")
        if data["support_type"] == "in_kind" and camp["type"] != "in_kind":
            raise HTTPException(422, "In-kind opportunities must belong to the in-kind campaign (they never count as cash)")
        if data["support_type"] == "cash" and camp["type"] == "in_kind":
            raise HTTPException(422, "Cash opportunities cannot belong to the in-kind campaign")
        _check_date(data.get("expected_close"), "expected_close")
        stage = data.pop("stage", "prospecting")
        data.pop("stage_note", None)
        data.update(id=next_id(c, "a_opportunities", "OPP"), stage="prospecting", created_date=today, stage_entered_date=today, simulated=1,
                    name=data.get("name") or f"{sp['name']} — CampusFest Mumbai partnership", owner_id=data.get("owner_id") or sp["owner_id"] or camp["owner_id"])
        crud.insert(c, "a_opportunities", data)
        _log_stage(c, data["id"], "prospecting", today, "Created")
        if stage != "prospecting":
            _apply_stage(c, {**data}, stage, "Created at stage", data.get("signed_value"))
        return {"id": data["id"]}


@router.patch("/opportunities/{oid}")
def patch_opp(oid: str, body: S.Opportunity):
    with db() as c:
        o = crud.need(c, "a_opportunities", oid, "opportunity")
        data = body.model_dump(exclude_unset=True)
        note = data.pop("stage_note", None)
        for k in ("expected_close", "next_action_due", "qualified_date"):
            _check_date(data.get(k), k)
        if "support_type" in data and data["support_type"] != o["support_type"]:
            raise HTTPException(422, "support_type cannot be changed after creation")
        new_stage = data.pop("stage", None)
        if "signed_value" in data and (new_stage or o["stage"]) != "signed" and not new_stage:
            data["signed_value"] = 0 if o["stage"] != "signed" else data["signed_value"]
        crud.update(c, "a_opportunities", oid, data)
        if new_stage and new_stage != o["stage"]:
            _apply_stage(c, {**o, **data}, new_stage, note, data.get("signed_value"))
        elif new_stage == o["stage"] and note:
            _log_stage(c, oid, o["stage"], _today(c), note)
        return {"ok": True}


@router.post("/opportunities/{oid}/stage")
def change_stage(oid: str, body: S.StageChange):
    with db() as c:
        o = crud.need(c, "a_opportunities", oid, "opportunity")
        if o["stage"] == body.stage:
            raise HTTPException(400, "Opportunity is already in that stage")
        _apply_stage(c, o, body.stage, body.note, body.signed_value)
        return {"ok": True, "stage": body.stage}


# ------------------------------------------------------------------ campaigns
@router.get("/campaigns")
def campaigns():
    with db() as c:
        ctx = _ctx(c)
        perf = A.campaign_performance(ctx)
        total = sum(p["budget"] or 0 for p in perf)
        cap = ctx.cfg["budget"]["direct_total_inr"]
        cash_t = sum(p["target"] for p in perf if p["type"] == "cash")
        return {"campaigns": perf, "budget_total": total, "budget_cap": cap, "over_cap": total > cap + 1e-9, "contingency": ctx.cfg["budget"]["contingency_inr"],
                "spent_total": sum(p["spent"] for p in perf), "cash_target_sum": cash_t, "case": ctx.case, "cash_target_overall": ctx.cfg["cases"][ctx.case]["target_cash_inr"],
                "decisions": ctx.decisions, "prioritization": ctx.cfg["prioritization"],
                "warnings": ([f"Allocated budgets (₹{A.inr(total)}) exceed the ₹{A.inr(cap)} direct campaign budget."] if total > cap + 1e-9 else [])
                + ([f"Cash campaign targets sum to ₹{A.inr(cash_t)} but the {ctx.case} target is ₹{A.inr(ctx.cfg['cases'][ctx.case]['target_cash_inr'])}."] if abs(cash_t - ctx.cfg["cases"][ctx.case]["target_cash_inr"]) > 1 else [])}


@router.patch("/campaigns/{cid}")
def patch_campaign(cid: str, body: S.CampaignPatch):
    with db() as c:
        crud.need(c, "a_campaigns", cid, "campaign")
        crud.update(c, "a_campaigns", cid, body.model_dump(exclude_unset=True))
        return {"ok": True}


@router.post("/campaigns/sync-from-config")
def sync_campaigns():
    """Adds campaigns present in strategy.json but missing from the DB. NEVER overwrites existing (user-edited) campaigns."""
    added = []
    with db() as c:
        have = {r["config_key"] for r in rows(c, "SELECT config_key FROM a_campaigns")}
        for cfg in strategy()["campaigns"]:
            if cfg["key"] not in have:
                cid = next_id(c, "a_campaigns", "CMP", 2)
                crud.insert(c, "a_campaigns", {"id": cid, "config_key": cfg["key"], "rank": cfg["rank"], "name": cfg["name"], "type": cfg["type"], "objective": cfg["objective"],
                                               "owner_id": cfg["owner_id"], "status": "active", "start_day": cfg["start_day"], "end_day": cfg["end_day"], "base_target": cfg["base_target_inr"],
                                               "stretch_target": cfg["stretch_target_inr"], "budget": cfg["budget_inr"], "pilot": cfg["pilot"], "primary_kpi": cfg["primary_kpi"], "risk": cfg["risk"],
                                               "resources": cfg["resources"], "allocation": cfg["allocation"]})
                added.append(cid)
    return {"added": added, "note": "Existing campaign records were not modified."}


@router.get("/expenditures")
def expenditures(campaign_id: str | None = None):
    with db() as c:
        q = "SELECT * FROM a_expenditures" + (" WHERE campaign_id=?" if campaign_id else "") + " ORDER BY date DESC, id DESC"
        return rows(c, q, (campaign_id,) if campaign_id else ())


@router.post("/expenditures")
def add_expenditure(body: S.Expenditure):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "campaign_id", "amount")
    with db() as c:
        crud.need(c, "a_campaigns", data["campaign_id"], "campaign")
        _check_date(data.get("date"), "date")
        data.setdefault("date", _today(c))
        data.update(id=next_id(c, "a_expenditures", "EXPN"), simulated=1)
        crud.insert(c, "a_expenditures", data)
        return {"id": data["id"]}


@router.delete("/expenditures/{eid}")
def del_expenditure(eid: str):
    with db() as c:
        crud.need(c, "a_expenditures", eid, "expenditure")
        c.execute("DELETE FROM a_expenditures WHERE id=?", (eid,))
        return {"ok": True}


# ------------------------------------------------------------------ experiments / decisions / insights
@router.get("/experiments")
def experiments():
    with db() as c:
        ctx = _ctx(c)
        return {"experiments": EX.evaluate_all(ctx), "as_of": ctx.as_of.isoformat(), "campaign_day": ctx.campaign_day, "decisions": ctx.decisions,
                "workflow": ["Monitor", "Diagnose", "Recommend", "Execute", "Reassess"], "cadence": ctx.cfg["guardrails"]["review_cadence"], "sample_note": ctx.cfg["experiments"]["sample_note"]}


@router.patch("/experiments/{eid}")
def patch_experiment(eid: str, body: S.Experiment):
    with db() as c:
        crud.need(c, "a_experiments", eid, "experiment")
        data = body.model_dump(exclude_unset=True)
        _check_date(data.get("start_date"), "start_date"); _check_date(data.get("review_date"), "review_date")
        crud.update(c, "a_experiments", eid, data)
        return {"ok": True}


@router.post("/decisions")
def add_decision(body: S.Decision):
    with db() as c:
        crud.need(c, "a_campaigns", body.campaign_id, "campaign")
        data = body.model_dump(exclude_unset=True)
        data.update(id=next_id(c, "a_decisions", "DEC"), decided_date=_today(c), logged_at=A.today_iso() if hasattr(A, "today_iso") else None)
        from ..config import today_iso
        data["logged_at"] = today_iso()
        crud.insert(c, "a_decisions", data)
        return {"id": data["id"]}


@router.get("/insights")
def insights():
    with db() as c:
        ctx = _ctx(c)
        return {"insights": RC.generate(ctx), "as_of": ctx.as_of.isoformat(), "engine": "Performance Insights (deterministic rules; not AI)"}


# ------------------------------------------------------------------ finance
@router.get("/finance")
def finance():
    with db() as c:
        ctx = _ctx(c)
        fin = A.finance_summary(ctx)
        pays = ctx.payment_rows()
        ver = ctx.verified_by_opp()
        agencies = []
        for a in ctx.agencies.values():
            opps = [o for o in ctx.opps if o["agency_id"] == a["id"]]
            v = sum(ver.get(o["id"], 0) for o in opps)
            rate = a["commission_rate"] if a["commission_rate"] is not None else ctx.settings["commission_default_rate"]
            paid = sum(x["amount"] for x in ctx.comm_pay if x["agency_id"] == a["id"])
            agencies.append({**a, "rate": rate, "attributable_verified": v, "accrued": v * rate, "paid": paid, "owed": v * rate - paid, "net_cash": v - v * rate,
                             "signed_value": sum(o["signed_value"] for o in opps if o["stage"] == "signed"), "opportunities": len(opps)})
        return {"summary": fin, "payments": pays, "agencies": agencies, "commission_payments": ctx.comm_pay, "inkind": ctx.inkind_rows(),
                "planned_expenses": list(ctx.planned.values()), "talent": list(ctx.talent.values()),
                "signed_opportunities": [{"id": o["id"], "label": f"{ctx.sponsors[o['sponsor_id']]['name']} — ₹{A.inr(o['signed_value'])}", "signed_value": o["signed_value"], "outstanding": max(0, o["signed_value"] - ver.get(o["id"], 0))} for o in ctx.signed_cash_opps()],
                "forecast": FC.forecast(ctx), "as_of": ctx.as_of.isoformat(), "festival_start": ctx.festival.isoformat(),
                "rule": "Only VERIFIED receipts dated on/before the as-of date and before festival opening count as cash. Scheduled payments and confirmed value are never cash."}


@router.post("/payments")
def create_payment(body: S.Payment):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "opportunity_id", "scheduled_amount", "due_date")
    with db() as c:
        o = crud.need(c, "a_opportunities", data["opportunity_id"], "opportunity")
        _check_date(data["due_date"], "due_date")
        if o["support_type"] != "cash" or o["stage"] != "signed":
            raise HTTPException(422, "Payments can only be scheduled for SIGNED CASH opportunities (in-kind is never cash).")
        sched = one(c, "SELECT COALESCE(SUM(scheduled_amount),0) s FROM a_payments WHERE opportunity_id=?", (o["id"],))["s"]
        if sched + data["scheduled_amount"] > o["signed_value"] + 0.5:
            raise HTTPException(422, f"Total scheduled (₹{A.inr(sched + data['scheduled_amount'])}) would exceed the signed value (₹{A.inr(o['signed_value'])})")
        data.update(id=next_id(c, "a_payments", "PAY"), simulated=1)
        crud.insert(c, "a_payments", data)
        return {"id": data["id"]}


@router.patch("/payments/{pid}")
def patch_payment(pid: str, body: S.Payment):
    with db() as c:
        p = crud.need(c, "a_payments", pid, "payment")
        data = body.model_dump(exclude_unset=True)
        data.pop("opportunity_id", None)
        _check_date(data.get("due_date"), "due_date")
        crud.update(c, "a_payments", pid, data)
        return {"ok": True}


@router.delete("/payments/{pid}")
def delete_payment(pid: str):
    with db() as c:
        crud.need(c, "a_payments", pid, "payment")
        if one(c, "SELECT 1 FROM a_receipts WHERE payment_id=?", (pid,)):
            raise HTTPException(409, "This payment has receipts; remove them first")
        c.execute("DELETE FROM a_payments WHERE id=?", (pid,))
        return {"ok": True}


def _receipt_checks(c, payment, amount, receipt_date, exclude=None):
    ctx_asof = A.d(_today(c))
    rd = A.d(receipt_date)
    if rd > ctx_asof:
        raise HTTPException(422, f"Receipt date {receipt_date} is after the as-of date {ctx_asof}; receipts cannot be recorded in the future.")
    got = one(c, "SELECT COALESCE(SUM(amount),0) s FROM a_receipts WHERE payment_id=? AND id IS DISTINCT FROM ?", (payment["id"], exclude))["s"]
    if got + amount > payment["scheduled_amount"] + 0.5:
        raise HTTPException(422, f"Receipts (₹{A.inr(got + amount)}) would exceed the scheduled amount (₹{A.inr(payment['scheduled_amount'])})")


@router.post("/receipts")
def create_receipt(body: S.Receipt):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "payment_id", "amount")
    with db() as c:
        p = crud.need(c, "a_payments", data["payment_id"], "payment")
        data.setdefault("receipt_date", _today(c))
        _check_date(data["receipt_date"], "receipt_date")
        _receipt_checks(c, p, data["amount"], data["receipt_date"])
        data.update(id=next_id(c, "a_receipts", "RCP"), simulated=1, verified=int(bool(data.get("verified", 0))))
        crud.insert(c, "a_receipts", data)
        return {"id": data["id"]}


@router.patch("/receipts/{rid}")
def patch_receipt(rid: str, body: S.Receipt):
    with db() as c:
        r = crud.need(c, "a_receipts", rid, "receipt")
        data = body.model_dump(exclude_unset=True)
        data.pop("payment_id", None)
        p = crud.need(c, "a_payments", r["payment_id"])
        _receipt_checks(c, p, data.get("amount", r["amount"]), data.get("receipt_date", r["receipt_date"]), exclude=rid)
        if "verified" in data:
            data["verified"] = int(bool(data["verified"]))
        crud.update(c, "a_receipts", rid, data)
        return {"ok": True}


@router.delete("/receipts/{rid}")
def delete_receipt(rid: str):
    with db() as c:
        crud.need(c, "a_receipts", rid, "receipt")
        c.execute("DELETE FROM a_receipts WHERE id=?", (rid,))
        return {"ok": True}


@router.post("/receipts/quick")
def quick_receipt(body: S.QuickReceipt):
    """Record a receipt against an opportunity: allocate to its earliest unsettled payments; any remainder gets an ad-hoc payment line (never exceeding the signed value)."""
    with db() as c:
        o = crud.need(c, "a_opportunities", body.opportunity_id, "opportunity")
        if o["support_type"] != "cash" or o["stage"] != "signed":
            raise HTTPException(422, "Receipts can only be recorded against SIGNED CASH opportunities.")
        rdate = body.receipt_date or _today(c)
        _check_date(rdate, "receipt_date")
        if A.d(rdate) > A.d(_today(c)):
            raise HTTPException(422, "Receipt date cannot be after the as-of date.")
        received = one(c, "SELECT COALESCE(SUM(r.amount),0) s FROM a_receipts r JOIN a_payments p ON p.id=r.payment_id WHERE p.opportunity_id=?", (o["id"],))["s"]
        if received + body.amount > o["signed_value"] + 0.5:
            raise HTTPException(422, f"Receipts would total ₹{A.inr(received + body.amount)}, above the signed value ₹{A.inr(o['signed_value'])}")
        remaining, created = body.amount, []
        for p in rows(c, "SELECT * FROM a_payments WHERE opportunity_id=? ORDER BY due_date, id", (o["id"],)):
            got = one(c, "SELECT COALESCE(SUM(amount),0) s FROM a_receipts WHERE payment_id=?", (p["id"],))["s"]
            room = p["scheduled_amount"] - got
            if room > 0.5 and remaining > 0:
                take = min(room, remaining)
                rid = next_id(c, "a_receipts", "RCP")
                crud.insert(c, "a_receipts", {"id": rid, "payment_id": p["id"], "amount": take, "receipt_date": rdate, "verified": body.verified, "reference": body.reference, "simulated": 1})
                created.append(rid); remaining -= take
        if remaining > 0.5:
            pid = next_id(c, "a_payments", "PAY")
            crud.insert(c, "a_payments", {"id": pid, "opportunity_id": o["id"], "scheduled_amount": remaining, "due_date": rdate, "note": "Ad-hoc receipt line", "simulated": 1})
            rid = next_id(c, "a_receipts", "RCP")
            crud.insert(c, "a_receipts", {"id": rid, "payment_id": pid, "amount": remaining, "receipt_date": rdate, "verified": body.verified, "reference": body.reference, "simulated": 1})
            created.append(rid)
        return {"receipts": created}


@router.post("/agencies")
def create_agency(body: S.Agency):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "name")
    with db() as c:
        data.update(id=next_id(c, "a_agencies", "AGY"), simulated=1)
        data.setdefault("onboarded_date", _today(c))
        crud.insert(c, "a_agencies", data)
        return {"id": data["id"]}


@router.patch("/agencies/{aid}")
def patch_agency(aid: str, body: S.Agency):
    with db() as c:
        crud.need(c, "a_agencies", aid, "agency")
        crud.update(c, "a_agencies", aid, body.model_dump(exclude_unset=True))
        return {"ok": True}


@router.post("/talent")
def create_talent(body: S.Talent):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "name")
    with db() as c:
        data.update(id=next_id(c, "a_talent", "TAL"), simulated=1)
        data.setdefault("onboarded_date", _today(c))
        crud.insert(c, "a_talent", data)
        return {"id": data["id"]}


@router.patch("/talent/{tid}")
def patch_talent(tid: str, body: S.Talent):
    with db() as c:
        crud.need(c, "a_talent", tid, "talent partner")
        crud.update(c, "a_talent", tid, body.model_dump(exclude_unset=True))
        return {"ok": True}


@router.post("/commission-payments")
def create_commission_payment(body: S.CommissionPayment):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "agency_id", "amount")
    with db() as c:
        crud.need(c, "a_agencies", data["agency_id"], "agency")
        data.setdefault("paid_date", _today(c))
        data.update(id=next_id(c, "a_commission_payments", "CPY"), simulated=1)
        crud.insert(c, "a_commission_payments", data)
        return {"id": data["id"]}


@router.post("/planned-expenses")
def create_planned(body: S.PlannedExpense):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "category", "amount")
    with db() as c:
        data["id"] = next_id(c, "a_planned_expenses", "EXP")
        crud.insert(c, "a_planned_expenses", data)
        return {"id": data["id"]}


@router.post("/inkind")
def create_inkind(body: S.InKind):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "sponsor_id", "expense_id", "agreed_items")
    with db() as c:
        crud.need(c, "a_sponsors", data["sponsor_id"], "sponsor"); crud.need(c, "a_planned_expenses", data["expense_id"], "planned expense")
        _check_date(data.get("delivery_deadline"), "delivery_deadline")
        data.update(id=next_id(c, "a_inkind", "INK"), simulated=1)
        crud.insert(c, "a_inkind", data)
        return {"id": data["id"]}


@router.patch("/inkind/{kid}")
def patch_inkind(kid: str, body: S.InKind):
    with db() as c:
        k = crud.need(c, "a_inkind", kid, "in-kind commitment")
        data = body.model_dump(exclude_unset=True)
        _check_date(data.get("delivery_deadline"), "delivery_deadline")
        new_status = data.get("status", k["status"])
        validated = data.get("validated_value", k["validated_value"])
        if new_status == "delivered" and not data.get("actual_avoided") and not k["actual_avoided"]:
            planned = (one(c, "SELECT amount FROM a_planned_expenses WHERE id=?", (k["expense_id"],)) or {"amount": validated})["amount"]
            data["actual_avoided"] = min(validated or 0, planned)  # genuine expenditure avoided, never retail value
        if new_status != "delivered":
            data.setdefault("actual_avoided", 0 if k["status"] != "delivered" else k["actual_avoided"])
        crud.update(c, "a_inkind", kid, data)
        return {"ok": True}


# ------------------------------------------------------------------ tasks
def _task_rows(ctx: A.Ctx, **f):
    out = []
    for t in ctx.tasks:
        due = A.d(t["due_date"]) if t["due_date"] else None
        open_ = t["status"] != "completed"
        r = {**t, "owner": ctx.owner(t["owner_id"]), "campaign": (ctx.camp.get(t["campaign_id"]) or {}).get("name"),
             "sponsor": (ctx.sponsors.get(t["sponsor_id"]) or {}).get("name"), "overdue": bool(open_ and due and due < ctx.as_of),
             "due_today": bool(open_ and due == ctx.as_of), "upcoming": bool(open_ and due and due > ctx.as_of)}
        if f.get("status") and t["status"] != f["status"]: continue
        if f.get("owner_id") and t["owner_id"] != f["owner_id"]: continue
        if f.get("campaign_id") and t["campaign_id"] != f["campaign_id"]: continue
        if f.get("priority") and t["priority"] != f["priority"]: continue
        if f.get("search") and f["search"].lower() not in (t["title"] + " " + (t["description"] or "") + " " + t["id"]).lower(): continue
        out.append(r)
    return out


@router.get("/tasks")
def tasks(status: str | None = None, owner_id: str | None = None, campaign_id: str | None = None, priority: str | None = None, search: str = ""):
    with db() as c:
        ctx = _ctx(c)
        allr = _task_rows(ctx)
        lst = _task_rows(ctx, status=status, owner_id=owner_id, campaign_id=campaign_id, priority=priority, search=search)
        done = sum(1 for t in allr if t["status"] == "completed")
        return {"tasks": sorted(lst, key=lambda t: (t["status"] == "completed", t["due_date"] or "9999")),
                "stats": {"total": len(allr), "completed": done, "completion_rate": A.safe_div(done, len(allr)), "overdue": sum(t["overdue"] for t in allr),
                          "due_today": sum(t["due_today"] for t in allr), "upcoming": sum(t["upcoming"] for t in allr), "blocked": sum(t["status"] == "blocked" for t in allr)},
                "as_of": ctx.as_of.isoformat()}


@router.post("/tasks")
def create_task(body: S.Task):
    data = body.model_dump(exclude_unset=True)
    crud.require(data, "title")
    with db() as c:
        _check_date(data.get("due_date"), "due_date")
        if data.get("insight_key") and one(c, "SELECT 1 FROM a_tasks WHERE insight_key=? AND status!='completed'", (data["insight_key"],)):
            raise HTTPException(409, "An open task already exists for this insight")
        today = _today(c)
        data.update(id=next_id(c, "a_tasks", "TSK"), created_date=today, simulated=1, status=data.get("status", "todo"), priority=data.get("priority", "medium"))
        if data["status"] == "completed":
            data["completed_date"] = today
        crud.insert(c, "a_tasks", data)
        return {"id": data["id"]}


@router.patch("/tasks/{tid}")
def patch_task(tid: str, body: S.Task):
    with db() as c:
        t = crud.need(c, "a_tasks", tid, "task")
        data = body.model_dump(exclude_unset=True)
        _check_date(data.get("due_date"), "due_date")
        if "status" in data:
            data["completed_date"] = _today(c) if data["status"] == "completed" else None
        crud.update(c, "a_tasks", tid, data)  # NOTE: completing a task never changes any revenue figure
        return {"ok": True}


@router.delete("/tasks/{tid}")
def delete_task(tid: str):
    with db() as c:
        crud.need(c, "a_tasks", tid, "task")
        c.execute("DELETE FROM a_tasks WHERE id=?", (tid,))
        return {"ok": True}
