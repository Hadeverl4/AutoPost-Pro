"""Real-posting switch for the desktop publish flow.

Two locks must both be open before a desktop job may post:
1. the build allows it (AUTOPOST_LIVE_PUBLISHING_ALLOWED=1, never in preview mode), and
2. the signed-in user turned the switch on, with an explicit confirmation. It is off by default.

This never enables the server's autonomous worker (PUBLISH_EXECUTION_ENABLED /
PUBLISH_RUNTIME_ENABLED); jobs still start only when the user presses Start.
Server and web deployments that set PUBLISH_EXECUTION_ENABLED keep their behavior.
"""
import hashlib
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

_lock = threading.RLock()
OFF_MESSAGE = "Đăng thật đang tắt. Bật “Đăng thật” trong phần Xem trước lô rồi bấm Bắt đầu lại."
UNAVAILABLE_MESSAGE = "Bản này không cho phép đăng thật; vẫn có thể lưu và xem trước cấu hình."


def _store():
    from core.runtime_paths import data_path
    return Path(data_path("core", "live_publishing.json"))


def _key(owner):
    return hashlib.sha256(str(owner).encode()).hexdigest()


def _load():
    try:
        value = json.loads(_store().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _preview():
    return os.environ.get("AUTOPOST_NATIVE_PREVIEW") == "1"


def _server_execution():
    from core.config import Config
    return bool(Config.PUBLISH_EXECUTION_ENABLED)


def available():
    """The build lets the user turn real posting on."""
    return os.environ.get("AUTOPOST_LIVE_PUBLISHING_ALLOWED") == "1" and not _preview()


def status(owner):
    with _lock:
        entry = _load().get(_key(owner)) or {}
    switch = bool(available() and entry.get("enabled") is True)
    return {
        "available": available(),
        "enabled": switch or (_server_execution() and not _preview()),
        "user_switch": switch,
        "managed_by_server": _server_execution() and not _preview(),
        "changed_at": entry.get("changed_at"),
    }


def set_enabled(owner, enabled, confirm=False):
    if not available():
        raise ValueError(UNAVAILABLE_MESSAGE)
    if enabled is not True and enabled is not False:
        raise ValueError("Trạng thái đăng thật không hợp lệ.")
    if enabled and confirm is not True:
        raise ValueError("Cần xác nhận trước khi bật đăng thật.")
    with _lock:
        data = _load()
        data[_key(owner)] = {"enabled": enabled, "changed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        path = _store()
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
        staging.write_text(json.dumps(data), encoding="utf-8")
        os.replace(staging, path)
    try:
        from core.activity_log import emit
        emit("warning" if enabled else "info", "system",
             "Đã bật đăng thật cho luồng đăng trên máy." if enabled else "Đã tắt đăng thật.")
    except Exception:
        pass
    return status(owner)


def require(owner):
    """Raise unless this owner may start a real publish job now."""
    if _preview():
        raise ValueError("Native Preview đang tắt đăng thật; vẫn có thể lưu và xem trước cấu hình.")
    if _server_execution():
        return
    if not available():
        raise ValueError(UNAVAILABLE_MESSAGE)
    if not status(owner)["enabled"]:
        raise ValueError(OFF_MESSAGE)
