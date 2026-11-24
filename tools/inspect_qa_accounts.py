"""Read-only inventory of the isolated AutoPost QA users (owner-operated).

Run: .\\.venv\\Scripts\\python.exe -m tools.inspect_qa_accounts
Never prints or persists credentials/password hashes.
"""
import getpass

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from tools.migrate_qa_database import QA_URL_NO_PASSWORD, validate_identity


def inspect_accounts(password: str):
    engine = create_engine(
        QA_URL_NO_PASSWORD,
        connect_args={"password": password, "connect_timeout": 5},
        future=True,
    )
    try:
        with engine.connect() as connection:
            identity = connection.execute(text(
                "SELECT current_user, current_database(), "
                "pg_catalog.pg_get_userbyid(d.datdba), "
                "(SELECT r.rolsuper FROM pg_catalog.pg_roles r "
                "WHERE r.rolname = current_user) "
                "FROM pg_catalog.pg_database d "
                "WHERE d.datname = current_database()"
            )).one()
            validate_identity(tuple(identity))
            counts = connection.execute(text(
                "SELECT r.name, count(*) AS total "
                "FROM users u JOIN roles r ON r.id=u.role_id "
                "GROUP BY r.name ORDER BY r.name"
            )).all()
            target = connection.execute(text(
                "SELECT r.name, u.is_active "
                "FROM users u JOIN roles r ON r.id=u.role_id "
                "WHERE lower(u.email)=:email LIMIT 1"
            ), {"email": "qa-admin-01@example.invalid"}).first()
            total = connection.execute(text("SELECT count(*) FROM users")).scalar_one()
            return total, [(str(role), count) for role, count in counts], (
                None if target is None else (str(target[0]), bool(target[1]))
            )
    finally:
        engine.dispose()


def main():
    print("Target: isolated Windows QA database only; no writes.")
    password = getpass.getpass("QA PostgreSQL password (hidden): ")
    if not password:
        print("No password supplied; stopped.")
        return 2
    try:
        total, roles, target = inspect_accounts(password)
    except (SQLAlchemyError, ValueError) as exc:
        print("Read-only QA check stopped:", type(exc).__name__)
        return 2
    finally:
        del password
    print("Total accounts:", total)
    print("Counts by role:", roles)
    print("qa-admin-01@example.invalid:", "NOT FOUND" if target is None else
          f"FOUND / role={target[0]} / active={target[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
