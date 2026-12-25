"""/start, /cancel, главное меню и ответ на то, чего бот не понял."""
from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.handlers.channels import start_adding
from bot.i18n import t
from bot.keyboards.callbacks import MenuCb
from bot.keyboards.inline import (
    afisha_kb,
    app_url,
    help_kb,
    join_app_kb,
    main_menu_kb,
    screen_kb,
)
from bot.services import invites, menu, presents
from bot.services.antifraud import (
    parse_giveaway_code,
    parse_partner_code,
    split_ref,
)
from bot.utils import mascot
from bot.utils.telegram import edit_or_send

router = Router(name="start")
router.message.filter(F.chat.type == ChatType.PRIVATE)


def _screen(param: str) -> str | None:
    """Ключ приветствия, если ссылка ведёт на экран приложения и её код настоящий."""
    kind, _, code = param.partition("_")
    if kind == "gift" and presents.parse(code):
        return "present.open"
    if kind == "l" and parse_giveaway_code(code) is not None:
        return "live.open"
    if kind == "c" and parse_partner_code(code) is not None:
        return "team.open"
    return None


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(CommandStart())
async def cmd_start(
    message: Message, command: CommandObject, session: AsyncSession, state: FSMContext, bot: Bot, lang: str
) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return
    person = await crud.upsert_user(session, user.id, user.username, user.first_name)
    await menu.fit(bot, session, person, lang, wrote=True)

    # Пришли по кнопке «Участвовать» из канала: t.me/бот?start=j_<код>
    if command.args and command.args.startswith("j_"):
        code = command.args.removeprefix("j_")
        url = app_url(f"?p=j_{code}")
        if url and parse_giveaway_code(split_ref(code).code) is not None:
            await mascot.send(bot, user.id, "wave", t(lang, "join.open_app"), join_app_kb(lang, url))
        else:
            await mascot.send(bot, user.id, "sad", t(lang, "join.unavailable"))
        return

    # Приглашение в организаторы: запоминаем, кто позвал, и показываем обычное приветствие
    if command.args and command.args.startswith("o_") and await invites.accept(session, user.id, command.args.removeprefix("o_")):
        await mascot.send(bot, user.id, "wave", t(lang, "invite.welcome", need=invites.MIN_PEOPLE), main_menu_kb(lang, _is_admin(user.id)))
        return

    # Прямой эфир, приглашение партнёра и приглашение организатора: открываются в приложении
    if command.args and (screen := _screen(command.args)) and (keyboard := screen_kb(lang, f"?p={command.args}", "kb.open_app")):
        await mascot.send(bot, user.id, "wave", t(lang, screen), keyboard)
        return

    # t.me/бот?start=afisha — ссылка на афишу, которой можно делиться
    if command.args == "afisha" and (url := app_url("?p=afisha")):
        await mascot.send(bot, user.id, "wave", t(lang, "afisha.open"), afisha_kb(lang, url))
        return

    # Из Mini App: t.me/бот?start=connect — подключить канал через чат
    if command.args == "connect":
        await start_adding(bot, user.id, state, lang)
        return

    await mascot.send(bot, user.id, "wave", t(lang, "start.welcome"), main_menu_kb(lang, _is_admin(user.id)))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else 0
    await message.answer(t(lang, "start.cancelled"), reply_markup=ReplyKeyboardRemove())
    await message.answer(t(lang, "start.main_menu"), reply_markup=main_menu_kb(lang, _is_admin(user_id)))


@router.callback_query(MenuCb.filter(F.action == "main"))
async def cb_main_menu(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await edit_or_send(callback, t(lang, "start.welcome"), main_menu_kb(lang, _is_admin(callback.from_user.id)), "wave")
    await callback.answer()


@router.callback_query(MenuCb.filter(F.action == "digest_off"))
async def cb_digest_off(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    await crud.set_digest(session, callback.from_user.id, on=False)
    await callback.answer(t(lang, "digest.off"), show_alert=True)


# Подключается последним: отвечает на устаревшие/недоступные кнопки, чтобы не «крутились».
fallback_router = Router(name="fallback")


@fallback_router.callback_query()
async def cb_fallback(callback: CallbackQuery, lang: str) -> None:
    await callback.answer(t(lang, "start.stale_button"), show_alert=True)


@fallback_router.message(F.chat.type == ChatType.PRIVATE, F.content_type.in_({"text", "photo", "video", "voice", "video_note", "sticker", "animation", "document", "audio"}))
async def on_anything_else(message: Message, state: FSMContext, lang: str) -> None:
    """Раньше бот на такое молчал, и казалось, что он сломан."""
    await message.answer(t(lang, "start.unclear_busy" if await state.get_state() else "start.unclear"), reply_markup=help_kb(lang))
