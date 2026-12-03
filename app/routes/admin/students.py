from datetime import datetime
from math import ceil
from typing import Optional

from app.database import get_async_db
from app.domain.user.model import UserDomain
from app.models import Role, User, PasswordResetToken
from app.schemas.user_schema import UserWithRole
from app.settings import settings
from app.template_config import templates
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen
from app.utils.generate_tokens import csrf_token_check
from app.utils.get_current_user import require_roles
from app.utils.get_student import get_student

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.utils.logger_utils import log_error
from app.utils.send_messages import reset_password_by_admin_message, blocked_account_message, unblocked_account_message

students = APIRouter(
    include_in_schema=True,
    prefix="/admin/students",
    tags=["Панель администрирования"]
)


@students.get(
    path="/",
    response_class=HTMLResponse,
    summary="Список студентов"
)
async def get_students_list(
        request: Request,
        _: None = Depends(require_roles(["admin"])),
        db: AsyncSession = Depends(get_async_db),
        page: int = Query(1, ge=1),
        query: str | None = Query(None, description="ID или E-mail пользователя"),
        csrf_token: str = Depends(csrf_token_gen),
        active: str = Query(None, description="Фильтрация по активности"),
        verified: str = Query(None, description="Фильтрация по подтвержденности"),
        search_result=False,
        query_text=None,
) -> HTMLResponse:
    """
    Список студентов
    """

    page_size = 50

    stmt = (select(User).options(
        selectinload(User.role), selectinload(User.biography)).where(User.role.has(Role.name == "user")
    ))

    if query:
        query = query.strip()
        if query.isdigit():
            stmt = stmt.where(User.id == int(query))
            query_text = f'с ID «{query}»'
        elif "@" in query:
            stmt = stmt.where(User.email.ilike(f"%{query}%"))
            query_text = f'с E-mail «{query}»'
        else:
            stmt = stmt.where(User.name.ilike(f"{query}%"))
            query_text = f'с именем «{query}»'

        search_result = True

    if active:
        active = active
        if active == 'all':
            stmt = stmt
        elif active == 'active':
            stmt = stmt.where(User.is_active == True)
        else:
            stmt = stmt.where(User.is_active != True)

    if verified:
        verified = verified
        if verified == 'all':
            stmt = stmt
        elif verified == 'verified':
            stmt = stmt.where(User.is_verified == True)
        else:
            stmt = stmt.where(User.is_verified != True)

    result = await db.execute(stmt)
    total_students = len(result.scalars().all())

    stmt = stmt.order_by(asc(User.id)).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    students = result.scalars().all()

    student_schema = [UserWithRole.model_validate(student) for student in students]
    total_pages = ceil(total_students / page_size)

    return templates.TemplateResponse(
        "admin/students/index.html",
        {
            "request": request,
            "students": student_schema,
            "page": page,
            "total_pages": total_pages,
            "csrf_token": csrf_token,
            "search_result": search_result,
            "query": query,
            "query_text": query_text,

            "active": active,
            "verified": verified,

            "query_params_active": f"&active={active}" if active else '',
            "query_params_verified": f"&verified={verified}" if verified else '',
        }
    )


@students.post(
    path="/",
    response_class=RedirectResponse,
    summary="Обновление данных о студенте"
)
async def get_students_save(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        user: User = Depends(require_roles(["admin"])),
        _: None = Depends(csrf_token_check),
        student: User = Depends(get_student),
        action: str = Form(None),
        is_active: bool | None = Form(None),
        support_duration: Optional[str] = Form(None)
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/students/", status_code=303)

    if action == 'upgrade_student':
        old_is_active = student.is_active
        new_is_active = bool(is_active)

        student_domain = UserDomain(orm_user=student)

        student_domain.activate_user(bool(is_active))

        if support_duration and support_duration.strip():
            try:
                support_date = datetime.strptime(support_duration, '%Y-%m-%d').date()
                student.support_duration = support_date
            except ValueError:
                await set_flash(
                    request=request,
                    messages=["Неверный формат даты! Используйте ГГГГ-ММ-ДД"],
                    category="warning"
                )
                return RedirectResponse(url="/admin/students/", status_code=303)
        else:
            student.support_duration = None

        db.add(student)

        try:
            await db.commit()
            await db.refresh(student)
            await set_flash(request=request, messages=[f"Студент {student_domain.email} обновлен!"], category="success")
        except Exception as e:
            log_error(request, e)
            await db.rollback()
            await set_flash(request=request, messages=["Возникла ошибка при обновлении студента!"], category="warning")

        if old_is_active != new_is_active:
            try:
                if new_is_active:
                    await unblocked_account_message(
                        request=request,
                        user=student
                    )
                else:
                    await blocked_account_message(
                        request=request,
                        user=student
                    )

            except Exception as e:
                log_error(request, e)

    if action == 'delete_student':
        try:
            db.add(student)
            await db.delete(student)
            await db.commit()
            await set_flash(request=request, messages=[f"Студент {student.email} удален!"], category="success")
        except Exception as e:
            await db.rollback()
            log_error(request, e)
            await set_flash(request=request, messages=[f"Возникла ошибка при удалении студента!{e}"], category="warning")

    if action == 'reset_password':
        token_obj = PasswordResetToken.generate(student.id)
        db.add(token_obj)

        try:
            await reset_password_by_admin_message(request=request, student=student, token_obj=token_obj)
            await db.commit()
        except Exception as e:
            await db.rollback()
            log_error(request, e)
            await set_flash(request=request, messages=[f"При сбрасывании пароля возникла ошибка!"], category="warning")

        await set_flash(
            request=request,
            messages=["Ссылка для восстановления пароля была отправлена на почту студенту"],
            category="success",
        )

    return RedirectResponse(url="/admin/students/", status_code=303)
