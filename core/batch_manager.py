import os
import time
import json
import traceback
from datetime import datetime
from typing import List, Dict
from core.config import SCREENSHOTS_DIR
from core.models import BatchItem, VideoData
from core.excel_utils import load_video_scripts
from core.ai_service import generate_content_sync
from core.batch_control import BatchStoppedError, is_stop_requested
from core.schedule_policy import build_violation_message
from core.terminal_logger import format_duration, log_line, log_section, timer_elapsed, timer_start
from engines.youtube_engine import upload_to_youtube
from engines.tiktok_engine import upload_to_tiktok
from engines.meta_reels_engine import upload_to_meta_reels
from engines.x_engine import upload_to_x
from engines.threads_engine import upload_to_threads

def _content(platform_content, field: str, default: str = "") -> str:
    value = getattr(platform_content, field, default)
    return value if value is not None else default

def _run_platform_step(results: List[Dict], video_name: str, platform: str, runner):
    started_at = datetime.now().isoformat(timespec="seconds")
    step_timer = timer_start()
    log_line("START", platform, f"Bắt đầu xử lý: {video_name}")
    try:
        runner()
        elapsed = timer_elapsed(step_timer)
        results.append({
            "video": video_name,
            "platform": platform,
            "status": "success",
            "started_at": started_at,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
            "duration": format_duration(elapsed),
            "error": "",
        })
        log_line("DONE", platform, f"Hoàn tất: {video_name}", elapsed)
    except Exception as e:
        elapsed = timer_elapsed(step_timer)
        error_text = str(e)
        results.append({
            "video": video_name,
            "platform": platform,
            "status": "error",
            "started_at": started_at,
            "finished_at": datetime.now().isoformat(timespec="seconds"),
            "duration": format_duration(elapsed),
            "error": error_text,
        })
        log_line("ERROR", platform, f"{video_name}: {error_text}", elapsed)
        log_line("DETAIL", platform, "Chi tiết lỗi bên dưới.")
        traceback.print_exc()

