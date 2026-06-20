"""SQLAlchemy engine, session factory, and FastAPI dependency wiring."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base class shared by all ORM models."""


def _create_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with SQLite-friendly defaults.

    The ``check_same_thread`` flag is only relevant for SQLite, where it must
    be disabled so connections can be shared across FastAPI worker threads.
    """

    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(database_url, connect_args=connect_args, future=True)


engine: Engine = _create_engine(get_settings().database_url)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def init_db() -> None:
    """Create all database tables that do not yet exist."""

    # Import models for their side effect of registering with ``Base.metadata``.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped database session.

    The session is always closed once the request finishes, even on error.
    """

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
