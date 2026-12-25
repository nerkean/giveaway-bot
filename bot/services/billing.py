"""Оплата звёздами Telegram (XTR): золотой пост, подписки на месяц, тарифы на год и подарки победителям.

Золотой пост — это оплаченный Payment, который ещё не потрачен. При публикации он сначала
придерживается (held), а после выхода поста помечается потраченным; если пост не вышел, возвращается
владельцу и его можно использовать снова или вернуть звёзды.

Год — разовый платёж: Telegram сам продлевает только 30-дневные подписки. Он прибавляется к тому, что уже оплачено,
а продление месяца бот отключает, чтобы человек не платил дважды. За две недели до конца приходит напоминание.

Telegram сообщает об оплате один раз, поэтому sync_transactions дополнительно сверяет список
операций бота: оплата не потеряется, даже если в этот момент бот перезапускался.
"""
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import NamedTuple

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import LabeledPrice, TransactionPartnerUser
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud, flags
from bot.database import gifts as gift_db
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Payment, PayStatus, User
from bot.i18n import t
from bot.keyboards.inline import premium_kb
from bot.services import gifts
from bot.utils import mascot
from bot.utils.time import DEFAULT_TZ, ensure_utc, fmt_dt, utcnow

logger = logging.getLogger(__name__)

CURRENCY = "XTR"
POST, SUB, BRAND, GIFTS = "post", "sub", "brand", "gifts"
YEAR, INK_YEAR = "year", "inkyear"
SUBSCRIPTIONS = (SUB, BRAND)  # продлеваются сами
YEARLY = {YEAR: SUB, INK_YEAR: BRAND}  # разовая оплата на год и месячный тариф, который она заменяет
SUB_PERIOD = timedelta(days=30)  # другого периода Telegram не разрешает
YEAR_PERIOD = timedelta(days=365)
RENEW_EARLY = timedelta(days=45)  # за столько до конца можно купить следующий год
REMIND_BEFORE = timedelta(days=14)
HOLD_FOR = timedelta(minutes=10)  # дольше публикация не длится: значит, бот перезапустили посреди неё


class BillingError(Exception):
    """Ключ текста ошибки из i18n."""


def price(kind: str) -> int:
    return {POST: settings.price_post, SUB: settings.price_subscription, BRAND: settings.price_brand,
            YEAR: settings.price_year, INK_YEAR: settings.price_brand_year}[kind]


class Payload(NamedTuple):
    kind: str
    user_id: int
    parts: dict[str, int] | None = None  # из чего сложился счёт за подарки: {gifts, fee, post}


def make_payload(kind: str, user_id: int, parts: dict[str, int] | None = None) -> str:
    return f"{kind}:{user_id}" + (f":{parts['gifts']}.{parts['fee']}.{parts['post']}" if parts else "")


def parse_payload(payload: str | None) -> Payload | None:
    match = re.fullmatch(rf"({POST}|{SUB}|{BRAND}|{GIFTS}|{YEAR}|{INK_YEAR}):(\d+)(?::(\d+)\.(\d+)\.(\d+))?", payload or "")
    if match is None or (match[1] == GIFTS) != bool(match[3]):
        return None
    parts = {"gifts": int(match[3]), "fee": int(match[4]), "post": int(match[5])} if match[3] else None
    return Payload(match[1], int(match[2]), parts)


async def years_open(session: AsyncSession, user_id: int) -> bool:
    """Продаём ли год этому человеку. Пока владелец не включил продажу в панели, год видят только администраторы."""
    return user_id in settings.admin_ids or await flags.is_on(session, flags.YEAR)


def can_take_year(user: User | None, kind: str) -> bool:
    """Год можно взять, пока оплачено не слишком много вперёд: иначе легко купить его дважды."""
    if user is None:
        return True
    if kind == INK_YEAR:
        return user.brand_until is None or user.brand_until - utcnow() < RENEW_EARLY
    if user.has_brand:
        return False  # «Свои чернила» уже включают золотой месяц
    return not user.has_active_premium or bool(user.premium_until and user.premium_until - utcnow() < RENEW_EARLY)


