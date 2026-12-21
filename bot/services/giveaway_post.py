"""Рендер поста розыгрыша, публикация/редактирование и троттлинг счётчика участников."""
import asyncio
import html
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup, InputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant
from bot.i18n import t
from bot.keyboards.inline import participate_kb
from bot.services.antifraud import giveaway_code
from bot.utils.telegram import (
    CAPTION_MAX_LEN,
    TEXT_MAX_LEN,
    is_not_modified,
    user_mention,
    visible_len,
)
from bot.utils.time import fmt_dt

logger = logging.getLogger(__name__)


@dataclass(slots=True, frozen=True)
class ChannelRef:
    chat_id: int
    title: str
    url: str | None

    @property
    def html(self) -> str:
        title = html.escape(self.title)
        return f'<a href="{html.escape(self.url)}">{title}</a>' if self.url else title


# Кэш invite-ссылок приватных каналов, чтобы не дёргать getChat на каждый рендер.
_invite_cache: dict[int, str | None] = {}


async def _invite_link(bot: Bot, chat_id: int) -> str | None:
    if chat_id not in _invite_cache:
        try:
            chat = await bot.get_chat(chat_id)
            _invite_cache[chat_id] = chat.invite_link
        except TelegramAPIError as error:
            logger.warning("Cannot get invite link for %s: %s", chat_id, error)
            return None
    return _invite_cache[chat_id]


async def resolve_channel_refs(
    bot: Bot, session: AsyncSession, owner_tg_id: int, chat_ids: Sequence[int]
) -> list[ChannelRef]:
    channels = await crud.get_channels_by_chat_ids(session, owner_tg_id, chat_ids)
    refs: list[ChannelRef] = []
    for chat_id in chat_ids:
        channel = channels.get(chat_id)
        title = channel.title if channel else str(chat_id)
        if channel and channel.username:
            url: str | None = f"https://t.me/{channel.username}"
        else:
            url = await _invite_link(bot, chat_id)
        refs.append(ChannelRef(chat_id=chat_id, title=title, url=url))
    return refs


def post_limit(giveaway: Giveaway) -> int:
    return CAPTION_MAX_LEN if giveaway.photo_file_id else TEXT_MAX_LEN


def results_block(lang: str, winners: Sequence[Participant]) -> str:
    if not winners:
        return t(lang, "post.finished_no_winners")
    lines = [f"{i}. {user_mention(w.user_tg_id, w.username, lang)}" for i, w in enumerate(winners, start=1)]
    return t(lang, "post.finished_winners") + "\n".join(lines)


def render_post(
    giveaway: Giveaway,
    refs: Sequence[ChannelRef],
    bot_username: str,
    *,
    winners: Sequence[Participant] | None = None,
    results_override: str | None = None,
) -> str:
    """Собирает HTML поста. Блок итогов зависит от статуса розыгрыша."""
    lang = giveaway.lang or "ru"
    conditions = "\n".join(f"• {ref.html}" for ref in refs)
    parts = [
        giveaway.text,
        t(lang, "post.conditions", channels=conditions),
        t(lang, "post.summary", winners=giveaway.winners_count, end=fmt_dt(giveaway.end_at)),
    ]
    if giveaway.status == GiveawayStatus.FINISHED:
        parts.append(results_override or results_block(lang, winners or []))
    elif giveaway.status == GiveawayStatus.CANCELLED:
        parts.append(t(lang, "post.cancelled"))
    text = "\n\n".join(parts)
    if giveaway.with_signature:
        text += "\n\n" + t(lang, "post.signature", bot=bot_username)
    return text


async def join_link(bot: Bot, giveaway_id: int) -> str:
    """Ссылка, открывающая участие в Mini App.

    Если в BotFather включён Main App, приложение открывается сразу поверх канала. Если нет —
    ссылка ведёт в чат с ботом, и он присылает кнопку приложения (см. handlers/start.py).
    """
    me = await bot.me()
    param = "startapp" if me.has_main_web_app else "start"
    return f"https://t.me/{me.username}?{param}=j_{giveaway_code(giveaway_id)}"


async def join_markup(bot: Bot, giveaway: Giveaway, count: int) -> InlineKeyboardMarkup:
    """Кнопка «Участвовать (N)»: в Mini App, если у бота есть публичный адрес, иначе — прямо в канале."""
    url = await join_link(bot, giveaway.id) if settings.public_url else None
    return participate_kb(giveaway.lang or "ru", giveaway.id, count, url)


async def publish_post(bot: Bot, giveaway: Giveaway, text: str, photo: str | InputFile | None = None) -> Message:
    markup = await join_markup(bot, giveaway, 0)
    photo = photo or giveaway.photo_file_id
    if photo:
        return await bot.send_photo(chat_id=giveaway.channel_id, photo=photo, caption=text, reply_markup=markup)
    return await bot.send_message(chat_id=giveaway.channel_id, text=text, reply_markup=markup)


