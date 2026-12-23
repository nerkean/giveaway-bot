"""Оплата звёздами Telegram (XTR): золотой пост за один розыгрыш и подписка на месяц.

Золотой пост — это оплаченный Payment, который ещё не потрачен. При публикации он сначала
придерживается (held), а после выхода поста помечается потраченным; если пост не вышел, возвращается
владельцу и его можно использовать снова или вернуть звёзды.

Telegram сообщает об оплате один раз, поэтому sync_transactions дополнительно сверяет список
операций бота: оплата не потеряется, даже если в этот момент бот перезапускался.
"""
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import LabeledPrice, TransactionPartnerUser
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Payment, PayStatus, User
from bot.i18n import t
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

CURRENCY = "XTR"
POST, SUB = "post", "sub"
SUB_PERIOD = timedelta(days=30)  # другого периода Telegram не разрешает
HOLD_FOR = timedelta(minutes=10)  # дольше публикация не длится: значит, бот перезапустили посреди неё


class BillingError(Exception):
    """Ключ текста ошибки из i18n."""


def price(kind: str) -> int:
    return settings.price_post if kind == POST else settings.price_subscription


def make_payload(kind: str, user_id: int) -> str:
    return f"{kind}:{user_id}"


def parse_payload(payload: str | None) -> tuple[str, int] | None:
    match = re.fullmatch(rf"({POST}|{SUB}):(\d+)", payload or "")
    return (match[1], int(match[2])) if match else None


async def create_invoice(bot: Bot, session: AsyncSession, user_id: int, kind: str, lang: str) -> str:
    """Ссылка на счёт для WebApp.openInvoice."""
    if kind == SUB:
        user = await crud.get_user(session, user_id)
        if user and user.has_active_premium:
            raise BillingError("pay.already_sub")
    title = t(lang, f"pay.{kind}_title")
    return await bot.create_invoice_link(
        title=title, description=t(lang, f"pay.{kind}_text"), payload=make_payload(kind, user_id),
        currency=CURRENCY, prices=[LabeledPrice(label=title, amount=price(kind))],
        subscription_period=int(SUB_PERIOD.total_seconds()) if kind == SUB else None,
    )


# ---------------------------------------------------------------- приход и возврат


async def record_payment(
    session: AsyncSession, *, user_id: int, kind: str, stars: int, charge_id: str,
    paid_at: datetime, until: datetime | None = None,
) -> bool:
    """Записывает оплату. False — она уже записана (повтор от Telegram или сверка)."""
    if await session.scalar(select(Payment.id).where(Payment.charge_id == charge_id)) is not None:
        return False
    if await crud.get_user(session, user_id) is None:
        await crud.upsert_user(session, user_id, None, None)
    session.add(Payment(
        user_tg_id=user_id, kind=kind, stars=stars, charge_id=charge_id, created_at=paid_at, until=until,
        status=PayStatus.PAID if kind == POST else PayStatus.USED,
    ))
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        return False
    if kind == SUB and until:
        await _extend(session, user_id, until)
    await session.commit()
    logger.info("Payment recorded: %s, %s stars", kind, stars)
    return True


async def _extend(session: AsyncSession, user_id: int, until: datetime) -> None:
    user = await crud.get_user(session, user_id)
    assert user is not None
    if user.is_premium and user.premium_until is None:
        return  # бессрочная подписка, выданный вручную
    if user.premium_until is None or user.premium_until < until:
        user.is_premium, user.premium_until, user.renewal_off = True, until, False


async def mark_refunded(session: AsyncSession, charge_id: str) -> None:
    """Звёзды вернулись. Подписка заканчивается сразу, остальные оплаченные месяцы сохраняются."""
    payment = await session.scalar(select(Payment).where(Payment.charge_id == charge_id))
    if payment is None or payment.status == PayStatus.REFUNDED:
        return
    payment.status, payment.held_at = PayStatus.REFUNDED, None
    await session.flush()
    if payment.kind == SUB:
        user = await crud.get_user(session, payment.user_tg_id)
        if user and user.is_premium and user.premium_until is not None:
            user.premium_until = await session.scalar(
                select(Payment.until).where(
                    Payment.user_tg_id == user.tg_id, Payment.kind == SUB, Payment.status != PayStatus.REFUNDED,
                ).order_by(Payment.until.desc()).limit(1)
            ) or utcnow()
    await session.commit()


