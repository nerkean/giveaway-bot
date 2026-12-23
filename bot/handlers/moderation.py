"""Кнопки под служебными сообщениями: афиша (администратору) и «Приз уже у тебя?» (победителю)."""
import html

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.i18n import t
from bot.keyboards.callbacks import GotCb, ReviewCb
from bot.services import afisha, prizes
from bot.utils.telegram import edit_or_send

router = Router(name="moderation")


@router.callback_query(ReviewCb.filter(), F.from_user.id.in_(settings.admin_ids))
async def cb_review(callback: CallbackQuery, callback_data: ReviewCb, bot: Bot, lang: str) -> None:
    giveaway = await afisha.decide(bot, callback_data.giveaway_id, approve=callback_data.ok)
    if giveaway is None:
        await callback.answer(t(lang, "afisha.too_late"), show_alert=True)
        return
    verdict = t(lang, "afisha.done_yes" if callback_data.ok else "afisha.done_no")
    await callback.answer(verdict)
    if isinstance(callback.message, Message) and callback.message.text:
        await callback.message.edit_text(f"{callback.message.html_text}\n\n<b>{html.escape(verdict)}</b>")


@router.callback_query(GotCb.filter())
async def cb_got(callback: CallbackQuery, callback_data: GotCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    giveaway = await crud.get_giveaway(session, callback_data.giveaway_id)
    person = await crud.get_participant(session, callback_data.giveaway_id, callback.from_user.id)
    if giveaway is None or person is None or not person.is_winner:
        await callback.answer(t(lang, "start.stale_button"), show_alert=True)
        return
    await prizes.answer_delivery(bot, giveaway, callback.from_user.id, callback.from_user.username, got=callback_data.ok)
    await edit_or_send(callback, t(lang, "delivery.yes" if callback_data.ok else "delivery.no"), None, "win" if callback_data.ok else "sad")
    await callback.answer()
