"""Защита API от перегрузки: ограничение частоты на пользователя и ответ на непредвиденные ошибки."""
import logging
import time
from collections.abc import Awaitable, Callable

from aiohttp import BodyPartReader, web

from bot.i18n import t
from bot.web.auth import json_error

logger = logging.getLogger(__name__)
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]

CAPACITY = 60.0  # столько запросов можно сделать сразу
REFILL = 1.5  # и столько добавляется каждую секунду
WRITE_COST = 3.0  # действия дороже просмотра: за ними запросы в Telegram


class RateLimiter:
    """«Ведро» на каждого пользователя. Живёт в памяти: после перезапуска все начинают с полного."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._buckets: dict[int | str, tuple[float, float]] = {}

    def allow(self, key: int | str, cost: float) -> bool:
        now = self._clock()
        if len(self._buckets) > 10_000:  # полные вёдра можно забыть
            full = CAPACITY / REFILL
            self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < full}
        level, at = self._buckets.get(key, (CAPACITY, now))
        level = min(CAPACITY, level + (now - at) * REFILL)
        allowed = level >= cost
        self._buckets[key] = (level - cost if allowed else level, now)
        return allowed


LIMITER = web.AppKey("limiter", RateLimiter)


@web.middleware
async def errors_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Сбой в API — запись в лог (и уведомление админу) и понятный ответ вместо обрыва."""
    if not request.path.startswith("/api/"):
        return await handler(request)
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception:
        route = request.match_info.route.resource
        logger.exception("API error: %s %s", request.method, route.canonical if route else "?")
        return json_error(500, t(request.get("lang", "en"), "api.oops"))


@web.middleware
async def limit_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Стоит после проверки подписи: считаем по пользователю, а не по IP (за одним IP бывает целый город)."""
    user = request.get("user")
    if user and not request.app[LIMITER].allow(user.id, 1.0 if request.method == "GET" else WRITE_COST):
        response = json_error(429, t(request["lang"], "api.slow_down"))
        response.headers["Retry-After"] = "5"
        return response
    return await handler(request)


async def read_part(part: BodyPartReader, limit: int) -> bytes | None:
    """Содержимое файла из формы. None — больше limit: дальше не читаем, чтобы огромный файл не занял память."""
    data = bytearray()
    while chunk := await part.read_chunk(64 * 1024):
        data += chunk
        if len(data) > limit:
            return None
    return bytes(data)
