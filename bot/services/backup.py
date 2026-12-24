"""Копия базы: каждую ночь приходит администраторам (ADMIN_IDS) файлом в чат. Восстановить её можно, отправив файл боту.

Файл — zip, где каждая таблица лежит строками JSON. Поэтому копия с PostgreSQL читается и в SQLite, и наоборот, а файл от
прежней версии бота подходит новой: недостающие колонки получат значения по умолчанию.

Если задан BACKUP_PASSWORD, файл зашифрован (utils/vault.py) и называется *.klyaksa. Копии без пароля тоже читаются.

В чате остаются последняя копия и по одной за неделю. Если данных вдруг стало вдвое меньше, прежнюю копию бот не убирает.

После восстановления бот знает только то, что было на момент копии, а мир ушёл вперёд. Поэтому итоги и посты, срок которых
прошёл, сами не выходят (_calm): их могли уже объявить. Подарки, оплаченные звёздами, сверяются со списком операций
Telegram (gifts.reconcile), чтобы не подарить второй раз. Оплаты после копии находит обычная сверка.
"""
import asyncio
import base64
import html
import json
import logging
import tempfile
import zipfile
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile
from sqlalchemy import (
    Column,
    Integer,
    LargeBinary,
    Table,
    delete,
    func,
    insert,
    null,
    select,
    text,
    update,
)
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from bot.config import backup_password, settings
from bot.database import crud
from bot.database import gifts as gift_db
from bot.database.engine import engine, session_maker
from bot.database.models import (
    Backup,
    Base,
    Draw,
    GiftSend,
    Giveaway,
    GiveawayStatus,
    Participant,
    Stage,
    User,
    UTCDateTime,
)
from bot.i18n import t
from bot.keyboards.inline import after_restore_kb, insight_kb, thaw_kb
from bot.services import billing, gifts, keys
from bot.services import scheduler as gw
from bot.services.afisha import ADMIN_LANG
from bot.services.giveaway_post import edit_post, render_post, resolve_channel_refs
from bot.utils import vault
from bot.utils.telegram import headline
from bot.utils.time import DEFAULT_TZ, ensure_utc, fmt_dt, utcnow, zone

logger = logging.getLogger(__name__)

APP, FORMAT = "klyaksa", 1
MAIN = ("users", "channels", "giveaways", "participants")  # их числа видны в подписи к файлу
CHUNK = 500
SEND_LIMIT, DOWNLOAD_LIMIT = 49 * 1024 * 1024, 20 * 1024 * 1024  # больше Telegram не даёт боту отправить и скачать
WARN_SIZE = 15 * 1024 * 1024  # пора предупредить: скоро копию будет не восстановить через чат
NIGHT = range(4, 7)  # часы по Москве
MOVE = timedelta(hours=24)  # на столько переносим то, что просрочено после восстановления
RETRY = timedelta(hours=3)  # копия не ушла: следующая попытка не сразу
DEADLOCK = "40P01"  # код PostgreSQL
LOCKED = ".klyaksa"  # расширение копии под паролем

_lock = asyncio.Lock()
_failed_at: datetime | None = None


class BadCopy(Exception):
    """Ключ текста ошибки из i18n."""


def tables() -> list[Table]:
    """Всё, кроме списка самих копий. Родительские таблицы раньше дочерних."""
    return [table for table in Base.metadata.sorted_tables if table.name != Backup.__tablename__]


# ---------------------------------------------------------------- файл


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, bytes):
        return base64.b64encode(value).decode()
    return value


def _reader(column: Column[Any]) -> Callable[[Any], Any]:
    if isinstance(column.type, UTCDateTime):
        return lambda value: value and datetime.fromisoformat(value)
    if isinstance(column.type, LargeBinary):
        return lambda value: value if value is None else base64.b64decode(value)
    return lambda value: value


