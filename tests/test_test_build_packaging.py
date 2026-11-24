import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.runtime_paths as runtime_paths


ROOT = Path(__file__).resolve().parent.parent


class RuntimePathsTests(unittest.TestCase):
    def test_source_mode_uses_repo_root(self):
        self.assertEqual(runtime_paths.source_root(), ROOT)
        self.assertEqual(
            runtime_paths.resolve_app_data_root(frozen=False, environ={}),
            ROOT,
        )

    def test_frozen_mode_defaults_to_local_app_data(self):
        root = runtime_paths.resolve_app_data_root(
            frozen=True,
            environ={"LOCALAPPDATA": r"C:\Users\Tester\AppData\Local"},
        )
        self.assertEqual(
            root,
            Path(r"C:\Users\Tester\AppData\Local\AutoPostPro"),
        )

    def test_explicit_data_dir_override_wins(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            expected = Path(temp_dir).resolve()
            actual = runtime_paths.resolve_app_data_root(
                frozen=True,
                environ={
                    "LOCALAPPDATA": r"C:\ignored",
                    "AUTOPOST_DATA_DIR": temp_dir,
                },
            )
            self.assertEqual(actual, expected)

    def test_runtime_layout_creates_local_env_and_copies_sample_workbook(self):
        with tempfile.TemporaryDirectory() as resource_dir, tempfile.TemporaryDirectory() as data_dir:
            resource = Path(resource_dir)
            data = Path(data_dir)
            (resource / ".env.example").write_text(
                "AUTH_ENFORCE=false\n"
                "AUTH_SESSION_SECRET=replace-with-a-long-random-secret\n"
                "PUBLISH_RUNTIME_ENABLED=false\n"
                "PUBLISH_EXECUTION_ENABLED=false\n",
                encoding="utf-8",
            )
            (resource / "danh_sach_video.xlsx").write_bytes(b"sample-workbook")

            with (
                patch.object(runtime_paths, "RESOURCE_ROOT", resource),
                patch.object(runtime_paths, "APP_DATA_ROOT", data),
            ):
                report = runtime_paths.ensure_runtime_layout()

            self.assertTrue(report["env_created"])
            self.assertTrue(report["workbook_copied"])
            self.assertTrue((data / "uploads").is_dir())
            self.assertTrue((data / "logs").is_dir())
            self.assertTrue((data / "screenshots").is_dir())
            self.assertTrue((data / "core").is_dir())
            env_text = (data / ".env").read_text(encoding="utf-8")
            self.assertNotIn(
                "AUTH_SESSION_SECRET=replace-with-a-long-random-secret",
                env_text,
            )
            self.assertEqual(
                (data / "danh_sach_video.xlsx").read_bytes(),
                b"sample-workbook",
            )

    def test_profile_path_strips_directory_components(self):
        with tempfile.TemporaryDirectory() as data_dir:
            with patch.object(runtime_paths, "APP_DATA_ROOT", Path(data_dir)):
                path = runtime_paths.profile_path(r"C:\unsafe\browser_profile_2")
            self.assertEqual(Path(path).name, "browser_profile_2")


class TestBuildContractTests(unittest.TestCase):
    def test_test_build_spec_bundles_required_resources(self):
        spec = (ROOT / "AutoPost_Pro_Test.spec").read_text(encoding="utf-8")
        self.assertIn('("web", "web")', spec)
        self.assertIn('("packaging/danh_sach_video.xlsx", ".")', spec)
        self.assertIn('(".env.example", ".")', spec)
        self.assertIn('("migrations", "migrations")', spec)
        self.assertIn('collect_all("playwright")', spec)
        self.assertIn('name="AutoPost_Pro_Test"', spec)

    def test_build_script_requires_isolated_build_env_and_runs_frozen_smoke(self):
        text = (ROOT / "Build_Test_EXE.bat").read_text(encoding="utf-8").lower()
        self.assertIn(".build-venv\\scripts\\python.exe", text)
        self.assertIn("autopost_smoke_test=1", text)
        self.assertIn("autopost_data_dir=", text)
        self.assertIn("tools\\frozen_http_smoke.py", text)
        self.assertIn("get-filehash", text)
        self.assertIn("unittest discover", text)
        self.assertNotIn(r"c:\users\jony", text)

    def test_frozen_smoke_checks_psycopg_and_required_resources(self):
        text = (ROOT / "main.py").read_text(encoding="utf-8").lower()
        self.assertIn("import psycopg", text)
        self.assertIn("psycopg.pq.__impl__", text)
        self.assertIn('os.path.join(web_dir, "index.html")', text)
        self.assertIn('os.path.join(web_dir, "login.html")', text)
        self.assertIn('os.path.join(web_dir, "support_user.html")', text)
        self.assertIn('os.path.join(web_dir, "support_staff.html")', text)
        self.assertIn('os.path.join(web_dir, "technical.html")', text)
        self.assertIn('os.path.join(web_dir, "admin.html")', text)
        self.assertIn('os.path.join(web_dir, "support_portal.js")', text)
        self.assertIn('os.path.join(web_dir, "admin_portal.js")', text)
        self.assertIn('os.path.join(web_dir, "vi_locale.js")', text)
        self.assertIn('os.path.join(web_dir, "beta_updates.js")', text)
        self.assertIn("excel_path", text)
        self.assertIn("autopost_disable_browser_open", text)
        self.assertIn("autopost_port", text)

        http_smoke = (ROOT / "tools" / "frozen_http_smoke.py").read_text(
            encoding="utf-8"
        ).lower()
        self.assertIn('check_html(base_url + "/login")', http_smoke)
        self.assertIn('required_text="publishing-health-panel"', http_smoke)

    def test_build_environment_is_separate_from_runtime_environment(self):
        text = (ROOT / "Setup_Build_Environment.bat").read_text(
            encoding="utf-8"
        ).lower()
        self.assertIn(".build-venv", text)
        self.assertIn("requirements-build.txt", text)
        self.assertIn("requirements.lock.txt", text)
        self.assertNotIn(r"c:\users\jony", text)

    def test_packaging_artifacts_and_build_venv_are_gitignored(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8").lower()
        self.assertIn(".build-venv/", text)
        self.assertIn("artifacts/", text)
        self.assertIn("!autopost_pro_test.spec", text)


if __name__ == "__main__":
    unittest.main()
