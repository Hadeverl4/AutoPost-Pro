"""Pure, fail-closed helpers for the future persisted cloud session engine."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from core.auth.native_pkce import verify_code_verifier


def token_digest(token: str) -> str:
    if not isinstance(token, str) or not token:
        raise ValueError("Missing token.")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def new_bearer_token() -> str:
    return secrets.token_urlsafe(48)


def verify_one_time_code(record, *, code, client_id, redirect_uri, verifier, now=None):
    """Validate a code record; the caller MUST atomically mark it consumed in DB.

    No authorization is granted by this helper alone.
    """
    now = now or datetime.now(timezone.utc)
    if record.consumed_at is not None or record.expires_at <= now:
        return False
    if record.client_id != client_id or record.redirect_uri != redirect_uri:
        return False
    try:
        digest = token_digest(code)
    except (ValueError, UnicodeEncodeError):
        return False
    return hmac.compare_digest(record.code_hash, digest) and verify_code_verifier(
        verifier, record.code_challenge
    )


def valid_refresh_session(record, refresh_token, *, now=None):
    now = now or datetime.now(timezone.utc)
    if record.revoked_at is not None or record.expires_at <= now:
        return False
    try:
        digest = token_digest(refresh_token)
    except (ValueError, UnicodeEncodeError):
        return False
    return hmac.compare_digest(digest, record.refresh_hash)