async def dump(path: Path) -> dict[str, int]:
    """Записывает всю базу в zip. Возвращает, сколько строк в каждой таблице."""
    counts: dict[str, int] = {}
    made_at = utcnow()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        async with engine.connect() as conn:
            if engine.dialect.name == "postgresql":  # все таблицы — на один и тот же момент
                await conn.execution_options(isolation_level="REPEATABLE READ")
            for table in tables():
                counts[table.name] = 0
                with archive.open(f"{table.name}.jsonl", "w", force_zip64=True) as out:
                    rows = await conn.stream(select(table).order_by(*table.primary_key.columns))
                    async for part in rows.partitions(CHUNK):
                        lines = [json.dumps({key: _plain(value) for key, value in row._mapping.items()}, ensure_ascii=False) for row in part]
                        out.write(("\n".join(lines) + "\n").encode())
                        counts[table.name] += len(part)
        archive.writestr("meta.json", json.dumps({"app": APP, "format": FORMAT, "made_at": made_at.isoformat(), "counts": counts}))
    return counts


async def unlock(path: Path) -> Path:
    """Копия под паролем → обычный zip рядом. Файл без пароля возвращает как есть."""
    if not vault.is_locked(path):
        return path
    plain = path.with_name("plain.zip")
    if not (password := backup_password()) or not await asyncio.to_thread(vault.unlock, path, plain, password):
        raise BadCopy("backup.wrong_password" if password else "backup.no_password")
    return plain


class Meta(NamedTuple):
    made_at: datetime
    counts: dict[str, int]


def read_meta(path: Path) -> Meta | None:
    """Что это за файл. None — не наша копия. BadCopy — наша, но прочитать её нельзя."""
    try:
        with zipfile.ZipFile(path) as archive:
            meta = json.loads(archive.read("meta.json"))
            if not isinstance(meta, dict) or meta.get("app") != APP:
                return None
            if meta.get("format") != FORMAT:
                raise BadCopy("backup.newer")
            if archive.testzip() is not None or any(f"{name}.jsonl" not in archive.namelist() for name in MAIN):
                raise BadCopy("backup.broken")
            return Meta(ensure_utc(datetime.fromisoformat(meta["made_at"])), {str(k): int(v) for k, v in meta["counts"].items()})
    except (zipfile.BadZipFile, KeyError, ValueError, TypeError, AttributeError):
        return None


@dataclass(slots=True)
class Aftermath:
    """Что перенесли при восстановлении: идущие розыгрыши и посты по расписанию с прошедшим сроком."""

    moved: list[int] = field(default_factory=list)
    planned: list[int] = field(default_factory=list)


async def load(path: Path) -> Aftermath:
    """Заменяет всю базу содержимым файла. Всё или ничего: при любой ошибке остаётся то, что было."""
    for attempt in range(1, 6):
        try:
            return await _replace(path)
        except DBAPIError as error:  # разминулись с чужой записью: база цела, пробуем снова
            if getattr(error.orig, "sqlstate", None) != DEADLOCK or attempt == 5:
                raise
            logger.warning("Restoring met another transaction, trying again")
            await asyncio.sleep(attempt / 2)
    raise AssertionError("unreachable")


async def _replace(path: Path) -> Aftermath:
    async with engine.begin() as conn:
        if engine.dialect.name == "postgresql":  # остальные записи ждут: чужая строка посередине сорвала бы замену
            await conn.execute(text("LOCK TABLE " + ", ".join(f'"{table.name}"' for table in tables()) + " IN SHARE ROW EXCLUSIVE MODE"))
        for table in reversed(tables()):
            await conn.execute(delete(table))
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            for table in tables():
                if f"{table.name}.jsonl" not in names:
                    continue  # таблица появилась позже этой копии
                readers = {column.name: _reader(column) for column in table.columns}
                rows: list[dict[str, Any]] = []
                with archive.open(f"{table.name}.jsonl") as lines:
                    for line in lines:
                        row = json.loads(line)
                        rows.append({name: read(row[name]) for name, read in readers.items() if name in row})
                        if len(rows) >= CHUNK:
                            await conn.execute(insert(table), rows)
                            rows = []
                if rows:
                    await conn.execute(insert(table), rows)
        if engine.dialect.name == "postgresql":  # номера вставили сами, поэтому счётчики базы отстали
            for table in tables():
                key = table.primary_key.columns.values()
                if len(key) == 1 and key[0].name == "id" and isinstance(key[0].type, Integer):
                    await conn.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), (SELECT COALESCE(MAX(id), 0) + 1 FROM {table.name}), false)"))
        return await _calm(conn, utcnow())


