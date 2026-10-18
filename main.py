import os
import sys
import webbrowser
import threading
import subprocess
import logging
import json
import socket
import time
import urllib.error
import urllib.request
import copy
from datetime import datetime
import uvicorn
from fastapi import FastAPI, Request, BackgroundTasks, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from core.auth.bootstrap import initialize_auth
from core.auth.dependencies import (
    allow_guest_tool_or_require_permissions,
    require_roles,
)
from core.auth.middleware import AuthEnforcementMiddleware
from core.auth.permissions import (
    AI_GENERATE,
    CONTENT_READ,
    PLATFORM_MANAGE,
    PUBLISH_EXECUTE,
    PUBLISH_READ,
    SETTINGS_MANAGE,
)
from core.auth.router import router as auth_router
from core.ai_pipeline.router import router as ai_pipeline_router
from core.content.router import router as content_router
from core.content_quality.router import router as content_quality_router
from core.data_import.router import router as data_import_router
from core.publishing.router import router as publishing_router
from core.publishing.schedule_router import router as publishing_schedule_router
from core.publishing.account_router import router as platform_account_health_router
from core.support.router import router as support_router
from core.beta_update_router import router as beta_update_router
from core.publishing.runtime import get_default_runtime
from core.config import Config, EXCEL_PATH, WEB_DIR
from core.runtime_paths import APP_DATA_ROOT, config_path, is_frozen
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
from core.batch_control import BatchStoppedError, clear_stop, is_stop_requested, request_stop
from core.batch_manager import run_batch_task_v2, smart_prepare_and_run_task
from core.schedule_policy import build_violation_message, describe_policy_for_ui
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

APP_VERSION = "2.7"
RUNTIME_STARTED_AT = datetime.now().isoformat(timespec="seconds")
RUNTIME_PID = os.getpid()
RUNTIME_PARENT_PID = os.getppid()
RUNTIME_TOKEN = f"{datetime.now().strftime('%m%d-%H%M%S')}-pid{RUNTIME_PID}"
LAUNCH_MODE = os.environ.get("AUTOPOST_LAUNCH_MODE", "").strip().lower()

app = FastAPI(title="AutoPost Pro")

@app.middleware("http")
async def guard_native_beta_preview(request: Request, call_next):
    # The first native Windows Beta verifies window/rendering/updates only.
    # Never allow writes, AI calls, browser login, platform posting, CSKH
    # mutations or Telegram tests through its HTTP API.
    if LAUNCH_MODE == "native" and request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        return JSONResponse(
            status_code=403,
            content={
                "success": False,
                "error": "Native Beta preview is read-only; editing and publishing are disabled.",
            },
        )
    return await call_next(request)

app.add_middleware(AuthEnforcementMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=Config.AUTH_SESSION_SECRET,
    session_cookie="autopost_session",
    max_age=8 * 60 * 60,
    same_site="strict",
    https_only=Config.AUTH_COOKIE_SECURE,
)
app.include_router(auth_router)
app.include_router(ai_pipeline_router)
app.include_router(content_router)
app.include_router(content_quality_router)
app.include_router(data_import_router)
app.include_router(publishing_router)
app.include_router(publishing_schedule_router)
app.include_router(platform_account_health_router)
app.include_router(support_router)
app.include_router(beta_update_router)

BATCH_STATE = {
    "status": "idle",
    "message": "Chưa có tiến trình nào đang chạy.",
    "started_at": None,
    "finished_at": None,
    "current_video": None,
    "total_videos": 0,
    "completed_videos": 0,
    "videos": [],
}
BATCH_STATE_LOCK = threading.Lock()

PLATFORM_LABELS = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "meta": "Meta",
    "x": "X",
    "threads": "Threads",
}


def _new_platform_progress(platform: str):
    return {
        "key": platform,
        "label": PLATFORM_LABELS.get(platform, platform),
        "status": "pending",
        "started_at": None,
        "finished_at": None,
        "duration": None,
        "error": None,
    }


def initialize_batch_progress(batch):
    videos = []
    for item in batch:
        platforms = getattr(item, "platforms", []) or []
        videos.append(
            {
                "filename": getattr(item, "filename", ""),
                "schedule_time": getattr(item, "schedule_time", ""),
                "status": "queued",
                "ai_status": "ready",
                "error": None,
                "duration": None,
                "platforms": {
                    platform: _new_platform_progress(platform)
                    for platform in platforms
                },
            }
        )

    with BATCH_STATE_LOCK:
        BATCH_STATE["videos"] = videos
        BATCH_STATE["total_videos"] = len(videos)
        BATCH_STATE["completed_videos"] = 0
        BATCH_STATE["current_video"] = None


