import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.db.base import Base
from core.db.models import (
    ContentItem,
    ContentVersion,
    MediaAsset,
    PlatformAccount,
    PublishAttempt,
    Product,
    PublishResult,
    PublishTask,
    Role,
    Schedule,
    ScheduleTarget,
    User,
)
from core.domain_states import (
    ContentStatus,
    PlatformAccountStatus,
    PublishingMode,
    PublishTaskStatus,
)
from core.publishing.browser_adapter import BrowserAutomationAdapter, classify_browser_error
from core.publishing.gateway import (
    AdapterNotConfiguredError,
    AssistedPublishingAdapter,
    OfficialApiPublishingAdapter,
    PublishJob,
    PublishOutcome,
    PublishOutcomeKind,
    PublishingGateway,
)
from core.publishing.runtime import PublishingRuntime, build_default_gateway
from core.publishing.scheduler import create_schedule, dispatch_due_schedules, get_schedule
from core.publishing.service import create_publish_task
from core.publishing.worker import PublishWorker


class StaticOutcomeAdapter:
    def __init__(self, outcome):
        self.outcome = outcome
        self.jobs = []

    def publish(self, job):
        self.jobs.append(job)
        return self.outcome


class PublishingRuntimeFixture(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.SessionFactory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )
        self.db = self.SessionFactory()

        role = Role(name="publisher")
        self.user = User(
            email="runtime-publisher@example.test",
            password_hash="hash",
            role=role,
        )
        self.product = Product(name="Runtime demo", created_by=self.user)
        self.media = MediaAsset(
            product=self.product,
            kind="video",
            file_path="uploads/demo.mp4",
            mime_type="video/mp4",
            sha256="a" * 64,
        )
        self.content = ContentItem(
            product=self.product,
            title="Approved content",
            status=ContentStatus.APPROVED.value,
            approved_at=datetime.now(timezone.utc),
        )
        self.version = ContentVersion(
            content_item=self.content,
            version_number=1,
            body={
                "youtube": {"title": "Demo title", "description": "Demo YouTube"},
                "tiktok": {"description": "Demo TikTok"},
                "facebook": {"description": "Demo Facebook"},
                "instagram": {"description": "Demo Instagram"},
                "x": {"description": "Demo X"},
                "threads": {"description": "Demo Threads"},
            },
            is_current=True,
        )
        self.youtube = PlatformAccount(
            user=self.user,
            platform="youtube",
            external_account_id="yt-channel",
            display_name="YouTube channel",
            publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            session_ref="browser_profile",
            status="ACTIVE",
        )
        self.tiktok = PlatformAccount(
            user=self.user,
            platform="tiktok",
            external_account_id="tt-channel",
            display_name="TikTok channel",
            publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            session_ref="browser_profile",
            status="ACTIVE",
        )
        self.db.add_all(
            [
                self.media,
                self.version,
                self.youtube,
                self.tiktok,
            ]
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _due_schedule(self, accounts=None):
        accounts = accounts or [self.youtube]
        targets = [
            {
                "platform_account_id": account.id,
                "max_attempts": 3,
                "target_options": {"browser_profile": "browser_profile"},
            }
            for account in accounts
        ]
        return create_schedule(
            self.db,
            self.user.id,
            self.content,
            datetime.now(timezone.utc) - timedelta(minutes=1),
            targets,
        )


class SchedulerOrchestrationTests(PublishingRuntimeFixture):
    def test_schedule_targets_are_normalized_and_persisted(self):
        schedule = self._due_schedule([self.youtube, self.tiktok])

        self.assertEqual(schedule.status, "SCHEDULED")
        self.assertEqual(self.db.get(ContentItem, self.content.id).status, ContentStatus.SCHEDULED.value)
        self.assertEqual(len(schedule.targets), 2)
        self.assertEqual(
            {target.platform_account_id for target in schedule.targets},
            {self.youtube.id, self.tiktok.id},
        )
        self.assertEqual(
            self.db.scalar(select(func.count(ScheduleTarget.id))),
            2,
        )

    def test_due_schedule_dispatches_one_durable_task_per_target_with_snapshot(self):
        schedule = self._due_schedule([self.youtube, self.tiktok])

        result = dispatch_due_schedules(
            self.db,
            now=datetime.now(timezone.utc),
        )

        self.assertEqual(result["dispatched"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(len(result["task_ids"]), 2)

        tasks = list(
            self.db.scalars(
                select(PublishTask).where(PublishTask.schedule_id == schedule.id)
            ).all()
        )
        self.assertEqual(len(tasks), 2)
        self.assertEqual({task.platform_account_id for task in tasks}, {self.youtube.id, self.tiktok.id})
        self.assertTrue(all(task.status == PublishTaskStatus.PENDING.value for task in tasks))
        self.assertTrue(all(task.payload["video_path"] == "uploads/demo.mp4" for task in tasks))
        self.assertTrue(all(task.payload["content_version_id"] == str(self.version.id) for task in tasks))
        self.assertTrue(all("scheduled_for" in task.payload for task in tasks))
        self.assertTrue(all("schedule_target_id" in task.payload for task in tasks))

        refreshed = self.db.get(Schedule, schedule.id)
        self.assertEqual(refreshed.status, "QUEUED")

        second = dispatch_due_schedules(self.db, now=datetime.now(timezone.utc))
        self.assertEqual(second["due_count"], 0)
        self.assertEqual(
            self.db.scalar(select(func.count(PublishTask.id))),
            2,
        )

    def test_future_schedule_is_not_dispatched_early(self):
        schedule = create_schedule(
            self.db,
            self.user.id,
            self.content,
            datetime.now(timezone.utc) + timedelta(hours=2),
            [{"platform_account_id": self.youtube.id}],
        )

        result = dispatch_due_schedules(
            self.db,
            now=datetime.now(timezone.utc),
        )

        self.assertEqual(result["due_count"], 0)
        self.assertEqual(
            self.db.scalar(select(func.count(PublishTask.id))),
            0,
        )
        self.assertEqual(self.db.get(Schedule, schedule.id).status, "SCHEDULED")

    def test_dispatch_rolls_back_all_tasks_when_one_target_fails(self):
        schedule = self._due_schedule([self.youtube, self.tiktok])
        real_create = create_publish_task
        call_count = {"value": 0}

        def fail_second(*args, **kwargs):
            call_count["value"] += 1
            if call_count["value"] == 2:
                raise RuntimeError("synthetic second-target failure")
            return real_create(*args, **kwargs)

        with patch("core.publishing.scheduler.create_publish_task", side_effect=fail_second):
            result = dispatch_due_schedules(
                self.db,
                now=datetime.now(timezone.utc),
            )

        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["task_ids"], [])
        self.assertEqual(
            self.db.scalar(select(func.count(PublishTask.id))),
            0,
        )
        self.assertEqual(self.db.get(Schedule, schedule.id).status, "FAILED")


class WorkerExecutionTests(PublishingRuntimeFixture):
    def _gateway(self, outcome):
        gateway = PublishingGateway()
        adapter = StaticOutcomeAdapter(outcome)
        gateway.register(PublishingMode.BROWSER_AUTOMATION.value, adapter)
        return gateway, adapter

    def test_worker_claims_and_persists_success_result(self):
        schedule = self._due_schedule([self.youtube])
        dispatch_due_schedules(self.db, now=datetime.now(timezone.utc))
        gateway, adapter = self._gateway(
            PublishOutcome.published(
                external_post_id="yt-123",
                external_url="https://example.test/yt-123",
                verification_data={"verified": True},
            )
        )
        worker = PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="worker-success",
        )

        result = worker.run_once()

        self.assertEqual(result["status"], PublishTaskStatus.PUBLISHED.value)
        self.assertEqual(len(adapter.jobs), 1)
        self.assertEqual(adapter.jobs[0].payload["video_path"], "uploads/demo.mp4")

        task = self.db.get(PublishTask, uuid.UUID(result["task_id"]))
        publish_result = self.db.scalar(
            select(PublishResult).where(PublishResult.task_id == task.id)
        )
        self.assertIsNotNone(publish_result)
        self.assertEqual(publish_result.external_post_id, "yt-123")
        self.db.expire_all()
        self.assertEqual(self.db.get(Schedule, schedule.id).status, "COMPLETED")
        self.assertEqual(self.db.get(ContentItem, self.content.id).status, ContentStatus.PUBLISHED.value)

    def test_worker_retry_outcome_schedules_backoff(self):
        task = create_publish_task(
            self.db,
            self.user.id,
            self.content,
            self.youtube,
        )
        gateway, _adapter = self._gateway(
            PublishOutcome.retry("NETWORK", "temporary network failure")
        )
        worker = PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="worker-retry",
            base_retry_delay_seconds=1,
        )

        result = worker.run_once()
        self.db.expire_all()
        refreshed = self.db.get(PublishTask, task.id)

        self.assertEqual(result["status"], PublishTaskStatus.RETRYING.value)
        self.assertEqual(refreshed.attempt_count, 1)
        self.assertIsNotNone(refreshed.next_attempt_at)
        self.assertEqual(refreshed.last_error, "temporary network failure")

    def test_worker_auth_and_user_action_outcomes_pause_task(self):
        for outcome, expected_status in [
            (
                PublishOutcome.auth_required("Login session expired"),
                PublishTaskStatus.AUTH_REQUIRED.value,
            ),
            (
                PublishOutcome.user_action_required("CAPTCHA requires user"),
                PublishTaskStatus.USER_ACTION_REQUIRED.value,
            ),
        ]:
            with self.subTest(status=expected_status):
                # Each subtest uses its own content version identity by replacing
                # the previous immediate task before creating another.
                existing = list(self.db.scalars(select(PublishTask)).all())
                for row in existing:
                    self.db.delete(row)
                self.db.commit()
                account = self.db.get(PlatformAccount, self.youtube.id)
                account.status = PlatformAccountStatus.ACTIVE.value
                account.health_reason = None
                account.health_details = {}
                account.consecutive_failures = 0
                account.health_checked_at = None
                account.blocked_at = None
                self.db.commit()

                task = create_publish_task(
                    self.db,
                    self.user.id,
                    self.content,
                    self.youtube,
                )
                gateway, _adapter = self._gateway(outcome)
                worker = PublishWorker(
                    self.SessionFactory,
                    gateway,
                    worker_id="worker-wait",
                )
                result = worker.run_once()

                self.assertEqual(result["status"], expected_status)
                self.db.expire_all()
                refreshed = self.db.get(PublishTask, task.id)
                self.assertIsNone(refreshed.locked_by)

    def test_disabled_runtime_dispatches_but_never_executes_browser_work(self):
        schedule = self._due_schedule([self.youtube])
        gateway, adapter = self._gateway(PublishOutcome.published())
        worker = PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="worker-safe-default",
        )
        runtime = PublishingRuntime(
            worker=worker,
            session_factory=self.SessionFactory,
            interval_seconds=1,
            execution_enabled=False,
        )

        result = runtime.tick(execute_tasks=True)

        self.assertEqual(result["dispatch"]["dispatched"], 1)
        self.assertEqual(result["worker"]["processed"], 0)
        self.assertFalse(result["worker"]["execution_enabled"])
        self.assertEqual(adapter.jobs, [])

        self.db.expire_all()
        task = self.db.scalar(
            select(PublishTask).where(PublishTask.schedule_id == schedule.id)
        )
        self.assertEqual(task.status, PublishTaskStatus.PENDING.value)


