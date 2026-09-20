import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import CONTENT_APPROVE, CONTENT_READ, CONTENT_WRITE
from core.auth.service import AuthPrincipal
from core.content.schemas import (
    ContentCreateRequest,
    ContentMetadataUpdateRequest,
    ContentVersionCreateRequest,
    MediaAssetCreateRequest,
    ProductCreateRequest,
    ProductUpdateRequest,
)
from core.content.service import (
    append_content_version,
    approve_content,
    create_content_item,
    create_media_asset,
    create_product,
    delete_media_asset,
    delete_product,
    get_content_item,
    get_media_asset,
    get_product,
    list_content_items,
    list_products,
    update_content_metadata,
    update_product,
)
from core.db.session import get_db


router = APIRouter(prefix="/api", tags=["content-domain"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


def _dump_model(model) -> Dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump(exclude_unset=True)
    return model.dict(exclude_unset=True)


def _iso(value):
    return value.isoformat() if value else None


def quality_summary(result):
    if result is None:
        return None
    return {
        "id": str(result.id),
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
        "created_at": _iso(result.created_at),
    }


def media_payload(asset):
    return {
        "id": str(asset.id),
        "product_id": str(asset.product_id) if asset.product_id else None,
        "kind": asset.kind,
        "file_path": asset.file_path,
        "source_url": asset.source_url,
        "mime_type": asset.mime_type,
        "sha256": asset.sha256,
        "metadata": asset.asset_metadata or {},
        "created_at": _iso(asset.created_at),
        "updated_at": _iso(asset.updated_at),
    }


def version_payload(version):
    latest_quality = None
    if getattr(version, "quality_results", None):
        latest_quality = max(
            version.quality_results,
            key=lambda item: item.created_at,
        )
    return {
        "id": str(version.id),
        "content_item_id": str(version.content_item_id),
        "version_number": version.version_number,
        "body": version.body or {},
        "prompt_snapshot": version.prompt_snapshot,
        "model_name": version.model_name,
        "is_current": version.is_current,
        "created_by_user_id": str(version.created_by_user_id) if version.created_by_user_id else None,
        "created_at": _iso(version.created_at),
        "quality": quality_summary(latest_quality),
    }


def content_payload(content, include_versions: bool = True):
    payload = {
        "id": str(content.id),
        "product_id": str(content.product_id) if content.product_id else None,
        "title": content.title,
        "source_text": content.source_text,
        "status": content.status,
        "approved_by_user_id": (
            str(content.approved_by_user_id) if content.approved_by_user_id else None
        ),
        "approved_at": _iso(content.approved_at),
        "created_at": _iso(content.created_at),
        "updated_at": _iso(content.updated_at),
    }
    if include_versions:
        payload["versions"] = [
            version_payload(version)
            for version in sorted(content.versions, key=lambda item: item.version_number)
        ]
    return payload


def product_payload(product, include_children: bool = True):
    payload = {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "source_data": product.source_data or {},
        "created_by_user_id": (
            str(product.created_by_user_id) if product.created_by_user_id else None
        ),
        "created_at": _iso(product.created_at),
        "updated_at": _iso(product.updated_at),
    }
    if include_children:
        payload["media_assets"] = [media_payload(asset) for asset in product.media_assets]
        payload["content_items"] = [
            content_payload(content, include_versions=False) for content in product.content_items
        ]
    return payload


@router.get("/products")
def products(
    q: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    items = list_products(db, query=q, limit=limit, offset=offset)
    return {
        "success": True,
        "items": [product_payload(item, include_children=False) for item in items],
        "limit": limit,
        "offset": offset,
    }


@router.post("/products", status_code=status.HTTP_201_CREATED)
def add_product(
    req: ProductCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    try:
        product = create_product(
            db,
            _actor_id(principal),
            name=req.name,
            sku=req.sku,
            description=req.description,
            source_data=req.source_data,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"success": True, "product": product_payload(product)}


@router.get("/products/{product_id}")
def product_detail(
    product_id: uuid.UUID,
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")
    return {"success": True, "product": product_payload(product)}


@router.patch("/products/{product_id}")
def edit_product(
    product_id: uuid.UUID,
    req: ProductUpdateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")
    try:
        product = update_product(db, _actor_id(principal), product, _dump_model(req))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"success": True, "product": product_payload(product)}


@router.delete("/products/{product_id}")
def remove_product(
    product_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")
    try:
        delete_product(db, _actor_id(principal), product)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True}


@router.post("/products/{product_id}/media", status_code=status.HTTP_201_CREATED)
def add_media(
    product_id: uuid.UUID,
    req: MediaAssetCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")
    try:
        asset = create_media_asset(
            db,
            _actor_id(principal),
            product,
            kind=req.kind,
            file_path=req.file_path,
            source_url=req.source_url,
            mime_type=req.mime_type,
            sha256=req.sha256,
            metadata=req.metadata,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"success": True, "media": media_payload(asset)}


@router.delete("/products/{product_id}/media/{media_id}")
def remove_media(
    product_id: uuid.UUID,
    media_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    asset = get_media_asset(db, product_id, media_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found.")
    delete_media_asset(db, _actor_id(principal), asset)
    return {"success": True}


@router.post("/products/{product_id}/contents", status_code=status.HTTP_201_CREATED)
def add_content(
    product_id: uuid.UUID,
    req: ContentCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    product = get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found.")
    content = create_content_item(
        db,
        _actor_id(principal),
        product,
        title=req.title,
        source_text=req.source_text,
        body=req.body,
        prompt_snapshot=req.prompt_snapshot,
        model_name=req.model_name,
    )
    return {"success": True, "content": content_payload(content)}


@router.get("/contents")
def contents(
    product_id: Optional[uuid.UUID] = None,
    content_status: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    items = list_content_items(
        db,
        product_id=product_id,
        status=content_status,
        limit=limit,
        offset=offset,
    )
    return {
        "success": True,
        "items": [content_payload(item, include_versions=False) for item in items],
        "limit": limit,
        "offset": offset,
    }


@router.get("/contents/{content_id}")
def content_detail(
    content_id: uuid.UUID,
    _principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_READ)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    return {"success": True, "content": content_payload(content)}


@router.patch("/contents/{content_id}")
def edit_content_metadata(
    content_id: uuid.UUID,
    req: ContentMetadataUpdateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    try:
        content = update_content_metadata(
            db,
            _actor_id(principal),
            content,
            _dump_model(req),
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "content": content_payload(content)}


@router.post("/contents/{content_id}/versions", status_code=status.HTTP_201_CREATED)
def add_content_version(
    content_id: uuid.UUID,
    req: ContentVersionCreateRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    try:
        content = append_content_version(
            db,
            _actor_id(principal),
            content,
            body=req.body,
            prompt_snapshot=req.prompt_snapshot,
            model_name=req.model_name,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "content": content_payload(content)}


@router.post("/contents/{content_id}/approve")
def approve_content_item(
    content_id: uuid.UUID,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_APPROVE)
    ),
    db: Session = Depends(get_db),
):
    content = get_content_item(db, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Content item not found.")
    try:
        content = approve_content(db, _actor_id(principal), content)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"success": True, "content": content_payload(content)}
