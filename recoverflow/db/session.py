"""Database engine, session factory, and connectivity health probes."""

from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from recoverflow.core.config import Settings, get_settings


def build_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine tuned for either PostgreSQL or SQLite."""
    url = settings.database_url
    if url.startswith("sqlite"):
        return create_engine(
            url,
            echo=settings.db_echo,
            connect_args={"check_same_thread": False},
        )
    return create_engine(
        url,
        echo=settings.db_echo,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


_settings = get_settings()
engine = build_engine(_settings)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health(db: Session) -> bool:
    """Verify database connectivity with a lightweight read query."""
    db.execute(text("SELECT 1"))
    return True

