import json
import os
import time
import traceback
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from core.ai_service import AIGenerationError, generate_content_sync
from core.batch_control import BatchStoppedError, is_stop_requested
from core.config import PROJECT_ROOT, SCREENSHOTS_DIR
from core.video_drafts import load_drafts, save_draft
from core.excel_utils import load_video_scripts
from core.models import BatchItem, VideoData
from core.schedule_policy import build_violation_message
from core.terminal_logger import (
    format_duration,
    log_line,
    log_section,
    timer_elapsed,
    timer_start,
)
from engines.meta_reels_engine import upload_to_meta_reels
from engines.threads_engine import upload_to_threads
from engines.tiktok_engine import upload_to_tiktok
from engines.x_engine import upload_to_x
from engines.youtube_engine import upload_to_youtube


def _content(platform_content, field: str, default: str = "") -> str:
    value = getattr(platform_content, field, default)
    return value if value is not None else default


def _get_missing_content_fields(item: BatchItem) -> List[str]:
    missing: List[str] = []

    if "youtube" in item.platforms:
        if not _content(item.content.youtube, "title").strip():
            missing.append("YouTube title")
        if not _content(item.content.youtube, "description").strip():
            missing.append("YouTube description")

    if "tiktok" in item.platforms and not _content(item.content.tiktok, "description").strip():
        missing.append("TikTok description")

    if "meta" in item.platforms:
        if "facebook" in item.meta_targets and not _content(item.content.facebook, "description").strip():
            missing.append("Facebook description")
        if "instagram" in item.meta_targets and not _content(item.content.instagram, "description").strip():
            missing.append("Instagram description")

    if "x" in item.platforms and not _content(item.content.x, "description").strip():
        missing.append("X description")

    if "threads" in item.platforms and not _content(item.content.threads, "description").strip():
        missing.append("Threads description")

    return missing


def _merge_generated_content(item: BatchItem, generated) -> None:
    if "youtube" in item.platforms:
        if not _content(item.content.youtube, "title").strip():
            item.content.youtube.title = _content(generated.youtube, "title")
        if not _content(item.content.youtube, "description").strip():
            item.content.youtube.description = _content(generated.youtube, "description")

    if "tiktok" in item.platforms and not _content(item.content.tiktok, "description").strip():
        item.content.tiktok.description = _content(generated.tiktok, "description")

    if "meta" in item.platforms:
        if "facebook" in item.meta_targets and not _content(item.content.facebook, "description").strip():
            item.content.facebook.description = _content(generated.facebook, "description")
        if "instagram" in item.meta_targets and not _content(item.content.instagram, "description").strip():
            item.content.instagram.description = _content(generated.instagram, "description")

    if "x" in item.platforms and not _content(item.content.x, "description").strip():
        item.content.x.description = _content(generated.x, "description")

    if "threads" in item.platforms and not _content(item.content.threads, "description").strip():
        item.content.threads.description = _content(generated.threads, "description")


ProgressCallback = Optional[Callable[[str, Dict[str, Any]], None]]


def _emit_progress(progress_callback: ProgressCallback, event: str, **payload) -> None:
    if progress_callback is None:
        return
    try:
        progress_callback(event, payload)
    except Exception as progress_error:
        # UI telemetry must never break the publishing flow.
        log_line("WARN", "Progress", f"Khong cap nhat duoc UI progress: {progress_error}")


