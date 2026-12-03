import asyncio
from sqlalchemy.future import select
from app.models import User, Role, Biography
from app.database import AsyncSessionLocal
from app.utils.security import hash_password


async def create_admin():
    async with AsyncSessionLocal() as db:

        result = await db.execute(select(Role).where(Role.name == "admin"))
        admin_role = result.scalar_one_or_none()

        if not admin_role:
            print("Роль 'admin' не найдена! Сначала создайте роли.")
            return

        result = await db.execute(select(User).where(User.email == "admin@email.com"))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print("Пользователь «admin@email.com» уже был создан ранее!")
            return

        admin_user = User(
            email="admin@email.com",
            hashed_password=hash_password("password"),
            role=admin_role,
            is_active=True,
            is_verified=True,
            biography=Biography()
        )

        db.add(admin_user)

        await db.commit()
        print("Пользователь «admin@email.com» был создан!")


if __name__ == "__main__":
    asyncio.run(create_admin())
