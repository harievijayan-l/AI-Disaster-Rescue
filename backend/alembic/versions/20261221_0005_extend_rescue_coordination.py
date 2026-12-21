"""Extend rescue_teams with skills/equipment/live GPS and rescue_assignments with lifecycle fields.

Revision ID: 20261221_0005
Revises: 20261221_0004
Create Date: 2026-12-21 21:58:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0005"
down_revision: Union[str, Sequence[str], None] = "20261221_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for value in ("PENDING", "ACCEPTED", "CANCELLED"):
            op.execute(sa.text(f"ALTER TYPE assignment_status ADD VALUE IF NOT EXISTS '{value}'"))

    with op.batch_alter_table("rescue_teams") as batch_op:
        batch_op.add_column(sa.Column("contact_phone", sa.String(length=25), nullable=True))
        batch_op.add_column(
            sa.Column("skills_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("equipment_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False)
        )
        batch_op.add_column(sa.Column("current_latitude", sa.Numeric(precision=9, scale=6), nullable=True))
        batch_op.add_column(sa.Column("current_longitude", sa.Numeric(precision=9, scale=6), nullable=True))
        batch_op.add_column(sa.Column("location_updated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_check_constraint(
            op.f("ck_rescue_teams_current_latitude_range"),
            "current_latitude IS NULL OR (current_latitude >= -90.0 AND current_latitude <= 90.0)",
        )
        batch_op.create_check_constraint(
            op.f("ck_rescue_teams_current_longitude_range"),
            "current_longitude IS NULL OR (current_longitude >= -180.0 AND current_longitude <= 180.0)",
        )

    with op.batch_alter_table("rescue_assignments") as batch_op:
        batch_op.add_column(sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("accepted_by_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("cancelled_by_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("cancellation_reason", sa.Text(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_rescue_assignments_accepted_by_id_users"),
            "users",
            ["accepted_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_rescue_assignments_cancelled_by_id_users"),
            "users",
            ["cancelled_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.drop_constraint(
            op.f("ck_rescue_assignments_completed_at_terminal_status"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_rescue_assignments_completed_at_terminal_status"),
            "completed_at IS NULL OR status IN ('COMPLETED', 'ABORTED', 'CANCELLED')",
        )
        batch_op.create_check_constraint(
            op.f("ck_rescue_assignments_cancelled_requires_reason"),
            "status != 'CANCELLED' OR (cancellation_reason IS NOT NULL AND length(trim(cancellation_reason)) >= 5)",
        )
        if bind.dialect.name == "sqlite":
            batch_op.alter_column(
                "status",
                existing_type=sa.Enum(
                    "ASSIGNED",
                    "EN_ROUTE",
                    "ON_SITE",
                    "IN_PROGRESS",
                    "COMPLETED",
                    "ABORTED",
                    name="assignment_status",
                ),
                type_=sa.Enum(
                    "PENDING",
                    "ASSIGNED",
                    "ACCEPTED",
                    "EN_ROUTE",
                    "ON_SITE",
                    "IN_PROGRESS",
                    "COMPLETED",
                    "ABORTED",
                    "CANCELLED",
                    name="assignment_status",
                ),
                existing_nullable=False,
            )


def downgrade() -> None:
    with op.batch_alter_table("rescue_assignments") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_rescue_assignments_cancelled_requires_reason"),
            type_="check",
        )
        batch_op.drop_constraint(
            op.f("ck_rescue_assignments_completed_at_terminal_status"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_rescue_assignments_completed_at_terminal_status"),
            "completed_at IS NULL OR status IN ('COMPLETED', 'ABORTED')",
        )
        batch_op.drop_constraint(
            op.f("fk_rescue_assignments_cancelled_by_id_users"),
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            op.f("fk_rescue_assignments_accepted_by_id_users"),
            type_="foreignkey",
        )
        batch_op.drop_column("cancellation_reason")
        batch_op.drop_column("cancelled_by_id")
        batch_op.drop_column("cancelled_at")
        batch_op.drop_column("accepted_by_id")
        batch_op.drop_column("accepted_at")

    with op.batch_alter_table("rescue_teams") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_rescue_teams_current_longitude_range"),
            type_="check",
        )
        batch_op.drop_constraint(
            op.f("ck_rescue_teams_current_latitude_range"),
            type_="check",
        )
        batch_op.drop_column("location_updated_at")
        batch_op.drop_column("current_longitude")
        batch_op.drop_column("current_latitude")
        batch_op.drop_column("equipment_json")
        batch_op.drop_column("skills_json")
        batch_op.drop_column("contact_phone")
