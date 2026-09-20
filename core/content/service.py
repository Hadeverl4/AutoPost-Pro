import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from core.db.models import ActivityLog, ContentItem, ContentVersion, MediaAsset, Product
from core.domain_states import ContentStatus


EDIT_LOCKED_STATUSES = {
    ContentStatus.SCHEDULED.value,
    ContentStatus.PUBLISHED.value,
}


def normalize_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


def normalize_sku(value: Optional[str]) -> Optional[str]:
    normalized = normalize_optional_text(value)
    return normalized.upper() if normalized else None


def _activity(
    db: Session,
    actor_id: Optional[uuid.UUID],
    entity_type: str,
    entity_id: uuid.UUID,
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


def _product_query():
    return (
        select(Product)
        .options(
            selectinload(Product.media_assets),
            selectinload(Product.content_items)
            .selectinload(ContentItem.versions)
            .selectinload(ContentVersion.quality_results),
        )
        .execution_options(populate_existing=True)
    )


def _content_query():
    return (
        select(ContentItem)
        .options(
            selectinload(ContentItem.product),
            selectinload(ContentItem.versions).selectinload(
                ContentVersion.quality_results
            ),
        )
        .execution_options(populate_existing=True)
    )


def get_product(db: Session, product_id: uuid.UUID) -> Optional[Product]:
    return db.scalar(_product_query().where(Product.id == product_id))


def list_products(
    db: Session,
    query: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[Product]:
    stmt = select(Product).order_by(Product.created_at.desc()).limit(limit).offset(offset)
    normalized_query = normalize_optional_text(query)
    if normalized_query:
        pattern = "%{}%".format(normalized_query)
        stmt = stmt.where((Product.name.ilike(pattern)) | (Product.sku.ilike(pattern)))
    return list(db.scalars(stmt).all())


def create_product(
    db: Session,
    actor_id: Optional[uuid.UUID],
    name: str,
    sku: Optional[str] = None,
    description: Optional[str] = None,
    source_data: Optional[Dict[str, Any]] = None,
) -> Product:
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Product name is required.")

    normalized_sku = normalize_sku(sku)
    if normalized_sku:
        existing = db.scalar(select(Product).where(Product.sku == normalized_sku))
        if existing is not None:
            raise ValueError("A product with this SKU already exists.")

    product = Product(
        sku=normalized_sku,
        name=normalized_name,
        description=normalize_optional_text(description),
        source_data=dict(source_data or {}),
        created_by_user_id=actor_id,
    )
    db.add(product)
    db.flush()
    _activity(
        db,
        actor_id,
        "Product",
        product.id,
        "product.create",
        "Product created.",
        {"sku": product.sku, "name": product.name},
    )
    db.commit()
    return get_product(db, product.id)


def update_product(
    db: Session,
    actor_id: Optional[uuid.UUID],
    product: Product,
    changes: Dict[str, Any],
) -> Product:
    changed_fields: List[str] = []

    if "sku" in changes:
        normalized_sku = normalize_sku(changes.get("sku"))
        if normalized_sku != product.sku:
            if normalized_sku:
                existing = db.scalar(
                    select(Product).where(Product.sku == normalized_sku, Product.id != product.id)
                )
                if existing is not None:
                    raise ValueError("A product with this SKU already exists.")
            product.sku = normalized_sku
            changed_fields.append("sku")

    if "name" in changes:
        raw_name = changes.get("name")
        if raw_name is None or not str(raw_name).strip():
            raise ValueError("Product name is required.")
        normalized_name = str(raw_name).strip()
        if normalized_name != product.name:
            product.name = normalized_name
            changed_fields.append("name")

    if "description" in changes:
        normalized_description = normalize_optional_text(changes.get("description"))
        if normalized_description != product.description:
            product.description = normalized_description
            changed_fields.append("description")

    if "source_data" in changes:
        source_data = changes.get("source_data")
        normalized_source_data = dict(source_data or {})
        if normalized_source_data != (product.source_data or {}):
            product.source_data = normalized_source_data
            changed_fields.append("source_data")

    if changed_fields:
        _activity(
            db,
            actor_id,
            "Product",
            product.id,
            "product.update",
            "Product updated.",
            {"changed_fields": changed_fields},
        )
        db.commit()

    return get_product(db, product.id)


def delete_product(
    db: Session,
    actor_id: Optional[uuid.UUID],
    product: Product,
) -> None:
    if product.content_items:
        raise ValueError("Product has content items and cannot be deleted.")

    product_id = product.id
    media_ids = [str(asset.id) for asset in product.media_assets]
    for asset in list(product.media_assets):
        db.delete(asset)
    db.delete(product)
    _activity(
        db,
        actor_id,
        "Product",
        product_id,
        "product.delete",
        "Product deleted.",
        {"deleted_media_ids": media_ids},
    )
    db.commit()


def create_media_asset(
    db: Session,
    actor_id: Optional[uuid.UUID],
    product: Product,
    kind: str,
    file_path: Optional[str] = None,
    source_url: Optional[str] = None,
    mime_type: Optional[str] = None,
    sha256: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> MediaAsset:
    normalized_kind = kind.strip().lower()
    if not normalized_kind:
        raise ValueError("Media kind is required.")

    normalized_file_path = normalize_optional_text(file_path)
    normalized_source_url = normalize_optional_text(source_url)
    if not normalized_file_path and not normalized_source_url:
        raise ValueError("Media asset requires file_path or source_url.")

    normalized_sha256 = normalize_optional_text(sha256)
    if normalized_sha256:
        normalized_sha256 = normalized_sha256.lower()
        existing = db.scalar(
            select(MediaAsset).where(
                MediaAsset.product_id == product.id,
                MediaAsset.sha256 == normalized_sha256,
            )
        )
        if existing is not None:
            raise ValueError("This media asset already exists for the product.")

    asset = MediaAsset(
        product_id=product.id,
        kind=normalized_kind,
        file_path=normalized_file_path,
        source_url=normalized_source_url,
        mime_type=normalize_optional_text(mime_type),
        sha256=normalized_sha256,
        asset_metadata=dict(metadata or {}),
    )
    db.add(asset)
    db.flush()
    _activity(
        db,
        actor_id,
        "MediaAsset",
        asset.id,
        "media.create",
        "Media asset added.",
        {"product_id": str(product.id), "kind": asset.kind},
    )
    db.commit()
    db.refresh(asset)
    return asset


def get_media_asset(
    db: Session,
    product_id: uuid.UUID,
    media_id: uuid.UUID,
) -> Optional[MediaAsset]:
    return db.scalar(
        select(MediaAsset).where(
            MediaAsset.id == media_id,
            MediaAsset.product_id == product_id,
        )
    )


def delete_media_asset(
    db: Session,
    actor_id: Optional[uuid.UUID],
    asset: MediaAsset,
) -> None:
    asset_id = asset.id
    product_id = asset.product_id
    db.delete(asset)
    _activity(
        db,
        actor_id,
        "MediaAsset",
        asset_id,
        "media.delete",
        "Media asset deleted.",
        {"product_id": str(product_id) if product_id else None},
    )
    db.commit()


def get_content_item(db: Session, content_id: uuid.UUID) -> Optional[ContentItem]:
    return db.scalar(_content_query().where(ContentItem.id == content_id))


def list_content_items(
    db: Session,
    product_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[ContentItem]:
    stmt = _content_query().order_by(ContentItem.created_at.desc()).limit(limit).offset(offset)
    if product_id is not None:
        stmt = stmt.where(ContentItem.product_id == product_id)
    normalized_status = normalize_optional_text(status)
    if normalized_status:
        stmt = stmt.where(ContentItem.status == normalized_status.upper())
    return list(db.scalars(stmt).all())


def create_content_item(
    db: Session,
    actor_id: Optional[uuid.UUID],
    product: Product,
    title: Optional[str] = None,
    source_text: Optional[str] = None,
    body: Optional[Dict[str, Any]] = None,
    prompt_snapshot: Optional[str] = None,
    model_name: Optional[str] = None,
) -> ContentItem:
    content = ContentItem(
        product_id=product.id,
        title=normalize_optional_text(title),
        source_text=normalize_optional_text(source_text),
        status=ContentStatus.DRAFT.value,
    )
    db.add(content)
    db.flush()

    version = ContentVersion(
        content_item_id=content.id,
        version_number=1,
        body=dict(body or {}),
        prompt_snapshot=prompt_snapshot,
        model_name=normalize_optional_text(model_name),
        is_current=True,
        created_by_user_id=actor_id,
    )
    db.add(version)
    _activity(
        db,
        actor_id,
        "ContentItem",
        content.id,
        "content.create",
        "Content item created with initial version.",
        {"product_id": str(product.id), "version_number": 1},
    )
    db.commit()
    return get_content_item(db, content.id)


def update_content_metadata(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    changes: Dict[str, Any],
) -> ContentItem:
    if content.status in EDIT_LOCKED_STATUSES:
        raise ValueError("Scheduled or published content cannot be edited in place.")

    changed_fields: List[str] = []
    if "title" in changes:
        title = normalize_optional_text(changes.get("title"))
        if title != content.title:
            content.title = title
            changed_fields.append("title")

    if "source_text" in changes:
        source_text = normalize_optional_text(changes.get("source_text"))
        if source_text != content.source_text:
            content.source_text = source_text
            changed_fields.append("source_text")

    if changed_fields:
        if content.status == ContentStatus.APPROVED.value:
            content.status = ContentStatus.NEEDS_REVIEW.value
            content.approved_by_user_id = None
            content.approved_at = None
        _activity(
            db,
            actor_id,
            "ContentItem",
            content.id,
            "content.update_metadata",
            "Content metadata updated.",
            {"changed_fields": changed_fields, "status": content.status},
        )
        db.commit()

    return get_content_item(db, content.id)


def append_content_version(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
    body: Dict[str, Any],
    prompt_snapshot: Optional[str] = None,
    model_name: Optional[str] = None,
) -> ContentItem:
    if content.status in EDIT_LOCKED_STATUSES:
        raise ValueError("Scheduled or published content cannot receive a new version.")

    next_version = (
        db.scalar(
            select(func.max(ContentVersion.version_number)).where(
                ContentVersion.content_item_id == content.id
            )
        )
        or 0
    ) + 1

    for version in content.versions:
        if version.is_current:
            version.is_current = False

    new_version = ContentVersion(
        content_item_id=content.id,
        version_number=next_version,
        body=dict(body),
        prompt_snapshot=prompt_snapshot,
        model_name=normalize_optional_text(model_name),
        is_current=True,
        created_by_user_id=actor_id,
    )
    db.add(new_version)

    if content.status == ContentStatus.APPROVED.value:
        content.status = ContentStatus.NEEDS_REVIEW.value
        content.approved_by_user_id = None
        content.approved_at = None

    _activity(
        db,
        actor_id,
        "ContentItem",
        content.id,
        "content.version.create",
        "Content version created.",
        {"version_number": next_version, "status": content.status},
    )
    db.commit()
    return get_content_item(db, content.id)


def approve_content(
    db: Session,
    actor_id: Optional[uuid.UUID],
    content: ContentItem,
) -> ContentItem:
    if content.status in EDIT_LOCKED_STATUSES:
        raise ValueError("Scheduled or published content cannot be approved again.")
    if not content.versions:
        raise ValueError("Content must have at least one version before approval.")
    current_versions = [version for version in content.versions if version.is_current]
    if len(current_versions) != 1:
        raise ValueError("Content must have exactly one current version before approval.")

    content.status = ContentStatus.APPROVED.value
    content.approved_by_user_id = actor_id
    content.approved_at = datetime.now(timezone.utc)
    _activity(
        db,
        actor_id,
        "ContentItem",
        content.id,
        "content.approve",
        "Content approved.",
        {"version_number": current_versions[0].version_number},
    )
    db.commit()
    return get_content_item(db, content.id)
