import unittest
import threading
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
from core.auth.native_cloud_client import begin_login, CloudLoginError


class NativeLoopbackTests(unittest.TestCase):
    def test_invalid_callback_does_not_end_login(self):
        def simulate(url):
            worker = threading.Thread(target=send_callbacks, args=(url,), daemon=True)
            worker.start()
            return True

        def send_callbacks(url):
            q = parse_qs(urlsplit(url).query)
            callback = q["redirect_uri"][0]
            for suffix, expected in [
                ("?state=invalid&code=bad", 400),
                ("?state=" + q["state"][0] + "&code=", 400),
                ("?state=" + q["state"][0] + "&code=valid", 200),
            ]:
                try:
                    result = urlopen(callback + suffix, timeout=2)
                    self.assertEqual(result.status, expected)
                except Exception as error:
                    if getattr(error, "code", None) != expected:
                        raise
        with patch("core.auth.native_cloud_client.webbrowser.open", side_effect=simulate), patch(
            "core.auth.native_cloud_client.exchange_code", return_value={"access_token": "ok"}
        ) as exchange:
            response = begin_login("https://auth.example.test", device_id="device-test", timeout=3)
        self.assertEqual(response["access_token"], "ok")
        self.assertEqual(exchange.call_args.kwargs["device_id"], "device-test")

    def test_timeout_rejected(self):
        with patch("core.auth.native_cloud_client.webbrowser.open", return_value=True):
            with self.assertRaises(CloudLoginError):
                begin_login("https://auth.example.test", device_id="device-test", timeout=0.03)


if __name__ == "__main__":
    unittest.main()
