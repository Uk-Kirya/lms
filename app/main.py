from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from contextlib import asynccontextmanager
import aiohttp

from app import models
from app.core.limiter import limiter
from app.database import engine
from app.redis import redis_client
from app.routes import (
    auth,
    profile,
    admin,
    categories,
    students,
    materials,
    videos,
    messages,
    content,
    payments,
    tests,
    courses,
)
from app.settings import settings

from app.middlewares import (
    AuthMiddleware,
    CookieMiddleware,
    FlashMiddleware,
    LoggerMiddleware,
    OptionsMiddleware,
)

from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.extension import _rate_limit_exceeded_handler

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Создаем все базы
    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)

    # Создаем асинхронную HTTP сессию
    app.state.http_session = aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=settings.TIMEOUT)
    )

    # Пример использования в роутах
    # session = request.app.state.http_session
    # async with session.get("https://los-it.ru") as resp:
    #     data = await resp.json()

    try:
        yield
    finally:
        await app.state.http_session.close()
        await engine.dispose()
        await redis_client.close()

app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if settings.MODE != "production" else None,
    redoc_url="/redoc" if settings.MODE != "production" else None,
)

app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

# Proxy headers
app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=settings.TRUSTED_PROXY_IPS
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[
        host.strip()
        for host in settings.ALLOWED_HOSTS.split(",")
        if host.strip()
    ],
)

app.add_middleware(SlowAPIMiddleware)
app.add_middleware(AuthMiddleware)
app.add_middleware(FlashMiddleware)
app.add_middleware(LoggerMiddleware)
app.add_middleware(CookieMiddleware)
app.add_middleware(OptionsMiddleware)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# Роуты авторизации / регистрации / восстановления доступа
app.include_router(auth)

# Роуты профиля
app.include_router(profile)

# Роуты панели администрирования
app.include_router(admin)
app.include_router(students)
app.include_router(materials)
app.include_router(categories)
app.include_router(videos)
app.include_router(messages)
app.include_router(content)
app.include_router(payments)
app.include_router(tests)
app.include_router(courses)

# Статика и загруженные файлы
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
