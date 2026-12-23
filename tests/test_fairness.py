"""Итоги может пересчитать кто угодно, и подстроить их нельзя."""
import asyncio
import hashlib
import re
from datetime import UTC, datetime, timedelta

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from conftest import fake_beacon, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Stage
from bot.services import fairness
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow

real_fetch = fairness.fetch_beacon  # в остальных тестах маяк ненастоящий (см. conftest.py)


async def protocol(api, gid):
    response = await api.client.get(f"/verify/{giveaway_code(gid)}")
    return response.status, await response.json()


def recompute(data):
    """Независимый расчёт по описанию правил, без кода бота."""
    value = data["beacon"]["randomness"]
    queue = sorted(data["tickets"], key=lambda t: hashlib.sha256(f"{value}:{t}".encode()).hexdigest())
    return [t for t in queue if t not in data["passed"]][: data["winners_count"]]


async def test_anyone_can_recompute(bot, api, telegram):
    gid = await make_giveaway(bot, people=20, winners=3)
    assert (await protocol(api, gid))[0] == 404  # до итогов протокола нет
    telegram.subscribers -= {1, 2, 3, 4, 5, 6, 7}
    result = await gw.finish_now(bot, gid)
    status, data = await protocol(api, gid)
    winners = [w["ticket"] for w in data["winners"]]
    assert status == 200 and len(data["tickets"]) == 20 and winners == recompute(data)
    assert sorted(w["username"] for w in data["winners"]) == sorted(w.username for w in result.winners)
    assert set(data["passed"].values()) <= {"unsubscribed"}
    # Ничего личного: имена только у победителей, остальные — анонимные билеты.
    assert set(data) == {"title", "channel", "end_at", "closed_at", "winners_count", "tickets", "beacon", "winners", "passed",
                         "swaps", "prizes", "mode", "scores", "task", "instant"}
    assert all(set(w) == {"ticket", "username"} for w in data["winners"])
    assert all(re.fullmatch(r"[0-9a-f]{16}", t) for t in [*data["tickets"], *data["passed"]])

    # Замена победителя идёт по той же очереди.
    old = result.winners[0]
    new = await gw.reroll_winner(bot, gid, old.user_tg_id)
    _, after = await protocol(api, gid)
    assert after["passed"][old.ticket] == "replaced" and new.ticket in {w["ticket"] for w in after["winners"]}
    assert {w["ticket"] for w in after["winners"]} == set(recompute(after))
    assert after["tickets"] == data["tickets"] and after["beacon"] == data["beacon"]
    assert data["swaps"] == [] and after["swaps"] == [[old.ticket, new.ticket]]
    assert [w["ticket"] for w in after["winners"]][winners.index(old.ticket)] == new.ticket  # занял место прежнего


async def test_deleting_data_keeps_the_protocol(bot, api):
    gid = await make_giveaway(bot, people=5, winners=1)
    [winner] = (await gw.finish_now(bot, gid)).winners
    before = (await protocol(api, gid))[1]
    assert (await api("DELETE", "/api/me", winner.user_tg_id))[0] == 200
    after = (await protocol(api, gid))[1]
    assert after["tickets"] == before["tickets"] and after["winners"] == [{"ticket": winner.ticket, "username": None}]


async def test_ticket_is_shown_to_its_owner(bot, api, giveaway):
    async with session_maker() as session:
        ticket = (await crud.get_participant(session, giveaway, 1)).ticket
    path = f"/api/join/{giveaway_code(giveaway)}"
    _, mine, _ = await api("GET", path, 1)
    _, other, _ = await api("GET", path, 50)
    assert mine["ticket"] == ticket and other["ticket"] is None and mine["verify"] is None
    await gw.finish_now(bot, giveaway)
    assert (await api("GET", path, 1))[1]["verify"].endswith(f"/app/verify.html?g={giveaway_code(giveaway)}")


