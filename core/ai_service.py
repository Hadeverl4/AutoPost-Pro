import concurrent.futures
import json
import threading
import time
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from core.ai_settings import (
    DEFAULT_FALLBACK_MODEL,
    DEFAULT_MODEL,
    DEFAULT_MODEL_COOLDOWN_SECONDS,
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

_MODEL_COOLDOWN_UNTIL = {}
_MODEL_COOLDOWN_LOCK = threading.Lock()


@dataclass(frozen=True)
class AIErrorDecision:
    code: str
    message: str
    retryable: bool
    fallback_eligible: bool


def _clear_model_cooldowns():
    with _MODEL_COOLDOWN_LOCK:
        _MODEL_COOLDOWN_UNTIL.clear()


def _model_cooldown_remaining(model_name: str, now: Optional[float] = None) -> float:
    if not model_name:
        return 0.0
    current = time.monotonic() if now is None else now
    with _MODEL_COOLDOWN_LOCK:
        deadline = float(_MODEL_COOLDOWN_UNTIL.get(model_name, 0.0) or 0.0)
        if deadline <= current:
            _MODEL_COOLDOWN_UNTIL.pop(model_name, None)
            return 0.0
        return max(0.0, deadline - current)


def _mark_model_cooldown(model_name: str, seconds: float):
    if not model_name or seconds <= 0:
        return
    deadline = time.monotonic() + seconds
    with _MODEL_COOLDOWN_LOCK:
        existing = float(_MODEL_COOLDOWN_UNTIL.get(model_name, 0.0) or 0.0)
        _MODEL_COOLDOWN_UNTIL[model_name] = max(existing, deadline)


def _available_model_indexes(candidate_models):
    available = []
    cooling = []
    for index, model in enumerate(candidate_models):
        remaining = _model_cooldown_remaining(model)
        if remaining <= 0:
            available.append(index)
        else:
            cooling.append((index, model, remaining))
    return available, cooling


def _response_text(response) -> str:
    """Read structured text parts without triggering google-genai text/parsed warnings."""
    try:
        candidates = getattr(response, "candidates", None) or []
        if candidates:
            content = getattr(candidates[0], "content", None)
            parts = getattr(content, "parts", None) or []
            text_parts = []
            for part in parts:
                value = getattr(part, "text", None)
                if value:
                    text_parts.append(str(value))
            if text_parts:
                return "".join(text_parts).strip()
    except Exception:
        pass
    return str(getattr(response, "text", "") or "").strip()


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
    for model in (
        primary_model,
        fallback_model,
        tertiary_model,
        DEFAULT_MODEL,
        DEFAULT_FALLBACK_MODEL,
        DEFAULT_TERTIARY_MODEL,
    ):
        if model and model not in candidate_models:
            candidate_models.append(model)
        if len(candidate_models) >= 3:
            break
    try:
        cooldown_seconds = max(
            5.0,
            float(
                settings.get(
                    "model_cooldown_seconds",
                    DEFAULT_MODEL_COOLDOWN_SECONDS,
                )
            ),
        )
    except (TypeError, ValueError):
        cooldown_seconds = DEFAULT_MODEL_COOLDOWN_SECONDS

    available_indexes, cooling_models = _available_model_indexes(candidate_models)
    if available_indexes:
        model_index = available_indexes[0]
        for _, model, remaining in cooling_models:
            log_line(
                "WAIT",
                "AI",
                f"Bỏ qua model đang cooldown: {model} | còn khoảng {int(remaining) + 1}s",
            )
    else:
        model_index, model_name, remaining = min(
            cooling_models,
            key=lambda item: item[2],
        )
        log_line(
            "WAIT",
            "AI",
            f"Tất cả model đang cooldown. Chờ {int(remaining) + 1}s để thử lại {model_name}.",
        )
        _sleep_with_stop(remaining)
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
            text = _response_text(response)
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

            if decision.code in {
                "TIMEOUT",
                "PROVIDER_TEMPORARY",
                "PROVIDER_ERROR",
                "MODEL_UNAVAILABLE",
                "RATE_LIMIT",
            }:
                model_cooldown = (
                    cooldown_seconds * 5
                    if decision.code == "MODEL_UNAVAILABLE"
                    else cooldown_seconds
                )
                _mark_model_cooldown(current_model, model_cooldown)
                log_line(
                    "WAIT",
                    "AI",
                    f"Đưa {current_model} vào cooldown khoảng {int(model_cooldown)}s.",
                )

            available_indexes, cooling_models = _available_model_indexes(candidate_models)
            switch_indexes = [
                index
                for index in available_indexes
                if index != model_index
            ]
            can_switch_model = decision.fallback_eligible and bool(switch_indexes)
            if can_switch_model and attempt < MAX_ATTEMPTS - 1:
                old_model = current_model
                model_index = switch_indexes[0]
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

            if decision.code == "RATE_LIMIT":
                remaining = _model_cooldown_remaining(current_model)
                if remaining > 0:
                    log_line(
                        "WAIT",
                        "AI",
                        f"Rate limit: chờ cooldown {int(remaining) + 1}s trước khi gọi lại {current_model}.",
                    )
                    _sleep_with_stop(remaining)
                    continue

            if decision.fallback_eligible and not switch_indexes and cooling_models:
                next_index, next_model, remaining = min(
                    cooling_models,
                    key=lambda item: item[2],
                )
                if attempt < MAX_ATTEMPTS - 1:
                    log_line(
                        "WAIT",
                        "AI",
                        f"Các model thay thế đều đang cooldown. Chờ {int(remaining) + 1}s để thử {next_model}.",
                    )
                    _sleep_with_stop(remaining)
                    model_index = next_index
                    current_model = candidate_models[model_index]
                    continue

            log_line("WAIT", "AI", f"Nghỉ {int(backoff_delay)} giây trước khi thử lại.")
            _sleep_with_stop(backoff_delay)
            backoff_delay *= 2.0
        finally:
            future.cancel()

    executor.shutdown(wait=False, cancel_futures=True)


def generate_content_sync(video: VideoData, prompt_template: str) -> SocialContent:
    """Compatibility wrapper for the pre-KLCN batch pipeline."""
    return generate_content_with_metrics(video, prompt_template).content
