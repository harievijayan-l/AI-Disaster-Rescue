"""Comprehensive tests for Master Prompt 2: GIS Map, Rescue Teams, Recommendations & Assignments."""

from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.database.connection import Base
from app.models import (
    AssignmentStatus,
    Location,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    SOSUrgency,
    TeamSpecialization,
    TeamStatus,
    User,
    UserRole,
)


def _auth_headers(auth_app_env, user_key: str) -> dict[str, str]:
    user = auth_app_env["users"][user_key]
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        settings=auth_app_env["settings"],
    )
    return {"Authorization": f"Bearer {token}"}


def test_map_routes_require_authentication(auth_app_env) -> None:
    app = auth_app_env["app"]
    with TestClient(app) as client:
        assert client.get("/api/v1/map/data").status_code == 401
        assert client.get("/api/v1/rescue-teams/leaders").status_code == 401
        assert client.get(f"/api/v1/assignments/recommendations/{uuid.uuid4()}").status_code == 401


def test_gis_map_markers_priority_colors_filters_and_citizen_privacy(auth_app_env) -> None:
    app = auth_app_env["app"]
    users = auth_app_env["users"]
    officer_hdr = _auth_headers(auth_app_env, "officer")
    citizen_a_hdr = _auth_headers(auth_app_env, "citizen_a")
    citizen_b_hdr = _auth_headers(auth_app_env, "citizen_b")

    with TestClient(app) as client:
        # Verified disaster event
        evt_resp = client.post(
            "/api/v1/disasters",
            headers=officer_hdr,
            json={
                "title": "Riverbank Flood Surge",
                "description": "Rising river inundating low-lying streets.",
                "disaster_type": "FLOOD",
                "severity": "CRITICAL",
                "affected_population_estimate": 600,
                "location": {
                    "name": "Riverside Dock",
                    "city": "Metroville",
                    "state_province": "CA",
                    "country_code": "US",
                    "latitude": 19.076,
                    "longitude": 72.877,
                },
            },
        )
        assert evt_resp.status_code == 201
        event_id = evt_resp.json()["id"]
        loc_id = evt_resp.json()["location_id"]

        client.post(
            f"/api/v1/disasters/{event_id}/verify",
            headers=officer_hdr,
            json={"is_verified": True, "severity": "CRITICAL", "status": "ACTIVE"},
        )

        # Citizen A critical trapped+medical SOS
        sos_a = client.post(
            "/api/v1/sos",
            headers=citizen_a_hdr,
            json={
                "disaster_event_id": event_id,
                "location_id": loc_id,
                "emergency_type": "Flood Rescue Trapped",
                "description": "Family trapped on rooftop needing urgent medical oxygen.",
                "people_count": 5,
                "reported_urgency": "CRITICAL",
                "medical_assistance_needed": True,
                "trapped_indoors": True,
                "contact_phone": "+1-555-999-0001",
            },
        )
        assert sos_a.status_code == 201
        sos_a_id = sos_a.json()["id"]

        # Citizen B low-urgency SOS at separate location
        sos_b = client.post(
            "/api/v1/sos",
            headers=citizen_b_hdr,
            json={
                "emergency_type": "General Inquiry",
                "description": "Requesting drinking water delivery schedule update.",
                "people_count": 1,
                "reported_urgency": "LOW",
                "medical_assistance_needed": False,
                "trapped_indoors": False,
                "contact_phone": "+1-555-888-0002",
                "location": {
                    "name": "East Park",
                    "city": "Metroville",
                    "state_province": "CA",
                    "country_code": "US",
                    "latitude": 19.12,
                    "longitude": 72.91,
                },
            },
        )
        assert sos_b.status_code == 201
        sos_b_id = sos_b.json()["id"]

        # Register rescue team with live GPS coordinates
        team_resp = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-MAP-01",
                "name": "Alpha Water Unit",
                "specialization": "WATER_RESCUE",
                "leader_id": str(users["rescue_a"].id),
                "capacity": 8,
                "active_members_count": 6,
                "contact_phone": "+1-555-123-4567",
                "skills": ["swift water", "first aid"],
                "equipment": ["zodiac boat", "lifejackets"],
                "current_latitude": 19.08,
                "current_longitude": 72.88,
            },
        )
        assert team_resp.status_code == 201

        # Add a team with no coordinates -> should increment invalid_or_missing_coords_count
        no_coord_team = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-NOGPS",
                "name": "Staging Reserve Unit",
                "specialization": "LOGISTICS",
                "capacity": 4,
                "active_members_count": 2,
            },
        )
        assert no_coord_team.status_code == 201

        # Officer sees all layers + missing coords count + priority colors + NO PII
        map_resp = client.get("/api/v1/map/data", headers=officer_hdr)
        assert map_resp.status_code == 200
        body = map_resp.json()
        assert len(body["disasters"]) == 1
        assert len(body["sos_requests"]) == 2
        assert len(body["rescue_teams"]) == 1
        assert body["invalid_or_missing_coords_count"] >= 1
        assert body["legend"]["CRITICAL"] == "#ef4444"
        assert body["legend"]["HIGH"] == "#f97316"
        assert body["legend"]["MEDIUM"] == "#eab308"
        assert body["legend"]["LOW"] == "#22c55e"

        raw_json = map_resp.text
        assert users["citizen_a"].email not in raw_json
        assert users["citizen_b"].email not in raw_json
        assert "+1-555-999-0001" not in raw_json
        assert "+1-555-888-0002" not in raw_json

        crit_marker = next(m for m in body["sos_requests"] if m["id"] == sos_a_id)
        low_marker = next(m for m in body["sos_requests"] if m["id"] == sos_b_id)
        assert crit_marker["priority"] == "CRITICAL"
        assert crit_marker["marker_color"] == "#ef4444"
        assert low_marker["priority"] == "LOW"
        assert low_marker["marker_color"] == "#22c55e"

        # Priority filter works
        crit_only = client.get("/api/v1/map/data?priority=CRITICAL", headers=officer_hdr).json()
        assert all(m["priority"] == "CRITICAL" for m in crit_only["sos_requests"])

        # Search filter works
        searched = client.get("/api/v1/map/data?q=Alpha", headers=officer_hdr).json()
        assert len(searched["rescue_teams"]) == 1
        assert searched["rescue_teams"][0]["code"] == "TEAM-MAP-01"

        # Citizen A sees only own SOS and NO rescue teams
        cit_map = client.get("/api/v1/map/data", headers=citizen_a_hdr)
        assert cit_map.status_code == 200
        cit_body = cit_map.json()
        assert [m["id"] for m in cit_body["sos_requests"]] == [sos_a_id]
        assert cit_body["rescue_teams"] == []


