import time
import sys
from datetime import datetime
from core.activity_log import emit


def _safe_print(message: str):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        safe_message = message.encode(encoding, errors="replace").decode(encoding, errors="replace")
        print(safe_message)


def format_duration(seconds: float) -> str:
    seconds = max(0, int(seconds or 0))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def log_section(title: str):
    _safe_print("")
    _safe_print("=" * 72)
    _safe_print(f"[{datetime.now().strftime('%H:%M:%S')}] {title}")
    _safe_print("=" * 72)
    emit("info", "terminal", title)


def log_line(status: str, area: str, message: str, elapsed: float = None):
    time_text = datetime.now().strftime("%H:%M:%S")
    suffix = f" | {format_duration(elapsed)}" if elapsed is not None else ""
    _safe_print(f"[{time_text}] [{status:<7}] [{area}] {message}{suffix}")
    # Exception bodies and local profile/report paths stay in the developer console.
    level = {"DONE": "success", "WARN": "warning", "ERROR": "error"}.get(status, "info")
    if status in {"HEAL", "SAFE"} or area in {"Profile", "Report"} or message.startswith("Khởi tạo trình duyệt:"):
        return
    if status in {"ERROR", "WARN"}:
        message = "Thao tác gặp lỗi. Xem trạng thái thao tác để biết thêm chi tiết."
    emit(level, "terminal", f"[{status}] [{area}] {message}{suffix}")


def timer_start() -> float:
    return time.time()


def timer_elapsed(started_at: float) -> float:
    return time.time() - started_at
