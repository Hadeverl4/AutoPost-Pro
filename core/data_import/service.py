import hashlib
import mimetypes
import os
import unicodedata
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import PROJECT_ROOT, UPLOADS_DIR
from core.db.models import ActivityLog, MediaAsset, Product
from core.excel_utils import LegacyExcelVideoRow


IMPORT_KIND = "legacy_video_excel_v1"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def _normalize_filename(filename: str) -> str:
    return unicodedata.normalize("NFC", (filename or "").strip())


def _row_key(filename: str) -> str:
    normalized = _normalize_filename(filename).casefold()
    return "{}:{}".format(IMPORT_KIND, normalized)


def _product_name(filename: str) -> str:
    stem = Path(filename).stem.strip()
    return stem or filename


def _relative_upload_path(filename: str) -> str:
    absolute_path = os.path.join(UPLOADS_DIR, filename)
    return os.path.relpath(absolute_path, PROJECT_ROOT).replace("\\", "/")


def _file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source_data(
    existing: Optional[Dict[str, Any]],
    row: LegacyExcelVideoRow,
    workbook_name: str,
) -> Dict[str, Any]:
    data = dict(existing or {})
    data.update(
        {
            "import_kind": IMPORT_KIND,
            "import_key": _row_key(row.filename),
            "source_workbook": workbook_name,
            "source_row": row.row_number,
            "file_video": row.filename,
            "script": row.script,
        }
    )
    return data


def _media_metadata(
    existing: Optional[Dict[str, Any]],
    row: LegacyExcelVideoRow,
    absolute_path: str,
) -> Dict[str, Any]:
    stat = os.stat(absolute_path)
    data = dict(existing or {})
    data.update(
        {
            "import_kind": IMPORT_KIND,
            "import_key": _row_key(row.filename),
            "source_filename": row.filename,
            "file_size": int(stat.st_size),
            "mtime_ns": int(stat.st_mtime_ns),
        }
    )
    return data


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


def _existing_import_products(db: Session) -> Dict[str, Product]:
    products: Dict[str, Product] = {}
    stmt = select(Product).where(
        Product.source_data["import_kind"].as_string() == IMPORT_KIND
    )
    for product in db.scalars(stmt).all():
        source_data = product.source_data or {}
        import_key = source_data.get("import_key")
        if import_key:
            products[str(import_key)] = product
    return products


def _existing_import_media(db: Session) -> Dict[Tuple[uuid.UUID, str], MediaAsset]:
    assets: Dict[Tuple[uuid.UUID, str], MediaAsset] = {}
    stmt = select(MediaAsset).where(
        MediaAsset.asset_metadata["import_kind"].as_string() == IMPORT_KIND
    )
    for asset in db.scalars(stmt).all():
        metadata = asset.asset_metadata or {}
        import_key = metadata.get("import_key")
        if asset.product_id and import_key:
            assets[(asset.product_id, str(import_key))] = asset
    return assets


def _base_result(workbook_path: str, dry_run: bool, sync_media: bool) -> Dict[str, Any]:
    return {
        "success": True,
        "dry_run": dry_run,
        "sync_media": sync_media,
        "source_workbook": os.path.basename(workbook_path),
        "source_workbook_sha256": "",
        "rows_total": 0,
        "rows_valid": 0,
        "rows_skipped": 0,
        "products_created": 0,
        "products_updated": 0,
        "products_unchanged": 0,
        "media_created": 0,
        "media_updated": 0,
        "media_unchanged": 0,
        "media_missing": 0,
        "issues": [],
    }


def _issue(result: Dict[str, Any], row_number: int, code: str, message: str) -> None:
    result["issues"].append(
        {
            "row": row_number,
            "code": code,
            "message": message,
        }
    )


