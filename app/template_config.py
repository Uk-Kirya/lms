from datetime import datetime
from typing import Dict, Any

from fastapi import Request
from starlette.templating import Jinja2Templates

from app.utils.filters import filters
from app.settings import settings


def get_base_url(request: Request) -> str:
    """Получить base_url из разных источников"""
    return str(request.base_url)


def global_variables(request: Request) -> Dict[str, Any]:
    year = datetime.now().year
    flash = getattr(request.state, 'flash', None)
    form_data = getattr(request.state, 'form_data', None)
    agreed = getattr(request.state, 'agreed', None)
    request_path = "/" + "/".join(request.url.path.split("/")[1:])
    demo = settings.DEMO
    currency = settings.CURRENCY
    options = getattr(request.state, 'options', [])

    currency_codes = {
        "RUB": "₽",
        "KZT": "₸",
        "USD": "$",
        "EUR": "€",
    }

    notifications_count = 0

    if request.state.user:
        notifications_count = len(request.state.user.notifications)

    return {
        "year": year,
        "flash": flash,
        "form_data": form_data,
        "agreed": agreed,
        "r_path": request_path,
        "demo": demo,
        "currency": currency_codes.get(currency),
        "options": options,
        "logotype": [option for option in options if option.variable == "logotype"][0].image,
        "name_platform": [option for option in options if option.variable == "name_platform"][0].text,
        "notifications_count": notifications_count,
    }


templates = Jinja2Templates(directory="app/templates")

for name, func in filters.items():
    templates.env.filters[name] = func

templates.context_processors.append(global_variables)
