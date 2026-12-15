from datetime import UTC, datetime
from typing import Annotated, Any, ClassVar

from fastapi import Depends
from sqlalchemy import Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings

# One engine per application: manages the connection pool to Postgres.
# pool_pre_ping tests each pooled connection before use (Supabase closes idle ones).
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

# Session factory: each request gets its own short-lived session.
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""

    # ClassVar: shared configuration read by SQLAlchemy, not a per-instance field
    type_annotation_map: ClassVar[dict[Any, Any]] = {str: Text}


def get_db():
    """FastAPI dependency: yields a DB session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Reusable dependency alias (D12 Annotated style): `db: DbSession` in an endpoint
# instead of `db: Session = Depends(get_db)` — no call in a default value (Ruff B008).
DbSession = Annotated[Session, Depends(get_db)]


def utcnow() -> datetime:
    """Naive UTC timestamp, matching the Prisma-created timestamp columns."""
    return datetime.now(UTC).replace(tzinfo=None)
