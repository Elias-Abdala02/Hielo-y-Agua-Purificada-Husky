# core/db.py
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _database_url() -> str | URL:
    explicit = os.getenv("HUSKY_DATABASE_URL") or os.getenv("DATABASE_URL")
    if explicit:
        return explicit
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "husky"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "huskydb"),
    )


DATABASE_URL = _database_url()

engine = create_engine(
    DATABASE_URL,
    future=True,
    echo=os.environ.get("HUSKY_SQL_ECHO", "0") == "1",
    pool_pre_ping=True,
)

SessionLocal = scoped_session(
    sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
)

Base = declarative_base()


@contextmanager
def session_scope():
    """Provide a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_engine():
    """Ensure engine is initialized (import side effects)."""
    return engine
