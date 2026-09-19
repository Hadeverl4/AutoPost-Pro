import unittest
from unittest.mock import patch

from core.ai_service import AIGenerationError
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


if __name__ == "__main__":
    unittest.main()
