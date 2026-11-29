"""Tiny generic SQLite helpers (column whitelisting via PRAGMA, stable prefixed IDs)."""
from fastapi import HTTPException

from ..database import next_id, one


def columns(conn, table):
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def insert(conn, table, data: dict):
    cols = columns(conn, table)
    d = {k: v for k, v in data.items() if k in cols}
    conn.execute(f"INSERT INTO {table} ({','.join(d)}) VALUES ({','.join('?' * len(d))})", tuple(d.values()))
    return d


def update(conn, table, id_, data: dict):
    cols = columns(conn, table)
    d = {k: v for k, v in data.items() if k in cols and k != "id"}
    if not d:
        return
    conn.execute(f"UPDATE {table} SET {','.join(k + '=?' for k in d)} WHERE id=?", (*d.values(), id_))


def need(conn, table, id_, label=None):
    r = one(conn, f"SELECT * FROM {table} WHERE id=?", (id_,))
    if not r:
        raise HTTPException(404, f"{label or table} '{id_}' not found")
    return r


def require(data: dict, *fields):
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise HTTPException(422, f"Missing required field(s): {', '.join(missing)}")


def new_id(conn, table, prefix):
    return next_id(conn, table, prefix)
