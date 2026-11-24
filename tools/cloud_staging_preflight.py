"""Fail-closed validation for a dedicated Cloud staging migration target.

Does not connect to PostgreSQL or perform migrations.
"""
from urllib.parse import unquote, urlsplit


def validate_staging_target(database_url, expected_database, expected_user):
    if not database_url or not expected_database or not expected_user:
        raise ValueError("Explicit staging URL, database and role are required.")
    parsed = urlsplit(database_url)
    if parsed.scheme not in ("postgresql", "postgresql+psycopg"):
        raise ValueError("PostgreSQL is required.")
    database = unquote(parsed.path.lstrip("/"))
    username = unquote(parsed.username or "")
    if not database or database != expected_database or username != expected_user:
        raise ValueError("Staging database identity mismatch.")
    if database in ("autopost_pro", "autopost_klcn_qa") or username in ("postgres", "autopost", "autopost_qa"):
        raise ValueError("Existing databases and privileged roles are prohibited.")
    if not database.startswith("autopost_cloud_staging_") or not username.startswith("autopost_cloud_staging_"):
        raise ValueError("Dedicated staging naming convention required.")
    if parsed.hostname is None or parsed.port is None:
        raise ValueError("Explicit host and port are required.")
    if parsed.query or parsed.fragment:
        raise ValueError("Connection options must be managed separately.")
    return {"database": database, "user": username, "host": parsed.hostname, "port": parsed.port}
