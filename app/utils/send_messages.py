from typing import Optional

from fastapi import Request
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PasswordResetToken, User, EmailConfirmToken, Option
from app.utils.mailer import send_email
from app.logs.logger_config import logger
from app.template_config import templates
from app.settings import settings


async def reset_password_message(
        request: Request,
        user: User,
        token_obj: PasswordResetToken
):
    reset_password_link = f"{request.base_url}reset-password?token={token_obj.token}"
    subject = "Восстановление пароля"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/reset-password.html"
    )

    body: str = template.render(
        name=user.biography.name,
        reset_password_link=reset_password_link,
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def reset_password_by_admin_message(
        request: Request,
        student: User,
        token_obj: PasswordResetToken
):
    reset_password_link = f"{request.base_url}reset-password?token={token_obj.token}"
    subject = "Восстановление пароля"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/reset-password-by-admin.html"
    )

    body: str = template.render(
        name=student.biography.name,
        reset_password_link=reset_password_link,
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=student.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def register_success_message(
        request: Request,
        user: User
):
    subject = "Успешная регистрация"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/register-success.html"
    )

    body: str = template.render(
        login=user.email,
        link=str(request.base_url),
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def email_confirm_message(
        request: Request,
        user: User,
        token_obj: EmailConfirmToken
):
    confirm_email_link = f"{request.base_url}profile/email-confirm-done?token={token_obj.token}"
    subject = "Подтверждение E-mail"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/email-confirm.html"
    )

    body: str = template.render(
        name=user.biography.name,
        confirm_email_link=confirm_email_link,
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def email_new_registration_message(
        request: Request,
        email: str,
        admin: User
):
    subject = "Новая регистрация"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/new-registration.html"
    )

    body: str = template.render(
        email=email,
        admin=admin,
        link=str(request.base_url),
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=admin.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def delete_account_success_message_admin(
        request: Request,
        user: User,
        email: str,
        admin: User
):
    subject = "Удаление аккаунта"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/delete-account-admin.html"
    )

    body: str = template.render(
        user=user,
        email=email,
        admin=admin,
        link=str(request.base_url),
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=admin.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def delete_account_success_message_user(
        request: Request,
        user: User
):
    subject = "Удаление аккаунта"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/delete-account-user.html"
    )

    body: str = template.render(
        name=user.biography.name,
        email=user.email,
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def new_message_to_email(
        user: User,
        link: str,
        message_type: str,
        db: AsyncSession,
        data: Optional[dict] = None,
):

    result = await db.execute(select(Option).where(Option.variable.in_(["logotype", "name_platform"])))
    options = result.scalars().all()

    logotype = next(
        option.image
        for option in options
        if option.variable == "logotype"
    )

    name_platform = next(
        option.text
        for option in options
        if option.variable == "name_platform"
    )

    if message_type == 'message':
        subject = "Новое сообщение"
        template = templates.env.get_template("message_templates/new-message.html")
    else:
        subject = f"{data['header']}"
        template = templates.env.get_template("message_templates/materials-message.html")

    body: str = template.render(
        user=user.biography.name,
        link=link,
        data=data,
        logotype=logotype,
        name_platform=name_platform,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def blocked_account_message(request: Request, user: User):
    subject = "Аккаунт заблокирован"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/blocked-account-message.html"
    )

    body: str = template.render(
        name=user.biography.name,
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def unblocked_account_message(request: Request, user: User):
    subject = "Аккаунт разблокирован"

    options = getattr(request.state, 'options', [])

    template = templates.env.get_template(
        "message_templates/unblocked-account-message.html"
    )

    body: str = template.render(
        name=user.biography.name,
        link=str(request.base_url),
        logotype=[option for option in options if option.variable == "logotype"][0].image,
        name_platform=[option for option in options if option.variable == "name_platform"][0].text,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def subscribe_message(
        user: User,
        db: AsyncSession,
):

    result = await db.execute(select(Option).where(Option.variable.in_(["logotype", "name_platform"])))
    options = result.scalars().all()

    logotype = next(
        option.image
        for option in options
        if option.variable == "logotype"
    )

    name_platform = next(
        option.text
        for option in options
        if option.variable == "name_platform"
    )

    subject = "Уведомление о подписке"
    template = templates.env.get_template("message_templates/subscribe-message.html")

    body: str = template.render(
        name=user.biography.name,
        link='',
        logotype=logotype,
        name_platform=name_platform,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)


async def subscribe_message_notification(
        user: User,
        db: AsyncSession,
):

    result = await db.execute(select(Option).where(Option.variable.in_(["logotype", "name_platform"])))
    options = result.scalars().all()

    logotype = next(
        option.image
        for option in options
        if option.variable == "logotype"
    )

    name_platform = next(
        option.text
        for option in options
        if option.variable == "name_platform"
    )

    subject = "Уведомление об истечении подписки"
    template = templates.env.get_template("message_templates/subscribe-message-notification.html")

    body: str = template.render(
        name=user.biography.name,
        link='',
        logotype=logotype,
        name_platform=name_platform,
        year=datetime.now().year,
    )

    try:
        await send_email(recipient=user.email, subject=subject, body=body)
    except Exception as e:
        logger.error(e)
