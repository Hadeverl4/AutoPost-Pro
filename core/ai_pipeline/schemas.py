from typing import Optional

from pydantic import BaseModel, Field


class AIGenerateContentRequest(BaseModel):
    prompt: str = Field(..., min_length=1)


class AIGenerateProductRequest(AIGenerateContentRequest):
    title: Optional[str] = None
