import os

from datetime import datetime
from fastapi import APIRouter, Request, Depends, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import select, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.responses import RedirectResponse, FileResponse

from app.database import get_async_db
from app.domain.notification.model import NotificationDomain
from app.domain.user.model import UserDomain
from app.logs.logger_config import logger
from app.redis import redis_client
from app.schemas.category_schema import CategoryBase
from app.schemas.message_schema import CreateMessage
from app.schemas.notification_schema import NotificationBase, NotificationCreate
from app.schemas.page_schema import PageBase
from app.schemas.payment_schema import PaymentCreate
from app.schemas.question_schema import QuestionBase
from app.schemas.video_schema import VideoBase
from app.settings import UPLOAD_FOLDER, settings
from app.template_config import templates
from app.utils.get_category import get_category
from app.utils.get_email_confirm_token import get_email_confirm_token
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen, password_token_generate
from app.utils.generate_tokens import csrf_token_check
from app.utils.get_current_user import get_user, get_user_or_quest
from app.schemas.user_schema import UserBase, UserWithRole

from app.models import (
    EmailConfirmToken,
    User,
    Category,
    Video,
    Message,
    Role,
    Page,
    Question,
    Payment as Pay,
    Notification
)
from app.utils.get_message import get_message
from app.utils.get_video import get_video_by_slug
from app.utils.logger_utils import log_error
from app.utils.send_messages import (
    email_confirm_message,
    reset_password_message,
    delete_account_success_message_admin,
    delete_account_success_message_user,
    new_message_to_email
)
from app.utils.upload import upload_photo, upload_message_file, MESSAGES_STORAGE_FOLDER

profile = APIRouter(include_in_schema=True, prefix="/profile", tags=["Профиль"])


@profile.get(
    path="/",
    response_class=HTMLResponse,
    summary="Стартовая страница профиля"
)
async def get_profile(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db)
) -> HTMLResponse:
    """
    Стартовая страница профиля
    """

    stmt = select(Category).options(selectinload(Category.videos.and_(Video.is_active))).where(
        Category.is_active).order_by(Category.order)
    categories = (await db.execute(stmt)).scalars().all()
    categories_schema = [CategoryBase.model_validate(category) for category in categories]

    return templates.TemplateResponse(
        "profile/home.html",
        {
            "request": request,
            "user": UserBase.model_validate(user),
            "categories": categories_schema
        }
    )


@profile.get(
    path="/email-confirm-done",
    response_class=RedirectResponse,
    summary="Подтверждение почты",
)
async def email_confirm_done(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        token: str = Depends(get_email_confirm_token),
) -> RedirectResponse:
    """
    Подтверждение почты
    """

    if user.is_verified:
        await set_flash(
            request=request,
            messages=["Ваша почта уже подтверждена!"],
            category="warning",
        )
        return RedirectResponse(url="/profile", status_code=303)

    stmt = select(User).where(User.id == token.user_id)
    exists_user = (await db.execute(stmt)).scalar_one_or_none()

    if not exists_user:
        await set_flash(
            request=request, messages=["Пользователь не найден!"], category="warning"
        )
        return RedirectResponse(url="/profile/edit", status_code=303)

    try:
        UserDomain(exists_user).verified_user(True)
        UserDomain(exists_user).set_updated_at()
        db.add(exists_user)

        await db.delete(token)
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(e)

    await set_flash(request=request, messages=["Вы успешно подтвердили E-mail!"], category="success")

    return RedirectResponse(url="/profile/edit", status_code=303)


@profile.get(
    path="/edit",
    response_class=HTMLResponse,
    summary="Редактирование профиля"
)
async def edit_profile(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_gen),
) -> HTMLResponse:
    """
    Редактирование профиля
    """

    return templates.TemplateResponse(
        "profile/edit-profile.html",
        {
            "request": request,
            "user": UserWithRole.model_validate(user),
            "csrf_token": csrf_token,
        },
    )


