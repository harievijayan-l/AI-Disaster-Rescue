import uuid

from fastapi import Depends, Request
from fastapi.testclient import TestClient
import pytest

from app.core.permissions import (
    Permission,
    ROLE_PERMISSIONS,
    get_permissions_for_role,
    has_permission,
    require_owner_or_roles,
    require_permission,
    require_role,
    verify_mission_assignment,
    verify_resource_ownership,
)
from app.core.security import create_access_token
from app.models.user import User, UserRole

SAMPLE_ARGON2_HASH = "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHR2YWx1ZQ$hashdigestvalue123456"

EXPECTED_ROLE_PERMISSIONS: dict[UserRole, set[Permission]] = {
    UserRole.ADMIN: set(Permission),
    UserRole.OFFICER: {
        Permission.DISASTER_REPORTS_VIEW_ALL,
        Permission.DISASTER_REPORTS_VERIFY,
        Permission.RESCUE_OPS_MANAGE,
        Permission.RESCUE_TEAMS_ASSIGN,
    },
    UserRole.RESCUE_MEMBER: {
        Permission.MISSIONS_VIEW_ASSIGNED,
        Permission.MISSIONS_UPDATE_PROGRESS,
        Permission.MISSIONS_SUBMIT_COMPLETION,
    },
    UserRole.CITIZEN: {
        Permission.DISASTER_REPORTS_CREATE,
        Permission.DISASTER_REPORTS_VIEW_OWN,
        Permission.REQUESTS_TRACK_OWN,
    },
}


@pytest.fixture
def rbac_env(auth_app_env):
    app = auth_app_env["app"]
    settings = auth_app_env["settings"]
    users = auth_app_env["users"]

    tokens = {
        key: create_access_token(
            user_id=user.id,
            role=user.role,
            token_version=user.token_version,
            settings=settings,
        )
        for key, user in users.items()
    }

    citizen_reports = {
        "rep-a": users["citizen_a"].id,
        "rep-b": users["citizen_b"].id,
    }
    mission_assignments = {
        "mis-a": {users["rescue_a"].id},
        "mis-b": {users["rescue_b"].id},
    }

    def resolve_report_owner(request: Request, **_kwargs) -> uuid.UUID | None:
        return citizen_reports.get(request.path_params.get("report_id"))

    for perm in Permission:
        route_path = f"/_rbac/perm/{perm.name.lower()}"

        def _make_handler(p: Permission):
            def _handler(user: User = Depends(require_permission(p))):
                return {"permission": p.value, "role": user.role.value}

            return _handler

        app.get(route_path)(_make_handler(perm))

    for r in UserRole:
        role_path = f"/_rbac/role/{r.value.lower()}"

        def _make_role_handler(expected_role: UserRole):
            def _handler(user: User = Depends(require_role(expected_role))):
                return {"expected": expected_role.value, "actual": user.role.value}

            return _handler

        app.get(role_path)(_make_role_handler(r))

    @app.get("/_rbac/role/command-staff")
    def command_staff_route(
        user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICER)),
    ):
        return {"staff_role": user.role.value}

    @app.get("/_rbac/perm-combo/all")
    def perm_all_route(
        user: User = Depends(
            require_permission(
                Permission.DISASTER_REPORTS_VIEW_ALL,
                Permission.USERS_MANAGE,
                require_all=True,
            )
        ),
    ):
        return {"role": user.role.value}

    @app.get("/_rbac/perm-combo/any")
    def perm_any_route(
        user: User = Depends(
            require_permission(
                Permission.DISASTER_REPORTS_VIEW_ALL,
                Permission.MISSIONS_VIEW_ASSIGNED,
                require_all=False,
            )
        ),
    ):
        return {"role": user.role.value}

    @app.post("/_rbac/users/assign-role")
    def assign_staff_role(
        _payload: dict,
        user: User = Depends(require_permission(Permission.STAFF_ROLES_ASSIGN)),
    ):
        return {"assigned_by": str(user.id), "role": user.role.value}

    @app.get("/_rbac/reports/{report_id}")
    def read_report(
        report_id: str,
        current_user: User = Depends(
            require_owner_or_roles(resolve_report_owner, UserRole.OFFICER, UserRole.ADMIN)
        ),
    ):
        return {"report_id": report_id, "viewer_role": current_user.role.value}

    @app.get("/_rbac/citizen/requests/{report_id}")
    def track_own_request(
        report_id: str,
        current_user: User = Depends(require_permission(Permission.REQUESTS_TRACK_OWN)),
    ):
        owner_id = citizen_reports.get(report_id)
        if owner_id is None:
            return {"missing": True}
        verify_resource_ownership(current_user, owner_id)
        return {"report_id": report_id, "owner_id": str(owner_id)}

    @app.patch("/_rbac/missions/{mission_id}/progress")
    def update_mission_progress(
        mission_id: str,
        current_user: User = Depends(require_permission(Permission.MISSIONS_UPDATE_PROGRESS)),
    ):
        assigned = mission_assignments.get(mission_id, set())
        verify_mission_assignment(current_user, assigned)
        return {"mission_id": mission_id, "updated_by": str(current_user.id)}

    with TestClient(app) as client:
        yield {"client": client, "users": users, "tokens": tokens}


