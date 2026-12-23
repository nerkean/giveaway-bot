"""Точка входа: python -m bot.main"""
import asyncio
import contextlib
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    ErrorEvent,
    MenuButtonCommands,
    MenuButtonWebApp,
    WebAppInfo,
)

from bot.config import settings
from bot.database.engine import dispose_db, init_db, session_maker
from bot.handlers import get_routers
from bot.i18n import t
from bot.middlewares import DbSessionMiddleware, LanguageMiddleware
from bot.services.alerts import setup_alerts
from bot.services.giveaway_post import counter_updater, results_updater
from bot.services.scheduler import (
    close_background,
    restore_jobs,
    scheduler,
    start_scheduler,
)
from bot.web.server import WEBHOOK_PATH, start_web, webhook_secret

logger = logging.getLogger("bot")


def setup_logging() -> None:
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
    )
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)


async def on_error(event: ErrorEvent) -> bool:
    logger.exception("Unhandled error while processing update %s", event.update.update_id, exc_info=event.exception)
    return True


async def setup_menu_button(bot: Bot) -> None:
    """Кнопка «Открыть» слева от поля ввода: запускает Mini App, если у бота есть публичный адрес."""
    if settings.public_url:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Klyaksa", web_app=WebAppInfo(url=settings.public_url.rstrip("/") + "/app/"))
        )
    else:
        await bot.set_chat_menu_button(menu_button=MenuButtonCommands())


def create_dispatcher() -> Dispatcher:
    """Диспетчер со всеми middleware и роутерами (используется и в тестах)."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(DbSessionMiddleware(session_maker))
    dp.update.middleware(LanguageMiddleware())
    dp.errors.register(on_error)
    dp.include_routers(*get_routers())
    return dp


async def run_webhook(bot: Bot, dp: Dispatcher) -> None:
    """Регистрирует вебхук и ждёт остановки. При выходе вебхук не снимаем: он разбудит бота на хостинге."""
    assert settings.public_url
    await bot.set_webhook(
        settings.public_url.rstrip("/") + WEBHOOK_PATH,
        secret_token=webhook_secret(),
        allowed_updates=dp.resolve_used_update_types(),
    )
    logger.info("Webhook is set, waiting for updates")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):  # Windows
            loop.add_signal_handler(sig, stop.set)
    await stop.wait()


async def main() -> None:
    setup_logging()
    await init_db()

    session = AiohttpSession(proxy=settings.proxy_url) if settings.proxy_url else None
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
    dp = create_dispatcher()
    alerts = setup_alerts(bot)

    me = await bot.me()
    logger.info("Starting bot @%s (id=%s), admins: %s", me.username, me.id, settings.admin_ids)

    # Меню команд: английское по умолчанию, русское для русскоязычного интерфейса Telegram.
    for lang_code, lang in ((None, "en"), ("ru", "ru")):
        await bot.set_my_commands(
            [
                BotCommand(command="start", description=t(lang, "cmd.start")),
                BotCommand(command="new", description=t(lang, "cmd.new")),
                BotCommand(command="my", description=t(lang, "cmd.my")),
                BotCommand(command="channels", description=t(lang, "cmd.channels")),
                BotCommand(command="gold", description=t(lang, "cmd.premium")),
                BotCommand(command="paysupport", description=t(lang, "cmd.paysupport")),
                BotCommand(command="privacy", description=t(lang, "cmd.privacy")),
                BotCommand(command="cancel", description=t(lang, "cmd.cancel")),
            ],
            language_code=lang_code,
        )

    # Планировщик стартует внутри работающего event loop, затем восстанавливаем задачи из БД.
    start_scheduler(bot)
    await restore_jobs(bot)

    if settings.use_webhook and not (settings.public_url and settings.web_port):
        raise SystemExit("USE_WEBHOOK=true requires PUBLIC_URL and WEB_PORT")
    web_runner = await start_web(bot, dp if settings.use_webhook else None)
    await setup_menu_button(bot)

    try:
        if settings.use_webhook:
            await run_webhook(bot, dp)
        else:
            await bot.delete_webhook()  # остался от хостинга — иначе опрос не заработает
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        if web_runner:
            await web_runner.cleanup()
        logger.info("Shutting down…")
        scheduler.shutdown(wait=False)
        await close_background()
        await counter_updater.close()
        await results_updater.close()
        if alerts:
            await alerts.aclose()
        await bot.session.close()
        await dispose_db()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
