"""Функции доступа к данным. Каждая функция, меняющая данные, сама делает commit."""
import random
import secrets
from collections.abc import Sequence
from datetime import datetime
from itertools import pairwise

from sqlalchemy import (
    ColumnElement,
    and_,
    case,
    delete,
    exists,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from bot.database.models import (
    BlockedJoin,
    BonusTicket,
    Channel,
    Draw,
    Giveaway,
    GiveawayStatus,
    Participant,
    Stage,
    User,
    Visit,
)
from bot.utils.time import utcnow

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
    **extra: object,
) -> Giveaway:
    giveaway = Giveaway(
        owner_tg_id=owner_tg_id,
        channel_id=channel_id,
        text=text,
        photo_file_id=photo_file_id,
        winners_count=winners_count,
        end_at=end_at,
        status=GiveawayStatus.ACTIVE,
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
        .where(Giveaway.owner_tg_id == owner_tg_id, Giveaway.message_id.is_not(None))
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
        select(Participant).where(*cond).order_by(Participant.is_winner.desc(), Participant.id.desc()).offset(offset).limit(limit)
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


async def freeze_tickets(session: AsyncSession, giveaway_id: int, closed_at: datetime, beacon_round: int) -> Draw:
    """Замораживает список билетов. Если это уже сделал другой процесс, возвращает его список."""
    missing = await session.scalars(select(Participant).where(
        Participant.giveaway_id == giveaway_id, Participant.ticket.is_(None)))
    for participant in missing:  # вступили до появления билетов
        participant.ticket = secrets.token_hex(8)
    await session.flush()
    tickets = [
        *await session.scalars(select(Participant.ticket).where(Participant.giveaway_id == giveaway_id)),
        *await session.scalars(select(BonusTicket.ticket).where(BonusTicket.giveaway_id == giveaway_id)),
    ]
    draw = Draw(giveaway_id=giveaway_id, closed_at=closed_at, beacon_round=beacon_round,
                tickets=sorted(t for t in tickets if t), winners=[], passed={})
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
    if winner_ids:
        await session.execute(
            update(Participant)
            .where(Participant.giveaway_id == giveaway_id, Participant.user_tg_id.in_(winner_ids))
            .values(is_winner=True)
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
    return list(await session.scalars(
        select(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.notify_lang.is_not(None), Participant.notified.is_(False),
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
    result = await session.scalars(
        select(Participant)
        .where(Participant.giveaway_id == giveaway_id, Participant.is_winner.is_(True))
        .order_by(Participant.id)
    )
    return list(result)


async def replace_winner(
    session: AsyncSession, giveaway_id: int, old_user_tg_id: int, new_user_tg_id: int, draw: Draw | None
) -> None:
    """Передаёт приз. draw — протокол с новыми winners и passed; у старых розыгрышей его нет, и там
    прежнего победителя удаляем из участников, чтобы он не выпал снова."""
    old = (Participant.giveaway_id == giveaway_id, Participant.user_tg_id == old_user_tg_id)
    if draw is None:
        await session.execute(delete(Participant).where(*old))
    else:
        await session.execute(update(Participant).where(*old).values(is_winner=False))
        await session.execute(update(Draw).where(Draw.giveaway_id == giveaway_id).values(
            winners=draw.winners, passed=draw.passed))
    await session.execute(
        update(Participant)
        .where(Participant.giveaway_id == giveaway_id, Participant.user_tg_id == new_user_tg_id)
        .values(is_winner=True)
    )
    await session.commit()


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
    similar_to: int | None = None, invited_by: int | None = None,
) -> bool:
    """True — добавлен, False — уже участвует. Прежняя запись о блокировке (если была) снимается."""
    session.add(Participant(
        giveaway_id=giveaway_id, user_tg_id=user_tg_id, username=username,
        device_hash=device_hash, fp_hash=fp_hash, ip_hash=ip_hash, similar_to=similar_to,
        invited_by=invited_by,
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
    await session.commit()


# ---------------------------------------------------------------- главная Mini App


async def set_notify_lang(session: AsyncSession, participant: Participant, lang: str) -> None:
    participant.notify_lang = lang
    await session.commit()


async def list_joined(
    session: AsyncSession, user_tg_id: int, finished_after: datetime, limit: int = 10
) -> list[tuple[Giveaway, bool]]:
    """Розыгрыши, где человек участвует: идущие и недавно завершённые. Второе значение — победил ли."""
    rows = await session.execute(
        select(Giveaway, Participant.is_winner).join(Participant, Participant.giveaway_id == Giveaway.id)
        .where(
            Participant.user_tg_id == user_tg_id,
            or_(
                Giveaway.status == GiveawayStatus.ACTIVE,
                (Giveaway.status == GiveawayStatus.FINISHED) & (Giveaway.end_at >= finished_after),
            ),
        )
        .order_by(Giveaway.end_at).limit(limit)
    )
    return [(giveaway, bool(won)) for giveaway, won in rows.all()]


async def winners_by_giveaway(session: AsyncSession, giveaway_ids: Sequence[int]) -> dict[int, list[Participant]]:
    result: dict[int, list[Participant]] = {}
    if giveaway_ids:
        for p in await session.scalars(select(Participant).where(
            Participant.giveaway_id.in_(giveaway_ids), Participant.is_winner.is_(True)
        ).order_by(Participant.id)):
            result.setdefault(p.giveaway_id, []).append(p)
    return result


# ---------------------------------------------------------------- анализ розыгрыша

shuffle = random.SystemRandom().shuffle


async def remember_visit(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, needed: Sequence[int], *, ready: bool,
    lang: str | None = None, tg_premium: bool = False, invited_by: int | None = None,
) -> None:
    """Запоминает первое открытие розыгрыша. Потом меняется только отметка «условия выполнены»."""
    visit = await session.get(Visit, (giveaway_id, user_tg_id))
    if visit is None:
        session.add(Visit(giveaway_id=giveaway_id, user_tg_id=user_tg_id, needed=list(needed), ready=ready,
                          lang=(lang or "")[:8].split("-")[0] or None, tg_premium=tg_premium, invited_by=invited_by))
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
    ).limit(1)) is not None


async def delete_user_data(session: AsyncSession, tg_id: int) -> list[int]:
    """Стирает всё о человеке. Возвращает активные розыгрыши, где нужно обновить счётчик участников.

    Отказ в участии хранится до конца идущего розыгрыша: иначе удалением данных можно было бы обойти защиту.
    """
    active = select(Giveaway.id).where(Giveaway.status == GiveawayStatus.ACTIVE)
    left = list(await session.scalars(
        select(Participant.giveaway_id).where(Participant.user_tg_id == tg_id, Participant.giveaway_id.in_(active))
    ))
    own = select(Giveaway.id).where(Giveaway.owner_tg_id == tg_id)
    for table in (Participant, BlockedJoin, Draw, Visit, BonusTicket):
        await session.execute(delete(table).where(table.giveaway_id.in_(own)))
    await session.execute(delete(Giveaway).where(Giveaway.owner_tg_id == tg_id))
    await session.execute(delete(Participant).where(Participant.user_tg_id == tg_id))
    await session.execute(delete(Visit).where(Visit.user_tg_id == tg_id))
    await session.execute(delete(BonusTicket).where(
        or_(BonusTicket.user_tg_id == tg_id, BonusTicket.friend_tg_id == tg_id)))
    await session.execute(update(Participant).where(Participant.invited_by == tg_id).values(invited_by=None))
    await session.execute(update(Visit).where(Visit.invited_by == tg_id).values(invited_by=None))
    await session.execute(update(Participant).where(Participant.similar_to == tg_id).values(similar_to=None))
    await session.execute(delete(BlockedJoin).where(
        BlockedJoin.user_tg_id == tg_id, BlockedJoin.giveaway_id.not_in(active)))
    await session.execute(update(BlockedJoin).where(BlockedJoin.match_user_id == tg_id).values(match_user_id=None))
    await session.execute(delete(Channel).where(Channel.owner_tg_id == tg_id))
    await session.execute(delete(User).where(User.tg_id == tg_id))
    await session.commit()
    return left
