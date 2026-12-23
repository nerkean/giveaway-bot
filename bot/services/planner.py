"""Выход розыгрышей по расписанию и их повтор («Золотые чернила»).

Запланированный розыгрыш — это обычная запись со статусом scheduled и временем publish_at. Когда оно наступает,
launch публикует пост; если Telegram не отвечает, пробует ещё час. Если у розыгрыша есть repeat, после выхода
создаётся следующий такой же: серия живёт, пока действует подписка. Время считаем по часам организатора,
поэтому «каждую пятницу в 20:00» останется в 20:00 и после перевода часов.
"""
import calendar
import html
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Listing
from bot.i18n import t
from bot.services import gifts
from bot.services.billing import release_credit
from bot.services.giveaway_flow import PublishError, send_post
from bot.services.golden import REPEATS
from bot.services.scheduler import notify_owner, schedule_publish
from bot.utils.telegram import headline, post_link
from bot.utils.time import fmt_dt, utcnow, zone

logger = logging.getLogger(__name__)

RETRY_FOR = timedelta(hours=1)  # сколько ждём Telegram, прежде чем отказаться от публикации
STUCK_AFTER = timedelta(minutes=10)  # дольше публикация не длится: бота остановили посреди неё
# Что переходит в следующий розыгрыш серии. Промокоды одноразовые, поэтому их здесь нет.
COPIED = ("text", "photo_file_id", "winners_count", "lang", "protection", "with_signature", "button_text", "button_style",
          "remind_before", "friends", "secret_word", "word_hint", "tz", "prizes", "claim_hours", "card", "repeat", "mode", "task", "quiz", "quiz_tries", "live")


def next_moment(moment: datetime, repeat: str, tz: str | None) -> datetime:
    """То же время по часам организатора через день, неделю, две недели или месяц."""
    local = moment.astimezone(zone(tz))
    if repeat == "month":
        year, month = local.year + local.month // 12, local.month % 12 + 1
        local = local.replace(year=year, month=month, day=min(local.day, calendar.monthrange(year, month)[1]))
    else:
        local += timedelta(days=REPEATS[repeat])
    return local.astimezone(timezone.utc)


def _end_for_now(giveaway: Giveaway) -> datetime:
    """Итоги — когда и обещали. Только если пост сильно опоздал, сдвигаем их: розыгрышу нужно время."""
    assert giveaway.publish_at is not None
    now, planned = utcnow(), giveaway.end_at - giveaway.publish_at
    if giveaway.end_at - now >= planned / 2:
        return giveaway.end_at
    return (now + planned).replace(second=0, microsecond=0)


async def launch(bot: Bot, giveaway_id: int, *, now: bool = False) -> bool:
    """Публикует запланированный розыгрыш, если ему пора (now — организатор не стал ждать)."""
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.SCHEDULED or giveaway.publish_at is None:
            return False
        if not now and giveaway.publish_at > utcnow() + timedelta(seconds=2):
            return False  # время уже перенесли
        planned_end, lang = giveaway.end_at, giveaway.lang or "ru"
        channels = await crud.get_channels_by_chat_ids(
            session, giveaway.owner_tg_id, [giveaway.channel_id, *giveaway.required_channels])
        required = [chat_id for chat_id in giveaway.required_channels if chat_id in channels]
        owner = await crud.get_user(session, giveaway.owner_tg_id)
        if giveaway.channel_id not in channels or not required:
            await _give_up(bot, giveaway, t(lang, "plan.no_channel"))
            return False
        if giveaway.repeat and not (owner and owner.has_active_premium):
            await _give_up(bot, giveaway, t(lang, "plan.no_sub"))
            return False
        if required != giveaway.required_channels:
            await crud.update_giveaway(session, giveaway_id, required_channels=required)
        if not await crud.begin_publish(session, giveaway_id, _end_for_now(giveaway)):
            return False  # его уже публикует другой процесс
        giveaway = await crud.get_giveaway(session, giveaway_id)
        assert giveaway is not None and giveaway.publish_at is not None
        try:
            await send_post(bot, session, giveaway)
        except PublishError as error:
            if error.temporary and utcnow() - giveaway.publish_at < RETRY_FOR:
                await crud.back_to_schedule(session, giveaway_id, planned_end)
                logger.info("Giveaway #%s will be published a bit later", giveaway_id)
            else:
                await _give_up(bot, giveaway, str(error))
            return False
        channel = channels[giveaway.channel_id]
    following = await _plan_next(bot, giveaway, planned_end) if giveaway.repeat else None
    assert giveaway.message_id is not None
    text = t(lang, "plan.published", title=html.escape(headline(giveaway.text, 80)),
             link=post_link(giveaway.channel_id, giveaway.message_id, channel.username),
             end=fmt_dt(giveaway.end_at, giveaway.tz, lang))
    if following and following.publish_at:
        text += "\n\n" + t(lang, "plan.next", at=fmt_dt(following.publish_at, following.tz, lang))
        if giveaway.codes:
            text += " " + t(lang, "plan.new_codes")
    await notify_owner(bot, giveaway.owner_tg_id, text, giveaway_id, lang, "win")
    return True


