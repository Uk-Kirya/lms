from app.models import Video as VideoORM


class VideoDomain:
    """
    Доменная часть Видео-записи
    """

    def __init__(self, orm_video: VideoORM) -> None:
        self._video = orm_video

    @property
    def id(self):
        return self._video.id

    @property
    def title(self):
        return self._video.title

    @property
    def cover(self):
        return self._video.cover

    @property
    def file(self):
        return self._video.file

    @property
    def video(self):
        return self._video.video

    @property
    def duration(self):
        return self._video.duration

    @property
    def category(self):
        return self._video.category

    @property
    def text(self):
        return self._video.text

    @property
    def order(self):
        return self._video.order

    @property
    def is_active(self):
        return self._video.is_active

    @property
    def slug(self):
        return self._video.slug

    def set_title(self, value: str) -> None:
        self._video.title = value

    def set_cover(self, value: str) -> None:
        self._video.cover = value

    def set_file(self, value: str) -> None:
        self._video.file = value

    def set_video(self, value: str) -> None:
        self._video.video = value

    def set_duration(self, value: int) -> None:
        self._video.duration = value

    def set_category(self, value: str) -> None:
        self._video.category = value

    def set_text(self, value: str) -> None:
        self._video.text = value

    def set_order(self, value: int) -> None:
        self._video.order = value

    def activate_video(self, value: bool) -> None:
        self._video.is_active = value

    def get_video_orm(self) -> VideoORM:
        return self._video
