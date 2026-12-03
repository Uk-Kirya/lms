import re
from fastapi import HTTPException, Request, Depends

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.limiter import limiter
from app.database import get_async_db

from app.models import User
from app.utils.flash import set_flash

EMAIL_SIMPLE_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


async def email_validation(email: str) -> bool:
    return bool(EMAIL_SIMPLE_RE.match(email))


@limiter.limit("5/minute")
async def validate_form_forgot_password(
        request: Request,
        db: AsyncSession = Depends(get_async_db)
) -> User | HTTPException:
    form_data = await request.form()
    email = form_data.get("email")

    if not email:
        await set_flash(
            request=request,
            messages=['Необходимо заполнить E-mail'],
            category='warning'
        )
        raise HTTPException(
            status_code=303,
            headers={"Location": "/forgot-password"},
        )

    stmt = (
        select(User)
        .options(
            selectinload(User.role),
            selectinload(User.biography)
        )
        .where(User.email == email))
    user = (await db.execute(stmt)).scalar_one_or_none()

    if not user:
        await set_flash(
            request=request,
            messages=['Пользователя с таким E-mail не существует'],
            category='warning'
        )
        raise HTTPException(
            status_code=303,
            headers={"Location": "/forgot-password"},
        )

    return user
