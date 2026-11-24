import unittest
import uuid
from unittest.mock import Mock
from core.auth.cloud_transactions import _lock_family


class CloudFamilyLockTests(unittest.TestCase):
    def test_postgresql_uses_transaction_scoped_advisory_lock(self):
        db = Mock()
        db.get_bind.return_value.dialect.name = "postgresql"
        family = uuid.uuid4()
        _lock_family(db, family)
        db.execute.assert_called_once()
        sql, params = db.execute.call_args.args
        self.assertIn("pg_advisory_xact_lock", str(sql))
        self.assertEqual(params["family"], str(family))

    def test_sqlite_test_harness_does_not_use_postgres_function(self):
        db = Mock()
        db.get_bind.return_value.dialect.name = "sqlite"
        _lock_family(db, uuid.uuid4())
        db.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
