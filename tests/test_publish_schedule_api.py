import unittest
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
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
    MediaAsset,
    PlatformAccount,
    Product,
    Schedule,
    ScheduleTarget,
    User,
)
from core.db.session import get_db
from core.domain_states import ContentStatus, PublishingMode
from core.publishing.schedule_router import router as schedule_router


class PublishScheduleApiTests(unittest.TestCase):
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
                "admin@example.com",
                "admin-password-123",
                "Admin",
            )
            publisher = create_user(
                db,
                "publisher@example.com",
                "publisher-password-123",
                "PUBLISHER",
                "Publisher",
            )
            create_user(
                db,
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

            product = Product(name="API schedule product", created_by=publisher)
            media = MediaAsset(
                product=product,
                kind="video",
                file_path="uploads/api-demo.mp4",
                mime_type="video/mp4",
                sha256="b" * 64,
            )
            content = ContentItem(
                product=product,
                title="Approved API content",
                status=ContentStatus.APPROVED.value,
                approved_at=datetime.now(timezone.utc),
                approved_by_user_id=publisher.id,
            )
            version = ContentVersion(
                content_item=content,
                version_number=1,
                body={
                    "youtube": {
                        "title": "API title",
                        "description": "API description",
                    }
                },
                is_current=True,
            )
            account = PlatformAccount(
                user=publisher,
                platform="youtube",
                external_account_id="api-channel",
                display_name="API YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="browser_profile",
                status="ACTIVE",
            )
            foreign_account = PlatformAccount(
                user=admin,
                platform="youtube",
                external_account_id="admin-channel",
                display_name="Admin YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="browser_profile",
                status="ACTIVE",
            )
            db.add_all([media, version, account, foreign_account])
            db.flush()
            foreign_schedule = Schedule(
                content_item=content,
                scheduled_for=datetime.now(timezone.utc) + timedelta(minutes=30),
                timezone="Asia/Ho_Chi_Minh",
                status="SCHEDULED",
                created_by_user_id=admin.id,
            )
            db.add(foreign_schedule)
            db.flush()
            db.add(
                ScheduleTarget(
                    schedule_id=foreign_schedule.id,
                    platform_account_id=foreign_account.id,
                    max_attempts=3,
                    target_options={},
                )
            )
            db.commit()
            self.content_id = str(content.id)
            self.account_id = str(account.id)
            self.foreign_account_id = str(foreign_account.id)
            self.foreign_schedule_id = str(foreign_schedule.id)

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="publish-schedule-api-test-secret",
            session_cookie="publish_schedule_api_test",
            same_site="strict",
        )
        app.include_router(auth_router)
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

    def _schedule_body(self):
        scheduled_for = (
            datetime.now(timezone.utc) + timedelta(minutes=10)
        ).isoformat()
        return {
            "content_item_id": self.content_id,
            "scheduled_for": scheduled_for,
            "timezone": "Asia/Ho_Chi_Minh",
            "targets": [
                {
                    "platform_account_id": self.account_id,
                    "max_attempts": 4,
                    "target_options": {
                        "browser_profile": "browser_profile",
                    },
                }
            ],
        }

    def test_publisher_can_create_read_and_dispatch_schedule(self):
        login = self.login(
            "publisher@example.com",
            "publisher-password-123",
        )
        self.assertEqual(login.status_code, 200, login.text)

        created = self.client.post(
            "/api/publish-schedules",
            json=self._schedule_body(),
        )
        self.assertEqual(created.status_code, 201, created.text)
        payload = created.json()["schedule"]
        schedule_id = payload["id"]
        self.assertEqual(payload["status"], "SCHEDULED")
        self.assertEqual(len(payload["targets"]), 1)
        self.assertEqual(payload["targets"][0]["platform_account_id"], self.account_id)
        self.assertEqual(payload["targets"][0]["max_attempts"], 4)

        listed = self.client.get("/api/publish-schedules")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(
            [item["id"] for item in listed.json()["items"]],
            [schedule_id],
        )

        detail = self.client.get(
            "/api/publish-schedules/{}".format(schedule_id)
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["schedule"]["id"], schedule_id)

        # Still in the future, so manual dispatch must remain a no-op.
        dispatch = self.client.post("/api/publish-schedules/dispatch-due")
        self.assertEqual(dispatch.status_code, 200, dispatch.text)
        self.assertEqual(dispatch.json()["due_count"], 0)

    def test_viewer_can_read_but_cannot_create_or_dispatch(self):
        self.assertEqual(
            self.login(
                "viewer@example.com",
                "viewer-password-123",
            ).status_code,
            200,
        )

        self.assertEqual(
            self.client.get("/api/publish-schedules").status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/publish-schedules",
                json=self._schedule_body(),
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/publish-schedules/dispatch-due").status_code,
            403,
        )

    def test_unauthenticated_publish_schedule_api_is_rejected(self):
        self.assertEqual(
            self.client.get("/api/publish-schedules").status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/publish-schedules",
                json=self._schedule_body(),
            ).status_code,
            401,
        )

    def test_api_rejects_unapproved_content(self):
        with self.SessionLocal() as db:
            content = db.get(ContentItem, uuid.UUID(self.content_id))
            content.status = ContentStatus.NEEDS_REVIEW.value
            db.commit()

        self.assertEqual(
            self.login(
                "publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        response = self.client.post(
            "/api/publish-schedules",
            json=self._schedule_body(),
        )
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn("approved", response.json()["detail"].lower())

    def test_publisher_cannot_schedule_to_another_users_platform_account(self):
        self.assertEqual(
            self.login(
                "publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        body = self._schedule_body()
        body["targets"][0]["platform_account_id"] = self.foreign_account_id
        response = self.client.post(
            "/api/publish-schedules",
            json=body,
        )
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn("does not belong", response.json()["detail"].lower())

    def test_publisher_cannot_list_or_read_admin_owned_schedule(self):
        self.assertEqual(
            self.login(
                "publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/publish-schedules")
        self.assertEqual(listed.status_code, 200, listed.text)
        ids = {item["id"] for item in listed.json()["items"]}
        self.assertNotIn(self.foreign_schedule_id, ids)

        detail = self.client.get(
            "/api/publish-schedules/{}".format(self.foreign_schedule_id)
        )
        self.assertEqual(detail.status_code, 403, detail.text)

    def test_admin_can_read_all_schedule_owners(self):
        self.assertEqual(
            self.login(
                "admin@example.com",
                "admin-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/publish-schedules")
        self.assertEqual(listed.status_code, 200, listed.text)
        ids = {item["id"] for item in listed.json()["items"]}
        self.assertIn(self.foreign_schedule_id, ids)

    def test_publisher_runtime_status_is_redacted_and_runtime_tick_is_admin_only(self):
        self.assertEqual(
            self.login(
                "publisher@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        status = self.client.get("/api/publishing-runtime")
        self.assertEqual(status.status_code, 200, status.text)
        payload = status.json()
        self.assertIn("running", payload)
        self.assertIn("execution_enabled", payload)
        self.assertNotIn("worker_id", payload)
        self.assertNotIn("last_result", payload)
        self.assertNotIn("last_error", payload)

        tick = self.client.post(
            "/api/publishing-runtime/tick",
            json={"execute_tasks": False},
        )
        self.assertEqual(tick.status_code, 403, tick.text)
        self.assertIn("administrators", tick.json()["detail"].lower())

    def test_admin_can_schedule_to_another_users_platform_account(self):
        self.assertEqual(
            self.login(
                "admin@example.com",
                "admin-password-123",
            ).status_code,
            200,
        )
        response = self.client.post(
            "/api/publish-schedules",
            json=self._schedule_body(),
        )
        self.assertEqual(response.status_code, 201, response.text)


if __name__ == "__main__":
    unittest.main()
