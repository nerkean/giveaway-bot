"""Переключатели владельца бота: меняются в панели и действуют без перезапуска."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Flag

GIFTS, YEAR = "gifts", "year"


async def is_on(session: AsyncSession, key: str) -> bool:
    return bool(await session.scalar(select(Flag.enabled).where(Flag.key == key)))


async def turn(session: AsyncSession, key: str, *, on: bool) -> None:
    await session.merge(Flag(key=key, enabled=on))
    await session.commit()
