"""Построители inline-клавиатур. Все подписи берутся из bot.i18n."""
import base64
import json
from collections.abc import Collection, Sequence
from typing import Any

from aiogram.types import (
    ChatAdministratorRights,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    KeyboardButtonRequestChat,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import settings
from bot.database.models import Channel, Giveaway, GiveawayStatus, Participant
from bot.i18n import t
from bot.keyboards.callbacks import (
    BackupCb,
    BroadcastCb,
    CareCb,
    ChannelCb,
    CreateCb,
    GoldCb,
    GotCb,
    JoinCb,
    ManageCb,
    MenuCb,
    ReviewCb,
    SetCb,
)
from bot.utils.time import DEFAULT_TZ, ZONES

QUICK_END_HOURS: tuple[tuple[str, int], ...] = (("kb.plus_1h", 1), ("kb.plus_24h", 24), ("kb.plus_3d", 72))

STATUS_ICONS = {
    GiveawayStatus.SCHEDULED: "🕒",
    GiveawayStatus.GATHERING: "🤝",
    GiveawayStatus.ACTIVE: "🟢",
    GiveawayStatus.FINISHED: "🏁",
    GiveawayStatus.CANCELLED: "❌",
}


def app_url(path: str = "") -> str | None:
    """Адрес полноценного Mini App (нужен PUBLIC_URL); path — экран, например ?p=new.

    Экран передаётся в ?p=, а не после #: туда Telegram дописывает свои данные запуска."""
    if not settings.public_url:
        return None
    return settings.public_url.rstrip("/") + "/app/" + path


def main_menu_kb(lang: str, is_admin: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    rows = []
    if url := app_url():
        kb.button(text=t(lang, "kb.open_app"), web_app=WebAppInfo(url=url))
        rows.append(1)
    kb.button(text=t(lang, "kb.create"), callback_data=MenuCb(action="create"))
    kb.button(text=t(lang, "kb.my_giveaways"), callback_data=MenuCb(action="my"))
    kb.button(text=t(lang, "kb.my_channels"), callback_data=MenuCb(action="channels"))
    kb.button(text=t(lang, "kb.joined"), callback_data=MenuCb(action="joined"))
    if settings.public_url and settings.admin_ids:
        kb.button(text=t(lang, "kb.afisha_menu"), callback_data=MenuCb(action="afisha"))
        rows += [1, 2, 2]
    else:
        rows += [1, 2, 1]
    kb.button(text=t(lang, "kb.gold"), callback_data=MenuCb(action="gold"))
    kb.button(text=t(lang, "kb.settings"), callback_data=MenuCb(action="settings"))
    kb.button(text=t(lang, "kb.help"), callback_data=MenuCb(action="help"))
    rows += [1, 2]
    if is_admin:
        if url := app_url("?p=admin"):
            kb.button(text=t(lang, "kb.panel"), web_app=WebAppInfo(url=url))
        kb.button(text=t(lang, "kb.broadcast"), callback_data=MenuCb(action="broadcast"))
    kb.adjust(*rows, 1)
    return kb.as_markup()


# ---------------------------------------------------------------- золотые чернила, настройки, помощь (handlers/hub.py)


def _to_menu(kb: InlineKeyboardBuilder, lang: str) -> None:
    kb.button(text=t(lang, "kb.to_menu"), callback_data=MenuCb(action="main"))


def gold_kb(lang: str, offers: Sequence[tuple[str, int]], switch: tuple[str, bool] | None, refundable: int | None) -> InlineKeyboardMarkup:
    """offers — что можно купить и цена; switch — (тариф, включить ли продление); refundable — номер непотраченного поста."""
    kb = InlineKeyboardBuilder()
    for kind, price in offers:
        kb.button(text=t(lang, f"kb.buy_{kind}", price=price), callback_data=GoldCb(action="buy", kind=kind))
    if switch:
        kind, on = switch
        kb.button(text=t(lang, "kb.renew_on" if on else "kb.renew_off"), callback_data=GoldCb(action="renew_on" if on else "renew_off", kind=kind))
    if refundable:
        kb.button(text=t(lang, "kb.refund_post"), callback_data=GoldCb(action="refund_ask", value=refundable))
    if url := app_url("?p=premium"):
        kb.button(text=t(lang, "kb.gold_inside"), web_app=WebAppInfo(url=url))
    _to_menu(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def gold_pay_kb(lang: str, url: str, price: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.pay", price=price), url=url)
    if settings.public_url:
        kb.button(text=t(lang, "kb.terms"), url=settings.public_url.rstrip("/") + "/app/terms.html")
    kb.button(text=t(lang, "kb.back"), callback_data=MenuCb(action="gold"))
    kb.adjust(1)
    return kb.as_markup()


def gold_refund_kb(lang: str, payment_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.yes"), callback_data=GoldCb(action="refund", value=payment_id))
    kb.button(text=t(lang, "kb.no"), callback_data=MenuCb(action="gold"))
    kb.adjust(2)
    return kb.as_markup()


def settings_kb(lang: str, tz: str, digest: bool | None) -> InlineKeyboardMarkup:
    """digest — включены ли письма; None — афиши нет, и писать не о чем."""
    kb = InlineKeyboardBuilder()
    for code, name in (("ru", "Русский"), ("en", "English")):
        kb.button(text=f"✅ {name}" if code == lang else name, callback_data=SetCb(action="lang", value=code))
    kb.button(text=t(lang, "kb.zone", city=ZONES.get(tz, ZONES[DEFAULT_TZ])[lang != "ru"]), callback_data=SetCb(action="zones"))
    if digest is not None:
        kb.button(text=t(lang, "kb.letters_on" if digest else "kb.letters_off"), callback_data=SetCb(action="digest", value="off" if digest else "on"))
    kb.button(text=t(lang, "kb.my_data"), callback_data=MenuCb(action="privacy"))
    _to_menu(kb, lang)
    kb.adjust(2, 1)
    return kb.as_markup()


def zones_kb(lang: str, now: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for name, titles in ZONES.items():
        title = titles[lang != "ru"]
        kb.button(text=f"✅ {title}" if name == now else title, callback_data=SetCb(action="tz", value=name))
    kb.adjust(3)
    kb.row(InlineKeyboardButton(text=t(lang, "kb.back"), callback_data=MenuCb(action="settings").pack()))
    return kb.as_markup()


def joined_kb(lang: str, *, afisha: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if afisha:
        kb.button(text=t(lang, "kb.afisha_menu"), callback_data=MenuCb(action="afisha"))
    _to_menu(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def afisha_menu_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if url := app_url("?p=afisha"):
        kb.button(text=t(lang, "kb.afisha"), web_app=WebAppInfo(url=url))
    _to_menu(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def help_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if url := app_url("?p=oops"):
        kb.button(text=t(lang, "kb.write_us"), web_app=WebAppInfo(url=url))
    _to_menu(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def premium_kb(lang: str) -> InlineKeyboardMarkup | None:
    url = app_url("?p=premium")
    if not url:
        return None
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.premium"), web_app=WebAppInfo(url=url))
    return kb.as_markup()


def back_to_menu_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.to_menu"), callback_data=MenuCb(action="main"))
    return kb.as_markup()


# ---------------------------------------------------------------- channels


def channels_kb(lang: str, channels: Sequence[Channel]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        kb.button(text=f"🗑 {channel.title}", callback_data=ChannelCb(action="del", channel_id=channel.id))
    kb.button(text=t(lang, "kb.add_channel"), callback_data=ChannelCb(action="add"))
    kb.button(text=t(lang, "kb.to_menu"), callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


def _admin_rights(**granted: bool) -> ChatAdministratorRights:
    """Все обязательные права выключены, кроме перечисленных."""
    off = {name: False for name, field in ChatAdministratorRights.model_fields.items() if field.is_required()}
    return ChatAdministratorRights(**{**off, "can_manage_chat": True, **granted})


PICK_CHANNEL_ID, PICK_GROUP_ID = 1, 2


def pick_channel_button(lang: str) -> KeyboardButton:
    """Системный выбор канала: Telegram покажет только те, где человек админ, и сам выдаст боту права."""
    rights = _admin_rights(can_invite_users=True, can_post_messages=True)
    return KeyboardButton(text=t(lang, "kb.pick_channel"), request_chat=KeyboardButtonRequestChat(
        request_id=PICK_CHANNEL_ID, chat_is_channel=True,
        user_administrator_rights=rights, bot_administrator_rights=rights))


def pick_chat_kb(lang: str) -> ReplyKeyboardMarkup:
    rights = _admin_rights(can_invite_users=True)
    group = KeyboardButton(text=t(lang, "kb.pick_group"), request_chat=KeyboardButtonRequestChat(
        request_id=PICK_GROUP_ID, chat_is_channel=False,
        user_administrator_rights=rights, bot_administrator_rights=rights))
    return ReplyKeyboardMarkup(
        keyboard=[[pick_channel_button(lang)], [group]], resize_keyboard=True, one_time_keyboard=True
    )


def cancel_add_channel_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.cancel"), callback_data=ChannelCb(action="cancel_add"))
    return kb.as_markup()


def no_channels_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.connect_channel"), callback_data=ChannelCb(action="add"))
    kb.button(text=t(lang, "kb.to_menu"), callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


# ---------------------------------------------------------------- giveaway creation


def _cancel_create_button(kb: InlineKeyboardBuilder, lang: str) -> None:
    kb.button(text=t(lang, "kb.cancel_create"), callback_data=CreateCb(action="cancel"))


def cancel_create_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    _cancel_create_button(kb, lang)
    return kb.as_markup()


def webapp_launch_url(
    base_url: str,
    channels: Sequence[Channel],
    limit: int,
    max_winners: int,
    bot_username: str,
    with_signature: bool,
    lang: str,
) -> str:
    """Параметры для Mini App кладём в ?d=<base64url(JSON)>: так ему не нужен свой сервер."""
    payload = {
        "c": [[c.id, c.title, c.username] for c in channels],
        "l": limit,
        "w": max_winners,
        "b": bot_username,
        "s": with_signature,
        "lg": lang,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{base_url}{'&' if '?' in base_url else '?'}d={encoded}"


def webapp_reply_kb(lang: str, url: str) -> ReplyKeyboardMarkup:
    # sendData из Mini App работает только при запуске с reply-кнопки (не inline).
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "kb.open_builder"), web_app=WebAppInfo(url=url))]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder=t(lang, "kb.open_builder_hint"),
    )


def join_app_kb(lang: str, url: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.join_app"), web_app=WebAppInfo(url=url))
    return kb.as_markup()


def afisha_kb(lang: str, url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "kb.afisha"), web_app=WebAppInfo(url=url))]])


def open_app_kb(lang: str, url: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.open_builder"), web_app=WebAppInfo(url=url))
    kb.button(text=t(lang, "kb.create_in_chat"), callback_data=CreateCb(action="chat"))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def webapp_alternatives_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.create_in_chat"), callback_data=CreateCb(action="chat"))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def photo_step_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.no_photo"), callback_data=CreateCb(action="no_photo"))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def pick_channel_kb(lang: str, channels: Sequence[Channel]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        kb.button(text=channel.title, callback_data=CreateCb(action="channel", value=channel.id))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def required_channels_kb(lang: str, channels: Sequence[Channel], selected: Collection[int]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for channel in channels:
        mark = "✅" if channel.id in selected else "▫️"
        kb.button(text=f"{mark} {channel.title}", callback_data=CreateCb(action="toggle", value=channel.id))
    kb.button(text=t(lang, "kb.done"), callback_data=CreateCb(action="req_done"))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


def end_time_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for key, hours in QUICK_END_HOURS:
        kb.button(text=t(lang, key), callback_data=CreateCb(action="end_quick", value=hours))
    _cancel_create_button(kb, lang)
    kb.adjust(len(QUICK_END_HOURS), 1)
    return kb.as_markup()


def preview_post_kb(lang: str, text: str | None = None, style: str | None = None) -> InlineKeyboardMarkup:
    caption = f"{text} (0)" if text else t(lang, "kb.participate", count=0)
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=caption, style=style, callback_data=CreateCb(action="noop").pack())]])


def confirm_publish_kb(lang: str, *, golden: bool = False) -> InlineKeyboardMarkup:
    """golden — у человека есть непотраченный золотой пост."""
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.publish"), callback_data=CreateCb(action="publish"))
    if golden:
        kb.button(text=t(lang, "kb.publish_golden"), callback_data=CreateCb(action="publish", value=1))
    if url := app_url("?p=new"):
        kb.button(text=t(lang, "kb.more_kinds"), web_app=WebAppInfo(url=url))
    _cancel_create_button(kb, lang)
    kb.adjust(1)
    return kb.as_markup()


# ---------------------------------------------------------------- participation


def participate_kb(
    lang: str, giveaway_id: int, count: int, url: str | None = None, *, text: str | None = None, style: str | None = None
) -> InlineKeyboardMarkup:
    """url — открыть участие в Mini App; без него кнопка работает прямо в канале. text и style — золотой пост."""
    caption = f"{text} ({count})" if text else t(lang, "kb.participate", count=count)
    action: dict[str, Any] = {"url": url} if url else {"callback_data": JoinCb(giveaway_id=giveaway_id).pack()}
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=caption, style=style, **action)]])


