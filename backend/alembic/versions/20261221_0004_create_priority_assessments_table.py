"""Create priority_assessments table for explainable prioritization and officer overrides.

Revision ID: 20261221_0004
Revises: 20261218_0003
Create Date: 2026-12-21 21:46:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0004"
down_revision: Union[str, Sequence[str], None] = "20261218_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "priority_assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("sos_request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("priority_score", sa.Integer(), nullable=False),
        sa.Column(
            "priority_category",
            sa.Enum("CRITICAL", "HIGH", "MEDIUM", "LOW", name="priority_category"),
            nullable=False,
        ),
        sa.Column("ai_predicted_level", sa.String(length=20), nullable=True),
        sa.Column("ai_model_name", sa.String(length=80), nullable=True),
        sa.Column("ai_model_scores_json", sa.Text(), nullable=True),
        sa.Column(
            "ai_used_fallback",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("fallback_reason", sa.String(length=255), nullable=True),
        sa.Column("reasons_json", sa.Text(), nullable=False),
        sa.Column("factor_breakdown_json", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.String(length=255), nullable=False),
        sa.Column(
            "is_override",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("overridden_by_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("override_reason", sa.Text(), nullable=True),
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
            "priority_score >= 0 AND priority_score <= 100",
            name=op.f("ck_priority_assessments_priority_score_range"),
        ),
        sa.CheckConstraint(
            "is_override = false OR (override_reason IS NOT NULL AND length(trim(override_reason)) >= 5)",
            name=op.f("ck_priority_assessments_override_requires_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["overridden_by_id"],
            ["users.id"],
            name=op.f("fk_priority_assessments_overridden_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sos_request_id"],
            ["sos_requests.id"],
            name=op.f("fk_priority_assessments_sos_request_id_sos_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_priority_assessments")),
    )
    op.create_index(
        "ix_priority_assessments_sos_created",
        "priority_assessments",
        ["sos_request_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_priority_assessments_category_score",
        "priority_assessments",
        ["priority_category", "priority_score"],
        unique=False,
    )
    op.create_index(
        "ix_priority_assessments_is_override",
        "priority_assessments",
        ["is_override"],
        unique=False,
    )
    op.create_index(
        "ix_priority_assessments_overridden_by_id",
        "priority_assessments",
        ["overridden_by_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_priority_assessments_overridden_by_id", table_name="priority_assessments")
    op.drop_index("ix_priority_assessments_is_override", table_name="priority_assessments")
    op.drop_index("ix_priority_assessments_category_score", table_name="priority_assessments")
    op.drop_index("ix_priority_assessments_sos_created", table_name="priority_assessments")
    op.drop_table("priority_assessments")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="priority_category").drop(bind, checkfirst=True)
