import unittest
from types import SimpleNamespace
from unittest.mock import patch
from desktop_native import NativeWindowBridge

class NativeCloudAuthorizationBoundaryTests(unittest.TestCase):
    def test_no_cloud_token(self):
        bridge = NativeWindowBridge()
        self.assertEqual(bridge.cloud_session_status(), {
            "cloud_authenticated": False, "local_authorized": False,
            "offline_authorized": False})

    def test_cloud_token_not_local_permission(self):
        bridge = NativeWindowBridge()
        bridge._cloud = SimpleNamespace(access_token="example-access")
        self.assertEqual(bridge.cloud_session_status(), {
            "cloud_authenticated": True, "local_authorized": False,
            "offline_authorized": False})

    def test_bridge_cloud_login_does_not_grant_local_role(self):
        fake_cloud = SimpleNamespace(login=lambda: True, verify_identity=lambda: {"user_id": "user-test", "session_id": "session-test"}, access_token="example-access")
        with patch.dict("os.environ", {
            "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED": "1",
            "AUTOPOST_CLOUD_AUTH_URL": "https://auth.example.test"
        }, clear=True), patch("core.auth.native_cloud_session.NativeCloudSession",
                              return_value=fake_cloud), patch(
                              "core.runtime_paths.APP_DATA_ROOT", "C:/temp/isolated-app"):
            bridge = NativeWindowBridge()
            result = bridge.cloud_login()
        self.assertTrue(result["success"])
        self.assertFalse(result["local_authorized"])
        self.assertFalse(result["offline_authorized"])
        self.assertFalse(bridge.cloud_session_status()["local_authorized"])

    def test_unverified_cloud_session_clears_tokens_and_denies_login(self):
        from unittest.mock import Mock
        fake_cloud = Mock()
        fake_cloud.verify_identity.side_effect = RuntimeError("invalid session")
        with patch.dict("os.environ", {
            "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED": "1",
            "AUTOPOST_CLOUD_AUTH_URL": "https://auth.example.test"
        }, clear=True), patch("core.auth.native_cloud_session.NativeCloudSession",
                              return_value=fake_cloud), patch(
                              "core.runtime_paths.APP_DATA_ROOT", "C:/temp/isolated-app"):
            bridge = NativeWindowBridge()
            result = bridge.cloud_login()
        self.assertFalse(result["success"])
        fake_cloud.logout_local.assert_called_once()
        self.assertFalse(bridge.cloud_session_status()["cloud_authenticated"])

if __name__ == "__main__":
    unittest.main()
