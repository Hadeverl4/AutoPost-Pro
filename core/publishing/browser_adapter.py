import os
import threading
from typing import Any, Callable, Dict, Optional

from core.publishing.gateway import PublishJob, PublishOutcome


_BROWSER_EXECUTION_LOCK = threading.Lock()


def _description(content: Dict[str, Any], platform: str) -> str:
    block = content.get(platform) or {}
    if isinstance(block, dict):
        return str(block.get("description") or "")
    return ""


def _title(content: Dict[str, Any], platform: str) -> str:
    block = content.get(platform) or {}
    if isinstance(block, dict):
        return str(block.get("title") or "")
    return ""


def classify_browser_error(
    error: Exception,
    context: Optional[Dict[str, Any]] = None,
) -> PublishOutcome:
    message = str(error) or error.__class__.__name__
    lowered = message.lower()
    evidence = {
        "exception_type": error.__class__.__name__,
        **dict(context or {}),
    }

    user_action_markers = (
        "captcha",
        "2fa",
        "two-factor",
        "two factor",
        "verification code",
        "checkpoint",
        "verify it's you",
        "xác minh",
        "mã xác thực",
    )
    matched_user_action = next(
        (marker for marker in user_action_markers if marker in lowered),
        None,
    )
    if matched_user_action:
        evidence.update(
            {
                "failure_category": "USER_INTERVENTION",
                "matched_marker": matched_user_action,
            }
        )
        return PublishOutcome.user_action_required(
            message,
            evidence,
        )

    auth_markers = (
        "sign in",
        "log in",
        "login",
        "đăng nhập",
        "session expired",
        "authentication",
        "unauthorized",
        "forbidden",
    )
    matched_auth = next((marker for marker in auth_markers if marker in lowered), None)
    if matched_auth:
        evidence.update(
            {
                "failure_category": "AUTHENTICATION",
                "matched_marker": matched_auth,
            }
        )
        return PublishOutcome.auth_required(
            message,
            evidence,
        )

    retry_markers = (
        "timeout",
        "timed out",
        "network",
        "connection",
        "temporar",
        "unavailable",
        "target page",
        "browser has been closed",
        "context or browser has been closed",
        "net::",
    )
    matched_retry = next((marker for marker in retry_markers if marker in lowered), None)
    if matched_retry:
        evidence.update(
            {
                "failure_category": "TRANSIENT",
                "matched_marker": matched_retry,
            }
        )
        return PublishOutcome.retry(
            "BROWSER_TEMPORARY",
            message,
            evidence,
        )

    selector_markers = (
        "selector",
        "locator",
        "element not found",
        "strict mode violation",
        "waiting for",
    )
    matched_selector = next(
        (marker for marker in selector_markers if marker in lowered),
        None,
    )
    if matched_selector:
        evidence.update(
            {
                "failure_category": "SELECTOR_OR_UI_CONTRACT",
                "matched_marker": matched_selector,
            }
        )
        return PublishOutcome.failed(
            "BROWSER_SELECTOR_ERROR",
            message,
            evidence,
        )

    evidence["failure_category"] = "BROWSER_AUTOMATION"
    return PublishOutcome.failed(
        "BROWSER_AUTOMATION_ERROR",
        message,
        evidence,
    )


