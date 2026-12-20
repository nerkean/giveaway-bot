"""Проверка подписки пользователя на каналы через getChatMember."""
import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.types import ChatMemberRestricted

logger = logging.getLogger(__name__)

SUBSCRIBED_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


class SubStatus(Enum):
    SUBSCRIBED = "subscribed"
    NOT_SUBSCRIBED = "not_subscribed"
    UNKNOWN = "unknown"  # бот не смог проверить (нет прав / канал удалён / сбой API)


@dataclass(slots=True)
class SubscriptionCheck:
    missing: list[int] = field(default_factory=list)
    unknown: list[int] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.missing and not self.unknown


async def get_member_status(bot: Bot, chat_id: int, user_id: int, retries: int = 2) -> SubStatus:
    for _ in range(retries + 1):
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        except TelegramRetryAfter as error:
            logger.warning("Flood limit on getChatMember, sleeping %ss", error.retry_after)
            await asyncio.sleep(error.retry_after)
            continue
        except TelegramBadRequest as error:
            text = error.message.lower()
            if "user not found" in text or "participant_id_invalid" in text:
                return SubStatus.NOT_SUBSCRIBED
            logger.warning("Cannot check membership in %s: %s", chat_id, error.message)
            return SubStatus.UNKNOWN
        except TelegramAPIError as error:
            logger.warning("Cannot check membership in %s: %s", chat_id, error)
            return SubStatus.UNKNOWN

        if member.status in SUBSCRIBED_STATUSES:
            return SubStatus.SUBSCRIBED
        # Пользователь с ограничениями, но всё ещё состоящий в чате — считается подписанным.
        if isinstance(member, ChatMemberRestricted) and member.is_member:
            return SubStatus.SUBSCRIBED
        return SubStatus.NOT_SUBSCRIBED
    return SubStatus.UNKNOWN


async def check_subscriptions(bot: Bot, user_id: int, chat_ids: Sequence[int]) -> SubscriptionCheck:
    result = SubscriptionCheck()
    for chat_id in chat_ids:
        status = await get_member_status(bot, chat_id, user_id)
        if status is SubStatus.NOT_SUBSCRIBED:
            result.missing.append(chat_id)
        elif status is SubStatus.UNKNOWN:
            result.unknown.append(chat_id)
    return result
