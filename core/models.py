from pydantic import BaseModel
from typing import List, Optional

class VideoData(BaseModel):
    filename: str
    script: Optional[str] = ""

class GenerateRequest(BaseModel):
    videos: List[VideoData]
    prompt: str

class PlatformContent(BaseModel):
    title: str
    description: str

class SocialContent(BaseModel):
    youtube: PlatformContent
    tiktok: PlatformContent
    facebook: PlatformContent
    instagram: PlatformContent
    x: PlatformContent
    threads: PlatformContent

class BatchItem(BaseModel):
    filename: str
    schedule_time: str
    content: SocialContent
    platforms: List[str]

class BatchRequest(BaseModel):
    batch: List[BatchItem]
    click_post: bool = True
    profile: Optional[str] = "browser_profile"
    auto_shutdown: Optional[bool] = False

class SetupProfileRequest(BaseModel):
    profile: str

class AutoRunRequest(BaseModel):
    prompt: str
    start_time: str
    interval_days: int = 1
    platforms: List[str] = ["youtube", "tiktok", "meta", "x", "threads"]
    click_post: bool = True
    profile: Optional[str] = "browser_profile"

class SmartBatchRequest(BatchRequest):
    prompt: str = ""

class RenameProfileRequest(BaseModel):
    profile: str
    name: str
