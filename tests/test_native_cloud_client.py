import unittest
from unittest.mock import patch, Mock
from urllib.parse import parse_qs, urlsplit
from core.auth.native_cloud_client import (
    CloudLoginError, validate_cloud_base, native_authorization_request, exchange_code
)
from core.auth.native_pkce import create_code_verifier, create_state


class NativeCloudClientTests(unittest.TestCase):
    def test_https_only(self):
        for value in ["http://auth.example.test", "https://u:p@auth.example.test",
                      "https://auth.example.test?q=1", "https://auth.example.test/path"]:
            with self.subTest(value=value), self.assertRaises(CloudLoginError):
                validate_cloud_base(value)

    def test_pkce_url_bindings(self):
        verifier = create_code_verifier()
        uri = native_authorization_request(
            "https://auth.example.test", "http://127.0.0.1:49822/callback",
            verifier, create_state()
        )
        q = parse_qs(urlsplit(uri).query)
        self.assertEqual(q["client_id"], ["autopost-native"])
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertNotIn(verifier, uri)

    def test_exchange_uses_post_not_query(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"access_token":"example","token_type":"bearer"}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value = response
            result = exchange_code(
                "https://auth.example.test", "code-value", create_code_verifier(),
                "http://127.0.0.1:49822/callback", device_id="test-device"
            )
        req = factory.return_value.open.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertNotIn("code-value", req.full_url)
        self.assertEqual(result["token_type"], "bearer")


if __name__ == "__main__":
    unittest.main()
