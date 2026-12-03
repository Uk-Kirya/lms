import os
import uuid

from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.responses import JSONResponse, Response, FileResponse

from app.domain.user.model import UserDomain
from app.domain.user.exceptions import InvalidPassword
from app.core.limiter import limiter

from app.models import User, Role, PasswordResetToken, Payment, Biography
from app.utils.logger_utils import log_error
from app.utils.send_messages import register_success_message, reset_password_message, email_new_registration_message
from app.utils.upload import RECEIPT_STORAGE_FOLDER
from app.utils.user_exists import user_exists
from app.utils.get_current_user import authorized_user
from app.utils.security import hash_password
from app.utils.flash import set_flash, set_form_data
from app.utils.generate_tokens import csrf_token_gen, check_token_password_reset, get_password_reset_token_obj, csrf_token_check
from app.utils.validations import validate_form_forgot_password
from app.settings import settings
from app.template_config import templates
from app.database import get_async_db
from app.redis import redis_client
from app.schemas.user_schema import CreateUser

auth = APIRouter(include_in_schema=True, tags=["Авторизация / Регистрация"])


@auth.get(
    path="/",
    response_class=HTMLResponse,
    summary="Логирование в приложении"
)
async def get_login_page(
        request: Request,
        csrf_token: str = Depends(csrf_token_gen),
        _: None = Depends(authorized_user),
) -> HTMLResponse:
    """
    Логирование в приложении
    :param request: Request object
    :param csrf_token: CSRF Token object
    :param _: Check user
    :return: HTMLResponse
    """

    return templates.TemplateResponse(
        "auth/login.html",
        {
            "request": request,
            "csrf_token": csrf_token,
        },
    )


@auth.post(
    path="/",
    response_class=RedirectResponse,
    summary="Логирование в приложении"
)
async def login_action(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(csrf_token_check),
        user: User = Depends(user_exists),
) -> RedirectResponse:
    """
    Логирование в приложении
    """

    session_id = str(uuid.uuid4())
    try:
        await redis_client.set(f"session_id:{session_id}", user.id, ex=settings.SESSION_TTL)
        await redis_client.set(f"session_id_absolute:{session_id}", user.id, ex=settings.SESSION_TTL_ABSOLUTE)
    except Exception as e:
        log_error(request, e)
        await set_flash(request=request, messages=['Возникла ошибка при создании сессии Redis'], category='warning')
        return RedirectResponse(url="/", status_code=303)

    UserDomain(user).set_last_login()
    await db.commit()

    next_url = request.session.pop("next_url", "/profile")
    response = RedirectResponse(url=next_url, status_code=303)
    response.set_cookie(
        "session_id",
        session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.SESSION_TTL,
    )

    return response


@auth.post(
    path="/agreed-to-policy",
    summary="Соглашение с политикой конфиденциальности"
)
@limiter.limit("5/minute")
async def agreed(
        request: Request,
        response: Response
) -> JSONResponse:
    """
    Соглашение с политикой конфиденциальности
    :param request: Request object
    :param response: Response object
    :return: JSONResponse
    """

    session_id = str(uuid.uuid4())
    try:
        await redis_client.set(f"agreed:{session_id}", "True", ex=settings.SESSION_TTL_POLICY)
    except Exception as e:
        log_error(request, e)

    response = JSONResponse({"status": "ok"})
    response.set_cookie(
        "agreed", session_id, max_age=settings.SESSION_TTL_POLICY, httponly=True
    )

    return response


@auth.get(
    path="/sessions",
    summary="Просмотр Redis и Cookies сессий"
)
async def redis_sessions(
        request: Request
) -> JSONResponse:
    """
    Просмотр Redis и Cookies сессий
    """

    sessions = {
        "cookies": {
            "agreed": request.cookies.get("agreed"),
            "session_id": request.cookies.get("session_id"),
        },
        "redis": {
            f"agreed:{request.cookies.get('agreed')}:": await redis_client.get(
                f"agreed:{request.cookies.get("agreed")}"
            ),
            f"session_id:{request.cookies.get('session_id')}": await redis_client.get(
                f"session_id:{request.cookies.get("session_id")}"
            ),
        },
    }

    return JSONResponse(content=sessions)


