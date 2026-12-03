from app.models import Page as PageORM


class PageDomain:
    """
    Доменная часть Страницы
    """

    def __init__(self, orm_page: PageORM) -> None:
        self._page = orm_page

    @property
    def id(self):
        return self._page.id

    @property
    def title(self):
        return self._page.title

    @property
    def text(self):
        return self._page.text

    @property
    def slug(self):
        return self._page.slug

    def set_text(self, value: str) -> None:
        self._page.text = value

    def get_content_orm(self) -> PageORM:
        return self._page
