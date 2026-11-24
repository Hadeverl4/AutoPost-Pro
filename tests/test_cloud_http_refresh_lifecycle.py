"""HTTP refresh token rotation and replay integration on isolated SQLite."""
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from cloud_auth_app import create_app
from core.auth.cloud_models import CloudBase, CloudSession
from core.auth.cloud_sessions import token_digest
from core.db.session import get_db

ENV = {"AUTOPOST_CLOUD_AUTH_ENABLED":"1","AUTH_SESSION_SECRET":"q"*48,
"AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET": "independent-token-signing-key-for-isolated-tests-123456",
"DATABASE_URL":"postgresql+psycopg://unused@127.0.0.1:5432/cloud",
"AUTH_ENFORCE":"true","GUEST_TOOL_ACCESS_ENABLED":"false","PUBLISH_RUNTIME_ENABLED":"false",
"PUBLISH_EXECUTION_ENABLED":"false","AUTH_COOKIE_SECURE":"true"}


class RefreshLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                                    poolclass=StaticPool)
        CloudBase.metadata.create_all(self.engine)
        self.app = create_app(ENV)
        def db_override():
            with Session(self.engine) as db:
                yield db
        self.app.dependency_overrides[get_db] = db_override
        self.client = TestClient(self.app, base_url="https://testserver")
        self.original = "staging-refresh-original"
        self.family = uuid.uuid4()
        with Session(self.engine) as db:
            db.add(CloudSession(user_id=uuid.uuid4(), device_id="native-test",
                 family_id=self.family, refresh_hash=token_digest(self.original),
                 expires_at=datetime.now(timezone.utc)+timedelta(days=1)))
            db.commit()

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def refresh(self, token):
        return self.client.post("/oauth/refresh", json={
            "client_id":"autopost-native", "grant_type":"refresh_token", "refresh_token":token
        })

    def test_rotate_replay_revokes_whole_family(self):
        first = self.refresh(self.original)
        self.assertEqual(first.status_code, 200, first.text)
        new_token = first.json()["refresh_token"]
        self.assertNotEqual(new_token, self.original)
        self.assertTrue(first.json()["access_token"])
        with Session(self.engine) as db:
            self.assertEqual(len(db.scalars(select(CloudSession)).all()), 2)
        replay = self.refresh(self.original)
        self.assertEqual(replay.status_code, 400)
        self.assertEqual(replay.json()["detail"], "invalid_grant")
        with Session(self.engine) as db:
            sessions = db.scalars(select(CloudSession)).all()
            self.assertTrue(all(session.revoked_at is not None for session in sessions))
        self.assertEqual(self.refresh(new_token).status_code, 400)

    def test_valid_second_rotation_succeeds(self):
        first = self.refresh(self.original)
        self.assertEqual(first.status_code, 200, first.text)
        second = self.refresh(first.json()["refresh_token"])
        self.assertEqual(second.status_code, 200, second.text)
        self.assertNotEqual(first.json()["refresh_token"], second.json()["refresh_token"])


if __name__ == "__main__":
    unittest.main()
