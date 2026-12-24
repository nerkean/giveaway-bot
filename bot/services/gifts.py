"""Призы, которые вручает сам бот: подарки Telegram и Telegram Premium.

Организатор заранее оплачивает их звёздами одним счётом вместе с комиссией сервиса. Победитель нажимает
«Забираю!», и бот отправляет подарок со своего баланса. Звёзды организатора никуда не теряются:
- розыгрыш отменили или победителей нет — весь счёт возвращается;
- часть подарков никто не забрал — они приходят самому организатору (вернуть часть счёта Telegram не умеет).

Отправка — это трата денег, поэтому второй раз наугад не отправляем. Если Telegram не ответил, запись остаётся
в статусе sending, пока её не подтвердит или не опровергнет список операций бота (billing.sync_transactions).
"""
import html
import logging
import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import TransactionPartnerUser
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud, flags
from bot.database import gifts as db
from bot.database.engine import session_maker
from bot.database.models import (
    Delivery,
    GiftSend,
    GiftStatus,
    Giveaway,
    GiveawayStatus,
    Participant,
)
from bot.i18n import t
from bot.keyboards.inline import insight_kb
from bot.utils import mascot
from bot.utils.telegram import headline
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

PREMIUM = {3: 1000, 6: 1500, 12: 2500}  # месяцев Premium и цена, которую назначил Telegram
CLAIM_HOURS = 72  # сколько ждём «Забираю!», если организатор не выбрал сам
KEEP_FOR = timedelta(days=30)  # дольше невостребованный подарок не храним
UNKNOWN_FOR = timedelta(minutes=5)  # столько ждём, прежде чем искать отправку в списке операций
CATALOG_FOR = 600.0


class GiftError(ValueError):
    """Ключ текста ошибки из i18n."""


@dataclass(slots=True, frozen=True)
class Offer:
    id: str
    stars: int
    emoji: str
    thumb: str | None  # file_id картинки


_catalog: tuple[float, list[Offer]] = (0.0, [])


async def catalog(bot: Bot) -> list[Offer]:
    """Подарки, которые точно не закончатся до конца розыгрыша: без ограниченного тиража."""
    global _catalog
    if not settings.gifts_enabled:
        return []
    if not _catalog[1] or time.monotonic() - _catalog[0] > CATALOG_FOR:
        offers = [
            Offer(gift.id, gift.star_count, gift.sticker.emoji or "🎁", gift.sticker.thumbnail.file_id if gift.sticker.thumbnail else None)
            for gift in (await bot.get_available_gifts()).gifts
            if gift.total_count is None and gift.personal_total_count is None and not gift.is_premium and gift.publisher_chat is None
        ]
        _catalog = (time.monotonic(), sorted(offers, key=lambda offer: (offer.stars, offer.id)))
    return _catalog[1]


async def open_for(user_id: int) -> bool:
    """Кому доступны подарки. Пока владелец не проверил их и не включил всем в панели — только администраторам."""
    if not settings.gifts_enabled or not settings.public_url:
        return False
    if user_id in settings.admin_ids:
        return True
    async with session_maker() as session:
        return await flags.is_on(session, flags.GIFTS)


async def parse(bot: Bot, raw: Any, places: int, user_id: int) -> list[dict[str, Any] | None] | None:
    """Подарки по местам: null | {id} | {premium: 3|6|12}. Цены берём у Telegram, а не из формы."""
    if not raw or not any(raw):
        return None
    if not await open_for(user_id):
        raise GiftError("gift.off")
    if not isinstance(raw, list) or len(raw) > places:
        raise GiftError("wa.outdated")
    try:
        offers = {offer.id: offer for offer in await catalog(bot)}
    except TelegramAPIError as error:
        logger.warning("Cannot load the gifts: %s", error)
        raise GiftError("gift.unavailable") from error
    gifts: list[dict[str, Any] | None] = []
    for item in raw:
        if not item:
            gifts.append(None)
        elif isinstance(item, dict) and type(item.get("premium")) is int and item["premium"] in PREMIUM:
            gifts.append({"premium": item["premium"], "stars": PREMIUM[item["premium"]]})
        elif isinstance(item, dict) and item.get("id") in offers:
            offer = offers[item["id"]]
            gifts.append({"id": offer.id, "stars": offer.stars, "emoji": offer.emoji})
        else:
            raise GiftError("gift.gone")
    return gifts


