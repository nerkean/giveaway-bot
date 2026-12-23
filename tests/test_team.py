"""Совместные розыгрыши с каналами-партнёрами."""
from datetime import timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramBadRequest
from conftest import CHANNEL, OWNER, drain, edit, make_giveaway
from test_play import form, path

from bot.database import crud
from bot.database import partners as db
from bot.database.engine import session_maker
from bot.database.models import GiveawayStatus
from bot.services import scheduler as gw
from bot.services import team
from bot.services.antifraud import giveaway_code, partner_code, split_ref
from bot.services.giveaway_post import counter_updater
from bot.utils.time import utcnow

FIRST, SECOND = (201, -2001), (202, -2002)


async def connect(user, chat, title):
    async with session_maker() as session:
        await crud.upsert_user(session, user, f"u{user}", f"Организатор {user}")
        channel, _ = await crud.upsert_channel(session, user, chat, title, None)
    return channel.id


async def gather(bot, api, **extra):
    status, created, _ = await api("POST", "/api/giveaways", json=await form(jt=True, **extra))
    assert status == 201, created
    return created["id"]


async def test_whole_way(bot, api, telegram):
    telegram.subscribers |= {201, 202}
    gid = await gather(bot, api)
    await edit(gid, is_premium=True)
    assert not telegram.sent(CHANNEL) and "Приз" in telegram.sent(OWNER)[-1]  # пост пока виден только организатору
    detail = (await api("GET", f"/api/giveaways/{gid}"))[1]
    code = partner_code(gid)
    assert detail["status"] == "gathering" and detail["invite"].endswith(f"c_{code}") and detail["room"] == 10
    one, two = await connect(*FIRST, "Кофе"), await connect(*SECOND, "Книги")
    seen = (await api("GET", f"/api/team/{code}", 201))[1]
    assert seen["host"] == f"u{OWNER}" and [c["title"] for c in seen["channels"]] == ["Кофе"] and seen["me"] is None
    assert (await api("POST", f"/api/team/{code}", 201, json={"ch": one}))[0] == 201
    assert "Кофе" in telegram.sent(OWNER)[-1]
    assert (await api("POST", f"/api/team/{code}", 201, json={"ch": one}))[0] == 409
    assert (await api("POST", f"/api/team/{code}", 202, json={"ch": one}))[0] == 404  # чужой канал
    assert (await api("POST", f"/api/team/{code}", 202, json={"ch": two, "post": False}))[0] == 201
    assert (await api("POST", f"/api/team/{code}", OWNER, json={"ch": 1}))[0] == 409
    assert (await api("POST", f"/api/giveaways/{gid}/publish"))[0] == 200
    # пост вышел у организатора и у первого партнёра, а подписка нужна на все три канала
    assert len(telegram.sent(CHANNEL)) == 1 and len(telegram.sent(FIRST[1])) == 1 and not telegram.sent(SECOND[1])
    assert "Кофе" in telegram.sent(CHANNEL)[0] and "Книги" in telegram.sent(FIRST[1])[0]
    assert "начался" in telegram.sent(201)[-1] and "начался" in telegram.sent(202)[-1]
    [post] = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == FIRST[1]]
    link = post.reply_markup.inline_keyboard[0][0].url
    source = split_ref(link.split("j_")[1]).source
    async with session_maker() as session:
        partner = (await db.with_posts(session, gid))[0]
        assert (await crud.get_giveaway(session, gid)).required_channels == [CHANNEL, FIRST[1], SECOND[1]]
    assert source == partner.id
    await edit(gid, protection="off")
    for user, tail in ((1, ""), (2, f"-s{source}"), (3, f"-s{source}"), (4, "-s999")):
        await api("GET", path(gid, tail), user)
        assert (await api("POST", path(gid, tail), user, json={}))[0] == 200
    stats = (await api("GET", f"/api/team/{code}", 201))[1]["stats"]
    assert (stats["came"], stats["participants"]) == (2, 4)
    [mine] = (await api("GET", "/api/home", 201))[1]["teams"]
    assert (mine["code"], mine["channel"], mine["status"]) == (code, "Кофе", "active")
    assert (await api("GET", "/api/home"))[1]["teams"] == []
    detail = (await api("GET", f"/api/giveaways/{gid}"))[1]
    assert [(p["title"], p["came"]) for p in detail["partners"]] == [("Кофе", 2), ("Книги", 0)] and detail["came"]["came"] == 2
    assert [c["title"] for c in detail["required"]] == ["Канал", "Кофе", "Книги"]
    assert (await api("GET", f"/api/team/{code}", 77))[0] == 404  # приглашение больше не действует
    counter_updater._last_update.clear()
    counter_updater.request(bot, gid)
    await drain()
    assert {c.chat_id for c in telegram.calls if isinstance(c, methods.EditMessageReplyMarkup)} == {CHANNEL, FIRST[1]}
    # правка текста и итоги доходят до обоих каналов
    await api("PATCH", f"/api/giveaways/{gid}", json={"t": "Новый текст"})
    assert {c.chat_id for c in telegram.calls if isinstance(c, methods.EditMessageText) and "Новый текст" in c.text} == {CHANNEL, FIRST[1]}
    async with session_maker() as session:
        assert await crud.has_active_giveaways(session, 201)
    await gw.finish_now(bot, gid)
    await drain()
    for chat in (CHANNEL, FIRST[1]):
        assert len([text for text in telegram.sent(chat) if "Итоги розыгрыша" in text]) == 1
    async with session_maker() as session:
        [winner] = await crud.list_winners(session, gid)
    await gw.reroll_winner(bot, gid, winner.user_tg_id)
    await drain()
    edited = [c.chat_id for c in telegram.calls if isinstance(c, methods.EditMessageMedia)]
    assert set(edited) == {CHANNEL, FIRST[1]}


