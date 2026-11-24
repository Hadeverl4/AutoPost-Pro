import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from core.db.models import (
    ActivityLog,
    ContentItem,
    ContentVersion,
    MediaAsset,
    PlatformAccount,
    PublishAttempt,
    PublishResult,
    PublishTask,
    Schedule,
)
from core.domain_states import ContentStatus, PlatformAccountStatus, PublishTaskStatus


TERMINAL_STATUSES = {
    PublishTaskStatus.PUBLISHED.value,
    PublishTaskStatus.FAILED.value,
}

WAITING_USER_STATUSES = {
    PublishTaskStatus.AUTH_REQUIRED.value,
    PublishTaskStatus.USER_ACTION_REQUIRED.value,
}

CLAIMABLE_STATUSES = {
    PublishTaskStatus.PENDING.value,
    PublishTaskStatus.RETRYING.value,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _activity(
    db: Session,
    actor_id: Optional[uuid.UUID],
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            level=level,
            message=message,
            details=dict(details or {}),
        )
    )


def _task_query():
    return select(PublishTask).options(
        selectinload(PublishTask.attempts),
        selectinload(PublishTask.result),
        selectinload(PublishTask.platform_account),
    )


def get_publish_task(db: Session, task_id: uuid.UUID) -> Optional[PublishTask]:
    return db.scalar(
        _task_query()
        .where(PublishTask.id == task_id)
        .execution_options(populate_existing=True)
    )