def name(gift: dict[str, Any], lang: str) -> str:
    """Название приза для поста, итогов и картинки."""
    if "premium" in gift:
        return t(lang, f"gift.premium_{gift['premium']}")
    return t(lang, "gift.name", emoji=gift["emoji"], stars=gift["stars"])


def gift_for(giveaway: Giveaway, place: int | None) -> dict[str, Any] | None:
    """Подарок за место. Как и обычные призы, последний достаётся всем остальным местам."""
    gifts = giveaway.gifts
    return gifts[min(place, len(gifts)) - 1] if gifts and place else None


def total(gifts: Sequence[dict[str, Any] | None], winners: int) -> int:
    chosen = [gifts[min(place, len(gifts)) - 1] for place in range(1, winners + 1)]
    return sum(gift["stars"] for gift in chosen if gift)


def fee(stars: int) -> int:
    return math.ceil(stars * settings.gift_fee_percent / 100)


# ---------------------------------------------------------------- вручение


async def award(bot: Bot, giveaway: Giveaway, winner: Participant) -> GiftSend | None:
    """Победитель нажал «Забираю!»: отправляет его подарок. Повторный вызов пробует ещё раз, если это безопасно."""
    gift = gift_for(giveaway, winner.place)
    if gift is None or winner.place is None:
        return None
    async with session_maker() as session:
        send = await db.open_send(session, giveaway.id, winner.place, winner.user_tg_id, gift)
    if send.user_tg_id != winner.user_tg_id:
        return None  # место уже закрыто: подарок ушёл организатору или прежнему победителю
    return await deliver(bot, giveaway, send)


async def deliver(bot: Bot, giveaway: Giveaway, send: GiftSend) -> GiftSend:
    """Одна попытка отправки. Начать её может только один процесс."""
    if giveaway.frozen:
        return send  # после восстановления базы ждём, пока владелец проверит, не ушёл ли этот подарок раньше
    async with session_maker() as session:
        if not await db.begin_send(session, send.id):
            return await db.get_send(session, send.id) or send
    lang, own = giveaway.lang or "ru", send.user_tg_id == giveaway.owner_tg_id
    text = t(lang, "gift.text_back" if own else "gift.text")
    status, broken = GiftStatus.SENT, False
    try:
        if "premium" in send.gift:
            await bot.gift_premium_subscription(send.user_tg_id, send.gift["premium"], send.gift["stars"], text=text)
        else:
            await bot.send_gift(send.gift["id"], user_id=send.user_tg_id, text=text)
    except (TelegramNetworkError, TelegramServerError) as error:
        logger.warning("Giveaway #%s: the fate of a gift is unknown: %s", giveaway.id, error)
        status = GiftStatus.SENDING
    except TelegramRetryAfter:
        status = GiftStatus.PENDING
    except TelegramAPIError as error:  # Telegram точно отказал, звёзды не списаны
        reason = error.message.upper()
        refused = any(word in reason for word in ("DISALLOWED", "PRIVACY", "NOT_ALLOWED", "BOT WAS BLOCKED"))
        status, broken = GiftStatus.REFUSED if refused else GiftStatus.PENDING, not refused
        if broken:
            hint = "not enough stars on the bot's balance" if "BALANCE" in reason else error.message
            logger.error("Giveaway #%s: a paid gift cannot be sent: %s", giveaway.id, hint)
    async with session_maker() as session:
        await db.end_send(session, send.id, status, failed=broken)
        if status == GiftStatus.SENT and not own:
            await crud.set_delivery(session, giveaway.id, send.user_tg_id, Delivery.YES)
        fresh = await db.get_send(session, send.id)
    if status == GiftStatus.SENT:
        logger.info("Giveaway #%s: a gift for place %s is sent", giveaway.id, send.place)
    return fresh or send


