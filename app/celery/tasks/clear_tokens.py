import asyncio
from datetime import datetime

from sqlalchemy import delete
from app.settings import settings
from app.celery.config import celery_app

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)

from app.models import PasswordResetToken, EmailConfirmToken
from app.utils.logger_utils import log_error


@celery_app.task
def clear_tokens():
    asyncio.run(
        _clear_tokens()
    )


async def _clear_tokens() -> None:
    engine = create_async_engine(settings.database_url)

    AsyncSessionLocalCelery = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with AsyncSessionLocalCelery() as db:

            delete__password__tokens = delete(PasswordResetToken).where(
                (PasswordResetToken.expires_at < datetime.now())
                | (PasswordResetToken.used == True)
            )

            delete__email__tokens = delete(EmailConfirmToken).where(
                (EmailConfirmToken.expires_at < datetime.now())
                | (EmailConfirmToken.used == True)
            )

            await db.execute(delete__password__tokens)
            await db.execute(delete__email__tokens)

            try:
                await db.commit()
            except Exception as e:
                await db.rollback()
                log_error(None, e)

    except Exception:
        raise

    finally:
        await engine.dispose()
