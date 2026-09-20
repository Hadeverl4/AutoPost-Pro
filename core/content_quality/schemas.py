from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class QualityCheckRequest(BaseModel):
    keywords: Optional[List[str]] = None
    pass_threshold: float = Field(default=60.0, ge=0.0, le=100.0)


class RawQualityCheckRequest(BaseModel):
    source_text: str = Field(..., min_length=1)
    body: Dict[str, Any]
    keywords: Optional[List[str]] = None
    pass_threshold: float = Field(default=60.0, ge=0.0, le=100.0)
