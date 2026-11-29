#!/usr/bin/env python3
"""Verify a deployed SponsorOS (read-only checks + an isolated persistence probe). Never touches existing records.

  python scripts/verify_deployment.py https://risa-assignment.onrender.com                 # health + endpoint sweep (GET only)
  ACCESS_CODE=... python scripts/verify_deployment.py URL --phase write                    # creates ONE probe record
  (restart / redeploy the service from the host's dashboard)
  ACCESS_CODE=... python scripts/verify_deployment.py URL --phase verify                   # probe survived? then deletes it

The probe is a saved Revenue-Planner scenario named 'ZZ persistence probe <id>' — created and deleted by this script only.
The access code is read from the ACCESS_CODE environment variable (never from the command line) and never printed.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROBE_FILE = Path(os.environ.get("TMPDIR", "/tmp")) / "sponsoros_probe.json"
GETS = ["/", "/sponsors", "/strategies", "/revenue", "/actions", "/history", "/methodology", "/api/health", "/api/config", "/api/methodology", "/api/access/status", "/api/active/settings", "/api/active/team",
        "/api/active/overview", "/api/active/opportunities", "/api/active/sponsors", "/api/active/sponsors/SPN-0001", "/api/active/campaigns", "/api/active/experiments", "/api/active/insights",
        "/api/active/finance", "/api/active/tasks", "/api/active/expenditures", "/api/planner/presets", "/api/planner/scenarios", "/api/historical/summary", "/api/historical/campaigns",
        "/api/historical/brands", "/api/historical/opportunities", "/api/historical/timeline", "/api/historical/validation", "/api/historical/activations", "/api/copilot/status"]


def call(url, method="GET", body=None, code=None, timeout=90):
    h = {"Content-Type": "application/json"} if body is not None else {}
    if code:
        h["X-Access-Code"] = code
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(); return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode()[:80])
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode()[:80])


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("url"); ap.add_argument("--phase", choices=["sweep", "write", "verify"], default="sweep")
    a = ap.parse_args(); base = a.url.rstrip("/"); code = os.environ.get("ACCESS_CODE", "").strip() or None
    st, h = call(base + "/api/health", timeout=150)
    print(f"health: HTTP {st} | database: {h.get('database') if isinstance(h, dict) else '?'} | database_ok: {h.get('database_ok') if isinstance(h, dict) else '?'}")
    uses_pg = isinstance(h, dict) and h.get("database") == "postgresql" and h.get("database_ok") is True
    print("PRODUCTION USES POSTGRESQL:", "YES" if uses_pg else "NO  <-- DATABASE_URL missing/invalid or the new code is not deployed")
    if a.phase == "sweep":
        bad = 0
        for p in GETS:
            t = time.time(); s, _ = call(base + p); ok = s == 200; bad += not ok
            if not ok or time.time() - t > 5:
                print(f"  {'OK ' if ok else 'BAD'} {s} {p} ({time.time()-t:.1f}s)")
        print(f"sweep: {len(GETS) - bad}/{len(GETS)} GET routes returned 200"); return 0 if uses_pg and not bad else 1
    acc = call(base + "/api/access/status", code=code)[1]
    print("access:", acc, "| code supplied:", bool(code))
    if a.phase == "write":
        before = call(base + "/api/active/overview")[1]["kpis"]["gross_verified_cash"]
        inputs = call(base + "/api/planner/presets")[1]["base"]
        s, r = call(base + "/api/planner/scenarios", "POST", {"name": f"ZZ persistence probe {int(time.time())}", "inputs": inputs}, code)
        if s != 200:
            print("write failed:", s, r); return 1
        PROBE_FILE.write_text(json.dumps({"id": r["id"], "cash": before, "url": base}))
        print(f"probe record created: {r['id']}.  Now restart/redeploy the service, wait until it is live, then run --phase verify"); return 0
    pr = json.loads(PROBE_FILE.read_text()); ids = [x["id"] for x in call(base + "/api/planner/scenarios")[1]]
    survived = pr["id"] in ids
    cash_same = call(base + "/api/active/overview")[1]["kpis"]["gross_verified_cash"] == pr["cash"]
    print(f"probe {pr['id']} survived the restart: {'YES' if survived else 'NO  <-- data is NOT persistent'} | existing cash figure unchanged: {cash_same}")
    if survived:
        s, _ = call(base + f"/api/planner/scenarios/{pr['id']}", "DELETE", code=code); print("probe deleted:", s == 200)
        PROBE_FILE.unlink(missing_ok=True)
    return 0 if survived and uses_pg else 1


if __name__ == "__main__":
    sys.exit(main())
