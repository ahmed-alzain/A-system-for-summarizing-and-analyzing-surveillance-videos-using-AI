#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified PostgreSQL setup, migration, and verification tool.

Usage:
    python scripts/pg_setup.py setup       # Create DB + tables + seed
    python scripts/pg_setup.py migrate     # Migrate data from SQLite
    python scripts/pg_setup.py verify      # Verify data integrity
    python scripts/pg_setup.py all         # Do everything
"""
import os
import sys
import sqlite3

# Ensure project root is on path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)
os.chdir(PROJECT_ROOT)

os.environ.setdefault(
    "SURVEILLANCE_DATABASE_URL",
    "postgresql://postgres:admin123@127.0.0.1:5432/surveillance",
)

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

PG_URL = os.environ["SURVEILLANCE_DATABASE_URL"]
DB_NAME = "surveillance"
SQLITE_PATH = os.path.join(PROJECT_ROOT, "data", "surveillance.db")

# Parse PG URL using urllib
from urllib.parse import urlparse
_pg_parsed = urlparse(PG_URL)
PG_CONFIG = {
    "host": _pg_parsed.hostname or "127.0.0.1",
    "port": _pg_parsed.port or 5432,
    "user": _pg_parsed.username or "postgres",
    "password": _pg_parsed.password or "",
    "dbname": _pg_parsed.path.lstrip("/") or "surveillance",
}

TABLES = ["users", "cameras", "camera_permissions", "sessions", "audit_logs"]
BOOLEAN_COLUMNS = {"users": ["is_active"], "cameras": ["is_active"], "sessions": ["is_revoked"]}


def _pg_admin():
    """Connect to the 'postgres' maintenance DB for CREATE/DROP DATABASE."""
    return psycopg2.connect(host=PG_CONFIG["host"], port=PG_CONFIG["port"],
                            user=PG_CONFIG["user"], password=PG_CONFIG["password"],
                            dbname="postgres")


def setup():
    """Create database + tables + seed admin user."""
    print("=== PostgreSQL Setup ===")

    # 1. Create database
    conn = _pg_admin()
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
    if cur.fetchone():
        print(f"  Database '{DB_NAME}' already exists.")
    else:
        cur.execute(f'CREATE DATABASE "{DB_NAME}"')
        print(f"  Database '{DB_NAME}' created.")
    cur.execute(f'GRANT ALL PRIVILEGES ON DATABASE "{DB_NAME}" TO postgres')
    cur.close()
    conn.close()

    # 2. Create tables + seed via SQLAlchemy
    from apps.api.app.auth.database import init_db, IS_POSTGRES
    print(f"  IS_POSTGRES={IS_POSTGRES}")
    init_db()
    print("  Tables created and admin user seeded.\n")


def migrate():
    """Migrate data from SQLite to PostgreSQL."""
    print("=== SQLite -> PostgreSQL Migration ===")

    if not os.path.exists(SQLITE_PATH):
        print(f"  SQLite not found at {SQLITE_PATH} — nothing to migrate.")
        return

    sq = sqlite3.connect(SQLITE_PATH)
    sq_cur = sq.cursor()

    pg = psycopg2.connect(**PG_CONFIG)
    pg.autocommit = True
    pg_cur = pg.cursor()

    # Disable FK checks for clean migration
    pg_cur.execute("SET session_replication_role = 'replica';")

    # Drop & recreate
    for t in TABLES:
        pg_cur.execute(f'DROP TABLE IF EXISTS "{t}" CASCADE;')
    pg.commit()

    # Recreate via SQLAlchemy
    from apps.api.app.auth.database import Base, engine
    import apps.api.app.auth.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    print("  Tables recreated.\n")

    for table in TABLES:
        sq_cur.execute(f'PRAGMA table_info("{table}")')
        sq_cols = [r[1] for r in sq_cur.fetchall()]

        pg_cur.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = %s AND table_schema = 'public' ORDER BY ordinal_position
        """, (table,))
        pg_cols = [r[0] for r in pg_cur.fetchall()]

        sq_cur.execute(f'SELECT * FROM "{table}"')
        rows = sq_cur.fetchall()
        if not rows:
            print(f"  {table}: 0 rows (empty)")
            continue

        col_map = {pc: i for i, sc in enumerate(sq_cols) for pc in pg_cols if sc == pc}
        ph = ", ".join(["%s"] * len(pg_cols))
        cols = ", ".join([f'"{c}"' for c in pg_cols])
        sql = f'INSERT INTO "{table}" ({cols}) VALUES ({ph}) ON CONFLICT ("id") DO NOTHING'

        pg.autocommit = False
        inserted = 0
        for row in rows:
            try:
                vals = []
                for pc in pg_cols:
                    if pc in col_map:
                        v = row[col_map[pc]]
                        if pc in BOOLEAN_COLUMNS.get(table, []) and v is not None:
                            v = bool(v)
                        vals.append(v)
                    else:
                        vals.append(None)
                pg_cur.execute(sql, tuple(vals))
                inserted += 1
            except Exception as e:
                pg.rollback()
                pg.autocommit = False
        pg.commit()
        pg.autocommit = True
        print(f"  {table}: {inserted}/{len(rows)} rows")

    pg_cur.execute("SET session_replication_role = 'origin';")
    pg.commit()
    sq.close()
    pg.close()
    print("  Migration complete!\n")


def verify():
    """Verify data integrity between SQLite and PostgreSQL."""
    print("=== Verification ===")

    pg = psycopg2.connect(**PG_CONFIG)
    pg_cur = pg.cursor()

    all_ok = True
    if os.path.exists(SQLITE_PATH):
        sq = sqlite3.connect(SQLITE_PATH)
        sq_cur = sq.cursor()
        for table in TABLES:
            sq_cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            sq_count = sq_cur.fetchone()[0]
            pg_cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            pg_count = pg_cur.fetchone()[0]
            status = "OK" if pg_count == sq_count else f"MISMATCH (diff={pg_count - sq_count})"
            if pg_count != sq_count:
                all_ok = False
            print(f"  {table}: SQLite={sq_count} PG={pg_count} [{status}]")
        sq.close()
    else:
        print("  SQLite not found — showing PG counts only:")
        for table in TABLES:
            pg_cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            print(f"  {table}: {pg_cur.fetchone()[0]} rows")

    pg_cur.execute("SELECT version()")
    print(f"\n  PostgreSQL: {pg_cur.fetchone()[0]}")

    pg.close()
    print(f"\n  Result: {'ALL OK' if all_ok else 'MISMATCHES FOUND'}\n")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1].lower()
    if cmd == "setup":
        setup()
    elif cmd == "migrate":
        migrate()
    elif cmd == "verify":
        verify()
    elif cmd == "all":
        setup()
        migrate()
        verify()
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()
