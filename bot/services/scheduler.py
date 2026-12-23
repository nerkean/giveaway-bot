"""Планировщик: автозавершение розыгрышей, выбор и переигровка победителей."""
import asyncio
import logging
import random
import secrets
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta, timezone
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Draw, Giveaway, GiveawayStatus, Participant, Stage
from bot.i18n import t
from bot.keyboards.inline import manage_link_kb
from bot.services import fairness
from bot.services.billing import sync_transactions
from bot.services.giveaway_post import (
    edit_post,
    publish_reroll,
    publish_results,
    render_post,
    resolve_channel_refs,
)
from bot.services.golden import send_reminders
from bot.services.insight import update_insights
from bot.services.notify import send_letter, send_result_letters
from bot.services.subscription import check_subscriptions
from bot.utils import mascot
from bot.utils.telegram import CAPTION_MAX_LEN, post_link, user_mention, visible_len
from bot.utils.time import fmt_dt, utcnow

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=timezone.utc)
_rng = random.SystemRandom()

# Пауза между проверками кандидатов, чтобы не упереться в лимиты getChatMember.
CHECK_DELAY = 0.05
# Если над завершением столько времени никто не работал, оно оборвалось и его можно подхватить.
LEASE = timedelta(minutes=2)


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


async def _prepare_draw(bot: Bot, giveaway: Giveaway) -> Draw:
    """Замораживает список билетов и получает число маяка. Повторный вызов продолжает с того же места."""
    async with session_maker() as session:
        draw = await crud.get_draw(session, giveaway.id)
        if draw is None:
            # Время закрытия, а не «сейчас»: иначе перезапусками можно было бы подбирать удобный раунд.
            closed_at = min(giveaway.end_at, utcnow())
            draw = await crud.freeze_tickets(session, giveaway.id, closed_at, fairness.round_after(closed_at))
    if draw.randomness:
        return draw
    randomness: str
    signature: str | None
    try:
        beacon = await fairness.fetch_beacon(draw.beacon_round)
        randomness, signature = beacon.randomness, beacon.signature
    except fairness.BeaconUnavailable:
        if utcnow() - draw.frozen_at < fairness.GIVE_UP_AFTER:
            raise
        logger.error("drand is unavailable, giveaway #%s is drawn with the bot's own randomness", giveaway.id)
        randomness, signature = secrets.token_hex(32), None
    async with session_maker() as session:
        return await crud.save_beacon(session, giveaway.id, randomness, signature)


Picked = tuple[Participant, str]  # человек и билет, который выиграл


async def _walk(bot: Bot, giveaway: Giveaway, draw: Draw, count: int) -> tuple[list[Picked], dict[str, str]]:
    """Идёт по очереди билетов и берёт первых `count` подписанных. Уже выбранных и пройденных пропускает.

    У одного человека билетов может быть несколько (за друзей), но приз он получит только один.
    Если подписку проверить не удалось (проблема у бота), человека не штрафуем.
    """
    assert draw.randomness
    done = {*draw.winners, *draw.passed}
    chosen = [*draw.winners, *(ticket for ticket, reason in draw.passed.items() if reason == "replaced")]
    async with session_maker() as session:
        people = await crud.participants_by_tickets(session, giveaway.id, chosen)
    taken = {person.user_tg_id for person in people.values()}
    lost: set[int] = set()  # уже проверили: не подписан
    queue = [ticket for ticket in fairness.draw_order(draw.tickets, draw.randomness) if ticket not in done]
    winners: list[Picked] = []
    passed: dict[str, str] = {}
    for start in range(0, len(queue), 200):
        batch = queue[start:start + 200]
        async with session_maker() as session:
            people = await crud.participants_by_tickets(session, giveaway.id, batch)
        for ticket in batch:
            if len(winners) >= count:
                return winners, passed
            participant = people.get(ticket)
            if participant is None:
                passed[ticket] = "gone"  # человек удалил свои данные
                continue
            if participant.user_tg_id in taken:
                passed[ticket] = "again"
                continue
            if participant.user_tg_id not in lost:
                check = await check_subscriptions(bot, participant.user_tg_id, giveaway.required_channels)
                await asyncio.sleep(CHECK_DELAY)
                if not check.missing:
                    winners.append((participant, ticket))
                    taken.add(participant.user_tg_id)
                    continue
                lost.add(participant.user_tg_id)
            passed[ticket] = "unsubscribed"
    return winners, passed


async def _random_eligible(bot: Bot, giveaway: Giveaway) -> Participant | None:
    """Замена победителя в розыгрыше, который подвела прежняя версия бота (без протокола)."""
    async with session_maker() as session:
        pool = await crud.list_participants(session, giveaway.id, only_non_winners=True)
    _rng.shuffle(pool)
    for participant in pool:
        if not (await check_subscriptions(bot, participant.user_tg_id, giveaway.required_channels)).missing:
            return participant
        await asyncio.sleep(CHECK_DELAY)
    return None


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


