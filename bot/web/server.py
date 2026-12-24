"""Встроенный веб-сервер: страницы Mini App (/app/) и API (/api/) в одном процессе с ботом."""
import hashlib
import hmac
import html
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web

from bot.config import settings
from bot.services.fairness import HOSTS
from bot.web.admin_api import routes as admin_routes
from bot.web.afisha_api import routes as afisha_routes
from bot.web.api import routes as api_routes
from bot.web.auth import auth_middleware
from bot.web.care_api import routes as care_routes
from bot.web.join_api import routes as join_routes
from bot.web.limits import (
    LIMITER,
    MISS_CAPACITY,
    MISS_REFILL,
    STRANGERS,
    RateLimiter,
    errors_middleware,
    limit_middleware,
    strangers_middleware,
)
from bot.web.live_api import routes as live_routes
from bot.web.play_api import routes as play_routes
from bot.web.studio_api import routes as studio_routes
from bot.web.team_api import routes as team_routes

logger = logging.getLogger(__name__)

WEBAPP_DIR = Path(__file__).resolve().parents[2] / "webapp"
WEBHOOK_PATH = "/telegram/webhook"
NO_CACHE = {"Cache-Control": "no-cache"}
# Чужой код на странице не запустится, а открыть её внутри себя может только Telegram.
POLICY = "; ".join((
    "default-src 'self'", "script-src 'self' https://telegram.org", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com", "img-src 'self' data: blob: https:", "media-src 'self' data: blob:",
    "connect-src 'self' blob: " + " ".join(HOSTS), "object-src 'none'", "base-uri 'none'", "form-action 'self'",
    "frame-ancestors 'self' https://telegram.org https://*.telegram.org"))
SAFE_HEADERS = {
    "Content-Security-Policy": POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin",
    "Strict-Transport-Security": "max-age=31536000",
}


async def _index(_: web.Request) -> web.FileResponse:
    # index.html без кэша: Telegram иначе долго показывает старую версию Mini App.
    return web.FileResponse(WEBAPP_DIR / "index.html", headers=NO_CACHE)


def contact_html(contact: str) -> str:
    """@username и почта — ссылкой, остальное — просто текстом."""
    safe = html.escape(contact)
    if contact.startswith("@"):
        return f'<a href="https://t.me/{safe[1:]}">{safe}</a>'
    return f'<a href="mailto:{safe}">{safe}</a>' if "@" in contact else safe


async def _legal(request: web.Request) -> web.Response:
    """Страницы о данных и об условиях оплаты: подставляем контакт из настроек."""
    page = (WEBAPP_DIR / request.path.rsplit("/", 1)[1]).read_text(encoding="utf-8")
    if settings.support_contact:
        link = contact_html(settings.support_contact)
        page = page.replace("<!--contact-ru-->", f"<h2>Вопросы</h2>\n<p>Пиши: {link}</p>")
        page = page.replace("<!--contact-en-->", f"<h2>Questions</h2>\n<p>Contact: {link}</p>")
    return web.Response(text=page, content_type="text/html")


async def _no_stale_assets(request: web.Request, response: web.StreamResponse) -> None:
    """app.js и app.css браузер каждый раз сверяет с сервером: иначе новая страница получит старый код."""
    if request.path.startswith("/app/"):
        response.headers.setdefault("Cache-Control", "no-cache")


async def _safe_headers(_: web.Request, response: web.StreamResponse) -> None:
    for name, value in SAFE_HEADERS.items():
        response.headers.setdefault(name, value)
    response.headers["Server"] = "Klyaksa"  # версии программ посторонним знать незачем


async def _root(_: web.Request) -> web.Response:
    raise web.HTTPFound("/app/")


async def _health(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def webhook_secret() -> str:
    """Telegram присылает этот секрет в заголовке: так видно, что запрос пришёл от него."""
    return hmac.new(settings.bot_token.get_secret_value().encode(), b"klyaksa-webhook", hashlib.sha256).hexdigest()


def create_app(bot: Bot, dp: Dispatcher | None = None) -> web.Application:
    """dp — принимать обновления Telegram через вебхук."""
    app = web.Application(middlewares=[errors_middleware, strangers_middleware, auth_middleware, limit_middleware], client_max_size=12 * 1024 * 1024)
    app["bot"] = bot
    app[LIMITER] = RateLimiter()
    app[STRANGERS] = RateLimiter(capacity=MISS_CAPACITY, refill=MISS_REFILL)
    app.on_response_prepare.append(_no_stale_assets)
    app.on_response_prepare.append(_safe_headers)
    app.router.add_get("/", _root)
    app.router.add_get("/health", _health)
    app.router.add_get("/app", _root)
    app.router.add_get("/app/", _index)
    app.router.add_get("/app/privacy.html", _legal)
    app.router.add_get("/app/terms.html", _legal)
    app.router.add_static("/app/", WEBAPP_DIR, show_index=False)
    app.add_routes(api_routes)
    app.add_routes(join_routes)
    app.add_routes(play_routes)
    app.add_routes(team_routes)
    app.add_routes(studio_routes)
    app.add_routes(live_routes)
    app.add_routes(afisha_routes)
    app.add_routes(admin_routes)
    app.add_routes(care_routes)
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
