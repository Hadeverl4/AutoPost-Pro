"""Staging-only Cloud Session Alembic revision.

This revision is intentionally outside migrations/versions to avoid changing the
existing AutoPost PostgreSQL migration head. It is NOT automatically discovered.
An isolated migration runner/config must be reviewed before execution.
"""
from alembic import op
import sqlalchemy as sa

revision = "cloud_sessions_0001"
down_revision = None
branch_labels = ("autopost_cloud_staging",)
depends_on = None


def upgrade():
    op.create_table(
        "cloud_auth_codes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_id", sa.String(80), nullable=False),
        sa.Column("redirect_uri", sa.String(512), nullable=False),
        sa.Column("code_challenge", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "cloud_auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.String(128), nullable=False),
        sa.Column("refresh_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_cloud_auth_sessions_user", "cloud_auth_sessions", ["user_id"])
    op.create_index("ix_cloud_auth_sessions_family", "cloud_auth_sessions", ["family_id"])


def downgrade():
    # Destructive rollback deliberately prohibited until a separate
    # data-preserving/backup-reviewed rollback plan is approved.
    raise RuntimeError("Cloud staging migration rollback requires manual review.")