def state(giveaway: Giveaway, winner: Participant, send: GiftSend | None) -> dict[str, Any] | None:
    """Для страницы победителя: wait — ещё не забрал, sent — у него, refused — нужно разрешить подарки, soon — в пути."""
    gift = gift_for(giveaway, winner.place)
    if gift is None:
        return None
    if send is None or send.user_tg_id != winner.user_tg_id:
        label = "wait"
    else:
        label = {GiftStatus.SENT: "sent", GiftStatus.REFUSED: "refused"}.get(GiftStatus(send.status), "soon")
    return {"state": label, "premium": gift.get("premium"), "id": gift.get("id"), "emoji": gift.get("emoji"), "stars": gift["stars"]}


# ---------------------------------------------------------------- остатки и возвраты


async def refund(bot: Bot, giveaway: Giveaway) -> bool:
    """Возвращает организатору весь счёт, если ни один подарок не ушёл. False — возвращать нечего или уже нельзя."""
    from bot.services import billing

    if giveaway.gift_payment_id is None or giveaway.frozen:
        return False
    async with session_maker() as session:
        if not await db.close_unsent(session, giveaway.id):
            return False
        done = await billing.refund_gifts(bot, session, giveaway.gift_payment_id)
    if done:
        logger.info("Giveaway #%s: the stars for its gifts are returned", giveaway.id)
    return done


async def _tell_owner(bot: Bot, giveaway: Giveaway, key: str, count: int = 0) -> None:
    lang = giveaway.lang or "ru"
    try:
        await mascot.send(bot, giveaway.owner_tg_id, "wave", t(
            lang, key, title=html.escape(headline(giveaway.text, 80)), count=count), insight_kb(lang, giveaway.id, "kb.open_giveaway"))
    except TelegramAPIError as error:
        logger.info("The organizer was not told about the gifts: %s", error)


async def _return_all(bot: Bot, giveaway: Giveaway) -> None:
    if await refund(bot, giveaway):
        await _tell_owner(bot, giveaway, "gift.refunded")


async def _return_some(bot: Bot, giveaway: Giveaway, places: Sequence[int]) -> None:
    """Неразыгранные подарки приходят организатору."""
    sent = 0
    for place in places:
        gift = gift_for(giveaway, place)
        if gift is None:
            continue
        async with session_maker() as session:
            send = await db.hand_over(session, giveaway.id, place, giveaway.owner_tg_id, gift)
        if send is not None and send.status != GiftStatus.SENT:
            sent += (await deliver(bot, giveaway, send)).status == GiftStatus.SENT
    if sent:
        await _tell_owner(bot, giveaway, "gift.returned", sent)


async def after_draw(bot: Bot, giveaway: Giveaway, winners: Sequence[Participant]) -> None:
    """Итоги подведены. Победителей нет — возвращаем счёт; их меньше, чем подарков, — лишние отдаём организатору."""
    if giveaway.gift_payment_id is None or not giveaway.gifts:
        return
    if not winners:
        await _return_all(bot, giveaway)
        return
    taken = {winner.place for winner in winners}
    spare = [p for p in range(1, giveaway.winners_count + 1) if p not in taken and gift_for(giveaway, p)]
    if spare:
        await _return_some(bot, giveaway, spare)


async def settle(bot: Bot) -> None:
    """Раз в 10 минут: повторяет отложенные отправки и закрывает розыгрыши, где подарки так и не забрали."""
    async with session_maker() as session:
        waiting = await db.sends_to_retry(session, utcnow() - timedelta(minutes=5))
    for send in waiting:
        async with session_maker() as session:
            giveaway = await crud.get_giveaway(session, send.giveaway_id)
        if giveaway:
            await deliver(bot, giveaway, send)
    from bot.services import billing

    async with session_maker() as session:
        for payment_id in await db.unreturned(session):
            await billing.refund_gifts(bot, session, payment_id)
    async with session_maker() as session:
        old = await db.unsettled(session, utcnow() - KEEP_FOR)
    for giveaway in old:
        async with session_maker() as session:
            closed = await db.settled_places(session, giveaway.id)
        rest = [p for p in range(1, giveaway.winners_count + 1) if p not in closed and gift_for(giveaway, p)]
        if rest and closed:
            await _return_some(bot, giveaway, rest)
        elif rest:
            await _return_all(bot, giveaway)


