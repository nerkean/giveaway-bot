"""Middleware: открывает сессию БД на каждый апдейт и передаёт её в хендлеры как `session`."""
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.database import crud
from bot.i18n import detect_lang


class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, session_pool: async_sessionmaker[AsyncSession]) -> None:
        self.session_pool = session_pool

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.session_pool() as session:
            data["session"] = session
            return await handler(event, data)


class LanguageMiddleware(BaseMiddleware):
    """Язык человека для хендлеров, `lang`: выбранный в приложении, а если не выбирал — как в его Telegram."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        # Перед списанием звёзд на ответ есть 10 секунд, поэтому там обходимся без базы.
        quick = isinstance(event, Update) and event.pre_checkout_query is not None
        chosen = await crud.chosen_lang(data["session"], user.id) if user and not quick else None
        data["lang"] = chosen or detect_lang(user.language_code if user else None)
        return await handler(event, data)
