import unittest
import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.auth.cloud_models import CloudBase, AuthorizationCode
from core.auth.cloud_oauth_issue import validate_native_request, issue_authorization_code
from core.auth.cloud_sessions import token_digest
from core.auth.native_pkce import create_code_verifier, code_challenge, create_state
from core.auth.cloud_transactions import consume_authorization_code, InvalidGrant


class CloudOAuthIssueTests(unittest.TestCase):
    def test_redirect_and_pkce_validation(self):
        challenge = code_challenge(create_code_verifier())
        good = "http://127.0.0.1:49153/callback"
        self.assertTrue(validate_native_request("autopost-native", good, challenge, create_state()))
        bad = ["http://evil.example:49153/callback", "http://localhost:49153/callback",
               "https://127.0.0.1:49153/callback", "http://127.0.0.1:49153/other",
               "http://127.0.0.1:49153/callback?extra=1", "http://127.0.0.1:0/callback"]
        for uri in bad:
            with self.subTest(uri=uri), self.assertRaises(ValueError):
                validate_native_request("autopost-native", uri, challenge, create_state())
        with self.assertRaises(ValueError):
            validate_native_request("autopost-native", good, "invalid", create_state())

    def test_issue_and_consume_once(self):
        engine = create_engine("sqlite:///:memory:")
        CloudBase.metadata.create_all(engine)
        db = Session(engine)
        user_id = uuid.uuid4()
        verifier = create_code_verifier()
        redirect = "http://127.0.0.1:49153/callback"
        now = datetime.now(timezone.utc)
        code = issue_authorization_code(
            db, user_id=user_id, client_id="autopost-native",
            redirect_uri=redirect, challenge=code_challenge(verifier),
            state=create_state(), now=now,
        )
        self.assertIsNone(db.query(AuthorizationCode).first().consumed_at)
        self.assertEqual(db.query(AuthorizationCode).first().code_hash, token_digest(code))
        db.commit()
        sess, refresh = consume_authorization_code(
            db, code=code, client_id="autopost-native", redirect_uri=redirect,
            verifier=verifier, device_id="device-test", now=now,
        )
        self.assertEqual(sess.user_id, user_id)
        self.assertTrue(refresh)
        db.commit()
        with self.assertRaises(InvalidGrant):
            consume_authorization_code(db, code=code, client_id="autopost-native",
                                       redirect_uri=redirect, verifier=verifier,
                                       device_id="device-test", now=now)
        db.close()
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
