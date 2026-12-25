"""Разделы чата, которые не про создание: золотые чернила, настройки, где участвую, афиша, помощь.

Всё, что делает приложение, здесь есть в простом виде: купить, отключить продление, сменить язык и время можно не выходя из чата.
Команды не сбрасывают начатое создание розыгрыша: заглянул в /settings за поясом — и продолжил.
"""
import html
import logging
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, User
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.models import Giveaway, GiveawayStatus, PayStatus
from bot.i18n import LANGS, t
from bot.keyboards.callbacks import GoldCb, MenuCb, SetCb
from bot.keyboards.inline import (
    afisha_menu_kb,
    gold_kb,
    gold_pay_kb,
    gold_refund_kb,
    help_kb,
    joined_kb,
    settings_kb,
    zones_kb,
)
from bot.services import billing, menu
from bot.services.giveaway_post import join_link
from bot.utils import mascot
from bot.utils.telegram import edit_or_send, headline
from bot.utils.time import DEFAULT_TZ, ZONES, fmt_dt, utcnow

logger = logging.getLogger(__name__)

router = Router(name="hub")
router.message.filter(F.chat.type == ChatType.PRIVATE)

View = tuple[str, InlineKeyboardMarkup | None]
KINDS = (billing.POST, *billing.SUBSCRIPTIONS, *billing.YEARLY)


def has_afisha() -> bool:
    return bool(settings.public_url and settings.admin_ids)


# ---------------------------------------------------------------- золотые чернила


async def gold_view(session: AsyncSession, user_id: int, lang: str) -> View:
    """Что оплачено, до какого числа и что можно купить или отключить."""
    user = await crud.get_user(session, user_id)
    tz = (user.tz if user else None) or DEFAULT_TZ
    now = utcnow()
    payments = await billing.list_payments(session, user_id)
    credits = await billing.list_credits(session, user_id)
    active, own = bool(user and user.has_active_premium), bool(user and user.has_brand)

    def running(kind: str) -> bool:
        return any(p.kind == kind and p.until and p.until > now and p.status != PayStatus.REFUNDED for p in payments)

    month, year = (billing.BRAND, billing.INK_YEAR) if own else (billing.SUB, billing.YEAR)
    renewing = await billing.has_renewing_subscription(session, user_id, month)
    lines = [t(lang, "gold.title")]
    if active and user:
        until = user.brand_until if own else user.premium_until
        lines.append(t(lang, "gold.own" if own else "gold.on", until=fmt_dt(until, tz, lang)) if until else t(lang, "gold.forever"))
        if running(month) and (renewing or not running(year)):
            lines.append(t(lang, "gold.renews" if renewing else "gold.ends"))
    if credits:
        lines.append(t(lang, "gold.credits", count=len(credits)))
    if not active:
        lines.append(t(lang, "gold.about"))
    kinds = [] if active else [billing.POST, billing.SUB]
    if not own:
        kinds.append(billing.BRAND)
    if await billing.years_open(session, user_id):
        kinds += [kind for kind in billing.YEARLY if billing.can_take_year(user, kind)]
    switch = (month, not renewing) if active and running(month) and (renewing or not running(year)) else None
    refundable = next((p.id for p in credits if p.stars), None)
    return "\n\n".join(lines), gold_kb(lang, [(kind, billing.price(kind)) for kind in kinds], switch, refundable)


@router.message(Command("gold", "premium"))
async def cmd_gold(message: Message, session: AsyncSession, bot: Bot, lang: str) -> None:
    text, keyboard = await gold_view(session, message.chat.id, lang)
    await mascot.send(bot, message.chat.id, "hero", text, keyboard)


@router.callback_query(MenuCb.filter(F.action == "gold"))
async def cb_gold(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    text, keyboard = await gold_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "hero")
    await callback.answer()


