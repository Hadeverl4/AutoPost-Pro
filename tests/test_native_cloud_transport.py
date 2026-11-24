import unittest
from unittest.mock import Mock, patch
from core.auth.native_cloud_transport import post_token_json, NoRedirect
from core.auth.native_cloud_client import CloudLoginError

class NativeCloudTransportTests(unittest.TestCase):
    def test_redirect_forbidden(self):
        with self.assertRaises(CloudLoginError):
            NoRedirect().redirect_request(None, None, 302, "Moved", {}, "https://evil.test")

    def test_oversized_response_fails_closed(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b"x" * 16385
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as opener:
            opener.return_value.open.return_value = response
            with self.assertRaises(CloudLoginError):
                post_token_json("https://auth.example.test/oauth/token", {})

    def test_non_object_json_rejected(self):
        response = Mock()
        response.status = 200
        response.read.return_value = b"[]"
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("core.auth.native_cloud_transport.urllib.request.build_opener") as opener:
            opener.return_value.open.return_value = response
            with self.assertRaises(CloudLoginError):
                post_token_json("https://auth.example.test/oauth/token", {})

if __name__ == "__main__":
    unittest.main()
