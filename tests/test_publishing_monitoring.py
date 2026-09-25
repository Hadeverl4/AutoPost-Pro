import unittest
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.config import Config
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
from core.db.session import get_db
from core.domain_states import ContentStatus, PublishingMode
from core.publishing.router import router as publishing_router
from core.publishing.schedule_router import router as schedule_router
from core.publishing.monitoring import _attempt_failure_category_scope


class PublishingMonitoringApiTests(unittest.TestCase):
    def setUp(self):
        self.previous_auth_enforce = Config.AUTH_ENFORCE
        Config.AUTH_ENFORCE = True
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )

        with self.SessionLocal() as db:
            seed_rbac(db)
            admin = bootstrap_admin(
                db,
                "monitor-admin@example.com",
                "admin-password-123",
                "Monitor Admin",
            )
            publisher = create_user(
                db,
                "monitor-publisher@example.com",
                "publisher-password-123",
                "PUBLISHER",
                "Monitor Publisher",
            )

            product = Product(name="Monitoring product", created_by=publisher)
            content = ContentItem(
                product=product,
                title="Monitoring content",
                status=ContentStatus.APPROVED.value,
                approved_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
                approved_by_user_id=publisher.id,
            )
            version = ContentVersion(
                content_item=content,
                version_number=1,
                body={"youtube": {"title": "Monitor", "description": "Monitor"}},
                is_current=True,
            )
            owner_youtube = PlatformAccount(
                user=publisher,
                platform="youtube",
                external_account_id="monitor-youtube",
                display_name="Monitor YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="monitor_profile",
                status="ACTIVE",
            )
            owner_tiktok = PlatformAccount(
                user=publisher,
                platform="tiktok",
                external_account_id="monitor-tiktok",
                display_name="Monitor TikTok",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="monitor_profile",
                status="AUTH_REQUIRED",
                health_reason="controlled auth evidence",
            )
            foreign_youtube = PlatformAccount(
                user=admin,
                platform="youtube",
                external_account_id="foreign-youtube",
                display_name="Foreign YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="foreign_profile",
                status="ACTIVE",
            )
            db.add_all([version, owner_youtube, owner_tiktok, foreign_youtube])
            db.flush()

            tasks = [
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=owner_youtube.id,
                    status="PUBLISHED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="monitor-owner-published",
                    payload={},
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=owner_youtube.id,
                    status="FAILED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="monitor-owner-selector-failed",
                    payload={},
                    last_error="selector contract changed",
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=owner_tiktok.id,
                    status="RETRYING",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="monitor-owner-retrying",
                    payload={},
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=owner_tiktok.id,
                    status="USER_ACTION_REQUIRED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="monitor-owner-intervention",
                    payload={},
                    last_error="CAPTCHA checkpoint detected",
                ),
                PublishTask(
                    content_item_id=content.id,
                    platform_account_id=foreign_youtube.id,
                    status="PUBLISHED",
                    attempt_count=1,
                    max_attempts=3,
                    idempotency_key="monitor-foreign-published",
                    payload={},
                ),
            ]
            db.add_all(tasks)
            db.flush()
            now = datetime(2026, 9, 10, 12, 0, tzinfo=timezone.utc)
            db.add_all(
                [
                    PublishAttempt(
                        task_id=tasks[0].id,
                        attempt_number=1,
                        status="PUBLISHED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=now,
                        finished_at=now,
                        evidence={"verification_level": "controlled_fixture"},
                    ),
                    PublishAttempt(
                        task_id=tasks[1].id,
                        attempt_number=1,
                        status="FAILED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=now,
                        finished_at=now,
                        error_code="BROWSER_SELECTOR_ERROR",
                        error_message="selector contract changed",
                        evidence={"failure_category": "SELECTOR_OR_UI_CONTRACT"},
                    ),
                    PublishAttempt(
                        task_id=tasks[2].id,
                        attempt_number=1,
                        status="RETRYING",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=now,
                        finished_at=now,
                        error_code="BROWSER_TEMPORARY",
                        error_message="controlled timeout",
                        evidence={"failure_category": "TRANSIENT"},
                    ),
                    PublishAttempt(
                        task_id=tasks[3].id,
                        attempt_number=1,
                        status="USER_ACTION_REQUIRED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=now,
                        finished_at=now,
                        error_code="USER_ACTION_REQUIRED",
                        error_message="CAPTCHA checkpoint detected",
                        evidence={"failure_category": "USER_INTERVENTION"},
                    ),
                    PublishAttempt(
                        task_id=tasks[4].id,
                        attempt_number=1,
                        status="PUBLISHED",
                        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                        started_at=now,
                        finished_at=now,
                        evidence={"verification_level": "foreign_fixture"},
                    ),
                ]
            )

            schedules = [
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=datetime(2026, 9, 5, 8, 0, tzinfo=timezone.utc),
                    timezone="Asia/Ho_Chi_Minh",
                    status="SCHEDULED",
                    created_by_user_id=publisher.id,
                ),
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=datetime(2026, 9, 18, 9, 0, tzinfo=timezone.utc),
                    timezone="Asia/Ho_Chi_Minh",
                    status="BLOCKED",
                    created_by_user_id=publisher.id,
                ),
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=datetime(2026, 10, 3, 10, 0, tzinfo=timezone.utc),
                    timezone="Asia/Ho_Chi_Minh",
                    status="COMPLETED",
                    created_by_user_id=publisher.id,
                ),
                Schedule(
                    content_item_id=content.id,
                    scheduled_for=datetime(2026, 9, 7, 11, 0, tzinfo=timezone.utc),
                    timezone="Asia/Ho_Chi_Minh",
                    status="SCHEDULED",
                    created_by_user_id=admin.id,
                ),
            ]
            db.add_all(schedules)
            db.flush()
            db.add_all(
                [
                    ScheduleTarget(
                        schedule_id=schedules[0].id,
                        platform_account_id=owner_youtube.id,
                        max_attempts=3,
                        target_options={},
                    ),
                    ScheduleTarget(
                        schedule_id=schedules[1].id,
                        platform_account_id=owner_tiktok.id,
                        max_attempts=3,
                        target_options={},
                    ),
                    ScheduleTarget(
                        schedule_id=schedules[2].id,
                        platform_account_id=owner_youtube.id,
                        max_attempts=3,
                        target_options={},
                    ),
                    ScheduleTarget(
                        schedule_id=schedules[3].id,
                        platform_account_id=foreign_youtube.id,
                        max_attempts=3,
                        target_options={},
                    ),
                ]
            )
            db.commit()

            self.owner_selector_failed_id = str(tasks[1].id)
            self.owner_retrying_id = str(tasks[2].id)
            self.owner_september_youtube_schedule_id = str(schedules[0].id)
            self.owner_blocked_tiktok_schedule_id = str(schedules[1].id)
            self.foreign_schedule_id = str(schedules[3].id)

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="publishing-monitoring-test-secret",
            session_cookie="publishing_monitoring_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(publishing_router)
        app.include_router(schedule_router)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()
        Config.AUTH_ENFORCE = self.previous_auth_enforce

    def login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def test_monitoring_requires_authenticated_publish_read(self):
        response = self.client.get("/api/publishing-monitoring")
        self.assertEqual(response.status_code, 401, response.text)

    def test_monitoring_snapshot_is_owner_scoped_and_uses_persisted_attempt_evidence(self):
        self.assertEqual(
            self.login(
                "monitor-publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        response = self.client.get("/api/publishing-monitoring")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()

        self.assertEqual(payload["accounts"]["total"], 2)
        self.assertEqual(payload["accounts"]["unhealthy_count"], 1)
        self.assertEqual(payload["schedules"]["total"], 3)
        self.assertEqual(payload["tasks"]["total"], 4)
        self.assertEqual(payload["tasks"]["published_count"], 1)
        self.assertEqual(payload["tasks"]["failed_count"], 1)
        self.assertEqual(payload["tasks"]["terminal_count"], 2)
        self.assertEqual(payload["tasks"]["terminal_published_ratio"], 0.5)
        self.assertEqual(payload["tasks"]["intervention_count"], 1)
        self.assertEqual(payload["tasks"]["retrying_count"], 1)
        self.assertEqual(payload["attempts"]["total"], 4)
        self.assertEqual(payload["attempts"]["with_errors"], 3)
        self.assertEqual(
            payload["attempts"]["failure_category_counts"],
            {
                "SELECTOR_OR_UI_CONTRACT": 1,
                "TRANSIENT": 1,
                "USER_INTERVENTION": 1,
            },
        )
        self.assertEqual(
            payload["available_filters"]["platforms"],
            ["tiktok", "youtube"],
        )

    def test_task_filters_use_owner_platform_status_and_json_failure_category(self):
        self.assertEqual(
            self.login(
                "monitor-publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        selector = self.client.get(
            "/api/publish-tasks",
            params={
                "platform": "youtube",
                "status": "FAILED",
                "failure_category": "SELECTOR_OR_UI_CONTRACT",
            },
        )
        self.assertEqual(selector.status_code, 200, selector.text)
        self.assertEqual(
            [item["id"] for item in selector.json()["items"]],
            [self.owner_selector_failed_id],
        )

        transient = self.client.get(
            "/api/publish-tasks",
            params={
                "platform": "tiktok",
                "failure_category": "TRANSIENT",
            },
        )
        self.assertEqual(transient.status_code, 200, transient.text)
        self.assertEqual(
            [item["id"] for item in transient.json()["items"]],
            [self.owner_retrying_id],
        )

    def test_schedule_filters_apply_platform_status_and_calendar_range_with_owner_scope(self):
        self.assertEqual(
            self.login(
                "monitor-publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        september_youtube = self.client.get(
            "/api/publish-schedules",
            params={
                "platform": "youtube",
                "scheduled_from": "2026-09-01T00:00:00+00:00",
                "scheduled_to": "2026-10-01T00:00:00+00:00",
            },
        )
        self.assertEqual(september_youtube.status_code, 200, september_youtube.text)
        ids = [item["id"] for item in september_youtube.json()["items"]]
        self.assertEqual(ids, [self.owner_september_youtube_schedule_id])
        self.assertNotIn(self.foreign_schedule_id, ids)

        blocked_tiktok = self.client.get(
            "/api/publish-schedules",
            params={"platform": "tiktok", "status": "BLOCKED"},
        )
        self.assertEqual(blocked_tiktok.status_code, 200, blocked_tiktok.text)
        self.assertEqual(
            [item["id"] for item in blocked_tiktok.json()["items"]],
            [self.owner_blocked_tiktok_schedule_id],
        )

    def test_admin_monitoring_snapshot_can_cover_all_owners(self):
        self.assertEqual(
            self.login(
                "monitor-admin@example.com",
                "admin-password-123",
            ).status_code,
            200,
        )
        response = self.client.get("/api/publishing-monitoring")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["accounts"]["total"], 3)
        self.assertEqual(payload["schedules"]["total"], 4)
        self.assertEqual(payload["tasks"]["total"], 5)
        self.assertEqual(payload["attempts"]["total"], 5)

    def test_new_monitoring_json_and_relationship_filters_compile_for_postgresql(self):
        category_sql = str(
            _attempt_failure_category_scope(None).compile(
                dialect=postgresql.dialect(),
                compile_kwargs={"literal_binds": True},
            )
        )
        self.assertIn("publish_attempts", category_sql)
        self.assertIn("failure_category", category_sql)

        task_filter_sql = str(
            select(PublishTask.id)
            .where(
                PublishTask.attempts.any(
                    PublishAttempt.evidence["failure_category"].as_string()
                    == "TRANSIENT"
                )
            )
            .compile(
                dialect=postgresql.dialect(),
                compile_kwargs={"literal_binds": True},
            )
        )
        self.assertIn("publish_attempts", task_filter_sql)
        self.assertIn("failure_category", task_filter_sql)
        self.assertIn("TRANSIENT", task_filter_sql)

        schedule_filter_sql = str(
            select(Schedule.id)
            .where(
                Schedule.targets.any(
                    ScheduleTarget.platform_account.has(
                        PlatformAccount.platform == "youtube"
                    )
                )
            )
            .compile(
                dialect=postgresql.dialect(),
                compile_kwargs={"literal_binds": True},
            )
        )
        self.assertIn("schedule_targets", schedule_filter_sql)
        self.assertIn("platform_accounts", schedule_filter_sql)
        self.assertIn("youtube", schedule_filter_sql)


if __name__ == "__main__":
    unittest.main()
