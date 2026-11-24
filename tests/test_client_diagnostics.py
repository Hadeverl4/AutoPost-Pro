"""Privacy and opt-in attachment tests; never contact actual server."""
import json
import os
import unittest
from unittest.mock import patch

from core.support.client_diagnostics import capture_native_diagnostics, SCHEMA
from desktop_native import NativeWindowBridge


USER_ID = "00000000-0000-0000-0000-000000000001"


class DiagnosticsSanitizationTests(unittest.TestCase):
    def test_snapshot_does_not_include_user_device_identifiers_or_secrets(self):
        hidden = "secret-api-token-DO-NOT-SEND"
        injected = [
            {"type": "TypeError", "code": "NETWORK", "component": "script.js",
             "stack": hidden, "message": hidden, "password": hidden, "path": "C:\\Users\\someone"},
            {"type": "PrivateError", "code": "LEAK:" + hidden,
             "component": "../../secrets/" + hidden, "message": hidden},
            {"type": {"unexpected": hidden}, "code": [hidden], "component": [hidden]},
        ]
        env = {
            "AUTOPOST_LAUNCH_MODE": "native",
            "AUTOPOST_NATIVE_PREVIEW": "1",
            "AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1",
            "PUBLISH_RUNTIME_ENABLED": "false",
            "PUBLISH_EXECUTION_ENABLED": "false",
            "GEMINI_API_KEY": hidden,
            "DATABASE_URL": "postgresql://admin:" + hidden + "@host/db",
        }
        snapshot = capture_native_diagnostics(injected, env=env)
        self.assertEqual(snapshot["schema"], SCHEMA)
        self.assertEqual(snapshot["app"]["mode"], "native")
        self.assertTrue(snapshot["features"]["central_sign_in_configured"])
        self.assertFalse(snapshot["features"]["publishing_execution_configured"])
        self.assertEqual(snapshot["recent_frontend_error_categories"][0],
                         {"type": "TypeError", "code": "NETWORK", "component": "script.js"})
        self.assertEqual(snapshot["recent_frontend_error_categories"][1],
                         {"type": "UnknownError", "code": "UNKNOWN", "component": "other"})
        data = json.dumps(snapshot)
        self.assertNotIn(hidden, data)
        self.assertNotIn("postgresql", data)
        self.assertNotIn("someone", data)
        for key in ("hostname", "device_id", "ip_address", "mac_address", "log", "password"):
            self.assertNotIn('"' + key + '"', data)
        self.assertLess(len(data.encode("utf-8")), 4000)

    def test_bad_input_and_error_count_are_bounded(self):
        self.assertEqual(capture_native_diagnostics("raw sensitive text")["recent_frontend_error_categories"], [])
        problems = [{"type": "TypeError", "code": "TIMEOUT", "component": "script.js"}] * 500
        self.assertEqual(len(capture_native_diagnostics(problems)["recent_frontend_error_categories"]), 5)


class NativeDiagnosticsBridgeTests(unittest.TestCase):
    def _bridge(self, factory):
        bridge = NativeWindowBridge()
        client = factory.return_value
        bridge._central_accounts = client
        client.session.return_value = {
            "authenticated": True,
            "user": {"id": USER_ID, "role": "USER", "email": "qa@example.invalid"},
        }
        client.support_create.return_value = {"id": "new-ticket"}
        return bridge, client

    def _payload(self, token=None):
        data = {
            "subject": "QA account bug",
            "description": "UI reports a test error",
            "category": "ACCOUNT_SESSION",
            "priority": "NORMAL",
        }
        if token is not None:
            data["diagnostics_token"] = token
        return data

    def test_preview_is_opt_in_and_one_use(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge, api = self._bridge(factory)
            self.assertIsNone(bridge._diagnostic_preview)
            self.assertTrue(bridge.central_support_request("create", self._payload())["success"])
            self.assertEqual(api.support_create.call_args.kwargs["diagnostic_context"], {})
            api.support_create.reset_mock()

            preview = bridge.central_support_diagnostics_preview([
                {"type": "TypeError", "code": "TIMEOUT", "component": "script.js", "message": "secret"},
            ])
            self.assertTrue(preview["success"])
            token = preview["diagnostics_token"]
            context = preview["diagnostic_context"]
            self.assertEqual(context["recent_frontend_error_categories"][0]["code"], "TIMEOUT")
            self.assertNotIn("secret", json.dumps(context))
            self.assertTrue(bridge.central_support_request(
                "create", self._payload(token))["success"])
            self.assertEqual(api.support_create.call_args.kwargs["diagnostic_context"], context)
            self.assertIsNone(bridge._diagnostic_preview)
            self.assertFalse(bridge.central_support_request(
                "create", self._payload(token))["success"])

    def test_user_switch_and_expired_token_are_blocked(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge, client = self._bridge(factory)
            token = bridge.central_support_diagnostics_preview([])["diagnostics_token"]
            client.session.return_value = {
                "authenticated": True,
                "user": {"id": "another-user", "role": "USER"},
            }
            self.assertFalse(bridge.central_support_request("create", self._payload(token))["success"])
            client.support_create.assert_not_called()
            client.session.return_value = {
                "authenticated": True,
                "user": {"id": USER_ID, "role": "USER"},
            }
            token = bridge.central_support_diagnostics_preview([])["diagnostics_token"]
            bridge._diagnostic_preview["created"] -= 601
            self.assertFalse(bridge.central_support_request("create", self._payload(token))["success"])
            client.support_create.assert_not_called()
            token = bridge.central_support_diagnostics_preview([])["diagnostics_token"]
            bridge.central_accounts_logout()
            self.assertIsNone(bridge._diagnostic_preview)

    def test_no_remote_session_no_capture(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}):
            self.assertFalse(NativeWindowBridge().central_support_diagnostics_preview([])["success"])


if __name__ == "__main__":
    unittest.main()