@asynccontextmanager
async def _working_on(giveaway_id: int) -> AsyncIterator[None]:
    """Пока идёт работа, обновляет отметку в БД, чтобы розыгрыш не подхватил кто-то ещё."""

    async def beat() -> None:
        while True:
            await asyncio.sleep(LEASE.total_seconds() / 4)
            try:
                async with session_maker() as session:
                    await crud.touch_stage(session, giveaway_id)
            except Exception as error:  # база моргнула: попробуем на следующем круге
                logger.warning("Cannot refresh the stage of giveaway #%s: %s", giveaway_id, error)

    task = asyncio.create_task(beat())
    try:
        yield
    finally:
        task.cancel()


async def finish_giveaway(bot: Bot, giveaway_id: int) -> FinishResult | None:
    """Подводит итоги. None — если розыгрыш уже не активен (завершён кем-то ещё).

    Каждый шаг отмечается в БД (Giveaway.stage). Если бот перезапустили или Telegram не ответил,
    resume_unfinished продолжит с этого шага: победители не перевыбираются, итоги не теряются.
    """
    async with session_maker() as session:
        if not await crud.begin_finish(session, giveaway_id):
            logger.info("Giveaway #%s is not active anymore, skip finishing", giveaway_id)
            return None
    return await _complete(bot, giveaway_id)


async def _complete(bot: Bot, giveaway_id: int) -> FinishResult | None:
    """Доводит завершённый розыгрыш до конца с того шага, на котором он остановился."""
    try:
        async with _working_on(giveaway_id):
            return await _complete_steps(bot, giveaway_id)
    except Exception:
        logger.exception("Giveaway #%s is not finished yet, will retry", giveaway_id)
        raise


async def _complete_steps(bot: Bot, giveaway_id: int) -> FinishResult | None:
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None or giveaway.stage is None:
        return None

    if giveaway.stage == Stage.DRAWING:
        draw = await _prepare_draw(bot, giveaway)
        picked, passed = await _walk(bot, giveaway, draw, giveaway.winners_count)
        disqualified = sum(reason == "unsubscribed" for reason in passed.values())
        async with session_maker() as session:
            if not await crud.save_draw(
                session, giveaway_id, [person.user_tg_id for person, _ in picked], disqualified,
                [ticket for _, ticket in picked], passed,
            ):
                logger.info("Giveaway #%s was drawn by another process", giveaway_id)
                return None
            giveaway = await crud.get_giveaway(session, giveaway_id)
        assert giveaway is not None

    async with session_maker() as session:
        winners = await crud.list_winners(session, giveaway_id)
        total = await crud.count_participants(session, giveaway_id)
        username = await _channel_username(session, giveaway)
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    result = FinishResult(giveaway, total, winners, giveaway.disqualified, post_updated=True)

    if giveaway.stage == Stage.POSTING:
        result.post_updated, giveaway.results_message_id = await publish_results(
            bot, giveaway, refs, username, winners, total
        )
        async with session_maker() as session:
            await crud.update_giveaway(
                session, giveaway_id, stage=Stage.LETTERS, stage_at=utcnow(),
                results_message_id=giveaway.results_message_id,
            )
        logger.info("Giveaway #%s finished: participants=%s winners=%s disqualified=%s",
                    giveaway_id, total, len(winners), giveaway.disqualified)
        await _notify_owner(bot, giveaway.owner_tg_id, _summary(result), giveaway.id, giveaway.lang or "ru",
                            "win" if winners else "sad")

    assert giveaway.message_id is not None
    link = post_link(giveaway.channel_id, giveaway.results_message_id or giveaway.message_id, username)
    _in_background(_send_letters(bot, giveaway_id, link))  # итоги в канале не ждут личных сообщений
    return result


def _summary(result: FinishResult) -> str:
    giveaway = result.giveaway
    lang = giveaway.lang or "ru"
    text = t(
        lang, "finish.summary",
        id=giveaway.id, time=fmt_dt(utcnow()), participants=result.participants, disqualified=result.disqualified,
        winners="\n".join(
            f"{i}. {user_mention(w.user_tg_id, w.username, lang)}" for i, w in enumerate(result.winners, 1)
        ) or t(lang, "finish.no_winners"),
    )
    return text if result.post_updated else text + t(lang, "finish.post_not_updated")


async def _send_letters(bot: Bot, giveaway_id: int, link: str) -> None:
    async with _working_on(giveaway_id):
        await send_result_letters(bot, giveaway_id, link)
    async with session_maker() as session:
        await crud.update_giveaway(session, giveaway_id, stage=None, stage_at=None)


