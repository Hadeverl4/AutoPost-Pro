import unittest
from core import activity_log

class ActivityLogTests(unittest.TestCase):
    def test_cursor_and_safe_levels(self):
        before = activity_log.recent()
        last = before[-1]["id"] if before else 0
        activity_log.emit("info", "system", "Test activity")
        new = activity_log.recent(last)
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["message"], "Test activity")
        self.assertEqual(activity_log.recent(new[0]["id"]), [])

    def test_invalid_level_rejected(self):
        with self.assertRaises(ValueError):
            activity_log.emit("fatal", "system", "test")
