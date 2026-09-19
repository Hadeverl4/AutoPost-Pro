import json
import os


SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_settings.json")
DEFAULT_MODEL = "gemini-3.5-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.1-flash-lite"
DEFAULT_TERTIARY_MODEL = "gemini-3.8-flash"
DEFAULT_MODEL_COOLDOWN_SECONDS = 60.0


def default_fallback_model(primary_model: str) -> str:
    primary = (primary_model or "").strip()
    if primary == DEFAULT_FALLBACK_MODEL:
        return DEFAULT_MODEL
    return DEFAULT_FALLBACK_MODEL


def load_ai_settings():
    settings = {
        "api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "model": os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
    }
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
                saved = json.load(file)
            settings["api_key"] = str(saved.get("api_key", "")).strip() or settings["api_key"]
            settings["model"] = str(saved.get("model", "")).strip() or settings["model"]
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


def save_ai_settings(api_key: str, model: str):
    current = load_ai_settings()
    settings = {
        "api_key": (api_key or "").strip() or current["api_key"],
        "model": (model or "").strip() or DEFAULT_MODEL,
    }
    with open(SETTINGS_PATH, "w", encoding="utf-8") as file:
        json.dump(settings, file, ensure_ascii=False, indent=2)
    return settings


def ai_public_status():
    settings = load_ai_settings()
    return {
        "configured": bool(settings["api_key"]),
        "model": settings["model"],
        "fallback_model": settings["fallback_model"],
        "tertiary_model": settings["tertiary_model"],
        "model_cooldown_seconds": settings["model_cooldown_seconds"],
    }
