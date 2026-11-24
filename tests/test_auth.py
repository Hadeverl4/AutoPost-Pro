import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.permissions import ALL_PERMISSIONS, ROLE_PERMISSIONS
from core.auth.bootstrap import initialize_auth
from core.auth.router import router as auth_router
from core.auth.security import hash_password, verify_password
from core.auth.service import (
    authenticate_user,
    bootstrap_admin,
    create_user,
    seed_rbac,
)
from core.db.base import Base
from core.db.models import Permission, Role, User
from core.db.session import get_db


class AuthServiceTests(unittest.TestCase):
    def test_session_lookup_outage_preserves_session_cookie(self):
        from types import SimpleNamespace
        from uuid import uuid4
        from fastapi import HTTPException
        from sqlalchemy.exc import SQLAlchemyError
        from core.auth.router import session_info

        session = {"user_id": str(uuid4())}
        request = SimpleNamespace(session=session.copy())
        with patch("core.auth.router.get_user_by_id", side_effect=SQLAlchemyError("fixture outage")):
            with self.assertRaises(HTTPException) as error:
                session_info(request, db=None)
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(request.session, session)

    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_password_hash_is_not_plaintext_and_verifies(self):
        password_hash = hash_password("correct-horse-battery")
        self.assertNotEqual(password_hash, "correct-horse-battery")
        self.assertTrue(verify_password("correct-horse-battery", password_hash))
        self.assertFalse(verify_password("wrong-password", password_hash))

    def test_seed_rbac_is_idempotent(self):
        seed_rbac(self.db)
        seed_rbac(self.db)

        permission_count = self.db.scalar(select(func.count()).select_from(Permission))
        role_count = self.db.scalar(select(func.count()).select_from(Role))

        self.assertEqual(permission_count, len(ALL_PERMISSIONS))
        self.assertEqual(role_count, len(ROLE_PERMISSIONS))

        admin = self.db.scalar(select(Role).where(Role.name == "ADMIN"))
        self.assertEqual({item.code for item in admin.permissions}, ALL_PERMISSIONS)

    def test_bootstrap_admin_and_authenticate(self):
        admin = bootstrap_admin(
            self.db,
            "Admin@Example.com",
            "admin-password-123",
            "KLCN Admin",
        )
        self.assertEqual(admin.email, "admin@example.com")
        self.assertNotEqual(admin.password_hash, "admin-password-123")

        principal = authenticate_user(self.db, "ADMIN@example.com", "admin-password-123")
        self.assertIsNotNone(principal)
        self.assertEqual(principal.role_name, "ADMIN")
        self.assertEqual(principal.permissions, ALL_PERMISSIONS)

    def test_initialize_auth_skips_database_in_compatibility_mode(self):
        with patch("core.auth.bootstrap.Config.AUTH_ENFORCE", False), patch(
            "core.auth.bootstrap.Config.BOOTSTRAP_ADMIN_EMAIL", ""
        ), patch("core.auth.bootstrap.Config.BOOTSTRAP_ADMIN_PASSWORD", ""), patch(
            "core.auth.bootstrap.session_scope",
            side_effect=AssertionError("database must not be touched"),
        ):
            result = initialize_auth()

        self.assertFalse(result["database_ready"])
        self.assertFalse(result["rbac_seeded"])
        self.assertIsNone(result["warning"])


class AuthApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import httpx  # noqa: F401
        except ImportError as error:
            raise unittest.SkipTest("httpx is required for FastAPI TestClient") from error

    def setUp(self):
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
            bootstrap_admin(db, "admin@example.com", "admin-password-123", "Admin")
            create_user(
                db,
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="test-session-secret",
            session_cookie="autopost_test_session",
            same_site="strict",
        )
        app.include_router(auth_router)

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

    def login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def test_login_session_me_and_logout(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_public_registration_always_creates_user_role_and_logs_in(self):
        session_before = self.client.get("/api/auth/session")
        self.assertEqual(session_before.status_code, 200)
        self.assertFalse(session_before.json()["authenticated"])

        response = self.client.post(
            "/api/auth/register",
            json={
                "email": "new-user@example.com",
                "password": "new-user-password-123",
                "full_name": "New User",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["user"]["role"], "USER")

        session_after = self.client.get("/api/auth/session")
        self.assertEqual(session_after.status_code, 200, session_after.text)
        self.assertTrue(session_after.json()["authenticated"])
        self.assertEqual(session_after.json()["user"]["email"], "new-user@example.com")

        with self.SessionLocal() as db:
            registered = db.scalar(select(User).where(User.email == "new-user@example.com"))
            self.assertIsNotNone(registered)
            self.assertNotEqual(registered.password_hash, "new-user-password-123")
            self.assertTrue(verify_password("new-user-password-123", registered.password_hash))

        duplicate = self.client.post(
            "/api/auth/register",
            json={
                "email": "NEW-USER@example.com",
                "password": "another-password-123",
            },
        )
        self.assertEqual(duplicate.status_code, 400)

    def test_admin_can_create_only_three_active_roles(self):
        self.assertEqual(
            self.login("admin@example.com", "admin-password-123").status_code,
            200,
        )
        for role_name in ("SUPPORT", "USER", "ADMIN"):
            response = self.client.post(
                "/api/auth/users",
                json={
                    "email": "new-{}@example.com".format(role_name.lower()),
                    "password": "{}-password-123".format(role_name.lower()),
                    "full_name": role_name.title(),
                    "role_name": role_name,
                },
            )
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(response.json()["user"]["role"], role_name)

        for role_name in ("TECHNICIAN", "EDITOR", "PUBLISHER", "VIEWER"):
            blocked = self.client.post(
                "/api/auth/users",
                json={
                    "email": "new-{}@example.com".format(role_name.lower()),
                    "password": "test-password-123",
                    "role_name": role_name,
                },
            )
            self.assertEqual(blocked.status_code, 400, blocked.text)

        response = self.login("admin@example.com", "admin-password-123")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["role"], "ADMIN")

        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], "admin@example.com")

        logout = self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_viewer_cannot_manage_users(self):
        response = self.login("viewer@example.com", "viewer-password-123")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/users").status_code, 403)

    def test_multiple_devices_keep_independent_sessions_and_roles(self):
        # Two independent browser cookie jars against the same auth API + DB.
        with TestClient(self.client.app) as device_b:
            admin_login = self.login("admin@example.com", "admin-password-123")
            self.assertEqual(admin_login.status_code, 200)
            self.assertEqual(device_b.get("/api/auth/session").json()["authenticated"], False)
            viewer_login = device_b.post("/api/auth/login", json={
                "email": "viewer@example.com", "password": "viewer-password-123"})
            self.assertEqual(viewer_login.status_code, 200)
            self.assertEqual(self.client.get("/api/auth/me").json()["user"]["role"], "ADMIN")
            self.assertEqual(device_b.get("/api/auth/me").json()["user"]["role"], "VIEWER")
            self.assertEqual(self.client.get("/api/auth/users").status_code, 200)
            self.assertEqual(device_b.get("/api/auth/users").status_code, 403)
            self.assertEqual(device_b.post("/api/auth/logout").status_code, 200)
            self.assertEqual(device_b.get("/api/auth/me").status_code, 401)
            self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_support_account_logs_in_independently_on_two_devices(self):
        with self.SessionLocal() as db:
            create_user(db, "support-two@example.com", "support-password-123",
                        "SUPPORT", "Support Agent")
        with TestClient(self.client.app) as second_device:
            for client in (self.client, second_device):
                response = client.post("/api/auth/login", json={
                    "email": "support-two@example.com", "password": "support-password-123"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["user"]["role"], "SUPPORT")
            self.client.post("/api/auth/logout")
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            self.assertEqual(second_device.get("/api/auth/me").status_code, 200)

    def test_admin_can_create_user_but_cannot_assign_legacy_role(self):
        self.assertEqual(self.login("admin@example.com", "admin-password-123").status_code, 200)
        response = self.client.post(
            "/api/auth/users",
            json={
                "email": "support-new@example.com",
                "password": "support-password-123",
                "full_name": "Support",
                "role_name": "SUPPORT",
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["role"], "SUPPORT")
        user_id = response.json()["user"]["id"]
        denied = self.client.put(
            "/api/auth/users/{}/role".format(user_id),
            json={"role_name": "TECHNICIAN"},
        )
        self.assertEqual(denied.status_code, 400)
        preserved = self.client.get("/api/auth/users")
        self.assertEqual(
            next(item["role"] for item in preserved.json()["users"] if item["id"] == user_id),
            "SUPPORT",
        )

        users = self.client.get("/api/auth/users")
        self.assertEqual(users.status_code, 200)
        emails = {item["email"] for item in users.json()["users"]}
        self.assertIn("support-new@example.com", emails)

    def test_change_password_invalidates_session(self):
        self.assertEqual(self.login("viewer@example.com", "viewer-password-123").status_code, 200)
        response = self.client.post(
            "/api/auth/change-password",
            json={
                "current_password": "viewer-password-123",
                "new_password": "viewer-password-456",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["reauthentication_required"])
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

        self.assertEqual(self.login("viewer@example.com", "viewer-password-123").status_code, 401)
        self.assertEqual(self.login("viewer@example.com", "viewer-password-456").status_code, 200)

    def test_admin_cannot_disable_self(self):
        login = self.login("admin@example.com", "admin-password-123")
        user_id = login.json()["user"]["id"]
        response = self.client.put(
            "/api/auth/users/{}/status".format(user_id),
            json={"is_active": False},
        )
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
