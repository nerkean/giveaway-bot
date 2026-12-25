"""Функции доступа к данным. Каждая функция, меняющая данные, сама делает commit."""
import random
import secrets
from collections.abc import Sequence
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Any

from sqlalchemy import (
    ColumnElement,
    and_,
    case,
    delete,
    exists,
    func,
    null,
    or_,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, aliased

from bot.database.models import (
    BlockedJoin,
    BonusTicket,
    Channel,
    Delivery,
    Draw,
    ErrorNote,
    GiftSend,
    Giveaway,
    GiveawayStatus,
    GoldVisit,
    Listing,
    Participant,
    Partner,
    Report,
    Scratch,
    Stage,
    User,
    Visit,
    Vote,
)
from bot.database.partners import is_busy_partner
from bot.utils.time import DEFAULT_TZ, utcnow

# ---------------------------------------------------------------- users


async def get_user(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.tg_id == tg_id))


async def upsert_user(
    session: AsyncSession, tg_id: int, username: str | None, first_name: str | None
) -> User:
    user = await get_user(session, tg_id)
    if user is None:
        user = User(tg_id=tg_id, username=username, first_name=first_name)
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:  # параллельный /start того же пользователя
            await session.rollback()
            user = await get_user(session, tg_id)
            assert user is not None
        return user
    if user.username != username or user.first_name != first_name:
        user.username, user.first_name = username, first_name
        await session.commit()
    return user


async def mark_tour_seen(session: AsyncSession, tg_id: int) -> None:
    await session.execute(update(User).where(User.tg_id == tg_id).values(tour_seen=True))
    await session.commit()


async def user_tz(session: AsyncSession, tg_id: int) -> str:
    """Часовой пояс человека; пока не выбрал — московский."""
    return await session.scalar(select(User.tz).where(User.tg_id == tg_id)) or DEFAULT_TZ


async def set_tz(session: AsyncSession, tg_id: int, tz: str) -> None:
    await session.execute(update(User).where(User.tg_id == tg_id).values(tz=tz))
    await session.commit()


async def get_all_user_ids(session: AsyncSession) -> list[int]:
    return list(await session.scalars(select(User.tg_id).order_by(User.id)))


# ---------------------------------------------------------------- channels


async def upsert_channel(
    session: AsyncSession, owner_tg_id: int, channel_id: int, title: str, username: str | None
) -> tuple[Channel, bool]:
    """Возвращает (канал, created)."""
    channel = await session.scalar(
        select(Channel).where(Channel.owner_tg_id == owner_tg_id, Channel.channel_id == channel_id)
    )
    created = channel is None
    if channel is None:
        channel = Channel(owner_tg_id=owner_tg_id, channel_id=channel_id, title=title, username=username)
        session.add(channel)
    else:
        channel.title, channel.username = title, username
    await session.commit()
    return channel, created


async def list_channels(session: AsyncSession, owner_tg_id: int) -> list[Channel]:
    result = await session.scalars(
        select(Channel).where(Channel.owner_tg_id == owner_tg_id).order_by(Channel.id)
    )
    return list(result)


async def get_channel(session: AsyncSession, owner_tg_id: int, channel_db_id: int) -> Channel | None:
    return await session.scalar(
        select(Channel).where(Channel.id == channel_db_id, Channel.owner_tg_id == owner_tg_id)
    )


async def get_channels_by_chat_ids(
    session: AsyncSession, owner_tg_id: int, chat_ids: Sequence[int]
) -> dict[int, Channel]:
    if not chat_ids:
        return {}
    result = await session.scalars(
        select(Channel).where(Channel.owner_tg_id == owner_tg_id, Channel.channel_id.in_(chat_ids))
    )
    return {channel.channel_id: channel for channel in result}


