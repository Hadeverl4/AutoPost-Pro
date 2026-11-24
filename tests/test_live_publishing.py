"""Desktop real-posting switch: off by default, needs a build that allows it and the user's confirmation."""
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from core import content_review, live_publishing, workspace_router
from core import workspace_accounts as store
from core.config import Config


class LivePublishingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for target in (patch.object(live_publishing, "_store", return_value=self.root / "live.json"),
                       patch.object(Config, "PUBLISH_EXECUTION_ENABLED", False),
                       patch.dict(os.environ, {"AUTOPOST_LIVE_PUBLISHING_ALLOWED": "1", "AUTOPOST_NATIVE_PREVIEW": "0"})):
            target.start()
            self.addCleanup(target.stop)

    def test_off_by_default_and_needs_confirmation(self):
        self.assertEqual(live_publishing.status("me")["enabled"], False)
        with self.assertRaisesRegex(ValueError, "Đăng thật đang tắt"):
            live_publishing.require("me")
        with self.assertRaisesRegex(ValueError, "xác nhận"):
            live_publishing.set_enabled("me", True)
        self.assertTrue(live_publishing.set_enabled("me", True, confirm=True)["enabled"])
        live_publishing.require("me")
        self.assertFalse(live_publishing.status("other")["enabled"])  # Per owner.
        self.assertFalse(live_publishing.set_enabled("me", False)["enabled"])
        with self.assertRaises(ValueError):
            live_publishing.require("me")

    def test_build_and_preview_locks_override_the_switch(self):
        live_publishing.set_enabled("me", True, confirm=True)
        with patch.dict(os.environ, {"AUTOPOST_LIVE_PUBLISHING_ALLOWED": "0"}):
            self.assertFalse(live_publishing.status("me")["enabled"])
            with self.assertRaisesRegex(ValueError, "không cho phép"):
                live_publishing.require("me")
            with self.assertRaises(ValueError):
                live_publishing.set_enabled("me", True, confirm=True)
        with patch.dict(os.environ, {"AUTOPOST_NATIVE_PREVIEW": "1"}):
            with self.assertRaisesRegex(ValueError, "Preview"):
                live_publishing.require("me")

    def test_server_execution_keeps_previous_behavior(self):
        with patch.dict(os.environ, {"AUTOPOST_LIVE_PUBLISHING_ALLOWED": "0"}), \
             patch.object(Config, "PUBLISH_EXECUTION_ENABLED", True):
            live_publishing.require("me")
            self.assertTrue(live_publishing.status("me")["managed_by_server"])

    def test_router_actions_and_start_gate(self):
        self.assertFalse(workspace_router.command("me", "live_status", {})["live"]["enabled"])
        plan = [{"filename": "clip.mp4", "platform": "youtube", "content": {},
                 "compatibility": {"status": "passed"}, "confirmed": False}]
        payload = {"request_id": str(uuid.uuid4()), "videos": [{"filename": "clip.mp4"}]}
        with patch.object(store, "plan_targets", return_value=plan), \
             patch.object(content_review, "require_approved") as approved, \
             patch.object(workspace_router.threading, "Thread") as thread:
            with self.assertRaisesRegex(ValueError, "Đăng thật đang tắt"):
                workspace_router.command("me", "start", payload)
            thread.assert_not_called()
            approved.assert_not_called()
            with self.assertRaises(ValueError):
                workspace_router.command("me", "live_set", {"enabled": True})
            self.assertTrue(workspace_router.command("me", "live_set", {"enabled": True, "confirm": True})["live"]["enabled"])

    def test_qa_entry_allows_the_switch_but_not_the_worker(self):
        import native_qa_entry
        env = {"LOCALAPPDATA": str(self.root)}
        native_qa_entry.configure_qa_environment(env)
        self.assertEqual(env["AUTOPOST_LIVE_PUBLISHING_ALLOWED"], "1")
        self.assertEqual((env["PUBLISH_EXECUTION_ENABLED"], env["PUBLISH_RUNTIME_ENABLED"]), ("false", "false"))


if __name__ == "__main__":
    unittest.main()