@router.callback_query(GoldCb.filter(F.action == "buy"))
async def cb_buy(callback: CallbackQuery, callback_data: GoldCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    """Подписку на звёзды Telegram продаёт только по ссылке, поэтому счёт открывается кнопкой."""
    kind = callback_data.kind
    if kind not in KINDS:
        await callback.answer(t(lang, "start.stale_button"), show_alert=True)
        return
    try:
        url = await billing.create_invoice(bot, session, callback.from_user.id, kind, lang)
    except billing.BillingError as error:
        await callback.answer(t(lang, str(error)), show_alert=True)
        return
    except TelegramAPIError as error:
        logger.error("Cannot create an invoice: %s", error)
        await callback.answer(t(lang, "pay.unavailable"), show_alert=True)
        return
    user = await crud.get_user(session, callback.from_user.id)
    text = f"<b>{t(lang, f'pay.{kind}_title')}</b>\n\n{t(lang, f'pay.{kind}_text')}\n\n" + t(
        lang, "gold.each_month" if kind in billing.SUBSCRIPTIONS else "gold.once", price=billing.price(kind))
    if kind in billing.YEARLY and user and user.has_active_premium:
        text += "\n" + t(lang, "gold.year_later")
    await edit_or_send(callback, text, gold_pay_kb(lang, url, billing.price(kind)), "check")
    await callback.answer()


@router.callback_query(GoldCb.filter(F.action.in_({"renew_on", "renew_off"})))
async def cb_renewal(callback: CallbackQuery, callback_data: GoldCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    on = callback_data.action == "renew_on"
    kind = callback_data.kind if callback_data.kind in billing.SUBSCRIPTIONS else billing.SUB
    if not await billing.set_renewal(bot, session, callback.from_user.id, on=on, kind=kind):
        await callback.answer(t(lang, "pay.renewal_failed"), show_alert=True)
        return
    text, keyboard = await gold_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "hero")
    await callback.answer(t(lang, "gold.renewal_on" if on else "gold.renewal_off"))


@router.callback_query(GoldCb.filter(F.action == "refund_ask"))
async def cb_refund_ask(callback: CallbackQuery, callback_data: GoldCb, lang: str) -> None:
    await edit_or_send(callback, t(lang, "gold.refund_ask"), gold_refund_kb(lang, callback_data.value))
    await callback.answer()


@router.callback_query(GoldCb.filter(F.action == "refund"))
async def cb_refund(callback: CallbackQuery, callback_data: GoldCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    try:
        await billing.refund_credit(bot, session, callback.from_user.id, callback_data.value)
    except billing.BillingError as error:
        await callback.answer(t(lang, str(error)), show_alert=True)
        return
    text, keyboard = await gold_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "hero")
    await callback.answer(t(lang, "gold.refunded"), show_alert=True)


# ---------------------------------------------------------------- настройки


async def settings_view(session: AsyncSession, user_id: int, lang: str) -> View:
    user = await crud.get_user(session, user_id)
    tz = (user.tz if user else None) or DEFAULT_TZ
    text = t(lang, "set.title", now=fmt_dt(utcnow(), tz, lang))
    return text, settings_kb(lang, tz, digest=bool(user and user.digest) if has_afisha() else None)


async def _known(session: AsyncSession, user: User) -> None:
    await crud.upsert_user(session, user.id, user.username, user.first_name)


@router.message(Command("settings"))
async def cmd_settings(message: Message, session: AsyncSession, lang: str) -> None:
    text, keyboard = await settings_view(session, message.chat.id, lang)
    await message.answer(text, reply_markup=keyboard)


@router.callback_query(MenuCb.filter(F.action == "settings"))
async def cb_settings(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    text, keyboard = await settings_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "check")
    await callback.answer()


@router.callback_query(SetCb.filter(F.action == "lang"))
async def cb_lang(callback: CallbackQuery, callback_data: SetCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    chosen = callback_data.value
    if chosen in LANGS:
        await _known(session, callback.from_user)
        await crud.set_lang(session, callback.from_user.id, chosen)
        user = await crud.get_user(session, callback.from_user.id)
        assert user is not None
        await menu.fit(bot, session, user, chosen, wrote=True)
        lang = chosen
    text, keyboard = await settings_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard)
    await callback.answer(t(lang, "set.saved"))


@router.callback_query(SetCb.filter(F.action == "zones"))
async def cb_zones(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    tz = await crud.user_tz(session, callback.from_user.id)
    await edit_or_send(callback, t(lang, "set.zones"), zones_kb(lang, tz))
    await callback.answer()


@router.callback_query(SetCb.filter(F.action == "tz"))
async def cb_tz(callback: CallbackQuery, callback_data: SetCb, session: AsyncSession, lang: str) -> None:
    if callback_data.value in ZONES:
        await _known(session, callback.from_user)
        await crud.set_tz(session, callback.from_user.id, callback_data.value)
    text, keyboard = await settings_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard)
    await callback.answer(t(lang, "set.saved"))


@router.callback_query(SetCb.filter(F.action == "digest"))
async def cb_digest(callback: CallbackQuery, callback_data: SetCb, session: AsyncSession, lang: str) -> None:
    on = callback_data.value == "on"
    await _known(session, callback.from_user)
    await crud.set_digest(session, callback.from_user.id, on=on, lang=lang)
    text, keyboard = await settings_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard)
    await callback.answer(t(lang, "digest.hello" if on else "digest.off"), show_alert=True)


