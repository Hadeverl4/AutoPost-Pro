import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class SupportTicketCreateRequest(BaseModel):
    subject: str = Field(min_length=3, max_length=255)
    category: str = Field(default="GENERAL_HELP", min_length=2, max_length=64)
    priority: str = Field(default="NORMAL", min_length=2, max_length=16)
    description: str = Field(min_length=1, max_length=12000)
    related_entity_type: Optional[str] = Field(default=None, max_length=64)
    related_entity_id: Optional[uuid.UUID] = None
    diagnostic_context: Dict[str, Any] = Field(default_factory=dict)


class SupportMessageCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=12000)
    visibility: str = Field(default="CUSTOMER", max_length=16)


class SupportTicketAssignRequest(BaseModel):
    assigned_to_user_id: Optional[uuid.UUID] = None


class SupportTicketEscalateRequest(BaseModel):
    target_role: str = Field(default="TECHNICIAN", max_length=64)
    assigned_to_user_id: Optional[uuid.UUID] = None
    note: Optional[str] = Field(default=None, max_length=12000)


class SupportTicketStatusRequest(BaseModel):
    status: str = Field(min_length=2, max_length=32)
    note: Optional[str] = Field(default=None, max_length=12000)
