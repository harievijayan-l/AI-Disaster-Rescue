from collections.abc import Generator

from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.database.connection import build_engine, get_db
from app.main import create_app


def test_settings_builds_postgresql_dsn_and_masks_password() -> None:
    settings = Settings(
        _env_file=None,
        postgres_user="rescue_user",
        postgres_password="super_secret_pw@1",
        postgres_host="db.internal",
        postgres_port=5432,
        postgres_db="disaster_db",
        backend_cors_origins="http://localhost:5173, http://127.0.0.1:5173",
    )

    assert settings.sqlalchemy_database_uri.startswith("postgresql+pg8000://rescue_user:")
    assert "super_secret_pw@1" not in settings.database_target_summary
    assert "***" in settings.database_target_summary
    assert settings.backend_cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_settings_rejects_invalid_postgres_port() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, postgres_port=70000)


def test_root_endpoint_returns_service_metadata(client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["docs_url"] == "/docs"
    assert payload["health_url"] == "/api/v1/health"
    assert "Disaster Intelligence" in payload["message"]


def test_health_and_readiness_with_active_database(connected_db_client) -> None:
    health_response = connected_db_client.get("/api/v1/health")
    assert health_response.status_code == 200
    data = health_response.json()
    assert data["status"] == "ok"
    assert data["database"]["status"] == "connected"
    assert data["database"]["latency_ms"] is not None
    assert data["database"]["error"] is None

    ready_response = connected_db_client.get("/api/v1/health/ready")
    assert ready_response.status_code == 200
    assert ready_response.json()["status"] == "ok"


def test_health_and_readiness_when_database_unreachable() -> None:
    unreachable_engine = build_engine(
        "postgresql+pg8000://disaster_admin:secret_pw@127.0.0.1:59999/disaster_rescue"
    )
    UnreachableSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=unreachable_engine,
        class_=Session,
    )

    def override_unreachable_db() -> Generator[Session, None, None]:
        db = UnreachableSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_unreachable_db

    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        health_response = test_client.get("/api/v1/health")
        assert health_response.status_code == 200
        payload = health_response.json()
        assert payload["status"] == "degraded"
        assert payload["database"]["status"] == "disconnected"
        assert payload["database"]["dialect"] == "postgresql"
        assert "secret_pw" not in payload["database"]["target"]
        assert "secret_pw" not in (payload["database"]["error"] or "")

        ready_response = test_client.get("/api/v1/health/ready")
        assert ready_response.status_code == 503
        assert ready_response.json()["database"]["status"] == "disconnected"

    app.dependency_overrides.clear()
    unreachable_engine.dispose()
