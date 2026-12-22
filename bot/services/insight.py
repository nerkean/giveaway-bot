"""Подробный анализ розыгрыша: сколько подписчиков он принёс и сколько из них осталось.

Кто открыл розыгрыш и на какие каналы ещё не был подписан, хранится в Visit. Через 30 дней после
окончания эти записи стираются, остаются только итоговые числа (Giveaway.insight).
"""
import asyncio
import logging
from datetime import timedelta
from typing import Any

from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway
from bot.services.subscription import SubStatus, get_member_status
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

RETENTION_AFTER = timedelta(days=7)
KEEP_VISITS = timedelta(days=30)
MAX_CHECKS = 2000  # больше — берём случайную часть: для доли этого достаточно
CHECK_DELAY = 0.1


async def collect(session: AsyncSession, giveaway: Giveaway) -> dict[str, Any]:
    """Сводка: сколько открыли, сколько вступили и сколько новых подписчиков у каждого канала."""
    if giveaway.insight is not None:
        return giveaway.insight
    opened, joined = await crud.count_visits(session, giveaway.id)
    gained = {str(chat_id): 0 for chat_id in giveaway.required_channels}
    for _, needed in await crud.joined_visits(session, giveaway.id):
        for chat_id in needed:
            if str(chat_id) in gained:
                gained[str(chat_id)] += 1
    return {"opened": opened, "joined": joined, "gained": gained}


async def _measure_retention(bot: Bot, giveaway: Giveaway) -> None:
    async with session_maker() as session:
        pairs = [(user_id, chat_id) for user_id, needed in await crud.joined_visits(session, giveaway.id)
                 for chat_id in needed]
    crud.shuffle(pairs)
    result: dict[str, list[int]] = {}
    for user_id, chat_id in pairs[:MAX_CHECKS]:
        status = await get_member_status(bot, chat_id, user_id)
        if status is not SubStatus.UNKNOWN:
            checked = result.setdefault(str(chat_id), [0, 0])
            checked[0] += 1
            checked[1] += status is SubStatus.SUBSCRIBED
        await asyncio.sleep(CHECK_DELAY)
    async with session_maker() as session:
        await crud.update_giveaway(session, giveaway.id, retention=result, retention_at=utcnow())
    logger.info("Giveaway #%s: retention measured on %s subscriptions", giveaway.id, len(pairs[:MAX_CHECKS]))


async def update_insights(bot: Bot) -> None:
    """Раз в час: через неделю считает оставшихся подписчиков, через месяц стирает записи о посещениях."""
    async with session_maker() as session:
        due = await crud.giveaways_for_retention(session, utcnow() - RETENTION_AFTER)
    for giveaway in due:
        await _measure_retention(bot, giveaway)
    async with session_maker() as session:
        for giveaway in await crud.giveaways_with_old_visits(session, utcnow() - KEEP_VISITS):
            await crud.close_visits(session, giveaway.id, await collect(session, giveaway))
