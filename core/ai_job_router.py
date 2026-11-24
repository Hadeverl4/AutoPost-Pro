from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from core.ai_jobs import AIJobs, JobCapacity, JobConflict
from core.ai_runtime import diagnostics
from core.ai_service import generate_content_sync
from core.auth.dependencies import allow_guest_tool_or_require_permissions
from core.auth.permissions import AI_GENERATE
from core.models import VideoData

router = APIRouter(prefix="/api/ai-jobs", dependencies=[Depends(allow_guest_tool_or_require_permissions(AI_GENERATE))])


class JobRequest(BaseModel):
    request_id: str = Field(min_length=1, max_length=100)
    video: VideoData
    prompt: str = Field(max_length=200000)


def run_job(payload):
    content = generate_content_sync(VideoData(**payload["video"]), payload["prompt"])
    return {"results": [content.model_dump()]}


jobs = AIJobs(run_job)


def owner(request):
    return str(request.session.get("user_id") or "local-guest")


@router.post("")
async def submit(req: JobRequest, request: Request):
    try:
        return {"success": True, "job": jobs.submit(owner(request), req.request_id,
                {"video": req.video.model_dump(), "prompt": req.prompt})}
    except JobConflict as error:
        raise HTTPException(409, str(error))
    except JobCapacity as error:
        raise HTTPException(429, str(error))


@router.get("/diagnostics")
async def stats():
    return {"success": True, **diagnostics()}


@router.get("/{job_id}")
async def status(job_id: str, request: Request):
    try:
        return {"success": True, "job": jobs.get(owner(request), job_id)}
    except KeyError:
        raise HTTPException(404, "Không tìm thấy tác vụ AI. App có thể đã khởi động lại.")


@router.post("/{job_id}/cancel")
async def cancel(job_id: str, request: Request):
    try:
        return {"success": True, "job": jobs.cancel(owner(request), job_id)}
    except KeyError:
        raise HTTPException(404, "Không tìm thấy tác vụ AI.")
