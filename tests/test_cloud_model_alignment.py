import unittest
from sqlalchemy import ForeignKey
from core.auth.cloud_models import CloudBase


class CloudModelForeignKeyTests(unittest.TestCase):
    def test_both_auth_tables_reference_users(self):
        for name in ("cloud_auth_codes", "cloud_auth_sessions"):
            table = CloudBase.metadata.tables[name]
            col = table.c.user_id
            self.assertEqual({fk.target_fullname for fk in col.foreign_keys}, {"users.id"})
            self.assertEqual({fk.ondelete for fk in col.foreign_keys}, {"CASCADE"})

    def test_token_hash_uniqueness_and_expiry(self):
        for name, column in (("cloud_auth_codes", "code_hash"), ("cloud_auth_sessions", "refresh_hash")):
            table = CloudBase.metadata.tables[name]
            self.assertTrue(table.c[column].unique)
            self.assertFalse(table.c.expires_at.nullable)


if __name__ == "__main__":
    unittest.main()
