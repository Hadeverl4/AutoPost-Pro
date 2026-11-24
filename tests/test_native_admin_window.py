"""In-window Native ADMIN screen: no extra OS windows, role-checked HTML shell."""
import os
import unittest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

import desktop_native
import main


class NativeAdminScreenTests(unittest.TestCase):
    def test_main_window_owns_only_one_webview_and_bridge_has_no_child_launcher(self):
        bridge = desktop_native.NativeWindowBridge()
        main_window = Mock()
        bridge._attach(main_window)
        self.assertFalse(hasattr(bridge, "central_accounts_open_admin"))
        self.assertFalse(hasattr(bridge, "_admin_window"))
        self.assertFalse(hasattr(desktop_native, "NativeAdminWindowBridge"))
        self.assertFalse(hasattr(bridge, "close_admin_window"))
        bridge._detach()
        main_window.destroy.assert_not_called()

    def test_admin_markup_is_inert_and_not_video_workspace(self):
        client = TestClient(main.app)
        with patch.object(main, "LAUNCH_MODE", "native"), patch.dict(
            os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}
        ):
            response = client.get("/native-admin")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertIn('class="admin-workspace"', response.text)
            self.assertIn('id="central-admin-users"', response.text)
            self.assertNotIn('id="video-page"', response.text)
        with patch.object(main, "LAUNCH_MODE", "native_full"), patch.object(
            main.Config, "AUTH_ENFORCE", True
        ), patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1",
                                 "AUTOPOST_LAUNCH_MODE": "native_full"}):
            self.assertEqual(client.get("/native-admin").status_code, 200)
        with patch.object(main, "LAUNCH_MODE", "native"), patch.dict(
            os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "0"}
        ):
            self.assertEqual(client.get("/native-admin").status_code, 404)
        with patch.object(main, "LAUNCH_MODE", ""), patch.dict(
            os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}
        ):
            self.assertEqual(client.get("/native-admin").status_code, 404)


if __name__ == "__main__":
    unittest.main()
