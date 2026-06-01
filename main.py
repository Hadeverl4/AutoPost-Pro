import os
import sys
import webbrowser
import threading
import uvicorn
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from core.models import GenerateRequest, BatchRequest, AutoRunRequest, SmartBatchRequest, SetupProfileRequest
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
        bg_tasks.add_task(run_batch_task_v2, req.batch, req.click_post, None, req.profile or "browser_profile")
        return {"success": True, "message": "Batch started"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/start-smart-batch")
async def start_smart_batch(req: SmartBatchRequest, bg_tasks: BackgroundTasks):
    try:
        os.environ["ACTIVE_BROWSER_PROFILE"] = req.profile or "browser_profile"
        bg_tasks.add_task(smart_prepare_and_run_task, req.batch, req.prompt, req.click_post, req.profile or "browser_profile")
        return {"success": True, "message": "Smart batch started"}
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

def open_browser():
    import time
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:8000")

if __name__ == "__main__":
    print("🚀 Khởi chạy Web Server tại http://127.0.0.1:8000")
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
