"""Подарочные ссылки владельца: кто забрал золотой пост и что было дальше."""
import asyncio

import pytest
from aiogram import methods
from conftest import OWNER, edit, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Payment
from bot.services import billing, presents

ADMIN = 900


async def link(api, name="Админ котиков", places=2):
    status, data, _ = await api("POST", "/api/admin/links", ADMIN, json={"name": name, "places": places})
    assert status == 201 and data["url"].startswith("https://t.me/klyaksaa_app?start")
    return data["url"].rsplit("gift_", 1)[1]


async def state(api, code, user, method="GET"):
    status, data, _ = await api(method, f"/api/presents/{code}", user)
    assert status == 200
    return data["state"]


async def panel(api):
    return (await api("GET", "/api/admin/links", ADMIN))[1]


async def credits(user):
    async with session_maker() as session:
        return await billing.list_credits(session, user)


async def test_whole_way(bot, api, telegram):
    code = await link(api)
    assert await state(api, code, 21) == "ready" and not await credits(21)
    assert await state(api, code, 21, "POST") == "mine"
    present = (await credits(21))[0]
    assert (present.kind, present.stars) == ("post", 0) and "u21" in telegram.sent(ADMIN)[-1]
    assert await state(api, code, 21, "POST") == "mine" and len(await credits(21)) == 1  # второй раз не даём
    assert await state(api, code, 22) == "ready"
    first = (await panel(api))[0]
    assert (first["taken"], first["places"], first["path"]) == (1, 2, [2, 1, 0, 0])
    assert {p["id"]: p["step"] for p in first["people"]} == {21: "took", 22: "came"}
    # подключил канал и провёл розыгрыш
    async with session_maker() as session:
        await crud.upsert_channel(session, 21, -210, "Котики", None)
    assert (await panel(api))[0]["path"] == [2, 1, 1, 0]
    gid = await make_giveaway(bot, people=0)
    await edit(gid, owner_tg_id=21)
    first = (await panel(api))[0]
    assert first["path"] == [2, 1, 1, 1] and first["people"][-1]["step"] == "out"


async def test_places_end(bot, api, telegram):
    code = await link(api, places=1)
    results = await asyncio.gather(*(state(api, code, user, "POST") for user in (31, 32, 33)))
    assert sorted(results) == ["mine", "over", "over"]
    assert await state(api, code, 34) == "over"
    assert sum([len(await credits(user)) for user in (31, 32, 33)]) == 1 and (await panel(api))[0]["taken"] == 1


async def test_close_and_open_again(bot, api):
    code = await link(api, places=5)
    lid = (await panel(api))[0]["id"]
    assert (await api("POST", f"/api/admin/links/{lid}", ADMIN, json={"closed": True}))[0] == 200
    assert await state(api, code, 41, "POST") == "over" and not await credits(41)
    assert (await api("POST", f"/api/admin/links/{lid}", ADMIN, json={"closed": False}))[0] == 200
    assert await state(api, code, 41, "POST") == "mine"
    assert (await api("POST", "/api/admin/links/99", ADMIN, json={"closed": True}))[0] == 404


async def test_one_unused_present(bot, api):
    """Пока подарок не потрачен, следующий не дают; потратил — можно."""
    one, two = await link(api, "Раз"), await link(api, "Два")
    assert await state(api, one, 51, "POST") == "mine"
    assert await state(api, two, 51, "POST") == "busy" and len(await credits(51)) == 1
    async with session_maker() as session:
        payment = await session.get(Payment, (await credits(51))[0].id)
        payment.status = "used"
        await session.commit()
    assert (await api("GET", f"/api/presents/{one}", 51))[1]["used"] is True
    assert await state(api, two, 51, "POST") == "mine" and len(await credits(51)) == 1


async def test_present_survives_a_break(bot, api, monkeypatch):
    """Бота остановили между «забрал» и выдачей: золотой пост всё равно придёт при следующем открытии."""
    code = await link(api)

    async def broken(*args):
        raise RuntimeError("stopped")

    with monkeypatch.context() as patch:
        patch.setattr(presents, "_give", broken)
        assert (await api("POST", f"/api/presents/{code}", 61))[0] == 500
    assert not await credits(61)
    assert await state(api, code, 61) == "mine" and len(await credits(61)) == 1


async def test_owner_only_looks(bot, api, telegram):
    code = await link(api)
    for method in ("GET", "POST"):
        status, data, _ = await api(method, f"/api/presents/{code}", ADMIN)
        assert status == 200 and data["preview"]
    assert (await panel(api))[0]["path"] == [0, 0, 0, 0] and not await credits(ADMIN)
    for path in ("/api/admin/links", "/api/admin/links/1"):
        assert (await api("POST", path, OWNER, json={"name": "x", "places": 1, "closed": True}))[0] == 404
    assert (await api("GET", "/api/admin/links", OWNER))[0] == 404


@pytest.mark.parametrize("body", [{}, {"name": " ", "places": 1}, {"name": "x", "places": 0}, {"name": "x", "places": 1001}, {"name": "x", "places": True}])
async def test_bad_links(bot, api, body):
    assert (await api("POST", "/api/admin/links", ADMIN, json=body))[0] == 400


async def test_unknown_code_and_erasing(bot, api, telegram):
    for code in ("abcdefghjk", "ABC", "a" * 30, "io10io10io"):
        assert (await api("GET", f"/api/presents/{code}", 71))[0] == 404
    code = await link(api, places=100)
    assert await state(api, code, 71, "POST") == "mine"
    assert not [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == ADMIN]  # о массовых ссылках не пишем
    async with session_maker() as session:
        await crud.delete_user_data(session, 71)
    first = (await panel(api))[0]
    assert first["path"] == [0, 0, 0, 0] and first["taken"] == 1
