import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from accounts_staging import create_app
from core.auth.bootstrap import DEFAULT_SESSION_SECRET


class AccountsStagingTests(unittest.TestCase):
    def test_requires_strong_secret(self):
        with patch.dict("os.environ", {}, clear=True):
            for secret in (None, "short", DEFAULT_SESSION_SECRET):
                with self.subTest(secret=secret):
                    with self.assertRaises(RuntimeError):
                        create_app(secret=secret, public_origin="https://testserver")
        with self.assertRaises(RuntimeError):
            create_app(secret="strong-secret-" * 4, secure_cookies=False, public_origin="https://testserver")

    def test_only_account_support_routes_exposed(self):
        app = create_app(secret="isolated-staging-secret-for-testing-only-12345", public_origin="https://testserver")
        paths = {route.path for route in app.routes}
        self.assertIn("/api/auth/login", paths)
        self.assertIn("/api/auth/register", paths)
        self.assertIn("/api/auth/session", paths)
        self.assertIn("/api/support/tickets", paths)
        self.assertNotIn("/api/videos", paths)
        self.assertNotIn("/api/start-batch", paths)
        self.assertNotIn("/api/generate-content", paths)
        self.assertNotIn("/openapi.json", paths)
        with TestClient(app, base_url="https://testserver") as client:
            self.assertEqual(client.get("/health").json(), {"ok": True, "service": "accounts"})
            self.assertEqual(client.post("/api/start-batch", headers={"Origin":"https://testserver"}).status_code, 404)

    def test_secure_cookie_settings(self):
        app = create_app(secret="isolated-staging-secret-for-testing-only-12345", public_origin="https://testserver")
        middleware = [entry for entry in app.user_middleware if entry.cls.__name__ == "SessionMiddleware"]
        self.assertEqual(len(middleware), 1)
        opts = middleware[0].kwargs
        self.assertTrue(opts["https_only"])
        self.assertEqual(opts["same_site"], "strict")
        self.assertEqual(opts["max_age"], 28800)


if __name__ == "__main__":
    unittest.main()
