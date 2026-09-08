import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.ai_pipeline.schemas import AIGenerateContentRequest, AIGenerateProductRequest
from core.ai_pipeline.service import (
    PersistentAIPipelineError,
    create_content_and_generate_for_product,
    generate_for_content,
    list_ai_requests_for_content,
)
from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import AI_GENERATE, CONTENT_READ, CONTENT_WRITE
from core.auth.service import AuthPrincipal
from core.content.service import get_content_item, get_product
from core.db.session import get_db


router = APIRouter(prefix="/api", tags=["ai-pipeline"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


def _iso(value):
    return value.isoformat() if value else None


def _decimal_text(value):
    return str(value) if value is not None else None


def _generated_payload(item):
    return {
        "id": str(item.id),
        "ai_request_id": str(item.ai_request_id),
        "content_item_id": str(item.content_item_id) if item.content_item_id else None,
        "content_version_id": (
            str(item.content_version_id) if item.content_version_id else None
        ),
        "schema_name": item.schema_name,
        "payload": item.payload or {},
        "validation_status": item.validation_status,
        "created_at": _iso(item.created_at),
    }


def ai_request_payload(item, include_generated: bool = True):
    payload = {
        "id": str(item.id),
        "content_item_id": str(item.content_item_id) if item.content_item_id else None,
        "model_name": item.model_name,
        "prompt_hash": item.prompt_hash,
        "status": item.status,
        "started_at": _iso(item.started_at),
        "completed_at": _iso(item.completed_at),
        "latency_ms": item.latency_ms,
        "attempt_count": item.attempt_count,
        "input_tokens": item.input_tokens,
        "output_tokens": item.output_tokens,
        "estimated_cost_usd": _decimal_text(item.estimated_cost),
        "error_message": item.error_message,
        "created_at": _iso(item.created_at),
    }
    if include_generated:
        payload["generated_contents"] = [
            _generated_payload(generated) for generated in item.generated_contents
        ]
    return payload


def _pipeline_http_error(error: PersistentAIPipelineError):
    status_code = status.HTTP_409_CONFLICT if error.request_status == "STOPPED" else status.HTTP_502_BAD_GATEWAY
    return HTTPException(
        status_code=status_code,
        detail={
            "message": str(error),
            "ai_request_id": str(error.ai_request_id),
            "content_item_id": str(error.content_item_id),
            "status": error.request_status,
        },
    )


@router.post("/products/{product_id}/ai-generate", status_code=status.HTTP_201_CREATED)
def generate_product_content(
    product_id: uuid.UUID,
    req: AIGenerateProductRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(AI_GENERATE, CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    try:
        outcome = create_content_and_generate_for_product(
            db,
            _actor_id(principal),
            product,
            prompt_template=req.prompt,
            title=req.title,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except PersistentAIPipelineError as error:
        raise _pipeline_http_error(error) from error

    return {
        "success": True,
        "content_item_id": str(outcome.content_item.id),
        "content_status": outcome.content_item.status,
        "content_version_id": str(outcome.content_version.id),
        "content_version": outcome.content_version.version_number,
        "ai_request": ai_request_payload(outcome.ai_request),
        "generated_content": _generated_payload(outcome.generated_content),
    }


@router.post("/contents/{content_item_id}/ai-generate", status_code=status.HTTP_201_CREATED)
def regenerate_content(
    content_item_id: uuid.UUID,
    req: AIGenerateContentRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(AI_GENERATE, CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_item_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")

    try:
        outcome = generate_for_content(
            db,
            _actor_id(principal),
            content,
            prompt_template=req.prompt,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except PersistentAIPipelineError as error:
        raise _pipeline_http_error(error) from error

    return {
        "success": True,
        "content_item_id": str(outcome.content_item.id),
        "content_status": outcome.content_item.status,
        "content_version_id": str(outcome.content_version.id),
        "content_version": outcome.content_version.version_number,
        "ai_request": ai_request_payload(outcome.ai_request),
        "generated_content": _generated_payload(outcome.generated_content),
    }


@router.get("/contents/{content_item_id}/ai-requests")
def content_ai_history(
    content_item_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_item_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    items = list_ai_requests_for_content(db, content_item_id, limit=limit)
    return {
        "success": True,
        "items": [ai_request_payload(item) for item in items],
    }