def insight_kb(lang: str, giveaway_id: int, key: str = "kb.insight") -> InlineKeyboardMarkup | None:
    """Открыть страницу розыгрыша в приложении."""
    url = app_url(f"?p=g{giveaway_id}")
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=t(lang, key), web_app=WebAppInfo(url=url))]])


def review_kb(lang: str, giveaway_id: int) -> InlineKeyboardMarkup:
    """Решение администратора об афише."""
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.review_yes"), callback_data=ReviewCb(giveaway_id=giveaway_id, ok=True))
    kb.button(text=t(lang, "kb.review_no"), callback_data=ReviewCb(giveaway_id=giveaway_id, ok=False))
    if url := app_url("?p=admin"):
        kb.button(text=t(lang, "kb.panel"), web_app=WebAppInfo(url=url))
    kb.adjust(2, 1)
    return kb.as_markup()


def care_kb(lang: str, user_id: int, user_lang: str) -> InlineKeyboardMarkup:
    """Ответить человеку, который написал через «Что-то не так?». Язык нужен, чтобы ответ пришёл на его языке."""
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=t(lang, "care.reply"), callback_data=CareCb(user_id=user_id, lang=user_lang).pack())]])


def restore_kb(lang: str) -> InlineKeyboardMarkup:
    """Заменить ли базу присланной копией."""
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.restore"), callback_data=BackupCb(action="restore"))
    kb.button(text=t(lang, "kb.no_restore"), callback_data=BackupCb(action="cancel"))
    kb.adjust(1)
    return kb.as_markup()


