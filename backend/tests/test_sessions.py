from datetime import timedelta
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_token_sha256,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole


def test_valid_session_returns_safe_profile_on_api_auth_me(auth_app_env) -> None:
    app = auth_app_env["app"]

    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        assert client.cookies.get("access_token")
        assert client.cookies.get("refresh_token")
        assert client.cookies.get("csrf_token")

        me_resp = client.get("/api/auth/me")
        assert me_resp.status_code == 200
        data = me_resp.json()
        assert data["user"]["email"] == "citizen.a@example.com"
        assert data["user"]["role"] == "CITIZEN"
        assert data["redirect_to"] == "/citizen"
        assert "hashed_password" not in data["user"]
        assert client.get("/api/v1/dashboards/citizen").status_code == 200


def test_expired_access_and_refresh_tokens_are_rejected(auth_app_env) -> None:
    app = auth_app_env["app"]
    settings = auth_app_env["settings"]
    SessionFactory = auth_app_env["session_factory"]
    citizen = auth_app_env["users"]["citizen_a"]

    expired_access = create_access_token(
        user_id=citizen.id,
        role=citizen.role,
        token_version=citizen.token_version,
        settings=settings,
        expires_delta=timedelta(seconds=-10),
    )
    expired_refresh, r_jti, r_family, r_exp = create_refresh_token(
        user_id=citizen.id,
        role=citizen.role,
        token_version=citizen.token_version,
        settings=settings,
        expires_delta=timedelta(seconds=-10),
    )
    with SessionFactory() as db:
        db.add(
            RefreshToken(
                id=r_jti,
                user_id=citizen.id,
                family_id=r_family,
                token_hash=hash_token_sha256(expired_refresh),
                token_version=citizen.token_version,
                expires_at=r_exp,
            )
        )
        db.commit()

    with TestClient(app, base_url="https://testserver") as client:
        client.cookies.set("access_token", expired_access)
        client.cookies.set("refresh_token", expired_refresh)
        client.cookies.set("csrf_token", "csrf-val-1")

        me_resp = client.get("/api/auth/me")
        assert me_resp.status_code == 401
        assert "expired" in me_resp.json()["detail"].lower()
        assert client.get("/api/v1/dashboards/citizen").status_code == 401

        refresh_resp = client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-Token": "csrf-val-1"},
        )
        assert refresh_resp.status_code == 401
        assert "expired" in refresh_resp.json()["detail"].lower()


def test_revoked_and_nonexistent_user_tokens_are_rejected(auth_app_env) -> None:
    app = auth_app_env["app"]
    settings = auth_app_env["settings"]
    SessionFactory = auth_app_env["session_factory"]
    citizen = auth_app_env["users"]["citizen_a"]

    ghost_token = create_access_token(
        user_id=uuid.uuid4(),
        role=UserRole.CITIZEN,
        token_version=1,
        settings=settings,
    )

    with TestClient(app, base_url="https://testserver") as client:
        assert (
            client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {ghost_token}"},
            ).status_code
            == 401
        )

        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        csrf_token = login_resp.json()["csrf_token"]

        with SessionFactory() as db:
            db_user = db.get(User, citizen.id)
            db_user.token_version += 1
            db.commit()

        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/v1/dashboards/citizen").status_code == 401
        assert (
            client.post(
                "/api/auth/refresh",
                headers={"X-CSRF-Token": csrf_token},
            ).status_code
            == 401
        )


def test_inactive_account_blocked_on_me_protected_apis_and_refresh(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]
    officer = auth_app_env["users"]["officer"]

    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "officer@agency.gov", "password": "OfficerPass123!"},
        )
        assert login_resp.status_code == 200
        csrf_token = login_resp.json()["csrf_token"]

        with SessionFactory() as db:
            db_user = db.get(User, officer.id)
            db_user.is_active = False
            db.commit()

        assert client.get("/api/auth/me").status_code == 403
        assert client.get("/api/v1/dashboards/officer").status_code == 403
        assert (
            client.post(
                "/api/auth/refresh",
                headers={"X-CSRF-Token": csrf_token},
            ).status_code
            == 403
        )


