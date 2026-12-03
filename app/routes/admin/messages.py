from math import ceil

from app.database import get_async_db
from app.models import Role, User, Message, Video
from app.schemas.user_schema import UserBase
from app.schemas.video_schema import VideoBase
from app.template_config import templates
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen
from app.utils.get_current_user import require_roles
from app.settings import settings

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy import  select, or_, exists, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, contains_eager

from app.utils.logger_utils import log_error

messages = APIRouter(
    include_in_schema=True,
    prefix="/admin/messages",
    tags=["Сообщения"]
)


@messages.get(
    path="/",
    response_class=HTMLResponse,
    summary="Сообщения"
)
async def get_messages(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(["admin"])),
        page: int = Query(1, ge=1),
        query: str | None = Query(None, description="Поиск по имени"),
        query_text=None,
        search_result=False,
        status: str | None = Query(None, description='Фильтрация по статусу сообщений')
) -> HTMLResponse:
    """
    Сообщения
    """

    page_size = 24

    stmt = (
        select(User)
        .join(User.role)
        .where(Role.name != "admin")
        .where(User.sent_messages.any())
    )

    if query:
        query = query.strip()
        stmt = stmt.where(User.name.ilike(f"{query}%"))
        query_text = f'по запросу «{query}»'
        search_result = True

    if status and status != 'all':

        if status == 'is_new':
            stmt = stmt.where(
                exists().where(
                    and_(
                        Message.sender_id == User.id,
                        Message.is_new == True
                    )
                )
            )
        elif status == 'is_read':
            stmt = stmt.where(
                ~exists().where(
                    and_(
                        Message.sender_id == User.id,
                        Message.is_new == True
                    )
                )
            )

    total_users = len((await db.execute(stmt)).scalars().all())

    stmt = stmt.options(contains_eager(User.role)).offset((page - 1) * page_size).limit(page_size)

    users = (await db.execute(stmt)).scalars().all()

    total_pages = ceil(total_users / page_size)

    messages_list_stmt = select(Message)
    messages_list = (await db.execute(messages_list_stmt)).scalars().all()

    # Высчитываем кол-во сообщений от конкретного пользователя
    for user in users:
        user.count_messages = len([message for message in messages_list if message.sender_id == user.id])
        user.messages = [message for message in messages_list if message.sender_id == user.id]

    # Проверяем, есть ли новые сообщения у пользователя
    for user in users:
        user.new_message = any(message.is_new for message in user.messages)

    return templates.TemplateResponse(
        "admin/messages/index.html",
        {
            "request": request,
            "users": users,
            "total_pages": total_pages,
            "page": page,
            "query": query,
            "query_text": query_text,
            "search_result": search_result,
            "status": status,
        }
    )


@messages.get(
    path="/{user}",
    response_class=HTMLResponse,
    summary='Страница с видео с сообщениями'
)
async def get_user_messages(
        request: Request,
        user: str,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(["admin"])),
) -> HTMLResponse or RedirectResponse:
    """
    Страница с видео с сообщениями
    """

    if not user or user.strip() == '':
        await set_flash(request=request, messages=['ID пользователя не передано в запрос!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    stmt = select(User).where(User.id == int(user))
    user = (await db.execute(stmt)).scalar_one_or_none()

    if not user:
        await set_flash(request=request, messages=['Такой пользователь не найден!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    stmt = (
        select(Video)
        .where(Video.messages.any(Message.sender_id == user.id))
        .options(
            selectinload(
                Video.messages.and_(Message.sender_id == user.id)
            )
        )
    )
    videos = (await db.execute(stmt)).scalars().all()

    for video in videos:
        video.has_new = any(message.is_new for message in video.messages)

    return templates.TemplateResponse(
        "admin/messages/messages.html",
        {
            "request": request,
            "user": user,
            "videos": videos
        }
    )


@messages.get(
    path="/{user}/{video}",
    response_class=HTMLResponse,
    summary='Страница с видео с сообщениями'
)
async def get_user_message(
        request: Request,
        user: str,
        video: str,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(["admin"])),
        csrf_token: str = Depends(csrf_token_gen),
) -> HTMLResponse or RedirectResponse:
    """
    Страница с видео с сообщениями
    """

    if not user or user.strip() == '':
        await set_flash(request=request, messages=['ID пользователя не передано в запрос!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    stmt = select(User).where(User.id == int(user))
    user = (await db.execute(stmt)).scalar_one_or_none()

    if not user:
        await set_flash(request=request, messages=['Такой пользователь не найден!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    if not video or video.strip() == '':
        await set_flash(request=request, messages=['ID видео не передано в запрос!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    stmt = select(Video).where(Video.id == int(video)).options(selectinload(Video.category))
    video = (await db.execute(stmt)).scalar_one_or_none()

    stmt = (
        select(Message)
        .where(
            Message.video_id == video.id,
            or_(
                Message.recipient_id == user.id,
                Message.sender_id == user.id,
            )
        )
        .order_by(Message.created_at)
    )
    messages = (await db.execute(stmt)).scalars().all()

    if not video:
        await set_flash(request=request, messages=['Такое видео не найдено!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    try:
        if not settings.DEMO:
            for message in messages:
                if message.sender_id == user.id:
                    message.is_new = False

            await db.commit()
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        await set_flash(request=request, messages=['Возникла ошибка при обновлении статуса сообщений!'], category='warning')
        return RedirectResponse(url="/admin/messages/", status_code=303)

    return templates.TemplateResponse(
        "admin/messages/chat.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "user": UserBase.model_validate(user),
            "video": VideoBase.model_validate(video),
            "messages": messages,
        }
    )
