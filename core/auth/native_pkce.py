"""Native OAuth 2.0 PKCE primitives (no network, no persistence).

OAuth authorization codes must be short-lived and consumed by a server-backed
transaction store. This module is deliberately independent of the legacy
browser session and does not grant access by itself.
"""
import base64
import hashlib
import hmac
import secrets
import string
from urllib.parse import urlencode

_PKCE_ALPHABET = string.ascii_letters + string.digits + "-._~"


def create_code_verifier(length=64):
    if not 43 <= length <= 128:
        raise ValueError("RFC 7636 verifier length must be between 43 and 128.")
    return "".join(secrets.choice(_PKCE_ALPHABET) for _ in range(length))


def code_challenge(verifier):
    if not isinstance(verifier, str) or not 43 <= len(verifier) <= 128:
        raise ValueError("Invalid PKCE verifier length.")
    if any(char not in _PKCE_ALPHABET for char in verifier):
        raise ValueError("Invalid PKCE verifier character.")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def verify_code_verifier(verifier, expected_challenge):
    try:
        actual = code_challenge(verifier)
    except (ValueError, TypeError):
        return False
    return isinstance(expected_challenge, str) and hmac.compare_digest(
        actual, expected_challenge
    )


def create_state():
    return secrets.token_urlsafe(32)


def create_authorization_url(base_url, client_id, redirect_uri, state, verifier):
    if not base_url.startswith("https://"):
        raise ValueError("Authorization endpoint must use HTTPS.")
    if not redirect_uri.startswith("http://127.0.0.1:"):
        raise ValueError("Only loopback redirect URI is supported for Native.")
    if not state or len(state) < 32:
        raise ValueError("Unpredictable state is required.")
    if not client_id:
        raise ValueError("Client identifier required.")
    sep = "&" if "?" in base_url else "?"
    return base_url + sep + urlencode({
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "openid",
        "state": state,
        "code_challenge": code_challenge(verifier),
        "code_challenge_method": "S256",
    })
