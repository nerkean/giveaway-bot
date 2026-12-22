"""Встроенный веб-сервер: страницы Mini App (/app/) и API (/api/) в одном процессе с ботом."""
import hashlib
import hmac
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web

from bot.config import settings
from bot.web.api import routes as api_routes
from bot.web.auth import auth_middleware
from bot.web.join_api import routes as join_routes

logger = logging.getLogger(__name__)

WEBAPP_DIR = Path(__file__).resolve().parents[2] / "webapp"
WEBHOOK_PATH = "/telegram/webhook"
NO_CACHE = {"Cache-Control": "no-cache"}


async def _index(_: web.Request) -> web.FileResponse:
    # index.html без кэша: Telegram иначе долго показывает старую версию Mini App.
    return web.FileResponse(WEBAPP_DIR / "index.html", headers=NO_CACHE)


async def _no_stale_assets(request: web.Request, response: web.StreamResponse) -> None:
    """app.js и app.css браузер каждый раз сверяет с сервером: иначе новая страница получит старый код."""
    if request.path.startswith("/app/"):
        response.headers.setdefault("Cache-Control", "no-cache")


async def _root(_: web.Request) -> web.Response:
    raise web.HTTPFound("/app/")


async def _health(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def webhook_secret() -> str:
    """Telegram присылает этот секрет в заголовке: так видно, что запрос пришёл от него."""
    return hmac.new(settings.bot_token.get_secret_value().encode(), b"klyaksa-webhook", hashlib.sha256).hexdigest()


def create_app(bot: Bot, dp: Dispatcher | None = None) -> web.Application:
    """dp — принимать обновления Telegram через вебхук."""
    app = web.Application(middlewares=[auth_middleware], client_max_size=12 * 1024 * 1024)
    app["bot"] = bot
    app.on_response_prepare.append(_no_stale_assets)
    app.router.add_get("/", _root)
    app.router.add_get("/health", _health)
    app.router.add_get("/app", _root)
    app.router.add_get("/app/", _index)
    app.router.add_static("/app/", WEBAPP_DIR, show_index=False)
    app.add_routes(api_routes)
    app.add_routes(join_routes)
    if dp is not None:
        SimpleRequestHandler(dp, bot, secret_token=webhook_secret()).register(app, path=WEBHOOK_PATH)
    return app


async def start_web(bot: Bot, dp: Dispatcher | None = None) -> web.AppRunner | None:
    if not settings.web_port:
        return None
    runner = web.AppRunner(create_app(bot, dp), access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, settings.web_host, settings.web_port)
    await site.start()
    logger.info("Web server on %s:%s (public: %s)", settings.web_host, settings.web_port, settings.public_url or "—")
    return runner
