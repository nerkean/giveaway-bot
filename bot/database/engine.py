"""Асинхронный движок и фабрика сессий."""
from typing import Any

from sqlalchemy import Connection, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.config import settings
from bot.database.models import Base

# У недорогих облачных баз мало подключений (Heroku Essential — 20), и они рвут простаивающие:
# держим небольшой пул и проверяем соединение перед использованием.
_POOL: dict[str, Any] = {} if settings.database_url.startswith("sqlite") else {
    "pool_size": 5, "max_overflow": 5, "pool_pre_ping": True, "pool_recycle": 1800,
}
engine = create_async_engine(settings.database_url, echo=False, **_POOL)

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
    ("giveaways", "stage", "VARCHAR(16)"),
    ("giveaways", "stage_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "disqualified", "INTEGER NOT NULL DEFAULT 0"),
    ("participants", "ticket", "VARCHAR(16)"),
    ("users", "tour_seen", "BOOLEAN NOT NULL DEFAULT false"),
    ("users", "renewal_off", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "closed_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "is_premium", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "payment_id", "INTEGER"),
    ("giveaways", "insight", "JSON"),
    ("giveaways", "retention", "JSON"),
    ("giveaways", "button_text", "VARCHAR(32)"),
    ("giveaways", "button_style", "VARCHAR(8)"),
    ("giveaways", "remind_before", "INTEGER"),
    ("giveaways", "reminded_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "friends", "BOOLEAN NOT NULL DEFAULT false"),
    ("participants", "invited_by", "BIGINT"),
    ("visits", "ready", "BOOLEAN"),
    ("visits", "lang", "VARCHAR(8)"),
    ("visits", "tg_premium", "BOOLEAN"),
    ("visits", "invited_by", "BIGINT"),
    ("giveaways", "retention_at", "TIMESTAMP WITH TIME ZONE"),
    ("participants", "notified", "BOOLEAN NOT NULL DEFAULT false"),
    ("users", "tz", "VARCHAR(40)"),
    ("giveaways", "tz", "VARCHAR(40) NOT NULL DEFAULT 'Europe/Moscow'"),
    ("giveaways", "secret_word", "VARCHAR(40)"),
    ("giveaways", "word_hint", "VARCHAR(120)"),
    ("giveaways", "codes", "JSON"),
    ("giveaways", "prizes", "JSON"),
    ("giveaways", "claim_hours", "INTEGER"),
    ("giveaways", "claim_rounds", "INTEGER NOT NULL DEFAULT 0"),
    ("giveaways", "rerolls", "INTEGER NOT NULL DEFAULT 0"),
    ("giveaways", "announce", "JSON"),
    ("giveaways", "announce_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "card", "BOOLEAN NOT NULL DEFAULT true"),
    ("giveaways", "results_photo", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "publish_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "repeat", "VARCHAR(8)"),
    ("giveaways", "listed", "VARCHAR(10)"),
    ("participants", "place", "INTEGER"),
    ("participants", "claim_until", "TIMESTAMP WITH TIME ZONE"),
    ("participants", "claimed_at", "TIMESTAMP WITH TIME ZONE"),
    ("participants", "delivery", "VARCHAR(8)"),
    ("participants", "asked_at", "TIMESTAMP WITH TIME ZONE"),
    ("draws", "swaps", "JSON"),
    ("users", "brand_until", "TIMESTAMP WITH TIME ZONE"),
    ("users", "brand_renewal_off", "BOOLEAN NOT NULL DEFAULT false"),
    ("users", "invited_by", "BIGINT"),
    ("users", "digest", "BOOLEAN NOT NULL DEFAULT false"),
    ("users", "digest_at", "TIMESTAMP WITH TIME ZONE"),
    ("users", "digest_lang", "VARCHAR(8)"),
    ("users", "menu_url", "VARCHAR(300)"),
    ("users", "new_at", "TIMESTAMP WITH TIME ZONE"),
    ("users", "look_at", "TIMESTAMP WITH TIME ZONE"),
    ("channels", "ink", "VARCHAR(7)"),
    ("channels", "logo", "VARCHAR(16)"),
    ("giveaways", "mode", "VARCHAR(8) NOT NULL DEFAULT 'random'"),
    ("giveaways", "task", "JSON"),
    ("giveaways", "quiz", "JSON"),
    ("giveaways", "quiz_tries", "INTEGER"),
    ("giveaways", "instant", "JSON"),
    ("giveaways", "live", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "show_at", "TIMESTAMP WITH TIME ZONE"),
    ("giveaways", "live_called", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "gifts", "JSON"),
    ("giveaways", "gift_payment_id", "INTEGER"),
    ("giveaways", "brand", "JSON"),
    ("participants", "source", "INTEGER"),
    ("participants", "guess", "BIGINT"),
    ("participants", "work", "VARCHAR(400)"),
    ("participants", "hidden", "BOOLEAN NOT NULL DEFAULT false"),
    ("participants", "score", "BIGINT"),
    ("visits", "source", "INTEGER"),
    ("visits", "quiz_done", "INTEGER NOT NULL DEFAULT 0"),
    ("visits", "quiz_wrong", "INTEGER NOT NULL DEFAULT 0"),
    ("draws", "scores", "JSON"),
    ("payments", "parts", "JSON"),
    ("users", "lang", "VARCHAR(8)"),
    ("payments", "told", "BOOLEAN NOT NULL DEFAULT false"),
    ("giveaways", "frozen", "BOOLEAN NOT NULL DEFAULT false"),
]


def _add_missing_columns(conn: Connection) -> None:
    """Лёгкая миграция: create_all не добавляет колонки в уже существующие таблицы."""
    inspector = inspect(conn)
    for table, column, ddl in _ADDED_COLUMNS:
        existing = {c["name"] for c in inspector.get_columns(table)}
        if column not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    # Индексы к новым колонкам: вместе с таблицей они создаются только в пустой базе.
    for item in Base.metadata.sorted_tables:
        for index in item.indexes:
            index.create(conn, checkfirst=True)


async def init_db() -> None:
    """Создаёт таблицы и недостающие колонки. Для продакшена на PostgreSQL стоит подключить Alembic."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)


async def dispose_db() -> None:
    await engine.dispose()
