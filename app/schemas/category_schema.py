from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, ConfigDict


class VideoShort(BaseModel):
    id: int
    title: str
    cover: Optional[str] = None
    video: Optional[str] = None
    duration: Optional[int] = None
    file: Optional[str] = None
    slug: str
    order: int

    model_config = ConfigDict(from_attributes=True)


class CategoryBase(BaseModel):
    id: int
    title: str
    cover: Optional[str] = None
    description: Optional[str] = None
    order: int
    is_active: bool
    slug: str
    created_at: datetime

    videos: List[VideoShort] = []

    model_config = ConfigDict(from_attributes=True)


class CreateCategory(BaseModel):
    title: str
    cover: Optional[str] = None
    description: Optional[str] = None
    order: int
    is_active: bool

    model_config = {"extra": "forbid"}
