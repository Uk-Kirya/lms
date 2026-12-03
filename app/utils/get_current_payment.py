from fastapi import Request, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_db
from app.models import Payment
from app.utils.flash import set_flash
from app.utils.logger_utils import log_error


async def get_current_payment(
        request: Request,
        payment: str,
        db: AsyncSession = Depends(get_async_db),
) -> Payment | HTTPException:

    try:
        payment_int = int(payment)
    except ValueError as e:
        log_error(request, e)
        referer = request.headers.get("referer", '/profile/edit')
        await set_flash(request=request, messages=['Такого платежа не существует!'], category='warning')
        raise HTTPException(status_code=303, headers={"Location": referer})

    payment = (await db.execute(select(Payment).where(Payment.id == payment_int))).scalar_one_or_none()

    if payment is None:
        await set_flash(request=request, messages=['Такого платежа не существует!'], category='warning')
        referer = request.headers.get("referer", '/profile/edit')
        raise HTTPException(status_code=303, headers={"Location": referer})

    return payment


async def get_current_payment_by_uuid(
        request: Request,
        uuid_payment: str,
        db: AsyncSession = Depends(get_async_db),
) -> Payment | HTTPException:

    payment = (await db.execute(select(Payment).where(Payment.uuid_payment == uuid_payment))).scalar_one_or_none()

    if payment is None:
        await set_flash(request=request, messages=['Такого платежа не существует!'], category='warning')
        referer = request.headers.get("referer", '/profile/edit')
        raise HTTPException(status_code=303, headers={"Location": referer})

    return payment
