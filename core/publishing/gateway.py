from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional, Protocol, Tuple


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


class OfficialApiPublishingAdapter:
    """Fail-safe placeholder until an authorized platform API is configured."""

    def publish(self, job: PublishJob) -> PublishOutcome:
        return PublishOutcome.failed(
            "OFFICIAL_API_NOT_CONFIGURED",
            "Official API publishing is not configured for this platform account.",
            {
                "adapter": "official_api",
                "platform": job.platform,
                "task_id": job.task_id,
            },
        )
