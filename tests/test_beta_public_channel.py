"""Contract tests for the public release channel and user-click-only Beta UI."""
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core import beta_update_router
from core.config import Config
from main import app

ROOT = Path(__file__).resolve().parents[1]


class PublicBetaChannelApiTests(unittest.TestCase):
    def test_guest_can_check_local_status_without_database_or_internet(self):
        with patch.object(Config, "AUTH_ENFORCE", True), patch.object(
            beta_update_router, "is_frozen", return_value=False
        ), patch.object(beta_update_router, "read_public_beta_manifest") as read_external:
            client = TestClient(app)
            response = client.get("/api/beta-update/status")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertFalse(response.json()["enabled"])
            check = client.get("/api/beta-update/check")
            self.assertEqual(check.status_code, 200, check.text)
            self.assertFalse(check.json()["update_available"])
            read_external.assert_not_called()

    def test_authenticated_or_guest_ui_has_release_check_only_when_beta_frozen(self):
        index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        script = (ROOT / "web/beta_updates.js").read_text(encoding="utf-8")
        for marker in ('id="beta-update-check"', 'id="beta-update-release"',
                       'id="beta-update-status"', "beta_updates.js"):
            self.assertIn(marker, index)
        self.assertIn("if (!data.enabled || !data.installed_version) return;", script)
        self.assertIn("checkButton.addEventListener('click'", script)
        self.assertIn("'/api/beta-update/status'", script)
        self.assertIn("'/api/beta-update/check'", script)
        self.assertIn("rel=\"noopener noreferrer\"", index)
        self.assertNotIn("subprocess", script)
        self.assertNotIn("window.location.assign(data.download_url)", script)

    def test_manifest_url_is_strictly_pinned_to_public_release_repo(self):
        from core.beta_update_manifest import PUBLIC_MANIFEST_URL, REPO_PATH
        self.assertEqual(
            PUBLIC_MANIFEST_URL,
            "https://raw.githubusercontent.com/Hadeverl4/AutoPost-Pro-Releases/main/update/beta.json",
        )
        self.assertIn("/AutoPost-Pro-Releases/releases/download/", REPO_PATH)
        self.assertNotIn("/AutoPost-Pro/releases/download/", REPO_PATH)


if __name__ == "__main__":
    unittest.main()