def list_publish_tasks(
    db: Session,
    status: Optional[str] = None,
    platform: Optional[str] = None,
    failure_category: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    user_id: Optional[uuid.UUID] = None,
) -> List[PublishTask]:
    stmt = _task_query()
    if status:
        stmt = stmt.where(PublishTask.status == status.strip().upper())
    if user_id is not None:
        stmt = stmt.where(
            PublishTask.platform_account.has(PlatformAccount.user_id == user_id)
        )
    if platform:
        stmt = stmt.where(
            PublishTask.platform_account.has(
                PlatformAccount.platform == platform.strip().lower()
            )
        )
    if failure_category:
        category = failure_category.strip().upper()
        stmt = stmt.where(
            PublishTask.attempts.any(
                PublishAttempt.evidence["failure_category"].as_string() == category
            )
        )
    stmt = stmt.order_by(PublishTask.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def _current_version(db: Session, content_id: uuid.UUID) -> ContentVersion:
    versions = list(
        db.scalars(
            select(ContentVersion).where(
                ContentVersion.content_item_id == content_id,
                ContentVersion.is_current.is_(True),
            )
        ).all()
    )
    if len(versions) != 1:
        raise ValueError("Content must have exactly one current version before publishing.")
    return versions[0]


def _primary_video_asset(db: Session, content: ContentItem) -> Optional[MediaAsset]:
    if content.product_id is None:
        return None
    return db.scalar(
        select(MediaAsset)
        .where(
            MediaAsset.product_id == content.product_id,
            MediaAsset.kind == "video",
        )
        .order_by(MediaAsset.created_at.asc())
        .limit(1)
    )


def _build_idempotency_key(
    content: ContentItem,
    version: ContentVersion,
    account: PlatformAccount,
    schedule_id: Optional[uuid.UUID],
) -> str:
    raw = ":".join(
        [
            str(content.id),
            str(version.id),
            str(account.id),
            str(schedule_id or "immediate"),
        ]
    )
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return "publish:{}".format(digest)


def create_publish_task(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    account: PlatformAccount,
    schedule: Optional[Schedule] = None,
    max_attempts: int = 3,
    payload: Optional[Dict[str, Any]] = None,
    commit: bool = True,
) -> PublishTask:
    if content.status not in {
        ContentStatus.APPROVED.value,
        ContentStatus.SCHEDULED.value,
    }:
        raise ValueError("Content must be approved before a publish task can be created.")
    if account.status != PlatformAccountStatus.ACTIVE.value:
        raise ValueError("Platform account is not active.")
    if schedule is not None and schedule.content_item_id != content.id:
        raise ValueError("Schedule does not belong to this content item.")

    version = _current_version(db, content.id)
    key = _build_idempotency_key(content, version, account, schedule.id if schedule else None)
    existing = db.scalar(select(PublishTask).where(PublishTask.idempotency_key == key))
    if existing is not None:
        return get_publish_task(db, existing.id)

    task_payload = dict(payload or {})
    task_payload.setdefault("content_version_id", str(version.id))
    task_payload.setdefault("content_version_number", version.version_number)
    task_payload.setdefault("content", dict(version.body or {}))
    task_payload.setdefault("platform", account.platform)
    task_payload.setdefault("publishing_mode", account.publishing_mode)
    if schedule is not None:
        task_payload.setdefault("scheduled_for", schedule.scheduled_for.isoformat())
        task_payload.setdefault("schedule_timezone", schedule.timezone)
    video_asset = _primary_video_asset(db, content)
    if video_asset is not None:
        task_payload.setdefault("media_asset_id", str(video_asset.id))
        task_payload.setdefault("video_path", video_asset.file_path)
        task_payload.setdefault("video_source_url", video_asset.source_url)

    # New explicit post modes share the local inspector. Old tasks without a
    # selected mode retain their existing gateway preflight behaviour.
    options = task_payload.get("target_options") or {}
    if options.get("post_type"):
        from core.video_compatibility import assess, inspect_video
        metadata = inspect_video(task_payload.get("video_path") or "")
        verdict = assess(metadata, account.platform, options["post_type"])
        if verdict["status"] == "blocked":
            raise ValueError(" ".join(verdict["issues"]))
        if verdict["status"] in {"warning", "unknown"} and options.get("compatibility_acknowledged") is not True:
            raise ValueError("Cần xác nhận cảnh báo tương thích của nơi đăng.")
        task_payload["media_preflight"] = {"metadata": metadata, "compatibility": verdict}

    task = PublishTask(
        schedule_id=schedule.id if schedule else None,
        content_item_id=content.id,
        platform_account_id=account.id,
        status=PublishTaskStatus.PENDING.value,
        attempt_count=0,
        max_attempts=max_attempts,
        next_attempt_at=datetime.fromisoformat(task_payload["scheduled_for"]) if schedule else _now(),
        idempotency_key=key,
        payload=task_payload,
    )
    db.add(task)
    try:
        db.flush()
    except IntegrityError:
        if not commit:
            # The scheduler owns the outer transaction.  Let it roll back all
            # target tasks together instead of preserving a partially queued
            # schedule.
            raise
        db.rollback()
        existing = db.scalar(select(PublishTask).where(PublishTask.idempotency_key == key))
        if existing is None:
            raise
        return get_publish_task(db, existing.id)

    if schedule is not None:
        if schedule.status != "DISPATCHING":
            schedule.status = "SCHEDULED"
        content.status = ContentStatus.SCHEDULED.value

    _activity(
        db,
        actor_id,
        "PublishTask",
        task.id,
        "publish.task.create",
        "Publish task created.",
        {
            "content_item_id": str(content.id),
            "platform_account_id": str(account.id),
            "schedule_id": str(schedule.id) if schedule else None,
            "idempotency_key": key,
        },
    )
    if commit:
        db.commit()
        return get_publish_task(db, task.id)
    db.flush()
    return get_publish_task(db, task.id)


def refresh_schedule_status(db: Session, schedule_id: uuid.UUID) -> Optional[str]:
    db.flush()
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        return None
    statuses = list(
        db.scalars(
            select(PublishTask.status).where(PublishTask.schedule_id == schedule_id)
        ).all()
    )
    if not statuses:
        return schedule.status

    status_set = set(statuses)
    if all(status == PublishTaskStatus.PUBLISHED.value for status in statuses):
        schedule.status = "COMPLETED"
    elif (
        all(status in TERMINAL_STATUSES for status in statuses)
        and PublishTaskStatus.FAILED.value in status_set
    ):
        schedule.status = "FAILED"
    elif status_set.intersection(WAITING_USER_STATUSES):
        schedule.status = "BLOCKED"
    elif PublishTaskStatus.PROCESSING.value in status_set:
        schedule.status = "PROCESSING"
    else:
        schedule.status = "QUEUED"
    db.flush()
    return schedule.status


def claim_next_task(
    db: Session,
    worker_id: str,
    now: Optional[datetime] = None,
    user_id: Optional[uuid.UUID] = None,
) -> Optional[PublishTask]:
    current_time = now or _now()
    candidate_stmt = select(PublishTask.id).where(
            PublishTask.status.in_(CLAIMABLE_STATUSES),
            PublishTask.platform_account.has(
                PlatformAccount.status == PlatformAccountStatus.ACTIVE.value
            ),
            or_(PublishTask.next_attempt_at.is_(None), PublishTask.next_attempt_at <= current_time),
            PublishTask.attempt_count < PublishTask.max_attempts,
        )
    if user_id is not None:
        candidate_stmt = candidate_stmt.where(
            PublishTask.platform_account.has(PlatformAccount.user_id == user_id)
        )
    candidate_id = db.scalar(
        candidate_stmt
        .order_by(PublishTask.next_attempt_at.asc(), PublishTask.created_at.asc())
        .limit(1)
    )
    if candidate_id is None:
        return None

    claim_stmt = update(PublishTask).where(
            PublishTask.id == candidate_id,
            PublishTask.status.in_(CLAIMABLE_STATUSES),
            PublishTask.attempt_count < PublishTask.max_attempts,
            PublishTask.platform_account.has(
                PlatformAccount.status == PlatformAccountStatus.ACTIVE.value
            ),
        )
    if user_id is not None:
        claim_stmt = claim_stmt.where(
            PublishTask.platform_account.has(PlatformAccount.user_id == user_id)
        )
    result = db.execute(
        claim_stmt.values(
            status=PublishTaskStatus.PROCESSING.value,
            attempt_count=PublishTask.attempt_count + 1,
            locked_at=current_time,
            locked_by=worker_id,
            next_attempt_at=None,
            last_error=None,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        return None

    task = db.get(PublishTask, candidate_id)
    attempt = PublishAttempt(
        task_id=task.id,
        attempt_number=task.attempt_count,
        status=PublishTaskStatus.PROCESSING.value,
        publishing_mode=task.platform_account.publishing_mode,
        started_at=current_time,
        evidence={"worker_id": worker_id},
    )
    db.add(attempt)
    if task.schedule_id:
        refresh_schedule_status(db, task.schedule_id)
    db.commit()
    return get_publish_task(db, candidate_id)


def _active_attempt(task: PublishTask) -> PublishAttempt:
    active = [item for item in task.attempts if item.finished_at is None]
    if len(active) != 1:
        raise ValueError("Processing task must have exactly one active publish attempt.")
    return active[0]


def _finish_processing(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    target_status: str,
    error_code: Optional[str] = None,
    error_message: Optional[str] = None,
    evidence: Optional[Dict[str, Any]] = None,
    commit: bool = True,
) -> PublishTask:
    if task.status != PublishTaskStatus.PROCESSING.value:
        raise ValueError("Only a processing task can be completed or failed.")
    attempt = _active_attempt(task)
    attempt.status = target_status
    attempt.finished_at = _now()
    attempt.error_code = error_code
    attempt.error_message = error_message
    merged_evidence = dict(attempt.evidence or {})
    merged_evidence.update(evidence or {})
    attempt.evidence = merged_evidence

    task.status = target_status
    task.locked_at = None
    task.locked_by = None
    task.last_error = error_message
    _activity(
        db,
        actor_id,
        "PublishTask",
        task.id,
        "publish.task.{}".format(target_status.lower()),
        "Publish task changed to {}.".format(target_status),
        {
            "attempt_count": task.attempt_count,
            "error_code": error_code,
            "error_message": error_message,
        },
        level="ERROR" if target_status == PublishTaskStatus.FAILED.value else "INFO",
    )
    if commit:
        db.commit()
        return get_publish_task(db, task.id)
    db.flush()
    return task


def mark_published(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    external_post_id: Optional[str] = None,
    external_url: Optional[str] = None,
    verification_data: Optional[Dict[str, Any]] = None,
    evidence: Optional[Dict[str, Any]] = None,
) -> PublishTask:
    task = _finish_processing(
        db,
        actor_id,
        task,
        PublishTaskStatus.PUBLISHED.value,
        evidence=evidence,
        commit=False,
    )
    result = db.scalar(select(PublishResult).where(PublishResult.task_id == task.id))
    if result is None:
        result = PublishResult(task_id=task.id, status=PublishTaskStatus.PUBLISHED.value)
        db.add(result)
    result.status = PublishTaskStatus.PUBLISHED.value
    result.external_post_id = external_post_id
    result.external_url = external_url
    result.published_at = _now()
    result.verified_at = _now() if verification_data else None
    result.verification_data = dict(verification_data or {})

    content = db.get(ContentItem, task.content_item_id)
    if content is not None:
        unfinished = db.scalar(
            select(PublishTask.id).where(
                PublishTask.content_item_id == content.id,
                PublishTask.id != task.id,
                PublishTask.status != PublishTaskStatus.PUBLISHED.value,
            ).limit(1)
        )
        if unfinished is None:
            content.status = ContentStatus.PUBLISHED.value

    if task.schedule_id:
        refresh_schedule_status(db, task.schedule_id)

    db.commit()
    return get_publish_task(db, task.id)


def mark_retryable_failure(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    error_code: Optional[str],
    error_message: str,
    evidence: Optional[Dict[str, Any]] = None,
    base_delay_seconds: int = 30,
) -> PublishTask:
    if task.status != PublishTaskStatus.PROCESSING.value:
        raise ValueError("Only a processing task can be retried.")
    if task.attempt_count >= task.max_attempts:
        return mark_failed(db, actor_id, task, error_code, error_message, evidence)

    attempt = _active_attempt(task)
    attempt.status = PublishTaskStatus.RETRYING.value
    attempt.finished_at = _now()
    attempt.error_code = error_code
    attempt.error_message = error_message
    merged = dict(attempt.evidence or {})
    merged.update(evidence or {})
    attempt.evidence = merged

    delay = max(1, int(base_delay_seconds)) * (2 ** max(0, task.attempt_count - 1))
    task.status = PublishTaskStatus.RETRYING.value
    task.next_attempt_at = _now() + timedelta(seconds=delay)
    task.locked_at = None
    task.locked_by = None
    task.last_error = error_message
    if task.schedule_id:
        refresh_schedule_status(db, task.schedule_id)
    _activity(
        db,
        actor_id,
        "PublishTask",
        task.id,
        "publish.task.retry",
        "Publish task scheduled for retry.",
        {"attempt_count": task.attempt_count, "delay_seconds": delay, "error_code": error_code},
        level="WARN",
    )
    db.commit()
    return get_publish_task(db, task.id)


def mark_failed(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    error_code: Optional[str],
    error_message: str,
    evidence: Optional[Dict[str, Any]] = None,
) -> PublishTask:
    finished = _finish_processing(
        db,
        actor_id,
        task,
        PublishTaskStatus.FAILED.value,
        error_code,
        error_message,
        evidence,
        commit=False,
    )
    if finished.schedule_id:
        refresh_schedule_status(db, finished.schedule_id)
    db.commit()
    return get_publish_task(db, finished.id)


def mark_auth_required(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    error_message: str,
    evidence: Optional[Dict[str, Any]] = None,
) -> PublishTask:
    finished = _finish_processing(
        db,
        actor_id,
        task,
        PublishTaskStatus.AUTH_REQUIRED.value,
        "AUTH_REQUIRED",
        error_message,
        evidence,
        commit=False,
    )
    if finished.schedule_id:
        refresh_schedule_status(db, finished.schedule_id)
    db.commit()
    return get_publish_task(db, finished.id)


def mark_user_action_required(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
    error_message: str,
    evidence: Optional[Dict[str, Any]] = None,
) -> PublishTask:
    finished = _finish_processing(
        db,
        actor_id,
        task,
        PublishTaskStatus.USER_ACTION_REQUIRED.value,
        "USER_ACTION_REQUIRED",
        error_message,
        evidence,
        commit=False,
    )
    if finished.schedule_id:
        refresh_schedule_status(db, finished.schedule_id)
    db.commit()
    return get_publish_task(db, finished.id)


def resume_waiting_task(
    db: Session,
    actor_id: Optional[uuid.UUID],
    task: PublishTask,
) -> PublishTask:
    if task.status not in WAITING_USER_STATUSES:
        raise ValueError("Only a task waiting for authentication/user action can be resumed.")
    if (
        task.platform_account is not None
        and task.platform_account.status != PlatformAccountStatus.ACTIVE.value
    ):
        raise ValueError(
            "Platform account circuit is not active; resume the platform account first."
        )
    if task.attempt_count >= task.max_attempts:
        task.status = PublishTaskStatus.FAILED.value
        task.last_error = "Maximum publish attempts reached before resume."
    else:
        task.status = PublishTaskStatus.RETRYING.value
        task.next_attempt_at = _now()
        task.last_error = None
    _activity(
        db,
        actor_id,
        "PublishTask",
        task.id,
        "publish.task.resume",
        "Publish task resumed after user intervention.",
        {"status": task.status},
    )
    if task.schedule_id:
        refresh_schedule_status(db, task.schedule_id)
    db.commit()
    return get_publish_task(db, task.id)


def recover_stale_processing_tasks(
    db: Session,
    stale_after_seconds: int = 300,
    now: Optional[datetime] = None,
    user_id: Optional[uuid.UUID] = None,
) -> Dict[str, int]:
    current_time = now or _now()
    cutoff = current_time - timedelta(seconds=max(30, int(stale_after_seconds)))
    stale_stmt = _task_query().where(
        PublishTask.status == PublishTaskStatus.PROCESSING.value,
        PublishTask.locked_at.is_not(None),
        PublishTask.locked_at <= cutoff,
    )
    if user_id is not None:
        stale_stmt = stale_stmt.where(
            PublishTask.platform_account.has(PlatformAccount.user_id == user_id)
        )
    tasks = list(
        db.scalars(stale_stmt).all()
    )
    recovered = 0
    failed = 0
    for task in tasks:
        attempt = _active_attempt(task)
        attempt.finished_at = current_time
        attempt.error_code = "WORKER_INTERRUPTED"
        attempt.error_message = "Worker lock became stale before the publish attempt completed."
        if task.attempt_count >= task.max_attempts:
            attempt.status = PublishTaskStatus.FAILED.value
            task.status = PublishTaskStatus.FAILED.value
            failed += 1
        else:
            attempt.status = PublishTaskStatus.RETRYING.value
            task.status = PublishTaskStatus.RETRYING.value
            task.next_attempt_at = current_time
            recovered += 1
        task.locked_at = None
        task.locked_by = None
        task.last_error = attempt.error_message
        if task.schedule_id:
            refresh_schedule_status(db, task.schedule_id)
        _activity(
            db,
            None,
            "PublishTask",
            task.id,
            "publish.task.recover_stale",
            "Recovered stale publish task after worker interruption.",
            {"status": task.status, "attempt_count": task.attempt_count},
            level="WARN",
        )
    db.commit()
    return {"recovered": recovered, "failed": failed, "total": len(tasks)}