@profile.post(
    path="/edit",
    summary="Сохранение данных пользователя с формы",
    response_class=RedirectResponse,
)
async def edit_profile_save(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(csrf_token_check),
        action: str = Form(default=None, description="Тип формы"),
        name: str = Form(default=None, description="Имя"),
        surname: str = Form(default=None, description="Фамилия"),
        patronymic: str = Form(default=None, description="Отчество"),
        female: str = Form(default=None, description="Пол"),
        date_of_birth: str = Form(default=None, description="Дата рождения"),
        phone: str = Form(default=None, description="Телефон"),
        country: str = Form(default=None, description="Страна"),
        city: str = Form(default=None, description="Город"),
        district: str = Form(default=None, description="Улица"),
        house: str = Form(default=None, description="Дом"),
        apartment: str = Form(default=None, description="Квартира"),
        email: str = Form(default=None, description="E-mail"),
        photo: UploadFile | None = File(default=None, description="Фотография"),
        notifications_to_email: bool | None = Form(default=None, description="Получать уведомления на почту?"),
        current_password: str = Form(default=None, description="Текущий пароль"),
        new_password: str = Form(default=None, description="Новый пароль"),
        new_password_2: str = Form(default=None, description="Повтор нового пароля"),
) -> RedirectResponse:
    """
    Сохранение данных пользователя с формы
    """

    if settings.DEMO:
        await set_flash(request=request, messages=['Изменить профиль в DEMO режиме нельзя!'], category="warning")
        return RedirectResponse(url="/profile/edit", status_code=303)

    if action == "verify_email":
        token_obj = EmailConfirmToken.generate(user.id)
        db.add(token_obj)
        try:
            await email_confirm_message(request=request, user=user, token_obj=token_obj)
            UserDomain(user).set_updated_at()
            await db.commit()
        except Exception as e:
            await db.rollback()
            log_error(request, e)
            await set_flash(
                request=request,
                messages=["При подтверждении E-mail возникла ошибка. Попробуйте позже"],
                category="warning",
            )
            return RedirectResponse(url="/profile/edit", status_code=303)

        await set_flash(
            request=request,
            messages=["Ссылка для подтверждения E-mail была отправлена на почту"],
            category="success",
        )

        UserDomain(user).set_updated_at()

    if action == "reset_password":
        token_obj = await password_token_generate(user)
        db.add(token_obj)

        try:
            await reset_password_message(request=request, user=user, token_obj=token_obj)
            UserDomain(user).set_updated_at()
            await db.commit()
        except Exception as e:
            await db.rollback()
            log_error(request, e)
            await set_flash(
                request=request,
                messages=["При сбрасывании пароля возникла ошибка"],
                category="warning",
            )
            return RedirectResponse(url="/profile/edit", status_code=303)
        await set_flash(
            request=request,
            messages=["Ссылка для восстановления пароля была отправлена на почту"],
            category="success",
        )

    if action == "save":
        messages = []

        if not email:
            messages.append("E-mail обязателен к заполнению!")

        if email and "@" not in email:
            messages.append("E-mail имеет некорректный формат")

        stmt = select(User).where(User.email == email).where(User.id != user.id)
        existing_user = (await db.execute(stmt)).scalars().first()

        if existing_user:
            messages.append("Пользователь с таким E-mail уже существует!")

        user.biography.name = name
        user.biography.surname = surname
        user.biography.patronymic = patronymic
        user.biography.female = female
        if date_of_birth:
            user.biography.date_of_birth = datetime.strptime(date_of_birth, "%Y-%m-%d").date()
        user.biography.phone = phone
        user.biography.country = country
        user.biography.city = city
        user.biography.district = district
        user.biography.house = house
        user.biography.apartment = apartment

        # Если у пользователя подтвержден email, не даем ему право менять его
        if user.is_verified:
            email = user.email

        UserDomain(user).set_email(email)
        UserDomain(user).set_notifications_to_email(bool(notifications_to_email))

        if new_password:
            try:
                UserDomain(user).change_password(current_password, new_password, new_password_2)
            except Exception as e:
                log_error(request, e)
                await set_flash(
                    request=request,
                    messages=[f'{e}'],
                    category="warning"
                )
                return RedirectResponse("/profile/edit", status_code=303)

        if photo and photo.filename:
            photo_path = await upload_photo(photo, f"users/{user.id}")

            if photo_path:
                if user.biography.photo:
                    old_path = os.path.join(UPLOAD_FOLDER, user.biography.photo)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                user.biography.photo = photo_path
            else:
                messages.append('Недопустимый формат или размер файла')

        if messages:
            await set_flash(request=request, messages=messages, category="warning")
            return RedirectResponse(url="/profile/edit", status_code=303)

        try:
            UserDomain(user).set_updated_at()
            await db.commit()
            await db.refresh(user)
        except Exception as e:
            await db.rollback()
            await set_flash(request=request, messages=[f"{e}"], category="warning")
            log_error(request, e)
            return RedirectResponse(url="/profile/edit", status_code=303)

        await set_flash(
            request=request, messages=["Данные успешно сохранены!"], category="success"
        )

        UserDomain(user).set_updated_at()

    if action == "delete_photo":
        if user.biography.photo:
            photo_path = os.path.join(UPLOAD_FOLDER, user.biography.photo)

            if os.path.exists(photo_path):
                if os.path.isfile(photo_path):
                    os.remove(photo_path)

            user.biography.photo = ''

            UserDomain(user).set_updated_at()

            await db.commit()
            await db.refresh(user)

        await set_flash(
            request=request, messages=["Фотография профиля удалена!"], category="success"
        )

    return RedirectResponse(url="/profile/edit", status_code=303)


