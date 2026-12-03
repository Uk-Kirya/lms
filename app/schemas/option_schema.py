from typing import Optional
from pydantic import BaseModel, ConfigDict


class OptionBase(BaseModel):
    id: int
    title: str
    variable: str
    text: Optional[str] = None
    image: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class OptionUpdate(BaseModel):
    text: Optional[str] = None
    image: Optional[str] = None
