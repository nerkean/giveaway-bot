"""Личные сообщения участникам, которые попросили сообщить об итогах.

Первым бот писать не может, поэтому согласие берётся в Mini App (requestWriteAccess) и сразу
проверяется приветственным сообщением. Язык участника хранится в Participant.notify_lang.
"""
import asyncio
import logging
from collections.abc import Iterable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

from bot.config import settings
from bot.i18n import t
from bot.utils import mascot

logger = logging.getLogger(__name__)

# (кому, язык, поза Кляксы, ключ текста)
Letter = tuple[int, str, str, str]
_tasks: set[asyncio.Task[None]] = set()  # держим ссылки, чтобы задачи не собрал GC


async def _deliver(bot: Bot, letters: list[Letter], link: str) -> None:
    sent = 0
    for user_id, lang, mood, key in letters:
        for _ in range(3):
            try:
                await mascot.send(bot, user_id, mood, t(lang, key, link=link))
                sent += 1
                break
            except TelegramRetryAfter as error:
                await asyncio.sleep(error.retry_after)
            except TelegramAPIError as error:  # заблокировал бота — ничего страшного
                logger.info("Result was not delivered: %s", error)
                break
        await asyncio.sleep(settings.broadcast_delay)
    logger.info("Results delivered to %s of %s participants", sent, len(letters))


def send_letters(bot: Bot, letters: Iterable[Letter], link: str) -> None:
    """Рассылает в фоне: итоги в канале не ждут, пока дойдут личные сообщения."""
    items = list(letters)
    if items:
        task = asyncio.create_task(_deliver(bot, items, link))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
