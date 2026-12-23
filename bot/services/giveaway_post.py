"""Рендер поста розыгрыша, публикация/редактирование и троттлинг счётчика участников."""
import asyncio
import html
import logging
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardMarkup,
    InputFile,
    InputMediaPhoto,
    Message,
    ReplyParameters,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database import partners as team_db
from bot.database.engine import session_maker
from bot.database.models import (
    Channel,
    Giveaway,
    GiveawayStatus,
    Mode,
    Participant,
    Partner,
)
from bot.i18n import t
from bot.keyboards.inline import participate_kb, results_kb
from bot.services import card, play
from bot.services.antifraud import giveaway_code
from bot.utils.telegram import (
    CAPTION_MAX_LEN,
    TEXT_MAX_LEN,
    is_not_modified,
    post_link,
    user_mention,
    visible_len,
)
from bot.utils.time import tg_time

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
    channels: dict[int, Channel | Partner] = {**await crud.get_channels_by_chat_ids(session, owner_tg_id, chat_ids)}
    if missing := [chat_id for chat_id in chat_ids if chat_id not in channels]:  # каналы партнёров принадлежат другим людям
        channels.update(await team_db.partner_channels(session, owner_tg_id, missing))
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


# ---------------------------------------------------------------- призы

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def prize_for(giveaway: Giveaway, place: int) -> str | None:
    """Приз за место. Если мест больше, чем призов, всем остальным достаётся последний."""
    prizes = giveaway.prizes
    return prizes[min(place, len(prizes)) - 1] if prizes else None


def prizes_text(giveaway: Giveaway) -> str:
    """«🥇 Худи», «🥈 Стикеры», «3–10. Открытка»."""
    prizes, count = giveaway.prizes or [], giveaway.winners_count
    lines = []
    for place, prize in enumerate(prizes, start=1):
        rest = place == len(prizes) < count
        mark = f"{place}–{count}." if rest else MEDALS.get(place, f"{place}.")
        lines.append(f"{mark} {html.escape(prize)}")
    return "\n".join(lines)


def results_text(giveaway: Giveaway, winners: Sequence[Participant], participants: int) -> str:
    """Сообщение с итогами — ответ на пост розыгрыша."""
    lang = giveaway.lang or "ru"
    if not winners:
        return t(lang, "results.nobody")
    lines = []
    for number, winner in enumerate(winners, start=1):
        place = winner.place or number
        line = user_mention(winner.user_tg_id, winner.username, lang)
        if giveaway.prizes and giveaway.winners_count > 1:
            line = f"{MEDALS.get(place, f'{place}.')} {line}"
        elif len(winners) > 1:
            line = f"{number}. {line}"
        if prize := prize_for(giveaway, place):
            line += f" — {html.escape(prize)}"
        line += " ✅" if winner.claimed_at else ""
        if number <= 10 and (note := play.result_note(giveaway, winner, lang)):
            line += f"\n<i>{note}</i>"
        lines.append(line)
    if giveaway.mode == Mode.NUMBER and giveaway.task:
        lines.append("\n" + t(lang, "results.answer", answer=play.grouped(giveaway.task["answer"])))
    text = t(lang, "results.one" if len(winners) == 1 else "results.many", winners="\n".join(lines), participants=participants)
    if giveaway.claim_hours:
        waiting = [w for w in winners if not w.claimed_at]
        until = {w.claim_until for w in waiting}
        if not waiting:
            text += "\n\n" + t(lang, "results.all_claimed")
        elif len(until) == 1 and (moment := until.pop()):
            text += "\n\n" + t(lang, "results.claim", until=tg_time(moment, giveaway.tz, lang))
        else:
            text += "\n\n" + t(lang, "results.claim_some")
    return text


# ---------------------------------------------------------------- пост


