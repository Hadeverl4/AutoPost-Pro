"""Read-only public HTTPS checks for the isolated AutoPost account service.

Run from Windows after adding the Cloudflare Published Application:
    .\\.venv\\Scripts\\python.exe -m tools.check_autopost_public_route
Optional password-based owner verification:
    .\\.venv\\Scripts\\python.exe -m tools.check_autopost_public_route --login

Never accepts a custom URL, disables TLS validation or logs passwords/cookies.
"""
import argparse
import getpass
import http.client
import http.cookiejar
import ipaddress
import json
import socket
import ssl
import sys
import urllib.error
import urllib.request

BASE = "https://autopost-auth-service.hyperixl.id.vn"
EMAIL = "qa-admin-01@example.invalid"
TIMEOUT_SECONDS = 8


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Diagnostic: connect to a known edge IP; TLS SNI checks the real hostname."""
    def __init__(self, host, *, edge_ip, **kwargs):
        super().__init__(host, **kwargs)
        self.edge_ip = edge_ip

    def connect(self):
        if self._tunnel_host:
            raise OSError("HTTPS proxy tunnels are not supported in edge-IP diagnostic mode.")
        sock = socket.create_connection(
            (self.edge_ip, self.port), self.timeout, self.source_address,
        )
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, edge_ip):
        super().__init__(context=ssl.create_default_context())
        self.edge_ip = edge_ip

    def https_open(self, request):
        return self.do_open(
            lambda host, **kwargs: _PinnedHTTPSConnection(
                host, edge_ip=self.edge_ip, **kwargs,
            ), request, context=self._context,
        )


def create_client(jar, edge_ip=None):
    handlers = [urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar), _NoRedirect()]
    if edge_ip is not None:
        address = ipaddress.ip_address(edge_ip)
        if not address.is_global or address.version != 4:
            raise ValueError("Only a verified public IPv4 edge address is allowed.")
        handlers.append(_PinnedHTTPSHandler(str(address)))
    return urllib.request.build_opener(*handlers)


def fetch(client, path, *, method="GET", payload=None, origin=None):
    headers = {"Accept": "application/json", "User-Agent": "AutoPostPro-Accounts/1.0"}
    if origin is not None:
        headers["Origin"] = origin
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        BASE + path, data=body, method=method, headers=headers,
    )
    try:
        with client.open(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        # Do not display response bodies: they may include user data.
        return error.code, None


def verify_public_endpoint(client):
    status, health = fetch(client, "/health")
    if status != 200 or health != {"ok": True, "service": "accounts"}:
        raise ValueError("Unexpected health endpoint response.")
    print("PASS HTTPS /health")

    status, session = fetch(client, "/api/auth/session")
    if status != 200 or not isinstance(session, dict) or session.get("authenticated") is not False:
        raise ValueError("Unauthenticated session endpoint failed.")
    print("PASS anonymous session")

    status, _ = fetch(client, "/api/support/tickets")
    if status != 401:
        raise ValueError("Support routes do not deny anonymous access.")
    print("PASS support authentication gate (401)")

    status, _ = fetch(client, "/api/videos")
    if status != 404:
        raise ValueError("A publishing route appears to be exposed.")
    print("PASS publishing routes absent (404)")

    status, _ = fetch(client, "/api/auth/register", method="POST", payload={
        "email": "probe@example.invalid", "password": "never-registered",
    })
    if status != 403:
        raise ValueError("Cross-origin mutation protection failed.")
    print("PASS missing-origin mutation denied (403)")


def verify_admin(client):
    password = getpass.getpass("QA ADMIN password (hidden; sent only over HTTPS): ")
    if not password:
        raise ValueError("Password was not supplied.")
    try:
        status, login = fetch(client, "/api/auth/login", method="POST",
                              origin=BASE, payload={"email": EMAIL, "password": password})
    finally:
        del password
    if status != 200 or not isinstance(login, dict) or login.get("user", {}).get("role") != "ADMIN":
        print("ADMIN_LOGIN_FAILED", status)
        raise ValueError("Login validation failed.")
    print("PASS HTTPS ADMIN login")
    try:
        status, session = fetch(client, "/api/auth/session")
        if status != 200 or not session.get("authenticated") or session.get("user", {}).get("role") != "ADMIN":
            raise ValueError("Admin session validation failed.")
        print("PASS HTTPS ADMIN session")
        status, roles = fetch(client, "/api/auth/roles")
        if status != 200 or not isinstance(roles, dict) or "roles" not in roles:
            raise ValueError("Admin access control validation failed.")
        print("PASS HTTPS ADMIN permissions")
    finally:
        status, _ = fetch(client, "/api/auth/logout", method="POST",
                          origin=BASE, payload={})
        print("ADMIN_LOGOUT", "PASS" if status == 200 else "UNCONFIRMED", status)


def main():
    parser = argparse.ArgumentParser(description="Verify AutoPost account HTTPS route.")
    parser.add_argument("--login", action="store_true", help="Also verify QA ADMIN with private password prompt.")
    parser.add_argument("--edge-ip", help="Diagnostic public Cloudflare IP when the local DNS cache is stale; TLS hostname validation stays enabled.")
    args = parser.parse_args()
    jar = http.cookiejar.CookieJar()
    try:
        client = create_client(jar, args.edge_ip)
        verify_public_endpoint(client)
        if args.login:
            verify_admin(client)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print("HTTPS route unavailable:", type(error).__name__)
        return 2
    except (ValueError, KeyError, TypeError) as error:
        print("Public route check failed:", str(error))
        return 2
    finally:
        jar.clear()
    print("PUBLIC_HTTPS_CHECK_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
