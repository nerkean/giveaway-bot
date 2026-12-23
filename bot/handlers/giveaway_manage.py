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
from bot.i18n import t
from bot.keyboards.callbacks import ManageCb, MenuCb
from bot.keyboards.inline import (
    confirm_action_kb,
    giveaway_manage_kb,
    giveaways_list_kb,
    reroll_kb,
)
from bot.services import planner
from bot.services import scheduler as gw_scheduler
from bot.utils.telegram import edit_or_send, post_link, user_mention
from bot.utils.time import fmt_dt

logger = logging.getLogger(__name__)

router = Router(name="giveaway_manage")
router.message.filter(F.chat.type == ChatType.PRIVATE)

MOODS = {
    GiveawayStatus.SCHEDULED: "check",
    GiveawayStatus.GATHERING: "wave",
    GiveawayStatus.ACTIVE: "hero",
    GiveawayStatus.FINISHED: "win",
    GiveawayStatus.CANCELLED: "sad",
}
STATUS_KEYS = {
    GiveawayStatus.SCHEDULED: "manage.status_scheduled",
    GiveawayStatus.GATHERING: "manage.status_gathering",
    GiveawayStatus.ACTIVE: "manage.status_active",
    GiveawayStatus.FINISHED: "manage.status_finished",
    GiveawayStatus.CANCELLED: "manage.status_cancelled",
}


async def _list_view(session: AsyncSession, owner_tg_id: int, lang: str) -> tuple[str, InlineKeyboardMarkup]:
    giveaways = await crud.list_owner_giveaways(session, owner_tg_id)
    text = t(lang, "manage.list" if giveaways else "manage.list_empty")
    return text, giveaways_list_kb(lang, giveaways)


async def _details_view(session: AsyncSession, giveaway: Giveaway, lang: str) -> tuple[str, InlineKeyboardMarkup]:
    participants = await crud.count_participants(session, giveaway.id)
    winners = await crud.list_winners(session, giveaway.id)
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)

    text = t(
        lang, "manage.details",
        id=giveaway.id,
        status=t(lang, STATUS_KEYS[GiveawayStatus(giveaway.status)]),
        channel=html.escape(channel.title) if channel else giveaway.channel_id,
        participants=participants,
        winners=giveaway.winners_count,
        end=fmt_dt(giveaway.end_at, giveaway.tz, lang),
    )
    if giveaway.status == GiveawayStatus.SCHEDULED and giveaway.publish_at:
        text += "\n" + t(lang, "manage.publish_at", at=fmt_dt(giveaway.publish_at, giveaway.tz, lang))
    if giveaway.message_id:
        link = post_link(giveaway.channel_id, giveaway.message_id, channel.username if channel else None)
        text += "\n" + t(lang, "manage.open_post", link=link)
    if giveaway.status == GiveawayStatus.FINISHED:
        winners_text = gw_scheduler.winners_list(giveaway, winners) or t(lang, "manage.no_winners")
        text += "\n\n" + t(lang, "manage.winners", winners=winners_text)
    return text, giveaway_manage_kb(lang, giveaway, has_winners=bool(winners))


async def _own_giveaway(
    session: AsyncSession, callback: CallbackQuery, giveaway_id: int, lang: str
) -> Giveaway | None:
    giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None or giveaway.owner_tg_id != callback.from_user.id:
        await callback.answer(t(lang, "manage.not_found"), show_alert=True)
        return None
    return giveaway


@router.message(Command("my"))
async def cmd_my(message: Message, session: AsyncSession, lang: str) -> None:
    if message.from_user:
        text, kb = await _list_view(session, message.from_user.id, lang)
        await message.answer(text, reply_markup=kb)


