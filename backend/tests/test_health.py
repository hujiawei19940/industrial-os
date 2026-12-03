"""Tests for project and health endpoints."""

from collections.abc import Generator
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_db_connection
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a client and clear dependency overrides after each test."""

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_project_root(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["project"] == "IndustrialOS AI"


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health_with_connection_override(client: TestClient) -> None:
    connection = Mock()

    def override_connection() -> Generator[Mock, None, None]:
        yield connection

    app.dependency_overrides[get_db_connection] = override_connection

    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
    connection.execute.assert_called_once()


def test_database_health_returns_503_on_query_error(client: TestClient) -> None:
    connection = Mock()
    connection.execute.side_effect = SQLAlchemyError("database is unavailable")

    def override_connection() -> Generator[Mock, None, None]:
        yield connection

    app.dependency_overrides[get_db_connection] = override_connection

    response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_database_health_returns_503_on_connection_error(client: TestClient) -> None:
    engine = Mock()
    engine.connect.side_effect = SQLAlchemyError("database is unavailable")

    with patch("app.core.database.get_engine", return_value=engine):
        response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
