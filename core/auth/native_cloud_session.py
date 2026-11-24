"""Opt-in Native Cloud session coordinator, deliberately not wired into UI.

Only refresh tokens are persisted via DPAPI. Access tokens stay in memory.
No background login, automatic publishing or offline entitlement is enabled.
"""
import json
import urllib.error
import urllib.request
from core.auth.native_cloud_client import begin_login, validate_cloud_base, CloudLoginError


class NativeCloudSession:
    def __init__(self, base_url, device_id, token_store):
        self.base_url = validate_cloud_base(base_url)
        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("Device identifier required.")
        self.device_id = device_id
        self.store = token_store
        self.access_token = None

    def _apply(self, result):
        if not isinstance(result, dict):
            raise CloudLoginError("Invalid Cloud token response.")
        access = result.get("access_token")
        refresh = result.get("refresh_token")
        if (not isinstance(access, str) or not access or not isinstance(refresh, str)
                or not refresh or result.get("token_type", "").lower() != "bearer"):
            raise CloudLoginError("Incomplete Cloud credentials.")
        self.store.save(refresh)
        self.access_token = access
        return True

    def login(self):
        return self._apply(begin_login(self.base_url, device_id=self.device_id))

    def verify_identity(self, *, timeout=10):
        """Verify active Cloud session. Never assign a local application role."""
        if not self.access_token:
            raise CloudLoginError("No Cloud access token.")
        from core.auth.native_cloud_transport import get_session_json
        data = get_session_json(self.base_url + "/oauth/session", self.access_token,
                                timeout=timeout)
        if (data.get("authenticated") is not True
                or not isinstance(data.get("user_id"), str) or not data["user_id"]
                or not isinstance(data.get("session_id"), str) or not data["session_id"]
                or data.get("device_id") != self.device_id):
            raise CloudLoginError("Cloud session identity mismatch.")
        return {"user_id": data["user_id"], "session_id": data["session_id"]}

    def resume(self, *, timeout=10):
        old = self.store.load()
        if not old:
            return False
        payload = json.dumps({"grant_type": "refresh_token",
                              "client_id": "autopost-native", "refresh_token": old}).encode("utf-8")
        try:
            from core.auth.native_cloud_transport import post_token_json
            result = post_token_json(self.base_url + "/oauth/refresh", json.loads(payload), timeout=timeout)
            return self._apply(result)
        except Exception:
            self.access_token = None
            raise

    def logout_local(self):
        self.access_token = None
        self.store.clear()

    def logout(self, *, timeout=10):
        """Revoke remote family when possible; always clear local credentials.

        Return False if remote revocation could not be confirmed. Offline
        logout never claims server revocation and never grants offline access.
        """
        token = self.access_token
        revoked = False
        try:
            if token:
                from core.auth.native_cloud_transport import post_token_json
                result = post_token_json(self.base_url + "/oauth/revoke", {},
                                         headers={"Authorization": "Bearer " + token},
                                         timeout=timeout)
                revoked = result == {"revoked": True}
        except (OSError, ValueError, urllib.error.URLError, CloudLoginError):
            revoked = False
        finally:
            self.logout_local()
        return revoked