@auth.delete(
    path="/sessions",
    summary="Удаление всех redis-сессий конкретного пользователя"
)
@limiter.limit("5/minute")
async def del_sessions(
        request: Request
) -> JSONResponse:
    """
    Удаление всех redis-сессий конкретного пользователя
    """

    await redis_client.unlink(f"agreed:{request.cookies.get('agreed')}")
    await redis_client.unlink(f"session_id:{request.cookies.get('session_id')}")

    response = JSONResponse(
        {"status": "ok", "message": "Redis and Cookies has cleared"}
    )

    response.delete_cookie("agreed")
    response.delete_cookie("session_id")

    return response


@auth.get(
    path="/logout",
    response_class=HTMLResponse,
    summary="Выход из приложения"
)
async def logout(
        request: Request
) -> RedirectResponse:
    """
    Выход из приложения
    """

    session_id = request.cookies.get("session_id")

    if session_id:
        await redis_client.delete(f"session_id:{session_id}")

    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("session_id")

    return response


@auth.get(
    path="/registration",
    response_class=HTMLResponse,
    summary="Регистрация в приложении",
)
async def get_register(
        request: Request,
        csrf_token: str = Depends(csrf_token_gen),
        _: None = Depends(authorized_user),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "auth/register.html",
        {
            "request": request,
            "csrf_token": csrf_token,
        },
    )


@auth.post(
    path="/registration",
    response_class=RedirectResponse,
    summary="Регистрация в приложении",
)
@limiter.limit("5/minute")
async def register(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        email: str = Form(None),
        password: str = Form(None),
        _: None = Depends(csrf_token_check),
) -> RedirectResponse:
    """
    Регистрация в приложении
    """

    if settings.DEMO:
        await set_flash(request=request, messages=['Регистрация в DEMO режиме недоступна!'], category='warning')
        return RedirectResponse(url="/registration", status_code=303)

    messages = []

    if not email:
        messages.append("Необходимо ввести E-mail!")

    if email and "@" not in email:
        messages.append("E-mail имеет некорректный формат")

    existing_user = await db.scalar(select(User).where(User.email == email))

    if existing_user:
        messages.append("Пользователь с таким E-mail уже существует!")

    if not password:
        messages.append("Необходимо ввести пароль!")

    if messages:
        await set_flash(request=request, messages=messages, category="warning")
        await set_form_data(
            request=request,
            data={
                "email": email or "",
                "password": password or "",
            },
        )
        return RedirectResponse(url="/registration", status_code=303)

    new_user = CreateUser(email=email, password=password)

    default_role_id = await db.scalar(select(Role.id).where(Role.name == "user"))
    if default_role_id is None:
        await set_flash(
            request=request,
            messages=["Ошибка с присвоением роли по умолчанию."],
            category="warning",
        )
        return RedirectResponse(url="/registration", status_code=303)

    user = User(
        email=new_user.email.strip().lower(),
        hashed_password=hash_password(new_user.password),
        role_id=default_role_id,
    )

    db.add(user)

    await db.flush()

    biography = Biography()
    user.biography = biography

    db.add(user)

    try:
        await db.commit()
    except IntegrityError as e:
        log_error(request, e)
        await db.rollback()
        await set_form_data(request=request, data={"email": email})
        await set_flash(
            request=request,
            messages=["Возникла ошибка при создании пользователя!"],
            category="warning",
        )
        return RedirectResponse(url="/registration", status_code=303)

    try:
        await register_success_message(request=request, user=user)
        stmt = select(User).options(selectinload(User.role),selectinload(User.biography)).where(User.role.has(Role.name == "admin"))
        admin = (await db.execute(stmt)).scalar_one_or_none()
        if admin is not None:
            await email_new_registration_message(request=request, email=email, admin=admin)
    except Exception as e:
        log_error(request, e)

    session_id = str(uuid.uuid4())
    try:
        await redis_client.set(f"session_id:{session_id}", user.id, ex=settings.SESSION_TTL)
        await redis_client.set(f"session_id_absolute:{session_id}", user.id, ex=settings.SESSION_TTL_ABSOLUTE)
    except Exception as e:
        log_error(request, e)

    UserDomain(user).set_last_login()
    await db.commit()

    await set_flash(
        request=request,
        messages=[f"Добро пожаловать!"],
        category="success",
    )

    response = RedirectResponse(url="/profile", status_code=303)
    response.set_cookie(
        "session_id",
        session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.SESSION_TTL,
    )

    return response


