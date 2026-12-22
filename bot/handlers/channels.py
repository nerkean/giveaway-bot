"""Подключение и удаление каналов/чатов пользователя."""
import asyncio
import html
import logging
import re

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    Chat,
    ChatMemberAdministrator,
    ChatMemberOwner,
    ChatMemberUpdated,
    InlineKeyboardMarkup,
    Message,
    MessageOriginChannel,
    MessageOriginChat,
    ReplyKeyboardRemove,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.i18n import detect_lang, t
from bot.keyboards.callbacks import ChannelCb, MenuCb
from bot.keyboards.inline import cancel_add_channel_kb, channels_kb, pick_chat_kb
from bot.utils import mascot
from bot.utils.telegram import edit_or_send

logger = logging.getLogger(__name__)

router = Router(name="channels")
router.message.filter(F.chat.type == ChatType.PRIVATE)

ALLOWED_CHAT_TYPES = {ChatType.CHANNEL, ChatType.SUPERGROUP, ChatType.GROUP}
_LINK_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,})/?$")


class AddChannel(StatesGroup):
    waiting_channel = State()


async def _channels_overview(
    session: AsyncSession, owner_tg_id: int, lang: str, bot: Bot
) -> tuple[str, InlineKeyboardMarkup]:
    channels = await crud.list_channels(session, owner_tg_id)
    if channels:
        lines = "\n".join(
            f"• {html.escape(c.title)}" + (f" (@{c.username})" if c.username else "") for c in channels
        )
        text = t(lang, "channels.list", channels=lines)
    else:
        text = t(lang, "channels.empty")
    return text, channels_kb(lang, channels, (await bot.me()).username or "")


