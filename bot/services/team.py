"""Совместные розыгрыши: организатор собирает каналы-партнёры, и пост выходит сразу у всех.

Пока партнёры собираются, розыгрыш в статусе gathering. Каждый партнёр сам открывает приглашение, выбирает
свой канал и решает, публиковать ли пост у себя. По кнопке организатора подписка на все каналы становится
условием, а у каждого поста своя ссылка — по ней видно, сколько людей привёл каждый канал.
"""
import html
import logging
from datetime import timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database import partners as db
from bot.database.engine import session_maker
from bot.database.models import Channel, Giveaway, GiveawayStatus, Partner
from bot.i18n import t
from bot.keyboards.inline import screen_kb
from bot.services import gifts, insight
from bot.services.antifraud import partner_code
from bot.services.billing import release_credit
from bot.services.giveaway_flow import MIN_DURATION, PublishError, post_text, send_post
from bot.services.giveaway_post import join_markup, send_rich
from bot.services.notify import send_letter
from bot.services.scheduler import notify_owner
from bot.utils.telegram import headline, post_link
from bot.utils.time import ensure_utc, fmt_dt, utcnow

logger = logging.getLogger(__name__)

MAX_PARTNERS = 10
WAIT_FOR = timedelta(days=31)


class TeamError(Exception):
    """Ключ текста ошибки из i18n."""


def room(giveaway: Giveaway, partners: int) -> int:
    """Сколько каналов ещё можно позвать. Бесплатно — в пределах обычного лимита каналов в условиях."""
    if giveaway.is_premium:
        return MAX_PARTNERS - partners
    return max(0, settings.free_required_channels_limit - len(giveaway.required_channels) - partners)


async def join(bot: Bot, session: AsyncSession, giveaway: Giveaway, channel: Channel, *, post: bool) -> Partner:
    """Партнёр соглашается участвовать своим каналом."""
    partners = await db.list_partners(session, giveaway.id)
    if giveaway.status != GiveawayStatus.GATHERING:
        raise TeamError("team.closed")
    if channel.channel_id in giveaway.required_channels or channel.channel_id in {p.channel_id for p in partners}:
        raise TeamError("team.already")
    if any(p.user_tg_id == channel.owner_tg_id for p in partners):
        raise TeamError("team.one_channel")
    if room(giveaway, len(partners)) < 1:
        raise TeamError("team.full")
    partner = await db.add_partner(session, giveaway.id, channel, post=post)
    if partner is None:
        raise TeamError("team.already")
    logger.info("Giveaway #%s: a partner channel joined", giveaway.id)
    lang = giveaway.lang or "ru"
    await notify_owner(bot, giveaway.owner_tg_id, t(
        lang, "team.joined", channel=html.escape(channel.title), count=len(partners) + 1), giveaway.id, lang, "win")
    return partner


async def leave(bot: Bot, session: AsyncSession, giveaway: Giveaway, *, partner_id: int | None = None, user_id: int | None = None) -> bool:
    """Партнёр передумал (user_id) или его убрал организатор (partner_id). Только до публикации."""
    if giveaway.status != GiveawayStatus.GATHERING:
        return False
    partner = await db.drop_partner(session, giveaway.id, partner_id=partner_id, user_tg_id=user_id)
    if partner is None:
        return False
    lang = giveaway.lang or "ru"
    if user_id is not None:
        await notify_owner(bot, giveaway.owner_tg_id, t(lang, "team.left", channel=html.escape(partner.title)), giveaway.id, lang, "sad")
    return True


