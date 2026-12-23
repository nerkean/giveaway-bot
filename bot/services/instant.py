"""Мгновенные призы: участник стирает чернила и сразу видит, выиграл ли промокод.

Результат решает маяк drand, как и основные итоги. В момент нажатия бот называет номер будущего раунда,
поэтому подогнать исход не может ни он, ни организатор: выигрывает тот, у кого
SHA-256("<число раунда>:<билет>:instant") делится на odds. Проверка — на странице verify.html.
"""
import asyncio
import hashlib
import logging
import secrets
from collections import OrderedDict
from datetime import timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database import play as db
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant, Scratch
from bot.i18n import t
from bot.keyboards.inline import winner_kb
from bot.services import fairness
from bot.services.antifraud import giveaway_code, giveaway_lock
from bot.utils import mascot
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

ODDS = (3, 5, 10, 20, 50)
MAX_CODES, CODE_MAX = 300, 300
AHEAD = timedelta(seconds=1.5)  # чтобы номер раунда дошёл до человека раньше, чем станет известно число
_known: OrderedDict[int, str] = OrderedDict()  # числа недавних раундов: в один раунд стирают многие
_fetching: dict[int, asyncio.Task[fairness.Beacon]] = {}


def parse(raw: Any) -> dict[str, Any] | None:
    """{codes: [...], odds: N}. ValueError("instant") — если данные не те."""
    if not raw:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("codes"), list) or raw.get("odds") not in ODDS:
        raise ValueError("instant")
    codes = [code.strip() for code in raw["codes"] if isinstance(code, str) and code.strip()]
    if not codes:
        return None
    if len(codes) > MAX_CODES or any(len(code) > CODE_MAX for code in codes):
        raise ValueError("instant")
    return {"codes": codes, "odds": raw["odds"]}


def wins(randomness: str, ticket: str, odds: int) -> bool:
    return int(hashlib.sha256(f"{randomness}:{ticket}:instant".encode()).hexdigest(), 16) % odds == 0


async def _randomness(number: int) -> str:
    """Число раунда. Одновременные запросы ждут одну загрузку. BeaconUnavailable — маяк не ответил."""
    if number not in _known:
        task = _fetching.get(number)
        if task is None or task.get_loop() is not asyncio.get_running_loop():
            task = _fetching[number] = asyncio.create_task(fairness.fetch_beacon(number))
        try:
            _known[number] = (await asyncio.shield(task)).randomness
        finally:
            if task.done():
                _fetching.pop(number, None)
        while len(_known) > 200:
            _known.popitem(last=False)
    return _known[number]


async def start(session: AsyncSession, giveaway: Giveaway, person: Participant) -> Scratch | None:
    """Человек начал стирать. None — призы уже закончились или розыгрыш закрыт."""
    if found := await db.get_scratch(session, giveaway.id, person.user_tg_id):
        return found
    assert giveaway.instant and person.ticket
    if giveaway.status != GiveawayStatus.ACTIVE or await db.prizes_given(session, giveaway.id) >= len(giveaway.instant["codes"]):
        return None
    return await db.start_scratch(session, giveaway.id, person.user_tg_id, person.ticket, fairness.round_after(utcnow() + AHEAD))


async def reveal(giveaway: Giveaway, scratch: Scratch, *, patience: float = 7) -> Scratch:
    """Узнаёт результат, если раунд уже вышел. Маяк молчит — scratch возвращается без результата."""
    if scratch.won is not None or not giveaway.instant:
        return scratch
    if fairness.round_time(scratch.round) > utcnow().timestamp() + patience:
        return scratch
    number = scratch.round
    try:
        randomness = await asyncio.wait_for(_randomness(number), patience)
    except (TimeoutError, fairness.BeaconUnavailable):
        if utcnow() - ensure_utc(scratch.created_at) < fairness.GIVE_UP_AFTER:
            return scratch
        logger.error("drand is unavailable, an instant prize is decided by the bot's own randomness")
        randomness, number = secrets.token_hex(32), 0  # нулевой раунд на странице проверки значит «без маяка»
    async with giveaway_lock(giveaway.id), session_maker() as session:
        fresh = await db.get_scratch(session, giveaway.id, scratch.user_tg_id)
        if fresh is None or fresh.won is not None:
            return fresh or scratch
        won, code = wins(randomness, fresh.ticket, giveaway.instant["odds"]), None
        if won:
            given = await db.prizes_given(session, giveaway.id)
            code = giveaway.instant["codes"][given] if given < len(giveaway.instant["codes"]) else None
        await db.open_scratch(session, fresh.id, randomness, won=won, code=code, number=number)
        opened = await db.get_scratch(session, giveaway.id, scratch.user_tg_id)
    assert opened is not None
    logger.info("Giveaway #%s: an instant prize is %s", giveaway.id, "won" if code else "not won")
    return opened


def state(giveaway: Giveaway, scratch: Scratch | None, given: int, *, joined: bool) -> dict[str, Any] | None:
    """Для страницы участника: new | waiting | won | lost | missed (выиграл, но призы кончились) | over."""
    if not giveaway.instant:
        return None
    total = len(giveaway.instant["codes"])
    if scratch is None:
        name = "over" if given >= total or giveaway.status != GiveawayStatus.ACTIVE else "new"
    elif scratch.won is None:
        name = "waiting"
    else:
        name = "won" if scratch.code else "missed" if scratch.won else "lost"
    return {"state": name, "total": total, "left": max(0, total - given), "odds": giveaway.instant["odds"], "joined": joined,
            "code": scratch.code if scratch else None, "round": scratch.round if scratch else None}


async def open_forgotten(bot: Bot) -> None:
    """Раз в минуту: человек начал стирать и закрыл приложение. Узнаём результат за него и пишем, если выиграл."""
    async with session_maker() as session:
        waiting = await db.waiting_scratches(session, utcnow() - timedelta(minutes=1))
    for scratch in waiting:
        async with session_maker() as session:
            giveaway = await crud.get_giveaway(session, scratch.giveaway_id)
        if giveaway is None or (await reveal(giveaway, scratch)).code is None:
            continue
        async with session_maker() as session:
            person = await crud.get_participant(session, giveaway.id, scratch.user_tg_id)
        lang = (person.notify_lang if person else None) or giveaway.lang or "ru"
        try:
            await mascot.send(bot, scratch.user_tg_id, "win", t(lang, "instant.letter"),
                              winner_kb(lang, giveaway_code(giveaway.id), claim=True))
        except TelegramAPIError as error:
            logger.info("An instant winner was not told: %s", error)

