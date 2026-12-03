from datetime import date
from typing import Optional
from pydantic import BaseModel, ConfigDict


class Biography(BaseModel):
    id: int
    name: Optional[str] = None
    surname: Optional[str] = None
    patronymic: Optional[str] = None
    photo: Optional[str] = None
    female: Optional[str] = None
    date_of_birth: Optional[date] = None
    phone: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    house: Optional[str] = None
    apartment: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
