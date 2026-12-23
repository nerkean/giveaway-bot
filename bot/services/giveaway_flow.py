"""Общая логика создания розыгрыша: проверка формы и публикация.

Используется и пошаговым сценарием в чате, и Mini App (через sendData и через API),
поэтому правила одни и те же, где бы ни заполняли форму.
"""
import logging
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import InputFile
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.models import Channel, Giveaway, GiveawayStatus, Listing, Mode
from bot.i18n import t
from bot.keyboards.inline import preview_post_kb
from bot.services import afisha, brand, gifts, play
from bot.services.antifraud import Protection
from bot.services.billing import (
    SUBSCRIPTIONS,
    BillingError,
    CreditHold,
    has_renewing_subscription,
    set_renewal,
)
from bot.services.giveaway_post import (
    counter_updater,
    publish_post,
    render_post,
    resolve_channel_refs,
    send_rich,
)
from bot.services.golden import REPEATS, Options, can_remind, parse_options
from bot.services.scheduler import schedule_finish, schedule_publish
from bot.utils.html_sanitize import sanitize_telegram_html
from bot.utils.telegram import CAPTION_MAX_LEN, TEXT_MAX_LEN, visible_len, visible_text
from bot.utils.time import DEFAULT_TZ, ZONES, ensure_utc, fmt_dt, utcnow

logger = logging.getLogger(__name__)

MIN_DURATION = timedelta(minutes=1)
MAX_DURATION = timedelta(days=365)
MAX_AHEAD = timedelta(days=31)  # дальше месяца посты не планируем
CLAIM_HOURS = (24, 48, 72, 168)  # сколько времени можно дать на «Забираю!»
MAX_PRIZES, PRIZE_MAX = 10, 60
# Запас под блок условий/итогов/подписи, который бот добавляет к тексту.
TEXT_RESERVE = 300


class FormError(ValueError):
    """Ошибка в данных формы; текст уже переведён на язык пользователя."""


class PublishError(Exception):
    """Telegram не дал опубликовать пост (нет прав, канал удалён и т.п.).

    temporary — Telegram не ответил, и попытку можно повторить."""

    def __init__(self, text: str, *, temporary: bool = False) -> None:
        super().__init__(text)
        self.temporary = temporary


@dataclass(slots=True, frozen=True)
class Extra:
    """Настройки, доступные всем: названия совпадают с колонками Giveaway."""

    tz: str = DEFAULT_TZ
    prizes: list[str] | None = None
    claim_hours: int | None = None
    card: bool = True
    listed: str | None = None
    mode: str = Mode.RANDOM
    task: dict[str, Any] | None = None
    quiz: list[dict[str, Any]] | None = None
    quiz_tries: int | None = None
    live: bool = False
    gifts: list[dict[str, Any] | None] | None = None


@dataclass(slots=True)
class GiveawayForm:
    channel: Channel
    required_db_ids: list[int]
    text: str
    winners: int
    end_at: datetime
    protection: str
    options: Options
    extra: Extra
    publish_at: datetime | None = None
    repeat: str | None = None
    joint: bool = False


def parse_moment(raw: Any, lang: str) -> datetime:
    try:
        return ensure_utc(datetime.fromisoformat(str(raw))).replace(second=0, microsecond=0)
    except ValueError:
        raise FormError(t(lang, "wa.bad_date")) from None


def check_times(end_at: datetime, publish_at: datetime | None, repeat: str | None, tz: str, lang: str) -> None:
    """Итоги — после публикации, публикация — не дальше месяца, а повторы не наползают друг на друга."""
    now = utcnow()
    if publish_at is not None:
        if publish_at < now + MIN_DURATION:
            raise FormError(t(lang, "plan.past", now=fmt_dt(now, tz, lang)))
        if publish_at > now + MAX_AHEAD:
            raise FormError(t(lang, "plan.too_far", days=MAX_AHEAD.days))
        if end_at < publish_at + MIN_DURATION:
            raise FormError(t(lang, "plan.end_first"))
    elif end_at < now + MIN_DURATION:
        raise FormError(t(lang, "create.date_past", now=fmt_dt(now, tz, lang)))
    start = publish_at or now
    if end_at > start + MAX_DURATION:
        raise FormError(t(lang, "create.date_too_far"))
    if repeat and end_at - start > timedelta(days=REPEATS[repeat]):
        raise FormError(t(lang, "plan.overlap"))


def parse_prizes(raw: Any, winners: int, lang: str) -> list[str] | None:
    """Призы по местам. Их может быть меньше, чем победителей: последний достаётся всем остальным."""
    if not raw:
        return None
    if not isinstance(raw, list) or len(raw) > min(winners, MAX_PRIZES):
        raise FormError(t(lang, "wa.outdated"))
    prizes = [" ".join(str(prize).split()) for prize in raw]
    if not all(prizes) or any(len(prize) > PRIZE_MAX for prize in prizes):
        raise FormError(t(lang, "wa.prizes", max=PRIZE_MAX))
    return prizes


