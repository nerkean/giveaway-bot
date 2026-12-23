"""Афиша: общая страница приложения, где люди находят розыгрыши, а каналы — новых подписчиков.

Попасть туда можно только по желанию организатора и после проверки администратором бота (ADMIN_IDS):
ему приходит сообщение с кнопками, а вся очередь видна в панели владельца. Если текст одобренного
розыгрыша изменили или на него пожаловались HIDE_AFTER человек, он уходит на повторную проверку.
"""
import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Listing
from bot.i18n import t
from bot.keyboards.inline import insight_kb, review_kb
from bot.utils import mascot
from bot.utils.telegram import headline, post_link, truncate, user_mention, visible_text

logger = logging.getLogger(__name__)

HIDE_AFTER = 3  # столько жалоб убирают розыгрыш из афиши до проверки
ADMIN_LANG = "ru"  # на каком языке бот пишет администраторам
REASONS = ("scam", "prize", "other")


async def ask_moderators(bot: Bot, giveaway: Giveaway, why: str = "new") -> None:
    """why: new — просится в афишу, edited — изменили текст, reported — пожаловались."""
    assert giveaway.message_id is not None
    async with session_maker() as session:
        owner = await crud.get_user(session, giveaway.owner_tg_id)
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        past = (await crud.trust(session, [giveaway.owner_tg_id])).get(giveaway.owner_tg_id, {"held": 0, "prizes": 0, "got": 0})
        reports = (await crud.reports_by_giveaway(session, [giveaway.id])).get(giveaway.id, {})
    channel = channels.get(giveaway.channel_id)
    text = t(
        ADMIN_LANG, f"afisha.review_{why}",
        text=html.escape(truncate(visible_text(giveaway.text), 700)),
        link=post_link(giveaway.channel_id, giveaway.message_id, channel.username if channel else None),
        channel=html.escape(channel.title if channel else str(giveaway.channel_id)),
        owner=user_mention(giveaway.owner_tg_id, owner.username if owner else None, ADMIN_LANG),
        held=past["held"], got=past["got"], prizes=past["prizes"], reports=sum(reports.values()),
    )
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, text, reply_markup=review_kb(ADMIN_LANG, giveaway.id))
        except TelegramAPIError as error:
            logger.warning("Cannot ask a moderator: %s", error)


async def _tell_owner(bot: Bot, giveaway: Giveaway, key: str, mood: str) -> None:
    lang = giveaway.lang or "ru"
    text = t(lang, key, title=html.escape(headline(giveaway.text, 80)))
    try:
        await mascot.send(bot, giveaway.owner_tg_id, mood, text, insight_kb(lang, giveaway.id, "kb.open_giveaway"))
    except TelegramAPIError as error:
        logger.info("The organizer was not told about the listing: %s", error)


async def submit(bot: Bot, giveaway: Giveaway) -> bool:
    """Организатор просит показать розыгрыш в афише. False — он уже там, на проверке или отклонён."""
    async with session_maker() as session:
        if not await crud.set_listed(session, giveaway.id, Listing.PENDING, was=[None]):
            return False
    await ask_moderators(bot, giveaway)
    return True


async def withdraw(giveaway: Giveaway) -> bool:
    async with session_maker() as session:
        return await crud.set_listed(session, giveaway.id, None, was=[Listing.PENDING, Listing.APPROVED])


async def decide(bot: Bot, giveaway_id: int, *, approve: bool) -> Giveaway | None:
    """Решение администратора. None — решать уже нечего: розыгрыш закончился или решил другой администратор."""
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.ACTIVE or giveaway.listed is None:
            return None
        before = giveaway.listed
        done = await crud.set_listed(
            session, giveaway_id, Listing.APPROVED if approve else Listing.REJECTED,
            was=[Listing.PENDING, Listing.APPROVED, *([Listing.REJECTED] if approve else [])])
        if not done:
            return None
        if approve:
            await crud.clear_reports(session, giveaway_id)
    logger.info("Giveaway #%s: the listing is %s", giveaway_id, "approved" if approve else "rejected")
    if not approve:
        await _tell_owner(bot, giveaway, "afisha.rejected", "sad")
    elif before != Listing.APPROVED:
        await _tell_owner(bot, giveaway, "afisha.approved", "win")
    return giveaway


async def after_edit(bot: Bot, giveaway: Giveaway) -> None:
    """Текст изменили после проверки: показываем его администратору ещё раз, а до этого из афиши убираем."""
    async with session_maker() as session:
        if not await crud.set_listed(session, giveaway.id, Listing.PENDING, was=[Listing.APPROVED]):
            return
    await ask_moderators(bot, giveaway, "edited")


async def report(bot: Bot, giveaway: Giveaway, user_id: int, reason: str) -> bool:
    """Жалоба участника. False — он уже жаловался на этот розыгрыш."""
    async with session_maker() as session:
        count = await crud.add_report(session, giveaway.id, user_id, reason)
        if count is None:
            return False
        if count >= HIDE_AFTER:
            await crud.set_listed(session, giveaway.id, Listing.PENDING, was=[Listing.APPROVED])
    logger.info("Giveaway #%s: report #%s (%s)", giveaway.id, count, reason)
    if count in (1, HIDE_AFTER) or count % 10 == 0:
        await ask_moderators(bot, giveaway, "reported")
    return True
