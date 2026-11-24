"""Local three-form workflow. Native central identities use the checked bridge."""
import asyncio
import hashlib
import json
import os
import socket
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core import workspace_accounts as store
from core.auth.dependencies import allow_guest_tool_or_require_permissions
from core.auth.permissions import (CONTENT_APPROVE, CONTENT_READ, CONTENT_WRITE, PLATFORM_MANAGE,
                                   PUBLISH_EXECUTE, PUBLISH_READ)
from core.config import UPLOADS_DIR
from core.video_compatibility import RULES, assess, inspect_video

router = APIRouter(prefix="/api/workspace", tags=["workspace"])
_lock = threading.RLock()
_jobs = {}
# Cards show these at most 125px tall, so 360px keeps about 1.6x pixel density.
GRID_THUMBNAIL_EDGE = 360


class Command(BaseModel):
    action: str
    payload: dict = Field(default_factory=dict)


def safe_video(filename):
    root = Path(UPLOADS_DIR).resolve()
    if not isinstance(filename,str) or not filename: raise ValueError("Tên video không hợp lệ.")
    path = (root/filename).resolve()
    if path.parent != root or path.suffix.lower() not in {".mp4",".mov",".avi",".mkv",".webm"}:
        raise ValueError("Video nằm ngoài thư mục upload.")
    return path


def _remember(owner, job, record, target, started=None):
    """Write a finished target to the durable history; never let history break publishing."""
    if owner is None:
        return
    try:
        from core import publish_history
        publish_history.record_target(owner, job.get("id", ""), record, target.get("connection"),
                                      None if started is None else time.monotonic() - started)
    except Exception:
        pass


# Before each upload the app checks it can reach the platform. Offline, it waits and
# retries instead of failing the rest of the batch; after the limit it stops the batch and
# leaves the remaining posts "not run" (never "failed").
NETWORK_HOSTS = {"youtube": "studio.youtube.com", "tiktok": "www.tiktok.com", "facebook": "business.facebook.com",
                 "instagram": "business.facebook.com", "x": "x.com", "threads": "www.threads.net"}
NETWORK_RETRY_SECONDS = 10
NETWORK_WAIT_LIMIT = 15 * 60


def _online(platform):
    try:
        with socket.create_connection((NETWORK_HOSTS.get(platform, "www.google.com"), 443), timeout=5):
            return True
    except OSError:
        return False


def _wait_for_network(job, platform, stop_requested, set_batch_state):
    """True when the platform is reachable; False after the wait limit or a Stop."""
    if _online(platform):
        return True
    with _lock:job["waiting_network"] = datetime.now().astimezone().isoformat(timespec="seconds")
    set_batch_state("running", "Mất kết nối mạng. Đang chờ kết nối lại trước lượt tiếp theo…")
    deadline = time.monotonic() + NETWORK_WAIT_LIMIT
    try:
        while time.monotonic() < deadline:
            _rest(NETWORK_RETRY_SECONDS, stop_requested)
            if stop_requested():
                return False
            if _online(platform):
                set_batch_state("running", "Đã có mạng lại. Tiếp tục đăng.")
                return True
        return False
    finally:
        with _lock:job.pop("waiting_network", None)


def _rest(seconds, stop_requested):
    """Wait between uploads; the Stop button ends the wait at once."""
    deadline = time.monotonic() + seconds
    while not stop_requested():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(0.5, remaining))