def after_restore_kb(lang: str, giveaway_id: int) -> InlineKeyboardMarkup:
    """Организатору: итоги перенесённого розыгрыша могли уже выйти."""
    rows = [[InlineKeyboardButton(text=t(lang, "kb.was"), callback_data=BackupCb(action="was", giveaway_id=giveaway_id).pack())]]
    if url := app_url(f"?p=g{giveaway_id}"):
        rows.append([InlineKeyboardButton(text=t(lang, "kb.open_giveaway"), web_app=WebAppInfo(url=url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def thaw_kb(lang: str, giveaway_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=t(lang, "kb.thaw"), callback_data=BackupCb(action="thaw", giveaway_id=giveaway_id).pack())]])


def privacy_kb(lang: str, *, confirm: bool = False) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if confirm:
        kb.button(text=t(lang, "kb.privacy_confirm"), callback_data=MenuCb(action="privacy_delete"))
        kb.button(text=t(lang, "kb.cancel"), callback_data=MenuCb(action="main"))
    else:
        if settings.public_url:
            kb.button(text=t(lang, "kb.privacy_more"), url=settings.public_url.rstrip("/") + "/app/privacy.html")
        kb.button(text=t(lang, "kb.privacy_delete"), callback_data=MenuCb(action="privacy_ask"))
    kb.adjust(1)
    return kb.as_markup()


def results_kb(lang: str, url: str, verify_url: str | None, *, claim: bool = False) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.claim" if claim else "kb.results"), url=url)
    if verify_url:
        kb.button(text=t(lang, "kb.verify"), url=verify_url)
    kb.adjust(1)
    return kb.as_markup()


def claim_kb(lang: str, url: str) -> InlineKeyboardMarkup:
    """Кнопка под сообщением в канале: победитель открывает приложение и забирает приз."""
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "kb.claim"), url=url)]])


