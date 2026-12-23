"""Призы по местам, «Забираю!», промокоды и подтверждение вручения."""
from datetime import timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramNetworkError
from conftest import CHANNEL, OWNER, drain, edit, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Participant
from bot.services import prizes
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow


async def winners_of(gid):
    async with session_maker() as session:
        return await crud.list_winners(session, gid)


async def late(gid, *users):
    """Время этих победителей вышло."""
    async with session_maker() as session:
        for user in users:
            (await crud.get_participant(session, gid, user)).claim_until = utcnow() - timedelta(minutes=1)
        await session.commit()


async def finished(bot, **values):
    gid = await make_giveaway(bot, protection="off", **values)
    await gw.finish_now(bot, gid)
    await drain()
    return gid


def claim(api, gid, user):
    return api("POST", f"/api/join/{giveaway_code(gid)}/claim", user)


def view(api, gid, user):
    return api("GET", f"/api/join/{giveaway_code(gid)}", user)


async def test_places_follow_the_queue(bot, api, telegram):
    gid = await finished(bot, people=9, winners=4, prizes=["Худи", "Кружка", "Стикеры"])
    winners = await winners_of(gid)
    async with session_maker() as session:
        draw = await crud.get_draw(session, gid)
    assert [w.place for w in winners] == [1, 2, 3, 4] and [w.ticket for w in winners] == draw.winners
    text = telegram.sent(CHANNEL)[-1]
    assert f"🥇 @u{winners[0].user_tg_id} — Худи" in text and f"4. @u{winners[3].user_tg_id} — Стикеры" in text
    _, data, _ = await view(api, gid, winners[1].user_tg_id)
    assert data["prize"]["name"] == "Кружка" and data["prize"]["place"] == 2 and not data["prize"]["claimable"]
    assert [w["prize"] for w in data["winners"]] == ["Худи", "Кружка", "Стикеры", "Стикеры"]


async def test_prizes_are_checked(bot, api, telegram):
    async with session_maker() as session:
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
    form = {"v": 1, "ch": channel.id, "t": "Приз", "r": [channel.id], "w": 3, "e": (utcnow() + timedelta(days=2)).isoformat()}
    for bad in ([""], ["a", "b", "c", "d"], ["x" * 61], "Худи"):
        assert (await api("POST", "/api/giveaways", json={**form, "pz": bad}))[0] == 400
    assert (await api("POST", "/api/giveaways", json={**form, "cl": 5}))[0] == 400
    status, created, _ = await api("POST", "/api/giveaways", json={**form, "pz": ["Худи <M>", "Кружка"], "cl": 48})
    post = telegram.sent(CHANNEL)[-1]
    assert status == 201 and "🥇 Худи &lt;M&gt;\n2–3. Кружка" in post and "за 48 часов" in post
    detail = (await api("GET", f"/api/giveaways/{created['id']}"))[1]
    assert detail["prizes"] == ["Худи <M>", "Кружка"] and detail["claim_hours"] == 48


async def test_claim(bot, api, telegram):
    gid = await finished(bot, people=5, winners=2, claim_hours=24, prizes=["Худи", "Кружка"])
    first, second = await winners_of(gid)
    assert "Забрать приз нужно до" in telegram.sent(CHANNEL)[-1]
    assert "Твой приз: <b>Худи</b>" in telegram.sent(first.user_tg_id)[0]  # победителю пишем, даже если не просил
    _, before, _ = await view(api, gid, first.user_tg_id)
    assert before["prize"]["claimable"] and not before["prize"]["claimed"] and before["prize"]["until"]
    stranger = next(u for u in range(1, 6) if u not in (first.user_tg_id, second.user_tg_id))
    assert (await claim(api, gid, stranger))[0] == 409
    assert (await claim(api, gid, first.user_tg_id))[0] == 200
    assert (await claim(api, gid, first.user_tg_id))[0] == 200  # второй раз — просто «уже твой»
    await drain()
    taken = [t for t in telegram.sent(OWNER) if "забирает приз «Худи»" in t]
    assert len(taken) == 1
    last = [c for c in telegram.calls if isinstance(c, methods.EditMessageCaption) and c.chat_id == CHANNEL][-1]
    assert "Худи ✅" in last.caption and "Кружка ✅" not in last.caption


