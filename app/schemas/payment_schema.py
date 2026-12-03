from datetime import datetime
from typing import Optional

from pathlib import Path
from pydantic import BaseModel, EmailStr, ConfigDict, computed_field
import pytz
import os

from app.utils.upload import RECEIPT_STORAGE_FOLDER

moscow_tz = pytz.timezone("Europe/Moscow")


class PaymentBase(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime
    method: str
    status: str
    price: int
    currency: str
    product: str
    receipt_url: str | None = None
    receipt_file: str | None = None
    external_id: str | None = None
    uuid_payment: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @computed_field(return_type=Optional[str])
    @property
    def created_at_msk(self) -> Optional[str]:
        return self.created_at.astimezone(moscow_tz).strftime("%Y-%m-%d в %H:%M")

    @computed_field(return_type=Optional[str])
    @property
    def created_at_msk_date_only(self) -> Optional[str]:
        return self.created_at.astimezone(moscow_tz).strftime("%Y-%m-%d")

    @computed_field(return_type=Optional[int])
    @property
    def receipt_file_size(self) -> Optional[int]:
        if self.receipt_file:
            receipt_file = os.path.join(
                RECEIPT_STORAGE_FOLDER,
                self.receipt_file
            )

            if os.path.exists(receipt_file):
                return os.path.getsize(receipt_file)

        return None

    @computed_field(return_type=Optional[str])
    @property
    def receipt_file_ext(self) -> Optional[str]:
        if self.receipt_file:
            return Path(self.receipt_file).suffix

    @computed_field(return_type=Optional[str])
    @property
    def receipt_filename(self) -> Optional[str]:
        if self.receipt_file:
            return Path(self.receipt_file).name

        return None


class PaymentCreate(BaseModel):
    email: EmailStr
    method: str
    status: str
    price: int
    currency: str
    product: str
    receipt_url: str | None = None
    receipt_file: str | None = None
    external_id: str | None = None
    uuid_payment: str | None = None
