"""Short-lived, session-bound Cloud access tokens (staging foundation).

Token signatures authenticate claims, but authorization MUST also check the
corresponding persistent CloudSession and current user privileges.
"""
import uuid
from datetime import datetime, timezone
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from sqlalchemy import select
from core.auth.cloud_models import CloudSession
from core.auth.cloud_transactions import as_utc


class InvalidAccessToken(ValueError):
    pass


def _serializer(secret):
    if not isinstance(secret, str) or len(secret) < 32:
        raise ValueError("Strong access-token signing secret required.")
    return URLSafeTimedSerializer(secret, salt="autopost-cloud-access-v1")


def issue_access_token(session, *, secret):
    if not session.id or not session.user_id:
        raise ValueError("Persisted session required.")
    return _serializer(secret).dumps({
        "sid": str(session.id), "uid": str(session.user_id),
        "did": session.device_id,
        "v": 1,
    })


def verify_access_token(db, token, *, secret, max_age=600, now=None):
    """No permission granted unless signature, age and DB session all pass."""
    if not token or max_age < 1 or max_age > 600:
        raise InvalidAccessToken("Invalid access token.")
    try:
        claims = _serializer(secret).loads(token, max_age=max_age)
        if claims.get("v") != 1:
            raise ValueError("Invalid token version.")
        sid, uid = uuid.UUID(claims["sid"]), uuid.UUID(claims["uid"])
        did = claims["did"]
        if not isinstance(did, str) or not did:
            raise ValueError("Invalid device.")
    except (BadSignature, SignatureExpired, ValueError, KeyError, TypeError) as exc:
        raise InvalidAccessToken("Invalid or expired access token.") from exc
    record = db.scalar(select(CloudSession).where(CloudSession.id == sid))
    now = now or datetime.now(timezone.utc)
    if (record is None or record.user_id != uid or record.device_id != did
            or record.revoked_at is not None or as_utc(record.expires_at) <= now):
        raise InvalidAccessToken("Session inactive.")
    return record
