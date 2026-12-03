from .auth import auth
from .profile import profile

from app.routes.admin.admin import admin
from app.routes.admin.materials import materials
from app.routes.admin.students import students
from app.routes.admin.categories import categories
from app.routes.admin.videos import videos
from app.routes.admin.messages import messages
from app.routes.admin.content import content
from app.routes.admin.payments import payments
from app.routes.admin.tests import tests
from app.routes.admin.courses import courses

__all__ = [
    "admin",
    "auth",
    "profile",
    "categories",
    "students",
    "materials",
    "videos",
    "messages",
    "content",
    "payments",
    "tests",
    "courses",
]
