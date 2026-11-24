import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import excel_utils, local_stt


class VideoDiscoveryAndSttTests(unittest.TestCase):
    def test_new_videos_are_listed_even_without_excel_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "new video.mp4").write_bytes(b"")
            (path / "ignored.txt").write_text("data")
            with patch.object(excel_utils, "UPLOADS_DIR", str(path)), patch.object(
                excel_utils, "load_video_scripts", return_value={}
            ):
                videos = excel_utils.list_upload_videos()
            self.assertEqual([(item.filename, item.script) for item in videos],
                             [("new video.mp4", "")])

    def test_existing_excel_scripts_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "original.mp4").write_bytes(b"")
            with patch.object(excel_utils, "UPLOADS_DIR", str(path)), patch.object(
                excel_utils, "load_video_scripts", return_value={"original.mp4": "kept"}
            ):
                videos = excel_utils.list_upload_videos()
            self.assertEqual(videos[0].script, "kept")

    def test_stt_does_not_accept_parent_directory(self):
        for name in ["../a.mp4", "nested/a.mp4", "", "a.txt"]:
            with self.subTest(filename=name), self.assertRaises(ValueError):
                local_stt.transcribe_video(name)

    def test_no_external_execution_without_engine(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "demo.mp4").write_bytes(b"")
            with patch.object(local_stt, "UPLOADS_DIR", str(path)), patch.object(
                local_stt, "stt_status", return_value={"ready": False}
            ), patch.object(local_stt.subprocess, "run") as run:
                with self.assertRaises(RuntimeError):
                    local_stt.transcribe_video("demo.mp4")
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
