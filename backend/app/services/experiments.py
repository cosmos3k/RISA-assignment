"""Scale / Change / Stop rules from Slide 3, evaluated on live operational records.
Thresholds come from data/config/strategy.json -> experiments. Exact numeric comparisons (no rounding)."""
from __future__ import annotations

from .analytics import Ctx, d, inr, safe_div


def _pct(x):
    return "N/A" if x is None else f"{x * 100:.1f}%"


def _classify(value, scale_min, change_min):
    if value >= scale_min:
        return "scale"
    if value >= change_min:
        return "change"
    return "stop"


def _thr_text(conf, unit):
    s, c = conf["scale_min"], conf["change_min"]
    if unit == "ratio":
        return {"scale": f"≥ {s*100:g}%", "change": f"{c*100:g}% to < {s*100:g}%", "stop": f"< {c*100:g}%"}
    top = c - 1
    return {"scale": f"≥ {s:g}", "change": f"{c:g}" + (f"–{s-1:g}" if s - 1 > c else ""), "stop": ("0" if c == 1 else f"0–{top:g}")}


LABEL = {"not_started": "Not started", "collecting_data": "Collecting data", "insufficient_evidence": "Insufficient evidence",
         "scale": "Scale", "change": "Change", "stop": "Stop", "completed": "Completed"}


def _base(ctx: Ctx, e, camp, conf):
    thr = _thr_text(conf, conf["unit"])
    return {
        "id": e["id"], "campaign_id": camp["id"], "campaign_key": camp["config_key"], "campaign_name": camp["name"], "rank": camp["rank"],
        "hypothesis": e["hypothesis"], "pilot_scope": e["pilot_scope"], "start_date": e["start_date"], "review_date": e["review_date"],
        "owner_id": e["owner_id"], "owner": ctx.owner(e["owner_id"]), "metric_name": conf["metric"], "unit": conf["unit"],
        "thresholds": {"scale": thr["scale"], "change": thr["change"], "stop": thr["stop"]}, "action": conf["action"],
        "validate": conf.get("validate", []), "completed": bool(e["completed"]),
        "current_value": None, "value_display": "N/A", "sample_size": 0, "matured_sample": 0, "min_sample": conf.get("min_sample"),
        "status": "collecting_data", "evidence": [], "explanation": [], "guardrails": [], "partners": [], "breakdown": [],
    }


def _finish(ctx, out, e):
    out["recommendation"] = LABEL[out["status"]]
    latest = next((x for x in ctx.decisions if x["experiment_id"] == e["id"]), None)
    out["last_decision"] = latest
    out["needs_decision"] = out["status"] in ("scale", "change", "stop", "insufficient_evidence") and not out["completed"] and (
        latest is None or (ctx.as_of - d(latest["decided_date"])).days >= 14)
    return out