def _run(job, plan, owner=None):
    from core.batch_control import is_stop_requested as legacy_stop_requested
    def is_stop_requested():
        return job.get("stop_requested", False) or legacy_stop_requested()
    from core.batch_manager import run_batch_task_v2
    from core.models import BatchItem
    from main import set_batch_state
    try:
        with _lock:
            if not job['targets']:
                job['targets'] = _queue_records(plan)
        from core import posting_pace
        for index, target in enumerate(plan):
            seconds = posting_pace.gap_seconds(plan[index - 1], target) if index else 0
            if seconds > 0 and not is_stop_requested():
                until = datetime.now().astimezone() + timedelta(seconds=seconds)
                with _lock:job["resting_until"] = until.isoformat(timespec="seconds")
                set_batch_state("running", f"Nghỉ đến {until:%H:%M} trước lượt tiếp theo để giãn nhịp đăng.")
                try:
                    _rest(seconds, is_stop_requested)
                finally:
                    with _lock:job.pop("resting_until", None)
            if is_stop_requested():
                job["status"]="stopped"
                break
            if not _wait_for_network(job, target["platform"], is_stop_requested, set_batch_state):
                job["status"]="stopped"
                if not is_stop_requested():job["stop_reason"]="offline"
                break
            item={k:target[k] for k in ("filename","schedule_time","content")}
            platform=target["platform"]
            item["platforms"]=["meta" if platform in {"facebook","instagram"} else platform]
            item["meta_targets"]=[platform] if platform in {"facebook","instagram"} else []
            record = job['targets'][index]
            with _lock:
                if is_stop_requested():
                    job["status"] = "stopped"
                    break
                record['status'] = 'running'
            if owner is not None:
                try:
                    from core import publish_history
                    publish_history.record_start(owner, job.get("id", ""), record)
                except Exception:
                    pass
            started = time.monotonic()
            try:
                path=safe_video(target["filename"])
                current={"size":path.stat().st_size,"mtime_ns":path.stat().st_mtime_ns}
                if current!=target.get("file_fingerprint"):raise ValueError("File đã thay đổi sau khi kiểm tra.")
                if target.get("connection")=="api":
                    # Official API: the platform confirms the result, so no 'unverified' state.
                    from core.api_publishing import ApiError, publish_target
                    from core.terminal_logger import log_line
                    log_line("START", platform, "API · " + target["filename"])
                    try:
                        result=publish_target(owner,target,path)
                        record.update(status=result["status"],url=result.get("url",""))
                        log_line("DONE", platform, "API · " + target["filename"], time.monotonic() - started)
                    except ApiError as error:
                        record.update(status="failed",error=str(error))
                        log_line("ERROR", platform, "API · " + target["filename"], time.monotonic() - started)
                    continue
                outcomes=run_batch_task_v2([BatchItem.model_validate(item)],click_post=True,profile=target["profile"],auto_shutdown=False)
                outcome = next(iter(outcomes or []), None)
                if outcome is None or outcome.get("status") == "error":
                    record.update(status="failed", error=(
                        "Trình duyệt báo chưa hoàn tất lượt đăng. Kiểm tra thông báo trên nền tảng."
                        if outcome else "Trình duyệt không trả về kết quả."
                    ))
                else:
                    record["status"] = outcome.get("receipt") or "submitted_unverified"
            except Exception as error:
                if legacy_stop_requested():
                    record["status"]="stopped";job["status"]="stopped";break
                record.update(status="failed",error="Không hoàn tất nơi đăng; kiểm tra phiên đăng nhập và nhật ký trước khi thử lại.")
            finally:
                _remember(owner, job, record, target, started)
        else:
            job["status"]="completed_with_errors" if any(t["status"]=="failed" for t in job["targets"]) else "completed"
    finally:
        with _lock:
            for record, target in zip(job['targets'], plan):
                if record['status'] == 'queued':
                    record['status'] = 'not_run'
                    _remember(owner, job, record, target)
        if job["status"]=="running":job["status"]="failed"
        set_batch_state(job["status"],"Tác vụ theo tài khoản đã kết thúc; kết quả gửi chưa xác minh cần kiểm tra trên nền tảng.")


def _api_command(owner, action, payload):
    """Official API connections. Secrets go in, never out; ApiError messages are user-facing."""
    from core import api_publishing as api
    if action == "api_status":
        return {"api": api.status(owner)}
    if action == "api_save_youtube_client":
        return {"api": api.save_youtube_client(owner, payload.get("client_id"), payload.get("client_secret"))}
    if action == "api_save_facebook_app":
        return {"api": api.save_facebook_app(owner, payload.get("app_id"), payload.get("app_secret"))}
    if action == "api_facebook_pages":
        return {"pages": api.facebook_pages(owner, payload.get("user_token"))}
    if action in {"api_connect_youtube", "api_connect_facebook"}:
        account_id = payload.get("account_id") or None
        if action == "api_connect_youtube":
            secret = api.youtube_authorize(owner)
            items, account_id = store.connect_api_account(owner, "youtube", secret, account_id)
            api.store_youtube_account(owner, account_id, secret)
        else:
            secret = api.take_facebook_page(owner, payload.get("page_id"))
            items, account_id = store.connect_api_account(owner, "facebook", secret, account_id)
            api.store_facebook_page(owner, account_id, secret)
        return {"items": items, "connected_id": account_id, "api": api.status(owner),
                "message": f"Đã kết nối {secret['title']} qua API chính thức."}
    raise ValueError("Thao tác API không hợp lệ.")


