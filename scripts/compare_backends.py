#!/usr/bin/env python3
"""Prove that SQLite and PostgreSQL give IDENTICAL analytics.

  python scripts/compare_backends.py --sqlite <file.db> --pg-url postgresql://... [--schema S]

For each back-end a fresh process starts the real FastAPI app (TestClient) and records the JSON of every read endpoint
plus every AI-copilot tool; the two recordings are then compared (floats to 6 decimals). No data is modified.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def dump(out: str) -> None:
    sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient
    from backend.app import database
    from backend.app.main import app
    from backend.app.services import copilot_tools as T
    res = {"_backend": database.BACKEND}
    with TestClient(app) as c:
        gets = ["/api/active/overview", "/api/active/opportunities", "/api/active/sponsors", "/api/active/sponsors/SPN-0001", "/api/active/campaigns", "/api/active/experiments", "/api/active/insights",
                "/api/active/finance", "/api/active/tasks", "/api/active/expenditures", "/api/active/settings", "/api/active/team", "/api/planner/presets", "/api/planner/scenarios",
                "/api/historical/summary", "/api/historical/summary?cutoff=2025-02-10", "/api/historical/summary?cutoff=2025-03-20", "/api/historical/campaigns", "/api/historical/brands", "/api/historical/brands/A001",
                "/api/historical/opportunities", "/api/historical/opportunities/O001/history", "/api/historical/timeline", "/api/historical/validation", "/api/historical/activations", "/api/methodology", "/api/active/opportunities/OPP-0001"]
        for u in gets:
            r = c.get(u)
            res[u] = {"status": r.status_code, "json": r.json()}
        for stage in ("signed", "negotiating"):
            res[f"opps?stage={stage}"] = c.get("/api/active/opportunities", params={"stage": stage}).json()
        p = c.get("/api/planner/presets").json()
        res["calc_base"] = c.post("/api/planner/calc", json=p["base"]).json()
        res["calc_stretch"] = c.post("/api/planner/calc", json=p["stretch"]).json()
        for name in T.REGISTRY:
            res["tool:" + name] = T.run_tool(name, {})
        res["tool:scenario+20"] = T.run_tool("run_scenario", {"avg_deal_change_pct": 20})
    Path(out).write_text(json.dumps(res, sort_keys=True, default=str))


def norm(x):
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items()}
    if isinstance(x, list):
        return [norm(v) for v in x]
    return x


def diff(a, b, path=""):
    out = []
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return [f"{path}: type {type(a).__name__} vs {type(b).__name__}"]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: missing on one side")
            else:
                out += diff(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, f"{path}[{i}]")
    elif a != b:
        out.append(f"{path}: {str(a)[:60]!r} vs {str(b)[:60]!r}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sqlite"); ap.add_argument("--pg-url"); ap.add_argument("--schema", default="")
    ap.add_argument("--dump")
    a = ap.parse_args()
    if a.dump:
        return dump(a.dump)
    tmp = tempfile.mkdtemp()
    outs = {}
    for name, env in (("sqlite", {"DATABASE_URL": "", "SPONSOROS_DB": a.sqlite, "SPONSOROS_PG_SCHEMA": ""}), ("postgresql", {"DATABASE_URL": a.pg_url, "SPONSOROS_PG_SCHEMA": a.schema})):
        out = f"{tmp}/{name}.json"
        r = subprocess.run([sys.executable, __file__, "--dump", out], env={**os.environ, "ACCESS_CODE": "", "COPILOT_ACCESS_CODE": "", **env}, capture_output=True, text=True)
        if r.returncode:
            print(f"{name} dump FAILED:\n{r.stderr[-1500:]}"); sys.exit(1)
        outs[name] = json.loads(Path(out).read_text())
        print(f"{name:<11} recorded {len(outs[name]) - 1} endpoint/tool results (backend reported: {outs[name]['_backend']})")
    assert outs["sqlite"]["_backend"] == "sqlite" and outs["postgresql"]["_backend"] == "postgresql"
    s, p = norm(outs["sqlite"]), norm(outs["postgresql"])
    s.pop("_backend"); p.pop("_backend")
    d = diff(s, p)
    if d:
        print(f"MISMATCH: {len(d)} differences, first 15:"); print("\n".join(d[:15])); sys.exit(1)
    ov = s["/api/active/overview"]["json"]["kpis"]
    print(f"IDENTICAL: all {len(s)} results match between SQLite and PostgreSQL "
          f"(cash {ov['gross_verified_cash']:,.0f} | signed {ov['signed_cash_value']:,.0f} | projected {ov['projected_final_cash']:,.0f})")


if __name__ == "__main__":
    main()
