import hashlib
import json
import uuid
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.content_quality.algorithm import (
    ALGORITHM_NAME,
    ALGORITHM_VERSION,
    evaluate_quality,
    normalize_keywords,
)
from core.db.models import ActivityLog, ContentItem, ContentQualityResult, ContentVersion


def _decimal(value: float) -> Decimal:
    return Decimal(str(round(float(value), 2)))


def _source_text(content: ContentItem) -> str:
    if (content.source_text or "").strip():
        return content.source_text.strip()

    product = content.product
    if product is not None:
        source_data = product.source_data or {}
        for key in ("script", "video_script", "source_text", "description"):
            value = source_data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        if (product.description or "").strip():
            return product.description.strip()

    if (content.title or "").strip():
        return content.title.strip()
    raise ValueError("Content has no source text/script for quality evaluation.")


def _keywords_from_product(content: ContentItem) -> List[str]:
    product = content.product
    if product is None:
        return []
    source_data = product.source_data or {}
    raw = (
        source_data.get("keywords")
        or source_data.get("target_keywords")
        or source_data.get("keyword")
        or []
    )
    if isinstance(raw, str):
        raw = [item.strip() for item in raw.replace(";", ",").split(",")]
    if not isinstance(raw, (list, tuple, set)):
        return []
    return normalize_keywords(str(item) for item in raw)


def resolve_keywords(
    content: ContentItem,
    keywords: Optional[Iterable[str]] = None,
) -> List[str]:
    if keywords is not None:
        return normalize_keywords(keywords)
    return _keywords_from_product(content)


def current_version(content: ContentItem) -> ContentVersion:
    versions = [version for version in content.versions if version.is_current]
    if len(versions) != 1:
        raise ValueError("Content must have exactly one current version for quality evaluation.")
    return versions[0]


def _evaluation_key(
    content_version_id: uuid.UUID,
    source_text: str,
    body: Dict[str, Any],
    keywords: List[str],
    pass_threshold: float,
) -> str:
    payload = {
        "content_version_id": str(content_version_id),
        "source_text": source_text,
        "body": body,
        "keywords": keywords,
        "pass_threshold": round(float(pass_threshold), 4),
        "algorithm_name": ALGORITHM_NAME,
        "algorithm_version": ALGORITHM_VERSION,
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def evaluate_content_version(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    version: Optional[ContentVersion] = None,
    keywords: Optional[Iterable[str]] = None,
    pass_threshold: float = 60.0,
    commit: bool = True,
) -> ContentQualityResult:
    target_version = version or current_version(content)
    if target_version.content_item_id != content.id:
        raise ValueError("Content version does not belong to this content item.")

    source_text = _source_text(content)
    normalized_keywords = resolve_keywords(content, keywords)
    body = dict(target_version.body or {})
    computation = evaluate_quality(
        source_text,
        body,
        keywords=normalized_keywords,
        pass_threshold=pass_threshold,
    )
    evaluation_key = _evaluation_key(
        target_version.id,
        source_text,
        body,
        normalized_keywords,
        pass_threshold,
    )

    existing = db.scalar(
        select(ContentQualityResult).where(
            ContentQualityResult.evaluation_key == evaluation_key
        )
    )
    if existing is not None:
        return existing

    result = ContentQualityResult(
        content_item_id=content.id,
        content_version_id=target_version.id,
        evaluation_key=evaluation_key,
        algorithm_name=ALGORITHM_NAME,
        algorithm_version=ALGORITHM_VERSION,
        relevance_score=_decimal(computation.relevance_score),
        keyword_coverage=(
            _decimal(computation.keyword_coverage)
            if computation.keyword_coverage is not None
            else None
        ),
        platform_compliance=_decimal(computation.platform_compliance),
        overall_score=_decimal(computation.overall_score),
        status=computation.status,
        keywords=normalized_keywords,
        details=computation.details,
        created_by_user_id=actor_id,
    )
    db.add(result)
    db.flush()

    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type="ContentQualityResult",
            entity_id=result.id,
            action="content.quality.evaluate",
            message="Content quality evaluated with TF-IDF cosine relevance scoring.",
            details={
                "content_item_id": str(content.id),
                "content_version_id": str(target_version.id),
                "version_number": target_version.version_number,
                "algorithm": ALGORITHM_NAME,
                "algorithm_version": ALGORITHM_VERSION,
                "overall_score": computation.overall_score,
                "status": computation.status,
            },
        )
    )
    if commit:
        db.commit()
        db.refresh(result)
    return result


def list_quality_results(
    db: Session,
    content_item_id: uuid.UUID,
    limit: int = 50,
) -> List[ContentQualityResult]:
    stmt = (
        select(ContentQualityResult)
        .where(ContentQualityResult.content_item_id == content_item_id)
        .order_by(ContentQualityResult.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def quality_payload(result: ContentQualityResult) -> Dict[str, Any]:
    return {
        "id": str(result.id),
        "content_item_id": str(result.content_item_id),
        "content_version_id": str(result.content_version_id),
        "algorithm_name": result.algorithm_name,
        "algorithm_version": result.algorithm_version,
        "relevance_score": float(result.relevance_score),
        "keyword_coverage": (
            float(result.keyword_coverage)
            if result.keyword_coverage is not None
            else None
        ),
        "platform_compliance": float(result.platform_compliance),
        "overall_score": float(result.overall_score),
        "status": result.status,
        "keywords": result.keywords or [],
        "details": result.details or {},
        "created_by_user_id": (
            str(result.created_by_user_id) if result.created_by_user_id else None
        ),
        "created_at": result.created_at.isoformat() if result.created_at else None,
    }
