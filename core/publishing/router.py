import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import PUBLISH_EXECUTE, PUBLISH_READ
from core.auth.service import AuthPrincipal
from core.db.models import ContentItem, PlatformAccount, Schedule
from core.db.session import get_db
from core.publishing.schemas import (
    PublishTaskClaimRequest,
    PublishTaskCreateRequest,
    PublishTaskRecoveryRequest,
    PublishTaskTransitionRequest,
)
from core.publishing.service import (
    claim_next_task,
    create_publish_task,
    get_publish_task,
    list_publish_tasks,
    mark_auth_required,
    mark_failed,
    mark_published,
    mark_retryable_failure,
    mark_user_action_required,
    recover_stale_processing_tasks,
    resume_waiting_task,
)


router = APIRouter(prefix="/api/publish-tasks", tags=["publishing-tasks"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


def _owner_id(principal: Optional[AuthPrincipal]):
    if principal is None or principal.role_name == "ADMIN":
        return None
    return principal.user_id


def _assert_task_access(task, principal: Optional[AuthPrincipal]) -> None:
    if principal is None or principal.role_name == "ADMIN":
        return
    if (
        task.platform_account is None
        or task.platform_account.user_id != principal.user_id
    ):
        raise HTTPException(
            status_code=403,
            detail="Publish task does not belong to the authenticated user.",
        )


def _iso(value):
    return value.isoformat() if value else None


def task_payload(task):
    ordered_attempts = sorted(task.attempts, key=lambda row: row.attempt_number)
    latest_attempt = ordered_attempts[-1] if ordered_attempts else None
    return {
        "id": str(task.id),
        "schedule_id": str(task.schedule_id) if task.schedule_id else None,
        "content_item_id": str(task.content_item_id),
        "platform_account_id": str(task.platform_account_id),
        "platform": task.platform_account.platform if task.platform_account else None,
        "publishing_mode": task.platform_account.publishing_mode if task.platform_account else None,
        "platform_account_status": (
            task.platform_account.status if task.platform_account else None
        ),
        "platform_account_health_reason": (
            task.platform_account.health_reason if task.platform_account else None
        ),
        "status": task.status,
        "attempt_count": task.attempt_count,
        "max_attempts": task.max_attempts,
        "next_attempt_at": _iso(task.next_attempt_at),
        "idempotency_key": task.idempotency_key,
        "locked_at": _iso(task.locked_at),
        "locked_by": task.locked_by,
        "payload": task.payload or {},
        "last_error": task.last_error,
        "created_at": _iso(task.created_at),
        "updated_at": _iso(task.updated_at),
        "attempts": [
            {
                "attempt_number": item.attempt_number,
                "status": item.status,
                "publishing_mode": item.publishing_mode,
                "started_at": _iso(item.started_at),
                "finished_at": _iso(item.finished_at),
                "error_code": item.error_code,
                "error_message": item.error_message,
                "evidence": item.evidence or {},
            }
            for item in ordered_attempts
        ],
        "latest_attempt": (
            {
                "attempt_number": latest_attempt.attempt_number,
                "status": latest_attempt.status,
                "publishing_mode": latest_attempt.publishing_mode,
                "started_at": _iso(latest_attempt.started_at),
                "finished_at": _iso(latest_attempt.finished_at),
                "error_code": latest_attempt.error_code,
                "error_message": latest_attempt.error_message,
                "evidence": latest_attempt.evidence or {},
            }
            if latest_attempt
            else None
        ),
        "result": (
            {
                "status": task.result.status,
                "external_post_id": task.result.external_post_id,
                "external_url": task.result.external_url,
                "published_at": _iso(task.result.published_at),
                "verified_at": _iso(task.result.verified_at),
                "verification_data": task.result.verification_data or {},
            }
            if task.result
            else None
        ),
    }


@router.get("")
def tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    platform_filter: Optional[str] = Query(default=None, alias="platform"),
    failure_category_filter: Optional[str] = Query(
        default=None,
        alias="failure_category",
    ),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_READ)),
    db: Session = Depends(get_db),
):
    items = list_publish_tasks(
        db,
        status=status_filter,
        platform=platform_filter,
        failure_category=failure_category_filter,
        limit=limit,
        offset=offset,
        user_id=_owner_id(principal),
    )
    return {"success": True, "items": [task_payload(item) for item in items]}