def _queue_records(plan):
    return [{**{key: item[key] for key in ('filename', 'account_id', 'account_name', 'platform', 'scheduled_for')},
             'status': 'queued', 'connection': item.get('connection', 'browser')} for item in plan]


def command(owner, action, payload):
    if action == "delete_video":
        from uuid import uuid4
        from main import BATCH_STATE, BATCH_STATE_LOCK
        from core.activity_log import emit

        filename = payload.get("filename")
        if not isinstance(filename, str) or Path(filename).name != filename or any(c in filename for c in "/\\:"):
            raise ValueError("Tên video không hợp lệ.")
        with _lock, store.LOCK, BATCH_STATE_LOCK:
            if BATCH_STATE["status"] in {"running", "stopping"} or any(job["status"] == "running" for job in _jobs.values()):
                raise ValueError("Chờ lượt đăng kết thúc trước khi xóa video.")
            settings = store.batch_settings(owner) or {}
            if store.target_drafts(owner).get(filename) or any(
                filename in group["files"] for group in settings.get("route_groups", [])
            ):
                raise ValueError("Hãy bỏ video khỏi ô đăng và lưu thay đổi trước khi xóa khỏi thư viện.")
            entry = Path(UPLOADS_DIR).resolve() / filename
            path = safe_video(filename)
            if path != entry or not path.is_file():
                raise ValueError("Không tìm thấy file video trong thư viện.")
            archive = path.parent.parent / "deleted-videos" / uuid4().hex
            try:
                archive.mkdir(parents=True)
                path.rename(archive / filename)
            except OSError as error:
                raise ValueError("Không thể di chuyển video. Hãy đóng trình phát hoặc đợi xử lý xong.") from error
        emit("info", "upload", "Đã chuyển video vào deleted-videos: " + filename)
        return {}
    if action=="accounts":return {"items":store.accounts(owner)}
    if action=="groups":return {"groups":store.groups(owner)}
    if action=="save_group":return {"groups":store.save_group(owner,payload.get('name'),payload.get('account_ids'),payload.get('id'))}
    if action=="delete_group":return {"groups":store.delete_group(owner,payload.get('id'))}
    if action=="draft_targets":return {"drafts":store.target_drafts(owner)}
    if action=="batch_settings":return {"settings":store.batch_settings(owner)}
    if action=="save_batch_settings":return {"settings":store.save_batch_settings(owner,payload)}
    if action=="save_targets":return {"drafts":store.save_targets(owner,payload.get("filename"),payload.get("targets"))}
    if action=='delete_account':
        with _lock:
            if any(identity==str(owner) and job['status']=='running' for (identity,_),job in _jobs.items()):raise ValueError('Chờ tác vụ đang chạy kết thúc trước khi xóa tài khoản.')
            items=store.delete_account(owner,payload.get('id'))
            from core.api_publishing import forget_account
            forget_account(owner,payload.get('id'))
        return {'items':items,'drafts':store.target_drafts(owner),'settings':store.batch_settings(owner),'groups':store.groups(owner)}
    if action.startswith("api_"):
        return _api_command(owner, action, payload)
    if action == "review_content":
        from core import content_review
        return {"reviews": content_review.review(owner, payload.get("videos"))}
    if action == "approve_content":
        from core import content_review
        return {"reviews": content_review.approve(owner, payload.get("videos"), payload.get("confirm_low") or [])}
    if action == "live_status":
        from core import live_publishing
        return {"live": live_publishing.status(owner)}
    if action == "live_set":
        from core import live_publishing
        return {"live": live_publishing.set_enabled(owner, payload.get("enabled"), payload.get("confirm") is True)}
    if action == "stats":
        from core import publish_history
        with _lock:
            active = [job["id"] for (identity, _), job in _jobs.items()
                      if identity == str(owner) and job["status"] == "running"]
        return {"stats": publish_history.stats(owner, active)}
    if action == "add_account":
        with store.LOCK:
            items = store.add_account(owner, payload.get("platform"), payload.get("name"), payload.get("identity_hint", ""))
            return {"items": items, "created_id": items[-1]["id"]}
    if action == "update_account":
        with _lock:
            if payload.get("enabled") is not None and any(
                identity == str(owner) and job["status"] == "running"
                for (identity, _), job in _jobs.items()
            ):
                raise ValueError("Chờ lô kết thúc trước khi bật hoặc tắt tài khoản.")
            return {"items": store.update_account(owner, payload.get("id"), enabled=payload.get("enabled"),
                confirm=payload.get("confirm") is True, name=payload.get("name"), identity_hint=payload.get("identity_hint"))}
    if action=="login_account":
        from browser_setup import setup_browser_profile
        item=store.account(owner,payload.get("id"))
        from core.publishing.browser_adapter import _BROWSER_EXECUTION_LOCK
        with _BROWSER_EXECUTION_LOCK:
            previous=os.environ.get("ACTIVE_BROWSER_PROFILE")
            store.begin_account_login(owner, item["id"])
            try:
                os.environ["ACTIVE_BROWSER_PROFILE"]=item["profile"]
                detected = setup_browser_profile(platform=item["platform"])
            finally:
                if previous is None:os.environ.pop("ACTIVE_BROWSER_PROFILE",None)
                else:os.environ["ACTIVE_BROWSER_PROFILE"]=previous
        items = store.finish_account_login(owner, item["id"], detected, auto_confirm=True)
        message = "Đã đăng nhập và lưu tài khoản." if detected else "Chưa đọc được tên tài khoản. Hãy đăng nhập lại."
        return {"message": message, "items": items}
    if action=="inspect":
        path=safe_video(payload.get("filename"))
        metadata=inspect_video(path)
        result={"metadata":metadata,"compatibility":{key:assess(metadata,value["platform"],key) for key,value in RULES.items()}}
        if payload.get('include_thumbnail') is True:
            from core.video_compatibility import video_thumbnail
            # Small cards request a display-sized image. Keep the original
            # high-resolution option for callers that need a larger preview.
            max_edge=GRID_THUMBNAIL_EDGE if payload.get('thumbnail_variant')=='grid' else 1920
            result['thumbnail']=video_thumbnail(path,max_edge=max_edge)
        return result
    if action=="recovery":
        # After a crash or power cut: the post that may be half done and the ones never run.
        from core import publish_history
        with _lock:active=[job["id"] for (identity,_),job in _jobs.items() if identity==str(owner) and job.get("status")=="running"]
        return {"recovery":publish_history.recovery(owner,active)}
    if action=="recovery_ack":
        from core import publish_history
        job_id=payload.get("job_id")
        if not isinstance(job_id,str) or not job_id or len(job_id)>80:raise ValueError("Mã tác vụ không hợp lệ.")
        publish_history.record_ack(owner,job_id)
        return {"recovery":None}
    if action=="guide":
        # Help panel: the same schedule limits and pace rules the server enforces.
        from core.schedule_policy import describe_policy_for_ui
        from core import posting_pace
        return {"schedule_policy":describe_policy_for_ui(),"pace":posting_pace.summary()}
    if action=="jobs":
        with _lock:return {"jobs":[json.loads(json.dumps({k:v for k,v in job.items() if k!='digest'})) for (identity,_),job in _jobs.items() if identity==str(owner)]}
    if action=="start":
        request_id=str(uuid.UUID(payload.get("request_id","")))
        digest=hashlib.sha256(json.dumps(payload.get("videos"),sort_keys=True).encode()).hexdigest()
        with _lock:
            existing=_jobs.get((str(owner),request_id))
            if existing:
                if existing['digest']!=digest:raise ValueError('Mã yêu cầu đã dùng cho nội dung khác.')
                return {'job':json.loads(json.dumps({k:v for k,v in existing.items() if k!='digest'}))}
    if action in {"preview","start"}:
        plan=store.plan_targets(owner,payload.get("videos"),UPLOADS_DIR)
        if action=="preview":
            from core import content_review
            from core import live_publishing
            from core import posting_pace
            return {"targets":[{k:v for k,v in item.items() if k not in {"profile","content"}} for item in plan],
                    "reviews":content_review.review(owner,payload.get("videos")),"live":live_publishing.status(owner),
                    "pace":posting_pace.check(owner,plan)}
        from core import live_publishing
        live_publishing.require(owner)
        for item in plan:
            if item["compatibility"]["status"] in {"unknown","warning"} and not item["confirmed"]:
                raise ValueError("Cần xác nhận cảnh báo hoặc điều kiện chưa kiểm chứng cho từng nơi đăng.")
            content=item["content"].get(item["platform"],{})
            if not content.get("description","").strip() or (item["platform"]=="youtube" and not content.get("title","").strip()):
                raise ValueError("Còn nơi đăng thiếu tiêu đề/mô tả.")
        from core import content_review
        content_review.require_approved(owner,payload.get("videos"))
        from core import posting_pace
        posting_pace.require_within_limits(owner,plan)
        request_id=str(uuid.UUID(payload.get("request_id","")))
        digest=hashlib.sha256(json.dumps(payload.get("videos"),sort_keys=True).encode()).hexdigest()
        from main import get_batch_state, set_batch_state
        from core.batch_control import clear_stop
        with _lock:
            identity=(str(owner),request_id)
            if identity in _jobs:
                if _jobs[identity]["digest"]!=digest:raise ValueError("Mã yêu cầu đã dùng cho nội dung khác.")
                return {"job":{k:v for k,v in _jobs[identity].items() if k!='digest'}}
            if get_batch_state().get("status") in {"running","stopping"}:
                raise ValueError("Đang có tiến trình; chờ kết thúc trước khi đăng.")
            selected_ids = {item["account_id"] for item in plan}
            if any(item["id"] in selected_ids and not item["enabled"] for item in store.accounts(owner)):
                raise ValueError("Có tài khoản vừa tắt đăng. Kiểm tra lô lại trước khi bắt đầu.")
            if len(_jobs)>=32:
                done=next((key for key,value in _jobs.items() if value['status']!='running'),None)
                if done is None:raise ValueError("Hàng đợi đầy.")
                del _jobs[done]
            clear_stop();set_batch_state("running","Đang gửi lịch theo từng tài khoản/kênh.")
            job={"id":request_id,"status":"running","targets":_queue_records(plan),"digest":digest};_jobs[identity]=job
            try:
                from core import publish_history
                publish_history.record_job(owner,request_id,len(plan),targets=plan)
            except Exception:
                pass
            threading.Thread(target=_run,args=(job,plan,owner),daemon=True).start()
            return {"job":{k:v for k,v in job.items() if k!='digest'}}
    if action in {"status", "stop"}:
        with _lock:
            job=_jobs.get((str(owner),payload.get("id")))
            if job is None:raise ValueError("Không tìm thấy tác vụ; không tự gửi lại khi mất theo dõi.")
            if action == "stop" and job["status"] == "running":
                job["stop_requested"] = True
            return {"job":json.loads(json.dumps({k:v for k,v in job.items() if k!='digest'}))}
    raise ValueError("Thao tác không được hỗ trợ.")


