"""Explicit development sample data seeder (never executed during app startup or migrations)."""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
import os
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models import (
    AssignmentStatus,
    DisasterEvent,
    DisasterStatus,
    DisasterType,
    Location,
    Notification,
    NotificationChannel,
    NotificationType,
    RescueAssignment,
    RescueTeam,
    SOSRequest,
    SOSStatus,
    SOSUrgency,
    SeverityLevel,
    StatusHistory,
    TeamSpecialization,
    TeamStatus,
    TrackedEntityType,
    User,
    UserRole,
    utc_now,
)


@dataclass(frozen=True)
class SeedSummary:
    """Counts of created sample records across all normalized tables."""

    users_created: int
    locations_created: int
    disaster_events_created: int
    rescue_teams_created: int
    sos_requests_created: int
    rescue_assignments_created: int
    status_history_created: int
    notifications_created: int


def _resolve_seed_password(explicit_password: str | None) -> str:
    """Obtain an Argon2id-ready seed password without embedding hardcoded credentials."""
    if explicit_password and explicit_password.strip():
        return explicit_password
    env_password = os.environ.get("SEED_SAMPLE_USER_PASSWORD", "").strip()
    if env_password:
        return env_password
    return secrets.token_urlsafe(24)


def seed_sample_data(db: Session, *, default_password: str | None = None) -> SeedSummary:
    """Idempotently populate representative development records across all 8 tables."""
    raw_password = _resolve_seed_password(default_password)
    hashed_secret = hash_password(raw_password)
    now = utc_now()

    counts = {
        "users": 0,
        "locations": 0,
        "disaster_events": 0,
        "rescue_teams": 0,
        "sos_requests": 0,
        "rescue_assignments": 0,
        "status_history": 0,
        "notifications": 0,
    }

    # 1. Users across all 4 RBAC roles
    user_specs = [
        ("admin", "System Administrator", "admin.seed@disaster-command.local", "+1-555-0100", UserRole.ADMIN, True),
        ("officer", "Commander Elena Vance", "officer.seed@disaster-command.local", "+1-555-0101", UserRole.OFFICER, True),
        ("rescue_alpha", "Captain Marcus Cole", "rescue.alpha@disaster-command.local", "+1-555-0102", UserRole.RESCUE_MEMBER, True),
        ("rescue_bravo", "Medic Priya Nair", "rescue.bravo@disaster-command.local", "+1-555-0103", UserRole.RESCUE_MEMBER, True),
        ("citizen", "Daniel Reyes", "citizen.seed@example.local", "+1-555-0104", UserRole.CITIZEN, True),
    ]
    users_by_key: dict[str, User] = {}
    for key, full_name, email, phone, role, verified in user_specs:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is None:
            existing = User(
                full_name=full_name,
                email=email,
                phone_number=phone,
                hashed_password=hashed_secret,
                role=role,
                is_active=True,
                is_verified=verified,
                token_version=1,
            )
            db.add(existing)
            db.flush()
            counts["users"] += 1
        users_by_key[key] = existing

    # 2. Normalized Geographic Locations
    location_specs = [
        (
            "riverside",
            {
                "name": "Riverside Sector 4 Bridge",
                "address_line": "412 Lower Levee Rd",
                "city": "Portland",
                "state_province": "Oregon",
                "postal_code": "97201",
                "country_code": "US",
                "latitude": Decimal("45.515230"),
                "longitude": Decimal("-122.678385"),
                "zone_code": "ZONE-RIV-04",
                "elevation_meters": 15,
            },
        ),
        (
            "oakridge",
            {
                "name": "Oakridge Community Shelter",
                "address_line": "890 Highland Ave",
                "city": "Portland",
                "state_province": "Oregon",
                "postal_code": "97205",
                "country_code": "US",
                "latitude": Decimal("45.523064"),
                "longitude": Decimal("-122.676483"),
                "zone_code": "ZONE-OAK-01",
                "elevation_meters": 62,
            },
        ),
        (
            "harbor_depot",
            {
                "name": "Harbor Response Staging Depot",
                "address_line": "15 Maritime Way",
                "city": "Portland",
                "state_province": "Oregon",
                "postal_code": "97209",
                "country_code": "US",
                "latitude": Decimal("45.531100"),
                "longitude": Decimal("-122.681200"),
                "zone_code": "BASE-HARBOR-01",
                "elevation_meters": 9,
            },
        ),
    ]
    locations_by_key: dict[str, Location] = {}
    for key, spec in location_specs:
        existing = db.scalar(select(Location).where(Location.zone_code == spec["zone_code"]))
        if existing is None:
            existing = Location(**spec)
            db.add(existing)
            db.flush()
            counts["locations"] += 1
        locations_by_key[key] = existing

    # 3. Disaster Events
    event_specs = [
        (
            "flood",
            {
                "event_code": "EVT-2026-0001",
                "title": "Willamette Basin Flash Flood",
                "description": "Heavy rainfall breached eastern embankment along Lower Levee Road, submerging ground-floor residences.",
                "disaster_type": DisasterType.FLOOD,
                "severity": SeverityLevel.CRITICAL,
                "status": DisasterStatus.ACTIVE,
                "location_id": locations_by_key["riverside"].id,
                "reported_by_id": users_by_key["citizen"].id,
                "verified_by_id": users_by_key["officer"].id,
                "affected_population_estimate": 1450,
                "impact_radius_km": Decimal("4.50"),
                "is_verified": True,
                "occurred_at": now - timedelta(hours=3),
                "verified_at": now - timedelta(hours=2, minutes=30),
            },
        ),
        (
            "landslide",
            {
                "event_code": "EVT-2026-0002",
                "title": "Highland Slope Debris Slide",
                "description": "Soil saturation triggered hillside movement restricting access near Highland Ave arterial corridor.",
                "disaster_type": DisasterType.LANDSLIDE,
                "severity": SeverityLevel.HIGH,
                "status": DisasterStatus.VERIFIED,
                "location_id": locations_by_key["oakridge"].id,
                "reported_by_id": users_by_key["officer"].id,
                "verified_by_id": users_by_key["officer"].id,
                "affected_population_estimate": 320,
                "impact_radius_km": Decimal("1.80"),
                "is_verified": True,
                "occurred_at": now - timedelta(hours=1),
                "verified_at": now - timedelta(minutes=45),
            },
        ),
    ]
    events_by_key: dict[str, DisasterEvent] = {}
    for key, spec in event_specs:
        existing = db.scalar(select(DisasterEvent).where(DisasterEvent.event_code == spec["event_code"]))
        if existing is None:
            existing = DisasterEvent(**spec)
            db.add(existing)
            db.flush()
            counts["disaster_events"] += 1
        events_by_key[key] = existing

    # 4. Rescue Teams
    team_specs = [
        (
            "water_alpha",
            {
                "team_code": "TEAM-WTR-01",
                "name": "Swift Water Rescue Alpha",
                "specialization": TeamSpecialization.WATER_RESCUE,
                "status": TeamStatus.DEPLOYED,
                "leader_id": users_by_key["rescue_alpha"].id,
                "base_location_id": locations_by_key["harbor_depot"].id,
                "capacity": 8,
                "active_members_count": 7,
                "vehicle_type": "Inflatable Swift-Water Craft + 4x4 Truck",
                "contact_radio_channel": "TAC-CH-04",
                "is_active": True,
            },
        ),
        (
            "med_bravo",
            {
                "team_code": "TEAM-MED-02",
                "name": "Rapid Medical Unit Bravo",
                "specialization": TeamSpecialization.MEDICAL,
                "status": TeamStatus.AVAILABLE,
                "leader_id": users_by_key["rescue_bravo"].id,
                "base_location_id": locations_by_key["oakridge"].id,
                "capacity": 6,
                "active_members_count": 5,
                "vehicle_type": "All-Terrain Mobile Triage Ambulance",
                "contact_radio_channel": "MED-CH-09",
                "is_active": True,
            },
        ),
    ]
    teams_by_key: dict[str, RescueTeam] = {}
    for key, spec in team_specs:
        existing = db.scalar(select(RescueTeam).where(RescueTeam.team_code == spec["team_code"]))
        if existing is None:
            existing = RescueTeam(**spec)
            db.add(existing)
            db.flush()
            counts["rescue_teams"] += 1
        teams_by_key[key] = existing

    # 5. SOS Requests
    sos_specs = [
        (
            "rooftop_evac",
            {
                "request_code": "SOS-2026-0001",
                "requester_id": users_by_key["citizen"].id,
                "disaster_event_id": events_by_key["flood"].id,
                "location_id": locations_by_key["riverside"].id,
                "emergency_type": "Flood Rooftop Extraction",
                "description": "Family of four stranded on second-floor roof as water rises past porch steps.",
                "people_count": 4,
                "urgency": SOSUrgency.CRITICAL,
                "status": SOSStatus.DISPATCHED,
                "priority_score": 94,
                "contact_phone": "+1-555-0104",
                "trapped_indoors": False,
                "medical_assistance_needed": False,
            },
        ),
        (
            "medical_triage",
            {
                "request_code": "SOS-2026-0002",
                "requester_id": users_by_key["citizen"].id,
                "disaster_event_id": events_by_key["landslide"].id,
                "location_id": locations_by_key["oakridge"].id,
                "emergency_type": "Medical Evacuation",
                "description": "Elderly resident requires oxygen replenishment and safe transfer after power outage.",
                "people_count": 2,
                "urgency": SOSUrgency.HIGH,
                "status": SOSStatus.PENDING,
                "priority_score": 82,
                "contact_phone": "+1-555-0104",
                "trapped_indoors": True,
                "medical_assistance_needed": True,
            },
        ),
    ]
    sos_by_key: dict[str, SOSRequest] = {}
    for key, spec in sos_specs:
        existing = db.scalar(select(SOSRequest).where(SOSRequest.request_code == spec["request_code"]))
        if existing is None:
            existing = SOSRequest(**spec)
            db.add(existing)
            db.flush()
            counts["sos_requests"] += 1
        sos_by_key[key] = existing

    # 6. Rescue Assignments
    assignment = db.scalar(
        select(RescueAssignment).where(RescueAssignment.assignment_code == "MIS-2026-0001")
    )
    if assignment is None:
        assignment = RescueAssignment(
            assignment_code="MIS-2026-0001",
            sos_request_id=sos_by_key["rooftop_evac"].id,
            rescue_team_id=teams_by_key["water_alpha"].id,
            disaster_event_id=events_by_key["flood"].id,
            assigned_by_id=users_by_key["officer"].id,
            status=AssignmentStatus.EN_ROUTE,
            priority_rank=1,
            instructions="Approach via Harbor north slip; avoid downed power lines at Lower Levee intersection.",
            people_rescued=0,
            dispatched_at=now - timedelta(minutes=25),
        )
        db.add(assignment)
        db.flush()
        counts["rescue_assignments"] += 1

    # 7. Status History (idempotent check per initial seed event marker)
    existing_history_count = db.scalars(
        select(StatusHistory.id).where(StatusHistory.change_reason == "[SEED] Initial verification workflow")
    ).all()
    if not existing_history_count:
        history_entries = [
            StatusHistory(
                entity_type=TrackedEntityType.DISASTER_EVENT,
                disaster_event_id=events_by_key["flood"].id,
                changed_by_id=users_by_key["officer"].id,
                previous_status=DisasterStatus.REPORTED.value,
                new_status=DisasterStatus.ACTIVE.value,
                change_reason="[SEED] Initial verification workflow",
            ),
            StatusHistory(
                entity_type=TrackedEntityType.SOS_REQUEST,
                sos_request_id=sos_by_key["rooftop_evac"].id,
                changed_by_id=users_by_key["officer"].id,
                previous_status=SOSStatus.PENDING.value,
                new_status=SOSStatus.DISPATCHED.value,
                change_reason="Dispatched Swift Water Rescue Alpha",
            ),
            StatusHistory(
                entity_type=TrackedEntityType.RESCUE_TEAM,
                rescue_team_id=teams_by_key["water_alpha"].id,
                changed_by_id=users_by_key["officer"].id,
                previous_status=TeamStatus.AVAILABLE.value,
                new_status=TeamStatus.DEPLOYED.value,
                change_reason="Assigned to MIS-2026-0001",
            ),
            StatusHistory(
                entity_type=TrackedEntityType.RESCUE_ASSIGNMENT,
                rescue_assignment_id=assignment.id,
                changed_by_id=users_by_key["rescue_alpha"].id,
                previous_status=AssignmentStatus.ASSIGNED.value,
                new_status=AssignmentStatus.EN_ROUTE.value,
                change_reason="Boat launched from Harbor Response Staging Depot",
            ),
        ]
        db.add_all(history_entries)
        db.flush()
        counts["status_history"] += len(history_entries)

    # 8. Notifications
    existing_notifications = db.scalars(
        select(Notification.id).where(Notification.sos_request_id == sos_by_key["rooftop_evac"].id)
    ).all()
    if not existing_notifications:
        notification_entries = [
            Notification(
                user_id=users_by_key["officer"].id,
                disaster_event_id=events_by_key["flood"].id,
                sos_request_id=sos_by_key["rooftop_evac"].id,
                notification_type=NotificationType.SOS_ALERT,
                channel=NotificationChannel.IN_APP,
                title="Critical SOS Alert: SOS-2026-0001",
                message="4 citizens stranded at Riverside Sector 4 Bridge.",
                is_read=True,
                read_at=now - timedelta(minutes=20),
            ),
            Notification(
                user_id=users_by_key["rescue_alpha"].id,
                disaster_event_id=events_by_key["flood"].id,
                sos_request_id=sos_by_key["rooftop_evac"].id,
                rescue_assignment_id=assignment.id,
                notification_type=NotificationType.ASSIGNMENT_UPDATE,
                channel=NotificationChannel.PUSH,
                title="New Dispatch: MIS-2026-0001",
                message="Swift Water Rescue Alpha assigned to SOS-2026-0001 (Priority 1).",
                is_read=False,
                read_at=None,
            ),
            Notification(
                user_id=users_by_key["citizen"].id,
                disaster_event_id=events_by_key["flood"].id,
                sos_request_id=sos_by_key["rooftop_evac"].id,
                rescue_assignment_id=assignment.id,
                notification_type=NotificationType.ASSIGNMENT_UPDATE,
                channel=NotificationChannel.IN_APP,
                title="Rescue Team En Route",
                message="Swift Water Rescue Alpha has been dispatched to your location.",
                is_read=False,
                read_at=None,
            ),
        ]
        db.add_all(notification_entries)
        db.flush()
        counts["notifications"] += len(notification_entries)

    db.commit()
    return SeedSummary(
        users_created=counts["users"],
        locations_created=counts["locations"],
        disaster_events_created=counts["disaster_events"],
        rescue_teams_created=counts["rescue_teams"],
        sos_requests_created=counts["sos_requests"],
        rescue_assignments_created=counts["rescue_assignments"],
        status_history_created=counts["status_history"],
        notifications_created=counts["notifications"],
    )


def main() -> None:
    """CLI entrypoint for seeding sample development data against configured DB."""
    with SessionLocal() as db:
        summary = seed_sample_data(db)
        print(f"Sample seed completed: {summary}")


if __name__ == "__main__":
    main()
