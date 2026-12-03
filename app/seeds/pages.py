import asyncio
from sqlalchemy.future import select
from app.models import Page
from app.database import AsyncSessionLocal


async def create_roles():
    async with AsyncSessionLocal() as db:

        pages_to_create = [
            {"title": "Политика конфиденциальности", "type": "text_page", "text": ""},
            {"title": "Пользовательское соглашение", "type": "text_page", "text": ""},
            {"title": "Помощь", "type": "help", "text": ""},
            {"title": "Удаление аккаунта", "type": "text_page", "text": ""},
        ]

        for page_data in pages_to_create:

            result = await db.execute(select(Page).where(Page.title == page_data["title"]))
            page = result.scalar_one_or_none()

            if not page:
                new_page = Page(**page_data)
                db.add(new_page)
                print(f"Страница '{page_data['title']}' была создана!")

        await db.commit()
        print("Все страницы созданы!")


if __name__ == "__main__":
    asyncio.run(create_roles())
