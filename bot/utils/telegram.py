"""Мелкие помощники для работы с Telegram API."""
import html
import re

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

_TAG_RE = re.compile(r"<[^>]+>")

ALERT_MAX_LEN = 200
CAPTION_MAX_LEN = 1024
TEXT_MAX_LEN = 4096


def visible_text(html_text: str) -> str:
    """Текст без HTML-тегов — так, как его увидит пользователь."""
    return html.unescape(_TAG_RE.sub("", html_text))


def visible_len(html_text: str) -> int:
    """Длина текста так, как её считает Telegram (без HTML-тегов)."""
    return len(visible_text(html_text))


def truncate(text: str, limit: int = ALERT_MAX_LEN) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def is_not_modified(error: TelegramBadRequest) -> bool:
    return "message is not modified" in error.message.lower()


def user_mention(user_tg_id: int, username: str | None, lang: str = "ru") -> str:
    """HTML-упоминание: @username, если есть, иначе ссылка tg://user."""
    if username:
        return f"@{html.escape(username)}"
    label = "участник" if lang == "ru" else "participant"
    return f'<a href="tg://user?id={user_tg_id}">{label} {user_tg_id}</a>'


def post_link(chat_id: int, message_id: int, username: str | None) -> str:
    if username:
        return f"https://t.me/{username}/{message_id}"
    internal = str(chat_id).removeprefix("-100")
    return f"https://t.me/c/{internal}/{message_id}"


async def edit_or_send(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Редактирует сообщение с меню; если нельзя (фото, старое сообщение) — шлёт новое."""
    message = callback.message
    if isinstance(message, Message) and message.text is not None:
        try:
            await message.edit_text(text, reply_markup=reply_markup)
            return
        except TelegramBadRequest as error:
            if is_not_modified(error):
                return
    if callback.bot is not None:
        await callback.bot.send_message(callback.from_user.id, text, reply_markup=reply_markup)
