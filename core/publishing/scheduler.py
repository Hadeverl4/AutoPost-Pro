import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from core.db.models import (
    ActivityLog,
    ContentItem,
    PlatformAccount,
    Schedule,
    ScheduleTarget,
)
from core.domain_states import ContentStatus, PlatformAccountStatus
from core.publishing.service import create_publish_task


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _schedule_query():
    return select(Schedule).options(
        selectinload(Schedule.targets).selectinload(ScheduleTarget.platform_account),
        selectinload(Schedule.publish_tasks),
    )


def get_schedule(db: Session, schedule_id: uuid.UUID) -> Optional[Schedule]:
    return db.scalar(
        _schedule_query()
        .where(Schedule.id == schedule_id)
        .execution_options(populate_existing=True)
    )


def list_schedules(
    db: Session,
    status: Optional[str] = None,
    platform: Optional[str] = None,
    scheduled_from: Optional[datetime] = None,
    scheduled_to: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
    user_id: Optional[uuid.UUID] = None,
) -> List[Schedule]:
    stmt = _schedule_query()
    if status:
        stmt = stmt.where(Schedule.status == status.strip().upper())
    if user_id is not None:
        stmt = stmt.where(Schedule.created_by_user_id == user_id)
    if platform:
        stmt = stmt.where(
            Schedule.targets.any(
                ScheduleTarget.platform_account.has(
                    PlatformAccount.platform == platform.strip().lower()
                )
            )
        )
    if scheduled_from is not None:
        stmt = stmt.where(Schedule.scheduled_for >= scheduled_from)
    if scheduled_to is not None:
        stmt = stmt.where(Schedule.scheduled_for < scheduled_to)
    stmt = stmt.order_by(Schedule.scheduled_for.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def create_schedule(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    scheduled_for: datetime,
    targets: Sequence[Dict[str, Any]],
    timezone_name: str = "Asia/Ho_Chi_Minh",
    restrict_platform_accounts_to_user_id: Optional[uuid.UUID] = None,
) -> Schedule:
    if content.status != ContentStatus.APPROVED.value:
        raise ValueError("Content must be approved before it can be scheduled.")
    if not targets:
        raise ValueError("A schedule requires at least one platform account target.")
    if scheduled_for.tzinfo is None:
        raise ValueError("scheduled_for must include timezone information.")

    unique_targets: Dict[uuid.UUID, Dict[str, Any]] = {}
    for target in targets:
        account_id = target.get("platform_account_id")
        if not isinstance(account_id, uuid.UUID):
            account_id = uuid.UUID(str(account_id))
        if account_id in unique_targets: raise ValueError("Duplicate account target.")
        target = dict(target)
        options = dict(target.get("target_options") or {})
        date = target.get("scheduled_for") or scheduled_for
        if isinstance(date,str):date=datetime.fromisoformat(date)
        if not isinstance(date,datetime) or date.tzinfo is None:raise ValueError("Target schedule must include timezone.")
        zone = target.get("timezone") or timezone_name
        try:ZoneInfo(zone)
        except (KeyError,TypeError):raise ValueError("Invalid target timezone.")
        options.update(scheduled_for=date.isoformat(), timezone=zone)
        target["target_options"]=options
        unique_targets[account_id] = target

    accounts = list(
        db.scalars(
            select(PlatformAccount).where(PlatformAccount.id.in_(list(unique_targets)))
        ).all()
    )
    account_by_id = {account.id: account for account in accounts}
    missing = [str(account_id) for account_id in unique_targets if account_id not in account_by_id]
    if missing:
        raise ValueError("Platform account not found: {}".format(", ".join(missing)))

    inactive = [
        account.display_name or account.platform
        for account in accounts
        if account.status != "ACTIVE"
    ]
    if inactive:
        raise ValueError("Inactive platform account: {}".format(", ".join(inactive)))

    if restrict_platform_accounts_to_user_id is not None:
        foreign_accounts = [
            account.display_name or account.platform
            for account in accounts
            if account.user_id != restrict_platform_accounts_to_user_id
        ]
        if foreign_accounts:
            raise ValueError(
                "Platform account does not belong to the authenticated user: {}".format(
                    ", ".join(foreign_accounts)
                )
            )

    schedule = Schedule(
        content_item_id=content.id,
        scheduled_for=min(datetime.fromisoformat(target["target_options"]["scheduled_for"]) for target in unique_targets.values()),
        timezone=timezone_name,
        status="SCHEDULED",
        created_by_user_id=actor_id,
    )
    db.add(schedule)
    db.flush()

    for account_id, raw_target in unique_targets.items():
        max_attempts = int(raw_target.get("max_attempts", 3))
        if max_attempts < 1 or max_attempts > 10:
            raise ValueError("max_attempts must be between 1 and 10.")
        db.add(
            ScheduleTarget(
                schedule_id=schedule.id,
                platform_account_id=account_id,
                max_attempts=max_attempts,
                target_options=dict(raw_target.get("target_options") or {}),
            )
        )

    content.status = ContentStatus.SCHEDULED.value
    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type="Schedule",
            entity_id=schedule.id,
            action="publish.schedule.create",
            level="INFO",
            message="Publish schedule created.",
            details={
                "content_item_id": str(content.id),
                "scheduled_for": scheduled_for.isoformat(),
                "platform_account_ids": [str(item) for item in unique_targets],
            },
        )
    )
    db.commit()
    return get_schedule(db, schedule.id)