async def delete_channel(session: AsyncSession, owner_tg_id: int, channel_db_id: int) -> bool:
    result = await session.execute(
        delete(Channel).where(Channel.id == channel_db_id, Channel.owner_tg_id == owner_tg_id)
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


# ---------------------------------------------------------------- giveaways


async def create_giveaway(
    session: AsyncSession,
    *,
    owner_tg_id: int,
    channel_id: int,
    text: str,
    photo_file_id: str | None,
    winners_count: int,
    end_at: datetime,
    required_channels: list[int],
    with_signature: bool,
    lang: str,
    protection: str = "off",
    is_premium: bool = False,
    payment_id: int | None = None,
    status: GiveawayStatus = GiveawayStatus.ACTIVE,
    **extra: object,
) -> Giveaway:
    giveaway = Giveaway(
        owner_tg_id=owner_tg_id,
        channel_id=channel_id,
        text=text,
        photo_file_id=photo_file_id,
        winners_count=winners_count,
        end_at=end_at,
        status=status,
        required_channels=required_channels,
        with_signature=with_signature,
        lang=lang,
        protection=protection,
        is_premium=is_premium,
        payment_id=payment_id,
        **extra,
    )
    session.add(giveaway)
    await session.commit()
    return giveaway


async def get_giveaway(session: AsyncSession, giveaway_id: int) -> Giveaway | None:
    # populate_existing: статус могли поменять из другой сессии (планировщик).
    return await session.scalar(
        select(Giveaway).where(Giveaway.id == giveaway_id).execution_options(populate_existing=True)
    )


async def set_giveaway_message(
    session: AsyncSession, giveaway_id: int, message_id: int, photo_file_id: str | None = None
) -> None:
    values: dict[str, object] = {"message_id": message_id}
    if photo_file_id:
        values["photo_file_id"] = photo_file_id
    await session.execute(update(Giveaway).where(Giveaway.id == giveaway_id).values(**values))
    await session.commit()


async def update_giveaway(session: AsyncSession, giveaway_id: int, **values: object) -> None:
    await session.execute(update(Giveaway).where(Giveaway.id == giveaway_id).values(**values))
    await session.commit()


async def list_owner_giveaways(session: AsyncSession, owner_tg_id: int, limit: int = 10) -> list[Giveaway]:
    result = await session.scalars(
        select(Giveaway)
        .where(Giveaway.owner_tg_id == owner_tg_id,
               or_(Giveaway.message_id.is_not(None), Giveaway.status.in_((GiveawayStatus.SCHEDULED, GiveawayStatus.GATHERING))))
        .order_by(Giveaway.id.desc())
        .limit(limit)
    )
    return list(result)


async def count_participants_bulk(session: AsyncSession, giveaway_ids: Sequence[int]) -> dict[int, int]:
    if not giveaway_ids:
        return {}
    rows = await session.execute(
        select(Participant.giveaway_id, func.count(Participant.id))
        .where(Participant.giveaway_id.in_(giveaway_ids))
        .group_by(Participant.giveaway_id)
    )
    return {gid: int(n) for gid, n in rows.all()}


async def search_participants(
    session: AsyncSession, giveaway_id: int, query: str | None, offset: int, limit: int
) -> tuple[list[Participant], int]:
    """Участники с поиском по @username или ID; возвращает страницу и общее число найденных."""
    cond = [Participant.giveaway_id == giveaway_id]
    if query:
        q = query.strip().lstrip("@")
        if q.isdigit():
            cond.append(Participant.user_tg_id == int(q))
        else:
            cond.append(Participant.username.ilike(f"%{q}%"))
    total = int(await session.scalar(select(func.count(Participant.id)).where(*cond)) or 0)
    rows = await session.scalars(
        select(Participant).where(*cond).order_by(
            Participant.is_winner.desc(), Participant.place, Participant.id.desc()).offset(offset).limit(limit)
    )
    return list(rows), total


async def count_joins(
    session: AsyncSession, edges: Sequence[datetime], *, giveaway_id: int | None = None, owner_tg_id: int | None = None
) -> list[int]:
    """Сколько человек вступило в каждый отрезок между соседними edges. Считает база, строки не выгружаются."""
    counts = [
        func.coalesce(func.sum(case(((Participant.joined_at >= a) & (Participant.joined_at < b), 1), else_=0)), 0)
        for a, b in pairwise(edges)
    ]
    query = select(*counts).where(Participant.joined_at >= edges[0], Participant.joined_at < edges[-1])
    if giveaway_id is not None:
        query = query.where(Participant.giveaway_id == giveaway_id)
    if owner_tg_id is not None:
        query = query.join(Giveaway, Giveaway.id == Participant.giveaway_id).where(Giveaway.owner_tg_id == owner_tg_id)
    return [int(n) for n in (await session.execute(query)).one()]


async def list_active_giveaways(session: AsyncSession) -> list[Giveaway]:
    result = await session.scalars(
        select(Giveaway).where(Giveaway.status == GiveawayStatus.ACTIVE).order_by(Giveaway.end_at)
    )
    return list(result)


async def change_status(
    session: AsyncSession, giveaway_id: int, from_status: GiveawayStatus, to_status: GiveawayStatus
) -> bool:
    """Атомарный переход статуса (compare-and-set).

    Защищает от гонки «таймер планировщика vs ручное завершение»: итоги
    подведёт только тот, кто первым успешно сменил active -> finished.
    """
    result = await session.execute(
        update(Giveaway)
        .where(Giveaway.id == giveaway_id, Giveaway.status == from_status)
        .values(status=to_status, closed_at=None if to_status == GiveawayStatus.ACTIVE else utcnow())
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


# ---------------------------------------------------------------- выход по расписанию


async def list_scheduled(session: AsyncSession, before: datetime | None = None) -> list[Giveaway]:
    """Ждут публикации (before — те, кому уже пора)."""
    query = select(Giveaway).where(Giveaway.status == GiveawayStatus.SCHEDULED)
    if before is not None:
        query = query.where(Giveaway.publish_at <= before)
    return list(await session.scalars(query.order_by(Giveaway.publish_at, Giveaway.id)))


async def begin_publish(
    session: AsyncSession, giveaway_id: int, end_at: datetime, was: GiveawayStatus = GiveawayStatus.SCHEDULED
) -> bool:
    """scheduled (или gathering) -> active. True получит только один процесс, он и публикует пост."""
    result = await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway_id, Giveaway.status == was)
        .values(status=GiveawayStatus.ACTIVE, created_at=utcnow(), end_at=end_at, closed_at=None))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def back_to_schedule(session: AsyncSession, giveaway_id: int, end_at: datetime) -> None:
    """Telegram не ответил: пост попробуем опубликовать через минуту."""
    await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway_id, Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_(None))
        .values(status=GiveawayStatus.SCHEDULED, end_at=end_at))
    await session.commit()


async def move_scheduled(session: AsyncSession, giveaway: Giveaway, **values: object) -> bool:
    """Меняет ещё не вышедший розыгрыш. False — он уже вышел, отменён или перенесён кем-то ещё."""
    result = await session.execute(
        update(Giveaway).where(
            Giveaway.id == giveaway.id, Giveaway.status == giveaway.status, Giveaway.message_id.is_(None),
            Giveaway.publish_at == giveaway.publish_at if giveaway.publish_at else Giveaway.publish_at.is_(None),
        ).values(**values))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


# ---------------------------------------------------------------- подведение итогов


