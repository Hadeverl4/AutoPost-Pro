import os
import unittest
from unittest.mock import patch
from core.auth.native_dpapi import encrypt_token, decrypt_token, SecureTokenStorageError


class NativeDPAPITests(unittest.TestCase):
    def test_missing_data_rejected(self):
        with self.assertRaises(ValueError):
            encrypt_token("")
        with self.assertRaises(ValueError):
            decrypt_token(b"")

    def test_nonwindows_fails_closed(self):
        with patch("core.auth.native_dpapi.os.name", "posix"):
            with self.assertRaises(SecureTokenStorageError):
                encrypt_token("secret")

    @unittest.skipUnless(os.name == "nt", "Actual DPAPI requires Windows")
    def test_real_windows_round_trip(self):
        secret = "AutoPost staging token only: test"
        encrypted = encrypt_token(secret)
        self.assertIsInstance(encrypted, bytes)
        self.assertNotIn(secret.encode(), encrypted)
        self.assertEqual(decrypt_token(encrypted), secret)


if __name__ == "__main__":
    unittest.main()