async def edit_post(
    bot: Bot, giveaway: Giveaway, text: str, reply_markup: InlineKeyboardMarkup | None = None
) -> bool:
    """Редактирует пост розыгрыша. False — если пост удалён или у бота нет прав."""
    if giveaway.message_id is None:
        return False
    for _ in range(3):
        try:
            if giveaway.photo_file_id:
                await bot.edit_message_caption(
                    chat_id=giveaway.channel_id,
                    message_id=giveaway.message_id,
                    caption=text,
                    reply_markup=reply_markup,
                )
            else:
                await bot.edit_message_text(
                    text=text,
                    chat_id=giveaway.channel_id,
                    message_id=giveaway.message_id,
                    reply_markup=reply_markup,
                )
            return True
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except TelegramBadRequest as error:
            if is_not_modified(error):
                return True
            logger.warning("Cannot edit giveaway #%s post: %s", giveaway.id, error.message)
            return False
        except TelegramAPIError as error:
            logger.warning("Cannot edit giveaway #%s post: %s", giveaway.id, error)
            return False
    return False


async def show_results(
    bot: Bot, giveaway: Giveaway, refs: Sequence[ChannelRef], bot_username: str, winners: Sequence[Participant]
) -> bool:
    """Публикует итоги в посте (кнопка участия убирается).

    Если итоги не помещаются в лимит подписи/текста — в посте остаётся короткая
    пометка, а список победителей уходит отдельным сообщением-ответом.
    """
    full_text = render_post(giveaway, refs, bot_username, winners=winners)
    if visible_len(full_text) <= post_limit(giveaway):
        return await edit_post(bot, giveaway, full_text)

    short = render_post(
        giveaway, refs, bot_username,
        results_override=t(giveaway.lang or "ru", "post.results_below"),
    )
    edited = await edit_post(bot, giveaway, short)
    try:
        await bot.send_message(
            chat_id=giveaway.channel_id,
            text=results_block(giveaway.lang or "ru", winners),
            reply_to_message_id=giveaway.message_id,
        )
    except TelegramAPIError as error:
        logger.warning("Cannot send results message for giveaway #%s: %s", giveaway.id, error)
        return False
    return edited


class CounterUpdater:
    """Троттлинг обновления кнопки «Участвовать (N)».

    Telegram ограничивает частоту редактирования сообщений, поэтому клики
    «склеиваются»: на каждый розыгрыш живёт не больше одной отложенной задачи,
    которая выжидает `min_interval` с прошлого обновления и подставляет
    актуальное число участников из БД. Все клики за это окно дают одно edit.
    При TelegramRetryAfter задача ждёт указанное время и повторяет попытку.
    """

    def __init__(self, min_interval: float) -> None:
        self.min_interval = min_interval
        self._last_update: dict[int, float] = {}
        self._pending: dict[int, asyncio.Task[None]] = {}

    def request(self, bot: Bot, giveaway_id: int) -> None:
        if giveaway_id in self._pending:
            return  # уже запланировано — задача прочитает свежий счётчик
        self._pending[giveaway_id] = asyncio.create_task(self._run(bot, giveaway_id))

    async def _run(self, bot: Bot, giveaway_id: int) -> None:
        loop = asyncio.get_running_loop()
        try:
            delay = self._last_update.get(giveaway_id, 0.0) + self.min_interval - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            # Снимаем отметку ДО чтения счётчика: клики после этой точки запланируют новое обновление.
            self._pending.pop(giveaway_id, None)

            for _ in range(3):
                self._last_update[giveaway_id] = loop.time()
                async with session_maker() as session:
                    giveaway = await crud.get_giveaway(session, giveaway_id)
                    if giveaway is None or giveaway.status != GiveawayStatus.ACTIVE or giveaway.message_id is None:
                        return
                    count = await crud.count_participants(session, giveaway_id)
                try:
                    await bot.edit_message_reply_markup(
                        chat_id=giveaway.channel_id,
                        message_id=giveaway.message_id,
                        reply_markup=await join_markup(bot, giveaway, count),
                    )
                    return
                except TelegramRetryAfter as error:
                    logger.info("Counter update for #%s throttled for %ss", giveaway_id, error.retry_after)
                    await asyncio.sleep(error.retry_after)
                except TelegramBadRequest as error:
                    if not is_not_modified(error):
                        logger.warning("Cannot update counter of #%s: %s", giveaway_id, error.message)
                    return
                except TelegramAPIError as error:
                    logger.warning("Cannot update counter of #%s: %s", giveaway_id, error)
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Unexpected error while updating counter of #%s", giveaway_id)
        finally:
            task = self._pending.get(giveaway_id)
            if task is asyncio.current_task():
                self._pending.pop(giveaway_id, None)

    async def close(self) -> None:
        tasks = list(self._pending.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._pending.clear()


counter_updater = CounterUpdater(settings.counter_update_interval)
