import socket
import uuid
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from core.domain_states import (
    PlatformAccountStatus,
    PublishingMode,
    PublishTaskStatus,
)
from core.publishing.account_health import (
    mark_account_healthy,
    mark_account_intervention_required,
    register_retryable_failure,
)
from core.publishing.gateway import (
    AdapterNotConfiguredError,
    PublishJob,
    PublishOutcome,
    PublishOutcomeKind,
    PublishingGateway,
)
from core.publishing.queue import DatabasePublishQueue
from core.publishing.service import (
    get_publish_task,
    mark_auth_required,
    mark_failed,
    mark_published,
    mark_retryable_failure,
    mark_user_action_required,
)


class PublishWorker:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        gateway: PublishingGateway,
        worker_id: Optional[str] = None,
        queue: Optional[DatabasePublishQueue] = None,
        base_retry_delay_seconds: int = 30,
        account_failure_threshold: int = 3,
    ):
        self.session_factory = session_factory
        self.gateway = gateway
        self.queue = queue or DatabasePublishQueue()
        self.worker_id = worker_id or "{}-{}".format(socket.gethostname(), uuid.uuid4().hex[:8])
        self.base_retry_delay_seconds = max(1, int(base_retry_delay_seconds))
        self.account_failure_threshold = max(1, int(account_failure_threshold))

    def _job_from_task(self, task) -> PublishJob:
        account = task.platform_account
        return PublishJob(
            task_id=str(task.id),
            content_item_id=str(task.content_item_id),
            platform_account_id=str(task.platform_account_id),
            platform=account.platform if account else str((task.payload or {}).get("platform") or ""),
            publishing_mode=(
                account.publishing_mode
                if account
                else str((task.payload or {}).get("publishing_mode") or "")
            ),
            payload=dict(task.payload or {}),
            credential_ref=account.credential_ref if account else None,
            session_ref=account.session_ref if account else None,
            account_display_name=account.display_name if account else None,
        )

    def run_once(self) -> Dict[str, Any]:
        with self.session_factory() as db:
            task = self.queue.claim(db, self.worker_id)
            if task is None:
                return {
                    "worker_id": self.worker_id,
                    "status": "idle",
                    "task_id": None,
                }
            job = self._job_from_task(task)

        try:
            outcome = self.gateway.publish(job)
        except AdapterNotConfiguredError as error:
            outcome = PublishOutcome.failed(
                "ADAPTER_NOT_CONFIGURED",
                str(error),
                {"worker_id": self.worker_id},
            )
        except Exception as error:
            outcome = PublishOutcome.retry(
                "WORKER_EXECUTION_ERROR",
                str(error) or error.__class__.__name__,
                {
                    "worker_id": self.worker_id,
                    "exception_type": error.__class__.__name__,
                },
            )

        with self.session_factory() as db:
            task = get_publish_task(db, uuid.UUID(job.task_id))
            if task is None:
                return {
                    "worker_id": self.worker_id,
                    "status": "lost",
                    "task_id": job.task_id,
                    "error": "Publish task disappeared before worker finalization.",
                }
            if (
                task.status != PublishTaskStatus.PROCESSING.value
                or task.locked_by != self.worker_id
            ):
                return {
                    "worker_id": self.worker_id,
                    "status": "conflict",
                    "task_id": job.task_id,
                    "task_status": task.status,
                    "locked_by": task.locked_by,
                }

            final_task = self._apply_outcome(db, task, outcome)
            return {
                "worker_id": self.worker_id,
                "status": final_task.status,
                "task_id": str(final_task.id),
                "attempt_count": final_task.attempt_count,
                "outcome": outcome.kind.value,
                "error_code": outcome.error_code,
                "message": outcome.message,
            }

    def _apply_outcome(self, db: Session, task, outcome: PublishOutcome):
        evidence = dict(outcome.evidence or {})
        evidence.setdefault("worker_id", self.worker_id)

        if outcome.kind == PublishOutcomeKind.PUBLISHED:
            verification = dict(outcome.verification_data or {})
            verification.setdefault("worker_id", self.worker_id)
            published = mark_published(
                db,
                None,
                task,
                external_post_id=outcome.external_post_id,
                external_url=outcome.external_url,
                verification_data=verification,
                evidence=evidence,
            )
            account = published.platform_account
            if account is not None:
                mark_account_healthy(
                    db,
                    account,
                    details={"worker_id": self.worker_id},
                )
            return get_publish_task(db, published.id)

        if outcome.kind == PublishOutcomeKind.RETRY:
            account = task.platform_account
            if account is not None:
                opened = register_retryable_failure(
                    db,
                    account,
                    reason=outcome.message or "Transient publishing failure.",
                    details={
                        "worker_id": self.worker_id,
                        "error_code": outcome.error_code,
                        **evidence,
                    },
                    threshold=self.account_failure_threshold,
                    exclude_task_id=task.id,
                    commit=False,
                )
                if opened:
                    evidence["account_status"] = account.status
                    evidence["account_failure_count"] = account.consecutive_failures
                    return mark_user_action_required(
                        db,
                        None,
                        task,
                        "Platform account circuit breaker opened after repeated transient failures.",
                        evidence,
                    )
            return mark_retryable_failure(
                db,
                None,
                task,
                outcome.error_code or "RETRYABLE_FAILURE",
                outcome.message or "Transient publishing failure.",
                evidence,
                base_delay_seconds=self.base_retry_delay_seconds,
            )

        if outcome.kind == PublishOutcomeKind.AUTH_REQUIRED:
            account = task.platform_account
            if account is not None:
                mark_account_intervention_required(
                    db,
                    account,
                    status=PlatformAccountStatus.AUTH_REQUIRED,
                    reason=outcome.message or "Platform authentication is required.",
                    details={
                        "worker_id": self.worker_id,
                        **evidence,
                    },
                    exclude_task_id=task.id,
                    commit=False,
                )
            return mark_auth_required(
                db,
                None,
                task,
                outcome.message or "Platform authentication is required.",
                evidence,
            )

        if outcome.kind == PublishOutcomeKind.USER_ACTION_REQUIRED:
            account = task.platform_account
            if (
                account is not None
                and account.publishing_mode != PublishingMode.ASSISTED.value
            ):
                mark_account_intervention_required(
                    db,
                    account,
                    status=PlatformAccountStatus.USER_ACTION_REQUIRED,
                    reason=outcome.message or "User action is required to continue publishing.",
                    details={
                        "worker_id": self.worker_id,
                        **evidence,
                    },
                    exclude_task_id=task.id,
                    commit=False,
                )
            return mark_user_action_required(
                db,
                None,
                task,
                outcome.message or "User action is required to continue publishing.",
                evidence,
            )

        return mark_failed(
            db,
            None,
            task,
            outcome.error_code or "PUBLISH_FAILED",
            outcome.message or "Publishing failed.",
            evidence,
        )

    def run_until_idle(self, max_tasks: int = 100) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []
        limit = max(1, int(max_tasks))
        for _ in range(limit):
            result = self.run_once()
            if result["status"] == "idle":
                break
            results.append(result)
        return {
            "worker_id": self.worker_id,
            "processed": len(results),
            "results": results,
        }

    def recover_stale(
        self,
        stale_after_seconds: int = 300,
    ) -> Dict[str, int]:
        with self.session_factory() as db:
            return self.queue.recover_stale(
                db,
                stale_after_seconds=stale_after_seconds,
            )
