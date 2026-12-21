"""/start, /help, /cancel и главное меню."""
from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.i18n import t
from bot.keyboards.callbacks import MenuCb
from bot.keyboards.inline import app_url, join_app_kb, main_menu_kb
from bot.services.antifraud import parse_giveaway_code
from bot.utils.telegram import edit_or_send

router = Router(name="start")
router.message.filter(F.chat.type == ChatType.PRIVATE)


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(CommandStart())
async def cmd_start(
    message: Message, command: CommandObject, session: AsyncSession, state: FSMContext, lang: str
) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return
    await crud.upsert_user(session, user.id, user.username, user.first_name)

    # Пришли по кнопке «Участвовать» из канала: t.me/бот?start=j_<код>
    if command.args and command.args.startswith("j_"):
        code = command.args.removeprefix("j_")
        url = app_url(f"?p=j_{code}")
        if url and parse_giveaway_code(code) is not None:
            await message.answer(t(lang, "join.open_app"), reply_markup=join_app_kb(lang, url))
        else:
            await message.answer(t(lang, "join.unavailable"))
        return

    await message.answer(t(lang, "start.welcome"), reply_markup=main_menu_kb(lang, _is_admin(user.id)))


@router.message(Command("help"))
async def cmd_help(message: Message, lang: str) -> None:
    user_id = message.from_user.id if message.from_user else 0
    await message.answer(t(lang, "start.welcome"), reply_markup=main_menu_kb(lang, _is_admin(user_id)))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else 0
    await message.answer(t(lang, "start.cancelled"), reply_markup=ReplyKeyboardRemove())
    await message.answer(t(lang, "start.main_menu"), reply_markup=main_menu_kb(lang, _is_admin(user_id)))


@router.callback_query(MenuCb.filter(F.action == "main"))
async def cb_main_menu(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await edit_or_send(callback, t(lang, "start.welcome"), main_menu_kb(lang, _is_admin(callback.from_user.id)))
    await callback.answer()


# Подключается последним: отвечает на устаревшие/недоступные кнопки, чтобы не «крутились».
fallback_router = Router(name="fallback")


@fallback_router.callback_query()
async def cb_fallback(callback: CallbackQuery, lang: str) -> None:
    await callback.answer(t(lang, "start.stale_button"), show_alert=True)
