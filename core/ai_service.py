import concurrent.futures
import json
import time
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import types

from core.ai_settings import load_ai_settings
from core.batch_control import BatchStoppedError, is_stop_requested
from core.models import SocialContent, VideoData
from core.terminal_logger import log_line, timer_elapsed, timer_start


@dataclass(frozen=True)
class AIGenerationResult:
    content: SocialContent
    model_name: str
    final_prompt: str
    attempt_count: int
    latency_ms: int
    input_tokens: Optional[int]
    output_tokens: Optional[int]


class AIGenerationError(Exception):
    def __init__(
        self,
        message: str,
        attempt_count: int,
        latency_ms: int,
        cause: Optional[BaseException] = None,
    ):
        super().__init__(message)
        self.attempt_count = attempt_count
        self.latency_ms = latency_ms
        self.cause = cause


def _raise_if_stopped():
    if is_stop_requested():
        raise BatchStoppedError("Tiến trình đã được dừng theo yêu cầu.")


def _wait_for_future_or_stop(future, timeout_seconds: float):
    start = time.time()
    while True:
        _raise_if_stopped()
        elapsed = time.time() - start
        remaining = timeout_seconds - elapsed
        if remaining <= 0:
            raise concurrent.futures.TimeoutError()
        try:
            return future.result(timeout=min(0.5, remaining))
        except concurrent.futures.TimeoutError:
            continue


def _usage_value(usage, *names):
    if usage is None:
        return None
    for name in names:
        value = getattr(usage, name, None)
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    return None


def _usage_counts(response):
    usage = getattr(response, "usage_metadata", None)
    input_tokens = _usage_value(
        usage,
        "prompt_token_count",
        "input_token_count",
        "prompt_tokens",
    )
    output_tokens = _usage_value(
        usage,
        "candidates_token_count",
        "output_token_count",
        "completion_token_count",
        "output_tokens",
    )
    return input_tokens, output_tokens


def generate_content_with_metrics(
    video: VideoData,
    prompt_template: str,
    client=None,
    ai_settings=None,
) -> AIGenerationResult:
    settings = dict(ai_settings or load_ai_settings())
    if not settings.get("api_key"):
        raise AIGenerationError("Chưa thiết lập GEMINI_API_KEY.", 0, 0)

    model_name = str(settings.get("model") or "").strip()
    client = client or genai.Client(api_key=settings["api_key"])
    final_prompt = prompt_template.replace("{video_script}", video.script or "")

    max_retries = 3
    backoff_delay = 8.0

    total_timer = timer_start()
    total_started = time.perf_counter()
    log_line("START", "AI", f"Gọi Gemini tạo nội dung: {video.filename}")

    for attempt in range(max_retries):
        attempt_timer = timer_start()
        log_line("RUN", "AI", f"Lần thử {attempt + 1}/{max_retries}: {video.filename}")
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(
            client.models.generate_content,
            model=model_name,
            contents=final_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SocialContent,
            ),
        )
        try:
            response = _wait_for_future_or_stop(future, 40.0)
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]

            result = SocialContent(**json.loads(text.strip()))
            input_tokens, output_tokens = _usage_counts(response)
            latency_ms = int((time.perf_counter() - total_started) * 1000)
            log_line(
                "DONE",
                "AI",
                f"Tạo nội dung thành công ở lần thử {attempt + 1}: {video.filename}",
                timer_elapsed(total_timer),
            )
            return AIGenerationResult(
                content=result,
                model_name=model_name,
                final_prompt=final_prompt,
                attempt_count=attempt + 1,
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        except BatchStoppedError:
            future.cancel()
            log_line(
                "STOP",
                "AI",
                f"Đã dừng trong lúc chờ Gemini: {video.filename}",
                timer_elapsed(attempt_timer),
            )
            raise
        except concurrent.futures.TimeoutError:
            future.cancel()
            error_message = "Gemini timeout sau 40 giây"
            log_line(
                "WARN",
                "AI",
                f"Lần thử {attempt + 1} thất bại: {error_message}",
                timer_elapsed(attempt_timer),
            )
            if attempt == max_retries - 1:
                log_line(
                    "ERROR",
                    "AI",
                    f"Tạo nội dung thất bại sau {max_retries} lần thử: {video.filename}",
                    timer_elapsed(total_timer),
                )
                raise AIGenerationError(
                    f"API AI (Gemini) bị treo sau {max_retries} lần thử timeout!",
                    max_retries,
                    int((time.perf_counter() - total_started) * 1000),
                )
            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            sleep_started = time.time()
            while time.time() - sleep_started < backoff_delay:
                _raise_if_stopped()
                time.sleep(0.5)
            backoff_delay *= 2.0
        except Exception as error:
            if isinstance(error, AIGenerationError):
                raise
            log_line(
                "WARN",
                "AI",
                f"Lần thử {attempt + 1} thất bại: {error}",
                timer_elapsed(attempt_timer),
            )
            if attempt == max_retries - 1:
                log_line(
                    "ERROR",
                    "AI",
                    f"Tạo nội dung thất bại sau {max_retries} lần thử: {video.filename}",
                    timer_elapsed(total_timer),
                )
                raise AIGenerationError(
                    f"API AI (Gemini) bị treo hoặc lỗi liên tục sau {max_retries} lần thử! Chi tiết: {error}",
                    max_retries,
                    int((time.perf_counter() - total_started) * 1000),
                    cause=error,
                ) from error
            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            sleep_started = time.time()
            while time.time() - sleep_started < backoff_delay:
                _raise_if_stopped()
                time.sleep(0.5)
            backoff_delay *= 2.0
        finally:
            executor.shutdown(wait=False, cancel_futures=True)


def generate_content_sync(video: VideoData, prompt_template: str) -> SocialContent:
    """Compatibility wrapper for the pre-KLCN batch pipeline."""
    return generate_content_with_metrics(video, prompt_template).content
