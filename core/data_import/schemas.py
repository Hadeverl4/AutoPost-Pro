from pydantic import BaseModel


class ExcelImportRequest(BaseModel):
    dry_run: bool = False
    sync_media: bool = True