@profile.get(
    path="/notifications",
    response_class=HTMLResponse,
    summary="Уведомления"
)
async def notifications_page(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_gen),
) -> HTMLResponse:
    """
    Уведомления
    """

    stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc())
    notifications = (await db.execute(stmt)).scalars().all()
    notifications_schema = [NotificationBase.model_validate(notification) for notification in notifications]

    return templates.TemplateResponse(
        "profile/notifications.html",
        {
            "request": request,
            "user": UserBase.model_validate(user),
            "notifications": notifications_schema,
            "csrf_token": csrf_token
        },
    )


@profile.post(
    path="/notifications",
    response_class=RedirectResponse,
    summary="Переход по ссылке от уведомления"
)
async def notifications_page_notification(
        request: Request,
        notification_id: str = Form(None),
        link: str = Form(None),
        action: str = Form(None),
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(csrf_token_check),
) -> RedirectResponse:
    """
    Переход по ссылке от уведомления
    """

    if action and action == "read__all":
        if settings.DEMO:
            return RedirectResponse(url='/profile/notifications', status_code=303)

        stmt = select(Notification).where(Notification.is_read == False).where(Notification.user_id == user.id)
        notifications = (await db.execute(stmt)).scalars().all()

        for notification in notifications:
            notification_domain = NotificationDomain(orm_notification=notification)
            notification_domain.set_is_red(bool(True))
            db.add(notification)
            try:
                await db.commit()
            except Exception as e:
                log_error(request, e)
                await db.rollback()

        return RedirectResponse(url='/profile/notifications', status_code=303)

    if not notification_id:
        await set_flash(request=request, messages=['Не передан ID уведомления в форму'], category="warning")
        return RedirectResponse(url='/profile/notifications', status_code=303)

    if notification_id and not notification_id.isdigit():
        await set_flash(request=request, messages=['Некорректный ID уведомления'], category="warning")
        return RedirectResponse(url='/profile/notifications', status_code=303)

    notification_id = int(notification_id)

    if not link:
        await set_flash(request=request, messages=['Не передана ссылка уведомления в форму'], category="warning")
        return RedirectResponse(url='/profile/notifications', status_code=303)

    if settings.DEMO:
        return RedirectResponse(url=link, status_code=303)

    stmt = select(Notification).where(Notification.id == notification_id)
    notification = (await db.execute(stmt)).scalar_one_or_none()

    if notification is None:
        await set_flash(request=request, messages=['Такого уведомления нет'], category="warning")
        return RedirectResponse(url='/profile/notifications', status_code=303)

    notification_domain = NotificationDomain(orm_notification=notification)
    notification_domain.set_is_red(bool(True))

    db.add(notification)

    try:
        await db.commit()
        return RedirectResponse(url=link, status_code=303)
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        await set_flash(request=request, messages=['Возникла ошибка смены статуса уведомления'], category="warning")
        return RedirectResponse(url='/profile/notifications', status_code=303)


