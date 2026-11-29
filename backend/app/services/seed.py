"""Deterministic (seeded RNG) simulated demonstration data for the ACTIVE campaign (CampusFest Mumbai, ~Day 35).
Idempotent: skips if already seeded. reset_active() wipes ONLY a_* tables. Never touches historical h_* tables.
Every record created here has simulated=1."""
from __future__ import annotations

import json
import random
from datetime import timedelta

from ..config import campaign_start, default_as_of, strategy, today_iso
from ..database import get_meta, rows, set_meta

ACTIVE_TABLES = ["a_team", "a_campaigns", "a_sponsors", "a_contacts", "a_interactions", "a_opportunities", "a_stage_history", "a_payments",
                 "a_receipts", "a_agencies", "a_talent", "a_commission_payments", "a_planned_expenses", "a_inkind", "a_experiments",
                 "a_decisions", "a_tasks", "a_expenditures", "a_scenarios"]
ORDER = ["prospecting", "contacted", "discovery", "proposal_sent", "negotiating", "signed"]

NAMES = {
    "Banking & FinTech": (["Marine", "Apex", "Orbit", "Harbor", "Sterling", "Quanta", "Zenith", "Indus", "Meridian", "Crest", "Vanta", "Lakshya"], ["Bank", "Pay", "Capital", "Wallet", "Finserv", "Credit", "Trust", "Money"]),
    "Electronics & Technology": (["Nova", "Pixel", "Volt", "Helix", "Arc", "Ionic", "Cobalt", "Vector", "Quark", "Nimbus", "Orion", "Zephyr"], ["Devices", "Electronics", "Labs", "Gadgets", "Systems", "Audio", "Mobile"]),
    "FMCG & Beverages": (["Fresh", "Golden", "Spice", "Monsoon", "Saffron", "Kokum", "Urban", "Tandoor", "Coastal", "Maple", "Zing", "Mango"], ["Foods", "Beverages", "Snacks", "Brew", "Fizz", "Dairy", "Naturals"]),
    "Hospitality & Travel": (["Gateway", "Sahara", "Lotus", "Bayview", "Marina", "Skyline", "Trident", "Palm", "Voyage", "Nomad", "Coral", "Haven"], ["Hotels", "Resorts", "Stays", "Airways", "Travels", "Holidays", "Cabs"]),
    "AI & Software": (["Neuro", "Sutra", "Cortex", "Pragya", "Synth", "Logic", "Cloud", "Byte", "Kernel", "Tensor", "Algo", "Datum"], ["AI", "Soft", "Labs", "Cloud", "Analytics", "Stack", "Works"]),
}
INDUSTRIES = list(NAMES)
TITLES = ["Head of Partnerships", "Brand Marketing Manager", "Campus Programs Lead", "Marketing Director", "Sponsorship Manager", "CSR & Community Lead"]
FIRST = ["Aditya", "Neha", "Vikram", "Pooja", "Karan", "Anjali", "Sameer", "Divya", "Rahul", "Tanvi", "Nikhil", "Shreya", "Arjun", "Kavya", "Manav", "Ritika", "Yash", "Isha", "Varun", "Pallavi"]
LAST = ["Sharma", "Iyer", "Patil", "Menon", "Bhatt", "Kapoor", "Joshi", "Chawla", "Reddy", "Sinha", "Dutta", "Naik", "Saxena", "Bose", "Pandey"]


def reset_active(conn):
    for t in ACTIVE_TABLES:
        conn.execute(f"DELETE FROM {t}")
    conn.execute("DELETE FROM sqlite_sequence WHERE name='a_stage_history'")
    conn.execute("DELETE FROM meta WHERE key IN ('active_seeded','as_of_date','target_case','commission_default_rate','stage_probabilities')")


