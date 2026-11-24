import unittest
from unittest.mock import Mock, patch
from core.auth.native_cloud_session import NativeCloudSession
from core.auth.native_cloud_client import CloudLoginError


class NativeCloudSessionTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.session = NativeCloudSession("https://auth.example.test", "test-device", self.store)

    @staticmethod
    def tokens(a="access1", r="refresh1"):
        return {"access_token": a, "refresh_token": r, "token_type": "Bearer"}

    def test_login_encrypts_refresh_only(self):
        with patch("core.auth.native_cloud_session.begin_login", return_value=self.tokens()) as login:
            self.assertTrue(self.session.login())
        login.assert_called_once_with("https://auth.example.test", device_id="test-device")
        self.store.save.assert_called_once_with("refresh1")
        self.assertEqual(self.session.access_token, "access1")

    def test_invalid_login_not_persisted(self):
        with patch("core.auth.native_cloud_session.begin_login", return_value={"access_token": "x"}):
            with self.assertRaises(CloudLoginError):
                self.session.login()
        self.store.save.assert_not_called()

    def test_resume_rotates_refresh(self):
        self.store.load.return_value = "old-refresh"
        response = Mock()
        response.status = 200
        response.read.return_value = __import__("json").dumps(self.tokens("access2", "new-refresh")).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value = response
            self.assertTrue(self.session.resume())
        req = factory.return_value.open.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertIn(b"old-refresh", req.data)
        self.store.save.assert_called_once_with("new-refresh")
        self.assertEqual(self.session.access_token, "access2")

    def test_local_logout(self):
        self.session.access_token = "cached-access"
        self.session.logout_local()
        self.assertIsNone(self.session.access_token)
        self.store.clear.assert_called_once()

    def test_remote_logout_success(self):
        self.session.access_token = "active-access"
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"revoked":true}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value = response
            self.assertTrue(self.session.logout())
        request = factory.return_value.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer active-access")
        self.assertIsNone(self.session.access_token)
        self.store.clear.assert_called_once()

    def test_offline_logout_clears_local_without_claiming_remote_revoke(self):
        self.session.access_token = "active-access"
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            factory.return_value.open.side_effect = OSError("offline")
            self.assertFalse(self.session.logout())
        self.assertIsNone(self.session.access_token)
        self.store.clear.assert_called_once()

    def test_without_access_token_logs_out_locally(self):
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            self.assertFalse(self.session.logout())
        factory.assert_not_called()
        self.store.clear.assert_called_once()

    def test_oversized_revoke_response_clears_local(self):
        self.session.access_token = "active-access"
        response = Mock()
        response.status = 200
        response.read.return_value = b"x" * 16385
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value = response
            self.assertFalse(self.session.logout())
        self.assertIsNone(self.session.access_token)
        self.store.clear.assert_called_once()


if __name__ == "__main__":
    unittest.main()
