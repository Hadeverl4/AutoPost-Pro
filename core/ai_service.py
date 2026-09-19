import concurrent.futures
import json
import time
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from core.ai_settings import (
    DEFAULT_MODEL,
    DEFAULT_TERTIARY_MODEL,
    default_fallback_model,
    load_ai_settings,
)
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
        error_code: Optional[str] = None,
        model_name: Optional[str] = None,
    ):
        super().__init__(message)
        self.attempt_count = attempt_count
        self.latency_ms = latency_ms
        self.cause = cause
        self.error_code = error_code
        self.model_name = model_name


REQUEST_TIMEOUT_SECONDS = 35.0
OUTER_TIMEOUT_SECONDS = 40.0
MAX_ATTEMPTS = 3
INITIAL_BACKOFF_SECONDS = 4.0


@dataclass(frozen=True)
class AIErrorDecision:
    code: str
    message: str
    retryable: bool
    fallback_eligible: bool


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


def _sleep_with_stop(seconds: float):
    started = time.time()
    while time.time() - started < seconds:
        _raise_if_stopped()
        time.sleep(min(0.5, max(0.0, seconds - (time.time() - started))))


def _create_client(api_key: str):
    # Disable SDK-level retries so AutoPost owns retry/fallback behavior. Without
    # this, google-genai may retry internally while our outer timeout is also
    # counting down, which can make a provider error look like an app timeout.
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=int(REQUEST_TIMEOUT_SECONDS * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _provider_message(error: BaseException) -> str:
    message = getattr(error, "message", None)
    return str(message or error).strip()


def _classify_ai_error(error: BaseException) -> AIErrorDecision:
    if isinstance(error, concurrent.futures.TimeoutError) or "timeout" in type(error).__name__.lower():
        return AIErrorDecision(
            code="TIMEOUT",
            message="Gemini không phản hồi trong thời gian cho phép.",
            retryable=True,
            fallback_eligible=True,
        )

    if isinstance(error, genai_errors.APIError):
        status_code = int(getattr(error, "code", 0) or 0)
        provider_message = _provider_message(error)
        if status_code in {401, 403}:
            return AIErrorDecision(
                code="AUTH_OR_PERMISSION",
                message=(
                    "Gemini từ chối API key hoặc quyền truy cập "
                    f"(HTTP {status_code}): {provider_message}"
                ),
                retryable=False,
                fallback_eligible=False,
            )
        if status_code == 404:
            return AIErrorDecision(
                code="MODEL_UNAVAILABLE",
                message=f"Model Gemini hiện tại không khả dụng (HTTP 404): {provider_message}",
                retryable=False,
                fallback_eligible=True,
            )
        if status_code == 429:
            return AIErrorDecision(
                code="RATE_LIMIT",
                message=f"Gemini đang giới hạn tần suất/quota (HTTP 429): {provider_message}",
                retryable=True,
                fallback_eligible=False,
            )
        if status_code in {408, 500, 502, 503, 504}:
            return AIErrorDecision(
                code="PROVIDER_TEMPORARY",
                message=f"Dịch vụ Gemini đang lỗi/tải cao (HTTP {status_code}): {provider_message}",
                retryable=True,
                fallback_eligible=True,
            )
        if 400 <= status_code < 500:
            return AIErrorDecision(
                code="REQUEST_REJECTED",
                message=f"Gemini từ chối yêu cầu (HTTP {status_code}): {provider_message}",
                retryable=False,
                fallback_eligible=False,
            )
        return AIErrorDecision(
            code="PROVIDER_ERROR",
            message=f"Gemini trả lỗi: {provider_message}",
            retryable=True,
            fallback_eligible=True,
        )

    if isinstance(error, (json.JSONDecodeError, ValidationError)):
        return AIErrorDecision(
            code="INVALID_RESPONSE",
            message=f"Gemini trả nội dung không đúng cấu trúc: {error}",
            retryable=True,
            fallback_eligible=False,
        )

    return AIErrorDecision(
        code="UNKNOWN",
        message=f"Lỗi khi gọi Gemini: {error}",
        retryable=True,
        fallback_eligible=False,
    )


def generate_content_with_metrics(
    video: VideoData,
    prompt_template: str,
    client=None,
    ai_settings=None,
) -> AIGenerationResult:
    settings = dict(ai_settings or load_ai_settings())
    if not settings.get("api_key"):
        raise AIGenerationError("Chưa thiết lập GEMINI_API_KEY.", 0, 0)

    primary_model = str(settings.get("model") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    fallback_model = str(
        settings.get("fallback_model") or default_fallback_model(primary_model)
    ).strip()
    tertiary_model = str(
        settings.get("tertiary_model") or DEFAULT_TERTIARY_MODEL
    ).strip()
    candidate_models = []
    for model in (primary_model, fallback_model, tertiary_model):
        if model and model not in candidate_models:
            candidate_models.append(model)
    model_index = 0
    current_model = candidate_models[model_index]
    client = client or _create_client(settings["api_key"])
    final_prompt = prompt_template.replace("{video_script}", video.script or "")

    backoff_delay = INITIAL_BACKOFF_SECONDS

    total_timer = timer_start()
    total_started = time.perf_counter()
    log_line("START", "AI", f"Gọi Gemini tạo nội dung: {video.filename}")
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

    for attempt in range(MAX_ATTEMPTS):
        attempt_timer = timer_start()
        log_line(
            "RUN",
            "AI",
            f"Lần thử {attempt + 1}/{MAX_ATTEMPTS} | model={current_model}: {video.filename}",
        )
        future = executor.submit(
            client.models.generate_content,
            model=current_model,
            contents=final_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SocialContent,
            ),
        )
        try:
            response = _wait_for_future_or_stop(future, OUTER_TIMEOUT_SECONDS)
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, SocialContent):
                result = parsed
            elif parsed is not None:
                result = SocialContent.model_validate(parsed)
            else:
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
            executor.shutdown(wait=False, cancel_futures=True)
            return AIGenerationResult(
                content=result,
                model_name=current_model,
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
            executor.shutdown(wait=False, cancel_futures=True)
            raise
        except Exception as error:
            if isinstance(error, AIGenerationError):
                raise
            decision = _classify_ai_error(error)
            log_line(
                "WARN",
                "AI",
                f"{decision.code} | model={current_model} | {decision.message}",
                timer_elapsed(attempt_timer),
            )

            can_switch_model = (
                decision.fallback_eligible
                and model_index + 1 < len(candidate_models)
            )
            if can_switch_model and attempt < MAX_ATTEMPTS - 1:
                old_model = current_model
                model_index += 1
                current_model = candidate_models[model_index]
                log_line(
                    "WAIT",
                    "AI",
                    f"Chuyển model dự phòng: {old_model} -> {current_model}",
                )
                continue

            if not decision.retryable or attempt == MAX_ATTEMPTS - 1:
                log_line(
                    "ERROR",
                    "AI",
                    f"Tạo nội dung thất bại sau {attempt + 1} lần thử: {video.filename}",
                    timer_elapsed(total_timer),
                )
                executor.shutdown(wait=False, cancel_futures=True)
                raise AIGenerationError(
                    decision.message,
                    attempt + 1,
                    int((time.perf_counter() - total_started) * 1000),
                    cause=error,
                    error_code=decision.code,
                    model_name=current_model,
                ) from error
            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            _sleep_with_stop(backoff_delay)
            backoff_delay *= 2.0
        finally:
            future.cancel()

    executor.shutdown(wait=False, cancel_futures=True)


def generate_content_sync(video: VideoData, prompt_template: str) -> SocialContent:
    """Compatibility wrapper for the pre-KLCN batch pipeline."""
    return generate_content_with_metrics(video, prompt_template).content