def _ratio(ctx, e, camp, conf, itype):
    out = _base(ctx, e, camp, conf)
    start = d(e["start_date"])
    items = [i for i in ctx.inter if i["campaign_id"] == camp["id"] and i["type"] == itype and i["qualified"] and d(i["date"]) <= ctx.as_of]
    matured = [i for i in items if (ctx.as_of - d(i["date"])).days >= conf["maturity_days"]]
    meetings = [i for i in matured if i["meeting_date"] and d(i["meeting_date"]) <= ctx.as_of]
    val = safe_div(len(meetings), len(matured))
    out.update({"current_value": val, "value_display": _pct(val), "sample_size": len(items), "matured_sample": len(matured),
                "evidence": [{"type": "interaction", "id": i["id"], "label": f"{i['id']} ({i['date']})" + (" → meeting" if i in meetings else "")} for i in matured[:60]]})
    for seg in sorted({i["segment"] for i in matured if i["segment"]}):
        sm = [i for i in matured if i["segment"] == seg]
        mm = [i for i in sm if i["meeting_date"] and d(i["meeting_date"]) <= ctx.as_of]
        out["breakdown"].append({"segment": seg, "qualified_matured": len(sm), "meetings": len(mm), "rate": safe_div(len(mm), len(sm)), "rate_display": _pct(safe_div(len(mm), len(sm)))})
    day_i = (ctx.as_of - start).days + 1
    ex = out["explanation"]
    if completed(e, out):
        return _finish(ctx, out, e)
    if ctx.as_of < start:
        out["status"] = "not_started"; ex.append(f"Pilot starts {e['start_date']}.")
    elif day_i < conf["review_day"]:
        out["status"] = "collecting_data"
        ex.append(f"Pilot day {day_i} of review day {conf['review_day']}; thresholds apply only at/after the review day. Interim value {_pct(val)} on {len(matured)} matured items.")
    elif len(matured) < conf["min_sample"]:
        out["status"] = "insufficient_evidence"
        ex.append(f"Review day {conf['review_day']} reached, but only {len(matured)} qualified items have matured ({conf['maturity_days']}+ days); at least {conf['min_sample']} are required. Continue the pilot or investigate the bottleneck instead of stopping.")
    else:
        out["status"] = _classify(val, conf["scale_min"], conf["change_min"])
        t = out["thresholds"][out["status"]]
        ex.append(f"Observed {_pct(val)} ({len(meetings)} meetings / {len(matured)} matured qualified items) vs thresholds Scale {out['thresholds']['scale']}, Change {out['thresholds']['change']}, Stop {out['thresholds']['stop']} → {LABEL[out['status']]} ({t}).")
        weak = [b for b in out["breakdown"] if b["rate"] is not None and b["rate"] < conf["change_min"]]
        if weak and out["status"] != "stop":
            ex.append("Weak segment(s): " + ", ".join(f"{b['segment']} {b['rate_display']}" for b in weak) + ". Refine targeting for that segment only; one weak segment does not justify stopping the strategy.")
        if out["status"] == "stop" and len(out["breakdown"]) > 1:
            ex.append("Overall rate is below the stop threshold; review segments before pausing and confirm the sample is representative.")
    return _finish(ctx, out, e)


def completed(e, out):
    if e["completed"]:
        out["status"] = "completed"
        out["explanation"].append("Experiment marked completed by the team.")
        return True
    return False


def _partner_eval(ctx, camp, conf, partners, count_fn, extra_guardrails):
    """Evaluate each partner independently on its own 14-day window."""
    res = []
    for p in partners:
        onboard = d(p["onboarded_date"])
        window_end = onboard.fromordinal(onboard.toordinal() + conf["window_days"])
        items = count_fn(p, onboard, window_end)
        value = len(items)
        row = {"partner_id": p["id"], "partner": p["name"], "onboarded": p["onboarded_date"], "window_end": window_end.isoformat(),
               "qualified": value, "evidence": items, "guardrails": [], "blocked": False}
        if ctx.as_of < onboard:
            row["status"] = "not_started"
        elif ctx.as_of < window_end:
            row["status"] = "collecting_data"
            row["note"] = f"Window open until {window_end.isoformat()}; interim count {value}."
        else:
            st = _classify(value, conf["scale_min"], conf["change_min"])
            row["status"] = st
            if st == "scale":
                gs = extra_guardrails(p)
                row["guardrails"] = gs
                bad = [g for g in gs if not g["ok"]]
                if bad:
                    row["status"], row["blocked"] = "change", True
                    row["note"] = f"Meets the volume threshold ({value} ≥ {conf['scale_min']}) but scaling is blocked until validated: " + "; ".join(g["detail"] for g in bad)
                else:
                    row["note"] = f"{value} qualified in the 14-day window (≥ {conf['scale_min']}); commercial guardrails pass."
            elif st == "change":
                row["note"] = f"{value} qualified in the window (between {conf['change_min']} and {conf['scale_min']-1:g}); refine brief or targeting for this partner."
            else:
                row["note"] = f"Only {value} qualified in the 14-day window (< {conf['change_min']}); replace or pause this partner after confirming no pending leads."
        res.append(row)
    return res


