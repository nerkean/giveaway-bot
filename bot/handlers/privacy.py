"""/privacy: какие данные хранит бот и как их удалить."""
import html

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.i18n import t
from bot.keyboards.callbacks import MenuCb
from bot.keyboards.inline import privacy_kb
from bot.services.billing import BillingError
from bot.services.giveaway_flow import erase_user
from bot.utils.telegram import edit_or_send

router = Router(name="privacy")
router.message.filter(F.chat.type == ChatType.PRIVATE)


def _about(lang: str) -> str:
    text = t(lang, "privacy.text")
    if settings.support_contact:
        text += t(lang, "privacy.contact", contact=html.escape(settings.support_contact))
    return text


@router.message(Command("privacy"))
async def cmd_privacy(message: Message, lang: str) -> None:
    await message.answer(_about(lang), reply_markup=privacy_kb(lang))


@router.callback_query(MenuCb.filter(F.action == "privacy"))
async def cb_privacy(callback: CallbackQuery, lang: str) -> None:
    await edit_or_send(callback, _about(lang), privacy_kb(lang))
    await callback.answer()


@router.callback_query(MenuCb.filter(F.action == "privacy_ask"))
async def cb_ask(callback: CallbackQuery, lang: str) -> None:
    await edit_or_send(callback, t(lang, "privacy.ask"), privacy_kb(lang, confirm=True))
    await callback.answer()


@router.callback_query(MenuCb.filter(F.action == "privacy_delete"))
async def cb_delete(callback: CallbackQuery, session: AsyncSession, state: FSMContext, bot: Bot, lang: str) -> None:
    try:
        if not await erase_user(bot, session, callback.from_user.id):
            await callback.answer(t(lang, "privacy.active"), show_alert=True)
            return
    except BillingError as error:
        await callback.answer(t(lang, str(error)), show_alert=True)
        return
    await state.clear()
    await edit_or_send(callback, t(lang, "privacy.done"))
    await callback.answer()
