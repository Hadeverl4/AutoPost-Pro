from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class PublishTaskCreateRequest(BaseModel):
    content_item_id: uuid.UUID
    platform_account_id: uuid.UUID
    schedule_id: Optional[uuid.UUID] = None
    max_attempts: int = Field(default=3, ge=1, le=10)
    payload: Dict[str, Any] = Field(default_factory=dict)


class PublishTaskTransitionRequest(BaseModel):
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    evidence: Dict[str, Any] = Field(default_factory=dict)
    external_post_id: Optional[str] = None
    external_url: Optional[str] = None
    verification_data: Dict[str, Any] = Field(default_factory=dict)


class PublishTaskClaimRequest(BaseModel):
    worker_id: str = Field(min_length=1, max_length=255)


class PublishTaskRecoveryRequest(BaseModel):
    stale_after_seconds: int = Field(default=300, ge=30, le=86400)


class PublishTaskListResponse(BaseModel):
    success: bool = True
    items: List[Dict[str, Any]]


class PublishScheduleTargetRequest(BaseModel):
    platform_account_id: uuid.UUID
    scheduled_for: Optional[datetime] = None
    timezone: Optional[str] = Field(default=None,max_length=64)
    max_attempts: int = Field(default=3, ge=1, le=10)
    target_options: Dict[str, Any] = Field(default_factory=dict)


class PublishScheduleCreateRequest(BaseModel):
    content_item_id: uuid.UUID
    scheduled_for: datetime
    timezone: str = Field(default="Asia/Ho_Chi_Minh", min_length=1, max_length=64)
    targets: List[PublishScheduleTargetRequest] = Field(min_length=1, max_length=20)


class PublishingRuntimeTickRequest(BaseModel):
    execute_tasks: bool = False


class PlatformAccountHealthActionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=1000)
    details: Dict[str, Any] = Field(default_factory=dict)
