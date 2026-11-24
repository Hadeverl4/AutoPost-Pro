"""Local Whisper model reference, never copies/uploads model binaries."""
import json
import os
from pathlib import Path

from core.runtime_paths import data_path

SETTINGS_FILE = Path(data_path("core", "stt_model_settings.json"))
DEFAULT_MODEL = Path(data_path("models", "ggml-medium.bin"))


def model_path():
    try:
        payload = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        saved = payload.get("model_path")
        if isinstance(saved, str) and saved.strip():
            return Path(saved)
    except (OSError, ValueError, TypeError):
        pass
    override = os.environ.get("WHISPER_MODEL_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_MODEL


def validate_model_path(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Chưa chọn file model.")
    path = Path(value.strip().strip('"')).expanduser().resolve()
    if path.suffix.lower() != ".bin" or not path.is_file():
        raise ValueError("Vui lòng chọn file model .bin đang tồn tại.")
    if path.stat().st_size < 1024 * 1024:
        raise ValueError("File model quá nhỏ hoặc không hợp lệ.")
    return path


def save_model_path(value):
    path = validate_model_path(value)
    try:
        existing = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            existing = {}
    except (OSError, ValueError):
        existing = {}
    existing["model_path"] = str(path)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    try:
        temp.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")
        os.replace(str(temp), str(SETTINGS_FILE))
    finally:
        if temp.exists():
            temp.unlink()
    return path
