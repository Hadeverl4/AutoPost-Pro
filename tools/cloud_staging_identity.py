"""Read-only PostgreSQL identity check, never provisions or migrates databases."""
from sqlalchemy import text
from sqlalchemy.engine import make_url
from tools.cloud_staging_preflight import validate_staging_target


IDENTITY_SQL = text("""
SELECT current_user AS login_role,
       current_database() AS database_name,
       pg_get_userbyid(d.datdba) AS owner,
       r.rolsuper AS is_superuser
FROM pg_database AS d
JOIN pg_roles AS r ON r.rolname = current_user
WHERE d.datname = current_database()
""")


def verify_connected_staging(connection, *, database_url, expected_database, expected_user):
    """Verify both URL intent and live server identity. Never returns secrets."""
    validate_staging_target(database_url, expected_database, expected_user)
    if connection.dialect.name != "postgresql":
        raise ValueError("Live PostgreSQL connection required.")
    rows = connection.execute(IDENTITY_SQL).mappings().all()
    if len(rows) != 1:
        raise ValueError("Unable to verify database identity.")
    info = rows[0]
    if (info["login_role"] != expected_user or
            info["database_name"] != expected_database or
            info["owner"] != expected_user or info["is_superuser"] is not False):
        raise ValueError("Staging database identity or ownership mismatch.")
    if connection.in_transaction():
        connection.rollback()
    return {"database": expected_database, "user": expected_user, "owner_verified": True}