def _rollup(ctx, e, camp, conf, out, partners, noun):
    out["partners"] = partners
    done = [p for p in partners if p["status"] in ("scale", "change", "stop")]
    out["sample_size"], out["matured_sample"] = len(partners), len(done)
    if partners:
        mean = sum(p["qualified"] for p in partners) / len(partners)
        out["current_value"], out["value_display"] = mean, f"{mean:.1f} / {noun}"
    out["evidence"] = [{"type": "partner", "id": p["partner_id"], "label": f"{p['partner']}: {p['qualified']} qualified"} for p in partners]
    ex = out["explanation"]
    if completed(e, out):
        return _finish(ctx, out, e)
    if d(e["start_date"]) > ctx.as_of:
        out["status"] = "not_started"; ex.append(f"Pilot starts {e['start_date']}.")
    elif not partners:
        out["status"] = "insufficient_evidence"; ex.append(f"No {noun}s onboarded yet; nothing to evaluate.")
    elif not done:
        out["status"] = "collecting_data"; ex.append("All 14-day partner windows are still open.")
    else:
        n_s = sum(p["status"] == "scale" for p in done); n_x = sum(p["status"] == "stop" for p in done)
        if n_s == len(done) and len(done) == len(partners):
            out["status"] = "scale"
        elif n_x == len(done) and len(done) >= 2:
            out["status"] = "stop"
        else:
            out["status"] = "change"
        for p in partners:
            ex.append(f"{p['partner']}: {p['qualified']} qualified → {p['status'].upper()}" + (f". {p['note']}" if p.get("note") else ""))
        ex.append("Strategy-level call: each partner is judged independently; the strategy is only stopped if every evaluated partner (min. 2) falls below the stop threshold." if out["status"] != "stop" else
                  "All evaluated partners fell below the stop threshold.")
    return _finish(ctx, out, e)


def _aggregators(ctx, e, camp, conf):
    out = _base(ctx, e, camp, conf)
    ags = sorted(ctx.agencies.values(), key=lambda a: a["id"])

    def items(a, s, en):
        return [{"type": "opportunity", "id": o["id"], "label": f"{o['id']} {o['name']}"} for o in ctx.opps
                if o["agency_id"] == a["id"] and o["qualified_date"] and s <= d(o["qualified_date"]) <= en and d(o["qualified_date"]) <= ctx.as_of]

    def guards(a):
        rate = a["commission_rate"] if a["commission_rate"] is not None else ctx.settings["commission_default_rate"]
        g = [{"name": "Commission economics", "ok": rate <= conf["max_commission_rate"], "detail": f"commission {rate*100:.1f}% vs {conf['max_commission_rate']*100:g}% ceiling"},
             {"name": "Duplicate attribution", "ok": not a["duplicate_attribution_flag"], "detail": "duplicate attribution flagged on this agency's leads"}]
        ver = ctx.verified_by_opp()
        signed = [o for o in ctx.opps if o["agency_id"] == a["id"] and o["stage"] == "signed"]
        g.append({"name": "Lead quality", "ok": True, "detail": f"{len(signed)} signed deal(s) from this agency so far (informational)"})
        return g

    parts = _partner_eval(ctx, camp, conf, [a for a in ags if a["status"] != "terminated"], items, guards)
    return _rollup(ctx, e, camp, conf, out, parts, "agency")


def _talent(ctx, e, camp, conf):
    out = _base(ctx, e, camp, conf)

    def items(t, s, en):
        return [{"type": "interaction", "id": i["id"], "label": f"{i['id']} referral ({i['date']})"} for i in ctx.inter
                if i["talent_id"] == t["id"] and i["type"] == "referral" and i["qualified"] and s <= d(i["date"]) <= en and d(i["date"]) <= ctx.as_of]

    def guards(t):
        return [{"name": "Guest confirmation", "ok": bool(t["confirmed"]), "detail": "guest/creator is not yet confirmed"},
                {"name": "Commercial rights", "ok": bool(t["rights_cleared"]), "detail": "commercial rights not yet cleared"}]

    parts = _partner_eval(ctx, camp, conf, sorted(ctx.talent.values(), key=lambda t: t["id"]), items, guards)
    out = _rollup(ctx, e, camp, conf, out, parts, "talent partner")
    # secondary KPI: referral -> proposal conversion
    refs = [i for i in ctx.inter if i["campaign_id"] == camp["id"] and i["type"] == "referral" and i["qualified"] and d(i["date"]) <= ctx.as_of]
    props = [o for o in ctx.opps if o["talent_id"] and ctx.ever_reached.get(o["id"], -1) >= 3]
    out["secondary"] = {"name": "Referral-to-proposal conversion", "value": safe_div(len(props), len(refs)), "display": _pct(safe_div(len(props), len(refs))), "detail": f"{len(props)} proposals / {len(refs)} qualified referrals"}
    return out


