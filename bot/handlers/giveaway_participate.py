"""Кнопка «Участвовать» под постом в канале. Ответы — на языке нажавшего."""
import logging

from aiogram import Bot, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.models import GiveawayStatus
from bot.i18n import t
from bot.keyboards.callbacks import JoinCb
from bot.services.antifraud import Protection, giveaway_code
from bot.services.giveaway_post import counter_updater
from bot.services.subscription import check_subscriptions
from bot.utils.telegram import truncate
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

router = Router(name="giveaway_participate")


@router.callback_query(JoinCb.filter())
async def on_join(callback: CallbackQuery, callback_data: JoinCb, session: AsyncSession, bot: Bot, lang: str) -> None:
    giveaway = await crud.get_giveaway(session, callback_data.giveaway_id)
    if giveaway is None or giveaway.status != GiveawayStatus.ACTIVE:
        await callback.answer(t(lang, "join.finished"), show_alert=True)
        return
    if giveaway.end_at <= utcnow():
        await callback.answer(t(lang, "join.closing"), show_alert=True)
        return

    # Защищённый розыгрыш проверяет участников в Mini App, кодовое слово спрашивает там же. Сюда попадают
    # со старой кнопки или в обход неё, поэтому без проверки не пускаем, а отправляем в приложение.
    if giveaway.protection != Protection.OFF or giveaway.secret_word:
        if settings.public_url:
            me = await bot.me()
            await callback.answer(url=f"https://t.me/{me.username}?start=j_{giveaway_code(giveaway.id)}")
        else:
            await callback.answer(t(lang, "join.unavailable"), show_alert=True)
        return

    user = callback.from_user
    if await crud.is_participant(session, giveaway.id, user.id):
        await callback.answer(t(lang, "join.already"), show_alert=True)
        return

    check = await check_subscriptions(bot, user.id, giveaway.required_channels)
    if not check.ok:
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, giveaway.required_channels)

        def names(chat_ids: list[int]) -> str:
            return "\n".join(
                "• " + (f"@{channels[c].username}" if c in channels and channels[c].username
                        else channels[c].title if c in channels else str(c))
                for c in chat_ids
            )

        if check.missing:
            text = t(lang, "join.subscribe", channels=names(check.missing))
        else:
            logger.warning("Giveaway #%s: cannot verify channels %s", giveaway.id, check.unknown)
            text = t(lang, "join.cannot_verify", channels=names(check.unknown))
        await callback.answer(truncate(text), show_alert=True)
        return

    if not await crud.add_participant(session, giveaway.id, user.id, user.username):
        await callback.answer(t(lang, "join.already"), show_alert=True)
        return

    await callback.answer(t(lang, "join.ok"), show_alert=True)
    counter_updater.request(bot, giveaway.id)
