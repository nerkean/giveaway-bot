"""FSM-сценарий создания розыгрыша (6 шагов)."""
import html
import json
import logging
from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove, User
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.models import Giveaway, GiveawayStatus, Mode
from bot.i18n import t
from bot.keyboards.callbacks import CreateCb, MenuCb
from bot.keyboards.inline import (
    app_url,
    back_to_menu_kb,
    cancel_create_kb,
    confirm_publish_kb,
    end_time_kb,
    manage_link_kb,
    no_channels_kb,
    open_app_kb,
    photo_step_kb,
    pick_channel_kb,
    preview_post_kb,
    required_channels_kb,
    webapp_alternatives_kb,
    webapp_launch_url,
    webapp_reply_kb,
)
from bot.services import billing
from bot.services.giveaway_flow import (
    MAX_DURATION,
    MIN_DURATION,
    TEXT_RESERVE,
    FormError,
    PublishError,
    publish_giveaway,
    required_chat_ids,
    validate_form,
)
from bot.services.giveaway_post import (
    post_limit,
    render_post,
    resolve_channel_refs,
    send_rich,
)
from bot.utils import mascot
from bot.utils.telegram import (
    CAPTION_MAX_LEN,
    TEXT_MAX_LEN,
    edit_or_send,
    post_link,
    visible_len,
)
from bot.utils.time import (
    DATETIME_INPUT_FORMAT,
    fmt_dt,
    parse_user_datetime,
    utcnow,
    zone,
)

logger = logging.getLogger(__name__)

router = Router(name="giveaway_create")
router.message.filter(F.chat.type == ChatType.PRIVATE)



class CreateGiveaway(StatesGroup):
    choosing_channel = State()
    entering_text = State()
    choosing_required = State()
    entering_winners = State()
    entering_end = State()
    waiting_photo = State()  # только для сценария через Mini App
    confirming = State()


# ---------------------------------------------------------------- entry / cancel