def render_post(
    giveaway: Giveaway,
    refs: Sequence[ChannelRef],
    bot_username: str,
    *,
    results: str | None = None,
) -> str:
    """Собирает HTML поста. Блок итогов зависит от статуса розыгрыша."""
    lang = giveaway.lang or "ru"
    parts = [
        giveaway.text,
        t(lang, "post.conditions", channels="\n".join(f"• {ref.html}" for ref in refs)),
    ]
    going = giveaway.status in (GiveawayStatus.ACTIVE, GiveawayStatus.SCHEDULED, GiveawayStatus.GATHERING)
    if giveaway.mode != Mode.RANDOM:
        parts.append(play.task_text(giveaway, lang))
    if going and giveaway.quiz:
        parts.append(play.quiz_text(giveaway, lang))
    if going and giveaway.secret_word:
        parts.append(t(lang, "post.word", hint=html.escape(giveaway.word_hint or t(lang, "post.word_hint"))))
    if going and giveaway.friends:
        parts.append(t(lang, "post.friends"))
    if going and giveaway.instant:
        parts.append(t(lang, "post.instant", count=len(giveaway.instant["codes"])))
    summary = [
        t(lang, "post.prizes", prizes=prizes_text(giveaway)) if giveaway.prizes
        else t(lang, "post.winners", winners=giveaway.winners_count),
        t(lang, "post.end", end=tg_time(giveaway.end_at, giveaway.tz, lang)),
    ]
    if going and giveaway.claim_hours:
        summary.append(t(lang, "post.claim", time=t(lang, f"claim.{giveaway.claim_hours}")))
    if going and giveaway.live:
        summary.append(t(lang, "post.live"))
    parts.append("\n".join(summary))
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


async def app_link(bot: Bot, param: str) -> str:
    """Ссылка t.me на экран приложения: с Main App он открывается сразу, без него — кнопкой в чате с ботом."""
    me = await bot.me()
    return f"https://t.me/{me.username}?{'startapp' if me.has_main_web_app else 'start'}={param}"


async def live_link(bot: Bot, giveaway_id: int) -> str:
    return await app_link(bot, f"l_{giveaway_code(giveaway_id)}")


async def join_link(bot: Bot, giveaway_id: int, ref: str | None = None, source: int | None = None) -> str:
    """Ссылка, открывающая участие в Mini App.

    Если в BotFather включён Main App, приложение открывается сразу поверх канала. Если нет —
    ссылка ведёт в чат с ботом, и он присылает кнопку приложения (см. handlers/start.py).
    """
    invite = f"-r{ref}" if ref else ""  # билет пригласившего: за друга он получит ещё один
    origin = f"-s{source}" if source else ""  # из поста какого партнёра пришёл человек
    return await app_link(bot, f"j_{giveaway_code(giveaway_id)}{invite}{origin}")


async def join_markup(bot: Bot, giveaway: Giveaway, count: int, source: int | None = None) -> InlineKeyboardMarkup:
    """Кнопка «Участвовать (N)»: в Mini App, если у бота есть публичный адрес, иначе — прямо в канале."""
    url = await join_link(bot, giveaway.id, source=source) if settings.public_url else None
    return participate_kb(
        giveaway.lang or "ru", giveaway.id, count, url, text=giveaway.button_text, style=giveaway.button_style)


# ---------------------------------------------------------------- отправка и правка


def plain_time(text: str) -> str:
    """Убирает разметку времени, оставляя само время."""
    return re.sub(r"</?tg-time[^>]*>", "", text)


async def _safely[T](text: str, send: Callable[[str], Awaitable[T]]) -> T:
    """Отправляет текст, а если Telegram не понял разметку времени — ещё раз, уже без неё."""
    try:
        return await send(text)
    except TelegramBadRequest as error:
        if "<tg-time" not in text or "parse" not in error.message.lower():
            raise
        logger.warning("Telegram did not accept tg-time: %s", error.message)
        return await send(plain_time(text))


async def send_rich(
    bot: Bot, chat_id: int, text: str, *, photo: str | InputFile | None = None,
    markup: InlineKeyboardMarkup | None = None, reply_to: int | None = None,
) -> Message:
    """Пост или итоги: текст либо фото с подписью, если нужно — ответом на сообщение reply_to."""
    # Пост могли удалить — итоги всё равно публикуем, просто без ответа.
    reply = ReplyParameters(message_id=reply_to, allow_sending_without_reply=True) if reply_to else None

    async def send(body: str) -> Message:
        if photo:
            return await bot.send_photo(chat_id, photo, caption=body, reply_markup=markup, reply_parameters=reply)
        return await bot.send_message(chat_id, body, reply_markup=markup, reply_parameters=reply)

    return await _safely(text, send)


async def publish_post(bot: Bot, giveaway: Giveaway, text: str, photo: str | InputFile | None = None) -> Message:
    return await send_rich(
        bot, giveaway.channel_id, text, photo=photo or giveaway.photo_file_id, markup=await join_markup(bot, giveaway, 0))


