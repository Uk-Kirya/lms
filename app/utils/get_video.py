from fastapi import Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import JSONResponse

from app.database import get_async_db
from app.models import Category, Video


async def get_video_by_id(
    video_id: str | None = Form(None),
    db: AsyncSession = Depends(get_async_db)
) -> Category | JSONResponse:

    video_obj = None

    if video_id:
        try:
            video_id = int(video_id)
            result = await db.execute(select(Video).where(Video.id == video_id))
            video_obj = result.scalar_one_or_none()
        except ValueError:
            pass

    return video_obj


async def get_video(
        video_id: str,
        db: AsyncSession = Depends(get_async_db),
) -> Video | None:

    try:
        video_id = int(video_id)
        result = await db.execute(select(Video).where(Video.id == video_id))
        video_obj = result.scalar_one_or_none()
    except ValueError:
        return None

    return video_obj


async def get_video_by_slug(
        video_slug: str,
        db: AsyncSession = Depends(get_async_db),
) -> Video:
    result = await db.execute(select(Video).where(Video.slug == video_slug))
    video_obj = result.scalar_one_or_none()

    if not video_obj:
        raise HTTPException(
            status_code=404,
            detail=f"Video with slug '{video_slug}' not found"
        )

    return video_obj
