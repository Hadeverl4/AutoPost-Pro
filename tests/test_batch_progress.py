import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.batch_manager import _run_platform_step
from main import (
    get_batch_state,
    initialize_batch_progress,
    run_batch_with_state,
    set_batch_state,
    update_batch_progress,
)


class BatchProgressStateTests(unittest.TestCase):
    def tearDown(self):
        initialize_batch_progress([])
        set_batch_state("idle", "reset")

    def test_video_and_platform_progress_lifecycle(self):
        batch = [
            SimpleNamespace(
                filename="video-a.mp4",
                schedule_time="2099-01-01 12:00",
                platforms=["youtube", "tiktok"],
            )
        ]
        initialize_batch_progress(batch)

        initial = get_batch_state()
        self.assertEqual(initial["total_videos"], 1)
        self.assertEqual(initial["completed_videos"], 0)
        self.assertEqual(initial["videos"][0]["status"], "queued")
        self.assertEqual(
            initial["videos"][0]["platforms"]["youtube"]["status"],
            "pending",
        )

        update_batch_progress(
            "video_start",
            {"filename": "video-a.mp4", "index": 0, "total": 1},
        )
        update_batch_progress(
            "platform_start",
            {
                "filename": "video-a.mp4",
                "platform": "youtube",
                "started_at": "2099-01-01T12:00:00",
            },
        )
        update_batch_progress(
            "platform_success",
            {
                "filename": "video-a.mp4",
                "platform": "youtube",
                "finished_at": "2099-01-01T12:00:10",
                "duration": "10s",
            },
        )
        update_batch_progress(
            "platform_error",
            {
                "filename": "video-a.mp4",
                "platform": "tiktok",
                "finished_at": "2099-01-01T12:00:20",
                "duration": "10s",
                "error": "synthetic failure",
            },
        )
        update_batch_progress(
            "video_done",
            {
                "filename": "video-a.mp4",
                "status": "completed_with_errors",
                "duration": "20s",
            },
        )

        state = get_batch_state()
        video = state["videos"][0]
        self.assertEqual(video["status"], "completed_with_errors")
        self.assertEqual(video["platforms"]["youtube"]["status"], "success")
        self.assertEqual(video["platforms"]["tiktok"]["status"], "error")
        self.assertEqual(
            video["platforms"]["tiktok"]["error"],
            "synthetic failure",
        )
        self.assertEqual(state["completed_videos"], 1)
        self.assertIsNone(state["current_video"])

    def test_failed_batch_marks_running_video_failed(self):
        batch = [
            SimpleNamespace(
                filename="video-a.mp4",
                schedule_time="2099-01-01 12:00",
                platforms=["youtube"],
            ),
            SimpleNamespace(
                filename="video-b.mp4",
                schedule_time="2099-01-01 13:00",
                platforms=["youtube"],
            ),
        ]
        initialize_batch_progress(batch)
        set_batch_state("running", "running")
        update_batch_progress(
            "video_start",
            {"filename": "video-a.mp4", "index": 0, "total": 2},
        )

        set_batch_state("failed", "browser failed")
        state = get_batch_state()

        self.assertEqual(state["videos"][0]["status"], "failed")
        self.assertEqual(state["videos"][1]["status"], "queued")
        self.assertIsNone(state["current_video"])

    def test_ai_recovery_clears_error_and_supplies_recovered_content(self):
        initialize_batch_progress([SimpleNamespace(filename="retry.mp4", schedule_time="2099-01-01 12:00", platforms=["youtube"])])
        update_batch_progress("ai_error", {"filename": "retry.mp4", "error": "Temporary failure"})
        self.assertEqual(get_batch_state()["videos"][0]["ai_status"], "error")
        update_batch_progress("ai_start", {"filename": "retry.mp4"})
        video = get_batch_state()["videos"][0]
        self.assertEqual(video["ai_status"], "running")
        self.assertIsNone(video["error"])
        recovered = {"youtube": {"title": "Keep title", "description": "Recovered description"}}
        update_batch_progress("ai_success", {"filename": "retry.mp4", "content": recovered})
        video = get_batch_state()["videos"][0]
        self.assertEqual(video["ai_status"], "success")
        self.assertEqual(video["content"], recovered)
        self.assertIsNone(video["error"])
        self.assertEqual(get_batch_state()["completed_videos"], 0)

    def test_get_batch_state_returns_deep_copy(self):
        batch = [
            SimpleNamespace(
                filename="video-a.mp4",
                schedule_time="2099-01-01 12:00",
                platforms=["youtube"],
            )
        ]
        initialize_batch_progress(batch)

        snapshot = get_batch_state()
        snapshot["videos"][0]["status"] = "tampered"

        self.assertEqual(get_batch_state()["videos"][0]["status"], "queued")

    def test_batch_summary_reports_completed_with_errors_when_ai_skips_video(self):
        batch = [
            SimpleNamespace(
                filename="video-a.mp4",
                schedule_time="2099-01-01 12:00",
                platforms=["youtube"],
            )
        ]
        initialize_batch_progress(batch)
        set_batch_state("running", "running")

        with patch("main.send_telegram_message") as send_message:
            run_batch_with_state(
                lambda _batch: {
                    "ready_count": 0,
                    "ai_failed_count": 1,
                    "ai_failures": [{"filename": "video-a.mp4"}],
                },
                batch,
            )

        state = get_batch_state()
        self.assertEqual(state["status"], "completed_with_errors")
        self.assertIsNotNone(state["finished_at"])
        self.assertIn("1 video", state["message"])
        send_message.assert_called_once()

    def test_batch_summary_reports_completed_when_no_partial_error_exists(self):
        batch = [
            SimpleNamespace(
                filename="video-a.mp4",
                schedule_time="2099-01-01 12:00",
                platforms=["youtube"],
            )
        ]
        initialize_batch_progress(batch)
        set_batch_state("running", "running")

        with patch("main.send_telegram_message") as send_message:
            run_batch_with_state(
                lambda _batch: {
                    "ready_count": 1,
                    "ai_failed_count": 0,
                    "ai_failures": [],
                },
                batch,
            )

        state = get_batch_state()
        self.assertEqual(state["status"], "completed")
        self.assertIsNotNone(state["finished_at"])
        send_message.assert_called_once()


class BatchManagerProgressCallbackTests(unittest.TestCase):
    def test_platform_step_emits_start_and_success(self):
        events = []
        results = []

        _run_platform_step(
            results,
            "video.mp4",
            "YouTube",
            lambda: None,
            lambda event, payload: events.append((event, payload)),
            "youtube",
        )

        self.assertEqual([event for event, _ in events], [
            "platform_start",
            "platform_success",
        ])
        self.assertEqual(results[0]["status"], "success")
        self.assertEqual(events[-1][1]["platform"], "youtube")

    def test_platform_step_emits_error_without_raising(self):
        events = []
        results = []

        def fail():
            raise RuntimeError("synthetic platform error")

        _run_platform_step(
            results,
            "video.mp4",
            "TikTok",
            fail,
            lambda event, payload: events.append((event, payload)),
            "tiktok",
        )

        self.assertEqual([event for event, _ in events], [
            "platform_start",
            "platform_error",
        ])
        self.assertEqual(results[0]["status"], "error")
        self.assertIn("synthetic platform error", events[-1][1]["error"])


if __name__ == "__main__":
    unittest.main()
