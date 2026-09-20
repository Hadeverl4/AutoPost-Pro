import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class TeamSetupContractTests(unittest.TestCase):
    def test_start_script_uses_project_venv_and_has_no_developer_path(self):
        text = (ROOT / "Start_AutoPost.bat").read_text(encoding="utf-8")
        lowered = text.lower()
        self.assertIn(".venv\\scripts\\python.exe", lowered)
        self.assertIn("tools\\team_environment.py", lowered)
        self.assertNotIn("c:\\users\\jony", lowered)
        self.assertNotIn("%localappdata%\\programs\\python", lowered)
        self.assertIn("autopost_start_check_only", lowered)

    def test_setup_script_creates_venv_and_installs_requirements(self):
        text = (ROOT / "Setup_AutoPost.bat").read_text(encoding="utf-8").lower()
        self.assertIn("-m venv .venv", text)
        self.assertIn("-m pip install -r \"%requirements_file%\"", text)
        self.assertIn("requirements.lock.txt", text)
        self.assertIn("tools\\team_environment.py --prepare", text)

    def test_playwright_is_declared_runtime_dependency(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("playwright", requirements)

    def test_reproducible_dependency_lock_is_tracked_source_artifact(self):
        lock_path = ROOT / "requirements.lock.txt"
        self.assertTrue(lock_path.exists())
        lock_text = lock_path.read_text(encoding="utf-8-sig").lower()
        self.assertIn("playwright==", lock_text)
        self.assertIn("google-genai==", lock_text)
        self.assertIn("sqlalchemy==", lock_text)

    def test_local_secrets_and_profiles_remain_gitignored(self):
        text = (ROOT / ".gitignore").read_text(encoding="utf-8").lower()
        self.assertIn(".env", text)
        self.assertIn("browser_profile/", text)
        self.assertIn("browser_profile_*/", text)
        self.assertIn("core/ai_settings.json", text)


if __name__ == "__main__":
    unittest.main()
