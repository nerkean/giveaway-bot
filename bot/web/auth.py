"""Проверка подписи Telegram у запросов Mini App (initData)."""
import time
from collections.abc import Awaitable, Callable

from aiogram.utils.web_app import WebAppInitData, safe_parse_webapp_init_data
from aiohttp import web

from bot.config import settings
from bot.i18n import LANGS, detect_lang

HEADER = "X-Telegram-Init-Data"
LANG_HEADER = "X-Klyaksa-Lang"
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


def json_error(status: int, message: str) -> web.Response:
    return web.json_response({"error": message}, status=status)


def verify_init_data(raw: str) -> WebAppInitData:
    """Проверяет HMAC-подпись и срок жизни initData. ValueError — если подпись неверна или устарела."""
    data = safe_parse_webapp_init_data(token=settings.bot_token.get_secret_value(), init_data=raw)
    if data.user is None:
        raise ValueError("no user")
    auth_ts = data.auth_date.timestamp()
    if time.time() - auth_ts > settings.webapp_auth_ttl:
        raise ValueError("expired")
    return data


@web.middleware
async def auth_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    """Все /api/* только с валидной подписью: request['user'] — пользователь, request['lang'] — его язык."""
    if not request.path.startswith("/api/"):
        return await handler(request)
    raw = request.headers.get(HEADER, "")
    try:
        data = verify_init_data(raw)
    except ValueError:
        return json_error(401, "unauthorized")
    assert data.user is not None
    request["user"] = data.user
    chosen = request.headers.get(LANG_HEADER)  # приложение говорит, на каком языке оно сейчас открыто
    request["lang"] = chosen if chosen in LANGS else detect_lang(data.user.language_code)
    return await handler(request)
