import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from core.auth.cloud_principal_binding import resolve_cloud_principal, CloudIdentityBindingError
from core.auth.cloud_access_tokens import InvalidAccessToken


class CloudPrincipalBindingTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.session = SimpleNamespace(device_id="device-1", user_id="user-1")
        self.user = SimpleNamespace(id="user-1", is_active=True)
        self.principal = SimpleNamespace(is_active=True, role_name="USER")

    def _resolve(self, *, device="device-1"):
        return resolve_cloud_principal(self.db, "token-test",
                                       token_secret="test-secret", device_id=device)

    def test_valid_signed_session_resolves_database_principal(self):
        with patch("core.auth.cloud_principal_binding.verify_access_token",
                   return_value=self.session) as verify, patch(
                   "core.auth.cloud_principal_binding.get_user_by_id",
                   return_value=self.user) as get_user, patch(
                   "core.auth.cloud_principal_binding.principal_from_user",
                   return_value=self.principal):
            self.assertIs(self._resolve(), self.principal)
        verify.assert_called_once_with(self.db, "token-test", secret="test-secret")
        get_user.assert_called_once_with(self.db, "user-1")

    def test_forged_token_denied(self):
        with patch("core.auth.cloud_principal_binding.verify_access_token",
                   side_effect=InvalidAccessToken("invalid")):
            with self.assertRaises(CloudIdentityBindingError):
                self._resolve()

    def test_wrong_device_denied_without_user_lookup(self):
        with patch("core.auth.cloud_principal_binding.verify_access_token",
                   return_value=self.session), patch(
                   "core.auth.cloud_principal_binding.get_user_by_id") as lookup:
            with self.assertRaises(CloudIdentityBindingError):
                self._resolve(device="other-device")
        lookup.assert_not_called()

    def test_inactive_user_denied(self):
        self.user.is_active = False
        with patch("core.auth.cloud_principal_binding.verify_access_token",
                   return_value=self.session), patch(
                   "core.auth.cloud_principal_binding.get_user_by_id",
                   return_value=self.user):
            with self.assertRaises(CloudIdentityBindingError):
                self._resolve()

    def test_missing_user_denied(self):
        with patch("core.auth.cloud_principal_binding.verify_access_token",
                   return_value=self.session), patch(
                   "core.auth.cloud_principal_binding.get_user_by_id", return_value=None):
            with self.assertRaises(CloudIdentityBindingError):
                self._resolve()


if __name__ == "__main__":
    unittest.main()
