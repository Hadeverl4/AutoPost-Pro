import unittest
from unittest.mock import patch
from core.auth.central_client import CentralAccountsClient, AccountAPIError, _NoRedirect


class CentralClientTests(unittest.TestCase):
    def test_rejects_insecure_url(self):
        for url in ("http://localhost:18082", "https://host.invalid/other", "https://user:pass@host.invalid"):
            with self.assertRaises(ValueError):
                CentralAccountsClient(url)

    def test_login_uses_expected_json_and_origin(self):
        client = CentralAccountsClient()
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, *args): return b'{"success":true}'
        with patch.object(client.http, "open", return_value=Response()) as opened:
            self.assertEqual(client.login("admin@example.invalid", "sample-only"), {"success": True})
            request = opened.call_args.args[0]
            self.assertEqual(request.full_url, "https://autopost-auth-service.hyperixl.id.vn/api/auth/login")
            self.assertEqual(request.get_header("Origin"), client.origin)
            self.assertEqual(request.get_header("User-agent"), "AutoPostPro-Accounts/1.0")
            self.assertIn(b'"email": "admin@example.invalid"', request.data)

    def test_authentication_redirects_are_rejected(self):
        self.assertIsNone(_NoRedirect().redirect_request(
            None, None, 307, "Temporary redirect", {}, "https://other.example.invalid/"))
        self.assertTrue(any(isinstance(handler, _NoRedirect)
                            for handler in CentralAccountsClient().http.handlers))

if __name__ == "__main__":
    unittest.main()