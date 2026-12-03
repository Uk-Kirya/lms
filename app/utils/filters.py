from typing import Any
import pytz
from datetime import datetime

moscow_tz = pytz.timezone("Europe/Moscow")


def datetime_filter(value: datetime):
    """
    Фильтр для русского формата даты: 08 окт 2025 в 20:34
    """
    if not value:
        return ""

    # Переводим время в Москву
    if value.tzinfo is None:
        # Если дата без timezone — считаем, что она в UTC
        value = pytz.utc.localize(value)

    value = value.astimezone(moscow_tz)

    months = [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ]

    return f"{value.day} {months[value.month - 1]} {value.year} в {value.hour:02d}:{value.minute:02d}"


def short_description(value: str) -> str:
    if value:
        if len(value) > 70:
            return value[:70] + '...'
        return value
    else:
        return ''


def video_duration(value: int) -> str:
    if not value:
        return ''

    if value < 60:
        return f"1 мин"

    minutes = round(value / 60)
    return f"{minutes} мин"


def price__mask(value: str) -> Any:
    if not value:
        return ''

    return f'{int(value):,}'.replace(',', ' ')


# Все доступные фильтры
filters = {
    "datetime": datetime_filter,
    "short_description": short_description,
    "video_duration": video_duration,
    "price__mask": price__mask
}