async def begin_finish(session: AsyncSession, giveaway_id: int) -> bool:
    """active -> finished и одновременно «осталось выбрать победителей»."""
    result = await session.execute(
        update(Giveaway)
        .where(Giveaway.id == giveaway_id, Giveaway.status == GiveawayStatus.ACTIVE)
        .values(status=GiveawayStatus.FINISHED, stage=Stage.DRAWING, stage_at=utcnow(), closed_at=utcnow())
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def get_draw(session: AsyncSession, giveaway_id: int) -> Draw | None:
    return await session.scalar(
        select(Draw).where(Draw.giveaway_id == giveaway_id).execution_options(populate_existing=True)
    )


async def has_draw(session: AsyncSession, giveaway_id: int) -> bool:
    return await session.scalar(select(Draw.giveaway_id).where(Draw.giveaway_id == giveaway_id)) is not None


async def freeze_tickets(
    session: AsyncSession, giveaway_id: int, closed_at: datetime, beacon_round: int, scores: dict[int, int] | None = None
) -> Draw:
    """Замораживает список билетов. Если это уже сделал другой процесс, возвращает его список.

    scores — результаты игры {id участника: очки}: тогда в списке только те, у кого он есть (services/play.py)."""
    missing = await session.scalars(select(Participant).where(
        Participant.giveaway_id == giveaway_id, Participant.ticket.is_(None)))
    for participant in missing:  # вступили до появления билетов
        participant.ticket = secrets.token_hex(8)
    await session.flush()
    tickets = [
        *await session.scalars(select(Participant.ticket).where(Participant.giveaway_id == giveaway_id)),
        *await session.scalars(select(BonusTicket.ticket).where(BonusTicket.giveaway_id == giveaway_id)),
    ]
    by_ticket: dict[str, int] | None = None
    if scores is not None:
        owners = await session.execute(select(Participant.id, Participant.ticket).where(Participant.giveaway_id == giveaway_id))
        by_ticket = {ticket: scores[pid] for pid, ticket in owners.all() if pid in scores and ticket}
        tickets = list(by_ticket)
        if scores:
            await session.execute(update(Participant), [{"id": pid, "score": score} for pid, score in scores.items()])
    draw = Draw(giveaway_id=giveaway_id, closed_at=closed_at, beacon_round=beacon_round,
                tickets=sorted(t for t in tickets if t), winners=[], passed={}, scores=by_ticket)
    session.add(draw)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        existing = await get_draw(session, giveaway_id)
        assert existing is not None
        return existing
    return draw


async def save_beacon(session: AsyncSession, giveaway_id: int, randomness: str, signature: str | None) -> Draw:
    """Записывает число маяка один раз: повторная запись ничего не меняет."""
    await session.execute(
        update(Draw).where(Draw.giveaway_id == giveaway_id, Draw.randomness.is_(None))
        .values(randomness=randomness, signature=signature)
    )
    await session.commit()
    draw = await get_draw(session, giveaway_id)
    assert draw is not None
    return draw


async def participants_by_tickets(
    session: AsyncSession, giveaway_id: int, tickets: Sequence[str]
) -> dict[str, Participant]:
    """Чьи это билеты: и основные, и полученные за друзей."""
    rows = await session.scalars(select(Participant).where(
        Participant.giveaway_id == giveaway_id, Participant.ticket.in_(tickets)))
    people = {p.ticket: p for p in rows if p.ticket}
    bonus = await session.execute(
        select(BonusTicket.ticket, Participant).join(Participant, and_(
            Participant.giveaway_id == BonusTicket.giveaway_id, Participant.user_tg_id == BonusTicket.user_tg_id))
        .where(BonusTicket.giveaway_id == giveaway_id, BonusTicket.ticket.in_(tickets))
    )
    return {**people, **{ticket: person for ticket, person in bonus.all()}}


# ---------------------------------------------------------------- билеты за друзей


async def user_by_ticket(session: AsyncSession, giveaway_id: int, ticket: str) -> int | None:
    return await session.scalar(select(Participant.user_tg_id).where(
        Participant.giveaway_id == giveaway_id, Participant.ticket == ticket))


async def add_bonus_ticket(session: AsyncSession, giveaway_id: int, user_tg_id: int, friend_tg_id: int, limit: int) -> bool:
    """Билет за друга. Один друг — один билет, не больше limit на человека."""
    if await count_bonus(session, giveaway_id, user_tg_id) >= limit:
        return False
    session.add(BonusTicket(giveaway_id=giveaway_id, user_tg_id=user_tg_id, friend_tg_id=friend_tg_id))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def bonus_tickets(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> list[str]:
    return list(await session.scalars(select(BonusTicket.ticket).where(
        BonusTicket.giveaway_id == giveaway_id, BonusTicket.user_tg_id == user_tg_id).order_by(BonusTicket.id)))


async def count_bonus(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> int:
    return int(await session.scalar(select(func.count(BonusTicket.id)).where(
        BonusTicket.giveaway_id == giveaway_id, BonusTicket.user_tg_id == user_tg_id)) or 0)


async def invites_by_user(session: AsyncSession, giveaway_id: int) -> dict[int, int]:
    """Сколько друзей привёл каждый (все вступившие по ссылке, а не только давшие билет)."""
    rows = await session.execute(
        select(Participant.invited_by, func.count(Participant.id))
        .where(Participant.giveaway_id == giveaway_id, Participant.invited_by.is_not(None))
        .group_by(Participant.invited_by).order_by(func.count(Participant.id).desc(), Participant.invited_by)
    )
    return {int(user_id): int(n) for user_id, n in rows.all()}


# ---------------------------------------------------------------- напоминания


async def giveaways_to_remind(session: AsyncSession) -> list[Giveaway]:
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_not(None), Giveaway.is_premium.is_(True),
        Giveaway.remind_before.is_not(None), Giveaway.reminded_at.is_(None), Giveaway.end_at > utcnow())))


async def lives_to_call(session: AsyncSession, before: datetime) -> list[Giveaway]:
    """Скоро эфир, а канал ещё не позвали."""
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_not(None), Giveaway.live.is_(True),
        Giveaway.live_called.is_(False), Giveaway.end_at <= before, Giveaway.end_at > utcnow())))


async def claim_live_call(session: AsyncSession, giveaway_id: int) -> bool:
    result = await session.execute(update(Giveaway).where(
        Giveaway.id == giveaway_id, Giveaway.live_called.is_(False)).values(live_called=True))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def claim_reminder(session: AsyncSession, giveaway_id: int) -> bool:
    result = await session.execute(update(Giveaway).where(
        Giveaway.id == giveaway_id, Giveaway.reminded_at.is_(None)).values(reminded_at=utcnow()))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def save_draw(
    session: AsyncSession, giveaway_id: int, winner_ids: Sequence[int], disqualified: int,
    winner_tickets: Sequence[str], passed: dict[str, str],
) -> bool:
    """Одной транзакцией записывает победителей, стирает признаки устройств и переходит к публикации.

    False — победителей уже записал другой процесс (например, старая копия бота во время обновления).
    """
    result = await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway_id, Giveaway.stage == Stage.DRAWING)
        .values(stage=Stage.POSTING, stage_at=utcnow(), disqualified=disqualified)
    )
    if not result.rowcount:  # type: ignore[attr-defined]
        await session.rollback()
        return False
    for place, user_id in enumerate(winner_ids, start=1):  # порядок в очереди билетов — это и есть места
        await session.execute(
            update(Participant)
            .where(Participant.giveaway_id == giveaway_id, Participant.user_tg_id == user_id)
            .values(is_winner=True, place=place)
        )
    await session.execute(update(Draw).where(Draw.giveaway_id == giveaway_id).values(
        winners=list(winner_tickets), passed=passed))
    await wipe_signals(session, giveaway_id)
    return True


async def touch_stage(session: AsyncSession, giveaway_id: int) -> None:
    """«Я ещё работаю»: другой процесс не подхватит розыгрыш, пока отметка свежая."""
    await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway_id, Giveaway.stage.is_not(None)).values(stage_at=utcnow())
    )
    await session.commit()


async def claim_unfinished(session: AsyncSession, idle_since: datetime) -> list[int]:
    """Забирает розыгрыши, подведение итогов которых оборвалось. Каждый достанется только одному процессу."""
    stale = (Giveaway.stage.is_not(None), Giveaway.stage_at < idle_since)
    claimed = []
    for giveaway_id in list(await session.scalars(select(Giveaway.id).where(*stale).order_by(Giveaway.id))):
        result = await session.execute(
            update(Giveaway).where(Giveaway.id == giveaway_id, *stale).values(stage_at=utcnow())
        )
        await session.commit()
        if result.rowcount:  # type: ignore[attr-defined]
            claimed.append(giveaway_id)
    return claimed


