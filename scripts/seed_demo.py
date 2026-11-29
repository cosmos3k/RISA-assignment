#!/usr/bin/env python3
"""Seed (or reset) the simulated ACTIVE campaign. Idempotent; --reset wipes ONLY active a_* tables, never historical data.
Usage: python scripts/seed_demo.py [--reset]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.database import db, init_schema
from backend.app.services.seed import seed_active

if __name__ == "__main__":
    init_schema()
    with db() as c:
        print(json.dumps(seed_active(c, reset="--reset" in sys.argv), indent=2))
