from datetime import datetime, timedelta, timezone
import uuid

from fastapi import Depends
from fastapi.testclient import TestClient
import jwt
from pydantic import ValidationError
import pytest

from app.core.config import Settings
from app.core.permissions import get_current_user, require_role
from app.core.security import (
    TokenValidationError,
    create_access_token,
    decode_and_validate_access_token,
)
from app.models.user import User, UserRole
from tests.conftest import TEST_JWT_SECRET, build_test_settings


def test_jwt_secret_validation_never_uses_hardcoded_or_weak_secret() -> None:
    unset_settings = Settings(_env_file=None)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY is not configured"):
        unset_settings.require_jwt_secret()

    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key="too-short-secret")

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            jwt_secret_key="replace-with-generated-64-char-hex-secret-min-32-chars",
        )


def test_access_token_contains_all_required_security_claims() -> None:
    settings = build_test_settings()
    uid = uuid.uuid4()
    token = create_access_token(
        user_id=uid,
        role=UserRole.OFFICER,
        token_version=3,
        settings=settings,
    )

    raw_claims = jwt.decode(
        token,
        TEST_JWT_SECRET,
        algorithms=["HS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
    )
    assert raw_claims["sub"] == str(uid)
    assert raw_claims["role"] == "OFFICER"
    assert raw_claims["iss"] == "disaster-rescue-api"
    assert raw_claims["aud"] == "disaster-rescue-clients"
    assert raw_claims["token_version"] == 3
    assert raw_claims["token_type"] == "access"
    assert isinstance(raw_claims["iat"], int)
    assert isinstance(raw_claims["exp"], int)
    assert raw_claims["exp"] > raw_claims["iat"]
    assert uuid.UUID(raw_claims["jti"])

    verified = decode_and_validate_access_token(token, settings)
    assert verified.user_id == uid
    assert verified.role == UserRole.OFFICER
    assert verified.token_version == 3


def test_valid_bearer_token_authenticates_protected_route(auth_app_env) -> None:
    app = auth_app_env["app"]
    settings = auth_app_env["settings"]
    citizen = auth_app_env["users"]["citizen_a"]
    admin = auth_app_env["users"]["admin"]

    @app.get("/_test/protected")
    def protected_route(current_user: User = Depends(get_current_user)):
        return {"email": current_user.email, "role": current_user.role.value}

    @app.get("/_test/admin-only")
    def admin_only_route(current_user: User = Depends(require_role(UserRole.ADMIN))):
        return {"admin_email": current_user.email}

    citizen_token = create_access_token(
        user_id=citizen.id,
        role=citizen.role,
        token_version=citizen.token_version,
        settings=settings,
    )
    admin_token = create_access_token(
        user_id=admin.id,
        role=admin.role,
        token_version=admin.token_version,
        settings=settings,
    )

    with TestClient(app) as client:
        res = client.get("/_test/protected", headers={"Authorization": f"Bearer {citizen_token}"})
        assert res.status_code == 200
        assert res.json()["email"] == "citizen.a@example.com"

        assert (
            client.get("/_test/admin-only", headers={"Authorization": f"Bearer {citizen_token}"}).status_code
            == 403
        )
        assert (
            client.get("/_test/admin-only", headers={"Authorization": f"Bearer {admin_token}"}).status_code
            == 200
        )
        assert client.get("/").status_code == 200


def test_rejects_missing_malformed_expired_and_tampered_tokens(auth_app_env) -> None:
    app = auth_app_env["app"]
    settings = auth_app_env["settings"]
    citizen = auth_app_env["users"]["citizen_a"]

    @app.get("/_test/protected")
    def protected_route(current_user: User = Depends(get_current_user)):
        return {"email": current_user.email}

    with TestClient(app) as client:
        assert client.get("/_test/protected").status_code == 401

        for bad_header in ("Basic dXNlcjpwYXNz", "Bearer", "Bearer not-a-valid-jwt"):
            assert client.get("/_test/protected", headers={"Authorization": bad_header}).status_code == 401

        wrong_secret_token = jwt.encode(
            {
                "sub": str(citizen.id),
                "role": citizen.role.value,
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
                "iss": settings.jwt_issuer,
                "aud": settings.jwt_audience,
                "jti": str(uuid.uuid4()),
                "token_version": citizen.token_version,
                "token_type": "access",
            },
            "a" * 64,
            algorithm="HS256",
        )
        assert (
            client.get(
                "/_test/protected",
                headers={"Authorization": f"Bearer {wrong_secret_token}"},
            ).status_code
            == 401
        )

        alg_none_token = jwt.encode(
            {
                "sub": str(citizen.id),
                "role": citizen.role.value,
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
                "iss": settings.jwt_issuer,
                "aud": settings.jwt_audience,
                "jti": str(uuid.uuid4()),
                "token_version": citizen.token_version,
                "token_type": "access",
            },
            None,
            algorithm="none",
        )
        assert (
            client.get(
                "/_test/protected",
                headers={"Authorization": f"Bearer {alg_none_token}"},
            ).status_code
            == 401
        )

        expired_token = create_access_token(
            user_id=citizen.id,
            role=citizen.role,
            token_version=citizen.token_version,
            settings=settings,
            expires_delta=timedelta(seconds=-5),
        )
        expired_resp = client.get(
            "/_test/protected",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired_resp.status_code == 401
        assert "expired" in expired_resp.json()["detail"].lower()


def test_rejects_wrong_issuer_audience_or_missing_claims() -> None:
    settings = build_test_settings()
    now = datetime.now(timezone.utc)
    base_claims = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.CITIZEN.value,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": str(uuid.uuid4()),
        "token_version": 1,
        "token_type": "access",
    }

    wrong_iss = jwt.encode({**base_claims, "iss": "rogue-issuer"}, TEST_JWT_SECRET, algorithm="HS256")
    with pytest.raises(TokenValidationError, match="issuer"):
        decode_and_validate_access_token(wrong_iss, settings)

    wrong_aud = jwt.encode({**base_claims, "aud": "wrong-audience"}, TEST_JWT_SECRET, algorithm="HS256")
    with pytest.raises(TokenValidationError, match="audience"):
        decode_and_validate_access_token(wrong_aud, settings)

    missing_jti_claims = dict(base_claims)
    del missing_jti_claims["jti"]
    missing_jti = jwt.encode(missing_jti_claims, TEST_JWT_SECRET, algorithm="HS256")
    with pytest.raises(TokenValidationError):
        decode_and_validate_access_token(missing_jti, settings)