def test_rescue_team_crud_location_availability_leaders_and_rbac(auth_app_env) -> None:
    app = auth_app_env["app"]
    users = auth_app_env["users"]
    officer_hdr = _auth_headers(auth_app_env, "officer")
    rescue_a_hdr = _auth_headers(auth_app_env, "rescue_a")
    rescue_b_hdr = _auth_headers(auth_app_env, "rescue_b")
    citizen_hdr = _auth_headers(auth_app_env, "citizen_a")

    with TestClient(app) as client:
        # Leaders endpoint restricted to OFFICER/ADMIN
        assert client.get("/api/v1/rescue-teams/leaders", headers=citizen_hdr).status_code == 403
        assert client.get("/api/v1/rescue-teams/leaders", headers=rescue_a_hdr).status_code == 403
        leaders_resp = client.get("/api/v1/rescue-teams/leaders", headers=officer_hdr)
        assert leaders_resp.status_code == 200
        assert len(leaders_resp.json()) >= 2

        # Reject invalid coordinates
        bad_coords = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-BAD",
                "name": "Bad Coords Unit",
                "specialization": "MEDICAL",
                "current_latitude": 120.0,
                "current_longitude": 72.8,
            },
        )
        assert bad_coords.status_code == 422

        # Create team
        created = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-MED-01",
                "name": "Rapid Med Response",
                "specialization": "MEDICAL",
                "leader_id": str(users["rescue_a"].id),
                "capacity": 6,
                "active_members_count": 4,
                "contact_phone": "+1-555-321-0000",
                "skills": ["triage", "oxygen"],
                "equipment": ["ambulance", "defibrillator"],
                "current_latitude": 19.05,
                "current_longitude": 72.85,
            },
        )
        assert created.status_code == 201
        team_id = created.json()["id"]
        assert created.json()["skills"] == ["triage", "oxygen"]
        assert created.json()["equipment"] == ["ambulance", "defibrillator"]

        # Duplicate team code blocked (409)
        dup = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-MED-01",
                "name": "Another Med Unit",
                "specialization": "MEDICAL",
            },
        )
        assert dup.status_code == 409

        # Assigned leader (rescue_a) can update live location & availability; rescue_b blocked (403)
        assert (
            client.patch(
                f"/api/v1/rescue-teams/{team_id}/location",
                headers=rescue_b_hdr,
                json={"latitude": 19.09, "longitude": 72.89},
            ).status_code
            == 403
        )
        loc_upd = client.patch(
            f"/api/v1/rescue-teams/{team_id}/location",
            headers=rescue_a_hdr,
            json={"latitude": 19.09, "longitude": 72.89},
        )
        assert loc_upd.status_code == 200
        assert float(loc_upd.json()["current_latitude"]) == pytest.approx(19.09, abs=1e-4)

        avail_upd = client.patch(
            f"/api/v1/rescue-teams/{team_id}/availability",
            headers=rescue_a_hdr,
            json={"status": "OFF_DUTY", "reason": "Shift rotation"},
        )
        assert avail_upd.status_code == 200
        assert avail_upd.json()["status"] == "OFF_DUTY"

        # History accessible to leader & officer, blocked for rescue_b
        assert client.get(f"/api/v1/rescue-teams/{team_id}/history", headers=rescue_b_hdr).status_code == 403
        hist = client.get(f"/api/v1/rescue-teams/{team_id}/history", headers=rescue_a_hdr)
        assert hist.status_code == 200
        assert len(hist.json()["status_history"]) >= 2

        # Officer deactivate & reactivate
        deact = client.patch(
            f"/api/v1/rescue-teams/{team_id}",
            headers=officer_hdr,
            json={"is_active": False, "reason": "Vehicle inspection"},
        )
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False


