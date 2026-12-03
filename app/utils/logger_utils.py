from typing import Optional

from fastapi import Request
from loguru import logger


def log_error(request: Optional[Request], error: Exception):
    """Логирование ошибки с контекстом запроса."""

    if request:
        logger.bind(
            ip=request.client.host if request.client else "-",
            method=request.method,
            path=request.url.path,
            status=500,
            user_agent=request.headers.get("user-agent", "-"),
        ).error(f"ОШИБКА: {str(error)}")

    else:
        logger.error(f"ОШИБКА: {str(error)}")
