import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import PLATFORM_MANAGE, PUBLISH_READ
from core.auth.service import AuthPrincipal
from core.db.models import PlatformAccount
from core.db.session import get_db
from core.publishing.account_health import (
    disable_platform_account,
    enable_platform_account,
    get_platform_account,
    list_platform_accounts,
    probe_platform_account_local,
    resume_platform_account,
)
from core.publishing.schemas import PlatformAccountHealthActionRequest


router = APIRouter(prefix="/api/platform-accounts", tags=["platform-account-health"])


def _iso(value):
    return value.isoformat() if value else None


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


def _assert_account_access(
    account: PlatformAccount,
    principal: Optional[AuthPrincipal],
) -> None:
    if principal is None or principal.role_name == "ADMIN":
        return
    if account.user_id != principal.user_id:
        raise HTTPException(
            status_code=403,
            detail="Platform account does not belong to the authenticated user.",
        )


def account_health_payload(account: PlatformAccount):
    return {
        "id": str(account.id),
        "user_id": str(account.user_id),
        "platform": account.platform,
        "display_name": account.display_name,
        "publishing_mode": account.publishing_mode,
        "status": account.status,
        "health_reason": account.health_reason,
        "health_details": account.health_details or {},
        "consecutive_failures": int(account.consecutive_failures or 0),
        "health_checked_at": _iso(account.health_checked_at),
        "blocked_at": _iso(account.blocked_at),
        "updated_at": _iso(account.updated_at),
        "local_probe": probe_platform_account_local(account),
    }


@router.get("/health")
def account_health_list(
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    owner_id = (
        principal.user_id
        if principal is not None and principal.role_name != "ADMIN"
        else None
    )
    accounts = list_platform_accounts(db, user_id=owner_id)
    return {
        "success": True,
        "items": [account_health_payload(account) for account in accounts],
    }


@router.get("/{account_id}/health")
def account_health_detail(
    account_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    account = get_platform_account(db, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    _assert_account_access(account, principal)
    return {"success": True, "account": account_health_payload(account)}


@router.get("/{account_id}/probe")
def account_local_probe(
    account_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    account = get_platform_account(db, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    _assert_account_access(account, principal)
    return {
        "success": True,
        "account_id": str(account.id),
        "probe": probe_platform_account_local(account),
    }


@router.post("/{account_id}/resume")
def account_resume(
    account_id: uuid.UUID,
    req: PlatformAccountHealthActionRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PLATFORM_MANAGE)
    ),
    db: Session = Depends(get_db),
):
    account = get_platform_account(db, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    _assert_account_access(account, principal)
    try:
        result = resume_platform_account(
            db,
            account,
            actor_id=_actor_id(principal),
            details={
                **req.details,
                **({"note": req.note} if req.note else {}),
            },
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {
        "success": True,
        "account": account_health_payload(result["account"]),
        "resumed_task_ids": result["resumed_task_ids"],
        "failed_task_ids": result["failed_task_ids"],
        "resumed_schedules": result["resumed_schedules"],
    }


@router.post("/{account_id}/disable")
def account_disable(
    account_id: uuid.UUID,
    req: PlatformAccountHealthActionRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PLATFORM_MANAGE)
    ),
    db: Session = Depends(get_db),
):
    account = get_platform_account(db, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    _assert_account_access(account, principal)
    result = disable_platform_account(
        db,
        account,
        actor_id=_actor_id(principal),
        reason=req.note or "Platform account disabled by user.",
        details=req.details,
    )
    return {
        "success": True,
        "account": account_health_payload(result["account"]),
        "paused_task_ids": result["paused_task_ids"],
    }


@router.post("/{account_id}/enable")
def account_enable(
    account_id: uuid.UUID,
    req: PlatformAccountHealthActionRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PLATFORM_MANAGE)
    ),
    db: Session = Depends(get_db),
):
    account = get_platform_account(db, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    _assert_account_access(account, principal)
    try:
        result = enable_platform_account(
            db,
            account,
            actor_id=_actor_id(principal),
            details={
                **req.details,
                **({"note": req.note} if req.note else {}),
            },
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {
        "success": True,
        "account": account_health_payload(result["account"]),
        "resumed_task_ids": result["resumed_task_ids"],
        "failed_task_ids": result["failed_task_ids"],
        "resumed_schedules": result["resumed_schedules"],
    }