async def _calm(conn: AsyncConnection, now: datetime) -> Aftermath:
    """Прошлое наступило без нас: ничего просроченного сами не объявляем, не публикуем и не дарим."""
    soon, later = now + timedelta(minutes=10), (now + MOVE).replace(second=0, microsecond=0)
    done = Aftermath()
    # Итоги, которые подводились в момент копии: победителей в ней ещё нет, начинаем заново.
    halfway = list(await conn.scalars(select(Giveaway.id).where(Giveaway.status == GiveawayStatus.FINISHED, Giveaway.stage == Stage.DRAWING)))
    if halfway:
        await conn.execute(delete(Draw).where(Draw.giveaway_id.in_(halfway)))
        await conn.execute(update(Giveaway).where(Giveaway.id.in_(halfway)).values(status=GiveawayStatus.ACTIVE, closed_at=None))
    await conn.execute(update(Giveaway).where(Giveaway.stage.is_not(None)).values(stage=None, stage_at=None))
    late = list(await conn.scalars(select(Giveaway.id).where(
        Giveaway.status == GiveawayStatus.ACTIVE, Giveaway.message_id.is_not(None), Giveaway.end_at <= soon).order_by(Giveaway.id)))
    done.moved = sorted({*late, *halfway})
    if done.moved:
        await conn.execute(update(Giveaway).where(Giveaway.id.in_(done.moved)).values(end_at=later, show_at=None, live_called=False))
    planned = (await conn.execute(select(Giveaway.id, Giveaway.publish_at, Giveaway.end_at).where(
        Giveaway.status == GiveawayStatus.SCHEDULED, Giveaway.publish_at <= soon).order_by(Giveaway.id))).all()
    for giveaway_id, publish_at, end_at in planned:
        await conn.execute(update(Giveaway).where(Giveaway.id == giveaway_id).values(
            publish_at=later, end_at=later + (end_at - publish_at)))
        done.planned.append(giveaway_id)
    # О заменах уже могли рассказать, а победители — забрать призы: публично никого не меняем.
    await conn.execute(update(Giveaway).where(Giveaway.announce.is_not(None)).values(announce=null(), announce_at=None))
    await conn.execute(update(Participant).where(
        Participant.is_winner.is_(True), Participant.claimed_at.is_(None), Participant.claim_until.is_not(None)).values(claim_until=None))
    await conn.execute(update(User).where(User.digest.is_(True)).values(digest_at=now))
    closed = select(GiftSend.giveaway_id).where(GiftSend.place == gift_db.CLOSED)
    await conn.execute(update(Giveaway).where(
        Giveaway.gift_payment_id.is_not(None), Giveaway.status != GiveawayStatus.CANCELLED, Giveaway.id.not_in(closed)).values(frozen=True))
    return done


# ---------------------------------------------------------------- отправка


async def last_copy(session: AsyncSession) -> Backup | None:
    return await session.scalar(select(Backup).order_by(Backup.id.desc()).limit(1))


async def counts_now(session: AsyncSession) -> dict[str, int]:
    return {name: int(await session.scalar(select(func.count()).select_from(Base.metadata.tables[name])) or 0) for name in MAIN}


def _size(size: int) -> str:
    return f"{size / 1048576:.1f} МБ".replace(".", ",") if size >= 1048576 else f"{max(1, round(size / 1024))} КБ"


