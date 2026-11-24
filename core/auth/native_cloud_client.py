"""Native Cloud OAuth client foundation; explicit opt-in, no app integration yet.

Uses the system browser and a dynamically assigned loopback listener.
Never stores credentials and never follows redirects to untrusted hosts.
"""
import json
import secrets
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from core.auth.native_pkce import create_code_verifier, create_state, create_authorization_url


class CloudLoginError(RuntimeError):
    pass


def validate_cloud_base(base):
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise CloudLoginError("A public HTTPS Cloud Auth endpoint is required.")
    if parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise CloudLoginError("Invalid Cloud Auth base URL.")
    return base.rstrip("/")


def native_authorization_request(base, callback, verifier, state):
    base = validate_cloud_base(base)
    return create_authorization_url(
        base + "/oauth/authorize", "autopost-native", callback, state, verifier
    )


def exchange_code(base, code, verifier, redirect_uri, *, device_id, timeout=10):
    base = validate_cloud_base(base)
    payload = json.dumps({
        "grant_type": "authorization_code", "client_id": "autopost-native",
        "code": code, "code_verifier": verifier, "redirect_uri": redirect_uri,
        "device_id": device_id,
    }).encode("utf-8")
    from core.auth.native_cloud_transport import post_token_json
    return post_token_json(base + "/oauth/token", json.loads(payload), timeout=timeout)


def begin_login(base, *, device_id, timeout=120):
    """Run only from an explicit user Login action; not during app startup.

    No tokens are persisted. Caller is responsible for an OS-secure token store.
    """
    validate_cloud_base(base)
    verifier, state = create_code_verifier(), create_state()
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            valid = (parsed.path == "/callback" and
                     not parsed.fragment and
                     len(params.get("state", [])) == 1 and
                     secrets.compare_digest(params["state"][0], state) and
                     len(params.get("code", [])) == 1 and
                     bool(params["code"][0]))
            if valid:
                result["code"] = params["code"][0]
            self.send_response(200 if valid else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"Authentication received. Return to AutoPost Pro." if valid else b"Invalid callback.")
        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Callback)
    if timeout <= 0:
        server.server_close()
        raise CloudLoginError("Login timeout must be positive.")
    deadline = time.monotonic() + min(timeout, 120)
    callback = "http://127.0.0.1:{}/callback".format(server.server_port)
    try:
        if not webbrowser.open(native_authorization_request(base, callback, verifier, state)):
            raise CloudLoginError("Unable to open system browser.")
        while "code" not in result:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CloudLoginError("Login callback timed out.")
            server.timeout = min(remaining, 1.0)
            server.handle_request()
        if "code" not in result:
            raise CloudLoginError("Login callback missing or invalid.")
        return exchange_code(base, result["code"], verifier, callback, device_id=device_id)
    finally:
        server.server_close()
