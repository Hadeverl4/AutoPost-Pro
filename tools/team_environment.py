import argparse
import importlib.util
import json
import os
import platform
import secrets
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple


MIN_PYTHON = (3, 9)
MAX_PYTHON_EXCLUSIVE = (3, 13)

REQUIRED_IMPORTS = {
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
    "jinja2": "jinja2",
    "pandas": "pandas",
    "openpyxl": "openpyxl",
    "sqlalchemy": "sqlalchemy",
    "alembic": "alembic",
    "psycopg": "psycopg",
    "python-dotenv": "dotenv",
    "argon2-cffi": "argon2",
    "itsdangerous": "itsdangerous",
    "playwright": "playwright.sync_api",
    "google-genai": "google.genai",
}

REQUIRED_PROJECT_FILES = (
    "main.py",
    "requirements.txt",
    "web/index.html",
    "packaging/danh_sach_video.xlsx",
)

RUNTIME_DIRECTORIES = (
    "uploads",
    "logs",
    "screenshots",
)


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


def env_flag(values: Dict[str, str], name: str, default: bool = False) -> bool:
    raw = values.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def ensure_runtime_directories(root: Path) -> List[str]:
    created: List[str] = []
    for relative in RUNTIME_DIRECTORIES:
        path = root / relative
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            created.append(relative)
    return created


def ensure_env_file(root: Path) -> Tuple[Path, bool]:
    target = root / ".env"
    if target.exists():
        return target, False

    source = root / ".env.example"
    if not source.exists():
        raise FileNotFoundError(".env.example not found")

    text = source.read_text(encoding="utf-8")
    secret = secrets.token_urlsafe(48)
    text = text.replace(
        "AUTH_SESSION_SECRET=replace-with-a-long-random-secret",
        "AUTH_SESSION_SECRET={}".format(secret),
    )
    target.write_text(text, encoding="utf-8")
    return target, True