async def _start_creation(user: User, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    db_user = await crud.upsert_user(session, user.id, user.username, user.first_name)
    channels = await crud.list_channels(session, user.id)
    await state.clear()

    if not channels:
        await mascot.send(bot, user.id, "hero", t(lang, "create.need_channel"), no_channels_kb(lang))
        return

    if url := app_url("?p=new"):
        # Полноценный Mini App со своим API: открываем сразу страницу создания.
        await mascot.send(bot, user.id, "check", t(lang, "create.open_app"), open_app_kb(lang, url))
        return

    if settings.webapp_url:
        premium = db_user.has_active_premium
        url = webapp_launch_url(
            settings.webapp_url,
            channels,
            limit=0 if premium else settings.free_required_channels_limit,
            max_winners=settings.max_winners,
            bot_username=(await bot.me()).username or "",
            with_signature=not premium,
            lang=lang,
        )
        await bot.send_message(user.id, t(lang, "create.open_builder"), reply_markup=webapp_reply_kb(lang, url))
        await bot.send_message(user.id, t(lang, "create.or_in_chat"), reply_markup=webapp_alternatives_kb(lang))
        return

    await _start_chat_wizard(user, state, session, bot, lang)


async def _start_chat_wizard(user: User, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    channels = await crud.list_channels(session, user.id)
    await state.clear()
    await state.set_state(CreateGiveaway.choosing_channel)
    await bot.send_message(user.id, t(lang, "create.step1"), reply_markup=pick_channel_kb(lang, channels))


@router.message(Command("new"))
async def cmd_new(message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    if message.from_user:
        await _start_creation(message.from_user, state, session, bot, lang)


@router.callback_query(MenuCb.filter(F.action == "create"))
async def cb_new(callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    await callback.answer()
    await _start_creation(callback.from_user, state, session, bot, lang)


@router.callback_query(CreateCb.filter(F.action == "chat"))
async def cb_chat_wizard(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    await callback.answer()
    await bot.send_message(callback.from_user.id, t(lang, "create.in_chat_ok"), reply_markup=ReplyKeyboardRemove())
    await _start_chat_wizard(callback.from_user, state, session, bot, lang)


@router.callback_query(CreateCb.filter(F.action == "cancel"))
async def cb_cancel(callback: CallbackQuery, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.clear()
    await callback.answer()
    await edit_or_send(callback, t(lang, "create.cancelled"), back_to_menu_kb(lang), "hero")
    if settings.webapp_url:  # убираем кнопку конструктора под полем ввода
        await bot.send_message(callback.from_user.id, t(lang, "create.builder_hidden"), reply_markup=ReplyKeyboardRemove())


@router.callback_query(CreateCb.filter(F.action == "noop"))
async def cb_noop(callback: CallbackQuery, lang: str) -> None:
    await callback.answer(t(lang, "create.preview_button"), show_alert=True)


# ---------------------------------------------------------------- step 1: channel


@router.callback_query(CreateGiveaway.choosing_channel, CreateCb.filter(F.action == "channel"))
async def cb_pick_channel(
    callback: CallbackQuery, callback_data: CreateCb, state: FSMContext, session: AsyncSession, lang: str
) -> None:
    channel = await crud.get_channel(session, callback.from_user.id, callback_data.value)
    if channel is None:
        await callback.answer(t(lang, "channels.not_found"), show_alert=True)
        return
    await state.update_data(
        channel_db_id=channel.id,
        channel_chat_id=channel.channel_id,
        channel_title=channel.title,
        channel_username=channel.username,
        required=[channel.id],  # канал публикации выбран для подписки по умолчанию
    )
    await state.set_state(CreateGiveaway.entering_text)
    await edit_or_send(callback, t(lang, "create.step2", channel=html.escape(channel.title)), cancel_create_kb(lang))
    await callback.answer()


# ---------------------------------------------------------------- step 2: text


@router.message(CreateGiveaway.entering_text)
async def on_text(message: Message, state: FSMContext, session: AsyncSession, lang: str) -> None:
    if message.from_user is None:
        return
    photo_file_id: str | None = None
    if message.photo:
        if not message.caption:
            await message.answer(t(lang, "create.need_caption"), reply_markup=cancel_create_kb(lang))
            return
        photo_file_id = message.photo[-1].file_id
        limit = CAPTION_MAX_LEN
    elif message.text and not message.text.startswith("/"):  # опечатка в команде — не текст розыгрыша
        limit = TEXT_MAX_LEN
    else:
        await message.answer(t(lang, "create.need_text"), reply_markup=cancel_create_kb(lang))
        return

    text = message.html_text
    if visible_len(text) > limit - TEXT_RESERVE:
        key = "create.too_long_caption" if photo_file_id else "create.too_long_text"
        await message.answer(t(lang, key, limit=limit - TEXT_RESERVE), reply_markup=cancel_create_kb(lang))
        return

    await state.update_data(text=text, photo_file_id=photo_file_id)
    await state.set_state(CreateGiveaway.choosing_required)

    data = await state.get_data()
    user = await crud.get_user(session, message.from_user.id)
    channels = await crud.list_channels(session, message.from_user.id)
    limit_hint = (
        t(lang, "create.limit_premium")
        if user and user.has_active_premium
        else t(lang, "create.limit_free", limit=settings.free_required_channels_limit)
    )
    await message.answer(
        t(lang, "create.step3", hint=limit_hint),
        reply_markup=required_channels_kb(lang, channels, data["required"]),
    )


# ---------------------------------------------------------------- step 3: required channels


@router.callback_query(CreateGiveaway.choosing_required, CreateCb.filter(F.action == "toggle"))
async def cb_toggle_required(
    callback: CallbackQuery, callback_data: CreateCb, state: FSMContext, session: AsyncSession, lang: str
) -> None:
    owner = callback.from_user.id
    if await crud.get_channel(session, owner, callback_data.value) is None:
        await callback.answer(t(lang, "channels.not_found"), show_alert=True)
        return

    data = await state.get_data()
    selected: list[int] = list(data.get("required", []))
    if callback_data.value in selected:
        selected.remove(callback_data.value)
    else:
        user = await crud.get_user(session, owner)
        is_premium = bool(user and user.has_active_premium)
        if not is_premium and len(selected) >= settings.free_required_channels_limit:
            await callback.answer(
                t(lang, "create.limit_reached", limit=settings.free_required_channels_limit), show_alert=True
            )
            return
        selected.append(callback_data.value)

    await state.update_data(required=selected)
    channels = await crud.list_channels(session, owner)
    if isinstance(callback.message, Message):
        await callback.message.edit_reply_markup(reply_markup=required_channels_kb(lang, channels, selected))
    await callback.answer()


@router.callback_query(CreateGiveaway.choosing_required, CreateCb.filter(F.action == "req_done"))
async def cb_required_done(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    if not data.get("required"):
        await callback.answer(t(lang, "create.pick_one"), show_alert=True)
        return
    await state.set_state(CreateGiveaway.entering_winners)
    await edit_or_send(callback, t(lang, "create.step4", max=settings.max_winners), cancel_create_kb(lang))
    await callback.answer()


# ---------------------------------------------------------------- step 4: winners count


@router.message(CreateGiveaway.entering_winners)
async def on_winners_count(message: Message, state: FSMContext, session: AsyncSession, lang: str) -> None:
    raw = (message.text or "").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= settings.max_winners:
        await message.answer(t(lang, "create.winners_invalid", max=settings.max_winners), reply_markup=cancel_create_kb(lang))
        return
    await state.update_data(winners_count=int(raw))
    await state.set_state(CreateGiveaway.entering_end)
    tz = await crud.user_tz(session, message.chat.id)
    example = (utcnow() + timedelta(days=1)).astimezone(zone(tz)).strftime(DATETIME_INPUT_FORMAT)
    await message.answer(
        t(lang, "create.step5", example=example, now=fmt_dt(utcnow(), tz, lang)), reply_markup=end_time_kb(lang))


# ---------------------------------------------------------------- step 5: end time


@router.callback_query(CreateGiveaway.entering_end, CreateCb.filter(F.action == "end_quick"))
async def cb_end_quick(
    callback: CallbackQuery, callback_data: CreateCb, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    end_at = utcnow().replace(second=0, microsecond=0) + timedelta(hours=callback_data.value)
    await callback.answer()
    await _show_preview(callback.from_user, end_at, state, session, bot, lang)


@router.message(CreateGiveaway.entering_end)
async def on_end_text(message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    if message.from_user is None:
        return
    tz = await crud.user_tz(session, message.from_user.id)
    end_at = parse_user_datetime(message.text or "", tz)
    if end_at is None:
        await message.answer(t(lang, "create.date_invalid"), reply_markup=end_time_kb(lang))
        return
    now = utcnow()
    if end_at < now + MIN_DURATION:
        await message.answer(t(lang, "create.date_past", now=fmt_dt(now, tz, lang)), reply_markup=end_time_kb(lang))
        return
    if end_at > now + MAX_DURATION:
        await message.answer(t(lang, "create.date_too_far"), reply_markup=end_time_kb(lang))
        return
    await _show_preview(message.from_user, end_at, state, session, bot, lang)


# ---------------------------------------------------------------- Mini App


async def _parse_webapp_payload(raw: str, session: AsyncSession, owner_tg_id: int, lang: str) -> dict[str, Any]:
    """Проверяет данные из Mini App (sendData) и превращает их в данные FSM."""
    try:
        payload = json.loads(raw)
    except ValueError:
        raise FormError(t(lang, "wa.bad_data")) from None
    form = await validate_form(payload, session, owner_tg_id, lang)
    return {
        "channel_db_id": form.channel.id,
        "channel_chat_id": form.channel.channel_id,
        "channel_title": form.channel.title,
        "channel_username": form.channel.username,
        "required": form.required_db_ids,
        "text": form.text,
        "photo_file_id": None,
        "winners_count": form.winners,
        "end_at": form.end_at.isoformat(),
    }


@router.message(F.web_app_data)
async def on_webapp_data(message: Message, state: FSMContext, session: AsyncSession, lang: str) -> None:
    if message.from_user is None or message.web_app_data is None:
        return
    try:
        data = await _parse_webapp_payload(message.web_app_data.data, session, message.from_user.id, lang)
    except ValueError as error:
        await message.answer(t(lang, "wa.error", error=error))
        return

    await state.clear()
    await state.update_data(**data)
    await state.set_state(CreateGiveaway.waiting_photo)
    logger.info("User %s submitted giveaway form from Mini App", message.from_user.id)
    await message.answer(t(lang, "wa.received"), reply_markup=ReplyKeyboardRemove())
    await message.answer(t(lang, "wa.photo_step"), reply_markup=photo_step_kb(lang))


@router.message(CreateGiveaway.waiting_photo, F.photo)
async def on_webapp_photo(message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    if message.from_user is None or not message.photo:
        return
    data = await state.get_data()
    if visible_len(data["text"]) > CAPTION_MAX_LEN - TEXT_RESERVE:
        await message.answer(t(lang, "wa.caption_too_long", limit=CAPTION_MAX_LEN - TEXT_RESERVE), reply_markup=photo_step_kb(lang))
        return
    await state.update_data(photo_file_id=message.photo[-1].file_id)
    await _show_preview(message.from_user, datetime.fromisoformat(data["end_at"]), state, session, bot, lang)


@router.message(CreateGiveaway.waiting_photo)
async def on_webapp_photo_wrong(message: Message, lang: str) -> None:
    await message.answer(t(lang, "wa.photo_or_skip"), reply_markup=photo_step_kb(lang))


@router.callback_query(CreateGiveaway.waiting_photo, CreateCb.filter(F.action == "no_photo"))
async def cb_webapp_no_photo(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    await callback.answer()
    data = await state.get_data()
    await _show_preview(callback.from_user, datetime.fromisoformat(data["end_at"]), state, session, bot, lang)


# ---------------------------------------------------------------- step 6: preview & publish


def _draft_giveaway(
    data: dict, owner_tg_id: int, required: list[int], with_signature: bool, lang: str, tz: str
) -> Giveaway:
    """Временный (не сохранённый) объект — только для рендера предпросмотра."""
    return Giveaway(
        id=0,
        owner_tg_id=owner_tg_id,
        channel_id=data["channel_chat_id"],
        text=data["text"],
        photo_file_id=data.get("photo_file_id"),
        winners_count=data["winners_count"],
        end_at=datetime.fromisoformat(data["end_at"]),
        status=GiveawayStatus.ACTIVE,
        mode=Mode.RANDOM,  # значения по умолчанию появляются только при сохранении, а черновик не сохраняется
        required_channels=required,
        with_signature=with_signature,
        lang=lang,
        tz=tz,
    )


async def _show_preview(
    user: User, end_at: datetime, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    await state.update_data(end_at=end_at.isoformat())
    data = await state.get_data()

    db_user = await crud.get_user(session, user.id)
    with_signature = not (db_user and db_user.has_active_premium)
    required = await required_chat_ids(session, user.id, data["required"])
    if not required:
        await state.clear()
        await bot.send_message(user.id, t(lang, "create.channels_gone"), reply_markup=back_to_menu_kb(lang))
        return

    tz = await crud.user_tz(session, user.id)
    draft = _draft_giveaway(data, user.id, required, with_signature, lang, tz)
    refs = await resolve_channel_refs(bot, session, user.id, required)
    text = render_post(draft, refs, (await bot.me()).username or "")

    if visible_len(text) > post_limit(draft):
        await state.set_state(CreateGiveaway.entering_text)
        await bot.send_message(user.id, t(lang, "create.post_too_long"), reply_markup=cancel_create_kb(lang))
        return

    await state.set_state(CreateGiveaway.confirming)
    await send_rich(bot, user.id, text, photo=draft.photo_file_id, markup=preview_post_kb(lang))

    await bot.send_message(
        user.id,
        t(
            lang, "create.step6",
            channel=html.escape(data["channel_title"]),
            required=", ".join(html.escape(r.title) for r in refs),
            winners=draft.winners_count,
            end=fmt_dt(draft.end_at, tz, lang),
        ),
        reply_markup=confirm_publish_kb(lang, golden=with_signature and bool(await billing.list_credits(session, user.id))),
    )


@router.callback_query(CreateGiveaway.confirming, CreateCb.filter(F.action == "publish"))
async def cb_publish(
    callback: CallbackQuery, callback_data: CreateCb, state: FSMContext, session: AsyncSession, bot: Bot, lang: str
) -> None:
    data = await state.get_data()
    # Сразу чистим состояние: повторное нажатие «Опубликовать» не создаст дубль.
    await state.clear()
    owner = callback.from_user.id

    end_at = datetime.fromisoformat(data["end_at"])
    if end_at <= utcnow():
        await callback.answer()
        await edit_or_send(callback, t(lang, "create.end_passed"), back_to_menu_kb(lang))
        return

    required = await required_chat_ids(session, owner, data["required"])
    try:
        async with billing.purchase(session, owner, golden=callback_data.value == 1) as hold:
            giveaway = await publish_giveaway(
                bot, session,
                owner_tg_id=owner, lang=lang, channel_chat_id=data["channel_chat_id"], text=data["text"],
                winners=data["winners_count"], end_at=end_at, required=required, photo=data.get("photo_file_id"), hold=hold,
            )
    except billing.BillingError as error:  # золотой пост успели потратить в приложении
        await callback.answer()
        await edit_or_send(callback, t(lang, str(error)), back_to_menu_kb(lang))
        return
    except PublishError as error:
        await callback.answer()
        await edit_or_send(callback, t(lang, "create.publish_failed", error=html.escape(str(error))), back_to_menu_kb(lang))
        return

    assert giveaway.message_id is not None
    link = post_link(giveaway.channel_id, giveaway.message_id, data.get("channel_username"))
    await callback.answer(t(lang, "create.published_toast"))
    await edit_or_send(
        callback,
        t(lang, "create.published", id=giveaway.id, link=link, end=fmt_dt(giveaway.end_at, giveaway.tz, lang)),
        manage_link_kb(lang, giveaway.id),
    )
