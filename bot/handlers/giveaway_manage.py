"""Управление своими розыгрышами: список, детали, досрочное завершение, отмена, переигровка."""
import html
import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.models import Giveaway, GiveawayStatus
from bot.keyboards.callbacks import ManageCb, MenuCb
from bot.keyboards.inline import (
    confirm_action_kb,
    giveaway_manage_kb,
    giveaways_list_kb,
    reroll_kb,
)
from bot.services import scheduler as gw_scheduler
from bot.utils.telegram import edit_or_send, post_link, user_mention
from bot.utils.time import fmt_dt

logger = logging.getLogger(__name__)

router = Router(name="giveaway_manage")
router.message.filter(F.chat.type == ChatType.PRIVATE)

STATUS_TITLES = {
    GiveawayStatus.ACTIVE: "🟢 активен",
    GiveawayStatus.FINISHED: "🏁 завершён",
    GiveawayStatus.CANCELLED: "❌ отменён",
}


async def _list_view(session: AsyncSession, owner_tg_id: int) -> tuple[str, InlineKeyboardMarkup]:
    giveaways = await crud.list_owner_giveaways(session, owner_tg_id)
    text = "🎁 <b>Ваши розыгрыши</b> (последние 10):" if giveaways else "У вас пока нет розыгрышей. Создайте первый: /new"
    return text, giveaways_list_kb(giveaways)


async def _details_view(session: AsyncSession, giveaway: Giveaway) -> tuple[str, InlineKeyboardMarkup]:
    participants = await crud.count_participants(session, giveaway.id)
    winners = await crud.list_winners(session, giveaway.id)
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)

    lines = [
        f"🎁 <b>Розыгрыш #{giveaway.id}</b>",
        f"Статус: {STATUS_TITLES[GiveawayStatus(giveaway.status)]}",
        f"Канал: {html.escape(channel.title) if channel else giveaway.channel_id}",
        f"Участников: <b>{participants}</b>",
        f"Победителей: <b>{giveaway.winners_count}</b>",
        f"Итоги: <b>{fmt_dt(giveaway.end_at)}</b>",
    ]
    if giveaway.message_id:
        link = post_link(giveaway.channel_id, giveaway.message_id, channel.username if channel else None)
        lines.append(f'<a href="{link}">Открыть пост</a>')
    if giveaway.status == GiveawayStatus.FINISHED:
        winners_text = "\n".join(
            f"{i}. {user_mention(w.user_tg_id, w.username)}" for i, w in enumerate(winners, 1)
        ) or "— нет"
        lines.append(f"\n🏆 Победители:\n{winners_text}")
    return "\n".join(lines), giveaway_manage_kb(giveaway, has_winners=bool(winners))


async def _own_giveaway(session: AsyncSession, callback: CallbackQuery, giveaway_id: int) -> Giveaway | None:
    giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None or giveaway.owner_tg_id != callback.from_user.id:
        await callback.answer("Розыгрыш не найден.", show_alert=True)
        return None
    return giveaway


@router.message(Command("my"))
async def cmd_my(message: Message, session: AsyncSession) -> None:
    if message.from_user:
        text, kb = await _list_view(session, message.from_user.id)
        await message.answer(text, reply_markup=kb)


@router.callback_query(MenuCb.filter(F.action == "my"))
@router.callback_query(ManageCb.filter(F.action == "list"))
async def cb_list(callback: CallbackQuery, session: AsyncSession) -> None:
    text, kb = await _list_view(session, callback.from_user.id)
    await edit_or_send(callback, text, kb)
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "view"))
async def cb_view(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    text, kb = await _details_view(session, giveaway)
    await edit_or_send(callback, text, kb)
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action.in_({"finish_ask", "cancel_ask"})))
async def cb_confirm(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    if callback_data.action == "finish_ask":
        question, action = "Завершить розыгрыш сейчас и выбрать победителей?", "finish"
    else:
        question, action = "Отменить розыгрыш без выбора победителей?", "cancel"
    await edit_or_send(callback, f"Розыгрыш #{giveaway.id}\n\n{question}", confirm_action_kb(giveaway.id, action))
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "finish"))
async def cb_finish(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    await callback.answer("Подводим итоги…")
    result = await gw_scheduler.finish_now(bot, giveaway.id)
    if result is None and isinstance(callback.message, Message):
        await callback.message.answer("Розыгрыш уже завершён или отменён.")
    giveaway = await crud.get_giveaway(session, giveaway.id)
    if giveaway:
        text, kb = await _details_view(session, giveaway)
        await edit_or_send(callback, text, kb)


@router.callback_query(ManageCb.filter(F.action == "cancel"))
async def cb_cancel(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    cancelled = await gw_scheduler.cancel_giveaway(bot, giveaway.id)
    await callback.answer("Розыгрыш отменён" if cancelled else "Розыгрыш уже не активен", show_alert=not cancelled)
    giveaway = await crud.get_giveaway(session, giveaway.id)
    if giveaway:
        text, kb = await _details_view(session, giveaway)
        await edit_or_send(callback, text, kb)


@router.callback_query(ManageCb.filter(F.action == "reroll_menu"))
async def cb_reroll_menu(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    winners = await crud.list_winners(session, giveaway.id)
    await edit_or_send(
        callback,
        "🔄 Кого заменить? Новый победитель будет выбран случайно среди остальных "
        "участников (с повторной проверкой подписки). Заменённый победитель выбывает из розыгрыша.",
        reroll_kb(giveaway.id, winners),
    )
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "reroll"))
async def cb_reroll(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id)
    if giveaway is None:
        return
    try:
        new_winner = await gw_scheduler.reroll_winner(bot, giveaway.id, callback_data.user_id)
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return
    if new_winner is None:
        await callback.answer("Нет подходящих участников для замены.", show_alert=True)
        return
    await callback.answer("Победитель переигран!")
    if isinstance(callback.message, Message):
        await callback.message.answer(
            f"🔄 Новый победитель: {user_mention(new_winner.user_tg_id, new_winner.username)}. Пост обновлён."
        )
    text, kb = await _details_view(session, giveaway)
    await edit_or_send(callback, text, kb)
