import json
import os
import tempfile
import threading
from pathlib import Path

from core.runtime_paths import config_path


SETTINGS_PATH = config_path("ai_settings.json")
DEFAULT_MODEL = "gemini-3.5-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.1-flash-lite"
DEFAULT_TERTIARY_MODEL = "gemini-3.8-flash"
DEFAULT_MODEL_COOLDOWN_SECONDS = 60.0
LOCAL_MODELS = ("qwen2.5:1.5b", "qwen2.5:7b")
_settings_lock = threading.RLock()


def default_fallback_model(primary_model: str) -> str:
    primary = (primary_model or "").strip()
    if primary == DEFAULT_FALLBACK_MODEL:
        return DEFAULT_MODEL
    return DEFAULT_FALLBACK_MODEL


def load_ai_settings():
    settings = {
        "api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "model": os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        "provider": "gemini",
        "local_model": LOCAL_MODELS[0],
    }
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
                saved = json.load(file)
            settings["api_key"] = str(saved.get("api_key", "")).strip() or settings["api_key"]
            settings["model"] = str(saved.get("model", "")).strip() or settings["model"]
            if saved.get("provider") == "ollama":
                settings["provider"] = "ollama"
            if saved.get("local_model") in ("", *LOCAL_MODELS):
                settings["local_model"] = saved["local_model"]
        except Exception:
            pass

    configured_fallback = os.environ.get("GEMINI_FALLBACK_MODEL", "").strip()
    settings["fallback_model"] = configured_fallback or default_fallback_model(
        settings["model"]
    )
    settings["tertiary_model"] = os.environ.get(
        "GEMINI_TERTIARY_MODEL", DEFAULT_TERTIARY_MODEL
    ).strip() or DEFAULT_TERTIARY_MODEL
    try:
        settings["model_cooldown_seconds"] = max(
            5.0,
            float(
                os.environ.get(
                    "GEMINI_MODEL_COOLDOWN_SECONDS",
                    str(DEFAULT_MODEL_COOLDOWN_SECONDS),
                )
            ),
        )
    except (TypeError, ValueError):
        settings["model_cooldown_seconds"] = DEFAULT_MODEL_COOLDOWN_SECONDS
    return settings


def save_ai_settings(api_key: str, model: str, provider=None, local_model=None):
    if provider not in (None, "gemini", "ollama") or local_model not in (None, "", *LOCAL_MODELS):
        raise ValueError("Nhà cung cấp hoặc model local không hợp lệ.")
    with _settings_lock:
        current = load_ai_settings()
        settings = {
            "api_key": (api_key or "").strip() or current["api_key"],
            "model": current["model"] if model is None else model.strip() or DEFAULT_MODEL,
            "provider": provider or current["provider"],
            "local_model": current["local_model"] if local_model is None else local_model,
        }
        path = Path(SETTINGS_PATH)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temp = Path(file.name)
        try:
            temp.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        return settings


def clear_local_model(model):
    with _settings_lock:
        if load_ai_settings()["local_model"] == model:
            save_ai_settings(None, None, local_model="")


def ai_public_status():
    settings = load_ai_settings()
    return {
        "configured": bool(settings["local_model"] if settings["provider"] == "ollama" else settings["api_key"]),
        "gemini_configured": bool(settings["api_key"]),
        "provider": settings["provider"],
        "local_model": settings["local_model"],
        "model": settings["model"],
        "fallback_model": settings["fallback_model"],
        "tertiary_model": settings["tertiary_model"],
        "model_cooldown_seconds": settings["model_cooldown_seconds"],
    }