def update_batch_progress(event: str, payload):
    filename = str((payload or {}).get("filename") or "")
    with BATCH_STATE_LOCK:
        video = next(
            (item for item in BATCH_STATE.get("videos", []) if item.get("filename") == filename),
            None,
        )
        if video is None:
            return

        if event == "ai_start":
            video["status"] = "preparing"
            video["ai_status"] = "running"
        elif event in {"ai_success", "ai_ready"}:
            video["status"] = "queued"
            video["ai_status"] = "success"
        elif event == "ai_error":
            video["status"] = "skipped_ai"
            video["ai_status"] = "error"
            video["error"] = payload.get("error")
        elif event == "video_start":
            video["status"] = "running"
            BATCH_STATE["current_video"] = filename
        elif event in {"platform_start", "platform_success", "platform_error"}:
            platform_key = str(payload.get("platform") or "")
            platform = video.get("platforms", {}).get(platform_key)
            if platform is not None:
                if event == "platform_start":
                    platform["status"] = "running"
                    platform["started_at"] = payload.get("started_at")
                elif event == "platform_success":
                    platform["status"] = "success"
                    platform["finished_at"] = payload.get("finished_at")
                    platform["duration"] = payload.get("duration")
                    platform["error"] = None
                else:
                    platform["status"] = "error"
                    platform["finished_at"] = payload.get("finished_at")
                    platform["duration"] = payload.get("duration")
                    platform["error"] = payload.get("error")
        elif event == "video_done":
            video["status"] = payload.get("status") or "completed"
            video["duration"] = payload.get("duration")
            BATCH_STATE["current_video"] = None

        terminal_statuses = {"completed", "completed_with_errors", "skipped_ai", "failed", "stopped"}
        BATCH_STATE["completed_videos"] = sum(
            1 for item in BATCH_STATE.get("videos", []) if item.get("status") in terminal_statuses
        )

def set_batch_state(status: str, message: str):
    now = datetime.now().isoformat(timespec="seconds")
    with BATCH_STATE_LOCK:
        BATCH_STATE["status"] = status
        BATCH_STATE["message"] = message
        if status == "running":
            BATCH_STATE["started_at"] = now
            BATCH_STATE["finished_at"] = None
        elif status in ["completed", "completed_with_errors", "failed", "stopped", "idle"]:
            BATCH_STATE["finished_at"] = now
            if status in {"failed", "stopped"}:
                for video in BATCH_STATE.get("videos", []):
                    if video.get("status") in {"running", "preparing"}:
                        video["status"] = status
            BATCH_STATE["current_video"] = None
        elif status == "stopping":
            BATCH_STATE["finished_at"] = None

def get_batch_state():
    with BATCH_STATE_LOCK:
        return copy.deepcopy(BATCH_STATE)

def get_last_scheduled_video_info(batch):
    if not batch:
        return None

    last_item = batch[-1]
    platforms = getattr(last_item, "platforms", []) or []
    return {
        "filename": getattr(last_item, "filename", ""),
        "schedule_time": getattr(last_item, "schedule_time", ""),
        "platforms": ", ".join(platforms),
    }

def run_batch_with_state(task_func, *args):
    started_at = get_batch_state().get("started_at")
    batch = args[0] if args else []
    last_video_info = get_last_scheduled_video_info(batch)
    try:
        task_result = task_func(*args)
        if is_stop_requested():
            set_batch_state("stopped", "Tiến trình đã được dừng theo yêu cầu.")
            return

        state_after_run = get_batch_state()
        partial_videos = [
            video
            for video in state_after_run.get("videos", [])
            if video.get("status") in {"completed_with_errors", "skipped_ai"}
            or any(
                platform.get("status") == "error"
                for platform in (video.get("platforms") or {}).values()
            )
        ]
        ai_failed_count = 0
        if isinstance(task_result, dict):
            try:
                ai_failed_count = max(0, int(task_result.get("ai_failed_count") or 0))
            except (TypeError, ValueError):
                ai_failed_count = 0

        affected_count = max(ai_failed_count, len(partial_videos))
        if affected_count:
            message = (
                "Chuỗi hẹn lịch đã hoàn tất nhưng có {} video cần kiểm tra lại."
                .format(affected_count)
            )
            set_batch_state("completed_with_errors", message)
            send_telegram_message(
                build_batch_notification(
                    "completed_with_errors",
                    started_at,
                    message,
                    last_video_info=last_video_info,
                )
            )
            return

        set_batch_state("completed", "Chuỗi hẹn lịch đã hoàn tất.")
        send_telegram_message(build_batch_notification("completed", started_at, last_video_info=last_video_info))
    except BatchStoppedError:
        set_batch_state("stopped", "Tiến trình đã được dừng theo yêu cầu.")
    except Exception as e:
        import traceback
        traceback.print_exc()
        set_batch_state("failed", f"Chuỗi hẹn lịch bị lỗi: {e}")
        send_telegram_message(build_batch_notification("failed", started_at, str(e), last_video_info=last_video_info))
    finally:
        clear_stop()

