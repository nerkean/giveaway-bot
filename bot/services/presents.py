"""Подарочные ссылки: владелец бота создаёт их в панели и раздаёт админам каналов.

Кто открыл ссылку, может забрать золотой пост, пока не закончились места. В панели видно весь путь: сколько людей
открыли ссылку, забрали подарок, подключили канал и провели розыгрыш. Один человек берёт подарок по ссылке один раз,
а пока не использовал прежний, новый не получит: иначе посты копились бы у тех, кто их только собирает.
"""
import html
import logging
import re
import secrets
from collections.abc import Sequence
from typing import Any, NamedTuple

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.models import (
    Channel,
    Giveaway,
    GoldLink,
    GoldVisit,
    Payment,
    PayStatus,
    User,
)
from bot.i18n import t
from bot.services import billing
from bot.services.afisha import ADMIN_LANG
from bot.utils.telegram import user_mention
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # без похожих букв: ссылку иногда набирают руками
MAX_PLACES = 1000
MAX_LINKS = 200
TELL_UP_TO = 5  # о каждом подарке по личной ссылке владельцу пишем, о массовых — нет
PEOPLE = 50


class Gift(NamedTuple):
    """Что видит человек: ready — можно забрать, mine — уже его, busy — сначала нужно потратить прежний, over — закончились."""

    state: str
    used: bool = False


def param(code: str) -> str:
    return f"gift_{code}"


def parse(code: str) -> str | None:
    return code if re.fullmatch(f"[{ALPHABET}]{{6,16}}", code) else None


def _charge(link_id: int, user_id: int) -> str:
    return f"link:{link_id}:{user_id}"


async def create(session: AsyncSession, name: str, places: int) -> GoldLink:
    link = GoldLink(code="".join(secrets.choice(ALPHABET) for _ in range(10)), name=name, places=places, taken=0, closed=False)
    session.add(link)
    await session.commit()
    return link


async def find(session: AsyncSession, code: str) -> GoldLink | None:
    if parse(code) is None:
        return None
    return await session.scalar(select(GoldLink).where(GoldLink.code == code).execution_options(populate_existing=True))


async def _visit(session: AsyncSession, link: GoldLink, user_id: int) -> GoldVisit:
    query = select(GoldVisit).where(GoldVisit.link_id == link.id, GoldVisit.user_tg_id == user_id)
    visit = await session.scalar(query.execution_options(populate_existing=True))
    if visit is None:
        session.add(GoldVisit(link_id=link.id, user_tg_id=user_id))
        try:
            await session.commit()
        except IntegrityError:  # открыли ссылку дважды в один миг
            await session.rollback()
        visit = await session.scalar(query)
        assert visit is not None
    return visit


async def _give(session: AsyncSession, link_id: int, user_id: int) -> bool:
    """Кладёт человеку золотой пост. Повторный вызов ничего не меняет. True — подарок уже потрачен."""
    charge = _charge(link_id, user_id)
    await billing.record_payment(session, user_id=user_id, kind=billing.POST, stars=0, charge_id=charge, paid_at=utcnow())
    return await session.scalar(select(Payment.status).where(Payment.charge_id == charge)) != PayStatus.PAID


async def look(session: AsyncSession, link: GoldLink, user_id: int) -> Gift:
    """Человек открыл ссылку."""
    link_id = link.id
    visit = await _visit(session, link, user_id)
    if visit.claimed_at:
        return Gift("mine", await _give(session, link_id, user_id))
    if link.closed or link.taken >= link.places:
        return Gift("over")
    waiting = await session.scalar(select(Payment.id).where(
        Payment.user_tg_id == user_id, Payment.kind == billing.POST, Payment.status == PayStatus.PAID,
        Payment.charge_id.like("link:%")).limit(1))
    return Gift("busy" if waiting else "ready")


async def claim(session: AsyncSession, link: GoldLink, user_id: int) -> Gift:
    """Человек нажал «Забрать». Лишним подарок не достанется, даже если нажали одновременно."""
    link_id = link.id
    now = await look(session, link, user_id)
    if now.state != "ready":
        return now
    place = await session.execute(update(GoldLink).where(
        GoldLink.id == link_id, GoldLink.closed.is_(False), GoldLink.taken < GoldLink.places).values(taken=GoldLink.taken + 1))
    mine = await session.execute(update(GoldVisit).where(
        GoldVisit.link_id == link_id, GoldVisit.user_tg_id == user_id, GoldVisit.claimed_at.is_(None)).values(claimed_at=utcnow()))
    if not place.rowcount or not mine.rowcount:  # type: ignore[attr-defined]
        await session.rollback()
        fresh = await session.get(GoldLink, link_id, populate_existing=True)
        assert fresh is not None
        return await look(session, fresh, user_id)
    await session.commit()
    await _give(session, link_id, user_id)
    logger.info("A golden post is claimed by gift link #%s", link_id)
    return Gift("mine")


async def tell_owner(bot: Bot, link: GoldLink, user_id: int, username: str | None) -> None:
    if link.places > TELL_UP_TO:
        return
    text = t(ADMIN_LANG, "present.taken", who=user_mention(user_id, username, ADMIN_LANG), name=html.escape(link.name),
             left=max(0, link.places - link.taken))
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, text, disable_notification=True)
        except TelegramAPIError as error:
            logger.info("An admin was not told about a claimed gift: %s", error)


async def summary(session: AsyncSession, skip: Sequence[int] = ()) -> list[dict[str, Any]]:
    """Все ссылки с их путём. Проведённым считаем розыгрыш, который вышел после того, как человек открыл ссылку."""
    links = list(await session.scalars(select(GoldLink).order_by(GoldLink.closed, GoldLink.id.desc()).limit(MAX_LINKS)))
    posted = (select(func.count(Giveaway.id)).where(
        Giveaway.owner_tg_id == GoldVisit.user_tg_id, Giveaway.message_id.is_not(None), Giveaway.created_at >= GoldVisit.at)
        .correlate(GoldVisit).scalar_subquery())
    has_channel = GoldVisit.user_tg_id.in_(select(Channel.owner_tg_id))
    rows = (await session.execute(
        select(GoldVisit, User.username, User.first_name, has_channel, posted)
        .outerjoin(User, User.tg_id == GoldVisit.user_tg_id)
        .where(GoldVisit.link_id.in_([link.id for link in links]), GoldVisit.user_tg_id.not_in(skip)).order_by(GoldVisit.at.desc()))).all()
    people: dict[int, list[dict[str, Any]]] = {}
    for visit, username, name, channel, count in rows:
        step = "out" if count else "channel" if channel else "took" if visit.claimed_at else "came"
        people.setdefault(visit.link_id, []).append({
            "id": visit.user_tg_id, "username": username, "name": name, "step": step, "took": visit.claimed_at is not None,
            "channel": bool(channel), "out": bool(count), "at": ensure_utc(visit.at).isoformat()})
    result = []
    for link in links:
        who = people.get(link.id, [])
        result.append({
            "id": link.id, "code": link.code, "name": link.name, "places": link.places, "taken": link.taken, "closed": link.closed,
            "created_at": ensure_utc(link.created_at).isoformat(),
            "path": [len(who), sum(p["took"] for p in who), sum(p["channel"] for p in who), sum(p["out"] for p in who)],
            "people": [{key: p[key] for key in ("id", "username", "name", "step", "at")} for p in who[:PEOPLE]]})
    return result