async def _edit_at(
    bot: Bot, chat_id: int, message_id: int, text: str, *, photo: bool, markup: InlineKeyboardMarkup | None
) -> bool:
    """Правит одно сообщение. False — если его удалили или у бота нет прав."""
    target: dict[str, Any] = {"chat_id": chat_id, "message_id": message_id, "reply_markup": markup}

    async def edit(body: str) -> object:
        if photo:
            return await bot.edit_message_caption(caption=body, **target)
        return await bot.edit_message_text(text=body, **target)

    for _ in range(3):
        try:
            await _safely(text, edit)
            return True
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except TelegramBadRequest as error:
            if is_not_modified(error):
                return True
            logger.warning("Cannot edit a post in %s: %s", chat_id, error.message)
            return False
        except TelegramAPIError as error:
            logger.warning("Cannot edit a post in %s: %s", chat_id, error)
            return False
    return False


async def edit_post(bot: Bot, giveaway: Giveaway, text: str, count: int | None = None) -> bool:
    """Редактирует пост розыгрыша во всех каналах. count — сколько участников показать на кнопке (None — без кнопки).

    False — если пост в основном канале удалён или у бота нет прав."""
    if giveaway.message_id is None:
        return False
    photo = bool(giveaway.photo_file_id)
    markup = await join_markup(bot, giveaway, count) if count is not None else None
    done = await _edit_at(bot, giveaway.channel_id, giveaway.message_id, text, photo=photo, markup=markup)
    async with session_maker() as session:
        partners = await team_db.with_posts(session, giveaway.id)
    for partner in partners:
        assert partner.message_id is not None
        markup = await join_markup(bot, giveaway, count, partner.id) if count is not None else None
        await _edit_at(bot, partner.channel_id, partner.message_id, text, photo=photo, markup=markup)
    return done


async def _reply_at(
    bot: Bot, chat_id: int, reply_to: int, text: str, markup: InlineKeyboardMarkup | None, photo: str | InputFile | None
) -> Message | None:
    """Новое сообщение ответом на пост. None — если Telegram не дал отправить."""
    for _ in range(3):
        try:
            return await send_rich(bot, chat_id, text, photo=photo, markup=markup, reply_to=reply_to)
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except (TelegramNetworkError, TelegramServerError):
            raise  # Telegram временно недоступен: это не отказ, шаг повторят позже
        except TelegramAPIError as error:
            logger.warning("Cannot post to %s: %s", chat_id, error)
            return None
    return None


async def reply_in_channel(
    bot: Bot, giveaway: Giveaway, text: str, markup: InlineKeyboardMarkup | None = None,
    photo: InputFile | None = None,
) -> int | None:
    """Новое сообщение в основном канале ответом на пост розыгрыша. None — если Telegram не дал отправить."""
    assert giveaway.message_id is not None
    message = await _reply_at(bot, giveaway.channel_id, giveaway.message_id, text, markup, photo)
    return message.message_id if message else None


async def reply_everywhere(
    bot: Bot, giveaway: Giveaway, text: str, markup: Callable[[int | None], Awaitable[InlineKeyboardMarkup | None]]
) -> None:
    """То же сообщение во всех каналах. markup получает номер партнёра: у каждого канала своя ссылка."""
    await reply_in_channel(bot, giveaway, text, await markup(None))
    async with session_maker() as session:
        partners = await team_db.with_posts(session, giveaway.id)
    for partner in partners:
        assert partner.message_id is not None
        try:
            await _reply_at(bot, partner.channel_id, partner.message_id, text, await markup(partner.id), None)
        except TelegramAPIError as error:  # у основного канала уже вышло: из-за партнёра не повторяем
            logger.warning("A partner of giveaway #%s missed a message: %s", giveaway.id, error)


# ---------------------------------------------------------------- итоги


@dataclass(slots=True, frozen=True)
class Results:
    """Что вышло с итогами: обновлён ли пост, id сообщения с итогами и картинкой ли оно."""

    post_updated: bool
    message_id: int | None
    photo: bool = False


async def _results_markup(bot: Bot, giveaway: Giveaway) -> InlineKeyboardMarkup | None:
    if not settings.public_url:
        return None
    return results_kb(giveaway.lang or "ru", await join_link(bot, giveaway.id), verify_link(giveaway.id),
                      claim=bool(giveaway.claim_hours or giveaway.codes))


async def _picture(
    bot: Bot, giveaway: Giveaway, channel_title: str, winners: Sequence[Participant], participants: int, text: str
) -> InputFile | None:
    """Картинка к итогам, если она нужна и подпись под ней поместится (с запасом на отметки «забрал»)."""
    if not giveaway.card or not winners or visible_len(text) > CAPTION_MAX_LEN - 80 - 2 * len(winners):
        return None
    data = await card.results_card(giveaway, channel_title, winners, participants, (await bot.me()).username or "")
    return BufferedInputFile(data, "results.jpg") if data else None


