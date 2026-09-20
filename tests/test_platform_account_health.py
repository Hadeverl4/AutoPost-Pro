import unittest
import uuid
import os
import tempfile
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.db.base import Base
from core.db.models import (
    ContentItem,
    ContentVersion,
    PlatformAccount,
    Product,
    PublishTask,
    Role,
    User,
)
from core.domain_states import (
    ContentStatus,
    PlatformAccountStatus,
    PublishingMode,
    PublishTaskStatus,
)
from core.publishing.account_health import (
    probe_platform_account_local,
    resume_platform_account,
)
from core.publishing.gateway import (
    AssistedPublishingAdapter,
    PublishOutcome,
    PublishingGateway,
)
from core.publishing.scheduler import create_schedule, dispatch_due_schedules
from core.publishing.service import claim_next_task, create_publish_task
from core.publishing.worker import PublishWorker


class StaticOutcomeAdapter:
    def __init__(self, outcome):
        self.outcome = outcome

    def publish(self, _job):
        return self.outcome


class PlatformAccountHealthTests(unittest.TestCase):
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
            email="health@example.test",
            password_hash="hash",
            role=role,
        )
        self.product = Product(name="Health demo", created_by=self.user)
        self.account = PlatformAccount(
            user=self.user,
            platform="youtube",
            external_account_id="health-channel",
            display_name="Health YouTube",
            publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            session_ref="browser_profile",
        )
        self.db.add_all([self.product, self.account])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _content(self, suffix):
        content = ContentItem(
            product=self.product,
            title="Approved {}".format(suffix),
            status=ContentStatus.APPROVED.value,
            approved_at=datetime.now(timezone.utc),
        )
        version = ContentVersion(
            content_item=content,
            version_number=1,
            body={
                "youtube": {
                    "title": "Title {}".format(suffix),
                    "description": "Body {}".format(suffix),
                }
            },
            is_current=True,
        )
        self.db.add(version)
        self.db.commit()
        return content

    def _task(self, suffix):
        return create_publish_task(
            self.db,
            self.user.id,
            self._content(suffix),
            self.account,
        )

    def _worker(self, outcome, threshold=3):
        gateway = PublishingGateway()
        gateway.register(
            PublishingMode.BROWSER_AUTOMATION.value,
            StaticOutcomeAdapter(outcome),
        )
        return PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="health-worker",
            base_retry_delay_seconds=1,
            account_failure_threshold=threshold,
        )

    def test_auth_required_opens_account_circuit_and_pauses_sibling_tasks(self):
        first = self._task("one")
        second = self._task("two")
        worker = self._worker(
            PublishOutcome.auth_required("Login session expired")
        )

        result = worker.run_once()

        self.assertEqual(result["status"], PublishTaskStatus.AUTH_REQUIRED.value)
        self.db.expire_all()
        account = self.db.get(PlatformAccount, self.account.id)
        first_row = self.db.get(PublishTask, first.id)
        second_row = self.db.get(PublishTask, second.id)

        self.assertEqual(account.status, PlatformAccountStatus.AUTH_REQUIRED.value)
        self.assertEqual(first_row.status, PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertEqual(second_row.status, PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertIsNone(claim_next_task(self.db, "blocked-worker"))

        resumed = resume_platform_account(
            self.db,
            account,
            actor_id=self.user.id,
        )
        self.assertEqual(
            resumed["account"].status,
            PlatformAccountStatus.ACTIVE.value,
        )
        self.assertEqual(len(resumed["resumed_task_ids"]), 2)

        claimed = claim_next_task(self.db, "resumed-worker")
        self.assertIsNotNone(claimed)
        self.assertEqual(claimed.status, PublishTaskStatus.PROCESSING.value)

    def test_assisted_user_action_does_not_mark_account_unhealthy(self):
        self.account.publishing_mode = PublishingMode.ASSISTED.value
        self.db.commit()
        task = self._task("assisted")
        gateway = PublishingGateway()
        gateway.register(
            PublishingMode.ASSISTED.value,
            AssistedPublishingAdapter(),
        )
        worker = PublishWorker(
            self.SessionFactory,
            gateway,
            worker_id="assisted-worker",
        )

        result = worker.run_once()

        self.assertEqual(
            result["status"],
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )
        self.db.expire_all()
        account = self.db.get(PlatformAccount, self.account.id)
        task_row = self.db.get(PublishTask, task.id)
        self.assertEqual(account.status, PlatformAccountStatus.ACTIVE.value)
        self.assertEqual(account.consecutive_failures, 0)
        self.assertEqual(
            task_row.status,
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )

    def test_repeated_retryable_failures_open_blocked_circuit(self):
        first = self._task("retry-one")
        second = self._task("retry-two")
        worker = self._worker(
            PublishOutcome.retry("NETWORK", "temporary network outage"),
            threshold=2,
        )

        first_result = worker.run_once()
        self.assertEqual(
            first_result["status"],
            PublishTaskStatus.RETRYING.value,
        )

        second_result = worker.run_once()
        self.assertEqual(
            second_result["status"],
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )

        self.db.expire_all()
        account = self.db.get(PlatformAccount, self.account.id)
        first_row = self.db.get(PublishTask, first.id)
        second_row = self.db.get(PublishTask, second.id)

        self.assertEqual(account.status, PlatformAccountStatus.BLOCKED.value)
        self.assertEqual(account.consecutive_failures, 2)
        self.assertEqual(
            first_row.status,
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )
        self.assertEqual(
            second_row.status,
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )
        self.assertIsNone(claim_next_task(self.db, "blocked-worker"))

    def test_blocked_due_schedule_returns_to_scheduled_after_account_resume(self):
        content = self._content("scheduled")
        schedule = create_schedule(
            self.db,
            self.user.id,
            content,
            datetime.now(timezone.utc) - timedelta(minutes=1),
            [{"platform_account_id": self.account.id}],
        )
        self.account.status = PlatformAccountStatus.AUTH_REQUIRED.value
        self.account.health_reason = "Session expired before due time."
        self.db.commit()

        blocked = dispatch_due_schedules(
            self.db,
            now=datetime.now(timezone.utc),
        )

        self.assertEqual(blocked["blocked"], 1)
        self.assertEqual(blocked["dispatched"], 0)
        self.assertEqual(
            self.db.get(type(schedule), schedule.id).status,
            "BLOCKED",
        )

        resumed = resume_platform_account(
            self.db,
            self.account,
            actor_id=self.user.id,
        )
        self.assertEqual(resumed["resumed_schedules"], 1)
        self.assertEqual(
            self.db.get(type(schedule), schedule.id).status,
            "SCHEDULED",
        )

        dispatched = dispatch_due_schedules(
            self.db,
            now=datetime.now(timezone.utc),
        )
        self.assertEqual(dispatched["dispatched"], 1)
        tasks = list(
            self.db.scalars(
                select(PublishTask).where(PublishTask.schedule_id == schedule.id)
            ).all()
        )
        self.assertEqual(len(tasks), 1)

    def test_success_resets_transient_failure_counter_while_account_is_active(self):
        self.account.consecutive_failures = 2
        self.account.health_reason = "previous transient failure"
        self.db.commit()
        self._task("success")
        worker = self._worker(PublishOutcome.published())

        result = worker.run_once()

        self.assertEqual(result["status"], PublishTaskStatus.PUBLISHED.value)
        self.db.expire_all()
        account = self.db.get(PlatformAccount, self.account.id)
        self.assertEqual(account.status, PlatformAccountStatus.ACTIVE.value)
        self.assertEqual(account.consecutive_failures, 0)
        self.assertIsNone(account.health_reason)

    def test_local_probe_is_side_effect_free_and_does_not_claim_login_verification(self):
        self.account.publishing_mode = PublishingMode.ASSISTED.value
        assisted = probe_platform_account_local(self.account)
        self.assertEqual(assisted["readiness"], "READY_FOR_ASSISTED")
        self.assertTrue(assisted["side_effect_free"])
        self.assertFalse(assisted["browser_opened"])
        self.assertFalse(assisted["network_accessed"])
        self.assertFalse(assisted["login_verified"])

        self.account.publishing_mode = PublishingMode.OFFICIAL_API.value
        self.account.credential_ref = None
        official = probe_platform_account_local(self.account)
        self.assertEqual(official["readiness"], "OFFICIAL_API_NOT_CONFIGURED")
        self.assertFalse(official["login_verified"])

    def test_browser_local_probe_only_checks_sanitized_profile_presence(self):
        self.account.publishing_mode = PublishingMode.BROWSER_AUTOMATION.value
        self.account.session_ref = "..\\unsafe\\qa-profile"
        with tempfile.TemporaryDirectory() as temp_root:
            profile_dir = os.path.join(temp_root, "qa-profile")
            os.makedirs(os.path.join(profile_dir, "Default"))
            with patch("core.publishing.account_health.PROJECT_ROOT", temp_root):
                probe = probe_platform_account_local(self.account)

        self.assertEqual(probe["profile_name"], "qa-profile")
        self.assertTrue(probe["profile_directory_present"])
        self.assertEqual(probe["readiness"], "PROFILE_PRESENT_UNVERIFIED")
        self.assertIn("Default", probe["profile_markers_present"])
        self.assertFalse(probe["browser_opened"])
        self.assertFalse(probe["network_accessed"])
        self.assertFalse(probe["login_verified"])


if __name__ == "__main__":
    unittest.main()
