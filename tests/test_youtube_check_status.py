import unittest

from engines.youtube_engine import classify_youtube_check_status


class YouTubeCheckStatusTests(unittest.TestCase):
    def test_vietnamese_completed_status_is_not_mistaken_for_checking(self):
        status = "Đã kiểm tra xong. Không phát hiện vấn đề nào."
        self.assertEqual(classify_youtube_check_status(status), "complete")

    def test_english_completed_status_is_complete(self):
        self.assertEqual(
            classify_youtube_check_status("Checks complete. No issues found."),
            "complete",
        )

    def test_active_vietnamese_check_is_checking(self):
        self.assertEqual(
            classify_youtube_check_status("Video vẫn đang kiểm tra. Còn lại 2 phút."),
            "checking",
        )

    def test_active_english_processing_is_checking(self):
        self.assertEqual(
            classify_youtube_check_status("Processing video. 2 minutes remaining."),
            "checking",
        )

    def test_copyright_status_is_detected_before_generic_completion(self):
        self.assertEqual(
            classify_youtube_check_status(
                "Checks complete. Copyright-protected content found."
            ),
            "copyright",
        )

    def test_empty_or_unrecognized_status_is_unknown(self):
        self.assertEqual(classify_youtube_check_status(""), "unknown")
        self.assertEqual(
            classify_youtube_check_status("Upload details are ready."),
            "unknown",
        )


if __name__ == "__main__":
    unittest.main()
