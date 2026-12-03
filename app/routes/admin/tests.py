from starlette.responses import HTMLResponse

from app.database import get_async_db
from app.utils.get_current_user import require_roles
from app.template_config import templates

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

tests = APIRouter(
    include_in_schema=True,
    prefix="/admin/materials/tests",
    tags=["Тесты в панели администрирования"]
)


@tests.get(
    path="/",
    summary="Все тесты",
    name='tests'
)
async def get_tests(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "admin/tests/index.html",
        {
            "request": request,
        },
    )
