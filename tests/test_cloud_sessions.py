import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from core.auth.native_pkce import code_challenge, create_code_verifier
from core.auth.cloud_sessions import token_digest, verify_one_time_code, valid_refresh_session
from core.auth.cloud_models import CloudBase


class CloudSessionTests(unittest.TestCase):
    def test_code_validation_binding_expiry_replay(self):
        now = datetime.now(timezone.utc)
        verifier = create_code_verifier()
        obj = SimpleNamespace(code_hash=token_digest("secretcode"), code_challenge=code_challenge(verifier),
                              client_id="native", redirect_uri="http://127.0.0.1:43210/callback",
                              consumed_at=None, expires_at=now + timedelta(minutes=2))
        params = dict(code="secretcode", client_id="native", redirect_uri=obj.redirect_uri, verifier=verifier, now=now)
        self.assertTrue(verify_one_time_code(obj, **params))
        for changes in ({"code":"wrong"}, {"client_id":"other"}, {"redirect_uri":"http://127.0.0.1:1/callback"}, {"verifier":create_code_verifier()}):
            self.assertFalse(verify_one_time_code(obj, **(params | changes)))
        obj.consumed_at = now
        self.assertFalse(verify_one_time_code(obj, **params))
        obj.consumed_at = None
        obj.expires_at = now
        self.assertFalse(verify_one_time_code(obj, **params))

    def test_refresh_expiry_revocation(self):
        now = datetime.now(timezone.utc)
        obj = SimpleNamespace(refresh_hash=token_digest("abc"), revoked_at=None, expires_at=now + timedelta(days=2))
        self.assertTrue(valid_refresh_session(obj, "abc", now=now))
        self.assertFalse(valid_refresh_session(obj, "wrong", now=now))
        obj.revoked_at = now
        self.assertFalse(valid_refresh_session(obj, "abc", now=now))

    def test_models_can_compile_staging_schema(self):
        from sqlalchemy.schema import CreateTable
        from sqlalchemy.dialects import postgresql
        for table in CloudBase.metadata.tables.values():
            str(CreateTable(table).compile(dialect=postgresql.dialect()))


if __name__ == "__main__":
    unittest.main()
