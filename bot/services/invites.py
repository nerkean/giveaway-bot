"""«Пригласи организатора»: оба получают по золотому посту, когда новичок проведёт первый розыгрыш.

Награда приходит только за настоящий розыгрыш: хотя бы MIN_PEOPLE участников и канал, где есть живые
подписчики и который не подключён у самого пригласившего. Иначе посты можно было бы «печатать» самому себе.
"""
import hmac
import logging
import re
from datetime import timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import (
    Channel,
    Giveaway,
    GiveawayStatus,
    Payment,
    PayStatus,
    User,
)
from bot.i18n import t
from bot.keyboards.inline import screen_kb
from bot.services import billing
from bot.services.antifraud import sign
from bot.utils import mascot
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

MIN_PEOPLE = 10  # участников в первом розыгрыше
MIN_MEMBERS = 50  # подписчиков в канале
MONTHLY = 10  # больше наград за месяц одному человеку не даём


def code_for(user: User) -> str:
    return f"{user.id}-{sign('organizer', str(user.id))[:10]}"


async def inviter(session: AsyncSession, code: str) -> User | None:
    match = re.fullmatch(r"([0-9]{1,9})-([0-9a-f]{10})", code)
    if match is None or not hmac.compare_digest(match[2], sign("organizer", match[1])[:10]):
        return None
    return await session.get(User, int(match[1]))


async def accept(session: AsyncSession, user_id: int, code: str) -> bool:
    """Запоминает, кто позвал. Работает, пока у человека не было ни одного розыгрыша."""
    host = await inviter(session, code)
    if host is None or host.tg_id == user_id:
        return False
    if await session.scalar(select(Giveaway.id).where(Giveaway.owner_tg_id == user_id).limit(1)) is not None:
        return False
    result = await session.execute(update(User).where(
        User.tg_id == user_id, User.invited_by.is_(None)).values(invited_by=host.tg_id))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


def _charge(guest: int, who: int) -> str:
    return f"invite:{guest}:{who}"


async def _rewarded(session: AsyncSession, host: int) -> int:
    return int(await session.scalar(select(func.count(Payment.id)).where(
        Payment.user_tg_id == host, Payment.charge_id.like(f"invite:%:{host}"),
        Payment.created_at > utcnow() - timedelta(days=30))) or 0)


async def reward(bot: Bot, giveaway: Giveaway) -> bool:
    """После итогов: если это первый настоящий розыгрыш приглашённого, дарит обоим по золотому посту."""
    guest = giveaway.owner_tg_id
    async with session_maker() as session:
        user = await crud.get_user(session, guest)
        if user is None or user.invited_by is None or giveaway.status != GiveawayStatus.FINISHED:
            return False
        host = user.invited_by
        if await session.scalar(select(Payment.id).where(Payment.charge_id == _charge(guest, guest))) is not None:
            return False
        if await crud.count_participants(session, giveaway.id) < MIN_PEOPLE or await crud.get_user(session, host) is None:
            return False
        shared = await session.scalar(select(Channel.id).where(
            Channel.channel_id == giveaway.channel_id, Channel.owner_tg_id == host))
        if shared is not None or await _rewarded(session, host) >= MONTHLY:
            return False
    try:
        if await bot.get_chat_member_count(giveaway.channel_id) < MIN_MEMBERS:
            return False
    except TelegramAPIError as error:
        logger.info("Cannot count the subscribers for an invitation: %s", error)
        return False
    async with session_maker() as session:
        for who in (host, guest):
            await billing.record_payment(
                session, user_id=who, kind=billing.POST, stars=0, charge_id=_charge(guest, who), paid_at=utcnow())
    logger.info("An invitation is rewarded")
    for who, key in ((host, "invite.host"), (guest, "invite.guest")):
        lang = giveaway.lang or "ru"
        try:
            await mascot.send(bot, who, "win", t(lang, key), screen_kb(lang, "?p=new", "kb.create"))
        except TelegramAPIError as error:
            logger.info("An invitation reward was not announced: %s", error)
    return True


async def summary(session: AsyncSession, user: User) -> dict[str, Any]:
    """Сколько человек пришло по ссылке и сколько золотых постов это принесло."""
    came = int(await session.scalar(select(func.count(User.id)).where(User.invited_by == user.tg_id)) or 0)
    earned = int(await session.scalar(select(func.count(Payment.id)).where(
        Payment.user_tg_id == user.tg_id, Payment.charge_id.like(f"invite:%:{user.tg_id}"),
        Payment.charge_id != _charge(user.tg_id, user.tg_id))) or 0)
    own = await session.scalar(select(Payment.status).where(Payment.charge_id == _charge(user.tg_id, user.tg_id)))
    return {"code": code_for(user), "came": came, "earned": earned, "need": MIN_PEOPLE, "members": MIN_MEMBERS,
            "invited": user.invited_by is not None, "gifted": own in (PayStatus.PAID, PayStatus.HELD, PayStatus.USED)}
