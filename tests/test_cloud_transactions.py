import unittest
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.auth.cloud_models import CloudBase, AuthorizationCode
from core.auth.cloud_sessions import token_digest
from core.auth.native_pkce import code_challenge, create_code_verifier
from core.auth.cloud_transactions import (
    InvalidGrant, consume_authorization_code, rotate_refresh_token,
)


class CloudTransactionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        CloudBase.metadata.create_all(self.engine)
        self.verifier = create_code_verifier()
        self.now = datetime.now(timezone.utc)
        self.db = Session(self.engine)
        import uuid
        self.user = uuid.uuid4()
        self.db.add(AuthorizationCode(
            code_hash=token_digest("code-1"), user_id=self.user,
            client_id="native", redirect_uri="http://127.0.0.1:40001/callback",
            code_challenge=code_challenge(self.verifier),
            expires_at=self.now + timedelta(minutes=3),
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def exchange(self):
        return consume_authorization_code(
            self.db, code="code-1", client_id="native",
            redirect_uri="http://127.0.0.1:40001/callback",
            verifier=self.verifier, device_id="device-1", now=self.now,
        )

    def test_single_use_and_rotation_replay(self):
        original, token1 = self.exchange()
        self.db.commit()
        with self.assertRaises(InvalidGrant):
            self.exchange()
        self.db.rollback()
        replacement, token2, replay = rotate_refresh_token(
            self.db, refresh_token=token1, now=self.now + timedelta(seconds=1))
        self.assertFalse(replay)
        self.assertNotEqual(token1, token2)
        self.assertEqual(original.family_id, replacement.family_id)
        self.db.commit()
        _, _, replay = rotate_refresh_token(
            self.db, refresh_token=token1, now=self.now + timedelta(seconds=2))
        self.assertTrue(replay)
        self.db.commit()
        _, _, replay_again = rotate_refresh_token(self.db, refresh_token=token2, now=self.now + timedelta(seconds=3))
        self.assertTrue(replay_again)

    def test_wrong_verifier_does_not_consume(self):
        with self.assertRaises(InvalidGrant):
            consume_authorization_code(
                self.db, code="code-1", client_id="native",
                redirect_uri="http://127.0.0.1:40001/callback",
                verifier=create_code_verifier(), device_id="device-1",
                now=self.now)
        self.db.rollback()
        _, token = self.exchange()
        self.assertTrue(token)


if __name__ == "__main__":
    unittest.main()
