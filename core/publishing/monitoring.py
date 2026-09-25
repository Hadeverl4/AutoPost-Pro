import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from core.db.models import (
    PlatformAccount,
    PublishAttempt,
    PublishTask,
    Schedule,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dict_counts(rows) -> Dict[str, int]:
    return {
        str(key): int(value)
        for key, value in rows
        if key is not None
    }


def _platform_account_scope(user_id: Optional[uuid.UUID]):
    stmt = select(PlatformAccount.status, func.count(PlatformAccount.id)).group_by(
        PlatformAccount.status
    )
    if user_id is not None:
        stmt = stmt.where(PlatformAccount.user_id == user_id)
    return stmt


def _task_scope(user_id: Optional[uuid.UUID]):
    stmt = (
        select(PublishTask.status, func.count(PublishTask.id))
        .join(PlatformAccount, PublishTask.platform_account_id == PlatformAccount.id)
        .group_by(PublishTask.status)
    )
    if user_id is not None:
        stmt = stmt.where(PlatformAccount.user_id == user_id)
    return stmt


def _task_platform_scope(user_id: Optional[uuid.UUID]):
    stmt = (
        select(PlatformAccount.platform, func.count(PublishTask.id))
        .join(PublishTask, PublishTask.platform_account_id == PlatformAccount.id)
        .group_by(PlatformAccount.platform)
    )
    if user_id is not None:
        stmt = stmt.where(PlatformAccount.user_id == user_id)
    return stmt


def _schedule_scope(user_id: Optional[uuid.UUID]):
    stmt = select(Schedule.status, func.count(Schedule.id)).group_by(Schedule.status)
    if user_id is not None:
        stmt = stmt.where(Schedule.created_by_user_id == user_id)
    return stmt


def _attempt_owner_scope(stmt, user_id: Optional[uuid.UUID]):
    stmt = (
        stmt
        .join(PublishTask, PublishAttempt.task_id == PublishTask.id)
        .join(PlatformAccount, PublishTask.platform_account_id == PlatformAccount.id)
    )
    if user_id is not None:
        stmt = stmt.where(PlatformAccount.user_id == user_id)
    return stmt


def _attempt_totals_scope(user_id: Optional[uuid.UUID]):
    stmt = select(
        func.count(PublishAttempt.id),
        func.sum(
            case(
                (
                    or_(
                        PublishAttempt.error_code.is_not(None),
                        PublishAttempt.error_message.is_not(None),
                    ),
                    1,
                ),
                else_=0,
            )
        ),
    )
    return _attempt_owner_scope(stmt, user_id)


def _attempt_error_code_scope(user_id: Optional[uuid.UUID]):
    stmt = (
        select(PublishAttempt.error_code, func.count(PublishAttempt.id))
        .where(PublishAttempt.error_code.is_not(None))
        .group_by(PublishAttempt.error_code)
    )
    return _attempt_owner_scope(stmt, user_id)


def _attempt_failure_category_scope(user_id: Optional[uuid.UUID]):
    category = PublishAttempt.evidence["failure_category"].as_string()
    stmt = (
        select(category, func.count(PublishAttempt.id))
        .where(category.is_not(None))
        .group_by(category)
    )
    return _attempt_owner_scope(stmt, user_id)


def build_publishing_monitoring_snapshot(
    db: Session,
    *,
    user_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    account_status_counts = _dict_counts(db.execute(_platform_account_scope(user_id)).all())
    task_status_counts = _dict_counts(db.execute(_task_scope(user_id)).all())
    task_platform_counts = _dict_counts(db.execute(_task_platform_scope(user_id)).all())
    schedule_status_counts = _dict_counts(db.execute(_schedule_scope(user_id)).all())

    attempt_total, attempts_with_errors = db.execute(
        _attempt_totals_scope(user_id)
    ).one()
    attempt_total = int(attempt_total or 0)
    attempts_with_errors = int(attempts_with_errors or 0)
    error_codes = _dict_counts(
        db.execute(_attempt_error_code_scope(user_id)).all()
    )
    failure_categories = _dict_counts(
        db.execute(_attempt_failure_category_scope(user_id)).all()
    )

    tasks_total = sum(task_status_counts.values())
    schedules_total = sum(schedule_status_counts.values())
    accounts_total = sum(account_status_counts.values())
    published = int(task_status_counts.get("PUBLISHED", 0))
    failed = int(task_status_counts.get("FAILED", 0))
    terminal = published + failed
    terminal_published_ratio = (
        round(published / terminal, 4)
        if terminal
        else None
    )
    intervention_count = int(task_status_counts.get("AUTH_REQUIRED", 0)) + int(
        task_status_counts.get("USER_ACTION_REQUIRED", 0)
    )
    retrying_count = int(task_status_counts.get("RETRYING", 0))
    unhealthy_accounts = sum(
        int(account_status_counts.get(status, 0))
        for status in ("AUTH_REQUIRED", "USER_ACTION_REQUIRED", "BLOCKED", "DISABLED")
    )
    blocked_schedules = int(schedule_status_counts.get("BLOCKED", 0))
    failed_schedules = int(schedule_status_counts.get("FAILED", 0))

    return {
        "generated_at": _now_iso(),
        "owner_scope": str(user_id) if user_id is not None else None,
        "accounts": {
            "total": accounts_total,
            "status_counts": account_status_counts,
            "unhealthy_count": unhealthy_accounts,
        },
        "schedules": {
            "total": schedules_total,
            "status_counts": schedule_status_counts,
            "attention_count": blocked_schedules + failed_schedules,
        },
        "tasks": {
            "total": tasks_total,
            "status_counts": task_status_counts,
            "platform_counts": task_platform_counts,
            "terminal_count": terminal,
            "published_count": published,
            "failed_count": failed,
            "terminal_published_ratio": terminal_published_ratio,
            "intervention_count": intervention_count,
            "retrying_count": retrying_count,
        },
        "attempts": {
            "total": attempt_total,
            "with_errors": attempts_with_errors,
            "failure_category_counts": dict(sorted(failure_categories.items())),
            "error_code_counts": dict(sorted(error_codes.items())),
        },
        "attention_total": (
            unhealthy_accounts
            + intervention_count
            + retrying_count
            + failed
            + blocked_schedules
            + failed_schedules
        ),
        "available_filters": {
            "platforms": sorted(task_platform_counts),
            "task_statuses": sorted(task_status_counts),
            "schedule_statuses": sorted(schedule_status_counts),
            "failure_categories": sorted(failure_categories),
            "error_codes": sorted(error_codes),
        },
    }
