"""Личные сообщения участникам, которые попросили сообщить об итогах.

Первым бот писать не может, поэтому согласие берётся в Mini App (requestWriteAccess) и сразу
проверяется приветственным сообщением. Язык участника хранится в Participant.notify_lang.
Кому уже написали, отмечено в Participant.notified: после перезапуска рассылка продолжится с того же места.
"""
import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
)

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.i18n import t
from bot.utils import mascot

logger = logging.getLogger(__name__)


async def send_letter(bot: Bot, user_id: int, lang: str, mood: str, key: str, link: str) -> bool:
    """False — человек сообщение не получит (например, заблокировал бота). Нет связи — TelegramNetworkError."""
    for _ in range(3):
        try:
            await mascot.send(bot, user_id, mood, t(lang, key, link=link))
            return True
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except TelegramNetworkError:
            raise
        except TelegramAPIError as error:
            logger.info("Result was not delivered: %s", error)
            return False
    return False


async def send_result_letters(bot: Bot, giveaway_id: int, link: str) -> None:
    sent = total = 0
    while True:
        async with session_maker() as session:
            batch = await crud.list_unnotified(session, giveaway_id, limit=100)
        if not batch:
            break
        for p in batch:
            mood, key = ("win", "letter.won") if p.is_winner else ("hero", "letter.lost")
            sent += await send_letter(bot, p.user_tg_id, p.notify_lang or "en", mood, key, link)
            total += 1
            async with session_maker() as session:
                await crud.mark_notified(session, p.id)
            await asyncio.sleep(settings.broadcast_delay)
    if total:
        logger.info("Giveaway #%s: results delivered to %s of %s participants", giveaway_id, sent, total)