@profile.get(
    path="/page",
    response_class=RedirectResponse,
    summary="Префикс для текстовых страниц (редирект)"
)
async def page() -> RedirectResponse:
    """
    Префикс для текстовых страниц (редирект)
    """

    return RedirectResponse(url="/profile", status_code=303)


@profile.get(
    path='/page/{slug}',
    response_class=HTMLResponse,
    summary='Текстовая страница'
)
async def get_page(
        request: Request,
        user: User = Depends(get_user_or_quest),
        slug: str = None,
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:
    page_obj = (await db.execute(select(Page).where(Page.slug == slug))).scalar_one_or_none()

    if page_obj is None:
        return templates.TemplateResponse(
            "errors/400.html",
            {"request": request},
            status_code=404
        )

    questions_schema = ''
    if page_obj.type == 'help':
        questions = (await db.execute(select(Question).order_by(Question.order, Question.id))).scalars().all()
        questions_schema = [QuestionBase.model_validate(question) for question in questions]

    return templates.TemplateResponse(
        "profile/page.html",
        {
            "request": request,
            "page": PageBase.model_validate(page_obj),
            "user": UserBase.model_validate(user) if user else None,
            "questions": questions_schema,
            "csrf_token": csrf_token
        }
    )


@profile.post(
    path='/send-message',
    summary='Отправка сообщения в видео',
    response_class=RedirectResponse,
)
async def send_message(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(csrf_token_check),
        message: str = Form(None),
        file: UploadFile = Form(None),
        video_id: str = Form(None),
        sender_id: str = Form(None),
        recipient_id: str = Form(None),
) -> RedirectResponse:
    """
    Создаем сообщение в видео
    """

    next_url = request.headers.get('Referer', '/')

    if settings.DEMO:
        await set_flash(request=request, messages=['Написать сообщение в DEMO режиме нельзя!'], category="warning")
        return RedirectResponse(url=next_url, status_code=303)

    request.session['form_data'] = {
        "values": {
            "message": message,
        },
        "errors": {}
    }

    if not message or message.strip() == '':
        data = {
            "message": 'Поле сообщение не может быть пустым',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['message'] = data

    if not video_id or video_id.strip() == '':
        await set_flash(
            request=request,
            messages=['Видео ID не передано в форму!'],
            category="warning",
        )
        return RedirectResponse(url=next_url, status_code=303)
    else:
        try:
            video_id = int(video_id)
            stmt = select(Video).where(Video.id == video_id)
            existing_video = (await db.execute(stmt)).scalar_one_or_none()
            if not existing_video:
                await set_flash(
                    request=request,
                    messages=['Видео с таким ID не существует!'],
                    category="warning",
                )
                return RedirectResponse(url=next_url, status_code=303)
        except ValueError as e:
            log_error(request, e)
            await set_flash(
                request=request,
                messages=['ID видео имеет неверный формат!'],
                category="warning",
            )
            return RedirectResponse(url=next_url, status_code=303)

    file_path = ''
    if file and file.filename:

        file_path = await upload_message_file(file, f'{user.id}')

        if file_path is None:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['file'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=next_url, status_code=303)

    new_message = CreateMessage(
        text=message,
        sender_id=int(sender_id),
        recipient_id=int(recipient_id),
        video_id=video_id,
        file=file_path,
    )

    message = Message(
        text=new_message.text,
        sender_id=new_message.sender_id,
        recipient_id=new_message.recipient_id,
        video_id=new_message.video_id,
        file=new_message.file if new_message.file else '',
    )

    db.add(message)

    try:
        stmt = select(User).options(selectinload(User.role),selectinload(User.biography)).where(User.role.has(Role.name == "admin"))
        admin: User | None = (await db.execute(stmt)).scalar_one_or_none()
        video: Video | None = (await db.execute(select(Video).where(Video.id == video_id))).scalar_one_or_none()
        category: Category | None = (await db.execute(select(Category).where(Category.id == video.category_id))).scalar_one_or_none()

        try:
            if int(recipient_id) == admin.id:
                if admin.notifications_to_email:
                    link = f'{request.base_url}admin/messages/{sender_id}/{video_id}'
                    await new_message_to_email(user=admin, link=link, message_type='message', db=db)
            else:
                stmt = select(User).where(User.id == int(recipient_id))
                recipient = (await db.execute(stmt)).scalar_one_or_none()
                if recipient.notifications_to_email:
                    link = f'{request.base_url}profile/{category.slug}/{video.slug}'
                    await new_message_to_email(user=recipient, link=link, message_type='message', db=db)
        except Exception as e:
            log_error(request, e)

        try:
            if int(recipient_id) != admin.id:
                new_notification_schema = NotificationCreate(
                    user_id=int(recipient_id),
                    type='message',
                    link=f'{request.base_url}profile/{category.slug}/{video.slug}',
                    title=existing_video.title
                )
                new_notification = Notification(
                    user_id=new_notification_schema.user_id,
                    type=new_notification_schema.type,
                    link=new_notification_schema.link,
                    title=new_notification_schema.title
                )
                db.add(new_notification)
        except Exception as e:
            log_error(request, e)

        await db.commit()

    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Возникла ошибка при отправке сообщения!'],
            category="warning",
        )
        return RedirectResponse(url=next_url, status_code=303)

    await set_flash(
        request=request,
        messages=['Ваше сообщение успешно отправлено!'],
        category="success",
    )
    request.session.pop('form_data')
    return RedirectResponse(url=next_url, status_code=303)


@profile.get(
    path='/storage/{message_id}',
    name='message_file',
    summary='Получить файл-приложение к сообщению',
    response_class=FileResponse,
)
async def get_file_from_storage(
        message: Message = Depends(get_message)
) -> FileResponse:
    file_path = os.path.join(
        MESSAGES_STORAGE_FOLDER,
        message.file.lstrip('/\\')
    )

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404)

    return FileResponse(file_path)


