"""Кнопка слева от поля ввода, которая открывает приложение.

Подпись у Telegram одна на всех, поэтому общая кнопка — по-русски, а тем, у кого Telegram на другом языке,
бот ставит личную. В личной кнопке записан адрес приложения: если он сменился, при запуске обновляем их все.
"""
import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    MenuButtonCommands,
    MenuButtonDefault,
    MenuButtonWebApp,
    WebAppInfo,
)
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.engine import session_maker
from bot.database.models import User
from bot.i18n import t

logger = logging.getLogger(__name__)

COMMON_LANG, PERSONAL_LANG = "ru", "en"
_refused: set[int] = set()  # не получилось поставить: до перезапуска больше не пробуем


def app_address() -> str | None:
    return settings.public_url.rstrip("/") + "/app/" if settings.public_url else None


def _button(lang: str, url: str) -> MenuButtonWebApp:
    return MenuButtonWebApp(text=t(lang, "menu.app"), web_app=WebAppInfo(url=url))


async def setup(bot: Bot) -> None:
    """Общая кнопка: приложение, а без публичного адреса — список команд."""
    url = app_address()
    await bot.set_chat_menu_button(menu_button=_button(COMMON_LANG, url) if url else MenuButtonCommands())


async def fit(bot: Bot, session: AsyncSession, user: User, lang: str, *, wrote: bool = False) -> None:
    """Ставит человеку кнопку на его языке. Обычно делать нечего: общая подходит или личная уже стоит.

    wrote — человек только что написал боту, поэтому прошлый отказ Telegram уже не считается.
    """
    if wrote:
        _refused.discard(user.tg_id)
    url = app_address() if lang == PERSONAL_LANG else None
    if user.menu_url == url or user.tg_id in _refused or not settings.public_url:
        return
    try:
        await bot.set_chat_menu_button(chat_id=user.tg_id, menu_button=_button(PERSONAL_LANG, url) if url else MenuButtonDefault())
    except TelegramAPIError as error:  # например, человек ещё ни разу не писал боту
        _refused.add(user.tg_id)
        logger.info("Cannot set a personal menu button: %s", error)
        return
    await _remember(session, user.tg_id, url)


async def _remember(session: AsyncSession, tg_id: int, url: str | None) -> None:
    await session.execute(update(User).where(User.tg_id == tg_id).values(menu_url=url))
    await session.commit()


async def refresh_old(bot: Bot) -> None:
    """Адрес приложения сменился (переезд, свой домен): личные кнопки ведут на старый — меняем."""
    url = app_address()
    async with session_maker() as session:
        old = list(await session.scalars(select(User.tg_id).where(User.menu_url.is_not(None), User.menu_url != (url or ""))))
    for tg_id in old:
        kept = url
        try:
            await bot.set_chat_menu_button(chat_id=tg_id, menu_button=_button(PERSONAL_LANG, url) if url else MenuButtonDefault())
        except TelegramAPIError as error:  # заблокировал бота: вернётся — поставим заново
            logger.info("Cannot refresh a personal menu button: %s", error)
            kept = None
        async with session_maker() as session:
            await _remember(session, tg_id, kept)
        await asyncio.sleep(settings.broadcast_delay)
    if old:
        logger.info("Personal menu buttons refreshed: %s", len(old))
