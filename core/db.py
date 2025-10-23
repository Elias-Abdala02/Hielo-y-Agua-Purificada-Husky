from __future__ import annotations

import os
from contextlib import contextmanager

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

load_dotenv()

DEFAULT_DSN = "postgresql+psycopg2://husky:husky@localhost:5432/huskydb"


def _build_url() -> str:
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    user = os.getenv("POSTGRES_USER", "husky")
    password = os.getenv("POSTGRES_PASSWORD", "husky")
    database = os.getenv("POSTGRES_DB", "huskydb")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{database}"


DATABASE_URL = (
    os.getenv("HUSKY_DATABASE_URL")
    or _build_url()
    or DEFAULT_DSN
)

engine = create_engine(
    DATABASE_URL,
    future=True,
    pool_pre_ping=True,
    echo=os.getenv("HUSKY_SQL_ECHO") == "1",
)

SessionLocal = scoped_session(
    sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        future=True,
        expire_on_commit=False,
    )
)

Base = declarative_base()


@contextmanager
def session_scope():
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
    return engine