async def test_unclaimed_prize_moves_on(bot, api, telegram):
    gid = await finished(bot, people=8, winners=3, claim_hours=24, prizes=["Худи", "Кружка", "Стикер"])
    one, two, three = await winners_of(gid)
    await claim(api, gid, two.user_tg_id)
    await late(gid, one.user_tg_id, three.user_tg_id)
    assert (await claim(api, gid, one.user_tg_id))[0] == 409  # опоздал
    await prizes.expire_claims(bot)
    await drain()
    now = await winners_of(gid)
    assert [w.place for w in now] == [1, 2, 3] and now[1].user_tg_id == two.user_tg_id
    assert {now[0].user_tg_id, now[2].user_tg_id}.isdisjoint({one.user_tg_id, two.user_tg_id, three.user_tg_id})
    assert now[0].claim_until > utcnow() + timedelta(hours=23)
    [message] = [t for t in telegram.sent(CHANNEL) if "Призы переходят дальше" in t]  # одно сообщение на всех
    assert f"@u{one.user_tg_id} → @u{now[0].user_tg_id}" in message
    redrawn = [c for c in telegram.calls if isinstance(c, methods.EditMessageMedia)][-1]
    assert f"@u{now[0].user_tg_id} — Худи" in redrawn.media.caption
    assert "Ты победил" in telegram.sent(now[0].user_tg_id)[-1]
    # протокол честно показывает, что случилось, и порядок можно пересчитать
    data = await (await api.client.get(f"/verify/{giveaway_code(gid)}")).json()
    assert data["passed"][one.ticket] == data["passed"][three.ticket] == "silent"
    assert data["swaps"] == [[one.ticket, now[0].ticket], [three.ticket, now[2].ticket]]
    before = len(telegram.calls)
    await prizes.expire_claims(bot)
    assert len(telegram.calls) == before


async def test_nobody_left(bot, telegram):
    gid = await finished(bot, people=1, winners=1, claim_hours=24)
    [winner] = await winners_of(gid)
    await late(gid, winner.user_tg_id)
    await prizes.expire_claims(bot)
    [same] = await winners_of(gid)
    assert same.user_tg_id == winner.user_tg_id and same.claim_until is None  # пусть заберёт, когда сможет
    assert "так и не забрали" in telegram.sent(OWNER)[-1]


async def test_passing_on_is_not_endless(bot, telegram):
    gid = await finished(bot, people=20, winners=1, claim_hours=24)
    for _ in range(prizes.MAX_ROUNDS + 2):
        [winner] = await winners_of(gid)
        if winner.claim_until:
            await late(gid, winner.user_tg_id)
        await prizes.expire_claims(bot)
        await drain()
    assert len([t for t in telegram.sent(CHANNEL) if "Приз переходит дальше" in t]) == prizes.MAX_ROUNDS
    assert "так и не забрали" in telegram.sent(OWNER)[-1]


async def test_claim_at_the_last_moment(bot, api, monkeypatch):
    """Пока бот искал замену, победитель успел забрать приз: замены не будет."""
    gid = await finished(bot, people=6, winners=1, claim_hours=24)
    [winner] = await winners_of(gid)
    await late(gid, winner.user_tg_id)
    walk = gw._walk

    async def slow(*args):
        result = await walk(*args)
        async with session_maker() as session:
            (await crud.get_participant(session, gid, winner.user_tg_id)).claimed_at = utcnow()
            await session.commit()
        return result

    monkeypatch.setattr(gw, "_walk", slow)
    await prizes.expire_claims(bot)
    [same] = await winners_of(gid)
    async with session_maker() as session:
        assert same.user_tg_id == winner.user_tg_id and not (await crud.get_giveaway(session, gid)).announce
        assert (await crud.get_draw(session, gid)).winners == [winner.ticket]


async def test_two_replacements_at_once(bot, monkeypatch):
    gid = await finished(bot, people=9, winners=1)
    [old] = await winners_of(gid)
    done = []
    walk = gw._walk

    async def nested(*args):
        picked = await walk(*args)
        if not done:  # пока шла первая замена, прошла вторая
            done.append(1)
            await gw.reroll_winner(bot, gid, old.user_tg_id)
        return picked

    monkeypatch.setattr(gw, "_walk", nested)
    with pytest.raises(ValueError, match="changed"):
        await gw.reroll_winner(bot, gid, old.user_tg_id)
    assert len(await winners_of(gid)) == 1


async def test_announcement_survives_a_break(bot, telegram):
    """Замену записали, а Telegram не ответил: в канале о ней всё равно напишем."""
    gid = await finished(bot, people=6, winners=1)
    [old] = await winners_of(gid)
    send = telegram.make_request

    async def broken(bot_, method, timeout=None):
        if getattr(method, "chat_id", None) == CHANNEL:
            raise TelegramNetworkError(method=method, message="offline")
        return await send(bot_, method, timeout)

    telegram.make_request = broken
    new = await gw.reroll_winner(bot, gid, old.user_tg_id)
    telegram.make_request = send
    assert new and not [t for t in telegram.sent(CHANNEL) if "Замена победителя" in t]
    await edit(gid, announce_at=utcnow() - timedelta(minutes=5))
    await gw.resume_unfinished(bot)
    await gw.resume_unfinished(bot)
    assert len([t for t in telegram.sent(CHANNEL) if "Замена победителя" in t]) == 1


