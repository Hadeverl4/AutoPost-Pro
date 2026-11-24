"""Server-side OAuth authorization-code issuance, staging only.

Requires a trusted authenticated principal supplied by the session-based
authorization UI. The token endpoint must NEVER issue a code from a user ID
supplied by the Native client.
"""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from core.auth.cloud_models import AuthorizationCode
from core.auth.cloud_sessions import new_bearer_token, token_digest


_S256 = re.compile(r"^[A-Za-z0-9_-]{43}$")
_LOOPBACK_PATH = "/callback"


def validate_native_request(client_id, redirect_uri, challenge, state):
    if client_id != "autopost-native":
        raise ValueError("Unknown OAuth client.")
    parsed = urlsplit(redirect_uri)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or parsed.port is None or parsed.port == 0
            or parsed.path != _LOOPBACK_PATH or parsed.query
            or parsed.fragment or parsed.username or parsed.password):
        raise ValueError("Invalid Native loopback callback.")
    if not isinstance(challenge, str) or not _S256.fullmatch(challenge):
        raise ValueError("PKCE S256 challenge required.")
    if not isinstance(state, str) or len(state) < 32 or len(state) > 256:
        raise ValueError("Invalid state.")
    return True


def issue_authorization_code(db, *, user_id, client_id, redirect_uri,
                             challenge, state, now=None):
    validate_native_request(client_id, redirect_uri, challenge, state)
    if not user_id:
        raise ValueError("An authenticated user is required.")
    now = now or datetime.now(timezone.utc)
    code = new_bearer_token()
    db.add(AuthorizationCode(
        user_id=user_id, code_hash=token_digest(code),
        client_id=client_id, redirect_uri=redirect_uri,
        code_challenge=challenge, expires_at=now + timedelta(minutes=2),
    ))
    db.flush()
    return code
