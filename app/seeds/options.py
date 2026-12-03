import asyncio
from sqlalchemy.future import select
from app.models import Option
from app.database import AsyncSessionLocal


async def create_roles():
    async with AsyncSessionLocal() as db:

        options_to_create = [
            {"title": "Логотип", "variable": "logotype"},
            {"title": "Название платформы", "variable": "name_platform"},
        ]

        for options_data in options_to_create:

            result = await db.execute(select(Option).where(Option.variable == options_data["variable"]))
            option = result.scalar_one_or_none()

            if not option:
                new_option = Option(**options_data)
                db.add(new_option)
                print(f"Опция '{options_data['title']}' была создана!")

        await db.commit()
        print("Все опции созданы!")


if __name__ == "__main__":
    asyncio.run(create_roles())
