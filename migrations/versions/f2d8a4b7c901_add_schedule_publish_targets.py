"""add schedule publish targets

Revision ID: f2d8a4b7c901
Revises: c9f42a1e7b11
Create Date: 2026-09-20 12:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2d8a4b7c901"
down_revision: Union[str, Sequence[str], None] = "c9f42a1e7b11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "schedule_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), nullable=False),
        sa.Column("platform_account_id", sa.Uuid(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("target_options", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["schedule_id"],
            ["schedules.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["platform_account_id"],
            ["platform_accounts.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "schedule_id",
            "platform_account_id",
            name="uq_schedule_target_account",
        ),
    )
    op.create_index(
        op.f("ix_schedule_targets_schedule_id"),
        "schedule_targets",
        ["schedule_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_schedule_targets_platform_account_id"),
        "schedule_targets",
        ["platform_account_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_schedule_targets_platform_account_id"),
        table_name="schedule_targets",
    )
    op.drop_index(
        op.f("ix_schedule_targets_schedule_id"),
        table_name="schedule_targets",
    )
    op.drop_table("schedule_targets")
