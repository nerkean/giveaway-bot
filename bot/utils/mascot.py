"""Клякса в чате: сообщения с картинкой позы (bot/assets/klyaksa/*.png)."""
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, InlineKeyboardMarkup, Message

logger = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "klyaksa"

# После первой отправки Telegram отдаёт file_id — дальше картинку не загружаем заново.
_file_ids: dict[tuple[int, str], str] = {}


def photo(bot: Bot, mood: str) -> str | FSInputFile:
    """mood: wave | hero | check | win | sad."""
    return _file_ids.get((bot.id, mood)) or FSInputFile(ASSETS / f"{mood}.png")


def remember(bot: Bot, mood: str, message: object) -> None:
    if isinstance(message, Message) and message.photo:
        _file_ids[(bot.id, mood)] = message.photo[-1].file_id


async def send(
    bot: Bot, chat_id: int, mood: str, text: str, reply_markup: InlineKeyboardMarkup | None = None
) -> None:
    """Сообщение с Кляксой. Если картинка не прошла или подпись длиннее лимита — просто текст."""
    try:
        message = await bot.send_photo(chat_id, photo(bot, mood), caption=text, reply_markup=reply_markup)
        remember(bot, mood, message)
    except TelegramBadRequest as error:
        logger.info("Klyaksa picture was not sent (%s), falling back to text", error.message)
        _file_ids.pop((bot.id, mood), None)
        await bot.send_message(chat_id, text, reply_markup=reply_markup)