# ---------------------------------------------------------------- где участвую и афиша


async def _line(session: AsyncSession, bot: Bot, giveaway: Giveaway, key: str, tz: str, lang: str) -> str:
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)
    return t(lang, key, title=html.escape(headline(giveaway.text, 60)), link=await join_link(bot, giveaway.id),
             channel=html.escape(channel.title) if channel else "—", end=fmt_dt(giveaway.end_at, tz, lang))


async def joined_view(session: AsyncSession, bot: Bot, user_id: int, lang: str) -> View:
    now, tz = utcnow(), await crud.user_tz(session, user_id)
    lines = []
    for giveaway, person in await crud.list_joined(session, user_id, now - timedelta(days=7), now - timedelta(days=30), limit=10):
        if giveaway.status == GiveawayStatus.ACTIVE or giveaway.is_drawing:  # пока идёт показ, итог не выдаём
            key = "joined.going"
        else:
            key = "joined.won" if person.is_winner else "joined.lost"
        lines.append(await _line(session, bot, giveaway, key, tz, lang))
    text = t(lang, "joined.title") + "\n\n" + "\n\n".join(lines) if lines else t(lang, "joined.empty")
    return text, joined_kb(lang, afisha=has_afisha())


@router.message(Command("joined"))
async def cmd_joined(message: Message, session: AsyncSession, bot: Bot, lang: str) -> None:
    text, keyboard = await joined_view(session, bot, message.chat.id, lang)
    await message.answer(text, reply_markup=keyboard)


@router.callback_query(MenuCb.filter(F.action == "joined"))
async def cb_joined(callback: CallbackQuery, session: AsyncSession, bot: Bot, lang: str) -> None:
    text, keyboard = await joined_view(session, bot, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "check")
    await callback.answer()


async def afisha_view(session: AsyncSession, bot: Bot, user_id: int, lang: str) -> View:
    tz = await crud.user_tz(session, user_id)
    items = await crud.list_afisha(session) if has_afisha() else []
    joined = await crud.joined_among(session, user_id, [g.id for g in items])
    fresh = sorted((g for g in items if g.id not in joined and g.owner_tg_id != user_id), key=lambda g: (g.lang or "ru") != lang)[:5]
    lines = [await _line(session, bot, giveaway, "joined.going", tz, lang) for giveaway in fresh]
    text = t(lang, "afisha.now") + "\n\n" + "\n\n".join(lines) if lines else t(lang, "afisha.empty")
    return text, afisha_menu_kb(lang)


@router.message(Command("afisha"))
async def cmd_afisha(message: Message, session: AsyncSession, bot: Bot, lang: str) -> None:
    text, keyboard = await afisha_view(session, bot, message.chat.id, lang)
    await message.answer(text, reply_markup=keyboard)


@router.callback_query(MenuCb.filter(F.action == "afisha"))
async def cb_afisha(callback: CallbackQuery, session: AsyncSession, bot: Bot, lang: str) -> None:
    text, keyboard = await afisha_view(session, bot, callback.from_user.id, lang)
    await edit_or_send(callback, text, keyboard, "wave")
    await callback.answer()


# ---------------------------------------------------------------- помощь


@router.message(Command("help"))
async def cmd_help(message: Message, bot: Bot, lang: str) -> None:
    await mascot.send(bot, message.chat.id, "check", t(lang, "help.text"), help_kb(lang))


@router.callback_query(MenuCb.filter(F.action == "help"))
async def cb_help(callback: CallbackQuery, lang: str) -> None:
    await edit_or_send(callback, t(lang, "help.text"), help_kb(lang), "check")
    await callback.answer()
