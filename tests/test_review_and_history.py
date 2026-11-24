"""Content approval (TF-IDF score gate) and durable publish history/statistics. Local files only."""
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import content_review, publish_history, workspace_router
from core import workspace_accounts as store


# Scores must not depend on the scripts saved on this machine (core/video_drafts.json):
# the library corpus is switched off here; tests that need one build it themselves.
_CORPUS_PATCHES = []


def setUpModule():
    from unittest.mock import patch as _patch
    _CORPUS_PATCHES[:] = [_patch("core.content_quality.corpus.library_corpus", return_value=None),
                          _patch("core.content_quality.router.library_corpus", return_value=None)]
    for item in _CORPUS_PATCHES:
        item.start()


def tearDownModule():
    for item in _CORPUS_PATCHES:
        item.stop()


PLATFORMS = ["youtube", "tiktok", "facebook", "instagram", "x", "threads"]
SCRIPT = ("Giới thiệu máy pha cà phê mini cầm tay, pin sạc USB, pha espresso trong 3 phút, "
          "phù hợp dân văn phòng và đi du lịch.")


def content(youtube_title="Máy pha cà phê mini cầm tay pha espresso 3 phút",
            youtube_desc="Máy pha cà phê mini cầm tay, pin sạc USB, pha espresso trong 3 phút cho dân văn phòng và du lịch."):
    value = {name: {"title": "", "description": ""} for name in PLATFORMS}
    value["youtube"] = {"title": youtube_title, "description": youtube_desc}
    return value


def video(name="clip.mp4", **kwargs):
    return {"filename": name, "content": content(**kwargs), "script": SCRIPT,
            "targets": [{"platform": "youtube", "account_id": "a"}]}


