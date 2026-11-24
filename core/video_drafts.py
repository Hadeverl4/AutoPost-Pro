"""Persistent per-video draft data stored locally, independently from the legacy Excel."""
import json
import os
import threading
from pathlib import Path
from core.runtime_paths import data_path

STORE = Path(data_path("core", "video_drafts.json"))
_LOCK = threading.RLock()
FIELDS = ("script", "yt_title", "yt_desc", "tt_desc", "fb_desc", "ig_desc",
          "x_desc", "th_desc", "schedule_time", "platforms", "selected", "schedule_group")


def _read():
    try:
        value = json.loads(STORE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def load_drafts():
    with _LOCK:
        return _read()


def save_draft(filename, fields):
    if (not isinstance(filename, str) or not filename or Path(filename).name != filename
            or "/" in filename or "\\" in filename or len(filename) > 240):
        raise ValueError("Tên video không hợp lệ.")
    if not isinstance(fields, dict):
        raise ValueError("Dữ liệu nháp không hợp lệ.")
    cleaned = {}
    for key in FIELDS:
        if key not in fields:
            continue
        value = fields[key]
        if key == "platforms":
            if not isinstance(value, list) or len(value) > 10:
                raise ValueError("Danh sách nền tảng không hợp lệ.")
            cleaned[key] = [str(v)[:30] for v in value]
        elif key == "schedule_group":
            if not isinstance(value, str) or len(value) > 80 or any(ord(c) < 32 for c in value):
                raise ValueError("Nhóm lịch không hợp lệ.")
            cleaned[key] = value
        elif key == "selected":
            if not isinstance(value, bool):
                raise ValueError("Trạng thái chọn không hợp lệ.")
            cleaned[key] = value
        elif isinstance(value, str) and len(value) <= 100000:
            cleaned[key] = value
        else:
            raise ValueError("Nội dung nháp không hợp lệ.")
    with _LOCK:
        all_drafts = _read()
        current = all_drafts.get(filename, {})
        if not isinstance(current, dict):
            current = {}
        current.update(cleaned)
        all_drafts[filename] = current
        STORE.parent.mkdir(parents=True, exist_ok=True)
        staging = STORE.with_suffix(".tmp")
        try:
            staging.write_text(json.dumps(all_drafts, ensure_ascii=False), encoding="utf-8")
            os.replace(str(staging), str(STORE))
        finally:
            if staging.exists():
                staging.unlink()
    return current


def clear_drafts():
    """Explicit user action only. Does not delete uploads or the Excel workbook."""
    with _LOCK:
        if STORE.exists():
            STORE.unlink()
