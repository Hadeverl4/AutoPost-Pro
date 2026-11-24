"""Sanitized, in-memory operational events for Native UI (no credentials)."""
from collections import deque
from datetime import datetime
from threading import Lock

_ITEMS = deque(maxlen=150)
_LOCK = Lock()
_SEQUENCE = 0


def emit(level, category, message):
    global _SEQUENCE
    if level not in ("info", "success", "warning", "error"):
        raise ValueError("Invalid activity level")
    if category not in ("system", "upload", "stt", "ai", "draft", "terminal"):
        raise ValueError("Invalid category")
    with _LOCK:
        _SEQUENCE += 1
        _ITEMS.append({
            "id": _SEQUENCE, "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "level": level, "category": category, "message": str(message)[:220]
        })


def recent(after=0):
    with _LOCK:
        return [dict(item) for item in _ITEMS if item["id"] > after]