def _save_batch_report(results: List[Dict]):
    report_path = os.path.join(SCREENSHOTS_DIR, "batch_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    log_line("INFO", "Report", f"Đã lưu báo cáo: {os.path.abspath(report_path)}")


def _raise_if_stopped():
    if is_stop_requested():
        raise BatchStoppedError("Tiến trình đã được dừng theo yêu cầu.")

def run_batch_task_v2(batch: List[BatchItem], click_post: bool = True, pipeline_start_time: float = None, profile: str = "browser_profile", auto_shutdown: bool = False):
    os.environ["ACTIVE_BROWSER_PROFILE"] = profile
    if pipeline_start_time is None:
        pipeline_start_time = time.time()
    log_section("BẮT ĐẦU TIẾN TRÌNH UPLOAD HÀNG LOẠT")
    log_line("INFO", "Batch", f"Số video: {len(batch)}")
    log_line("INFO", "Batch", f"Chế độ bấm nút cuối: {'BẬT - đăng/lên lịch thật' if click_post else 'TẮT - chỉ chạy thử'}")
    log_line("INFO", "Profile", profile)

    for item in batch:
        violation_message = build_violation_message(item.schedule_time, item.platforms)
        if violation_message:
            raise ValueError(f"{item.filename}: {violation_message}")

    from playwright.sync_api import sync_playwright
    results = []
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    user_data_dir = os.path.join(project_root, profile)

    launch_args = [
        "--start-maximized",
        "--test-type",
        "--disable-blink-features=AutomationControlled",
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-default-apps",
        "--disable-sync",
        "--disable-features=Translate,MediaRouter,OptimizationHints"
    ]

    with sync_playwright() as p:
        browser_context = None
        try:
            log_line("START", "Browser", "Mở một cửa sổ Chrome dùng xuyên suốt toàn bộ chuỗi.")
            browser_context = p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=False,
                channel="chrome",
                no_viewport=True,
                args=launch_args,
                ignore_default_args=["--enable-automation"]
            )

            for idx, item in enumerate(batch):
                _raise_if_stopped()
                video_timer = timer_start()
                vid_path = f"uploads/{item.filename}"
                log_section(f"VIDEO {idx + 1}/{len(batch)}")
                log_line("START", "Video", item.filename)
                log_line("INFO", "Schedule", item.schedule_time)
                log_line("INFO", "Platforms", ", ".join(item.platforms))
                if "meta" in item.platforms:
                    log_line("INFO", "Meta targets", ", ".join(item.meta_targets))

                if "youtube" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results, item.filename, "YouTube",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_youtube(
                            vid_path,
                            _content(item.content.youtube, "title", item.filename),
                            _content(item.content.youtube, "description"),
                            schedule_time=item.schedule_time,
                            click_publish=click_post,
                            browser_context=browser_context,
                        ),
                    )

                if "tiktok" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results, item.filename, "TikTok",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_tiktok(
                            vid_path,
                            _content(item.content.tiktok, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                    )

                if "meta" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results, item.filename, "Meta Reels",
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
                    )

                if "x" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results, item.filename, "X",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_x(
                            vid_path,
                            _content(item.content.x, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                    )

                if "threads" in item.platforms:
                    _raise_if_stopped()
                    _run_platform_step(
                        results, item.filename, "Threads",
                        lambda item=item, vid_path=vid_path, browser_context=browser_context: upload_to_threads(
                            vid_path,
                            _content(item.content.threads, "description"),
                            schedule_time=item.schedule_time,
                            click_post=click_post,
                            browser_context=browser_context,
                        ),
                    )

                log_line("DONE", "Video", f"Hoàn tất video {idx + 1}/{len(batch)}: {item.filename}", timer_elapsed(video_timer))

                if idx < len(batch) - 1:
                    log_line("WAIT", "Batch", "Nghỉ 5 giây trước khi chuyển sang video tiếp theo.")
                    time.sleep(5)
        except Exception as e:
            log_line("ERROR", "Browser", f"Lỗi khi khởi chạy trình duyệt hoặc đăng bài: {e}")
            traceback.print_exc()
        finally:
            if browser_context:
                try:
                    browser_context.close()
                    log_line("DONE", "Browser", "Đã đóng cửa sổ Chrome sau khi hoàn tất toàn bộ chuỗi.")
                except Exception:
                    pass

    success_count = sum(1 for r in results if r["status"] == "success")
    error_count = sum(1 for r in results if r["status"] == "error")
    _save_batch_report(results)
    
    elapsed_time = time.time() - pipeline_start_time

    log_section("HOÀN TẤT TOÀN BỘ TIẾN TRÌNH")
    log_line("DONE", "Summary", f"{success_count} thành công, {error_count} lỗi", elapsed_time)
    log_line("INFO", "Duration", f"Tổng thời gian đã tiến hành hẹn lịch: {format_duration(elapsed_time)}")
    log_line("INFO", "Finished", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    if auto_shutdown:
        log_line("INFO", "Shutdown", "Hệ thống sẽ tự động tắt máy tính sau 60 giây.")
        log_line("INFO", "Shutdown", "Gõ 'shutdown /a' trong CMD/Terminal để hủy bỏ.")
        os.system("shutdown /s /t 60")

def smart_prepare_and_run_task(batch: List[BatchItem], prompt: str, click_post: bool = True, profile: str = "browser_profile", auto_shutdown: bool = False):
    os.environ["ACTIVE_BROWSER_PROFILE"] = profile
    pipeline_start_time = time.time()
    log_section("BẮT ĐẦU TIẾN TRÌNH SMART BATCH")

    for item in batch:
        violation_message = build_violation_message(item.schedule_time, item.platforms)
        if violation_message:
            raise ValueError(f"{item.filename}: {violation_message}")

    for idx, item in enumerate(batch):
        _raise_if_stopped()
        if not any([
            item.content.youtube.title, item.content.youtube.description,
            item.content.tiktok.description, item.content.facebook.description,
            item.content.instagram.description, item.content.x.description,
            item.content.threads.description
        ]):
            ai_timer = timer_start()
            log_line("START", "AI", f"[{idx + 1}/{len(batch)}] Tạo nội dung cho: {item.filename}")
            try:
                _raise_if_stopped()
                # Đọc kịch bản nếu có
                scripts = load_video_scripts()
                script_content = scripts.get(item.filename, "")
                v_data = VideoData(filename=item.filename, script=script_content)
                gen_data = generate_content_sync(v_data, prompt)
                item.content = gen_data
                log_line("DONE", "AI", f"Đã tạo nội dung cho: {item.filename}", timer_elapsed(ai_timer))
            except BatchStoppedError:
                log_line("STOP", "AI", f"Đã dừng trong lúc tạo nội dung cho: {item.filename}", timer_elapsed(ai_timer))
                raise
            except Exception as e:
                log_line("ERROR", "AI", f"Lỗi khi tạo nội dung cho {item.filename}: {e}", timer_elapsed(ai_timer))
        else:
            log_line("SKIP", "AI", f"[{idx + 1}/{len(batch)}] Đã có nội dung: {item.filename}")
                
    run_batch_task_v2(batch, click_post, pipeline_start_time, profile, auto_shutdown)
