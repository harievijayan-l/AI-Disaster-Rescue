from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.user import User


def test_login_failures_and_cookie_issuance(auth_app_env) -> None:
    app = auth_app_env["app"]

    with TestClient(app, base_url="https://testserver") as client:
        # Unknown email -> 401
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "unknown@example.com", "password": "SomePassword123!"},
            ).status_code
            == 401
        )

        # Wrong password -> 401
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "citizen.a@example.com", "password": "WrongPassword!"},
            ).status_code
            == 401
        )

        # Inactive account -> 403
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "suspended@example.com", "password": "SuspendedPass123!"},
            ).status_code
            == 403
        )

        # Valid login -> sets access_token, refresh_token, csrf_token cookies
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        payload = login_resp.json()
        assert payload["user"]["email"] == "citizen.a@example.com"
        assert payload["user"]["role"] == "CITIZEN"
        assert payload["redirect_to"] == "/citizen"
        assert payload["csrf_token"]
        assert client.cookies.get("access_token")
        assert client.cookies.get("refresh_token")
        assert client.cookies.get("csrf_token")


def test_admin_user_role_and_status_management_requires_csrf(auth_app_env) -> None:
    app = auth_app_env["app"]
    SessionFactory = auth_app_env["session_factory"]

    with SessionFactory() as db:
        citizen = db.scalar(select(User).where(User.email == "citizen.a@example.com"))
        citizen_id = str(citizen.id)

    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "admin@agency.gov", "password": "AdminPass123!"},
        )
        assert login_resp.status_code == 200
        csrf_token = login_resp.json()["csrf_token"]

        users_resp = client.get("/api/v1/users")
        assert users_resp.status_code == 200
        assert len(users_resp.json()) == 7

        # Missing CSRF blocked (403)
        assert (
            client.patch(
                f"/api/v1/users/{citizen_id}/role",
                json={"role": "OFFICER"},
            ).status_code
            == 403
        )

        # Valid CSRF updates role
        role_resp = client.patch(
            f"/api/v1/users/{citizen_id}/role",
            headers={"X-CSRF-Token": csrf_token},
            json={"role": "OFFICER"},
        )
        assert role_resp.status_code == 200
        assert role_resp.json()["role"] == "OFFICER"

        # Valid CSRF suspends user
        status_resp = client.patch(
            f"/api/v1/users/{citizen_id}/status",
            headers={"X-CSRF-Token": csrf_token},
            json={"is_active": False},
        )
        assert status_resp.status_code == 200
        assert status_resp.json()["is_active"] is False