def test_deny_by_default_and_invalid_dependency_configurations() -> None:
    with pytest.raises(ValueError, match="at least one allowed UserRole"):
        require_role()

    with pytest.raises(ValueError, match="at least one Permission"):
        require_permission()

    assert get_permissions_for_role("UNREGISTERED_ROLE") == frozenset()  # type: ignore[arg-type]

    inactive_admin = User(
        full_name="Disabled Admin",
        email="disabled.admin@rescue.org",
        hashed_password=SAMPLE_ARGON2_HASH,
        role=UserRole.ADMIN,
        is_active=False,
        token_version=1,
    )
    assert has_permission(inactive_admin, Permission.USERS_MANAGE) is False
    assert set(ROLE_PERMISSIONS.keys()) == set(UserRole)


@pytest.mark.parametrize(
    ("user_key", "role"),
    [
        ("admin", UserRole.ADMIN),
        ("officer", UserRole.OFFICER),
        ("rescue_a", UserRole.RESCUE_MEMBER),
        ("citizen_a", UserRole.CITIZEN),
    ],
)
@pytest.mark.parametrize("permission", list(Permission))
def test_every_role_and_permission_combination(
    rbac_env,
    user_key: str,
    role: UserRole,
    permission: Permission,
) -> None:
    client = rbac_env["client"]
    token = rbac_env["tokens"][user_key]
    url = f"/_rbac/perm/{permission.name.lower()}"

    assert client.get(url).status_code == 401

    resp = client.get(url, headers={"Authorization": f"Bearer {token}"})
    if permission in EXPECTED_ROLE_PERMISSIONS[role]:
        assert resp.status_code == 200
        assert resp.json()["permission"] == permission.value
    else:
        assert resp.status_code == 403


@pytest.mark.parametrize(
    ("user_key", "actual_role"),
    [
        ("admin", UserRole.ADMIN),
        ("officer", UserRole.OFFICER),
        ("rescue_a", UserRole.RESCUE_MEMBER),
        ("citizen_a", UserRole.CITIZEN),
    ],
)
@pytest.mark.parametrize("required_role", list(UserRole))
def test_every_require_role_combination(
    rbac_env,
    user_key: str,
    actual_role: UserRole,
    required_role: UserRole,
) -> None:
    client = rbac_env["client"]
    token = rbac_env["tokens"][user_key]
    url = f"/_rbac/role/{required_role.value.lower()}"

    assert client.get(url).status_code == 401

    resp = client.get(url, headers={"Authorization": f"Bearer {token}"})
    if actual_role == required_role:
        assert resp.status_code == 200
    else:
        assert resp.status_code == 403


