"""Native Cloud UI feature gate must never activate by default."""
import unittest
from unittest.mock import patch
from desktop_native import NativeWindowBridge


class NativeCloudFeatureGateTests(unittest.TestCase):
    def test_default_off(self):
        with patch.dict("os.environ", {}, clear=True):
            bridge = NativeWindowBridge()
            self.assertEqual(bridge.cloud_login_available(), {"enabled": False})
            self.assertFalse(bridge.cloud_login()["success"])

    def test_requires_valid_https_endpoint(self):
        with patch.dict("os.environ", {
            "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED": "1",
            "AUTOPOST_CLOUD_AUTH_URL": "http://127.0.0.1:8010"
        }, clear=True):
            self.assertFalse(NativeWindowBridge().cloud_login_available()["enabled"])
        with patch.dict("os.environ", {
            "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED": "1",
            "AUTOPOST_CLOUD_AUTH_URL": "https://cloud.example.test"
        }, clear=True):
            self.assertTrue(NativeWindowBridge().cloud_login_available()["enabled"])

    def test_login_ui_exists_but_hidden_by_default(self):
        from pathlib import Path
        markup = (Path(__file__).parents[1] / "web" / "login.html").read_text(encoding="utf-8")
        self.assertIn('id="native-cloud-actions" hidden', markup)
        self.assertIn("pywebviewready", markup)


if __name__ == "__main__":
    unittest.main()
