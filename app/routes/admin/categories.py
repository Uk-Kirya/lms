import os.path
from math import ceil
from typing import Optional

from sqlalchemy.orm import selectinload

from app.database import get_async_db
from app.domain.token.csrf import CsrfTokenDomain
from app.domain.token.exceptions import TokenInvalid
from app.domain.category.model import CategoryDomain
from app.models import Category, Video
from app.schemas.category_schema import CreateCategory, CategoryBase
from app.settings import UPLOAD_FOLDER, settings
from app.template_config import templates
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen
from app.utils.get_category import get_category_by_id
from app.utils.get_current_user import require_roles

from fastapi import APIRouter, Depends, Form, Query, Request, File, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from sqlalchemy import select, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.logger_utils import log_error
from app.utils.upload import upload_photo

categories = APIRouter(
    include_in_schema=True,
    prefix="/admin/materials/categories",
    tags=["Категории в панели администрирования"]
)


@categories.get("/", summary="Список категорий")
async def categories_page(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen),
        page: int = Query(1, ge=1),
        query: str | None = Query(None, description="Поиск по заголовку или описанию"),
        query_text=None,
        search_result=False,
        active: str | None = Query(None, description="Фильтрация по активности"),
        videos: str | None = Query(None, description="Фильтрация по наличию видеозаписей"),
        sort: str | None = Query(None, description="Сортировка")
) -> HTMLResponse:

    page_size = 9

    stmt = select(Category).options(selectinload(Category.videos))

    if query:
        query = query.strip()
        stmt = stmt.where(Category.title.ilike(f"{query}%"))
        query_text = f'по запросу «{query}»'
        search_result = True

    if active:
        active = active
        search_result = True
        if active == 'all':
            stmt = stmt
        elif active == 'active':
            stmt = stmt.where(Category.is_active == True)
        else:
            stmt = stmt.where(Category.is_active != True)

    if videos and videos != "all":
        search_result = True

        if videos == "with_videos":
            stmt = stmt.where(
                exists().where(Video.category_id == Category.id)
            )

        elif videos == "without_videos":
            stmt = stmt.where(
                ~exists().where(Video.category_id == Category.id)
            )

    total_categories = len((await db.execute(stmt)).scalars().all())

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    if sort == 'asc':
        stmt = stmt.order_by(Category.created_at.desc())
    elif sort == 'desc':
        stmt = stmt.order_by(Category.created_at.asc())
    else:
        stmt = stmt.order_by(Category.order)

    result = await db.execute(stmt)
    categories = result.scalars().all()

    category_schema = [CategoryBase.model_validate(category) for category in categories]
    total_pages = ceil(total_categories / page_size)

    return templates.TemplateResponse(
        "admin/categories/index.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "categories": category_schema,
            "total_pages": total_pages,
            "page": page,
            "query": query,
            "query_count": True if (len((await db.execute(select(Category))).scalars().all()) > 0) else False,
            "query_text": query_text,
            "search_result": search_result,

            "active": active,
            "videos": videos,
            "sort": sort,

            "query_params_active": f"&active={active}" if active else '',
            "query_params_videos": f"&videos={videos}" if videos else '',
            "query_params_sort": f"&sort={sort}" if sort else '',
        },
    )


@categories.post(
    path="/",
    summary="Создание новой категории"
)
async def category_add(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        title: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        order: Optional[str] = Form(None),
        csrf_token: Optional[str] = Form(None),
        is_active: bool | None = Form(None),
        cover: UploadFile | None = File(None),
        to_notify: bool | None = Form(None),
) -> JSONResponse:
    session_token = request.session.get("csrf_token")

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return JSONResponse({"status": "ok"})

    try:
        CsrfTokenDomain.validate(csrf_token, session_token)
    except TokenInvalid:
        return JSONResponse(
            {
                "status": "error",
                "detail": [
                    ("token", "CSRF Token не валидный. Обновите страницу.")
                ]
            }
        )

    errors__messages = {"detail": []}

    if not title or title.strip() == '':
        errors__messages["detail"].append(("title", "Поле заголовок обязательно к заполнению"))

    if not order or order.strip() == '':
        errors__messages["detail"].append(("order", "Порядковый номер не может быть пустым"))
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                errors__messages["detail"].append(("order", "Значение не может быть ниже нуля"))
        except ValueError as e:
            log_error(request, e)
            errors__messages["detail"].append(("order", "Значение поля должно быть цифрой"))

    existing_category = (await db.execute(select(Category).where(Category.title == title))).scalar_one_or_none()

    if existing_category:
        errors__messages["detail"].append(("title", "Категория с таким заголовком уже существует!"))

    if len(errors__messages["detail"]) > 0:
        errors__messages["status"] = 'error'
        return JSONResponse(errors__messages)

    new_category = CreateCategory(
        title=title,
        cover='',
        description=description,
        order=int(order) if order else 0,
        is_active=is_active if is_active else False
    )

    category = Category(
        title=new_category.title,
        cover=new_category.cover,
        description=new_category.description or '',
        order=new_category.order,
        is_active=new_category.is_active
    )

    db.add(category)
    await db.flush()

    if cover and cover.filename:
        cover_path = await upload_photo(cover, f'categories/{category.id}')

        if cover_path:
            category.cover = cover_path
        else:
            errors__messages["detail"].append(("cover", "Неверный формат или размер файла!"))

    if len(errors__messages["detail"]) > 0:
        errors__messages["status"] = 'error'
        return JSONResponse(errors__messages)

    try:
        await db.commit()
        await set_flash(request=request, messages=[f"Категория «{title}» создана!"], category="success")

        if to_notify:
            from app.celery.tasks.materials_messages_notifications import create_notification_and_send_message
            create_notification_and_send_message.delay(
                header='Новая категория',
                title=category.title,
                link=f"{request.base_url}profile/{category.slug}"
            )

        return JSONResponse(
            {
                "status": "ok"
            }
        )
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        return JSONResponse(
            {
                "status": "error",
                "detail": [
                    ("error", f"Ошибка создания категории. {e}")
                ]
            }
        )


