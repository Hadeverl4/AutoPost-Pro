"""Read-only Cloud staging migration readiness inspection.

Never executes schema changes. Credentials come from environment variables,
not arguments or logs. This is intentionally NOT a migration executor.
"""
import os
from sqlalchemy import create_engine, text
from tools.cloud_staging_preflight import validate_staging_target
from tools.cloud_staging_identity import verify_connected_staging


def inspect_readiness(connection, *, database_url, expected_database, expected_user):
    identity = verify_connected_staging(
        connection, database_url=database_url,
        expected_database=expected_database, expected_user=expected_user
    )
    # Verify the legacy users table exists, since cloud tables refer to users.id.
    users_present = connection.execute(text(
        "SELECT to_regclass('public.users') IS NOT NULL"
    )).scalar_one()
    # Refuse partial Cloud schema to avoid accidental unsafe re-application.
    cloud_tables = connection.execute(text(
        "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public' "
        "AND tablename IN ('cloud_auth_codes', 'cloud_auth_sessions') ORDER BY tablename"
    )).scalars().all()
    if connection.in_transaction():
        connection.rollback()
    if not users_present:
        raise ValueError("Missing public.users; Cloud auth migration not ready.")
    if cloud_tables:
        raise ValueError("Cloud auth tables already exist; manual schema review required.")
    return {"database": identity["database"], "owner_verified": True,
            "users_table_verified": True, "cloud_tables_absent": True,
            "action": "MANUAL_REVIEW_REQUIRED_BEFORE_MIGRATION"}


def main():
    url = os.environ.get("AUTOPOST_CLOUD_STAGING_DATABASE_URL", "")
    db = os.environ.get("AUTOPOST_CLOUD_STAGING_DB_NAME", "")
    user = os.environ.get("AUTOPOST_CLOUD_STAGING_DB_USER", "")
    validate_staging_target(url, db, user)
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as conn:
            result = inspect_readiness(
                conn, database_url=url, expected_database=db, expected_user=user
            )
        print("Cloud staging read-only preflight PASS:", result["action"])
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid leaking database URLs, credentials, or driver traceback.
        print("Cloud staging read-only preflight BLOCKED:", type(exc).__name__)
        raise SystemExit(2)