# Mount static files (CSS, JS)
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

# Templates setup
templates = Jinja2Templates(directory=WEB_DIR)


class SuppressHealthAccessFilter(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        suppressed_paths = [
            'GET /api/batch-status',
            'GET /api/runtime-info',
        ]
        return not any(path in message for path in suppressed_paths)


def get_runtime_info():
    return {
        "app_version": APP_VERSION,
        "runtime_started_at": RUNTIME_STARTED_AT,
        "pid": RUNTIME_PID,
        "parent_pid": RUNTIME_PARENT_PID,
        "runtime_token": RUNTIME_TOKEN,
        "launch_mode": LAUNCH_MODE or "direct",
        "frozen": is_frozen(),
        "app_data_root": str(APP_DATA_ROOT),
    }


def close_console_window():
    if not sys.platform.startswith("win"):
        return False

    try:
        import ctypes

        console_hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if not console_hwnd:
            return False

        WM_CLOSE = 0x0010
        ctypes.windll.user32.PostMessageW(console_hwnd, WM_CLOSE, 0, 0)
        return True
    except Exception as error:
        print(f"[RUNTIME] Close console skipped: {error}")
        return False


def shutdown_launched_session_tree():
    if not sys.platform.startswith("win"):
        return False
    if LAUNCH_MODE != "bat":
        return False
    if not RUNTIME_PARENT_PID or RUNTIME_PARENT_PID <= 0:
        return False

    try:
        print(
            f"[RUNTIME] Request kill launcher tree | parent_pid={RUNTIME_PARENT_PID} | "
            f"current_pid={RUNTIME_PID}"
        )
        subprocess.Popen(
            ["taskkill", "/PID", str(RUNTIME_PARENT_PID), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True
    except Exception as error:
        print(f"[RUNTIME] Kill launcher tree skipped: {error}")
        return False


def schedule_app_shutdown(reason: str = "manual-request", delay_seconds: float = 1.0):
    def _shutdown():
        print(f"[RUNTIME] Shutdown tool | reason={reason} | pid={RUNTIME_PID}")
        if LAUNCH_MODE in {"native", "native_full"}:
            # The WebView2 window owns the app lifecycle. Never use os._exit()
            # or close a console/process tree in native desktop mode.
            close_window = getattr(app.state, "native_close_window", None)
            if callable(close_window):
                try:
                    close_window()
                except Exception:
                    logging.getLogger(__name__).warning(
                        "Native window close failed; use the system titlebar."
                    )
            return
        if shutdown_launched_session_tree():
            return
        console_close_requested = close_console_window()
        if console_close_requested:
            return
        os._exit(0)

    timer = threading.Timer(delay_seconds, _shutdown)
    timer.daemon = True
    timer.start()


@app.on_event("startup")
async def log_runtime_startup():
    info = get_runtime_info()
    print(
        f"[RUNTIME] AutoPost Pro v{info['app_version']} | "
        f"PID={info['pid']} | started_at={info['runtime_started_at']} | "
        f"token={info['runtime_token']}"
    )
    if LAUNCH_MODE == "native":
        print("[NATIVE] Read-only preview mode; DB bootstrap and worker startup skipped.")
        return
    auth_status = initialize_auth()
    if auth_status["database_ready"]:
        print(
            "[AUTH] RBAC ready | users={} | enforce={}".format(
                auth_status["user_count"], Config.AUTH_ENFORCE
            )
        )
    if auth_status.get("warning"):
        print("[AUTH] WARNING: {}".format(auth_status["warning"]))
    if Config.PUBLISH_RUNTIME_ENABLED:
        runtime = get_default_runtime()
        runtime.start()
        print(
            "[PUBLISH] Durable scheduler/worker runtime started | "
            "execution_enabled={}".format(runtime.execution_enabled)
        )


@app.on_event("shutdown")
async def stop_publishing_runtime():
    if Config.PUBLISH_RUNTIME_ENABLED:
        get_default_runtime().stop()

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "auth_enforced": Config.AUTH_ENFORCE,
            "guest_tool_access": Config.GUEST_TOOL_ACCESS_ENABLED,
        },
    )


@app.get("/support", response_class=HTMLResponse)
async def user_support_page(
    request: Request,
    principal=Depends(require_roles("USER", "ADMIN")),
):
    return templates.TemplateResponse(
        "support_user.html",
        {"request": request, "principal": principal},
    )


@app.get("/staff/support", response_class=HTMLResponse)
async def support_staff_page(
    request: Request,
    principal=Depends(require_roles("SUPPORT", "ADMIN")),
):
    return templates.TemplateResponse(
        "support_staff.html",
        {"request": request, "principal": principal},
    )


@app.get("/staff/technical", response_class=HTMLResponse)
async def technician_page(
    request: Request,
    principal=Depends(require_roles("TECHNICIAN", "ADMIN")),
):
    return templates.TemplateResponse(
        "technical.html",
        {"request": request, "principal": principal},
    )


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(
    request: Request,
    principal=Depends(require_roles("ADMIN")),
):
    return templates.TemplateResponse(
        "admin.html",
        {"request": request, "principal": principal},
    )

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return HTMLResponse(status_code=204)

@app.get(
    "/api/videos",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(CONTENT_READ))],
)
async def get_videos():
    videos = list_upload_videos()
    # Convert Pydantic models to dict for JSON serialization if necessary
    return {"videos": [v.dict() for v in videos]}