async def _plan_next(bot: Bot, giveaway: Giveaway, planned_end: datetime) -> Giveaway | None:
    """Следующий розыгрыш серии. Если бот долго спал, пропущенные выходы не навёрстываем."""
    assert giveaway.repeat and giveaway.publish_at
    publish_at, end_at = giveaway.publish_at, planned_end
    while publish_at <= utcnow() + timedelta(minutes=1):
        publish_at = next_moment(publish_at, giveaway.repeat, giveaway.tz)
        end_at = next_moment(end_at, giveaway.repeat, giveaway.tz)
    if publish_at == giveaway.publish_at:  # выпустили раньше срока: следующий — через период после него
        publish_at = next_moment(publish_at, giveaway.repeat, giveaway.tz)
        end_at = next_moment(end_at, giveaway.repeat, giveaway.tz)
    async with session_maker() as session:
        following = await crud.create_giveaway(
            session, owner_tg_id=giveaway.owner_tg_id, channel_id=giveaway.channel_id,
            required_channels=giveaway.required_channels, end_at=end_at, publish_at=publish_at, is_premium=True,
            status=GiveawayStatus.SCHEDULED, listed=Listing.PENDING if giveaway.listed in (Listing.PENDING, Listing.APPROVED) else None,
            **{name: getattr(giveaway, name) for name in COPIED},
        )
    schedule_publish(bot, following)
    logger.info("Giveaway #%s: the next one of the series is #%s", giveaway.id, following.id)
    return following


async def _give_up(bot: Bot, giveaway: Giveaway, reason: str) -> None:
    """Пост не выйдет: отменяем, возвращаем золотой пост и объясняем организатору почему."""
    async with session_maker() as session:
        for status in (GiveawayStatus.SCHEDULED, GiveawayStatus.ACTIVE):
            if await crud.change_status(session, giveaway.id, status, GiveawayStatus.CANCELLED):
                break
        else:
            return
        returned = await release_credit(session, giveaway)
    await gifts.refund(bot, giveaway)
    logger.warning("Giveaway #%s was not published: %s", giveaway.id, reason)
    lang = giveaway.lang or "ru"
    text = t(lang, "plan.failed", title=html.escape(headline(giveaway.text, 80)), reason=html.escape(reason))
    if returned:
        text += t(lang, "pay.kept")
    await notify_owner(bot, giveaway.owner_tg_id, text, giveaway.id, lang, "sad")


async def publish_due(bot: Bot) -> None:
    """Раз в минуту: посты, у которых пропал таймер или которые в прошлый раз не вышли из-за связи."""
    async with session_maker() as session:
        due = await crud.list_scheduled(session, utcnow() - timedelta(seconds=5))
    for giveaway in due:
        await launch(bot, giveaway.id)


async def drop_unpublished(bot: Bot) -> None:
    """Бота остановили посреди публикации, и неизвестно, вышел ли пост. Второй раз не публикуем, а отменяем."""
    async with session_maker() as session:
        stuck = [g for g in await crud.list_active_giveaways(session)
                 if g.message_id is None and g.created_at < utcnow() - STUCK_AFTER]
    for giveaway in stuck:
        await _give_up(bot, giveaway, t(giveaway.lang or "ru", "plan.stuck"))


async def skip_once(bot: Bot, giveaway: Giveaway) -> Giveaway | None:
    """Пропускает один выход серии. None — розыгрыш уже вышел или его изменили."""
    assert giveaway.repeat and giveaway.publish_at
    async with session_maker() as session:
        moved = await crud.move_scheduled(
            session, giveaway, publish_at=next_moment(giveaway.publish_at, giveaway.repeat, giveaway.tz),
            end_at=next_moment(giveaway.end_at, giveaway.repeat, giveaway.tz))
        fresh = await crud.get_giveaway(session, giveaway.id)
    if not moved or fresh is None:
        return None
    schedule_publish(bot, fresh)
    return fresh
