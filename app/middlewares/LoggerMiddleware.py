import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.templating import Jinja2Templates

from app.logs.logger_config import logger

templates = Jinja2Templates(directory="app/templates/")


class LoggerMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()

        agreed = getattr(request.state, "agreed", False)

        ip = request.client.host if request.client else "-"
        method = request.method
        path = request.url.path
        user_agent = request.headers.get("user-agent", "-")

        try:
            response = await call_next(request)

            process_time = round((time.time() - start_time) * 1000, 2)

            logger.bind(
                ip=ip,
                method=method,
                path=path,
                status=response.status_code,
                process_time=process_time,
                user_agent=user_agent,
            ).info("Request completed")

            if response.status_code == 429:
                return templates.TemplateResponse(
                    "errors/429.html",
                    {
                        "request": request,
                        "retry_after": response.headers.get("Retry-After"),
                        "agreed": agreed,
                    },
                    status_code=response.status_code,
                )

            if response.status_code == 403:
                return templates.TemplateResponse(
                    "errors/403.html",
                    {
                        "request": request,
                        "agreed": agreed,
                    },
                    status_code=response.status_code,
                )

            if 400 <= response.status_code < 500:
                return templates.TemplateResponse(
                    "errors/400.html",
                    {
                        "request": request,
                        "agreed": agreed,
                    },
                    status_code=response.status_code,
                )

            return response

        except Exception as e:
            process_time = round((time.time() - start_time) * 1000, 2)

            logger.bind(
                ip=ip,
                method=method,
                path=path,
                status=500,
                process_time=process_time,
                user_agent=user_agent,
            ).exception("Unhandled server error")

            return templates.TemplateResponse(
                "errors/500.html",
                {
                    "request": request,
                    "agreed": agreed,
                    "error": e,
                },
                status_code=500,
            )