async def publish_results(
    bot: Bot, giveaway: Giveaway, refs: Sequence[ChannelRef], channel: Channel | None,
    winners: Sequence[Participant], participants: int,
) -> Results:
    """Итоги новым сообщением в ответ на пост, а сам пост помечается завершённым со ссылкой на них.

    Если отправить сообщение не вышло, победители вписываются прямо в пост, чтобы итоги не пропали.
    """
    lang = giveaway.lang or "ru"
    bot_username = (await bot.me()).username or ""
    text = results_text(giveaway, winners, participants)
    markup = await _results_markup(bot, giveaway)
    photo = await _picture(bot, giveaway, channel.title if channel else "", winners, participants, text)
    results_id = await reply_in_channel(bot, giveaway, text, markup, photo) if photo else None
    with_photo = results_id is not None
    if results_id is None:  # без картинки или с ней не вышло: в некоторых группах фото запрещены
        results_id = await reply_in_channel(bot, giveaway, text, markup)
    if results_id:
        link = post_link(giveaway.channel_id, results_id, channel.username if channel else None)
        status = t(lang, "post.finished_link", link=link)
    else:
        status = text
    post = render_post(giveaway, refs, bot_username, results=status)
    if visible_len(post) > post_limit(giveaway):  # не помещается — оставляем короткую пометку
        post = render_post(giveaway, refs, bot_username)
    return Results(await edit_post(bot, giveaway, post), results_id, with_photo)


async def publish_partner_results(bot: Bot, giveaway_id: int) -> None:
    """Итоги в каналах партнёров. Кому уже отправили, отмечено в базе: после сбоя продолжим с остальных."""
    async with session_maker() as session:
        partners = [p for p in await team_db.with_posts(session, giveaway_id) if p.results_message_id is None]
        giveaway = await crud.get_giveaway(session, giveaway_id) if partners else None
        if giveaway is None:
            return
        winners = await crud.list_winners(session, giveaway_id)
        participants = await crud.count_participants(session, giveaway_id)
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    channel = channels.get(giveaway.channel_id)
    lang, username = giveaway.lang or "ru", (await bot.me()).username or ""
    text = results_text(giveaway, winners, participants)
    markup = await _results_markup(bot, giveaway)
    photo = await _picture(bot, giveaway, channel.title if channel else "", winners, participants, text)
    for partner in partners:
        assert partner.message_id is not None
        message = await _reply_at(bot, partner.channel_id, partner.message_id, text, markup, photo) if photo else None
        message = message or await _reply_at(bot, partner.channel_id, partner.message_id, text, markup, None)
        async with session_maker() as session:  # 0 — отправить нельзя, больше не пробуем
            await team_db.set_messages(session, partner.id, results_message_id=message.message_id if message else 0)
        status = t(lang, "post.finished_link", link=post_link(partner.channel_id, message.message_id, partner.username)) \
            if message else text
        post = render_post(giveaway, refs, username, results=status)
        if visible_len(post) > post_limit(giveaway):
            post = render_post(giveaway, refs, username)
        await _edit_at(bot, partner.channel_id, partner.message_id, post, photo=bool(giveaway.photo_file_id), markup=None)


async def edit_results(
    bot: Bot, giveaway: Giveaway, channel_title: str, winners: Sequence[Participant], participants: int, *, redraw: bool
) -> None:
    """Правит сообщение с итогами: приз забрали или победитель сменился (redraw — тогда нужна и новая картинка)."""
    text = results_text(giveaway, winners, participants)
    markup = await _results_markup(bot, giveaway)
    photo = await _picture(bot, giveaway, channel_title, winners, participants, text) if giveaway.results_photo and redraw else None

    async def update(chat_id: int, message_id: int | None) -> None:
        target: dict[str, Any] = {"chat_id": chat_id, "message_id": message_id, "reply_markup": markup}

        async def edit(body: str) -> object:
            if photo:
                return await bot.edit_message_media(InputMediaPhoto(media=photo, caption=body), **target)
            if giveaway.results_photo:
                return await bot.edit_message_caption(caption=body, **target)
            return await bot.edit_message_text(body, **target)

        await _safely(text, edit)

    async with session_maker() as session:
        partners = [p for p in await team_db.with_posts(session, giveaway.id) if p.results_message_id]
    for partner in partners:
        try:
            await update(partner.channel_id, partner.results_message_id)
        except TelegramAPIError as error:
            logger.info("Cannot edit the results of a partner: %s", error)
    await update(giveaway.channel_id, giveaway.results_message_id)