_tasks: set[asyncio.Task[Any]] = set()  # держим ссылки, чтобы задачи не собрал GC


def _in_background(work: Coroutine[Any, Any, Any]) -> None:
    async def run() -> None:
        try:
            await work
        except Exception as error:  # подробности уже в логе; к розыгрышу вернётся resume_unfinished
            logger.warning("Background work stopped: %s", error)

    task = asyncio.create_task(run())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def resume_unfinished(bot: Bot) -> None:
    """Раз в минуту доделывает то, что оборвалось: перезапуск, сбой базы или Telegram."""
    async with session_maker() as session:
        for giveaway_id in await crud.claim_unfinished(session, utcnow() - LEASE):
            logger.info("Resuming giveaway #%s", giveaway_id)
            _in_background(_complete(bot, giveaway_id))
    try:
        await send_reminders(bot)
    except Exception:  # напоминание не должно мешать итогам
        logger.exception("Cannot send reminders")
    async with session_maker() as session:
        # Таймер мог сработать, когда база была недоступна, — тогда розыгрыш остался активным.
        for giveaway in await crud.list_active_giveaways(session):
            if giveaway.message_id and giveaway.end_at < utcnow() - LEASE:
                _in_background(finish_giveaway(bot, giveaway.id))


async def housekeeping(bot: Bot) -> None:
    """Сверка оплат и анализ. Сбой одного не мешает другому; повторим при следующем запуске."""
    for name, work in (("payments", sync_transactions), ("insights", update_insights)):
        try:
            await work(bot)
        except TelegramNetworkError as error:
            logger.warning("Housekeeping (%s) is postponed: %s", name, error)
        except Exception:
            logger.exception("Housekeeping failed: %s", name)


def start_scheduler(bot: Bot) -> None:
    scheduler.add_job(housekeeping, "interval", minutes=10, args=[bot], id="housekeeping", replace_existing=True,
                      next_run_time=utcnow() + timedelta(seconds=20))
    scheduler.add_job(resume_unfinished, "interval", minutes=1, args=[bot], id="resume_unfinished", replace_existing=True)
    scheduler.start()


async def close_background() -> None:
    """При остановке прерываем фоновую работу: после запуска она продолжится с того же места."""
    tasks = list(_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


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
    """Передаёт приз следующему подписанному участнику по той же очереди билетов.

    None — подходящих больше нет, ничего не меняется.
    """
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.FINISHED or giveaway.is_drawing:
            raise ValueError("not_finished")
        winners = await crud.list_winners(session, giveaway_id)
        old_winner = next((w for w in winners if w.user_tg_id == old_winner_tg_id), None)
        if old_winner is None:
            raise ValueError("not_a_winner")
        draw = await crud.get_draw(session, giveaway_id)

    new_winner: Participant | None
    if draw is None:
        new_winner = await _random_eligible(bot, giveaway)
    else:
        picked, passed = await _walk(bot, giveaway, draw, 1)
        new_winner = picked[0][0] if picked else None
        if picked:
            async with session_maker() as session:
                holders = await crud.participants_by_tickets(session, giveaway_id, draw.winners)
            old_ticket = next(ticket for ticket, p in holders.items() if p.user_tg_id == old_winner_tg_id)
            draw.passed = {**draw.passed, **passed, old_ticket: "replaced"}
            draw.winners = [picked[0][1] if ticket == old_ticket else ticket for ticket in draw.winners]
    if new_winner is None:
        return None

    async with session_maker() as session:
        await crud.replace_winner(session, giveaway_id, old_winner_tg_id, new_winner.user_tg_id, draw)
        winners = await crud.list_winners(session, giveaway_id)
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)

        username = await _channel_username(session, giveaway)
        participants = await crud.count_participants(session, giveaway_id)

    results_id = giveaway.results_message_id
    if results_id:
        await publish_reroll(bot, giveaway, old_winner, new_winner, winners, participants)
    else:  # розыгрыш завершён прежней версией бота: итоги ещё внутри поста
        try:
            _, results_id = await publish_results(bot, giveaway, refs, username, winners, participants)
        except TelegramAPIError as error:
            logger.warning("Cannot publish results of giveaway #%s: %s", giveaway_id, error)
        if results_id:
            async with session_maker() as session:
                await crud.update_giveaway(session, giveaway_id, results_message_id=results_id)
    assert giveaway.message_id is not None
    link = post_link(giveaway.channel_id, results_id or giveaway.message_id, username)
    for person, mood, key in ((new_winner, "win", "letter.won"), (old_winner, "sad", "letter.replaced")):
        if person.notify_lang:
            _in_background(send_letter(bot, person.user_tg_id, person.notify_lang, mood, key, link))
    logger.info("Giveaway #%s: winner %s replaced by %s", giveaway_id, old_winner_tg_id, new_winner.user_tg_id)
    return new_winner
