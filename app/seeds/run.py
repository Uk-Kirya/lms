import asyncio

from app.seeds.roles import create_roles as seed_roles
from app.seeds.admin import create_admin as seed_admin
from app.seeds.pages import create_roles as seed_pages
from app.seeds.options import create_roles as seed_options


async def run_seeds():
    print("Запуск сидов...")

    print("\n1. Создание ролей...")
    await seed_roles()

    print("\n2. Создание администратора...")
    await seed_admin()

    print("\n3. Создание страниц...")
    await seed_pages()

    print("\n4. Создание настроек...")
    await seed_options()

    print("\nВсе сиды успешно выполнены!")


if __name__ == "__main__":
    asyncio.run(run_seeds())
