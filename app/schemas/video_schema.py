import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, computed_field

from app.utils.upload import VIDEO_STORAGE_FOLDER


class CategoryBase(BaseModel):
    id: int
    title: str
    slug: str

    model_config = ConfigDict(from_attributes=True)


class MessageShort(BaseModel):
    id: int
    text: str
    file: Optional[str] = None
    created_at: str

    model_config = ConfigDict(from_attributes=True)


class VideoBase(BaseModel):
    id: int
    title: str
    category_id: int
    category: CategoryBase
    cover: Optional[str] = None
    text: Optional[str] = None
    file: Optional[str] = None
    video: Optional[str] = None
    duration: Optional[int] = None
    order: int
    is_active: bool
    slug: str

    model_config = ConfigDict(from_attributes=True)

    @computed_field(return_type=Optional[str])
    @property
    def file_size(self) -> Optional[int]:
        if self.file:
            file = os.path.join(VIDEO_STORAGE_FOLDER, self.file)
            return os.path.getsize(file)

    @computed_field(return_type=Optional[str])
    @property
    def file_ext(self) -> Optional[str]:
        if self.file:
            return Path(self.file).suffix

    @computed_field(return_type=Optional[str])
    @property
    def filename(self) -> Optional[str]:
        if self.file:
            return self.file.split("/")[-1].split('.')[0]


class CreateVideo(BaseModel):
    title: str
    category_id: int
    cover: Optional[str] = None
    text: Optional[str] = None
    order: int
    is_active: bool
    video: Optional[str] = None

    model_config = {"extra": "forbid"}
