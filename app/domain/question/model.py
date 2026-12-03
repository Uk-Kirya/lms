from app.models import Question as QuestionORM


class QuestionDomain:
    """
    Доменная часть Вопроса-ответа
    """

    def __init__(self, orm_question: QuestionORM) -> None:
        self._question = orm_question

    @property
    def id(self):
        return self._question.id

    @property
    def title(self):
        return self._question.title

    @property
    def text(self):
        return self._question.text

    @property
    def order(self):
        return self._question.order

    def set_title(self, value: str) -> None:
        self._question.title = value

    def set_text(self, value: str) -> None:
        self._question.text = value

    def set_order(self, value: int) -> None:
        self._question.order = value

    def get_question_orm(self) -> QuestionORM:
        return self._question
