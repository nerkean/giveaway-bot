"""Прямой эфир: победителей все видят одновременно, на общем экране с барабаном.

Победители уже выбраны и записаны, но до show_at их не отдаёт ни одна страница. Потом идёт показ с одинаковым
для всех расписанием (timing), и только после него итоги выходят в канал. Если бот перезапустили посреди
показа, он дождётся его конца по show_at и продолжит. Зрители и лапки живут в памяти: терять их не жалко.
"""
import asyncio
import logging
import time
from collections.abc import Sequence
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant, Stage
from bot.i18n import t
from bot.keyboards.inline import live_kb
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

LEAD = 5.0  # столько секунд есть у телефонов, чтобы узнать о начале показа
INTRO, EACH, OUTRO = 7.0, 6.0, 4.0  # число маяка, каждый победитель, общий поклон
SOLO = 5  # столько победителей объявляем по одному, остальных — одной группой в начале
CALL_BEFORE = timedelta(minutes=10)
WATCHING = 15.0  # секунд без запросов — зритель ушёл


def timing(winners: int) -> dict[str, float | int]:
    """Расписание показа. Клиенты считают по нему сами, поэтому у всех всё происходит одновременно."""
    solo, group = min(winners, SOLO), int(winners > SOLO)
    return {"intro": INTRO, "each": EACH, "solo": solo, "group": group, "total": INTRO + EACH * (solo + group) + OUTRO if winners else 0.0}


class Hall:
    """Зрительный зал одного эфира."""

    def __init__(self) -> None:
        self.seen: dict[str, float] = {}
        self.paws = 0

    def enter(self, viewer: str) -> int:
        now = time.monotonic()
        if viewer and (viewer in self.seen or len(self.seen) < 5000):
            self.seen[viewer] = now
        self.seen = {key: at for key, at in self.seen.items() if now - at < WATCHING}
        return len(self.seen)


_halls: dict[int, Hall] = {}


def hall(giveaway_id: int) -> Hall:
    if giveaway_id not in _halls and len(_halls) > 200:
        _halls.pop(next(iter(_halls)))
    return _halls.setdefault(giveaway_id, Hall())


def masked(username: str | None, user_id: int) -> str:
    """Имя для барабана: участник узнает себя, а посторонние — нет."""
    if username:
        return f"@{username[:2]}•••{username[-1]}" if len(username) > 4 else f"@{username[:1]}•••"
    return f"•••{user_id % 100:02d}"


def phase(giveaway: Giveaway, winners: int, now: datetime | None = None) -> str:
    """wait — идёт приём, draw — ждём число маяка, show — показ, done — всё, cancelled."""
    now = now or utcnow()
    if giveaway.status == GiveawayStatus.CANCELLED:
        return "cancelled"
    if giveaway.status != GiveawayStatus.FINISHED:
        return "wait"
    if giveaway.stage == Stage.DRAWING or (giveaway.is_drawing and giveaway.show_at is None):
        return "draw"
    if giveaway.show_at and now < ensure_utc(giveaway.show_at) + timedelta(seconds=float(timing(winners)["total"])):
        return "show" if now >= ensure_utc(giveaway.show_at) else "draw"
    return "done"


async def hold_show(giveaway: Giveaway, winners: Sequence[Participant]) -> None:
    """Назначает начало показа и ждёт, пока он закончится. После перезапуска ждёт только остаток."""
    if not winners:
        return
    if giveaway.show_at is None:
        giveaway.show_at = utcnow() + timedelta(seconds=LEAD)
        async with session_maker() as session:
            await crud.update_giveaway(session, giveaway.id, show_at=giveaway.show_at)
        logger.info("Giveaway #%s: the live show begins", giveaway.id)
    end = ensure_utc(giveaway.show_at) + timedelta(seconds=float(timing(len(winners))["total"]))
    await asyncio.sleep(max(0.0, (end - utcnow()).total_seconds()))


async def call_viewers(bot: Bot) -> None:
    """Раз в минуту: незадолго до конца зовёт канал на эфир. Один раз."""
    from bot.services.giveaway_post import live_link, reply_everywhere
    from bot.services.golden import fmt_left

    async with session_maker() as session:
        soon = await crud.lives_to_call(session, utcnow() + CALL_BEFORE)
    for giveaway in soon:
        left = (ensure_utc(giveaway.end_at) - utcnow()).total_seconds()
        async with session_maker() as session:
            if not await crud.claim_live_call(session, giveaway.id):
                continue
        if left < 40 or ensure_utc(giveaway.end_at) - ensure_utc(giveaway.created_at) < CALL_BEFORE * 1.5:
            continue  # уже почти началось или розыгрыш совсем короткий: пост ещё у всех перед глазами
        lang = giveaway.lang or "ru"
        button = live_kb(lang, await live_link(bot, giveaway.id))

        async def markup(_: int | None, button: InlineKeyboardMarkup = button) -> InlineKeyboardMarkup:
            return button

        await reply_everywhere(bot, giveaway, t(lang, "live.soon", left=fmt_left(lang, left)), markup)
