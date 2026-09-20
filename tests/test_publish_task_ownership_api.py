import unittest
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.config import Config
from core.db.base import Base
from core.db.models import ContentItem, ContentVersion, PlatformAccount, Product
from core.db.session import get_db
from core.domain_states import ContentStatus, PublishingMode
from core.publishing.router import router as publishing_router
from core.publishing.service import create_publish_task


class PublishTaskOwnershipApiTests(unittest.TestCase):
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
                "admin-task@example.com",
                "admin-password-123",
                "Admin",
            )
            publisher = create_user(
                db,
                "publisher-task@example.com",
                "publisher-password-123",
                "PUBLISHER",
                "Publisher",
            )
            create_user(
                db,
                "viewer-task@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

            publisher_product = Product(name="Publisher task product", created_by=publisher)
            publisher_content = ContentItem(
                product=publisher_product,
                title="Publisher approved content",
                status=ContentStatus.APPROVED.value,
                approved_at=datetime.now(timezone.utc),
                approved_by_user_id=publisher.id,
            )
            publisher_version = ContentVersion(
                content_item=publisher_content,
                version_number=1,
                body={"youtube": {"title": "Publisher", "description": "Owned content"}},
                is_current=True,
            )
            publisher_account = PlatformAccount(
                user=publisher,
                platform="youtube",
                external_account_id="publisher-task-channel",
                display_name="Publisher YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="browser_profile",
                status="ACTIVE",
            )

            admin_product = Product(name="Admin task product", created_by=admin)
            admin_content = ContentItem(
                product=admin_product,
                title="Admin approved content",
                status=ContentStatus.APPROVED.value,
                approved_at=datetime.now(timezone.utc),
                approved_by_user_id=admin.id,
            )
            admin_version = ContentVersion(
                content_item=admin_content,
                version_number=1,
                body={"youtube": {"title": "Admin", "description": "Foreign content"}},
                is_current=True,
            )
            admin_account = PlatformAccount(
                user=admin,
                platform="youtube",
                external_account_id="admin-task-channel",
                display_name="Admin YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
                session_ref="browser_profile",
                status="ACTIVE",
            )
            db.add_all(
                [
                    publisher_version,
                    publisher_account,
                    admin_version,
                    admin_account,
                ]
            )
            db.commit()

            own_task = create_publish_task(
                db,
                publisher.id,
                publisher_content,
                publisher_account,
            )
            foreign_task = create_publish_task(
                db,
                admin.id,
                admin_content,
                admin_account,
            )

            self.publisher_content_id = str(publisher_content.id)
            self.admin_content_id = str(admin_content.id)
            self.publisher_account_id = str(publisher_account.id)
            self.admin_account_id = str(admin_account.id)
            self.own_task_id = str(own_task.id)
            self.foreign_task_id = str(foreign_task.id)

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="publish-task-ownership-api-secret",
            session_cookie="publish_task_ownership_api",
            same_site="strict",
        )
        app.include_router(auth_router)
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

    def login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def test_publisher_lists_and_claims_only_own_task(self):
        self.assertEqual(
            self.login(
                "publisher-task@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/publish-tasks")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(
            {item["id"] for item in listed.json()["items"]},
            {self.own_task_id},
        )

        claimed = self.client.post(
            "/api/publish-tasks/claim",
            json={"worker_id": "publisher-ui-worker"},
        )
        self.assertEqual(claimed.status_code, 200, claimed.text)
        self.assertEqual(claimed.json()["task"]["id"], self.own_task_id)

    def test_publisher_cannot_read_or_transition_foreign_task(self):
        self.assertEqual(
            self.login(
                "publisher-task@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        detail = self.client.get(
            "/api/publish-tasks/{}".format(self.foreign_task_id)
        )
        self.assertEqual(detail.status_code, 403, detail.text)

        transition = self.client.post(
            "/api/publish-tasks/{}/failed".format(self.foreign_task_id),
            json={"error_message": "must not reach transition"},
        )
        self.assertEqual(transition.status_code, 403, transition.text)

    def test_publisher_cannot_create_task_for_foreign_account_or_owned_content(self):
        self.assertEqual(
            self.login(
                "publisher-task@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )
        foreign_account = self.client.post(
            "/api/publish-tasks",
            json={
                "content_item_id": self.publisher_content_id,
                "platform_account_id": self.admin_account_id,
            },
        )
        self.assertEqual(foreign_account.status_code, 403, foreign_account.text)

        foreign_content = self.client.post(
            "/api/publish-tasks",
            json={
                "content_item_id": self.admin_content_id,
                "platform_account_id": self.publisher_account_id,
            },
        )
        self.assertEqual(foreign_content.status_code, 403, foreign_content.text)

    def test_admin_can_read_all_tasks(self):
        self.assertEqual(
            self.login(
                "admin-task@example.com",
                "admin-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/publish-tasks")
        self.assertEqual(listed.status_code, 200, listed.text)
        ids = {item["id"] for item in listed.json()["items"]}
        self.assertEqual(ids, {self.own_task_id, self.foreign_task_id})

    def test_viewer_can_read_but_cannot_claim(self):
        self.assertEqual(
            self.login(
                "viewer-task@example.com",
                "viewer-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/publish-tasks")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(listed.json()["items"], [])

        claimed = self.client.post(
            "/api/publish-tasks/claim",
            json={"worker_id": "viewer-worker"},
        )
        self.assertEqual(claimed.status_code, 403, claimed.text)


if __name__ == "__main__":
    unittest.main()
