"""«Золотые чернила» в чате: оплата звёздами, /gold (раньше /premium), /paysupport, /terms и возврат командой /refund."""
import html
import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import BotSubscriptionUpdated, Message, PreCheckoutQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.i18n import detect_lang, t
from bot.keyboards.inline import premium_kb
from bot.services import billing
from bot.utils import mascot
from bot.utils.time import ensure_utc, fmt_dt, from_unix

logger = logging.getLogger(__name__)

router = Router(name="payments")
router.message.filter(F.chat.type == ChatType.PRIVATE)


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    """Последняя проверка перед списанием. На ответ у бота 10 секунд, поэтому без базы."""
    parsed = billing.parse_payload(query.invoice_payload)
    ok = query.currency == billing.CURRENCY and parsed is not None and parsed.user_id == query.from_user.id
    error = None if ok else t(detect_lang(query.from_user.language_code), "pay.wrong_user")
    await query.answer(ok=ok, error_message=error)


@router.message(F.successful_payment)
async def on_paid(message: Message, session: AsyncSession, bot: Bot, lang: str) -> None:
    payment = message.successful_payment
    assert payment is not None
    parsed = billing.parse_payload(payment.invoice_payload)
    if parsed is None:
        logger.error("Payment with an unknown payload")
        return
    kind, user_id, parts = parsed
    paid_at = ensure_utc(message.date)
    until = None
    if kind in billing.SUBSCRIPTIONS:
        expires = payment.subscription_expiration_date
        until = from_unix(expires) if expires else paid_at + billing.SUB_PERIOD
    recorded = await billing.record_payment(
        session, user_id=user_id, kind=kind, stars=payment.total_amount,
        charge_id=payment.telegram_payment_charge_id, paid_at=paid_at, until=until, parts=parts,
    )
    first = not (payment.is_recurring and not payment.is_first_recurring)
    # Даже если оплату уже записала сверка: иначе прежний тариф так и продолжал бы продлеваться.
    stopped = await billing.stop_covered(bot, session, user_id, kind) if first else True
    if recorded and first:  # о продлениях молчим
        tz = await crud.user_tz(session, message.chat.id)
        if kind in billing.YEARLY:
            user = await crud.get_user(session, user_id)
            assert user is not None
            until = user.brand_until if kind == billing.INK_YEAR else user.premium_until
        text = t(lang, f"pay.thanks_{kind}", until=fmt_dt(until, tz, lang) if until else "")
        if not stopped:
            text += t(lang, "pay.stop_by_hand")
        await mascot.send(bot, message.chat.id, "win", text, premium_kb(lang))


@router.message(F.refunded_payment)
async def on_refunded(message: Message, session: AsyncSession) -> None:
    assert message.refunded_payment is not None
    await billing.mark_refunded(session, message.refunded_payment.telegram_payment_charge_id)


@router.subscription()
async def on_subscription(event: BotSubscriptionUpdated, session: AsyncSession, bot: Bot) -> None:
    """Человек сам отключил или вернул продление в настройках Telegram, либо на продление не хватило звёзд."""
    parsed = billing.parse_payload(event.invoice_payload)
    if parsed is None or parsed.user_id != event.user.id:
        return
    await billing.remember_renewal(session, event.user.id, on=event.state == "active", kind=parsed.kind)
    if event.state == "failed":
        lang = detect_lang(event.user.language_code)
        await mascot.send(bot, event.user.id, "sad", t(lang, "pay.sub_failed"), premium_kb(lang))


@router.message(Command("gold", "premium"))
async def cmd_premium(message: Message, bot: Bot, lang: str) -> None:
    keyboard = premium_kb(lang)
    if keyboard is None:
        await message.answer(t(lang, "pay.no_app"))
        return
    text = t(lang, "pay.menu", post=settings.price_post, sub=settings.price_subscription)
    await mascot.send(bot, message.chat.id, "hero", text, keyboard)


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message, session: AsyncSession, lang: str) -> None:
    text = t(lang, "pay.support")
    if settings.support_contact:
        text += t(lang, "pay.support_contact", contact=html.escape(settings.support_contact))
    payments = await billing.list_payments(session, message.chat.id, limit=5)
    tz = await crud.user_tz(session, message.chat.id)
    if payments:
        text += t(lang, "pay.support_list", list="\n".join(
            f"{fmt_dt(p.created_at, tz, lang)} · {p.stars} ⭐\n<code>{html.escape(p.charge_id)}</code>" for p in payments))
    await message.answer(text, reply_markup=premium_kb(lang))


@router.message(Command("terms"))
async def cmd_terms(message: Message, lang: str) -> None:
    if settings.public_url:
        await message.answer(t(lang, "pay.terms", url=settings.public_url.rstrip("/") + "/app/terms.html"))
    else:
        await message.answer(t(lang, "pay.no_app"))


@router.message(Command("refund"), F.from_user.id.in_(settings.admin_ids))
async def cmd_refund(message: Message, command: CommandObject, session: AsyncSession, bot: Bot, lang: str) -> None:
    charge_id = (command.args or "").strip()
    key = await billing.refund_by_admin(bot, session, charge_id) if charge_id else "pay.admin_usage"
    await message.answer(t(lang, key))
