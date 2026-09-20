from datetime import datetime
from typing import Dict, Optional

from sqlalchemy.orm import Session

from core.db.models import PublishTask
from core.publishing.service import claim_next_task, recover_stale_processing_tasks


class DatabasePublishQueue:
    """Durable queue backed by PublishTask rows.

    Claiming uses the existing conditional UPDATE contract so multiple workers
    can compete without processing the same logical task twice.
    """

    def claim(
        self,
        db: Session,
        worker_id: str,
        now: Optional[datetime] = None,
    ) -> Optional[PublishTask]:
        return claim_next_task(db, worker_id, now=now)

    def recover_stale(
        self,
        db: Session,
        stale_after_seconds: int = 300,
        now: Optional[datetime] = None,
    ) -> Dict[str, int]:
        return recover_stale_processing_tasks(
            db,
            stale_after_seconds=stale_after_seconds,
            now=now,
        )
