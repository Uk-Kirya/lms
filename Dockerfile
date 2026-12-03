FROM python:3.12-slim

WORKDIR /app

# Устанавливаем системные пакеты
RUN apt-get update && \
    apt-get install -y \
    build-essential \
    libpq-dev \
    gcc \
    libffi-dev \
    libssl-dev \
    ffmpeg && \
    apt-get clean

# Обновляем pip
RUN pip install --upgrade pip setuptools wheel uv

# Копируем проект
COPY . .

# Синхронизируем зависимости через UV
RUN uv sync

# Делаем entrypoint исполняемым
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Стандартная команда запуска контейнера
ENTRYPOINT ["/entrypoint.sh"]

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
