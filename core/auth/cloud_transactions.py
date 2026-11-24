"""Transactional primitives for Cloud Auth staging only.

PostgreSQL serializes refresh rotations per family using a transaction-scoped
advisory lock; the caller MUST commit before returning credentials.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text

from core.auth.cloud_models import AuthorizationCode, CloudSession
from core.auth.cloud_sessions import (
    token_digest, new_bearer_token, verify_one_time_code, valid_refresh_session,
)


class InvalidGrant(ValueError):
    pass


def utcnow():
    return datetime.now(timezone.utc)


def as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def consume_authorization_code(db, *, code, client_id, redirect_uri, verifier, device_id, now=None):
    """Consume code under row lock; do not return token before DB commit."""
    now = now or utcnow()
    try:
        digest = token_digest(code)
    except (ValueError, UnicodeEncodeError):
        raise InvalidGrant("Invalid authorization code.")
    record = db.scalar(
        select(AuthorizationCode).where(AuthorizationCode.code_hash == digest).with_for_update()
    )
    if record is None:
        raise InvalidGrant("Invalid or expired authorization code.")
    record.expires_at = as_utc(record.expires_at)
    if not verify_one_time_code(
        record, code=code, client_id=client_id, redirect_uri=redirect_uri,
        verifier=verifier, now=now,
    ):
        raise InvalidGrant("Invalid or expired authorization code.")
    record.consumed_at = now
    token = new_bearer_token()
    session = CloudSession(
        user_id=record.user_id, device_id=device_id,
        refresh_hash=token_digest(token), family_id=uuid.uuid4(),
        expires_at=now + timedelta(days=30),
    )
    db.add(session)
    db.flush()
    return session, token


def _lock_family(db, family_id):
    """Serialize even when a second request races while a new row is inserted.

    SELECT FOR UPDATE over existing rows alone does not protect new family
    members against phantom insertion. Advisory key is stable across workers.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:family, 0))"),
            {"family": str(family_id)},
        )


def rotate_refresh_token(db, *, refresh_token, now=None):
    """Rotate refresh token, or signal replay after revoking the entire family."""
    now = now or utcnow()
    try:
        digest = token_digest(refresh_token)
    except (ValueError, UnicodeEncodeError):
        raise InvalidGrant("Invalid refresh token.")
    # First locate family WITHOUT a row lock, to ensure a consistent lock order.
    initial = db.scalar(select(CloudSession).where(CloudSession.refresh_hash == digest))
    if initial is None:
        raise InvalidGrant("Invalid refresh token.")
    _lock_family(db, initial.family_id)
    # Expire the identity map so the lock-protected query sees other workers'
    # committed revocations/rotations, not a stale ORM object.
    db.expire_all()
    record = db.scalar(
        select(CloudSession).where(CloudSession.refresh_hash == digest).with_for_update()
    )
    if record is None:
        raise InvalidGrant("Invalid refresh token.")
    family = db.scalars(
        select(CloudSession).where(CloudSession.family_id == record.family_id).with_for_update()
    ).all()
    if record.revoked_at is not None:
        for member in family:
            member.revoked_at = now
        db.flush()
        return None, None, True
    record.expires_at = as_utc(record.expires_at)
    if not valid_refresh_session(record, refresh_token, now=now):
        raise InvalidGrant("Expired refresh token.")
    record.revoked_at = now
    token = new_bearer_token()
    replacement = CloudSession(
        user_id=record.user_id, device_id=record.device_id,
        family_id=record.family_id, refresh_hash=token_digest(token),
        expires_at=now + timedelta(days=30),
    )
    db.add(replacement)
    db.flush()
    return replacement, token, False
