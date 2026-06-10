import os
import sys
import webbrowser
import threading
from datetime import datetime
import uvicorn
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from core.models import (
    GenerateRequest,
    BatchRequest,
    SmartBatchRequest,
    SetupProfileRequest,
    RenameProfileRequest,
    ProfilePlatformSettingsRequest,
    TelegramSettingsRequest,
    AISettingsRequest,
)
from core.excel_utils import list_upload_videos
from core.ai_service import generate_content_sync
from core.batch_manager import run_batch_task_v2, smart_prepare_and_run_task
from core.telegram_notifier import (
    build_batch_notification,
    save_telegram_settings,
    send_telegram_message,
    telegram_public_status,
)
from core.ai_settings import ai_public_status, save_ai_settings
from browser_setup import setup_browser_profile

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

app = FastAPI(title="Video Batch Scheduler")

BATCH_STATE = {
    "status": "idle",
    "message": "Chưa có tiến trình nào đang chạy.",
    "started_at": None,
    "finished_at": None,
}
BATCH_STATE_LOCK = threading.Lock()

def set_batch_state(status: str, message: str):
    now = datetime.now().isoformat(timespec="seconds")
    with BATCH_STATE_LOCK:
        BATCH_STATE["status"] = status
        BATCH_STATE["message"] = message
        if status == "running":
            BATCH_STATE["started_at"] = now
            BATCH_STATE["finished_at"] = None
        elif status in ["completed", "failed", "idle"]:
            BATCH_STATE["finished_at"] = now

def get_batch_state():
    with BATCH_STATE_LOCK:
        return dict(BATCH_STATE)

def run_batch_with_state(task_func, *args):
    started_at = get_batch_state().get("started_at")
    try:
        task_func(*args)
        set_batch_state("completed", "Chuỗi hẹn lịch đã hoàn tất.")
        send_telegram_message(build_batch_notification("completed", started_at))
    except Exception as e:
        import traceback
        traceback.print_exc()
        set_batch_state("failed", f"Chuỗi hẹn lịch bị lỗi: {e}")
        send_telegram_message(build_batch_notification("failed", started_at, str(e)))

# Mount static files (CSS, JS)
app.mount("/static", StaticFiles(directory="web"), name="static")

# Templates setup
templates = Jinja2Templates(directory="web")

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return HTMLResponse(status_code=204)

@app.get("/api/videos")
async def get_videos():
    videos = list_upload_videos()
    # Convert Pydantic models to dict for JSON serialization if necessary
    return {"videos": [v.dict() for v in videos]}

@app.post("/api/generate-content")
async def generate_content(req: GenerateRequest):
    try:
        results = []
        for v in req.videos:
            data = generate_content_sync(v, req.prompt)
            results.append(data.dict())
        return {"success": True, "results": results}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/start-batch")
async def start_batch(req: BatchRequest, bg_tasks: BackgroundTasks):
    try:
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile or "browser_profile"
        set_batch_state("running", "Đang chạy chuỗi hẹn lịch.")
        bg_tasks.add_task(run_batch_with_state, run_batch_task_v2, req.batch, req.click_post, None, req.profile or "browser_profile", req.auto_shutdown)
        return {"success": True, "message": "Batch started"}
    except Exception as e:
        set_batch_state("failed", f"Không thể khởi chạy batch: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/start-smart-batch")
async def start_smart_batch(req: SmartBatchRequest, bg_tasks: BackgroundTasks):
    try:
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile or "browser_profile"
        set_batch_state("running", "Đang tự viết mô tả còn thiếu và chạy chuỗi hẹn lịch.")
        bg_tasks.add_task(run_batch_with_state, smart_prepare_and_run_task, req.batch, req.prompt, req.click_post, req.profile or "browser_profile", req.auto_shutdown)
        return {"success": True, "message": "Smart batch started"}
    except Exception as e:
        set_batch_state("failed", f"Không thể khởi chạy smart batch: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.get("/api/batch-status")
async def batch_status():
    return get_batch_state()

@app.get("/api/telegram-settings")
async def get_telegram_settings():
    return telegram_public_status()

@app.post("/api/telegram-settings")
async def update_telegram_settings(req: TelegramSettingsRequest):
    try:
        settings = save_telegram_settings(req.enabled, req.bot_token, req.chat_id)
        return {
            "success": True,
            "enabled": settings["enabled"],
            "configured": bool(settings["bot_token"] and settings["chat_id"]),
            "chat_id": settings["chat_id"],
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/test-telegram")
async def test_telegram():
    success, message = send_telegram_message(
        "AutoPost Pro v2.7\n\nKết nối Telegram thành công. Điện thoại của bạn đã sẵn sàng nhận thông báo.",
        force=True,
    )
    if success:
        return {"success": True, "message": message}
    return JSONResponse(status_code=400, content={"success": False, "error": message})

@app.get("/api/ai-settings")
async def get_ai_settings():
    return ai_public_status()

@app.post("/api/ai-settings")
async def update_ai_settings(req: AISettingsRequest):
    try:
        settings = save_ai_settings(req.api_key, req.model)
        return {
            "success": True,
            "configured": bool(settings["api_key"]),
            "model": settings["model"],
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/setup-profile")
def setup_profile(req: SetupProfileRequest):
    try:
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile
        setup_browser_profile()
        return {"success": True, "message": "Setup completed successfully"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.get("/api/profile-names")
def get_profile_names():
    import json
    file_path = os.path.join("core", "profile_names.json")
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def default_profile_platform_settings(profile: str):
    if profile == "browser_profile_kenh_3":
        return {
            "platforms": ["youtube", "tiktok", "meta"],
            "meta_targets": ["facebook"],
        }
    return {
        "platforms": ["youtube", "tiktok", "meta", "x", "threads"],
        "meta_targets": ["facebook", "instagram"],
    }

def load_profile_platform_settings():
    import json
    file_path = os.path.join("core", "profile_platform_settings.json")
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
    return {}

@app.get("/api/profile-platform-settings/{profile}")
def get_profile_platform_settings(profile: str):
    settings = load_profile_platform_settings()
    return settings.get(profile, default_profile_platform_settings(profile))

@app.post("/api/profile-platform-settings")
def save_profile_platform_settings(req: ProfilePlatformSettingsRequest):
    import json
    allowed_platforms = {"youtube", "tiktok", "meta", "x", "threads"}
    allowed_meta_targets = {"facebook", "instagram"}
    platforms = [item for item in req.platforms if item in allowed_platforms]
    meta_targets = [item for item in req.meta_targets if item in allowed_meta_targets]

    if "meta" in platforms and not meta_targets:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Meta requires Facebook or Instagram."},
        )

    file_path = os.path.join("core", "profile_platform_settings.json")
    try:
        settings = load_profile_platform_settings()
        settings[req.profile] = {
            "platforms": platforms,
            "meta_targets": meta_targets,
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        return {"success": True, **settings[req.profile]}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/rename-profile")
def rename_profile(req: RenameProfileRequest):
    import json
    file_path = os.path.join("core", "profile_names.json")
    try:
        names = {}
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    names = json.load(f)
            except Exception:
                pass
        names[req.profile] = req.name
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(names, f, ensure_ascii=False, indent=2)
        return {"success": True}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

def open_browser():
    import time
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:8000")

if __name__ == "__main__":
    print("🚀 Khởi chạy Web Server tại http://127.0.0.1:8000")
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
