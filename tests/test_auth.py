import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.permissions import ALL_PERMISSIONS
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
        self.assertEqual(role_count, 4)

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

    def test_admin_can_create_user_and_assign_role(self):
        self.assertEqual(self.login("admin@example.com", "admin-password-123").status_code, 200)
        response = self.client.post(
            "/api/auth/users",
            json={
                "email": "editor@example.com",
                "password": "editor-password-123",
                "full_name": "Editor",
                "role_name": "EDITOR",
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["role"], "EDITOR")

        users = self.client.get("/api/auth/users")
        self.assertEqual(users.status_code, 200)
        emails = {item["email"] for item in users.json()["users"]}
        self.assertIn("editor@example.com", emails)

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