def import_legacy_video_rows(
    db: Session,
    actor_id: Optional[uuid.UUID],
    rows: Iterable[LegacyExcelVideoRow],
    workbook_path: str,
    dry_run: bool = False,
    sync_media: bool = True,
) -> Dict[str, Any]:
    """Validate and idempotently upsert the current legacy Excel dataset.

    The source workbook does not contain business SKU fields. We therefore do
    not manufacture SKU values. Idempotency uses a provenance key derived from
    the original `File Video` value and stored in JSON source metadata.
    """
    result = _base_result(workbook_path, dry_run, sync_media)
    normalized_rows = list(rows)
    result["rows_total"] = len(normalized_rows)

    workbook_name = os.path.basename(workbook_path)
    workbook_sha256 = _file_sha256(workbook_path) if os.path.exists(workbook_path) else ""
    result["source_workbook_sha256"] = workbook_sha256

    existing_products = _existing_import_products(db)
    existing_media = _existing_import_media(db)
    seen_keys = set()

    try:
        for row in normalized_rows:
            filename = _normalize_filename(row.filename)
            if not filename:
                result["rows_skipped"] += 1
                _issue(result, row.row_number, "MISSING_FILE_VIDEO", "File Video is required.")
                continue

            import_key = _row_key(filename)
            if import_key in seen_keys:
                result["rows_skipped"] += 1
                _issue(
                    result,
                    row.row_number,
                    "DUPLICATE_FILE_VIDEO",
                    "Duplicate File Video in workbook; later row was skipped.",
                )
                continue
            seen_keys.add(import_key)

            suffix = Path(filename).suffix.lower()
            if suffix and suffix not in VIDEO_EXTENSIONS:
                _issue(
                    result,
                    row.row_number,
                    "UNEXPECTED_MEDIA_EXTENSION",
                    "File Video has an unexpected extension: {}".format(suffix),
                )

            normalized_row = LegacyExcelVideoRow(
                row_number=row.row_number,
                filename=filename,
                script=row.script or "",
            )
            result["rows_valid"] += 1

            product = existing_products.get(import_key)
            if product is None:
                result["products_created"] += 1
                if not dry_run:
                    product = Product(
                        sku=None,
                        name=_product_name(filename),
                        description=None,
                        source_data=_source_data(None, normalized_row, workbook_name),
                        created_by_user_id=actor_id,
                    )
                    db.add(product)
                    db.flush()
                    existing_products[import_key] = product
                    _activity(
                        db,
                        actor_id,
                        "Product",
                        product.id,
                        "excel.product.create",
                        "Product created from legacy Excel import.",
                        {"import_key": import_key, "source_row": row.row_number},
                    )
            else:
                next_source_data = _source_data(
                    product.source_data,
                    normalized_row,
                    workbook_name,
                )
                if next_source_data != (product.source_data or {}):
                    result["products_updated"] += 1
                    if not dry_run:
                        product.source_data = next_source_data
                        _activity(
                            db,
                            actor_id,
                            "Product",
                            product.id,
                            "excel.product.update",
                            "Imported source data updated from legacy Excel.",
                            {"import_key": import_key, "source_row": row.row_number},
                        )
                else:
                    result["products_unchanged"] += 1

            if not sync_media:
                continue

            absolute_media_path = os.path.join(UPLOADS_DIR, filename)
            if not os.path.isfile(absolute_media_path):
                result["media_missing"] += 1
                _issue(
                    result,
                    row.row_number,
                    "MEDIA_FILE_MISSING",
                    "No matching file exists in uploads for File Video.",
                )
                continue

            relative_media_path = _relative_upload_path(filename)
            mime_type = mimetypes.guess_type(filename)[0]

            if dry_run and product is None:
                result["media_created"] += 1
                continue

            if product is None:
                raise RuntimeError("Product must exist before media synchronization.")

            media_key = (product.id, import_key)
            asset = existing_media.get(media_key)
            if asset is None:
                result["media_created"] += 1
                if not dry_run:
                    asset = MediaAsset(
                        product_id=product.id,
                        kind="video",
                        file_path=relative_media_path,
                        source_url=None,
                        mime_type=mime_type,
                        sha256=None,
                        asset_metadata=_media_metadata(
                            None, normalized_row, absolute_media_path
                        ),
                    )
                    db.add(asset)
                    db.flush()
                    existing_media[media_key] = asset
                    _activity(
                        db,
                        actor_id,
                        "MediaAsset",
                        asset.id,
                        "excel.media.create",
                        "Video media asset linked from legacy Excel import.",
                        {"product_id": str(product.id), "import_key": import_key},
                    )
            else:
                next_metadata = _media_metadata(
                    asset.asset_metadata,
                    normalized_row,
                    absolute_media_path,
                )
                changed = (
                    asset.kind != "video"
                    or asset.file_path != relative_media_path
                    or asset.mime_type != mime_type
                    or next_metadata != (asset.asset_metadata or {})
                )
                if changed:
                    result["media_updated"] += 1
                    if not dry_run:
                        asset.kind = "video"
                        asset.file_path = relative_media_path
                        asset.mime_type = mime_type
                        asset.asset_metadata = next_metadata
                        _activity(
                            db,
                            actor_id,
                            "MediaAsset",
                            asset.id,
                            "excel.media.update",
                            "Video media asset refreshed from legacy Excel import.",
                            {"product_id": str(product.id), "import_key": import_key},
                        )
                else:
                    result["media_unchanged"] += 1

        if not dry_run:
            _activity(
                db,
                actor_id,
                "ExcelImport",
                None,
                "excel.import.complete",
                "Legacy Excel import completed.",
                {
                    key: value
                    for key, value in result.items()
                    if key
                    in {
                        "source_workbook",
                        "source_workbook_sha256",
                        "rows_total",
                        "rows_valid",
                        "rows_skipped",
                        "products_created",
                        "products_updated",
                        "products_unchanged",
                        "media_created",
                        "media_updated",
                        "media_unchanged",
                        "media_missing",
                    }
                },
            )
            db.commit()
    except Exception:
        db.rollback()
        raise

    return result
