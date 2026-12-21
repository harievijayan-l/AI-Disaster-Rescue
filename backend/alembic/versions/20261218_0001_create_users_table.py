"""Create users table with role enum and security constraints.

Revision ID: 20261218_0001
Revises:
Create Date: 2026-12-18 13:05:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261218_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role_enum = sa.Enum(
        "ADMIN",
        "OFFICER",
        "RESCUE_MEMBER",
        "CITIZEN",
        name="user_role",
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            user_role_enum,
            server_default="CITIZEN",
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "token_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(full_name)) >= 2",
            name=op.f("ck_users_full_name_min_length"),
        ),
        sa.CheckConstraint(
            "email = lower(trim(email)) AND email LIKE '%_@_%._%'",
            name=op.f("ck_users_email_normalized_and_valid"),
        ),
        sa.CheckConstraint(
            "hashed_password LIKE '$argon2%'",
            name=op.f("ck_users_hashed_password_argon2_format"),
        ),
        sa.CheckConstraint(
            "token_version >= 1",
            name=op.f("ck_users_token_version_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="user_role").drop(bind, checkfirst=True)
