"""Мгновенные призы и прямой эфир."""
import asyncio
import hashlib
from datetime import timedelta

import pytest
from conftest import CHANNEL, OWNER, drain, edit, fake_beacon, make_giveaway
from test_play import form, path

from bot.database import crud
from bot.database import play as play_db
from bot.database.engine import session_maker
from bot.services import fairness, instant, live
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow

PRIZES = {"codes": ["КОД-1", "КОД-2"], "odds": 3}


@pytest.fixture
def quick(monkeypatch):
    """Раунд маяка уже вышел, ждать не нужно."""
    monkeypatch.setattr(instant, "AHEAD", timedelta(seconds=-10))
    monkeypatch.setattr(instant, "_known", instant.OrderedDict())
    monkeypatch.setattr(instant, "_fetching", {})


async def joined(bot, api, people, **values):
    gid = await make_giveaway(bot, people=0, protection="off", is_premium=True, instant=PRIZES, **values)
    for user in range(1, people + 1):
        assert (await api("POST", path(gid), user, json={}))[0] == 200
    return gid


async def test_scratching(bot, api, quick):
    gid = await joined(bot, api, 20)
    assert (await api("POST", path(gid, "/scratch"), 40))[0] == 409
    first = (await api("GET", path(gid), 1))[1]["instant"]
    assert (first["state"], first["left"], first["total"], first["odds"]) == ("new", 2, 2, 3) and "КОД" not in str(first)
    results = {user: (await api("POST", path(gid, "/scratch"), user))[1] for user in range(1, 21)}
    codes = [r["code"] for r in results.values() if r["code"]]
    assert sorted(codes) == ["КОД-1", "КОД-2"]
    assert {r["state"] for r in results.values()} <= {"won", "lost", "missed", "over"} and "over" in {r["state"] for r in results.values()}
    winner = next(user for user, r in results.items() if r["state"] == "won")
    assert (await api("POST", path(gid, "/scratch"), winner))[1]["code"] == results[winner]["code"]  # второй раз — то же самое
    assert (await api("GET", path(gid), winner))[1]["instant"]["code"] == results[winner]["code"]
    # результат может пересчитать кто угодно
    await gw.finish_now(bot, gid)
    data = (await (await api.client.get(f"/verify/{giveaway_code(gid)}")).json())["instant"]
    assert "КОД" not in str(data) and len(data["log"]) >= 2
    for item in data["log"]:
        value = int(hashlib.sha256(f"{item['randomness']}:{item['ticket']}:instant".encode()).hexdigest(), 16)
        assert item["won"] == (value % data["odds"] == 0) and item["randomness"] == (await fake_beacon(item["round"])).randomness
    detail = (await api("GET", f"/api/giveaways/{gid}"))[1]
    assert detail["instant"] == {"total": 2, "odds": 3, "given": 2}


async def test_round_is_named_in_advance(bot, api):
    gid = await joined(bot, api, 1)
    answer = (await api("POST", path(gid, "/scratch"), 1))[1]
    assert answer["state"] == "waiting" and fairness.round_time(answer["round"]) > utcnow().timestamp()
    again = (await api("POST", path(gid, "/scratch"), 1))[1]
    assert again["round"] == answer["round"]  # перевыбрать раунд нельзя
    async with session_maker() as session:  # и удалением данных тоже
        await crud.delete_user_data(session, 1)
        assert (await play_db.get_scratch(session, gid, 1)).round == answer["round"]


async def test_two_last_prizes_at_once(bot, api, quick, monkeypatch):
    monkeypatch.setattr(instant, "wins", lambda *a: True)
    gid = await joined(bot, api, 5)
    states = [r[1] for r in await asyncio.gather(*(api("POST", path(gid, "/scratch"), user) for user in range(1, 6)))]
    assert sorted(r["code"] for r in states if r["code"]) == ["КОД-1", "КОД-2"]
    assert all(r["state"] in ("won", "missed", "over") for r in states)


