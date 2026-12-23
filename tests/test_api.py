"""API Mini App: доступ, создание, главная, удаление данных, ограничения."""
import datetime as dt

import aiohttp
from conftest import CHANNEL, OWNER, init_data, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Participant
from bot.services import antifraud as af
from bot.services import scheduler as gw
from bot.utils.telegram import headline
from bot.web.limits import CAPACITY, REFILL, RateLimiter


def form(**changes):
    end = (dt.datetime.now(dt.UTC) + dt.timedelta(hours=3)).isoformat()
    return {"v": 1, "ch": 1, "t": "<b>Приз</b>", "r": [1], "w": 2, "e": end, **changes}


async def test_signature_is_required(api):
    for data in ("", init_data(OWNER).replace("hash=", "hash=00"), init_data(OWNER, age=90_000)):
        response = await api.client.get("/api/me", headers={"X-Telegram-Init-Data": data})
        assert response.status == 401


async def test_strangers_see_nothing(api, giveaway):
    for method, path in (("GET", ""), ("GET", "/participants"), ("POST", "/finish"), ("POST", "/cancel"), ("GET", "/photo")):
        assert (await api(method, f"/api/giveaways/{giveaway}{path}", 200))[0] == 404


async def test_create_with_photo_and_repeat(api, giveaway):
    async with session_maker() as session:
        [channel] = await crud.list_channels(session, OWNER)
    body = form(ch=channel.id, r=[channel.id])
    assert (await api("POST", "/api/giveaways", json={**body, "w": 0}))[0] == 400
    assert (await api("POST", "/api/giveaways", json={**body, "ch": 999}))[0] == 400
    data = aiohttp.FormData()
    import json
    data.add_field("form", json.dumps(body))
    data.add_field("photo", b"JPEG", filename="a.jpg", content_type="image/jpeg")
    status, created, _ = await api("POST", "/api/giveaways", data=data)
    assert status == 201 and created["has_photo"]
    status, repeated, _ = await api("POST", "/api/giveaways", json={**body, "pf": created["id"]})
    assert status == 201 and repeated["has_photo"]


async def test_week_and_timeline(api, giveaway):
    now = dt.datetime.now(dt.UTC)
    async with session_maker() as session:
        session.add(Participant(giveaway_id=giveaway, user_tg_id=50, joined_at=now - dt.timedelta(days=1)))
        session.add(Participant(giveaway_id=giveaway, user_tg_id=51, joined_at=now - dt.timedelta(days=20)))
        await session.commit()
    _, home, _ = await api("GET", "/api/home?tz=0")
    assert home["week"] == [0, 0, 0, 0, 0, 1, 5]
    _, details, _ = await api("GET", f"/api/giveaways/{giveaway}")
    assert sum(details["timeline"]["buckets"]) >= 5
    _, mine, _ = await api("GET", "/api/home?tz=0", 1)
    assert [g["code"] for g in mine["joined"]] == [af.giveaway_code(giveaway)]


async def test_finish_while_telegram_is_down(api, telegram, giveaway):
    telegram.offline = True
    status, reply, _ = await api("POST", f"/api/giveaways/{giveaway}/finish")
    assert status == 503 and reply["error"]
    assert (await api("GET", f"/api/giveaways/{giveaway}"))[1]["drawing"] is True


async def test_delete_participant_data(bot, api, giveaway):
    async with session_maker() as session:
        await crud.block_user(session, giveaway, 1, "u1", af.Reason.OWNER)
        await crud.upsert_user(session, 1, "u1", "U")
    assert (await api("DELETE", "/api/me", 1))[0] == 200
    async with session_maker() as session:
        assert await crud.get_user(session, 1) is None
        assert await crud.get_participant(session, giveaway, 1) is None
        assert await crud.get_block(session, giveaway, 1)  # розыгрыш идёт: защиту так не обойти
        assert await crud.count_participants(session, giveaway) == 4
    await gw.finish_now(bot, giveaway)
    assert (await api("DELETE", "/api/me", 1))[0] == 200
    async with session_maker() as session:
        assert await crud.get_block(session, giveaway, 1) is None


async def test_delete_owner_data(api, giveaway):
    assert (await api("DELETE", "/api/me"))[0] == 409  # люди ждут итогов
    await api("POST", f"/api/giveaways/{giveaway}/cancel")
    assert (await api("DELETE", "/api/me"))[0] == 200
    async with session_maker() as session:
        assert await crud.get_giveaway(session, giveaway) is None
        assert await crud.list_participants(session, giveaway) == []
        assert await crud.list_channels(session, OWNER) == []


async def test_too_many_requests(api):
    codes = [(await api("GET", "/api/channels", 5))[0] for _ in range(int(CAPACITY) + 15)]
    assert codes[0] == 200 and codes[-1] == 429
    assert (await api("GET", "/api/channels", 6))[0] == 200  # другим не мешает


def test_limiter_refills():
    now = [0.0]
    limiter = RateLimiter(lambda: now[0])
    while limiter.allow(1, 1):
        pass
    now[0] = 2 / REFILL
    assert limiter.allow(1, 1) and limiter.allow(1, 1) and not limiter.allow(1, 1)


async def test_unexpected_error_is_polite(api, monkeypatch):
    async def broken(*_):
        raise RuntimeError("boom")

    monkeypatch.setattr(crud, "list_channels", broken)
    status, reply, _ = await api("GET", "/api/channels")
    assert status == 500 and "boom" not in reply["error"]


async def test_privacy_page_has_contact(api):
    page = await (await api.client.get("/app/privacy.html")).text()
    assert page.count('href="https://t.me/support"') == 2 and "<!--contact" not in page


async def test_thousands_of_participants(bot, api, telegram):
    gid = await make_giveaway(bot, people=0, winners=100)
    telegram.subscribers = set(range(1, 10_001))
    now = dt.datetime.now(dt.UTC)
    async with session_maker() as session:
        session.add_all([Participant(giveaway_id=gid, user_tg_id=i, joined_at=now) for i in range(1, 10_001)])
        await session.commit()
    _, details, _ = await api("GET", f"/api/giveaways/{gid}")
    assert details["participants"] == sum(details["timeline"]["buckets"]) == 10_000
    result = await gw.finish_now(bot, gid)
    assert len(result.winners) == 100 and any("Итоги" in t for t in telegram.sent(CHANNEL))


def test_list_title_is_the_first_line():
    assert headline("🎁 <b>Приз дня</b>\n\nРазыгрываем худи") == "🎁 Приз дня"
    assert headline("🎁\n\nХуди с котом") == "🎁 Худи с котом"
    assert headline("Очень длинно " * 20, 20).endswith("…")
