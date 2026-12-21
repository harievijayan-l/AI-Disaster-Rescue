from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import Base, get_db
from app.main import create_app
from app.models.user import User, UserRole

TEST_JWT_SECRET = "9f4d8c2a1b6e7f0d3c5a8b9e1f2d4c6a7b8e9f0a1c2d3e4f5a6b7c8d9e0f1a2b"


def build_test_settings(**overrides) -> Settings:
    """Create isolated Settings without reading backend/.env."""
    params = {
        "_env_file": None,
        "jwt_secret_key": TEST_JWT_SECRET,
        "jwt_algorithm": "HS256",
        "jwt_issuer": "disaster-rescue-api",
        "jwt_audience": "disaster-rescue-clients",
        "cookie_secure": True,
        "cookie_samesite": "lax",
        "backend_cors_origins": ["http://127.0.0.1:5173"],
    }
    params.update(overrides)
    return Settings(**params)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a TestClient without overriding the default DB configuration."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def connected_db_client(tmp_path) -> Generator[TestClient, None, None]:
    """Provide a TestClient wired to an isolated temporary SQLAlchemy engine."""
    test_db_path = tmp_path / "test_health.db"
    test_engine = create_engine(
        f"sqlite:///{test_db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
        class_=Session,
    )

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


@pytest.fixture
def auth_app_env(tmp_path):
    """Isolated DB + FastAPI app seeded with users across all 4 roles."""
    db_file = tmp_path / "auth_suite_test.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    settings = build_test_settings()

    with TestingSessionLocal() as db:
        users = {
            "admin": User(
                full_name="Root Admin",
                email="admin@agency.gov",
                hashed_password=hash_password("AdminPass123!"),
                role=UserRole.ADMIN,
                is_active=True,
                is_verified=True,
                token_version=1,
            ),
            "officer": User(
                full_name="District Officer",
                email="officer@agency.gov",
                hashed_password=hash_password("OfficerPass123!"),
                role=UserRole.OFFICER,
                is_active=True,
                is_verified=True,
                token_version=1,
            ),
            "rescue_a": User(
                full_name="Rescue Member Alpha",
                email="rescue.a@agency.gov",
                hashed_password=hash_password("RescuePass123!"),
                role=UserRole.RESCUE_MEMBER,
                is_active=True,
                is_verified=True,
                token_version=1,
            ),
            "rescue_b": User(
                full_name="Rescue Member Bravo",
                email="rescue.b@agency.gov",
                hashed_password=hash_password("RescuePass123!"),
                role=UserRole.RESCUE_MEMBER,
                is_active=True,
                is_verified=True,
                token_version=1,
            ),
            "citizen_a": User(
                full_name="Citizen Alpha",
                email="citizen.a@example.com",
                hashed_password=hash_password("CitizenPass123!"),
                role=UserRole.CITIZEN,
                is_active=True,
                is_verified=False,
                token_version=1,
            ),
            "citizen_b": User(
                full_name="Citizen Bravo",
                email="citizen.b@example.com",
                hashed_password=hash_password("CitizenPass123!"),
                role=UserRole.CITIZEN,
                is_active=True,
                is_verified=False,
                token_version=1,
            ),
            "inactive": User(
                full_name="Suspended User",
                email="suspended@example.com",
                hashed_password=hash_password("SuspendedPass123!"),
                role=UserRole.OFFICER,
                is_active=False,
                token_version=1,
            ),
        }
        db.add_all(users.values())
        db.commit()
        for user in users.values():
            db.refresh(user)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_get_settings() -> Settings:
        return settings

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    yield {
        "app": app,
        "session_factory": TestingSessionLocal,
        "settings": settings,
        "users": users,
    }

    app.dependency_overrides.clear()
    engine.dispose()
