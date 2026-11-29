"""Historical (CampusFest 2025) import + analytics. Source records are immutable.

Snapshot rule (from the workbook 'Read me'): a selected date means END OF THAT DAY in Asia/Kolkata;
histories are full-state versions, so we take the LATEST version <= cutoff per entity (never sum states);
nothing after the cutoff may influence the snapshot (no future leakage).
"""
from __future__ import annotations

import pandas as pd

from ..config import WORKBOOK_PATH, today_iso
from ..database import cached_rows, columns, db, one, read_df, rows

SHEETS = {
    "Event": ("h_event", None),
    "Targets": ("h_targets", None),
    "Brands": ("h_brands", "brand_id"),
    "Sponsor contacts": ("h_contacts", "contact_id"),
    "Sponsor campaigns": ("h_campaigns", "sponsor_campaign_id"),
    "Sponsor interactions": ("h_interactions", "interaction_id"),
    "Brand qualification": ("h_qualification", "history_id"),
    "Partner opportunities": ("h_opportunities", "opportunity_id"),
    "Opportunity history": ("h_opp_history", "history_id"),
    "Sponsor activations": ("h_activations", "activation_id"),
}
EXPECTED = {  # validation benchmarks (never used as displayed values)
    "Brands": 180, "Sponsor contacts": 270, "Sponsor campaigns": 6, "Sponsor interactions": 953,
    "Brand qualification": 434, "Partner opportunities": 58, "Opportunity history": 230, "Sponsor activations": 3,
}


def _iso(v):
    if pd.isna(v):
        return None
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return str(v)


