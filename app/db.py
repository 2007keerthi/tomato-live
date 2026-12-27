"""Shared PostgreSQL connection pool."""

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=5)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Give one request its own database session, then close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ping() -> None:
    """Raise if PostgreSQL does not answer."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
