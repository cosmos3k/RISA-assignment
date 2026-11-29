#!/usr/bin/env python3
"""Copy the SQLite database into PostgreSQL (Supabase) and VERIFY it. Safe to run repeatedly.

  python scripts/migrate_sqlite_to_postgres.py                       # source: data/database/sponsoros.db, target: DATABASE_URL from .env
  python scripts/migrate_sqlite_to_postgres.py --source ~/.sponsoros-backups/sponsoros-sqlite-XXXX.db
  python scripts/migrate_sqlite_to_postgres.py --schema mig_test     # try it in an isolated schema first
  python scripts/migrate_sqlite_to_postgres.py --verify-only         # only compare, change nothing
  python scripts/migrate_sqlite_to_postgres.py --force               # replace existing target data (one atomic transaction)

Behaviour
  * The SQLite file is opened READ-ONLY and is never modified.
  * Target empty            -> tables created (if needed), data copied in one transaction, then verified.
  * Target already identical -> "already migrated", nothing changes (repeat runs never duplicate).
  * Target has different data -> aborts with an explanation unless --force.
  * Verification: per-table row counts AND full row-by-row comparison (floats compared to 9 decimals).
Credentials are never printed.
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(ROOT / "data" / "database" / "sponsoros.db"))
    ap.add_argument("--target-url", default=None, help="default: DATABASE_URL from the environment / .env")
    ap.add_argument("--schema", default=None, help="PostgreSQL schema to use (default: the database's default schema)")
    ap.add_argument("--force", action="store_true", help="replace existing target data")
    ap.add_argument("--verify-only", action="store_true")
    return ap.parse_args()


def norm(v):
    if isinstance(v, float):
        return round(v, 9)
    if isinstance(v, bool):
        return int(v)
    return v


def _run() -> int:
    a = parse()
    if a.target_url:
        os.environ["DATABASE_URL"] = a.target_url
    else:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    if a.schema:
        os.environ["SPONSOROS_PG_SCHEMA"] = a.schema
    if not os.environ.get("DATABASE_URL"):
        print("ERROR: no DATABASE_URL. Put the Supabase URI in .env (DATABASE_URL=...) or pass --target-url.")
        return 2
    from backend.app import database as D          # imported after env is set so PostgreSQL mode is active
    from backend.app.config import DatabaseConfigError
    if not D.IS_PG:
        print("ERROR: target is not PostgreSQL."); return 2

    src_path = Path(a.source).expanduser()
    if not src_path.exists():
        print(f"ERROR: source SQLite file not found: {src_path}"); return 2
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    tables = [r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
    order = ["meta"] + sorted(t for t in tables if t.startswith("h_")) + sorted(t for t in tables if t.startswith("a_"))
    assert set(order) == set(tables), "unexpected tables in source"
    src_rows = {t: [tuple(norm(v) for v in r) for r in src.execute(f"SELECT * FROM {t}")] for t in order}
    src_cols = {t: [d[0] for d in src.execute(f"SELECT * FROM {t} LIMIT 0").description] for t in order}
    print(f"source: {src_path.name} | {len(order)} tables | {sum(len(v) for v in src_rows.values())} rows")

    try:
        D.init_schema()
    except DatabaseConfigError as e:
        print("ERROR:", e); return 2
    except Exception as e:
        print(f"ERROR: cannot connect to PostgreSQL ({type(e).__name__}). Check DATABASE_URL (password, brackets, port) and that the project is not paused."); return 3

    def target_rows(conn):
        out = {}
        for t in order:
            cols = ", ".join(src_cols[t])
            out[t] = [tuple(norm(v) for v in r.values()) for r in conn.execute(f"SELECT {cols} FROM {t}").fetchall()]
        return out

    def compare(conn):
        tgt, bad = target_rows(conn), []
        for t in order:
            if sorted(map(repr, src_rows[t])) != sorted(map(repr, tgt[t])):
                bad.append((t, len(src_rows[t]), len(tgt[t])))
        return bad, tgt

    with D.db() as conn:
        existing = sum(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in order)
        bad, _ = compare(conn) if existing else ([("*", 0, 0)], None)
        if existing and not bad:
            print(f"target already contains identical data ({existing} rows) - nothing to do. VERIFIED.")
            return 0
        if a.verify_only:
            print("VERIFY FAILED:", bad if existing else "target is empty"); return 1
        if existing and not a.force:
            print(f"ABORTED: target already contains {existing} rows that differ from the source "
                  f"(e.g. tables {[b[0] for b in bad][:5]}). Nothing was changed. Use --force to replace the target data.")
            return 4
        types = {r["table_name"] + "." + r["column_name"]: r["data_type"] for r in conn.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = current_schema()").fetchall()}
        if existing:
            conn.execute("TRUNCATE " + ", ".join(order))
        for t in order:
            cols = src_cols[t]
            kinds = [types[f"{t}.{c}"] for c in cols]

            def coerce(v, k):
                if v is None:
                    return None
                if k in ("integer", "bigint", "smallint"):
                    if isinstance(v, float) and v != int(v):
                        raise ValueError(f"{t}: non-integral value in integer column")
                    return int(v)
                if k in ("double precision", "real", "numeric"):
                    return float(v)
                return str(v) if not isinstance(v, str) else v
            data = [tuple(coerce(v, k) for v, k in zip(r, kinds)) for r in src_rows[t]]
            if data:
                conn.executemany(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", data)
            print(f"  copied {t:<24} {len(data):>5} rows")
        mx = conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM a_stage_history").fetchone()["m"]
        conn.execute(f"ALTER TABLE a_stage_history ALTER COLUMN id RESTART WITH {int(mx) + 1}")   # new rows continue after the copied ids
    with D.db() as conn:                       # separate transaction: verify what was really committed
        bad, tgt = compare(conn)
        if bad:
            print("VERIFY FAILED:", bad); return 1
        print(f"VERIFIED: {len(order)} tables, {sum(len(v) for v in tgt.values())} rows identical to the source (row-by-row).")
    return 0


def main() -> int:
    try:
        return _run()
    finally:
        mod = sys.modules.get("backend.app.database")
        if mod:
            mod.close_pool()


if __name__ == "__main__":
    sys.exit(main())