@router.post("/command")
async def workspace_command(req: Command, principal=Depends(allow_guest_tool_or_require_permissions())):
    if principal and principal.role_name not in {"USER","EDITOR","PUBLISHER"}:
        raise HTTPException(403,"Chức năng dành cho người dùng công cụ đăng video.")
    if os.environ.get("AUTOPOST_CENTRAL_ACCOUNTS_ENABLED")=="1":
        raise HTTPException(403,"Dùng Native bridge với danh tính đã xác minh.")
    from core.config import Config
    if Config.AUTH_ENFORCE and not Config.GUEST_TOOL_ACCESS_ENABLED:
        permission = {
            "start": PUBLISH_EXECUTE, "status": PUBLISH_READ, "jobs": PUBLISH_READ,
            "add_account": PLATFORM_MANAGE, "update_account": PLATFORM_MANAGE, "login_account": PLATFORM_MANAGE,
            "delete_account": PLATFORM_MANAGE,
            "api_save_youtube_client": PLATFORM_MANAGE, "api_connect_youtube": PLATFORM_MANAGE,
            "api_save_facebook_app": PLATFORM_MANAGE, "api_facebook_pages": PLATFORM_MANAGE,
            "api_connect_facebook": PLATFORM_MANAGE,
            "save_group": PLATFORM_MANAGE, "delete_group": PLATFORM_MANAGE,
            "save_targets": CONTENT_WRITE,
            "stop": PUBLISH_EXECUTE,
            "delete_video": CONTENT_WRITE,
            "approve_content": CONTENT_APPROVE, "stats": PUBLISH_READ, "live_set": PUBLISH_EXECUTE,
            "recovery": PUBLISH_READ, "recovery_ack": PUBLISH_EXECUTE,
            "save_batch_settings": CONTENT_WRITE,
        }.get(req.action, CONTENT_READ)
        if principal is None or not principal.has_permission(permission):
            raise HTTPException(403,"Insufficient permission.")
    try:
        return {"success":True,**await asyncio.to_thread(command,str(principal.user_id) if principal else "local-workspace",req.action,req.payload)}
    except (ValueError,TypeError,KeyError) as error:
        raise HTTPException(400,str(error))
