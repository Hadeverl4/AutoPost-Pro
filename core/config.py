import os
import sys

from dotenv import load_dotenv

from core.runtime_paths import (
    APP_DATA_ROOT,
    RESOURCE_ROOT,
    data_path,
    ensure_runtime_layout,
    resource_path,
)

# Runtime layout. In source mode APP_DATA_ROOT == repo root. In a frozen EXE,
# writable data lives under %LOCALAPPDATA% while bundled resources stay read-only.
ensure_runtime_layout()
PROJECT_ROOT = str(APP_DATA_ROOT)
load_dotenv(data_path(".env"))
UPLOADS_DIR = data_path("uploads")
WEB_DIR = resource_path("web")
LOGS_DIR = data_path("logs")
EXCEL_PATH = data_path("danh_sach_video.xlsx")
SCREENSHOTS_DIR = data_path("screenshots")

# Source/bundled module imports should resolve from the resource root, not from
# the writable application-data directory.
resource_root_text = str(RESOURCE_ROOT)
if resource_root_text not in sys.path:
    sys.path.append(resource_root_text)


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
    GUEST_TOOL_ACCESS_ENABLED = env_flag("GUEST_TOOL_ACCESS_ENABLED", True)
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
    PUBLISH_ACCOUNT_FAILURE_THRESHOLD = max(
        1,
        int(os.environ.get("PUBLISH_ACCOUNT_FAILURE_THRESHOLD", "3")),
    )
