import os.path
import shutil
from typing import Optional

import os
import mimetypes

from starlette.responses import RedirectResponse, FileResponse, HTMLResponse

from app.database import get_async_db
from app.domain.video.model import VideoDomain
from app.models import Category, Video, User
from app.schemas.video_schema import CreateVideo, VideoBase
from app.services.video import get_video_duration
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen, csrf_token_check
from app.utils.get_current_user import require_roles, get_user
from app.settings import UPLOAD_FOLDER, settings
from app.template_config import templates

from fastapi import APIRouter, Depends, Form, Request, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.get_video import get_video
from app.utils.logger_utils import log_error
from app.utils.upload import upload_photo, upload_file, upload_video, VIDEO_STORAGE_FOLDER

videos = APIRouter(
    include_in_schema=True,
    prefix="/admin/materials/videos",
    tags=["Видео-записи в панели администрирования"]
)


@videos.get(
    path="/",
    summary="Все уроки",
    name='videos'
)
async def get_videos(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "admin/videos/index.html",
        {
            "request": request,
        },
    )


@videos.get(
    path="/create-video",
    summary='Создание нового видео'
)
async def add_video(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:

    stmt = select(Category).where(Category.is_active == True).order_by(Category.order)
    result = await db.execute(stmt)
    categories = result.scalars().all()

    return templates.TemplateResponse(
        "admin/videos/create.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "categories": categories,
        },
    )


