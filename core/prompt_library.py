"""AppData-backed prompt library and per-channel editor drafts."""
import json
import os
import threading
from pathlib import Path

from core.runtime_paths import config_path

STORE = Path(config_path("prompt_library.json"))
_LOCK = threading.RLock()


def _read():
    if not STORE.exists():
        return {"library": [], "profiles": {}}
    try:
        value = json.loads(STORE.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or not isinstance(value.get("library"), list) or not isinstance(value.get("profiles"), dict):
            raise ValueError("Invalid prompt store")
        return value
    except (OSError, ValueError) as exc:
        raise RuntimeError("Không đọc được thư viện prompt. Dữ liệu hiện có được giữ nguyên.") from exc


def load_prompts():
    with _LOCK:
        return _read()


def _text(value, limit, allow_empty=True):
    if not isinstance(value, str) or len(value) > limit or (not allow_empty and not value.strip()):
        raise ValueError("Thông tin prompt không hợp lệ hoặc quá dài.")
    return value


def save_prompts(patch):
    if not isinstance(patch, dict) or set(patch) - {"library", "profiles"}:
        raise ValueError("Dữ liệu prompt không hợp lệ.")
    cleaned = {}
    if "library" in patch:
        items = patch["library"]
        if not isinstance(items, list) or len(items) > 200:
            raise ValueError("Thư viện tối đa 200 prompt.")
        library, ids = [], set()
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Prompt không hợp lệ.")
            entry = {"id": _text(item.get("id"), 120, False), "name": _text(item.get("name"), 80, False),
                     "text": _text(item.get("text"), 100000), "locked": item.get("locked", False)}
            if entry["id"] in ids or not isinstance(entry["locked"], bool):
                raise ValueError("Prompt trùng mã hoặc trạng thái khóa không hợp lệ.")
            ids.add(entry["id"])
            library.append(entry)
        cleaned["library"] = library
    if "profiles" in patch:
        profiles = patch["profiles"]
        if not isinstance(profiles, dict) or len(profiles) > 200:
            raise ValueError("Hồ sơ prompt không hợp lệ.")
        cleaned["profiles"] = {}
        for profile, draft in profiles.items():
            _text(profile, 240, False)
            if not isinstance(draft, dict):
                raise ValueError("Bản nháp prompt không hợp lệ.")
            entry = {"text": _text(draft.get("text", ""), 100000), "name": _text(draft.get("name", ""), 80),
                     "selected": _text(draft.get("selected", ""), 120), "locked": draft.get("locked", False)}
            if not isinstance(entry["locked"], bool):
                raise ValueError("Trạng thái khóa prompt không hợp lệ.")
            cleaned["profiles"][profile] = entry
    with _LOCK:
        value = _read()
        if "library" in cleaned:
            value["library"] = cleaned["library"]
        value["profiles"].update(cleaned.get("profiles", {}))
        content = json.dumps(value, ensure_ascii=False, indent=2)
        if len(content.encode("utf-8")) > 4 * 1024 * 1024 or len(value["profiles"]) > 200:
            raise ValueError("Thư viện prompt vượt giới hạn lưu trữ.")
        STORE.parent.mkdir(parents=True, exist_ok=True)
        temporary = STORE.with_suffix(".tmp")
        try:
            temporary.write_text(content, encoding="utf-8")
            os.replace(str(temporary), str(STORE))
        finally:
            if temporary.exists():
                temporary.unlink()
        return value
