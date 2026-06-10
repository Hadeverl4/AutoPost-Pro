import json
import time
import concurrent.futures
from google import genai
from google.genai import types
from core.ai_settings import load_ai_settings
from core.models import VideoData, SocialContent
from core.terminal_logger import log_line, timer_elapsed, timer_start

def generate_content_sync(video: VideoData, prompt_template: str) -> SocialContent:
    ai_settings = load_ai_settings()
    if not ai_settings["api_key"]:
        raise Exception("Chưa thiết lập GEMINI_API_KEY.")

    client = genai.Client(api_key=ai_settings["api_key"])
    final_prompt = prompt_template.replace("{video_script}", video.script or "")
    
    max_retries = 3
    backoff_delay = 8.0
    
    total_timer = timer_start()
    log_line("START", "AI", f"Gọi Gemini tạo nội dung: {video.filename}")
    
    for attempt in range(max_retries):
        attempt_timer = timer_start()
        log_line("RUN", "AI", f"Lần thử {attempt + 1}/{max_retries}: {video.filename}")
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(
            client.models.generate_content,
            model=ai_settings["model"],
            contents=final_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SocialContent,
            )
        )
        try:
            response = future.result(timeout=40.0)
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            result = SocialContent(**json.loads(text.strip()))
            log_line("DONE", "AI", f"Tạo nội dung thành công ở lần thử {attempt + 1}: {video.filename}", timer_elapsed(total_timer))
            return result
        except concurrent.futures.TimeoutError:
            future.cancel()
            error_message = "Gemini timeout sau 40 giây"
            log_line("WARN", "AI", f"Lần thử {attempt + 1} thất bại: {error_message}", timer_elapsed(attempt_timer))
            if attempt == max_retries - 1:
                log_line("ERROR", "AI", f"Tạo nội dung thất bại sau {max_retries} lần thử: {video.filename}", timer_elapsed(total_timer))
                raise Exception(f"API AI (Gemini) bị treo sau {max_retries} lần thử timeout!")
            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            time.sleep(backoff_delay)
            backoff_delay *= 2.0
        except Exception as e:
            log_line("WARN", "AI", f"Lần thử {attempt + 1} thất bại: {e}", timer_elapsed(attempt_timer))
            if attempt == max_retries - 1:
                log_line("ERROR", "AI", f"Tạo nội dung thất bại sau {max_retries} lần thử: {video.filename}", timer_elapsed(total_timer))
                raise Exception(f"API AI (Gemini) bị treo hoặc lỗi liên tục sau {max_retries} lần thử! Chi tiết: {e}")
            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            time.sleep(backoff_delay)
            backoff_delay *= 2.0
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
