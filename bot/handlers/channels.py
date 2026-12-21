"""Подключение и удаление каналов/чатов пользователя."""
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
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.i18n import detect_lang, t
from bot.keyboards.callbacks import ChannelCb, MenuCb
from bot.keyboards.inline import cancel_add_channel_kb, channels_kb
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


@router.callback_query(ChannelCb.filter(F.action == "add"))
async def cb_add_channel(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.set_state(AddChannel.waiting_channel)
    await edit_or_send(callback, t(lang, "channels.add_help"), cancel_add_channel_kb(lang), "check")
    await callback.answer()


@router.callback_query(ChannelCb.filter(F.action == "cancel_add"))
async def cb_cancel_add(callback: CallbackQuery, session: AsyncSession, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.clear()
    text, kb = await _channels_overview(session, callback.from_user.id, lang, bot)
    await edit_or_send(callback, text, kb, "hero")
    await callback.answer(t(lang, "common.cancelled"))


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


@router.message(AddChannel.waiting_channel)
async def on_channel_input(
    message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    if message.from_user is None:
        return
    chat_ref = _extract_chat_ref(message)
    if chat_ref is None:
        await message.answer(t(lang, "channels.err_unrecognized"), reply_markup=cancel_add_channel_kb(lang))
        return

    try:
        chat = await bot.get_chat(chat_ref)
    except TelegramAPIError as error:
        logger.info("get_chat(%s) failed: %s", chat_ref, error)
        await message.answer(t(lang, "channels.err_not_found"), reply_markup=cancel_add_channel_kb(lang))
        return

    if chat.type not in ALLOWED_CHAT_TYPES:
        await message.answer(t(lang, "channels.err_wrong_type"), reply_markup=cancel_add_channel_kb(lang))
        return

    if error_key := await _check_bot_rights(bot, chat):
        await message.answer("⚠️ " + t(lang, error_key), reply_markup=cancel_add_channel_kb(lang))
        return

    # Защита: подключить канал может только его администратор.
    if not await _check_user_is_admin(bot, chat.id, message.from_user.id):
        await message.answer(t(lang, "channels.err_user_not_admin"), reply_markup=cancel_add_channel_kb(lang))
        return

    title = chat.title or str(chat.id)
    _, created = await crud.upsert_channel(session, message.from_user.id, chat.id, title, chat.username)
    await state.clear()
    logger.info("User %s connected chat %s (%s)", message.from_user.id, chat.id, title)

    text, kb = await _channels_overview(session, message.from_user.id, lang, bot)
    key = "channels.connected" if created else "channels.updated"
    await message.answer(t(lang, key, title=html.escape(title)) + "\n\n" + text, reply_markup=kb)


# ---------------------------------------------------------------- подключение в одно касание


@router.my_chat_member(F.chat.type.in_(ALLOWED_CHAT_TYPES))
async def on_bot_added(event: ChatMemberUpdated, session: AsyncSession, bot: Bot) -> None:
    """Бота сделали админом канала/группы (например, по ссылке «Подключить в одно касание»).

    Канал подключается тому, кто выдал права, — если у бота хватает прав и этот человек
    сам администратор. Об итоге бот пишет ему в личку.
    """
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
        return
    _, created = await crud.upsert_channel(session, user.id, chat.id, title, chat.username)
    logger.info("Chat %s (%s) auto-connected for user %s", chat.id, title, user.id)
    await notify("win", t(lang, "channels.connected" if created else "channels.updated", title=html.escape(title)))
