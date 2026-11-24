import json
import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from core import whisper_worker


class WorkerReuseTests(unittest.TestCase):
    def tearDown(self):
        with patch.object(whisper_worker, "_close_worker"):
            whisper_worker._PROCESS = None
            whisper_worker._MESSAGES = None
            whisper_worker._WORKER_KEY = None

    def test_reuses_loaded_model_across_video_requests(self):
        messages = queue.Queue()
        messages.put({"ok": True, "transcription_ms": 20})
        messages.put({"ok": True, "transcription_ms": 30})
        process = MagicMock()
        process.poll.return_value = None
        process.stdin = MagicMock()
        gpu = {"adapter": "", "shader": "default", "matrix": "default"}
        with patch.object(whisper_worker, "_start_worker") as start, \
             patch.object(whisper_worker, "read_gpu", return_value=gpu):
            whisper_worker._PROCESS = process
            whisper_worker._MESSAGES = messages
            whisper_worker._WORKER_KEY = ("model.bin", "", "", "default", "default")
            a = whisper_worker.transcribe("model.bin", "a.mp4", "a.txt", language="vi")
            b = whisper_worker.transcribe("model.bin", "b.mp4", "b.txt", language="en")
            start.assert_not_called()
        self.assertEqual((a["transcription_ms"], b["transcription_ms"]), (20, 30))
        sent = [json.loads(call.args[0]) for call in process.stdin.write.call_args_list]
        self.assertEqual([m["video"] for m in sent], ["a.mp4", "b.mp4"])
        self.assertEqual([m["language"] for m in sent], ["vi", "en"])

    def test_missing_language_never_reuses_previous_language(self):
        with patch.object(whisper_worker, "_start_worker") as start:
            with self.assertRaises(ValueError):
                whisper_worker.transcribe("model.bin", "b.mp4", "b.txt")
            start.assert_not_called()

    def test_worker_script_is_bundled_in_native_spec(self):
        spec = Path(__file__).resolve().parents[1] / "AutoPost_Pro_Native_Beta.spec"
        self.assertIn("whisperps_worker.ps1", spec.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
