import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from core.config import PROJECT_ROOT
from core.db.models import (
    ActivityLog,
    PlatformAccount,
    PublishTask,
    Schedule,
    ScheduleTarget,
)
from core.domain_states import PlatformAccountStatus, PublishingMode, PublishTaskStatus
from core.publishing.service import refresh_schedule_status


ACCOUNT_WAITING_STATUSES = {
    PlatformAccountStatus.AUTH_REQUIRED.value,
    PlatformAccountStatus.USER_ACTION_REQUIRED.value,
    PlatformAccountStatus.BLOCKED.value,
}

TASK_WAITING_STATUSES = {
    PublishTaskStatus.AUTH_REQUIRED.value,
    PublishTaskStatus.USER_ACTION_REQUIRED.value,
}

CLAIMABLE_TASK_STATUSES = {
    PublishTaskStatus.PENDING.value,
    PublishTaskStatus.RETRYING.value,
}


def _safe_profile_name(session_ref: Optional[str]) -> str:
    """Mirror BrowserAutomationAdapter profile normalization without opening Chrome."""
    profile = str(session_ref or "browser_profile").strip()
    if os.path.sep in profile or "/" in profile or "\\" in profile:
        profile = os.path.basename(profile.rstrip("/\\"))
    return profile or "browser_profile"


def probe_platform_account_local(account: PlatformAccount) -> Dict[str, Any]:
    """Return side-effect-free local readiness evidence for one account.

    This deliberately does not open a browser, touch cookies, call a platform,
    or claim that a login session is valid.  It only inspects the persisted
    circuit/configuration state and, for browser automation, whether the local
    persistent-profile directory and a few non-secret profile markers exist.
    """
    checked_at = _now()
    mode = str(account.publishing_mode or PublishingMode.ASSISTED.value).upper()
    status = str(account.status or PlatformAccountStatus.ACTIVE.value).upper()
    evidence: Dict[str, Any] = {
        "probe_kind": "LOCAL_CONFIGURATION",
        "checked_at": checked_at.isoformat(),
        "side_effect_free": True,
        "browser_opened": False,
        "network_accessed": False,
        "login_verified": False,
        "account_status": status,
        "publishing_mode": mode,
        "session_reference_present": bool(account.session_ref),
        "credential_reference_present": bool(account.credential_ref),
    }

    if status == PlatformAccountStatus.DISABLED.value:
        evidence.update(
            {
                "readiness": "DISABLED",
                "ready": False,
                "message": "Platform account is disabled locally.",
            }
        )
        return evidence

    if status in {
        PlatformAccountStatus.AUTH_REQUIRED.value,
        PlatformAccountStatus.USER_ACTION_REQUIRED.value,
        PlatformAccountStatus.BLOCKED.value,
    }:
        evidence.update(
            {
                "readiness": "INTERVENTION_REQUIRED",
                "ready": False,
                "message": account.health_reason
                or "Platform account circuit requires user intervention.",
            }
        )
        return evidence

    if mode == PublishingMode.ASSISTED.value:
        evidence.update(
            {
                "readiness": "READY_FOR_ASSISTED",
                "ready": True,
                "message": "Assisted mode is locally ready; final publishing still requires user action.",
            }
        )
        return evidence

    if mode == PublishingMode.OFFICIAL_API.value:
        configured = bool(account.credential_ref)
        evidence.update(
            {
                "readiness": (
                    "CREDENTIAL_REFERENCE_PRESENT_UNVERIFIED"
                    if configured
                    else "OFFICIAL_API_NOT_CONFIGURED"
                ),
                "ready": configured,
                "message": (
                    "Credential reference is configured locally, but no external API call was made."
                    if configured
                    else "Official API credential reference is not configured."
                ),
            }
        )
        return evidence

    if mode == PublishingMode.BROWSER_AUTOMATION.value:
        profile_name = _safe_profile_name(account.session_ref)
        profile_dir = os.path.join(PROJECT_ROOT, profile_name)
        profile_exists = os.path.isdir(profile_dir)
        marker_names = []
        for marker in ("Local State", "Default", "First Run"):
            if os.path.exists(os.path.join(profile_dir, marker)):
                marker_names.append(marker)
        evidence.update(
            {
                "profile_name": profile_name,
                "profile_directory_present": profile_exists,
                "profile_markers_present": marker_names,
                "readiness": (
                    "PROFILE_PRESENT_UNVERIFIED"
                    if profile_exists
                    else "PROFILE_MISSING"
                ),
                "ready": profile_exists,
                "message": (
                    "Browser profile exists locally; login validity was not checked."
                    if profile_exists
                    else "Browser profile directory is missing locally."
                ),
            }
        )
        return evidence

    evidence.update(
        {
            "readiness": "UNSUPPORTED_MODE",
            "ready": False,
            "message": "Publishing mode is not recognized by the local probe.",
        }
    )
    return evidence


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _activity(
    db: Session,
    actor_id: Optional[uuid.UUID],
    account: PlatformAccount,
    action: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type="PlatformAccount",
            entity_id=account.id,
            action=action,
            level=level,
            message=message,
            details=dict(details or {}),
        )
    )


