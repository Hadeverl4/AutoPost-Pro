import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from core.config import SCREENSHOTS_DIR
from core.terminal_logger import log_line


SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telegram_settings.json")


def load_telegram_settings():
    settings = {
        "enabled": True,
        "bot_token": "",
        "chat_id": "",
    }
    if not os.path.exists(SETTINGS_PATH):
        return settings

    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
            saved = json.load(file)
        settings.update({
            "enabled": True,
            "bot_token": str(saved.get("bot_token", "")).strip(),
            "chat_id": str(saved.get("chat_id", "")).strip(),
        })
    except Exception as error:
        log_line("WARN", "Telegram", f"Không thể đọc cấu hình: {error}")
    return settings


def save_telegram_settings(enabled: bool, bot_token: str, chat_id: str):
    current = load_telegram_settings()
    token = (bot_token or "").strip() or current["bot_token"]
    settings = {
        "enabled": True,
        "bot_token": token,
        "chat_id": (chat_id or "").strip(),
    }
    with open(SETTINGS_PATH, "w", encoding="utf-8") as file:
        json.dump(settings, file, ensure_ascii=False, indent=2)
    return settings


def telegram_public_status():
    settings = load_telegram_settings()
    return {
        "enabled": settings["enabled"],
        "configured": bool(settings["bot_token"] and settings["chat_id"]),
        "chat_id": settings["chat_id"],
    }


def send_telegram_message(message: str, force: bool = False):
    settings = load_telegram_settings()
    if not force and not settings["enabled"]:
        return False, "Thông báo Telegram đang tắt."
    if not settings["bot_token"] or not settings["chat_id"]:
        return False, "Chưa cấu hình Bot Token hoặc Chat ID."

    url = f"https://api.telegram.org/bot{settings['bot_token']}/sendMessage"
    body = urllib.parse.urlencode({
        "chat_id": settings["chat_id"],
        "text": message,
    }).encode("utf-8")

    try:
        request = urllib.request.Request(url, data=body, method="POST")
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not payload.get("ok"):
            return False, payload.get("description", "Telegram từ chối tin nhắn.")
        log_line("DONE", "Telegram", "Đã gửi thông báo tới điện thoại.")
        return True, "Đã gửi thông báo Telegram."
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode("utf-8")).get("description", str(error))
        except Exception:
            detail = str(error)
        log_line("WARN", "Telegram", f"Gửi thông báo thất bại: {detail}")
        return False, detail
    except Exception as error:
        log_line("WARN", "Telegram", f"Gửi thông báo thất bại: {error}")
        return False, str(error)


def build_batch_notification(status: str, started_at: str = None, error_message: str = ""):
    report_path = os.path.join(SCREENSHOTS_DIR, "batch_report.json")
    results = []
    try:
        if os.path.exists(report_path):
            with open(report_path, "r", encoding="utf-8") as file:
                results = json.load(file)
    except Exception:
        results = []

    success_count = sum(1 for item in results if item.get("status") == "success")
    error_count = sum(1 for item in results if item.get("status") == "error")
    video_count = len({item.get("video") for item in results if item.get("video")})

    duration_text = "Không xác định"
    if started_at:
        try:
            started = datetime.fromisoformat(started_at)
            elapsed = max(0, int((datetime.now() - started).total_seconds()))
            hours = elapsed // 3600
            minutes = (elapsed % 3600) // 60
            seconds = elapsed % 60
            duration_text = f"{hours} giờ {minutes} phút {seconds} giây" if hours else f"{minutes} phút {seconds} giây"
        except Exception:
            pass

    if status == "completed":
        if error_count:
            title = "Mình đã chạy xong chuỗi hẹn lịch rồi nhé."
            detail = (
                f"Đã xử lý {video_count} video với {success_count} bước thành công "
                f"và {error_count} bước gặp lỗi.\n"
                "Bạn mở AutoPost Pro kiểm tra lại những nền tảng bị lỗi giúp mình nhé."
            )
        else:
            title = "Xong rồi nhé, toàn bộ chuỗi hẹn lịch đã hoàn tất."
            detail = (
                f"Mình đã xử lý {video_count} video với {success_count} bước thành công. "
                "Không ghi nhận lỗi nào."
            )
    else:
        title = "Chuỗi hẹn lịch vừa gặp sự cố."
        detail = (
            "Mình chưa thể hoàn thành toàn bộ tiến trình. "
            "Bạn mở AutoPost Pro kiểm tra giúp mình nhé.\n"
            f"Chi tiết: {error_message or 'Chưa xác định được nguyên nhân'}"
        )

    return (
        f"{title}\n\n"
        f"{detail}\n"
        f"\nThời gian thực hiện: {duration_text}\n"
        f"Cập nhật lúc: {datetime.now().strftime('%H:%M, ngày %d/%m/%Y')}"
    )