async def list_unnotified(session: AsyncSession, giveaway_id: int, limit: int) -> list[Participant]:
    """Кому ещё не написали об итогах: кто просил, а победителям — в любом случае."""
    return list(await session.scalars(
        select(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.notified.is_(False),
            or_(Participant.notify_lang.is_not(None), Participant.is_winner.is_(True)),
        ).order_by(Participant.is_winner.desc(), Participant.id).limit(limit)
    ))


async def mark_notified(session: AsyncSession, participant_id: int) -> None:
    await session.execute(update(Participant).where(Participant.id == participant_id).values(notified=True))
    await session.commit()


# ---------------------------------------------------------------- participants


async def add_participant(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, username: str | None
) -> bool:
    """True — добавлен, False — уже участвует (уникальный индекс)."""
    session.add(Participant(giveaway_id=giveaway_id, user_tg_id=user_tg_id, username=username))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def is_participant(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> bool:
    found = await session.scalar(
        select(Participant.id).where(
            Participant.giveaway_id == giveaway_id, Participant.user_tg_id == user_tg_id
        )
    )
    return found is not None


async def count_participants(session: AsyncSession, giveaway_id: int) -> int:
    total = await session.scalar(
        select(func.count(Participant.id)).where(Participant.giveaway_id == giveaway_id)
    )
    return int(total or 0)


async def list_participants(
    session: AsyncSession, giveaway_id: int, *, only_non_winners: bool = False
) -> list[Participant]:
    query = select(Participant).where(Participant.giveaway_id == giveaway_id)
    if only_non_winners:
        query = query.where(Participant.is_winner.is_(False))
    return list(await session.scalars(query))


async def list_winners(session: AsyncSession, giveaway_id: int) -> list[Participant]:
    """По местам. У розыгрышей прежних версий мест нет — тогда по порядку участия."""
    result = await session.scalars(
        select(Participant)
        .where(Participant.giveaway_id == giveaway_id, Participant.is_winner.is_(True))
        .order_by(Participant.place.is_(None), Participant.place, Participant.id)
    )
    return list(result)


async def apply_swaps(
    session: AsyncSession, giveaway: Giveaway, pairs: Sequence[tuple[Participant, Participant]], draw: Draw | None,
    *, silent: bool, claim_until: datetime | None, codes: list[str | None] | None,
) -> bool:
    """Одной транзакцией передаёт призы: [(прежний победитель, новый), …]. Новый занимает место прежнего.

    silent — прежние не забрали приз вовремя. False — список победителей за это время поменял кто-то ещё
    (или приз всё-таки успели забрать), и ничего не изменилось. У старых розыгрышей протокола (draw) нет:
    там прежнего победителя удаляем из участников, чтобы он не выпал снова.
    """
    values: dict[str, object] = {
        "rerolls": giveaway.rerolls + 1, "codes": codes, "announce_at": utcnow(),
        "announce": [*(giveaway.announce or []), *([old.user_tg_id, new.user_tg_id, int(silent)] for old, new in pairs)],
    }
    if silent:
        values["claim_rounds"] = giveaway.claim_rounds + 1
    changed = await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway.id, Giveaway.rerolls == giveaway.rerolls).values(**values))
    if not changed.rowcount:  # type: ignore[attr-defined]
        await session.rollback()
        return False
    for old, new in pairs:
        who = [Participant.giveaway_id == giveaway.id, Participant.user_tg_id == old.user_tg_id, Participant.is_winner.is_(True)]
        if silent:
            who.append(Participant.claimed_at.is_(None))
        dropped = await session.execute(
            delete(Participant).where(*who) if draw is None else
            update(Participant).where(*who).values(
                is_winner=False, place=None, claim_until=None, claimed_at=None, delivery=None))
        if not dropped.rowcount:  # type: ignore[attr-defined]
            await session.rollback()
            return False
        await session.execute(
            update(Participant)
            .where(Participant.giveaway_id == giveaway.id, Participant.user_tg_id == new.user_tg_id)
            .values(is_winner=True, place=old.place, claim_until=claim_until, claimed_at=None, delivery=None, asked_at=None)
        )
    if draw is not None:
        await session.execute(update(Draw).where(Draw.giveaway_id == giveaway.id).values(
            winners=draw.winners, passed=draw.passed, swaps=draw.swaps))
    await session.commit()
    return True


async def giveaways_to_announce(session: AsyncSession, idle_since: datetime) -> list[int]:
    """Замены, о которых не успели написать в канале. Каждая достанется только одному процессу."""
    stale = (Giveaway.announce.is_not(None), Giveaway.announce_at < idle_since)
    taken = []
    for giveaway_id in list(await session.scalars(select(Giveaway.id).where(*stale).order_by(Giveaway.id))):
        result = await session.execute(update(Giveaway).where(Giveaway.id == giveaway_id, *stale).values(announce_at=utcnow()))
        await session.commit()
        if result.rowcount:  # type: ignore[attr-defined]
            taken.append(giveaway_id)
    return taken


async def announced(session: AsyncSession, giveaway: Giveaway) -> None:
    """О заменах написали. Если за это время появилась ещё одна, список остаётся ей."""
    await session.execute(
        update(Giveaway).where(Giveaway.id == giveaway.id, Giveaway.rerolls == giveaway.rerolls)
        .values(announce=null(), announce_at=None))
    await session.commit()


# ---------------------------------------------------------------- «Забираю!» и вручение приза


async def start_claims(session: AsyncSession, giveaway_id: int, until: datetime) -> None:
    """Срок для победителей, у которых его ещё нет. Повторный вызов прежних сроков не меняет."""
    await session.execute(
        update(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.is_winner.is_(True),
            Participant.claim_until.is_(None), Participant.claimed_at.is_(None),
        ).values(claim_until=until))
    await session.commit()