def summary(counts: dict[str, int]) -> str:
    return t(ADMIN_LANG, "backup.counts", **{name: counts.get(name, 0) for name in MAIN})


async def send(bot: Bot, *, asked: bool = False) -> Backup:
    """Делает копию и присылает её администраторам. asked — её попросили, такую из чата не убираем. BadCopy — не вышло."""
    async with _lock:
        now = utcnow()
        async with session_maker() as session:
            before = await last_copy(session)
            weekly = await session.scalar(select(Backup.id).where(Backup.keep.is_(True), Backup.made_at > now - timedelta(days=6, hours=12)).limit(1))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"klyaksa-{now.astimezone(zone(DEFAULT_TZ)):%Y-%m-%d-%H%M}.zip"
            counts = await dump(path)
            if password := backup_password():
                locked = path.with_suffix(LOCKED)
                await asyncio.to_thread(vault.lock, path, locked, password)
                path = locked
            size = path.stat().st_size
            if size > SEND_LIMIT:
                logger.error("The database copy is larger than Telegram accepts: %s bytes", size)
                raise BadCopy("backup.too_big")
            was, total = (sum(before.counts.values()) if before else 0), sum(counts[name] for name in MAIN)
            shrunk = was >= 20 and total * 2 < was
            caption = t(ADMIN_LANG, "backup.caption", at=fmt_dt(now, DEFAULT_TZ, ADMIN_LANG), counts=summary(counts), size=_size(size))
            if password:
                caption += "\n" + t(ADMIN_LANG, "backup.locked")
            if shrunk:
                logger.warning("The database has shrunk: %s rows, was %s", total, was)
                caption += "\n\n" + t(ADMIN_LANG, "backup.shrunk", was=was, now=total)
            if size > WARN_SIZE:
                caption += "\n\n" + t(ADMIN_LANG, "backup.growing")
            messages = []
            for admin_id in settings.admin_ids:
                try:
                    message = await bot.send_document(admin_id, FSInputFile(path), caption=caption, disable_notification=not (asked or shrunk))
                    messages.append([admin_id, message.message_id])
                except TelegramAPIError as error:
                    logger.warning("Cannot send the database copy: %s", error)
        if not messages:
            logger.error("The database copy did not reach any admin")
            raise BadCopy("backup.not_sent")
        async with session_maker() as session:
            copy = Backup(made_at=now, size=size, counts={name: counts[name] for name in MAIN}, messages=messages, keep=asked or weekly is None)
            session.add(copy)
            if shrunk and before:
                await session.execute(update(Backup).where(Backup.id == before.id).values(keep=True))
            await session.execute(delete(Backup).where(Backup.made_at < now - timedelta(days=60)))
            await session.commit()
        await _tidy(bot, copy.id, now)
    logger.info("The database copy is sent: %s rows, %s bytes", sum(counts.values()), size)
    return copy


async def _tidy(bot: Bot, latest: int, now: datetime) -> None:
    """Убирает из чата прежние копии, кроме недельных. Сообщения старше двух суток Telegram удалить не даст."""
    async with session_maker() as session:
        old = list(await session.scalars(select(Backup).where(
            Backup.id != latest, Backup.keep.is_(False), Backup.made_at > now - timedelta(hours=47))))
        for copy in old:
            for chat_id, message_id in copy.messages:
                try:
                    await bot.delete_message(chat_id, message_id)
                except TelegramAPIError as error:
                    logger.info("An old copy was not removed from the chat: %s", error)
            await session.delete(copy)
        await session.commit()


async def nightly(bot: Bot) -> None:
    """Раз в сутки, ночью. Первую копию присылаем сразу, а если ночь пропустили — как только проснулись."""
    global _failed_at
    now = utcnow()
    if not settings.backup_enabled or not settings.admin_ids or _lock.locked() or (_failed_at and now - _failed_at < RETRY):
        return
    async with session_maker() as session:
        last = await last_copy(session)
    if last is not None:
        age = now - ensure_utc(last.made_at)
        if age < timedelta(hours=20) or (age < timedelta(hours=30) and now.astimezone(zone(DEFAULT_TZ)).hour not in NIGHT):
            return
    _failed_at = now
    try:
        await send(bot)
    except BadCopy as error:
        logger.warning("No database copy this time: %s", error)
    else:
        _failed_at = None