def seed_active(conn, reset: bool = False) -> dict:
    if reset:
        reset_active(conn)
    if get_meta(conn, "active_seeded"):
        return {"status": "already_seeded"}
    cfg = strategy()
    rng = random.Random(20261201)
    cs = campaign_start()
    D = lambda n: (cs + timedelta(days=n - 1)).isoformat()
    AS_OF_DAY = cfg["dates"]["default_as_of_day"]
    now = today_iso()
    ins = lambda table, **kw: conn.execute(f"INSERT INTO {table} ({','.join(kw)}) VALUES ({','.join('?' * len(kw))})", tuple(kw.values()))

    for t in cfg["team"]:
        ins("a_team", id=t["id"], name=t["name"], role=t["role"])
    team_exec = [t["id"] for t in cfg["team"] if t["role"] == "Sponsorship Executive"]
    mh = next(t["id"] for t in cfg["team"] if t["role"] == "Marketing Head")
    fin = next(t["id"] for t in cfg["team"] if t["role"] == "Finance Coordinator")

    camp = {}
    for i, c in enumerate(cfg["campaigns"], 1):
        cid = f"CMP-{i:02d}"
        camp[c["key"]] = cid
        ins("a_campaigns", id=cid, config_key=c["key"], rank=c["rank"], name=c["name"], type=c["type"], objective=c["objective"], owner_id=c["owner_id"], status="active",
            start_day=c["start_day"], end_day=c["end_day"], base_target=c["base_target_inr"], stretch_target=c["stretch_target_inr"], budget=c["budget_inr"],
            pilot=c["pilot"], primary_kpi=c["primary_kpi"], risk=c["risk"], resources=c["resources"], allocation=c["allocation"])
    owner_of = {c["key"]: c["owner_id"] for c in cfg["campaigns"]}

    # ---- agencies / talent
    ins("a_agencies", id="AGY-0001", name="BrandBridge Partners", commission_rate=0.125, onboarded_date=D(5), status="active", duplicate_attribution_flag=0, notes="Vetted, non-exclusive. Simulated.")
    ins("a_agencies", id="AGY-0002", name="Sponsorly India", commission_rate=0.15, onboarded_date=D(6), status="active", duplicate_attribution_flag=0, notes="Vetted, non-exclusive. Simulated.")
    ins("a_talent", id="TAL-0001", name="Arjun Rao (headline artist)", kind="artist", confirmed=1, rights_cleared=1, onboarded_date=D(10), notes="Contract signed; rights cleared. Simulated.")
    ins("a_talent", id="TAL-0002", name="Mumbai Wanderer (travel creator)", kind="creator", confirmed=1, rights_cleared=0, onboarded_date=D(11), notes="Rights terms under review. Simulated.")
    ins("a_talent", id="TAL-0003", name="DJ Kairo (guest act)", kind="artist", confirmed=0, rights_cleared=0, onboarded_date=D(12), notes="Availability not confirmed (cancellation risk). Simulated.")

    # ---- sponsors
    used = set()
    hist = rows(conn, "SELECT brand_id, brand_name, industry FROM h_brands WHERE industry IN ('Food and beverage','Consumer products') ORDER BY brand_id LIMIT 6")
    sp_counter = [0]

    def new_sponsor(industry, pursuit, key, owner=None, ref=None, name=None):
        sp_counter[0] += 1
        sid = f"SPN-{sp_counter[0]:04d}"
        if not name:
            while True:
                a, b = NAMES[industry]
                name = f"{rng.choice(a)} {rng.choice(b)}"
                if name not in used:
                    break
        used.add(name)
        scored = rng.random() < 0.65
        sc = [rng.choice([2, 3, 3, 4, 4, 5]) if scored else None for _ in range(6)]
        ins("a_sponsors", id=sid, name=name, industry=industry, pursuit=pursuit, owner_id=owner or owner_of[key], campaign_id=camp[key], source_ref=ref,
            notes="Simulated sponsor." + (f" Name reused from historical CampusFest 2025 brand {ref}; all activity here is simulated." if ref else ""),
            next_followup=D(rng.randint(AS_OF_DAY - 3, AS_OF_DAY + 9)) if rng.random() < 0.7 else None,
            s_alignment=sc[0], s_payment_probability=sc[1], s_budget_potential=sc[2], s_accessibility=sc[3], s_feasibility=sc[4], s_compliance=sc[5],
            scores_simulated=1, simulated=1, created_at=D(rng.randint(1, AS_OF_DAY)))
        for _ in range(rng.choice([1, 1, 2])):
            ins("a_contacts", id=f"CON-{rng.randrange(10**6):06d}-{sid[-4:]}", sponsor_id=sid, name=f"{rng.choice(FIRST)} {rng.choice(LAST)}", title=rng.choice(TITLES), email=None, simulated=1)
        return sid, name

    opp_counter = [0]

    def make_opp(sid, key, final, created, entered, value, signed_value=0, owner=None, support="cash", package=None, agency=None, talent=None, sname="", lost_after=None, qual_day=None, next_action=True):
        opp_counter[0] += 1
        oid = f"OPP-{opp_counter[0]:04d}"
        if final in ("lost", "withdrawn"):
            idx = ORDER.index(lost_after or "contacted")
            path = ORDER[: idx + 1] + [final]
        else:
            path = ORDER[: ORDER.index(final) + 1]
        days = [created]
        for st in path[1:]:
            if st in ("discovery", "contacted") and path.index(st) <= 2:
                days.append(min(entered, days[-1] + rng.randint(1, 3)))
            else:
                days.append(days[-1])
        # spread later stages evenly up to `entered`
        later = [i for i in range(len(path)) if i > 0 and path[i] not in ("contacted", "discovery")]
        if later:
            base = days[later[0] - 1]
            span = max(0, entered - base)
            for n, i in enumerate(later, 1):
                days[i] = min(entered, base + round(span * n / len(later)))
        days[-1] = max(days[-1], entered if final not in ("prospecting",) else days[-1])
        entered = days[-1]
        disc_day = next((days[i] for i, s in enumerate(path) if s == "discovery"), None)
        owner = owner or owner_of[key]
        pkg = package or ("inkind" if support == "in_kind" else rng.choice(["silver", "silver", "gold", "gold", "platinum", "presenting"]))
        na = rng.choice(["Send customized proposal", "Schedule discovery call", "Follow up on pricing", "Share deliverables deck", "Confirm decision-maker", "Send MoU draft"]) if next_action else None
        ins("a_opportunities", id=oid, sponsor_id=sid, campaign_id=camp[key], name=f"{sname} — CampusFest Mumbai partnership", package=pkg, support_type=support, stage=final,
            proposed_value=value, signed_value=signed_value if final == "signed" else 0, owner_id=owner, created_date=D(created), stage_entered_date=D(entered),
            expected_close=D(min(88, entered + rng.randint(8, 30))) if final in ("prospecting", "contacted", "discovery", "proposal_sent", "negotiating") else None,
            next_action=na if final in ("prospecting", "contacted", "discovery", "proposal_sent", "negotiating") else None,
            next_action_due=D(rng.randint(AS_OF_DAY - 1, AS_OF_DAY + 6)) if na and final not in ("signed", "lost", "withdrawn") else None, notes=None,
            qualified_date=D(qual_day if qual_day else disc_day) if (qual_day or disc_day) else None, agency_id=agency, talent_id=talent, assist_campaign_ids="", simulated=1)
        for st, dy in zip(path, days):
            ins("a_stage_history", opportunity_id=oid, stage=st, entered_date=D(dy), note="Simulated history", logged_at=now)
        return oid, entered

    def val(small=False):
        return rng.choice([50000, 60000, 75000, 75000, 100000, 100000, 150000] if not small else [50000, 60000, 75000])

    industries_cycle = lambda: rng.choice(INDUSTRIES)
    signed_registry = []  # (oid, sponsor_id, entered_day, value)

    def build_cash(key, specs, **kw):
        for final, n, extra in specs:
            for j in range(n):
                ind = industries_cycle()
                sid, nm = new_sponsor(ind, "cash", key)
                if final == "signed":
                    sv = extra["values"][j]
                    entered = extra["days"][j]
                    created = max(cfg["campaigns"][0]["start_day"], entered - rng.randint(10, 22))
                    created = max(created, next(c for c in cfg["campaigns"] if c["key"] == key)["start_day"])
                    oid, ent = make_opp(sid, key, "signed", created, entered, sv, sv, sname=nm, package="gold" if sv <= 100000 else "presenting" if sv >= 200000 else "platinum", **{k: v for k, v in kw.items() if k != "qual_range"})
                    signed_registry.append((oid, sid, ent, sv, key))
                else:
                    ent = rng.randint(*extra.get("entered", (22, 34))) if final not in ("lost", "withdrawn") else rng.randint(14, 30)
                    created = max(next(c for c in cfg["campaigns"] if c["key"] == key)["start_day"], ent - rng.randint(5, 16))
                    qr = kw.get("qual_range")
                    if final in ("prospecting", "contacted", "discovery"):  # early stages: entered recently, so only deliberate stalls are old
                        created = max(next(c for c in cfg["campaigns"] if c["key"] == key)["start_day"], ent - {"prospecting": 0, "contacted": 2, "discovery": 4}[final])
                    qd = rng.randint(qr[0], qr[1]) if (qr and (final in ("discovery", "proposal_sent", "negotiating") or (final == "lost" and extra.get("lost_after") == "discovery"))) else None
                    if qr and qd:
                        created = min(created, qd)
                        ent = max(ent, qd)
                    oid, _ = make_opp(sid, key, final, created, ent, val(), sname=nm, lost_after=extra.get("lost_after"), qual_day=qd, **{k: v for k, v in kw.items() if k != "qual_range"})

    # Alumni & faculty
    build_cash("alumni", [("signed", 5, {"values": [200000, 150000, 100000, 100000, 75000], "days": [19, 24, 27, 30, 33]}), ("negotiating", 3, {}), ("proposal_sent", 5, {}),
                          ("discovery", 5, {}), ("contacted", 3, {}), ("prospecting", 1, {}), ("lost", 2, {"lost_after": "discovery"})])
    # Aggregators: agency A productive, B weak
    build_cash("aggregators", [("signed", 2, {"values": [150000, 100000], "days": [26, 31]}), ("negotiating", 1, {}), ("proposal_sent", 2, {}), ("discovery", 3, {}), ("contacted", 1, {}), ("lost", 1, {"lost_after": "discovery"})],
               agency="AGY-0001", qual_range=(7, 19))
    build_cash("aggregators", [("discovery", 1, {}), ("contacted", 2, {}), ("lost", 1, {"lost_after": "contacted"})], agency="AGY-0002", qual_range=(8, 19))
    # Talent: partner 1 productive; 2 partial; 3 weak
    build_cash("talent", [("signed", 2, {"values": [200000, 100000], "days": [28, 32]}), ("proposal_sent", 2, {}), ("discovery", 1, {})], talent="TAL-0001")
    build_cash("talent", [("discovery", 1, {}), ("contacted", 1, {})], talent="TAL-0002")
    build_cash("talent", [("lost", 1, {"lost_after": "contacted"})], talent="TAL-0003")
    # Inbound
    build_cash("inbound", [("signed", 2, {"values": [100000, 75000], "days": [25, 29]}), ("negotiating", 2, {}), ("proposal_sent", 2, {}), ("discovery", 4, {}), ("contacted", 2, {}), ("prospecting", 1, {}), ("lost", 1, {"lost_after": "discovery"})])
    # Supporting outreach (cold email / LinkedIn / dormant revival): historically 0 confirmed
    build_cash("support", [("discovery", 1, {}), ("contacted", 3, {}), ("prospecting", 2, {}), ("lost", 2, {"lost_after": "contacted"})])

    # Stalled opportunities (open > 14 days in the same stage) for the deal-velocity guardrail
    for oid in rng.sample([r["id"] for r in rows(conn, "SELECT id FROM a_opportunities WHERE stage IN ('proposal_sent','negotiating') AND support_type='cash' AND campaign_id IN (?,?)", (camp["alumni"], camp["inbound"]))], 2):
        conn.execute("UPDATE a_opportunities SET stage_entered_date=? WHERE id=?", (D(rng.randint(10, 17)), oid))
        conn.execute("UPDATE a_stage_history SET entered_date=? WHERE opportunity_id=? AND id=(SELECT MAX(id) FROM a_stage_history WHERE opportunity_id=?)", (D(rng.randint(10, 17)), oid, oid))
    # one open opportunity without a next action (hygiene demo)
    conn.execute("UPDATE a_opportunities SET next_action=NULL WHERE id=(SELECT id FROM a_opportunities WHERE stage='discovery' AND support_type='cash' ORDER BY id LIMIT 1)")

    # Extra prospects with no opportunity yet (top of funnel)
    for _ in range(78):
        key = rng.choice(["alumni", "alumni", "inbound", "support", "support", "aggregators", "talent"])
        new_sponsor(industries_cycle(), "cash", key)
    for h in hist:
        new_sponsor("FMCG & Beverages", "cash", "support", ref=h["brand_id"], name=h["brand_name"])
    conn.execute("UPDATE a_sponsors SET pursuit='cash'")

    # ---- In-kind: planned expenses, opportunities, commitments
    planned = [("EXP-0001", "Merchandise", "Festival t-shirts and volunteer kits", 120000), ("EXP-0002", "Competition prizes", "Prize pool: gadgets and vouchers", 150000),
               ("EXP-0003", "Food and beverages", "Refreshments for 2 days", 150000), ("EXP-0004", "Accommodation", "Guest and artist rooms", 100000),
               ("EXP-0005", "Travel", "Guest flights and cabs", 80000), ("EXP-0006", "Electronics", "AV and power equipment hire", 70000), ("EXP-0007", "Software and AI credits", "Cloud and hackathon credits", 30000)]
    for eid, cat, desc, amt in planned:
        ins("a_planned_expenses", id=eid, category=cat, description=desc, amount=amt)
    ik_opps = [  # (name, industry, final, value, expense, status, usable, deadline_day, validated, avoided, items, notes)
        ("Threadline Apparel", "FMCG & Beverages", "signed", 80000, "EXP-0001", "delivered", 1, 28, 80000, 80000, "500 festival tees + 40 volunteer kits", "Delivered and inspected."),
        ("VoltEdge Electronics", "Electronics & Technology", "signed", 70000, "EXP-0002", "in_transit", 1, 45, 70000, 0, "Wireless earbuds and power banks as prizes", "Dispatch confirmed; delivery due Day 45."),
        ("CoolWave Beverages", "FMCG & Beverages", "signed", 60000, "EXP-0003", "confirmed", 1, 80, 60000, 0, "Beverage supply for 2 days", "Delivery scheduled the week before the festival."),
        ("Skyline Airways", "Hospitality & Travel", "signed", 40000, "EXP-0005", "confirmed", 1, 70, 40000, 0, "Travel vouchers for guests", "Voucher codes issued at Day 70."),
        ("CloudNine Software", "AI & Software", "signed", 20000, "EXP-0007", "delivered", 1, 30, 20000, 20000, "Cloud credits for hackathon", "Retail value quoted at ₹60,000; only ₹20,000 replaces genuine planned spend, so only that is counted."),
        ("Sunrise Stays", "Hospitality & Travel", "negotiating", 50000, "EXP-0004", "proposed", 1, 75, 50000, 0, "Hotel rooms for artists", "Pending rate confirmation."),
        ("PrizeBox Gadgets", "Electronics & Technology", "signed", 40000, "EXP-0002", "confirmed", 0, 60, 40000, 0, "Assorted gadgets", "FLAGGED UNUSABLE: product category does not match planned prizes; counts as 0 until replaced."),
    ]
    for nm, ind, final, v, exp, st, usable, dl, validated, avoided, items, notes in ik_opps:
        sid, _ = new_sponsor(ind, "in_kind", "inkind", name=nm)
        conn.execute("UPDATE a_sponsors SET pursuit='in_kind' WHERE id=?", (sid,))
        oid, ent = make_opp(sid, "inkind", final, rng.randint(3, 14), rng.randint(18, 33), v, v, support="in_kind", sname=nm, package="inkind")
        ins("a_inkind", id=f"INK-{len(rows(conn,'SELECT id FROM a_inkind'))+1:04d}", sponsor_id=sid, opportunity_id=oid, expense_id=exp, agreed_items=items, validated_value=validated,
            delivery_deadline=D(dl), status=st, usable=usable, actual_avoided=avoided, notes=notes, simulated=1)
    for final, n in [("proposal_sent", 3), ("contacted", 2), ("lost", 1), ("negotiating", 1)]:
        for _ in range(n):
            sid, nm = new_sponsor(industries_cycle(), "in_kind", "inkind")
            conn.execute("UPDATE a_sponsors SET pursuit='in_kind' WHERE id=?", (sid,))
            make_opp(sid, "inkind", final, rng.randint(3, 15), rng.randint(14, 33), rng.choice([30000, 40000, 50000]), support="in_kind", sname=nm, package="inkind", lost_after="proposal_sent" if final == "lost" else None)

    # ---- Interactions
    n_int = [0]
    def inter(**kw):
        n_int[0] += 1
        ins("a_interactions", id=f"INT-{n_int[0]:04d}", simulated=1, **kw)
    sponsors_alumni = [r for r in rows(conn, "SELECT id FROM a_sponsors WHERE campaign_id=? ORDER BY id", (camp["alumni"],))]
    # alumni introductions: 19 matured (14 alumni, 5 faculty) + 3 recent
    plan = [("alumni", True)] * 10 + [("alumni", False)] * 4 + [("faculty", True)] * 1 + [("faculty", False)] * 4
    for k, (seg, meet) in enumerate(plan):
        dday = rng.randint(3, 27)
        inter(sponsor_id=sponsors_alumni[k]["id"], campaign_id=camp["alumni"], type="introduction", date=D(dday), summary=f"{seg.capitalize()} introduction to a decision-maker.", outcome="meeting_held" if meet else "no_meeting", qualified=1,
              meeting_date=D(min(AS_OF_DAY - 1, dday + rng.randint(2, 6))) if meet else None, segment=seg)
    for k in range(3):
        inter(sponsor_id=sponsors_alumni[19 + k]["id"], campaign_id=camp["alumni"], type="introduction", date=D(rng.randint(30, 34)), summary="Recent introduction (not yet matured).", outcome="pending", qualified=1, segment="alumni")
    # inbound enquiries: 14 matured (4 meetings) + 3 recent + 5 unqualified
    sponsors_in = rows(conn, "SELECT id FROM a_sponsors WHERE campaign_id=? ORDER BY id", (camp["inbound"],))
    for k in range(14):
        dday = rng.randint(2, 27)
        meet = k < 4
        inter(sponsor_id=sponsors_in[k % len(sponsors_in)]["id"], campaign_id=camp["inbound"], type="enquiry", date=D(dday), summary="Inbound enquiry via partnership page.", outcome="meeting_held" if meet else "no_meeting", qualified=1,
              meeting_date=D(min(AS_OF_DAY - 1, dday + rng.randint(2, 7))) if meet else None)
    for k in range(3):
        inter(sponsor_id=sponsors_in[(14 + k) % len(sponsors_in)]["id"], campaign_id=camp["inbound"], type="enquiry", date=D(rng.randint(30, 34)), summary="Recent enquiry.", outcome="pending", qualified=1)
    for k in range(5):
        inter(sponsor_id=sponsors_in[(17 + k) % len(sponsors_in)]["id"], campaign_id=camp["inbound"], type="enquiry", date=D(rng.randint(5, 30)), summary="Low-intent enquiry (student sponsor request).", outcome="not_qualified", qualified=0)
    # talent referrals
    sponsors_t = rows(conn, "SELECT id FROM a_sponsors WHERE campaign_id=? ORDER BY id", (camp["talent"],))
    for tid, n in [("TAL-0001", 4), ("TAL-0002", 1)]:
        for k in range(n):
            inter(sponsor_id=sponsors_t[(k + (0 if tid == "TAL-0001" else 6)) % len(sponsors_t)]["id"], campaign_id=camp["talent"], type="referral", date=D(rng.randint(12, 24)), summary="Qualified brand referral from talent partner.", outcome="qualified", qualified=1, talent_id=tid)
    # CRM activity log for open opportunities
    for o in rows(conn, "SELECT id, sponsor_id, campaign_id, stage_entered_date, owner_id FROM a_opportunities WHERE stage NOT IN ('prospecting') ORDER BY id"):
        for _ in range(rng.choice([1, 2, 2, 3])):
            inter(sponsor_id=o["sponsor_id"], campaign_id=o["campaign_id"], type=rng.choice(["call", "email", "meeting", "note"]), date=D(rng.randint(8, AS_OF_DAY)), summary=rng.choice(
                ["Discussed package options.", "Shared deliverables deck.", "Sponsor asked for audience data.", "Intro call completed.", "Follow-up sent; awaiting reply.", "Negotiated deliverables and price."]), outcome="logged")

    # ---- Payments and receipts for signed cash deals
    pay_n, rec_n = [0], [0]
    def pay(oid, amt, due, note):
        pay_n[0] += 1
        pid = f"PAY-{pay_n[0]:04d}"
        ins("a_payments", id=pid, opportunity_id=oid, scheduled_amount=amt, due_date=D(due), note=note, simulated=1)
        return pid
    def rec(pid, amt, day, verified=1, ref=None):
        rec_n[0] += 1
        ins("a_receipts", id=f"RCP-{rec_n[0]:04d}", payment_id=pid, amount=amt, receipt_date=D(day), verified=verified, reference=ref or f"NEFT-SIM-{rng.randrange(10**8):08d}", simulated=1)
    signed_registry.sort(key=lambda x: x[2])
    for n, (oid, sid, entered, sv, key) in enumerate(signed_registry):
        if n == len(signed_registry) - 1:
            continue  # newest signed deal has NO payment schedule (guardrail demo)
        adv = round(sv * 0.30)
        pid = pay(oid, adv, entered + 5, "30% advance on signing")
        bal_due = 95 if n == 4 else rng.randint(55, 80)  # one balance scheduled after festival opening
        pay(oid, sv - adv, bal_due, "Balance before festival" if bal_due < 91 else "Balance (scheduled AFTER festival - at risk)")
        if entered + 5 <= AS_OF_DAY - 1:
            if n == 2:
                continue          # overdue advance (no receipt)
            if n == 5:
                continue          # second overdue advance
            if n == 3:
                rec(pid, round(adv * 0.5), entered + 6, 1)  # partial
            elif n == 4:
                rec(pid, adv, entered + 7, 0)               # received but not yet verified
            else:
                rec(pid, adv, entered + rng.randint(4, 7), 1)
    # one balance already paid early
    first_bal = rows(conn, "SELECT id, scheduled_amount FROM a_payments WHERE note LIKE 'Balance before%' ORDER BY id LIMIT 1")[0]
    rec(first_bal["id"], first_bal["scheduled_amount"], 31, 1)

    # commission payment to BrandBridge (part of accrued)
    ins("a_commission_payments", id="CPY-0001", agency_id="AGY-0001", amount=5000, paid_date=D(32), note="Part payment on verified receipts (simulated)", simulated=1)

    # ---- Expenditures
    for key, items in {"alumni": [(4, 6000, "Networking event refreshments"), (12, 8000, "Alumni meetup venue and collateral")], "aggregators": [(8, 2000, "Agency onboarding kit")],
                       "inkind": [(10, 6000, "Courier and sample logistics")], "talent": [(14, 12000, "Artist liaison travel"), (25, 10000, "Creator media kit production")],
                       "inbound": [(3, 14000, "Partnership page build and design"), (20, 12000, "Paid promotion for partnership page")], "support": [(15, 6000, "Cold email tooling and LinkedIn outreach")]}.items():
        for k, (dy, amt, desc) in enumerate(items, 1):
            ins("a_expenditures", id=f"EXPN-{len(rows(conn,'SELECT id FROM a_expenditures'))+1:04d}", campaign_id=camp[key], amount=amt, date=D(dy), description=desc, simulated=1)

    # ---- Experiments and one prior decision
    ex = cfg["experiments"]
    exp_dates = {"alumni": (1, 14), "aggregators": (5, 19), "inkind": (1, 30), "talent": (10, 24), "inbound": (1, 21)}
    for i, (key, (s, r)) in enumerate(exp_dates.items(), 1):
        ins("a_experiments", id=f"EXP-P{i:02d}", campaign_id=camp[key], hypothesis=ex[key]["hypothesis"], pilot_scope=next(c for c in cfg["campaigns"] if c["key"] == key)["pilot"],
            start_date=D(s), review_date=D(r), owner_id=owner_of[key], completed=0, notes=None)
    ins("a_decisions", id="DEC-0001", campaign_id=camp["alumni"], experiment_id="EXP-P01", decision="continue",
        reasoning="Day-14 review: only 6 introductions had matured 7+ days (min 10). Insufficient evidence — continue the pilot rather than stop or scale.", observed_metric="6 matured introductions", decided_date=D(15), decided_by=mh, logged_at=now)

    # ---- Tasks
    tasks = [
        ("Send revised proposal to top 3 alumni leads", "Update deliverables with audience data.", "alumni", team_exec[0], "high", 33, "in_progress", None),
        ("Collect KYC and GST details from signed sponsors", "Needed before invoicing.", None, fin, "medium", 36, "todo", None),
        ("Draft MoU template for aggregator-sourced deals", "Align with agency attribution terms.", "aggregators", team_exec[2], "medium", 30, "todo", None),
        ("Confirm DJ Kairo availability in writing", "Cancellation risk flagged for the talent pilot.", "talent", team_exec[4], "high", 31, "blocked", None),
        ("Publish sponsor FAQ on partnership page", "Reduce low-intent enquiries.", "inbound", team_exec[5], "low", 37, "todo", None),
        ("Request courier tracking from VoltEdge", "Prize delivery due Day 45.", "inkind", team_exec[3], "high", 38, "in_progress", None),
        ("Weekly KPI review", "Review funnel and channel KPIs.", None, mh, "medium", 35, "todo", None),
        ("Finalize alumni outreach list wave 2", "Target FinTech and AI alumni.", "alumni", team_exec[1], "medium", 28, "completed", 27),
        ("Onboard BrandBridge Partners", "Contract and tracking links.", "aggregators", team_exec[2], "high", 6, "completed", 5),
        ("Launch partnership landing page", "Live in week 1.", "inbound", team_exec[5], "high", 7, "completed", 6),
        ("Send invoices for signed deals", "Issue invoices for advances.", None, fin, "high", 29, "completed", 29),
        ("Follow up: unpaid advance (overdue)", "Finance follow-up on overdue advance.", None, fin, "high", 32, "in_progress", None),
        ("Prepare sponsor deliverables deck v2", "Design support to refresh visuals.", None, "T09", "low", 40, "todo", None),
        ("Book backup supplier quotes for prizes", "Contingency for in-kind delays.", "inkind", team_exec[3], "medium", 34, "todo", None),
    ]
    for i, (title, desc, key, owner, pr, due, st, comp) in enumerate(tasks, 1):
        ins("a_tasks", id=f"TSK-{i:04d}", title=title, description=desc, owner_id=owner, campaign_id=camp.get(key) if key else None, priority=pr, due_date=D(due), status=st,
            created_date=D(max(1, due - 10)), completed_date=D(comp) if comp else None, insight_key=None, simulated=1)

    set_meta(conn, "as_of_date", default_as_of().isoformat())
    set_meta(conn, "target_case", "base")
    set_meta(conn, "active_seeded", now)
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ACTIVE_TABLES}
    return {"status": "seeded", "counts": counts}
