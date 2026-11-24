import re
import unittest
from urllib.parse import urlencode
from fastapi.testclient import TestClient
from cloud_auth_app import create_app

SETTINGS = {"AUTOPOST_CLOUD_AUTH_ENABLED":"1","AUTH_SESSION_SECRET":"x"*48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
"DATABASE_URL":"postgresql+psycopg://unused@127.0.0.1:5432/staging",
"AUTH_ENFORCE":"true","GUEST_TOOL_ACCESS_ENABLED":"false",
"PUBLISH_RUNTIME_ENABLED":"false","PUBLISH_EXECUTION_ENABLED":"false",
"AUTH_COOKIE_SECURE":"true"}


class ConsentTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(SETTINGS), base_url="https://testserver")
        self.q = {"response_type":"code","client_id":"autopost-native",
                  "redirect_uri":"http://127.0.0.1:49153/callback",
                  "code_challenge":"a"*43,"code_challenge_method":"S256",
                  "state":"b"*40}

    def test_get_shows_confirmation_not_code(self):
        response = self.client.get("/oauth/authorize", params=self.q)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Authorize AutoPost Pro Native", response.text)
        self.assertNotIn("code=", response.headers.get("location",""))
        self.assertIn("no-store", response.headers.get("cache-control",""))

    def test_invalid_get_rejected(self):
        q = dict(self.q, redirect_uri="https://evil.test/callback")
        self.assertEqual(self.client.get("/oauth/authorize",params=q).status_code, 400)

    def test_confirm_requires_browser_nonce_and_same_origin(self):
        first = self.client.get("/oauth/authorize", params=self.q)
        nonce = re.search('name="nonce" value="([^"]+)"',first.text).group(1)
        fields = {key:self.q[key] for key in ("client_id","redirect_uri","code_challenge","state")}
        fields["nonce"] = nonce
        self.assertEqual(self.client.post("/oauth/authorize/confirm",data=dict(fields,nonce="wrong"),
                                     headers={"Origin":"https://testserver"}).status_code,403)
        # New GET to recreate pending request after one-time nonce consumption
        first = self.client.get("/oauth/authorize",params=self.q)
        fields["nonce"] = re.search('name="nonce" value="([^"]+)"',first.text).group(1)
        self.assertEqual(self.client.post("/oauth/authorize/confirm",data=fields,
                                     headers={"Origin":"https://evil.test"}).status_code,403)
        self.assertEqual(self.client.post("/oauth/authorize/confirm",data=fields,
                                     headers={"Origin":"https://testserver"}).status_code,401)


if __name__ == "__main__":
    unittest.main()
