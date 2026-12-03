from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from starlette.requests import Request
from app.database import AsyncSessionLocal
from app.redis import redis_client
from app.models import User, Notification
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.utils.logger_utils import log_error

from app.settings import settings


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.user = None

        session_id = request.cookies.get("session_id")

        clear_cookie = False

        if session_id:
            key = f"session_id:{session_id}"
            try:
                user_id = await redis_client.get(key)
            except Exception:
                user_id = None

            try:
                session_id_absolute = await redis_client.exists(f"session_id_absolute:{session_id}")
            except Exception:
                session_id_absolute = None

            if user_id and session_id_absolute:
                try:
                    async with AsyncSessionLocal() as db:
                        stmt = (
                            select(User)
                            .options(
                                selectinload(User.role),
                                selectinload(
                                    User.notifications.and_(
                                        Notification.is_read == False
                                    )
                                )
                            )
                            .where(User.id == int(user_id)))
                        user = (await db.execute(stmt)).scalar_one_or_none()
                except Exception as e:
                    log_error(request, e)
                    user = None

                if user and getattr(user, "is_active", True):
                    try:
                        await redis_client.expire(key, settings.SESSION_TTL)
                    except Exception as e:
                        log_error(request, e)
                        pass
                    request.state.user = user
                else:
                    clear_cookie = True
                    try:
                        await redis_client.delete(key)
                    except Exception as e:
                        log_error(request, e)
                        pass
            else:
                clear_cookie = True

        response: Response = await call_next(request)

        if clear_cookie:
            response.delete_cookie("session_id")

        elif request.state.user:
            response.set_cookie(
                "session_id",
                str(session_id),
                httponly=True,
                secure=True,
                samesite="lax",
                max_age=settings.SESSION_TTL,
            )

        return response