@auth.get(
    path="/forgot-password",
    response_class=HTMLResponse,
    summary="Забыл пароль"
)
async def forgot_password(
        request: Request,
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:
    return templates.TemplateResponse(
        "auth/forgot-password.html",
        {
            "request": request,
            "csrf_token": csrf_token,
        },
    )


@auth.post(
    path="/forgot-password",
    response_class=RedirectResponse,
    summary="Отправка ссылки на восстановление пароля на почту пользователя",
)
async def forgot_password(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        user: User = Depends(validate_form_forgot_password),
        _: None = Depends(csrf_token_check),
) -> RedirectResponse:
    """
    Отправка ссылки на восстановление пароля на почту пользователя
    """

    if settings.DEMO:
        await set_flash(request=request, messages=['Сброс пароля в DEMO режиме недоступен!'], category='warning')
        return RedirectResponse(url="/forgot-password", status_code=303)

    token_obj = PasswordResetToken.generate(user.id)
    db.add(token_obj)

    try:
        await reset_password_message(request=request, user=user, token_obj=token_obj)
        await db.commit()
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        await set_flash(
            request=request,
            messages=["При восстановлении пароля возникла ошибка!"],
            category="warning",
        )
        return RedirectResponse(url="/forgot-password", status_code=303)

    await set_flash(
        request=request,
        messages=["Ссылка для восстановления пароля была отправлена на почту"],
        category="success",
    )
    return RedirectResponse(url="/", status_code=303)


@auth.get(
    path="/reset-password",
    response_class=HTMLResponse,
    summary="Новый пароль"
)
async def reset_password(
        request: Request,
        token: str | None = Depends(check_token_password_reset)
):
    """
    Новый пароль
    """

    return templates.TemplateResponse(
        "auth/reset-password.html", {"request": request, "token": token}
    )


@auth.post(
    path="/reset-password",
    response_class=RedirectResponse,
    summary="Новый пароль"
)
async def reset_password(
        request: Request,
        token_obj: PasswordResetToken = Depends(get_password_reset_token_obj),
        password_1: str = Form(None),
        password_2: str = Form(None),
        db: AsyncSession = Depends(get_async_db),
) -> RedirectResponse:
    """
    Новый пароль
    """

    if settings.DEMO:
        await set_flash(request=request, messages=['Сброс пароля в DEMO режиме недоступен!'], category='warning')
        return RedirectResponse(url="/reset-password", status_code=303)

    stmt = select(User).where(User.id == token_obj.user_id)
    user = (await db.execute(stmt)).scalar_one_or_none()

    if not user:
        await set_flash(request=request, messages=["Пользователь не найден!"], category="warning")
        return RedirectResponse(url="/forgot-password", status_code=303)

    try:
        UserDomain(user).set_password(password_1=password_1, password_2=password_2)
        UserDomain(user).set_updated_at()
        await db.delete(token_obj)
        await db.commit()
        await set_form_data(request=request, data={"email": user.email})
        await set_flash(request=request, messages=["Пароль успешно изменён"], category="success")
        return RedirectResponse("/", status_code=303)
    except InvalidPassword as e:
        log_error(request, e)
        await set_flash(request=request, messages=[str(e)], category="warning")
        return RedirectResponse(url=f"/reset-password?token={token_obj.token}", status_code=303)


@auth.get(
    path='/checks/{filename:path}',
    name='get_check_to_email',
    summary='Получить чек к оплате'
)
async def get_check_to_email(
        filename: str,
        db: AsyncSession = Depends(get_async_db),
):
    filename = os.path.basename(filename)
    stmt = select(Payment).where(Payment.receipt_file.endswith(filename))
    payment = (await db.execute(stmt)).scalar_one_or_none()

    if not payment:
        raise HTTPException(status_code=404)

    file_path = os.path.join(
        RECEIPT_STORAGE_FOLDER,
        payment.receipt_file.lstrip('/\\')
    )

    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404)

    return FileResponse(file_path)
