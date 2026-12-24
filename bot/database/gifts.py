"""Данные о подарках Telegram: по одной записи на каждое призовое место."""
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import (
    GiftSend,
    GiftStatus,
    Giveaway,
    GiveawayStatus,
    Payment,
    PayStatus,
)
from bot.utils.time import utcnow

CLOSED = 0  # запись с этим местом закрывает розыгрыш: счёт возвращён целиком


async def get_send(session: AsyncSession, send_id: int) -> GiftSend | None:
    return await session.scalar(select(GiftSend).where(GiftSend.id == send_id).execution_options(populate_existing=True))


async def by_place(session: AsyncSession, giveaway_id: int) -> dict[int, GiftSend]:
    rows = await session.scalars(select(GiftSend).where(
        GiftSend.giveaway_id == giveaway_id, GiftSend.place != CLOSED).execution_options(populate_existing=True))
    return {send.place: send for send in rows}


async def _is_closed(session: AsyncSession, giveaway_id: int) -> bool:
    return await session.scalar(select(GiftSend.id).where(
        GiftSend.giveaway_id == giveaway_id, GiftSend.place == CLOSED)) is not None


async def open_send(session: AsyncSession, giveaway_id: int, place: int, user_tg_id: int, gift: dict[str, Any]) -> GiftSend:
    """Запись о подарке за место. Если она уже есть, возвращает её — даже если она чужая."""
    if await _is_closed(session, giveaway_id):
        return GiftSend(giveaway_id=giveaway_id, place=place, user_tg_id=0, gift=gift, status=GiftStatus.SENT)
    session.add(GiftSend(giveaway_id=giveaway_id, place=place, user_tg_id=user_tg_id, gift=gift, status=GiftStatus.PENDING))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
    found = await session.scalar(select(GiftSend).where(GiftSend.giveaway_id == giveaway_id, GiftSend.place == place))
    assert found is not None
    return found


async def hand_over(session: AsyncSession, giveaway_id: int, place: int, owner_tg_id: int, gift: dict[str, Any]) -> GiftSend | None:
    """Подарок, который не достался победителю, переходит организатору. None — он уже отправлен или отправляется."""
    send = await open_send(session, giveaway_id, place, owner_tg_id, gift)
    if send.id is None:
        return None
    if send.user_tg_id != owner_tg_id:
        moved = await session.execute(update(GiftSend).where(
            GiftSend.id == send.id, GiftSend.status.in_((GiftStatus.PENDING, GiftStatus.REFUSED)),
        ).values(user_tg_id=owner_tg_id, status=GiftStatus.PENDING, tries=0))
        await session.commit()
        if not moved.rowcount:  # type: ignore[attr-defined]
            return None
    return await get_send(session, send.id)


async def begin_send(session: AsyncSession, send_id: int) -> bool:
    result = await session.execute(update(GiftSend).where(
        GiftSend.id == send_id, GiftSend.status.in_((GiftStatus.PENDING, GiftStatus.REFUSED)),
    ).values(status=GiftStatus.SENDING, at=utcnow()))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def end_send(session: AsyncSession, send_id: int, status: GiftStatus, *, failed: bool) -> None:
    await session.execute(update(GiftSend).where(GiftSend.id == send_id, GiftSend.status == GiftStatus.SENDING).values(
        status=status, tries=GiftSend.tries + int(failed)).execution_options(synchronize_session=False))
    await session.commit()


async def sends_to_retry(session: AsyncSession, before: datetime, limit: int = 20) -> Sequence[GiftSend]:
    """Отложенные отправки. Чем больше неудач подряд, тем реже пробуем."""
    rows = await session.scalars(select(GiftSend).where(
        GiftSend.status == GiftStatus.PENDING, GiftSend.at < before).order_by(GiftSend.at).limit(200))
    return [send for send in rows if send.at < before - timedelta(minutes=min(10 * send.tries, 360))][:limit]


async def unknown_send(session: AsyncSession, user_tg_id: int, at: datetime) -> GiftSend | None:
    """Отправка этому человеку, исход которой неизвестен и которая началась около времени операции."""
    return await session.scalar(select(GiftSend).where(
        GiftSend.user_tg_id == user_tg_id, GiftSend.status == GiftStatus.SENDING,
        GiftSend.at <= at + timedelta(minutes=2), GiftSend.at >= at - timedelta(minutes=10)).order_by(GiftSend.at).limit(1))


async def release_unknown(session: AsyncSession, before: datetime) -> None:
    await session.execute(update(GiftSend).where(
        GiftSend.status == GiftStatus.SENDING, GiftSend.at < before).values(status=GiftStatus.PENDING))
    await session.commit()