@videos.post(
    path="/create-video",
    summary="Создание нового видео"
)
async def category_add(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        require_role: None = Depends(require_roles(['admin'])),
        _: None = Depends(csrf_token_check),
        title: Optional[str] = Form(None),
        category_id: str = Form(None),
        text: Optional[str] = Form(None),
        order: Optional[str] = Form(None),
        is_active: bool | None = Form(None),
        cover: UploadFile | None = File(None),
        file: UploadFile | None = File(None),
        to_notify: bool | None = Form(None),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/materials/create-video", status_code=303)

    request.session['form_data'] = {
        "values": {
            "title": title,
            "category_id": category_id,
            "text": text,
            "order": order,
            "is_active": is_active,
        },
        "errors": {}
    }

    if not title or title.strip() == '':
        data = {
            "message": 'Поле заголовок обязательно к заполнению',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    existing_video = (await db.execute(select(Video).where(Video.title == title))).scalar_one_or_none()

    if existing_video:
        data = {
            "message": 'Видео с таким заголовком уже существует',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    if not category_id or category_id.strip() == '':
        data = {
            "message": 'Необходимо выбрать категорию',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['category'] = data
    else:
        try:
            category_id = int(category_id)
            existing_category = (await db.execute(select(Category).where(Category.id == category_id))).scalar_one_or_none()
            if not existing_category:
                data = {
                    "message": 'Такой категории не существует',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['category'] = data
        except ValueError as e:
            log_error(request, e)
            data = {
                "message": 'ID категории имеет неверный формат',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['category'] = data

    if not order or order.strip() == '':
        data = {
            "message": 'Порядковый номер не может быть пустым',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['order'] = data
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                data = {
                    "message": 'Значение не может быть ниже нуля',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['order'] = data
        except ValueError as e:
            log_error(request, e)
            data = {
                "message": 'Значение поля должно быть цифрой',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['order'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url="/admin/materials/create-video", status_code=303)

    new_video = CreateVideo(
        title=title,
        cover='',
        category_id=category_id,
        text=text,
        order=int(order) if order else 0,
        is_active=is_active if is_active else False,
    )

    category = await db.scalar(select(Category.id).where(Category.id == category_id))

    video_obj = Video(
        title=new_video.title,
        cover=new_video.cover,
        category_id=category,
        text=new_video.text or '',
        order=new_video.order,
        is_active=new_video.is_active,
    )

    db.add(video_obj)
    await db.flush()

    if cover and cover.filename:
        cover_path = await upload_photo(cover, f'videos/{video_obj.id}')

        if cover_path:
            video_obj.cover = cover_path
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['cover'] = data

    if file and file.filename:
        file_path = await upload_file(file, f'{video_obj.id}')

        if file_path:
            video_obj.file = file_path
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['file'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url="/admin/materials/create-video", status_code=303)

    try:
        await db.commit()
        await set_flash(request=request, messages=[f"Видео «{title}» создано! Можно грузить видео-файл"], category="success")

        if to_notify:
            from app.celery.tasks.materials_messages_notifications import create_notification_and_send_message
            create_notification_and_send_message.delay(
                header='Новое видео',
                title=video_obj.title,
                link=f"{request.base_url}profile/{video_obj.category.slug}/{video_obj.slug}"
            )

        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(request=request, messages=['Возникла ошибка при создании видео'], category="warning")
        return RedirectResponse(url="/admin/materials/create-video", status_code=303)


@videos.get(
    path="/update-video/{video_id}",
    summary='Редактирование видео'
)
async def update_video(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen),
        video_obj: Video = Depends(get_video)
) -> HTMLResponse:

    stmt = select(Category).where(Category.is_active == True).order_by(Category.order)
    result = await db.execute(stmt)
    categories = result.scalars().all()

    return templates.TemplateResponse(
        "admin/videos/update.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "categories": categories,
            "video": VideoBase.model_validate(video_obj),
        },
    )


@videos.post(
    path="/update-video/{video_id}",
    summary="Редактирование видео"
)
async def video_edit(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        require_role: None = Depends(require_roles(['admin'])),
        _: None = Depends(csrf_token_check),
        video_obj: Video = Depends(get_video),
        title: Optional[str] = Form(None),
        category_id: str = Form(None),
        text: Optional[str] = Form(None),
        order: Optional[str] = Form(None),
        is_active: bool | None = Form(None),
        cover: UploadFile | None = File(None),
        file: UploadFile | None = File(None),
        to_notify: bool | None = Form(None),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)

    request.session['form_data'] = {
        "values": {
            "title": title,
            "category_id": category_id,
            "text": text,
            "order": order,
            "is_active": is_active,
        },
        "errors": {}
    }

    if not title or title.strip() == '':
        data = {
            "message": 'Поле заголовок обязательно к заполнению',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    existing_video = (await db.execute(select(Video).where(Video.title == title).where(Video.id != video_obj.id))).scalar_one_or_none()

    if existing_video:
        data = {
            "message": 'Видео с таким заголовком уже существует',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    if not category_id or category_id.strip() == '':
        data = {
            "message": 'Необходимо выбрать категорию',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['category'] = data
    else:
        try:
            category_id = int(category_id)
            existing_category = (
                await db.execute(select(Category).where(Category.id == category_id))).scalar_one_or_none()
            if not existing_category:
                data = {
                    "message": 'Такой категории не существует',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['category'] = data
        except ValueError:
            data = {
                "message": 'ID категории имеет неверный формат',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['category'] = data

    if not order or order.strip() == '':
        data = {
            "message": 'Порядковый номер не может быть пустым',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['order'] = data
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                data = {
                    "message": 'Значение не может быть ниже нуля',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['order'] = data
        except ValueError as e:
            log_error(request, e)
            data = {
                "message": 'Значение поля должно быть цифрой',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['order'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)

    stmt = select(Category).where(Category.id == category_id)
    category = (await db.execute(stmt)).scalar_one_or_none()

    video_domain = VideoDomain(orm_video=video_obj)
    video_domain.set_title(str(title))
    video_domain.set_category(category)
    video_domain.set_text(text if text else "")
    video_domain.set_order(int(order))
    video_domain.activate_video(bool(is_active))

    if cover and cover.filename:

        cover_path = await upload_photo(cover, f'videos/{video_obj.id}')

        if cover_path:
            if video_obj.cover:
                old_cover = os.path.join(UPLOAD_FOLDER, video_obj.cover.lstrip("/\\"))
                if os.path.exists(old_cover):
                    os.remove(old_cover)
            video_domain.set_cover(str(cover_path))
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['cover'] = data

    if file and file.filename:

        file_path = await upload_file(file, f'{video_obj.id}')

        if file_path:
            if video_obj.file:
                old_file = os.path.join(VIDEO_STORAGE_FOLDER, video_obj.file.lstrip("/\\"))
                if os.path.exists(old_file):
                    os.remove(old_file)
            video_domain.set_file(str(file_path))
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['file'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)

    db.add(video_obj)

    try:
        await db.commit()
        await set_flash(request=request, messages=[f"Видео «{video_obj.title}» сохранено!"], category="success")

        if to_notify:
            from app.celery.tasks.materials_messages_notifications import create_notification_and_send_message
            create_notification_and_send_message.delay(
                header='Изменение урока',
                title=video_obj.title,
                link=f"{request.base_url}profile/{video_obj.category.slug}/{video_obj.slug}"
            )

        return RedirectResponse(url="/admin/materials/", status_code=303)
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(request=request, messages=[f'Ошибка редактирования видео. {e}'], category="warning")
        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)


@videos.post(
    path="/upload-video/{video_id}",
    summary="Загрузка видео файла"
)
async def upload_video_file(
    request: Request,
    db: AsyncSession = Depends(get_async_db),
    require_role: None = Depends(require_roles(['admin'])),
    _: None = Depends(csrf_token_check),
    video_obj: Video = Depends(get_video),
    video: UploadFile | None = File(None),
) -> JSONResponse:

    if settings.DEMO:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "В DEMO режиме нельзя вносить изменения!"
            }
        )

    if not video or not video.filename:

        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "message": "Файл не выбран"
            }
        )

    video_path = await upload_video(video, f'{video_obj.id}')

    full_video_path = os.path.join(
        VIDEO_STORAGE_FOLDER,
        video_path
    )

    if not video_path:

        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "message": "Неверный формат или размер файла"
            }
        )

    """
    Удаляем старое видео
    """

    if video_obj.video:

        old_video = os.path.join(
            VIDEO_STORAGE_FOLDER,
            video_obj.video.lstrip("/\\")
        )

        if os.path.exists(old_video):
            os.remove(old_video)

    """
    Сохраняем новое видео
    """

    duration = await get_video_duration(str(full_video_path))

    video_domain = VideoDomain(orm_video=video_obj)
    video_domain.set_video(str(video_path))
    video_domain.set_duration(duration if duration else 0)

    db.add(video_obj)

    try:

        await db.commit()

        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "video": video_path
            }
        )

    except Exception as e:

        await db.rollback()

        log_error(request, e)

        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "message": str(e)
            }
        )


@videos.delete(
    path="/delete-video-file/{video_id}",
    summary="Удаление видео файла"
)
async def delete_video_file(
    request: Request,
    db: AsyncSession = Depends(get_async_db),
    require_role: None = Depends(require_roles(['admin'])),
    _: None = Depends(csrf_token_check),
    video_obj: Video = Depends(get_video),
) -> JSONResponse:

    if settings.DEMO:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "В DEMO режиме нельзя вносить изменения!"
            }
        )

    if not video_obj.video:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "Видео не обнаружено"
            }
        )

    try:
        video_file = os.path.join(
            VIDEO_STORAGE_FOLDER,
            video_obj.video.lstrip("/\\")
        )

        if os.path.exists(video_file):
            os.remove(video_file)

        video_domain = VideoDomain(orm_video=video_obj)
        video_domain.set_video(str(''))

        db.add(video_obj)
        await db.commit()

        await set_flash(request=request, messages=['Видео-файл успешно удален!'], category="success")

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
            }
        )

    except Exception as e:
        await db.rollback()
        log_error(request, e)
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": str(e)
            }
        )


