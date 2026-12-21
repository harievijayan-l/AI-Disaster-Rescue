"""Master Prompt 3 integration, WebSocket, offline-sim, analytics, security & full E2E acceptance tests."""

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import pytest

from app.core.security import create_access_token
from app.core.security_headers import auth_rate_limiter
from app.models import UserRole


def _token(auth_app_env, user_key: str) -> str:
    user = auth_app_env["users"][user_key]
    return create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=auth_app_env["settings"],
    )


def _headers(auth_app_env, user_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(auth_app_env, user_key)}"}


def test_websocket_auth_and_security_headers(auth_app_env) -> None:
    app = auth_app_env["app"]
    with TestClient(app) as client:
        # Security response headers attached
        resp = client.get("/")
        assert resp.status_code == 200
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

        # Unauthenticated WS rejected (1008)
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/notifications/ws"):
                pass

        # Malformed WS token rejected (1008)
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/notifications/ws?token=bad.token.here"):
                pass

        # Valid WS token connects and replies to ping
        tok = _token(auth_app_env, "officer")
        with client.websocket_connect(f"/api/v1/notifications/ws?token={tok}") as ws:
            hello = ws.receive_json()
            assert hello["event"] == "connected"
            assert hello["role"] == "OFFICER"
            ws.send_text("ping")
            assert ws.receive_json() == {"event": "pong"}


def test_offline_simulation_persistence_and_deduplication(auth_app_env) -> None:
    app = auth_app_env["app"]
    cit_hdr = _headers(auth_app_env, "citizen_a")
    cit_b_hdr = _headers(auth_app_env, "citizen_b")
    off_hdr = _headers(auth_app_env, "officer")

    with TestClient(app) as client:
        assert client.get("/api/v1/offline-sim/messages").status_code == 401

        payload = {
            "client_message_id": "OFF-TEST-UNIQUE-001",
            "message_type": "SOS_STATUS",
            "subject": "Bridge Road Blocked",
            "body": "Floodwater rose 2 feet near north bridge.",
            "retry_count": 2,
        }
        first = client.post("/api/v1/offline-sim/sync", headers=cit_hdr, json=payload)
        assert first.status_code == 201
        data = first.json()
        assert data["status"] == "DELIVERED"
        assert data["duplicate"] is False
        assert data["simulation_mode"] is True
        assert data["delivered_at"] is not None

        # Duplicate replay returns duplicate=True and does not insert a second row
        second = client.post("/api/v1/offline-sim/sync", headers=cit_hdr, json=payload)
        assert second.status_code == 201
        assert second.json()["duplicate"] is True
        assert second.json()["id"] == data["id"]

        # Citizen B cannot see Citizen A's synced message
        assert client.get("/api/v1/offline-sim/messages", headers=cit_b_hdr).json() == []
        # Officer can view all synced messages
        assert len(client.get("/api/v1/offline-sim/messages", headers=off_hdr).json()) == 1


def test_auth_rate_limiter_triggers_429(auth_app_env) -> None:
    auth_rate_limiter.reset()
    original_limit = auth_app_env["settings"].rate_limit_auth_per_minute
    auth_app_env["settings"].rate_limit_auth_per_minute = 2
    try:
        with TestClient(auth_app_env["app"]) as client:
            for _ in range(2):
                r = client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "WrongPassword123!"},
                )
                assert r.status_code == 401
            blocked = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "WrongPassword123!"},
            )
            assert blocked.status_code == 429
            assert "Retry-After" in blocked.headers
    finally:
        auth_app_env["settings"].rate_limit_auth_per_minute = original_limit
        auth_rate_limiter.reset()


