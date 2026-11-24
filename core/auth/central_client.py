"""Small HTTPS-only account client for AutoPost Pro desktop.
Opt-in component: does not change the existing local login implementation.
"""
import http.cookiejar
import json
import re
import urllib.error
import urllib.request
import uuid
import threading
import time
from urllib.parse import urlsplit

DEFAULT_ORIGIN = "https://autopost-auth-service.hyperixl.id.vn"


class AccountAPIError(Exception):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"Account API returned HTTP {status}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward account passwords or cookies to a redirected hostname."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CentralAccountsClient:
    def __init__(self, origin=DEFAULT_ORIGIN, timeout=10, session_store=None):
        parts = urlsplit(origin)
        if (parts.scheme != "https" or not parts.hostname or parts.username or
                parts.password or parts.path not in ("", "/") or parts.query or parts.fragment):
            raise ValueError("An HTTPS origin is required")
        self.origin = origin.rstrip("/")
        self.timeout = timeout
        self.cookies = http.cookiejar.CookieJar()
        self.http = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies), _NoRedirect())
        self.session_store = session_store
        self._remember_session = False
        self._saved_snapshot = None
        self._lock = threading.RLock()

    def request(self, method, path, data=None):
        with self._lock:
            return self._request(method, path, data)

    def _request(self, method, path, data=None):
        support_path = (path in {"/api/support/tickets", "/api/support/staff"}
                        or bool(re.fullmatch(
                            r"/api/support/tickets/[0-9a-f-]{36}(?:/messages|/assign|/escalate|/status)?",
                            path)))
        if (not (path.startswith("/api/auth/") or support_path)
                or "//" in path or "?" in path or "#" in path):
            raise ValueError("Only account and support API paths are supported")
        body = None if data is None else json.dumps(data).encode("utf-8")
        # Identify the legitimate native application instead of urllib's
        # default User-Agent, which the configured edge policy rejects.
        headers = {"Accept": "application/json", "Origin": self.origin,
                   "User-Agent": "AutoPostPro-Accounts/1.0"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.origin + path, data=body,
                                     headers=headers, method=method)
        try:
            with self.http.open(req, timeout=self.timeout) as response:
                result = json.load(response)
            if self._remember_session:
                self.remember_session()
            return result
        except urllib.error.HTTPError as exc:
            raise AccountAPIError(exc.code) from None

    def remember_session(self):
        """Persist only origin-scoped secure cookies, after server verification."""
        with self._lock:
            self._remember_session = True
            if self.session_store is None:
                return False
            host = urlsplit(self.origin).hostname
            cookies = []
            for cookie in self.cookies:
                if cookie.domain.lstrip(".").lower() != host or not cookie.secure or cookie.is_expired():
                    continue
                cookies.append({"name":cookie.name, "value":cookie.value, "domain":cookie.domain,
                    "path":cookie.path, "expires":cookie.expires, "domain_specified":cookie.domain_specified,
                    "domain_initial_dot":cookie.domain_initial_dot})
            snapshot = json.dumps({"origin":self.origin, "cookies":cookies}, sort_keys=True)
            try:
                if len(snapshot.encode("utf-8")) > 12000:
                    return False
                if not cookies:
                    self.session_store.clear()
                    self._saved_snapshot = None
                    return False
                if snapshot != self._saved_snapshot:
                    self.session_store.save(snapshot)
                    self._saved_snapshot = snapshot
                return True
            except Exception:
                return False

    def restore_session(self):
        with self._lock:
            if self.session_store is None:
                return False
            try:
                saved = self.session_store.load()
                if saved is None:
                    return False
                data = json.loads(saved)
                if data.get("origin") != self.origin or not isinstance(data.get("cookies"), list) or len(data["cookies"]) > 20:
                    raise ValueError("Invalid session snapshot.")
                restored = []
                for raw in data["cookies"]:
                    name, value = raw["name"], raw["value"]
                    if (not isinstance(name,str) or not re.fullmatch(r"[\w-]{1,128}",name)
                            or not isinstance(value,str) or not 1 <= len(value) <= 8192
                            or raw["domain"].lstrip(".").lower() != urlsplit(self.origin).hostname
                            or not isinstance(raw["path"],str) or not raw["path"].startswith("/") or len(raw["path"]) > 256
                            or any(character in value for character in "\r\n\x00")):
                        raise ValueError("Invalid cookie.")
                    expires = raw["expires"]
                    if expires is not None and (not isinstance(expires,int) or expires <= time.time()):
                        continue
                    restored.append(http.cookiejar.Cookie(
                        version=0, name=name, value=value, port=None, port_specified=False,
                        domain=raw["domain"], domain_specified=bool(raw.get("domain_specified")),
                        domain_initial_dot=bool(raw.get("domain_initial_dot")), path=raw["path"],
                        path_specified=True, secure=True, expires=expires, discard=expires is None,
                        comment=None, comment_url=None, rest={"HttpOnly":None}, rfc2109=False))
                self.cookies.clear()
                for cookie in restored:
                    self.cookies.set_cookie(cookie)
                if not restored:
                    self.session_store.clear()
                return bool(restored)
            except Exception:
                self.cookies.clear()
                try:
                    self.session_store.clear()
                except Exception:
                    pass
                return False

    def clear_saved_session(self):
        with self._lock:
            self._remember_session = False
            self._saved_snapshot = None
            if self.session_store is not None:
                self.session_store.clear()

    def login(self, email, password):
        return self.request("POST", "/api/auth/login",
                            {"email": email, "password": password})

    def register(self, email, password, full_name=None):
        """Create only a central USER account; server owns the role."""
        return self.request("POST", "/api/auth/register", {
            "email": email, "password": password, "full_name": full_name,
        })

    def session(self):
        return self.request("GET", "/api/auth/session")

    def me(self):
        return self.request("GET", "/api/auth/me")

    def logout(self):
        self.clear_saved_session()
        try:
            return self.request("POST", "/api/auth/logout", {})
        finally:
            self.cookies.clear()

    def change_password(self, current_password, new_password):
        """The server clears its session after a credential change, so drop ours too."""
        try:
            result = self.request("POST", "/api/auth/change-password", {
                "current_password": current_password, "new_password": new_password,
            })
        except AccountAPIError as error:
            if error.status == 401:  # Session already gone on the server.
                self.clear_saved_session()
                self.cookies.clear()
            raise
        self.clear_saved_session()
        self.cookies.clear()
        return result

    def admin_snapshot(self):
        """Server validates user.manage on every admin resource request."""
        users = self.request("GET", "/api/auth/users")
        roles = self.request("GET", "/api/auth/roles")
        tickets = self.request("GET", "/api/support/tickets")
        return {"users": users["users"], "roles": roles["roles"],
                "tickets": tickets["items"]}

    def admin_create_user(self, email, password, full_name, role_name):
        return self.request("POST", "/api/auth/users", {
            "email": email, "password": password, "full_name": full_name,
            "role_name": role_name,
        })

    def admin_update_role(self, user_id, role_name):
        identity = str(uuid.UUID(user_id))
        return self.request("PUT", f"/api/auth/users/{identity}/role",
                            {"role_name": role_name})

    def admin_update_status(self, user_id, is_active):
        identity = str(uuid.UUID(user_id))
        return self.request("PUT", f"/api/auth/users/{identity}/status",
                            {"is_active": is_active})

    # Support ticket operations are always authorized on the server against
    # the same authenticated central account cookie.
    def support_tickets(self):
        return self.request("GET", "/api/support/tickets")["items"]

    def support_ticket(self, ticket_id):
        identity = str(uuid.UUID(ticket_id))
        return self.request("GET", f"/api/support/tickets/{identity}")["ticket"]

    def support_staff(self):
        return self.request("GET", "/api/support/staff")["items"]

    def support_create(self, subject, category, priority, description, diagnostic_context=None):
        return self.request("POST", "/api/support/tickets", {
            "subject": subject, "category": category,
            "priority": priority, "description": description,
            "diagnostic_context": diagnostic_context or {},
        })["ticket"]

    def support_incident(self, subject, category, priority, description):
        return self.request("POST", "/api/support/incidents", {
            "subject":subject,"category":category,"priority":priority,"description":description})["ticket"]

    def support_takeover(self, ticket_id):
        return self.request("POST", f"/api/support/tickets/{uuid.UUID(ticket_id)}/takeover", {})["ticket"]

    def support_reopen(self, ticket_id):
        return self.request("POST", f"/api/support/tickets/{uuid.UUID(ticket_id)}/reopen", {})["ticket"]

    def support_reply(self, ticket_id, body, visibility):
        identity = str(uuid.UUID(ticket_id))
        return self.request("POST", f"/api/support/tickets/{identity}/messages",
                            {"body": body, "visibility": visibility})["ticket"]

    def support_status(self, ticket_id, status):
        identity = str(uuid.UUID(ticket_id))
        return self.request("PUT", f"/api/support/tickets/{identity}/status",
                            {"status": status})["ticket"]

    def support_assign(self, ticket_id, user_id):
        identity = str(uuid.UUID(ticket_id))
        assignee = str(uuid.UUID(user_id)) if user_id else None
        return self.request("POST", f"/api/support/tickets/{identity}/assign",
                            {"assigned_to_user_id": assignee})["ticket"]

    def support_escalate(self, ticket_id, note):
        identity = str(uuid.UUID(ticket_id))
        return self.request("POST", f"/api/support/tickets/{identity}/escalate",
                            {"target_role": "ADMIN", "note": note or None})["ticket"]
