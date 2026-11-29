#!/usr/bin/env python3
"""Import the original workbook into SQLite (historical h_* tables only). Idempotent; never touches active data.
Usage: python scripts/import_data.py [--force]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.database import init_schema
from backend.app.services import historical

if __name__ == "__main__":
    init_schema()
    res = historical.import_workbook(force="--force" in sys.argv)
    print(json.dumps(res, indent=2, default=str))
    for r in historical.validation_report():
        flag = "OK " if r["raw_matches_expected"] in (True, None) else "DIFF"
        print(f"[{flag}] {r['sheet']:<24} raw={r['raw_rows']:<4} unique={r['unique_rows']:<4} removed={r['duplicates_removed']}")