def test_recommendations_never_auto_assign_and_full_assignment_lifecycle(auth_app_env) -> None:
    app = auth_app_env["app"]
    users = auth_app_env["users"]
    officer_hdr = _auth_headers(auth_app_env, "officer")
    citizen_hdr = _auth_headers(auth_app_env, "citizen_a")
    rescue_a_hdr = _auth_headers(auth_app_env, "rescue_a")
    rescue_b_hdr = _auth_headers(auth_app_env, "rescue_b")

    with TestClient(app) as client:
        # Create flood SOS
        sos = client.post(
            "/api/v1/sos",
            headers=citizen_hdr,
            json={
                "emergency_type": "Flood Rooftop Rescue",
                "description": "4 people trapped on floodwater roof, need boat and oxygen.",
                "people_count": 4,
                "reported_urgency": "CRITICAL",
                "medical_assistance_needed": True,
                "trapped_indoors": True,
                "location": {
                    "name": "Bridge Point",
                    "city": "Metroville",
                    "state_province": "CA",
                    "country_code": "US",
                    "latitude": 19.076,
                    "longitude": 72.877,
                },
            },
        )
        assert sos.status_code == 201
        sos_id = sos.json()["id"]

        # Best match: nearby AVAILABLE water rescue with boat + medical skills
        best = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-BEST",
                "name": "Swift Boat Medics",
                "specialization": "WATER_RESCUE",
                "leader_id": str(users["rescue_a"].id),
                "capacity": 8,
                "active_members_count": 6,
                "skills": ["water", "medical"],
                "equipment": ["zodiac boat", "oxygen", "lifejacket"],
                "current_latitude": 19.08,
                "current_longitude": 72.88,
            },
        ).json()

        # Worse match: distant LOGISTICS team
        far = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-FAR",
                "name": "Distant Supply Unit",
                "specialization": "LOGISTICS",
                "leader_id": str(users["rescue_b"].id),
                "capacity": 4,
                "active_members_count": 2,
                "current_latitude": 21.5,
                "current_longitude": 75.5,
            },
        ).json()

        # Unavailable team
        off_duty = client.post(
            "/api/v1/rescue-teams",
            headers=officer_hdr,
            json={
                "team_code": "TEAM-OFF",
                "name": "Off Duty Water Team",
                "specialization": "WATER_RESCUE",
                "status": "OFF_DUTY",
                "current_latitude": 19.076,
                "current_longitude": 72.877,
            },
        ).json()

        # Citizens & rescue members cannot fetch recommendations
        assert client.get(f"/api/v1/assignments/recommendations/{sos_id}", headers=citizen_hdr).status_code == 403
        assert client.get(f"/api/v1/assignments/recommendations/{sos_id}", headers=rescue_a_hdr).status_code == 403

        # Officer fetches recommendations -> top ranked is TEAM-BEST, OFF_DUTY ineligible, NO auto-assignment
        rec_resp = client.get(f"/api/v1/assignments/recommendations/{sos_id}", headers=officer_hdr)
        assert rec_resp.status_code == 200
        rec = rec_resp.json()
        assert rec["requires_officer_approval"] is True
        assert rec["recommendations"][0]["team_code"] == "TEAM-BEST"
        assert rec["recommendations"][0]["is_eligible"] is True
        assert rec["recommendations"][0]["distance_km"] < 2.0
        off_item = next(r for r in rec["recommendations"] if r["team_code"] == "TEAM-OFF")
        assert off_item["is_eligible"] is False
        assert client.get("/api/v1/assignments", headers=officer_hdr).json() == []

        # Block assigning OFF_DUTY team
        assert (
            client.post(
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": off_duty["id"]},
            ).status_code
            == 400
        )

        # Officer approves & dispatches TEAM-BEST
        disp = client.post(
            "/api/v1/assignments",
            headers=officer_hdr,
            json={
                "sos_request_id": sos_id,
                "rescue_team_id": best["id"],
                "instructions": "Approach from north bridge.",
            },
        )
        assert disp.status_code == 201
        assign_id = disp.json()["id"]
        assert disp.json()["status"] == "ASSIGNED"

        # Duplicate assignment rejected (409)
        assert (
            client.post(
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_id, "rescue_team_id": best["id"]},
            ).status_code
            == 409
        )

        # Deploying an already DEPLOYED team to a second SOS rejected (400)
        sos_2 = client.post(
            "/api/v1/sos",
            headers=citizen_hdr,
            json={
                "emergency_type": "Power Outage Help",
                "description": "Elderly resident requires backup battery.",
                "people_count": 1,
                "reported_urgency": "MEDIUM",
                "location": {
                    "name": "South Lane",
                    "city": "Metroville",
                    "state_province": "CA",
                    "country_code": "US",
                    "latitude": 19.06,
                    "longitude": 72.87,
                },
            },
        ).json()
        assert (
            client.post(
                "/api/v1/assignments",
                headers=officer_hdr,
                json={"sos_request_id": sos_2["id"], "rescue_team_id": best["id"]},
            ).status_code
            == 400
        )

        # IDOR check: rescue_b cannot access/accept/cancel rescue_a's assignment
        assert client.get(f"/api/v1/assignments/{assign_id}", headers=rescue_b_hdr).status_code == 403
        assert client.post(f"/api/v1/assignments/{assign_id}/accept", headers=rescue_b_hdr).status_code == 403
        assert (
            client.post(
                f"/api/v1/assignments/{assign_id}/cancel",
                headers=rescue_b_hdr,
                json={"reason": "Unauthorized attempt"},
            ).status_code
            == 403
        )

        # Lifecycle: ASSIGNED -> ACCEPTED -> IN_PROGRESS -> COMPLETED
        acc = client.post(f"/api/v1/assignments/{assign_id}/accept", headers=rescue_a_hdr)
        assert acc.status_code == 200
        assert acc.json()["status"] == "ACCEPTED"
        assert acc.json()["accepted_at"] is not None
        assert acc.json()["accepted_by_id"] == str(users["rescue_a"].id)

        prog = client.patch(
            f"/api/v1/assignments/{assign_id}/progress",
            headers=rescue_a_hdr,
            json={"status": "IN_PROGRESS", "people_rescued": 2, "notes": "Reached rooftop"},
        )
        assert prog.status_code == 200
        assert prog.json()["status"] == "IN_PROGRESS"

        comp = client.post(
            f"/api/v1/assignments/{assign_id}/complete",
            headers=rescue_a_hdr,
            json={"status": "COMPLETED", "people_rescued": 4, "completion_notes": "All 4 evacuated safely"},
        )
        assert comp.status_code == 200
        assert comp.json()["status"] == "COMPLETED"
        assert comp.json()["completed_at"] is not None

        # Cannot transition out of COMPLETED
        assert (
            client.post(
                f"/api/v1/assignments/{assign_id}/cancel",
                headers=officer_hdr,
                json={"reason": "Too late to cancel"},
            ).status_code
            == 400
        )

        # Team returned to AVAILABLE
        refreshed_best = client.get(f"/api/v1/rescue-teams/{best['id']}", headers=officer_hdr).json()
        assert refreshed_best["status"] == "AVAILABLE"

        # Test Cancel flow with TEAM-FAR on sos_2
        disp_far = client.post(
            "/api/v1/assignments",
            headers=officer_hdr,
            json={"sos_request_id": sos_2["id"], "rescue_team_id": far["id"]},
        ).json()
        # Short reason rejected (422)
        assert (
            client.post(
                f"/api/v1/assignments/{disp_far['id']}/cancel",
                headers=officer_hdr,
                json={"reason": "no"},
            ).status_code
            == 422
        )
        cancelled = client.post(
            f"/api/v1/assignments/{disp_far['id']}/cancel",
            headers=officer_hdr,
            json={"reason": "Reassigned closer medical unit"},
        )
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "CANCELLED"
        assert cancelled.json()["cancellation_reason"] == "Reassigned closer medical unit"
        assert cancelled.json()["cancelled_by_id"] == str(users["officer"].id)
        assert client.get(f"/api/v1/rescue-teams/{far['id']}", headers=officer_hdr).json()["status"] == "AVAILABLE"
        assert client.get(f"/api/v1/sos/{sos_2['id']}", headers=officer_hdr).json()["status"] == "TRIAGED"

        # Audit history route returns full trail
        hist_resp = client.get(f"/api/v1/assignments/{assign_id}/history", headers=officer_hdr)
        assert hist_resp.status_code == 200
        statuses = [e["new_status"] for e in hist_resp.json()]
        assert statuses == ["ASSIGNED", "ACCEPTED", "IN_PROGRESS", "COMPLETED"]


