"""Native centralized account bridge boundary tests: no real credentials/network."""
import os
import tempfile
import unittest
from unittest.mock import patch

from desktop_native import NativeWindowBridge
from core.auth.central_client import AccountAPIError
from core.auth.native_token_store import NativeTokenStore


class NativeCentralAccountsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        store = patch.object(NativeWindowBridge, "_central_session_store",
                             return_value=NativeTokenStore(temporary.name, filename="session.dpapi"))
        store.start()
        self.addCleanup(store.stop)

    def test_workspace_distinguishes_verification_outage_from_expiry(self):
        from unittest.mock import Mock

        bridge = NativeWindowBridge()
        client = bridge._central_accounts = Mock()
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.workspace_router.command"
        ) as command, patch.object(bridge, "_clear_central_session") as clear:
            for error in (AccountAPIError(503), AccountAPIError(403), TimeoutError()):
                client.session.side_effect = error
                self.assertEqual(bridge.workspace_request("save_batch_settings")["code"], "session_unavailable")
                self.assertIs(bridge._central_accounts, client)
            clear.assert_not_called()
            client.session.side_effect = None
            client.session.return_value = {"authenticated": False, "user": None}
            self.assertEqual(bridge.workspace_request("save_batch_settings")["code"], "session_required")
            self.assertIsNone(bridge._central_accounts)
            clear.assert_called_once()
            command.assert_not_called()

    def test_switch_changes_identity_only_after_new_session_is_verified(self):
        from unittest.mock import Mock

        bridge = NativeWindowBridge()
        previous, candidate = Mock(), Mock()
        bridge._central_accounts = previous
        user = {"id": "next-account", "email": "next@example.invalid", "role": "USER"}
        candidate.login.return_value = {"success": True, "user": user}
        candidate.session.side_effect = [{"authenticated": False}, {"authenticated": True, "user": user}]
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch.object(
            bridge, "_new_central_client", return_value=candidate
        ), patch.object(bridge, "_clear_central_session", return_value=True) as clear:
            self.assertFalse(bridge.central_accounts_switch(user["email"], "sample-password")["success"])
            self.assertIs(bridge._central_accounts, previous)
            clear.assert_not_called()
            self.assertEqual(bridge.central_accounts_switch(user["email"], "sample-password")["id"], user["id"])
            self.assertIs(bridge._central_accounts, candidate)
            clear.assert_not_called()

    def test_workspace_owner_comes_from_live_user_not_payload_and_staff_denied(self):
        from core.config import Config
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED":"1"}), patch("core.auth.central_client.CentralAccountsClient") as factory, patch("core.workspace_router.command", return_value={"items":[]}) as command:
            bridge=NativeWindowBridge();bridge._central_accounts=factory.return_value
            session={"authenticated":True,"user":{"id":"trusted-user","role":"USER"}}
            factory.return_value.session.return_value=session
            self.assertTrue(bridge.workspace_request("accounts",{"owner":"forged"})["success"])
            self.assertEqual(command.call_args.args[0],"central:trusted-user")
            for role in ("ADMIN","SUPPORT"):
                session['user']['role']=role
                self.assertFalse(bridge.workspace_request("accounts",{})['success'])
            session['user']['role']='USER'
            command.reset_mock()
            with patch.object(Config,'PUBLISH_EXECUTION_ENABLED',False):
                self.assertFalse(bridge.workspace_request('start',{})['success'])
                command.assert_not_called()
            session['authenticated']=False
            self.assertFalse(bridge.workspace_request('accounts',{})['success'])

    def test_disabled_by_default_and_cannot_authenticate(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "0"}):
            bridge = NativeWindowBridge()
            self.assertEqual(bridge.central_accounts_available(), {"enabled": False})
            self.assertFalse(bridge.central_accounts_login("a@example.invalid", "sample-password")["success"])
            self.assertFalse(bridge.central_accounts_status()["authenticated"])
            self.assertTrue(bridge.central_accounts_logout()["success"])

    def test_successful_login_verifies_remote_session_without_local_privileges(self):
        user = {"id": "mock-uuid", "email": "qa-admin-01@example.invalid", "role": "ADMIN"}
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            api = factory.return_value
            api.login.return_value = {"success": True, "user": user}
            api.session.return_value = {"authenticated": True, "user": user}
            bridge = NativeWindowBridge()
            result = bridge.central_accounts_login(user["email"], "mock-password-not-real")
            self.assertTrue(result["success"])
            self.assertEqual(result["role"], "ADMIN")
            self.assertFalse(result["local_authorized"])
            status = bridge.central_accounts_status()
            self.assertTrue(status["authenticated"])
            self.assertFalse(status["local_authorized"])
            self.assertEqual(api.session.call_count, 2)
            self.assertTrue(bridge.central_accounts_logout()["success"])
            api.logout.assert_called_once()
            self.assertFalse(bridge.central_accounts_status()["authenticated"])

    def test_failed_session_proof_does_not_mark_logged_in(self):
        user = {"id": "user-id", "role": "USER", "email": "a@example.invalid"}
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            client = factory.return_value
            client.login.return_value = {"success": True, "user": user}
            client.session.return_value = {"authenticated": False}
            bridge = NativeWindowBridge()
            result = bridge.central_accounts_login(user["email"], "mock-password")
            self.assertFalse(result["success"])
            self.assertFalse(bridge.central_accounts_status()["authenticated"])

    def test_wrong_password_produces_safe_message(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            factory.return_value.login.side_effect = AccountAPIError(401)
            bridge = NativeWindowBridge()
            result = bridge.central_accounts_login("wrong@example.invalid", "mock-password")
            self.assertFalse(result["success"])
            self.assertIn("mật khẩu", result["error"])
            self.assertFalse(bridge.central_accounts_status()["authenticated"])

    def test_native_registration_creates_central_user_without_local_access(self):
        user = {"id": "registered-user", "role": "USER", "email": "new@example.invalid"}
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            api = factory.return_value
            api.register.return_value = {"success": True, "user": user}
            api.session.return_value = {"authenticated": True, "user": user}
            bridge = NativeWindowBridge()
            result = bridge.central_accounts_register(user["email"], "sample-new-password", "New User")
            self.assertTrue(result["success"])
            self.assertEqual(result["role"], "USER")
            self.assertFalse(result["local_authorized"])
            api.register.assert_called_once_with(user["email"], "sample-new-password", "New User")
            self.assertFalse(bridge.central_accounts_register(user["email"], "short", "New User")["success"])

    def test_supported_roles_only(self):
        for role in ("VIEWER", "TECHNICIAN", ""):
            with self.subTest(role=role), patch.dict(
                os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}
            ), patch("core.auth.central_client.CentralAccountsClient") as factory:
                user = {"id": "uuid", "role": role, "email": "a@example.invalid"}
                factory.return_value.login.return_value = {"success": True, "user": user}
                factory.return_value.session.return_value = {"authenticated": True, "user": user}
                bridge = NativeWindowBridge()
                self.assertFalse(bridge.central_accounts_login(user["email"], "mock-password")["success"])

    def test_admin_snapshot_requires_live_remote_admin_role(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge = NativeWindowBridge()
            self.assertFalse(bridge.central_accounts_admin_snapshot()["success"])
            api = factory.return_value
            bridge._central_accounts = api
            api.session.return_value = {"authenticated": True, "user": {"role": "USER"}}
            self.assertFalse(bridge.central_accounts_admin_snapshot()["success"])
            api.admin_snapshot.assert_not_called()
            api.session.return_value = {"authenticated": True, "user": {"role": "ADMIN"}}
            api.admin_snapshot.return_value = {"users": [], "roles": [], "tickets": []}
            self.assertEqual(bridge.central_accounts_admin_snapshot(),
                             {"success": True, "users": [], "roles": [], "tickets": []})

    def test_admin_changes_are_validated_and_not_local_privileges(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge = NativeWindowBridge()
            api = factory.return_value
            bridge._central_accounts = api
            api.session.return_value = {"authenticated": True, "user": {"role": "ADMIN"}}
            self.assertFalse(bridge.central_accounts_admin_create_user(
                "new@example.invalid", "test-password-long", "Test", "TECHNICIAN")["success"])
            api.admin_create_user.assert_not_called()
            self.assertTrue(bridge.central_accounts_admin_create_user(
                "new@example.invalid", "test-password-long", "Test", "SUPPORT")["success"])
            api.admin_create_user.assert_called_once_with(
                "new@example.invalid", "test-password-long", "Test", "SUPPORT")
            self.assertFalse(bridge.central_accounts_admin_update_status("invalid", "false")["success"])
            self.assertTrue(bridge.central_accounts_admin_update_status(
                "00000000-0000-0000-0000-000000000001", False)["success"])
            api.admin_update_status.assert_called_once()
            api.session.return_value = {"authenticated": False, "user": None}
            self.assertFalse(bridge.central_accounts_admin_update_role(
                "00000000-0000-0000-0000-000000000001", "USER")["success"])
            api.admin_update_role.assert_not_called()

    def test_support_actions_respect_live_role_and_do_not_write_without_request(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge = NativeWindowBridge()
            api = factory.return_value
            bridge._central_accounts = api
            api.session.return_value = {"authenticated": True, "user": {"role": "USER"}}
            api.support_tickets.return_value = [{"subject": "Sample"}]
            self.assertEqual(bridge.central_support_request("list", {}),
                             {"success": True, "role": "USER", "tickets": [{"subject": "Sample"}]})
            self.assertFalse(bridge.central_support_request("staff", {})["success"])
            self.assertFalse(bridge.central_support_request("escalate", {"ticket_id":
                "00000000-0000-0000-0000-000000000001"})["success"])
            self.assertFalse(bridge.central_support_request("reply", {
                "ticket_id":"00000000-0000-0000-0000-000000000001",
                "body":"Do not expose internal", "visibility":"INTERNAL"})["success"])
            api.support_reply.assert_not_called()
            api.support_escalate.assert_not_called()
            api.session.return_value = {"authenticated": False, "user": None}
            self.assertFalse(bridge.central_support_request("list", {})["success"])

    def test_staff_escalation_and_customer_creation_use_scoped_endpoints(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge = NativeWindowBridge()
            api = factory.return_value
            bridge._central_accounts = api
            api.session.return_value = {"authenticated": True, "user": {"role": "SUPPORT"}}
            ticket_id = "00000000-0000-0000-0000-000000000001"
            api.support_escalate.return_value = {"id": ticket_id}
            result = bridge.central_support_request("escalate", {"ticket_id":ticket_id, "note":"Escalate"})
            self.assertTrue(result["success"])
            api.support_escalate.assert_called_once_with(ticket_id, "Escalate")
            denied=bridge.central_support_request("create",{"subject":"Staff must not create","description":"Test","category":"GENERAL_HELP","priority":"NORMAL"})
            self.assertFalse(denied["success"])
            api.support_create.assert_not_called()
            api.session.return_value = {"authenticated":True,"user":{"role":"USER"}}
            api.support_create.return_value = {"id": ticket_id}
            result = bridge.central_support_request("create", {
                "subject":"QA example", "description":"A test request",
                "category":"GENERAL_HELP", "priority":"NORMAL"})
            self.assertTrue(result["success"])
            api.support_create.assert_called_once()
            self.assertFalse(bridge.central_support_request("detail", {"ticket_id":"../admin"})["success"])

    def test_native_ticket_categories_cover_the_local_support_taxonomy(self):
        from core.support.service import TICKET_CATEGORIES
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch(
            "core.auth.central_client.CentralAccountsClient"
        ) as factory:
            bridge = NativeWindowBridge()
            api = factory.return_value
            bridge._central_accounts = api
            api.session.return_value = {"authenticated": True, "user": {"role": "USER"}}
            api.support_create.return_value = {"id": "qa-ticket"}
            for category in sorted(TICKET_CATEGORIES):
                with self.subTest(category=category):
                    result = bridge.central_support_request("create", {
                        "subject": "QA taxonomy coverage", "description": "Mock ticket only",
                        "category": category, "priority": "NORMAL"})
                    self.assertTrue(result["success"])
                    self.assertEqual(api.support_create.call_args.args[1], category)


class NativeChangePasswordTests(unittest.TestCase):
    """The saved-session store is patched so tests never touch the real profile."""

    def _bridge(self, client):
        bridge = NativeWindowBridge()
        bridge._central_accounts = client
        return bridge

    def test_success_signs_out_locally_after_server_change(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch.object(
            NativeWindowBridge, "_clear_central_session", return_value=True
        ) as cleared, patch("core.auth.central_client.CentralAccountsClient") as factory:
            client = factory.return_value
            client.change_password.return_value = {"success": True, "reauthentication_required": True}
            bridge = self._bridge(client)
            result = bridge.central_accounts_change_password("old-password-1", "new-password-22")
            self.assertEqual(result, {"success": True, "reauthentication_required": True})
            client.change_password.assert_called_once_with("old-password-1", "new-password-22")
            self.assertIsNone(bridge._central_accounts)
            cleared.assert_called_once()

    def test_local_validation_and_wrong_password_keep_session(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch.object(
            NativeWindowBridge, "_clear_central_session", return_value=True
        ) as cleared, patch("core.auth.central_client.CentralAccountsClient") as factory:
            client = factory.return_value
            bridge = self._bridge(client)
            self.assertFalse(bridge.central_accounts_change_password("old-password-1", "short")["success"])
            self.assertFalse(bridge.central_accounts_change_password("same-password-1", "same-password-1")["success"])
            client.change_password.assert_not_called()
            client.change_password.side_effect = AccountAPIError(400)
            result = bridge.central_accounts_change_password("wrong-password", "new-password-22")
            self.assertFalse(result["success"])
            self.assertIn("không đúng", result["error"])
            self.assertIs(bridge._central_accounts, client)
            cleared.assert_not_called()

    def test_expired_session_reports_signed_out(self):
        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch.object(
            NativeWindowBridge, "_clear_central_session", return_value=True
        ), patch("core.auth.central_client.CentralAccountsClient") as factory:
            client = factory.return_value
            client.change_password.side_effect = AccountAPIError(401)
            bridge = self._bridge(client)
            result = bridge.central_accounts_change_password("old-password-1", "new-password-22")
            self.assertFalse(result["success"])
            self.assertTrue(result["signed_out"])
            self.assertIsNone(bridge._central_accounts)
            self.assertFalse(NativeWindowBridge().central_accounts_change_password("a", "new-password-22")["success"])

    def test_client_drops_cookies_only_when_server_ended_session(self):
        from core.auth.central_client import CentralAccountsClient
        client = CentralAccountsClient(origin="https://accounts.example.test")
        with patch.object(client, "request", return_value={"success": True}) as request, patch.object(
            client, "clear_saved_session"
        ) as cleared:
            self.assertEqual(client.change_password("old-password-1", "new-password-22"), {"success": True})
            request.assert_called_once_with("POST", "/api/auth/change-password", {
                "current_password": "old-password-1", "new_password": "new-password-22"})
            cleared.assert_called_once()
        with patch.object(client, "request", side_effect=AccountAPIError(400)), patch.object(
            client, "clear_saved_session"
        ) as cleared:
            with self.assertRaises(AccountAPIError):
                client.change_password("wrong", "new-password-22")
            cleared.assert_not_called()


if __name__ == "__main__":
    unittest.main()