def test_full_module10_end_to_end_acceptance_workflow(auth_app_env) -> None:
    """
    Citizen Register -> Login -> Submit SOS -> DB Storage -> AI Priority
    -> Officer GIS Map -> Team Recommendation -> Officer Approval
    -> Team Notification -> Team Acceptance -> Progress -> Completion
    -> Citizen Notification -> Analytics Update & Safe CSV Export.
    """
    app = auth_app_env["app"]
    users = auth_app_env["users"]
    officer_hdr = _headers(auth_app_env, "officer")
    rescue_a_hdr = _headers(auth_app_env, "rescue_a")
    auth_rate_limiter.reset()

    with TestClient(app, base_url="https://testserver") as client:
        # 1. Citizen registration + login
        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "E2E Citizen",
                "email": "e2e.citizen@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 201
        login = client.post(
            "/api/auth/login",
            json={"email": "e2e.citizen@example.com", "password": "StrongPassword123!"},
        )
        assert login.status_code == 200
        cit_csrf = login.json()["csrf_token"]
        cit_hdr = {"X-CSRF-Token": cit_csrf}

        # 2. Officer registers an available water rescue team
        team_resp = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-E2E-01",
                "name": "E2E Water Rescue Unit",
                "specialization": "WATER_RESCUE",
                "leader_id": str(users["rescue_a"].id),
                "capacity": 8,
                "active_members_count": 6,
                "skills": ["water", "medical"],
                "equipment": ["zodiac boat", "oxygen"],
                "current_latitude": 19.08,
                "current_longitude": 72.88,
            },
        )
        assert team_resp.status_code == 201
        team_id = team_resp.json()["id"]

        # 3. Citizen submits SOS -> DB + AI Priority
        sos_resp = client.post(
            "/api/v1/sos",
            headers=cit_hdr,
            json={
                "emergency_type": "Flood Rescue",
                "description": "3 people trapped inside flooded ground floor needing oxygen.",
                "people_count": 3,
                "reported_urgency": "CRITICAL",
                "medical_assistance_needed": True,
                "trapped_indoors": True,
                "contact_phone": "+1-555-777-8888",
                "location": {
                    "name": "E2E Sector 7",
                    "city": "Metroville",
                    "state_province": "CA",
                    "country_code": "US",
                    "latitude": 19.076,
                    "longitude": 72.877,
                },
            },
        )
        assert sos_resp.status_code == 201
        sos_id = sos_resp.json()["id"]

        # 4. Priority recommendation exists
        prio = client.get(f"/api/priority/{sos_id}", headers=officer_hdr)
        assert prio.status_code == 200
        assert prio.json()["priority_category"] in ("CRITICAL", "HIGH")

        # 5. Officer views SOS on GIS map (no PII leaked)
        gis = client.get("/api/v1/map/data", headers=officer_hdr)
        assert gis.status_code == 200
        assert any(m["id"] == sos_id for m in gis.json()["sos_requests"])
        assert "e2e.citizen@example.com" not in gis.text
        assert "+1-555-777-8888" not in gis.text

        # 6. Team recommendation ranks TEAM-E2E-01 first without auto-assigning
        rec = client.get(f"/api/v1/assignments/recommendations/{sos_id}", headers=officer_hdr)
        assert rec.status_code == 200
        assert rec.json()["recommendations"][0]["team_code"] == "TEAM-E2E-01"
        assert rec.json()["requires_officer_approval"] is True

        # 7. Officer approves & dispatches
        disp = client.post(
            "/api/v1/assignments",
            headers=officer_hdr,
            json={"sos_request_id": sos_id, "rescue_team_id": team_id},
        )
        assert disp.status_code == 201
        assign_id = disp.json()["id"]

        # 8. Rescue team received notification
        rescue_notifs = client.get("/api/v1/notifications", headers=rescue_a_hdr).json()
        assert any(n["rescue_assignment_id"] == assign_id for n in rescue_notifs)

        # 9. Rescue team accepts -> in progress -> completes
        assert client.post(f"/api/v1/assignments/{assign_id}/accept", headers=rescue_a_hdr).status_code == 200
        assert (
            client.patch(
                f"/api/v1/assignments/{assign_id}/progress",
                headers=rescue_a_hdr,
                json={"status": "IN_PROGRESS", "people_rescued": 1, "notes": "Entering site"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/assignments/{assign_id}/complete",
                headers=rescue_a_hdr,
                json={"status": "COMPLETED", "people_rescued": 3, "completion_notes": "All 3 rescued"},
            ).status_code
            == 200
        )

        # 10. Citizen receives completion notification
        cit_notifs = client.get("/api/v1/notifications", headers=cit_hdr).json()
        assert any(n["notification_type"] == "RESCUE_COMPLETED" for n in cit_notifs)
        unread = client.get("/api/v1/notifications/unread-count", headers=cit_hdr).json()
        assert unread["unread_count"] >= 1

        # 11. Analytics dashboard reflects real DB records + blocks unauthenticated (401) & citizen (403)
        with TestClient(app) as anon_client:
            assert anon_client.get("/api/v1/analytics/summary").status_code == 401
        assert client.get("/api/v1/analytics/summary", headers=cit_hdr).status_code == 403
        assert client.get("/api/v1/analytics/summary", headers=rescue_a_hdr).status_code == 403

        analytics = client.get("/api/v1/analytics/summary", headers=officer_hdr).json()
        assert analytics["kpis"]["total_sos_requests"] == 1
        assert analytics["kpis"]["completed_rescue_operations"] == 1
        assert analytics["kpis"]["available_rescue_teams"] == 1
        assert len(analytics["charts"]["priority_distribution"]) == 4

        csv_resp = client.get("/api/v1/analytics/export.csv", headers=officer_hdr)
        assert csv_resp.status_code == 200
        assert "request_code,emergency_type,priority_category" in csv_resp.text
        assert "e2e.citizen@example.com" not in csv_resp.text
        assert "+1-555-777-8888" not in csv_resp.text
