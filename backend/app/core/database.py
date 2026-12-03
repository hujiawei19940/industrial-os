"""SQLAlchemy database connectivity and request dependency."""

from collections.abc import Generator
from functools import lru_cache

from fastapi import HTTPException, status
from sqlalchemy import Connection, create_engine
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.engine import Engine, URL

from app.core.config import settings


@lru_cache
def get_engine() -> Engine:
    """Create the shared SQLAlchemy engine on first database use."""

    if not all((settings.postgres_db, settings.postgres_user, settings.postgres_password)):
        raise ArgumentError("PostgreSQL connection settings are incomplete")

    database_url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password,
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
    )
    return create_engine(database_url, pool_pre_ping=True)


def get_db_connection() -> Generator[Connection, None, None]:
    """Yield a connection or report database connection failures as 503."""

    try:
        with get_engine().connect() as connection:
            yield connection
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
