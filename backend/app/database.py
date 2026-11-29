"""SQLite persistence. Historical tables (h_*) are imported once and treated as immutable.
Active-campaign tables (a_*) are editable and never touched by the historical importer."""
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

-- ============ HISTORICAL (immutable, source: Sponsor Dataset.xlsx) ============
CREATE TABLE IF NOT EXISTS h_event (event_name TEXT, history_start TEXT, history_end TEXT, event_starts_at TEXT, event_ends_at TEXT, timezone TEXT, currency TEXT);
CREATE TABLE IF NOT EXISTS h_targets (effective_at TEXT, qualified_brands_goal INTEGER, confirmed_partnerships_goal INTEGER, target_version TEXT);
CREATE TABLE IF NOT EXISTS h_brands (brand_id TEXT PRIMARY KEY, brand_name TEXT, industry TEXT, owner_id TEXT, owner_name TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS h_contacts (contact_id TEXT PRIMARY KEY, brand_id TEXT, contact_name TEXT, job_title TEXT, brand_name TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS h_campaigns (sponsor_campaign_id TEXT PRIMARY KEY, campaign_name TEXT, channel TEXT, objective TEXT, audience TEXT, owner_id TEXT, owner_name TEXT, planned_start_at TEXT, planned_end_at TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS h_interactions (interaction_id TEXT PRIMARY KEY, attempt_id TEXT, origin_interaction_id TEXT, brand_id TEXT, contact_id TEXT, sponsor_campaign_id TEXT, owner_id TEXT, brand_name TEXT, contact_name TEXT, campaign_name TEXT, channel TEXT, event_type TEXT, outcome TEXT, summary TEXT, occurred_at TEXT);
CREATE TABLE IF NOT EXISTS h_qualification (history_id TEXT PRIMARY KEY, brand_id TEXT, sponsor_campaign_id TEXT, brand_name TEXT, qualification_status TEXT, reason TEXT, source_campaign_name TEXT, effective_at TEXT);
CREATE TABLE IF NOT EXISTS h_opportunities (opportunity_id TEXT PRIMARY KEY, brand_id TEXT, primary_contact_id TEXT, sponsor_campaign_id TEXT, opportunity_name TEXT, brand_name TEXT, primary_contact_name TEXT, originating_campaign_name TEXT, support_type TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS h_opp_history (history_id TEXT PRIMARY KEY, opportunity_id TEXT, brand_id TEXT, owner_id TEXT, opportunity_name TEXT, brand_name TEXT, stage TEXT, proposed_value_inr REAL, confirmed_value_inr REAL, owner_name TEXT, effective_at TEXT);
CREATE TABLE IF NOT EXISTS h_activations (activation_id TEXT PRIMARY KEY, brand_id TEXT, opportunity_id TEXT, attendee_campaign_id TEXT, brand_name TEXT, opportunity_name TEXT, attendee_campaign_name TEXT, activation_note TEXT, linked_at TEXT);
CREATE TABLE IF NOT EXISTS h_import_log (sheet TEXT, raw_rows INTEGER, unique_rows INTEGER, duplicates_removed INTEGER, imported_at TEXT);

-- ============ ACTIVE CAMPAIGN (editable, simulated) ============
CREATE TABLE IF NOT EXISTS a_team (id TEXT PRIMARY KEY, name TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS a_campaigns (
  id TEXT PRIMARY KEY, config_key TEXT UNIQUE, rank INTEGER, name TEXT, type TEXT, objective TEXT,
  owner_id TEXT, status TEXT DEFAULT 'active', start_day INTEGER, end_day INTEGER,
  base_target REAL, stretch_target REAL, budget REAL, pilot TEXT, primary_kpi TEXT, risk TEXT, resources TEXT, allocation TEXT);
CREATE TABLE IF NOT EXISTS a_sponsors (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, industry TEXT, pursuit TEXT DEFAULT 'cash', owner_id TEXT,
  campaign_id TEXT, source_ref TEXT, notes TEXT, next_followup TEXT,
  s_alignment INTEGER, s_payment_probability INTEGER, s_budget_potential INTEGER, s_accessibility INTEGER, s_feasibility INTEGER, s_compliance INTEGER,
  scores_simulated INTEGER DEFAULT 1, simulated INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS a_contacts (id TEXT PRIMARY KEY, sponsor_id TEXT NOT NULL, name TEXT NOT NULL, title TEXT, email TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_interactions (
  id TEXT PRIMARY KEY, sponsor_id TEXT, contact_id TEXT, campaign_id TEXT, type TEXT, date TEXT, summary TEXT, outcome TEXT,
  qualified INTEGER DEFAULT 0, meeting_date TEXT, segment TEXT, agency_id TEXT, talent_id TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_opportunities (
  id TEXT PRIMARY KEY, sponsor_id TEXT NOT NULL, campaign_id TEXT NOT NULL, name TEXT, package TEXT, support_type TEXT DEFAULT 'cash',
  stage TEXT DEFAULT 'prospecting', proposed_value REAL DEFAULT 0, signed_value REAL DEFAULT 0, owner_id TEXT,
  created_date TEXT, stage_entered_date TEXT, expected_close TEXT, next_action TEXT, next_action_due TEXT, notes TEXT,
  qualified_date TEXT, agency_id TEXT, talent_id TEXT, assist_campaign_ids TEXT DEFAULT '', simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_stage_history (id INTEGER PRIMARY KEY AUTOINCREMENT, opportunity_id TEXT, stage TEXT, entered_date TEXT, note TEXT, logged_at TEXT);
CREATE TABLE IF NOT EXISTS a_payments (id TEXT PRIMARY KEY, opportunity_id TEXT NOT NULL, scheduled_amount REAL NOT NULL, due_date TEXT NOT NULL, note TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_receipts (id TEXT PRIMARY KEY, payment_id TEXT NOT NULL, amount REAL NOT NULL, receipt_date TEXT NOT NULL, verified INTEGER DEFAULT 0, reference TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_agencies (id TEXT PRIMARY KEY, name TEXT NOT NULL, commission_rate REAL, onboarded_date TEXT, status TEXT DEFAULT 'active', duplicate_attribution_flag INTEGER DEFAULT 0, notes TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_talent (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT, confirmed INTEGER DEFAULT 0, rights_cleared INTEGER DEFAULT 0, onboarded_date TEXT, notes TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_commission_payments (id TEXT PRIMARY KEY, agency_id TEXT, amount REAL, paid_date TEXT, note TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_planned_expenses (id TEXT PRIMARY KEY, category TEXT, description TEXT, amount REAL);
CREATE TABLE IF NOT EXISTS a_inkind (
  id TEXT PRIMARY KEY, sponsor_id TEXT, opportunity_id TEXT, expense_id TEXT, agreed_items TEXT, validated_value REAL DEFAULT 0,
  delivery_deadline TEXT, status TEXT DEFAULT 'proposed', usable INTEGER DEFAULT 1, actual_avoided REAL DEFAULT 0, notes TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_experiments (id TEXT PRIMARY KEY, campaign_id TEXT, hypothesis TEXT, pilot_scope TEXT, start_date TEXT, review_date TEXT, owner_id TEXT, completed INTEGER DEFAULT 0, notes TEXT);
CREATE TABLE IF NOT EXISTS a_decisions (id TEXT PRIMARY KEY, campaign_id TEXT, experiment_id TEXT, decision TEXT, reasoning TEXT, observed_metric TEXT, decided_date TEXT, decided_by TEXT, logged_at TEXT);
CREATE TABLE IF NOT EXISTS a_tasks (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT, owner_id TEXT, campaign_id TEXT, opportunity_id TEXT, sponsor_id TEXT,
  priority TEXT DEFAULT 'medium', due_date TEXT, status TEXT DEFAULT 'todo', created_date TEXT, completed_date TEXT, insight_key TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_expenditures (id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL, amount REAL NOT NULL, date TEXT, description TEXT, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS a_scenarios (id TEXT PRIMARY KEY, name TEXT NOT NULL, inputs TEXT NOT NULL, results TEXT, created_at TEXT);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema():
    with db() as c:
        c.executescript(SCHEMA)


def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def one(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None


def get_meta(conn, key, default=None):
    r = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_meta(conn, key, value):
    conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


def next_id(conn, table, prefix, width=4):
    """Stable sequential IDs like OPP-0012, derived from the max existing numeric suffix."""
    r = conn.execute(f"SELECT id FROM {table} WHERE id LIKE ?", (prefix + "-%",)).fetchall()
    n = 0
    for x in r:
        try:
            n = max(n, int(x["id"].split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}-{n + 1:0{width}d}"