class BrowserAutomationAdapter:
    """Adapter around the legacy Playwright engines.

    A single process lock is intentional: legacy engines share a named persistent
    Chrome profile through ACTIVE_BROWSER_PROFILE and are not concurrency-safe.
    """

    def __init__(
        self,
        runners: Optional[Dict[str, Callable[..., None]]] = None,
        runner_kind: Optional[str] = None,
        verification_level: Optional[str] = None,
    ):
        self._runners = runners
        self._runner_kind = (
            str(runner_kind).strip()
            if runner_kind is not None
            else ("injected" if runners is not None else "legacy_playwright_engine")
        )
        self._verification_level = (
            str(verification_level).strip()
            if verification_level is not None
            else (
                "injected_runner_completion"
                if runners is not None
                else "engine_completion"
            )
        )

    def _default_runners(self) -> Dict[str, Callable[..., None]]:
        from engines.meta_reels_engine import upload_to_meta_reels
        from engines.threads_engine import upload_to_threads
        from engines.tiktok_engine import upload_to_tiktok
        from engines.x_engine import upload_to_x
        from engines.youtube_engine import upload_to_youtube

        return {
            "youtube": upload_to_youtube,
            "tiktok": upload_to_tiktok,
            "meta": upload_to_meta_reels,
            "facebook": upload_to_meta_reels,
            "instagram": upload_to_meta_reels,
            "x": upload_to_x,
            "twitter": upload_to_x,
            "threads": upload_to_threads,
        }

    def publish(self, job: PublishJob) -> PublishOutcome:
        payload = dict(job.payload or {})
        video_path = str(payload.get("video_path") or "").strip()
        if not video_path:
            return PublishOutcome.failed(
                "MISSING_VIDEO_ASSET",
                "Publish task has no video_path snapshot.",
            )

        content = payload.get("content") or {}
        if not isinstance(content, dict):
            return PublishOutcome.failed(
                "INVALID_CONTENT_PAYLOAD",
                "Publish task content snapshot is invalid.",
            )

        platform = job.platform.strip().lower()
        target_options = payload.get("target_options") or {}
        if not isinstance(target_options, dict):
            target_options = {}

        runners = self._runners or self._default_runners()
        runner = runners.get(platform)
        if runner is None:
            return PublishOutcome.failed(
                "UNSUPPORTED_PLATFORM",
                "Browser automation does not support platform '{}'.".format(job.platform),
            )

        profile = str(
            target_options.get("browser_profile")
            or job.session_ref
            or "browser_profile"
        ).strip()
        if os.path.sep in profile or "/" in profile or "\\" in profile:
            profile = os.path.basename(profile.rstrip("/\\"))
        if not profile:
            profile = "browser_profile"

        # The durable scheduler wakes the worker at the requested time, so the
        # default is publish-now. Native platform scheduling remains opt-in.
        native_schedule_time = None
        if bool(target_options.get("native_schedule")):
            native_schedule_time = target_options.get("native_schedule_time")

        previous_profile = os.environ.get("ACTIVE_BROWSER_PROFILE")
        execution_context = {
            "adapter": "browser_automation",
            "platform": platform,
            "browser_profile": profile,
            "runner_kind": self._runner_kind,
            "video_path": video_path,
            "scheduled_for": payload.get("scheduled_for"),
            "native_schedule_requested": bool(target_options.get("native_schedule")),
        }
        try:
            with _BROWSER_EXECUTION_LOCK:
                os.environ["ACTIVE_BROWSER_PROFILE"] = profile
                self._execute(
                    runner,
                    platform,
                    video_path,
                    content,
                    native_schedule_time,
                    target_options,
                )
        except Exception as error:
            return classify_browser_error(error, execution_context)
        finally:
            if previous_profile is None:
                os.environ.pop("ACTIVE_BROWSER_PROFILE", None)
            else:
                os.environ["ACTIVE_BROWSER_PROFILE"] = previous_profile

        return PublishOutcome.published(
            verification_data={
                "adapter": "browser_automation",
                "platform": platform,
                "verification_level": self._verification_level,
                "browser_profile": profile,
                "runner_kind": self._runner_kind,
            },
            evidence={
                **execution_context,
                "failure_category": None,
            },
        )

    def _execute(
        self,
        runner: Callable[..., None],
        platform: str,
        video_path: str,
        content: Dict[str, Any],
        native_schedule_time: Optional[str],
        target_options: Dict[str, Any],
    ) -> None:
        if platform == "youtube":
            runner(
                video_path,
                _title(content, "youtube"),
                _description(content, "youtube"),
                schedule_time=native_schedule_time,
                click_publish=True,
            )
            return

        if platform == "tiktok":
            runner(
                video_path,
                _description(content, "tiktok"),
                schedule_time=native_schedule_time,
                click_post=True,
            )
            return

        if platform in {"meta", "facebook", "instagram"}:
            publish_facebook = platform in {"meta", "facebook"}
            publish_instagram = platform in {"meta", "instagram"}
            if platform == "meta":
                publish_facebook = bool(target_options.get("publish_facebook", True))
                publish_instagram = bool(target_options.get("publish_instagram", True))
            runner(
                video_path,
                _description(content, "facebook"),
                caption_text_ig=_description(content, "instagram"),
                schedule_time=native_schedule_time,
                click_publish=True,
                publish_facebook=publish_facebook,
                publish_instagram=publish_instagram,
            )
            return

        if platform in {"x", "twitter"}:
            runner(
                video_path,
                _description(content, "x"),
                schedule_time=native_schedule_time,
                click_post=True,
            )
            return

        if platform == "threads":
            runner(
                video_path,
                _description(content, "threads"),
                schedule_time=native_schedule_time,
                click_post=True,
            )
            return

        raise ValueError("Unsupported browser automation platform: {}".format(platform))
