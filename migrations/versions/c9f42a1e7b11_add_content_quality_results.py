"""add content quality results

Revision ID: c9f42a1e7b11
Revises: a488ab672eba
Create Date: 2026-09-20 11:40:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9f42a1e7b11"
down_revision: Union[str, Sequence[str], None] = "a488ab672eba"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "content_quality_results",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("content_item_id", sa.Uuid(), nullable=False),
        sa.Column("content_version_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_key", sa.String(length=64), nullable=False),
        sa.Column("algorithm_name", sa.String(length=128), nullable=False),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False),
        sa.Column("relevance_score", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("keyword_coverage", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("platform_compliance", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("overall_score", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("keywords", sa.JSON(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["content_item_id"], ["content_items.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["content_version_id"], ["content_versions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("evaluation_key"),
    )
    op.create_index(
        op.f("ix_content_quality_results_content_item_id"),
        "content_quality_results",
        ["content_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_quality_results_content_version_id"),
        "content_quality_results",
        ["content_version_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_quality_results_evaluation_key"),
        "content_quality_results",
        ["evaluation_key"],
        unique=True,
    )
    op.create_index(
        op.f("ix_content_quality_results_overall_score"),
        "content_quality_results",
        ["overall_score"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_quality_results_status"),
        "content_quality_results",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_content_quality_results_created_at"),
        "content_quality_results",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_content_quality_results_created_at"),
        table_name="content_quality_results",
    )
    op.drop_index(
        op.f("ix_content_quality_results_status"),
        table_name="content_quality_results",
    )
    op.drop_index(
        op.f("ix_content_quality_results_overall_score"),
        table_name="content_quality_results",
    )
    op.drop_index(
        op.f("ix_content_quality_results_evaluation_key"),
        table_name="content_quality_results",
    )
    op.drop_index(
        op.f("ix_content_quality_results_content_version_id"),
        table_name="content_quality_results",
    )
    op.drop_index(
        op.f("ix_content_quality_results_content_item_id"),
        table_name="content_quality_results",
    )
    op.drop_table("content_quality_results")
