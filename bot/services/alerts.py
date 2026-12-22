"""Ошибки из лога приходят администраторам (ADMIN_IDS) в Telegram.

Одна и та же ошибка — не чаще раза в полчаса, всего не больше десяти сообщений в час.
"""
import asyncio
import html
import logging
import time
import traceback
from collections import deque
from pathlib import Path

from aiogram import Bot
from sqlalchemy.engine import make_url

from bot.config import settings

REPEAT_AFTER = 30 * 60
MAX_PER_HOUR = 10
ROOT = Path(__file__).resolve().parents[2]


def _secrets() -> list[str]:
    values = [settings.bot_token.get_secret_value(), settings.proxy_url, settings.database_url]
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
            if not self._loop.is_closed() and self._allowed(record):
                text = f"🙀 <b>{html.escape(record.name)}</b>\n<pre>{html.escape(describe(record))}</pre>"
                self._loop.call_soon_threadsafe(self._start, text)
        except Exception:
            self.handleError(record)

    def _start(self, text: str) -> None:
        task = asyncio.create_task(self._send(text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _send(self, text: str) -> None:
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
