import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import PUBLISH_EXECUTE, PUBLISH_READ
from core.auth.service import AuthPrincipal
from core.db.models import ContentItem
from core.db.session import get_db
from core.publishing.runtime import get_default_runtime
from core.publishing.monitoring import build_publishing_monitoring_snapshot
from core.publishing.scheduler import (
    create_schedule,
    dispatch_due_schedules,
    get_schedule,
    list_schedules,
)
from core.publishing.schemas import (
    PublishScheduleCreateRequest,
    PublishingRuntimeTickRequest,
)


router = APIRouter(tags=["publishing-schedules"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


def _owner_id(principal: Optional[AuthPrincipal]):
    if principal is None or principal.role_name == "ADMIN":
        return None
    return principal.user_id


def _assert_schedule_access(schedule, principal: Optional[AuthPrincipal]) -> None:
    if principal is None or principal.role_name == "ADMIN":
        return
    if schedule.created_by_user_id != principal.user_id:
        raise HTTPException(
            status_code=403,
            detail="Schedule does not belong to the authenticated user.",
        )


def _iso(value):
    return value.isoformat() if value else None


def schedule_payload(schedule):
    return {
        "id": str(schedule.id),
        "content_item_id": str(schedule.content_item_id),
        "scheduled_for": _iso(schedule.scheduled_for),
        "timezone": schedule.timezone,
        "status": schedule.status,
        "created_by_user_id": (
            str(schedule.created_by_user_id)
            if schedule.created_by_user_id
            else None
        ),
        "created_at": _iso(schedule.created_at),
        "updated_at": _iso(schedule.updated_at),
        "targets": [
            {
                "id": str(target.id),
                "platform_account_id": str(target.platform_account_id),
                "platform": (
                    target.platform_account.platform
                    if target.platform_account
                    else None
                ),
                "publishing_mode": (
                    target.platform_account.publishing_mode
                    if target.platform_account
                    else None
                ),
                "account_status": (
                    target.platform_account.status
                    if target.platform_account
                    else None
                ),
                "health_reason": (
                    target.platform_account.health_reason
                    if target.platform_account
                    else None
                ),
                "display_name": (
                    target.platform_account.display_name
                    if target.platform_account
                    else None
                ),
                "max_attempts": target.max_attempts,
                "target_options": target.target_options or {},
                "scheduled_for": (target.target_options or {}).get("scheduled_for",_iso(schedule.scheduled_for)),
                "timezone": (target.target_options or {}).get("timezone",schedule.timezone),
            }
            for target in schedule.targets
        ],
        "publish_tasks": [
            {
                "id": str(task.id),
                "platform_account_id": str(task.platform_account_id),
                "status": task.status,
                "attempt_count": task.attempt_count,
                "max_attempts": task.max_attempts,
                "next_attempt_at": _iso(task.next_attempt_at),
                "last_error": task.last_error,
            }
            for task in schedule.publish_tasks
        ],
    }


@router.get("/api/publish-schedules")
def schedules(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    platform_filter: Optional[str] = Query(default=None, alias="platform"),
    scheduled_from: Optional[datetime] = Query(default=None),
    scheduled_to: Optional[datetime] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    items = list_schedules(
        db,
        status=status_filter,
        platform=platform_filter,
        scheduled_from=scheduled_from,
        scheduled_to=scheduled_to,
        limit=limit,
        offset=offset,
        user_id=_owner_id(principal),
    )
    return {
        "success": True,
        "items": [schedule_payload(item) for item in items],
    }


@router.get("/api/publishing-monitoring")
def publishing_monitoring(
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    return {
        "success": True,
        **build_publishing_monitoring_snapshot(
            db,
            user_id=_owner_id(principal),
        ),
    }


@router.get("/api/publish-schedules/{schedule_id}")
def schedule_detail(
    schedule_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
    db: Session = Depends(get_db),
):
    schedule = get_schedule(db, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    _assert_schedule_access(schedule, principal)
    return {"success": True, "schedule": schedule_payload(schedule)}


@router.post(
    "/api/publish-schedules",
    status_code=status.HTTP_201_CREATED,
)
def add_schedule(
    req: PublishScheduleCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_EXECUTE)
    ),
    db: Session = Depends(get_db),
):
    content = db.get(ContentItem, req.content_item_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    if (
        principal is not None
        and principal.role_name != "ADMIN"
        and content.product is not None
        and content.product.created_by_user_id is not None
        and content.product.created_by_user_id != principal.user_id
    ):
        raise HTTPException(
            status_code=403,
            detail="Content item does not belong to the authenticated user.",
        )

    targets = [
        {
            "platform_account_id": target.platform_account_id,
            "max_attempts": target.max_attempts,
            "target_options": target.target_options,
            "scheduled_for": target.scheduled_for,
            "timezone": target.timezone,
        }
        for target in req.targets
    ]
    try:
        schedule = create_schedule(
            db,
            _actor_id(principal),
            content,
            req.scheduled_for,
            targets,
            timezone_name=req.timezone,
            restrict_platform_accounts_to_user_id=(
                principal.user_id
                if principal is not None and principal.role_name != "ADMIN"
                else None
            ),
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    return {"success": True, "schedule": schedule_payload(schedule)}


@router.post("/api/publish-schedules/dispatch-due")
def dispatch_due(
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_EXECUTE)
    ),
    db: Session = Depends(get_db),
):
    return {
        "success": True,
        **dispatch_due_schedules(
            db,
            actor_id=_actor_id(principal),
            restrict_created_by_user_id=_owner_id(principal),
        ),
    }


@router.get("/api/publishing-runtime")
def runtime_status(
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_READ)
    ),
):
    status = get_default_runtime().status()
    if principal is not None and principal.role_name != "ADMIN":
        status = {
            "running": status.get("running", False),
            "interval_seconds": status.get("interval_seconds"),
            "stale_after_seconds": status.get("stale_after_seconds"),
            "max_tasks_per_tick": status.get("max_tasks_per_tick"),
            "execution_enabled": status.get("execution_enabled", False),
            "last_tick_at": status.get("last_tick_at"),
            "last_error_present": bool(status.get("last_error")),
        }
    return {"success": True, **status}


@router.post("/api/publishing-runtime/tick")
def runtime_tick(
    req: PublishingRuntimeTickRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(PUBLISH_EXECUTE)
    ),
):
    if principal is not None and principal.role_name != "ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Publishing runtime control is restricted to administrators.",
        )
    runtime = get_default_runtime()
    result = runtime.tick(execute_tasks=req.execute_tasks)
    return {
        "success": True,
        "execution_blocked": bool(req.execute_tasks and not runtime.execution_enabled),
        **result,
    }