async def claim_prize(session: AsyncSession, giveaway_id: int, user_tg_id: int, *, delivered: bool) -> bool:
    """«Забираю!». False — не победитель, срок вышел или приз уже забрал раньше."""
    values: dict[str, object] = {"claimed_at": utcnow()}
    if delivered:  # промокод показали сразу — приз у победителя
        values["delivery"] = Delivery.YES
    result = await session.execute(
        update(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.user_tg_id == user_tg_id, Participant.is_winner.is_(True),
            Participant.claimed_at.is_(None), or_(Participant.claim_until.is_(None), Participant.claim_until > utcnow()),
        ).values(**values))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def giveaways_with_overdue_claims(session: AsyncSession) -> list[int]:
    return list(await session.scalars(
        select(Giveaway.id).join(Participant, Participant.giveaway_id == Giveaway.id).where(
            Giveaway.status == GiveawayStatus.FINISHED, or_(Giveaway.stage.is_(None), Giveaway.stage == Stage.LETTERS),
            Participant.is_winner.is_(True), Participant.claimed_at.is_(None), Participant.claim_until < utcnow(),
        ).distinct().order_by(Giveaway.id)))


async def lift_deadline(session: AsyncSession, giveaway_id: int, user_ids: Sequence[int]) -> None:
    """Передать приз некому: пусть прежний победитель заберёт его, когда сможет."""
    await session.execute(
        update(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.user_tg_id.in_(user_ids), Participant.claimed_at.is_(None),
        ).values(claim_until=None))
    await session.commit()


async def set_delivery(session: AsyncSession, giveaway_id: int, user_tg_id: int, delivery: Delivery) -> bool:
    """Победитель сказал, дошёл ли приз. False — он не победитель или уже говорил то же самое."""
    result = await session.execute(
        update(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.user_tg_id == user_tg_id, Participant.is_winner.is_(True),
            or_(Participant.delivery.is_(None), Participant.delivery != delivery),
        ).values(delivery=delivery))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def winners_to_ask(session: AsyncSession, closed_before: datetime, closed_after: datetime, limit: int) -> list[tuple[Participant, Giveaway]]:
    """Победители, которых пора спросить, получили ли они приз. Кто не нажал «Забираю!», того не спрашиваем."""
    rows = await session.execute(
        select(Participant, Giveaway).join(Giveaway, Giveaway.id == Participant.giveaway_id).where(
            Giveaway.status == GiveawayStatus.FINISHED, Giveaway.stage.is_(None),
            Giveaway.closed_at < closed_before, Giveaway.closed_at > closed_after,
            Participant.is_winner.is_(True), Participant.delivery.is_(None), Participant.asked_at.is_(None),
            or_(Giveaway.claim_hours.is_(None), Participant.claimed_at.is_not(None)),
        ).order_by(Participant.id).limit(limit))
    return [(participant, giveaway) for participant, giveaway in rows.all()]


async def mark_asked(session: AsyncSession, participant_id: int) -> None:
    await session.execute(update(Participant).where(Participant.id == participant_id).values(asked_at=utcnow()))
    await session.commit()


async def trust(session: AsyncSession, owner_tg_ids: Sequence[int]) -> dict[int, dict[str, int]]:
    """Как организатор вручал призы раньше: {организатор: проведено розыгрышей, призов, подтверждено}.

    Призы последней недели не считаем, пока победитель сам не ответит: их могли ещё не успеть вручить.
    """
    if not owner_tg_ids:
        return {}
    settled = or_(Participant.delivery.is_not(None), Giveaway.closed_at < utcnow() - timedelta(days=7))
    rows = await session.execute(
        select(Giveaway.owner_tg_id, func.count(func.distinct(Giveaway.id)),
               func.sum(case((settled, 1), else_=0)), func.sum(case((Participant.delivery == Delivery.YES, 1), else_=0)))
        .join(Participant, Participant.giveaway_id == Giveaway.id)
        .where(Giveaway.owner_tg_id.in_(owner_tg_ids), Giveaway.status == GiveawayStatus.FINISHED,
               Giveaway.stage.is_(None), Participant.is_winner.is_(True))
        .group_by(Giveaway.owner_tg_id))
    return {owner: {"held": int(held), "prizes": int(prizes or 0), "got": int(got or 0)} for owner, held, prizes, got in rows.all()}


# ---------------------------------------------------------------- защита от твинков


async def find_similar(
    session: AsyncSession, giveaway_id: int, device_hash: str, ip_hash: str | None
) -> list[Participant]:
    """Участники розыгрыша с той же меткой устройства или из той же сети."""
    same = [Participant.device_hash == device_hash]
    if ip_hash:
        same.append(Participant.ip_hash == ip_hash)
    query = select(Participant).where(Participant.giveaway_id == giveaway_id, or_(*same)).order_by(Participant.id)
    return list(await session.scalars(query))