async def create_invoice(bot: Bot, session: AsyncSession, user_id: int, kind: str, lang: str) -> str:
    """Ссылка на счёт для WebApp.openInvoice."""
    user = await crud.get_user(session, user_id)
    if kind in YEARLY and not await years_open(session, user_id):
        raise BillingError("pay.year_off")
    if user and ((kind == SUB and user.has_active_premium) or (kind == BRAND and user.has_brand)):
        raise BillingError("pay.already_sub")
    if kind in YEARLY and not can_take_year(user, kind):
        raise BillingError("pay.already_year")
    title = t(lang, f"pay.{kind}_title")
    return await bot.create_invoice_link(
        title=title, description=t(lang, f"pay.{kind}_text"), payload=make_payload(kind, user_id),
        currency=CURRENCY, prices=[LabeledPrice(label=title, amount=price(kind))],
        subscription_period=int(SUB_PERIOD.total_seconds()) if kind in SUBSCRIPTIONS else None,
    )


async def create_gift_invoice(bot: Bot, user_id: int, parts: dict[str, int], lang: str) -> str:
    """Один счёт за всё: подарки, комиссию и, если нужно, золотой пост."""
    title = t(lang, "pay.gifts_title")
    text = t(lang, "pay.gifts_text", gifts=parts["gifts"], fee=parts["fee"])
    return await bot.create_invoice_link(
        title=title, description=text + (t(lang, "pay.gifts_post", post=parts["post"]) if parts["post"] else ""),
        payload=make_payload(GIFTS, user_id, parts), currency=CURRENCY, prices=[LabeledPrice(label=title, amount=sum(parts.values()))])


# ---------------------------------------------------------------- приход и возврат


async def record_payment(
    session: AsyncSession, *, user_id: int, kind: str, stars: int, charge_id: str,
    paid_at: datetime, until: datetime | None = None, parts: dict[str, int] | None = None,
) -> bool:
    """Записывает оплату. False — она уже записана (повтор от Telegram или сверка)."""
    if await session.scalar(select(Payment.id).where(Payment.charge_id == charge_id)) is not None:
        return False
    if await crud.get_user(session, user_id) is None:
        await crud.upsert_user(session, user_id, None, None)
    session.add(Payment(
        user_tg_id=user_id, kind=kind, stars=stars, charge_id=charge_id, created_at=paid_at, until=until, parts=parts,
        status=PayStatus.USED if kind in SUBSCRIPTIONS or kind in YEARLY else PayStatus.PAID,
    ))
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        return False
    if kind in SUBSCRIPTIONS and until:
        await _extend(session, user_id, until, kind)
    if kind in YEARLY:
        until = await _add_year(session, user_id, paid_at, kind)
        await session.execute(update(Payment).where(Payment.charge_id == charge_id).values(until=until))
    await session.commit()
    logger.info("Payment recorded: %s, %s stars", kind, stars)
    return True


async def _extend(session: AsyncSession, user_id: int, until: datetime, kind: str) -> None:
    user = await crud.get_user(session, user_id)
    assert user is not None
    if kind == BRAND:
        if user.brand_until is None or user.brand_until < until:
            await _pause_year(session, user, until - max(user.brand_until or utcnow(), utcnow()))
            user.brand_until, user.brand_renewal_off = until, False
        return
    if user.is_premium and user.premium_until is None:
        return  # бессрочная подписка, выданный вручную
    if user.premium_until is None or user.premium_until < until:
        user.is_premium, user.premium_until, user.renewal_off = True, until, False


async def _pause_year(session: AsyncSession, user: User, gap: timedelta) -> None:
    """Пока действуют «Свои чернила», оплаченный золотой год ждёт: его дни не сгорают, а сдвигаются."""
    if user.premium_until is None or gap <= timedelta(0):
        return
    years = list(await session.scalars(select(Payment).where(
        Payment.user_tg_id == user.tg_id, Payment.kind == YEAR, Payment.status != PayStatus.REFUNDED, Payment.until > utcnow())))
    for year in years:
        assert year.until is not None
        year.until += gap
    if years:
        user.premium_until += gap


async def _add_year(session: AsyncSession, user_id: int, paid_at: datetime, kind: str) -> datetime | None:
    """Год прибавляется к тому, что уже оплачено. None — у человека бессрочная подписка, прибавлять не к чему."""
    user = await crud.get_user(session, user_id)
    assert user is not None
    if kind == INK_YEAR:
        await _pause_year(session, user, YEAR_PERIOD)
        user.brand_until = max(paid_at, user.brand_until or paid_at) + YEAR_PERIOD
        return user.brand_until
    if user.is_premium and user.premium_until is None:
        return None
    user.is_premium, user.premium_until = True, max(paid_at, user.premium_until or paid_at) + YEAR_PERIOD
    return user.premium_until