def import_workbook(force: bool = False) -> dict:
    """Idempotent: replaces ONLY h_* tables. Never touches a_* (active) tables."""
    xl = pd.read_excel(WORKBOOK_PATH, sheet_name=None)
    log = []
    with db() as c:
        done = c.execute("SELECT 1 FROM meta WHERE key='historical_imported'").fetchone()
        if done and not force:
            return {"status": "already_imported", "log": rows(c, "SELECT * FROM h_import_log")}
        c.execute("DELETE FROM h_import_log")
        for sheet, (table, key) in SHEETS.items():
            df = xl[sheet].copy()
            raw = len(df)
            for col in df.columns:
                if "date" in col or col.endswith("_at") or col in ("history_start", "history_end"):
                    df[col] = df[col].map(_iso)
            if key:
                # identical copies of one ID are import retries -> drop; conflicting payloads keep first and are reported
                df = df.drop_duplicates()
                conflicts = int(df.duplicated(subset=[key]).sum())
                df = df.drop_duplicates(subset=[key], keep="first")
            else:
                df = df.drop_duplicates()
                conflicts = 0
            cols = columns(c, table)
            df = df[[x for x in df.columns if x in cols]]
            df = df.astype(object).where(df.notna(), None)
            c.execute(f"DELETE FROM {table}")
            c.executemany(
                f"INSERT INTO {table} ({','.join(df.columns)}) VALUES ({','.join('?' * len(df.columns))})",
                [tuple(r) for r in df.itertuples(index=False, name=None)],
            )
            entry = {"sheet": sheet, "raw_rows": raw, "unique_rows": len(df), "duplicates_removed": raw - len(df), "conflicting_payloads": conflicts}
            log.append(entry)
            c.execute("INSERT INTO h_import_log VALUES (?,?,?,?,?)", (sheet, raw, len(df), raw - len(df), today_iso()))
        c.execute("INSERT INTO meta(key,value) VALUES('historical_imported',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (today_iso(),))
    return {"status": "imported", "log": log}


def validation_report() -> list[dict]:
    with db() as c:
        out = []
        for l in rows(c, "SELECT * FROM h_import_log"):
            exp = EXPECTED.get(l["sheet"])
            out.append({**l, "expected_raw": exp, "raw_matches_expected": (exp == l["raw_rows"]) if exp is not None else None})
        return out


# ---------------------------------------------------------------- snapshots
def _cutoff(conn, cutoff: str | None) -> str:
    ev = cached_rows(conn, "SELECT * FROM h_event")[0]
    d = cutoff or ev["history_end"][:10]
    return f"{d} 23:59:59"


def _latest(df: pd.DataFrame, key: str, cut: str) -> pd.DataFrame:
    """Latest full-state version per entity with effective_at <= cutoff."""
    d = df[df["effective_at"] <= cut].sort_values(["effective_at", "history_id"])
    return d.groupby(key).tail(1)


def _upto(df: pd.DataFrame, col: str, cut: str) -> pd.DataFrame:
    """Rows whose ISO-text timestamp column is <= cutoff (same semantics as SQL `col <= ?`; NULLs excluded)."""
    return df[df[col].notna() & (df[col] <= cut)]


def _opp_state(conn, cut: str) -> pd.DataFrame:
    h = read_df(conn, "SELECT * FROM h_opp_history")
    o = _upto(read_df(conn, "SELECT * FROM h_opportunities"), "created_at", cut)
    latest = _latest(h, "opportunity_id", cut)[["opportunity_id", "stage", "proposed_value_inr", "confirmed_value_inr", "owner_name", "effective_at"]]
    s = o.merge(latest, on="opportunity_id", how="left")
    # ever reached proposal-or-later at/before cutoff (history is state-versioned, so look at all versions <= cut)
    hh = h[h["effective_at"] <= cut]
    reached = set(hh[hh["stage"].isin(["proposal_sent", "negotiating", "partner_confirmed"])]["opportunity_id"])
    s["reached_proposal"] = s["opportunity_id"].isin(reached)
    return s


def summary(cutoff: str | None = None) -> dict:
    with db() as c:
        cut = _cutoff(c, cutoff)
        ev = cached_rows(c, "SELECT * FROM h_event")[0]
        brands = _upto(read_df(c, "SELECT * FROM h_brands"), "created_at", cut)
        inter = _upto(read_df(c, "SELECT * FROM h_interactions"), "occurred_at", cut)
        qual = read_df(c, "SELECT * FROM h_qualification")
        opps = _opp_state(c, cut)
        tg = _upto(read_df(c, "SELECT * FROM h_targets"), "effective_at", cut).sort_values("effective_at", ascending=False)

        contacted = inter[inter.event_type.isin(["outreach_sent", "introduction_received", "web_inbound"])].brand_id.nunique()
        replied = inter[inter.event_type == "replied"].brand_id.nunique()
        positive = inter[(inter.event_type == "replied") & (inter.outcome == "positive")].brand_id.nunique()
        meetings = inter[inter.event_type == "meeting_held"].brand_id.nunique()
        q = _latest(qual, "brand_id", cut)
        qcounts = q.qualification_status.value_counts().to_dict()
        cash = opps[opps.support_type == "cash"]
        conf = opps[opps.stage == "partner_confirmed"]
        confc = conf[conf.support_type == "cash"]
        created = pd.to_datetime(opps.set_index("opportunity_id").created_at)
        h = _upto(read_df(c, "SELECT * FROM h_opp_history"), "effective_at", cut)
        h = h[h["stage"] == "partner_confirmed"]
        first_conf = pd.to_datetime(h.groupby("opportunity_id").effective_at.min())
        cyc = ((first_conf - created.reindex(first_conf.index)).dt.total_seconds() / 86400).reindex(conf.opportunity_id).dropna()
        tgt = tg.iloc[0].to_dict() if len(tg) else None
        start = pd.Timestamp(ev["history_start"]); fest = pd.Timestamp(ev["event_starts_at"])
        funnel = [
            {"stage": "Brands (prospects)", "count": int(len(brands)), "level": "brand"},
            {"stage": "Brands reached (outreach / intro / inbound)", "count": int(contacted), "level": "brand"},
            {"stage": "Brands with a reply", "count": int(replied), "level": "brand"},
            {"stage": "Conversations (positive reply)", "count": int(positive), "level": "brand"},
            {"stage": "Cash proposals (proposal stage or later)", "count": int(cash.reached_proposal.sum()), "level": "opportunity"},
            {"stage": "Confirmed cash deals", "count": int(len(confc)), "level": "opportunity"},
        ]
        return {
            "event": ev, "cutoff": cut, "funnel": funnel,
            "kpis": {
                "brands": int(len(brands)), "contacts": int(len(_upto(read_df(c, "SELECT * FROM h_contacts"), "created_at", cut))),
                "opportunities": int(len(opps)),
                "qualified_brands": int(qcounts.get("qualified", 0)),
                "meetings_held_brands": int(meetings),
                "confirmed_partnerships_all": int(len(conf)),
                "confirmed_cash_deals": int(len(confc)),
                "confirmed_cash_value_inr": float(confc.confirmed_value_inr.sum()),
                "confirmed_inkind_deals": int((conf.support_type == "in_kind").sum()),
                "confirmed_inkind_value_inr": float(conf[conf.support_type == "in_kind"].confirmed_value_inr.sum()),
                "confirmed_all_support_value_inr": float(conf.confirmed_value_inr.sum()),
                "avg_confirmed_cash_deal_inr": float(confc.confirmed_value_inr.mean()) if len(confc) else None,
                "max_confirmed_cash_deal_inr": float(confc.confirmed_value_inr.max()) if len(confc) else None,
                "median_confirmation_days": round(float(cyc.median()), 2) if len(cyc) else None,
                "window_days": int((fest - start).days),
                "verified_cash_received_inr": None,  # N/A: the workbook has no bank-receipt data
            },
            "qualification_counts": qcounts,
            "targets": {
                "version": tgt["target_version"] if tgt else None,
                "qualified_brands_goal": tgt["qualified_brands_goal"] if tgt else None,
                "confirmed_partnerships_goal": tgt["confirmed_partnerships_goal"] if tgt else None,
                "qualified_brands_actual": int(qcounts.get("qualified", 0)),
                "confirmed_partnerships_actual": int(len(conf)),
            },
            "notes": [
                "Confirmed value is a reported partnership amount, not cash received; verified cash received is Unknown / N/A.",
                "Funnel stages mix brand-level and opportunity-level counts and are directional.",
                "Interactions de-duplicated on interaction_id (identical import retries removed).",
            ],
        }


def campaigns(cutoff: str | None = None) -> list[dict]:
    with db() as c:
        cut = _cutoff(c, cutoff)
        camp = read_df(c, "SELECT * FROM h_campaigns")
        inter = _upto(read_df(c, "SELECT * FROM h_interactions"), "occurred_at", cut)
        opps = _opp_state(c, cut)
        out = []
        for _, k in camp.iterrows():
            i = inter[inter.sponsor_campaign_id == k.sponsor_campaign_id]
            o = opps[opps.sponsor_campaign_id == k.sponsor_campaign_id]
            conf = o[o.stage == "partner_confirmed"]
            cc = conf[conf.support_type == "cash"]
            roots = i[i.event_type.isin(["outreach_sent", "introduction_received", "web_inbound"])]
            out.append({
                "campaign_id": k.sponsor_campaign_id, "name": k.campaign_name, "channel": k.channel, "owner": k.owner_name,
                "brands_reached": int(roots.brand_id.nunique()), "touches": int(len(roots)),
                "replies": int((i.event_type == "replied").sum()),
                "positive_reply_brands": int(i[(i.event_type == "replied") & (i.outcome == "positive")].brand_id.nunique()),
                "meetings_held": int((i.event_type == "meeting_held").sum()),
                "opportunities": int(len(o)), "proposals": int(o.reached_proposal.sum()),
                "confirmed_all": int(len(conf)), "confirmed_cash": int(len(cc)),
                "confirmed_cash_value_inr": float(cc.confirmed_value_inr.sum()),
                "confirmed_all_support_value_inr": float(conf.confirmed_value_inr.sum()),
                "confirmed_inkind_value_inr": float(conf[conf.support_type == "in_kind"].confirmed_value_inr.sum()),
                "opp_to_confirmed_rate": (len(conf) / len(o)) if len(o) else None,
                "caveat": "Association only; opportunity origin campaign does not prove causation.",
            })
        return out


def deprioritized_check(cutoff: str | None = None) -> dict:
    """Verifies the Slide-2 claim: Brand Discovery Email + Brand Leader LinkedIn + Past Conversation Revival."""
    cs = {r["name"]: r for r in campaigns(cutoff)}
    names = ["Brand Discovery Email", "Brand Leader LinkedIn", "Past Conversation Revival"]
    opps = sum(cs[n]["opportunities"] for n in names)
    conf = sum(cs[n]["confirmed_all"] for n in names)
    return {"campaigns": names, "opportunities": opps, "confirmed": conf, "slide_claim": "33 opportunities, 0 confirmed", "verified": opps == 33 and conf == 0}


def brands(search: str = "", cutoff: str | None = None) -> list[dict]:
    with db() as c:
        cut = _cutoff(c, cutoff)
        b = _upto(read_df(c, "SELECT * FROM h_brands"), "created_at", cut)
        q = _latest(read_df(c, "SELECT * FROM h_qualification"), "brand_id", cut)[["brand_id", "qualification_status", "source_campaign_name"]]
        ct = _upto(read_df(c, "SELECT brand_id, created_at FROM h_contacts"), "created_at", cut).groupby("brand_id").size().rename("n").reset_index()
        op = _upto(read_df(c, "SELECT brand_id, created_at FROM h_opportunities"), "created_at", cut).groupby("brand_id").size().rename("n").reset_index()
        ia_src = _upto(read_df(c, "SELECT brand_id, occurred_at FROM h_interactions"), "occurred_at", cut)
        ia = ia_src.groupby("brand_id").agg(n=("occurred_at", "size"), last_ts=("occurred_at", "max")).reset_index()
        d = b.merge(q, on="brand_id", how="left").merge(ct.rename(columns={"n": "contacts"}), on="brand_id", how="left") \
            .merge(op.rename(columns={"n": "opportunities"}), on="brand_id", how="left") \
            .merge(ia.rename(columns={"n": "interactions", "last_ts": "last_interaction"}), on="brand_id", how="left")
        if search:
            s = search.lower()
            d = d[d.brand_name.str.lower().str.contains(s) | d.industry.str.lower().str.contains(s) | d.brand_id.str.lower().str.contains(s)]
        d = d.astype(object).where(d.notna(), None)
        return d.sort_values("brand_name").to_dict("records")


def brand_detail(brand_id: str, cutoff: str | None = None) -> dict | None:
    with db() as c:
        cut = _cutoff(c, cutoff)
        bs = [r for r in cached_rows(c, "SELECT * FROM h_brands") if r["brand_id"] == brand_id]
        if not bs:
            return None
        f = lambda sql, key, tcol: sorted([r for r in cached_rows(c, sql) if r["brand_id"] == brand_id and r[tcol] is not None and r[tcol] <= cut], key=lambda r: r[tcol])
        pick = lambda r, cols: {k: r[k] for k in cols}
        return {
            "brand": bs[0],
            "contacts": f("SELECT * FROM h_contacts", "contact_id", "created_at"),
            "interactions": [pick(r, ["interaction_id", "event_type", "outcome", "summary", "occurred_at", "campaign_name", "contact_name"]) for r in f("SELECT * FROM h_interactions", "interaction_id", "occurred_at")],
            "qualification_history": [pick(r, ["history_id", "qualification_status", "reason", "source_campaign_name", "effective_at"]) for r in f("SELECT * FROM h_qualification", "history_id", "effective_at")],
            "opportunities": f("SELECT * FROM h_opportunities", "opportunity_id", "created_at"),
            "opportunity_history": [pick(r, ["history_id", "opportunity_id", "stage", "proposed_value_inr", "confirmed_value_inr", "owner_name", "effective_at"]) for r in f("SELECT * FROM h_opp_history", "history_id", "effective_at")],
        }


def opportunities(cutoff: str | None = None) -> list[dict]:
    with db() as c:
        cut = _cutoff(c, cutoff)
        d = _opp_state(c, cut)
        d = d.astype(object).where(d.notna(), None)
        return d.sort_values("created_at").to_dict("records")


def opportunity_history(opportunity_id: str, cutoff: str | None = None) -> list[dict]:
    with db() as c:
        cut = _cutoff(c, cutoff)
        return sorted([r for r in cached_rows(c, "SELECT * FROM h_opp_history") if r["opportunity_id"] == opportunity_id and r["effective_at"] is not None and r["effective_at"] <= cut], key=lambda r: r["effective_at"])


def timeline(cutoff: str | None = None) -> list[dict]:
    """Weekly cumulative: positive-reply brands, qualified brands, confirmed partnerships vs targets."""
    with db() as c:
        ev = cached_rows(c, "SELECT * FROM h_event")[0]
        end = pd.Timestamp(cutoff or ev["history_end"][:10])
        days = pd.date_range(ev["history_start"], end, freq="7D")
        out = []
        for d in days:
            s = summary(d.strftime("%Y-%m-%d"))
            out.append({"date": d.strftime("%Y-%m-%d"), "qualified_brands": s["kpis"]["qualified_brands"],
                        "confirmed_partnerships": s["kpis"]["confirmed_partnerships_all"],
                        "qualified_goal": s["targets"]["qualified_brands_goal"], "confirmed_goal": s["targets"]["confirmed_partnerships_goal"],
                        "conversations": next(f["count"] for f in s["funnel"] if f["stage"].startswith("Conversations"))})
        return out
