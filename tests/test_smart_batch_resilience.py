import unittest
from unittest.mock import patch

from core.ai_service import AIGenerationError
from core.batch_control import BatchStoppedError
from core.batch_manager import smart_prepare_and_run_task
from core.models import BatchItem, PlatformContent, SocialContent


def make_content(youtube_title="", youtube_description=""):
    blank = PlatformContent(title="", description="")
    return SocialContent(
        youtube=PlatformContent(
            title=youtube_title,
            description=youtube_description,
        ),
        tiktok=blank.model_copy(deep=True),
        facebook=blank.model_copy(deep=True),
        instagram=blank.model_copy(deep=True),
        x=blank.model_copy(deep=True),
        threads=blank.model_copy(deep=True),
    )


class SmartBatchResilienceTests(unittest.TestCase):
    def setUp(self):
        for target, value in [("load_drafts", {}), ("save_draft", {})]:
            patcher = patch("core.batch_manager." + target, return_value=value)
            setattr(self, target, patcher.start())
            self.addCleanup(patcher.stop)

    @patch("core.batch_manager.build_violation_message", return_value=None)
    @patch("core.batch_manager._sleep_interruptible", return_value=None)
    @patch("core.batch_manager.run_batch_task_v2")
    @patch("core.batch_manager.load_video_scripts", return_value={"needs-ai.mp4": "script"})
    @patch("core.batch_manager.generate_content_sync")
    def test_transient_ai_failure_skips_only_that_video(
        self,
        generate,
        _scripts,
        run_batch,
        _sleep,
        _policy,
    ):
        generate.side_effect = AIGenerationError(
            "provider overloaded",
            3,
            2000,
            error_code="PROVIDER_TEMPORARY",
            model_name="gemini-3.1-flash-lite",
        )
        failed = BatchItem(
            filename="needs-ai.mp4",
            schedule_time="2099-01-01 12:00",
            content=make_content(),
            platforms=["youtube"],
            meta_targets=[],
        )
        ready = BatchItem(
            filename="ready.mp4",
            schedule_time="2099-01-01 13:00",
            content=make_content("Ready title", "Ready description"),
            platforms=["youtube"],
            meta_targets=[],
        )

        summary = smart_prepare_and_run_task(
            [failed, ready],
            "Prompt {video_script}",
            click_post=False,
        )

        self.assertEqual(summary["ready_count"], 1)
        self.assertEqual(summary["ai_failed_count"], 1)
        self.assertEqual(summary["ai_failures"][0]["filename"], "needs-ai.mp4")
        self.assertEqual(generate.call_count, 2)  # bounded return to the failed video
        run_batch.assert_called_once()
        forwarded_batch = run_batch.call_args.args[0]
        self.assertEqual([item.filename for item in forwarded_batch], ["ready.mp4"])

    @patch("core.batch_manager.build_violation_message", return_value=None)
    @patch("core.batch_manager.run_batch_task_v2")
    @patch("core.batch_manager.load_video_scripts", return_value={"needs-ai.mp4": "script"})
    @patch("core.batch_manager.generate_content_sync")
    def test_auth_failure_stops_entire_smart_batch(
        self,
        generate,
        _scripts,
        run_batch,
        _policy,
    ):
        generate.side_effect = AIGenerationError(
            "key rejected",
            1,
            100,
            error_code="AUTH_OR_PERMISSION",
            model_name="gemini-3.5-flash",
        )
        item = BatchItem(
            filename="needs-ai.mp4",
            schedule_time="2099-01-01 12:00",
            content=make_content(),
            platforms=["youtube"],
            meta_targets=[],
        )

        with self.assertRaises(AIGenerationError):
            smart_prepare_and_run_task(
                [item],
                "Prompt {video_script}",
                click_post=False,
            )

        run_batch.assert_not_called()

    @patch("core.batch_manager.build_violation_message", return_value=None)
    @patch("core.batch_manager._sleep_interruptible")
    @patch("core.batch_manager.run_batch_task_v2")
    @patch("core.batch_manager.load_video_scripts", return_value={})
    @patch("core.batch_manager.generate_content_sync")
    def test_recovers_after_next_video_and_preserves_partial_content(self, generate, scripts, publish, sleep, policy):
        first = BatchItem(filename="first.mp4", schedule_time="2099-01-01 12:00", content=make_content(), platforms=["youtube"])
        second = BatchItem(filename="second.mp4", schedule_time="2099-01-01 13:00", content=make_content(), platforms=["youtube"])
        calls = []
        self.load_drafts.return_value = {"first.mp4": {"script": "Local STT script", "yt_title": "Saved user title"}}
        def response(video, prompt):
            calls.append(video.filename)
            if video.filename == "first.mp4":
                self.assertEqual(video.script, "Local STT script")
            if calls == ["first.mp4"]:
                return make_content("Preserved partial title", "")
            return make_content("New title", "Recovered description")
        generate.side_effect = response
        events = []
        summary = smart_prepare_and_run_task([first, second], "prompt", click_post=False,
                                            progress_callback=lambda event, payload: events.append((event, payload)))
        self.assertEqual(calls, ["first.mp4", "second.mp4", "first.mp4"])
        self.assertEqual(summary["ready_count"], 2)
        self.assertEqual(summary["ai_failed_count"], 0)
        self.assertEqual(first.content.youtube.title, "Preserved partial title")
        self.assertEqual(first.content.youtube.description, "Recovered description")
        self.assertEqual([item.filename for item in publish.call_args.args[0]], ["first.mp4", "second.mp4"])
        self.assertTrue(any(event == "ai_error" for event, _ in events))
        self.assertTrue(any(event == "ai_success" and payload.get("content") for event, payload in events))
        first_saved = [call.args[1] for call in self.save_draft.call_args_list if call.args[0] == "first.mp4"]
        self.assertTrue(first_saved)
        self.assertTrue(all("yt_title" not in fields for fields in first_saved))

    @patch("core.batch_manager.build_violation_message", return_value=None)
    @patch("core.batch_manager._sleep_interruptible", return_value=None)
    @patch("core.batch_manager.run_batch_task_v2")
    @patch("core.batch_manager.load_video_scripts", return_value={})
    @patch("core.batch_manager.generate_content_sync", side_effect=ValueError("incomplete AI response"))
    def test_exhausted_recovery_never_publishes_incomplete_content(self, generate, scripts, publish, sleep, policy):
        item = BatchItem(filename="failed.mp4", schedule_time="2099-01-01 12:00", content=make_content(), platforms=["youtube"])
        with self.assertRaisesRegex(RuntimeError, "Khong co video"):
            smart_prepare_and_run_task([item], "prompt", click_post=False)
        self.assertEqual(generate.call_count, 2)
        publish.assert_not_called()

    @patch("core.batch_manager.build_violation_message", return_value=None)
    @patch("core.batch_manager._sleep_interruptible", side_effect=BatchStoppedError("stopped"))
    @patch("core.batch_manager.run_batch_task_v2")
    @patch("core.batch_manager.load_video_scripts", return_value={})
    @patch("core.batch_manager.generate_content_sync", side_effect=ValueError("temporary"))
    def test_stop_during_recovery_prevents_generation_and_publishing(self, generate, scripts, publish, sleep, policy):
        item = BatchItem(filename="stop.mp4", schedule_time="2099-01-01 12:00", content=make_content(), platforms=["youtube"])
        with self.assertRaises(BatchStoppedError):
            smart_prepare_and_run_task([item], "prompt", click_post=False)
        self.assertEqual(generate.call_count, 1)
        publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
