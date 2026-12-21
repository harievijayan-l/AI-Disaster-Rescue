from datetime import timedelta
from decimal import Decimal
from pathlib import Path
import time
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, delete, event, inspect, insert, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateTable

from app.core.security import hash_password
from app.database.connection import Base
from app.database.seed import seed_sample_data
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

EXPECTED_CORE_TABLES = {
    "users",
    "refresh_tokens",
    "locations",
    "disaster_events",
    "sos_requests",
    "rescue_teams",
    "rescue_assignments",
    "status_history",
    "notifications",
}


def _enable_sqlite_foreign_keys(engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@pytest.fixture
def isolated_db(tmp_path: Path):
    """Provision an isolated schema with foreign key enforcement enabled."""
    db_file = tmp_path / "normalized_rescue_crud.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    _enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    try:
        yield engine, TestingSession
    finally:
        engine.dispose()


def test_all_eight_models_compile_clean_postgresql_ddl() -> None:
    pg_dialect = postgresql.dialect()
    models = [
        User,
        Location,
        DisasterEvent,
        SOSRequest,
        RescueTeam,
        RescueAssignment,
        StatusHistory,
        Notification,
    ]
    compiled_ddl = {
        model.__tablename__: str(CreateTable(model.__table__).compile(dialect=pg_dialect))
        for model in models
    }

    assert set(compiled_ddl.keys()) == {
        "users",
        "locations",
        "disaster_events",
        "sos_requests",
        "rescue_teams",
        "rescue_assignments",
        "status_history",
        "notifications",
    }
    assert "updated_at TIMESTAMP WITH TIME ZONE" in compiled_ddl["users"]
    assert "CONSTRAINT ck_locations_latitude_range CHECK" in compiled_ddl["locations"]
    assert "FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE RESTRICT" in compiled_ddl["disaster_events"]
    assert "FOREIGN KEY(requester_id) REFERENCES users (id) ON DELETE RESTRICT" in compiled_ddl["sos_requests"]
    assert "CONSTRAINT ck_rescue_teams_members_within_capacity CHECK" in compiled_ddl["rescue_teams"]
    assert "CONSTRAINT uq_rescue_assignments_sos_team UNIQUE (sos_request_id, rescue_team_id)" in compiled_ddl["rescue_assignments"]
    assert "CONSTRAINT ck_status_history_exactly_one_target_entity CHECK" in compiled_ddl["status_history"]
    assert "CONSTRAINT ck_notifications_read_state_consistency CHECK" in compiled_ddl["notifications"]


def test_alembic_upgrade_head_and_downgrade_base_on_all_tables(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_full_schema.db"
    db_url = f"sqlite:///{db_file}"
    backend_dir = Path(__file__).resolve().parents[1]

    monkeypatch.setenv("ALEMBIC_DATABASE_URL", db_url)
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    assert EXPECTED_CORE_TABLES.issubset(set(inspector.get_table_names()))

    for table_name in EXPECTED_CORE_TABLES - {"refresh_tokens"}:
        cols = {c["name"] for c in inspector.get_columns(table_name)}
        assert {"id", "created_at", "updated_at"}.issubset(cols)

    disaster_indexes = {idx["name"] for idx in inspector.get_indexes("disaster_events")}
    assert {
        "ix_disaster_events_event_code",
        "ix_disaster_events_status_severity",
        "ix_disaster_events_type",
        "ix_disaster_events_location_id",
        "ix_disaster_events_occurred_at",
    }.issubset(disaster_indexes)

    sos_indexes = {idx["name"] for idx in inspector.get_indexes("sos_requests")}
    assert {
        "ix_sos_requests_request_code",
        "ix_sos_requests_status_urgency",
        "ix_sos_requests_requester_id",
        "ix_sos_requests_location_id",
    }.issubset(sos_indexes)

    notif_indexes = {idx["name"] for idx in inspector.get_indexes("notifications")}
    assert "ix_notifications_user_read_created" in notif_indexes

    assignment_uqs = {uq["name"] for uq in inspector.get_unique_constraints("rescue_assignments")}
    assert "uq_rescue_assignments_sos_team" in assignment_uqs

    engine.dispose()

    command.downgrade(alembic_cfg, "base")
    after_engine = create_engine(db_url)
    remaining_tables = set(inspect(after_engine).get_table_names())
    assert EXPECTED_CORE_TABLES.isdisjoint(remaining_tables)
    after_engine.dispose()


def test_full_crud_lifecycle_across_all_eight_models(isolated_db) -> None:
    _engine, SessionLocal = isolated_db
    pwd_hash = hash_password("CoordTestPass123!")

    with SessionLocal() as db:
        # CREATE across all 8 models
        citizen = User(
            full_name="Citizen Reporter",
            email="citizen.crud@example.com",
            phone_number="+1-555-0201",
            hashed_password=pwd_hash,
            role=UserRole.CITIZEN,
        )
        officer = User(
            full_name="Dispatch Officer",
            email="officer.crud@agency.gov",
            phone_number="+1-555-0202",
            hashed_password=pwd_hash,
            role=UserRole.OFFICER,
            is_verified=True,
        )
        leader = User(
            full_name="Team Leader",
            email="leader.crud@agency.gov",
            hashed_password=pwd_hash,
            role=UserRole.RESCUE_MEMBER,
            is_verified=True,
        )
        standalone_user = User(
            full_name="Temporary Account",
            email="temp.user@example.com",
            hashed_password=pwd_hash,
            role=UserRole.CITIZEN,
        )
        db.add_all([citizen, officer, leader, standalone_user])
        db.flush()

        loc_event = Location(
            name="Cedar Creek Bridge",
            city="Austin",
            state_province="Texas",
            country_code="us",
            latitude=Decimal("30.267153"),
            longitude=Decimal("-97.743061"),
            zone_code="ZONE-AUS-02",
        )
        loc_unused = Location(
            name="Spare Heliport Pad",
            city="Austin",
            state_province="Texas",
            country_code="US",
            latitude=Decimal("30.280000"),
            longitude=Decimal("-97.750000"),
            zone_code="ZONE-AUS-99",
        )
        db.add_all([loc_event, loc_unused])
        db.flush()
        assert loc_event.country_code == "US"

        event = DisasterEvent(
            event_code="evt-2026-1001",
            title="Cedar Creek Flash Flooding",
            description="Water crossed low-water crossing blocking 14 vehicles.",
            disaster_type=DisasterType.FLOOD,
            severity=SeverityLevel.HIGH,
            status=DisasterStatus.REPORTED,
            location_id=loc_event.id,
            reported_by_id=citizen.id,
            affected_population_estimate=180,
            impact_radius_km=Decimal("2.50"),
        )
        db.add(event)
        db.flush()
        assert event.event_code == "EVT-2026-1001"

        team = RescueTeam(
            team_code="team-sar-10",
            name="Central SAR Unit 10",
            specialization=TeamSpecialization.WATER_RESCUE,
            status=TeamStatus.AVAILABLE,
            leader_id=leader.id,
            base_location_id=loc_unused.id,
            capacity=6,
            active_members_count=5,
        )
        unused_team = RescueTeam(
            team_code="team-log-99",
            name="Standby Logistics 99",
            specialization=TeamSpecialization.LOGISTICS,
            status=TeamStatus.OFF_DUTY,
        )
        db.add_all([team, unused_team])
        db.flush()

        sos = SOSRequest(
            request_code="sos-2026-1001",
            requester_id=citizen.id,
            disaster_event_id=event.id,
            location_id=loc_event.id,
            emergency_type="Vehicle Stranded in Flood",
            description="Two passengers stranded inside SUV near eastern abutment.",
            people_count=2,
            urgency=SOSUrgency.CRITICAL,
            status=SOSStatus.PENDING,
            priority_score=91,
        )
        db.add(sos)
        db.flush()

        assignment = RescueAssignment(
            assignment_code="mis-2026-1001",
            sos_request_id=sos.id,
            rescue_team_id=team.id,
            disaster_event_id=event.id,
            assigned_by_id=officer.id,
            status=AssignmentStatus.ASSIGNED,
            priority_rank=1,
            instructions="Deploy swift-water tether rig.",
        )
        db.add(assignment)
        db.flush()

        history = StatusHistory(
            entity_type=TrackedEntityType.RESCUE_ASSIGNMENT,
            rescue_assignment_id=assignment.id,
            changed_by_id=officer.id,
            previous_status=None,
            new_status=AssignmentStatus.ASSIGNED.value,
            change_reason="Initial dispatch created",
        )
        notif = Notification(
            user_id=leader.id,
            disaster_event_id=event.id,
            sos_request_id=sos.id,
            rescue_assignment_id=assignment.id,
            notification_type=NotificationType.ASSIGNMENT_UPDATE,
            channel=NotificationChannel.IN_APP,
            title="Mission Assigned",
            message="Report immediately to Cedar Creek Bridge.",
            is_read=False,
            read_at=None,
        )
        db.add_all([history, notif])
        db.commit()

        # READ & traverse normalized relationships
        db.refresh(assignment)
        assert assignment.sos_request.requester.email == "citizen.crud@example.com"
        assert assignment.rescue_team.leader.id == leader.id
        assert assignment.disaster_event.location.zone_code == "ZONE-AUS-02"
        assert len(citizen.sos_requests) == 1
        assert len(leader.notifications) == 1
        assert len(assignment.status_history) == 1

        # UPDATE across models & verify updated_at advances
        initial_sos_updated_at = sos.updated_at
        time.sleep(0.02)

        officer.phone_number = "+1-555-9999"
        loc_event.elevation_meters = 148
        event.is_verified = True
        event.verified_by_id = officer.id
        event.verified_at = utc_now()
        event.status = DisasterStatus.VERIFIED
        team.status = TeamStatus.DEPLOYED
        sos.status = SOSStatus.DISPATCHED
        sos.priority_score = 96
        assignment.status = AssignmentStatus.COMPLETED
        assignment.people_rescued = 2
        assignment.completion_notes = "Both passengers evacuated safely."
        assignment.completed_at = utc_now()
        history.change_reason = "Initial dispatch created (verified)"
        notif.is_read = True
        notif.read_at = utc_now()
        db.commit()

        db.refresh(sos)
        db.refresh(assignment)
        db.refresh(notif)
        assert sos.status == SOSStatus.DISPATCHED
        assert sos.updated_at >= initial_sos_updated_at
        assert assignment.people_rescued == 2
        assert notif.is_read is True and notif.read_at is not None

        # DELETE across models respecting FK invariants
        db.delete(notif)
        db.delete(history)
        db.delete(assignment)
        db.delete(sos)
        db.delete(event)
        db.delete(unused_team)
        db.delete(loc_unused)
        db.delete(standalone_user)
        db.commit()

        assert db.scalar(select(Notification).where(Notification.id == notif.id)) is None
        assert db.scalar(select(StatusHistory).where(StatusHistory.id == history.id)) is None
        assert db.scalar(select(RescueAssignment).where(RescueAssignment.id == assignment.id)) is None
        assert db.scalar(select(SOSRequest).where(SOSRequest.id == sos.id)) is None
        assert db.scalar(select(DisasterEvent).where(DisasterEvent.id == event.id)) is None
        assert db.scalar(select(RescueTeam).where(RescueTeam.id == unused_team.id)) is None
        assert db.scalar(select(Location).where(Location.id == loc_unused.id)) is None
        assert db.scalar(select(User).where(User.id == standalone_user.id)) is None
        # Setting loc_unused -> None on team.base_location_id when base location deleted
        db.refresh(team)
        assert team.base_location_id is None


def test_database_constraints_and_referential_integrity(isolated_db) -> None:
    _engine, SessionLocal = isolated_db
    pwd_hash = hash_password("ConstraintTest123!")

    with SessionLocal() as db:
        seed_result = seed_sample_data(db, default_password="SeedTestPassword123!")
        assert seed_result.users_created == 5

        citizen = db.scalar(select(User).where(User.email == "citizen.seed@example.local"))
        flood = db.scalar(select(DisasterEvent).where(DisasterEvent.event_code == "EVT-2026-0001"))
        riverside = db.scalar(select(Location).where(Location.zone_code == "ZONE-RIV-04"))
        rooftop_sos = db.scalar(select(SOSRequest).where(SOSRequest.request_code == "SOS-2026-0001"))
        water_team = db.scalar(select(RescueTeam).where(RescueTeam.team_code == "TEAM-WTR-01"))
        assert all(x is not None for x in (citizen, flood, riverside, rooftop_sos, water_team))

        # 1. Core DB CheckConstraint on latitude range (bypassing ORM validator)
        with pytest.raises(IntegrityError):
            db.execute(
                insert(Location).values(
                    id=uuid.uuid4(),
                    name="Out of Bounds GPS",
                    city="Nowhere",
                    state_province="Oregon",
                    country_code="US",
                    latitude=Decimal("120.000000"),
                    longitude=Decimal("-122.000000"),
                )
            )
            db.commit()
        db.rollback()

        # 2. RescueTeam members <= capacity CheckConstraint
        with pytest.raises(IntegrityError):
            db.add(
                RescueTeam(
                    team_code="TEAM-ERR-01",
                    name="Overloaded Unit",
                    specialization=TeamSpecialization.MEDICAL,
                    capacity=4,
                    active_members_count=7,
                )
            )
            db.commit()
        db.rollback()

        # 3. Duplicate (sos_request_id, rescue_team_id) blocked by UniqueConstraint
        with pytest.raises(IntegrityError):
            db.add(
                RescueAssignment(
                    assignment_code="MIS-DUP-999",
                    sos_request_id=rooftop_sos.id,
                    rescue_team_id=water_team.id,
                    disaster_event_id=flood.id,
                    status=AssignmentStatus.ASSIGNED,
                )
            )
            db.commit()
        db.rollback()

        # 4. completed_at requires terminal status
        with pytest.raises(IntegrityError):
            db.add(
                RescueAssignment(
                    assignment_code="MIS-BAD-TIME",
                    sos_request_id=db.scalar(select(SOSRequest).where(SOSRequest.request_code == "SOS-2026-0002")).id,
                    rescue_team_id=water_team.id,
                    status=AssignmentStatus.IN_PROGRESS,
                    completed_at=utc_now(),
                )
            )
            db.commit()
        db.rollback()

        # 5. StatusHistory exclusive arc rejects multiple targets and mismatched entity_type
        with pytest.raises(IntegrityError):
            db.add(
                StatusHistory(
                    entity_type=TrackedEntityType.DISASTER_EVENT,
                    disaster_event_id=flood.id,
                    sos_request_id=rooftop_sos.id,
                    new_status="ACTIVE",
                )
            )
            db.commit()
        db.rollback()

        with pytest.raises(IntegrityError):
            db.add(
                StatusHistory(
                    entity_type=TrackedEntityType.SOS_REQUEST,
                    disaster_event_id=flood.id,
                    new_status="ACTIVE",
                )
            )
            db.commit()
        db.rollback()

        # 6. Notification read_state_consistency rejects is_read=True without read_at
        with pytest.raises(IntegrityError):
            db.add(
                Notification(
                    user_id=citizen.id,
                    notification_type=NotificationType.SYSTEM_NOTICE,
                    title="Invalid Read Flag",
                    message="Should fail because read_at is missing.",
                    is_read=True,
                    read_at=None,
                )
            )
            db.commit()
        db.rollback()

        # 7. ON DELETE RESTRICT protects in-use Location & RescueTeam
        with pytest.raises(IntegrityError):
            db.execute(delete(Location).where(Location.id == riverside.id))
            db.commit()
        db.rollback()
        assert db.scalar(select(Location).where(Location.id == riverside.id)) is not None

        with pytest.raises(IntegrityError):
            db.execute(delete(RescueTeam).where(RescueTeam.id == water_team.id))
            db.commit()
        db.rollback()
        assert db.scalar(select(RescueTeam).where(RescueTeam.id == water_team.id)) is not None

        # 8. ON DELETE CASCADE removes SOS status_history when SOSRequest is deleted
        sos_id = rooftop_sos.id
        db.delete(rooftop_sos)
        db.commit()
        remaining_sos_history = db.scalars(
            select(StatusHistory).where(StatusHistory.sos_request_id == sos_id)
        ).all()
        assert remaining_sos_history == []


def test_sample_seed_data_populates_all_tables_and_is_idempotent(isolated_db) -> None:
    _engine, SessionLocal = isolated_db

    with SessionLocal() as db:
        first = seed_sample_data(db)
        assert first.users_created == 5
        assert first.locations_created == 3
        assert first.disaster_events_created == 2
        assert first.rescue_teams_created == 2
        assert first.sos_requests_created == 2
        assert first.rescue_assignments_created == 1
        assert first.status_history_created == 4
        assert first.notifications_created == 3

        seeded_users = db.scalars(select(User)).all()
        assert len(seeded_users) == 5
        assert all(u.hashed_password.startswith("$argon2id$") for u in seeded_users)

        # Re-running seeder produces zero duplicate rows
        second = seed_sample_data(db)
        assert second.users_created == 0
        assert second.locations_created == 0
        assert second.disaster_events_created == 0
        assert second.rescue_teams_created == 0
        assert second.sos_requests_created == 0
        assert second.rescue_assignments_created == 0
        assert second.status_history_created == 0
        assert second.notifications_created == 0