def test_coordination_db_check_constraints(tmp_path) -> None:
    db_file = tmp_path / "coord_constraints.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, class_=Session)

    with SessionLocal() as db:
        # Invalid latitude constraint on rescue_teams
        bad_team = RescueTeam(
            team_code="TEAM-CHK",
            name="Constraint Test Team",
            specialization=TeamSpecialization.MEDICAL,
            status=TeamStatus.AVAILABLE,
            current_latitude=Decimal("95.000000"),
            current_longitude=Decimal("72.000000"),
        )
        db.add(bad_team)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Cancelled assignment without mandatory reason constraint
        user = User(
            full_name="Tester",
            email="tester@example.com",
            hashed_password=hash_password("ValidPass123!"),
            role=UserRole.CITIZEN,
        )
        loc = Location(
            name="Loc",
            city="City",
            state_province="ST",
            country_code="US",
            latitude=Decimal("19.0"),
            longitude=Decimal("72.0"),
        )
        team = RescueTeam(
            team_code="TEAM-OK",
            name="Valid Team",
            specialization=TeamSpecialization.MEDICAL,
            status=TeamStatus.AVAILABLE,
        )
        db.add_all([user, loc, team])
        db.flush()

        sos = SOSRequest(
            request_code="SOS-CHK-1",
            requester_id=user.id,
            location_id=loc.id,
            emergency_type="Medical",
            description="Test constraint check.",
            people_count=1,
            urgency=SOSUrgency.HIGH,
        )
        db.add(sos)
        db.flush()

        bad_assign = RescueAssignment(
            assignment_code="MIS-CHK-1",
            sos_request_id=sos.id,
            rescue_team_id=team.id,
            status=AssignmentStatus.CANCELLED,
            cancellation_reason="no",
        )
        db.add(bad_assign)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    engine.dispose()
