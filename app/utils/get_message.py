from fastapi import Depends, Request, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_async_db
from app.models import Message, User


async def get_message(
    request: Request,
    message_id: str,
    db: AsyncSession = Depends(get_async_db)
) -> Message or None:

    user = getattr(request.state, "user", None)

    if not user:
        request.session["next_url"] = str(request.url)
        raise HTTPException(status_code=302, headers={"Location": "/"})

    result = await db.execute(select(User).where(User.id == user.id).options(selectinload(User.role)))
    user = result.scalar_one_or_none()

    if not message_id:
        raise HTTPException(status_code=400, detail="Message ID is required")

    try:
        message_id_int = int(message_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid message ID format")

    stmt = select(Message).where(Message.id == message_id_int)

    message = (await db.execute(stmt)).scalar_one_or_none()

    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    if user.id != 1 and message.sender_id != user.id and message.recipient_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if not message.file:
        raise HTTPException(status_code=404, detail="No file attached to this message")

    return message
