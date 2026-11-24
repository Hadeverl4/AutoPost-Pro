"""Cloud OAuth HTTP endpoints (staging-only, opt-in).

Browser authorization requires a valid server session plus same-origin POST.
Token redemption requires PKCE; no browser cookie is trusted at /oauth/token.
"""
import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select
from datetime import datetime, timezone

from core.auth.cloud_oauth_issue import issue_authorization_code
from core.auth.cloud_transactions import InvalidGrant, consume_authorization_code, rotate_refresh_token
from core.auth.cloud_access_tokens import issue_access_token, verify_access_token, InvalidAccessToken
from core.auth.cloud_models import CloudSession
from core.auth.cloud_transactions import _lock_family
from core.auth.service import get_user_by_id
from core.db.session import get_db

router = APIRouter(prefix="/oauth", tags=["cloud-oauth"])


class AuthorizeBody(BaseModel):
    client_id: str = Field(min_length=1, max_length=80)
    redirect_uri: str = Field(min_length=1, max_length=512)
    code_challenge: str = Field(min_length=43, max_length=128)
    code_challenge_method: str
    state: str = Field(min_length=32, max_length=256)


class ExchangeBody(BaseModel):
    grant_type: str
    client_id: str
    redirect_uri: str
    code: str
    code_verifier: str
    device_id: str = Field(min_length=1, max_length=128)


class RefreshBody(BaseModel):
    client_id: str
    grant_type: str
    refresh_token: str


def _bearer_session(request: Request, db: Session):
    authorization = request.headers.get("authorization", "")
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(401, "Bearer access token required.")
    try:
        session = verify_access_token(db, parts[1], secret=request.app.state.cloud_token_secret)
    except InvalidAccessToken as exc:
        raise HTTPException(401, "Invalid access token.") from exc
    user = get_user_by_id(db, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Inactive account.")
    return session


@router.get("/session")
def current_cloud_session(request: Request, db: Session = Depends(get_db)):
    session = _bearer_session(request, db)
    return {"authenticated": True, "user_id": str(session.user_id),
            "session_id": str(session.id), "device_id": session.device_id}


@router.post("/revoke")
def revoke_cloud_session(request: Request, db: Session = Depends(get_db)):
    session = _bearer_session(request, db)
    try:
        _lock_family(db, session.family_id)
        db.expire_all()
        members = db.scalars(select(CloudSession).where(
            CloudSession.family_id == session.family_id).with_for_update()).all()
        now = datetime.now(timezone.utc)
        for member in members:
            member.revoked_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"revoked": True}


@router.post("/authorize")
def authorize(request: Request, payload: AuthorizeBody, db: Session = Depends(get_db)):
    if payload.code_challenge_method != "S256":
        raise HTTPException(400, "S256 required.")
    raw_id = request.session.get("user_id")
    try:
        user_id = uuid.UUID(str(raw_id))
    except (ValueError, TypeError):
        raise HTTPException(401, "Browser login required.")
    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Browser login required.")
    try:
        code = issue_authorization_code(
            db, user_id=user_id, client_id=payload.client_id,
            redirect_uri=payload.redirect_uri, challenge=payload.code_challenge,
            state=payload.state,
        )
        db.commit()
    except ValueError as error:
        db.rollback()
        raise HTTPException(400, str(error)) from error
    except Exception:
        db.rollback()
        raise
    return RedirectResponse(
        payload.redirect_uri + "?" + urlencode({"code": code, "state": payload.state}),
        status_code=303,
    )


@router.post("/token")
def token(payload: ExchangeBody, request: Request, db: Session = Depends(get_db)):
    if payload.grant_type != "authorization_code" or payload.client_id != "autopost-native":
        raise HTTPException(400, "Unsupported grant.")
    try:
        session, refresh = consume_authorization_code(
            db, code=payload.code, client_id=payload.client_id,
            redirect_uri=payload.redirect_uri, verifier=payload.code_verifier,
            device_id=payload.device_id,
        )
        db.commit()
    except InvalidGrant as error:
        db.rollback()
        raise HTTPException(400, "invalid_grant") from error
    except Exception:
        db.rollback()
        raise
    # Not yet an access token: refresh token must not be used as an API bearer.
    access = issue_access_token(session, secret=request.app.state.cloud_token_secret)
    return {"refresh_token": refresh, "access_token": access,
            "expires_in": 600, "token_type": "Bearer", "session_id": str(session.id)}


@router.post("/refresh")
def refresh_token(payload: RefreshBody, request: Request, db: Session = Depends(get_db)):
    if payload.client_id != "autopost-native" or payload.grant_type != "refresh_token":
        raise HTTPException(400, "Unsupported grant.")
    try:
        session, fresh, replay = rotate_refresh_token(db, refresh_token=payload.refresh_token)
        if replay:
            # Crucial: commit family revocation even when returning an error.
            db.commit()
            raise HTTPException(400, "invalid_grant")
        db.commit()
    except InvalidGrant as error:
        db.rollback()
        raise HTTPException(400, "invalid_grant") from error
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise
    access = issue_access_token(session, secret=request.app.state.cloud_token_secret)
    return {"refresh_token": fresh, "access_token": access,
            "expires_in": 600, "token_type": "Bearer", "session_id": str(session.id)}
