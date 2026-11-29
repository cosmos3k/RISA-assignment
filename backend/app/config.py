"""Paths and strategy-config access. All paths are relative to the repository root."""
import json
import os
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]

# Local development: load secrets from <repo>/.env. Production (Railway): real environment variables are used.
# override=False means variables already set in the environment (Railway) always win over the file.
load_dotenv(ROOT / ".env", override=False)
STRATEGY_PATH = ROOT / "data" / "config" / "strategy.json"
WORKBOOK_PATH = ROOT / "data" / "raw" / "Sponsor Dataset.xlsx"
DB_PATH = Path(os.environ.get("SPONSOROS_DB", ROOT / "data" / "database" / "sponsoros.db"))  # SQLite file (local default)


class DatabaseConfigError(RuntimeError):
    """Raised with a human-readable message when DATABASE_URL is malformed. Never includes the credentials."""


def _clean_database_url(raw: str) -> str:
    url = (raw or "").strip().strip("\"'")
    if not url:
        return ""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if not url.startswith("postgresql://"):
        raise DatabaseConfigError("DATABASE_URL must start with postgresql:// (copy the URI from Supabase: Connect -> Transaction pooler).")
    if "[" in url or "]" in url:
        raise DatabaseConfigError("DATABASE_URL still contains square brackets [ ]. Remove the brackets around the password "
                                  "(Supabase shows the password as [YOUR-PASSWORD]; the brackets are only a placeholder marker).")
    if "@" not in url.split("://", 1)[1]:
        raise DatabaseConfigError("DATABASE_URL has no user/password section. Copy the full URI from Supabase.")
    return url


# PostgreSQL (Supabase). Empty/unset -> SQLite is used exactly as before. Set in .env locally or in Render's environment variables.
DATABASE_URL = _clean_database_url(os.environ.get("DATABASE_URL", ""))
PG_SCHEMA = (os.environ.get("SPONSOROS_PG_SCHEMA") or "").strip()  # optional: isolate tables in a schema (used by integration tests)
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


def gemini_api_key() -> str | None:
    """Gemini key from the environment (.env locally, Railway Variables in production). Empty -> None. Never log or return it to clients."""
    return (os.environ.get("GEMINI_API_KEY") or "").strip() or None


# AI copilot settings (all optional except the key). Set on Railway under Variables; locally in .env.
GEMINI_MODEL = (os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash").strip()
# Comma-separated list, tried in order if the primary model is overloaded or out of quota.
GEMINI_FALLBACK_MODELS = [m.strip() for m in (os.environ.get("GEMINI_FALLBACK_MODEL") or "gemini-3.5-flash-lite,gemini-3.1-flash-lite").split(",") if m.strip()]
# One evaluator access code protects every write endpoint AND the AI copilot on a public deployment.
# ACCESS_CODE is preferred; COPILOT_ACCESS_CODE is still honoured for backward compatibility. Empty -> open (local development).
ACCESS_CODE = (os.environ.get("ACCESS_CODE") or os.environ.get("COPILOT_ACCESS_CODE") or "").strip()
COPILOT_ACCESS_CODE = ACCESS_CODE
