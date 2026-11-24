"""HTTP lifecycle integration with an isolated in-memory SQLite database."""
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from cloud_auth_app import create_app
from core.auth.cloud_models import CloudBase, CloudSession
from core.auth.cloud_access_tokens import issue_access_token
from core.db.session import get_db

SETTINGS = {"AUTOPOST_CLOUD_AUTH_ENABLED":"1","AUTH_SESSION_SECRET":"z"*48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
"DATABASE_URL":"postgresql+psycopg://unused@127.0.0.1:5432/staging",
"AUTH_ENFORCE":"true","GUEST_TOOL_ACCESS_ENABLED":"false",
"PUBLISH_RUNTIME_ENABLED":"false","PUBLISH_EXECUTION_ENABLED":"false",
"AUTH_COOKIE_SECURE":"true"}


class CloudHTTPRevokeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread":False},
                                    poolclass=StaticPool)
        CloudBase.metadata.create_all(self.engine)
        self.app = create_app(SETTINGS)
        def isolated_db():
            with Session(self.engine) as db:
                yield db
        self.app.dependency_overrides[get_db] = isolated_db
        self.client = TestClient(self.app, base_url="https://testserver")
        self.user_id = uuid.uuid4()
        self.family_id = uuid.uuid4()
        with Session(self.engine) as db:
            record = CloudSession(user_id=self.user_id, family_id=self.family_id,
                                  device_id="device1", refresh_hash="f"*64,
                                  expires_at=datetime.now(timezone.utc)+timedelta(days=1))
            db.add(record)
            db.commit()
            db.refresh(record)
            self.token = issue_access_token(record, secret=SETTINGS["AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET"])
            self.sid = record.id

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def test_session_requires_bearer(self):
        self.assertEqual(self.client.get("/oauth/session").status_code, 401)
        self.assertEqual(self.client.get("/oauth/session",
            headers={"Authorization":"Bearer invalid"}).status_code, 401)

    def test_session_then_revoke_then_reject(self):
        with patch("core.auth.cloud_oauth_router.get_user_by_id",
                   return_value=SimpleNamespace(is_active=True)):
            headers = {"Authorization":"Bearer "+self.token}
            result = self.client.get("/oauth/session", headers=headers)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["session_id"], str(self.sid))
            response = self.client.post("/oauth/revoke", headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["revoked"])
            self.assertEqual(self.client.get("/oauth/session",headers=headers).status_code,401)
        with Session(self.engine) as db:
            self.assertIsNotNone(db.get(CloudSession, self.sid).revoked_at)

    def test_inactive_account_rejected(self):
        with patch("core.auth.cloud_oauth_router.get_user_by_id",
                   return_value=SimpleNamespace(is_active=False)):
            self.assertEqual(self.client.get("/oauth/session",
                headers={"Authorization":"Bearer "+self.token}).status_code,401)


if __name__ == "__main__":
    unittest.main()