def get_platform_account(
    db: Session,
    account_id: uuid.UUID,
) -> Optional[PlatformAccount]:
    return db.get(PlatformAccount, account_id)


def list_platform_accounts(
    db: Session,
    user_id: Optional[uuid.UUID] = None,
) -> List[PlatformAccount]:
    stmt = select(PlatformAccount).order_by(
        PlatformAccount.platform.asc(),
        PlatformAccount.display_name.asc(),
    )
    if user_id is not None:
        stmt = stmt.where(PlatformAccount.user_id == user_id)
    return list(db.scalars(stmt).all())


def _pause_claimable_tasks(
    db: Session,
    account: PlatformAccount,
    *,
    task_status: str,
    reason: str,
    actor_id: Optional[uuid.UUID],
    exclude_task_id: Optional[uuid.UUID] = None,
) -> List[uuid.UUID]:
    stmt = select(PublishTask).where(
        PublishTask.platform_account_id == account.id,
        PublishTask.status.in_(CLAIMABLE_TASK_STATUSES),
    )
    if exclude_task_id is not None:
        stmt = stmt.where(PublishTask.id != exclude_task_id)

    tasks = list(db.scalars(stmt).all())
    schedule_ids = set()
    for task in tasks:
        task.status = task_status
        task.next_attempt_at = None
        task.last_error = reason
        task.locked_at = None
        task.locked_by = None
        if task.schedule_id is not None:
            schedule_ids.add(task.schedule_id)
        db.add(
            ActivityLog(
                user_id=actor_id,
                entity_type="PublishTask",
                entity_id=task.id,
                action="publish.task.pause_account",
                level="WARN",
                message="Publish task paused because its platform account circuit is open.",
                details={
                    "platform_account_id": str(account.id),
                    "account_status": account.status,
                    "task_status": task_status,
                    "reason": reason,
                },
            )
        )

    for schedule_id in schedule_ids:
        refresh_schedule_status(db, schedule_id)
    return [task.id for task in tasks]


def mark_account_intervention_required(
    db: Session,
    account: PlatformAccount,
    *,
    status: PlatformAccountStatus,
    reason: str,
    details: Optional[Dict[str, Any]] = None,
    actor_id: Optional[uuid.UUID] = None,
    exclude_task_id: Optional[uuid.UUID] = None,
    commit: bool = True,
) -> PlatformAccount:
    if status not in {
        PlatformAccountStatus.AUTH_REQUIRED,
        PlatformAccountStatus.USER_ACTION_REQUIRED,
    }:
        raise ValueError("Account intervention status must require auth or user action.")
    if account.status == PlatformAccountStatus.DISABLED.value:
        return account

    account.status = status.value
    account.health_reason = reason
    account.health_details = dict(details or {})
    account.health_checked_at = _now()
    account.blocked_at = _now()

    task_status = (
        PublishTaskStatus.AUTH_REQUIRED.value
        if status == PlatformAccountStatus.AUTH_REQUIRED
        else PublishTaskStatus.USER_ACTION_REQUIRED.value
    )
    paused = _pause_claimable_tasks(
        db,
        account,
        task_status=task_status,
        reason=reason,
        actor_id=actor_id,
        exclude_task_id=exclude_task_id,
    )
    _activity(
        db,
        actor_id,
        account,
        "platform.account.circuit_open",
        "Platform account circuit opened for user intervention.",
        {
            "status": account.status,
            "reason": reason,
            "paused_task_ids": [str(item) for item in paused],
            **dict(details or {}),
        },
        level="WARN",
    )
    if commit:
        db.commit()
        db.refresh(account)
    else:
        db.flush()
    return account