def text_limit(with_photo: bool) -> int:
    return (CAPTION_MAX_LEN if with_photo else TEXT_MAX_LEN) - TEXT_RESERVE


async def validate_form(
    payload: Any, session: AsyncSession, owner_tg_id: int, lang: str, *, with_photo: bool = False, premium: bool = False,
    presents: list[dict[str, Any] | None] | None = None,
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

    tz = payload.get("tz") or (user.tz if user else None) or DEFAULT_TZ
    if tz not in ZONES:
        raise FormError(t(lang, "wa.outdated"))
    end_at = parse_moment(payload.get("e"), lang)
    publish_at = parse_moment(payload["pa"], lang) if payload.get("pa") else None
    repeat = payload.get("rp") or None
    if publish_at and not premium:
        raise FormError(t(lang, "plan.golden"))
    if repeat is not None:
        if repeat not in REPEATS or publish_at is None:
            raise FormError(t(lang, "wa.outdated"))
        if not (user and user.has_active_premium):
            raise FormError(t(lang, "plan.repeat_sub"))
    check_times(end_at, publish_at, repeat, tz, lang)
    joint = payload.get("jt") is True and bool(settings.public_url)
    if joint and publish_at:
        raise FormError(t(lang, "team.no_plan"))
    if joint and not premium and len(required) >= settings.free_required_channels_limit:
        raise FormError(t(lang, "team.no_room"))

    protection = payload.get("p", Protection.STANDARD)
    if protection not in list(Protection):
        raise FormError(t(lang, "wa.outdated"))

    try:
        options = parse_options(payload.get("go"), winners) if premium else Options()
    except ValueError as error:
        raise FormError(t(lang, {"word": "wa.word", "codes": "wa.codes", "instant": "instant.bad"}.get(str(error), "wa.outdated"))) from None

    prizes = payload.get("pz")
    if presents:  # названия подарков пишем сами: в посте должно быть ровно то, что оплачено
        names = [*(prizes if isinstance(prizes, list) else [])]
        names += [""] * (len(presents) - len(names))
        prizes = [gifts.name(gift, lang) if gift else names[place] for place, gift in enumerate(presents)] + names[len(presents):]
        presents = [*presents, *[None] * (len(prizes) - len(presents))]
        if gifts.total(presents, winners) > settings.gift_limit:
            raise FormError(t(lang, "gift.too_much", limit=settings.gift_limit))
        if repeat:
            raise FormError(t(lang, "gift.no_repeat"))
    claim_hours = payload.get("cl") or (gifts.CLAIM_HOURS if presents else None)
    if claim_hours not in (None, *CLAIM_HOURS):
        raise FormError(t(lang, "wa.outdated"))
    listed = Listing.PENDING if payload.get("af") is True and can_list(channel) else None
    try:
        mode, task = play.parse_mode(payload, golden=premium)
        quiz, tries = play.parse_quiz(payload, golden=premium)
    except play.PlayError as error:
        raise FormError(t(lang, str(error))) from None
    if mode != Mode.RANDOM:
        options = replace(options, friends=False)  # билеты за друзей решают только в обычном розыгрыше
    if mode == Mode.NUMBER and repeat:
        raise FormError(t(lang, "play.number_once"))
    extra = Extra(
        tz=tz, prizes=parse_prizes(prizes, winners, lang),
        claim_hours=claim_hours if settings.public_url else None, card=payload.get("cd") is not False, listed=listed,
        mode=mode, task=task, quiz=quiz, quiz_tries=tries, live=payload.get("lv") is True and bool(settings.public_url), gifts=presents)
    return GiveawayForm(
        channel=channel, required_db_ids=required, text=text, winners=winners, end_at=end_at, protection=protection,
        options=options, extra=extra, publish_at=publish_at, repeat=repeat, joint=joint,
    )


def can_list(channel: Channel | None) -> bool:
    """В афишу берём только открытые каналы, и только если есть кому проверять."""
    return bool(channel and channel.username and settings.public_url and settings.admin_ids)


async def required_chat_ids(session: AsyncSession, owner_tg_id: int, db_ids: list[int]) -> list[int]:
    channels = {c.id: c for c in await crud.list_channels(session, owner_tg_id)}
    return [channels[i].channel_id for i in db_ids if i in channels]


async def post_text(bot: Bot, session: AsyncSession, giveaway: Giveaway, with_photo: bool) -> str:
    refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    text = render_post(giveaway, refs, (await bot.me()).username or "")
    if visible_len(text) > (CAPTION_MAX_LEN if with_photo else TEXT_MAX_LEN):
        # Много каналов в условиях или длинные призы: вместе с текстом они могут не влезть в лимит Telegram.
        raise PublishError(t(giveaway.lang or "ru", "create.post_too_long"))
    return text


async def send_post(bot: Bot, session: AsyncSession, giveaway: Giveaway, photo: str | InputFile | None = None) -> None:
    """Публикует пост уже созданного розыгрыша, ставит таймер итогов и просится в афишу. Не вышло — PublishError."""
    photo = photo or giveaway.photo_file_id
    owner = await crud.get_user(session, giveaway.owner_tg_id)
    channel = (await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])).get(giveaway.channel_id)
    if look := brand.snapshot(owner, channel):  # оформление — на момент выхода поста
        await crud.update_giveaway(session, giveaway.id, brand=look)
        giveaway.brand = look
    text = await post_text(bot, session, giveaway, bool(photo))
    try:
        post = await publish_post(bot, giveaway, text, photo=photo)
    except TelegramAPIError as error:
        logger.warning("Failed to publish giveaway #%s: %s", giveaway.id, error)
        temporary = isinstance(error, (TelegramNetworkError, TelegramServerError, TelegramRetryAfter))
        raise PublishError(str(error), temporary=temporary) from error
    photo_id = post.photo[-1].file_id if post.photo else None
    await crud.set_giveaway_message(session, giveaway.id, post.message_id, photo_file_id=photo_id)
    giveaway.message_id = post.message_id
    if photo_id:
        giveaway.photo_file_id = photo_id
    schedule_finish(bot, giveaway)
    logger.info("Giveaway #%s published in %s (msg %s), ends %s",
                giveaway.id, giveaway.channel_id, post.message_id, giveaway.end_at)
    if giveaway.listed == Listing.PENDING:
        await afisha.ask_moderators(bot, giveaway)


