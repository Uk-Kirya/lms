from app.models import Course as CourseORM


class CourseDomain:
    """
    Доменная часть Курса
    """

    def __init__(self, orm_course: CourseORM) -> None:
        self._course = orm_course

    @property
    def id(self):
        return self._course.id

    @property
    def title(self):
        return self._course.title

    @property
    def cover(self):
        return self._course.cover

    @property
    def description(self):
        return self._course.description

    @property
    def order(self):
        return self._course.order

    @property
    def is_active(self):
        return self._course.is_active

    @property
    def slug(self):
        return self._course.slug

    def set_title(self, value: str) -> None:
        self._course.title = value

    def set_cover(self, value: str) -> None:
        self._course.cover = value

    def set_description(self, value: str) -> None:
        self._course.description = value

    def set_order(self, value: int) -> None:
        self._course.order = value

    def activate_course(self, value: bool) -> None:
        self._course.is_active = value

    def get_orm_course(self) -> CourseORM:
        return self._course
