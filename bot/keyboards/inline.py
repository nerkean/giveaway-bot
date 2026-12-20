"""Построители inline-клавиатур."""
import base64
import json
from collections.abc import Collection, Sequence

from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.models import Channel, Giveaway, GiveawayStatus, Participant
from bot.keyboards.callbacks import (
    BroadcastCb,
    ChannelCb,
    CreateCb,
    JoinCb,
    ManageCb,
    MenuCb,
)

QUICK_END_HOURS: tuple[tuple[str, int], ...] = (("+1 час", 1), ("+24 часа", 24), ("+3 дня", 72))

STATUS_ICONS = {
    GiveawayStatus.ACTIVE: "🟢",
    GiveawayStatus.FINISHED: "🏁",
    GiveawayStatus.CANCELLED: "❌",
}


def main_menu_kb(is_admin: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➕ Создать розыгрыш", callback_data=MenuCb(action="create"))
    kb.button(text="🎁 Мои розыгрыши", callback_data=MenuCb(action="my"))
    kb.button(text="📢 Мои каналы", callback_data=MenuCb(action="channels"))
    if is_admin:
        kb.button(text="📨 Рассылка", callback_data=MenuCb(action="broadcast"))
    kb.adjust(1)
    return kb.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ В меню", callback_data=MenuCb(action="main"))
    return kb.as_markup()


# ---------------------------------------------------------------- channels


def channels_kb(channels: Sequence[Channel]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        kb.button(text=f"🗑 {channel.title}", callback_data=ChannelCb(action="del", channel_id=channel.id))
    kb.button(text="➕ Подключить канал", callback_data=ChannelCb(action="add"))
    kb.button(text="⬅️ В меню", callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


def cancel_add_channel_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✖️ Отмена", callback_data=ChannelCb(action="cancel_add"))
    return kb.as_markup()


def no_channels_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📢 Подключить канал", callback_data=ChannelCb(action="add"))
    kb.button(text="⬅️ В меню", callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


# ---------------------------------------------------------------- giveaway creation


def _cancel_create_button(kb: InlineKeyboardBuilder) -> None:
    kb.button(text="✖️ Отменить создание", callback_data=CreateCb(action="cancel"))


def cancel_create_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    _cancel_create_button(kb)
    return kb.as_markup()


def webapp_launch_url(
    base_url: str, channels: Sequence[Channel], limit: int, max_winners: int, bot_username: str, with_signature: bool
) -> str:
    """Параметры для Mini App кладём в ?d=<base64url(JSON)>: так ему не нужен свой сервер."""
    payload = {
        "c": [[c.id, c.title, c.username] for c in channels],
        "l": limit,
        "w": max_winners,
        "b": bot_username,
        "s": with_signature,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{base_url}{'&' if '?' in base_url else '?'}d={encoded}"


def webapp_reply_kb(url: str) -> ReplyKeyboardMarkup:
    # sendData из Mini App работает только при запуске с reply-кнопки (не inline).
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎁 Открыть конструктор розыгрыша", web_app=WebAppInfo(url=url))]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите кнопку ниже ⬇️",
    )


def webapp_alternatives_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="💬 Создать пошагово в чате", callback_data=CreateCb(action="chat"))
    _cancel_create_button(kb)
    kb.adjust(1)
    return kb.as_markup()


def photo_step_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➡️ Без фото", callback_data=CreateCb(action="no_photo"))
    _cancel_create_button(kb)
    kb.adjust(1)
    return kb.as_markup()


def pick_channel_kb(channels: Sequence[Channel]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        kb.button(text=channel.title, callback_data=CreateCb(action="channel", value=channel.id))
    _cancel_create_button(kb)
    kb.adjust(1)
    return kb.as_markup()


def required_channels_kb(channels: Sequence[Channel], selected: Collection[int]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        mark = "✅" if channel.id in selected else "▫️"
        kb.button(text=f"{mark} {channel.title}", callback_data=CreateCb(action="toggle", value=channel.id))
    kb.button(text="➡️ Готово", callback_data=CreateCb(action="req_done"))
    _cancel_create_button(kb)
    kb.adjust(1)
    return kb.as_markup()


def end_time_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for title, hours in QUICK_END_HOURS:
        kb.button(text=title, callback_data=CreateCb(action="end_quick", value=hours))
    _cancel_create_button(kb)
    kb.adjust(len(QUICK_END_HOURS), 1)
    return kb.as_markup()


def preview_post_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Участвовать (0)", callback_data=CreateCb(action="noop"))
    return kb.as_markup()


def confirm_publish_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🚀 Опубликовать", callback_data=CreateCb(action="publish"))
    _cancel_create_button(kb)
    kb.adjust(1)
    return kb.as_markup()


# ---------------------------------------------------------------- participation


def participate_kb(giveaway_id: int, count: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"Участвовать ({count})", callback_data=JoinCb(giveaway_id=giveaway_id))
    return kb.as_markup()


# ---------------------------------------------------------------- management


def giveaways_list_kb(giveaways: Sequence[Giveaway]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for gw in giveaways:
        icon = STATUS_ICONS.get(GiveawayStatus(gw.status), "")
        preview = gw.text.replace("\n", " ")
        kb.button(
            text=f"{icon} #{gw.id} · {preview[:30]}",
            callback_data=ManageCb(action="view", giveaway_id=gw.id),
        )
    kb.button(text="⬅️ В меню", callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


def giveaway_manage_kb(giveaway: Giveaway, has_winners: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if giveaway.status == GiveawayStatus.ACTIVE:
        kb.button(text="🏁 Завершить сейчас", callback_data=ManageCb(action="finish_ask", giveaway_id=giveaway.id))
        kb.button(text="❌ Отменить розыгрыш", callback_data=ManageCb(action="cancel_ask", giveaway_id=giveaway.id))
    elif giveaway.status == GiveawayStatus.FINISHED and has_winners:
        kb.button(text="🔄 Переиграть победителя", callback_data=ManageCb(action="reroll_menu", giveaway_id=giveaway.id))
    kb.button(text="⬅️ К списку", callback_data=ManageCb(action="list"))
    kb.adjust(1)
    return kb.as_markup()


def confirm_action_kb(giveaway_id: int, action: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Да", callback_data=ManageCb(action=action, giveaway_id=giveaway_id))
    kb.button(text="⬅️ Нет", callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    kb.adjust(2)
    return kb.as_markup()


def reroll_kb(giveaway_id: int, winners: Sequence[Participant]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for winner in winners:
        name = f"@{winner.username}" if winner.username else str(winner.user_tg_id)
        kb.button(
            text=f"🔄 Заменить {name}",
            callback_data=ManageCb(action="reroll", giveaway_id=giveaway_id, user_id=winner.user_tg_id),
        )
    kb.button(text="⬅️ Назад", callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    kb.adjust(1)
    return kb.as_markup()


def manage_link_kb(giveaway_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⚙️ Управление розыгрышем", callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    return kb.as_markup()


# ---------------------------------------------------------------- broadcast


def broadcast_confirm_kb(recipients: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"📨 Отправить ({recipients})", callback_data=BroadcastCb(action="send"))
    kb.button(text="✖️ Отмена", callback_data=BroadcastCb(action="cancel"))
    kb.adjust(1)
    return kb.as_markup()


def broadcast_cancel_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✖️ Отмена", callback_data=BroadcastCb(action="cancel"))
    return kb.as_markup()
