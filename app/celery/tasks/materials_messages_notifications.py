import asyncio

from sqlalchemy import select
from app.settings import settings
from app.celery.config import celery_app

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)

from app.models import User, Notification, Role
from app.schemas.notification_schema import NotificationCreate
from app.utils.logger_utils import log_error
from app.utils.send_messages import new_message_to_email


@celery_app.task
def create_notification_and_send_message(
        header: str,
        title: str,
        link: str,
):
    asyncio.run(
        _create_notification_and_send_message(
            header=header,
            title=title,
            link=link,
        )
    )


async def _create_notification_and_send_message(
        header: str,
        title: str,
        link: str,
) -> None:

    engine = create_async_engine(settings.database_url)

    AsyncSessionLocalCelery = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with AsyncSessionLocalCelery() as db:

            stmt = select(User).where(User.role.has(Role.name != "admin"))
            users = (await db.execute(stmt)).scalars().all()

            for user in users:
                if user.is_active:
                    # Создаём уведомление
                    try:
                        notification_schema = NotificationCreate(
                            user_id=user.id,
                            type='material',
                            title=title,
                            header=header,
                            link=link,
                        )

                        notification = Notification(
                            user_id=notification_schema.user_id,
                            type=notification_schema.type,
                            title=notification_schema.title,
                            header=notification_schema.header,
                            link=notification_schema.link,
                        )

                        db.add(notification)

                    except Exception as e:
                        log_error(None, e)

                # Отправляем письмо
                if user.notifications_to_email and user.is_active:
                    try:
                        data = {
                            "title": title,
                            "link": link,
                            "header": header,
                        }

                        await new_message_to_email(
                            user=user,
                            link=link,
                            message_type='material',
                            data=data,
                            db=db
                        )

                    except Exception as e:
                        log_error(None, e)

            try:
                await db.commit()

            except Exception as e:
                await db.rollback()
                log_error(None, e)
                raise
    except Exception:
        raise

    finally:
        await engine.dispose()
