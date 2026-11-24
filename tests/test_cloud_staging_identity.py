import unittest
from unittest.mock import Mock
from tools.cloud_staging_identity import verify_connected_staging

URL = "postgresql+psycopg://autopost_cloud_staging_app:example@127.0.0.1:5544/autopost_cloud_staging_auth"
DB = "autopost_cloud_staging_auth"
USER = "autopost_cloud_staging_app"


def connection(*, user=USER, db=DB, owner=USER, superuser=False, dialect="postgresql"):
    fake = Mock()
    fake.dialect.name = dialect
    fake.execute.return_value.mappings.return_value.all.return_value = [{
        "login_role": user, "database_name": db, "owner": owner, "is_superuser": superuser
    }]
    fake.in_transaction.return_value = True
    return fake


class LiveIdentityTests(unittest.TestCase):
    def test_valid_readonly_identity(self):
        conn = connection()
        result = verify_connected_staging(conn, database_url=URL, expected_database=DB, expected_user=USER)
        self.assertTrue(result["owner_verified"])
        conn.execute.assert_called_once()
        conn.rollback.assert_called_once()

    def test_reject_mismatched_identity(self):
        for values in ({"user": "postgres"}, {"db": "autopost_pro"}, {"owner": "postgres"},
                       {"superuser": True}, {"dialect": "sqlite"}):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    verify_connected_staging(connection(**values), database_url=URL,
                                             expected_database=DB, expected_user=USER)

    def test_reject_url_before_query(self):
        conn = connection()
        with self.assertRaises(ValueError):
            verify_connected_staging(conn, database_url=URL.replace(DB, "autopost_pro"),
                                     expected_database=DB, expected_user=USER)
        conn.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