@app.get("/api/runtime-info")
async def runtime_info():
    return {"success": True, **get_runtime_info()}

@app.post(
    "/api/generate-content",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(AI_GENERATE))],
)
async def generate_content(req: GenerateRequest):
    try:
        results = []
        for v in req.videos:
            data = generate_content_sync(v, req.prompt)
            results.append(data.dict())
        return {"success": True, "results": results}
    except BatchStoppedError as e:
        clear_stop()
        return JSONResponse(
            status_code=499,
            content={"success": False, "stopped": True, "error": str(e)},
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})


@app.get(
    "/api/schedule-policy",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_READ))],
)
async def get_schedule_policy():
    return {"success": True, "policy": describe_policy_for_ui()}


def validate_batch_schedule_limits(batch):
    errors = []
    for item in batch:
        try:
            violation_message = build_violation_message(item.schedule_time, item.platforms)
            if violation_message:
                errors.append(f"{item.filename}: {violation_message}")
        except Exception as e:
            errors.append(f"{item.filename}: Invalid schedule time format ({e})")
    return errors

@app.post(
    "/api/start-batch",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_EXECUTE))],
)
async def start_batch(req: BatchRequest, bg_tasks: BackgroundTasks):
    try:
        current_status = get_batch_state().get("status")
        if current_status in ["running", "stopping"]:
            return JSONResponse(
                status_code=409,
                content={"success": False, "error": "Đã có một tiến trình đang chạy hoặc đang dừng."},
            )
        if is_stop_requested():
            clear_stop()
            set_batch_state("stopped", "Tiến trình đã được dừng trước khi bắt đầu.")
            return JSONResponse(
                status_code=409,
                content={"success": False, "stopped": True, "error": "Tiến trình đã được dừng trước khi bắt đầu."},
            )
        clear_stop()
        invalid_schedule_errors = validate_batch_schedule_limits(req.batch)
        if invalid_schedule_errors:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Có thời gian hẹn lịch vượt giới hạn của nền tảng.",
                    "details": invalid_schedule_errors,
                },
            )
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile or "browser_profile"
        initialize_batch_progress(req.batch)
        set_batch_state("running", "Đang chạy chuỗi hẹn lịch.")
        bg_tasks.add_task(
            run_batch_with_state,
            run_batch_task_v2,
            req.batch,
            req.click_post,
            None,
            req.profile or "browser_profile",
            req.auto_shutdown,
            update_batch_progress,
        )
        return {"success": True, "message": "Batch started"}
    except Exception as e:
        set_batch_state("failed", f"Không thể khởi chạy batch: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post(
    "/api/start-smart-batch",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(AI_GENERATE, PUBLISH_EXECUTE))],
)
async def start_smart_batch(req: SmartBatchRequest, bg_tasks: BackgroundTasks):
    try:
        current_status = get_batch_state().get("status")
        if current_status in ["running", "stopping"]:
            return JSONResponse(
                status_code=409,
                content={"success": False, "error": "Đã có một tiến trình đang chạy hoặc đang dừng."},
            )
        if is_stop_requested():
            clear_stop()
            set_batch_state("stopped", "Tiến trình đã được dừng trước khi bắt đầu.")
            return JSONResponse(
                status_code=409,
                content={"success": False, "stopped": True, "error": "Tiến trình đã được dừng trước khi bắt đầu."},
            )
        clear_stop()
        invalid_schedule_errors = validate_batch_schedule_limits(req.batch)
        if invalid_schedule_errors:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Có thời gian hẹn lịch vượt giới hạn của nền tảng.",
                    "details": invalid_schedule_errors,
                },
            )
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile or "browser_profile"
        initialize_batch_progress(req.batch)
        set_batch_state("running", "Đang tự viết mô tả còn thiếu và chạy chuỗi hẹn lịch.")
        bg_tasks.add_task(
            run_batch_with_state,
            smart_prepare_and_run_task,
            req.batch,
            req.prompt,
            req.click_post,
            req.profile or "browser_profile",
            req.auto_shutdown,
            update_batch_progress,
        )
        return {"success": True, "message": "Smart batch started"}
    except Exception as e:
        set_batch_state("failed", f"Không thể khởi chạy smart batch: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.get(
    "/api/batch-status",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_READ))],
)
async def batch_status():
    return get_batch_state()


