from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, ConfigDict


class CategoryShort(BaseModel):
    id: int
    title: str
    cover: Optional[str] = None
    slug: str
    order: int

    model_config = ConfigDict(from_attributes=True)


class CourseBase(BaseModel):
    id: int
    title: str
    cover: Optional[str] = None
    description: Optional[str] = None
    order: int
    is_active: bool
    slug: str
    created_at: datetime

    categories: List[CategoryShort] = []

    model_config = ConfigDict(from_attributes=True)


class CreateCourse(BaseModel):
    title: str
    cover: Optional[str] = None
    description: Optional[str] = None
    order: int
    is_active: bool

    model_config = {"extra": "forbid"}
