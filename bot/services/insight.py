"""Подробный анализ золотых розыгрышей: сколько подписчиков пришло, кто они и сколько осталось.

Кто открыл розыгрыш и на какие каналы ещё не был подписан, хранится в Visit. Через 31 день после
окончания эти записи стираются, остаются только итоговые числа (Giveaway.insight).
"""
import asyncio
import logging
from collections import Counter
from datetime import timedelta
from statistics import median
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway
from bot.i18n import t
from bot.keyboards.inline import insight_kb
from bot.services.subscription import SubStatus, get_member_status
from bot.utils import mascot
from bot.utils.telegram import headline
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

RETENTION_DAYS = (1, 7, 30)  # когда считаем оставшихся подписчиков
REPORT_DAY = 7  # об этом замере пишем организатору
KEEP_VISITS = timedelta(days=31)
MAX_CHECKS = 2000  # больше — берём случайную часть: для доли этого достаточно
CHECK_DELAY = 0.1


async def collect(session: AsyncSession, giveaway: Giveaway) -> dict[str, Any]:
    """Всё, что известно из посещений: путь до участия, новые подписки по каналам, аудитория."""
    if giveaway.insight is not None:
        return giveaway.insight
    rows = await crud.visits_with_joins(session, giveaway.id)
    gained: dict[str, int] = {str(chat_id): 0 for chat_id in giveaway.required_channels}
    langs: Counter[str] = Counter()
    ready = joined = premium = 0
    waits = []
    for visit, joined_at in rows:
        ready += bool(visit.ready or joined_at)
        if joined_at is None:
            continue
        joined += 1
        premium += bool(visit.tg_premium)
        langs[visit.lang or "?"] += 1
        waits.append((joined_at - visit.created_at).total_seconds())
        for chat_id in visit.needed:
            if str(chat_id) in gained:
                gained[str(chat_id)] += 1
    langs.pop("?", None)
    return {
        "opened": len(rows), "ready": ready, "joined": joined, "gained": gained,
        "langs": dict(langs.most_common(6)), "tg_premium": premium,
        "median_sec": round(median(waits)) if waits else None,
    }


def stages(giveaway: Giveaway) -> dict[str, dict[str, list[int]]]:
    """{день: {канал: [проверено, осталось]}}. Первые версии хранили только замер через неделю."""
    data: dict[str, Any] = giveaway.retention or {}
    if data and all(isinstance(value, list) for value in data.values()):
        return {"7": data}
    return data


def _due(giveaway: Giveaway) -> int | None:
    """Какой замер пора сделать. Пропущенные прошлые дни не навёрстываем: момент уже ушёл."""
    if giveaway.closed_at is None:
        return None
    passed = [day for day in RETENTION_DAYS if giveaway.closed_at + timedelta(days=day) <= utcnow()]
    return passed[-1] if passed and str(passed[-1]) not in stages(giveaway) else None


async def _measure(bot: Bot, giveaway: Giveaway, day: int) -> None:
    async with session_maker() as session:
        pairs = [(user_id, chat_id) for user_id, needed in await crud.joined_visits(session, giveaway.id)
                 for chat_id in needed]
        gained = sum((await collect(session, giveaway))["gained"].values())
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
        await crud.update_giveaway(
            session, giveaway.id, retention={**stages(giveaway), str(day): result}, retention_at=utcnow())
    logger.info("Giveaway #%s: retention after %s days measured", giveaway.id, day)
    total = sum(value[0] for value in result.values())
    if day == REPORT_DAY and total:
        stayed = round(sum(value[1] for value in result.values()) / total * 100)
        lang = giveaway.lang or "ru"
        text = t(lang, "insight.report", title=headline(giveaway.text, 60), gained=gained, stayed=stayed)
        try:
            await mascot.send(bot, giveaway.owner_tg_id, "win" if stayed >= 60 else "hero", text,
                              insight_kb(lang, giveaway.id))
        except TelegramAPIError as error:
            logger.info("The weekly report was not delivered: %s", error)


async def update_insights(bot: Bot) -> None:
    """Регулярно: замеряет оставшихся подписчиков, а через месяц стирает записи о посещениях."""
    async with session_maker() as session:
        waiting = await crud.giveaways_for_retention(session, utcnow() - timedelta(days=RETENTION_DAYS[0]))
    for giveaway in waiting:
        if day := _due(giveaway):
            await _measure(bot, giveaway, day)
    async with session_maker() as session:
        for giveaway in await crud.giveaways_with_old_visits(session, utcnow() - KEEP_VISITS):
            await crud.close_visits(session, giveaway.id, await collect(session, giveaway))
