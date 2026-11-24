import http.cookiejar
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.auth.central_client import CentralAccountsClient, AccountAPIError
from core.auth.native_token_store import NativeTokenStore
from desktop_native import NativeWindowBridge


def session_cookie(expires=None, domain="autopost-auth-service.hyperixl.id.vn"):
    return http.cookiejar.Cookie(
        version=0, name="autopost_accounts_session", value="signed-fixture-session", port=None,
        port_specified=False, domain=domain, domain_specified=False, domain_initial_dot=False,
        path="/", path_specified=True, secure=True, expires=expires, discard=expires is None,
        comment=None, comment_url=None, rest={"HttpOnly":None}, rfc2109=False)


@unittest.skipUnless(os.name == "nt", "Requires Windows DPAPI")
class CentralSessionPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = NativeTokenStore(Path(self.temp.name), filename="session.dpapi")
        self.user = {"id":"fixture-user", "role":"USER", "email":"qa@example.invalid"}

    def client(self, authenticated=True):
        client = CentralAccountsClient(session_store=self.store)
        client.session = Mock(return_value={"authenticated":authenticated, "user":self.user if authenticated else None})
        return client

    def saved_client(self):
        client = self.client()
        client.cookies.set_cookie(session_cookie(int(time.time()) + 3600))
        self.assertTrue(client.remember_session())
        return client

    def test_login_restart_revalidates_and_logout_removes_encrypted_session(self):
        first = self.client()

        def login(email, password):
            first.cookies.set_cookie(session_cookie(int(time.time()) + 3600))
            return {"success":True,"user":self.user}

        first.login = login
        second = self.client()
        second.logout = Mock(side_effect=OSError("offline fixture"))
        with patch.dict(os.environ,{"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED":"1"}), patch.object(
            NativeWindowBridge,"_central_session_store",return_value=self.store
        ):
            with patch.object(NativeWindowBridge,"_new_central_client",return_value=first):
                result = NativeWindowBridge().central_accounts_login(self.user['email'],'do-not-store-password')
            self.assertTrue(result['remembered'])
            account_store = NativeWindowBridge()._central_account_store().session(self.user["id"])
            ciphertext = account_store.path.read_bytes()
            self.assertNotIn(b'signed-fixture-session',ciphertext)
            self.assertNotIn(b'do-not-store-password',ciphertext)
            with patch.object(NativeWindowBridge,"_new_central_client",return_value=second):
                reopened = NativeWindowBridge()
                status = reopened.central_accounts_status()
                self.assertTrue(status['authenticated'])
                self.assertEqual(status['role'],'USER')
                second.session.assert_called_once()
                self.assertTrue(reopened.central_accounts_logout()['success'])
            self.assertFalse(self.store.path.exists())
            self.assertFalse(account_store.path.exists())
            self.assertFalse(second._remember_session)

    def test_switch_saved_accounts_across_restart_and_preserve_current_on_failure(self):
        other = {"id": "other-user", "role": "ADMIN", "email": "other@example.invalid"}
        users = {"fixture-cookie": self.user, "other-cookie": other}

        def new_client():
            client = CentralAccountsClient()

            def login(email, _password):
                value = next(key for key, user in users.items() if user["email"] == email)
                cookie = session_cookie(int(time.time()) + 3600)
                cookie.value = value
                client.cookies.set_cookie(cookie)
                return {"success": True, "user": users[value]}

            def session():
                user = next((users[cookie.value] for cookie in client.cookies), None)
                return {"authenticated": user is not None, "user": user}

            client.login = Mock(side_effect=login)
            client.session = Mock(side_effect=session)
            client.logout = Mock()
            return client

        with patch.dict(os.environ, {"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1"}), patch.object(
            NativeWindowBridge, "_central_session_store", return_value=self.store
        ), patch.object(NativeWindowBridge, "_new_central_client", side_effect=new_client):
            bridge = NativeWindowBridge()
            self.assertTrue(bridge.central_accounts_login(self.user["email"], "fixture-password")["success"])
            self.assertTrue(bridge.central_accounts_switch(other["email"], "fixture-password")["success"])
            bridge = NativeWindowBridge()
            self.assertEqual(bridge.central_accounts_status()["id"], other["id"])
            self.assertEqual(bridge.central_accounts_saved()["items"], [
                {"id": other["id"], "email": other["email"], "active": True},
                {"id": self.user["id"], "email": self.user["email"], "active": False},
            ])
            self.assertFalse(bridge.central_accounts_use_saved("unknown")["success"])
            self.assertEqual(bridge.central_accounts_use_saved(self.user["id"])["id"], self.user["id"])
            bridge._central_accounts.login.assert_not_called()
            current = bridge._central_accounts
            candidate = new_client()
            candidate.session.side_effect = OSError("offline fixture")
            with patch.object(bridge, "_new_central_client", return_value=candidate):
                self.assertFalse(bridge.central_accounts_use_saved(other["id"])["success"])
            self.assertIs(bridge._central_accounts, current)
            self.assertTrue(bridge.central_accounts_logout()["success"])
            self.assertTrue(bridge.central_accounts_use_saved(self.user["id"])["reauthentication_required"])
            self.assertEqual(bridge.central_accounts_use_saved(other["id"])["id"], other["id"])
            self.assertEqual(NativeWindowBridge().central_accounts_status()["id"], other["id"])

    def test_network_outage_keeps_disk_session_without_granting_authentication(self):
        self.saved_client()
        offline = self.client()
        offline.session.side_effect = OSError('offline fixture')
        with patch.dict(os.environ,{"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED":"1"}), patch.object(
            NativeWindowBridge,"_central_session_store",return_value=self.store
        ), patch.object(NativeWindowBridge,"_new_central_client",return_value=offline):
            bridge = NativeWindowBridge()
            self.assertFalse(bridge.central_accounts_status()['authenticated'])
            self.assertIsNone(bridge._central_accounts)
            self.assertTrue(self.store.path.exists())
            offline.session.side_effect = None
            self.assertTrue(bridge.central_accounts_status()['authenticated'])

    def test_server_rejection_clears_saved_session(self):
        for rejected in (False,401,403):
            self.saved_client()
            client = self.client(authenticated=False)
            if rejected:
                client.session.side_effect=AccountAPIError(rejected)
            with patch.dict(os.environ,{"AUTOPOST_CENTRAL_ACCOUNTS_ENABLED":"1"}), patch.object(
                NativeWindowBridge,"_central_session_store",return_value=self.store
            ), patch.object(NativeWindowBridge,"_new_central_client",return_value=client):
                self.assertFalse(NativeWindowBridge().central_accounts_status()['authenticated'])
                self.assertFalse(self.store.path.exists())

    def test_expired_foreign_and_corrupt_snapshots_cannot_restore(self):
        self.saved_client()
        different = CentralAccountsClient(origin="https://other.example.invalid",session_store=self.store)
        self.assertFalse(different.restore_session())
        self.assertFalse(self.store.path.exists())
        self.saved_client()
        with patch('core.auth.central_client.time.time',return_value=time.time()+7200):
            self.assertFalse(self.client().restore_session())
        self.store.path.write_bytes(b'broken fixture')
        self.assertFalse(self.client().restore_session())
        self.assertFalse(self.store.path.exists())

    def test_foreign_cookie_excluded_and_renewed_cookie_saved(self):
        client = self.saved_client()
        client.cookies.set_cookie(session_cookie(int(time.time())+3600,'foreign.example.invalid'))
        client.cookies.set_cookie(session_cookie(int(time.time())+7200))
        self.assertTrue(client.remember_session())
        restored = self.client()
        self.assertTrue(restored.restore_session())
        self.assertEqual(len(list(restored.cookies)),1)
        self.assertGreater(list(restored.cookies)[0].expires,time.time()+7000)


if __name__ == '__main__':
    unittest.main()