@videos.delete(
    path="/delete-video-cover/{video_id}",
    summary="Удаление обложки видео"
)
async def delete_video_cover(
    request: Request,
    db: AsyncSession = Depends(get_async_db),
    require_role: None = Depends(require_roles(['admin'])),
    _: None = Depends(csrf_token_check),
    video_obj: Video = Depends(get_video),
) -> JSONResponse:

    if settings.DEMO:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "В DEMO режиме нельзя вносить изменения!"
            }
        )

    if not video_obj.cover:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "Обложки у видео нет!"
            }
        )

    try:
        cover = os.path.join(
            UPLOAD_FOLDER,
            video_obj.cover.lstrip("/\\")
        )

        if os.path.exists(cover):
            os.remove(cover)

        video_domain = VideoDomain(orm_video=video_obj)
        video_domain.set_cover(str(''))

        db.add(video_obj)
        await db.commit()

        await set_flash(request=request, messages=['Обложка видео успешно удалена!'], category="success")

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
            }
        )

    except Exception as e:
        await db.rollback()
        log_error(request, e)
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": str(e)
            }
        )


@videos.delete(
    path="/delete-file-from-video/{video_id}",
    summary="Удаление файла-приложения видео"
)
async def delete_file_from_video(
    request: Request,
    db: AsyncSession = Depends(get_async_db),
    require_role: None = Depends(require_roles(['admin'])),
    _: None = Depends(csrf_token_check),
    video_obj: Video = Depends(get_video),
) -> JSONResponse:

    if settings.DEMO:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "В DEMO режиме нельзя вносить изменения!"
            }
        )

    if not video_obj.file:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "Файла-приложения у видео нет!"
            }
        )

    try:
        file = os.path.join(
            VIDEO_STORAGE_FOLDER,
            video_obj.file.lstrip("/\\")
        )

        if os.path.exists(file):
            os.remove(file)

        video_domain = VideoDomain(orm_video=video_obj)
        video_domain.set_file(str(''))

        db.add(video_obj)
        await db.commit()

        await set_flash(request=request, messages=['Файл-приложение видео успешно удален!'], category="success")

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
            }
        )

    except Exception as e:
        await db.rollback()
        log_error(request, e)
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": str(e)
            }
        )


