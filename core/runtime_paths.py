import os
import secrets
import shutil
import sys
from pathlib import Path
from typing import Mapping, Optional


APP_DATA_FOLDER_NAME = "AutoPostPro"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def source_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resource_root() -> Path:
    if is_frozen():
        bundled_root = getattr(sys, "_MEIPASS", "")
        if bundled_root:
            return Path(bundled_root).resolve()
        return Path(sys.executable).resolve().parent
    return source_root()


def resolve_app_data_root(
    *,
    frozen: Optional[bool] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Path:
    env = os.environ if environ is None else environ
    override = str(env.get("AUTOPOST_DATA_DIR", "") or "").strip()
    if override:
        return Path(override).expanduser().resolve()

    effective_frozen = is_frozen() if frozen is None else frozen
    if not effective_frozen:
        return source_root()

    local_app_data = str(env.get("LOCALAPPDATA", "") or "").strip()
    if local_app_data:
        return (Path(local_app_data) / APP_DATA_FOLDER_NAME).resolve()

    return (Path.home() / "AppData" / "Local" / APP_DATA_FOLDER_NAME).resolve()


RESOURCE_ROOT = resource_root()
APP_DATA_ROOT = resolve_app_data_root()


def resource_path(*parts: str) -> str:
    return str(RESOURCE_ROOT.joinpath(*parts))


def data_path(*parts: str) -> str:
    return str(APP_DATA_ROOT.joinpath(*parts))


def config_path(filename: str) -> str:
    return data_path("core", filename)


# One Chrome launch configuration for logging in and for posting, so a profile always
# opens the same way. Real Chrome, persistent per-account profile, no automation banner.
CHROME_LAUNCH_ARGS = (
    "--start-maximized",
    "--test-type",
    "--disable-blink-features=AutomationControlled",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-default-apps",
    "--disable-sync",
    "--disable-features=Translate,MediaRouter,OptimizationHints",
)


def profile_path(profile_name: str) -> str:
    safe_name = os.path.basename((profile_name or "browser_profile").rstrip("/\\"))
    return data_path(safe_name or "browser_profile")


def _copy_if_missing(source: Path, target: Path) -> bool:
    if target.exists() or not source.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(source), str(target))
    return True


def _create_local_env_if_missing() -> bool:
    target = APP_DATA_ROOT / ".env"
    if target.exists():
        return False

    template = RESOURCE_ROOT / ".env.example"
    if template.exists():
        content = template.read_text(encoding="utf-8")
    else:
        content = (
            "AUTH_ENFORCE=false\n"
            "AUTH_SESSION_SECRET=replace-with-a-long-random-secret\n"
            "PUBLISH_RUNTIME_ENABLED=false\n"
            "PUBLISH_EXECUTION_ENABLED=false\n"
            "GEMINI_API_KEY=\n"
        )

    content = content.replace(
        "AUTH_SESSION_SECRET=replace-with-a-long-random-secret",
        "AUTH_SESSION_SECRET={}".format(secrets.token_urlsafe(48)),
    )
    target.write_text(content, encoding="utf-8")
    return True


def ensure_runtime_layout() -> dict:
    created_directories = []
    for relative in ("core", "uploads", "logs", "screenshots"):
        path = APP_DATA_ROOT / relative
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            created_directories.append(relative)

    env_created = _create_local_env_if_missing()
    workbook = RESOURCE_ROOT / "packaging" / "danh_sach_video.xlsx"
    if not workbook.is_file():
        workbook = RESOURCE_ROOT / "danh_sach_video.xlsx"
    workbook_copied = _copy_if_missing(workbook, APP_DATA_ROOT / "danh_sach_video.xlsx")

    return {
        "frozen": is_frozen(),
        "resource_root": str(RESOURCE_ROOT),
        "app_data_root": str(APP_DATA_ROOT),
        "env_created": env_created,
        "workbook_copied": workbook_copied,
        "created_directories": created_directories,
    }
