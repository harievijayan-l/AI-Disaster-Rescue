from fastapi.testclient import TestClient

from app.core.security import create_access_token


def _auth_headers(auth_app_env, user_key: str) -> dict[str, str]:
    user = auth_app_env["users"][user_key]
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=auth_app_env["settings"],
    )
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_requests_denied_across_all_operations_routes(auth_app_env) -> None:
    app = auth_app_env["app"]
    with TestClient(app) as client:
        assert client.get("/api/v1/locations").status_code == 401
        assert client.post("/api/v1/locations", json={}).status_code == 401
        assert client.get("/api/v1/disasters").status_code == 401
        assert client.post("/api/v1/disasters", json={}).status_code == 401
        assert client.get("/api/v1/sos").status_code == 401
        assert client.post("/api/v1/sos", json={}).status_code == 401
        assert client.get("/api/v1/rescue-teams").status_code == 401
        assert client.post("/api/v1/rescue-teams", json={}).status_code == 401
        assert client.get("/api/v1/assignments").status_code == 401
        assert client.post("/api/v1/assignments", json={}).status_code == 401
        assert client.get("/api/v1/notifications").status_code == 401


def test_end_to_end_disaster_sos_dispatch_mission_notifications_and_rbac(auth_app_env) -> None:
    app = auth_app_env["app"]
    users = auth_app_env["users"]

    citizen_a_hdr = _auth_headers(auth_app_env, "citizen_a")
    citizen_b_hdr = _auth_headers(auth_app_env, "citizen_b")
    officer_hdr = _auth_headers(auth_app_env, "officer")
    rescue_a_hdr = _auth_headers(auth_app_env, "rescue_a")
    rescue_b_hdr = _auth_headers(auth_app_env, "rescue_b")
    admin_hdr = _auth_headers(auth_app_env, "admin")

    with TestClient(app) as client:
        # 1. Citizen A reports a flood with inline location -> always starts REPORTED & unverified
        create_evt_resp = client.post(
            "/api/v1/disasters",
            headers=citizen_a_hdr,
            json={
                "title": "North Levee Breach",
                "description": "Levee overflow flooding low-lying residential blocks.",
                "disaster_type": "FLOOD",
                "severity": "HIGH",
                "affected_population_estimate": 400,
                "impact_radius_km": 3.2,
                "location": {
                    "name": "North Levee Crossing",
                    "city": "Sacramento",
                    "state_province": "California",
                    "country_code": "US",
                    "latitude": 38.581572,
                    "longitude": -121.4944,
                    "zone_code": "SAC-NOR-01",
                },
            },
        )
        assert create_evt_resp.status_code == 201
        event_data = create_evt_resp.json()
        event_id = event_data["id"]
        assert event_data["is_verified"] is False
        assert event_data["status"] == "REPORTED"
        assert event_data["reported_by_id"] == str(users["citizen_a"].id)
        assert len(event_data["status_history"]) == 1

        # Citizen B and Rescue A cannot access unverified citizen A report
        assert client.get(f"/api/v1/disasters/{event_id}", headers=citizen_b_hdr).status_code == 403
        assert client.get(f"/api/v1/disasters/{event_id}", headers=rescue_a_hdr).status_code == 403
        assert client.get("/api/v1/disasters", headers=citizen_b_hdr).json() == []

        # Citizen A & Rescue A cannot verify disasters
        assert (
            client.post(
                f"/api/v1/disasters/{event_id}/verify",
                headers=citizen_a_hdr,
                json={"is_verified": True},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/disasters/{event_id}/verify",
                headers=rescue_a_hdr,
                json={"is_verified": True},
            ).status_code
            == 403
        )

        # Officer verifies disaster -> becomes visible publicly & triggers notification
        verify_resp = client.post(
            f"/api/v1/disasters/{event_id}/verify",
            headers=officer_hdr,
            json={
                "is_verified": True,
                "severity": "CRITICAL",
                "status": "ACTIVE",
                "notes": "Confirmed via drone feed",
            },
        )
        assert verify_resp.status_code == 200
        verified_evt = verify_resp.json()
        assert verified_evt["is_verified"] is True
        assert verified_evt["severity"] == "CRITICAL"
        assert verified_evt["status"] == "ACTIVE"
        assert verified_evt["verified_by_id"] == str(users["officer"].id)
        assert len(verified_evt["status_history"]) == 2

        # Verified disaster is now searchable by Citizen B and Rescue A
        search_resp = client.get(
            "/api/v1/disasters?status=ACTIVE&city=Sacramento&q=Levee",
            headers=rescue_a_hdr,
        )
        assert search_resp.status_code == 200
        assert len(search_resp.json()) == 1

        # 2. Citizen A submits an SOS linked to the disaster; Rescue Member blocked from POST /sos
        sos_payload = {
            "disaster_event_id": event_id,
            "location_id": verified_evt["location_id"],
            "emergency_type": "Trapped Roof Evacuation",
            "description": "3 residents on second floor waiting for water extraction.",
            "people_count": 3,
            "urgency": "CRITICAL",
            "trapped_indoors": True,
            "medical_assistance_needed": True,
        }
        assert client.post("/api/v1/sos", headers=rescue_a_hdr, json=sos_payload).status_code == 403

        sos_resp = client.post("/api/v1/sos", headers=citizen_a_hdr, json=sos_payload)
        assert sos_resp.status_code == 201
        sos_data = sos_resp.json()
        sos_id = sos_data["id"]
        assert sos_data["requester_id"] == str(users["citizen_a"].id)
        assert 75 <= sos_data["priority_score"] <= 100
        assert sos_data["status"] == "PENDING"

        # IDOR: Citizen B & unassigned Rescue A cannot read or mutate Citizen A's SOS
        assert client.get(f"/api/v1/sos/{sos_id}", headers=citizen_b_hdr).status_code == 403
        assert client.get(f"/api/v1/sos/{sos_id}", headers=rescue_a_hdr).status_code == 403
        assert client.get("/api/v1/sos", headers=citizen_b_hdr).json() == []
        assert (
            client.patch(
                f"/api/v1/sos/{sos_id}/status",
                headers=citizen_b_hdr,
                json={"status": "CANCELLED"},
            ).status_code
            == 403
        )
        # Citizen A cannot self-escalate own SOS status beyond cancellation
        assert (
            client.patch(
                f"/api/v1/sos/{sos_id}/status",
                headers=citizen_a_hdr,
                json={"status": "DISPATCHED"},
            ).status_code
            == 403
        )

        # Citizen B creates and cancels own pending SOS cleanly
        b_sos = client.post(
            "/api/v1/sos",
            headers=citizen_b_hdr,
            json={
                "location_id": verified_evt["location_id"],
                "emergency_type": "False Alarm Check",
                "description": "Reported rising water near garage door.",
                "people_count": 1,
                "urgency": "LOW",
            },
        )
        assert b_sos.status_code == 201
        b_cancel = client.patch(
            f"/api/v1/sos/{b_sos.json()['id']}/status",
            headers=citizen_b_hdr,
            json={"status": "CANCELLED", "reason": "Water receded"},
        )
        assert b_cancel.status_code == 200
        assert b_cancel.json()["status"] == "CANCELLED"

        # 3. Officer registers Rescue Teams (rejecting Citizen as leader & citizen team creation)
        assert (
            client.post(
                "/api/v1/rescue-teams",
                headers=citizen_a_hdr,
                json={
                    "team_code": "TEAM-ROGUE",
                    "name": "Unauthorized Team",
                    "specialization": "WATER_RESCUE",
                },
            ).status_code
            == 403
        )
        assert client.get("/api/v1/rescue-teams", headers=citizen_a_hdr).status_code == 403
        assert (
            client.post(
                "/api/v1/rescue-teams",
                headers=officer_hdr,
                json={
                    "team_code": "TEAM-BAD-LEAD",
                    "name": "Invalid Leader Unit",
                    "specialization": "MEDICAL",
                    "leader_id": str(users["citizen_a"].id),
                },
            ).status_code
            == 400
        )

        team_a_resp = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-ALPHA",
                "name": "Swift Boat Alpha",
                "specialization": "WATER_RESCUE",
                "leader_id": str(users["rescue_a"].id),
                "base_location_id": verified_evt["location_id"],
                "capacity": 8,
                "active_members_count": 6,
            },
        )
        assert team_a_resp.status_code == 201
        team_a_id = team_a_resp.json()["id"]

        team_b_resp = client.post(
            "/api/v1/rescue-teams",
            headers=admin_hdr,
            json={
                "team_code": "TEAM-BRAVO",
                "name": "Rescue Bravo",
                "specialization": "SEARCH_AND_RESCUE",
                "leader_id": str(users["rescue_b"].id),
                "capacity": 5,
                "active_members_count": 4,
            },
        )
        assert team_b_resp.status_code == 201

        # 4. Officer dispatches Team Alpha to Citizen A's SOS
        assert (
            client.post(
                "/api/v1/assignments",
                headers=rescue_a_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": team_a_id},
            ).status_code
            == 403
        )

        dispatch_resp = client.post(
            "/api/v1/assignments",
            headers=officer_hdr,
            json={
                "sos_request_id": sos_id,
                "rescue_team_id": team_a_id,
                "priority_rank": 1,
                "instructions": "Approach from north slip",
            },
        )
        assert dispatch_resp.status_code == 201
        mission_data = dispatch_resp.json()
        mission_id = mission_data["id"]
        assert mission_data["status"] == "ASSIGNED"
        assert mission_data["sos_request"]["status"] == "DISPATCHED"
        assert mission_data["rescue_team"]["status"] == "DEPLOYED"

        # Duplicate team dispatch for same SOS rejected with 409
        assert (
            client.post(
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": team_a_id},
            ).status_code
            == 409
        )

        # Assigned Rescue A can now view the SOS & mission; Rescue B is blocked (horizontal IDOR)
        assert client.get(f"/api/v1/sos/{sos_id}", headers=rescue_a_hdr).status_code == 200
        assert client.get("/api/v1/assignments", headers=rescue_b_hdr).json() == []
        assert client.get(f"/api/v1/assignments/{mission_id}", headers=rescue_b_hdr).status_code == 403
        assert (
            client.patch(
                f"/api/v1/assignments/{mission_id}/progress",
                headers=rescue_b_hdr,
                json={"status": "ON_SITE"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/assignments/{mission_id}/complete",
                headers=rescue_b_hdr,
                json={"people_rescued": 3, "completion_notes": "Attempted hijack"},
            ).status_code
            == 403
        )

        # Live Officer & Rescue dashboard counts reflect real DB state
        officer_dash = client.get("/api/v1/dashboards/officer", headers=officer_hdr).json()
        assert officer_dash["disaster_reports_count"] == 1
        assert officer_dash["rescue_operations_count"] == 1

        rescue_dash = client.get("/api/v1/dashboards/rescue", headers=rescue_a_hdr).json()
        assert rescue_dash["assigned_missions_count"] == 1
        assert rescue_dash["completed_reports_count"] == 0

        citizen_dash = client.get("/api/v1/dashboards/citizen", headers=citizen_a_hdr).json()
        assert citizen_dash["own_reports_count"] == 1
        assert citizen_dash["own_requests_count"] == 1

        # 5. Rescue A progresses mission & submits completion report
        prog_resp = client.patch(
            f"/api/v1/assignments/{mission_id}/progress",
            headers=rescue_a_hdr,
            json={"status": "ON_SITE", "notes": "Reached levee rooftop"},
        )
        assert prog_resp.status_code == 200
        assert prog_resp.json()["arrived_at"] is not None
        assert prog_resp.json()["sos_request"]["status"] == "IN_PROGRESS"

        complete_resp = client.post(
            f"/api/v1/assignments/{mission_id}/complete",
            headers=rescue_a_hdr,
            json={
                "status": "COMPLETED",
                "people_rescued": 3,
                "completion_notes": "All 3 residents transported to Oakridge shelter.",
            },
        )
        assert complete_resp.status_code == 200
        completed = complete_resp.json()
        assert completed["status"] == "COMPLETED"
        assert completed["completed_at"] is not None
        assert completed["people_rescued"] == 3
        assert completed["sos_request"]["status"] == "RESCUED"
        assert completed["rescue_team"]["status"] == "AVAILABLE"

        # Rescue dashboard reflects completion
        rescue_dash_after = client.get("/api/v1/dashboards/rescue", headers=rescue_a_hdr).json()
        assert rescue_dash_after["assigned_missions_count"] == 0
        assert rescue_dash_after["completed_reports_count"] == 1

        # Cannot mutate mission after completion
        assert (
            client.patch(
                f"/api/v1/assignments/{mission_id}/progress",
                headers=rescue_a_hdr,
                json={"status": "IN_PROGRESS"},
            ).status_code
            == 400
        )

        # 6. Notifications & strict owner check
        officer_notifs = client.get("/api/v1/notifications?unread_only=true", headers=officer_hdr).json()
        assert len(officer_notifs) >= 2
        first_officer_notif_id = officer_notifs[0]["id"]

        # Citizen A cannot mark Officer's notification as read
        assert (
            client.patch(
                f"/api/v1/notifications/{first_officer_notif_id}/read",
                headers=citizen_a_hdr,
            ).status_code
            == 403
        )

        mark_one = client.patch(
            f"/api/v1/notifications/{first_officer_notif_id}/read",
            headers=officer_hdr,
        )
        assert mark_one.status_code == 200
        assert mark_one.json()["is_read"] is True
        assert mark_one.json()["read_at"] is not None

        mark_all = client.post("/api/v1/notifications/read-all", headers=officer_hdr)
        assert mark_all.status_code == 200
        assert mark_all.json()["updated_count"] >= 1
        assert client.get("/api/v1/notifications?unread_only=true", headers=officer_hdr).json() == []


def test_cookie_csrf_enforcement_on_operations_mutations(auth_app_env) -> None:
    app = auth_app_env["app"]
    with TestClient(app, base_url="https://testserver") as client:
        login_resp = client.post(
            "/api/auth/login",
            json={"email": "citizen.a@example.com", "password": "CitizenPass123!"},
        )
        assert login_resp.status_code == 200
        csrf_token = login_resp.json()["csrf_token"]

        loc_payload = {
            "name": "Harbor Pier 2",
            "city": "Seattle",
            "state_province": "Washington",
            "country_code": "US",
            "latitude": 47.606209,
            "longitude": -122.332071,
        }

        # Missing CSRF header on cookie-authenticated POST is blocked with 403
        blocked_resp = client.post("/api/v1/locations", json=loc_payload)
        assert blocked_resp.status_code == 403

        # Valid double-submit CSRF token succeeds
        allowed_resp = client.post(
            "/api/v1/locations",
            json=loc_payload,
            headers={"X-CSRF-Token": csrf_token},
        )
        assert allowed_resp.status_code == 201
