import hashlib
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from core.ai_service import (
    AIGenerationError,
    AIGenerationResult,
    generate_content_with_metrics,
)
from core.ai_settings import load_ai_settings
from core.batch_control import BatchStoppedError
from core.config import Config
from core.content_quality.service import evaluate_content_version
from core.db.models import (
    AIRequest,
    ActivityLog,
    ContentItem,
    ContentVersion,
    GeneratedContent,
    Product,
)
from core.domain_states import ContentStatus
from core.models import VideoData


EDIT_LOCKED_STATUSES = {
    ContentStatus.SCHEDULED.value,
    ContentStatus.PUBLISHED.value,
}


@dataclass(frozen=True)
class PersistentGenerationOutcome:
    ai_request: AIRequest
    content_item: ContentItem
    content_version: ContentVersion
    generated_content: GeneratedContent


class PersistentAIPipelineError(Exception):
    def __init__(
        self,
        message: str,
        ai_request_id: uuid.UUID,
        content_item_id: uuid.UUID,
        request_status: str,
    ):
        super().__init__(message)
        self.ai_request_id = ai_request_id
        self.content_item_id = content_item_id
        self.request_status = request_status


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _social_payload(content) -> Dict[str, Any]:
    if hasattr(content, "model_dump"):
        return content.model_dump()
    return content.dict()


def _activity(
    db: Session,
    actor_id: Optional[uuid.UUID],
    entity_type: str,
    entity_id: Optional[uuid.UUID],
    action: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            message=message,
            details=details or {},
        )
    )


def _parse_rate(raw: str) -> Optional[Decimal]:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        rate = Decimal(value)
    except InvalidOperation:
        return None
    if rate < 0:
        return None
    return rate


def estimate_cost_usd(
    input_tokens: Optional[int],
    output_tokens: Optional[int],
) -> Optional[Decimal]:
    if input_tokens is None or output_tokens is None:
        return None

    input_rate = _parse_rate(Config.AI_INPUT_COST_USD_PER_1M_TOKENS)
    output_rate = _parse_rate(Config.AI_OUTPUT_COST_USD_PER_1M_TOKENS)
    if input_rate is None or output_rate is None:
        return None

    million = Decimal(1_000_000)
    cost = (
        Decimal(input_tokens) * input_rate
        + Decimal(output_tokens) * output_rate
    ) / million
    return cost.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _content_query():
    return (
        select(ContentItem)
        .options(
            selectinload(ContentItem.product),
            selectinload(ContentItem.versions),
        )
        .execution_options(populate_existing=True)
    )


def get_content_for_ai(db: Session, content_item_id: uuid.UUID) -> Optional[ContentItem]:
    return db.scalar(_content_query().where(ContentItem.id == content_item_id))


def _source_context(content: ContentItem):
    product = content.product
    if product is None:
        raise ValueError("Content item must be linked to a Product before AI generation.")

    source_data = product.source_data or {}
    script = (content.source_text or source_data.get("script") or "").strip()
    filename = str(source_data.get("file_video") or product.name or content.id).strip()
    return product, filename, script


def _effective_prompt_template(
    prompt_template: str,
    product: Product,
    filename: str,
) -> str:
    template = (prompt_template or "").strip()
    if not template:
        raise ValueError("AI prompt is required.")

    replacements = {
        "{product_name}": product.name or "",
        "{product_description}": product.description or "",
        "{sku}": product.sku or "",
        "{video_filename}": filename,
    }
    for marker, value in replacements.items():
        template = template.replace(marker, value)
    return template