@app.post(
    "/api/stop-batch",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_EXECUTE))],
)
async def stop_batch():
    request_stop()
    current_status = get_batch_state().get("status")
    if current_status in ["running", "stopping"]:
        set_batch_state("stopping", "Đang chờ queue hiện tại hoàn tất để dừng tiến trình.")
        return {"success": True, "status": "stopping", "message": "Stop requested"}

    set_batch_state("stopped", "Tiến trình đã được dừng.")
    return {"success": True, "status": "stopped", "message": "Process stopped"}


@app.post(
    "/api/shutdown-app",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
async def shutdown_app():
    current_status = get_batch_state().get("status")
    if current_status in ["running", "stopping"]:
        request_stop()
        set_batch_state("stopping", "Đang dừng queue hiện tại trước khi tắt tool.")
    schedule_app_shutdown("ui-shutdown", delay_seconds=1.0)
    return {
        "success": True,
        "message": "Tool sẽ tự tắt trong giây lát.",
        "status": current_status,
        **get_runtime_info(),
    }

@app.get(
    "/api/telegram-settings",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
async def get_telegram_settings():
    return telegram_public_status()

@app.post(
    "/api/telegram-settings",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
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

@app.post(
    "/api/test-telegram",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
async def test_telegram():
    success, message = send_telegram_message(
        "AutoPost Pro v2.7\n\nKết nối Telegram thành công. Điện thoại của bạn đã sẵn sàng nhận thông báo.",
        force=True,
    )
    if success:
        return {"success": True, "message": message}
    return JSONResponse(status_code=400, content={"success": False, "error": message})

@app.get(
    "/api/ai-settings",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
async def get_ai_settings():
    return ai_public_status()

@app.post(
    "/api/ai-settings",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(SETTINGS_MANAGE))],
)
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

@app.post(
    "/api/setup-profile",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PLATFORM_MANAGE))],
)
def setup_profile(req: SetupProfileRequest):
    try:
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile
        setup_browser_profile()
        return {"success": True, "message": "Setup completed successfully"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.get(
    "/api/profile-names",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_READ))],
)
def get_profile_names():
    import json
    file_path = config_path("profile_names.json")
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
    file_path = config_path("profile_platform_settings.json")
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
    return {}

@app.get(
    "/api/profile-platform-settings/{profile}",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PUBLISH_READ))],
)
def get_profile_platform_settings(profile: str):
    settings = load_profile_platform_settings()
    return settings.get(profile, default_profile_platform_settings(profile))

@app.post(
    "/api/profile-platform-settings",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PLATFORM_MANAGE))],
)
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

    file_path = config_path("profile_platform_settings.json")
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

