from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateTable

from app.models import PUBLIC_REGISTRATION_ROLES, RefreshToken, User, UserRole
from app.schemas.auth import UserPublicRegister, UserRead

SAMPLE_ARGON2_HASH = "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHR2YWx1ZQ$hashdigestvalue123456"


def test_user_and_refresh_token_postgresql_ddl_compile() -> None:
    users_ddl = str(CreateTable(User.__table__).compile(dialect=postgresql.dialect()))
    assert "CREATE TABLE users" in users_ddl
    assert "id UUID NOT NULL" in users_ddl
    assert "user_role" in users_ddl
    assert "CONSTRAINT pk_users PRIMARY KEY (id)" in users_ddl
    assert "CONSTRAINT ck_users_hashed_password_argon2_format" in users_ddl
    assert "CONSTRAINT ck_users_token_version_positive" in users_ddl
    assert {r.value for r in UserRole} == {"ADMIN", "OFFICER", "RESCUE_MEMBER", "CITIZEN"}

    refresh_ddl = str(CreateTable(RefreshToken.__table__).compile(dialect=postgresql.dialect()))
    assert "CREATE TABLE refresh_tokens" in refresh_ddl
    assert "FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE" in refresh_ddl


def test_user_validation_rejects_plaintext_passwords_and_bad_inputs() -> None:
    with pytest.raises(ValueError, match="Plain-text passwords cannot be stored"):
        User(
            full_name="Test Responder",
            email="responder@agency.org",
            hashed_password="plain_text_password_123",
            role=UserRole.RESCUE_MEMBER,
        )

    with pytest.raises(ValueError, match="full_name"):
        User(
            full_name="A",
            email="valid@agency.org",
            hashed_password=SAMPLE_ARGON2_HASH,
        )

    with pytest.raises(ValueError, match="email"):
        User(
            full_name="Valid Name",
            email="not-an-email",
            hashed_password=SAMPLE_ARGON2_HASH,
        )

    with pytest.raises(ValueError, match="token_version"):
        User(
            full_name="Valid Name",
            email="valid@agency.org",
            hashed_password=SAMPLE_ARGON2_HASH,
            token_version=0,
        )


def test_public_registration_blocks_admin_and_officer_roles() -> None:
    assert PUBLIC_REGISTRATION_ROLES == frozenset({UserRole.CITIZEN, UserRole.RESCUE_MEMBER})

    for forbidden_role in (UserRole.ADMIN, UserRole.OFFICER):
        with pytest.raises(ValueError, match="ADMIN or OFFICER"):
            User.ensure_public_registration_role(forbidden_role)

        with pytest.raises(ValidationError):
            UserPublicRegister(
                full_name="Unauthorized Escalation",
                email="attacker@example.com",
                password="StrongPassword123!",
                role=forbidden_role,
            )


def test_alembic_migrations_and_db_constraints_on_isolated_engine(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_users_test.db"
    test_db_url = f"sqlite:///{db_file}"
    backend_dir = Path(__file__).resolve().parents[1]

    monkeypatch.setenv("ALEMBIC_DATABASE_URL", test_db_url)
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(test_db_url)
    inspector = inspect(engine)
    assert {"users", "refresh_tokens"}.issubset(set(inspector.get_table_names()))

    column_names = {col["name"] for col in inspector.get_columns("users")}
    assert column_names == {
        "id",
        "full_name",
        "email",
        "phone_number",
        "hashed_password",
        "role",
        "is_active",
        "is_verified",
        "token_version",
        "created_at",
        "updated_at",
    }

    indexes = {idx["name"]: idx for idx in inspector.get_indexes("users")}
    assert "ix_users_email" in indexes
    assert indexes["ix_users_email"]["unique"]

    SessionLocal = sessionmaker(bind=engine, class_=Session)
    with SessionLocal() as db:
        user = User(
            full_name="  Citizen One ",
            email="Citizen.One@Example.com",
            hashed_password=SAMPLE_ARGON2_HASH,
            role=UserRole.CITIZEN,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        assert isinstance(user.id, uuid.UUID)
        assert user.email == "citizen.one@example.com"
        assert user.is_active is True
        assert user.is_verified is False
        assert user.token_version == 1
        assert user.created_at is not None

        projected = UserRead.model_validate(user).model_dump()
        assert "hashed_password" not in projected

        duplicate = User(
            full_name="Duplicate Email",
            email="citizen.one@example.com",
            hashed_password=SAMPLE_ARGON2_HASH,
        )
        db.add(duplicate)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    engine.dispose()

    command.downgrade(alembic_cfg, "base")
    engine_after_downgrade = create_engine(test_db_url)
    tables_after = set(inspect(engine_after_downgrade).get_table_names())
    assert "users" not in tables_after
    assert "refresh_tokens" not in tables_after
    engine_after_downgrade.dispose()


def test_register_endpoint_argon2_hashing_cookies_and_duplicate_email(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]

    with TestClient(app) as client:
        for forbidden_role in ("ADMIN", "OFFICER"):
            forbidden_resp = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Privilege Escalation",
                    "email": f"attacker.{forbidden_role.lower()}@example.com",
                    "password": "StrongPassword123!",
                    "role": forbidden_role,
                },
            )
            assert forbidden_resp.status_code == 422

        reg_resp = client.post(
            "/api/auth/register",
            json={
                "full_name": "Maya Sharma",
                "email": "Maya.Sharma@Example.com",
                "password": "StrongPassword123!",
                "role": "CITIZEN",
            },
        )
        assert reg_resp.status_code == 201
        body = reg_resp.json()
        assert body["user"]["email"] == "maya.sharma@example.com"
        assert body["user"]["role"] == "CITIZEN"
        assert body["redirect_to"] == "/citizen"
        assert "hashed_password" not in body["user"]
        assert body["csrf_token"]

        set_cookie_headers = reg_resp.headers.get_list("set-cookie")
        access_cookie_header = next(h for h in set_cookie_headers if h.startswith("access_token="))
        refresh_cookie_header = next(h for h in set_cookie_headers if h.startswith("refresh_token="))
        csrf_cookie_header = next(h for h in set_cookie_headers if h.startswith("csrf_token="))
        assert "HttpOnly" in access_cookie_header
        assert "HttpOnly" in refresh_cookie_header
        assert "Secure" in access_cookie_header
        assert "SameSite=lax" in access_cookie_header
        assert "HttpOnly" not in csrf_cookie_header

        dup_resp = client.post(
            "/api/auth/register",
            json={
                "full_name": "Duplicate Maya",
                "email": "maya.sharma@example.com",
                "password": "StrongPassword123!",
                "role": "CITIZEN",
            },
        )
        assert dup_resp.status_code == 409

    with SessionFactory() as db:
        saved = db.scalar(select(User).where(User.email == "maya.sharma@example.com"))
        assert saved is not None
        assert saved.hashed_password.startswith("$argon2id$")
        assert saved.hashed_password != "StrongPassword123!"
