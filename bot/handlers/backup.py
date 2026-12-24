"""Копия базы в чате: администратор присылает файл — бот сравнивает его с тем, что есть, и после подтверждения восстанавливает."""
import logging
import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database import gifts as gift_db
from bot.database.engine import session_maker
from bot.database.models import GiveawayStatus
from bot.i18n import t
from bot.keyboards.callbacks import BackupCb
from bot.keyboards.inline import restore_kb
from bot.services import backup
from bot.services import scheduler as gw
from bot.utils.time import DEFAULT_TZ, fmt_dt

logger = logging.getLogger(__name__)

router = Router(name="backup")
router.message.filter(F.chat.type == ChatType.PRIVATE, F.from_user.id.in_(settings.admin_ids))


class Restore(StatesGroup):
    asking = State()


async def _download(bot: Bot, file_id: str, folder: str) -> Path:
    path = Path(folder) / "copy.zip"
    await bot.download(file_id, destination=path)
    return await backup.unlock(path)


@router.message(F.document.file_name.endswith((".zip", backup.LOCKED)))
async def on_file(message: Message, state: FSMContext, session: AsyncSession, bot: Bot, lang: str) -> None:
    assert message.document is not None
    if (message.document.file_size or 0) > backup.DOWNLOAD_LIMIT:
        await message.reply(t(lang, "backup.big_file"))
        return
    with tempfile.TemporaryDirectory() as folder:
        try:
            meta = backup.read_meta(await _download(bot, message.document.file_id, folder))
        except backup.BadCopy as error:
            await message.reply(t(lang, str(error)))
            return
    if meta is None:
        raise SkipHandler  # обычный архив, не наша копия
    await state.set_state(Restore.asking)
    await state.update_data(copy=message.document.file_id)
    await message.reply(t(
        lang, "backup.ask", at=fmt_dt(meta.made_at, DEFAULT_TZ, lang), copy=backup.summary(meta.counts),
        now=backup.summary(await backup.counts_now(session))), reply_markup=restore_kb(lang))


@router.callback_query(BackupCb.filter(F.action == "cancel"), F.from_user.id.in_(settings.admin_ids))
async def cb_cancel(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(t(lang, "backup.kept"))


@router.callback_query(BackupCb.filter(F.action == "restore"), F.from_user.id.in_(settings.admin_ids))
async def cb_restore(callback: CallbackQuery, state: FSMContext, bot: Bot, lang: str) -> None:
    file_id = (await state.get_data()).get("copy") if await state.get_state() == Restore.asking.state else None
    await state.clear()  # второе нажатие уже ничего не восстановит
    if file_id is None:
        await callback.answer(t(lang, "backup.stale"), show_alert=True)
        return
    await callback.answer()
    chat = callback.from_user.id
    if isinstance(callback.message, Message):
        await callback.message.edit_text(t(lang, "backup.working"))
    try:
        await backup.send(bot, asked=True)  # то, что есть сейчас: вдруг восстановили по ошибке
        with tempfile.TemporaryDirectory() as folder:
            report = await backup.restore(bot, await _download(bot, file_id, folder))
    except backup.BadCopy as error:
        await bot.send_message(chat, t(lang, str(error)))
        return
    except Exception:
        logger.exception("Cannot restore the database")
        await bot.send_message(chat, t(lang, "backup.failed"))
        return
    await bot.send_message(chat, report)


@router.callback_query(BackupCb.filter(F.action == "thaw"), F.from_user.id.in_(settings.admin_ids))
async def cb_thaw(callback: CallbackQuery, callback_data: BackupCb, session: AsyncSession, lang: str) -> None:
    await gift_db.thaw(session, [callback_data.giveaway_id])
    await callback.answer(t(lang, "backup.thawed"))
    if isinstance(callback.message, Message):
        await callback.message.edit_reply_markup(reply_markup=None)


@router.callback_query(BackupCb.filter(F.action == "was"))
async def cb_was(callback: CallbackQuery, callback_data: BackupCb, lang: str) -> None:
    """Организатор: итоги этого розыгрыша вышли ещё до восстановления. Закрываем его молча, канал не трогаем."""
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, callback_data.giveaway_id)
        if giveaway is None or giveaway.owner_tg_id != callback.from_user.id or not await crud.change_status(
                session, giveaway.id, GiveawayStatus.ACTIVE, GiveawayStatus.FINISHED):
            await callback.answer(t(lang, "start.stale_button"), show_alert=True)
            return
        await crud.wipe_signals(session, giveaway.id)
    gw.unschedule(callback_data.giveaway_id)
    await callback.answer()
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_text(t(lang, "backup.was"))
        except TelegramAPIError as error:
            logger.info("Cannot edit a letter: %s", error)
