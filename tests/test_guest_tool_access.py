import unittest
from unittest.mock import patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from core.auth.dependencies import (
    allow_guest_tool_or_require_permissions,
    get_current_principal,
)
from core.auth.middleware import AuthEnforcementMiddleware
from core.auth.permissions import CONTENT_READ
from core.config import Config


class GuestToolAccessTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.add_middleware(AuthEnforcementMiddleware)
        app.add_middleware(
            SessionMiddleware,
            secret_key="guest-mode-test-secret",
            same_site="strict",
        )

        @app.get("/api/videos")
        def guest_legacy(
            _principal=Depends(
                allow_guest_tool_or_require_permissions(CONTENT_READ)
            ),
        ):
            return {"success": True, "mode": "guest"}

        @app.get("/api/support/test")
        def strict_support(_principal=Depends(get_current_principal)):
            return {"success": True}

        @app.get("/")
        def dashboard():
            return {"success": True}

        self.client = TestClient(app)
        self.previous_auth = Config.AUTH_ENFORCE
        self.previous_guest = Config.GUEST_TOOL_ACCESS_ENABLED
        Config.AUTH_ENFORCE = True

    def tearDown(self):
        self.client.close()
        Config.AUTH_ENFORCE = self.previous_auth
        Config.GUEST_TOOL_ACCESS_ENABLED = self.previous_guest

    def test_guest_enabled_keeps_legacy_dashboard_and_api_public(self):
        Config.GUEST_TOOL_ACCESS_ENABLED = True

        dashboard = self.client.get("/", follow_redirects=False)
        self.assertEqual(dashboard.status_code, 200)

        legacy = self.client.get("/api/videos")
        self.assertEqual(legacy.status_code, 200, legacy.text)
        self.assertEqual(legacy.json()["mode"], "guest")

        strict = self.client.get("/api/support/test")
        self.assertEqual(strict.status_code, 401)

    def test_guest_disabled_restores_strict_auth_behavior(self):
        Config.GUEST_TOOL_ACCESS_ENABLED = False

        dashboard = self.client.get("/", follow_redirects=False)
        self.assertEqual(dashboard.status_code, 303)
        self.assertEqual(dashboard.headers["location"], "/login")

        legacy = self.client.get("/api/videos")
        self.assertEqual(legacy.status_code, 401)


if __name__ == "__main__":
    unittest.main()
