import time
from datetime import datetime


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
    print("")
    print("=" * 72)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {title}")
    print("=" * 72)


def log_line(status: str, area: str, message: str, elapsed: float = None):
    time_text = datetime.now().strftime("%H:%M:%S")
    suffix = f" | {format_duration(elapsed)}" if elapsed is not None else ""
    print(f"[{time_text}] [{status:<7}] [{area}] {message}{suffix}")


def timer_start() -> float:
    return time.time()


def timer_elapsed(started_at: float) -> float:
    return time.time() - started_at