def register_retryable_failure(
    db: Session,
    account: PlatformAccount,
    *,
    reason: str,
    details: Optional[Dict[str, Any]] = None,
    threshold: int = 3,
    actor_id: Optional[uuid.UUID] = None,
    exclude_task_id: Optional[uuid.UUID] = None,
    commit: bool = True,
) -> bool:
    if account.status != PlatformAccountStatus.ACTIVE.value:
        return True

    account.consecutive_failures = int(account.consecutive_failures or 0) + 1
    account.health_reason = reason
    account.health_details = dict(details or {})
    account.health_checked_at = _now()

    opened = account.consecutive_failures >= max(1, int(threshold))
    if opened:
        account.status = PlatformAccountStatus.BLOCKED.value
        account.blocked_at = _now()
        paused = _pause_claimable_tasks(
            db,
            account,
            task_status=PublishTaskStatus.USER_ACTION_REQUIRED.value,
            reason="Account circuit breaker opened after repeated transient failures.",
            actor_id=actor_id,
            exclude_task_id=exclude_task_id,
        )
        _activity(
            db,
            actor_id,
            account,
            "platform.account.circuit_open",
            "Platform account circuit opened after repeated transient failures.",
            {
                "status": account.status,
                "failure_count": account.consecutive_failures,
                "threshold": max(1, int(threshold)),
                "reason": reason,
                "paused_task_ids": [str(item) for item in paused],
                **dict(details or {}),
            },
            level="WARN",
        )
    else:
        _activity(
            db,
            actor_id,
            account,
            "platform.account.failure",
            "Platform account recorded a transient publishing failure.",
            {
                "failure_count": account.consecutive_failures,
                "threshold": max(1, int(threshold)),
                "reason": reason,
                **dict(details or {}),
            },
            level="WARN",
        )

    if commit:
        db.commit()
        db.refresh(account)
    else:
        db.flush()
    return opened


def mark_account_healthy(
    db: Session,
    account: PlatformAccount,
    *,
    actor_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    commit: bool = True,
) -> PlatformAccount:
    # A successful task must not silently override a circuit that another
    # concurrent worker/user already opened.
    if account.status != PlatformAccountStatus.ACTIVE.value:
        return account

    account.consecutive_failures = 0
    account.health_reason = None
    account.health_details = dict(details or {})
    account.health_checked_at = _now()
    account.blocked_at = None
    _activity(
        db,
        actor_id,
        account,
        "platform.account.healthy",
        "Platform account completed a publishing operation successfully.",
        dict(details or {}),
    )
    if commit:
        db.commit()
        db.refresh(account)
    else:
        db.flush()
    return account


def _resume_blocked_schedules(
    db: Session,
    account: PlatformAccount,
) -> int:
    schedules = list(
        db.scalars(
            select(Schedule)
            .join(ScheduleTarget, ScheduleTarget.schedule_id == Schedule.id)
            .where(
                ScheduleTarget.platform_account_id == account.id,
                Schedule.status == "BLOCKED",
            )
            .options(
                selectinload(Schedule.targets).selectinload(
                    ScheduleTarget.platform_account
                ),
                selectinload(Schedule.publish_tasks),
            )
        ).unique().all()
    )

    resumed = 0
    for schedule in schedules:
        if schedule.publish_tasks:
            refresh_schedule_status(db, schedule.id)
            continue

        all_active = all(
            target.platform_account is not None
            and target.platform_account.status == PlatformAccountStatus.ACTIVE.value
            for target in schedule.targets
        )
        if all_active:
            schedule.status = "SCHEDULED"
            resumed += 1
    return resumed


