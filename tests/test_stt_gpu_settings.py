import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import stt_gpu_settings, stt_model_settings


class GpuSettingsTests(unittest.TestCase):
    def test_settings_persist_without_erasing_model(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "ggml-medium.bin"
            model.write_bytes(b"a" * (1024 * 1024 + 1))
            settings = Path(folder) / "settings.json"
            with patch.object(stt_gpu_settings, "SETTINGS_FILE", settings), patch.object(stt_model_settings, "SETTINGS_FILE", settings):
                stt_model_settings.save_model_path(str(model))
                stt_gpu_settings.save_gpu({"implementation": "gpu", "adapter": "NVIDIA GeForce RTX 2050", "shader": "wave32", "matrix": "no_reshape"})
                self.assertEqual(stt_gpu_settings.read_gpu()["adapter"], "NVIDIA GeForce RTX 2050")
                stt_model_settings.save_model_path(str(model))
                payload = json.loads(settings.read_text(encoding="utf-8"))
                self.assertEqual(payload["gpu"]["matrix"], "no_reshape")
                self.assertEqual(payload["model_path"], str(model))

    def test_invalid_flags_rejected(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(stt_gpu_settings, "SETTINGS_FILE", Path(folder) / "settings.json"):
            with self.assertRaises(ValueError):
                stt_gpu_settings.save_gpu({"shader": "invalid"})
            with self.assertRaises(ValueError):
                stt_gpu_settings.save_gpu({"adapter": "gpu\nline"})
            self.assertFalse(stt_gpu_settings.SETTINGS_FILE.exists())


if __name__ == "__main__":
    unittest.main()