@profile.get(
    path='/{slug}',
    response_class=HTMLResponse,
    summary='Страница категории'
)
async def category_page(
        request: Request,
        user: User = Depends(get_user),
        category: Category = Depends(get_category),
) -> HTMLResponse:

    return templates.TemplateResponse(
        "profile/category.html",
        {
            "request": request,
            "category": CategoryBase.model_validate(category),
            "user": UserBase.model_validate(user)
        }
    )


@profile.get(
    path='/{slug}/{video_slug}',
    summary='Страница видео'
)
async def video_page(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        user: User = Depends(get_user),
        slug: Category = Depends(get_category),
        video: Video = Depends(get_video_by_slug),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse or RedirectResponse:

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

    try:
        if not settings.DEMO:
            for message in messages:
                if message.recipient_id == user.id:
                    message.is_new = False

            await db.commit()
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        next_url = request.headers.get('Referer', '/profile')
        await set_flash(
            request=request,
            messages=['Возникла ошибка при обновлении статуса сообщений!'],
            category='warning'
        )
        return RedirectResponse(url=next_url, status_code=303)

    return templates.TemplateResponse(
        "profile/video.html",
        {
            "request": request,
            "video": VideoBase.model_validate(video),
            "csrf_token": csrf_token,
            "user": UserBase.model_validate(user),
            "messages": messages,
        }
    )


@profile.post(
    path='/delete-account',
    name='delete_account',
    summary='Удаление аккаунта',
    response_class=RedirectResponse
)
async def delete_account(
        request: Request,
        user: User = Depends(get_user),
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(csrf_token_check)
) -> RedirectResponse:
    if settings.DEMO:
        await set_flash(request=request, messages=['Удаление аккаунта в DEMO режиме невозможно!'], category="warning")
        return RedirectResponse(url='/profile/page/udalenie-akkaunta', status_code=303)

    try:
        await db.delete(user)
        await db.commit()

        session_id = request.cookies.get("session_id")

        if session_id:
            await redis_client.delete(f"session_id:{session_id}")

        await set_flash(request=request, messages=['Ваш аккаунт успешно удален!'], category="success")
        response = RedirectResponse(url="/", status_code=303)
        response.delete_cookie("session_id")

        try:
            await delete_account_success_message_user(request=request, user=user)
            stmt = select(User).options(selectinload(User.role),selectinload(User.biography)).where(
                User.role.has(Role.name == "admin"))
            admin = (await db.execute(stmt)).scalar_one_or_none()
            if admin is not None:
                await delete_account_success_message_admin(
                    request=request, user=user, email=user.email, admin=admin
                )
        except Exception as e:
            log_error(request, e)

        return response

    except Exception as e:
        log_error(request, e)
        await set_flash(request=request, messages=['При удалении аккаунта возникла ошибка!'], category="danger")
        return RedirectResponse(url='/profile/page/udalenie-akkaunta', status_code=303)


@profile.post(
    path='/order',
    name='order',
    summary='Оплата подписки',
    response_class=RedirectResponse
)
async def order_page(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        user: User = Depends(get_user),
        _: None = Depends(csrf_token_check),
        product: str = Form(default=None, description="Тип подписки")
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=['Оплатить подписку в DEMO режиме невозможно!'], category="warning")
        return RedirectResponse(url='/profile/edit', status_code=303)

    import uuid
    from yookassa import Configuration, Payment
    Configuration.account_id = settings.ACCOUNT_ID_YOOKASSA
    Configuration.secret_key = settings.SECRET_KEY_YOOKASSA

    pay_summ = ''

    stmt = select(Pay).where(Pay.email == user.email, Pay.product == 'Premium',
                             Pay.status.in_(['pending', 'waiting_for_capture'])).order_by(desc(Pay.id)).limit(1)
    payment_in_pending = (await db.execute(stmt)).scalar_one_or_none()

    next_url = request.headers.get('referer', '/profile/edit')

    if payment_in_pending:
        await set_flash(
            request=request,
            messages=[
                "Процесс оформления Premium подписки запущен",
                "Дождитесь оплаты за подписку"
            ],
            category="warning"
        )
        return RedirectResponse(url=next_url, status_code=303)

    try:
        uuid_payment = uuid.uuid4()
        payment = Payment.create({
            "amount": {
                "value": f'{pay_summ}',
                "currency": f'{settings.CURRENCY}'
            },
            "confirmation": {
                "type": "redirect",
                "return_url": f"{request.base_url}admin/payments/update-payment-status/{uuid_payment}"
            },
            "capture": True,
            "description": f"Оплата за Premium подписку"
        }, uuid_payment)

        payment_schema = PaymentCreate(
            email=user.email,
            method="online",
            status="pending",
            price=f'{pay_summ}',
            currency=settings.CURRENCY,
            product="Premium",
            external_id=payment.id,
            uuid_payment=str(uuid_payment)
        )
        new_payment = Pay(
            email=payment_schema.email,
            method=payment_schema.method,
            status=payment_schema.status,
            price=payment_schema.price,
            currency=payment_schema.currency,
            product=payment_schema.product,
            external_id=payment_schema.external_id,
            uuid_payment=payment_schema.uuid_payment
        )

        db.add(new_payment)
        await db.commit()

        confirmation_url = payment.confirmation.confirmation_url

        return RedirectResponse(url=confirmation_url, status_code=303)
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        await set_flash(
            request=request,
            messages=[
                "Упс ...",
                "При создании платежа возникла ошибка",
                "Пожалуйста, повторите попытку позже, еще раз!"
            ],
            category="warning"
        )
        return RedirectResponse(url='/profile/edit', status_code=303)