async def _take_year_back(session: AsyncSession, payment: Payment) -> None:
    """Год вернули: остаётся то, что было оплачено без него."""
    user = await crud.get_user(session, payment.user_tg_id)
    if user is None:
        return
    now = utcnow()
    monthly = await session.scalar(select(Payment.until).where(
        Payment.user_tg_id == user.tg_id, Payment.kind == YEARLY[payment.kind], Payment.status != PayStatus.REFUNDED,
    ).order_by(Payment.until.desc()).limit(1)) or now
    if payment.kind == INK_YEAR:
        user.brand_until = max(monthly, (user.brand_until or now) - YEAR_PERIOD, now)
    elif user.is_premium and user.premium_until is not None:
        user.premium_until = max(monthly, user.premium_until - YEAR_PERIOD, now)


async def mark_refunded(session: AsyncSession, charge_id: str) -> None:
    """Звёзды вернулись. Подписка заканчивается сразу, остальные оплаченные месяцы сохраняются."""
    payment = await session.scalar(select(Payment).where(Payment.charge_id == charge_id))
    if payment is None or payment.status == PayStatus.REFUNDED:
        return
    payment.status, payment.held_at = PayStatus.REFUNDED, None
    await session.flush()
    if payment.kind in YEARLY:
        await _take_year_back(session, payment)
    if payment.kind in SUBSCRIPTIONS:
        user = await crud.get_user(session, payment.user_tg_id)
        same = [payment.kind, *(year for year, month in YEARLY.items() if month == payment.kind)]
        left = await session.scalar(select(Payment.until).where(
            Payment.user_tg_id == payment.user_tg_id, Payment.kind.in_(same), Payment.status != PayStatus.REFUNDED,
        ).order_by(Payment.until.desc()).limit(1)) or utcnow()
        if user and payment.kind == BRAND:
            user.brand_until = left
        elif user and user.is_premium and user.premium_until is not None:
            user.premium_until = left
    giveaway_id = payment.giveaway_id
    await session.commit()
    if payment.kind == GIFTS and giveaway_id:  # подарки больше не оплачены: отправлять их за счёт бота нельзя
        await gift_db.close_unsent(session, giveaway_id)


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
    if payment is None or payment.kind not in (POST, GIFTS) or not payment.stars or not await _change(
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
    if not payment.stars:
        return "pay.admin_free"
    if payment.kind in SUBSCRIPTIONS:
        await set_renewal(bot, session, payment.user_tg_id, on=False, kind=payment.kind)
    if payment.kind == GIFTS and payment.giveaway_id:
        await gift_db.close_unsent(session, payment.giveaway_id)
        if await gift_db.settled_places(session, payment.giveaway_id) - {gift_db.CLOSED}:
            return "pay.admin_gifts"
    try:
        await _refund(bot, session, payment)
    except TelegramAPIError as error:
        logger.error("Cannot refund stars: %s", error)
        return "pay.refund_failed"
    return "pay.admin_done"


async def refund_gifts(bot: Bot, session: AsyncSession, payment_id: int) -> bool:
    """Весь счёт за подарки — обратно организатору. Telegram не ответил — вернёт администратор или следующая попытка."""
    payment = await session.scalar(select(Payment).where(Payment.id == payment_id))
    if payment is None or payment.status == PayStatus.REFUNDED:
        return False
    try:
        await _refund(bot, session, payment)
    except TelegramAPIError as error:
        logger.error("Cannot return the stars for gifts, use /refund %s: %s", payment.charge_id, error)
        return False
    return True


# ---------------------------------------------------------------- подписка


async def has_renewing_subscription(session: AsyncSession, user_id: int, kind: str = SUB) -> bool:
    user = await crud.get_user(session, user_id)
    if user is None or (user.brand_renewal_off or not user.has_brand if kind == BRAND else user.renewal_off or not user.has_active_premium):
        return False
    return await session.scalar(select(Payment.id).where(
        Payment.user_tg_id == user_id, Payment.kind == kind, Payment.status != PayStatus.REFUNDED,
        Payment.until > utcnow()).limit(1)) is not None


async def set_renewal(bot: Bot, session: AsyncSession, user_id: int, *, on: bool, kind: str = SUB) -> bool:
    """Включает или выключает автопродление. Оплаченный месяц в любом случае остаётся."""
    charges = await session.scalars(select(Payment.charge_id).where(
        Payment.user_tg_id == user_id, Payment.kind == kind, Payment.status != PayStatus.REFUNDED,
        Payment.until > utcnow() - SUB_PERIOD).order_by(Payment.id.desc()).limit(3))
    for charge_id in list(charges):  # у продлений свои номера; подписку Telegram узнаёт по одному из них
        try:
            await bot.edit_user_star_subscription(user_id, charge_id, is_canceled=not on)
        except TelegramAPIError as error:
            logger.warning("Cannot change the renewal: %s", error)
            continue
        await remember_renewal(session, user_id, on=on, kind=kind)
        return True
    return False


async def remember_renewal(session: AsyncSession, user_id: int, *, on: bool, kind: str = SUB) -> None:
    column = "brand_renewal_off" if kind == BRAND else "renewal_off"
    await session.execute(update(User).where(User.tg_id == user_id).values({column: not on}))
    await session.commit()


async def stop_covered(bot: Bot, session: AsyncSession, user_id: int, kind: str) -> bool:
    """Покупка уже включает тариф, который продлевается сам: отключаем продление, чтобы человек не платил дважды.

    False — Telegram не дал отключить, и человеку нужно сделать это самому.
    """
    done = True
    for smaller in {BRAND: (SUB,), YEAR: (SUB,), INK_YEAR: (SUB, BRAND)}.get(kind, ()):
        if await has_renewing_subscription(session, user_id, smaller) and not await set_renewal(
                bot, session, user_id, on=False, kind=smaller):
            logger.error("Cannot turn off the renewal of a plan that a new purchase already covers")
            done = False
    return done


async def remind_years(bot: Bot) -> None:
    """За две недели до конца года пишем один раз: сам он не продлится. Уже продлил — молчим."""
    now = utcnow()
    async with session_maker() as session:
        ending = list(await session.scalars(select(Payment).where(
            Payment.kind.in_(YEARLY), Payment.status != PayStatus.REFUNDED, Payment.told.is_(False),
            Payment.until > now, Payment.until <= now + REMIND_BEFORE).order_by(Payment.until).limit(50)))
    for payment in ending:
        async with session_maker() as session:
            claimed = await session.execute(update(Payment).where(Payment.id == payment.id, Payment.told.is_(False)).values(told=True))
            await session.commit()
            user = await crud.get_user(session, payment.user_tg_id)
        if not claimed.rowcount or user is None or payment.until is None:  # type: ignore[attr-defined]
            continue
        until = user.brand_until if payment.kind == INK_YEAR else user.premium_until
        if until is None or until > payment.until + timedelta(days=1):
            continue
        lang = user.lang or ("en" if user.menu_url else user.digest_lang or "ru")
        try:
            await mascot.send(bot, user.tg_id, "wave", t(
                lang, f"pay.ending_{payment.kind}", until=fmt_dt(payment.until, user.tz or DEFAULT_TZ, lang)), premium_kb(lang))
        except TelegramAPIError as error:
            logger.info("The end of a yearly plan was not announced: %s", error)


# ---------------------------------------------------------------- золотой пост


async def list_credits(session: AsyncSession, user_id: int) -> list[Payment]:
    return list(await session.scalars(select(Payment).where(
        Payment.user_tg_id == user_id, Payment.kind == POST, Payment.status == PayStatus.PAID).order_by(Payment.id)))


async def list_payments(session: AsyncSession, user_id: int, limit: int = 20) -> list[Payment]:
    return list(await session.scalars(
        select(Payment).where(Payment.user_tg_id == user_id).order_by(Payment.id.desc()).limit(limit)))


async def gift_credit(session: AsyncSession, user_id: int, stars: int, fee: int, *, post: bool) -> Payment | None:
    """Оплаченный, но ещё не потраченный счёт ровно за такие подарки. post — вместе с золотым постом, если такой есть."""
    rows = [p for p in await session.scalars(select(Payment).where(
        Payment.user_tg_id == user_id, Payment.kind == GIFTS, Payment.status == PayStatus.PAID).order_by(Payment.id))
        if p.parts and p.parts["gifts"] == stars and p.parts["fee"] == fee]
    return next((p for p in rows if bool(p.parts and p.parts["post"]) == post), rows[0] if rows else None)


class CreditHold:
    """Придержанные оплаты. Не подтвердили — вернутся владельцу."""

    def __init__(self) -> None:
        self.payment_id: int | None = None  # золотой пост; None — платить не нужно: действует подписка
        self.gift_payment_id: int | None = None
        self.golden = False
        self.giveaway_id: int | None = None

    def spend(self, giveaway_id: int) -> None:
        self.giveaway_id = giveaway_id


@asynccontextmanager
async def purchase(
    session: AsyncSession, user_id: int, *, golden: bool, bill: tuple[int, int] | None = None
) -> AsyncIterator[CreditHold]:
    """Придерживает всё, что нужно для публикации: золотой пост и счёт за подарки bill = (звёзды, комиссия).

    BillingError — чего-то не оплатили."""
    user = await crud.get_user(session, user_id)
    hold = CreditHold()
    hold.golden = golden or bool(user and user.has_active_premium)
    free = bool(user and user.has_active_premium)
    try:
        if bill:
            paid = await gift_credit(session, user_id, *bill, post=golden and not free)
            if paid is None or not await _change(session, paid.id, PayStatus.PAID, status=PayStatus.HELD, held_at=utcnow()):
                raise BillingError("gift.not_paid")
            hold.gift_payment_id = paid.id
            free = free or bool(paid.parts and paid.parts["post"])
        if golden and not free:
            for payment in await list_credits(session, user_id):
                if await _change(session, payment.id, PayStatus.PAID, status=PayStatus.HELD, held_at=utcnow()):
                    hold.payment_id = payment.id
                    break
            else:
                raise BillingError("pay.no_credit")
        yield hold
    finally:
        values: dict[str, object] = (
            {"status": PayStatus.USED, "giveaway_id": hold.giveaway_id} if hold.giveaway_id else {"status": PayStatus.PAID})
        for payment_id in (hold.payment_id, hold.gift_payment_id):
            if payment_id is not None:
                async with session_maker() as fresh:  # основная сессия могла остаться в ошибке
                    await _change(fresh, payment_id, PayStatus.HELD, held_at=None, **values)


@asynccontextmanager
async def premium_for_one(session: AsyncSession, user_id: int) -> AsyncIterator[CreditHold]:
    """Даёт право на один золотой розыгрыш: по подписке или за оплаченный пост. BillingError — нечем платить."""
    async with purchase(session, user_id, golden=True) as hold:
        yield hold


async def release_credit(session: AsyncSession, giveaway: Giveaway) -> bool:
    """Запланированный розыгрыш так и не вышел: золотой пост снова можно потратить или вернуть."""
    if giveaway.payment_id is None or giveaway.message_id is not None:
        return False
    return await _change(session, giveaway.payment_id, PayStatus.USED, status=PayStatus.PAID, giveaway_id=None)


# ---------------------------------------------------------------- сверка

_offset = 0


def forget_sync() -> None:
    """Базу заменили: операции нужно сверить с самого начала."""
    global _offset
    _offset = 0


async def sync_transactions(bot: Bot) -> None:
    """Дописывает оплаты и возвраты, о которых бот не узнал сразу, и отпускает зависшие золотые посты."""
    global _offset
    started = utcnow()
    while True:
        page = (await bot.get_star_transactions(offset=_offset, limit=100)).transactions
        async with session_maker() as session:
            for item in page:
                if isinstance(item.receiver, TransactionPartnerUser):
                    if item.receiver.transaction_type in ("gift_purchase", "premium_purchase"):
                        await gifts.confirm(session, item.receiver.user.id, item.amount, ensure_utc(item.date))
                    else:
                        await mark_refunded(session, item.id)
                elif isinstance(item.source, TransactionPartnerUser):
                    parsed = parse_payload(item.source.invoice_payload)
                    if parsed is None:
                        continue
                    kind, user_id, parts = parsed
                    paid_at = ensure_utc(item.date)
                    if await record_payment(
                        session, user_id=user_id, kind=kind, stars=item.amount, charge_id=item.id, paid_at=paid_at,
                        until=paid_at + SUB_PERIOD if kind in SUBSCRIPTIONS else None, parts=parts,
                    ):
                        logger.warning("A missed payment was found and recorded")
        _offset += len(page)
        if len(page) < 100:
            break
    async with session_maker() as session:
        await gifts.release_unknown(session, started)
        stale = await session.scalars(select(Payment).where(
            Payment.status == PayStatus.HELD, Payment.held_at < utcnow() - HOLD_FOR))
        for payment in list(stale):
            # Пост мог успеть выйти (или встать в расписание) до перезапуска — тогда золотой пост потрачен.
            used = await session.scalar(select(Giveaway.id).where(
                or_(Giveaway.payment_id == payment.id, Giveaway.gift_payment_id == payment.id),
                or_(Giveaway.message_id.is_not(None), Giveaway.status.in_((GiveawayStatus.SCHEDULED, GiveawayStatus.GATHERING)))))
            await _change(session, payment.id, PayStatus.HELD, held_at=None, giveaway_id=used,
                          status=PayStatus.USED if used else PayStatus.PAID)
