"""Личные сообщения: победителям и тем участникам, которые попросили сообщить об итогах.

Первым бот писать не может, поэтому согласие берётся в Mini App (requestWriteAccess) и сразу
проверяется приветственным сообщением. Язык участника хранится в Participant.notify_lang.
Победителям пишем в любом случае: кто хоть раз открывал бота, сообщение получит.
Кому уже написали, отмечено в Participant.notified: после перезапуска рассылка продолжится с того же места.
"""
import asyncio
import html
import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardMarkup

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, Participant
from bot.i18n import t
from bot.keyboards.inline import winner_kb
from bot.services.antifraud import giveaway_code
from bot.services.giveaway_post import prize_for
from bot.utils import mascot
from bot.utils.time import fmt_dt

logger = logging.getLogger(__name__)


async def _send(bot: Bot, user_id: int, mood: str, text: str, markup: InlineKeyboardMarkup | None) -> bool:
    """False — человек сообщение не получит (например, заблокировал бота). Нет связи — TelegramNetworkError."""
    for _ in range(3):
        try:
            await mascot.send(bot, user_id, mood, text, markup)
            return True
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except TelegramNetworkError:
            raise
        except TelegramAPIError as error:
            logger.info("A letter was not delivered: %s", error)
            return False
    return False


async def send_letter(
    bot: Bot, user_id: int, lang: str, mood: str, key: str, markup: InlineKeyboardMarkup | None = None, **values: Any
) -> bool:
    return await _send(bot, user_id, mood, t(lang, key, **values), markup)


def prize_code(giveaway: Giveaway, place: int | None) -> str | None:
    """Промокод для этого места, если организатор его положил."""
    codes = giveaway.codes or []
    return codes[place - 1] if place and place <= len(codes) else None


async def send_winner_letter(bot: Bot, giveaway: Giveaway, winner: Participant, link: str) -> bool:
    """«Ты победил!»: приз и что делать дальше. Сам промокод не пишем: его показывает приложение."""
    lang = winner.notify_lang or giveaway.lang or "ru"
    prize, code = prize_for(giveaway, winner.place or 1), prize_code(giveaway, winner.place)
    parts = [t(lang, "letter.won")]
    if prize:
        parts.append(t(lang, "letter.prize", prize=html.escape(prize)))
    if winner.claim_until:
        parts.append(t(lang, "letter.claim", until=fmt_dt(winner.claim_until, giveaway.tz, lang)))
    else:
        parts.append(t(lang, "letter.code" if code else "letter.contact"))
    parts.append(t(lang, "letter.link", link=link))
    markup = winner_kb(lang, giveaway_code(giveaway.id), claim=bool(winner.claim_until or code))
    return await _send(bot, winner.user_tg_id, "win", "\n\n".join(parts), markup)


async def send_result_letters(bot: Bot, giveaway_id: int, link: str) -> None:
    sent = total = 0
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None:
        return
    while True:
        async with session_maker() as session:
            batch = await crud.list_unnotified(session, giveaway_id, limit=100)
        if not batch:
            break
        for p in batch:
            if p.is_winner:
                sent += await send_winner_letter(bot, giveaway, p, link)
            else:
                sent += await send_letter(bot, p.user_tg_id, p.notify_lang or "en", "hero", "letter.lost", link=link)
            total += 1
            async with session_maker() as session:
                await crud.mark_notified(session, p.id)
            await asyncio.sleep(settings.broadcast_delay)
    if total:
        logger.info("Giveaway #%s: results delivered to %s of %s people", giveaway_id, sent, total)
