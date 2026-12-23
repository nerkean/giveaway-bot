"""Общая логика создания розыгрыша: проверка формы и публикация.

Используется и пошаговым сценарием в чате, и Mini App (через sendData и через API),
поэтому правила одни и те же, где бы ни заполняли форму.
"""
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InputFile
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.models import Channel, Giveaway, GiveawayStatus
from bot.i18n import t
from bot.services.antifraud import Protection
from bot.services.billing import (
    BillingError,
    CreditHold,
    has_renewing_subscription,
    set_renewal,
)
from bot.services.giveaway_post import (
    counter_updater,
    post_limit,
    publish_post,
    render_post,
    resolve_channel_refs,
)
from bot.services.golden import Options, can_remind, parse_options
from bot.services.scheduler import schedule_finish
from bot.utils.html_sanitize import sanitize_telegram_html
from bot.utils.telegram import CAPTION_MAX_LEN, TEXT_MAX_LEN, visible_len, visible_text
from bot.utils.time import ensure_utc, fmt_dt, utcnow

logger = logging.getLogger(__name__)

MIN_DURATION = timedelta(minutes=1)
MAX_DURATION = timedelta(days=365)
# Запас под блок условий/итогов/подписи, который бот добавляет к тексту.
TEXT_RESERVE = 300


class FormError(ValueError):
    """Ошибка в данных формы; текст уже переведён на язык пользователя."""


class PublishError(Exception):
    """Telegram не дал опубликовать пост (нет прав, канал удалён и т.п.)."""


@dataclass(slots=True)
class GiveawayForm:
    channel: Channel
    required_db_ids: list[int]
    text: str
    winners: int
    end_at: datetime
    protection: str
    options: Options


def text_limit(with_photo: bool) -> int:
    return (CAPTION_MAX_LEN if with_photo else TEXT_MAX_LEN) - TEXT_RESERVE


async def validate_form(
    payload: Any, session: AsyncSession, owner_tg_id: int, lang: str, *, with_photo: bool = False, premium: bool = False
) -> GiveawayForm:
    """Проверяет форму {ch, t, r, w, e}. Данным клиента не доверяем: всё сверяется с БД."""
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise FormError(t(lang, "wa.outdated"))

    channels = {c.id: c for c in await crud.list_channels(session, owner_tg_id)}
    channel = channels.get(payload.get("ch"))  # type: ignore[arg-type]
    if channel is None:
        raise FormError(t(lang, "wa.no_channel"))

    required_raw = payload.get("r")
    if not isinstance(required_raw, list) or not required_raw:
        raise FormError(t(lang, "create.pick_one"))
    required: list[int] = []
    for item in required_raw:
        if not isinstance(item, int) or isinstance(item, bool) or item not in channels:
            raise FormError(t(lang, "wa.channel_gone"))
        if item not in required:
            required.append(item)
    user = await crud.get_user(session, owner_tg_id)
    premium = premium or bool(user and user.has_active_premium)
    if not premium and len(required) > settings.free_required_channels_limit:
        raise FormError(t(lang, "wa.limit", limit=settings.free_required_channels_limit))

    winners = payload.get("w")
    if not isinstance(winners, int) or isinstance(winners, bool) or not 1 <= winners <= settings.max_winners:
        raise FormError(t(lang, "create.winners_invalid", max=settings.max_winners))

    text = sanitize_telegram_html(str(payload.get("t") or ""))
    if not visible_text(text).strip():
        raise FormError(t(lang, "wa.empty_text"))
    if visible_len(text) > text_limit(with_photo):
        key = "wa.caption_too_long" if with_photo else "wa.long_text"
        raise FormError(t(lang, key, limit=text_limit(with_photo)))

    try:
        end_at = ensure_utc(datetime.fromisoformat(str(payload.get("e")))).replace(second=0, microsecond=0)
    except ValueError:
        raise FormError(t(lang, "wa.bad_date")) from None
    now = utcnow()
    if end_at < now + MIN_DURATION:
        raise FormError(t(lang, "create.date_past", now=fmt_dt(now)))
    if end_at > now + MAX_DURATION:
        raise FormError(t(lang, "create.date_too_far"))

    protection = payload.get("p", Protection.STANDARD)
    if protection not in list(Protection):
        raise FormError(t(lang, "wa.outdated"))

    try:
        options = parse_options(payload.get("go")) if premium else Options()
    except ValueError:
        raise FormError(t(lang, "wa.outdated")) from None

    return GiveawayForm(
        channel=channel, required_db_ids=required, text=text, winners=winners, end_at=end_at, protection=protection,
        options=options,
    )


