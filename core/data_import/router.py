from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.auth.dependencies import require_permissions_if_enforced
from core.auth.permissions import CONTENT_WRITE
from core.auth.service import AuthPrincipal
from core.config import EXCEL_PATH
from core.data_import.schemas import ExcelImportRequest
from core.data_import.service import import_legacy_video_rows
from core.db.session import get_db
from core.excel_utils import read_legacy_video_rows


router = APIRouter(prefix="/api/import", tags=["data-import"])


def _actor_id(principal: Optional[AuthPrincipal]):
    return principal.user_id if principal else None


@router.post("/excel")
def import_excel(
    req: ExcelImportRequest,
    principal: Optional[AuthPrincipal] = Depends(
        require_permissions_if_enforced(CONTENT_WRITE)
    ),
    db: Session = Depends(get_db),
):
    try:
        rows = read_legacy_video_rows(EXCEL_PATH)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail="Unable to read Excel workbook.") from error

    try:
        result = import_legacy_video_rows(
            db,
            _actor_id(principal),
            rows,
            EXCEL_PATH,
            dry_run=req.dry_run,
            sync_media=req.sync_media,
        )
    except Exception as error:
        raise HTTPException(status_code=500, detail="Excel import failed.") from error

    return result