def resume_platform_account(
    db: Session,
    account: PlatformAccount,
    *,
    actor_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    allow_disabled: bool = False,
) -> Dict[str, Any]:
    if account.status == PlatformAccountStatus.DISABLED.value and not allow_disabled:
        raise ValueError("Disabled platform account must be enabled before resume.")
    if (
        account.status not in ACCOUNT_WAITING_STATUSES
        and not (
            allow_disabled
            and account.status == PlatformAccountStatus.DISABLED.value
        )
    ):
        raise ValueError(
            "Only a blocked platform account can be resumed."
        )

    previous_status = account.status
    account.status = PlatformAccountStatus.ACTIVE.value
    account.consecutive_failures = 0
    account.health_reason = None
    account.health_details = dict(details or {})
    account.health_checked_at = _now()
    account.blocked_at = None

    tasks = list(
        db.scalars(
            select(PublishTask).where(
                PublishTask.platform_account_id == account.id,
                PublishTask.status.in_(TASK_WAITING_STATUSES),
            )
        ).all()
    )
    resumed_tasks = []
    failed_tasks = []
    schedule_ids = set()
    for task in tasks:
        if task.attempt_count >= task.max_attempts:
            task.status = PublishTaskStatus.FAILED.value
            task.last_error = "Maximum publish attempts reached before account resume."
            failed_tasks.append(str(task.id))
        else:
            task.status = PublishTaskStatus.RETRYING.value
            task.next_attempt_at = _now()
            task.last_error = None
            resumed_tasks.append(str(task.id))
        if task.schedule_id is not None:
            schedule_ids.add(task.schedule_id)

    for schedule_id in schedule_ids:
        refresh_schedule_status(db, schedule_id)

    resumed_schedules = _resume_blocked_schedules(db, account)

    _activity(
        db,
        actor_id,
        account,
        "platform.account.resume",
        "Platform account circuit closed after user intervention.",
        {
            "previous_status": previous_status,
            "resumed_task_ids": resumed_tasks,
            "failed_task_ids": failed_tasks,
            "resumed_schedules": resumed_schedules,
            **dict(details or {}),
        },
    )
    db.commit()
    db.refresh(account)
    return {
        "account": account,
        "resumed_task_ids": resumed_tasks,
        "failed_task_ids": failed_tasks,
        "resumed_schedules": resumed_schedules,
    }


def disable_platform_account(
    db: Session,
    account: PlatformAccount,
    *,
    actor_id: Optional[uuid.UUID] = None,
    reason: str = "Platform account disabled by user.",
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    account.status = PlatformAccountStatus.DISABLED.value
    account.health_reason = reason
    account.health_details = dict(details or {})
    account.health_checked_at = _now()
    account.blocked_at = _now()
    paused = _pause_claimable_tasks(
        db,
        account,
        task_status=PublishTaskStatus.USER_ACTION_REQUIRED.value,
        reason=reason,
        actor_id=actor_id,
    )
    _activity(
        db,
        actor_id,
        account,
        "platform.account.disable",
        "Platform account disabled.",
        {
            "paused_task_ids": [str(item) for item in paused],
            **dict(details or {}),
        },
        level="WARN",
    )
    db.commit()
    db.refresh(account)
    return {
        "account": account,
        "paused_task_ids": [str(item) for item in paused],
    }


def enable_platform_account(
    db: Session,
    account: PlatformAccount,
    *,
    actor_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if account.status != PlatformAccountStatus.DISABLED.value:
        raise ValueError("Only a disabled platform account can be enabled.")
    return resume_platform_account(
        db,
        account,
        actor_id=actor_id,
        details=details,
        allow_disabled=True,
    )
