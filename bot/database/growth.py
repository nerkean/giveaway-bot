"""Путь организатора: кто докуда дошёл. По нему в панели владельца видно, на каком шаге люди бросают."""
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import case, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Channel, Giveaway, Participant, User
from bot.utils.time import utcnow

MARKS = {"new": User.new_at, "look": User.look_at}  # отметки, которые ставит приложение


async def mark(session: AsyncSession, tg_id: int, step: str) -> None:
    """Запоминает, когда человек дошёл до шага впервые."""
    column = MARKS[step]
    await session.execute(update(User).where(User.tg_id == tg_id, column.is_(None)).values({column.key: utcnow()}))
    await session.commit()


async def path(session: AsyncSession, since: datetime | None = None, skip: Sequence[int] = ()) -> list[int]:
    """[пришли, подключили канал, открыли создание, увидели готовый пост, опубликовали, вернулись за вторым].

    Каждое число — сколько людей дошло до этого шага или дальше, поэтому они не растут. Тех, кто только участвует
    в чужих розыгрышах, не считаем: каналов у них обычно нет. skip — свои аккаунты владельца.
    """
    posted = (select(Giveaway.owner_tg_id.label("owner"), func.count(Giveaway.id).label("n"))
              .where(Giveaway.message_id.is_not(None)).group_by(Giveaway.owner_tg_id).subquery())
    count = func.coalesce(posted.c.n, 0)
    look = or_(User.look_at.is_not(None), count >= 1)
    new = or_(User.new_at.is_not(None), look)
    channel = or_(User.tg_id.in_(select(Channel.owner_tg_id)), new)
    steps = [func.coalesce(func.sum(case((reached, 1), else_=0)), 0) for reached in (channel, new, look, count >= 1, count >= 2)]
    query = (select(func.count(User.id), *steps).select_from(User).outerjoin(posted, posted.c.owner == User.tg_id)
             .where(or_(channel, not_(User.tg_id.in_(select(Participant.user_tg_id)))), User.tg_id.not_in(skip)))
    if since is not None:
        query = query.where(User.created_at >= since)
    return [int(n) for n in (await session.execute(query)).one()]
