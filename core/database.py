"""Database connection and session management."""
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.config import settings
from core.models import Base
from core.schema_migrations import add_missing_columns

# Create engine
if settings.database.url.startswith("sqlite"):
    engine = create_engine(
        settings.database.url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=settings.database.echo,
    )
else:
    engine = create_engine(
        settings.database.url,
        echo=settings.database.echo,
    )

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Create missing tables, then add columns missing from existing tables.

    ``ensure_columns`` runs first: its listed columns carry server defaults that existing
    rows need. ``add_missing_columns`` then adds any other model column, nullable.
    """
    from core.db_migrations import ensure_columns

    Base.metadata.create_all(bind=engine)
    ensure_columns(engine)
    add_missing_columns(engine, Base.metadata)


def get_db() -> Generator[Session, None, None]:
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """Get database session as context manager."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
