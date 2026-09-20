import os
import sys

from dotenv import load_dotenv

# Ensure paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
UPLOADS_DIR = os.path.join(PROJECT_ROOT, "uploads")
WEB_DIR = os.path.join(PROJECT_ROOT, "web")
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
EXCEL_PATH = os.path.join(PROJECT_ROOT, "danh_sach_video.xlsx")
SCREENSHOTS_DIR = os.path.join(PROJECT_ROOT, "screenshots")

# Create necessary directories
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(WEB_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

# Add to path so modules can import from engines
sys.path.append(PROJECT_ROOT)


def env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}

class Config:
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    AI_INPUT_COST_USD_PER_1M_TOKENS = os.environ.get(
        "AI_INPUT_COST_USD_PER_1M_TOKENS", ""
    ).strip()
    AI_OUTPUT_COST_USD_PER_1M_TOKENS = os.environ.get(
        "AI_OUTPUT_COST_USD_PER_1M_TOKENS", ""
    ).strip()
    DATABASE_URL = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://autopost:autopost@127.0.0.1:5432/autopost_pro",
    )
    AUTH_ENFORCE = env_flag("AUTH_ENFORCE", False)
    AUTH_SESSION_SECRET = os.environ.get(
        "AUTH_SESSION_SECRET", "autopost-development-session-secret-change-me"
    )
    AUTH_COOKIE_SECURE = env_flag("AUTH_COOKIE_SECURE", False)
    BOOTSTRAP_ADMIN_EMAIL = os.environ.get("AUTOPOST_BOOTSTRAP_ADMIN_EMAIL", "")
    BOOTSTRAP_ADMIN_PASSWORD = os.environ.get("AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD", "")
    BOOTSTRAP_ADMIN_NAME = os.environ.get("AUTOPOST_BOOTSTRAP_ADMIN_NAME", "Administrator")
    PUBLISH_RUNTIME_ENABLED = env_flag("PUBLISH_RUNTIME_ENABLED", False)
    PUBLISH_EXECUTION_ENABLED = env_flag("PUBLISH_EXECUTION_ENABLED", False)
    PUBLISH_RUNTIME_INTERVAL_SECONDS = max(
        1,
        int(os.environ.get("PUBLISH_RUNTIME_INTERVAL_SECONDS", "5")),
    )
    PUBLISH_STALE_AFTER_SECONDS = max(
        30,
        int(os.environ.get("PUBLISH_STALE_AFTER_SECONDS", "300")),
    )
    PUBLISH_MAX_TASKS_PER_TICK = max(
        1,
        int(os.environ.get("PUBLISH_MAX_TASKS_PER_TICK", "10")),
    )