async def test_partner_results_survive_a_break(bot, api, telegram):
    gid = await gather(bot, api)
    await edit(gid, is_premium=True)
    await api("POST", f"/api/team/{partner_code(gid)}", 201, json={"ch": await connect(*FIRST, "Кофе")})
    await team.launch(bot, gid)
    async with session_maker() as session:
        await crud.add_participant(session, gid, 1, "u1")
    await gw.finish_now(bot, gid)
    await drain()
    await edit(gid, stage="letters", stage_at=utcnow() - timedelta(minutes=5))
    await gw.resume_unfinished(bot)
    await drain()
    assert len([text for text in telegram.sent(FIRST[1]) if "Итоги розыгрыша" in text]) == 1


async def test_places_are_limited(bot, api):
    gid = await gather(bot, api)  # бесплатно: свой канал и один партнёр
    code = partner_code(gid)
    one, two = await connect(*FIRST, "Кофе"), await connect(*SECOND, "Книги")
    assert (await api("POST", f"/api/team/{code}", 201, json={"ch": one}))[0] == 201
    status, answer, _ = await api("POST", f"/api/team/{code}", 202, json={"ch": two})
    assert status == 409 and "Мест больше нет" in answer["error"]
    assert (await api("DELETE", f"/api/team/{code}", 201))[0] == 200
    assert (await api("POST", f"/api/team/{code}", 202, json={"ch": two}))[0] == 201
    partner = (await api("GET", f"/api/giveaways/{gid}"))[1]["partners"][0]["id"]
    assert (await api("DELETE", f"/api/giveaways/{gid}/partners/{partner}", 202))[0] == 404
    assert (await api("DELETE", f"/api/giveaways/{gid}/partners/{partner}"))[0] == 200
    async with session_maker() as session:
        second, _ = await crud.upsert_channel(session, OWNER, -1002, "Второй", None)
    assert (await api("POST", "/api/giveaways", json=await form(jt=True, r=[1, second.id])))[0] == 400
    assert (await api("POST", "/api/giveaways", json=await form(jt=True, pa=(utcnow() + timedelta(hours=2)).isoformat())))[0] == 400


async def test_partner_channel_refuses(bot, api, telegram, monkeypatch):
    gid = await gather(bot, api)
    await api("POST", f"/api/team/{partner_code(gid)}", 201, json={"ch": await connect(*FIRST, "Кофе")})
    real = type(telegram).make_request

    async def picky(self, bot, method, timeout=None):
        if getattr(method, "chat_id", None) == FIRST[1]:
            raise TelegramBadRequest(method=method, message="not enough rights")
        return await real(self, bot, method, timeout)

    monkeypatch.setattr(type(telegram), "make_request", picky)
    await team.launch(bot, gid)
    assert len(telegram.sent(CHANNEL)) == 1 and "не смогла опубликовать" in telegram.sent(201)[-1]
    assert "Не получилось: Кофе" in telegram.sent(OWNER)[-1]


async def test_failed_launch_keeps_the_team(bot, api, telegram):
    gid = await gather(bot, api)
    telegram.errors[methods.SendMessage] = TelegramBadRequest(method=None, message="no rights")
    assert (await api("POST", f"/api/giveaways/{gid}/publish"))[0] == 502
    telegram.errors.clear()
    async with session_maker() as session:
        item = await crud.get_giveaway(session, gid)
        assert item.status == GiveawayStatus.GATHERING and item.required_channels == [CHANNEL]
    await edit(gid, end_at=utcnow() + timedelta(minutes=2))
    status, answer, _ = await api("POST", f"/api/giveaways/{gid}/publish")
    assert status == 409 and "До итогов меньше" in answer["error"]
    later = (utcnow() + timedelta(days=1)).isoformat()
    assert (await api("PATCH", f"/api/giveaways/{gid}", json={"e": later, "t": "Новый"}))[0] == 200
    assert (await api("POST", f"/api/giveaways/{gid}/publish"))[0] == 200
    async with session_maker() as session:
        assert (await crud.get_giveaway(session, gid)).closed_at is None


async def test_cancel_and_forgotten_gathering(bot, api, telegram):
    gid = await gather(bot, api)
    assert (await api("POST", f"/api/giveaways/{gid}/cancel"))[0] == 200
    assert (await api("GET", f"/api/team/{partner_code(gid)}", 201))[0] == 404
    old = await gather(bot, api)
    await edit(old, created_at=utcnow() - timedelta(days=40))
    await team.expire(bot)
    async with session_maker() as session:
        assert (await crud.get_giveaway(session, old)).status == GiveawayStatus.CANCELLED
    assert "не собрались" in telegram.sent(OWNER)[-1]


async def test_participant_link_is_not_an_invitation(bot, api):
    gid = await make_giveaway(bot)
    assert (await api("GET", f"/api/team/{giveaway_code(gid)}", 201))[0] == 404
    assert (await api("GET", path(gid).replace(giveaway_code(gid), partner_code(gid)), 201))[0] == 404


@pytest.mark.parametrize(("text", "parts"), [
    ("1-abc", ("1-abc", None, None)), ("1-abc-r0123456789abcdef", ("1-abc", "0123456789abcdef", None)),
    ("1-abc-s7", ("1-abc", None, 7)), ("1-abc-r0123456789abcdef-s12", ("1-abc", "0123456789abcdef", 12)),
])
def test_split_ref(text, parts):
    assert tuple(split_ref(text)) == parts
