"""Create offline_messages table for software-level offline queue simulation.

Revision ID: 20261221_0006
Revises: 20261221_0005
Create Date: 2026-12-21 22:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0006"
down_revision: Union[str, Sequence[str], None] = "20261221_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "offline_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("client_message_id", sa.String(length=80), nullable=False),
        sa.Column("sender_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("message_type", sa.String(length=40), nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PENDING", "DELIVERED", "FAILED", name="offline_message_status"),
            server_default="DELIVERED",
            nullable=False,
        ),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(client_message_id)) >= 6",
            name=op.f("ck_offline_messages_client_msg_id_min_length"),
        ),
        sa.CheckConstraint(
            "retry_count >= 0",
            name=op.f("ck_offline_messages_retry_count_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["users.id"],
            name=op.f("fk_offline_messages_sender_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offline_messages")),
    )
    op.create_index(
        op.f("ix_offline_messages_client_message_id"),
        "offline_messages",
        ["client_message_id"],
        unique=True,
    )
    op.create_index(
        "ix_offline_messages_sender_created",
        "offline_messages",
        ["sender_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_offline_messages_status",
        "offline_messages",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_offline_messages_status", table_name="offline_messages")
    op.drop_index("ix_offline_messages_sender_created", table_name="offline_messages")
    op.drop_index(op.f("ix_offline_messages_client_message_id"), table_name="offline_messages")
    op.drop_table("offline_messages")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("DROP TYPE IF EXISTS offline_message_status"))
