import unittest
from fastapi.testclient import TestClient
from cloud_auth_app import create_app, validate_cloud_settings


class CloudAuthFoundationTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "AUTOPOST_CLOUD_AUTH_ENABLED": "1",
            "AUTH_SESSION_SECRET": "a" * 48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
            "DATABASE_URL": "postgresql+psycopg://app@localhost:5432/staging",
            "AUTH_ENFORCE": "true",
            "GUEST_TOOL_ACCESS_ENABLED": "false",
            "PUBLISH_RUNTIME_ENABLED": "false",
            "PUBLISH_EXECUTION_ENABLED": "false",
            "AUTH_COOKIE_SECURE": "true",
        }

    def test_fail_closed(self):
        for name in list(self.env):
            with self.subTest(name=name):
                altered = dict(self.env)
                del altered[name]
                with self.assertRaises(RuntimeError):
                    validate_cloud_settings(altered)

    def test_only_auth_routes_and_no_public_registration(self):
        app = create_app(self.env)
        paths = {route.path for route in app.routes}
        self.assertIn("/api/auth/login", paths)
        self.assertIn("/api/auth/me", paths)
        self.assertNotIn("/api/publish", paths)
        client = TestClient(app, base_url="https://testserver")
        self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(client.post("/api/auth/register", headers={"origin": "https://testserver"}, json={}).status_code, 403)
        self.assertEqual(client.post("/api/auth/logout").status_code, 403)
        self.assertEqual(client.post("/api/auth/logout", headers={"origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(client.post("/api/auth/logout", headers={"origin": "https://testserver"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