async def add_checked_participant(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, username: str | None, *,
    device_hash: str | None = None, fp_hash: str | None = None, ip_hash: str | None = None,
    similar_to: int | None = None, invited_by: int | None = None, source: int | None = None,
    guess: int | None = None, work: str | None = None,
) -> bool:
    """True — добавлен, False — уже участвует. Прежняя запись о блокировке (если была) снимается."""
    session.add(Participant(
        giveaway_id=giveaway_id, user_tg_id=user_tg_id, username=username,
        device_hash=device_hash, fp_hash=fp_hash, ip_hash=ip_hash, similar_to=similar_to,
        invited_by=invited_by, source=source, guess=guess, work=work,
    ))
    await session.execute(
        delete(BlockedJoin).where(BlockedJoin.giveaway_id == giveaway_id, BlockedJoin.user_tg_id == user_tg_id)
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def get_block(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> BlockedJoin | None:
    return await session.scalar(
        select(BlockedJoin).where(BlockedJoin.giveaway_id == giveaway_id, BlockedJoin.user_tg_id == user_tg_id)
    )


async def block_user(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, username: str | None,
    reason: str, match_user_id: int | None = None,
) -> None:
    block = await get_block(session, giveaway_id, user_tg_id)
    if block is None:
        block = BlockedJoin(giveaway_id=giveaway_id, user_tg_id=user_tg_id)
        session.add(block)
    block.username, block.reason, block.match_user_id, block.allowed = username, reason, match_user_id, False
    await session.commit()


async def allow_blocked(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> bool:
    result = await session.execute(
        update(BlockedJoin)
        .where(BlockedJoin.giveaway_id == giveaway_id, BlockedJoin.user_tg_id == user_tg_id)
        .values(allowed=True)
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def list_blocked(session: AsyncSession, giveaway_id: int, limit: int = 100) -> list[BlockedJoin]:
    return list(await session.scalars(
        select(BlockedJoin).where(BlockedJoin.giveaway_id == giveaway_id).order_by(BlockedJoin.id.desc()).limit(limit)
    ))


async def list_flagged(session: AsyncSession, giveaway_id: int, limit: int = 100) -> list[Participant]:
    return list(await session.scalars(
        select(Participant)
        .where(Participant.giveaway_id == giveaway_id, Participant.similar_to.is_not(None))
        .order_by(Participant.id.desc()).limit(limit)
    ))


async def protection_counts(session: AsyncSession, giveaway_id: int) -> tuple[int, int]:
    """(не пустили, похожих среди участников)."""
    blocked = await session.scalar(select(func.count(BlockedJoin.id)).where(
        BlockedJoin.giveaway_id == giveaway_id, BlockedJoin.allowed.is_(False)))
    flagged = await session.scalar(select(func.count(Participant.id)).where(
        Participant.giveaway_id == giveaway_id, Participant.similar_to.is_not(None)))
    return int(blocked or 0), int(flagged or 0)


async def get_participant(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> Participant | None:
    return await session.scalar(
        select(Participant).where(Participant.giveaway_id == giveaway_id, Participant.user_tg_id == user_tg_id)
    )


async def some_names(session: AsyncSession, giveaway_id: int, limit: int) -> list[tuple[int, str | None]]:
    """Последние вступившие — для барабана в прямом эфире."""
    rows = await session.execute(select(Participant.user_tg_id, Participant.username).where(
        Participant.giveaway_id == giveaway_id).order_by(Participant.id.desc()).limit(limit))
    return [(int(user_id), name) for user_id, name in rows.all()]


async def usernames_by_id(session: AsyncSession, giveaway_id: int, user_ids: Sequence[int]) -> dict[int, str]:
    rows = await session.execute(select(Participant.user_tg_id, Participant.username).where(
        Participant.giveaway_id == giveaway_id, Participant.user_tg_id.in_(user_ids)))
    return {uid: name for uid, name in rows.all() if name}


async def remove_participant(session: AsyncSession, participant: Participant) -> None:
    """Вместе с участником пропадают его билеты и билет, который за него получил пригласивший."""
    await session.execute(delete(BonusTicket).where(
        BonusTicket.giveaway_id == participant.giveaway_id,
        or_(BonusTicket.user_tg_id == participant.user_tg_id, BonusTicket.friend_tg_id == participant.user_tg_id)))
    await session.delete(participant)
    await session.commit()


async def wipe_signals(session: AsyncSession, giveaway_id: int) -> None:
    """После итогов признаки устройств больше не нужны."""
    await session.execute(
        update(Participant).where(Participant.giveaway_id == giveaway_id)
        .values(device_hash=None, fp_hash=None, ip_hash=None)
    )
    await session.execute(update(Vote).where(Vote.giveaway_id == giveaway_id).values(device_hash=None, fp_hash=None, ip_hash=None))
    await session.commit()


# ---------------------------------------------------------------- главная Mini App


async def set_notify_lang(session: AsyncSession, participant: Participant, lang: str) -> None:
    participant.notify_lang = lang
    await session.commit()


async def list_joined(
    session: AsyncSession, user_tg_id: int, finished_after: datetime, won_after: datetime, limit: int = 12
) -> list[tuple[Giveaway, Participant]]:
    """Розыгрыши, где человек участвует: идущие, недавно завершённые и выигранные."""
    done = Giveaway.status == GiveawayStatus.FINISHED
    rows = await session.execute(
        select(Giveaway, Participant).join(Participant, Participant.giveaway_id == Giveaway.id)
        .where(
            Participant.user_tg_id == user_tg_id,
            or_(
                Giveaway.status == GiveawayStatus.ACTIVE,
                and_(done, Giveaway.end_at >= finished_after),
                and_(done, Participant.is_winner.is_(True), Giveaway.end_at >= won_after),
            ),
        )
        .order_by(Giveaway.end_at.desc()).limit(limit)
    )
    return sorted(((giveaway, person) for giveaway, person in rows.all()), key=lambda row: row[0].end_at)


async def winners_by_giveaway(session: AsyncSession, giveaway_ids: Sequence[int]) -> dict[int, list[Participant]]:
    result: dict[int, list[Participant]] = {}
    if giveaway_ids:
        for p in await session.scalars(select(Participant).where(
            Participant.giveaway_id.in_(giveaway_ids), Participant.is_winner.is_(True)
        ).order_by(Participant.place.is_(None), Participant.place, Participant.id)):
            result.setdefault(p.giveaway_id, []).append(p)
    return result


# ---------------------------------------------------------------- афиша и жалобы


async def chosen_lang(session: AsyncSession, tg_id: int) -> str | None:
    return await session.scalar(select(User.lang).where(User.tg_id == tg_id))


async def set_lang(session: AsyncSession, tg_id: int, lang: str) -> None:
    await session.execute(update(User).where(User.tg_id == tg_id).values(lang=lang))
    await session.commit()


async def set_digest(session: AsyncSession, tg_id: int, *, on: bool, lang: str | None = None) -> None:
    """Письмо с новинками афиши. Первое придёт в ближайшую пятницу, а не сразу."""
    await session.execute(update(User).where(User.tg_id == tg_id).values(digest=on, digest_at=utcnow() if on else None, digest_lang=lang))
    await session.commit()


async def digest_readers(session: AsyncSession, since: datetime, limit: int) -> list[User]:
    """Кому ещё не отправили письмо этой недели."""
    return list(await session.scalars(select(User).where(
        User.digest.is_(True), or_(User.digest_at.is_(None), User.digest_at < since)).order_by(User.id).limit(limit)))


async def claim_digest(session: AsyncSession, tg_id: int, since: datetime) -> bool:
    result = await session.execute(update(User).where(
        User.tg_id == tg_id, User.digest.is_(True), or_(User.digest_at.is_(None), User.digest_at < since)).values(digest_at=utcnow()))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def list_afisha(session: AsyncSession, limit: int = 60) -> list[Giveaway]:
    """Проверенные розыгрыши, куда ещё можно успеть. Золотые выше, дальше — у кого раньше итоги."""
    return list(await session.scalars(
        select(Giveaway).where(
            Giveaway.listed == Listing.APPROVED, Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_not(None),
            Giveaway.end_at > utcnow(),
        ).order_by(Giveaway.is_premium.desc(), Giveaway.end_at).limit(limit)))


async def joined_among(session: AsyncSession, user_tg_id: int, giveaway_ids: Sequence[int]) -> set[int]:
    """В каких из этих розыгрышей человек уже участвует."""
    if not giveaway_ids:
        return set()
    return set(await session.scalars(select(Participant.giveaway_id).where(
        Participant.user_tg_id == user_tg_id, Participant.giveaway_id.in_(giveaway_ids))))


async def list_to_review(session: AsyncSession) -> list[Giveaway]:
    """Очередь модератора: просятся в афишу и те, на кого пожаловались."""
    reported = select(Report.giveaway_id)
    return list(await session.scalars(
        select(Giveaway).where(
            Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_not(None),
            or_(Giveaway.listed == Listing.PENDING, and_(Giveaway.id.in_(reported), Giveaway.listed == Listing.APPROVED)),
        ).order_by(Giveaway.id).limit(50)))


async def set_listed(session: AsyncSession, giveaway_id: int, listed: Listing | None, *, was: Sequence[str | None]) -> bool:
    """Меняет место в афише, если за это время его не поменял другой администратор или организатор."""
    same = [Giveaway.listed.in_([x for x in was if x is not None])]
    if None in was:
        same.append(Giveaway.listed.is_(None))
    result = await session.execute(update(Giveaway).where(Giveaway.id == giveaway_id, or_(*same)).values(listed=listed))
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


async def add_report(session: AsyncSession, giveaway_id: int, user_tg_id: int, reason: str) -> int | None:
    """Сколько теперь жалоб; None — этот человек уже жаловался."""
    session.add(Report(giveaway_id=giveaway_id, user_tg_id=user_tg_id, reason=reason))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return None
    return int(await session.scalar(select(func.count(Report.id)).where(Report.giveaway_id == giveaway_id)) or 0)


async def reports_by_giveaway(session: AsyncSession, giveaway_ids: Sequence[int]) -> dict[int, dict[str, int]]:
    """{розыгрыш: {причина: сколько раз}}."""
    result: dict[int, dict[str, int]] = {}
    if giveaway_ids:
        for giveaway_id, reason, n in (await session.execute(
            select(Report.giveaway_id, Report.reason, func.count(Report.id)).where(Report.giveaway_id.in_(giveaway_ids))
            .group_by(Report.giveaway_id, Report.reason))).all():
            result.setdefault(giveaway_id, {})[reason] = int(n)
    return result


async def clear_reports(session: AsyncSession, giveaway_id: int) -> None:
    await session.execute(delete(Report).where(Report.giveaway_id == giveaway_id))
    await session.commit()


# ---------------------------------------------------------------- панель владельца


async def note_error(session: AsyncSession, key: str, source: str, text: str, keep: int = 100) -> None:
    """Одинаковые ошибки складываются в одну запись. Храним последние keep разных."""
    for _ in range(2):
        result = await session.execute(
            update(ErrorNote).where(ErrorNote.key == key).values(count=ErrorNote.count + 1, text=text, last_at=utcnow()))
        if result.rowcount:  # type: ignore[attr-defined]
            break
        session.add(ErrorNote(key=key, source=source, text=text))
        try:
            await session.flush()
        except IntegrityError:  # ту же ошибку в тот же миг записали рядом: прибавим к её записи
            await session.rollback()
            continue
        old = select(ErrorNote.id).order_by(ErrorNote.last_at.desc(), ErrorNote.id.desc()).offset(keep)
        stale = list(await session.scalars(old))
        if stale:
            await session.execute(delete(ErrorNote).where(ErrorNote.id.in_(stale)))
        break
    await session.commit()


async def list_errors(session: AsyncSession, limit: int = 30) -> list[ErrorNote]:
    return list(await session.scalars(select(ErrorNote).order_by(ErrorNote.last_at.desc(), ErrorNote.id.desc()).limit(limit)))


async def clear_errors(session: AsyncSession) -> None:
    await session.execute(delete(ErrorNote))
    await session.commit()


async def sum_by_period(
    session: AsyncSession, moment: InstrumentedAttribute[datetime], edges: Sequence[datetime],
    amount: InstrumentedAttribute[int] | None = None, *where: ColumnElement[bool],
) -> list[int]:
    """Сколько записей (или какая сумма amount) пришлась на каждый отрезок между соседними edges."""
    value: Any = amount if amount is not None else 1
    parts = [func.coalesce(func.sum(case(((moment >= a) & (moment < b), value), else_=0)), 0) for a, b in pairwise(edges)]
    row = (await session.execute(select(*parts).where(moment >= edges[0], moment < edges[-1], *where))).one()
    return [int(n) for n in row]


async def count_rows(session: AsyncSession, column: InstrumentedAttribute[Any], *where: ColumnElement[bool]) -> int:
    return int(await session.scalar(select(func.count(column)).where(*where)) or 0)


# ---------------------------------------------------------------- анализ розыгрыша

shuffle = random.SystemRandom().shuffle


async def remember_visit(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, needed: Sequence[int], *, ready: bool,
    lang: str | None = None, tg_premium: bool = False, invited_by: int | None = None, source: int | None = None,
) -> None:
    """Запоминает первое открытие розыгрыша. Потом меняется только отметка «условия выполнены»."""
    visit = await session.get(Visit, (giveaway_id, user_tg_id))
    if visit is None:
        session.add(Visit(giveaway_id=giveaway_id, user_tg_id=user_tg_id, needed=list(needed), ready=ready,
                          lang=(lang or "")[:8].split("-")[0] or None, tg_premium=tg_premium, invited_by=invited_by, source=source))
    elif ready and not visit.ready:
        visit.ready = True
    else:
        return
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()


async def get_visit(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> Visit | None:
    return await session.get(Visit, (giveaway_id, user_tg_id))


async def visits_with_joins(session: AsyncSession, giveaway_id: int) -> list[tuple[Visit, datetime | None]]:
    """Все посещения и время вступления, если человек вступил."""
    rows = await session.execute(
        select(Visit, Participant.joined_at).outerjoin(Participant, and_(
            Participant.giveaway_id == Visit.giveaway_id, Participant.user_tg_id == Visit.user_tg_id))
        .where(Visit.giveaway_id == giveaway_id)
    )
    return [(visit, joined_at) for visit, joined_at in rows.all()]


async def joined_visits(session: AsyncSession, giveaway_id: int) -> list[tuple[int, list[int]]]:
    """Вступившие и каналы, на которые им пришлось подписаться."""
    rows = await session.execute(
        select(Visit.user_tg_id, Visit.needed).join(Participant, and_(
            Participant.giveaway_id == Visit.giveaway_id, Participant.user_tg_id == Visit.user_tg_id))
        .where(Visit.giveaway_id == giveaway_id)
    )
    return [(user_id, needed) for user_id, needed in rows.all() if needed]


def _earlier(owner_tg_id: int, giveaway_id: int) -> ColumnElement[bool]:
    """Участник уже был в прошлых розыгрышах этого организатора."""
    past = aliased(Participant)
    return exists().where(
        past.user_tg_id == Participant.user_tg_id, past.giveaway_id == Giveaway.id,
        Giveaway.owner_tg_id == owner_tg_id, Giveaway.id < giveaway_id,
    ).correlate(Participant)


async def audience(session: AsyncSession, giveaway: Giveaway) -> tuple[int, int]:
    """(с @username, участвовали и раньше)."""
    here = Participant.giveaway_id == giveaway.id
    named = await session.scalar(select(func.count(Participant.id)).where(here, Participant.username.is_not(None)))
    back = await session.scalar(select(func.count(Participant.id)).where(here, _earlier(giveaway.owner_tg_id, giveaway.id)))
    return int(named or 0), int(back or 0)


async def owner_join_times(session: AsyncSession, owner_tg_id: int, limit: int = 20_000) -> list[datetime]:
    return list(await session.scalars(
        select(Participant.joined_at).join(Giveaway, Giveaway.id == Participant.giveaway_id)
        .where(Giveaway.owner_tg_id == owner_tg_id).order_by(Participant.id.desc()).limit(limit)))


async def owner_people(session: AsyncSession, owner_tg_id: int) -> tuple[int, list[tuple[str | None, int, int]]]:
    """(сколько разных людей, самые верные: [@username, id, число розыгрышей])."""
    base = select(Participant.user_tg_id).join(Giveaway, Giveaway.id == Participant.giveaway_id).where(
        Giveaway.owner_tg_id == owner_tg_id)
    total = await session.scalar(select(func.count()).select_from(base.distinct().subquery()))
    times = func.count(Participant.id)
    rows = await session.execute(
        select(func.max(Participant.username), Participant.user_tg_id, times)
        .join(Giveaway, Giveaway.id == Participant.giveaway_id).where(Giveaway.owner_tg_id == owner_tg_id)
        .group_by(Participant.user_tg_id).having(times > 1).order_by(times.desc(), Participant.user_tg_id).limit(5))
    return int(total or 0), [(name, int(uid), int(n)) for name, uid, n in rows.all()]


async def join_times(session: AsyncSession, giveaway_id: int) -> list[datetime]:
    return list(await session.scalars(select(Participant.joined_at).where(Participant.giveaway_id == giveaway_id)))


async def giveaways_for_retention(session: AsyncSession, closed_before: datetime) -> list[Giveaway]:
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.is_premium.is_(True), Giveaway.status == GiveawayStatus.FINISHED, Giveaway.stage.is_(None),
        Giveaway.closed_at < closed_before, Giveaway.insight.is_(None),
    ).order_by(Giveaway.id)))


async def giveaways_with_old_visits(session: AsyncSession, closed_before: datetime) -> list[Giveaway]:
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.status != GiveawayStatus.ACTIVE, Giveaway.closed_at < closed_before, Giveaway.insight.is_(None),
    ).order_by(Giveaway.id).limit(200)))


