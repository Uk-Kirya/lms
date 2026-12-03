from typing import Optional
from pydantic import BaseModel, ConfigDict


class QuestionBase(BaseModel):
    id: int
    title: str
    text: Optional[str] = None
    order: int

    model_config = ConfigDict(from_attributes=True)


class QuestionCreate(BaseModel):
    title: str
    text: Optional[str] = None
    order: int


class QuestionUpdate(BaseModel):
    title: str
    text: Optional[str] = None
    order: int