def chrome_candidates() -> List[Path]:
    candidates: List[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    program_files = os.environ.get("PROGRAMFILES")
    program_files_x86 = os.environ.get("PROGRAMFILES(X86)")

    for base in (local_app_data, program_files, program_files_x86):
        if base:
            candidates.append(
                Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
            )
    return candidates


def find_chrome() -> Optional[Path]:
    if platform.system().lower() != "windows":
        return None
    for candidate in chrome_candidates():
        if candidate.exists():
            return candidate
    chrome_on_path = shutil.which("chrome") or shutil.which("chrome.exe")
    return Path(chrome_on_path) if chrome_on_path else None


def missing_imports() -> List[str]:
    missing: List[str] = []
    for package_name, module_name in REQUIRED_IMPORTS.items():
        try:
            if importlib.util.find_spec(module_name) is None:
                missing.append(package_name)
        except Exception:
            missing.append(package_name)
    return missing


def python_supported() -> bool:
    current = sys.version_info[:2]
    return MIN_PYTHON <= current < MAX_PYTHON_EXCLUSIVE


def check_database(
    env_values: Dict[str, str],
    root: Optional[Path] = None,
) -> Tuple[bool, Optional[str]]:
    database_required = (
        env_flag(env_values, "AUTH_ENFORCE", False)
        or env_flag(env_values, "PUBLISH_RUNTIME_ENABLED", False)
    )
    if not database_required:
        return True, None

    database_url = env_values.get("DATABASE_URL", "").strip()
    if not database_url:
        return False, "DATABASE_URL is empty while database-backed features are enabled."

    previous_timeout = os.environ.get("PGCONNECT_TIMEOUT")
    os.environ["PGCONNECT_TIMEOUT"] = "2"
    try:
        from alembic.config import Config as AlembicConfig
        from alembic.script import ScriptDirectory
        from sqlalchemy import create_engine, inspect

        engine = create_engine(database_url, pool_pre_ping=True, future=True)
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
                inspector = inspect(connection)
                tables = set(inspector.get_table_names(schema="public"))
                if "alembic_version" not in tables:
                    return False, (
                        "PostgreSQL is reachable but the AutoPost schema is not migrated. "
                        "Run Setup_Database.bat."
                    )

                migration_root = root or project_root()
                alembic_config = AlembicConfig(str(migration_root / "alembic.ini"))
                alembic_config.set_main_option(
                    "script_location",
                    str(migration_root / "migrations"),
                )
                expected = set(ScriptDirectory.from_config(alembic_config).get_heads())
                current = set(
                    str(item)
                    for item in connection.exec_driver_sql(
                        "SELECT version_num FROM alembic_version"
                    ).scalars().all()
                )
                if current != expected:
                    return False, (
                        "PostgreSQL migration is not at head. Current={} Expected={}. "
                        "Run Setup_Database.bat."
                    ).format(sorted(current), sorted(expected))
        finally:
            engine.dispose()
        return True, None
    except Exception as error:
        return False, str(error)
    finally:
        if previous_timeout is None:
            os.environ.pop("PGCONNECT_TIMEOUT", None)
        else:
            os.environ["PGCONNECT_TIMEOUT"] = previous_timeout


def build_report(root: Path) -> Dict[str, object]:
    env_path = root / ".env"
    env_values = parse_env_file(env_path)
    blockers: List[str] = []
    warnings: List[str] = []
    info: List[str] = []

    if not python_supported():
        blockers.append(
            "Python {}.{} is not supported; use Python 3.9-3.12 (3.11 recommended).".format(
                sys.version_info.major,
                sys.version_info.minor,
            )
        )

    missing = missing_imports()
    if missing:
        blockers.append(
            "Missing Python dependencies: {}. Run Setup_AutoPost.bat.".format(
                ", ".join(missing)
            )
        )

    missing_files = [
        relative for relative in REQUIRED_PROJECT_FILES if not (root / relative).exists()
    ]
    if missing_files:
        blockers.append(
            "Missing project files: {}.".format(", ".join(missing_files))
        )

    if not env_path.exists():
        blockers.append(".env is missing. Run Setup_AutoPost.bat.")

    chrome = find_chrome()
    if chrome is None:
        warnings.append(
            "Google Chrome was not found. Dashboard/AI can still run, but browser automation and profile setup need Chrome."
        )
    else:
        info.append("Chrome: {}".format(chrome))

    api_key = env_values.get("GEMINI_API_KEY", "").strip()
    ai_settings_path = root / "core" / "ai_settings.json"
    if not api_key and ai_settings_path.exists():
        try:
            ai_saved = json.loads(ai_settings_path.read_text(encoding="utf-8"))
            api_key = str(ai_saved.get("api_key") or "").strip()
        except Exception:
            pass
    if not api_key:
        warnings.append(
            "Gemini API key is not configured yet. The app can start; configure it in Settings before AI testing."
        )

    profiles = [
        path
        for path in root.glob("browser_profile*")
        if path.is_dir() and path.name != "browser_profile_template"
    ]
    if not profiles:
        warnings.append(
            "No local browser profile exists yet. Each teammate must create and log in to their own profile before publishing tests."
        )
    else:
        info.append(
            "Local browser profiles: {}".format(
                ", ".join(sorted(path.name for path in profiles))
            )
        )

    database_ok, database_error = check_database(env_values, root=root)
    if not database_ok:
        blockers.append(
            "Database-backed features are enabled but PostgreSQL is unavailable: {}".format(
                database_error
            )
        )
    elif not (
        env_flag(env_values, "AUTH_ENFORCE", False)
        or env_flag(env_values, "PUBLISH_RUNTIME_ENABLED", False)
    ):
        info.append(
            "Database-backed startup features are disabled; app will start in compatibility mode without PostgreSQL."
        )

    if not env_flag(env_values, "PUBLISH_RUNTIME_ENABLED", False):
        info.append("Durable publishing runtime is OFF (safe default).")
    if not env_flag(env_values, "PUBLISH_EXECUTION_ENABLED", False):
        info.append("Real publishing execution is OFF (safe default).")

    return {
        "ok": not blockers,
        "python": "{}.{}.{}".format(
            sys.version_info.major,
            sys.version_info.minor,
            sys.version_info.micro,
        ),
        "python_executable": sys.executable,
        "blockers": blockers,
        "warnings": warnings,
        "info": info,
    }


def print_report(report: Dict[str, object]) -> None:
    print("")
    print("============================================================")
    print(" AutoPost Pro - Team Environment Check")
    print("============================================================")
    print("Python: {} ({})".format(report["python"], report["python_executable"]))

    blockers = list(report["blockers"])
    warnings = list(report["warnings"])
    info = list(report["info"])

    if blockers:
        print("")
        print("[BLOCKERS]")
        for item in blockers:
            print("  [X] {}".format(item))

    if warnings:
        print("")
        print("[WARNINGS]")
        for item in warnings:
            print("  [!] {}".format(item))

    if info:
        print("")
        print("[INFO]")
        for item in info:
            print("  [i] {}".format(item))

    print("")
    if report["ok"]:
        print("[OK] Core environment is ready. AutoPost Pro can start.")
    else:
        print("[FAILED] Fix the blockers above before starting AutoPost Pro.")
    print("============================================================")


def prepare(root: Path) -> Dict[str, object]:
    env_path, env_created = ensure_env_file(root)
    created_dirs = ensure_runtime_directories(root)
    report = build_report(root)
    report["env_path"] = str(env_path)
    report["env_created"] = env_created
    report["created_directories"] = created_dirs
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="AutoPost Pro team environment helper")
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Create safe local config/runtime directories before checking.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of the human report.",
    )
    args = parser.parse_args()

    root = project_root()
    try:
        report = prepare(root) if args.prepare else build_report(root)
    except Exception as error:
        report = {
            "ok": False,
            "python": "{}.{}.{}".format(
                sys.version_info.major,
                sys.version_info.minor,
                sys.version_info.micro,
            ),
            "python_executable": sys.executable,
            "blockers": ["Environment preparation failed: {}".format(error)],
            "warnings": [],
            "info": [],
        }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if args.prepare:
            if report.get("env_created"):
                print("[SETUP] Created .env with a unique local session secret.")
            else:
                print("[SETUP] Existing .env preserved.")
            created_dirs = report.get("created_directories") or []
            if created_dirs:
                print("[SETUP] Created directories: {}".format(", ".join(created_dirs)))
        print_report(report)

    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