async def close_visits(session: AsyncSession, giveaway_id: int, insight: dict[str, object]) -> None:
    await session.execute(update(Giveaway).where(Giveaway.id == giveaway_id).values(insight=insight))
    await session.execute(delete(Visit).where(Visit.giveaway_id == giveaway_id))
    await session.commit()


# ---------------------------------------------------------------- удаление данных


async def has_active_giveaways(session: AsyncSession, tg_id: int) -> bool:
    """Идущие или ещё не до конца подведённые розыгрыши организатора."""
    return await session.scalar(select(Giveaway.id).where(
        Giveaway.owner_tg_id == tg_id, or_(Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.stage.is_not(None)),
    ).limit(1)) is not None or await is_busy_partner(session, tg_id)


async def delete_user_data(session: AsyncSession, tg_id: int) -> list[int]:
    """Стирает всё о человеке. Возвращает активные розыгрыши, где нужно обновить счётчик участников.

    Отказ в участии хранится до конца идущего розыгрыша: иначе удалением данных можно было бы обойти защиту.
    """
    active = select(Giveaway.id).where(Giveaway.status == GiveawayStatus.ACTIVE)
    left = list(await session.scalars(
        select(Participant.giveaway_id).where(Participant.user_tg_id == tg_id, Participant.giveaway_id.in_(active))
    ))
    own = select(Giveaway.id).where(Giveaway.owner_tg_id == tg_id)
    for table in (Vote, Scratch, Partner, GiftSend, Participant, BlockedJoin, Draw, Visit, BonusTicket, Report):
        await session.execute(delete(table).where(table.giveaway_id.in_(own)))
    await session.execute(delete(Giveaway).where(Giveaway.owner_tg_id == tg_id))
    works = select(Participant.id).where(Participant.user_tg_id == tg_id)
    await session.execute(delete(Vote).where(or_(Vote.user_tg_id == tg_id, Vote.participant_id.in_(works))))
    await session.execute(delete(Participant).where(Participant.user_tg_id == tg_id))
    # Ошибки в викторине и стёртые чернила тоже помним до конца розыгрыша: иначе удалением можно было бы получить ещё попытку.
    await session.execute(delete(Visit).where(
        Visit.user_tg_id == tg_id, or_(Visit.giveaway_id.not_in(active), Visit.quiz_wrong == 0)))
    await session.execute(delete(Scratch).where(Scratch.user_tg_id == tg_id, Scratch.giveaway_id.not_in(active)))
    await session.execute(delete(Partner).where(Partner.user_tg_id == tg_id))
    await session.execute(delete(GoldVisit).where(GoldVisit.user_tg_id == tg_id))
    await session.execute(delete(BonusTicket).where(
        or_(BonusTicket.user_tg_id == tg_id, BonusTicket.friend_tg_id == tg_id)))
    await session.execute(delete(Report).where(Report.user_tg_id == tg_id))
    await session.execute(update(Participant).where(Participant.invited_by == tg_id).values(invited_by=None))
    await session.execute(update(Visit).where(Visit.invited_by == tg_id).values(invited_by=None))
    await session.execute(update(Participant).where(Participant.similar_to == tg_id).values(similar_to=None))
    await session.execute(delete(BlockedJoin).where(
        BlockedJoin.user_tg_id == tg_id, BlockedJoin.giveaway_id.not_in(active)))
    await session.execute(update(BlockedJoin).where(BlockedJoin.match_user_id == tg_id).values(match_user_id=None))
    await session.execute(update(User).where(User.invited_by == tg_id).values(invited_by=None))
    await session.execute(delete(Channel).where(Channel.owner_tg_id == tg_id))
    await session.execute(delete(User).where(User.tg_id == tg_id))
    await session.commit()
    return left
