"""Работа со временем. Внутри бота все даты — aware-datetime в UTC, людям показываем их часовой пояс."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

DATETIME_INPUT_FORMAT = "%d.%m.%Y %H:%M"
DEFAULT_TZ = "Europe/Moscow"

# Пояса, из которых выбирает организатор: название города по-русски и по-английски.
# Киев — под старым именем: его знают и новые, и старые телефоны.
ZONES: dict[str, tuple[str, str]] = {
    "Europe/Moscow": ("Москва", "Moscow"),
    "Europe/Kaliningrad": ("Калининград", "Kaliningrad"),
    "Europe/Samara": ("Самара", "Samara"),
    "Asia/Yekaterinburg": ("Екатеринбург", "Yekaterinburg"),
    "Asia/Omsk": ("Омск", "Omsk"),
    "Asia/Novosibirsk": ("Новосибирск", "Novosibirsk"),
    "Asia/Krasnoyarsk": ("Красноярск", "Krasnoyarsk"),
    "Asia/Irkutsk": ("Иркутск", "Irkutsk"),
    "Asia/Yakutsk": ("Якутск", "Yakutsk"),
    "Asia/Vladivostok": ("Владивосток", "Vladivostok"),
    "Asia/Magadan": ("Магадан", "Magadan"),
    "Asia/Kamchatka": ("Камчатка", "Kamchatka"),
    "Europe/Kiev": ("Киев", "Kyiv"),
    "Europe/Minsk": ("Минск", "Minsk"),
    "Europe/Chisinau": ("Кишинёв", "Chisinau"),
    "Asia/Almaty": ("Алматы", "Almaty"),
    "Asia/Tashkent": ("Ташкент", "Tashkent"),
    "Asia/Bishkek": ("Бишкек", "Bishkek"),
    "Asia/Dushanbe": ("Душанбе", "Dushanbe"),
    "Asia/Ashgabat": ("Ашхабад", "Ashgabat"),
    "Asia/Baku": ("Баку", "Baku"),
    "Asia/Tbilisi": ("Тбилиси", "Tbilisi"),
    "Asia/Yerevan": ("Ереван", "Yerevan"),
    "Europe/Istanbul": ("Стамбул", "Istanbul"),
    "Europe/Berlin": ("Берлин", "Berlin"),
    "Europe/Warsaw": ("Варшава", "Warsaw"),
    "Europe/Paris": ("Париж", "Paris"),
    "Europe/Madrid": ("Мадрид", "Madrid"),
    "Europe/Athens": ("Афины", "Athens"),
    "Europe/London": ("Лондон", "London"),
    "Africa/Lagos": ("Лагос", "Lagos"),
    "Africa/Cairo": ("Каир", "Cairo"),
    "Asia/Dubai": ("Дубай", "Dubai"),
    "Asia/Jerusalem": ("Иерусалим", "Jerusalem"),
    "Asia/Kolkata": ("Дели", "Delhi"),
    "Asia/Karachi": ("Карачи", "Karachi"),
    "Asia/Dhaka": ("Дакка", "Dhaka"),
    "Asia/Jakarta": ("Джакарта", "Jakarta"),
    "Asia/Singapore": ("Сингапур", "Singapore"),
    "Asia/Tokyo": ("Токио", "Tokyo"),
    "Australia/Sydney": ("Сидней", "Sydney"),
    "America/New_York": ("Нью-Йорк", "New York"),
    "America/Chicago": ("Чикаго", "Chicago"),
    "America/Denver": ("Денвер", "Denver"),
    "America/Los_Angeles": ("Лос-Анджелес", "Los Angeles"),
    "America/Sao_Paulo": ("Сан-Паулу", "São Paulo"),
    "UTC": ("UTC", "UTC"),
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def zone(name: str | None) -> ZoneInfo:
    """Незнакомый пояс (например, из старой записи) не должен ломать пост: тогда берём московский."""
    return ZoneInfo(name if name in ZONES else DEFAULT_TZ)


def utc_offset(name: str | None, moment: datetime) -> str:
    """Смещение на этот момент: «UTC+5», «UTC+5:30»."""
    delta = moment.astimezone(zone(name)).utcoffset()
    minutes = int(delta.total_seconds() // 60) if delta else 0
    hours, rest = divmod(abs(minutes), 60)
    if not minutes:
        return "UTC"
    return f"UTC{'+' if minutes > 0 else '−'}{hours}" + (f":{rest:02d}" if rest else "")


def zone_label(name: str | None, moment: datetime, lang: str = "ru") -> str:
    """Подпись к времени: «МСК», «Екатеринбург, UTC+5», «UTC»."""
    name = name if name in ZONES else DEFAULT_TZ
    if name == DEFAULT_TZ:
        return "МСК" if lang == "ru" else "MSK"
    offset, city = utc_offset(name, moment), ZONES[name][lang != "ru"]
    return offset if name == "UTC" else f"{city}, {offset}"


def fmt_dt(value: datetime, tz: str | None = None, lang: str = "ru") -> str:
    """Дата и время в поясе организатора, всегда с подписью, чей это пояс."""
    value = ensure_utc(value)
    local = value.astimezone(zone(tz))
    return f"{local.strftime(DATETIME_INPUT_FORMAT)} ({zone_label(tz, value, lang)})"


def tg_time(value: datetime, tz: str | None = None, lang: str = "ru") -> str:
    """То же для поста: в новых Telegram по нажатию каждый увидит это время в своём поясе."""
    return f'<tg-time unix="{int(ensure_utc(value).timestamp())}">{fmt_dt(value, tz, lang)}</tg-time>'


def parse_user_datetime(text: str, tz: str | None = None) -> datetime | None:
    """Парсит 'ДД.ММ.ГГГГ ЧЧ:ММ' как время в поясе человека. None — если формат неверный."""
    try:
        local = datetime.strptime(text.strip(), DATETIME_INPUT_FORMAT)
    except ValueError:
        return None
    return local.replace(tzinfo=zone(tz)).astimezone(timezone.utc)


def from_unix(value: int) -> datetime:
    return datetime.fromtimestamp(value, timezone.utc)