class TempStores(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for module, folder in ((content_review, "reviews"), (publish_history, "history")):
            patcher = patch.object(module, "_path", side_effect=lambda owner, folder=folder: self.root / folder / f"{owner}.data")
            patcher.start()
            self.addCleanup(patcher.stop)


class ContentReviewTests(TempStores):
    def test_review_scores_with_tfidf_and_approval_follows_content(self):
        first = content_review.review("me", [video()])[0]
        self.assertEqual(first["state"], "pending")
        self.assertGreaterEqual(first["quality"]["overall"], content_review.LOW_SCORE)
        self.assertIn(first["quality"]["band"], {"fair", "good"})

        approved = content_review.approve("me", [video()])[0]
        self.assertEqual(approved["state"], "approved")
        content_review.require_approved("me", [video()])

        edited = video(youtube_desc="Một mô tả khác hẳn.")
        self.assertEqual(content_review.review("me", [edited])[0]["state"], "changed")
        with self.assertRaisesRegex(ValueError, "chưa duyệt"):
            content_review.require_approved("me", [edited])

    def test_low_score_needs_explicit_confirmation(self):
        weak = video(youtube_title="Xem ngay", youtube_desc="Đăng bài hôm nay nhé mọi người")
        score = content_review.review("me", [weak])[0]["quality"]
        self.assertEqual(score["band"], "poor")
        with self.assertRaisesRegex(ValueError, "điểm chất lượng"):
            content_review.approve("me", [weak])
        result = content_review.approve("me", [weak], confirm_low=["clip.mp4"])[0]
        self.assertEqual(result["state"], "approved")
        self.assertTrue(result["low_score_confirmed"])

    def test_without_script_review_has_no_score_but_can_be_approved(self):
        bare = {**video(), "script": ""}
        self.assertIsNone(content_review.review("me", [bare])[0]["quality"])
        self.assertEqual(content_review.approve("me", [bare])[0]["state"], "approved")

    def test_owners_and_bad_names_are_isolated(self):
        content_review.approve("me", [video()])
        with self.assertRaises(ValueError):
            content_review.require_approved("other", [video()])
        with self.assertRaises(ValueError):
            content_review.review("me", [{**video(), "filename": "../x.mp4"}])

    def test_start_is_refused_until_content_is_approved(self):
        from core.config import Config
        plan = [{"filename": "clip.mp4", "platform": "youtube", "content": content(),
                 "compatibility": {"status": "passed"}, "confirmed": False}]
        payload = {"request_id": str(uuid.uuid4()), "videos": [video()]}
        with patch.object(store, "plan_targets", return_value=plan), \
             patch.object(Config, "PUBLISH_EXECUTION_ENABLED", True), \
             patch.dict("os.environ", {"AUTOPOST_NATIVE_PREVIEW": "0"}), \
             patch.object(workspace_router.threading, "Thread") as thread:
            with self.assertRaisesRegex(ValueError, "chưa duyệt"):
                workspace_router.command("me", "start", payload)
            thread.assert_not_called()

    def test_router_review_and_approve_actions(self):
        with patch.object(store, "account", return_value={"platform": "youtube"}):
            reviews = workspace_router.command("me", "review_content", {"videos": [
                {**video(), "targets": [{"account_id": "a"}]}]})["reviews"]
            self.assertEqual(reviews[0]["state"], "pending")
            approved = workspace_router.command("me", "approve_content", {"videos": [video()]})["reviews"]
        self.assertEqual(approved[0]["state"], "approved")


class PublishHistoryTests(TempStores):
    def test_statistics_by_platform_mode_and_interrupted_jobs(self):
        publish_history.record_job("me", "job-1", 3)
        publish_history.record_target("me", "job-1", {"filename": "a.mp4", "platform": "youtube", "account_name": "Kênh A",
                                                      "status": "published", "url": "https://youtu.be/a"}, "api", 12.0)
        publish_history.record_target("me", "job-1", {"filename": "b.mp4", "platform": "tiktok", "account_name": "TT",
                                                      "status": "failed", "error": "Phiên hết hạn"}, "browser", 40.0)
        publish_history.record_target("me", "job-1", {"status": "running"}, "browser")  # Not final: ignored.

        running = publish_history.stats("me", active_job_ids=["job-1"])
        self.assertEqual(running["totals"]["interrupted"], 0)

        result = publish_history.stats("me")
        totals = result["totals"]
        self.assertEqual((totals["total"], totals["success"], totals["failed"], totals["interrupted"]), (3, 1, 1, 1))
        self.assertEqual(totals["success_rate"], 33.3)
        self.assertEqual(result["modes"]["api"]["average_seconds"], 12.0)
        self.assertEqual(result["modes"]["browser"]["failed"], 1)
        self.assertEqual(list(result["platforms"]), ["youtube", "tiktok"])
        self.assertEqual(result["recent_failures"][0]["error"], "Phiên hết hạn")
        self.assertEqual(result["interrupted_jobs"][0]["missing"], 1)
        self.assertEqual(len(result["daily"]), 7)
        self.assertEqual(result["daily"][-1]["total"], 2)

    def test_torn_line_is_skipped_and_empty_history_is_valid(self):
        self.assertEqual(publish_history.stats("me")["totals"]["success_rate"], None)
        publish_history.record_job("me", "job-1", 1)
        with (self.root / "history" / "me.data").open("a", encoding="utf-8") as stream:
            stream.write('{"type": "target", "job_')
        self.assertEqual(len(publish_history.load("me")), 1)

    def test_run_records_each_target_and_not_run_rows(self):
        import core.batch_manager  # noqa: F401  Load before sys.modules is patched (native extensions load once).
        plan = [{"filename": "clip.mp4", "platform": "youtube", "account_id": "a", "account_name": "A",
                 "connection": "browser", "schedule_time": "x", "scheduled_for": "2030-01-01T09:00:00+07:00",
                 "content": {}, "profile": "p"}] * 2
        job = {"id": "job-9", "status": "running", "targets": []}
        requested = Mock(return_value=False)

        def interrupt_running_target(_filename):
            requested.return_value = True
            raise ValueError("Interrupted during upload")

        with patch.dict(sys.modules, {"main": SimpleNamespace(set_batch_state=Mock())}), \
             patch("core.batch_control.is_stop_requested", requested), \
             patch.object(workspace_router, "safe_video", side_effect=interrupt_running_target), \
             patch.object(workspace_router, "_online", return_value=True):
            workspace_router._run(job, plan, "me")
        events = [event for event in publish_history.load("me") if event["type"] == "target"]
        self.assertEqual([event["status"] for event in events], ["stopped", "not_run"])
        self.assertTrue(all(event["job_id"] == "job-9" for event in events))

    def test_router_stats_action(self):
        publish_history.record_job("me", "job-1", 1)
        stats = workspace_router.command("me", "stats", {})["stats"]
        self.assertEqual(stats["totals"]["jobs"], 1)
        self.assertEqual(stats["totals"]["interrupted"], 1)


if __name__ == "__main__":
    unittest.main()
