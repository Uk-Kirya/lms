from app.models import Option as OptionModel


class OptionDomain:
    """
    Доменная часть Опций
    """

    def __init__(self, orm_option: OptionModel) -> None:
        self._option = orm_option

    @property
    def id(self):
        return self._option.id

    @property
    def title(self):
        return self._option.title

    @property
    def variable(self):
        return self._option.variable

    @property
    def text(self):
        return self._option.text

    @property
    def image(self):
        return self._option.image

    def set_title(self, value: str) -> None:
        self._option.title = value

    def set_variable(self, value: str) -> None:
        self._option.variable = value

    def set_text(self, value: str) -> None:
        self._option.text = value

    def set_image(self, value: str) -> None:
        self._option.image = value

    def get_option_orm(self) -> OptionModel:
        return self._option
