from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class MessageBase(BaseModel):
    id: int
    text: str
    sender_id: int
    recipient_id: int
    video_id: int
    file: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CreateMessage(BaseModel):
    text: str
    sender_id: int
    recipient_id: int
    video_id: int
    file: Optional[str] = None

    model_config = {"extra": "forbid"}
