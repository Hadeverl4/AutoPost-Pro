import unittest
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from core.auth.cloud_models import CloudBase, CloudSession
from core.auth.cloud_access_tokens import issue_access_token, verify_access_token, InvalidAccessToken

SECRET = "access-test-secret-" * 4


class AccessTokenTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        CloudBase.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.session = CloudSession(
            user_id=uuid.uuid4(), device_id="native-test",
            refresh_hash="0"*64, family_id=uuid.uuid4(),
            expires_at=datetime.now(timezone.utc) + timedelta(days=1)
        )
        self.db.add(self.session)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_round_trip_checks_persisted_session(self):
        token = issue_access_token(self.session, secret=SECRET)
        self.assertEqual(verify_access_token(self.db, token, secret=SECRET).id, self.session.id)
        self.session.revoked_at = datetime.now(timezone.utc)
        self.db.commit()
        with self.assertRaises(InvalidAccessToken):
            verify_access_token(self.db, token, secret=SECRET)

    def test_rejects_tampered_wrong_secret_and_expired_session(self):
        token = issue_access_token(self.session, secret=SECRET)
        for candidate, secret in ((token + "x", SECRET), (token, "other-secret-"*4)):
            with self.assertRaises(InvalidAccessToken):
                verify_access_token(self.db, candidate, secret=secret)
        self.session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.db.commit()
        with self.assertRaises(InvalidAccessToken):
            verify_access_token(self.db, token, secret=SECRET)

    def test_secret_strength(self):
        with self.assertRaises(ValueError):
            issue_access_token(self.session, secret="weak")


if __name__ == "__main__":
    unittest.main()
