from typing import Optional
from pydantic import BaseModel, ConfigDict


class PageBase(BaseModel):
    id: int
    title: str
    text: Optional[str] = None
    type: str
    slug: str

    model_config = ConfigDict(from_attributes=True)


class PageUpdate(BaseModel):
    text: Optional[str] = None