@router.callback_query(MenuCb.filter(F.action == "my"))
@router.callback_query(ManageCb.filter(F.action == "list"))
async def cb_list(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    text, kb = await _list_view(session, callback.from_user.id, lang)
    await edit_or_send(callback, text, kb, "hero")
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "view"))
async def cb_view(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    text, kb = await _details_view(session, giveaway, lang)
    await edit_or_send(callback, text, kb, MOODS[GiveawayStatus(giveaway.status)])
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action.in_({"finish_ask", "cancel_ask", "publish_ask"})))
async def cb_confirm(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    if callback_data.action == "finish_ask":
        question, action = t(lang, "manage.ask_finish"), "finish"
    elif callback_data.action == "publish_ask":
        question, action = t(lang, "manage.ask_publish"), "publish"
    elif giveaway.status == GiveawayStatus.SCHEDULED:
        question, action = t(lang, "manage.ask_unschedule"), "cancel"
    else:
        question, action = t(lang, "manage.ask_cancel"), "cancel"
    await edit_or_send(
        callback, t(lang, "manage.ask", id=giveaway.id, question=question), confirm_action_kb(lang, giveaway.id, action),
        "check",
    )
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "finish"))
async def cb_finish(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    await callback.answer(t(lang, "manage.finishing"))
    note = None
    try:
        if await gw_scheduler.finish_now(bot, giveaway.id) is None:
            note = "manage.already_done"
    except Exception:  # записано в лог; бот сам доведёт дело до конца
        note = "manage.finish_later"
    if note and isinstance(callback.message, Message):
        await callback.message.answer(t(lang, note))
    giveaway = await crud.get_giveaway(session, giveaway.id)
    if giveaway:
        text, kb = await _details_view(session, giveaway, lang)
        await edit_or_send(callback, text, kb, MOODS[GiveawayStatus(giveaway.status)])


@router.callback_query(ManageCb.filter(F.action == "publish"))
async def cb_publish_now(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    """Запланированный розыгрыш выходит прямо сейчас. Ссылку на пост или причину отказа бот пришлёт сообщением."""
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    launched = await planner.launch(bot, giveaway.id, now=True)
    await callback.answer(t(lang, "create.published_toast" if launched else "manage.not_active"), show_alert=not launched)
    giveaway = await crud.get_giveaway(session, giveaway.id)
    if giveaway:
        text, kb = await _details_view(session, giveaway, lang)
        await edit_or_send(callback, text, kb, MOODS[GiveawayStatus(giveaway.status)])


@router.callback_query(ManageCb.filter(F.action == "cancel"))
async def cb_cancel(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    cancelled = await gw_scheduler.cancel_giveaway(bot, giveaway.id)
    await callback.answer(t(lang, "manage.cancelled" if cancelled else "manage.not_active"), show_alert=not cancelled)
    giveaway = await crud.get_giveaway(session, giveaway.id)
    if giveaway:
        text, kb = await _details_view(session, giveaway, lang)
        await edit_or_send(callback, text, kb, MOODS[GiveawayStatus(giveaway.status)])


@router.callback_query(ManageCb.filter(F.action == "reroll_menu"))
async def cb_reroll_menu(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    winners = await crud.list_winners(session, giveaway.id)
    await edit_or_send(callback, t(lang, "manage.reroll_ask"), reroll_kb(lang, giveaway.id, winners), "check")
    await callback.answer()


@router.callback_query(ManageCb.filter(F.action == "reroll"))
async def cb_reroll(callback: CallbackQuery, callback_data: ManageCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    giveaway = await _own_giveaway(session, callback, callback_data.giveaway_id, lang)
    if giveaway is None:
        return
    try:
        new_winner = await gw_scheduler.reroll_winner(bot, giveaway.id, callback_data.user_id)
    except ValueError as error:
        await callback.answer(t(lang, f"manage.err_{error}"), show_alert=True)
        return
    if new_winner is None:
        await callback.answer(t(lang, "manage.no_candidates"), show_alert=True)
        return
    await callback.answer(t(lang, "manage.rerolled_toast"))
    if isinstance(callback.message, Message):
        await callback.message.answer(
            t(lang, "manage.rerolled", winner=user_mention(new_winner.user_tg_id, new_winner.username, lang))
        )
    text, kb = await _details_view(session, giveaway, lang)
    await edit_or_send(callback, text, kb, MOODS[GiveawayStatus(giveaway.status)])