def dispatch_due_schedules(
    db: Session,
    actor_id: Optional[uuid.UUID] = None,
    now: Optional[datetime] = None,
    limit: int = 100,
    restrict_created_by_user_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    current_time = now or _now()
    due_stmt = (
        _schedule_query()
        .where(
            Schedule.status == "SCHEDULED",
            Schedule.scheduled_for <= current_time,
        )
    )
    if restrict_created_by_user_id is not None:
        due_stmt = due_stmt.where(
            Schedule.created_by_user_id == restrict_created_by_user_id
        )
    schedules = list(
        db.scalars(
            due_stmt
            .order_by(Schedule.scheduled_for.asc())
            .limit(max(1, int(limit)))
        ).all()
    )

    task_ids: List[str] = []
    dispatched = 0
    failed = 0
    blocked = 0
    errors: List[Dict[str, str]] = []

    for schedule in schedules:
        schedule_task_ids: List[str] = []
        unhealthy_targets = [
            target
            for target in schedule.targets
            if target.platform_account is None
            or target.platform_account.status != PlatformAccountStatus.ACTIVE.value
        ]
        if unhealthy_targets:
            blocked_claim = db.execute(
                update(Schedule)
                .where(
                    Schedule.id == schedule.id,
                    Schedule.status == "SCHEDULED",
                    Schedule.scheduled_for <= current_time,
                )
                .values(status="BLOCKED")
                .execution_options(synchronize_session=False)
            )
            if blocked_claim.rowcount != 1:
                db.rollback()
                continue
            schedule.status = "BLOCKED"
            db.add(
                ActivityLog(
                    user_id=actor_id,
                    entity_type="Schedule",
                    entity_id=schedule.id,
                    action="publish.schedule.blocked_account",
                    level="WARN",
                    message="Schedule blocked because a platform account circuit is open.",
                    details={
                        "platform_accounts": [
                            {
                                "id": str(target.platform_account_id),
                                "status": (
                                    target.platform_account.status
                                    if target.platform_account
                                    else "MISSING"
                                ),
                            }
                            for target in unhealthy_targets
                        ]
                    },
                )
            )
            db.commit()
            blocked += 1
            continue

        claimed = db.execute(
            update(Schedule)
            .where(
                Schedule.id == schedule.id,
                Schedule.status == "SCHEDULED",
                Schedule.scheduled_for <= current_time,
            )
            .values(status="DISPATCHING")
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            db.rollback()
            continue
        schedule.status = "DISPATCHING"
        db.flush()

        if not schedule.targets:
            schedule.status = "FAILED"
            db.commit()
            failed += 1
            errors.append(
                {
                    "schedule_id": str(schedule.id),
                    "error": "Schedule has no platform targets.",
                }
            )
            continue

        try:
            content = db.get(ContentItem, schedule.content_item_id)
            if content is None:
                raise ValueError("Scheduled content no longer exists.")

            for target in schedule.targets:
                account = target.platform_account or db.get(
                    PlatformAccount, target.platform_account_id
                )
                if account is None:
                    raise ValueError("Platform account no longer exists.")
                task = create_publish_task(
                    db,
                    actor_id,
                    content,
                    account,
                    schedule=schedule,
                    max_attempts=target.max_attempts,
                    payload={
                        "schedule_target_id": str(target.id),
                        "target_options": dict(target.target_options or {}),
                        "scheduled_for": (target.target_options or {}).get("scheduled_for",schedule.scheduled_for.isoformat()),
                        "schedule_timezone": (target.target_options or {}).get("timezone",schedule.timezone),
                    },
                    commit=False,
                )
                schedule_task_ids.append(str(task.id))

            schedule = db.get(Schedule, schedule.id)
            schedule.status = "QUEUED"
            db.add(
                ActivityLog(
                    user_id=actor_id,
                    entity_type="Schedule",
                    entity_id=schedule.id,
                    action="publish.schedule.dispatch",
                    level="INFO",
                    message="Due schedule dispatched to durable publish tasks.",
                    details={"task_ids": list(schedule_task_ids)},
                )
            )
            db.commit()
            task_ids.extend(schedule_task_ids)
            dispatched += 1
        except Exception as error:
            db.rollback()
            failed += 1
            schedule_row = db.get(Schedule, schedule.id)
            if schedule_row is not None:
                schedule_row.status = "FAILED"
                db.add(
                    ActivityLog(
                        user_id=actor_id,
                        entity_type="Schedule",
                        entity_id=schedule.id,
                        action="publish.schedule.dispatch_failed",
                        level="ERROR",
                        message="Schedule dispatch failed.",
                        details={"error": str(error)},
                    )
                )
                db.commit()
            errors.append({"schedule_id": str(schedule.id), "error": str(error)})

    return {
        "due_count": len(schedules),
        "dispatched": dispatched,
        "failed": failed,
        "blocked": blocked,
        "task_ids": task_ids,
        "errors": errors,
    }
