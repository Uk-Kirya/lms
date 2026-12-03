from fastapi import Depends, HTTPException, Form
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.responses import JSONResponse

from app.database import get_async_db
from app.models import Category, Video


async def get_category(
    slug: str,
    db: AsyncSession = Depends(get_async_db)
) -> Category | HTTPException:

    stmt = select(Category).where(Category.slug == slug).where(Category.is_active == True).options(selectinload(Category.videos.and_(Video.is_active == True)))
    category = (await db.execute(stmt)).scalar_one_or_none()

    if not category:
        raise HTTPException(status_code=404)

    return category


async def get_category_by_id(
    category_id: str = Form(None),
    db: AsyncSession = Depends(get_async_db)
) -> Category | JSONResponse:

    category = None

    if category_id:
        try:
            category_id = int(category_id)
            result = await db.execute(select(Category).where(Category.id == category_id).options(selectinload(Category.videos)))
            category = result.scalar_one_or_none()
        except ValueError:
            pass

    return category
