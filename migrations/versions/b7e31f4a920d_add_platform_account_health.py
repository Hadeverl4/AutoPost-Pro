"""add platform account health circuit breaker fields

Revision ID: b7e31f4a920d
Revises: f2d8a4b7c901
Create Date: 2026-09-20 15:20:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7e31f4a920d"
down_revision: Union[str, Sequence[str], None] = "f2d8a4b7c901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "platform_accounts",
        sa.Column("health_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "platform_accounts",
        sa.Column(
            "health_details",
            sa.JSON(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
    )
    op.add_column(
        "platform_accounts",
        sa.Column(
            "consecutive_failures",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "platform_accounts",
        sa.Column("health_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "platform_accounts",
        sa.Column("blocked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("platform_accounts", "blocked_at")
    op.drop_column("platform_accounts", "health_checked_at")
    op.drop_column("platform_accounts", "consecutive_failures")
    op.drop_column("platform_accounts", "health_details")
    op.drop_column("platform_accounts", "health_reason")
