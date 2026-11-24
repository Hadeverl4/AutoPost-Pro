import unittest
from unittest.mock import Mock, patch
from core.auth.native_cloud_session import NativeCloudSession
from core.auth.native_cloud_client import CloudLoginError

class CloudIdentityCheckTests(unittest.TestCase):
    def setUp(self):
        self.cloud = NativeCloudSession("https://auth.example.test", "device-a", Mock())
        self.cloud.access_token = "test-access"

    def test_verified_cloud_identity_is_not_role(self):
        data = {"authenticated": True, "user_id": "user-a", "session_id": "session-a", "device_id": "device-a"}
        with patch("core.auth.native_cloud_transport.get_session_json") as query:
            query.return_value = data
            self.assertEqual(self.cloud.verify_identity(), {"user_id": "user-a", "session_id": "session-a"})
        query.assert_called_once()
        self.assertNotIn("role", self.cloud.verify_identity.__annotations__)

    def test_wrong_device_denied(self):
        data = {"authenticated": True, "user_id": "user-a", "session_id": "session-a", "device_id": "other-device"}
        with patch("core.auth.native_cloud_transport.get_session_json", return_value=data):
            with self.assertRaises(CloudLoginError):
                self.cloud.verify_identity()

    def test_not_authenticated_denied(self):
        data = {"authenticated": False, "user_id": "user-a", "session_id": "session-a", "device_id": "device-a"}
        with patch("core.auth.native_cloud_transport.get_session_json", return_value=data):
            with self.assertRaises(CloudLoginError):
                self.cloud.verify_identity()

if __name__ == "__main__":
    unittest.main()