@categories.patch(
    path="/",
    summary="Редактирование категории"
)
async def category_edit(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        category: Category = Depends(get_category_by_id),
        title: Optional[str] = Form(None),
        description: Optional[str] = Form(None),
        order: Optional[str] = Form(None),
        csrf_token: Optional[str] = Form(None),
        is_active: bool | None = Form(None),
        cover: UploadFile | None = File(None),
        delete_cover: bool | None = Form(None),
        to_notify: bool | None = Form(None),
) -> JSONResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return JSONResponse({"status": "ok"})

    session_token = request.session.get("csrf_token")

    try:
        CsrfTokenDomain.validate(csrf_token, session_token)
    except TokenInvalid as e:
        log_error(request, e)
        return JSONResponse(
            {
                "status": "error",
                "detail": [
                    ("token", "CSRF Token не валидный. Обновите страницу.")
                ]
            }
        )

    errors__messages = {"detail": []}

    if not title or title.strip() == '':
        errors__messages["detail"].append(("title", "Поле заголовок обязательно к заполнению"))

    if not order or order.strip() == '':
        errors__messages["detail"].append(("order", "Порядковый номер не может быть пустым"))
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                errors__messages["detail"].append(("order", "Значение не может быть ниже нуля"))
        except ValueError as e:
            log_error(request, e)
            errors__messages["detail"].append(("order", "Значение поля должно быть цифрой"))

    stmt = select(Category).where(Category.title == title).where(Category.id != category.id)
    existing_category = (await db.execute(stmt)).scalar_one_or_none()

    if existing_category:
        errors__messages["detail"].append(("title", "Категория с таким заголовком уже существует!"))

    if len(errors__messages["detail"]) > 0:
        errors__messages["status"] = 'error'
        return JSONResponse(errors__messages)

    category_domain = CategoryDomain(orm_category=category)
    category_domain.set_title(str(title))
    category_domain.set_description(description if description else "")
    category_domain.set_order(int(order))
    category_domain.activate_category(bool(is_active))

    if cover and cover.filename:

        cover_path = await upload_photo(cover, f'categories/{category.id}')

        if cover_path:
            if category.cover:
                old_cover = os.path.join(UPLOAD_FOLDER, category.cover)
                if os.path.exists(old_cover):
                    os.remove(old_cover)
            category_domain.set_cover(str(cover_path))
        else:
            errors__messages["detail"].append(("cover", "Неверный формат или размер файла!"))

    if delete_cover:
        if category.cover:
            cover_path = os.path.join(UPLOAD_FOLDER, category.cover)
            if os.path.exists(cover_path):
                os.remove(cover_path)

            category_domain.set_cover(str(''))

    if len(errors__messages["detail"]) > 0:
        errors__messages["status"] = 'error'
        return JSONResponse(errors__messages)

    db.add(category)

    try:
        await db.commit()
        await set_flash(request=request, messages=[f"Категория «{category.title}» обновлена!"], category="success")

        if to_notify:
            from app.celery.tasks.materials_messages_notifications import create_notification_and_send_message
            create_notification_and_send_message.delay(
                header='Изменения в категории',
                title=category.title,
                link=f"{request.base_url}profile/{category.slug}"
            )

        return JSONResponse(
            {
                "status": "ok"
            }
        )
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        return JSONResponse(
            {
                "status": "error",
                "detail": [
                    ("error", f"Ошибка редактирования категории. {e}")
                ]
            }
        )


@categories.delete(
    path="/",
    summary="Удаление категории"
)
async def category_delete(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        category_id: Optional[str] = Form(None),
        category: Category = Depends(get_category_by_id),
        csrf_token: Optional[str] = Form(None),
) -> JSONResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return JSONResponse({"status": "ok"})

    session_token = request.session.get("csrf_token")

    try:
        CsrfTokenDomain.validate(csrf_token, session_token)
    except TokenInvalid as e:
        log_error(request, e)
        return JSONResponse(
            {
                "status": "error",
                "detail": "CSRF Token не валидный. Обновите страницу."
            }
        )

    if not category_id:
        return JSONResponse(
            {
                "status": "error",
                "detail": "ID пустой"
            }
        )

    if category is None:
        return JSONResponse(
            {
                "status": "error",
                "detail": "Категория не найдена!"
            }
        )

    if category.videos:
        return JSONResponse(
            {
                "status": "error",
                "detail": "Нельзя удалить категорию, в которой есть видео!"
            }
        )

    try:
        await db.delete(category)
        await db.commit()
        await set_flash(request=request, messages=[f"Категория «{category.title}» удалена!"], category="success")
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(request=request, messages=[f"Возникла ошибка при удалении категории!"], category="warning")

    return JSONResponse(
        {
            "status": "ok",
        }
    )