@videos.post(
    path="/delete-video/{video_id}",
    summary="Удаление видео-записи"
)
async def video_delete(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        require_role: None = Depends(require_roles(['admin'])),
        _: None = Depends(csrf_token_check),
        video_obj: Video = Depends(get_video),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/materials/update-video/{video_obj.id}", status_code=303)

    try:
        video_folder = os.path.join(
            VIDEO_STORAGE_FOLDER,
            str(video_obj.id)
        )

        if os.path.exists(video_folder):
            shutil.rmtree(video_folder)

        video_folder_cover = os.path.join(
            UPLOAD_FOLDER,
            'videos',
            str(video_obj.id)
        )

        if os.path.exists(video_folder_cover):
            shutil.rmtree(video_folder_cover)

        await db.delete(video_obj)
        await db.commit()

        await set_flash(request=request, messages=[f"Видео «{video_obj.title}» удалено!"], category="success")
        return RedirectResponse(url="/admin/materials/", status_code=303)
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(request=request, messages=[f"Возникла ошибка при удалении «{video_obj.title}»!"], category="warning")
        return RedirectResponse(url="/admin/materials/", status_code=303)


CHUNK_SIZE = 1024 * 1024  # 1MB


@videos.get(
    path='/video-stream/{video_id}',
    name='video_stream',
    summary='Стримминг видео'
)
async def video_stream(
    request: Request,
    video_obj: Video = Depends(get_video),
    user: User = Depends(get_user)
) -> StreamingResponse:

    if not video_obj:
        raise HTTPException(status_code=404)

    file_path = os.path.join(
        VIDEO_STORAGE_FOLDER,
        video_obj.video.lstrip('/\\')
    )

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404)

    file_size = os.path.getsize(file_path)

    range_header = request.headers.get('range')

    start = 0
    end = file_size - 1

    if range_header:

        bytes_range = range_header.replace('bytes=', '')

        start_str, end_str = bytes_range.split('-')

        start = int(start_str)

        if end_str:
            end = int(end_str)

    content_length = end - start + 1

    async def iterfile():

        with open(file_path, 'rb') as file:

            file.seek(start)

            remaining = content_length

            while remaining > 0:

                chunk_size = min(CHUNK_SIZE, remaining)

                data = file.read(chunk_size)

                if not data:
                    break

                remaining -= len(data)

                yield data

    headers = {
        'Accept-Ranges': 'bytes',
        'Content-Length': str(content_length),
        'Content-Range': f'bytes {start}-{end}/{file_size}',
    }

    return StreamingResponse(
        iterfile(),
        status_code=206 if range_header else 200,
        media_type=mimetypes.guess_type(file_path)[0],
        headers=headers
    )


@videos.get(
    path='/storage/{video_id}',
    name='video_file',
    summary='Получить файл'
)
async def get_file_from_storage(
    video_obj: Video = Depends(get_video),
    user: User = Depends(get_user)
) -> FileResponse:

    if not video_obj:
        raise HTTPException(status_code=404)

    file_path = os.path.join(
        VIDEO_STORAGE_FOLDER,
        video_obj.file.lstrip('/\\')
    )

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404)

    return FileResponse(file_path)