def live_kb(lang: str, url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "kb.live"), url=url)]])


def digest_kb(lang: str) -> InlineKeyboardMarkup:
    """Под письмом с новинками афиши: открыть её или отказаться от писем."""
    kb = InlineKeyboardBuilder()
    if url := app_url("?p=afisha"):
        kb.button(text=t(lang, "kb.digest_open"), web_app=WebAppInfo(url=url))
    kb.button(text=t(lang, "kb.digest_off"), callback_data=MenuCb(action="digest_off"))
    kb.adjust(1)
    return kb.as_markup()


def screen_kb(lang: str, path: str, key: str) -> InlineKeyboardMarkup | None:
    """Открыть экран приложения (path — например ?p=c_<код>) из личного сообщения."""
    url = app_url(path)
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, key), web_app=WebAppInfo(url=url))]])


def winner_kb(lang: str, code: str, *, claim: bool) -> InlineKeyboardMarkup | None:
    """То же в личном сообщении."""
    url = app_url(f"?p=j_{code}")
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=t(lang, "kb.claim" if claim else "kb.join_page"), web_app=WebAppInfo(url=url))]])


def delivery_kb(lang: str, giveaway_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.got_yes"), callback_data=GotCb(giveaway_id=giveaway_id, ok=True))
    kb.button(text=t(lang, "kb.got_no"), callback_data=GotCb(giveaway_id=giveaway_id, ok=False))
    kb.adjust(2)
    return kb.as_markup()


# ---------------------------------------------------------------- management


def giveaways_list_kb(lang: str, giveaways: Sequence[Giveaway]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for gw in giveaways:
        icon = STATUS_ICONS.get(GiveawayStatus(gw.status), "")
        preview = gw.text.replace("\n", " ")
        kb.button(
            text=f"{icon} #{gw.id} · {preview[:30]}",
            callback_data=ManageCb(action="view", giveaway_id=gw.id),
        )
    kb.button(text=t(lang, "kb.to_menu"), callback_data=MenuCb(action="main"))
    kb.adjust(1)
    return kb.as_markup()


def giveaway_manage_kb(lang: str, giveaway: Giveaway, has_winners: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if giveaway.status in (GiveawayStatus.SCHEDULED, GiveawayStatus.GATHERING):
        kb.button(text=t(lang, "kb.publish_now"), callback_data=ManageCb(action="publish_ask", giveaway_id=giveaway.id))
        kb.button(text=t(lang, "kb.unschedule"), callback_data=ManageCb(action="cancel_ask", giveaway_id=giveaway.id))
    elif giveaway.status == GiveawayStatus.ACTIVE:
        kb.button(text=t(lang, "kb.finish_now"), callback_data=ManageCb(action="finish_ask", giveaway_id=giveaway.id))
        kb.button(text=t(lang, "kb.cancel_giveaway"), callback_data=ManageCb(action="cancel_ask", giveaway_id=giveaway.id))
    elif giveaway.status == GiveawayStatus.FINISHED and has_winners:
        kb.button(text=t(lang, "kb.reroll"), callback_data=ManageCb(action="reroll_menu", giveaway_id=giveaway.id))
    if url := app_url(f"?p=g{giveaway.id}"):
        kb.button(text=t(lang, "kb.open_giveaway"), web_app=WebAppInfo(url=url))
    kb.button(text=t(lang, "kb.to_list"), callback_data=ManageCb(action="list"))
    kb.adjust(1)
    return kb.as_markup()


def confirm_action_kb(lang: str, giveaway_id: int, action: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.yes"), callback_data=ManageCb(action=action, giveaway_id=giveaway_id))
    kb.button(text=t(lang, "kb.no"), callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    kb.adjust(2)
    return kb.as_markup()


def reroll_kb(lang: str, giveaway_id: int, winners: Sequence[Participant]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for winner in winners:
        name = f"@{winner.username}" if winner.username else str(winner.user_tg_id)
        kb.button(
            text=t(lang, "kb.replace_winner", name=name),
            callback_data=ManageCb(action="reroll", giveaway_id=giveaway_id, user_id=winner.user_tg_id),
        )
    kb.button(text=t(lang, "kb.back"), callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    kb.adjust(1)
    return kb.as_markup()


def manage_link_kb(lang: str, giveaway_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.manage"), callback_data=ManageCb(action="view", giveaway_id=giveaway_id))
    return kb.as_markup()


# ---------------------------------------------------------------- broadcast


def broadcast_confirm_kb(lang: str, recipients: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.send_broadcast", count=recipients), callback_data=BroadcastCb(action="send"))
    kb.button(text=t(lang, "kb.cancel"), callback_data=BroadcastCb(action="cancel"))
    kb.adjust(1)
    return kb.as_markup()


def broadcast_cancel_kb(lang: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t(lang, "kb.cancel"), callback_data=BroadcastCb(action="cancel"))
    return kb.as_markup()
