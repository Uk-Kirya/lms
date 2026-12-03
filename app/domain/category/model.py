from app.models import Category as CategoryORM


class CategoryDomain:
    """
    Доменная часть Категории
    """

    def __init__(self, orm_category: CategoryORM) -> None:
        self._category = orm_category

    @property
    def id(self):
        return self._category.id

    @property
    def title(self):
        return self._category.title

    @property
    def cover(self):
        return self._category.cover

    @property
    def description(self):
        return self._category.description

    @property
    def order(self):
        return self._category.order

    @property
    def is_active(self):
        return self._category.is_active

    @property
    def slug(self):
        return self._category.slug

    def set_title(self, value: str) -> None:
        self._category.title = value

    def set_cover(self, value: str) -> None:
        self._category.cover = value

    def set_description(self, value: str) -> None:
        self._category.description = value

    def set_order(self, value: int) -> None:
        self._category.order = value

    def activate_category(self, value: bool) -> None:
        self._category.is_active = value

    def get_orm_category(self) -> CategoryORM:
        return self._category
