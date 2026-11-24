import unittest
from fastapi.testclient import TestClient
from cloud_auth_app import create_app

ENV = {
    "AUTOPOST_CLOUD_AUTH_ENABLED": "1",
    "AUTH_SESSION_SECRET": "s" * 48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
    "DATABASE_URL": "postgresql+psycopg://staging@127.0.0.1:5432/auth",
    "AUTH_ENFORCE": "true",
    "GUEST_TOOL_ACCESS_ENABLED": "false",
    "PUBLISH_RUNTIME_ENABLED": "false",
    "PUBLISH_EXECUTION_ENABLED": "false",
    "AUTH_COOKIE_SECURE": "true",
}


class CloudOAuthHTTPTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(ENV), base_url="https://testserver")

    def test_routes_exist(self):
        routes = {route.path for route in self.client.app.routes}
        self.assertIn("/oauth/authorize", routes)
        self.assertIn("/oauth/token", routes)

    def test_no_browser_session_cannot_authorize(self):
        payload = {"client_id": "autopost-native", "redirect_uri": "http://127.0.0.1:47000/callback",
                   "code_challenge": "x" * 43, "code_challenge_method": "S256", "state": "y" * 40}
        result = self.client.post("/oauth/authorize", json=payload, headers={"Origin": "https://testserver"})
        self.assertEqual(result.status_code, 401)

    def test_no_cross_origin_authorization(self):
        result = self.client.post("/oauth/authorize", json={}, headers={"Origin": "https://evil.test"})
        self.assertEqual(result.status_code, 403)

    def test_token_rejects_unsupported_grant_without_cookie(self):
        payload = {"grant_type": "password", "client_id": "autopost-native",
                   "redirect_uri": "http://127.0.0.1:47000/callback", "code": "x",
                   "code_verifier": "x" * 64, "device_id": "device"}
        result = self.client.post("/oauth/token", json=payload)
        self.assertEqual(result.status_code, 400)


if __name__ == "__main__":
    unittest.main()
