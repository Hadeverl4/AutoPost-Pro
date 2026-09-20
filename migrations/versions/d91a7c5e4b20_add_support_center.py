"""add support ticket and chat workflow

Revision ID: d91a7c5e4b20
Revises: b7e31f4a920d
Create Date: 2026-09-20 19:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d91a7c5e4b20"
down_revision: Union[str, Sequence[str], None] = "b7e31f4a920d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_to_user_id", sa.Uuid(), nullable=True),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("escalated_to_role", sa.String(length=64), nullable=True),
        sa.Column("related_entity_type", sa.String(length=64), nullable=True),
        sa.Column("related_entity_id", sa.Uuid(), nullable=True),
        sa.Column("diagnostic_context", sa.JSON(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_support_tickets_created_by_user_id"),
        "support_tickets",
        ["created_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_assigned_to_user_id"),
        "support_tickets",
        ["assigned_to_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_category"),
        "support_tickets",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_priority"),
        "support_tickets",
        ["priority"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_status"),
        "support_tickets",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_escalated_to_role"),
        "support_tickets",
        ["escalated_to_role"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_related_entity_type"),
        "support_tickets",
        ["related_entity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_tickets_related_entity_id"),
        "support_tickets",
        ["related_entity_id"],
        unique=False,
    )

    op.create_table(
        "support_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("sender_user_id", sa.Uuid(), nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["sender_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["support_tickets.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_support_messages_ticket_id"),
        "support_messages",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_messages_sender_user_id"),
        "support_messages",
        ["sender_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_messages_visibility"),
        "support_messages",
        ["visibility"],
        unique=False,
    )
    op.create_index(
        op.f("ix_support_messages_created_at"),
        "support_messages",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_support_messages_created_at"), table_name="support_messages")
    op.drop_index(op.f("ix_support_messages_visibility"), table_name="support_messages")
    op.drop_index(op.f("ix_support_messages_sender_user_id"), table_name="support_messages")
    op.drop_index(op.f("ix_support_messages_ticket_id"), table_name="support_messages")
    op.drop_table("support_messages")

    op.drop_index(op.f("ix_support_tickets_related_entity_id"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_related_entity_type"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_escalated_to_role"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_status"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_priority"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_category"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_assigned_to_user_id"), table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_created_by_user_id"), table_name="support_tickets")
    op.drop_table("support_tickets")
