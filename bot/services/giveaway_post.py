"""Рендер поста розыгрыша, публикация/редактирование и троттлинг счётчика участников."""
import asyncio
import html
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import InlineKeyboardMarkup, InputFile, Message, ReplyParameters
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant
from bot.i18n import t
from bot.keyboards.inline import participate_kb, results_kb
from bot.services.antifraud import giveaway_code
from bot.utils.telegram import (
    CAPTION_MAX_LEN,
    TEXT_MAX_LEN,
    is_not_modified,
    post_link,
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


def results_text(lang: str, winners: Sequence[Participant], participants: int) -> str:
    """Сообщение с итогами — ответ на пост розыгрыша."""
    if not winners:
        return t(lang, "results.nobody")
    names = [user_mention(w.user_tg_id, w.username, lang) for w in winners]
    key = "results.one" if len(names) == 1 else "results.many"
    lines = names if len(names) == 1 else [f"{i}. {name}" for i, name in enumerate(names, start=1)]
    return t(lang, key, winners="\n".join(lines), participants=participants)


def render_post(
    giveaway: Giveaway,
    refs: Sequence[ChannelRef],
    bot_username: str,
    *,
    results: str | None = None,
) -> str:
    """Собирает HTML поста. Блок итогов зависит от статуса розыгрыша."""
    lang = giveaway.lang or "ru"
    conditions = "\n".join(f"• {ref.html}" for ref in refs)
    parts = [
        giveaway.text,
        t(lang, "post.conditions", channels=conditions),
        t(lang, "post.summary", winners=giveaway.winners_count, end=fmt_dt(giveaway.end_at)),
    ]
    if giveaway.friends and giveaway.status == GiveawayStatus.ACTIVE:
        parts.insert(2, t(lang, "post.friends"))
    if giveaway.status == GiveawayStatus.FINISHED:
        parts.append(results or t(lang, "post.finished"))
    elif giveaway.status == GiveawayStatus.CANCELLED:
        parts.append(t(lang, "post.cancelled"))
    text = "\n\n".join(parts)
    if giveaway.with_signature:
        text += "\n\n" + t(lang, "post.signature", bot=bot_username)
    return text


def verify_link(giveaway_id: int) -> str | None:
    """Открытая страница, где любой может пересчитать итоги."""
    if not settings.public_url:
        return None
    return f"{settings.public_url.rstrip('/')}/app/verify.html?g={giveaway_code(giveaway_id)}"


async def join_link(bot: Bot, giveaway_id: int, ref: str | None = None) -> str:
    """Ссылка, открывающая участие в Mini App.

    Если в BotFather включён Main App, приложение открывается сразу поверх канала. Если нет —
    ссылка ведёт в чат с ботом, и он присылает кнопку приложения (см. handlers/start.py).
    """
    me = await bot.me()
    param = "startapp" if me.has_main_web_app else "start"
    invite = f"-r{ref}" if ref else ""  # билет пригласившего: за друга он получит ещё один
    return f"https://t.me/{me.username}?{param}=j_{giveaway_code(giveaway_id)}{invite}"


async def join_markup(bot: Bot, giveaway: Giveaway, count: int) -> InlineKeyboardMarkup:
    """Кнопка «Участвовать (N)»: в Mini App, если у бота есть публичный адрес, иначе — прямо в канале."""
    url = await join_link(bot, giveaway.id) if settings.public_url else None
    return participate_kb(
        giveaway.lang or "ru", giveaway.id, count, url, text=giveaway.button_text, style=giveaway.button_style)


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


async def reply_in_channel(
    bot: Bot, giveaway: Giveaway, text: str, markup: InlineKeyboardMarkup | None = None
) -> int | None:
    """Новое сообщение ответом на пост розыгрыша. None — если Telegram не дал отправить."""
    assert giveaway.message_id is not None
    for _ in range(3):
        try:
            message = await bot.send_message(
                chat_id=giveaway.channel_id, text=text, reply_markup=markup,
                # Пост могли удалить — итоги всё равно публикуем, просто без ответа.
                reply_parameters=ReplyParameters(message_id=giveaway.message_id, allow_sending_without_reply=True),
            )
            return message.message_id
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except (TelegramNetworkError, TelegramServerError):
            raise  # Telegram временно недоступен: это не отказ, шаг повторят позже
        except TelegramAPIError as error:
            logger.warning("Cannot post to the channel of giveaway #%s: %s", giveaway.id, error)
            return None
    return None


async def _results_markup(bot: Bot, giveaway: Giveaway) -> InlineKeyboardMarkup | None:
    if not settings.public_url:
        return None
    return results_kb(giveaway.lang or "ru", await join_link(bot, giveaway.id), verify_link(giveaway.id))


async def publish_results(
    bot: Bot, giveaway: Giveaway, refs: Sequence[ChannelRef], channel_username: str | None,
    winners: Sequence[Participant], participants: int,
) -> tuple[bool, int | None]:
    """Итоги новым сообщением в ответ на пост, а сам пост помечается завершённым со ссылкой на них.

    Возвращает (обновлён ли пост, id сообщения с итогами). Если отправить сообщение не вышло,
    победители вписываются прямо в пост, чтобы итоги не пропали.
    """
    lang = giveaway.lang or "ru"
    bot_username = (await bot.me()).username or ""
    text = results_text(lang, winners, participants)
    results_id = await reply_in_channel(bot, giveaway, text, await _results_markup(bot, giveaway))
    if results_id:
        link = post_link(giveaway.channel_id, results_id, channel_username)
        status = t(lang, "post.finished_link", link=link)
    else:
        status = text
    post = render_post(giveaway, refs, bot_username, results=status)
    if visible_len(post) > post_limit(giveaway):  # не помещается — оставляем короткую пометку
        post = render_post(giveaway, refs, bot_username)
    return await edit_post(bot, giveaway, post), results_id


async def publish_reroll(
    bot: Bot, giveaway: Giveaway, old: Participant, new: Participant,
    winners: Sequence[Participant], participants: int,
) -> bool:
    """Замена победителя: правим сообщение с итогами и пишем о замене новым ответом на пост."""
    lang = giveaway.lang or "ru"
    try:
        await bot.edit_message_text(
            results_text(lang, winners, participants), chat_id=giveaway.channel_id,
            message_id=giveaway.results_message_id, reply_markup=await _results_markup(bot, giveaway),
        )
    except TelegramAPIError as error:
        logger.warning("Cannot edit results of giveaway #%s: %s", giveaway.id, error)
    text = t(
        lang, "results.reroll",
        old=user_mention(old.user_tg_id, old.username, lang), new=user_mention(new.user_tg_id, new.username, lang),
    )
    try:
        return await reply_in_channel(bot, giveaway, text) is not None
    except TelegramAPIError as error:
        logger.warning("Cannot announce the new winner of giveaway #%s: %s", giveaway.id, error)
        return False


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
