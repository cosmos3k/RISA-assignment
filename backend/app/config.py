"""Paths and strategy-config access. All paths are relative to the repository root."""
import json
import os
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STRATEGY_PATH = ROOT / "data" / "config" / "strategy.json"
WORKBOOK_PATH = ROOT / "data" / "raw" / "Sponsor Dataset.xlsx"
DB_PATH = Path(os.environ.get("SPONSOROS_DB", ROOT / "data" / "database" / "sponsoros.db"))
FRONTEND_DIST = ROOT / "frontend" / "dist"


def strategy() -> dict:
    """Re-read on every call so edits to strategy.json take effect without a restart."""
    with open(STRATEGY_PATH, encoding="utf-8") as f:
        return json.load(f)


def campaign_start() -> date:
    return date.fromisoformat(strategy()["dates"]["campaign_start"])


def festival_start() -> date:
    return date.fromisoformat(strategy()["dates"]["festival_start"])


def default_as_of() -> date:
    s = strategy()
    from datetime import timedelta
    return campaign_start() + timedelta(days=s["dates"]["default_as_of_day"] - 1)


def today_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