# ---------------------------------------------------------------- восстановление


@asynccontextmanager
async def _quiet() -> AsyncIterator[None]:
    """На время восстановления таймеры молчат."""
    running = gw.scheduler.running
    if running:
        gw.scheduler.pause()
    try:
        yield
    finally:
        if running:
            gw.scheduler.resume()


async def restore(bot: Bot, path: Path) -> str:
    """Заменяет базу копией и приводит дела в порядок. Возвращает отчёт для владельца."""
    meta = read_meta(path)
    if meta is None:
        raise BadCopy("backup.broken")
    async with _lock, _quiet():
        done = await load(path)
        await keys.load()
        logger.warning("The database is restored from the copy of %s", meta.made_at)
        report = [t(ADMIN_LANG, "backup.restored", at=fmt_dt(meta.made_at, DEFAULT_TZ, ADMIN_LANG), counts=summary(meta.counts))]
        for job in gw.scheduler.get_jobs():
            if job.id.startswith("giveaway_"):
                job.remove()
        billing.forget_sync()
        try:  # оплаты и возвраты после копии
            await billing.sync_transactions(bot)
            found, frozen = await gifts.reconcile(bot, meta.made_at)
        except TelegramAPIError as error:
            logger.error("Cannot check the stars after restoring: %s", error)
            report.append(t(ADMIN_LANG, "backup.not_checked"))
            async with session_maker() as session:
                found, frozen = 0, await gift_db.frozen_ids(session)
        if found:
            report.append(t(ADMIN_LANG, "backup.gifts_found", count=found))
        if done.moved or done.planned:
            report.append(t(ADMIN_LANG, "backup.moved_all", count=len(done.moved) + len(done.planned)))
        await gw.restore_jobs(bot)
    await _tell_organizers(bot, done)
    await _ask_about_gifts(bot, frozen)
    return "\n\n".join(report)


async def _tell_organizers(bot: Bot, done: Aftermath) -> None:
    username = (await bot.me()).username or ""
    for giveaway_id in [*done.moved, *done.planned]:
        async with session_maker() as session:
            giveaway = await crud.get_giveaway(session, giveaway_id)
            if giveaway is None:
                continue
            refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
            count = await crud.count_participants(session, giveaway_id)
        lang, moved = giveaway.lang or "ru", giveaway_id in done.moved
        if moved:  # в посте стоит прежний срок
            await edit_post(bot, giveaway, render_post(giveaway, refs, username), count)
        moment = giveaway.end_at if moved else giveaway.publish_at
        assert moment is not None
        try:
            await bot.send_message(
                giveaway.owner_tg_id,
                t(lang, "backup.moved" if moved else "backup.moved_post", title=html.escape(headline(giveaway.text, 80)), at=fmt_dt(moment, giveaway.tz, lang)),
                reply_markup=after_restore_kb(lang, giveaway_id) if moved else insight_kb(lang, giveaway_id, "kb.open_giveaway"))
        except TelegramAPIError as error:
            logger.info("An organizer was not told about a moved giveaway: %s", error)
        await asyncio.sleep(settings.broadcast_delay)


async def _ask_about_gifts(bot: Bot, frozen: list[int]) -> None:
    for giveaway_id in frozen[:20]:
        async with session_maker() as session:
            giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None:
            continue
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(admin_id, t(ADMIN_LANG, "backup.frozen", id=giveaway_id, title=html.escape(headline(giveaway.text, 80))),
                                       reply_markup=thaw_kb(ADMIN_LANG, giveaway_id))
            except TelegramAPIError as error:
                logger.warning("Cannot ask an admin about frozen gifts: %s", error)
