"""Database layer. SQLite is the local default; setting DATABASE_URL switches to PostgreSQL (Supabase).

Both back-ends expose the same tiny interface used by the whole app:
    with db() as conn: conn.execute(sql, params) / conn.executemany(...) ; rows(conn, sql, params) ; one(conn, ...)
SQL is written once with '?' placeholders; the PostgreSQL wrapper translates them to %s.
Every committed write bumps a data-version counter so cached table snapshots (cached_rows) are never stale.
"""
import os
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pandas as pd

from . import config
from .config import DATABASE_URL, DB_PATH, PG_SCHEMA

IS_PG = bool(DATABASE_URL)
BACKEND = "postgresql" if IS_PG else "sqlite"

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

# --------------------------------------------------------------------------- data-version counter (cache invalidation)
_version = 0
_vlock = threading.Lock()
_WRITE = re.compile(r"^\s*(insert|update|delete|alter|truncate|create|drop)\b", re.I)


def data_version() -> int:
    return _version


def bump_version() -> None:
    global _version
    with _vlock:
        _version += 1


# --------------------------------------------------------------------------- row type usable with both name and index access
class Row(dict):
    """dict row that also supports row[0] (like sqlite3.Row) so existing code works unchanged on PostgreSQL."""
    __slots__ = ()

    def __getitem__(self, k):
        if isinstance(k, int):
            return list(self.values())[k]
        return dict.__getitem__(self, k)


def _row_factory(cursor):
    names = [c.name for c in (cursor.description or [])]
    return lambda values: Row(zip(names, values))


# --------------------------------------------------------------------------- SQLite
class SQLiteConn:
    is_pg = False

    def __init__(self, raw):
        self.raw, self.dirty = raw, False

    def execute(self, sql, params=()):
        if _WRITE.match(sql):
            self.dirty = True
        return self.raw.execute(sql, params)

    def executemany(self, sql, seq):
        self.dirty = True
        return self.raw.executemany(sql, seq)

    def commit(self):
        self.raw.commit()
        if self.dirty:
            bump_version()
            self.dirty = False

    def rollback(self):
        self.raw.rollback()
        self.dirty = False

    def close(self):
        self.raw.close()


# --------------------------------------------------------------------------- PostgreSQL
_pool = None
_plock = threading.Lock()


def _conninfo() -> str:
    url = DATABASE_URL
    if "sslmode=" not in url and not re.search(r"@(localhost|127\.0\.0\.1)(:|/)", url):
        url += ("&" if "?" in url else "?") + "sslmode=require"  # Supabase requires TLS
    return url


def _get_pool():
    global _pool
    with _plock:
        if _pool is None:
            from psycopg_pool import ConnectionPool
            _pool = ConnectionPool(conninfo=_conninfo(), min_size=1, max_size=int(os.environ.get("PG_POOL_MAX", "8")), open=False, name="sponsoros", timeout=30,
                                   max_idle=300, max_lifetime=1800,
                                   kwargs={"prepare_threshold": None, "row_factory": _row_factory, "connect_timeout": 15})  # no prepared statements: pooler-safe
            _pool.open(wait=True, timeout=45)
    return _pool


def _translate(sql: str, params):
    if params is None or (isinstance(params, (tuple, list)) and len(params) == 0):
        return sql, None
    return sql.replace("%", "%%").replace("?", "%s"), params


class PGConn:
    is_pg = True

    def __init__(self, raw):
        self.raw, self.dirty = raw, False

    def execute(self, sql, params=()):
        if _WRITE.match(sql):
            self.dirty = True
        q, p = _translate(sql, params)
        cur = self.raw.cursor()
        cur.execute(q, p)
        return cur

    def executemany(self, sql, seq):
        self.dirty = True
        q, _ = _translate(sql, (1,))
        cur = self.raw.cursor()
        cur.executemany(q, list(seq))
        return cur

    def commit(self):
        self.raw.commit()
        if self.dirty:
            bump_version()
            self.dirty = False

    def rollback(self):
        self.raw.rollback()
        self.dirty = False

    def close(self):
        try:
            self.raw.rollback()
        finally:
            self.raw._sponsoros_last = time.time()
            _get_pool().putconn(self.raw)


IDLE_CHECK_S = 20  # a pooled connection unused for longer than this is pinged before reuse (the pooler may have dropped it)


def _acquire(timeout: float = 30):
    pool = _get_pool()
    for _ in range(4):
        raw = pool.getconn(timeout=timeout)
        if time.time() - getattr(raw, "_sponsoros_last", 0) > IDLE_CHECK_S:
            try:
                raw.execute("SELECT 1")
                raw.rollback()
            except Exception:
                pool.putconn(raw)      # broken connection: the pool discards it; try another
                continue
        return raw
    return pool.getconn(timeout=timeout)


def close_pool() -> None:
    """Close PostgreSQL pool threads cleanly (application shutdown / tests)."""
    global _pool
    with _plock:
        if _pool is not None:
            _pool.close()
            _pool = None