def reroll_text(giveaway: Giveaway, pairs: Sequence[tuple[Participant, Participant]], *, silent: bool) -> str:
    """Сообщение о замене: одной или нескольких сразу. silent — приз не забрали вовремя."""
    lang = giveaway.lang or "ru"
    names = [(user_mention(old.user_tg_id, old.username, lang), user_mention(new.user_tg_id, new.username, lang)) for old, new in pairs]
    if len(names) == 1:
        text = t(lang, "results.silent" if silent else "results.reroll", old=names[0][0], new=names[0][1])
    else:
        text = t(lang, "results.silent_many" if silent else "results.reroll_many",
                 list="\n".join(f"{old} → {new}" for old, new in names))
    until = next((new.claim_until for _, new in pairs if new.claim_until), None)
    return text + ("\n\n" + t(lang, "results.claim_new", until=tg_time(until, giveaway.tz, lang)) if until else "")


# ---------------------------------------------------------------- частые правки


class Throttled:
    """Троттлинг правок одного сообщения: кнопки «Участвовать (N)» или отметок «забрал» в итогах.

    Telegram ограничивает частоту редактирования, поэтому события «склеиваются»: на каждый розыгрыш живёт
    не больше одной отложенной задачи, которая выжидает `min_interval` с прошлого обновления и берёт
    актуальные данные из БД. Все события за это окно дают одно edit. При TelegramRetryAfter задача
    ждёт указанное время и повторяет попытку.
    """

    def __init__(self, min_interval: float, work: Callable[[Bot, int], Awaitable[None]]) -> None:
        self.min_interval = min_interval
        self._work = work
        self._last_update: dict[int, float] = {}
        self._pending: dict[int, asyncio.Task[None]] = {}  # ещё не прочитали базу
        self.tasks: set[asyncio.Task[None]] = set()  # все, включая те, что уже правят сообщение

    def request(self, bot: Bot, giveaway_id: int) -> None:
        if giveaway_id in self._pending:
            return  # уже запланировано — задача прочитает свежие данные
        task = self._pending[giveaway_id] = asyncio.create_task(self._run(bot, giveaway_id))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _run(self, bot: Bot, giveaway_id: int) -> None:
        loop = asyncio.get_running_loop()
        try:
            delay = self._last_update.get(giveaway_id, 0.0) + self.min_interval - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            # Снимаем отметку ДО чтения базы: события после этой точки запланируют новое обновление.
            self._pending.pop(giveaway_id, None)

            for _ in range(3):
                self._last_update[giveaway_id] = loop.time()
                try:
                    await self._work(bot, giveaway_id)
                    return
                except TelegramRetryAfter as error:
                    logger.info("Update of #%s throttled for %ss", giveaway_id, error.retry_after)
                    await asyncio.sleep(error.retry_after)
                except TelegramBadRequest as error:
                    if not is_not_modified(error):
                        logger.warning("Cannot update a message of #%s: %s", giveaway_id, error.message)
                    return
                except TelegramAPIError as error:
                    logger.warning("Cannot update a message of #%s: %s", giveaway_id, error)
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Unexpected error while updating a message of #%s", giveaway_id)
        finally:
            task = self._pending.get(giveaway_id)
            if task is asyncio.current_task():
                self._pending.pop(giveaway_id, None)

    async def close(self) -> None:
        tasks = list(self.tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._pending.clear()


async def _update_counter(bot: Bot, giveaway_id: int) -> None:
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.ACTIVE or giveaway.message_id is None:
            return
        count = await crud.count_participants(session, giveaway_id)
        partners = await team_db.with_posts(session, giveaway_id)
    for partner in partners:
        try:
            await bot.edit_message_reply_markup(
                chat_id=partner.channel_id, message_id=partner.message_id, reply_markup=await join_markup(bot, giveaway, count, partner.id))
        except TelegramRetryAfter:
            raise
        except TelegramAPIError as error:
            logger.info("Cannot update a partner's counter: %s", error)
    await bot.edit_message_reply_markup(
        chat_id=giveaway.channel_id, message_id=giveaway.message_id, reply_markup=await join_markup(bot, giveaway, count))


async def _update_results(bot: Bot, giveaway_id: int) -> None:
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.results_message_id is None:
            return
        winners = await crud.list_winners(session, giveaway_id)
        count = await crud.count_participants(session, giveaway_id)
    await edit_results(bot, giveaway, "", winners, count, redraw=False)


counter_updater = Throttled(settings.counter_update_interval, _update_counter)
results_updater = Throttled(settings.counter_update_interval, _update_results)