async def required_chat_ids(session: AsyncSession, owner_tg_id: int, db_ids: list[int]) -> list[int]:
    channels = {c.id: c for c in await crud.list_channels(session, owner_tg_id)}
    return [channels[i].channel_id for i in db_ids if i in channels]


async def publish_giveaway(
    bot: Bot,
    session: AsyncSession,
    *,
    owner_tg_id: int,
    lang: str,
    channel_chat_id: int,
    text: str,
    winners: int,
    end_at: datetime,
    required: list[int],
    photo: str | InputFile | None = None,
    protection: str = Protection.STANDARD,
    hold: CreditHold | None = None,
    options: Options | None = None,
) -> Giveaway:
    """Создаёт запись, публикует пост в канал и ставит таймер. При ошибке Telegram — PublishError."""
    db_user = await crud.get_user(session, owner_tg_id)
    premium = hold is not None or bool(db_user and db_user.has_active_premium)
    giveaway = await crud.create_giveaway(
        session,
        owner_tg_id=owner_tg_id,
        channel_id=channel_chat_id,
        text=text,
        photo_file_id=photo if isinstance(photo, str) else None,
        winners_count=winners,
        end_at=end_at,
        required_channels=required,
        with_signature=not premium,
        is_premium=premium,
        payment_id=hold.payment_id if hold else None,
        lang=lang,
        # Проверка идёт в Mini App: без публичного адреса её негде показать.
        protection=protection if settings.public_url else Protection.OFF,
        **(asdict(options) if options and premium else {}),
    )
    if giveaway.remind_before and not can_remind(giveaway):
        giveaway.remind_before = None
        await crud.update_giveaway(session, giveaway.id, remind_before=None)
    refs = await resolve_channel_refs(bot, session, owner_tg_id, required)
    post_text = render_post(giveaway, refs, (await bot.me()).username or "")
    if visible_len(post_text) > post_limit(giveaway) or (photo and visible_len(post_text) > CAPTION_MAX_LEN):
        # Много каналов в условиях: вместе с текстом они могут не влезть в лимит Telegram.
        await crud.change_status(session, giveaway.id, GiveawayStatus.ACTIVE, GiveawayStatus.CANCELLED)
        raise PublishError(t(lang, "create.post_too_long"))
    try:
        post = await publish_post(bot, giveaway, post_text, photo=photo)
    except TelegramAPIError as error:
        logger.warning("Failed to publish giveaway #%s: %s", giveaway.id, error)
        await crud.change_status(session, giveaway.id, GiveawayStatus.ACTIVE, GiveawayStatus.CANCELLED)
        raise PublishError(str(error)) from error

    photo_id = post.photo[-1].file_id if post.photo else None
    await crud.set_giveaway_message(session, giveaway.id, post.message_id, photo_file_id=photo_id)
    giveaway.message_id = post.message_id
    if hold:
        hold.spend(giveaway.id)
    if photo_id:
        giveaway.photo_file_id = photo_id
    schedule_finish(bot, giveaway)
    logger.info("Giveaway #%s published in %s (msg %s), ends %s", giveaway.id, channel_chat_id, post.message_id, end_at)
    return giveaway


async def erase_user(bot: Bot, session: AsyncSession, tg_id: int) -> bool:
    """Удаляет все данные человека. False — у него есть незавершённый розыгрыш, а участники ждут итогов."""
    if await crud.has_active_giveaways(session, tg_id):
        return False
    if await has_renewing_subscription(session, tg_id) and not await set_renewal(bot, session, tg_id, on=False):
        raise BillingError("pay.cancel_first")  # иначе звёзды списывались бы и после удаления
    for giveaway_id in await crud.delete_user_data(session, tg_id):
        counter_updater.request(bot, giveaway_id)
    logger.info("User data was deleted on request")
    return True
