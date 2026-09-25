import unittest
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import create_user, seed_rbac
from core.config import Config
from core.db.base import Base
from core.db.models import (
    ContentItem,
    ContentVersion,
    MediaAsset,
    PlatformAccount,
    Product,
)
from core.db.session import get_db
from core.domain_states import (
    ContentStatus,
    PlatformAccountStatus,
    PublishingMode,
    PublishTaskStatus,
)
from core.publishing.account_router import router as account_router
from core.publishing.browser_adapter import BrowserAutomationAdapter
from core.publishing.gateway import AssistedPublishingAdapter, PublishingGateway
from core.publishing.router import router as publishing_router
from core.publishing.service import create_publish_task
from core.publishing.worker import PublishWorker


class PublishingInterventionWorkflowTests(unittest.TestCase):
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
            publisher = create_user(
                db,
                "publisher-intervention@example.com",
                "publisher-password-123",
                "PUBLISHER",
                "Publisher",
            )
            product = Product(name="Intervention product", created_by=publisher)
            media = MediaAsset(
                product=product,
                kind="video",
                file_path="uploads/intervention.mp4",
                mime_type="video/mp4",
                sha256="b" * 64,
            )
            content = ContentItem(
                product=product,
                title="Approved intervention content",
                status=ContentStatus.APPROVED.value,
                approved_at=datetime.now(timezone.utc),
                approved_by_user_id=publisher.id,
            )
            version = ContentVersion(
                content_item=content,
                version_number=1,
                body={
                    "youtube": {
                        "title": "Controlled intervention",
                        "description": "Controlled intervention description",
                    }
                },
                is_current=True,
            )
            account = PlatformAccount(
                user=publisher,
                platform="youtube",
                external_account_id="intervention-channel",
                display_name="Intervention YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="controlled_profile",
                status=PlatformAccountStatus.ACTIVE.value,
            )
            db.add_all([media, version, account])
            db.commit()

            self.publisher_id = publisher.id
            self.content_id = content.id
            self.account_id = account.id

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="publishing-intervention-test-secret",
            session_cookie="publishing_intervention_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(account_router)
        app.include_router(publishing_router)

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

    def login(self):
        return self.client.post(
            "/api/auth/login",
            json={
                "email": "publisher-intervention@example.com",
                "password": "publisher-password-123",
            },
        )

    def _create_task(self, mode):
        with self.SessionLocal() as db:
            content = db.get(ContentItem, self.content_id)
            account = db.get(PlatformAccount, self.account_id)
            account.publishing_mode = mode
            account.status = PlatformAccountStatus.ACTIVE.value
            account.health_reason = None
            account.health_details = {}
            account.consecutive_failures = 0
            account.blocked_at = None
            db.commit()
            task = create_publish_task(
                db,
                self.publisher_id,
                content,
                account,
                max_attempts=3,
            )
            return task.id

    def test_captcha_attention_evidence_and_account_resume_are_persistent_and_safe(self):
        task_id = self._create_task(PublishingMode.BROWSER_AUTOMATION.value)
        calls = []

        def controlled_youtube(*args, **kwargs):
            calls.append((args, kwargs))
            raise RuntimeError("CAPTCHA checkpoint detected")

        adapter = BrowserAutomationAdapter(
            runners={"youtube": controlled_youtube},
            runner_kind="controlled_stub",
            verification_level="controlled_stub_completion",
        )
        gateway = PublishingGateway()
        gateway.register(PublishingMode.BROWSER_AUTOMATION.value, adapter)
        worker = PublishWorker(
            self.SessionLocal,
            gateway,
            worker_id="controlled-intervention-worker",
        )

        result = worker.run_once()
        self.assertEqual(result["status"], PublishTaskStatus.USER_ACTION_REQUIRED.value)
        self.assertEqual(len(calls), 1)

        self.assertEqual(self.login().status_code, 200)
        listed = self.client.get("/api/publish-tasks")
        self.assertEqual(listed.status_code, 200, listed.text)
        task = next(
            item for item in listed.json()["items"]
            if item["id"] == str(task_id)
        )
        self.assertEqual(
            task["platform_account_status"],
            PlatformAccountStatus.USER_ACTION_REQUIRED.value,
        )
        self.assertEqual(task["latest_attempt"]["error_code"], "USER_ACTION_REQUIRED")
        self.assertEqual(
            task["latest_attempt"]["evidence"]["failure_category"],
            "USER_INTERVENTION",
        )
        self.assertEqual(
            task["latest_attempt"]["evidence"]["runner_kind"],
            "controlled_stub",
        )

        resumed = self.client.post(
            "/api/platform-accounts/{}/resume".format(self.account_id),
            json={
                "note": "controlled user intervention completed",
                "details": {"source": "controlled-test"},
            },
        )
        self.assertEqual(resumed.status_code, 200, resumed.text)
        body = resumed.json()
        self.assertEqual(
            body["account"]["status"],
            PlatformAccountStatus.ACTIVE.value,
        )
        self.assertIn(str(task_id), body["resumed_task_ids"])

        refreshed = self.client.get("/api/publish-tasks/{}".format(task_id))
        self.assertEqual(refreshed.status_code, 200, refreshed.text)
        task = refreshed.json()["task"]
        self.assertEqual(task["status"], PublishTaskStatus.RETRYING.value)
        self.assertEqual(
            task["platform_account_status"],
            PlatformAccountStatus.ACTIVE.value,
        )
        self.assertIsNotNone(task["next_attempt_at"])

        # The recovery API only changes durable state. No second worker run occurs.
        self.assertEqual(len(calls), 1)

    def test_assisted_waiting_task_can_resume_individually_while_account_stays_active(self):
        task_id = self._create_task(PublishingMode.ASSISTED.value)
        gateway = PublishingGateway()
        gateway.register(
            PublishingMode.ASSISTED.value,
            AssistedPublishingAdapter(),
        )
        worker = PublishWorker(
            self.SessionLocal,
            gateway,
            worker_id="controlled-assisted-worker",
        )

        result = worker.run_once()
        self.assertEqual(result["status"], PublishTaskStatus.USER_ACTION_REQUIRED.value)

        with self.SessionLocal() as db:
            account = db.get(PlatformAccount, self.account_id)
            self.assertEqual(account.status, PlatformAccountStatus.ACTIVE.value)

        self.assertEqual(self.login().status_code, 200)
        waiting = self.client.get("/api/publish-tasks/{}".format(task_id))
        self.assertEqual(waiting.status_code, 200, waiting.text)
        waiting_task = waiting.json()["task"]
        self.assertEqual(
            waiting_task["platform_account_status"],
            PlatformAccountStatus.ACTIVE.value,
        )
        self.assertEqual(
            waiting_task["status"],
            PublishTaskStatus.USER_ACTION_REQUIRED.value,
        )

        resumed = self.client.post("/api/publish-tasks/{}/resume".format(task_id))
        self.assertEqual(resumed.status_code, 200, resumed.text)
        task = resumed.json()["task"]
        self.assertEqual(task["status"], PublishTaskStatus.RETRYING.value)
        self.assertEqual(
            task["platform_account_status"],
            PlatformAccountStatus.ACTIVE.value,
        )
        self.assertIsNotNone(task["next_attempt_at"])


if __name__ == "__main__":
    unittest.main()
