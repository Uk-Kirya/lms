from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_async_db
from app.domain.token.token import TokenDomain
from app.models import EmailConfirmToken
from app.utils.flash import set_flash
from app.logs.logger_config import logger


async def get_email_confirm_token(
        request: Request,
        db: AsyncSession = Depends(get_async_db)
) -> EmailConfirmToken | HTTPException:

    token = request.query_params.get("token")

    if not token:
        await set_flash(request=request, messages=['Отсутствует токен в форме!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/profile/edit'})

    stmt = select(EmailConfirmToken).where(EmailConfirmToken.token == token)
    token_obj = (await db.execute(stmt)).scalar_one_or_none()

    if not token_obj:
        await set_flash(request=request, messages=['Данный токен не обнаружен!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/profile/edit'})

    try:
        TokenDomain(token_obj).validate()
    except Exception as e:
        logger.exception(e)
        await set_flash(request=request, messages=[f'{e}'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/profile/edit'})

    return token_obj
