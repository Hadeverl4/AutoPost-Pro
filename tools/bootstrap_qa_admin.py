"""Owner-operated QA-only ADMIN bootstrap; never changes production or .env.

Run in a local PowerShell terminal using:
  .\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin
Passwords are entered via getpass. No command-line or file secrets.
"""

import getpass

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, selectinload

from core.auth.permissions import ROLE_PERMISSIONS
from core.auth.service import create_user, get_user_by_email
from core.db.models import Role, User
from tools.migrate_qa_database import (
    QA_DATABASE, QA_URL_NO_PASSWORD, QA_USER, validate_identity,
)
from tools.run_qa_server import verify_migrated_state

QA_ADMIN_EMAIL = "qa-admin-01@example.invalid"
QA_ADMIN_NAME = "QA Administrator"
CONFIRMATION = "CREATE QA ADMIN"


def validate_admin_password(password: str, confirmation: str, db_password: str) -> None:
    if len(password) < 16 or len(password) > 256:
        raise ValueError("QA ADMIN password must be 16-256 characters.")
    if password != confirmation:
        raise ValueError("QA ADMIN passwords do not match.")
    if password == db_password:
        raise ValueError("Do not reuse the PostgreSQL password for QA ADMIN.")


def verify_qa_session(db: Session) -> None:
    row = db.execute(text(
        "SELECT current_user, current_database(), "
        "pg_catalog.pg_get_userbyid(d.datdba), "
        "(SELECT r.rolsuper FROM pg_catalog.pg_roles r "
        "WHERE r.rolname = current_user) "
        "FROM pg_catalog.pg_database d "
        "WHERE d.datname = current_database()"
    )).one()
    validate_identity(tuple(row))


def preflight_admin_state(db: Session) -> str:
    """Read-only check; existing accounts are never promoted/overwritten."""
    verify_qa_session(db)
    role = db.scalar(
        select(Role).options(selectinload(Role.permissions)).where(Role.name == "ADMIN")
    )
    if role is None:
        raise ValueError("ADMIN role is missing; refusing to modify RBAC tables.")
    permissions = {p.code for p in role.permissions}
    if not ROLE_PERMISSIONS["ADMIN"].issubset(permissions):
        raise ValueError("ADMIN role lacks required seeded permissions.")
    existing = get_user_by_email(db, QA_ADMIN_EMAIL)
    if existing is not None:
        if existing.role is not None and existing.role.name == "ADMIN" and existing.is_active:
            return "existing"
        raise ValueError("QA ADMIN email belongs to another or inactive account.")
    another_admin = db.scalar(
        select(User.id).join(Role, User.role_id == Role.id)
        .where(Role.name == "ADMIN").limit(1)
    )
    if another_admin is not None:
        raise ValueError("An ADMIN account already exists in QA; refusing duplicate.")
    return "ready"


def create_qa_admin(db_password: str, admin_password: str) -> str:
    """Create only the fixed QA ADMIN user, after identity and RBAC checks."""
    engine = create_engine(
        QA_URL_NO_PASSWORD,
        connect_args={"password": db_password, "connect_timeout": 5},
        pool_pre_ping=True, future=True,
    )
    try:
        with Session(engine, future=True) as db:
            state = preflight_admin_state(db)
            if state == "existing":
                return "existing"
            user = create_user(
                db, QA_ADMIN_EMAIL, admin_password, "ADMIN", QA_ADMIN_NAME
            )
            if user.role is None or user.role.name != "ADMIN" or not user.is_active:
                raise ValueError("QA ADMIN account verification failed.")
        with Session(engine, future=True) as db:
            verify_qa_session(db)
            verified = get_user_by_email(db, QA_ADMIN_EMAIL)
            if verified is None or not verified.is_active or verified.role.name != "ADMIN":
                raise ValueError("QA ADMIN persisted verification failed.")
        return "created"
    finally:
        engine.dispose()


def main() -> int:
    print("AutoPost Pro — QA-only ADMIN bootstrap")
    print("Target: {}@127.0.0.1:5432/{}".format(QA_USER, QA_DATABASE))
    print("New account: {} (ADMIN)".format(QA_ADMIN_EMAIL))
    print("Only the isolated QA database may be modified.")
    try:
        db_password = getpass.getpass("PostgreSQL autopost_qa password (hidden): ")
        if not db_password:
            print("[ABORT] Empty PostgreSQL password; no changes.")
            return 2
        state = verify_migrated_state(db_password)
        print("[PASS] QA identity, owner and Alembic revision verified.")
        print("[INFO] Public objects:", state["public_objects"])
        # Confirm account collision/roles BEFORE requesting ADMIN credentials.
        engine = create_engine(
            QA_URL_NO_PASSWORD,
            connect_args={"password": db_password, "connect_timeout": 5},
            pool_pre_ping=True, future=True,
        )
        try:
            with Session(engine, future=True) as db:
                status = preflight_admin_state(db)
        finally:
            engine.dispose()
        if status == "existing":
            print("[PASS] QA ADMIN already exists and is active; no changes.")
            return 0
        admin_password = getpass.getpass("NEW QA ADMIN password (16+ chars, hidden): ")
        confirmation = getpass.getpass("Confirm NEW QA ADMIN password (hidden): ")
        try:
            validate_admin_password(admin_password, confirmation, db_password)
        except ValueError as error:
            # Only these hard-coded validation messages are safe to display.
            # Do not expose database/SQLAlchemy/provider exception text or secrets.
            print("[ABORT]", str(error), "No account was created.")
            return 2
        phrase = input("Type CREATE QA ADMIN to create one QA account: ").strip()
        if phrase != CONFIRMATION:
            print("[ABORT] Confirmation mismatch; no changes.")
            return 2
        result = create_qa_admin(db_password, admin_password)
        if result == "created":
            print("[PASS] Created QA-only ADMIN account:", QA_ADMIN_EMAIL)
        else:
            print("[PASS] QA ADMIN already exists; no changes.")
        print("[SAFE] No .env, autopost_pro, passwords or other accounts modified.")
        return 0
    except (Exception, KeyboardInterrupt) as error:
        # Never print provider exceptions or credentials; only exception type.
        print("[ABORT] QA-only bootstrap did not complete:", type(error).__name__)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