async def close_unsent(session: AsyncSession, giveaway_id: int) -> bool:
    """Закрывает розыгрыш для подарков, чтобы вернуть счёт. False — что-то уже отправлено или счёт уже возвращён."""
    if await by_place(session, giveaway_id):
        touched = await session.scalar(select(func.count(GiftSend.id)).where(
            GiftSend.giveaway_id == giveaway_id, GiftSend.place != CLOSED,
            GiftSend.status.in_((GiftStatus.SENT, GiftStatus.SENDING))))
        if touched:
            return False
        await session.execute(delete(GiftSend).where(GiftSend.giveaway_id == giveaway_id, GiftSend.place != CLOSED))
    session.add(GiftSend(giveaway_id=giveaway_id, place=CLOSED, user_tg_id=0, gift={}, status=GiftStatus.SENT))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def settled_places(session: AsyncSession, giveaway_id: int) -> set[int]:
    """Места, подарок за которые уже отправлен или отправляется."""
    return set(await session.scalars(select(GiftSend.place).where(
        GiftSend.giveaway_id == giveaway_id, GiftSend.status.in_((GiftStatus.SENT, GiftStatus.SENDING)))))


async def drop_waiting(session: AsyncSession, giveaway_id: int, place: int) -> bool:
    """Победитель сменился: освобождает место, если подарок ещё не ушёл. False — уже ушёл или в пути."""
    send = (await by_place(session, giveaway_id)).get(place)
    if send is None:
        return True
    if send.status in (GiftStatus.SENT, GiftStatus.SENDING):
        return False
    await session.delete(send)
    await session.commit()
    return True


async def unsettled(session: AsyncSession, closed_before: datetime, limit: int = 20) -> list[Giveaway]:
    """Давно завершённые розыгрыши с подарками, где отправлено не всё."""
    done = select(func.count(GiftSend.id)).where(
        GiftSend.giveaway_id == Giveaway.id, GiftSend.place != CLOSED,
        GiftSend.status.in_((GiftStatus.SENT, GiftStatus.SENDING))).scalar_subquery()
    closed = select(GiftSend.giveaway_id).where(GiftSend.place == CLOSED)
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.status == GiveawayStatus.FINISHED, Giveaway.gift_payment_id.is_not(None), Giveaway.closed_at < closed_before,
        Giveaway.closed_at > closed_before - timedelta(days=30), done < Giveaway.winners_count, Giveaway.id.not_in(closed),
    ).order_by(Giveaway.id).limit(limit)))


async def unreturned(session: AsyncSession) -> list[int]:
    """Счета, которые решили вернуть, но Telegram тогда не ответил."""
    return list(await session.scalars(select(Payment.id).join(Giveaway, Giveaway.gift_payment_id == Payment.id).join(
        GiftSend, GiftSend.giveaway_id == Giveaway.id).where(GiftSend.place == CLOSED, Payment.status == PayStatus.USED)))


async def owed(session: AsyncSession, owner_tg_id: int | None = None) -> list[tuple[Giveaway, set[int]]]:
    """Оплаченные розыгрыши, где подарки ещё могут понадобиться, и места, которые уже закрыты."""
    closed = select(GiftSend.giveaway_id).where(GiftSend.place == CLOSED)
    query = select(Giveaway).where(
        Giveaway.gift_payment_id.is_not(None), Giveaway.status != GiveawayStatus.CANCELLED, Giveaway.id.not_in(closed),
        or_(Giveaway.closed_at.is_(None), Giveaway.closed_at > utcnow() - timedelta(days=60)))
    if owner_tg_id is not None:
        query = query.where(Giveaway.owner_tg_id == owner_tg_id)
    return [(giveaway, await settled_places(session, giveaway.id)) for giveaway in list(await session.scalars(query))]


# ---------------------------------------------------------------- после восстановления базы


async def frozen_ids(session: AsyncSession) -> list[int]:
    return list(await session.scalars(select(Giveaway.id).where(Giveaway.frozen.is_(True)).order_by(Giveaway.id)))


async def thaw(session: AsyncSession, giveaway_ids: Sequence[int]) -> None:
    await session.execute(update(Giveaway).where(Giveaway.id.in_(giveaway_ids)).values(frozen=False))
    await session.commit()


async def sent_since(session: AsyncSession, since: datetime) -> list[GiftSend]:
    return list(await session.scalars(select(GiftSend).where(GiftSend.status == GiftStatus.SENT, GiftSend.place != CLOSED, GiftSend.at >= since)))


async def record_sent(session: AsyncSession, giveaway_id: int, place: int, user_tg_id: int, gift: dict[str, Any], at: datetime) -> None:
    """Подарок ушёл, а в копии базы об этом ещё не было."""
    send = (await by_place(session, giveaway_id)).get(place)
    if send is None:
        session.add(GiftSend(giveaway_id=giveaway_id, place=place, user_tg_id=user_tg_id, gift=gift, status=GiftStatus.SENT, at=at))
    else:
        send.user_tg_id, send.status, send.at = user_tg_id, GiftStatus.SENT, at
    await session.commit()