@router.get("/{task_id}")
def task_detail(
    task_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_READ)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    return {"success": True, "task": task_payload(task)}


@router.post("", status_code=status.HTTP_201_CREATED)
def add_task(
    req: PublishTaskCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    content = db.get(ContentItem, req.content_item_id)
    account = db.get(PlatformAccount, req.platform_account_id)
    schedule = db.get(Schedule, req.schedule_id) if req.schedule_id else None
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    if account is None:
        raise HTTPException(status_code=404, detail="Platform account not found.")
    if req.schedule_id and schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    if principal is not None and principal.role_name != "ADMIN":
        if (
            content.product is not None
            and content.product.created_by_user_id is not None
            and content.product.created_by_user_id != principal.user_id
        ):
            raise HTTPException(
                status_code=403,
                detail="Content item does not belong to the authenticated user.",
            )
        if account.user_id != principal.user_id:
            raise HTTPException(
                status_code=403,
                detail="Platform account does not belong to the authenticated user.",
            )
        if schedule is not None and schedule.created_by_user_id != principal.user_id:
            raise HTTPException(
                status_code=403,
                detail="Schedule does not belong to the authenticated user.",
            )
    try:
        task = create_publish_task(
            db,
            _actor_id(principal),
            content,
            account,
            schedule=schedule,
            max_attempts=req.max_attempts,
            payload=req.payload,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/claim")
def claim_task(
    req: PublishTaskClaimRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = claim_next_task(db, req.worker_id, user_id=_owner_id(principal))
    return {"success": True, "task": task_payload(task) if task else None}


@router.post("/{task_id}/published")
def published(
    task_id: uuid.UUID,
    req: PublishTaskTransitionRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = mark_published(
            db,
            _actor_id(principal),
            task,
            external_post_id=req.external_post_id,
            external_url=req.external_url,
            verification_data=req.verification_data,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/{task_id}/retry")
def retry_task(
    task_id: uuid.UUID,
    req: PublishTaskTransitionRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = mark_retryable_failure(
            db,
            _actor_id(principal),
            task,
            req.error_code,
            req.error_message or "Transient publishing failure.",
            req.evidence,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/{task_id}/failed")
def fail_task(
    task_id: uuid.UUID,
    req: PublishTaskTransitionRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = mark_failed(
            db,
            _actor_id(principal),
            task,
            req.error_code,
            req.error_message or "Publishing failed.",
            req.evidence,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/{task_id}/auth-required")
def auth_required(
    task_id: uuid.UUID,
    req: PublishTaskTransitionRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = mark_auth_required(
            db,
            _actor_id(principal),
            task,
            req.error_message or "Platform authentication is required.",
            req.evidence,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/{task_id}/user-action-required")
def user_action_required(
    task_id: uuid.UUID,
    req: PublishTaskTransitionRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = mark_user_action_required(
            db,
            _actor_id(principal),
            task,
            req.error_message or "User action is required to continue publishing.",
            req.evidence,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/{task_id}/resume")
def resume_task(
    task_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    task = get_publish_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Publish task not found.")
    _assert_task_access(task, principal)
    try:
        task = resume_waiting_task(db, _actor_id(principal), task)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "task": task_payload(task)}


@router.post("/recover-stale")
def recover_stale(
    req: PublishTaskRecoveryRequest,
    principal: Optional[AuthPrincipal] = Depends(require_permissions_if_enforced(PUBLISH_EXECUTE)),
    db: Session = Depends(get_db),
):
    return {
        "success": True,
        **recover_stale_processing_tasks(
            db,
            req.stale_after_seconds,
            user_id=_owner_id(principal),
        ),
    }
