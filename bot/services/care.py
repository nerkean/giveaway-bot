"""Обратная связь: «Что-то не так?» из приложения, ответы владельца и ошибки с телефонов.

Сообщения никуда не записываются: они сразу уходят администраторам (ADMIN_IDS) в чат. Ошибки приложения
попадают в ту же таблицу, что и ошибки сервера (services/alerts.py), но без имени и ID человека.
"""
import hashlib
import html
import logging
import re
import time
from collections import deque

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, Message, ReplyParameters, User

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.i18n import t
from bot.keyboards.inline import care_kb, screen_kb
from bot.services.afisha import ADMIN_LANG
from bot.utils.telegram import user_mention

logger = logging.getLogger(__name__)

MAX_TEXT = 1500


class Quota:
    """Не больше count раз за час. Живёт в памяти."""

    def __init__(self, count: int) -> None:
        self.count = count
        self._used: dict[int, deque[float]] = {}

    def take(self, key: int) -> bool:
        now = time.monotonic()
        if len(self._used) > 5000:
            self._used = {k: v for k, v in self._used.items() if v and now - v[-1] < 3600}
        used = self._used.setdefault(key, deque())
        while used and now - used[0] > 3600:
            used.popleft()
        if len(used) >= self.count:
            return False
        used.append(now)
        return True


letters = Quota(6)  # сообщений от одного человека
slips = Quota(12)  # ошибок с одного телефона
all_slips = Quota(300)  # и всего


def clean(value: object, limit: int) -> str:
    """Строка из приложения: без управляющих символов и без данных запуска Telegram, если они попали в адрес."""
    text = re.sub(r"tgWebApp\w+=\S*", "…", str(value or "")) if isinstance(value, (str, int, float)) else ""
    return "".join(c for c in text if c == "\n" or c.isprintable()).strip()[:limit]


async def pass_on(bot: Bot, user: User, lang: str, text: str, *, page: str, device: str, error: str = "", photo: BufferedInputFile | None = None) -> bool:
    """Сообщение человека — всем администраторам. False — не дошло ни до одного."""
    letter = t(
        ADMIN_LANG, "care.new", text=html.escape(text), who=user_mention(user.id, user.username, ADMIN_LANG), id=user.id,
        page=html.escape(page or "—"), device=html.escape(device or "—"),
        error=t(ADMIN_LANG, "care.error", text=html.escape(error)) if error else "")
    passed = False
    for admin_id in settings.admin_ids:
        try:
            message = await bot.send_message(admin_id, letter, reply_markup=care_kb(ADMIN_LANG, user.id, lang))
            passed = True
            if photo:
                await bot.send_photo(admin_id, photo, reply_parameters=ReplyParameters(message_id=message.message_id))
        except TelegramAPIError as failure:
            logger.warning("Cannot pass a letter to an admin: %s", failure)
    return passed


async def answer(bot: Bot, user_id: int, lang: str, message: Message) -> bool:
    """Ответ администратора — человеку. False — бот не может ему написать."""
    title, keyboard = t(lang, "care.answer"), screen_kb(lang, "?p=oops", "care.more")
    try:
        if message.text and len(message.html_text) < 3800:
            await bot.send_message(user_id, f"{title}\n\n{message.html_text}", reply_markup=keyboard)
        else:
            await bot.send_message(user_id, title)
            await message.copy_to(user_id, reply_markup=keyboard)
    except TelegramAPIError as failure:
        logger.info("Cannot pass an answer: %s", failure)
        return False
    return True


async def note_slip(message: str, stack: str, page: str, device: str) -> None:
    """Ошибка на телефоне — в панель владельца. Одинаковые складываются в одну запись со счётчиком."""
    first = stack.split("\n", 1)[0]
    key = hashlib.sha256(f"app|{message}|{first}".encode()).hexdigest()
    text = "\n".join(part for part in (message, stack, f"{page} · {device}") if part)
    async with session_maker() as session:
        await crud.note_error(session, key, f"app:{page}"[:80], text)
