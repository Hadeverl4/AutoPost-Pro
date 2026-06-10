import json
import os


SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_settings.json")
DEFAULT_MODEL = "gemma-4-31b-it"


def load_ai_settings():
    settings = {
        "api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "model": os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
    }
    if not os.path.exists(SETTINGS_PATH):
        return settings

    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
            saved = json.load(file)
        settings["api_key"] = str(saved.get("api_key", "")).strip() or settings["api_key"]
        settings["model"] = str(saved.get("model", "")).strip() or settings["model"]
    except Exception:
        pass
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
    }
