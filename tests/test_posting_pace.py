"""Posting pace: pauses between browser uploads, daily cap per account, repeated-content warnings."""
import random
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import core.batch_manager  # noqa: F401  Load before sys.modules is patched (native extensions load once).
from core import content_review, live_publishing, posting_pace, publish_history, workspace_router
from core import workspace_accounts as store

NOW = datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)  # Today, so the router (real clock) agrees.


def target(account="a", filename="clip.mp4", platform="youtube", connection="browser", minutes=180):
    return {"filename": filename, "account_id": account, "account_name": account.upper(), "platform": platform,
            "connection": connection, "profile": "p_" + account, "content": {name: {"title": "T", "description": "D"} for name in publish_history.PLATFORMS}, "schedule_time": (NOW + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M"),
            "scheduled_for": (NOW + timedelta(minutes=minutes)).isoformat(), "compatibility": {"status": "passed"},
            "confirmed": False}


class PaceTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        stores = patch.object(publish_history, "_path", side_effect=lambda owner: root / f"{owner}.jsonl")
        stores.start()
        self.addCleanup(stores.stop)

    def posted(self, account, status="submitted_unverified", filename="old.mp4", when=NOW):
        with patch.object(publish_history, "_now", return_value=when):
            publish_history.record_target("me", "job", {"filename": filename, "account_id": account,
                                                        "platform": "youtube", "status": status}, "browser")

    def test_gap_depends_on_account_and_mode(self):
        rng = random.Random(1)
        self.assertEqual(posting_pace.gap_seconds(None, target()), 0)
        self.assertEqual(posting_pace.gap_seconds(target(), target("b", connection="api")), 0)
        self.assertTrue(120 <= posting_pace.gap_seconds(target(), target("b"), rng) <= 240)
        self.assertTrue(300 <= posting_pace.gap_seconds(target(), target(), rng) <= 600)

    def test_daily_limit_counts_today_and_failed_but_not_skipped(self):
        for _ in range(4):
            self.posted("a")
        self.posted("a", "failed")
        self.posted("a", "not_run")
        self.posted("a", when=NOW - timedelta(days=1))
        self.assertEqual(posting_pace.used_today("me", NOW)["a"], 5)
        result = posting_pace.check("me", [target("a", "n1.mp4"), target("a", "n2.mp4"), target("b")], NOW)
        self.assertEqual(result["limits"], [{"account_id": "a", "account_name": "A", "platform": "youtube",
                                             "used": 5, "planned": 2, "limit": 6}])
        with self.assertRaisesRegex(ValueError, r"A \(5\+2/6\)"):
            posting_pace.require_within_limits("me", [target("a", "n1.mp4"), target("a", "n2.mp4")], NOW)
        posting_pace.require_within_limits("me", [target("a", "n1.mp4")], NOW)
        # API uploads are not capped here: the platform quota limits them.
        self.assertEqual(posting_pace.check("me", [target("a", connection="api")] * 3, NOW)["limits"], [])

    def test_repeated_content_and_late_schedule_warnings(self):
        self.posted("b", filename="clip.mp4")
        self.posted("c", "failed", filename="clip.mp4")
        plan = [target("a"), target("b"), target("c", platform="tiktok", minutes=5)]
        result = posting_pace.check("me", plan, NOW)
        kinds = [(item["kind"], item.get("platform")) for item in result["duplicates"]]
        self.assertIn(("same_batch", "youtube"), kinds)
        self.assertNotIn(("same_batch", "tiktok"), kinds)
        self.assertEqual([item["account_name"] for item in result["duplicates"] if item["kind"] == "posted_before"], ["B"])
        self.assertEqual([item["account_name"] for item in result["late"]], ["C"])
        self.assertEqual(result["estimate_minutes"], 3 * posting_pace.UPLOAD_MINUTES + 2 * 4)
        self.assertEqual(result["gap_minutes"], [2, 4])

    def test_rest_ends_early_when_stopped(self):
        calls = iter([False, True])
        with patch.object(workspace_router.time, "sleep") as sleep:
            workspace_router._rest(600, lambda: next(calls))
        self.assertEqual(sleep.call_count, 1)

    def test_run_pauses_between_browser_targets_and_stop_ends_the_batch(self):
        plan = [target("a"), target("a", "two.mp4"), target("b", "three.mp4")]
        job = {"id": "job", "status": "running", "targets": []}
        stop = {"value": False}
        seen = []

        def rest(seconds, stop_requested):
            seen.append((round(seconds), job.get("resting_until") is not None))
            if len(seen) == 2:
                stop["value"] = True

        with patch.dict(sys.modules, {"main": SimpleNamespace(set_batch_state=Mock())}), \
             patch("core.batch_control.is_stop_requested", side_effect=lambda: stop["value"]), \
             patch.object(workspace_router, "safe_video", return_value=Path(__file__)), \
             patch.object(workspace_router, "_rest", side_effect=rest),              patch.object(workspace_router, "_online", return_value=True), \
             patch.object(posting_pace, "gap_seconds", side_effect=lambda prev, nxt: 400 if prev["account_id"] == nxt["account_id"] else 150), \
             patch("core.batch_manager.run_batch_task_v2", return_value=[{"status": "success"}]) as run:
            for item in plan:
                item["file_fingerprint"] = {"size": Path(__file__).stat().st_size, "mtime_ns": Path(__file__).stat().st_mtime_ns}
            workspace_router._run(job, plan, "me")
        self.assertEqual(seen, [(400, True), (150, True)])
        self.assertEqual(run.call_count, 2)
        self.assertNotIn("resting_until", job)
        self.assertEqual([row["status"] for row in job["targets"]], ["submitted_unverified", "submitted_unverified", "not_run"])
        self.assertEqual(job["status"], "stopped")

    def test_router_preview_reports_pace_and_start_refuses_over_limit(self):
        for _ in range(6):
            self.posted("a")
        plan = [target("a")]
        payload = {"request_id": str(uuid.uuid4()), "videos": [{"filename": "clip.mp4"}]}
        with patch.object(store, "plan_targets", return_value=plan), \
             patch.object(content_review, "review", return_value=[]), \
             patch.object(content_review, "require_approved"), \
             patch.object(live_publishing, "require"), \
             patch.object(workspace_router.threading, "Thread") as thread:
            pace = workspace_router.command("me", "preview", payload)["pace"]
            self.assertEqual(pace["limits"][0]["used"], 6)
            with self.assertRaisesRegex(ValueError, "Vượt giới hạn"):
                workspace_router.command("me", "start", payload)
            thread.assert_not_called()


    def test_router_guide_lists_schedule_limits_and_pace(self):
        guide = workspace_router.command("me", "guide", {})
        self.assertEqual(set(guide["schedule_policy"]), {"youtube", "tiktok", "meta", "x", "threads"})
        self.assertTrue(guide["schedule_policy"]["tiktok"]["deadline"])
        self.assertEqual(guide["pace"]["daily_limits"]["tiktok"], posting_pace.DAILY_LIMITS["tiktok"])


if __name__ == "__main__":
    unittest.main()