def connect(timeout: float = 30):
    if IS_PG:
        raw = _acquire(timeout)
        conn = PGConn(raw)
        if PG_SCHEMA:  # optional schema isolation (tests); transaction-local so it is safe behind a transaction pooler
            raw.execute(f'CREATE SCHEMA IF NOT EXISTS "{PG_SCHEMA}"')
            raw.execute("SELECT set_config('search_path', %s, true)", (PG_SCHEMA,))
        return conn
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(DB_PATH, timeout=30)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys=OFF")
    raw.execute("PRAGMA journal_mode=WAL")
    return SQLiteConn(raw)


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


def _ddl_statements() -> list[str]:
    text = re.sub(r"--[^\n]*", "", SCHEMA)
    if IS_PG:
        text = text.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")
        text = re.sub(r"\bREAL\b", "DOUBLE PRECISION", text)  # PostgreSQL REAL is 4-byte; keep full precision
    return [s.strip() for s in text.split(";") if s.strip()]


def init_schema():
    """Idempotent (CREATE TABLE IF NOT EXISTS)."""
    with db() as c:
        for stmt in _ddl_statements():
            c.execute(stmt)


def ping() -> bool:
    try:
        with db() as c:
            return c.execute("SELECT 1").fetchone()[0] == 1
    except Exception:
        return False


# --------------------------------------------------------------------------- helpers used across the app
def rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def one(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None


_cache: dict = {}
_clock = threading.Lock()
PARALLEL_WORKERS = 3


def _lookup(key):
    with _clock:
        hit = _cache.get(key)
        if hit and hit[0] == _version:
            return hit[1]
    return None


def _store(key, v0, value):
    with _clock:
        if len(_cache) > 300:
            _cache.clear()
        _cache[key] = (v0, value)       # v0 = version observed BEFORE reading, so a racing write can never leave stale data labelled fresh


def cached_rows(conn, sql, params=()):
    """rows() with a snapshot cache valid until ANY committed write. Bypassed inside a transaction that already wrote
    (read-your-own-writes). Returns fresh dict copies. Removes dozens of round-trips when the database is remote."""
    if getattr(conn, "dirty", False):
        return rows(conn, sql, params)
    key = (sql, tuple(params))
    hit = _lookup(key)
    if hit is not None:
        return [dict(r) for r in hit]
    v0 = _version
    data = rows(conn, sql, params)
    _store(key, v0, data)
    return [dict(r) for r in data]


def cached_rows_many(conn, sqls: list[str]) -> list[list[dict]]:
    """Several snapshot queries at once. On PostgreSQL the cache misses are fetched in parallel on separate pooled connections
    (cold page load: ~27 round-trips become ~9 rounds). Falls back to sequential reads on any difficulty."""
    if getattr(conn, "dirty", False):
        return [rows(conn, q) for q in sqls]
    out: list = [None] * len(sqls)
    miss = []
    for i, q in enumerate(sqls):
        hit = _lookup((q, ()))
        if hit is None:
            miss.append(i)
        else:
            out[i] = [dict(r) for r in hit]
    if miss:
        v0 = _version
        got: dict = {}
        if IS_PG and len(miss) > 3:
            def work(i):
                try:
                    c2 = connect(timeout=5)
                except Exception:
                    return i, None
                try:
                    return i, rows(c2, sqls[i])
                except Exception:
                    return i, None
                finally:
                    c2.close()
            with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as ex:
                for i, data in ex.map(work, miss):
                    if data is not None:
                        got[i] = data
        for i in miss:
            if i not in got:
                got[i] = rows(conn, sqls[i])
        for i in miss:
            _store((sqls[i], ()), v0, got[i])
            out[i] = [dict(r) for r in got[i]]
    return out


def read_df(conn, sql, params=()) -> pd.DataFrame:
    """pandas DataFrame from a query (both back-ends; keeps column names for empty results). Snapshot-cached like cached_rows."""
    if getattr(conn, "dirty", False):
        cur = conn.execute(sql, params)
        return pd.DataFrame([list(r.values()) if isinstance(r, dict) else list(r) for r in cur.fetchall()], columns=[d[0] for d in cur.description])
    key = ("df", sql, tuple(params))
    hit = _lookup(key)
    if hit is not None:
        return hit.copy()
    v0 = _version
    cur = conn.execute(sql, params)
    df = pd.DataFrame([list(r.values()) if isinstance(r, dict) else list(r) for r in cur.fetchall()], columns=[d[0] for d in cur.description])
    _store(key, v0, df)
    return df.copy()


def get_meta(conn, key, default=None):
    for r in cached_rows(conn, "SELECT key, value FROM meta"):      # tiny table, snapshot-cached (bypassed after an uncommitted write)
        if r["key"] == key:
            return r["value"]
    return default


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


def columns(conn, table: str) -> list[str]:
    if IS_PG:
        r = conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = ? ORDER BY ordinal_position", (table,)).fetchall()
        return [x["column_name"] for x in r]
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def table_names(conn) -> list[str]:
    if IS_PG:
        return [r["table_name"] for r in conn.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema() AND table_type='BASE TABLE' ORDER BY 1").fetchall()]
    return [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1").fetchall()]


def reset_identity(conn, table: str) -> None:
    """Restart the auto-increment counter of an (empty) table."""
    if IS_PG:
        conn.execute(f"ALTER TABLE {table} ALTER COLUMN id RESTART WITH 1")
    else:
        conn.execute("DELETE FROM sqlite_sequence WHERE name=?", (table,))
