from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Category, Video
from app.schemas.category_schema import CategoryBase
from app.schemas.video_schema import VideoBase
from app.template_config import templates
from app.utils.generate_tokens import csrf_token_gen
from app.utils.get_current_user import require_roles
from app.database import get_async_db

from fastapi import APIRouter, Depends, Request, Query
from fastapi.responses import HTMLResponse

from sqlalchemy.ext.asyncio import AsyncSession

materials = APIRouter(
    include_in_schema=True,
    prefix="/admin/materials",
    tags=["Материалы"]
)


@materials.get("/", summary="Список материалов")
async def get_materials_page(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen),
        page: int = Query(1, ge=1),
        query: str | None = Query(None, description="Поиск по заголовку или описанию"),
        query_text=None,
        search_result=False,
        active: str | None = Query(None, description="Фильтрация по активности"),
        category_id: str | None = Query(None, description="Фильтрация по категории"),
        sort: str | None = Query(None, description="Сортировка")
) -> HTMLResponse:
    page_size = 12

    stmt = select(Category).options(selectinload(Category.videos)).order_by(Category.order)
    result = await db.execute(stmt)
    categories = result.scalars().all()
    category_schema = [CategoryBase.model_validate(category) for category in categories][:4]

    stmt = select(Video).options(selectinload(Video.category))

    if query:
        query = query.strip()
        stmt = stmt.where(Video.title.ilike(f"{query}%"))
        query_text = f'по запросу «{query}»'
        search_result = True

    if active:
        active = active
        search_result = True
        if active == 'all':
            stmt = stmt
        elif active == 'active':
            stmt = stmt.where(Video.is_active == True)
        else:
            stmt = stmt.where(Video.is_active != True)

    if category_id and category_id != 'all':
        category_id = int(category_id)
        stmt = stmt.where(Video.category.has(id=category_id))

    total_videos = len((await db.execute(stmt)).scalars().all())

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    if sort == 'asc':
        stmt = stmt.order_by(Video.created_at.desc())
    elif sort == 'desc':
        stmt = stmt.order_by(Video.created_at.asc())
    else:
        stmt = stmt.order_by(Video.order)

    result = await db.execute(stmt)
    videos = result.scalars().all()
    video_schema = [VideoBase.model_validate(video) for video in videos]

    total_pages = ceil(total_videos / page_size)

    return templates.TemplateResponse(
        "admin/materials/index.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "categories": category_schema,
            "all_categories": categories,
            "videos": video_schema,

            "total_pages": total_pages,
            "page": page,
            "query": query,
            "query_count": True if (len((await db.execute(select(Video))).scalars().all()) > 0) else False,
            "query_text": query_text,
            "search_result": search_result,

            "active": active,
            "category_id": category_id,
            "sort": sort,

            "query_params_active": f"&active={active}" if active else '',
            "query_params_category": f"&category={category_id}" if category_id else '',
            "query_params_sort": f"&sort={sort}" if sort else '',
        },
    )
