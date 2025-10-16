# core/db.py
from __future__ import annotations

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

DEFAULT_DSN = "postgresql+psycopg2://husky:husky@localhost:5432/husky"

DATABASE_URL = (
    os.environ.get("HUSKY_DATABASE_URL")
    or os.environ.get("DATABASE_URL")
    or DEFAULT_DSN
)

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