def _run_platform_step(
    results: List[Dict],
    video_name: str,
    platform: str,
    runner,
    progress_callback: ProgressCallback = None,
    platform_key: Optional[str] = None,
):
    started_at = datetime.now().isoformat(timespec="seconds")
    step_timer = timer_start()
    progress_platform = platform_key or platform.lower()
    _emit_progress(
        progress_callback,
        "platform_start",
        filename=video_name,
        platform=progress_platform,
        label=platform,
        started_at=started_at,
    )
    log_line("START", platform, f"Bat dau xu ly: {video_name}")
    try:
        receipt = runner()
        elapsed = timer_elapsed(step_timer)
        finished_at = datetime.now().isoformat(timespec="seconds")
        results.append(
            {
                "video": video_name,
                "platform": platform,
                "status": "success",
                "started_at": started_at,
                "finished_at": finished_at,
                "duration": format_duration(elapsed),
                "error": "",
                "receipt": receipt if receipt in ("published", "scheduled", "submitted_unverified") else "",
            }
        )
        _emit_progress(
            progress_callback,
            "platform_success",
            filename=video_name,
            platform=progress_platform,
            label=platform,
            finished_at=finished_at,
            duration=format_duration(elapsed),
        )
        log_line("DONE", platform, f"Hoan tat: {video_name}", elapsed)
    except Exception as e:
        elapsed = timer_elapsed(step_timer)
        error_text = str(e)
        finished_at = datetime.now().isoformat(timespec="seconds")
        results.append(
            {
                "video": video_name,
                "platform": platform,
                "status": "error",
                "started_at": started_at,
                "finished_at": finished_at,
                "duration": format_duration(elapsed),
                "error": error_text,
            }
        )
        _emit_progress(
            progress_callback,
            "platform_error",
            filename=video_name,
            platform=progress_platform,
            label=platform,
            finished_at=finished_at,
            duration=format_duration(elapsed),
            error=error_text,
        )
        log_line("ERROR", platform, f"{video_name}: {error_text}", elapsed)
        log_line("DETAIL", platform, "Chi tiet loi ben duoi.")
        traceback.print_exc()


