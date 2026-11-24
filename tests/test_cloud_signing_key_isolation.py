import unittest
from cloud_auth_app import create_app, validate_cloud_settings

BASE = {
    "AUTOPOST_CLOUD_AUTH_ENABLED": "1", "AUTH_SESSION_SECRET": "cookie-key-"*5,
    "AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "access-key-"*5,
    "DATABASE_URL": "postgresql+psycopg://unused@127.0.0.1:5432/cloud",
    "AUTH_ENFORCE": "true", "GUEST_TOOL_ACCESS_ENABLED": "false",
    "PUBLISH_RUNTIME_ENABLED": "false", "PUBLISH_EXECUTION_ENABLED": "false",
    "AUTH_COOKIE_SECURE": "true"
}


class SeparateSigningKeysTests(unittest.TestCase):
    def test_distinct_token_key_required(self):
        for candidate in ("", "short", BASE["AUTH_SESSION_SECRET"]):
            env = dict(BASE, AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET=candidate)
            with self.subTest(candidate=candidate[:5]), self.assertRaises(RuntimeError):
                validate_cloud_settings(env)

    def test_token_key_kept_separate_in_app(self):
        app = create_app(BASE)
        self.assertEqual(app.state.cloud_token_secret, BASE["AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET"])
        self.assertNotEqual(app.state.cloud_token_secret, BASE["AUTH_SESSION_SECRET"])


if __name__ == "__main__":
    unittest.main()
