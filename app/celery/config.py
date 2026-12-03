import os
from celery import Celery
from celery.schedules import crontab

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = os.getenv("REDIS_PORT", 6379)

celery_app = Celery(
    "worker",
    broker=f"redis://{REDIS_HOST}:{REDIS_PORT}/0",
    backend=f"redis://{REDIS_HOST}:{REDIS_PORT}/0",
)

celery_app.autodiscover_tasks([
    "app.celery.tasks"
])

celery_app.conf.beat_schedule = {

    # "cleanup-temp-files": {
    #     "task": "app.celery.tasks.cleanup.cleanup_temp_files",
    #     "schedule": crontab(hour=3, minute=0),
    #     "schedule": 10.0, // Каждые 10 секунд
    #       crontab(hour=3, minute=0) // Каждый день в 03:00
    #       crontab(minute="*/5") // Каждые 5 минут
    #       crontab(day_of_week=1) // Каждый понедельник
    #       crontab() // Каждую минуту
    # },
    "clear_tokens": {
        "task": "app.celery.tasks.clear_tokens.clear_tokens",
        "schedule": crontab(minute='0', hour='0')
    },
    "check_subscribe": {
        "task": "app.celery.tasks.check_subscribe.check_subscribe",
        "schedule": crontab(minute='0', hour='0')
    }

}
