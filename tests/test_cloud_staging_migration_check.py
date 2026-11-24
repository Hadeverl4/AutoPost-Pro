import unittest
from unittest.mock import Mock, patch
from tools.cloud_staging_migration_check import inspect_readiness

URL = "postgresql+psycopg://autopost_cloud_staging_app:local@127.0.0.1:5544/autopost_cloud_staging_auth"
DB = "autopost_cloud_staging_auth"
USER = "autopost_cloud_staging_app"


def fake_connection(users=True, tables=()):
    conn = Mock()
    conn.dialect.name = "postgresql"
    identity = Mock()
    identity.mappings.return_value.all.return_value = [{
        "login_role": USER, "database_name": DB, "owner": USER, "is_superuser": False
    }]
    present = Mock()
    present.scalar_one.return_value = users
    existing = Mock()
    existing.scalars.return_value.all.return_value = list(tables)
    conn.execute.side_effect = [identity, present, existing]
    conn.in_transaction.return_value = True
    return conn


class ReadinessTests(unittest.TestCase):
    def test_ready_does_not_write(self):
        conn = fake_connection()
        result = inspect_readiness(conn, database_url=URL, expected_database=DB, expected_user=USER)
        self.assertTrue(result["cloud_tables_absent"])
        self.assertIn("MANUAL_REVIEW", result["action"])
        self.assertEqual(conn.execute.call_count, 3)
        self.assertGreaterEqual(conn.rollback.call_count, 1)
        conn.commit.assert_not_called()

    def test_missing_users_blocks(self):
        with self.assertRaisesRegex(ValueError, "Missing public.users"):
            inspect_readiness(fake_connection(users=False), database_url=URL,
                              expected_database=DB, expected_user=USER)

    def test_partial_schema_blocks(self):
        with self.assertRaisesRegex(ValueError, "already exist"):
            inspect_readiness(fake_connection(tables=["cloud_auth_codes"]),
                              database_url=URL, expected_database=DB, expected_user=USER)

    def test_wrong_database_blocks_before_queries(self):
        conn = fake_connection()
        with self.assertRaises(ValueError):
            inspect_readiness(conn, database_url=URL, expected_database="autopost_pro", expected_user=USER)
        conn.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
