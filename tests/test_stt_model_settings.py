"""Tests for local STT model selection; never touch the user's settings."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import stt_model_settings


class SttModelSettingsTests(unittest.TestCase):
    def test_save_and_load_model_without_copying_model(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            model = base / "ggml-medium.bin"
            model.write_bytes(b"x" * (1024 * 1024 + 1))
            settings = base / "settings.json"
            with patch.object(stt_model_settings, "SETTINGS_FILE", settings), patch.dict(
                stt_model_settings.os.environ, {"WHISPER_MODEL_PATH": ""}, clear=False
            ):
                self.assertEqual(stt_model_settings.save_model_path(str(model)), model)
                self.assertEqual(stt_model_settings.model_path(), model)
                self.assertEqual(json.loads(settings.read_text(encoding="utf-8"))["model_path"], str(model))
                self.assertEqual(model.stat().st_size, 1024 * 1024 + 1)

    def test_invalid_model_is_not_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            settings = base / "settings.json"
            model = base / "notes.txt"
            model.write_bytes(b"x" * (1024 * 1024 + 1))
            with patch.object(stt_model_settings, "SETTINGS_FILE", settings):
                with self.assertRaises(ValueError):
                    stt_model_settings.save_model_path(str(model))
                self.assertFalse(settings.exists())

    def test_environment_fallback_works_without_saved_model(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
            stt_model_settings, "SETTINGS_FILE", Path(folder) / "no-settings.json"
        ), patch.dict(stt_model_settings.os.environ, {"WHISPER_MODEL_PATH": "C:\\other\\model.bin"}):
            self.assertEqual(str(stt_model_settings.model_path()), "C:\\other\\model.bin")

    def test_saved_selection_overrides_environment_default(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "settings.json"
            config.write_text(json.dumps({"model_path": "C:\\selected\\ggml-medium.bin"}), encoding="utf-8")
            with patch.object(stt_model_settings, "SETTINGS_FILE", config), patch.dict(
                stt_model_settings.os.environ, {"WHISPER_MODEL_PATH": "C:\\other\\model.bin"}
            ):
                self.assertEqual(str(stt_model_settings.model_path()), "C:\\selected\\ggml-medium.bin")


if __name__ == "__main__":
    unittest.main()
