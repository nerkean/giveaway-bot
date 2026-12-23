"""Мелкие помощники для работы с Telegram API."""
import html
import re

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InputMediaPhoto, Message

from bot.utils import mascot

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
    mood: str | None = None,
) -> None:
    """Редактирует сообщение с меню; если нельзя (старое, чужое фото, длинный текст) — шлёт новое.

    Меню под картинкой Кляксы правится вместе с ней: mood меняет позу, без него поза остаётся.
    """
    message = callback.message
    if isinstance(message, Message):
        try:
            if message.text is not None:
                await message.edit_text(text, reply_markup=reply_markup)
                return
            if message.photo and visible_len(text) <= CAPTION_MAX_LEN:
                if mood and callback.bot is not None:
                    media = InputMediaPhoto(media=mascot.photo(callback.bot, mood), caption=text)
                    result = await message.edit_media(media, reply_markup=reply_markup)
                    mascot.remember(callback.bot, mood, result)
                else:
                    await message.edit_caption(caption=text, reply_markup=reply_markup)
                return
        except TelegramBadRequest as error:
            if is_not_modified(error):
                return
    if callback.bot is not None:
        await callback.bot.send_message(callback.from_user.id, text, reply_markup=reply_markup)


def headline(text: str, limit: int = 120) -> str:
    """Заголовок для списков — первая строка поста, а если она совсем короткая («🎁»), то весь текст."""
    lines = [" ".join(line.split()) for line in visible_text(text).splitlines() if line.strip()]
    plain = lines[0] if lines and len(lines[0]) >= 4 else " ".join(lines)
    return plain if len(plain) <= limit else plain[: limit - 1] + "…"
