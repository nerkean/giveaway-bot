"""Участие и защита от вторых аккаунтов."""
import asyncio

import pytest
from conftest import make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.services import antifraud as af

PHONE_A, PHONE_B = "a" * 64, "b" * 64


@pytest.fixture
def join(api):
    async def run(gid, user, device=None, fp=PHONE_A, ip="8.8.8.8", right=True):
        """Проходит весь путь участника. Возвращает (статус, код или True, метка устройства)."""
        code = af.giveaway_code(gid)
        if device is None:
            _, _, device = await api("GET", f"/api/join/{code}", user)
        status, task, _ = await api("POST", f"/api/join/{code}/challenge", user)
        if status != 200:
            return status, task["code"], device
        answer = af.challenges._items[(gid, user)].answer
        body = {"challenge": task["id"], "answer": answer if right else (answer + 1) % 6, "fp": fp}
        status, reply, _ = await api("POST", f"/api/join/{code}", user, device=device, ip=ip, json=body)
        return status, reply.get("code") or reply["ok"], device

    return run


async def test_second_account_on_same_phone(bot, api, join):
    gid = await make_giveaway(bot, people=0)
    status, _, device = await join(gid, 1)
    assert status == 200
    assert (await join(gid, 2, device=device, fp=PHONE_B, ip="1.1.1.1"))[:2] == (403, "blocked")
    _, data, _ = await api("GET", f"/api/giveaways/{gid}/protection")
    assert [(b["user_id"], b["match"]["user_id"]) for b in data["blocked"]] == [(2, 1)]
    # организатор может допустить человека
    assert (await api("POST", f"/api/giveaways/{gid}/protection", json={"action": "allow", "user_id": 2}))[0] == 200
    assert (await join(gid, 2, device=device))[:2] == (200, True)


async def test_race_from_one_phone(bot, api, join):
    gid = await make_giveaway(bot, people=0)
    _, _, device = await api("GET", f"/api/join/{af.giveaway_code(gid)}", 1)
    replies = await asyncio.gather(*(join(gid, user, device=device) for user in (1, 2, 3)))
    assert sorted(r[0] for r in replies) == [200, 403, 403]


async def test_strict_blocks_similar_phone(bot, join):
    gid = await make_giveaway(bot, people=0, protection="strict")
    await join(gid, 1)
    assert (await join(gid, 2))[:2] == (403, "blocked")
    assert (await join(gid, 3, ip="9.9.9.9"))[:2] == (200, True)


async def test_captcha(bot, join):
    gid = await make_giveaway(bot, people=0)
    for _ in range(5):
        assert (await join(gid, 7, right=False))[:2] == (400, "challenge")
    assert (await join(gid, 7))[:2] == (429, "locked")


async def test_needs_subscription(bot, api):
    gid = await make_giveaway(bot, people=0)
    _, reply, _ = await api("POST", f"/api/join/{af.giveaway_code(gid)}", 77, json={})
    assert reply["code"] == "conditions"


async def test_forged_link_and_device(bot, api, join):
    gid = await make_giveaway(bot, people=0)
    assert (await api("GET", f"/api/join/{gid}-000000000000", 1))[0] == 404
    assert (await join(gid, 3, device="f" * 32 + "." + "0" * 24))[:2] == (400, "bad_request")


async def test_device_hashes_are_wiped(bot, api, join):
    gid = await make_giveaway(bot, people=0)
    await join(gid, 1)
    async with session_maker() as session:
        assert (await crud.get_participant(session, gid, 1)).device_hash
    assert (await api("POST", f"/api/giveaways/{gid}/finish"))[0] == 200
    async with session_maker() as session:
        person = await crud.get_participant(session, gid, 1)
        assert (person.device_hash, person.fp_hash, person.ip_hash) == (None, None, None)


def test_client_ip():
    assert af.client_ip("127.0.0.1", "6.6.6.6, 8.8.8.8") == "8.8.8.8"  # первый адрес подделан клиентом
    assert af.client_ip("9.9.9.9", "6.6.6.6") == "9.9.9.9"  # запрос пришёл не через прокси