async def _change(session: AsyncSession, payment_id: int, before: PayStatus, **values: object) -> bool:
    result = await session.execute(
        update(Payment).where(Payment.id == payment_id, Payment.status == before).values(**values)
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def _refund(bot: Bot, session: AsyncSession, payment: Payment) -> None:
    """Возвращает звёзды по записи, которую уже придержали."""
    try:
        await bot.refund_star_payment(payment.user_tg_id, payment.charge_id)
    except TelegramBadRequest as error:
        if "ALREADY_REFUNDED" not in error.message.upper():
            raise
    await mark_refunded(session, payment.charge_id)


async def refund_credit(bot: Bot, session: AsyncSession, user_id: int, payment_id: int) -> None:
    """Возврат за неиспользованный золотой пост по просьбе покупателя."""
    payment = await session.scalar(select(Payment).where(Payment.id == payment_id, Payment.user_tg_id == user_id))
    if payment is None or payment.kind != POST or not await _change(
        session, payment_id, PayStatus.PAID, status=PayStatus.HELD, held_at=utcnow()
    ):
        raise BillingError("pay.refund_no")
    try:
        await _refund(bot, session, payment)
    except TelegramBadRequest as error:  # Telegram точно отказал: золотой пост остаётся у человека
        logger.error("Cannot refund stars: %s", error.message)
        await _change(session, payment_id, PayStatus.HELD, status=PayStatus.PAID, held_at=None)
        raise BillingError("pay.refund_failed") from error
    except TelegramAPIError as error:  # ответа нет, исход неизвестен: через 10 минут решит сверка
        logger.warning("Refund result is unknown: %s", error)
        raise BillingError("pay.refund_later") from error


async def refund_by_admin(bot: Bot, session: AsyncSession, charge_id: str) -> str:
    """Возврат любой оплаты командой /refund. Возвращает ключ текста с итогом."""
    payment = await session.scalar(select(Payment).where(Payment.charge_id == charge_id))
    if payment is None:
        return "pay.admin_unknown"
    if payment.status == PayStatus.REFUNDED:
        return "pay.admin_already"
    if payment.kind == SUB:
        await set_renewal(bot, session, payment.user_tg_id, on=False)
    try:
        await _refund(bot, session, payment)
    except TelegramAPIError as error:
        logger.error("Cannot refund stars: %s", error)
        return "pay.refund_failed"
    return "pay.admin_done"


# ---------------------------------------------------------------- подписка


async def has_renewing_subscription(session: AsyncSession, user_id: int) -> bool:
    user = await crud.get_user(session, user_id)
    if user is None or user.renewal_off or not user.has_active_premium:
        return False
    return await session.scalar(select(Payment.id).where(
        Payment.user_tg_id == user_id, Payment.kind == SUB, Payment.status != PayStatus.REFUNDED,
        Payment.until > utcnow()).limit(1)) is not None


async def set_renewal(bot: Bot, session: AsyncSession, user_id: int, *, on: bool) -> bool:
    """Включает или выключает автопродление. Оплаченный месяц в любом случае остаётся."""
    charges = await session.scalars(select(Payment.charge_id).where(
        Payment.user_tg_id == user_id, Payment.kind == SUB, Payment.status != PayStatus.REFUNDED,
        Payment.until > utcnow() - SUB_PERIOD).order_by(Payment.id.desc()).limit(3))
    for charge_id in charges:  # у продлений свои номера; подписку Telegram узнаёт по одному из них
        try:
            await bot.edit_user_star_subscription(user_id, charge_id, is_canceled=not on)
        except TelegramAPIError as error:
            logger.warning("Cannot change the renewal: %s", error)
            continue
        await remember_renewal(session, user_id, on=on)
        return True
    return False


async def remember_renewal(session: AsyncSession, user_id: int, *, on: bool) -> None:
    await session.execute(update(User).where(User.tg_id == user_id).values(renewal_off=not on))
    await session.commit()


# ---------------------------------------------------------------- золотой пост


async def list_credits(session: AsyncSession, user_id: int) -> list[Payment]:
    return list(await session.scalars(select(Payment).where(
        Payment.user_tg_id == user_id, Payment.kind == POST, Payment.status == PayStatus.PAID).order_by(Payment.id)))


async def list_payments(session: AsyncSession, user_id: int, limit: int = 20) -> list[Payment]:
    return list(await session.scalars(
        select(Payment).where(Payment.user_tg_id == user_id).order_by(Payment.id.desc()).limit(limit)))


class CreditHold:
    """Придержанный золотой пост. Не подтвердили — вернётся владельцу."""

    def __init__(self, payment_id: int | None) -> None:
        self.payment_id = payment_id  # None — платить не нужно: действует подписка
        self.giveaway_id: int | None = None

    def spend(self, giveaway_id: int) -> None:
        self.giveaway_id = giveaway_id


@asynccontextmanager
async def premium_for_one(session: AsyncSession, user_id: int) -> AsyncIterator[CreditHold]:
    """Даёт право на один золотой розыгрыш: по подписке или за оплаченный пост. BillingError — нечем платить."""
    user = await crud.get_user(session, user_id)
    hold = CreditHold(None)
    if not (user and user.has_active_premium):
        for payment in await list_credits(session, user_id):
            if await _change(session, payment.id, PayStatus.PAID, status=PayStatus.HELD, held_at=utcnow()):
                hold.payment_id = payment.id
                break
        else:
            raise BillingError("pay.no_credit")
    try:
        yield hold
    finally:
        if hold.payment_id is not None:
            values: dict[str, object] = (
                {"status": PayStatus.USED, "giveaway_id": hold.giveaway_id} if hold.giveaway_id
                else {"status": PayStatus.PAID}
            )
            async with session_maker() as fresh:  # основная сессия могла остаться в ошибке
                await _change(fresh, hold.payment_id, PayStatus.HELD, held_at=None, **values)


async def release_credit(session: AsyncSession, giveaway: Giveaway) -> bool:
    """Запланированный розыгрыш так и не вышел: золотой пост снова можно потратить или вернуть."""
    if giveaway.payment_id is None or giveaway.message_id is not None:
        return False
    return await _change(session, giveaway.payment_id, PayStatus.USED, status=PayStatus.PAID, giveaway_id=None)


# ---------------------------------------------------------------- сверка

_offset = 0


async def sync_transactions(bot: Bot) -> None:
    """Дописывает оплаты и возвраты, о которых бот не узнал сразу, и отпускает зависшие золотые посты."""
    global _offset
    while True:
        page = (await bot.get_star_transactions(offset=_offset, limit=100)).transactions
        async with session_maker() as session:
            for item in page:
                if isinstance(item.receiver, TransactionPartnerUser):
                    await mark_refunded(session, item.id)
                elif isinstance(item.source, TransactionPartnerUser):
                    parsed = parse_payload(item.source.invoice_payload)
                    if parsed is None:
                        continue
                    kind, user_id = parsed
                    paid_at = ensure_utc(item.date)
                    if await record_payment(
                        session, user_id=user_id, kind=kind, stars=item.amount, charge_id=item.id, paid_at=paid_at,
                        until=paid_at + SUB_PERIOD if kind == SUB else None,
                    ):
                        logger.warning("A missed payment was found and recorded")
        _offset += len(page)
        if len(page) < 100:
            break
    async with session_maker() as session:
        stale = await session.scalars(select(Payment).where(
            Payment.status == PayStatus.HELD, Payment.held_at < utcnow() - HOLD_FOR))
        for payment in list(stale):
            # Пост мог успеть выйти (или встать в расписание) до перезапуска — тогда золотой пост потрачен.
            used = await session.scalar(select(Giveaway.id).where(
                Giveaway.payment_id == payment.id,
                or_(Giveaway.message_id.is_not(None), Giveaway.status.in_((GiveawayStatus.SCHEDULED, GiveawayStatus.GATHERING)))))
            await _change(session, payment.id, PayStatus.HELD, held_at=None, giveaway_id=used,
                          status=PayStatus.USED if used else PayStatus.PAID)