def test_logout_csrf_protection_revokes_all_tokens_and_clears_cookies(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]
    citizen = auth_app_env["users"]["citizen_a"]

    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        csrf_token = login_resp.json()["csrf_token"]
        captured_access = client.cookies.get("access_token")
        captured_refresh = client.cookies.get("refresh_token")

        # Missing or mismatched CSRF blocked (403)
        assert client.post("/api/auth/logout").status_code == 403
        assert (
            client.post(
                "/api/auth/logout",
                headers={"X-CSRF-Token": "forged-csrf"},
            ).status_code
            == 403
        )

        logout_resp = client.post(
            "/api/auth/logout",
            headers={"X-CSRF-Token": csrf_token, "Origin": "http://127.0.0.1:5173"},
        )
        assert logout_resp.status_code == 200
        assert logout_resp.json()["detail"] == "Logged out successfully"

        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/v1/dashboards/citizen").status_code == 401

        client.cookies.set("access_token", captured_access)
        assert client.get("/api/auth/me").status_code == 401

        client.cookies.clear()
        client.cookies.set("refresh_token", captured_refresh)
        client.cookies.set("csrf_token", csrf_token)
        assert (
            client.post(
                "/api/auth/refresh",
                headers={"X-CSRF-Token": csrf_token},
            ).status_code
            == 401
        )

    with SessionFactory() as db:
        db_user = db.get(User, citizen.id)
        assert db_user.token_version == 2
        tokens = db.scalars(select(RefreshToken).where(RefreshToken.user_id == citizen.id)).all()
        assert len(tokens) == 1
        assert tokens[0].is_revoked is True


def test_refresh_token_rotation_and_reuse_detection_revokes_entire_family(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]
    citizen = auth_app_env["users"]["citizen_a"]

    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        initial_csrf = login_resp.json()["csrf_token"]
        initial_refresh = client.cookies.get("refresh_token")

        rot_resp = client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-Token": initial_csrf},
        )
        assert rot_resp.status_code == 200
        rotated_csrf = rot_resp.json()["csrf_token"]
        rotated_access = client.cookies.get("access_token")
        rotated_refresh = client.cookies.get("refresh_token")
        assert rotated_refresh and rotated_refresh != initial_refresh
        assert client.get("/api/auth/me").status_code == 200

        # Replay already-rotated refresh token -> REUSE DETECTED
        client.cookies.clear()
        client.cookies.set("refresh_token", initial_refresh)
        client.cookies.set("csrf_token", rotated_csrf)
        reuse_resp = client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-Token": rotated_csrf},
        )
        assert reuse_resp.status_code == 401
        assert "reuse detected" in reuse_resp.json()["detail"].lower()

        # Rotated access & refresh tokens are now revoked across the entire family
        client.cookies.clear()
        client.cookies.set("access_token", rotated_access)
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/v1/dashboards/citizen").status_code == 401

        client.cookies.clear()
        client.cookies.set("refresh_token", rotated_refresh)
        client.cookies.set("csrf_token", rotated_csrf)
        assert (
            client.post(
                "/api/auth/refresh",
                headers={"X-CSRF-Token": rotated_csrf},
            ).status_code
            == 401
        )

    with SessionFactory() as db:
        db_user = db.get(User, citizen.id)
        assert db_user.token_version == 2
        all_family_tokens = db.scalars(
            select(RefreshToken).where(RefreshToken.user_id == citizen.id)
        ).all()
        assert len(all_family_tokens) == 2
        assert all(tok.is_revoked for tok in all_family_tokens)
        replaced_row = next(tok for tok in all_family_tokens if tok.replaced_by_jti is not None)
        assert isinstance(replaced_row.replaced_by_jti, uuid.UUID)
