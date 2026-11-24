import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import CONTENT_READ, CONTENT_WRITE
from core.auth.service import AuthPrincipal
from core.content.service import get_content_item
from core.content_quality.algorithm import evaluate_quality
from core.content_quality.corpus import library_corpus
from core.content_quality.schemas import QualityCheckRequest, RawQualityCheckRequest
from core.content_quality.service import (
    evaluate_content_version,
    list_quality_results,
    quality_payload,
)
from core.db.session import get_db


router = APIRouter(prefix="/api", tags=["content-quality"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


@router.post("/contents/{content_id}/quality-check")
def run_quality_check(
    content_id: uuid.UUID,
    req: QualityCheckRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    try:
        result = evaluate_content_version(
            db,
            _actor_id(principal),
            content,
            keywords=req.keywords,
            pass_threshold=req.pass_threshold,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "quality": quality_payload(result)}


@router.get("/contents/{content_id}/quality-results")
def quality_history(
    content_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    items = list_quality_results(db, content_id, limit=limit)
    return {
        "success": True,
        "items": [quality_payload(item) for item in items],
        "limit": limit,
    }


@router.post("/content-quality/evaluate")
def evaluate_raw_content(
    req: RawQualityCheckRequest,
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
):
    try:
        computation = evaluate_quality(
            req.source_text,
            req.body,
            keywords=req.keywords,
            pass_threshold=req.pass_threshold,
            corpus=library_corpus(),
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "success": True,
        "quality": {
            "algorithm_name": computation.details["algorithm"],
            "algorithm_version": computation.details["algorithm_version"],
            "relevance_score": computation.relevance_score,
            "keyword_coverage": computation.keyword_coverage,
            "platform_compliance": computation.platform_compliance,
            "overall_score": computation.overall_score,
            "status": computation.status,
            "details": computation.details,
        },
    }
