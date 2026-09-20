import argparse
import getpass
import json
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, Optional
from urllib.parse import quote

import psycopg
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from psycopg import sql
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5432
DEFAULT_ADMIN_USER = "postgres"
DEFAULT_ADMIN_DATABASE = "postgres"
DEFAULT_APP_USER = "autopost"
DEFAULT_APP_DATABASE = "autopost_pro"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def parse_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def update_env_values(path: Path, updates: Dict[str, str]) -> None:
    if not path.exists():
        raise FileNotFoundError(
            ".env is missing. Run Setup_AutoPost.bat before Setup_Database.bat."
        )

    original = path.read_text(encoding="utf-8")
    lines = original.splitlines()
    remaining = dict(updates)
    rendered = []

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key in remaining:
                rendered.append("{}={}".format(key, remaining.pop(key)))
                continue
        rendered.append(line)

    if remaining:
        if rendered and rendered[-1].strip():
            rendered.append("")
        rendered.append("# Database setup managed values")
        for key, value in remaining.items():
            rendered.append("{}={}".format(key, value))

    path.write_text("\n".join(rendered) + "\n", encoding="utf-8")


def build_database_url(
    user: str,
    password: str,
    host: str,
    port: int,
    database: str,
) -> str:
    return "postgresql+psycopg://{}:{}@{}:{}/{}".format(
        quote(user, safe=""),
        quote(password, safe=""),
        host,
        int(port),
        quote(database, safe=""),
    )


def masked_database_url(database_url: str) -> str:
    try:
        url = make_url(database_url)
        return url.render_as_string(hide_password=True)
    except Exception:
        return "<invalid DATABASE_URL>"


def postgres_reachable(host: str, port: int, timeout_seconds: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout_seconds):
            return True
    except OSError:
        return False


