"""Данные совместных розыгрышей: каналы-партнёры и их вклад."""
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Channel, Giveaway, GiveawayStatus, Participant, Partner


async def list_partners(session: AsyncSession, giveaway_id: int) -> list[Partner]:
    return list(await session.scalars(select(Partner).where(Partner.giveaway_id == giveaway_id).order_by(Partner.id)))


async def with_posts(session: AsyncSession, giveaway_id: int) -> list[Partner]:
    """Партнёры, у которых пост тоже вышел."""
    return list(await session.scalars(select(Partner).where(
        Partner.giveaway_id == giveaway_id, Partner.message_id.is_not(None)).order_by(Partner.id)))


async def partner_channels(session: AsyncSession, owner_tg_id: int, chat_ids: Sequence[int]) -> dict[int, Partner]:
    """Названия каналов партнёров из розыгрышей этого организатора."""
    rows = await session.scalars(select(Partner).join(Giveaway, Giveaway.id == Partner.giveaway_id).where(
        Giveaway.owner_tg_id == owner_tg_id, Partner.channel_id.in_(chat_ids)).order_by(Partner.id))
    return {partner.channel_id: partner for partner in rows}


async def add_partner(session: AsyncSession, giveaway_id: int, channel: Channel, *, post: bool) -> Partner | None:
    """None — этот канал уже участвует."""
    partner = Partner(giveaway_id=giveaway_id, user_tg_id=channel.owner_tg_id, channel_id=channel.channel_id,
                      title=channel.title, username=channel.username, post=post)
    session.add(partner)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return None
    return partner


async def drop_partner(session: AsyncSession, giveaway_id: int, *, partner_id: int | None = None, user_tg_id: int | None = None) -> Partner | None:
    """Убирает канал до публикации: по просьбе организатора (partner_id) или самого партнёра (user_tg_id)."""
    who = Partner.id == partner_id if partner_id is not None else Partner.user_tg_id == user_tg_id
    partner = await session.scalar(select(Partner).where(Partner.giveaway_id == giveaway_id, who))
    if partner is not None:
        await session.execute(delete(Partner).where(Partner.id == partner.id))
        await session.commit()
    return partner


async def set_messages(session: AsyncSession, partner_id: int, **values: object) -> None:
    await session.execute(update(Partner).where(Partner.id == partner_id).values(**values))
    await session.commit()


async def joined_by_source(session: AsyncSession, giveaway_id: int) -> dict[int, int]:
    """Сколько участников пришло из поста каждого партнёра. 0 — основной пост и всё остальное."""
    rows = await session.execute(select(Participant.source, func.count(Participant.id)).where(
        Participant.giveaway_id == giveaway_id).group_by(Participant.source))
    return {int(source or 0): int(n) for source, n in rows.all()}


async def teams_of(session: AsyncSession, user_tg_id: int, limit: int = 20) -> list[tuple[Partner, Giveaway]]:
    """Совместные розыгрыши, где человек — партнёр."""
    rows = await session.execute(select(Partner, Giveaway).join(Giveaway, Giveaway.id == Partner.giveaway_id).where(
        Partner.user_tg_id == user_tg_id, Giveaway.status != GiveawayStatus.CANCELLED).order_by(Partner.id.desc()).limit(limit))
    return [(partner, giveaway) for partner, giveaway in rows.all()]


async def is_busy_partner(session: AsyncSession, user_tg_id: int) -> bool:
    """Участвует ли его канал в розыгрыше, который ещё идёт."""
    return await session.scalar(select(Partner.id).join(Giveaway, Giveaway.id == Partner.giveaway_id).where(
        Partner.user_tg_id == user_tg_id, or_(Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.stage.is_not(None))).limit(1)) is not None


async def stale_gatherings(session: AsyncSession, before: datetime) -> list[Giveaway]:
    return list(await session.scalars(select(Giveaway).where(
        Giveaway.status == GiveawayStatus.GATHERING, Giveaway.created_at < before).order_by(Giveaway.id)))
