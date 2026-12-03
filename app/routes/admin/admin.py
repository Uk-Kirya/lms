import os.path
from datetime import datetime

from app.database import get_async_db
from app.domain.user.model import UserDomain
from app.models import Role, User, Category, Video, Message, Payment
from app.schemas.user_schema import UserWithRole, UserBase
from app.settings import UPLOAD_FOLDER, settings
from app.template_config import templates
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen, password_token_generate
from app.utils.generate_tokens import csrf_token_check
from app.utils.get_current_user import require_roles

from fastapi import APIRouter, Depends, Form, Request, File, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.utils.logger_utils import log_error
from app.utils.send_messages import reset_password_message
from app.utils.upload import upload_photo

admin = APIRouter(
    include_in_schema=True,
    prefix="/admin",
    tags=["Панель администрирования"]
)


@admin.get(
    path="/",
    response_class=HTMLResponse,
    summary="Страница панели администрирования"
)
async def get_admin(
        request: Request,
        user: User = Depends(require_roles(["admin"])),
        db: AsyncSession = Depends(get_async_db),
):
    """
    Страница панели администрирования
    """

    stmt = select(User).options(selectinload(User.role)).where(User.role.has(Role.name != "admin"))
    students = (await db.execute(stmt)).scalars().all()

    categories = (await db.execute(select(Category))).scalars().all()
    videos = (await db.execute(select(Video))).scalars().all()
    messages = (await db.execute(select(Message))).scalars().all()
    payments = (await db.execute(select(Payment))).scalars().all()
    total_price = sum(payment.price for payment in payments)

    return templates.TemplateResponse(
        "admin/home.html",
        {
            "request": request,
            "user": UserBase.model_validate(user),
            "students_count": len(students),
            "categories_count": len(categories),
            "videos_count": len(videos),
            "messages_count": len(messages),
            "payments_count": len(payments),
            "total_price": total_price
        },
    )


@admin.get(
    path="/profile",
    response_class=HTMLResponse,
    summary="Страница редактирования админа",
)
async def get_admin_profile(
        request: Request,
        user: User = Depends(require_roles(["admin"])),
        csrf_token: str = Depends(csrf_token_gen),
) -> HTMLResponse:
    """
    Страница редактирования админа
    """

    return templates.TemplateResponse(
        "admin/profile.html",
        {
            "request": request,
            "user": UserWithRole.model_validate(user),
            "csrf_token": csrf_token
        },
    )


@admin.post(
    path="/profile",
    response_class=RedirectResponse,
    summary="Сохранение настроек админа",
)
async def get_admin_profile_save(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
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
        password: str = Form(default=None, description="Новый пароль"),
        password_confirm: str = Form(default=None, description="Повтор нового пароля"),
        _: None = Depends(csrf_token_check),
        user: User = Depends(require_roles(["admin"])),
        delete_photo: bool = Form(None),
):
    """
    Сохранение настроек админа
    """

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/profile", status_code=303)

    if action == 'reset_password':
        token_obj = await password_token_generate(user)
        db.add(token_obj)

        try:
            await reset_password_message(request=request, user=user, token_obj=token_obj)
            await db.commit()
        except Exception as e:
            await db.rollback()
            log_error(request, e)
            await set_flash(
                request=request,
                messages=["При сбрасывании пароля возникла ошибка"],
                category="success",
            )

        await set_flash(
            request=request,
            messages=["Ссылка для восстановления пароля была отправлена на почту"],
            category="success",
        )

    if action == 'save':
        messages = []

        if not email:
            messages.append("E-mail обязателен к заполнению!")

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

        if photo and photo.filename:
            photo_path = await upload_photo(photo, f'users/{user.id}')

            if photo_path:
                if user.biography.photo:
                    old_path = os.path.join(UPLOAD_FOLDER, user.biography.photo)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                user.biography.photo = photo_path
            else:
                messages.append("Недопустимый формат или размер файла")

        if delete_photo:
            if user.biography.photo:
                photo_path = os.path.join(UPLOAD_FOLDER, user.biography.photo)
                if os.path.exists(photo_path):
                    os.remove(photo_path)

            user.biography.photo = ''

        if messages:
            await set_flash(request=request, messages=messages, category="warning")
            return RedirectResponse(url="/admin/profile", status_code=303)

        UserDomain(user).set_email(email)
        UserDomain(user).set_notifications_to_email(bool(notifications_to_email))

        if password:
            try:
                UserDomain(user).change_password(current_password, password, password_confirm)
            except Exception as e:
                await set_flash(
                    request=request,
                    messages=[f'{e}'],
                    category="warning"
                )
                log_error(request, e)
                return RedirectResponse(url="/admin/profile", status_code=303)

        await db.commit()
        await db.refresh(user)

        await set_flash(
            request=request, messages=["Изменения успешно сохранены!"], category="success"
        )

    return RedirectResponse(
        url="/admin/profile",
        status_code=303
    )
