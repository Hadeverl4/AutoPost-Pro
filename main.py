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
from core.models import GenerateRequest, BatchRequest, AutoRunRequest, SmartBatchRequest, SetupProfileRequest, RenameProfileRequest
from core.excel_utils import list_upload_videos
from core.ai_service import generate_content_sync
from core.batch_manager import run_batch_task_v2, smart_prepare_and_run_task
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
    try:
        task_func(*args)
        set_batch_state("completed", "Chuỗi hẹn lịch đã hoàn tất.")
    except Exception as e:
        import traceback
        traceback.print_exc()
        set_batch_state("failed", f"Chuỗi hẹn lịch bị lỗi: {e}")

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
        import concurrent.futures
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
