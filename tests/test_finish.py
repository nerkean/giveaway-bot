"""Итоги не должны теряться и меняться, что бы ни случилось по дороге."""
import asyncio
from datetime import timedelta

import pytest
from aiogram import methods
from conftest import CHANNEL, OWNER, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Stage
from bot.services import scheduler as gw
from bot.utils.time import utcnow


async def load(gid):
    async with session_maker() as session:
        return await crud.get_giveaway(session, gid), [w.user_tg_id for w in await crud.list_winners(session, gid)]


async def drain():
    while gw._tasks:
        await asyncio.gather(*gw._tasks)


async def resume(bot, gid):
    """Как будто бот перезапустили и прошло время ожидания."""
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, stage_at=utcnow() - gw.LEASE - timedelta(seconds=1))
    await gw.resume_unfinished(bot)
    await drain()


async def ask_letters(gid, *users):
    async with session_maker() as session:
        for user in users:
            await crud.set_notify_lang(session, await crud.get_participant(session, gid, user), "ru")


def results(telegram):
    return [t for t in telegram.sent(CHANNEL) if "Итоги розыгрыша" in t]


async def test_results_reply_to_post(bot, telegram, giveaway):
    await ask_letters(giveaway, 1, 2, 3, 4, 5)
    result = await gw.finish_now(bot, giveaway)
    await drain()
    item, winners = await load(giveaway)
    assert len(winners) == 1 and [w.user_tg_id for w in result.winners] == winners
    reply = [c for c in telegram.calls if isinstance(c, methods.SendPhoto) and c.chat_id == CHANNEL][-1]
    assert reply.reply_parameters.message_id == item.message_id and reply.photo.data[:2] == b"\xff\xd8"  # картинка
    assert item.stage is None and item.results_message_id and item.results_photo
    for user in range(1, 6):
        assert ("Ты победил" in telegram.sent(user)[0]) == (user in winners)
    assert await gw.finish_now(bot, giveaway) is None  # второй раз не подводим


async def test_unsubscribed_cannot_win(bot, telegram):
    gid = await make_giveaway(bot, people=5, winners=5)
    telegram.subscribers -= {2, 3}
    result = await gw.finish_now(bot, gid)
    assert sorted(w.user_tg_id for w in result.winners) == [1, 4, 5] and result.disqualified == 2


async def test_telegram_down_while_posting(bot, telegram, giveaway):
    telegram.offline = True
    with pytest.raises(Exception):
        await gw.finish_now(bot, giveaway)
    item, winners = await load(giveaway)
    assert item.stage == Stage.POSTING and len(winners) == 1
    telegram.offline = False
    await resume(bot, giveaway)
    item, after = await load(giveaway)
    assert after == winners and item.stage is None and len(results(telegram)) == 1
    assert len(telegram.sent(OWNER)) == 1


async def test_restart_before_draw(bot, telegram, giveaway):
    async with session_maker() as session:
        assert await crud.begin_finish(session, giveaway)
    await gw.resume_unfinished(bot)  # отметка свежая: возможно, над ним ещё работает другая копия
    await drain()
    assert not results(telegram)
    await resume(bot, giveaway)
    item, winners = await load(giveaway)
    assert len(winners) == 1 and item.stage is None and len(results(telegram)) == 1


async def test_two_processes_draw_once(bot, telegram, giveaway):
    async with session_maker() as session:
        await crud.begin_finish(session, giveaway)
    done = await asyncio.gather(gw._complete(bot, giveaway), gw._complete(bot, giveaway))
    await drain()
    _, winners = await load(giveaway)
    assert len(winners) == 1 and len([r for r in done if r]) == 1 and len(results(telegram)) == 1


async def test_claim_is_exclusive(giveaway):
    async with session_maker() as session:
        await crud.begin_finish(session, giveaway)
        later = utcnow() + timedelta(seconds=1)
        assert await crud.claim_unfinished(session, later - timedelta(minutes=1)) == []
        await crud.update_giveaway(session, giveaway, stage_at=utcnow() - timedelta(minutes=5))
        edge = utcnow() - timedelta(minutes=1)
        assert await crud.claim_unfinished(session, edge) == [giveaway]
        assert await crud.claim_unfinished(session, edge) == []


async def test_letters_continue_after_restart(bot, telegram, giveaway):
    await ask_letters(giveaway, 1, 2, 3)
    telegram.blocked.add(2)
    await gw.finish_now(bot, giveaway)
    await gw.close_background()  # остановка в самом начале рассылки
    await resume(bot, giveaway)
    assert len(telegram.sent(1)) == len(telegram.sent(3)) == 1 and not telegram.sent(2)
    item, _ = await load(giveaway)
    assert item.stage is None


async def test_missed_timer_is_picked_up(bot, telegram, giveaway):
    async with session_maker() as session:
        await crud.update_giveaway(session, giveaway, end_at=utcnow() - timedelta(minutes=10))
    await gw.resume_unfinished(bot)
    await drain()
    assert len(results(telegram)) == 1


async def test_reroll(bot, telegram, giveaway):
    await gw.finish_now(bot, giveaway)
    await drain()
    _, [old] = await load(giveaway)
    new = await gw.reroll_winner(bot, giveaway, old)
    _, winners = await load(giveaway)
    assert winners == [new.user_tg_id] != [old]
    assert "Замена победителя" in telegram.sent(CHANNEL)[-1]


async def test_no_reroll_until_results_are_out(bot, telegram, giveaway):
    telegram.offline = True
    with pytest.raises(Exception):
        await gw.finish_now(bot, giveaway)
    _, [winner] = await load(giveaway)
    with pytest.raises(ValueError):
        await gw.reroll_winner(bot, giveaway, winner)