@pytest.mark.parametrize(
    ("user_key", "expected_role", "allowed_dashboard"),
    [
        ("admin", "ADMIN", "admin"),
        ("officer", "OFFICER", "officer"),
        ("rescue_a", "RESCUE_MEMBER", "rescue"),
        ("citizen_a", "CITIZEN", "citizen"),
    ],
)
def test_all_four_backend_dashboards_enforce_role_access(
    rbac_env,
    user_key: str,
    expected_role: str,
    allowed_dashboard: str,
) -> None:
    client = rbac_env["client"]
    token = rbac_env["tokens"][user_key]
    dashboards = ("admin", "officer", "rescue", "citizen")

    for dash in dashboards:
        assert client.get(f"/api/v1/dashboards/{dash}").status_code == 401
        resp = client.get(
            f"/api/v1/dashboards/{dash}",
            headers={"Authorization": f"Bearer {token}"},
        )
        if dash == allowed_dashboard:
            assert resp.status_code == 200
            assert resp.json()["user"]["role"] == expected_role
        else:
            assert resp.status_code == 403


def test_multi_role_and_combo_permission_dependencies(rbac_env) -> None:
    client = rbac_env["client"]
    tokens = rbac_env["tokens"]

    assert (
        client.get(
            "/_rbac/role/command-staff",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/role/command-staff",
            headers={"Authorization": f"Bearer {tokens['officer']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/role/command-staff",
            headers={"Authorization": f"Bearer {tokens['rescue_a']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/_rbac/role/command-staff",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 403
    )

    assert (
        client.get(
            "/_rbac/perm-combo/all",
            headers={"Authorization": f"Bearer {tokens['officer']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/_rbac/perm-combo/all",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
        ).status_code
        == 200
    )

    assert (
        client.get(
            "/_rbac/perm-combo/any",
            headers={"Authorization": f"Bearer {tokens['officer']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/perm-combo/any",
            headers={"Authorization": f"Bearer {tokens['rescue_a']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/perm-combo/any",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 403
    )


def test_idor_ownership_and_mission_assignment_guards(rbac_env) -> None:
    client = rbac_env["client"]
    tokens = rbac_env["tokens"]

    assert (
        client.get(
            "/_rbac/reports/rep-a",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/reports/rep-b",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/_rbac/reports/nonexistent",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            "/_rbac/reports/rep-b",
            headers={"Authorization": f"Bearer {tokens['officer']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/reports/rep-a",
            headers={"Authorization": f"Bearer {tokens['rescue_a']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/_rbac/citizen/requests/rep-a",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/_rbac/citizen/requests/rep-b",
            headers={"Authorization": f"Bearer {tokens['citizen_a']}"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/_rbac/missions/mis-a/progress",
            headers={"Authorization": f"Bearer {tokens['rescue_a']}"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/_rbac/missions/mis-b/progress",
            headers={"Authorization": f"Bearer {tokens['rescue_a']}"},
        ).status_code
        == 403
    )


def test_never_trusts_spoofed_frontend_role_headers_or_payload(rbac_env) -> None:
    client = rbac_env["client"]
    tokens = rbac_env["tokens"]

    for user_key in ("citizen_a", "rescue_a", "officer"):
        resp = client.post(
            "/_rbac/users/assign-role?role=ADMIN",
            headers={
                "Authorization": f"Bearer {tokens[user_key]}",
                "X-User-Role": "ADMIN",
                "X-Role": "ADMIN",
            },
            json={"role": "ADMIN", "target_role": "OFFICER"},
        )
        assert resp.status_code == 403

    admin_resp = client.post(
        "/_rbac/users/assign-role",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json={"target_user_id": str(rbac_env["users"]["rescue_a"].id), "role": "OFFICER"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["role"] == "ADMIN"
