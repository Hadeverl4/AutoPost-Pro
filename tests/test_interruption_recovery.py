"""Crash, power cut and network loss: what was in flight, what never ran, and waiting for the network."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import core.batch_manager  # noqa: F401  Load before sys.modules is patched (native extensions load once).
from core import publish_history, workspace_router


def target(account, filename="clip.mp4"):
    return {"filename": filename, "account_id": account, "account_name": account.upper(), "platform": "youtube"}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        stores = patch.object(publish_history, "_path", side_effect=lambda owner: root / f"{owner}.jsonl")
        stores.start()
        self.addCleanup(stores.stop)

    def crash_after_first(self):
        plan = [target("a"), target("b"), target("c", "two.mp4")]
        publish_history.record_job("me", "job-1", 3, targets=plan)
        publish_history.record_start("me", "job-1", {**plan[0], "status": "running"})
        publish_history.record_target("me", "job-1", {**plan[0], "status": "submitted_unverified"}, "browser", 30)
        publish_history.record_start("me", "job-1", {**plan[1], "status": "running"})
        # Power cut here: b may be half posted, c never ran.
        return plan

    def test_recovery_names_the_post_in_flight_and_the_ones_never_run(self):
        plan = self.crash_after_first()
        result = publish_history.recovery("me")
        self.assertEqual(result["job_id"], "job-1")
        self.assertEqual([item["account_id"] for item in result["in_flight"]], ["b"])
        self.assertEqual([(item["filename"], item["account_id"]) for item in result["not_started"]], [("two.mp4", "c")])
        self.assertIsNone(publish_history.recovery("me", active_job_ids=["job-1"]))  # Still running here.
        # Start events are not results: statistics still count 1 done and 2 interrupted.
        totals = publish_history.stats("me")["totals"]
        self.assertEqual((totals["total"], totals["submitted"], totals["interrupted"]), (3, 1, 2))
        publish_history.record_ack("me", "job-1")
        self.assertIsNone(publish_history.recovery("me"))
        self.assertEqual(plan[2]["account_id"], "c")

    def test_finished_and_old_format_jobs_need_no_recovery(self):
        publish_history.record_job("me", "old", 2)  # Before this change: no target list.
        publish_history.record_job("me", "done", 1, targets=[target("a")])
        publish_history.record_start("me", "done", target("a"))
        publish_history.record_target("me", "done", {**target("a"), "status": "failed"}, "browser")
        self.assertIsNone(publish_history.recovery("me"))

    def test_event_written_after_a_torn_last_line_is_kept(self):
        self.crash_after_first()
        path = publish_history._path("me")
        with path.open("ab") as stream:  # Power cut in the middle of a write: half a line, no newline.
            stream.write(b'{"type": "start", "job_id": "job-1", "filen')
        publish_history.record_ack("me", "job-1")
        self.assertEqual(publish_history.load("me")[-1]["type"], "ack")
        self.assertIsNone(publish_history.recovery("me"))  # The first dismiss sticks.

    def test_start_line_is_forced_to_disk_before_the_post_runs(self):
        with patch.object(publish_history.os, "fsync", wraps=publish_history.os.fsync) as fsync:
            publish_history.record_start("me", "job-1", target("a"))
        self.assertEqual(fsync.call_count, 1)
        self.assertEqual(publish_history.load("me")[-1]["type"], "start")

    def test_trim_keeps_the_newest_events_readable(self):
        with patch.object(publish_history, "MAX_EVENTS", 3):
            for number in range(5):
                publish_history.record_ack("me", f"job-{number}")
            publish_history._trim(publish_history._path("me"))
            publish_history.record_ack("me", "after-trim")
            self.assertEqual([event["job_id"] for event in publish_history.load("me")], ["job-3", "job-4", "after-trim"])

    def test_router_recovery_and_dismiss(self):
        self.crash_after_first()
        self.assertEqual(workspace_router.command("me", "recovery", {})["recovery"]["job_id"], "job-1")
        with self.assertRaises(ValueError):
            workspace_router.command("me", "recovery_ack", {"job_id": ""})
        workspace_router.command("me", "recovery_ack", {"job_id": "job-1"})
        self.assertIsNone(workspace_router.command("me", "recovery", {})["recovery"])


class NetworkWaitTests(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        for item in (patch.object(publish_history, "_path", side_effect=lambda owner: root / f"{owner}.jsonl"),
                     patch.object(workspace_router, "_rest"),
                     patch.object(workspace_router, "NETWORK_WAIT_LIMIT", 3)):
            item.start()
            self.addCleanup(item.stop)
        self.video = Path(__file__)

    def plan(self):
        fingerprint = {"size": self.video.stat().st_size, "mtime_ns": self.video.stat().st_mtime_ns}
        return [{"filename": "clip.mp4", "platform": "youtube", "account_id": account, "account_name": account,
                 "connection": "browser", "schedule_time": "2030-01-01 09:00", "scheduled_for": "2030-01-01T09:00:00+07:00",
                 "content": {name: {"title": "T", "description": "D"} for name in publish_history.PLATFORMS},
                 "profile": "p", "file_fingerprint": fingerprint} for account in ("a", "b")]

    def run_job(self, online, clock=None):
        job = {"id": "job", "status": "running", "targets": []}
        patches = [patch.dict(sys.modules, {"main": SimpleNamespace(set_batch_state=Mock())}),
                   patch("core.batch_control.is_stop_requested", return_value=False),
                   patch.object(workspace_router, "safe_video", return_value=self.video),
                   patch.object(workspace_router, "_online", side_effect=online),
                   patch("core.batch_manager.run_batch_task_v2", return_value=[{"status": "success"}]),
                   patch("core.posting_pace.gap_seconds", return_value=0)]
        if clock:
            patches.append(patch.object(workspace_router.time, "monotonic", side_effect=clock))
        for item in patches:
            item.start()
        try:
            workspace_router._run(job, self.plan(), "me")
        finally:
            for item in reversed(patches):
                item.stop()
        return job

    def test_waits_for_the_network_then_continues(self):
        answers = iter([True, False, False, True])
        job = self.run_job(lambda platform: next(answers))
        self.assertEqual([row["status"] for row in job["targets"]], ["submitted_unverified", "submitted_unverified"])
        self.assertEqual(job["status"], "completed")
        self.assertNotIn("waiting_network", job)

    def test_offline_past_the_limit_stops_and_leaves_the_rest_not_run(self):
        answers = iter([True, False, False, False, False, False])
        ticks = iter(range(0, 1000))
        job = self.run_job(lambda platform: next(answers), clock=lambda: next(ticks))
        self.assertEqual([row["status"] for row in job["targets"]], ["submitted_unverified", "not_run"])
        self.assertEqual((job["status"], job.get("stop_reason")), ("stopped", "offline"))
        statuses = [event["status"] for event in publish_history.load("me") if event["type"] == "target"]
        self.assertNotIn("failed", statuses)

    def test_browser_actions_have_a_finite_default_timeout(self):
        from engines import base_engine
        self.assertEqual(base_engine.DEFAULT_ACTION_TIMEOUT_MS, 300000)
        source = Path(base_engine.__file__).read_text(encoding="utf-8")
        self.assertNotIn("set_default_timeout(0)", source)
        self.assertNotIn("set_default_navigation_timeout(0)", source)


if __name__ == "__main__":
    unittest.main()
