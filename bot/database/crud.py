"""Функции доступа к данным. Каждая функция, меняющая данные, сама делает commit."""
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import (
    BlockedJoin,
    Channel,
    Giveaway,
    GiveawayStatus,
    Participant,
    User,
)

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


async def participant_join_times(session: AsyncSession, giveaway_id: int) -> list[datetime]:
    return list(await session.scalars(select(Participant.joined_at).where(Participant.giveaway_id == giveaway_id)))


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
        .values(status=to_status)
    )
    await session.commit()
    return bool(result.rowcount)  # type: ignore[attr-defined]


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


async def mark_winners(session: AsyncSession, giveaway_id: int, user_tg_ids: Sequence[int]) -> None:
    if not user_tg_ids:
        return
    await session.execute(
        update(Participant)
        .where(Participant.giveaway_id == giveaway_id, Participant.user_tg_id.in_(user_tg_ids))
        .values(is_winner=True)
    )
    await session.commit()


async def replace_winner(
    session: AsyncSession, giveaway_id: int, old_user_tg_id: int, new_user_tg_id: int
) -> None:
    """Старого победителя удаляем из участников (дисквалификация), чтобы он не выпал снова."""
    await session.execute(
        delete(Participant).where(
            Participant.giveaway_id == giveaway_id, Participant.user_tg_id == old_user_tg_id
        )
    )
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
    similar_to: int | None = None,
) -> bool:
    """True — добавлен, False — уже участвует. Прежняя запись о блокировке (если была) снимается."""
    session.add(Participant(
        giveaway_id=giveaway_id, user_tg_id=user_tg_id, username=username,
        device_hash=device_hash, fp_hash=fp_hash, ip_hash=ip_hash, similar_to=similar_to,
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


async def joins_since(session: AsyncSession, owner_tg_id: int, since: datetime) -> list[datetime]:
    """Когда вступали участники во все розыгрыши организатора."""
    return list(await session.scalars(
        select(Participant.joined_at).join(Giveaway, Giveaway.id == Participant.giveaway_id)
        .where(Giveaway.owner_tg_id == owner_tg_id, Participant.joined_at >= since)
    ))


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
