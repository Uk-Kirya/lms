from fastapi import Depends, Request, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_async_db
from app.models import Payment, User


async def get_payment(
    request: Request,
    payment_id: str,
    db: AsyncSession = Depends(get_async_db)
) -> Payment or None:

    user = getattr(request.state, "user", None)

    if not user:
        request.session["next_url"] = str(request.url)
        raise HTTPException(status_code=302, headers={"Location": "/"})

    result = await db.execute(select(User).where(User.id == user.id).options(selectinload(User.role)))
    user = result.scalar_one_or_none()

    if not payment_id:
        raise HTTPException(status_code=400, detail="Payment ID is required")

    try:
        payment_id_int = int(payment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payment ID format")

    stmt = select(Payment).where(Payment.id == payment_id_int)

    payment = (await db.execute(stmt)).scalar_one_or_none()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if user.id != 1 and payment.email != user.email:
        raise HTTPException(status_code=403, detail="Access denied")

    if not payment.receipt_file:
        raise HTTPException(status_code=404, detail="No file attached to this payment")

    return payment