async def test_forgotten_scratch_is_opened(bot, api, telegram, quick, monkeypatch):
    monkeypatch.setattr(instant, "wins", lambda *a: True)
    gid = await joined(bot, api, 1)
    async with session_maker() as session:
        person = await crud.get_participant(session, gid, 1)
        item = await play_db.start_scratch(session, gid, 1, person.ticket, 100)
        item.created_at = utcnow() - timedelta(minutes=2)
        await session.commit()
    await instant.open_forgotten(bot)
    assert "мгновенный приз" in telegram.sent(1)[-1] and "КОД" not in telegram.sent(1)[-1]
    count = len(telegram.calls)
    await instant.open_forgotten(bot)
    assert len(telegram.calls) == count


async def test_silent_beacon(bot, api, quick, monkeypatch):
    async def silent(number):
        raise fairness.BeaconUnavailable

    monkeypatch.setattr(fairness, "fetch_beacon", silent)
    gid = await joined(bot, api, 1)
    assert (await api("POST", path(gid, "/scratch"), 1))[1]["state"] == "waiting"
    async with session_maker() as session:
        (await play_db.get_scratch(session, gid, 1)).created_at = utcnow() - timedelta(minutes=11)
        await session.commit()
    answer = (await api("POST", path(gid, "/scratch"), 1))[1]
    assert answer["state"] in ("won", "lost") and answer["round"] == 0


def test_bad_instant():
    assert instant.parse(None) is None and instant.parse({"codes": [" "], "odds": 5}) is None
    for bad in ("x", {"codes": "a", "odds": 5}, {"codes": ["a"], "odds": 7}, {"codes": ["a"] * 301, "odds": 5}, {"codes": ["a" * 301], "odds": 5}):
        with pytest.raises(ValueError):
            instant.parse(bad)


# ---------------------------------------------------------------- эфир


@pytest.fixture
def short_show(monkeypatch):
    for name, value in (("LEAD", 0.25), ("INTRO", 0.1), ("EACH", 0.1), ("OUTRO", 0.1)):
        monkeypatch.setattr(live, name, value)
    monkeypatch.setattr("bot.web.live_api._cache", {})
    monkeypatch.setattr(live, "_halls", {})


async def screen(api, gid, viewer="viewer1"):
    import bot.web.live_api as page
    page._cache.clear()
    return await (await api.client.get(f"/live/{giveaway_code(gid)}?v={viewer}")).json()


async def test_live_show(bot, api, telegram, short_show, monkeypatch):
    monkeypatch.setattr(live, "LEAD", 3.0)  # все проверки до показа и во время него успевают и на медленной машине
    monkeypatch.setattr(live, "INTRO", 1.5)
    gid = await make_giveaway(bot, people=8, winners=2, live=True, prizes=["Худи", "Стикер"])
    before = await screen(api, gid)
    assert before["phase"] == "wait" and before["participants"] == 8 and before["viewers"] == 1 and before["winners"] == []
    assert "@u1" not in str(before) and "@u•••" in before["names"]
    assert (await screen(api, gid, "viewer2"))["viewers"] == 2
    status, answer, _ = await api("POST", f"/api/giveaways/{gid}/finish")
    assert status == 200 and answer["live"]
    await asyncio.sleep(0.3)
    # победители уже записаны, но до начала показа их не видно нигде
    async with session_maker() as session:
        winners = await crud.list_winners(session, gid)
    assert len(winners) == 2
    secret = await screen(api, gid)
    assert secret["phase"] == "draw" and secret["winners"] == [] and secret["show_at"]
    for user in (winners[0].user_tg_id, OWNER):
        view = (await api("GET", path(gid), user))[1]
        assert view["winners"] == [] and not view["won"] and view["live"]["on"]
    detail = (await api("GET", f"/api/giveaways/{gid}"))[1]
    assert detail["winners"] == [] and detail["on_air"] and (await api("GET", "/api/home", winners[0].user_tg_id))[1]["joined"][0]["on_air"]
    assert not any(row["won"] for row in (await api("GET", "/api/home", winners[0].user_tg_id))[1]["joined"])
    assert not [text for text in telegram.sent(CHANNEL) if "Итоги" in text and "розыгрыша" in text]
    for _ in range(400):
        show = await screen(api, gid)
        if show["phase"] != "draw":
            break
        await asyncio.sleep(0.02)
    assert show["phase"] == "show" and [w["place"] for w in show["winners"]] == [1, 2] and show["winners"][0]["prize"] == "Худи"
    assert not [text for text in telegram.sent(CHANNEL) if "Итоги розыгрыша" in text]
    await drain()
    assert "Итоги розыгрыша" in telegram.sent(CHANNEL)[-1]
    done = await screen(api, gid)
    assert done["phase"] == "done" and done["verify"]


