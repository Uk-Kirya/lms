import asyncio
from datetime import date, timedelta

from sqlalchemy import select

from app.settings import settings
from app.celery.config import celery_app

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)

from app.models import User, Role
from app.utils.logger_utils import log_error
from app.utils.send_messages import (
    subscribe_message,
    subscribe_message_notification,
)


@celery_app.task
def check_subscribe():
    asyncio.run(
        _check_subscribe()
    )


async def _check_subscribe() -> None:
    engine = create_async_engine(settings.database_url)

    AsyncSessionLocalCelery = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with AsyncSessionLocalCelery() as db:

            today = date.today()
            notification_date = today + timedelta(days=3)

            # ==========================================
            # 1. Ищем пользователей с истёкшей подпиской
            # ==========================================

            stmt_expired = (
                select(User)
                .where(User.role.has(Role.name != "admin"))
                .where(User.vip_duration.is_not(None))
                .where(User.vip_duration <= today)
            )

            expired_users = (
                await db.execute(stmt_expired)
            ).scalars().all()

            for user in expired_users:

                user.vip_duration = None
                user.is_vip = False

                db.add(user)

                try:
                    await db.commit()

                    try:
                        await subscribe_message(
                            user=user,
                            db=db,
                        )
                    except Exception as e:
                        log_error(None, e)

                except Exception as e:
                    await db.rollback()
                    log_error(None, e)

            # ==========================================
            # 2. Ищем пользователей, у которых VIP
            #    закончится через 3 дня
            # ==========================================

            stmt_notification = (
                select(User)
                .where(User.role.has(Role.name != "admin"))
                .where(User.vip_duration.is_not(None))
                .where(User.vip_duration == notification_date)
            )

            notification_users = (
                await db.execute(stmt_notification)
            ).scalars().all()

            for user in notification_users:

                try:
                    await subscribe_message_notification(
                        user=user,
                        db=db,
                    )
                except Exception as e:
                    log_error(None, e)

    except Exception:
        raise

    finally:
        await engine.dispose()