async def confirm(session: AsyncSession, user_id: int, stars: int, at: datetime) -> None:
    """В списке операций нашлась отправка подарка: если мы о ней не знали наверняка, теперь знаем."""
    send = await db.unknown_send(session, user_id, at)
    if send is None or send.gift["stars"] != stars:
        return
    await db.end_send(session, send.id, GiftStatus.SENT, failed=False)
    giveaway = await crud.get_giveaway(session, send.giveaway_id)
    if giveaway and user_id != giveaway.owner_tg_id:
        await crud.set_delivery(session, send.giveaway_id, user_id, Delivery.YES)
    logger.info("Giveaway #%s: a gift is confirmed by the list of transactions", send.giveaway_id)


async def reconcile(bot: Bot, since: datetime) -> tuple[int, list[int]]:
    """Базу восстановили из копии: ищет в операциях Telegram подарки, которые ушли уже после неё, и отмечает их.

    Возвращает, сколько нашли, и розыгрыши, где ничего не дарим и не возвращаем, пока владелец не проверит сам:
    подарки после копии были, но кому из победителей какой, определить нельзя.
    """
    spent: list[tuple[int, int, datetime]] = []
    offset = 0
    while page := (await bot.get_star_transactions(offset=offset, limit=100)).transactions:
        offset += len(page)
        spent += [(item.receiver.user.id, item.amount, ensure_utc(item.date)) for item in page
                  if isinstance(item.receiver, TransactionPartnerUser)
                  and item.receiver.transaction_type in ("gift_purchase", "premium_purchase") and ensure_utc(item.date) >= since]
    found = 0
    async with session_maker() as session:
        for send in await db.sent_since(session, since - timedelta(minutes=2)):  # эти уже есть в копии
            known = next((one for one in spent if one[:2] == (send.user_tg_id, send.gift["stars"])), None)
            if known:
                spent.remove(known)
        frozen = await db.frozen_ids(session)
        settled = []
        for giveaway_id in frozen:
            giveaway = await crud.get_giveaway(session, giveaway_id)
            assert giveaway is not None
            winners = {w.place: w for w in await crud.list_winners(session, giveaway_id) if w.place}
            closed = await db.settled_places(session, giveaway_id)
            wanted = {place: gift for place in range(1, giveaway.winners_count + 1) if (gift := gift_for(giveaway, place)) and place not in closed}
            if giveaway.status == GiveawayStatus.FINISHED:
                for place, gift in list(wanted.items()):
                    # Победителю, а если место осталось без него — организатору.
                    person = winners[place].user_tg_id if place in winners else giveaway.owner_tg_id
                    match = next((one for one in spent if one[:2] == (person, gift["stars"])), None)
                    if match is None:
                        continue
                    spent.remove(match)
                    await db.record_sent(session, giveaway_id, place, person, gift, match[2])
                    if place in winners:
                        await crud.claim_prize(session, giveaway_id, person, delivered=True)
                        await crud.set_delivery(session, giveaway_id, person, Delivery.YES)
                    del wanted[place]
                    found += 1
            if not wanted:
                settled.append(giveaway_id)
        await db.thaw(session, frozen if not spent else settled)
        return found, await db.frozen_ids(session)


async def release_unknown(session: AsyncSession, synced_at: datetime) -> None:
    """Операции прочитаны позже отправки, а подарка в них нет: значит, он не ушёл и его можно отправить снова."""
    await db.release_unknown(session, ensure_utc(synced_at) - UNKNOWN_FOR)



async def owed_stars(session: AsyncSession, owner_tg_id: int | None = None) -> int:
    """Сколько звёзд на балансе бота лежит для ещё не вручённых подарков."""
    total_owed = 0
    for giveaway, closed in await db.owed(session, owner_tg_id):
        for place in range(1, giveaway.winners_count + 1):
            gift = gift_for(giveaway, place)
            total_owed += gift["stars"] if gift and place not in closed else 0
    return total_owed
