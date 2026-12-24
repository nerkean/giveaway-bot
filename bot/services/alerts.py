"""Ошибки из лога приходят администраторам (ADMIN_IDS) в Telegram и складываются для панели владельца.

В чат одна и та же ошибка — не чаще раза в полчаса, всего не больше десяти сообщений в час. В панели
(таблица error_notes) у каждой ошибки есть счётчик: видно, сколько раз она повторилась и когда.
"""
import asyncio
import hashlib
import html
import logging
import time
import traceback
from collections import deque
from collections.abc import Awaitable, Callable
from pathlib import Path

from aiogram import Bot
from sqlalchemy.engine import make_url

from bot.config import backup_password, settings
from bot.database import crud
from bot.database.engine import session_maker

REPEAT_AFTER = 30 * 60
MAX_PER_HOUR = 10
MAX_PENDING = 20
ROOT = Path(__file__).resolve().parents[2]


def _secrets() -> list[str]:
    values = [settings.bot_token.get_secret_value(), settings.proxy_url, settings.database_url, backup_password()]
    values.append(make_url(settings.database_url).password)
    return [v for v in values if v]


def describe(record: logging.LogRecord) -> str:
    """Что случилось и в каком месте нашего кода — без токена, паролей и адресов базы."""
    text = record.getMessage()
    if record.exc_info and record.exc_info[1]:
        error, tb = record.exc_info[1], record.exc_info[2]
        text += f"\n{type(error).__name__}: {str(error)[:600]}"
        ours = [f for f in traceback.extract_tb(tb) if f.filename.startswith(str(ROOT / "bot"))]
        text += "".join(f"\n  {Path(f.filename).relative_to(ROOT)}:{f.lineno} {f.name}" for f in ours[-3:])
    for secret in _secrets():
        text = text.replace(secret, "***")
    return text[:1500]


class AdminAlerts(logging.Handler):
    def __init__(self, bot: Bot) -> None:
        super().__init__(logging.ERROR)
        self.bot = bot
        self._loop = asyncio.get_running_loop()
        self._seen: dict[object, float] = {}
        self._sent: deque[float] = deque()
        self._tasks: set[asyncio.Task[None]] = set()

    def _allowed(self, record: logging.LogRecord) -> bool:
        now = time.monotonic()
        error = record.exc_info[1] if record.exc_info else None
        key = (record.name, str(record.msg), type(error).__name__)
        while self._sent and now - self._sent[0] > 3600:
            self._sent.popleft()
        if now - self._seen.get(key, -REPEAT_AFTER) < REPEAT_AFTER or len(self._sent) >= MAX_PER_HOUR:
            return False
        self._seen = {k: at for k, at in self._seen.items() if now - at < REPEAT_AFTER} | {key: now}
        self._sent.append(now)
        return True

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if self._loop.is_closed():
                return
            text = describe(record)
            if len(self._tasks) < MAX_PENDING:  # если ошибки сыплются потоком, база не должна утонуть
                self._loop.call_soon_threadsafe(self._start, self._note, record, text)
            if self._allowed(record):
                self._loop.call_soon_threadsafe(self._start, self._send, record, text)
        except Exception:
            self.handleError(record)

    def _start(self, work: Callable[[logging.LogRecord, str], Awaitable[None]], record: logging.LogRecord, text: str) -> None:
        task: asyncio.Task[None] = asyncio.ensure_future(work(record, text))  # type: ignore[assignment]
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _note(self, record: logging.LogRecord, text: str) -> None:
        error = record.exc_info[1] if record.exc_info else None
        key = hashlib.sha256(f"{record.name}|{record.msg}|{type(error).__name__}".encode()).hexdigest()
        try:
            async with session_maker() as session:
                await crud.note_error(session, key, record.name[:80], text)
        except Exception as failure:  # база недоступна — ошибка всё равно есть в логе и в чате
            logging.getLogger(__name__).warning("Cannot save an error note: %s", type(failure).__name__)

    async def _send(self, record: logging.LogRecord, text: str) -> None:
        text = f"🙀 <b>{html.escape(record.name)}</b>\n<pre>{html.escape(text)}</pre>"
        for admin_id in settings.admin_ids:
            try:
                await self.bot.send_message(admin_id, text)
            except Exception as error:  # не ERROR, иначе уведомление об ошибке породит новое
                logging.getLogger(__name__).warning("Cannot alert an admin: %s", type(error).__name__)

    async def aclose(self) -> None:
        logging.getLogger().removeHandler(self)
        if self._tasks:
            await asyncio.wait(self._tasks, timeout=5)


def setup_alerts(bot: Bot) -> AdminAlerts | None:
    if not settings.admin_ids:
        return None
    handler = AdminAlerts(bot)
    logging.getLogger().addHandler(handler)
    return handler
