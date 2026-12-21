"""Create normalized rescue coordination tables and extend users timestamps.

Revision ID: 20261218_0003
Revises: 20261218_0002
Create Date: 2026-12-18 14:05:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261218_0003"
down_revision: Union[str, Sequence[str], None] = "20261218_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("phone_number", sa.String(length=20), nullable=True))
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )
        batch_op.create_check_constraint(
            op.f("ck_users_phone_number_min_length"),
            "phone_number IS NULL OR length(trim(phone_number)) >= 7",
        )
        batch_op.create_index("ix_users_role_active", ["role", "is_active"], unique=False)

    op.create_table(
        "locations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("address_line", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state_province", sa.String(length=100), nullable=False),
        sa.Column("postal_code", sa.String(length=20), nullable=True),
        sa.Column("country_code", sa.String(length=2), server_default="US", nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("zone_code", sa.String(length=40), nullable=True),
        sa.Column("elevation_meters", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("length(trim(name)) >= 2", name=op.f("ck_locations_name_min_length")),
        sa.CheckConstraint("length(trim(city)) >= 2", name=op.f("ck_locations_city_min_length")),
        sa.CheckConstraint(
            "length(trim(state_province)) >= 2",
            name=op.f("ck_locations_state_min_length"),
        ),
        sa.CheckConstraint(
            "length(country_code) = 2 AND country_code = upper(country_code)",
            name=op.f("ck_locations_country_code_iso2"),
        ),
        sa.CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name=op.f("ck_locations_latitude_range"),
        ),
        sa.CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name=op.f("ck_locations_longitude_range"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
    )
    op.create_index("ix_locations_city_state", "locations", ["city", "state_province"], unique=False)
    op.create_index("ix_locations_zone_code", "locations", ["zone_code"], unique=False)
    op.create_index("ix_locations_lat_lon", "locations", ["latitude", "longitude"], unique=False)

    op.create_table(
        "disaster_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "disaster_type",
            sa.Enum(
                "FLOOD",
                "EARTHQUAKE",
                "FIRE",
                "CYCLONE",
                "LANDSLIDE",
                "INDUSTRIAL",
                "MEDICAL_EMERGENCY",
                "OTHER",
                name="disaster_type",
            ),
            nullable=False,
        ),
        sa.Column(
            "severity",
            sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="severity_level"),
            server_default="MEDIUM",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "REPORTED",
                "VERIFIED",
                "ACTIVE",
                "CONTAINED",
                "RESOLVED",
                "FALSE_ALARM",
                name="disaster_status",
            ),
            server_default="REPORTED",
            nullable=False,
        ),
        sa.Column("location_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reported_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("verified_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "affected_population_estimate",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("impact_radius_km", sa.Numeric(precision=7, scale=2), nullable=True),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(event_code)) >= 3",
            name=op.f("ck_disaster_events_event_code_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(title)) >= 3",
            name=op.f("ck_disaster_events_title_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(description)) >= 5",
            name=op.f("ck_disaster_events_description_min_length"),
        ),
        sa.CheckConstraint(
            "affected_population_estimate >= 0",
            name=op.f("ck_disaster_events_affected_population_non_negative"),
        ),
        sa.CheckConstraint(
            "impact_radius_km IS NULL OR impact_radius_km > 0",
            name=op.f("ck_disaster_events_impact_radius_positive"),
        ),
        sa.CheckConstraint(
            "verified_at IS NULL OR is_verified = true",
            name=op.f("ck_disaster_events_verified_at_requires_verified"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_disaster_events_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reported_by_id"],
            ["users.id"],
            name=op.f("fk_disaster_events_reported_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_id"],
            ["users.id"],
            name=op.f("fk_disaster_events_verified_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_disaster_events")),
    )
    op.create_index(op.f("ix_disaster_events_event_code"), "disaster_events", ["event_code"], unique=True)
    op.create_index("ix_disaster_events_status_severity", "disaster_events", ["status", "severity"], unique=False)
    op.create_index("ix_disaster_events_type", "disaster_events", ["disaster_type"], unique=False)
    op.create_index("ix_disaster_events_location_id", "disaster_events", ["location_id"], unique=False)
    op.create_index("ix_disaster_events_reported_by_id", "disaster_events", ["reported_by_id"], unique=False)
    op.create_index("ix_disaster_events_occurred_at", "disaster_events", ["occurred_at"], unique=False)

    op.create_table(
        "rescue_teams",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("team_code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "specialization",
            sa.Enum(
                "SEARCH_AND_RESCUE",
                "MEDICAL",
                "FIRE_SUPPRESSION",
                "WATER_RESCUE",
                "LOGISTICS",
                "AIR_SUPPORT",
                name="team_specialization",
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "AVAILABLE",
                "DEPLOYED",
                "OFF_DUTY",
                "MAINTENANCE",
                name="team_status",
            ),
            server_default="AVAILABLE",
            nullable=False,
        ),
        sa.Column("leader_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("base_location_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("capacity", sa.Integer(), server_default=sa.text("6"), nullable=False),
        sa.Column("active_members_count", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("vehicle_type", sa.String(length=80), nullable=True),
        sa.Column("contact_radio_channel", sa.String(length=40), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(team_code)) >= 3",
            name=op.f("ck_rescue_teams_team_code_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(name)) >= 2",
            name=op.f("ck_rescue_teams_name_min_length"),
        ),
        sa.CheckConstraint("capacity >= 1", name=op.f("ck_rescue_teams_capacity_positive")),
        sa.CheckConstraint(
            "active_members_count >= 0 AND active_members_count <= capacity",
            name=op.f("ck_rescue_teams_members_within_capacity"),
        ),
        sa.ForeignKeyConstraint(
            ["base_location_id"],
            ["locations.id"],
            name=op.f("fk_rescue_teams_base_location_id_locations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["leader_id"],
            ["users.id"],
            name=op.f("fk_rescue_teams_leader_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rescue_teams")),
    )
    op.create_index(op.f("ix_rescue_teams_team_code"), "rescue_teams", ["team_code"], unique=True)
    op.create_index(op.f("ix_rescue_teams_name"), "rescue_teams", ["name"], unique=True)
    op.create_index("ix_rescue_teams_status_specialization", "rescue_teams", ["status", "specialization"], unique=False)
    op.create_index("ix_rescue_teams_leader_id", "rescue_teams", ["leader_id"], unique=False)
    op.create_index("ix_rescue_teams_base_location_id", "rescue_teams", ["base_location_id"], unique=False)

    op.create_table(
        "sos_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_code", sa.String(length=32), nullable=False),
        sa.Column("requester_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("disaster_event_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("location_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("emergency_type", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("people_count", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "urgency",
            sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="sos_urgency"),
            server_default="HIGH",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "TRIAGED",
                "DISPATCHED",
                "IN_PROGRESS",
                "RESCUED",
                "CLOSED",
                "CANCELLED",
                name="sos_status",
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("priority_score", sa.Integer(), server_default=sa.text("50"), nullable=False),
        sa.Column("contact_phone", sa.String(length=20), nullable=True),
        sa.Column("trapped_indoors", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "medical_assistance_needed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(request_code)) >= 3",
            name=op.f("ck_sos_requests_request_code_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(emergency_type)) >= 2",
            name=op.f("ck_sos_requests_emergency_type_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(description)) >= 5",
            name=op.f("ck_sos_requests_description_min_length"),
        ),
        sa.CheckConstraint(
            "people_count >= 1 AND people_count <= 10000",
            name=op.f("ck_sos_requests_people_count_range"),
        ),
        sa.CheckConstraint(
            "priority_score >= 0 AND priority_score <= 100",
            name=op.f("ck_sos_requests_priority_score_range"),
        ),
        sa.ForeignKeyConstraint(
            ["disaster_event_id"],
            ["disaster_events.id"],
            name=op.f("fk_sos_requests_disaster_event_id_disaster_events"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_sos_requests_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["users.id"],
            name=op.f("fk_sos_requests_requester_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sos_requests")),
    )
    op.create_index(op.f("ix_sos_requests_request_code"), "sos_requests", ["request_code"], unique=True)
    op.create_index("ix_sos_requests_status_urgency", "sos_requests", ["status", "urgency"], unique=False)
    op.create_index("ix_sos_requests_requester_id", "sos_requests", ["requester_id"], unique=False)
    op.create_index("ix_sos_requests_disaster_event_id", "sos_requests", ["disaster_event_id"], unique=False)
    op.create_index("ix_sos_requests_location_id", "sos_requests", ["location_id"], unique=False)
    op.create_index("ix_sos_requests_created_at", "sos_requests", ["created_at"], unique=False)

    op.create_table(
        "rescue_assignments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("assignment_code", sa.String(length=32), nullable=False),
        sa.Column("sos_request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rescue_team_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("disaster_event_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("assigned_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "ASSIGNED",
                "EN_ROUTE",
                "ON_SITE",
                "IN_PROGRESS",
                "COMPLETED",
                "ABORTED",
                name="assignment_status",
            ),
            server_default="ASSIGNED",
            nullable=False,
        ),
        sa.Column("priority_rank", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column("people_rescued", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "dispatched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("arrived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(assignment_code)) >= 3",
            name=op.f("ck_rescue_assignments_assignment_code_min_length"),
        ),
        sa.CheckConstraint(
            "priority_rank >= 1",
            name=op.f("ck_rescue_assignments_priority_rank_positive"),
        ),
        sa.CheckConstraint(
            "people_rescued >= 0",
            name=op.f("ck_rescue_assignments_people_rescued_non_negative"),
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR status IN ('COMPLETED', 'ABORTED')",
            name=op.f("ck_rescue_assignments_completed_at_terminal_status"),
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_id"],
            ["users.id"],
            name=op.f("fk_rescue_assignments_assigned_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["disaster_event_id"],
            ["disaster_events.id"],
            name=op.f("fk_rescue_assignments_disaster_event_id_disaster_events"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["rescue_team_id"],
            ["rescue_teams.id"],
            name=op.f("fk_rescue_assignments_rescue_team_id_rescue_teams"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sos_request_id"],
            ["sos_requests.id"],
            name=op.f("fk_rescue_assignments_sos_request_id_sos_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rescue_assignments")),
        sa.UniqueConstraint(
            "sos_request_id",
            "rescue_team_id",
            name=op.f("uq_rescue_assignments_sos_team"),
        ),
    )
    op.create_index(
        op.f("ix_rescue_assignments_assignment_code"),
        "rescue_assignments",
        ["assignment_code"],
        unique=True,
    )
    op.create_index("ix_rescue_assignments_status", "rescue_assignments", ["status"], unique=False)
    op.create_index(
        "ix_rescue_assignments_sos_request_id",
        "rescue_assignments",
        ["sos_request_id"],
        unique=False,
    )
    op.create_index(
        "ix_rescue_assignments_rescue_team_id",
        "rescue_assignments",
        ["rescue_team_id"],
        unique=False,
    )
    op.create_index(
        "ix_rescue_assignments_disaster_event_id",
        "rescue_assignments",
        ["disaster_event_id"],
        unique=False,
    )
    op.create_index(
        "ix_rescue_assignments_assigned_by_id",
        "rescue_assignments",
        ["assigned_by_id"],
        unique=False,
    )

    op.create_table(
        "status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "entity_type",
            sa.Enum(
                "DISASTER_EVENT",
                "SOS_REQUEST",
                "RESCUE_TEAM",
                "RESCUE_ASSIGNMENT",
                name="tracked_entity_type",
            ),
            nullable=False,
        ),
        sa.Column("disaster_event_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("sos_request_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("rescue_team_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("rescue_assignment_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("changed_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("previous_status", sa.String(length=40), nullable=True),
        sa.Column("new_status", sa.String(length=40), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(new_status)) >= 2",
            name=op.f("ck_status_history_new_status_min_length"),
        ),
        sa.CheckConstraint(
            "((CASE WHEN disaster_event_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN sos_request_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN rescue_team_id IS NOT NULL THEN 1 ELSE 0 END) + "
            "(CASE WHEN rescue_assignment_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
            name=op.f("ck_status_history_exactly_one_target_entity"),
        ),
        sa.CheckConstraint(
            "(entity_type = 'DISASTER_EVENT' AND disaster_event_id IS NOT NULL) OR "
            "(entity_type = 'SOS_REQUEST' AND sos_request_id IS NOT NULL) OR "
            "(entity_type = 'RESCUE_TEAM' AND rescue_team_id IS NOT NULL) OR "
            "(entity_type = 'RESCUE_ASSIGNMENT' AND rescue_assignment_id IS NOT NULL)",
            name=op.f("ck_status_history_entity_type_matches_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["users.id"],
            name=op.f("fk_status_history_changed_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["disaster_event_id"],
            ["disaster_events.id"],
            name=op.f("fk_status_history_disaster_event_id_disaster_events"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rescue_assignment_id"],
            ["rescue_assignments.id"],
            name=op.f("fk_status_history_rescue_assignment_id_rescue_assignments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rescue_team_id"],
            ["rescue_teams.id"],
            name=op.f("fk_status_history_rescue_team_id_rescue_teams"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sos_request_id"],
            ["sos_requests.id"],
            name=op.f("fk_status_history_sos_request_id_sos_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_status_history")),
    )
    op.create_index("ix_status_history_entity_created", "status_history", ["entity_type", "created_at"], unique=False)
    op.create_index("ix_status_history_disaster_event_id", "status_history", ["disaster_event_id"], unique=False)
    op.create_index("ix_status_history_sos_request_id", "status_history", ["sos_request_id"], unique=False)
    op.create_index("ix_status_history_rescue_team_id", "status_history", ["rescue_team_id"], unique=False)
    op.create_index("ix_status_history_rescue_assignment_id", "status_history", ["rescue_assignment_id"], unique=False)
    op.create_index("ix_status_history_changed_by_id", "status_history", ["changed_by_id"], unique=False)

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("disaster_event_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("sos_request_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("rescue_assignment_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "notification_type",
            sa.Enum(
                "SOS_ALERT",
                "ASSIGNMENT_UPDATE",
                "DISASTER_VERIFIED",
                "RESCUE_COMPLETED",
                "SYSTEM_NOTICE",
                name="notification_type",
            ),
            nullable=False,
        ),
        sa.Column(
            "channel",
            sa.Enum("IN_APP", "EMAIL", "SMS", "PUSH", name="notification_channel"),
            server_default="IN_APP",
            nullable=False,
        ),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(title)) >= 2",
            name=op.f("ck_notifications_title_min_length"),
        ),
        sa.CheckConstraint(
            "length(trim(message)) >= 2",
            name=op.f("ck_notifications_message_min_length"),
        ),
        sa.CheckConstraint(
            "(is_read = false AND read_at IS NULL) OR (is_read = true AND read_at IS NOT NULL)",
            name=op.f("ck_notifications_read_state_consistency"),
        ),
        sa.ForeignKeyConstraint(
            ["disaster_event_id"],
            ["disaster_events.id"],
            name=op.f("fk_notifications_disaster_event_id_disaster_events"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["rescue_assignment_id"],
            ["rescue_assignments.id"],
            name=op.f("fk_notifications_rescue_assignment_id_rescue_assignments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sos_request_id"],
            ["sos_requests.id"],
            name=op.f("fk_notifications_sos_request_id_sos_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_notifications_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    op.create_index("ix_notifications_user_read_created", "notifications", ["user_id", "is_read", "created_at"], unique=False)
    op.create_index("ix_notifications_type", "notifications", ["notification_type"], unique=False)
    op.create_index("ix_notifications_sos_request_id", "notifications", ["sos_request_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notifications_sos_request_id", table_name="notifications")
    op.drop_index("ix_notifications_type", table_name="notifications")
    op.drop_index("ix_notifications_user_read_created", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_status_history_changed_by_id", table_name="status_history")
    op.drop_index("ix_status_history_rescue_assignment_id", table_name="status_history")
    op.drop_index("ix_status_history_rescue_team_id", table_name="status_history")
    op.drop_index("ix_status_history_sos_request_id", table_name="status_history")
    op.drop_index("ix_status_history_disaster_event_id", table_name="status_history")
    op.drop_index("ix_status_history_entity_created", table_name="status_history")
    op.drop_table("status_history")

    op.drop_index("ix_rescue_assignments_assigned_by_id", table_name="rescue_assignments")
    op.drop_index("ix_rescue_assignments_disaster_event_id", table_name="rescue_assignments")
    op.drop_index("ix_rescue_assignments_rescue_team_id", table_name="rescue_assignments")
    op.drop_index("ix_rescue_assignments_sos_request_id", table_name="rescue_assignments")
    op.drop_index("ix_rescue_assignments_status", table_name="rescue_assignments")
    op.drop_index(op.f("ix_rescue_assignments_assignment_code"), table_name="rescue_assignments")
    op.drop_table("rescue_assignments")

    op.drop_index("ix_sos_requests_created_at", table_name="sos_requests")
    op.drop_index("ix_sos_requests_location_id", table_name="sos_requests")
    op.drop_index("ix_sos_requests_disaster_event_id", table_name="sos_requests")
    op.drop_index("ix_sos_requests_requester_id", table_name="sos_requests")
    op.drop_index("ix_sos_requests_status_urgency", table_name="sos_requests")
    op.drop_index(op.f("ix_sos_requests_request_code"), table_name="sos_requests")
    op.drop_table("sos_requests")

    op.drop_index("ix_rescue_teams_base_location_id", table_name="rescue_teams")
    op.drop_index("ix_rescue_teams_leader_id", table_name="rescue_teams")
    op.drop_index("ix_rescue_teams_status_specialization", table_name="rescue_teams")
    op.drop_index(op.f("ix_rescue_teams_name"), table_name="rescue_teams")
    op.drop_index(op.f("ix_rescue_teams_team_code"), table_name="rescue_teams")
    op.drop_table("rescue_teams")

    op.drop_index("ix_disaster_events_occurred_at", table_name="disaster_events")
    op.drop_index("ix_disaster_events_reported_by_id", table_name="disaster_events")
    op.drop_index("ix_disaster_events_location_id", table_name="disaster_events")
    op.drop_index("ix_disaster_events_type", table_name="disaster_events")
    op.drop_index("ix_disaster_events_status_severity", table_name="disaster_events")
    op.drop_index(op.f("ix_disaster_events_event_code"), table_name="disaster_events")
    op.drop_table("disaster_events")

    op.drop_index("ix_locations_lat_lon", table_name="locations")
    op.drop_index("ix_locations_zone_code", table_name="locations")
    op.drop_index("ix_locations_city_state", table_name="locations")
    op.drop_table("locations")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_role_active")
        batch_op.drop_constraint(op.f("ck_users_phone_number_min_length"), type_="check")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("phone_number")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for enum_name in (
            "notification_channel",
            "notification_type",
            "tracked_entity_type",
            "assignment_status",
            "sos_status",
            "sos_urgency",
            "team_status",
            "team_specialization",
            "disaster_status",
            "severity_level",
            "disaster_type",
        ):
            sa.Enum(name=enum_name).drop(bind, checkfirst=True)
