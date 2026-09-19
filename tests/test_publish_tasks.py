import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from core.db.base import Base
from core.db.models import (
    ActivityLog,
    ContentItem,
    ContentVersion,
    PlatformAccount,
    Product,
    PublishAttempt,
    PublishResult,
    PublishTask,
    Role,
    User,
)
from core.domain_states import ContentStatus, PublishTaskStatus, PublishingMode
from core.publishing.service import (
    claim_next_task,
    create_publish_task,
    mark_auth_required,
    mark_published,
    mark_retryable_failure,
    recover_stale_processing_tasks,
    resume_waiting_task,
)


class PublishTaskServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)

        role = Role(name="publisher")
        self.user = User(
            email="publisher@example.test",
            password_hash="hash",
            role=role,
        )
        self.product = Product(name="Demo video", created_by=self.user)
        self.content = ContentItem(
            product=self.product,
            title="Approved video",
            status=ContentStatus.APPROVED.value,
            approved_by_user_id=None,
            approved_at=datetime.now(timezone.utc),
        )
        self.version = ContentVersion(
            content_item=self.content,
            version_number=1,
            body={"youtube": {"title": "Demo", "description": "Caption"}},
            is_current=True,
        )
        self.account = PlatformAccount(
            user=self.user,
            platform="youtube",
            external_account_id="channel-1",
            publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            status="ACTIVE",
        )
        self.db.add_all([self.version, self.account])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_task(self, max_attempts=3):
        return create_publish_task(
            self.db,
            self.user.id,
            self.content,
            self.account,
            max_attempts=max_attempts,
        )

    def test_create_is_idempotent_and_snapshots_current_content(self):
        first = self._create_task()
        second = self._create_task()

        tasks = list(self.db.scalars(select(PublishTask)).all())
        self.assertEqual(len(tasks), 1)
        self.assertEqual(first.id, second.id)
        self.assertTrue(first.idempotency_key.startswith("publish:"))
        self.assertEqual(first.payload["content_version_id"], str(self.version.id))
        self.assertEqual(first.payload["content_version_number"], 1)
        self.assertEqual(first.payload["content"]["youtube"]["title"], "Demo")
        self.assertEqual(first.payload["platform"], "youtube")
        self.assertEqual(first.status, PublishTaskStatus.PENDING.value)

    def test_claim_retry_and_second_claim_create_attempt_history(self):
        task = self._create_task()
        claimed = claim_next_task(self.db, "worker-a")

        self.assertEqual(claimed.id, task.id)
        self.assertEqual(claimed.status, PublishTaskStatus.PROCESSING.value)
        self.assertEqual(claimed.attempt_count, 1)
        self.assertEqual(claimed.locked_by, "worker-a")
        self.assertEqual(len(claimed.attempts), 1)
        self.assertEqual(claimed.attempts[0].attempt_number, 1)

        retried = mark_retryable_failure(
            self.db,
            self.user.id,
            claimed,
            "TIMEOUT",
            "Temporary timeout",
            {"step": "upload"},
            base_delay_seconds=1,
        )
        self.assertEqual(retried.status, PublishTaskStatus.RETRYING.value)
        self.assertIsNotNone(retried.next_attempt_at)
        self.assertIsNone(retried.locked_by)
        self.assertEqual(retried.attempts[0].status, PublishTaskStatus.RETRYING.value)

        # Make it immediately due instead of sleeping in the unit test.
        task_row = self.db.get(PublishTask, task.id)
        task_row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.db.commit()

        claimed_again = claim_next_task(self.db, "worker-b")
        self.assertEqual(claimed_again.status, PublishTaskStatus.PROCESSING.value)
        self.assertEqual(claimed_again.attempt_count, 2)
        self.assertEqual(claimed_again.locked_by, "worker-b")
        self.assertEqual([a.attempt_number for a in claimed_again.attempts], [1, 2])

    def test_retry_turns_into_failed_after_max_attempts(self):
        task = self._create_task(max_attempts=1)
        claimed = claim_next_task(self.db, "worker-a")

        failed = mark_retryable_failure(
            self.db,
            self.user.id,
            claimed,
            "NETWORK",
            "Network still unavailable",
        )
        self.assertEqual(failed.status, PublishTaskStatus.FAILED.value)
        self.assertEqual(failed.attempt_count, 1)
        self.assertEqual(failed.attempts[0].status, PublishTaskStatus.FAILED.value)

    def test_auth_required_pauses_until_user_resumes(self):
        self._create_task()
        claimed = claim_next_task(self.db, "worker-a")

        waiting = mark_auth_required(
            self.db,
            self.user.id,
            claimed,
            "Login session expired.",
            {"platform": "youtube"},
        )
        self.assertEqual(waiting.status, PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertIsNone(waiting.locked_by)

        resumed = resume_waiting_task(self.db, self.user.id, waiting)
        self.assertEqual(resumed.status, PublishTaskStatus.RETRYING.value)
        self.assertIsNotNone(resumed.next_attempt_at)

    def test_recover_stale_processing_task_after_worker_interruption(self):
        task = self._create_task()
        claimed = claim_next_task(self.db, "worker-dead")

        stale_time = datetime.now(timezone.utc) - timedelta(minutes=10)
        row = self.db.get(PublishTask, claimed.id)
        row.locked_at = stale_time
        self.db.commit()

        result = recover_stale_processing_tasks(
            self.db,
            stale_after_seconds=300,
            now=datetime.now(timezone.utc),
        )
        recovered = self.db.get(PublishTask, task.id)
        attempts = list(
            self.db.scalars(
                select(PublishAttempt).where(PublishAttempt.task_id == task.id)
            ).all()
        )

        self.assertEqual(result, {"recovered": 1, "failed": 0, "total": 1})
        self.assertEqual(recovered.status, PublishTaskStatus.RETRYING.value)
        self.assertIsNone(recovered.locked_by)
        self.assertEqual(attempts[0].error_code, "WORKER_INTERRUPTED")
        self.assertEqual(attempts[0].status, PublishTaskStatus.RETRYING.value)

    def test_published_task_persists_result_and_marks_content_published(self):
        task = self._create_task()
        claimed = claim_next_task(self.db, "worker-a")

        published = mark_published(
            self.db,
            self.user.id,
            claimed,
            external_post_id="yt-123",
            external_url="https://example.test/post/yt-123",
            verification_data={"verified": True},
        )

        result = self.db.scalar(
            select(PublishResult).where(PublishResult.task_id == task.id)
        )
        content = self.db.get(ContentItem, self.content.id)

        self.assertEqual(published.status, PublishTaskStatus.PUBLISHED.value)
        self.assertIsNotNone(result)
        self.assertEqual(result.external_post_id, "yt-123")
        self.assertIsNotNone(result.published_at)
        self.assertEqual(content.status, ContentStatus.PUBLISHED.value)

    def test_create_requires_approved_content(self):
        self.content.status = ContentStatus.NEEDS_REVIEW.value
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "approved"):
            self._create_task()

    def test_activity_log_records_task_lifecycle(self):
        self._create_task()
        claimed = claim_next_task(self.db, "worker-a")
        mark_retryable_failure(
            self.db,
            self.user.id,
            claimed,
            "TIMEOUT",
            "Temporary timeout",
            base_delay_seconds=1,
        )
        actions = list(self.db.scalars(select(ActivityLog.action)).all())
        self.assertIn("publish.task.create", actions)
        self.assertIn("publish.task.retry", actions)


if __name__ == "__main__":
    unittest.main()
