"""Safely migrate only the explicitly approved, isolated AutoPost QA database.

Run interactively from a local PowerShell terminal. Password is never a command
argument or persisted in a project file; it is inherited by the Alembic child
process as PGPASSWORD for the duration of that process only.
"""

import getpass
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Tuple

import psycopg
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory

QA_HOST = "127.0.0.1"
QA_PORT = 5432
QA_USER = "autopost_qa"
QA_DATABASE = "autopost_klcn_qa"
QA_URL_NO_PASSWORD = (
    "postgresql+psycopg://autopost_qa@127.0.0.1:5432/autopost_klcn_qa"
)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def validate_identity(identity: Tuple[str, str, str, bool]) -> None:
    """Reject wrong database, wrong owner, wrong user and superuser login."""
    user, db_name, owner, is_superuser = identity
    if (user, db_name, owner) != (QA_USER, QA_DATABASE, QA_USER):
        raise ValueError("QA connection identity/ownership mismatch; NO MIGRATION.")
    if is_superuser:
        raise ValueError("QA role must not be a PostgreSQL superuser; NO MIGRATION.")


def expected_heads() -> Tuple[str, ...]:
    config = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    heads = tuple(ScriptDirectory.from_config(config).get_heads())
    if len(heads) != 1:
        raise ValueError("Expected exactly one Alembic source head; NO MIGRATION.")
    return heads


def qa_state(password: str) -> Dict[str, object]:
    """Read only. Fail closed unless this is the exact isolated QA database."""
    with psycopg.connect(
        host=QA_HOST, port=QA_PORT, dbname=QA_DATABASE,
        user=QA_USER, password=password, connect_timeout=5
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_user, current_database(), "
                "pg_catalog.pg_get_userbyid(d.datdba), "
                "(SELECT r.rolsuper FROM pg_catalog.pg_roles r "
                "WHERE r.rolname = current_user) "
                "FROM pg_catalog.pg_database d "
                "WHERE d.datname = current_database()"
            )
            identity = cursor.fetchone()
            if identity is None:
                raise ValueError("QA identity check returned no database row.")
            validate_identity(identity)
            cursor.execute(
                "SELECT COUNT(*) FROM pg_catalog.pg_class AS c "
                "JOIN pg_catalog.pg_namespace AS n ON c.relnamespace = n.oid "
                "WHERE n.nspname = 'public' "
                "AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')"
            )
            public_objects = int(cursor.fetchone()[0])
            cursor.execute(
                "SELECT COUNT(*) FROM pg_catalog.pg_namespace "
                "WHERE nspname <> 'public' "
                "AND nspname <> 'information_schema' "
                "AND nspname NOT LIKE 'pg_%'"
            )
            other_schemas = int(cursor.fetchone()[0])
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_tables "
                "WHERE schemaname = 'public' AND tablename = 'alembic_version')"
            )
            has_alembic = bool(cursor.fetchone()[0])
            revisions = []
            if has_alembic:
                cursor.execute("SELECT version_num FROM public.alembic_version")
                revisions = [str(row[0]) for row in cursor.fetchall()]
            return {
                "public_objects": public_objects,
                "other_schemas": other_schemas,
                "revisions": revisions,
            }


def validate_empty_state(state: Dict[str, object]) -> None:
    if state["public_objects"] != 0 or state["other_schemas"] != 0 or state["revisions"]:
        raise ValueError("QA database is not empty. No automatic retry/migration.")


def main() -> int:
    print("AutoPost Pro — ISOLATED QA DATABASE MIGRATION")
    print("Target: autopost_qa@127.0.0.1:5432/autopost_klcn_qa")
    print("Production/default database autopost_pro will NOT be accessed.")
    try:
        heads = expected_heads()
        print("Expected source head:", heads[0])
        password = getpass.getpass("Local password for autopost_qa (hidden): ")
        if not password:
            print("[ABORT] Empty password; database unchanged.")
            return 2
        state = qa_state(password)
        print("Verified QA identity, owner, non-superuser login.")
        print("Public objects:", state["public_objects"],
              "| extra schemas:", state["other_schemas"])
        if state["revisions"] == list(heads):
            print("[PASS] QA database is already at migration head; no write.")
            return 0
        validate_empty_state(state)
        phrase = input("Type MIGRATE autopost_klcn_qa to create QA tables: ").strip()
        if phrase != "MIGRATE autopost_klcn_qa":
            print("[ABORT] Confirmation mismatch; database unchanged.")
            return 2
        environment = os.environ.copy()
        environment["DATABASE_URL"] = QA_URL_NO_PASSWORD
        environment["PGPASSWORD"] = password
        environment["PUBLISH_RUNTIME_ENABLED"] = "false"
        environment["PUBLISH_EXECUTION_ENABLED"] = "false"
        print("[RUN] Alembic upgrade head on verified isolated QA target only.")
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(PROJECT_ROOT), env=environment, check=False
        )
        environment.pop("PGPASSWORD", None)
        if result.returncode != 0:
            print("[FAILED] Alembic exited", result.returncode,
                  "- do not retry blindly; database may be partially migrated.")
            return 3
        after = qa_state(password)
        if sorted(after["revisions"]) != sorted(heads) or after["public_objects"] == 0:
            print("[FAILED] Database schema/head did not validate; stop.")
            return 4
        print("[PASS] QA migrated to:", ", ".join(after["revisions"]))
        print("[PASS] Public schema objects:", after["public_objects"])
        print("[SAFE] No .env or other database changed by this tool.")
        return 0
    except (Exception, KeyboardInterrupt) as error:
        # Do not print libpq/SQLAlchemy exceptions; they may contain connection details.
        print("[ABORT] Safety check or migration verification failed:",
              type(error).__name__, "- inspect locally without sharing secrets.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
