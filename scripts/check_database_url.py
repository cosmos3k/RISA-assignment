#!/usr/bin/env python3
"""Diagnose DATABASE_URL (Supabase) WITHOUT printing any credential.   Usage:  .venv/bin/python scripts/check_database_url.py
Checks: URL shape (brackets, scheme, port, user), TLS, authentication, latency, and whether SponsorOS tables already exist."""
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import dotenv_values  # noqa: E402


def main() -> int:
    raw = (dotenv_values(ROOT / ".env").get("DATABASE_URL") or "").strip().strip("\"'")
    if not raw:
        print("X DATABASE_URL is empty in .env — paste the Supabase URI after DATABASE_URL=")
        return 2
    problems = []
    if not raw.startswith(("postgresql://", "postgres://")):
        problems.append("must start with postgresql://")
    if "[" in raw or "]" in raw:
        problems.append("contains square brackets [ ]: Supabase writes the password as [YOUR-PASSWORD]; delete the brackets and keep only your real password")
    m = re.match(r"^postgres(?:ql)?://([^:/@]+):(.*)@([^@/:]+)(?::(\d+))?/([^?]*)(\?.*)?$", raw)
    if not m:
        print("X Cannot understand the URL shape. Expected: postgresql://USER:PASSWORD@HOST:PORT/postgres")
        for p in problems:
            print("  -", p)
        return 2
    user, pw, host, port, db, query = m.group(1), m.group(2), m.group(3), int(m.group(4) or 5432), m.group(5) or "postgres", m.group(6) or ""
    pw_clean = pw[1:-1] if pw.startswith("[") and pw.endswith("]") else pw
    if re.search(r"[@/?#:\s]", pw_clean):
        problems.append("the password contains special characters (@ / ? # : or spaces) that must be percent-encoded in a URL — easiest fix: reset the Supabase database password to letters and digits only")
    is_pooler = host.endswith(".pooler.supabase.com")
    if is_pooler and not re.match(r"^postgres\.[a-z0-9]+$", user):
        problems.append("for the pooler the user must look like postgres.<project-ref> (copy it from Supabase: Connect -> Transaction pooler)")
    if is_pooler and port == 5432:
        print("i port 5432 = Supabase SESSION pooler (works, but limited connections). Recommended for Render: TRANSACTION pooler, port 6543.")
    print(f"i host: {host} | port: {port} | database: {db} | user format ok: {bool(re.match(r'^postgres\.[a-z0-9]+$', user)) or not is_pooler} | sslmode in URL: {'sslmode' in query}")
    for p in problems:
        print("X problem:", p)
    try:
        import psycopg
    except ImportError:
        print("X psycopg not installed: run  .venv/bin/pip install -r backend/requirements.txt"); return 2
    pw_try = unquote(pw_clean)
    try:
        t = time.time()
        with psycopg.connect(host=host, port=port, user=user, password=pw_try, dbname=db, sslmode="require", connect_timeout=15, prepare_threshold=None) as c:
            connect_ms = (time.time() - t) * 1000
            ver = c.execute("select version()").fetchone()[0].split(",")[0]
            lat = []
            for _ in range(5):
                t = time.time(); c.execute("select 1").fetchone(); lat.append((time.time() - t) * 1000)
            tabs = [r[0] for r in c.execute("select table_name from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1")]
            mine = [t for t in tabs if t.startswith(("a_", "h_")) or t == "meta"]
            print(f"OK connected over TLS: {ver} | connect {connect_ms:.0f} ms | round-trip ~{sum(lat)/len(lat):.0f} ms per query")
            print(f"OK public schema: {len(tabs)} tables, {len(mine)} of them SponsorOS tables" + (" (already migrated)" if len(mine) >= 31 else " (empty: ready for migration)" if not mine else ""))
            if sum(lat) / len(lat) > 120:
                print("! high latency: pick a Render region near your Supabase region (many small queries per page)")
        if problems:
            print("! It connected, but fix the problems above anyway (the app rejects brackets).")
            return 1
        return 0
    except Exception as e:
        msg = str(e).splitlines()[0].replace(pw_try, "***") if pw_try else str(e)
        print(f"X connection failed: {type(e).__name__}: {msg[:160]}")
        if "password authentication failed" in msg:
            print("  -> The server is reachable but rejected the password. Reset it: Supabase dashboard -> Project Settings -> Database -> Reset database password,")
            print("     choose letters+digits only, then rebuild the URI (Connect -> Transaction pooler) and paste it into .env.")
        elif "Tenant or user not found" in msg:
            print("  -> The user part is wrong for the pooler. Use postgres.<project-ref> exactly as shown in Connect -> Transaction pooler.")
        elif "timeout" in msg.lower() or "could not translate" in msg.lower():
            print("  -> Network/host problem: check the host name, and that the project is not paused (Supabase dashboard -> Restore project).")
        return 3


if __name__ == "__main__":
    sys.exit(main())
