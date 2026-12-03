from app.models import Message as MessageModel


class MessageDomain:
    """
    Доменная часть Сообщения
    """

    def __init__(self, orm_message: MessageModel) -> None:
        self._message = orm_message

    @property
    def id(self):
        return self._message.id

    @property
    def text(self):
        return self._message.text

    @property
    def video_id(self):
        return self._message.video_id

    @property
    def user_id(self):
        return self._message.user_id

    @property
    def created_at(self):
        return self._message.created_at

    def set_text(self, value: str) -> None:
        self._message.text = value

    def get_message_orm(self) -> MessageModel:
        return self._message
