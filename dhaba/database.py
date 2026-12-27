"""Open the database safely and create the tables."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from dhaba import config

SESSIONS_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_by_expiry ON sessions(expires);
"""

TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS menu (
    name TEXT PRIMARY KEY,
    price INTEGER NOT NULL,
    cook_seconds REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    dish TEXT NOT NULL REFERENCES menu(name),
    quantity INTEGER NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'placed'
);
"""

MENU = [
    ("chai", 80, 0.5),
    ("naan", 40, 0.5),
    ("karahi", 1200, 2),
    ("biryani", 350, 1.5),
]


class PostgresQueries:
    """Use the app's positional query parameters with either database."""

    def __init__(self, db):
        self.db = db

    def execute(self, query, params=()):
        return self.db.execute(query.replace("?", "%s"), params)


@contextmanager
def connect() -> Iterator[sqlite3.Connection | PostgresQueries]:
    """Save on success, undo on error, and always close."""
    if config.DATABASE_URL:
        from psycopg.rows import dict_row

        from dhaba.postgres import connect_postgres

        with connect_postgres(config.DATABASE_URL) as db:
            db.execute("SET LOCAL search_path TO dhaba")
            db.row_factory = dict_row
            yield PostgresQueries(db)
        return
    db = sqlite3.connect(config.DB_PATH)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def create_tables() -> None:
    if config.DATABASE_URL:
        # Provisioned once by scripts.prepare_supabase before deployment.
        return
    if config.VERCEL:
        raise RuntimeError("Set DATABASE_URL in Vercel project settings.")
    with connect() as db:
        db.executescript(TABLES + SESSIONS_SQL)
        db.execute("BEGIN IMMEDIATE")
        if "role" not in {row["name"] for row in db.execute("PRAGMA table_info(users)")}:
            db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'")
        if "items" not in {row["name"] for row in db.execute("PRAGMA table_info(orders)")}:
            db.execute("ALTER TABLE orders ADD COLUMN items TEXT")
        db.executemany("INSERT OR IGNORE INTO menu VALUES (?, ?, ?)", MENU)
