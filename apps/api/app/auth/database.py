from __future__ import annotations

import os
from pathlib import Path
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine, Engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from apps.api.app.config import DATA_DIR

# ── Database URL ──────────────────────────────────────────────────────────────
# Default: SQLite for development (stored in data/ directory)
# Override with SURVEILLANCE_DATABASE_URL env var for production (PostgreSQL)
#
# PostgreSQL example:
#   SURVEILLANCE_DATABASE_URL=postgresql://user:pass@localhost:5432/surveillance
#
_DEFAULT_DB_PATH = DATA_DIR / "surveillance.db"
DATABASE_URL: str = os.environ.get(
    "SURVEILLANCE_DATABASE_URL",
    f"sqlite:///{_DEFAULT_DB_PATH.resolve()}",
)

IS_POSTGRES = DATABASE_URL.startswith("postgresql")

# ── Engine ────────────────────────────────────────────────────────────────────
_connect_args: dict = {}
_pool_kwargs: dict = {}

if DATABASE_URL.startswith("sqlite"):
    _connect_args["check_same_thread"] = False
    _pool_kwargs.update(
        pool_size=20,
        max_overflow=30,
        pool_timeout=30,
    )
else:
    # PostgreSQL / other databases — tune the connection pool
    _pool_kwargs.update(
        pool_size=20,           # persistent connections
        max_overflow=30,        # extra connections under burst
        pool_timeout=30,        # seconds to wait for a free connection
        pool_recycle=1800,      # recycle connections after 30 min
    )

engine: Engine = create_engine(
    DATABASE_URL,
    connect_args=_connect_args,
    pool_pre_ping=True,
    echo=os.environ.get("SURVEILLANCE_DB_ECHO", "false").lower() == "true",
    **_pool_kwargs,
)

# Enable WAL mode for SQLite only (better concurrency)
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


# ── Dependency ────────────────────────────────────────────────────────────────


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and seed initial data. Call once at startup."""
    # Import models so they register on Base.metadata
    import apps.api.app.auth.models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Seed default admin user
    from apps.api.app.auth.seed import seed_admin_user

    db = SessionLocal()
    try:
        seed_admin_user(db)
    finally:
        db.close()
