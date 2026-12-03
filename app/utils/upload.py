import os
import uuid
from io import BytesIO
from pathlib import Path
import aiofiles

from PIL import Image, ImageOps
from fastapi import UploadFile

from app.settings import UPLOAD_FOLDER, BASE_DIR

VIDEO_STORAGE_FOLDER = os.path.join(
    BASE_DIR,
    'storage',
    'videos'
)

MESSAGES_STORAGE_FOLDER = os.path.join(
    BASE_DIR,
    'storage',
    'messages'
)

RECEIPT_STORAGE_FOLDER = os.path.join(
    BASE_DIR,
    'storage',
    'receipts'
)

ALLOWED_EXTENSIONS_IMAGE = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".svg"
}

ALLOWED_EXTENSIONS_VIDEO = {
    ".mp4",
    ".mov",
}

ALLOWED_EXTENSIONS_FILE = {
    # Документы
    ".pdf",
    ".doc",
    ".docx",
    ".txt",
    ".rtf",

    # Таблицы
    ".xls",
    ".xlsx",
    ".csv",

    # Презентации
    ".ppt",
    ".pptx",

    # Архивы
    ".zip",
    ".rar",
    ".7z",

    # Изображения
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".svg"
}

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/svg+xml"
}
MAX_IMAGE_SIZE = 3 * 1024 * 1024  # 3 МВ
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 МВ
MAX_VIDEO_SIZE = 1024 * 1024 * 1024  # 1 GB


async def upload_photo(file: UploadFile, folder: str):
    """
    Обработка изображения из формы
    """

    if not file or not file.filename:
        return None

    if file.content_type not in ALLOWED_MIME_TYPES:
        return None

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS_IMAGE:
        return None

    contents = await file.read()
    if not contents or len(contents) > MAX_IMAGE_SIZE:
        return None

    if extension == ".svg":
        filename = f'{uuid.uuid4()}.svg'
        dir_path = os.path.join(UPLOAD_FOLDER, folder)
        os.makedirs(dir_path, exist_ok=True)
        file_path = os.path.join(dir_path, filename)

        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(contents)
    else:
        filename = f'{uuid.uuid4()}.webp'
        dir_path = os.path.join(UPLOAD_FOLDER, folder)
        os.makedirs(dir_path, exist_ok=True)
        file_path = os.path.join(dir_path, filename)

        try:
            image = Image.open(BytesIO(contents))
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")
            image.save(file_path, "WEBP")
        except Exception:
            return None

    return f'{folder}/{filename}'.replace('\\', '/')


async def upload_file(file: UploadFile, folder: str):
    """
    Обработка файла из формы
    """

    if not file or not file.filename:
        return None

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS_FILE:
        return None

    filename = f'{file.filename.split('.')[0].replace(' ', '_')}{extension}'

    dir_path = os.path.join(VIDEO_STORAGE_FOLDER, folder)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, filename)

    try:
        contents = await file.read()
        if not contents or len(contents) > MAX_FILE_SIZE:
            return None

        with open(file_path, 'wb') as f:
            f.write(contents)

    except (OSError, IOError):
        return None

    finally:
        await file.close()

    return f'{folder}/{filename}'.replace('\\', '/')


async def upload_video(video: UploadFile, folder: str):
    """
    Загрузка видео-файла из формы
    """

    if not video or not video.filename:
        return None

    extension = Path(video.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS_VIDEO:
        return None

    filename = f'{uuid.uuid4()}{extension}'

    dir_path = os.path.join(VIDEO_STORAGE_FOLDER, folder)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, filename)

    try:
        size = 0

        async with aiofiles.open(file_path, "wb") as out_file:

            while chunk := await video.read(1024 * 1024):
                size += len(chunk)

                if size > MAX_VIDEO_SIZE:
                    await video.close()

                    if os.path.exists(file_path):
                        os.remove(file_path)

                    return None

                await out_file.write(chunk)

    except (OSError, IOError):
        if os.path.exists(file_path):
            os.remove(file_path)

        return None

    finally:
        await video.close()

    return f'{folder}/{filename}'.replace('\\', '/')


async def upload_message_file(file: UploadFile, folder: str):
    """
    Загрузка файла-приложения из сообщения
    """

    if not file or not file.filename:
        return None

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS_FILE:
        return None

    filename = f'{uuid.uuid4()}{extension}'

    dir_path = os.path.join(MESSAGES_STORAGE_FOLDER, folder)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, filename)

    try:
        contents = await file.read()
        if not contents or len(contents) > MAX_FILE_SIZE:
            return None

        with open(file_path, 'wb') as f:
            f.write(contents)

    except (OSError, IOError):
        return None

    finally:
        await file.close()

    return f'{folder}/{filename}'.replace('\\', '/')


async def upload_receipt_file(file: UploadFile, folder: str):
    """
    Загрузка чека
    """

    if not file or not file.filename:
        return None

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS_FILE:
        return None

    filename = f'{uuid.uuid4()}{extension}'

    dir_path = os.path.join(RECEIPT_STORAGE_FOLDER, folder)
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, filename)

    try:
        contents = await file.read()
        if not contents or len(contents) > MAX_FILE_SIZE:
            return None

        with open(file_path, 'wb') as f:
            f.write(contents)

    except (OSError, IOError):
        return None

    finally:
        await file.close()

    return f'{folder}/{filename}'.replace('\\', '/')