def expected_migration_heads(root: Path) -> Iterable[str]:
    config = AlembicConfig(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    return tuple(ScriptDirectory.from_config(config).get_heads())


def database_status(root: Path, database_url: str) -> Dict[str, object]:
    status: Dict[str, object] = {
        "connected": False,
        "migrations_current": False,
        "database_url": masked_database_url(database_url),
        "current_revisions": [],
        "expected_revisions": list(expected_migration_heads(root)),
        "table_count": 0,
        "user_count": None,
        "error": None,
    }
    if not database_url.strip():
        status["error"] = "DATABASE_URL is empty."
        return status

    previous_timeout = os.environ.get("PGCONNECT_TIMEOUT")
    os.environ["PGCONNECT_TIMEOUT"] = "2"
    engine = None
    try:
        engine = create_engine(database_url, pool_pre_ping=True, future=True)
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
            status["connected"] = True

            tables = connection.exec_driver_sql(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                """
            ).scalars().all()
            status["table_count"] = len(tables)

            if "alembic_version" not in tables:
                status["error"] = "Database exists but Alembic migrations have not been applied."
                return status

            revisions = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalars().all()
            status["current_revisions"] = sorted(str(item) for item in revisions)
            status["migrations_current"] = set(status["current_revisions"]) == set(
                status["expected_revisions"]
            )
            if not status["migrations_current"]:
                status["error"] = (
                    "Database migration is not at head. Current={} Expected={}".format(
                        status["current_revisions"],
                        status["expected_revisions"],
                    )
                )
                return status

            if "users" in tables:
                status["user_count"] = int(
                    connection.exec_driver_sql("SELECT COUNT(*) FROM users").scalar_one()
                )
    except Exception as error:
        status["error"] = str(error) or error.__class__.__name__
    finally:
        if engine is not None:
            engine.dispose()
        if previous_timeout is None:
            os.environ.pop("PGCONNECT_TIMEOUT", None)
        else:
            os.environ["PGCONNECT_TIMEOUT"] = previous_timeout

    return status


def provision_role_and_database(
    *,
    host: str,
    port: int,
    admin_database: str,
    admin_user: str,
    admin_password: str,
    app_database: str,
    app_user: str,
    app_password: str,
) -> None:
    connection = psycopg.connect(
        host=host,
        port=int(port),
        dbname=admin_database,
        user=admin_user,
        password=admin_password,
        connect_timeout=3,
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM pg_roles WHERE rolname = %s",
                (app_user,),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}").format(
                        sql.Identifier(app_user),
                        sql.Literal(app_password),
                    )
                )
            else:
                cursor.execute(
                    sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                        sql.Identifier(app_user),
                        sql.Literal(app_password),
                    )
                )

            cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (app_database,),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {}").format(
                        sql.Identifier(app_database),
                        sql.Identifier(app_user),
                    )
                )
            else:
                cursor.execute(
                    sql.SQL("ALTER DATABASE {} OWNER TO {}").format(
                        sql.Identifier(app_database),
                        sql.Identifier(app_user),
                    )
                )
    finally:
        connection.close()


def run_migrations(root: Path, database_url: str) -> None:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(root),
        env=environment,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Alembic migration failed with exit code {}.".format(result.returncode)
        )


def create_initial_admin(
    database_url: str,
    email: str,
    password: str,
    full_name: str,
) -> str:
    if not email.strip() or "@" not in email:
        raise ValueError("Initial admin email is invalid.")
    if len(password) < 10:
        raise ValueError("Initial admin password must contain at least 10 characters.")

    # Import after migrations exist so model/service imports never become part of
    # the provisioning path before the schema is ready.
    from core.auth.service import bootstrap_admin, get_user_by_email, seed_rbac

    engine = create_engine(database_url, pool_pre_ping=True, future=True)
    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )
    try:
        with SessionLocal() as db:
            seed_rbac(db)
            existing = get_user_by_email(db, email)
            if existing is not None:
                role_name = existing.role.name if existing.role else ""
                if role_name != "ADMIN":
                    raise ValueError(
                        "A user with this email already exists but is not ADMIN."
                    )
                return "existing"

            created = bootstrap_admin(
                db,
                email,
                password,
                full_name or "Administrator",
            )
            if created is None:
                raise RuntimeError("Initial admin was not created.")
            return "created"
    finally:
        engine.dispose()


def print_status(status: Dict[str, object]) -> None:
    print("")
    print("============================================================")
    print(" AutoPost Pro - Database Check")
    print("============================================================")
    print("Database: {}".format(status["database_url"]))
    if status["connected"]:
        print("[OK] PostgreSQL connection successful.")
        print("[INFO] Public tables: {}".format(status["table_count"]))
        if status["migrations_current"]:
            print(
                "[OK] Alembic revision is current: {}".format(
                    ", ".join(status["current_revisions"])
                )
            )
        else:
            print("[X] Migration is not current.")
        if status["user_count"] is not None:
            print("[INFO] AutoPost users: {}".format(status["user_count"]))
    else:
        print("[X] PostgreSQL connection failed.")

    if status.get("error"):
        print("[DETAIL] {}".format(status["error"]))
    print("============================================================")


def setup_database(args) -> int:
    root = project_root()
    env_path = root / ".env"
    if not env_path.exists():
        print("[ERROR] .env is missing. Run Setup_AutoPost.bat first.")
        return 20

    env_values = parse_env_file(env_path)
    current_url = env_values.get("DATABASE_URL", "").strip()

    if current_url:
        current = database_status(root, current_url)
        if current["connected"]:
            print("[INFO] Existing AutoPost database credentials are valid.")
            database_url = current_url
        else:
            database_url = ""
    else:
        database_url = ""

    if not database_url:
        if not postgres_reachable(args.host, args.port):
            print("")
            print("[BLOCKER] PostgreSQL Server is not reachable at {}:{}.".format(
                args.host,
                args.port,
            ))
            print(
                "Install/start PostgreSQL Server, remember the postgres admin password, "
                "then run Setup_Database.bat again."
            )
            print("No database settings were changed.")
            return 21

        admin_password = os.environ.get("AUTOPOST_DB_ADMIN_PASSWORD", "")
        if not admin_password:
            if not sys.stdin.isatty():
                print(
                    "[BLOCKER] PostgreSQL admin password is required. "
                    "Run Setup_Database.bat interactively."
                )
                return 22
            admin_password = getpass.getpass(
                "PostgreSQL admin password for '{}': ".format(args.admin_user)
            )

        app_password = secrets.token_urlsafe(30)
        print("[INFO] Provisioning local AutoPost database/user...")
        try:
            provision_role_and_database(
                host=args.host,
                port=args.port,
                admin_database=args.admin_database,
                admin_user=args.admin_user,
                admin_password=admin_password,
                app_database=args.app_database,
                app_user=args.app_user,
                app_password=app_password,
            )
        except Exception as error:
            print("[ERROR] PostgreSQL provisioning failed: {}".format(error))
            print("No .env feature flags were enabled.")
            return 23

        database_url = build_database_url(
            args.app_user,
            app_password,
            args.host,
            args.port,
            args.app_database,
        )

    print("[INFO] Running Alembic migrations...")
    try:
        run_migrations(root, database_url)
    except Exception as error:
        print("[ERROR] {}".format(error))
        print("No .env feature flags were enabled.")
        return 24

    migrated = database_status(root, database_url)
    if not migrated["connected"] or not migrated["migrations_current"]:
        print_status(migrated)
        print("[ERROR] Database validation failed after migration.")
        return 25

    # Persist the proven DB credential before asking for the application ADMIN.
    # If ADMIN creation is interrupted or mistyped, the next run can continue
    # with the same database without needing the PostgreSQL superuser again.
    # All feature/side-effect flags remain OFF until ADMIN setup succeeds.
    update_env_values(
        env_path,
        {
            "DATABASE_URL": database_url,
            "AUTH_ENFORCE": "false",
            "PUBLISH_RUNTIME_ENABLED": "false",
            "PUBLISH_EXECUTION_ENABLED": "false",
        },
    )

    admin_email = (
        os.environ.get("AUTOPOST_INITIAL_ADMIN_EMAIL", "").strip()
        or args.initial_admin_email.strip()
    )
    admin_password = os.environ.get("AUTOPOST_INITIAL_ADMIN_PASSWORD", "")
    admin_name = (
        os.environ.get("AUTOPOST_INITIAL_ADMIN_NAME", "").strip()
        or args.initial_admin_name.strip()
        or "Administrator"
    )

    if not admin_email:
        if not sys.stdin.isatty():
            print(
                "[BLOCKER] Initial AutoPost admin email is required. "
                "Run Setup_Database.bat interactively."
            )
            return 26
        admin_email = input("AutoPost initial ADMIN email: ").strip()

    if not admin_password:
        if not sys.stdin.isatty():
            print(
                "[BLOCKER] Initial AutoPost admin password is required. "
                "Run Setup_Database.bat interactively."
            )
            return 27
        admin_password = getpass.getpass("AutoPost initial ADMIN password: ")
        confirmation = getpass.getpass("Confirm ADMIN password: ")
        if admin_password != confirmation:
            print("[ERROR] ADMIN password confirmation does not match.")
            return 28

    try:
        admin_result = create_initial_admin(
            database_url,
            admin_email,
            admin_password,
            admin_name,
        )
    except Exception as error:
        print("[ERROR] Initial ADMIN setup failed: {}".format(error))
        print("Database/migrations are ready, but auth was not enabled.")
        return 29

    # Only flip feature flags after DB + migration + admin are all proven.
    update_env_values(
        env_path,
        {
            "DATABASE_URL": database_url,
            "AUTH_ENFORCE": "true" if args.enable_auth else "false",
            "PUBLISH_RUNTIME_ENABLED": "true" if args.enable_runtime else "false",
            "PUBLISH_EXECUTION_ENABLED": "false",
            "AUTOPOST_BOOTSTRAP_ADMIN_EMAIL": "",
            "AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD": "",
        },
    )

    final_status = database_status(root, database_url)
    print_status(final_status)
    print("")
    print("[OK] Database setup complete.")
    print("[OK] Initial ADMIN: {} ({})".format(admin_email, admin_result))
    print(
        "[SAFE] Real publishing execution remains OFF. "
        "PUBLISH_EXECUTION_ENABLED=false"
    )
    if args.enable_auth:
        print(
            "[OK] AUTH_ENFORCE=true. Persistent/support/admin routes enforce accounts; "
            "legacy tool access still follows GUEST_TOOL_ACCESS_ENABLED."
        )
    if args.enable_runtime:
        print(
            "[OK] PUBLISH_RUNTIME_ENABLED=true. Durable scheduler can run, "
            "but adapters cannot publish until execution is explicitly enabled."
        )
    print("[SECURITY] PostgreSQL admin password was not stored.")
    print("[SECURITY] AutoPost DB credential is stored only in local gitignored .env.")
    return 0


def check_database_command() -> int:
    root = project_root()
    env_values = parse_env_file(root / ".env")
    status = database_status(root, env_values.get("DATABASE_URL", ""))
    print_status(status)
    return 0 if status["connected"] and status["migrations_current"] else 2


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Provision/check the AutoPost Pro PostgreSQL database."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--setup", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--admin-user", default=DEFAULT_ADMIN_USER)
    parser.add_argument("--admin-database", default=DEFAULT_ADMIN_DATABASE)
    parser.add_argument("--app-user", default=DEFAULT_APP_USER)
    parser.add_argument("--app-database", default=DEFAULT_APP_DATABASE)
    parser.add_argument("--initial-admin-email", default="")
    parser.add_argument("--initial-admin-name", default="Administrator")
    parser.add_argument("--enable-auth", action="store_true")
    parser.add_argument("--enable-runtime", action="store_true")
    args = parser.parse_args()

    if args.check:
        return check_database_command()
    return setup_database(args)


if __name__ == "__main__":
    raise SystemExit(main())
