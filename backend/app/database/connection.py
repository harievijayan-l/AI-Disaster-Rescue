from collections.abc import Generator
import time
from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy Engine with appropriate dialect options."""
    url = make_url(database_url)
    backend_name = url.get_backend_name()

    engine_kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
    }

    if backend_name == "sqlite":
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10
        if url.drivername == "postgresql+pg8000":
            engine_kwargs["connect_args"] = {"timeout": 3}
        elif backend_name == "postgresql":
            engine_kwargs["connect_args"] = {"connect_timeout": 3}

    return create_engine(database_url, **engine_kwargs)


settings = get_settings()
engine = build_engine(settings.sqlalchemy_database_uri)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health(db: Session) -> dict[str, Any]:
    """Execute a lightweight SELECT 1 probe and return structured diagnostics."""
    bound_engine = db.get_bind()
    dialect_name = bound_engine.dialect.name
    target_summary = bound_engine.url.render_as_string(hide_password=True)

    started_at = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - started_at) * 1000, 2)
        return {
            "status": "connected",
            "dialect": dialect_name,
            "target": target_summary,
            "latency_ms": latency_ms,
            "error": None,
        }
    except SQLAlchemyError as exc:
        latency_ms = round((time.perf_counter() - started_at) * 1000, 2)
        first_line = str(exc.orig or exc).splitlines()[0] if str(exc.orig or exc) else exc.__class__.__name__
        return {
            "status": "disconnected",
            "dialect": dialect_name,
            "target": target_summary,
            "latency_ms": latency_ms,
            "error": f"{exc.__class__.__name__}: {first_line}",
        }
