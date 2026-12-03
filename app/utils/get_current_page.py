from fastapi import Request, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_db
from app.models import Page
from app.utils.flash import set_flash


async def get_current_page(
        request: Request,
        slug: str,
        db: AsyncSession = Depends(get_async_db),
) -> Page | HTTPException:
    page = (await db.execute(select(Page).where(Page.slug == slug))).scalar_one_or_none()

    if page is None:
        await set_flash(request=request, messages=['Такой страницы не существует!'], category='warning')
        referer = request.headers.get("referer", '/')
        raise HTTPException(status_code=303, headers={"Location": referer})

    return page
