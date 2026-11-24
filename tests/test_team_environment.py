import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.team_environment import (
    build_report,
    check_database,
    ensure_env_file,
    ensure_runtime_directories,
    parse_env_file,
)


ENV_TEMPLATE = """DATABASE_URL=postgresql+psycopg://autopost:autopost@127.0.0.1:5432/autopost_pro
AUTH_ENFORCE=false
AUTH_SESSION_SECRET=replace-with-a-long-random-secret
PUBLISH_RUNTIME_ENABLED=false
PUBLISH_EXECUTION_ENABLED=false
GEMINI_API_KEY=
"""


def create_required_files(root: Path) -> None:
    for relative in (
        "main.py",
        "requirements.txt",
        "web/index.html",
        "packaging/danh_sach_video.xlsx",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test", encoding="utf-8")


class TeamEnvironmentPrepareTests(unittest.TestCase):
    def test_prepare_env_generates_unique_secret_and_runtime_directories(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / ".env.example").write_text(ENV_TEMPLATE, encoding="utf-8")

            env_path, created = ensure_env_file(root)
            created_dirs = ensure_runtime_directories(root)

            self.assertTrue(created)
            self.assertEqual(env_path, root / ".env")
            values = parse_env_file(env_path)
            self.assertNotEqual(
                values["AUTH_SESSION_SECRET"],
                "replace-with-a-long-random-secret",
            )
            self.assertGreater(len(values["AUTH_SESSION_SECRET"]), 30)
            self.assertEqual(
                set(created_dirs),
                {"uploads", "logs", "screenshots"},
            )
            self.assertTrue(all((root / name).is_dir() for name in created_dirs))

    def test_existing_env_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / ".env.example").write_text(ENV_TEMPLATE, encoding="utf-8")
            original = "AUTH_SESSION_SECRET=keep-this-secret\nGEMINI_API_KEY=local-key\n"
            (root / ".env").write_text(original, encoding="utf-8")

            env_path, created = ensure_env_file(root)

            self.assertFalse(created)
            self.assertEqual(env_path.read_text(encoding="utf-8"), original)


class TeamEnvironmentReportTests(unittest.TestCase):
    def test_database_preflight_rejects_stale_migration_revision(self):
        class FakeResult:
            def __init__(self, values=None):
                self.values = values or []

            def scalars(self):
                return self

            def all(self):
                return list(self.values)

        class FakeConnection:
            def exec_driver_sql(self, statement):
                if "version_num" in statement:
                    return FakeResult(["old_revision"])
                return FakeResult()

        class ConnectionContext:
            def __enter__(self):
                return FakeConnection()

            def __exit__(self, exc_type, exc, tb):
                return False

        class FakeEngine:
            def connect(self):
                return ConnectionContext()

            def dispose(self):
                return None

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "alembic.ini").write_text("[alembic]\n", encoding="utf-8")
            (root / "migrations").mkdir()
            env_values = {
                "AUTH_ENFORCE": "true",
                "PUBLISH_RUNTIME_ENABLED": "false",
                "DATABASE_URL": "postgresql+psycopg://example",
            }

            with (
                patch("sqlalchemy.create_engine", return_value=FakeEngine()),
                patch(
                    "sqlalchemy.inspect",
                    return_value=SimpleNamespace(
                        get_table_names=lambda schema=None: ["alembic_version"]
                    ),
                ),
                patch(
                    "alembic.script.ScriptDirectory.from_config",
                    return_value=SimpleNamespace(get_heads=lambda: ["new_revision"]),
                ),
            ):
                ok, error = check_database(env_values, root=root)

            self.assertFalse(ok)
            self.assertIn("not at head", error)
            self.assertIn("old_revision", error)
            self.assertIn("new_revision", error)

    def test_missing_optional_configuration_is_warning_not_start_blocker(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            create_required_files(root)
            (root / ".env").write_text(
                ENV_TEMPLATE.replace(
                    "replace-with-a-long-random-secret",
                    "test-secret-value",
                ),
                encoding="utf-8",
            )

            with (
                patch("tools.team_environment.python_supported", return_value=True),
                patch("tools.team_environment.missing_imports", return_value=[]),
                patch("tools.team_environment.find_chrome", return_value=None),
                patch(
                    "tools.team_environment.check_database",
                    return_value=(True, None),
                ),
            ):
                report = build_report(root)

            self.assertTrue(report["ok"])
            self.assertEqual(report["blockers"], [])
            warning_text = " ".join(report["warnings"])
            self.assertIn("Chrome", warning_text)
            self.assertIn("Gemini", warning_text)
            self.assertIn("browser profile", warning_text)

    def test_missing_dependency_and_project_file_are_blockers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / ".env").write_text(
                "AUTH_ENFORCE=false\nPUBLISH_RUNTIME_ENABLED=false\n",
                encoding="utf-8",
            )

            with (
                patch("tools.team_environment.python_supported", return_value=True),
                patch(
                    "tools.team_environment.missing_imports",
                    return_value=["playwright"],
                ),
                patch("tools.team_environment.find_chrome", return_value=None),
                patch(
                    "tools.team_environment.check_database",
                    return_value=(True, None),
                ),
            ):
                report = build_report(root)

            self.assertFalse(report["ok"])
            blocker_text = " ".join(report["blockers"])
            self.assertIn("playwright", blocker_text)
            self.assertIn("main.py", blocker_text)

    def test_database_becomes_blocker_when_required_and_unavailable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            create_required_files(root)
            (root / ".env").write_text(
                "AUTH_ENFORCE=true\n"
                "PUBLISH_RUNTIME_ENABLED=false\n"
                "PUBLISH_EXECUTION_ENABLED=false\n"
                "DATABASE_URL=postgresql+psycopg://invalid\n",
                encoding="utf-8",
            )

            with (
                patch("tools.team_environment.python_supported", return_value=True),
                patch("tools.team_environment.missing_imports", return_value=[]),
                patch(
                    "tools.team_environment.find_chrome",
                    return_value=Path("C:/Chrome/chrome.exe"),
                ),
                patch(
                    "tools.team_environment.check_database",
                    return_value=(False, "connection refused"),
                ),
            ):
                report = build_report(root)

            self.assertFalse(report["ok"])
            self.assertIn(
                "connection refused",
                " ".join(report["blockers"]),
            )


if __name__ == "__main__":
    unittest.main()