@router.message(Command("channels"))
async def cmd_channels(message: Message, session: AsyncSession, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.clear()
    if message.from_user is None:
        return
    text, kb = await _channels_overview(session, message.from_user.id, lang, bot)
    await message.answer(text, reply_markup=kb)


@router.callback_query(MenuCb.filter(F.action == "channels"))
async def cb_channels(callback: CallbackQuery, session: AsyncSession, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.clear()
    text, kb = await _channels_overview(session, callback.from_user.id, lang, bot)
    await edit_or_send(callback, text, kb, "hero")
    await callback.answer()


async def start_adding(bot: Bot, user_id: int, state: FSMContext, lang: str) -> None:
    """Кнопки системного выбора канала. Пересланное сообщение, @username и ID тоже принимаются."""
    await state.set_state(AddChannel.waiting_channel)
    await bot.send_message(user_id, t(lang, "channels.pick"), reply_markup=pick_chat_kb(lang))


@router.callback_query(ChannelCb.filter(F.action == "add"))
async def cb_add_channel(callback: CallbackQuery, state: FSMContext, bot: Bot, lang: str) -> None:
    await edit_or_send(callback, t(lang, "channels.add_help"), cancel_add_channel_kb(lang), "check")
    await callback.answer()
    await start_adding(bot, callback.from_user.id, state, lang)


@router.callback_query(ChannelCb.filter(F.action == "cancel_add"))
async def cb_cancel_add(callback: CallbackQuery, session: AsyncSession, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.clear()
    await callback.answer()
    await bot.send_message(callback.from_user.id, t(lang, "start.cancelled"), reply_markup=ReplyKeyboardRemove())
    text, kb = await _channels_overview(session, callback.from_user.id, lang, bot)
    await edit_or_send(callback, text, kb, "hero")


@router.callback_query(ChannelCb.filter(F.action == "del"))
async def cb_delete_channel(
    callback: CallbackQuery, callback_data: ChannelCb, session: AsyncSession, bot: Bot, lang: str
) -> None:
    deleted = await crud.delete_channel(session, callback.from_user.id, callback_data.channel_id)
    text, kb = await _channels_overview(session, callback.from_user.id, lang, bot)
    await edit_or_send(callback, text, kb, "hero")
    await callback.answer(t(lang, "channels.deleted" if deleted else "channels.not_found"))


def _extract_chat_ref(message: Message) -> int | str | None:
    """Достаёт ссылку на чат из пересланного сообщения, @username, t.me-ссылки или ID."""
    origin = message.forward_origin
    if isinstance(origin, MessageOriginChannel):
        return origin.chat.id
    if isinstance(origin, MessageOriginChat):  # сообщение анонимного админа группы
        return origin.sender_chat.id
    if not message.text:
        return None
    text = message.text.strip()
    if match := _LINK_RE.match(text):
        return f"@{match.group(1)}"
    if text.startswith("@") and len(text) > 1:
        return text
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return None


async def _check_bot_rights(bot: Bot, chat: Chat) -> str | None:
    """None — права в порядке, иначе ключ текста ошибки."""
    me = await bot.me()
    try:
        member = await bot.get_chat_member(chat.id, me.id)
    except TelegramAPIError as error:
        logger.info("Cannot get bot rights in %s: %s", chat.id, error)
        return "channels.err_rights_unknown"
    if isinstance(member, ChatMemberOwner):
        return None
    if not isinstance(member, ChatMemberAdministrator):
        return "channels.err_not_admin"
    if chat.type == ChatType.CHANNEL and not member.can_post_messages:
        return "channels.err_no_post_right"
    return None


async def _check_user_is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramAPIError:
        return False
    return member.status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


async def _connect(bot: Bot, session: AsyncSession, user_id: int, chat_ref: int | str) -> tuple[str | None, str, bool]:
    """Проверяет и подключает канал. Возвращает (ключ ошибки или None, название, новый ли он)."""
    try:
        chat = await bot.get_chat(chat_ref)
    except TelegramAPIError as error:
        logger.info("get_chat(%s) failed: %s", chat_ref, error)
        return "channels.err_not_found", "", False
    if chat.type not in ALLOWED_CHAT_TYPES:
        return "channels.err_wrong_type", "", False
    if error_key := await _check_bot_rights(bot, chat):
        return error_key, "", False
    # Защита: подключить канал может только его администратор.
    if not await _check_user_is_admin(bot, chat.id, user_id):
        return "channels.err_user_not_admin", "", False
    title = chat.title or str(chat.id)
    _, created = await crud.upsert_channel(session, user_id, chat.id, title, chat.username)
    logger.info("User %s connected chat %s (%s)", user_id, chat.id, title)
    return None, title, created


async def _report_connected(
    message: Message, session: AsyncSession, state: FSMContext, bot: Bot, lang: str, key: str, title: str
) -> None:
    await state.clear()
    await message.answer(t(lang, key, title=html.escape(title)), reply_markup=ReplyKeyboardRemove())
    text, kb = await _channels_overview(session, message.chat.id, lang, bot)
    await message.answer(text, reply_markup=kb)


@router.message(F.chat_shared)
async def on_chat_shared(message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    """Канал выбран системной кнопкой. Права Telegram выдаёт в тот же момент, поэтому даём им дойти."""
    assert message.chat_shared is not None
    error_key: str | None = None
    for attempt in range(4):
        if attempt:
            await asyncio.sleep(1)
        error_key, title, _ = await _connect(bot, session, message.chat.id, message.chat_shared.chat_id)
        if error_key is None:
            await _report_connected(message, session, state, bot, lang, "channels.connected", title)
            return
    logger.warning("Shared chat %s was not connected: %s", message.chat_shared.chat_id, error_key)
    assert error_key is not None
    await message.answer("⚠️ " + t(lang, error_key).removeprefix("⚠️ "), reply_markup=pick_chat_kb(lang))


@router.message(AddChannel.waiting_channel)
async def on_channel_input(
    message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    chat_ref = _extract_chat_ref(message)
    if chat_ref is None:
        await message.answer(t(lang, "channels.err_unrecognized"), reply_markup=cancel_add_channel_kb(lang))
        return
    error_key, title, created = await _connect(bot, session, message.chat.id, chat_ref)
    if error_key:
        await message.answer("⚠️ " + t(lang, error_key).removeprefix("⚠️ "), reply_markup=cancel_add_channel_kb(lang))
        return
    key = "channels.connected" if created else "channels.updated"
    await _report_connected(message, session, state, bot, lang, key, title)


# ---------------------------------------------------------------- подключение в одно касание


@router.my_chat_member(F.chat.type.in_(ALLOWED_CHAT_TYPES))
async def on_bot_added(event: ChatMemberUpdated, session: AsyncSession, bot: Bot) -> None:
    """Бота сделали админом канала/группы (например, по ссылке «Подключить в одно касание»).

    Канал подключается тому, кто выдал права, — если у бота хватает прав и этот человек
    сам администратор. Об итоге бот пишет ему в личку.
    """
    logger.info("Bot status in chat %s is now %s", event.chat.id, event.new_chat_member.status)
    if not isinstance(event.new_chat_member, (ChatMemberAdministrator, ChatMemberOwner)):
        return
    user = event.from_user
    lang = detect_lang(user.language_code)
    chat = event.chat
    title = chat.title or str(chat.id)

    async def notify(mood: str, text: str) -> None:
        try:
            await mascot.send(bot, user.id, mood, text)
        except TelegramAPIError:
            pass  # человек ещё не писал боту — сообщить некуда

    if error_key := await _check_bot_rights(bot, chat):
        await notify("sad", "⚠️ " + t(lang, error_key))
        return
    if not await _check_user_is_admin(bot, chat.id, user.id):
        logger.warning("Chat %s is not connected: could not confirm that the user is its admin", chat.id)
        await notify("sad", t(lang, "channels.err_user_not_admin"))
        return
    _, created = await crud.upsert_channel(session, user.id, chat.id, title, chat.username)
    logger.info("Chat %s (%s) auto-connected for user %s", chat.id, title, user.id)
    await notify("win", t(lang, "channels.connected" if created else "channels.updated", title=html.escape(title)))
