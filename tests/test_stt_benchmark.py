import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import local_stt

class STTBenchmarkTests(unittest.TestCase):
    def test_duration_probe_without_binary(self):
        with patch.dict(local_stt.os.environ, {"FFPROBE_PATH": "", "FFMPEG_PATH": ""}), patch.object(local_stt.shutil, "which", return_value=None):
            self.assertIsNone(local_stt._audio_duration_seconds(Path("no-video.mp4")))

    def test_duration_probe_uses_first_valid_duration(self):
        mocked = subprocess.CompletedProcess([], 0, "12.5\n12.5\n", "")
        with patch.dict(local_stt.os.environ, {"FFPROBE_PATH": "ffprobe.exe"}), patch.object(local_stt.subprocess, "run", return_value=mocked) as run:
            self.assertEqual(local_stt._audio_duration_seconds(Path("sample.mp4")), 12.5)
            self.assertIn("CREATE_NO_WINDOW", dir(local_stt.subprocess)) if local_stt.os.name == "nt" else None
            self.assertTrue(run.called)

    def test_duration_probe_failure_does_not_break_stt(self):
        with patch.dict(local_stt.os.environ, {"FFPROBE_PATH": "ffprobe.exe"}), patch.object(local_stt.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffprobe", 8)):
            self.assertIsNone(local_stt._audio_duration_seconds(Path("sample.mp4")))

if __name__ == "__main__":
    unittest.main()
