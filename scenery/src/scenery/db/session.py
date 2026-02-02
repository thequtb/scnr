"""Database session management for Scenery (uses Phoenix's database)."""

from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from scenery.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Get SQLAlchemy engine for the database."""
    settings = get_settings()
    return create_engine(settings.db_url, echo=False)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    """Get sessionmaker for the database."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get a database session (context manager)."""
    session_factory = get_sessionmaker()
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# Backwards compatibility aliases
get_scenery_engine = get_engine
get_scenery_sessionmaker = get_sessionmaker
get_scenery_session = get_session
