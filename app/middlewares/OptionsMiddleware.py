from sqlalchemy import select
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.templating import Jinja2Templates

from app.database import get_async_db
from app.models import Option
from app.schemas.option_schema import OptionBase
from app.utils.logger_utils import log_error

templates = Jinja2Templates(directory="app/templates/")


class OptionsMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next) -> Response:

        try:
            async for db in get_async_db():
                options = (await db.execute(select(Option).order_by(Option.id))).scalars().all()
                options_schema = [OptionBase.model_validate(option) for option in options]
                request.state.options = options_schema
                break
        except Exception as e:
            log_error(request, e)
            request.state.options = []

        response: Response = await call_next(request)
        return response
