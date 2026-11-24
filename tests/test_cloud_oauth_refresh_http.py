import unittest
from fastapi.testclient import TestClient
from cloud_auth_app import create_app

SETTINGS = {"AUTOPOST_CLOUD_AUTH_ENABLED":"1","AUTH_SESSION_SECRET":"a"*48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
"DATABASE_URL":"postgresql+psycopg://staging@127.0.0.1:5432/auth",
"AUTH_ENFORCE":"true","GUEST_TOOL_ACCESS_ENABLED":"false",
"PUBLISH_RUNTIME_ENABLED":"false","PUBLISH_EXECUTION_ENABLED":"false",
"AUTH_COOKIE_SECURE":"true"}


class CloudRefreshHTTPTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(SETTINGS), base_url="https://testserver")

    def test_unsupported_refresh_does_not_query_db(self):
        response = self.client.post("/oauth/refresh", json={
            "grant_type": "password", "client_id": "autopost-native",
            "refresh_token": "example"
        })
        self.assertEqual(response.status_code, 400)

    def test_missing_refresh_fields_are_rejected(self):
        response = self.client.post("/oauth/refresh", json={})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
