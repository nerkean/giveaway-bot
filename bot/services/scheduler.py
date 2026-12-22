"""Планировщик: автозавершение розыгрышей, выбор и переигровка победителей."""
import asyncio
import logging
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant
from bot.i18n import t
from bot.keyboards.inline import manage_link_kb
from bot.services.giveaway_post import (
    edit_post,
    publish_reroll,
    publish_results,
    render_post,
    resolve_channel_refs,
)
from bot.services.notify import send_letters
from bot.services.subscription import check_subscriptions
from bot.utils import mascot
from bot.utils.telegram import CAPTION_MAX_LEN, post_link, user_mention, visible_len
from bot.utils.time import fmt_dt, utcnow

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=timezone.utc)
_rng = random.SystemRandom()

# Пауза между проверками кандидатов, чтобы не упереться в лимиты getChatMember.
CHECK_DELAY = 0.05


@dataclass(slots=True)
class FinishResult:
    giveaway: Giveaway
    participants: int
    winners: list[Participant]
    disqualified: int
    post_updated: bool


def _job_id(giveaway_id: int) -> str:
    return f"giveaway_finish:{giveaway_id}"


def schedule_finish(bot: Bot, giveaway: Giveaway, delay_seconds: float = 1.0) -> None:
    """Ставит (или переставляет) задачу завершения. Просроченные — запускаются почти сразу."""
    run_at = max(giveaway.end_at, utcnow() + timedelta(seconds=delay_seconds))
    scheduler.add_job(
        finish_giveaway,
        trigger="date",
        run_date=run_at,
        id=_job_id(giveaway.id),
        replace_existing=True,
        misfire_grace_time=None,  # выполнить, даже если цикл событий был занят
        kwargs={"bot": bot, "giveaway_id": giveaway.id},
    )


def unschedule(giveaway_id: int) -> None:
    try:
        scheduler.remove_job(_job_id(giveaway_id))
    except JobLookupError:
        pass


async def restore_jobs(bot: Bot) -> int:
    """Восстанавливает задачи после перезапуска.

    Задачи APScheduler живут в памяти, поэтому источник истины — БД: все
    розыгрыши в статусе active ставятся заново. Те, чьё время уже прошло
    (бот был выключен), завершаются сразу с разносом в 2 секунды, чтобы
    не выстрелить пачкой запросов в Telegram. Розыгрыши без message_id
    (сбой во время публикации) помечаются отменёнными.
    """
    restored = 0
    overdue = 0
    async with session_maker() as session:
        for giveaway in await crud.list_active_giveaways(session):
            if giveaway.message_id is None:
                await crud.change_status(session, giveaway.id, GiveawayStatus.ACTIVE, GiveawayStatus.CANCELLED)
                logger.warning("Giveaway #%s was never published, marked as cancelled", giveaway.id)
                continue
            if giveaway.end_at <= utcnow():
                overdue += 1
                schedule_finish(bot, giveaway, delay_seconds=2.0 * overdue)
            else:
                schedule_finish(bot, giveaway)
            restored += 1
    logger.info("Restored %s giveaway jobs (%s overdue)", restored, overdue)
    return restored


async def _pick_eligible(
    bot: Bot, candidates: Sequence[Participant], required: Sequence[int], count: int
) -> tuple[list[Participant], int]:
    """Случайно выбирает `count` победителей, повторно проверяя подписку.

    Перемешиваем всех кандидатов и идём по порядку, пока не наберём нужное
    число подписанных. Это эквивалентно «отфильтровать всех и сделать sample»,
    но требует проверок только для просмотренных кандидатов, а не для всех.
    Если подписку проверить не удалось (UNKNOWN — проблема у бота), кандидата
    не штрафуем.
    """
    pool = list(candidates)
    _rng.shuffle(pool)
    winners: list[Participant] = []
    disqualified = 0
    for participant in pool:
        if len(winners) >= count:
            break
        check = await check_subscriptions(bot, participant.user_tg_id, required)
        if check.missing:
            disqualified += 1
        else:
            winners.append(participant)
        await asyncio.sleep(CHECK_DELAY)
    return winners, disqualified


async def _notify_owner(bot: Bot, owner_tg_id: int, text: str, giveaway_id: int, lang: str, mood: str) -> None:
    try:
        if visible_len(text) <= CAPTION_MAX_LEN:
            await mascot.send(bot, owner_tg_id, mood, text, manage_link_kb(lang, giveaway_id))
        else:
            await bot.send_message(owner_tg_id, text, reply_markup=manage_link_kb(lang, giveaway_id))
    except TelegramAPIError as error:
        logger.warning("Cannot notify owner %s: %s", owner_tg_id, error)


async def _channel_username(session: AsyncSession, giveaway: Giveaway) -> str | None:
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)
    return channel.username if channel else None