@app.post(
    "/api/rename-profile",
    dependencies=[Depends(allow_guest_tool_or_require_permissions(PLATFORM_MANAGE))],
)
def rename_profile(req: RenameProfileRequest):
    import json
    file_path = config_path("profile_names.json")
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

LOCAL_SERVER_HOST = "127.0.0.1"
try:
    LOCAL_SERVER_PORT = int(os.environ.get("AUTOPOST_PORT", "8000"))
except ValueError:
    LOCAL_SERVER_PORT = 8000
LOCAL_SERVER_URL = f"http://{LOCAL_SERVER_HOST}:{LOCAL_SERVER_PORT}"
RUNTIME_INFO_URL = f"{LOCAL_SERVER_URL}/api/runtime-info"


def probe_existing_autopost(timeout_seconds: float = 0.5):
    """Return runtime info only when port 8000 belongs to AutoPost Pro."""
    try:
        with urllib.request.urlopen(RUNTIME_INFO_URL, timeout=timeout_seconds) as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None

    if not isinstance(payload, dict):
        return None
    if not payload.get("success"):
        return None
    if not payload.get("runtime_token") or not payload.get("app_version"):
        return None
    return payload


def is_local_port_in_use(host: str = LOCAL_SERVER_HOST, port: int = LOCAL_SERVER_PORT) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return True
    except OSError:
        return False


def open_browser_when_server_ready(timeout_seconds: float = 20.0):
    if os.environ.get("AUTOPOST_DISABLE_BROWSER_OPEN", "").strip() == "1":
        return
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if probe_existing_autopost(timeout_seconds=0.4):
            webbrowser.open(LOCAL_SERVER_URL)
            return
        time.sleep(0.2)

    print(
        f"[RUNTIME] Server did not become ready within {timeout_seconds:.0f}s; "
        "browser auto-open skipped."
    )

if __name__ == "__main__":
    if os.environ.get("AUTOPOST_SMOKE_TEST", "").strip() == "1":
        import psycopg

        info = get_runtime_info()
        required_resources = [
            os.path.join(WEB_DIR, "index.html"),
            os.path.join(WEB_DIR, "login.html"),
            os.path.join(WEB_DIR, "support_user.html"),
            os.path.join(WEB_DIR, "support_staff.html"),
            os.path.join(WEB_DIR, "technical.html"),
            os.path.join(WEB_DIR, "admin.html"),
            os.path.join(WEB_DIR, "support_portal.js"),
            os.path.join(WEB_DIR, "admin_portal.js"),
            os.path.join(WEB_DIR, "vi_locale.js"),
            os.path.join(WEB_DIR, "beta_updates.js"),
            EXCEL_PATH,
        ]
        missing_resources = [path for path in required_resources if not os.path.exists(path)]
        if missing_resources:
            print(f"[SMOKE] missing_resources={missing_resources}")
            sys.exit(70)
        print("[SMOKE] AutoPost Pro runtime import OK")
        print(f"[SMOKE] frozen={info['frozen']}")
        print(f"[SMOKE] app_data_root={info['app_data_root']}")
        print(f"[SMOKE] web_dir={WEB_DIR}")
        print(f"[SMOKE] psycopg_impl={psycopg.pq.__impl__}")
        sys.exit(0)

    existing_runtime = probe_existing_autopost()
    if existing_runtime:
        print(
            "[RUNTIME] AutoPost Pro đã chạy | "
            f"PID={existing_runtime.get('pid')} | "
            f"token={existing_runtime.get('runtime_token')}"
        )
        print("[RUNTIME] Mở lại dashboard hiện có thay vì khởi động instance thứ hai.")
        webbrowser.open(LOCAL_SERVER_URL)
        sys.exit(0)

    if is_local_port_in_use():
        print(
            f"[RUNTIME] ERROR: Port {LOCAL_SERVER_PORT} đang được ứng dụng khác sử dụng. "
            "AutoPost Pro không thể khởi động trên cổng này."
        )
        sys.exit(48)

    print(f"🚀 Khởi chạy Web Server tại {LOCAL_SERVER_URL}")
    logging.getLogger("uvicorn.access").addFilter(SuppressHealthAccessFilter())
    threading.Thread(target=open_browser_when_server_ready, daemon=True).start()
    uvicorn.run(app, host=LOCAL_SERVER_HOST, port=LOCAL_SERVER_PORT, reload=False)
