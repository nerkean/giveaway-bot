"""Планировщик: автозавершение розыгрышей, выбор и переигровка победителей."""
import asyncio
import html
import logging
import random
import secrets
from collections.abc import AsyncIterator, Coroutine, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
)
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database import gifts as gift_db
from bot.database.engine import session_maker
from bot.database.models import (
    Channel,
    Draw,
    Giveaway,
    GiveawayStatus,
    Mode,
    Participant,
    Stage,
)
from bot.i18n import t
from bot.keyboards.inline import claim_kb, manage_link_kb
from bot.services import fairness, gifts, invites, live, play
from bot.services.billing import release_credit, remind_years, sync_transactions
from bot.services.giveaway_post import (
    edit_post,
    edit_results,
    join_link,
    prize_for,
    publish_partner_results,
    publish_results,
    render_post,
    reply_in_channel,
    reroll_text,
    resolve_channel_refs,
)
from bot.services.golden import send_reminders
from bot.services.insight import update_insights
from bot.services.notify import (
    send_letter,
    send_result_letters,
    send_winner_letter,
)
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


def schedule_publish(bot: Bot, giveaway: Giveaway) -> None:
    """Точный таймер выхода поста. Если он пропадёт (перезапуск), пост заметит ежеминутная проверка."""
    assert giveaway.publish_at is not None
    scheduler.add_job(
        _launch, trigger="date", run_date=max(giveaway.publish_at, utcnow() + timedelta(seconds=1)),
        id=f"giveaway_publish:{giveaway.id}", replace_existing=True, misfire_grace_time=None,
        kwargs={"bot": bot, "giveaway_id": giveaway.id},
    )


