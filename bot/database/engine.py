"""Асинхронный движок и фабрика сессий."""
from typing import Any

from sqlalchemy import Connection, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.config import settings
from bot.database.models import Base

engine = create_async_engine(settings.database_url, echo=False)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


session_maker: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)


# Колонки, добавленные после первого релиза: (таблица, колонка, DDL-тип с DEFAULT).
_ADDED_COLUMNS = [
    ("giveaways", "lang", "VARCHAR(8) NOT NULL DEFAULT 'ru'"),
    ("giveaways", "protection", "VARCHAR(16) NOT NULL DEFAULT 'off'"),
    ("participants", "device_hash", "VARCHAR(32)"),
    ("participants", "fp_hash", "VARCHAR(32)"),
    ("participants", "ip_hash", "VARCHAR(32)"),
    ("participants", "similar_to", "BIGINT"),
    ("participants", "notify_lang", "VARCHAR(8)"),
    ("giveaways", "results_message_id", "BIGINT"),
]


def _add_missing_columns(conn: Connection) -> None:
    """Лёгкая миграция: create_all не добавляет колонки в уже существующие таблицы."""
    inspector = inspect(conn)
    for table, column, ddl in _ADDED_COLUMNS:
        existing = {c["name"] for c in inspector.get_columns(table)}
        if column not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


async def init_db() -> None:
    """Создаёт таблицы и недостающие колонки. Для продакшена на PostgreSQL стоит подключить Alembic."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)


async def dispose_db() -> None:
    await engine.dispose()
