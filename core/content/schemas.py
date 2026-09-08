from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ProductCreateRequest(BaseModel):
    sku: Optional[str] = Field(default=None, max_length=128)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    source_data: Dict[str, Any] = Field(default_factory=dict)


class ProductUpdateRequest(BaseModel):
    sku: Optional[str] = Field(default=None, max_length=128)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    source_data: Optional[Dict[str, Any]] = None


class MediaAssetCreateRequest(BaseModel):
    kind: str = Field(..., min_length=1, max_length=32)
    file_path: Optional[str] = None
    source_url: Optional[str] = None
    mime_type: Optional[str] = Field(default=None, max_length=128)
    sha256: Optional[str] = Field(default=None, min_length=64, max_length=64)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ContentCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    source_text: Optional[str] = None
    body: Dict[str, Any] = Field(default_factory=dict)
    prompt_snapshot: Optional[str] = None
    model_name: Optional[str] = Field(default=None, max_length=128)


class ContentMetadataUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    source_text: Optional[str] = None


class ContentVersionCreateRequest(BaseModel):
    body: Dict[str, Any]
    prompt_snapshot: Optional[str] = None
    model_name: Optional[str] = Field(default=None, max_length=128)