async def launch(bot: Bot, giveaway_id: int) -> None:
    """Публикует совместный розыгрыш во всех каналах. TeamError или PublishError — если не вышло."""
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.GATHERING:
            raise TeamError("team.closed")
        lang, end_at = giveaway.lang or "ru", ensure_utc(giveaway.end_at)
        if end_at < utcnow() + max(MIN_DURATION, timedelta(minutes=5)):
            raise TeamError("team.end_past")
        partners = await db.list_partners(session, giveaway_id)
        own = list(giveaway.required_channels)
        required = [*own, *(p.channel_id for p in partners if p.channel_id not in own)]
        if not await crud.begin_publish(session, giveaway_id, end_at, GiveawayStatus.GATHERING):
            raise TeamError("team.closed")
        await crud.update_giveaway(session, giveaway_id, required_channels=required)
        giveaway = await crud.get_giveaway(session, giveaway_id)
        assert giveaway is not None
        try:
            await send_post(bot, session, giveaway)
        except PublishError:  # пост не вышел нигде: возвращаемся к сбору, ничего не потеряно
            await crud.update_giveaway(session, giveaway_id, required_channels=own)
            await crud.change_status(session, giveaway_id, GiveawayStatus.ACTIVE, GiveawayStatus.GATHERING)
            raise
        text = await post_text(bot, session, giveaway, bool(giveaway.photo_file_id))
    failed = []
    for partner in partners:
        link = None
        if partner.post:
            try:
                message = await send_rich(bot, partner.channel_id, text, photo=giveaway.photo_file_id,
                                          markup=await join_markup(bot, giveaway, 0, partner.id))
            except TelegramAPIError as error:
                logger.warning("Giveaway #%s: cannot post to a partner channel: %s", giveaway_id, error)
                failed.append(partner.title)
            else:
                async with session_maker() as session:
                    await db.set_messages(session, partner.id, message_id=message.message_id)
                link = post_link(partner.channel_id, message.message_id, partner.username)
        await _tell_partner(bot, giveaway, partner, "team.started" if link or not partner.post else "team.not_posted", link)
    logger.info("Giveaway #%s: published with %s partners", giveaway_id, len(partners))
    if failed:
        await notify_owner(bot, giveaway.owner_tg_id, t(
            lang, "team.some_failed", list=html.escape(", ".join(failed))), giveaway_id, lang, "check")


async def _tell_partner(bot: Bot, giveaway: Giveaway, partner: Partner, key: str, link: str | None = None) -> None:
    lang = giveaway.lang or "ru"
    try:
        await send_letter(
            bot, partner.user_tg_id, lang, "wave" if key == "team.started" else "check", key,
            screen_kb(lang, f"?p=c_{partner_code(giveaway.id)}", "kb.team"), title=html.escape(headline(giveaway.text, 80)),
            channel=html.escape(partner.title), end=fmt_dt(giveaway.end_at, giveaway.tz, lang), link=link or "")
    except TelegramAPIError as error:
        logger.info("A partner was not told: %s", error)


async def stats(session: AsyncSession, giveaway: Giveaway) -> dict[int, dict[str, int]]:
    """{id партнёра (0 — организатор): came — пришли из его поста, gained — новых подписок на его канал}."""
    came = await db.joined_by_source(session, giveaway.id)
    gained = (await insight.collect(session, giveaway))["gained"]
    rows = {0: {"came": came.get(0, 0), "gained": gained.get(str(giveaway.channel_id), 0)}}
    for partner in await db.list_partners(session, giveaway.id):
        rows[partner.id] = {"came": came.get(partner.id, 0), "gained": gained.get(str(partner.channel_id), 0)}
    return rows


async def partners_json(session: AsyncSession, giveaway: Giveaway) -> list[dict[str, Any]]:
    """Партнёры для страницы организатора."""
    partners = await db.list_partners(session, giveaway.id)
    if not partners:
        return []
    numbers = await stats(session, giveaway) if giveaway.message_id else {}
    return [{
        "id": p.id, "title": p.title, "username": p.username, "post": p.post, **numbers.get(p.id, {"came": 0, "gained": 0}),
        "post_url": post_link(p.channel_id, p.message_id, p.username) if p.message_id else None,
    } for p in partners]


async def expire(bot: Bot) -> None:
    """Сбор партнёров, о котором забыли на месяц: отменяем и возвращаем золотой пост."""
    async with session_maker() as session:
        stale = await db.stale_gatherings(session, utcnow() - WAIT_FOR)
        for giveaway in stale:
            if await crud.change_status(session, giveaway.id, GiveawayStatus.GATHERING, GiveawayStatus.CANCELLED):
                await release_credit(session, giveaway)
                await gifts.refund(bot, giveaway)
                lang = giveaway.lang or "ru"
                await notify_owner(bot, giveaway.owner_tg_id, t(
                    lang, "team.expired", title=html.escape(headline(giveaway.text, 80))), giveaway.id, lang, "sad")
