from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_async_db
from app.models import User
from app.utils.flash import set_flash


async def get_student(request: Request, db: AsyncSession = Depends(get_async_db)) -> User | HTTPException:
    form_data = await request.form()

    if not form_data:
        await set_flash(request=request, messages=['Отсутствуют данные формы!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/admin/students'})

    student_id_raw = form_data.get('student_id')

    if not student_id_raw:
        await set_flash(request=request, messages=['Отсутствует пользователь в форме!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/admin/students'})

    try:
        student_id = int(student_id_raw)
    except ValueError:
        await set_flash(request=request, messages=['Некорректный ID пользователя!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/admin/students'})

    result = await (
        db.execute(select(User)
                   .where(User.id == student_id).options(selectinload(User.biography)))
    )
    student = result.scalar_one_or_none()

    if not student:
        await set_flash(request=request, messages=['Данный пользователь не найден в базе!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": '/admin/students'})

    return student
