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
    InlineKeyboardMarkup,
    Message,
    MessageOriginChannel,
    MessageOriginChat,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.keyboards.callbacks import ChannelCb, MenuCb
from bot.keyboards.inline import cancel_add_channel_kb, channels_kb
from bot.utils.telegram import edit_or_send

logger = logging.getLogger(__name__)

router = Router(name="channels")
router.message.filter(F.chat.type == ChatType.PRIVATE)

ALLOWED_CHAT_TYPES = {ChatType.CHANNEL, ChatType.SUPERGROUP, ChatType.GROUP}
_LINK_RE = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,})/?$")

ADD_CHANNEL_TEXT = (
    "📢 <b>Подключение канала</b>\n\n"
    "1. Добавьте бота в администраторы канала с правом <b>публикации сообщений</b>.\n"
    "2. Перешлите сюда любое сообщение из канала — или отправьте его @username, "
    "ссылку t.me/… или числовой ID (например, <code>-1001234567890</code>).\n\n"
    "Для групп: отправьте @username или ID группы (бот должен быть админом)."
)


class AddChannel(StatesGroup):
    waiting_channel = State()


async def _channels_overview(session: AsyncSession, owner_tg_id: int) -> tuple[str, InlineKeyboardMarkup]:
    channels = await crud.list_channels(session, owner_tg_id)
    if channels:
        lines = "\n".join(
            f"• {html.escape(c.title)}" + (f" (@{c.username})" if c.username else "") for c in channels
        )
        text = f"📢 <b>Ваши каналы</b>\n\n{lines}\n\nНажмите на канал, чтобы отключить его."
    else:
        text = "У вас пока нет подключённых каналов."
    return text, channels_kb(channels)


@router.message(Command("channels"))
async def cmd_channels(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    if message.from_user is None:
        return
    text, kb = await _channels_overview(session, message.from_user.id)
    await message.answer(text, reply_markup=kb)


@router.callback_query(MenuCb.filter(F.action == "channels"))
async def cb_channels(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    text, kb = await _channels_overview(session, callback.from_user.id)
    await edit_or_send(callback, text, kb)
    await callback.answer()


@router.callback_query(ChannelCb.filter(F.action == "add"))
async def cb_add_channel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddChannel.waiting_channel)
    await edit_or_send(callback, ADD_CHANNEL_TEXT, cancel_add_channel_kb())
    await callback.answer()


@router.callback_query(ChannelCb.filter(F.action == "cancel_add"))
async def cb_cancel_add(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    text, kb = await _channels_overview(session, callback.from_user.id)
    await edit_or_send(callback, text, kb)
    await callback.answer("Отменено")


@router.callback_query(ChannelCb.filter(F.action == "del"))
async def cb_delete_channel(callback: CallbackQuery, callback_data: ChannelCb, session: AsyncSession) -> None:
    deleted = await crud.delete_channel(session, callback.from_user.id, callback_data.channel_id)
    text, kb = await _channels_overview(session, callback.from_user.id)
    await edit_or_send(callback, text, kb)
    await callback.answer("Канал отключён" if deleted else "Канал не найден")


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
    """None — права в порядке, иначе текст ошибки."""
    me = await bot.me()
    try:
        member = await bot.get_chat_member(chat.id, me.id)
    except TelegramAPIError as error:
        logger.info("Cannot get bot rights in %s: %s", chat.id, error)
        return "Не удалось проверить права бота. Убедитесь, что бот добавлен в администраторы."
    if isinstance(member, ChatMemberOwner):
        return None
    if not isinstance(member, ChatMemberAdministrator):
        return "Бот не является администратором. Выдайте ему права админа и попробуйте снова."
    if chat.type == ChatType.CHANNEL and not member.can_post_messages:
        return "У бота нет права «Публикация сообщений». Включите его в настройках администратора."
    return None


async def _check_user_is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramAPIError:
        return False
    return member.status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


@router.message(AddChannel.waiting_channel)
async def on_channel_input(message: Message, state: FSMContext, session: AsyncSession, bot: Bot) -> None:
    if message.from_user is None:
        return
    chat_ref = _extract_chat_ref(message)
    if chat_ref is None:
        await message.answer(
            "Не понял, какой это канал. Перешлите сообщение из канала или пришлите @username / ID.",
            reply_markup=cancel_add_channel_kb(),
        )
        return

    try:
        chat = await bot.get_chat(chat_ref)
    except TelegramAPIError as error:
        logger.info("get_chat(%s) failed: %s", chat_ref, error)
        await message.answer(
            "Канал не найден или бот в нём не состоит. Сначала добавьте бота в администраторы.",
            reply_markup=cancel_add_channel_kb(),
        )
        return

    if chat.type not in ALLOWED_CHAT_TYPES:
        await message.answer("Можно подключить только канал или группу.", reply_markup=cancel_add_channel_kb())
        return

    if error_text := await _check_bot_rights(bot, chat):
        await message.answer(f"⚠️ {error_text}", reply_markup=cancel_add_channel_kb())
        return

    # Защита: подключить канал может только его администратор.
    if not await _check_user_is_admin(bot, chat.id, message.from_user.id):
        await message.answer(
            "⚠️ Вы не администратор этого канала, подключить его нельзя.", reply_markup=cancel_add_channel_kb()
        )
        return

    title = chat.title or str(chat.id)
    _, created = await crud.upsert_channel(session, message.from_user.id, chat.id, title, chat.username)
    await state.clear()
    logger.info("User %s connected chat %s (%s)", message.from_user.id, chat.id, title)

    text, kb = await _channels_overview(session, message.from_user.id)
    status = "подключён" if created else "обновлён"
    await message.answer(f"✅ Канал «{html.escape(title)}» {status}.\n\n{text}", reply_markup=kb)