async def test_restart_during_the_show(bot, telegram, short_show, monkeypatch):
    gid = await make_giveaway(bot, people=3, live=True)
    started, quick = None, live.timing
    monkeypatch.setattr(live, "timing", lambda winners: {**quick(winners), "total": 60})  # показ точно ещё идёт
    task = asyncio.create_task(gw.finish_giveaway(bot, gid))
    for _ in range(500):
        async with session_maker() as session:
            started = (await crud.get_giveaway(session, gid)).show_at
        if started:
            break
        await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert started and "Итоги розыгрыша" not in telegram.sent(CHANNEL)[-1]
    monkeypatch.setattr(live, "timing", quick)
    await edit(gid, stage_at=utcnow() - timedelta(minutes=5))
    await gw.resume_unfinished(bot)
    await drain()
    async with session_maker() as session:
        assert (await crud.get_giveaway(session, gid)).show_at == started
    assert len([t for t in telegram.sent(CHANNEL) if "Итоги розыгрыша" in t]) == 1


async def test_nobody_came_to_the_show(bot, telegram, short_show):
    gid = await make_giveaway(bot, people=0, live=True)
    await gw.finish_now(bot, gid)
    async with session_maker() as session:
        assert (await crud.get_giveaway(session, gid)).show_at is None


async def test_channel_is_called_once(bot, telegram):
    gid = await make_giveaway(bot, live=True)
    await live.call_viewers(bot)
    assert "Скоро прямой эфир" not in telegram.sent(CHANNEL)[-1]
    await edit(gid, end_at=utcnow() + timedelta(minutes=8), created_at=utcnow() - timedelta(hours=2))
    await live.call_viewers(bot)
    await live.call_viewers(bot)
    assert len([t for t in telegram.sent(CHANNEL) if "Скоро прямой эфир" in t]) == 1


async def test_paws(bot, api, short_show):
    gid = await make_giveaway(bot, live=True)
    url = f"/live/{giveaway_code(gid)}/paw?v=viewer1"
    assert (await api.client.post(url, json={"n": 3})).status == 404  # в зале ещё никого
    await screen(api, gid)
    assert (await (await api.client.post(url, json={"n": 3})).json())["paws"] == 3
    assert (await (await api.client.post(url, json={"n": 999})).json())["paws"] == 13
    assert (await api.client.get(f"/live/{gid}-000000000000")).status == 404
    plain = await make_giveaway(bot)
    assert (await api.client.get(f"/live/{giveaway_code(plain)}")).status == 404


async def test_live_in_the_form(bot, api, telegram):
    status, created, _ = await api("POST", "/api/giveaways", json=await form(lv=True))
    detail = (await api("GET", f"/api/giveaways/{created['id']}"))[1]
    assert status == 201 and detail["live"] and "/app/live.html?g=" in detail["screen"] and "прямом эфире" in telegram.sent(CHANNEL)[-1]


def test_timing():
    assert live.timing(0)["total"] == 0 and live.timing(3)["solo"] == 3 and live.timing(3)["group"] == 0
    assert (live.timing(12)["solo"], live.timing(12)["group"]) == (5, 1)
    assert live.masked("alina_k", 5) == "@al•••k" and live.masked(None, 12345) == "•••45"
