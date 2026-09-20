import unittest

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
from core.db.models import PlatformAccount
from core.db.session import get_db
from core.domain_states import PlatformAccountStatus, PublishingMode
from core.publishing.account_router import router as account_router


class PlatformAccountHealthApiTests(unittest.TestCase):
    def setUp(self):
        self.previous_auth_enforce = Config.AUTH_ENFORCE
        Config.AUTH_ENFORCE = True

        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

        with self.SessionLocal() as db:
            seed_rbac(db)
            admin = bootstrap_admin(
                db,
                "admin-health@example.com",
                "admin-password-123",
                "Admin",
            )
            publisher = create_user(
                db,
                "publisher-health@example.com",
                "publisher-password-123",
                "PUBLISHER",
                "Publisher",
            )
            create_user(
                db,
                "viewer-health@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

            own = PlatformAccount(
                user=publisher,
                platform="youtube",
                external_account_id="publisher-channel",
                display_name="Publisher YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            )
            foreign = PlatformAccount(
                user=admin,
                platform="youtube",
                external_account_id="admin-channel",
                display_name="Admin YouTube",
                publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
            )
            db.add_all([own, foreign])
            db.commit()
            self.own_id = str(own.id)
            self.foreign_id = str(foreign.id)

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="platform-health-api-test-secret",
            session_cookie="platform_health_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(account_router)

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

    def test_publisher_reads_only_own_health_and_cannot_read_foreign_detail(self):
        self.assertEqual(
            self.login(
                "publisher-health@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )

        listed = self.client.get("/api/platform-accounts/health")
        self.assertEqual(listed.status_code, 200, listed.text)
        items = listed.json()["items"]
        self.assertEqual([item["id"] for item in items], [self.own_id])
        self.assertEqual(items[0]["status"], PlatformAccountStatus.ACTIVE.value)

        own = self.client.get(
            "/api/platform-accounts/{}/health".format(self.own_id)
        )
        self.assertEqual(own.status_code, 200, own.text)

        foreign = self.client.get(
            "/api/platform-accounts/{}/health".format(self.foreign_id)
        )
        self.assertEqual(foreign.status_code, 403, foreign.text)

        probe = self.client.get(
            "/api/platform-accounts/{}/probe".format(self.own_id)
        )
        self.assertEqual(probe.status_code, 200, probe.text)
        evidence = probe.json()["probe"]
        self.assertEqual(evidence["probe_kind"], "LOCAL_CONFIGURATION")
        self.assertTrue(evidence["side_effect_free"])
        self.assertFalse(evidence["browser_opened"])
        self.assertFalse(evidence["network_accessed"])
        self.assertFalse(evidence["login_verified"])

        foreign_probe = self.client.get(
            "/api/platform-accounts/{}/probe".format(self.foreign_id)
        )
        self.assertEqual(foreign_probe.status_code, 403, foreign_probe.text)

    def test_publisher_can_disable_and_enable_own_account(self):
        self.assertEqual(
            self.login(
                "publisher-health@example.com",
                "publisher-password-123",
            ).status_code,
            200,
        )

        disabled = self.client.post(
            "/api/platform-accounts/{}/disable".format(self.own_id),
            json={"note": "maintenance", "details": {"source": "test"}},
        )
        self.assertEqual(disabled.status_code, 200, disabled.text)
        self.assertEqual(
            disabled.json()["account"]["status"],
            PlatformAccountStatus.DISABLED.value,
        )

        resume_disabled = self.client.post(
            "/api/platform-accounts/{}/resume".format(self.own_id),
            json={},
        )
        self.assertEqual(resume_disabled.status_code, 409, resume_disabled.text)

        enabled = self.client.post(
            "/api/platform-accounts/{}/enable".format(self.own_id),
            json={"note": "maintenance complete"},
        )
        self.assertEqual(enabled.status_code, 200, enabled.text)
        self.assertEqual(
            enabled.json()["account"]["status"],
            PlatformAccountStatus.ACTIVE.value,
        )

        active_resume = self.client.post(
            "/api/platform-accounts/{}/resume".format(self.own_id),
            json={},
        )
        self.assertEqual(active_resume.status_code, 409, active_resume.text)

    def test_viewer_cannot_mutate_platform_health(self):
        self.assertEqual(
            self.login(
                "viewer-health@example.com",
                "viewer-password-123",
            ).status_code,
            200,
        )
        response = self.client.post(
            "/api/platform-accounts/{}/disable".format(self.own_id),
            json={},
        )
        self.assertEqual(response.status_code, 403, response.text)

    def test_admin_can_manage_foreign_account(self):
        self.assertEqual(
            self.login(
                "admin-health@example.com",
                "admin-password-123",
            ).status_code,
            200,
        )
        listed = self.client.get("/api/platform-accounts/health")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(len(listed.json()["items"]), 2)

        disabled = self.client.post(
            "/api/platform-accounts/{}/disable".format(self.own_id),
            json={"note": "admin maintenance"},
        )
        self.assertEqual(disabled.status_code, 200, disabled.text)
        self.assertEqual(
            disabled.json()["account"]["status"],
            PlatformAccountStatus.DISABLED.value,
        )


if __name__ == "__main__":
    unittest.main()
