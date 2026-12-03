"""Health and database connectivity endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_db_connection

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Report that the application process is responsive."""

    return {"status": "ok"}


@router.get("/health/db")
def database_health(
    connection: Connection = Depends(get_db_connection),
) -> dict[str, str]:
    """Execute a lightweight query to verify PostgreSQL connectivity."""

    try:
        connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {"status": "ok", "database": "connected"}
