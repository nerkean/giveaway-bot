"""Настройки приложения из переменных окружения / файла .env."""
from typing import Annotated, Any

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: SecretStr
    database_url: str = "sqlite+aiosqlite:///./bot.db"
    # NoDecode: принимаем "1,2,3" вместо JSON-списка.
    admin_ids: Annotated[list[int], NoDecode] = []

    free_required_channels_limit: int = 2
    max_winners: int = 100
    # Минимальный интервал (сек) между обновлениями счётчика на кнопке одного поста.
    counter_update_interval: float = 3.0
    broadcast_delay: float = 0.05
    log_level: str = "INFO"
    # Необязательно: HTTP(S)-прокси для запросов к Telegram, например http://user:pass@host:port
    proxy_url: str | None = None
    # Публичный HTTPS-адрес Mini App (например, GitHub Pages). Пусто — создание только в чате.
    webapp_url: str | None = None
    # Встроенный веб-сервер: страницы Mini App (/app/) и API для них (/api/). WEB_PORT=0 — выключить.
    web_host: str = "0.0.0.0"
    # PORT и RENDER_EXTERNAL_URL хостинг Render задаёт сам.
    web_port: int = Field(8080, validation_alias=AliasChoices("WEB_PORT", "PORT"))
    # Публичный HTTPS-адрес этого веб-сервера (ngrok, домен хостинга). Включает полноценный Mini App.
    public_url: str | None = Field(None, validation_alias=AliasChoices("PUBLIC_URL", "RENDER_EXTERNAL_URL"))
    # Получать сообщения через вебхук на PUBLIC_URL вместо опроса Telegram. Нужен хостингам, которые
    # усыпляют сервис без входящих запросов: сообщение Telegram его разбудит.
    use_webhook: bool = False
    # Заголовок с IP посетителя, если его ставит сам хостинг (Render за Cloudflare — CF-Connecting-IP).
    client_ip_header: str | None = None
    # Цены в звёздах Telegram: золотой пост и подписка на 30 дней.
    price_post: int = Field(50, ge=1, le=10_000)
    price_subscription: int = Field(150, ge=1, le=10_000)
    price_brand: int = Field(450, ge=1, le=10_000)  # «Свои чернила»: золотой месяц и оформление под бренд
    # То же на год, одним платежом. Telegram сам продлевает только 30-дневные подписки. Продажу включают в панели владельца.
    price_year: int = Field(1200, ge=1, le=10_000)
    price_brand_year: int = Field(3600, ge=1, le=10_000)
    # Подарки Telegram победителям: комиссия сервиса в процентах и предел одного счёта в звёздах.
    gifts_enabled: bool = True
    gift_fee_percent: int = Field(10, ge=0, le=100)
    gift_limit: int = Field(5000, ge=15, le=10_000)
    # Каждую ночь присылать администраторам копию базы (services/backup.py).
    backup_enabled: bool = True
    # Пароль на копию. Без него файл из чата прочитает любой, к кому он попал. Потеряете пароль — копии не открыть.
    backup_password: SecretStr | None = None
    # Контакт для вопросов о данных (@username или почта): показывается в /privacy и на странице о данных.
    support_contact: str | None = None
    # Сколько секунд действительна подпись Telegram у запросов Mini App.
    webapp_auth_ttl: int = 86400

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, value: str) -> str:
        """Хостинги выдают адрес вида postgres://… — дописываем асинхронный драйвер."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+asyncpg://" + value.removeprefix(prefix)
        return value

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value: Any) -> Any:
        if value is None or value == "":
            return []
        if isinstance(value, int):
            return [value]
        if isinstance(value, str):
            return [int(part) for part in value.replace(";", ",").split(",") if part.strip()]
        return value

    @property
    def mini_app_url(self) -> str | None:
        """Адрес Mini App: свой веб-сервер, если задан PUBLIC_URL, иначе статичная страница WEBAPP_URL."""
        if self.public_url:
            return self.public_url.rstrip("/") + "/app/"
        return self.webapp_url


settings = Settings()  # type: ignore[call-arg]


def backup_password() -> str:
    """Пустая строка — копия без пароля."""
    return settings.backup_password.get_secret_value().strip() if settings.backup_password else ""
