"""Что происходит с призом после итогов.

- «Забираю!»: победитель подтверждает приз за время, которое задал организатор. Не успел — приз по той же
  очереди билетов переходит следующему, и так до MAX_ROUNDS раз, чтобы не засыпать канал заменами.
- Промокоды: организатор кладёт их заранее, а победитель видит свой, когда нажимает «Забираю!».
- «Приз уже у тебя?»: через несколько дней спрашиваем победителя. Из ответов складывается репутация
  организатора, которую видят участники его следующих розыгрышей (crud.trust).
"""
import asyncio
import html
import logging
from datetime import timedelta

from aiogram import Bot

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Delivery, Giveaway, Participant
from bot.i18n import t
from bot.keyboards.inline import delivery_kb
from bot.services import gifts
from bot.services.giveaway_post import prize_for, results_updater
from bot.services.notify import prize_code, send_letter
from bot.services.scheduler import notify_owner, replace_winners, winners_list
from bot.utils.telegram import headline, user_mention
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

MAX_ROUNDS = 5
ASK_AFTER = timedelta(days=5)  # когда спросить, дошёл ли приз
ASK_UNTIL = timedelta(days=30)  # позже уже не спрашиваем
COMPLAIN_AFTER = timedelta(days=3)  # раньше «приз не получил» сказать нельзя: его ещё могут вручить
TELL_EACH = 5  # если победителей больше, о каждом «Забираю!» организатору не пишем


async def claim(bot: Bot, giveaway: Giveaway, user_id: int) -> bool:
    """Победитель нажал «Забираю!». False — срок вышел или приз уже у него."""
    async with session_maker() as session:
        winner = await crud.get_participant(session, giveaway.id, user_id)
        if winner is None or not winner.is_winner:
            return False
        code = prize_code(giveaway, winner.place)
        if not await crud.claim_prize(session, giveaway.id, user_id, delivered=code is not None):
            return False
        waiting = [w for w in await crud.list_winners(session, giveaway.id) if w.claimed_at is None]
    await gifts.award(bot, giveaway, winner)
    logger.info("Giveaway #%s: the prize is claimed", giveaway.id)
    if giveaway.results_message_id and giveaway.claim_hours:
        results_updater.request(bot, giveaway.id)
    lang = giveaway.lang or "ru"
    if giveaway.winners_count <= TELL_EACH:
        prize = prize_for(giveaway, winner.place or 1)
        text = t(lang, "claim.taken_code" if code else "claim.taken",
                 name=user_mention(user_id, winner.username, lang), prize=f" «{html.escape(prize)}»" if prize else "")
        await notify_owner(bot, giveaway.owner_tg_id, text, giveaway.id, lang, "win")
    elif not waiting:
        await notify_owner(bot, giveaway.owner_tg_id, t(lang, "claim.all_taken"), giveaway.id, lang, "win")
    return True


async def expire_claims(bot: Bot) -> None:
    """Раз в минуту: призы, которые не забрали вовремя, переходят следующим."""
    async with session_maker() as session:
        ids = await crud.giveaways_with_overdue_claims(session)
    for giveaway_id in ids:
        await _pass_on(bot, giveaway_id)


async def _pass_on(bot: Bot, giveaway_id: int) -> None:
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        winners = await crud.list_winners(session, giveaway_id)
    late = [w for w in winners if w.claimed_at is None and w.claim_until and w.claim_until < utcnow()]
    if giveaway is None or not late:
        return
    pairs: list[tuple[Participant, Participant]] = []
    if giveaway.claim_rounds < MAX_ROUNDS:
        try:
            pairs = await replace_winners(bot, giveaway_id, [w.user_tg_id for w in late], silent=True)
        except ValueError as error:  # в последний миг приз забрали или победителя сменил организатор
            logger.info("Giveaway #%s: the winners have just changed (%s), will check again", giveaway_id, error)
            return
    lang = giveaway.lang or "ru"
    texts = []
    if pairs:
        texts.append(t(lang, "claim.passed", old=winners_list(giveaway, [old for old, _ in pairs]),
                       new="\n".join(user_mention(new.user_tg_id, new.username, lang) for _, new in pairs),
                       time=t(lang, f"claim.{giveaway.claim_hours}")))
    replaced = {old.user_tg_id for old, _ in pairs}
    if left := [w for w in late if w.user_tg_id not in replaced]:
        async with session_maker() as session:
            await crud.lift_deadline(session, giveaway_id, [w.user_tg_id for w in left])
        texts.append(t(lang, "claim.left", names=winners_list(giveaway, left)))
    await notify_owner(bot, giveaway.owner_tg_id, "\n\n".join(texts), giveaway_id, lang, "hero" if pairs else "sad")


async def ask_delivery(bot: Bot) -> None:
    """Спрашивает победителей, получили ли они приз. Каждого — один раз."""
    async with session_maker() as session:
        people = await crud.winners_to_ask(session, utcnow() - ASK_AFTER, utcnow() - ASK_UNTIL, limit=30)
    for winner, giveaway in people:
        lang = winner.notify_lang or giveaway.lang or "ru"
        await send_letter(bot, winner.user_tg_id, lang, "check", "delivery.ask", delivery_kb(lang, giveaway.id),
                          title=html.escape(headline(giveaway.text, 80)))
        async with session_maker() as session:
            await crud.mark_asked(session, winner.id)
        await asyncio.sleep(settings.broadcast_delay)


def can_complain(giveaway: Giveaway) -> bool:
    return giveaway.closed_at is not None and giveaway.closed_at < utcnow() - COMPLAIN_AFTER


async def answer_delivery(bot: Bot, giveaway: Giveaway, user_id: int, username: str | None, *, got: bool) -> bool:
    """Ответ победителя. Если приза всё ещё нет, напоминаем о нём организатору."""
    async with session_maker() as session:
        changed = await crud.set_delivery(session, giveaway.id, user_id, Delivery.YES if got else Delivery.NO)
    if changed and not got:
        lang = giveaway.lang or "ru"
        text = t(lang, "delivery.missing", name=user_mention(user_id, username, lang), title=html.escape(headline(giveaway.text, 80)))
        await notify_owner(bot, giveaway.owner_tg_id, text, giveaway.id, lang, "sad")
    return changed