def _create_ai_request(
    db: Session,
    content: ContentItem,
    model_name: str,
    final_prompt: str,
) -> AIRequest:
    prompt_hash = hashlib.sha256(final_prompt.encode("utf-8")).hexdigest()
    request = AIRequest(
        content_item_id=content.id,
        model_name=model_name,
        prompt_hash=prompt_hash,
        prompt_text=final_prompt,
        status="PROCESSING",
        started_at=_now_utc(),
        attempt_count=0,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


def _close_failed_request(
    db: Session,
    request: AIRequest,
    actor_id: Optional[uuid.UUID],
    status: str,
    error_message: str,
    attempt_count: int,
    latency_ms: int,
) -> None:
    request.status = status
    request.completed_at = _now_utc()
    request.latency_ms = max(0, int(latency_ms))
    request.attempt_count = max(0, int(attempt_count))
    request.error_message = error_message
    action_by_status = {
        "STOPPED": "ai.generate.stopped",
        "PERSISTENCE_FAILED": "ai.persistence.failed",
    }
    _activity(
        db,
        actor_id,
        "AIRequest",
        request.id,
        action_by_status.get(status, "ai.generate.failed"),
        "AI operation ended without a publishable generated content version.",
        {
            "status": status,
            "content_item_id": (
                str(request.content_item_id) if request.content_item_id else None
            ),
            "attempt_count": request.attempt_count,
            "latency_ms": request.latency_ms,
            "error_message": error_message,
        },
    )
    db.commit()


def _next_version_number(db: Session, content_item_id: uuid.UUID) -> int:
    current_max = db.scalar(
        select(func.max(ContentVersion.version_number)).where(
            ContentVersion.content_item_id == content_item_id
        )
    )
    return int(current_max or 0) + 1


def _persist_success(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    request: AIRequest,
    generation: AIGenerationResult,
) -> PersistentGenerationOutcome:
    # Reload relationships because the AI call may have taken a long time and
    # the session uses expire_on_commit=False.
    refreshed_content = get_content_for_ai(db, content.id)
    if refreshed_content is None:
        _close_failed_request(
            db,
            request,
            actor_id,
            "PERSISTENCE_FAILED",
            "Content item disappeared before AI result could be persisted.",
            generation.attempt_count,
            generation.latency_ms,
        )
        raise PersistentAIPipelineError(
            "Content item disappeared before AI result could be persisted.",
            request.id,
            content.id,
            "PERSISTENCE_FAILED",
        )
    if refreshed_content.status in EDIT_LOCKED_STATUSES:
        _close_failed_request(
            db,
            request,
            actor_id,
            "PERSISTENCE_FAILED",
            "Content became scheduled/published while AI generation was running.",
            generation.attempt_count,
            generation.latency_ms,
        )
        raise PersistentAIPipelineError(
            "Content became scheduled/published while AI generation was running.",
            request.id,
            refreshed_content.id,
            "PERSISTENCE_FAILED",
        )

    try:
        next_version = _next_version_number(db, refreshed_content.id)
        existing_versions: List[ContentVersion] = list(
            db.scalars(
                select(ContentVersion).where(
                    ContentVersion.content_item_id == refreshed_content.id
                )
            ).all()
        )
        for version in existing_versions:
            if version.is_current:
                version.is_current = False

        payload = _social_payload(generation.content)
        version = ContentVersion(
            content_item_id=refreshed_content.id,
            version_number=next_version,
            body=payload,
            prompt_snapshot=generation.final_prompt,
            model_name=generation.model_name,
            is_current=True,
            created_by_user_id=actor_id,
        )
        db.add(version)
        db.flush()

        generated = GeneratedContent(
            ai_request_id=request.id,
            content_item_id=refreshed_content.id,
            content_version_id=version.id,
            schema_name="SocialContent",
            payload=payload,
            validation_status="VALIDATED",
        )
        db.add(generated)

        refreshed_content.status = ContentStatus.NEEDS_REVIEW.value
        refreshed_content.approved_by_user_id = None
        refreshed_content.approved_at = None

        request.status = "SUCCESS"
        request.completed_at = _now_utc()
        request.latency_ms = generation.latency_ms
        request.attempt_count = generation.attempt_count
        request.input_tokens = generation.input_tokens
        request.output_tokens = generation.output_tokens
        request.estimated_cost = estimate_cost_usd(
            generation.input_tokens,
            generation.output_tokens,
        )
        request.error_message = None

        _activity(
            db,
            actor_id,
            "AIRequest",
            request.id,
            "ai.generate.success",
            "AI content generated, validated and stored as a new content version.",
            {
                "content_item_id": str(refreshed_content.id),
                "content_version": next_version,
                "model_name": generation.model_name,
                "attempt_count": generation.attempt_count,
                "latency_ms": generation.latency_ms,
                "input_tokens": generation.input_tokens,
                "output_tokens": generation.output_tokens,
                "estimated_cost_usd": (
                    str(request.estimated_cost)
                    if request.estimated_cost is not None
                    else None
                ),
            },
        )
        db.commit()
        db.refresh(request)
        db.refresh(version)
        db.refresh(generated)
        refreshed_content = get_content_for_ai(db, refreshed_content.id)
        # Quality scoring is intentionally best-effort: an algorithm evaluation
        # problem must not turn a valid AI generation into a failed AI request.
        try:
            evaluate_content_version(
                db,
                actor_id,
                refreshed_content,
                version=version,
                keywords=None,
                pass_threshold=60.0,
            )
        except Exception as quality_error:
            # AI success was committed before quality scoring. Roll back only
            # the quality transaction and keep that committed AI result valid.
            db.rollback()
            try:
                _activity(
                    db,
                    actor_id,
                    "ContentVersion",
                    version.id,
                    "content.quality.skipped",
                    "Automatic content quality evaluation was skipped.",
                    {"reason": str(quality_error)},
                )
                db.commit()
            except Exception:
                db.rollback()
        refreshed_content = get_content_for_ai(db, refreshed_content.id)
        request = db.get(AIRequest, request.id)
        version = db.get(ContentVersion, version.id)
        generated = db.get(GeneratedContent, generated.id)
        return PersistentGenerationOutcome(
            ai_request=request,
            content_item=refreshed_content,
            content_version=version,
            generated_content=generated,
        )
    except PersistentAIPipelineError:
        raise
    except Exception as error:
        db.rollback()
        persisted_request = db.get(AIRequest, request.id)
        if persisted_request is not None:
            _close_failed_request(
                db,
                persisted_request,
                actor_id,
                "PERSISTENCE_FAILED",
                str(error),
                generation.attempt_count,
                generation.latency_ms,
            )
        raise PersistentAIPipelineError(
            "Gemini returned valid content but persistence failed: {}".format(error),
            request.id,
            content.id,
            "PERSISTENCE_FAILED",
        ) from error


def generate_for_content(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    prompt_template: str,
    generator=generate_content_with_metrics,
    ai_settings=None,
) -> PersistentGenerationOutcome:
    if content.status in EDIT_LOCKED_STATUSES:
        raise ValueError("Scheduled or published content cannot be regenerated.")

    product, filename, script = _source_context(content)
    effective_template = _effective_prompt_template(prompt_template, product, filename)
    final_prompt = effective_template.replace("{video_script}", script)
    settings = dict(ai_settings or load_ai_settings())
    model_name = str(settings.get("model") or "").strip() or "unknown"

    request = _create_ai_request(db, content, model_name, final_prompt)
    call_started = time.perf_counter()
    video = VideoData(filename=filename, script=script)

    try:
        generation = generator(
            video,
            effective_template,
            ai_settings=settings,
        )
    except BatchStoppedError as error:
        latency_ms = int((time.perf_counter() - call_started) * 1000)
        _close_failed_request(
            db, request, actor_id, "STOPPED", str(error), 0, latency_ms
        )
        raise PersistentAIPipelineError(
            str(error), request.id, content.id, "STOPPED"
        ) from error
    except AIGenerationError as error:
        _close_failed_request(
            db,
            request,
            actor_id,
            "FAILED",
            str(error),
            error.attempt_count,
            error.latency_ms,
        )
        raise PersistentAIPipelineError(
            str(error), request.id, content.id, "FAILED"
        ) from error
    except Exception as error:
        latency_ms = int((time.perf_counter() - call_started) * 1000)
        _close_failed_request(
            db, request, actor_id, "FAILED", str(error), 0, latency_ms
        )
        raise PersistentAIPipelineError(
            str(error), request.id, content.id, "FAILED"
        ) from error

    return _persist_success(db, actor_id, content, request, generation)


def create_content_and_generate_for_product(
    db: Session,
    actor_id: Optional[uuid.UUID],
    product: Product,
    prompt_template: str,
    title: Optional[str] = None,
    generator=generate_content_with_metrics,
    ai_settings=None,
) -> PersistentGenerationOutcome:
    source_data = product.source_data or {}
    source_text = str(source_data.get("script") or "").strip() or None
    content = ContentItem(
        product_id=product.id,
        title=(title or product.name or "").strip() or None,
        source_text=source_text,
        status=ContentStatus.DRAFT.value,
    )
    db.add(content)
    db.flush()
    _activity(
        db,
        actor_id,
        "ContentItem",
        content.id,
        "ai.content.create",
        "Draft content item created as the target of an AI generation request.",
        {"product_id": str(product.id)},
    )
    db.commit()
    content = get_content_for_ai(db, content.id)
    return generate_for_content(
        db,
        actor_id,
        content,
        prompt_template,
        generator=generator,
        ai_settings=ai_settings,
    )


def list_ai_requests_for_content(
    db: Session,
    content_item_id: uuid.UUID,
    limit: int = 50,
) -> List[AIRequest]:
    stmt = (
        select(AIRequest)
        .where(AIRequest.content_item_id == content_item_id)
        .options(selectinload(AIRequest.generated_contents))
        .order_by(AIRequest.created_at.desc())
        .limit(limit)
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(stmt).all())
