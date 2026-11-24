import os
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, Optional, Protocol, Tuple


class PublishOutcomeKind(str, Enum):
    PUBLISHED = "PUBLISHED"
    RETRY = "RETRY"
    FAILED = "FAILED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    USER_ACTION_REQUIRED = "USER_ACTION_REQUIRED"


@dataclass(frozen=True)
class PublishJob:
    task_id: str
    content_item_id: str
    platform_account_id: str
    platform: str
    publishing_mode: str
    payload: Dict[str, Any]
    credential_ref: Optional[str] = None
    session_ref: Optional[str] = None
    account_display_name: Optional[str] = None


@dataclass
class PublishOutcome:
    kind: PublishOutcomeKind
    error_code: Optional[str] = None
    message: Optional[str] = None
    evidence: Dict[str, Any] = field(default_factory=dict)
    external_post_id: Optional[str] = None
    external_url: Optional[str] = None
    verification_data: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def published(
        cls,
        *,
        external_post_id: Optional[str] = None,
        external_url: Optional[str] = None,
        verification_data: Optional[Dict[str, Any]] = None,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> "PublishOutcome":
        return cls(
            kind=PublishOutcomeKind.PUBLISHED,
            external_post_id=external_post_id,
            external_url=external_url,
            verification_data=dict(verification_data or {}),
            evidence=dict(evidence or {}),
        )

    @classmethod
    def retry(
        cls,
        error_code: str,
        message: str,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> "PublishOutcome":
        return cls(
            kind=PublishOutcomeKind.RETRY,
            error_code=error_code,
            message=message,
            evidence=dict(evidence or {}),
        )

    @classmethod
    def failed(
        cls,
        error_code: str,
        message: str,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> "PublishOutcome":
        return cls(
            kind=PublishOutcomeKind.FAILED,
            error_code=error_code,
            message=message,
            evidence=dict(evidence or {}),
        )

    @classmethod
    def auth_required(
        cls,
        message: str,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> "PublishOutcome":
        return cls(
            kind=PublishOutcomeKind.AUTH_REQUIRED,
            error_code="AUTH_REQUIRED",
            message=message,
            evidence=dict(evidence or {}),
        )

    @classmethod
    def user_action_required(
        cls,
        message: str,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> "PublishOutcome":
        return cls(
            kind=PublishOutcomeKind.USER_ACTION_REQUIRED,
            error_code="USER_ACTION_REQUIRED",
            message=message,
            evidence=dict(evidence or {}),
        )


class PublishingAdapter(Protocol):
    def publish(self, job: PublishJob) -> PublishOutcome:
        ...


class AdapterNotConfiguredError(RuntimeError):
    pass


class PublishingGateway:
    def __init__(self):
        self._adapters: Dict[Tuple[str, Optional[str]], PublishingAdapter] = {}

    def register(
        self,
        publishing_mode: str,
        adapter: PublishingAdapter,
        platform: Optional[str] = None,
    ) -> None:
        mode_key = publishing_mode.strip().upper()
        platform_key = platform.strip().lower() if platform else None
        self._adapters[(mode_key, platform_key)] = adapter

    def resolve(self, job: PublishJob) -> PublishingAdapter:
        mode_key = job.publishing_mode.strip().upper()
        platform_key = job.platform.strip().lower()
        adapter = self._adapters.get((mode_key, platform_key))
        if adapter is None:
            adapter = self._adapters.get((mode_key, None))
        if adapter is None:
            raise AdapterNotConfiguredError(
                "No publishing adapter configured for mode={} platform={}.".format(
                    job.publishing_mode,
                    job.platform,
                )
            )
        return adapter

    def publish(self, job: PublishJob) -> PublishOutcome:
        return self.resolve(job).publish(job)


class AssistedPublishingAdapter:
    def publish(self, job: PublishJob) -> PublishOutcome:
        return PublishOutcome.user_action_required(
            "Assisted publishing is ready; the user must complete the platform action.",
            {
                "adapter": "assisted",
                "platform": job.platform,
                "task_id": job.task_id,
            },
        )


OFFICIAL_API_CREDENTIAL_PREFIX = "api_publishing:"
_OFFICIAL_API_PLATFORMS = {"youtube": "youtube", "facebook": "facebook", "meta": "facebook"}
_ACCOUNT_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}")


def official_api_credential_ref(owner: str, account_id: str) -> str:
    """Reference stored on PlatformAccount.credential_ref; it never contains a secret."""
    owner, account_id = str(owner or "").strip(), str(account_id or "").strip()
    if not owner or not _ACCOUNT_ID.fullmatch(account_id):
        raise ValueError("Official API credential reference needs an owner and a plain account id.")
    return f"{OFFICIAL_API_CREDENTIAL_PREFIX}{owner}:{account_id}"


def parse_official_api_credential_ref(reference: Optional[str]) -> Optional[Tuple[str, str]]:
    text = str(reference or "").strip()
    if not text.startswith(OFFICIAL_API_CREDENTIAL_PREFIX):
        return None
    owner, separator, account_id = text[len(OFFICIAL_API_CREDENTIAL_PREFIX):].rpartition(":")
    if not separator or not owner or not _ACCOUNT_ID.fullmatch(account_id):
        return None
    return owner, account_id


class OfficialApiPublishingAdapter:
    """Publishes through official platform APIs (YouTube Data API v3, Facebook Page Reels).

    The account's credential_ref names a connection made in the account panel
    ("api_publishing:<owner>:<account_id>"). Tokens stay encrypted in
    core.api_publishing; nothing secret travels in the job or the evidence.
    Without a valid reference the adapter fails safe and makes no network call.
    """

    def __init__(self, publisher: Optional[Callable[[str, Dict[str, Any], str], Dict[str, Any]]] = None):
        self._publisher = publisher

    def _publish_target(self, owner: str, target: Dict[str, Any], path: str) -> Dict[str, Any]:
        if self._publisher is not None:
            return self._publisher(owner, target, path)
        from core.api_publishing import publish_target
        return publish_target(owner, target, path)

    def publish(self, job: PublishJob) -> PublishOutcome:
        evidence: Dict[str, Any] = {
            "adapter": "official_api",
            "platform": job.platform,
            "task_id": job.task_id,
        }
        platform = _OFFICIAL_API_PLATFORMS.get(job.platform.strip().lower())
        if platform is None:
            return PublishOutcome.failed(
                "OFFICIAL_API_UNSUPPORTED_PLATFORM",
                "Official API publishing supports YouTube and Facebook Pages only.",
                evidence,
            )
        reference = parse_official_api_credential_ref(job.credential_ref)
        if reference is None:
            return PublishOutcome.failed(
                "OFFICIAL_API_NOT_CONFIGURED",
                "Official API publishing is not configured for this platform account.",
                evidence,
            )
        owner, account_id = reference

        payload = dict(job.payload or {})
        video_path = str(payload.get("video_path") or "").strip()
        if not video_path or not os.path.isfile(video_path):
            return PublishOutcome.failed(
                "MISSING_VIDEO_ASSET",
                "Publish task video file is missing.",
                evidence,
            )
        content = payload.get("content") or {}
        if not isinstance(content, dict):
            return PublishOutcome.failed(
                "INVALID_CONTENT_PAYLOAD",
                "Publish task content snapshot is invalid.",
                evidence,
            )
        block = content.get(platform) or content.get(job.platform.strip().lower()) or {}
        target_options = payload.get("target_options") or {}
        if not isinstance(target_options, dict):
            target_options = {}
        # As with browser automation, the durable scheduler wakes the worker at
        # the planned time; platform-side scheduling stays opt-in.
        scheduled_for = None
        if bool(target_options.get("native_schedule")):
            scheduled_for = target_options.get("native_schedule_time") or payload.get("scheduled_for")
        target = {
            "platform": platform,
            "account_id": account_id,
            "content": {platform: block if isinstance(block, dict) else {}},
            "scheduled_for": scheduled_for,
        }
        evidence.update({"api_platform": platform, "native_schedule_requested": bool(scheduled_for)})

        from core.api_publishing import ApiError
        try:
            result = self._publish_target(owner, target, video_path)
        except ApiError as error:
            return _official_api_outcome(error, evidence)
        except Exception as error:  # Unexpected: keep the type, not the details.
            evidence["exception_type"] = error.__class__.__name__
            return PublishOutcome.failed(
                "OFFICIAL_API_ERROR",
                "Official API publishing failed unexpectedly.",
                evidence,
            )
        result = result if isinstance(result, dict) else {}
        api_status = str(result.get("status") or "published")
        return PublishOutcome.published(
            external_post_id=str(result.get("id") or "") or None,
            external_url=str(result.get("url") or "") or None,
            verification_data={
                "adapter": "official_api",
                "platform": platform,
                "verification_level": "platform_api_response",
                "api_status": api_status,
            },
            evidence={**evidence, "api_status": api_status, "failure_category": None},
        )


def _official_api_outcome(error: Exception, evidence: Dict[str, Any]) -> PublishOutcome:
    message = str(error) or "Official API publishing failed."
    kind = getattr(error, "kind", "failed")
    evidence = {**evidence, "api_error_kind": kind}
    if kind == "retry":
        evidence["failure_category"] = "TRANSIENT"
        return PublishOutcome.retry("OFFICIAL_API_TEMPORARY", message, evidence)
    if kind == "auth":
        evidence["failure_category"] = "AUTHENTICATION"
        return PublishOutcome.auth_required(message, evidence)
    if kind == "quota":
        evidence["failure_category"] = "PLATFORM_LIMIT"
        return PublishOutcome.failed("OFFICIAL_API_QUOTA", message, evidence)
    evidence["failure_category"] = "OFFICIAL_API"
    return PublishOutcome.failed("OFFICIAL_API_REJECTED", message, evidence)
