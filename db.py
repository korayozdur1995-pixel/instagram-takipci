"""DATABASE_URL varsa PostgreSQL, yoksa yerel SQLite."""
import os
import sqlite3
from contextlib import contextmanager

DATABASE_URL = os.environ.get("DATABASE_URL", "")
IS_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

if IS_PG:
    import psycopg

PH = "%s" if IS_PG else "?"

SCHEMA = [
    f"""CREATE TABLE IF NOT EXISTS profiles (
        id {'SERIAL' if IS_PG else 'INTEGER'} PRIMARY KEY {'' if IS_PG else 'AUTOINCREMENT'},
        username TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    f"""CREATE TABLE IF NOT EXISTS checks (
        id {'SERIAL' if IS_PG else 'INTEGER'} PRIMARY KEY {'' if IS_PG else 'AUTOINCREMENT'},
        profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        followers INTEGER,
        source TEXT,
        error TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS checks_profile_idx ON checks(profile_id, checked_at)",
]


@contextmanager
def conn():
    if IS_PG:
        c = psycopg.connect(DATABASE_URL)
    else:
        c = sqlite3.connect(os.environ.get("SQLITE_PATH", "data.db"))
        c.execute("PRAGMA foreign_keys = ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def q(sql: str, params=(), one=False):
    sql = sql.replace("?", PH)
    with conn() as c:
        cur = c.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall() if cur.description else []
        cols = [d[0] for d in cur.description] if cur.description else []
    rows = [dict(zip(cols, r)) for r in rows]
    return (rows[0] if rows else None) if one else rows


def init():
    with conn() as c:
        for s in SCHEMA:
            c.cursor().execute(s)