async def finish_giveaway(bot: Bot, giveaway_id: int) -> FinishResult | None:
    """Подводит итоги. None — если розыгрыш уже не активен (завершён кем-то ещё)."""
    try:
        async with session_maker() as session:
            if not await crud.change_status(session, giveaway_id, GiveawayStatus.ACTIVE, GiveawayStatus.FINISHED):
                logger.info("Giveaway #%s is not active anymore, skip finishing", giveaway_id)
                return None
            giveaway = await crud.get_giveaway(session, giveaway_id)
            assert giveaway is not None
            participants = await crud.list_participants(session, giveaway_id)

        winners, disqualified = await _pick_eligible(
            bot, participants, giveaway.required_channels, giveaway.winners_count
        )

        async with session_maker() as session:
            await crud.mark_winners(session, giveaway_id, [w.user_tg_id for w in winners])
            await crud.wipe_signals(session, giveaway_id)
            refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)

            username = await _channel_username(session, giveaway)

        post_updated, results_id = await publish_results(bot, giveaway, refs, username, winners, len(participants))
        if results_id:
            async with session_maker() as session:
                await crud.update_giveaway(session, giveaway_id, results_message_id=results_id)

        logger.info(
            "Giveaway #%s finished: participants=%s winners=%s disqualified=%s",
            giveaway_id, len(participants), len(winners), disqualified,
        )

        lang = giveaway.lang or "ru"
        winners_text = (
            "\n".join(f"{i}. {user_mention(w.user_tg_id, w.username, lang)}" for i, w in enumerate(winners, 1))
            or t(lang, "finish.no_winners")
        )
        summary = t(
            lang, "finish.summary",
            id=giveaway.id, time=fmt_dt(utcnow()), participants=len(participants),
            disqualified=disqualified, winners=winners_text,
        )
        if not post_updated:
            summary += t(lang, "finish.post_not_updated")
        won = {w.user_tg_id for w in winners}
        assert giveaway.message_id is not None
        send_letters(
            bot,
            [(p.user_tg_id, p.notify_lang, *(("win", "letter.won") if p.user_tg_id in won else ("hero", "letter.lost")))
             for p in participants if p.notify_lang],
            post_link(giveaway.channel_id, results_id or giveaway.message_id, username),
        )
        await _notify_owner(bot, giveaway.owner_tg_id, summary, giveaway.id, lang, "win" if winners else "sad")

        return FinishResult(giveaway, len(participants), winners, disqualified, post_updated)
    except Exception:
        logger.exception("Failed to finish giveaway #%s", giveaway_id)
        raise


async def finish_now(bot: Bot, giveaway_id: int) -> FinishResult | None:
    unschedule(giveaway_id)
    return await finish_giveaway(bot, giveaway_id)


async def cancel_giveaway(bot: Bot, giveaway_id: int) -> bool:
    async with session_maker() as session:
        if not await crud.change_status(session, giveaway_id, GiveawayStatus.ACTIVE, GiveawayStatus.CANCELLED):
            return False
        await crud.wipe_signals(session, giveaway_id)
        giveaway = await crud.get_giveaway(session, giveaway_id)
        assert giveaway is not None
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    unschedule(giveaway_id)
    bot_username = (await bot.me()).username or ""
    await edit_post(bot, giveaway, render_post(giveaway, refs, bot_username))
    logger.info("Giveaway #%s cancelled by owner", giveaway_id)
    return True


async def reroll_winner(bot: Bot, giveaway_id: int, old_winner_tg_id: int) -> Participant | None:
    """Заменяет победителя случайным подписанным участником.

    Старый победитель удаляется из участников (дисквалифицирован). Если
    подходящих кандидатов нет — ничего не меняется и возвращается None.
    """
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.FINISHED:
            raise ValueError("not_finished")
        winners = await crud.list_winners(session, giveaway_id)
        old_winner = next((w for w in winners if w.user_tg_id == old_winner_tg_id), None)
        if old_winner is None:
            raise ValueError("not_a_winner")
        candidates = await crud.list_participants(session, giveaway_id, only_non_winners=True)

    picked, _ = await _pick_eligible(bot, candidates, giveaway.required_channels, 1)
    if not picked:
        return None
    new_winner = picked[0]

    async with session_maker() as session:
        await crud.replace_winner(session, giveaway_id, old_winner_tg_id, new_winner.user_tg_id)
        winners = await crud.list_winners(session, giveaway_id)
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)

        username = await _channel_username(session, giveaway)
        participants = await crud.count_participants(session, giveaway_id)

    results_id = giveaway.results_message_id
    if results_id:
        await publish_reroll(bot, giveaway, old_winner, new_winner, winners, participants)
    else:  # розыгрыш завершён прежней версией бота: итоги ещё внутри поста
        _, results_id = await publish_results(bot, giveaway, refs, username, winners, participants)
        if results_id:
            async with session_maker() as session:
                await crud.update_giveaway(session, giveaway_id, results_message_id=results_id)
    assert giveaway.message_id is not None
    letters = [(new_winner, "win", "letter.won"), (old_winner, "sad", "letter.replaced")]
    send_letters(
        bot, [(p.user_tg_id, p.notify_lang, mood, key) for p, mood, key in letters if p.notify_lang],
        post_link(giveaway.channel_id, results_id or giveaway.message_id, username),
    )
    logger.info("Giveaway #%s: winner %s replaced by %s", giveaway_id, old_winner_tg_id, new_winner.user_tg_id)
    return new_winner
