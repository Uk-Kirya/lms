from app.models import Notification as NotificationModel


class NotificationDomain:
    """
    Доменная часть Уведомления
    """

    def __init__(self, orm_notification: NotificationModel) -> None:
        self._notification = orm_notification

    @property
    def id(self):
        return self._notification.id

    @property
    def type(self):
        return self._notification.type

    @property
    def link(self):
        return self._notification.link

    @property
    def user_id(self):
        return self._notification.user_id

    @property
    def created_at(self):
        return self._notification.created_at

    @property
    def is_read(self):
        return self._notification.is_read

    def set_link(self, value: str) -> None:
        self._notification.text = value

    def set_type(self, value: str) -> None:
        self._notification.type = value

    def set_user_id(self, value: int) -> None:
        self._notification.user_id = value

    def set_is_red(self, value: bool) -> None:
        self._notification.is_read = value

    def get_notification_orm(self) -> NotificationModel:
        return self._notification