async def _put_on_schedule(bot: Bot, session: AsyncSession, giveaway: Giveaway, photo: str | InputFile | None) -> None:
    """Вместо канала показывает пост организатору: так он видит, что выйдет, а фото остаётся у Telegram до публикации."""
    lang = giveaway.lang or "ru"
    text = await post_text(bot, session, giveaway, bool(photo))
    markup = preview_post_kb(lang, giveaway.button_text, giveaway.button_style)
    try:
        preview = await send_rich(bot, giveaway.owner_tg_id, text, photo=photo, markup=markup)
    except TelegramAPIError as error:
        logger.info("Cannot show the scheduled post to its owner: %s", error)
        raise PublishError(t(lang, "api.start_first")) from error
    if preview.photo:
        giveaway.photo_file_id = preview.photo[-1].file_id
        await crud.update_giveaway(session, giveaway.id, photo_file_id=giveaway.photo_file_id)
    if giveaway.publish_at:
        schedule_publish(bot, giveaway)
    logger.info("Giveaway #%s is scheduled for %s", giveaway.id, giveaway.publish_at or "the moment its partners gather")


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
    extra: Extra | None = None,
    publish_at: datetime | None = None,
    repeat: str | None = None,
    joint: bool = False,
) -> Giveaway:
    """Создаёт запись и публикует пост в канал, а если указано publish_at — ставит его в расписание.

    joint — совместный розыгрыш: пост ждёт партнёров и выйдет по кнопке организатора (services/team.py).

    Если Telegram не дал это сделать — PublishError, розыгрыш остаётся отменённым."""
    db_user = await crud.get_user(session, owner_tg_id)
    premium = bool((hold and hold.golden) or (db_user and db_user.has_active_premium))
    status = GiveawayStatus.GATHERING if joint else GiveawayStatus.SCHEDULED if publish_at else GiveawayStatus.ACTIVE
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
        gift_payment_id=hold.gift_payment_id if hold else None,
        lang=lang,
        # Проверка идёт в Mini App: без публичного адреса её негде показать.
        protection=protection if settings.public_url else Protection.OFF,
        status=status,
        publish_at=publish_at,
        repeat=repeat,
        **asdict(extra or Extra(tz=(db_user.tz if db_user else None) or DEFAULT_TZ)),
        **(asdict(options) if options and premium else {}),
    )
    if giveaway.remind_before and not can_remind(giveaway):
        giveaway.remind_before = None
        await crud.update_giveaway(session, giveaway.id, remind_before=None)
    try:
        if publish_at or joint:
            await _put_on_schedule(bot, session, giveaway, photo)
        else:
            await send_post(bot, session, giveaway, photo)
    except PublishError:
        await crud.change_status(session, giveaway.id, status, GiveawayStatus.CANCELLED)
        raise
    if hold:
        hold.spend(giveaway.id)
    return giveaway


async def erase_user(bot: Bot, session: AsyncSession, tg_id: int) -> bool:
    """Удаляет все данные человека. False — у него есть незавершённый розыгрыш, а участники ждут итогов."""
    if await crud.has_active_giveaways(session, tg_id) or await gifts.owed_stars(session, tg_id):
        return False
    for kind in SUBSCRIPTIONS:
        if await has_renewing_subscription(session, tg_id, kind) and not await set_renewal(bot, session, tg_id, on=False, kind=kind):
            raise BillingError("pay.cancel_first")  # иначе звёзды списывались бы и после удаления
    for giveaway_id in await crud.delete_user_data(session, tg_id):
        counter_updater.request(bot, giveaway_id)
    logger.info("User data was deleted on request")
    return True
