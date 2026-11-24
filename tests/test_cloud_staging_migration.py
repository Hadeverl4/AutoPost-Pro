import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch


MIGRATION = (Path(__file__).resolve().parents[1] / "migrations" /
             "cloud_staging" / "versions" / "cloud_sessions_0001.py")


class CloudStagingMigrationTests(unittest.TestCase):
    def test_revision_is_isolated_from_main_alembic_chain(self):
        self.assertTrue(MIGRATION.is_file())
        self.assertNotIn("cloud_staging", str(Path(__file__).resolve().parents[1] / "migrations" / "versions"))
        spec = importlib.util.spec_from_file_location("cloud_staging_migration", MIGRATION)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertIsNone(module.down_revision)
        tables = []
        indexes = []
        with patch.object(module.op, "create_table", side_effect=lambda name, *args: tables.append((name, args))), \
             patch.object(module.op, "create_index", side_effect=lambda *args: indexes.append(args)):
            module.upgrade()
        self.assertEqual({table[0] for table in tables}, {"cloud_auth_codes", "cloud_auth_sessions"})
        self.assertEqual(len(indexes), 2)
        for table_name, cols in tables:
            user_column = next(x for x in cols if getattr(x, "name", None) == "user_id")
            self.assertTrue(any(getattr(fk, "target_fullname", "") == "users.id" for fk in user_column.foreign_keys))
        with self.assertRaises(RuntimeError):
            module.downgrade()


if __name__ == "__main__":
    unittest.main()
