"""/start, /help, /cancel и главное меню."""
from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.keyboards.callbacks import MenuCb
from bot.keyboards.inline import main_menu_kb
from bot.utils.telegram import edit_or_send

router = Router(name="start")
router.message.filter(F.chat.type == ChatType.PRIVATE)

WELCOME_TEXT = (
    "👋 <b>Бот для розыгрышей в Telegram-каналах</b>\n\n"
    "1. Подключите канал: добавьте бота в администраторы с правом публикации.\n"
    "2. Создайте розыгрыш: текст, каналы для подписки, число победителей и время итогов.\n"
    "3. Бот опубликует пост с кнопкой «Участвовать», проверит подписки и сам подведёт итоги.\n\n"
    "Команды: /new — новый розыгрыш, /my — мои розыгрыши, /channels — каналы, /cancel — отмена."
)


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return
    await crud.upsert_user(session, user.id, user.username, user.first_name)
    await message.answer(WELCOME_TEXT, reply_markup=main_menu_kb(_is_admin(user.id)))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    user_id = message.from_user.id if message.from_user else 0
    await message.answer(WELCOME_TEXT, reply_markup=main_menu_kb(_is_admin(user_id)))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else 0
    await message.answer("Действие отменено.", reply_markup=ReplyKeyboardRemove())
    await message.answer("Главное меню:", reply_markup=main_menu_kb(_is_admin(user_id)))


@router.callback_query(MenuCb.filter(F.action == "main"))
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await edit_or_send(callback, WELCOME_TEXT, main_menu_kb(_is_admin(callback.from_user.id)))
    await callback.answer()


# Подключается последним: отвечает на устаревшие/недоступные кнопки, чтобы не «крутились».
fallback_router = Router(name="fallback")


@fallback_router.callback_query()
async def cb_fallback(callback: CallbackQuery) -> None:
    await callback.answer("Кнопка устарела или недоступна.", show_alert=True)