async def test_promo_codes(bot, api, telegram):
    gid = await make_giveaway(bot, people=6, winners=2, protection="off", is_premium=True, codes=["SECRET-1", "SECRET-2"])
    await gw.finish_now(bot, gid)
    await drain()
    first, second = await winners_of(gid)
    assert not any("SECRET" in str(c) for c in telegram.calls)  # ни в канале, ни в письмах кода нет
    _, before, _ = await view(api, gid, first.user_tg_id)
    assert before["prize"]["has_code"] and before["prize"]["code"] is None
    _, taken, _ = await claim(api, gid, first.user_tg_id)
    assert taken["prize"]["code"] == "SECRET-1" and taken["prize"]["delivery"] == "yes"
    assert (await view(api, gid, second.user_tg_id))[1]["prize"]["code"] is None
    # организатор заменил победителя, который код уже видел: новому он не достаётся
    new = await gw.reroll_winner(bot, gid, first.user_tg_id)
    _, data, _ = await view(api, gid, new.user_tg_id)
    assert not data["prize"]["has_code"] and not data["prize"]["claimable"]
    # а нетронутый код переходит новому победителю
    fresh = await gw.reroll_winner(bot, gid, second.user_tg_id)
    assert (await claim(api, gid, fresh.user_tg_id))[1]["prize"]["code"] == "SECRET-2"


async def test_codes_are_only_for_golden(bot, api):
    gid = await make_giveaway(bot, people=0, winners=2)
    path = f"/api/giveaways/{gid}"
    assert (await api("PATCH", path, json={"cs": ["A"]}))[0] == 400
    await edit(gid, is_premium=True)
    assert (await api("PATCH", path, json={"cs": ["A", "B", "C"]}))[0] == 400
    assert (await api("PATCH", path, json={"cs": ["A", " ", "B "]}))[1]["options"]["cs"] == ["A", "B"]
    assert "codes" not in str((await view(api, gid, 1))[1])


async def test_received(bot, api, telegram):
    gid = await finished(bot, people=4, winners=1)
    [winner] = await winners_of(gid)
    path = f"/api/join/{giveaway_code(gid)}/received"
    assert (await api("POST", path, winner.user_tg_id, json={"ok": False}))[0] == 409  # ещё рано жаловаться
    await edit(gid, closed_at=utcnow() - timedelta(days=6))
    telegram.calls.clear()
    await prizes.ask_delivery(bot)
    await prizes.ask_delivery(bot)
    assert len(telegram.sent(winner.user_tg_id)) == 1 and "Приз уже у тебя?" in telegram.sent(winner.user_tg_id)[0]
    assert (await api("POST", path, winner.user_tg_id, json={"ok": False}))[0] == 200
    assert "ещё не получил приз" in telegram.sent(OWNER)[-1]
    assert (await api("POST", path, 50, json={"ok": True}))[0] == 409
    assert (await api("POST", path, winner.user_tg_id, json={"ok": True}))[0] == 200
    async with session_maker() as session:
        assert (await crud.trust(session, [OWNER]))[OWNER] == {"held": 1, "prizes": 1, "got": 1}


async def test_trust_waits_for_fresh_prizes(bot, api):
    await finished(bot, people=4, winners=2)
    second = await make_giveaway(bot, people=0)
    trust = (await view(api, second, 7))[1]["trust"]
    assert trust == {"held": 1, "prizes": 0, "got": 0}  # призы ещё вручают: в укор не ставим


async def test_winner_deleted_data(bot, api, telegram):
    """Победитель стёр свои данные: замена и сообщение о ней не должны падать."""
    gid = await finished(bot, people=6, winners=2, claim_hours=24)
    one, two = await winners_of(gid)
    assert (await api("DELETE", "/api/me", one.user_tg_id))[0] == 200
    await late(gid, two.user_tg_id)
    await prizes.expire_claims(bot)
    await drain()
    left = await winners_of(gid)
    assert [w.place for w in left] == [2] and left[0].user_tg_id not in (one.user_tg_id, two.user_tg_id)


async def test_old_giveaway_without_protocol(bot, telegram):
    """Розыгрыш прежней версии: победители есть, а протокола и мест нет."""
    gid = await make_giveaway(bot, people=5)
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, status="finished", closed_at=utcnow())
        person = await crud.get_participant(session, gid, 1)
        person.is_winner = True
        await session.commit()
    new = await gw.reroll_winner(bot, gid, 1)
    assert [w.user_tg_id for w in await winners_of(gid)] == [new.user_tg_id]
    assert "Итоги розыгрыша" in telegram.sent(CHANNEL)[-1]
    async with session_maker() as session:
        assert await crud.get_participant(session, gid, 1) is None and isinstance(new, Participant)
