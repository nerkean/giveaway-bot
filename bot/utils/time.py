"""Работа со временем. Внутри бота все даты — aware-datetime в UTC."""
from datetime import datetime, timezone

DATETIME_INPUT_FORMAT = "%d.%m.%Y %H:%M"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def fmt_dt(value: datetime) -> str:
    """Формат для пользователя, всегда с явной пометкой (UTC)."""
    return ensure_utc(value).strftime("%d.%m.%Y %H:%M") + " (UTC)"


def parse_user_datetime(text: str) -> datetime | None:
    """Парсит 'ДД.ММ.ГГГГ ЧЧ:ММ' как время в UTC. None — если формат неверный."""
    try:
        return datetime.strptime(text.strip(), DATETIME_INPUT_FORMAT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def from_unix(value: int) -> datetime:
    return datetime.fromtimestamp(value, timezone.utc)