def _save_batch_report(results: List[Dict]):
    report_path = os.path.join(SCREENSHOTS_DIR, "batch_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    log_line("INFO", "Report", f"Da luu bao cao: {os.path.abspath(report_path)}")


def _raise_if_stopped():
    if is_stop_requested():
        raise BatchStoppedError("Tien trinh da duoc dung theo yeu cau.")


def _sleep_interruptible(seconds: float):
    started = time.time()
    while time.time() - started < seconds:
        _raise_if_stopped()
        time.sleep(min(0.5, max(0.0, seconds - (time.time() - started))))


def run_batch_task_v2(batch, click_post=True, pipeline_start_time=None, profile="browser_profile", auto_shutdown=False, progress_callback=None):
    # Account login, persistent workers and legacy batch share process environment.
    from core.publishing.browser_adapter import _BROWSER_EXECUTION_LOCK
    with _BROWSER_EXECUTION_LOCK:
        _raise_if_stopped()
        previous=os.environ.get("ACTIVE_BROWSER_PROFILE")
        try:
            return _run_batch_task_v2(batch,click_post,pipeline_start_time,profile,auto_shutdown,progress_callback)
        finally:
            if previous is None:os.environ.pop("ACTIVE_BROWSER_PROFILE",None)
            else:os.environ["ACTIVE_BROWSER_PROFILE"]=previous


def _run_batch_task_v2(
    batch: List[BatchItem],
    click_post: bool = True,
    pipeline_start_time: float = None,
    profile: str = "browser_profile",
    auto_shutdown: bool = False,
    progress_callback: ProgressCallback = None,
):
    os.environ["ACTIVE_BROWSER_PROFILE"] = profile
    if pipeline_start_time is None:
        pipeline_start_time = time.time()

    log_section("BAT DAU TIEN TRINH UPLOAD HANG LOAT")
    log_line("INFO", "Batch", f"So video: {len(batch)}")
    log_line(
        "INFO",
        "Batch",
        f"Che do bam nut cuoi: {'BAT - dang/len lich that' if click_post else 'TAT - chi chay thu'}",
    )
    log_line("INFO", "Profile", profile)

    for item in batch:
        violation_message = build_violation_message(item.schedule_time, item.platforms)
        if violation_message:
            raise ValueError(f"{item.filename}: {violation_message}")

    from playwright.sync_api import sync_playwright
    from core.runtime_paths import CHROME_LAUNCH_ARGS

    results = []
    project_root = PROJECT_ROOT
    user_data_dir = os.path.join(project_root, profile)

    launch_args = list(CHROME_LAUNCH_ARGS)

    with sync_playwright() as p:
        browser_context = None
        try:
            log_line("START", "Browser", "Mo mot cua so Chrome dung xuyen suot toan bo chuoi.")
            browser_context = p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=False,
                channel="chrome",
                no_viewport=True,
                args=launch_args,
                ignore_default_args=["--enable-automation"],
            )

            for idx, item in enumerate(batch):
                _raise_if_stopped()
                video_timer = timer_start()
                vid_path = f"uploads/{item.filename}"
                _emit_progress(
                    progress_callback,
                    "video_start",
                    filename=item.filename,
                    index=idx,
                    total=len(batch),
                )
                log_section(f"VIDEO {idx + 1}/{len(batch)}")
                log_line("START", "Video", item.filename)
                log_line("INFO", "Schedule", item.schedule_time)
                log_line("INFO", "Platforms", ", ".join(item.platforms))
                if "meta" in item.platforms:
                    log_line("INFO", "Meta targets", ", ".join(item.meta_targets))

                if "youtube" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results,
                        item.filename,
                        "YouTube",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_youtube(
                            vid_path,
                            _content(item.content.youtube, "title", item.filename),
                            _content(item.content.youtube, "description"),
                            schedule_time=item.schedule_time,
                            click_publish=click_post,
                            browser_context=browser_context,
                        ),
                        progress_callback,
                        "youtube",
                    )

                if "tiktok" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results,
                        item.filename,
                        "TikTok",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_tiktok(
                            vid_path,
                            _content(item.content.tiktok, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                        progress_callback,
                        "tiktok",
                    )

                if "meta" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results,
                        item.filename,
                        "Meta Reels",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_meta_reels(
                            vid_path,
                            _content(item.content.facebook, "description"),
                            caption_text_ig=_content(item.content.instagram, "description"),
                            schedule_time=item.schedule_time,
                            click_publish=click_post,
                            browser_context=browser_context,
                            publish_facebook="facebook" in item.meta_targets,
                            publish_instagram="instagram" in item.meta_targets,
                        ),
                        progress_callback,
                        "meta",
                    )

                if "x" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results,
                        item.filename,
                        "X",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_x(
                            vid_path,
                            _content(item.content.x, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                        progress_callback,
                        "x",
                    )

                if "threads" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results,
                        item.filename,
                        "Threads",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_threads(
                            vid_path,
                            _content(item.content.threads, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                        progress_callback,
                        "threads",
                    )

                video_results = [result for result in results if result["video"] == item.filename]
                video_has_error = any(result["status"] == "error" for result in video_results)
                _emit_progress(
                    progress_callback,
                    "video_done",
                    filename=item.filename,
                    index=idx,
                    total=len(batch),
                    status="completed_with_errors" if video_has_error else "completed",
                    duration=format_duration(timer_elapsed(video_timer)),
                )
                log_line("DONE", "Video", f"Hoan tat video {idx + 1}/{len(batch)}: {item.filename}", timer_elapsed(video_timer))

                if idx < len(batch) - 1:
                    log_line("WAIT", "Batch", "Nghi 5 giay truoc khi chuyen sang video tiep theo.")
                    time.sleep(5)
        except Exception as e:
            log_line("ERROR", "Browser", f"Loi khi khoi chay trinh duyet hoac dang bai: {e}")
            traceback.print_exc()
            raise
        finally:
            if browser_context:
                try:
                    browser_context.close()
                    log_line("DONE", "Browser", "Da dong cua so Chrome sau khi hoan tat toan bo chuoi.")
                except Exception:
                    pass

    success_count = sum(1 for r in results if r["status"] == "success")
    error_count = sum(1 for r in results if r["status"] == "error")
    try:
        _save_batch_report(results)
    except OSError:
        log_line("WARN", "Report", "Không ghi được báo cáo cục bộ; đã giữ kết quả đăng trong app.")

    elapsed_time = time.time() - pipeline_start_time
    log_section("HOAN TAT TOAN BO TIEN TRINH")
    log_line("DONE", "Summary", f"{success_count} thanh cong, {error_count} loi", elapsed_time)
    log_line("INFO", "Duration", f"Tong thoi gian da tien hanh hen lich: {format_duration(elapsed_time)}")
    log_line("INFO", "Finished", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    if auto_shutdown:
        log_line("INFO", "Shutdown", "He thong se tu dong tat may tinh sau 60 giay.")
        log_line("INFO", "Shutdown", "Go 'shutdown /a' trong CMD/Terminal de huy bo.")
        os.system("shutdown /s /t 60")

    return results


def smart_prepare_and_run_task(
    batch: List[BatchItem],
    prompt: str,
    click_post: bool = True,
    profile: str = "browser_profile",
    auto_shutdown: bool = False,
    progress_callback: ProgressCallback = None,
):
    os.environ["ACTIVE_BROWSER_PROFILE"] = profile
    pipeline_start_time = time.time()
    log_section("BAT DAU TIEN TRINH SMART BATCH")
    scripts = load_video_scripts()
    ready_batch: List[BatchItem] = []
    ai_failures: List[Dict] = []

    for item in batch:
        violation_message = build_violation_message(item.schedule_time, item.platforms)
        if violation_message:
            raise ValueError(f"{item.filename}: {violation_message}")

    drafts = load_drafts()
    pending = list(enumerate(batch))
    failures = {}
    for recovery_round in range(2):
        retry_items = []
        for idx, item in pending:
            _raise_if_stopped()
            missing_fields = _get_missing_content_fields(item)
            if not missing_fields:
                _emit_progress(progress_callback, "ai_ready", filename=item.filename, index=idx, total=len(batch))
                ready_batch.append(item)
                failures.pop(item.filename, None)
                continue
            if recovery_round:
                _sleep_interruptible(8.0)
                log_line("INFO", "AI", f"Quay lai bu noi dung cho video loi: {item.filename}")
            ai_timer = timer_start()
            _emit_progress(progress_callback, "ai_start", filename=item.filename, index=idx, total=len(batch))
            try:
                draft = drafts.get(item.filename, {})
                script_content = draft.get("script", scripts.get(item.filename, ""))
                v_data = VideoData(filename=item.filename, script=script_content)
                gen_data = generate_content_sync(v_data, prompt)
                _merge_generated_content(item, gen_data)
                # Persist partial successes too; recovery only fills fields still empty.
                current = load_drafts().get(item.filename, {})
                fields = {}
                for platform, prefix in [("youtube", "yt"), ("tiktok", "tt"), ("facebook", "fb"),
                                         ("instagram", "ig"), ("x", "x"), ("threads", "th")]:
                    for field, suffix in [("description", "desc"), ("title", "title")]:
                        key = f"{prefix}_{suffix}"
                        value = _content(getattr(item.content, platform), field)
                        if (field == "description" or platform == "youtube") and value.strip() and not current.get(key, "").strip():
                            fields[key] = value
                if fields:
                    save_draft(item.filename, fields)
                still_missing = _get_missing_content_fields(item)
                if still_missing:
                    raise ValueError(f"AI chua bu du noi dung: {', '.join(still_missing)}")
                _emit_progress(progress_callback, "ai_success", filename=item.filename, index=idx,
                               total=len(batch), content=item.content.model_dump())
                ready_batch.append(item)
                failures.pop(item.filename, None)
                log_line("DONE", "AI", f"Da bu du noi dung cho: {item.filename}", timer_elapsed(ai_timer))
            except BatchStoppedError:
                raise
            except Exception as error:
                code = getattr(error, "error_code", None) or "AI_ERROR"
                _emit_progress(progress_callback, "ai_error", filename=item.filename, index=idx,
                               total=len(batch), error_code=code, error=str(error), content=item.content.model_dump())
                if code in {"AUTH_OR_PERMISSION", "REQUEST_REJECTED", "QUOTA_EXHAUSTED", "BILLING_REQUIRED"}:
                    raise
                failures[item.filename] = {"filename": item.filename, "error_code": code, "error": str(error)}
                retry_items.append((idx, item))
                log_line("ERROR", "AI", f"{item.filename}: {error}", timer_elapsed(ai_timer))
        pending = retry_items
        if not pending:
            break
    ai_failures = list(failures.values())
    # Keep the original video order when handing the recovered batch to publishing.
    ready_names = {item.filename for item in ready_batch}
    ready_batch = [item for item in batch if item.filename in ready_names]

    if ai_failures:
        failed_names = ", ".join(item["filename"] for item in ai_failures)
        log_line(
            "WARN",
            "AI",
            f"{len(ai_failures)} video khong the tao du noi dung va se khong duoc dang: {failed_names}",
        )

    if not ready_batch:
        raise RuntimeError("Khong co video nao du noi dung de tiep tuc buoc dang.")

    log_line(
        "INFO",
        "Batch",
        f"Chuyen {len(ready_batch)}/{len(batch)} video da du noi dung sang buoc dang.",
    )
    run_batch_task_v2(
        ready_batch,
        click_post,
        pipeline_start_time,
        profile,
        auto_shutdown,
        progress_callback,
    )
    return {
        "ready_count": len(ready_batch),
        "ai_failed_count": len(ai_failures),
        "ai_failures": ai_failures,
    }