def _inkind(ctx, e, camp, conf):
    out = _base(ctx, e, camp, conf)
    rows_ = ctx.inkind_rows()
    total_planned = sum(p["amount"] for p in ctx.planned.values())
    by_exp: dict[str, float] = {}
    for r in rows_:
        by_exp[r["expense_id"]] = by_exp.get(r["expense_id"], 0) + r["committed_value"]
    covered = sum(min(v, (ctx.planned.get(k) or {"amount": 0})["amount"]) for k, v in by_exp.items())
    cov = safe_div(covered, total_planned)
    proposals = [o for o in ctx.opps if o["campaign_id"] == camp["id"] and ctx.ever_reached.get(o["id"], -1) >= 3]
    out.update({"current_value": cov, "value_display": _pct(cov), "sample_size": len(proposals), "matured_sample": len(proposals),
                "evidence": [{"type": "inkind", "id": r["id"], "label": f"{r['id']} {r['sponsor']} · {r['category']} · ₹{inr(r['committed_value'])} ({r['status']})"} for r in rows_ if r["committed_value"] > 0]})
    out["secondary"] = {"name": "Cost saved", "detail": f"committed ₹{inr(covered)} of ₹{inr(total_planned)} planned expenses; not cash revenue"}
    ex, start = out["explanation"], d(e["start_date"])
    day_i = (ctx.as_of - start).days + 1
    if completed(e, out):
        return _finish(ctx, out, e)
    if ctx.as_of < start:
        out["status"] = "not_started"
    elif day_i < conf["review_day"]:
        out["status"] = "collecting_data"; ex.append(f"Day {day_i}; Day-{conf['review_day']} review not yet reached. Interim coverage {_pct(cov)}.")
    elif len(proposals) < conf["min_sample"]:
        out["status"] = "insufficient_evidence"; ex.append(f"Only {len(proposals)} barter proposals sent; the pilot scope requires {conf['min_sample']} (operational assumption).")
    else:
        out["status"] = _classify(cov, conf["scale_min"], conf["change_min"])
        ex.append(f"Confirmed usable commitments cover {_pct(cov)} of targeted planned expenses vs Scale {out['thresholds']['scale']}, Change {out['thresholds']['change']}, Stop {out['thresholds']['stop']} → {LABEL[out['status']]}.")
    risky = [r for r in rows_ if r["deadline_missed"] or not r["usable"]]
    out["guardrails"] = [{"name": "Procurement deadlines", "ok": not any(r["deadline_missed"] for r in rows_), "detail": "a delivery deadline has passed without delivery"},
                         {"name": "Product quality / usability", "ok": not any((not r["usable"]) for r in rows_), "detail": "at least one commitment is flagged unusable"},
                         {"name": "Genuine replacement value", "ok": True, "detail": "Savings are capped at the planned expense they replace; retail value is never counted."}]
    if out["status"] == "scale" and any(not g["ok"] for g in out["guardrails"]):
        out["status"] = "change"; ex.append("Coverage meets the scale threshold but a delivery/quality guardrail is failing; fix before scaling.")
    return _finish(ctx, out, e)


def evaluate_all(ctx: Ctx) -> list[dict]:
    exps_conf = ctx.cfg["experiments"]
    handlers = {"alumni": lambda e, c, k: _ratio(ctx, e, c, k, "introduction"),
                "inbound": lambda e, c, k: _ratio(ctx, e, c, k, "enquiry"),
                "aggregators": lambda e, c, k: _aggregators(ctx, e, c, k),
                "talent": lambda e, c, k: _talent(ctx, e, c, k),
                "inkind": lambda e, c, k: _inkind(ctx, e, c, k)}
    out = []
    for e in ctx.experiments:
        camp = ctx.camp.get(e["campaign_id"])
        if not camp or camp["config_key"] not in handlers:
            continue
        if camp["status"] == "paused" and not e["completed"]:
            pass  # still evaluated; pause is an operational state, recommendation unchanged
        out.append(handlers[camp["config_key"]](e, camp, exps_conf[camp["config_key"]]))
    out.sort(key=lambda x: (x["rank"] or 99))
    return out