async def test_round_cannot_be_chosen(bot, giveaway):
    """Сколько бы раз ни перезапускали бота, раунд следует из времени окончания."""
    end = utcnow().replace(microsecond=0) - timedelta(minutes=7)
    async with session_maker() as session:
        await crud.update_giveaway(session, giveaway, end_at=end)
        await crud.begin_finish(session, giveaway)
        item = await crud.get_giveaway(session, giveaway)
    first, second = await gw._prepare_draw(bot, item), await gw._prepare_draw(bot, item)
    assert first.beacon_round == second.beacon_round == fairness.round_after(end)
    assert 0 < fairness.round_time(first.beacon_round) - end.timestamp() <= fairness.PERIOD


async def test_beacon_is_down(bot, api, giveaway, monkeypatch):
    async def down(_):
        raise fairness.BeaconUnavailable("down")

    monkeypatch.setattr(fairness, "fetch_beacon", down)
    with pytest.raises(fairness.BeaconUnavailable):
        await gw.finish_now(bot, giveaway)
    async with session_maker() as session:
        assert (await crud.get_giveaway(session, giveaway)).stage == Stage.DRAWING
        tickets = (await crud.get_draw(session, giveaway)).tickets
    # маяк ожил: список и раунд прежние
    monkeypatch.setattr(fairness, "fetch_beacon", fake_beacon)
    await gw._complete(bot, giveaway)
    _, data = await protocol(api, giveaway)
    assert data["tickets"] == tickets and data["beacon"]["signature"]


async def test_beacon_is_down_for_long(bot, api, giveaway, monkeypatch):
    async def down(_):
        raise fairness.BeaconUnavailable("down")

    monkeypatch.setattr(fairness, "fetch_beacon", down)
    monkeypatch.setattr(fairness, "GIVE_UP_AFTER", timedelta(0))
    await gw.finish_now(bot, giveaway)
    _, data = await protocol(api, giveaway)
    assert data["beacon"]["signature"] is None  # страница честно скажет, что число придумал бот
    assert [w["ticket"] for w in data["winners"]] == recompute(data)


def test_rounds_match_drand():
    genesis = datetime.fromtimestamp(fairness.GENESIS, UTC)
    assert fairness.round_after(genesis - timedelta(seconds=1)) == 1
    assert fairness.round_after(genesis) == 2  # строго позже
    assert fairness.round_after(genesis + timedelta(seconds=2)) == 2
    assert fairness.round_after(genesis + timedelta(seconds=3)) == 3


def test_bad_beacon_is_rejected():
    good = {"round": 5, "signature": "ab" * 48}
    assert fairness.parse_beacon(good, 5).randomness == hashlib.sha256(bytes.fromhex("ab" * 48)).hexdigest()
    for bad in ({**good, "round": 6}, {**good, "signature": "zz"}, {**good, "randomness": "0" * 64}, [], None):
        with pytest.raises(ValueError):
            fairness.parse_beacon(bad, 5)


async def test_one_healthy_beacon_server_is_enough(monkeypatch):
    """Один сервер завис, второй закэшировал пустой ответ: повторный запрос мимо кэша приносит число."""
    number = fairness.round_after(utcnow() - timedelta(minutes=1))
    good, asked = await fake_beacon(number), []

    async def cached(request):
        asked.append(request.query_string)
        return web.json_response({"round": number, "signature": good.signature} if request.query_string else {})

    async def frozen(_):
        await asyncio.sleep(30)

    async with TestServer(app_of(cached)) as first, TestServer(app_of(frozen)) as second:
        monkeypatch.setattr(fairness, "HOSTS", (str(first.make_url("/")).rstrip("/"), str(second.make_url("/")).rstrip("/")))
        monkeypatch.setattr(fairness, "round_time", lambda _: 0)
        beacon = await asyncio.wait_for(real_fetch(number), 6)
    assert beacon.round == number and beacon.signature == good.signature and asked[:2] == ["", "try=1"]


def app_of(handler):
    app = web.Application()
    app.router.add_get("/{chain}/public/{round}", handler)
    return app
