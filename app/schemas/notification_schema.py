from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class NotificationBase(BaseModel):
    id: int
    type: str
    title: Optional[str] = None
    header: Optional[str] = None
    link: str
    is_read: bool
    created_at: datetime
    user_id: int

    model_config = ConfigDict(from_attributes=True)


class NotificationCreate(BaseModel):
    type: str
    title: Optional[str] = None
    header: Optional[str] = None
    link: str
    user_id: int