async def _launch(bot: Bot, giveaway_id: int) -> None:
    from bot.services import planner

    await planner.launch(bot, giveaway_id)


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
    не выстрелить пачкой запросов в Telegram.
    """
    restored = 0
    overdue = 0
    async with session_maker() as session:
        for giveaway in await crud.list_active_giveaways(session):
            if giveaway.message_id is None:
                continue  # публикуется прямо сейчас или сбой: разберётся drop_unpublished
            if giveaway.end_at <= utcnow():
                overdue += 1
                schedule_finish(bot, giveaway, delay_seconds=2.0 * overdue)
            else:
                schedule_finish(bot, giveaway)
            restored += 1
        for giveaway in await crud.list_scheduled(session):
            schedule_publish(bot, giveaway)
    logger.info("Restored %s giveaway jobs (%s overdue)", restored, overdue)
    return restored


async def _prepare_draw(bot: Bot, giveaway: Giveaway) -> Draw:
    """Замораживает список билетов и получает число маяка. Повторный вызов продолжает с того же места."""
    async with session_maker() as session:
        draw = await crud.get_draw(session, giveaway.id)
        if draw is None:
            # Время закрытия, а не «сейчас»: иначе перезапусками можно было бы подбирать удобный раунд.
            closed_at = min(giveaway.end_at, utcnow())
            draw = await crud.freeze_tickets(
                session, giveaway.id, closed_at, fairness.round_after(closed_at), await play.final_scores(session, giveaway))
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
    chosen = [*draw.winners, *(ticket for ticket, reason in draw.passed.items() if reason in ("replaced", "silent"))]
    async with session_maker() as session:
        people = await crud.participants_by_tickets(session, giveaway.id, chosen)
    taken = {person.user_tg_id for person in people.values()}
    lost: set[int] = set()  # уже проверили: не подписан
    order = fairness.draw_order(draw.tickets, draw.randomness, draw.scores, most=giveaway.mode == Mode.CONTEST)
    queue = [ticket for ticket in order if ticket not in done]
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


async def notify_owner(bot: Bot, owner_tg_id: int, text: str, giveaway_id: int, lang: str, mood: str) -> None:
    try:
        if visible_len(text) <= CAPTION_MAX_LEN:
            await mascot.send(bot, owner_tg_id, mood, text, manage_link_kb(lang, giveaway_id))
        else:
            await bot.send_message(owner_tg_id, text, reply_markup=manage_link_kb(lang, giveaway_id))
    except TelegramAPIError as error:
        logger.warning("Cannot notify owner %s: %s", owner_tg_id, error)


async def _channel(session: AsyncSession, giveaway: Giveaway) -> Channel | None:
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    return channels.get(giveaway.channel_id)


def results_link(giveaway: Giveaway, channel: Channel | None) -> str:
    assert giveaway.message_id is not None
    return post_link(
        giveaway.channel_id, giveaway.results_message_id or giveaway.message_id, channel.username if channel else None)


def claim_deadline(giveaway: Giveaway) -> datetime | None:
    """До какого времени новому победителю нужно нажать «Забираю!»."""
    if not giveaway.claim_hours or not settings.public_url:  # подтверждение живёт в приложении
        return None
    return utcnow().replace(second=0, microsecond=0) + timedelta(hours=giveaway.claim_hours, minutes=1)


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

    if giveaway.live and giveaway.stage == Stage.POSTING:  # сначала показ для зрителей, потом итоги в канале
        async with session_maker() as session:
            winners = await crud.list_winners(session, giveaway_id)
        await live.hold_show(giveaway, winners)

    async with session_maker() as session:
        if giveaway.stage == Stage.POSTING and (until := claim_deadline(giveaway)):
            await crud.start_claims(session, giveaway_id, until)
        winners = await crud.list_winners(session, giveaway_id)
        total = await crud.count_participants(session, giveaway_id)
        channel = await _channel(session, giveaway)
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    result = FinishResult(giveaway, total, winners, giveaway.disqualified, post_updated=True)

    if giveaway.stage == Stage.POSTING:
        published = await publish_results(bot, giveaway, refs, channel, winners, total)
        result.post_updated, giveaway.results_message_id = published.post_updated, published.message_id
        async with session_maker() as session:
            await crud.update_giveaway(
                session, giveaway_id, stage=Stage.LETTERS, stage_at=utcnow(),
                results_message_id=published.message_id, results_photo=published.photo,
            )
        logger.info("Giveaway #%s finished: participants=%s winners=%s disqualified=%s",
                    giveaway_id, total, len(winners), giveaway.disqualified)
        await notify_owner(bot, giveaway.owner_tg_id, _summary(result), giveaway.id, giveaway.lang or "ru",
                            "win" if winners else "sad")

    _in_background(_send_letters(bot, giveaway_id, results_link(giveaway, channel)))  # итоги в канале не ждут писем
    return result


def winners_list(giveaway: Giveaway, winners: Sequence[Participant]) -> str:
    """«1. @имя — приз» для сообщений организатору."""
    lang = giveaway.lang or "ru"
    lines = []
    for number, winner in enumerate(winners, start=1):
        prize = prize_for(giveaway, winner.place or number)
        lines.append(f"{winner.place or number}. {user_mention(winner.user_tg_id, winner.username, lang)}"
                     + (f" — {html.escape(prize)}" if prize else ""))
    return "\n".join(lines)


def _summary(result: FinishResult) -> str:
    giveaway = result.giveaway
    lang = giveaway.lang or "ru"
    text = t(
        lang, "finish.summary",
        id=giveaway.id, time=fmt_dt(utcnow(), giveaway.tz, lang), participants=result.participants,
        disqualified=result.disqualified, winners=winners_list(giveaway, result.winners) or t(lang, "finish.no_winners"),
    )
    if result.winners and result.winners[0].claim_until:
        text += t(lang, "finish.claim", time=t(lang, f"claim.{giveaway.claim_hours}"))
    return text if result.post_updated else text + t(lang, "finish.post_not_updated")


async def _send_letters(bot: Bot, giveaway_id: int, link: str) -> None:
    async with _working_on(giveaway_id):
        await publish_partner_results(bot, giveaway_id)
        async with session_maker() as session:
            giveaway, winners = await crud.get_giveaway(session, giveaway_id), await crud.list_winners(session, giveaway_id)
        if giveaway:
            await gifts.after_draw(bot, giveaway, winners)
            await invites.reward(bot, giveaway)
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
    async with session_maker() as session:
        # Таймер мог сработать, когда база была недоступна, — тогда розыгрыш остался активным.
        for giveaway in await crud.list_active_giveaways(session):
            if giveaway.message_id and giveaway.end_at < utcnow() - LEASE:
                _in_background(finish_giveaway(bot, giveaway.id))
    # Не вверху файла: они сами пользуются планировщиком.
    from bot.services import instant, planner, prizes, team

    for name, work in (("plan", planner.publish_due), ("live", live.call_viewers), ("instant", instant.open_forgotten),
                       ("gathering", team.expire), ("unpublished", planner.drop_unpublished),
                       ("reminders", send_reminders), ("announcements", announce_missed), ("claims", prizes.expire_claims)):
        try:
            await work(bot)
        except TelegramNetworkError as error:
            logger.warning("Minute job (%s) is postponed: %s", name, error)
        except Exception:  # одна неудача не мешает остальному
            logger.exception("Minute job failed: %s", name)


async def housekeeping(bot: Bot) -> None:
    """Сверка оплат, анализ и вопросы победителям. Сбой одного не мешает другому; повторим при следующем запуске."""
    from bot.services import afisha, backup, brand, prizes

    for name, work in (("payments", sync_transactions), ("insights", update_insights), ("delivery", prizes.ask_delivery),
                       ("gifts", gifts.settle), ("digest", afisha.send_digest), ("logos", brand.sweep),
                       ("years", remind_years), ("backup", backup.nightly)):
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


def finish_in_background(bot: Bot, giveaway_id: int) -> None:
    unschedule(giveaway_id)
    _in_background(finish_giveaway(bot, giveaway_id))


async def cancel_giveaway(bot: Bot, giveaway_id: int) -> bool:
    async with session_maker() as session:
        if await crud.change_status(session, giveaway_id, GiveawayStatus.SCHEDULED, GiveawayStatus.CANCELLED) \
                or await crud.change_status(session, giveaway_id, GiveawayStatus.GATHERING, GiveawayStatus.CANCELLED):
            giveaway = await crud.get_giveaway(session, giveaway_id)
            assert giveaway is not None
            await release_credit(session, giveaway)  # поста не было — золотой пост возвращается владельцу
            logger.info("Scheduled giveaway #%s cancelled by owner", giveaway_id)
            await gifts.refund(bot, giveaway)
            return True
        if not await crud.change_status(session, giveaway_id, GiveawayStatus.ACTIVE, GiveawayStatus.CANCELLED):
            return False
        await crud.wipe_signals(session, giveaway_id)
        giveaway = await crud.get_giveaway(session, giveaway_id)
        assert giveaway is not None
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
    unschedule(giveaway_id)
    bot_username = (await bot.me()).username or ""
    await edit_post(bot, giveaway, render_post(giveaway, refs, bot_username))
    await gifts.refund(bot, giveaway)
    logger.info("Giveaway #%s cancelled by owner", giveaway_id)
    return True


# ---------------------------------------------------------------- замена победителей


async def replace_winners(
    bot: Bot, giveaway_id: int, old_ids: Sequence[int], *, silent: bool = False
) -> list[tuple[Participant, Participant]]:
    """Передаёт призы следующим подписанным участникам по той же очереди билетов: [(прежний, новый), …].

    Пар может быть меньше, чем просили, если подходящих участников больше нет: остальные победители не меняются.
    silent — прежние не забрали приз вовремя. ValueError — менять нельзя (ключ причины).
    """
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or giveaway.status != GiveawayStatus.FINISHED or giveaway.is_drawing:
            raise ValueError("not_finished")
        olds = [w for w in await crud.list_winners(session, giveaway_id) if w.user_tg_id in set(old_ids)]
        if len(olds) != len(set(old_ids)):
            raise ValueError("not_a_winner")
        for old in olds:  # подарок уже у человека или в пути: передать его другому нельзя
            if giveaway.gifts and old.place and not await gift_db.drop_waiting(session, giveaway_id, old.place):
                raise ValueError("gift_sent")
        draw = await crud.get_draw(session, giveaway_id)

    if draw is None:  # розыгрыш подвела прежняя версия бота, без протокола
        someone = await _random_eligible(bot, giveaway)
        pairs = [(olds[0], someone)] if someone else []
    else:
        picked, passed = await _walk(bot, giveaway, draw, len(olds))
        pairs = [(old, new) for old, (new, _) in zip(olds, picked, strict=False)]
        async with session_maker() as session:
            holders = await crud.participants_by_tickets(session, giveaway_id, draw.winners)
        ticket_of = {person.user_tg_id: ticket for ticket, person in holders.items()}
        swaps = [[ticket_of[old.user_tg_id], ticket] for (old, _), (_, ticket) in zip(pairs, picked, strict=False)]
        new_of = {before: after for before, after in swaps}
        draw.passed = {**draw.passed, **passed, **{before: "silent" if silent else "replaced" for before in new_of}}
        draw.winners = [new_of.get(ticket, ticket) for ticket in draw.winners]
        draw.swaps = [*(draw.swaps or []), *swaps]
    if not pairs:
        return []

    codes = giveaway.codes
    if codes:  # прежний победитель уже видел свой промокод: новому его не показываем
        seen = {old.place for old, _ in pairs if old.claimed_at}
        codes = [None if place in seen else code for place, code in enumerate(codes, start=1)]
    async with session_maker() as session:
        if not await crud.apply_swaps(
            session, giveaway, pairs, draw, silent=silent, claim_until=claim_deadline(giveaway), codes=codes,
        ):
            raise ValueError("changed")
    for old, new in pairs:
        logger.info("Giveaway #%s: winner %s replaced by %s", giveaway_id, old.user_tg_id, new.user_tg_id)
    try:
        await announce_swaps(bot, giveaway_id)
    except TelegramAPIError as error:  # замена уже записана, а рассказать о ней попробуем через пару минут
        logger.warning("Cannot announce the new winners of giveaway #%s: %s", giveaway_id, error)
    return pairs


async def reroll_winner(bot: Bot, giveaway_id: int, old_winner_tg_id: int) -> Participant | None:
    """Организатор меняет одного победителя. None — подходящих больше нет, ничего не меняется."""
    pairs = await replace_winners(bot, giveaway_id, [old_winner_tg_id])
    return pairs[0][1] if pairs else None


async def announce_swaps(bot: Bot, giveaway_id: int) -> None:
    """Рассказывает о заменах: правит сообщение с итогами, пишет в канал и самим победителям."""
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        if giveaway is None or not giveaway.announce:
            return
        winners = await crud.list_winners(session, giveaway_id)
        participants = await crud.count_participants(session, giveaway_id)
        channel = await _channel(session, giveaway)
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
        people: dict[int, Participant] = {}
        for user_id in {user_id for item in giveaway.announce for user_id in item[:2]}:
            # Человек мог успеть удалить свои данные — тогда называем его просто участником.
            people[user_id] = await crud.get_participant(session, giveaway_id, user_id) or Participant(
                giveaway_id=giveaway_id, user_tg_id=user_id)

    if giveaway.results_message_id:
        try:
            await edit_results(bot, giveaway, channel.title if channel else "", winners, participants, redraw=True)
        except TelegramBadRequest as error:
            logger.warning("Cannot edit the results of giveaway #%s: %s", giveaway_id, error.message)
        for silent in (False, True):
            pairs = [(people[old], people[new]) for old, new, quiet in giveaway.announce if bool(quiet) is silent]
            if pairs:
                markup = claim_kb(giveaway.lang or "ru", await join_link(bot, giveaway_id)) if giveaway.claim_hours else None
                await reply_in_channel(bot, giveaway, reroll_text(giveaway, pairs, silent=silent), markup)
    else:  # розыгрыш завершён прежней версией бота: итоги ещё внутри поста
        published = await publish_results(bot, giveaway, refs, channel, winners, participants)
        giveaway.results_message_id = published.message_id
        async with session_maker() as session:
            await crud.update_giveaway(
                session, giveaway_id, results_message_id=published.message_id, results_photo=published.photo)
    async with session_maker() as session:
        await crud.announced(session, giveaway)
    link = results_link(giveaway, channel)
    for old, new, quiet in giveaway.announce:
        _in_background(send_winner_letter(bot, giveaway, people[new], link))
        if people[old].notify_lang:
            key = "letter.missed" if quiet else "letter.replaced"
            _in_background(send_letter(bot, old, people[old].notify_lang or "en", "sad", key, link=link))


async def announce_missed(bot: Bot) -> None:
    """Замены, о которых не вышло рассказать сразу: Telegram не ответил или бота перезапустили."""
    async with session_maker() as session:
        ids = await crud.giveaways_to_announce(session, utcnow() - LEASE)
    for giveaway_id in ids:
        await announce_swaps(bot, giveaway_id)