class ControlledBrowserAdapterWorkerE2ETests(PublishingRuntimeFixture):
    def _run_controlled_worker(self, error_message=None):
        schedule = self._due_schedule([self.youtube])
        dispatch_due_schedules(self.db, now=datetime.now(timezone.utc))
        calls = []

        def controlled_youtube(*args, **kwargs):
            calls.append((args, kwargs))
            if error_message:
                raise RuntimeError(error_message)

        adapter = BrowserAutomationAdapter(
            runners={"youtube": controlled_youtube},
            runner_kind="controlled_stub",
            verification_level="controlled_stub_completion",
        )
        gateway = PublishingGateway()
        gateway.register(PublishingMode.BROWSER_AUTOMATION.value, adapter)
        worker = PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="worker-controlled-e2e",
            base_retry_delay_seconds=1,
        )

        result = worker.run_once()
        self.db.expire_all()
        task = self.db.get(PublishTask, uuid.UUID(result["task_id"]))
        attempt = self.db.scalar(
            select(PublishAttempt).where(PublishAttempt.task_id == task.id)
        )
        return schedule, calls, result, task, attempt

    def test_controlled_stub_runs_full_schedule_worker_gateway_adapter_path(self):
        schedule, calls, result, task, attempt = self._run_controlled_worker()

        self.assertEqual(result["status"], PublishTaskStatus.PUBLISHED.value)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0][0], "uploads/demo.mp4")
        self.assertTrue(calls[0][1]["click_publish"])
        self.assertEqual(task.status, PublishTaskStatus.PUBLISHED.value)
        self.assertEqual(attempt.status, PublishTaskStatus.PUBLISHED.value)
        self.assertEqual(attempt.evidence["adapter"], "browser_automation")
        self.assertEqual(attempt.evidence["platform"], "youtube")
        self.assertEqual(attempt.evidence["runner_kind"], "controlled_stub")
        self.assertEqual(attempt.evidence["worker_id"], "worker-controlled-e2e")
        self.assertIsNone(attempt.evidence["failure_category"])

        publish_result = self.db.scalar(
            select(PublishResult).where(PublishResult.task_id == task.id)
        )
        self.assertIsNotNone(publish_result)
        self.assertEqual(
            publish_result.verification_data["verification_level"],
            "controlled_stub_completion",
        )
        self.assertEqual(
            publish_result.verification_data["runner_kind"],
            "controlled_stub",
        )
        self.assertIsNone(publish_result.external_post_id)
        self.assertIsNone(publish_result.external_url)
        self.assertEqual(
            self.db.get(Schedule, schedule.id).status,
            "COMPLETED",
        )

    def test_controlled_captcha_becomes_user_action_required_with_evidence(self):
        _schedule, calls, result, task, attempt = self._run_controlled_worker(
            "CAPTCHA checkpoint detected"
        )

        self.assertEqual(len(calls), 1)
        self.assertEqual(result["status"], PublishTaskStatus.USER_ACTION_REQUIRED.value)
        self.assertEqual(task.status, PublishTaskStatus.USER_ACTION_REQUIRED.value)
        self.assertEqual(attempt.error_code, "USER_ACTION_REQUIRED")
        self.assertEqual(
            attempt.evidence["failure_category"],
            "USER_INTERVENTION",
        )
        self.assertEqual(attempt.evidence["runner_kind"], "controlled_stub")
        self.assertEqual(
            self.db.get(PlatformAccount, self.youtube.id).status,
            PlatformAccountStatus.USER_ACTION_REQUIRED.value,
        )

    def test_controlled_expired_session_becomes_auth_required_with_evidence(self):
        _schedule, _calls, result, task, attempt = self._run_controlled_worker(
            "Login session expired"
        )

        self.assertEqual(result["status"], PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertEqual(task.status, PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertEqual(attempt.error_code, "AUTH_REQUIRED")
        self.assertEqual(attempt.evidence["failure_category"], "AUTHENTICATION")
        self.assertEqual(
            self.db.get(PlatformAccount, self.youtube.id).status,
            PlatformAccountStatus.AUTH_REQUIRED.value,
        )

    def test_controlled_network_timeout_schedules_retry_with_evidence(self):
        _schedule, _calls, result, task, attempt = self._run_controlled_worker(
            "Network timeout while loading target page"
        )

        self.assertEqual(result["status"], PublishTaskStatus.RETRYING.value)
        self.assertEqual(task.status, PublishTaskStatus.RETRYING.value)
        self.assertEqual(attempt.error_code, "BROWSER_TEMPORARY")
        self.assertEqual(attempt.evidence["failure_category"], "TRANSIENT")
        self.assertIsNotNone(task.next_attempt_at)

    def test_controlled_selector_contract_failure_is_terminal_and_classified(self):
        _schedule, _calls, result, task, attempt = self._run_controlled_worker(
            "Selector contract invalid: element not found"
        )

        self.assertEqual(result["status"], PublishTaskStatus.FAILED.value)
        self.assertEqual(task.status, PublishTaskStatus.FAILED.value)
        self.assertEqual(attempt.error_code, "BROWSER_SELECTOR_ERROR")
        self.assertEqual(
            attempt.evidence["failure_category"],
            "SELECTOR_OR_UI_CONTRACT",
        )


class PublishingGatewayTests(unittest.TestCase):
    def _job(self, platform="youtube", mode=PublishingMode.BROWSER_AUTOMATION.value):
        return PublishJob(
            task_id="task-1",
            content_item_id="content-1",
            platform_account_id="account-1",
            platform=platform,
            publishing_mode=mode,
            payload={
                "video_path": "uploads/demo.mp4",
                "content": {
                    "youtube": {"title": "Title", "description": "Description"},
                    "tiktok": {"description": "TikTok body"},
                    "facebook": {"description": "Facebook body"},
                    "instagram": {"description": "Instagram body"},
                    "x": {"description": "X body"},
                    "threads": {"description": "Threads body"},
                },
                "scheduled_for": "2099-01-01T10:00:00+00:00",
            },
            session_ref="browser_profile",
        )

    def test_gateway_requires_registered_adapter(self):
        gateway = PublishingGateway()
        with self.assertRaises(AdapterNotConfiguredError):
            gateway.publish(self._job())

    def test_assisted_adapter_requires_user_action(self):
        gateway = PublishingGateway()
        gateway.register(PublishingMode.ASSISTED.value, AssistedPublishingAdapter())

        outcome = gateway.publish(
            self._job(mode=PublishingMode.ASSISTED.value)
        )

        self.assertEqual(outcome.kind, PublishOutcomeKind.USER_ACTION_REQUIRED)
        self.assertEqual(outcome.error_code, "USER_ACTION_REQUIRED")

    def test_default_gateway_routes_all_three_publishing_modes(self):
        gateway = build_default_gateway()

        assisted = gateway.resolve(
            self._job(mode=PublishingMode.ASSISTED.value)
        )
        official = gateway.resolve(
            self._job(mode=PublishingMode.OFFICIAL_API.value)
        )
        browser = gateway.resolve(
            self._job(mode=PublishingMode.BROWSER_AUTOMATION.value)
        )

        self.assertIsInstance(assisted, AssistedPublishingAdapter)
        self.assertIsInstance(official, OfficialApiPublishingAdapter)
        self.assertIsInstance(browser, BrowserAutomationAdapter)

    def test_official_api_placeholder_fails_safe_without_network_call(self):
        outcome = OfficialApiPublishingAdapter().publish(
            self._job(mode=PublishingMode.OFFICIAL_API.value)
        )

        self.assertEqual(outcome.kind, PublishOutcomeKind.FAILED)
        self.assertEqual(outcome.error_code, "OFFICIAL_API_NOT_CONFIGURED")

    def test_browser_adapter_maps_youtube_payload_without_launching_browser(self):
        calls = []

        def fake_youtube(*args, **kwargs):
            calls.append((args, kwargs))

        adapter = BrowserAutomationAdapter(runners={"youtube": fake_youtube})
        outcome = adapter.publish(self._job())

        self.assertEqual(outcome.kind, PublishOutcomeKind.PUBLISHED)
        self.assertEqual(len(calls), 1)
        args, kwargs = calls[0]
        self.assertEqual(args[0], "uploads/demo.mp4")
        self.assertEqual(args[1], "Title")
        self.assertEqual(args[2], "Description")
        self.assertIsNone(kwargs["schedule_time"])
        self.assertTrue(kwargs["click_publish"])
        self.assertEqual(
            outcome.verification_data["verification_level"],
            "injected_runner_completion",
        )
        self.assertEqual(outcome.verification_data["runner_kind"], "injected")

    def test_browser_error_classifier_separates_intervention_auth_and_retry(self):
        captcha = classify_browser_error(RuntimeError("CAPTCHA checkpoint detected"))
        auth = classify_browser_error(RuntimeError("Login session expired"))
        retry = classify_browser_error(RuntimeError("Network timeout"))
        failed = classify_browser_error(RuntimeError("selector contract invalid"))

        self.assertEqual(captcha.kind, PublishOutcomeKind.USER_ACTION_REQUIRED)
        self.assertEqual(auth.kind, PublishOutcomeKind.AUTH_REQUIRED)
        self.assertEqual(retry.kind, PublishOutcomeKind.RETRY)
        self.assertEqual(failed.kind, PublishOutcomeKind.FAILED)
        self.assertEqual(failed.error_code, "BROWSER_SELECTOR_ERROR")
        self.assertEqual(
            failed.evidence["failure_category"],
            "SELECTOR_OR_UI_CONTRACT",
        )


if __name__ == "__main__":
    unittest.main()
