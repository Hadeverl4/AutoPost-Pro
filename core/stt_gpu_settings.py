"""WhisperPS GPU preferences; no device selection required by default."""
import json
import os
from pathlib import Path
from core.stt_model_settings import SETTINGS_FILE

DEFAULTS = {"implementation": "gpu", "adapter": "", "shader": "default", "matrix": "default"}
ALLOWED = {"implementation": ("gpu",), "shader": ("default", "wave32", "wave64"),
           "matrix": ("default", "no_reshape", "reshape")}


def read_gpu():
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        selected = data.get("gpu", {})
        return {**DEFAULTS, **{k: v for k, v in selected.items() if k in DEFAULTS}} if isinstance(selected, dict) else dict(DEFAULTS)
    except (OSError, ValueError, TypeError):
        return dict(DEFAULTS)


def save_gpu(config):
    if not isinstance(config, dict) or any(config.get(k, DEFAULTS[k]) not in vals for k, vals in ALLOWED.items()):
        raise ValueError("Cấu hình GPU không hợp lệ.")
    adapter = config.get("adapter", "")
    if not isinstance(adapter, str) or len(adapter) > 180 or any(ord(ch) < 32 for ch in adapter):
        raise ValueError("Tên GPU không hợp lệ.")
    saved = {k: config.get(k, v) for k, v in DEFAULTS.items()}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["gpu"] = saved
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(SETTINGS_FILE))
    finally:
        if tmp.exists():
            tmp.unlink()
    return saved
