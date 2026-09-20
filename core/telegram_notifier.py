import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Dict, Optional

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
        settings.update(
            {
                "enabled": True,
                "bot_token": str(saved.get("bot_token", "")).strip(),
                "chat_id": str(saved.get("chat_id", "")).strip(),
            }
        )
    except Exception as error:
        log_line("WARN", "Telegram", f"Khong the doc cau hinh: {error}")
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
        return False, "Thong bao Telegram dang tat."
    if not settings["bot_token"] or not settings["chat_id"]:
        return False, "Chua cau hinh Bot Token hoac Chat ID."

    url = f"https://api.telegram.org/bot{settings['bot_token']}/sendMessage"
    body = urllib.parse.urlencode(
        {
            "chat_id": settings["chat_id"],
            "text": message,
        }
    ).encode("utf-8")

    try:
        request = urllib.request.Request(url, data=body, method="POST")
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not payload.get("ok"):
            return False, payload.get("description", "Telegram tu choi tin nhan.")
        log_line("DONE", "Telegram", "Da gui thong bao toi dien thoai.")
        return True, "Da gui thong bao Telegram."
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode("utf-8")).get("description", str(error))
        except Exception:
            detail = str(error)
        log_line("WARN", "Telegram", f"Gui thong bao that bai: {detail}")
        return False, detail
    except Exception as error:
        log_line("WARN", "Telegram", f"Gui thong bao that bai: {error}")
        return False, str(error)


def _format_duration(started_at: Optional[str]) -> str:
    duration_text = "Khong xac dinh"
    if started_at:
        try:
            started = datetime.fromisoformat(started_at)
            elapsed = max(0, int((datetime.now() - started).total_seconds()))
            hours = elapsed // 3600
            minutes = (elapsed % 3600) // 60
            seconds = elapsed % 60
            duration_text = (
                f"{hours} gio {minutes} phut {seconds} giay"
                if hours
                else f"{minutes} phut {seconds} giay"
            )
        except Exception:
            pass
    return duration_text


def _format_last_video_block(last_video_info: Optional[Dict[str, str]]) -> str:
    if not last_video_info or not last_video_info.get("filename"):
        return ""

    return (
        "\n\nVideo cuoi trong danh sach hen lich:\n"
        f"- Ten video: {last_video_info.get('filename', 'Khong xac dinh')}\n"
        f"- Gio dang: {last_video_info.get('schedule_time', 'Khong xac dinh')}\n"
        f"- Nen tang: {last_video_info.get('platforms', 'Khong xac dinh')}"
    )


def build_batch_notification(
    status: str,
    started_at: str = None,
    error_message: str = "",
    last_video_info: Optional[Dict[str, str]] = None,
):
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
    duration_text = _format_duration(started_at)

    if status == "completed":
        if error_count:
            title = "Minh da chay xong chuoi hen lich roi nhe."
            detail = (
                f"Da xu ly {video_count} video voi {success_count} buoc thanh cong "
                f"va {error_count} buoc gap loi.\n"
                "Ban mo AutoPost Pro kiem tra lai nhung nen tang bi loi giup minh nhe."
            )
        else:
            title = "Xong roi nhe, toan bo chuoi hen lich da hoan tat."
            detail = (
                f"Minh da xu ly {video_count} video voi {success_count} buoc thanh cong. "
                "Khong ghi nhan loi nao."
            )
    elif status == "completed_with_errors":
        title = "Chuoi hen lich da chay xong nhung co muc can kiem tra."
        detail = (
            f"Da ghi nhan {success_count} buoc thanh cong va {error_count} buoc loi.\n"
            f"Chi tiet: {error_message or 'Co video bi bo qua hoac mot nen tang xu ly that bai.'}"
        )
    else:
        title = "Chuoi hen lich vua gap su co."
        detail = (
            "Minh chua the hoan thanh toan bo tien trinh. "
            "Ban mo AutoPost Pro kiem tra giup minh nhe.\n"
            f"Chi tiet: {error_message or 'Chua xac dinh duoc nguyen nhan'}"
        )

    return (
        f"{title}\n\n"
        f"{detail}"
        f"{_format_last_video_block(last_video_info)}\n"
        f"\nThoi gian thuc hien: {duration_text}\n"
        f"Cap nhat luc: {datetime.now().strftime('%H:%M, ngay %d/%m/%Y')}"
    )
