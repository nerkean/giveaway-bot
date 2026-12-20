"""Рассылка по всем пользователям бота (только для ADMIN_IDS)."""
import asyncio
import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.keyboards.callbacks import BroadcastCb, MenuCb
from bot.keyboards.inline import (
    back_to_menu_kb,
    broadcast_cancel_kb,
    broadcast_confirm_kb,
)
from bot.utils.telegram import edit_or_send

logger = logging.getLogger(__name__)

router = Router(name="broadcast")
router.message.filter(F.chat.type == ChatType.PRIVATE)


class IsAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return event.from_user is not None and event.from_user.id in settings.admin_ids


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class Broadcast(StatesGroup):
    waiting_content = State()
    confirming = State()


_broadcast_lock = asyncio.Lock()
_background_tasks: set[asyncio.Task[None]] = set()  # держим ссылки, чтобы задачи не собрал GC

PROMPT = "📨 <b>Рассылка</b>\n\nПришлите сообщение для рассылки: текст или фото с подписью."


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(Broadcast.waiting_content)
    await message.answer(PROMPT, reply_markup=broadcast_cancel_kb())


@router.callback_query(MenuCb.filter(F.action == "broadcast"))
async def cb_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(Broadcast.waiting_content)
    await edit_or_send(callback, PROMPT, broadcast_cancel_kb())
    await callback.answer()


@router.message(Broadcast.waiting_content)
async def on_content(message: Message, state: FSMContext, session: AsyncSession, bot: Bot) -> None:
    if not (message.text or message.photo):
        await message.answer("Поддерживается только текст или фото с подписью.", reply_markup=broadcast_cancel_kb())
        return
    recipients = len(await crud.get_all_user_ids(session))
    await state.update_data(from_chat_id=message.chat.id, message_id=message.message_id)
    await state.set_state(Broadcast.confirming)
    await message.answer("Так сообщение увидят пользователи:")
    await bot.copy_message(message.chat.id, message.chat.id, message.message_id)
    await message.answer(f"Отправить рассылку {recipients} пользователям?", reply_markup=broadcast_confirm_kb(recipients))


@router.callback_query(BroadcastCb.filter(F.action == "cancel"))
async def cb_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await edit_or_send(callback, "Рассылка отменена.", back_to_menu_kb())
    await callback.answer()


@router.callback_query(Broadcast.confirming, BroadcastCb.filter(F.action == "send"))
async def cb_send(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()
    if _broadcast_lock.locked():
        await callback.answer("Другая рассылка ещё идёт, дождитесь отчёта.", show_alert=True)
        return
    task = asyncio.create_task(
        run_broadcast(bot, callback.from_user.id, data["from_chat_id"], data["message_id"])
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    await edit_or_send(callback, "🚀 Рассылка запущена. Пришлю отчёт, когда закончу.")
    await callback.answer()


async def _send_one(bot: Bot, user_id: int, from_chat_id: int, message_id: int) -> str:
    """Возвращает 'sent' | 'blocked' | 'failed'."""
    for _ in range(3):
        try:
            await bot.copy_message(chat_id=user_id, from_chat_id=from_chat_id, message_id=message_id)
            return "sent"
        except TelegramRetryAfter as error:
            logger.warning("Broadcast flood limit, sleeping %ss", error.retry_after)
            await asyncio.sleep(error.retry_after)
        except TelegramForbiddenError:
            return "blocked"  # пользователь заблокировал бота / удалил аккаунт
        except TelegramBadRequest as error:
            logger.info("Broadcast to %s failed: %s", user_id, error.message)
            return "failed"
        except TelegramAPIError as error:
            logger.warning("Broadcast to %s failed: %s", user_id, error)
            return "failed"
    return "failed"


async def run_broadcast(bot: Bot, admin_id: int, from_chat_id: int, message_id: int) -> None:
    async with _broadcast_lock:
        async with session_maker() as session:
            user_ids = await crud.get_all_user_ids(session)
        logger.info("Broadcast started by %s: %s recipients", admin_id, len(user_ids))

        stats = {"sent": 0, "blocked": 0, "failed": 0}
        for index, user_id in enumerate(user_ids, start=1):
            stats[await _send_one(bot, user_id, from_chat_id, message_id)] += 1
            if index % 500 == 0:
                logger.info("Broadcast progress: %s/%s", index, len(user_ids))
            await asyncio.sleep(settings.broadcast_delay)

        logger.info("Broadcast finished: %s", stats)
        report = (
            "📊 <b>Рассылка завершена</b>\n\n"
            f"Всего получателей: {len(user_ids)}\n"
            f"✅ Отправлено: {stats['sent']}\n"
            f"❌ Ошибок: {stats['blocked'] + stats['failed']} "
            f"(заблокировали бота: {stats['blocked']}, прочие: {stats['failed']})"
        )
        try:
            await bot.send_message(admin_id, report, reply_markup=back_to_menu_kb())
        except TelegramAPIError as error:
            logger.warning("Cannot send broadcast report: %s", error)
