import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import Mock, patch
from core.auth.local_cloud_binding import check_existing_local_cloud_binding, LocalCloudBindingError


class LocalCloudBindingTests(unittest.TestCase):
    def setUp(self):
        self.uid = uuid.uuid4()
        self.other = uuid.uuid4()
        self.db = Mock()
        self.local = {"user_id": str(self.uid)}
        self.principal = SimpleNamespace(user_id=self.uid, is_active=True, role_name="USER")
        self.user = SimpleNamespace(id=self.uid, is_active=True)

    def resolve(self, local=None, cloud=None, user=None, shared=True):
        with patch("core.auth.local_cloud_binding.resolve_cloud_principal",
                   return_value=self.principal if cloud is None else cloud), patch(
                   "core.auth.local_cloud_binding.get_user_by_id",
                   return_value=self.user if user is None else user), patch(
                   "core.auth.local_cloud_binding.principal_from_user",
                   return_value=self.principal):
            return check_existing_local_cloud_binding(
                self.db, self.local if local is None else local, "token",
                token_secret="test-secret", device_id="device",
                shared_identity_authority=shared)

    def test_rejects_unverified_identity_authority_by_default(self):
        with self.assertRaises(LocalCloudBindingError):
            check_existing_local_cloud_binding(
                self.db, self.local, "token", token_secret="test-secret",
                device_id="device")

    def test_rejects_explicit_unshared_identity_authority(self):
        with self.assertRaises(LocalCloudBindingError):
            self.resolve(shared=False)

    def test_matching_preexisting_local_session(self):
        before = dict(self.local)
        self.assertIs(self.resolve(), self.principal)
        self.assertEqual(self.local, before)

    def test_missing_local_login_denied(self):
        with self.assertRaises(LocalCloudBindingError):
            self.resolve(local={})

    def test_mismatched_cloud_user_denied(self):
        with self.assertRaises(LocalCloudBindingError):
            self.resolve(cloud=SimpleNamespace(user_id=self.other))

    def test_inactive_local_user_denied(self):
        with self.assertRaises(LocalCloudBindingError):
            self.resolve(user=SimpleNamespace(id=self.uid, is_active=False))

    def test_invalid_local_id_denied(self):
        with self.assertRaises(LocalCloudBindingError):
            self.resolve(local={"user_id": "not-uuid"})


if __name__ == "__main__":
    unittest.main()
