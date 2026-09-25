import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.auth.service import create_user, seed_rbac
from core.db.base import Base
from core.db.models import (
    ContentItem,
    ContentVersion,
    PlatformAccount,
    Product,
    PublishAttempt,
    PublishTask,
    Schedule,
    ScheduleTarget,
)
from core.domain_states import ContentStatus, PublishingMode
from core.publishing.monitoring import build_publishing_monitoring_snapshot
from core.publishing.scheduler import list_schedules
from core.publishing.service import list_publish_tasks


ROOT = PROJECT_ROOT
DEFAULT_OUTPUT = ROOT / "docs" / "evidence" / "week10_controlled_monitoring_evidence.json"


def _fixture_datetime(day: int, hour: int = 8) -> datetime:
    return datetime(2026, 9, day, hour, 0, tzinfo=timezone.utc)


def build_controlled_monitoring_evidence() -> Dict[str, Any]:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )

    try:
        with SessionLocal() as db:
            seed_rbac(db)
            owner = create_user(
                db,
                "controlled-monitor@example.invalid",
                "controlled-monitor-password",
                "PUBLISHER",
                "Controlled Monitor",
            )
            product = Product(name="Controlled monitoring product", created_by=owner)
            content = ContentItem(
                product=product,
                title="Controlled monitoring content",
                status=ContentStatus.APPROVED.value,
                approved_at=_fixture_datetime(1),
                approved_by_user_id=owner.id,
            )
            version = ContentVersion(
                content_item=content,
                version_number=1,
                body={
                    "youtube": {
                        "title": "Controlled monitoring",
                        "description": "No live platform work",
                    }
                },
                is_current=True,
            )
            youtube = PlatformAccount(
                user=owner,
                platform="youtube",
                external_account_id="controlled-youtube",
                display_name="Controlled YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="controlled_profile",
                status="ACTIVE",
            )
            tiktok = PlatformAccount(
                user=owner,
                platform="tiktok",
                external_account_id="controlled-tiktok",
                display_name="Controlled TikTok",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="controlled_profile",
                status="AUTH_REQUIRED",
                health_reason="controlled fixture",
            )
            db.add_all([version, youtube, tiktok])
            db.flush()

            tasks = [
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=youtube.id,
                    status="PUBLISHED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="week10-published",
                    payload={},
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=youtube.id,
                    status="FAILED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="week10-selector-failed",
                    payload={},
                    last_error="controlled selector contract failure",
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=tiktok.id,
                    status="RETRYING",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="week10-retrying",
                    payload={},
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=tiktok.id,
                    status="USER_ACTION_REQUIRED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="week10-user-action",
                    payload={},
                    last_error="controlled CAPTCHA checkpoint",
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=youtube.id,
                    status="PENDING",
                    attempt_count=0,
                    max_attempts=3,
                    idempotency_key="week10-pending",
                    payload={},
                ),
            ]
            db.add_all(tasks)
            db.flush()
            attempt_time = _fixture_datetime(9, 12)
            db.add_all(
                [
                    PublishAttempt(
                        task_id=tasks[0].id,
                        attempt_number=1,
                        status="PUBLISHED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=attempt_time,
                        finished_at=attempt_time,
                        evidence={"verification_level": "controlled_fixture"},
                    ),
                    PublishAttempt(
                        task_id=tasks[1].id,
                        attempt_number=1,
                        status="FAILED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=attempt_time,
                        finished_at=attempt_time,
                        error_code="BROWSER_SELECTOR_ERROR",
                        error_message="controlled selector contract failure",
                        evidence={"failure_category": "SELECTOR_OR_UI_CONTRACT"},
                    ),
                    PublishAttempt(
                        task_id=tasks[2].id,
                        attempt_number=1,
                        status="RETRYING",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=attempt_time,
                        finished_at=attempt_time,
                        error_code="BROWSER_TEMPORARY",
                        error_message="controlled timeout",
                        evidence={"failure_category": "TRANSIENT"},
                    ),
                    PublishAttempt(
                        task_id=tasks[3].id,
                        attempt_number=1,
                        status="USER_ACTION_REQUIRED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=attempt_time,
                        finished_at=attempt_time,
                        error_code="USER_ACTION_REQUIRED",
                        error_message="controlled CAPTCHA checkpoint",
                        evidence={"failure_category": "USER_INTERVENTION"},
                    ),
                ]
            )

            schedules = [
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=_fixture_datetime(5, 8),
                    timezone="Asia/Ho_Chi_Minh",
                    status="SCHEDULED",
                    created_by_user_id=owner.id,
                ),
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=_fixture_datetime(18, 9),
                    timezone="Asia/Ho_Chi_Minh",
                    status="BLOCKED",
                    created_by_user_id=owner.id,
                ),
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=datetime(2026, 10, 3, 10, 0, tzinfo=timezone.utc),
                    timezone="Asia/Ho_Chi_Minh",
                    status="COMPLETED",
                    created_by_user_id=owner.id,
                ),
            ]
            db.add_all(schedules)
            db.flush()
            db.add_all(
                [
                    ScheduleTarget(
                        schedule_id=schedules[0].id,
                        platform_account_id=youtube.id,
                        max_attempts=3,
                        target_options={},
                    ),
                    ScheduleTarget(
                        schedule_id=schedules[1].id,
                        platform_account_id=tiktok.id,
                        max_attempts=3,
                        target_options={},
                    ),
                    ScheduleTarget(
                        schedule_id=schedules[2].id,
                        platform_account_id=youtube.id,
                        max_attempts=3,
                        target_options={},
                    ),
                ]
            )
            db.commit()

            snapshot = build_publishing_monitoring_snapshot(db, user_id=owner.id)
            snapshot.pop("generated_at", None)
            snapshot["owner_scope"] = "controlled-owner"

            selector_tasks = list_publish_tasks(
                db,
                platform="youtube",
                failure_category="SELECTOR_OR_UI_CONTRACT",
                user_id=owner.id,
                limit=100,
            )
            transient_tasks = list_publish_tasks(
                db,
                platform="tiktok",
                failure_category="TRANSIENT",
                user_id=owner.id,
                limit=100,
            )
            september_youtube = list_schedules(
                db,
                platform="youtube",
                scheduled_from=datetime(2026, 9, 1, tzinfo=timezone.utc),
                scheduled_to=datetime(2026, 10, 1, tzinfo=timezone.utc),
                user_id=owner.id,
                limit=100,
            )

            report = {
                "schema": "autopost.week10.controlled_monitoring_evidence.v1",
                "source": "controlled in-memory SQLite fixture",
                "safety": {
                    "browser_opened": False,
                    "network_accessed": False,
                    "login_performed": False,
                    "real_post_performed": False,
                    "captcha_or_2fa_bypassed": False,
                    "worker_executed": False,
                },
                "fixture": {
                    "account_count": 2,
                    "task_count": 5,
                    "attempt_count": 4,
                    "schedule_count": 3,
                },
                "filter_checks": {
                    "youtube_selector_contract_tasks": len(selector_tasks),
                    "tiktok_transient_tasks": len(transient_tasks),
                    "september_youtube_schedules": len(september_youtube),
                },
                "snapshot": snapshot,
            }

            expected = {
                "accounts_total": 2,
                "accounts_unhealthy": 1,
                "tasks_total": 5,
                "tasks_terminal": 2,
                "tasks_terminal_published_ratio": 0.5,
                "tasks_intervention": 1,
                "tasks_retrying": 1,
                "attempts_total": 4,
                "attempts_with_errors": 3,
                "schedules_total": 3,
                "attention_total": 5,
            }
            observed = {
                "accounts_total": snapshot["accounts"]["total"],
                "accounts_unhealthy": snapshot["accounts"]["unhealthy_count"],
                "tasks_total": snapshot["tasks"]["total"],
                "tasks_terminal": snapshot["tasks"]["terminal_count"],
                "tasks_terminal_published_ratio": snapshot["tasks"]["terminal_published_ratio"],
                "tasks_intervention": snapshot["tasks"]["intervention_count"],
                "tasks_retrying": snapshot["tasks"]["retrying_count"],
                "attempts_total": snapshot["attempts"]["total"],
                "attempts_with_errors": snapshot["attempts"]["with_errors"],
                "schedules_total": snapshot["schedules"]["total"],
                "attention_total": snapshot["attention_total"],
            }
            if observed != expected:
                raise AssertionError(
                    "Controlled monitoring snapshot changed: {!r} != {!r}".format(
                        observed,
                        expected,
                    )
                )
            if report["filter_checks"] != {
                "youtube_selector_contract_tasks": 1,
                "tiktok_transient_tasks": 1,
                "september_youtube_schedules": 1,
            }:
                raise AssertionError(
                    "Controlled monitoring filters changed: {!r}".format(
                        report["filter_checks"]
                    )
                )
            return report
    finally:
        engine.dispose()


def write_controlled_monitoring_evidence(path: Path = DEFAULT_OUTPUT) -> Path:
    report = build_controlled_monitoring_evidence()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate side-effect-free Week 10 persistent monitoring evidence."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Evidence JSON output path.",
    )
    args = parser.parse_args()
    output = write_controlled_monitoring_evidence(args.output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
