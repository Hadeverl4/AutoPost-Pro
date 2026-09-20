import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.auth.service import authenticate_user
from core.db.base import Base
from tools.database_setup import (
    build_database_url,
    create_initial_admin,
    masked_database_url,
    parse_env_file,
    setup_database,
    update_env_values,
)


class DatabaseSetupHelpersTests(unittest.TestCase):
    def test_database_url_encodes_credentials(self):
        url = build_database_url(
            "auto post",
            "p@ss:/?# word",
            "127.0.0.1",
            5432,
            "autopost_pro",
        )
        self.assertIn("auto%20post", url)
        self.assertIn("p%40ss%3A%2F%3F%23%20word", url)
        self.assertEqual(
            masked_database_url(url),
            "postgresql+psycopg://auto post:***@127.0.0.1:5432/autopost_pro",
        )

    def test_update_env_preserves_unrelated_values_and_forces_safe_execution_flag(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text(
                "# keep me\n"
                "GEMINI_API_KEY=local-secret\n"
                "AUTH_ENFORCE=false\n"
                "PUBLISH_RUNTIME_ENABLED=false\n"
                "PUBLISH_EXECUTION_ENABLED=true\n",
                encoding="utf-8",
            )

            update_env_values(
                env_path,
                {
                    "DATABASE_URL": "postgresql+psycopg://example",
                    "AUTH_ENFORCE": "true",
                    "PUBLISH_RUNTIME_ENABLED": "true",
                    "PUBLISH_EXECUTION_ENABLED": "false",
                },
            )

            text = env_path.read_text(encoding="utf-8")
            values = parse_env_file(env_path)
            self.assertIn("# keep me", text)
            self.assertEqual(values["GEMINI_API_KEY"], "local-secret")
            self.assertEqual(values["AUTH_ENFORCE"], "true")
            self.assertEqual(values["PUBLISH_RUNTIME_ENABLED"], "true")
            self.assertEqual(values["PUBLISH_EXECUTION_ENABLED"], "false")
            self.assertEqual(
                values["DATABASE_URL"],
                "postgresql+psycopg://example",
            )

    def test_create_initial_admin_hashes_password_and_authenticates(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "auth.sqlite3"
            database_url = "sqlite+pysqlite:///{}".format(
                str(db_path).replace("\\", "/")
            )
            engine = create_engine(database_url, future=True)
            Base.metadata.create_all(engine)
            engine.dispose()

            result = create_initial_admin(
                database_url,
                "admin@example.com",
                "strong-password-123",
                "Team Admin",
            )
            self.assertEqual(result, "created")

            auth_engine = create_engine(database_url, future=True)
            try:
                SessionLocal = sessionmaker(bind=auth_engine, future=True)
                with SessionLocal() as db:
                    principal = authenticate_user(
                        db,
                        "admin@example.com",
                        "strong-password-123",
                    )
                    self.assertIsNotNone(principal)
                    self.assertEqual(principal.role_name, "ADMIN")
            finally:
                auth_engine.dispose()


class DatabaseSetupFlowTests(unittest.TestCase):
    def _args(self):
        return SimpleNamespace(
            host="127.0.0.1",
            port=5432,
            admin_database="postgres",
            admin_user="postgres",
            app_database="autopost_pro",
            app_user="autopost",
            initial_admin_email="admin@example.com",
            initial_admin_name="Administrator",
            enable_auth=True,
            enable_runtime=True,
        )

    def test_unreachable_postgres_does_not_modify_env(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            env_path = root / ".env"
            original = (
                "DATABASE_URL=postgresql+psycopg://autopost:autopost@127.0.0.1:5432/autopost_pro\n"
                "AUTH_ENFORCE=false\n"
                "PUBLISH_RUNTIME_ENABLED=false\n"
                "PUBLISH_EXECUTION_ENABLED=false\n"
            )
            env_path.write_text(original, encoding="utf-8")

            with (
                patch("tools.database_setup.project_root", return_value=root),
                patch(
                    "tools.database_setup.database_status",
                    return_value={
                        "connected": False,
                        "migrations_current": False,
                        "error": "connection refused",
                    },
                ),
                patch("tools.database_setup.postgres_reachable", return_value=False),
            ):
                exit_code = setup_database(self._args())

            self.assertEqual(exit_code, 21)
            self.assertEqual(env_path.read_text(encoding="utf-8"), original)

    def test_successful_existing_database_enables_auth_runtime_but_not_execution(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            env_path = root / ".env"
            database_url = (
                "postgresql+psycopg://autopost:secret@127.0.0.1:5432/autopost_pro"
            )
            env_path.write_text(
                "DATABASE_URL={}\n"
                "AUTH_ENFORCE=false\n"
                "PUBLISH_RUNTIME_ENABLED=false\n"
                "PUBLISH_EXECUTION_ENABLED=false\n"
                "AUTOPOST_BOOTSTRAP_ADMIN_EMAIL=\n"
                "AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD=\n".format(database_url),
                encoding="utf-8",
            )
            ready = {
                "connected": True,
                "migrations_current": True,
                "database_url": masked_database_url(database_url),
                "current_revisions": ["head"],
                "expected_revisions": ["head"],
                "table_count": 19,
                "user_count": 1,
                "error": None,
            }

            with (
                patch("tools.database_setup.project_root", return_value=root),
                patch("tools.database_setup.database_status", return_value=ready),
                patch("tools.database_setup.run_migrations") as run_migrations,
                patch(
                    "tools.database_setup.create_initial_admin",
                    return_value="created",
                ),
                patch.dict(
                    os.environ,
                    {"AUTOPOST_INITIAL_ADMIN_PASSWORD": "test-admin-password-123"},
                ),
            ):
                exit_code = setup_database(self._args())

            self.assertEqual(exit_code, 0)
            run_migrations.assert_called_once_with(root, database_url)
            values = parse_env_file(env_path)
            self.assertEqual(values["AUTH_ENFORCE"], "true")
            self.assertEqual(values["PUBLISH_RUNTIME_ENABLED"], "true")
            self.assertEqual(values["PUBLISH_EXECUTION_ENABLED"], "false")
            self.assertEqual(values["AUTOPOST_BOOTSTRAP_ADMIN_EMAIL"], "")
            self.assertEqual(values["AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD"], "")

    def test_admin_failure_keeps_database_credentials_but_features_safe(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            env_path = root / ".env"
            database_url = (
                "postgresql+psycopg://autopost:secret@127.0.0.1:5432/autopost_pro"
            )
            env_path.write_text(
                "DATABASE_URL={}\n"
                "AUTH_ENFORCE=true\n"
                "PUBLISH_RUNTIME_ENABLED=true\n"
                "PUBLISH_EXECUTION_ENABLED=true\n".format(database_url),
                encoding="utf-8",
            )
            ready = {
                "connected": True,
                "migrations_current": True,
                "database_url": masked_database_url(database_url),
                "current_revisions": ["head"],
                "expected_revisions": ["head"],
                "table_count": 19,
                "user_count": 0,
                "error": None,
            }

            with (
                patch("tools.database_setup.project_root", return_value=root),
                patch("tools.database_setup.database_status", return_value=ready),
                patch("tools.database_setup.run_migrations"),
                patch(
                    "tools.database_setup.create_initial_admin",
                    side_effect=ValueError("synthetic admin failure"),
                ),
                patch.dict(
                    os.environ,
                    {"AUTOPOST_INITIAL_ADMIN_PASSWORD": "test-admin-password-123"},
                ),
            ):
                exit_code = setup_database(self._args())

            self.assertEqual(exit_code, 29)
            values = parse_env_file(env_path)
            self.assertEqual(values["DATABASE_URL"], database_url)
            self.assertEqual(values["AUTH_ENFORCE"], "false")
            self.assertEqual(values["PUBLISH_RUNTIME_ENABLED"], "false")
            self.assertEqual(values["PUBLISH_EXECUTION_ENABLED"], "false")


if __name__ == "__main__":
    unittest.main()
