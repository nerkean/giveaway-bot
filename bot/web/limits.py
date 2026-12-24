"""Защита API от перегрузки: ограничение частоты на пользователя и ответ на непредвиденные ошибки."""
import logging
import time
from collections.abc import Awaitable, Callable

from aiohttp import BodyPartReader, web

from bot.i18n import t
from bot.services.antifraud import client_ip
from bot.web.auth import json_error

logger = logging.getLogger(__name__)
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]

CAPACITY = 60.0  # столько запросов можно сделать сразу
REFILL = 1.5  # и столько добавляется каждую секунду
WRITE_COST = 3.0  # действия дороже просмотра: за ними запросы в Telegram


class RateLimiter:
    """«Ведро» на каждого пользователя. Живёт в памяти: после перезапуска все начинают с полного."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, capacity: float = CAPACITY, refill: float = REFILL) -> None:
        self._clock, self._capacity, self._refill = clock, capacity, refill
        self._buckets: dict[int | str, tuple[float, float]] = {}

    def allow(self, key: int | str, cost: float) -> bool:
        now = self._clock()
        if len(self._buckets) > 10_000:  # полные вёдра можно забыть
            full = self._capacity / self._refill
            self._buckets = {k: v for k, v in self._buckets.items() if now - v[1] < full}
        level, at = self._buckets.get(key, (self._capacity, now))
        level = min(self._capacity, level + (now - at) * self._refill)
        allowed = level >= max(cost, 1.0)
        self._buckets[key] = (level - cost if allowed else level, now)
        return allowed


LIMITER = web.AppKey("limiter", RateLimiter)
STRANGERS = web.AppKey("strangers", RateLimiter)  # неудачные запросы без входа, по IP
OPEN = ("/logo/", "/card/", "/gift/", "/verify/", "/live/")  # адреса, которые работают без входа
MISS_CAPACITY, MISS_REFILL = 60.0, 1.0


@web.middleware
async def strangers_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Кто подбирает подписи и коды, получает 429. Считаем только промахи: за одним IP бывают сотни обычных зрителей."""
    guess = request.path.startswith("/api/")
    if not guess and not request.path.startswith(OPEN):
        return await handler(request)
    ip = client_ip(request.remote, request.headers.get("X-Forwarded-For")) or "local"
    limiter = request.app[STRANGERS]
    # Эфир не закрываем: его смотрят многие сразу, а неверный код стоит серверу одну проверку подписи.
    if not guess and not request.path.startswith("/live/") and not limiter.allow(ip, 0.0):
        return json_error(429, "slow down")
    response = await handler(request)
    if response.status == (401 if guess else 404) and not limiter.allow(ip, 1.0):
        return json_error(429, "slow down")
    return response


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
