from pydantic_settings import BaseSettings, SettingsConfigDict
from urllib.parse import quote_plus
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")


class Settings(BaseSettings):
    app_name: str = "LosPlatform"
    debug: bool = True

    SECRET_KEY: str
    SESSION_TTL: int
    SESSION_TTL_ABSOLUTE: int
    SESSION_TTL_POLICY: int

    WEBSITE_URL: str

    TRUSTED_PROXY_IPS: str
    ALLOWED_HOSTS: str

    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int

    MAIL_USERNAME: str
    MAIL_PASSWORD: str
    MAIL_FROM: str
    MAIL_PORT: int
    MAIL_SERVER: str
    MAIL_FROM_NAME: str
    MAIL_STARTTLS: bool
    MAIL_SSL_TLS: bool
    USE_CREDENTIALS: bool
    VALIDATE_CERTS: bool

    DEMO: bool
    MODE: str

    CURRENCY: str

    ACCOUNT_ID_YOOKASSA: str
    SECRET_KEY_YOOKASSA: str

    TIMEOUT: int

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
    )

    @property
    def database_url(self) -> str:
        password = quote_plus(self.POSTGRES_PASSWORD)
        return (
            f"postgresql+asyncpg://"
            f"{self.POSTGRES_USER}:{password}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/"
            f"{self.POSTGRES_DB}"
        )


settings = Settings()
