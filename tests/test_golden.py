"""Золотые чернила: билеты за друзей, кнопка, напоминание, выгрузка и общая статистика."""
import hashlib
from datetime import timedelta

import pytest
from aiogram import methods
from conftest import CHANNEL, OWNER, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Participant
from bot.services import billing, golden
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow


async def golden_giveaway(bot, people=0, winners=1, **values):
    gid = await make_giveaway(bot, people=people, winners=winners, protection="off")
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, is_premium=True, **values)
    return gid


async def join(api, gid, user, ref=None):
    path = f"/api/join/{giveaway_code(gid)}" + (f"-r{ref}" if ref else "")
    view = (await api("GET", path, user))[1]
    status, reply, _ = await api("POST", path, user, json={})
    return status, view, reply


async def ticket(gid, user):
    async with session_maker() as session:
        return (await crud.get_participant(session, gid, user)).ticket


async def bonus(gid, user):
    async with session_maker() as session:
        return await crud.count_bonus(session, gid, user)


async def subscribe(user=OWNER):
    async with session_maker() as session:
        await billing.record_payment(session, user_id=user, kind="sub", stars=150, charge_id=f"s{user}", paid_at=utcnow(),
                                     until=utcnow() + timedelta(days=30))


async def test_friend_gives_a_ticket(bot, api):
    gid = await golden_giveaway(bot, friends=True)
    await join(api, gid, 1)
    mine = await ticket(gid, 1)
    view = (await api("GET", f"/api/join/{giveaway_code(gid)}", 1))[1]
    assert view["link"].endswith(f"-r{mine}") and view["friends"] == {"tickets": [], "max": 5} and view["golden"]
    assert (await join(api, gid, 2, ref=mine))[0] == 200
    assert await bonus(gid, 1) == 1 and await bonus(gid, 2) == 0
    [extra] = (await api("GET", f"/api/join/{giveaway_code(gid)}", 1))[1]["friends"]["tickets"]
    assert len(extra) == 16 and extra != mine  # свои билеты человек видит, чтобы проверить итоги
    # повторное открытие и чужая ссылка второй билет не дают
    await join(api, gid, 2, ref=mine)
    await join(api, gid, 1, ref=await ticket(gid, 2))
    assert (await bonus(gid, 1), await bonus(gid, 2)) == (1, 0)
    # пригласить себя или прийти по поддельной ссылке нельзя
    await join(api, gid, 3, ref="0" * 16)
    assert await bonus(gid, 1) == 1
    # не больше пяти билетов на человека
    for friend in range(10, 18):
        await join(api, gid, friend, ref=mine)
    assert await bonus(gid, 1) == 5
    async with session_maker() as session:
        assert (await crud.invites_by_user(session, gid))[1] == 9


async def test_first_invitation_wins(bot, api, telegram):
    gid = await golden_giveaway(bot, friends=True)
    await join(api, gid, 1)
    await join(api, gid, 2)
    first, second = await ticket(gid, 1), await ticket(gid, 2)
    await api("GET", f"/api/join/{giveaway_code(gid)}-r{first}", 3)  # открыл по ссылке первого
    await join(api, gid, 3, ref=second)  # а вступил по ссылке второго
    assert (await bonus(gid, 1), await bonus(gid, 2)) == (1, 0)


async def test_ordinary_giveaway_ignores_invitations(bot, api):
    gid = await make_giveaway(bot, people=0, protection="off")
    await join(api, gid, 1)
    await join(api, gid, 2, ref=await ticket(gid, 1))
    assert await bonus(gid, 1) == 0
    assert "-r" not in (await api("GET", f"/api/join/{giveaway_code(gid)}", 1))[1]["link"]


async def test_bonus_disappears_with_the_friend(bot, api):
    gid = await golden_giveaway(bot, friends=True)
    await join(api, gid, 1)
    await join(api, gid, 2, ref=await ticket(gid, 1))
    await join(api, gid, 3, ref=await ticket(gid, 1))
    assert (await api("DELETE", "/api/me", 2))[0] == 200
    assert await bonus(gid, 1) == 1
    async with session_maker() as session:
        await crud.remove_participant(session, await crud.get_participant(session, gid, 3))
    assert await bonus(gid, 1) == 0


@pytest.mark.parametrize("winners", [1, 3])
async def test_draw_with_bonus_tickets_is_verifiable(bot, api, telegram, winners):
    gid = await golden_giveaway(bot, friends=True)
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, winners_count=winners)
    for user in range(1, 7):
        await join(api, gid, user)
    for friend in range(20, 40):
        await join(api, gid, friend, ref=await ticket(gid, 1 + friend % 4))
    telegram.subscribers -= {2, 21, 22}
    result = await gw.finish_now(bot, gid)
    people = [w.user_tg_id for w in result.winners]
    assert len(people) == len(set(people)) == winners and 2 not in people  # один человек — один приз

    async def check():
        data = await (await api.client.get(f"/verify/{giveaway_code(gid)}")).json()
        assert len(data["tickets"]) == 26 + 20
        value = data["beacon"]["randomness"]
        queue = sorted(data["tickets"], key=lambda x: hashlib.sha256(f"{value}:{x}".encode()).hexdigest())
        assert {w["ticket"] for w in data["winners"]} == set([x for x in queue if x not in data["passed"]][:winners])
        assert all(w["username"] for w in data["winners"])
        return data

    before = await check()
    # замена: тот, кого заменили, не вернётся ни с одним из своих билетов
    replaced = []
    for _ in range(4):
        async with session_maker() as session:
            old = (await crud.list_winners(session, gid))[0].user_tg_id
        replaced.append(old)
        new = await gw.reroll_winner(bot, gid, old)
        assert new.user_tg_id not in replaced
    after = await check()
    assert after["tickets"] == before["tickets"] and list(after["passed"].values()).count("replaced") == 4


async def test_custom_button_and_friends_line(bot, api, telegram):
    await subscribe()
    async with session_maker() as session:
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
    form = {"v": 1, "ch": channel.id, "t": "Приз", "r": [channel.id], "w": 1, "e": (utcnow() + timedelta(days=2)).isoformat()}
    options = {"bt": "  Хочу   худи! ", "bs": "success", "rm": 60, "fr": True}
    status, created, _ = await api("POST", "/api/giveaways", json={**form, "go": options})
    post = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == CHANNEL][-1]
    button = post.reply_markup.inline_keyboard[0][0]
    assert status == 201 and (button.text, button.style) == ("Хочу худи! (0)", "success")
    assert "позови друга" in post.text and "klyaksaa_app" not in post.text
    assert (await api("GET", f"/api/giveaways/{created['id']}"))[1]["options"] == {
        "bt": "Хочу худи!", "bs": "success", "rm": 60, "fr": True, "kw": "", "kh": "", "cs": []}
    for bad in ({"bt": "x" * 25}, {"bs": "gold"}, {"rm": 5}, "text"):
        assert (await api("POST", "/api/giveaways", json={**form, "go": bad}))[0] == 400


async def test_free_post_ignores_golden_options(bot, api, telegram):
    async with session_maker() as session:
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
    form = {"v": 1, "ch": channel.id, "t": "Приз", "r": [channel.id], "w": 1, "e": (utcnow() + timedelta(days=2)).isoformat(),
            "go": {"bt": "Даром!", "bs": "danger", "rm": 60, "fr": True}}
    assert (await api("POST", "/api/giveaways", json=form))[0] == 201
    post = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == CHANNEL][-1]
    assert post.reply_markup.inline_keyboard[0][0].style is None and "позови друга" not in post.text


async def test_reminder_is_sent_once(bot, telegram):
    gid = await golden_giveaway(bot, people=6, remind_before=60)
    await golden.send_reminders(bot)
    assert not [t for t in telegram.sent(CHANNEL) if "Скоро итоги" in t]  # до итогов ещё три часа
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, end_at=utcnow() + timedelta(minutes=58))
    await gw.resume_unfinished(bot)
    await golden.send_reminders(bot)
    [text] = [t for t in telegram.sent(CHANNEL) if "Скоро итоги" in t]
    assert "58 мин" in text and "6" in text
    reply = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == CHANNEL][-1]
    assert reply.reply_parameters and reply.reply_markup.inline_keyboard


async def test_no_reminder_right_before_the_end(bot, telegram):
    await golden_giveaway(bot, remind_before=60, end_at=utcnow() + timedelta(minutes=2))
    await golden.send_reminders(bot)
    assert not [t for t in telegram.sent(CHANNEL) if "Скоро итоги" in t]


async def test_export(bot, api, telegram, giveaway):
    assert (await api("POST", f"/api/giveaways/{giveaway}/export"))[0] == 402
    gid = await golden_giveaway(bot, people=3, friends=True)
    assert (await api("POST", f"/api/giveaways/{gid}/export", 200))[0] == 404
    assert (await api("POST", f"/api/giveaways/{gid}/export"))[0] == 200
    document = [c for c in telegram.calls if isinstance(c, methods.SendDocument)][-1]
    table = document.document.data.decode("utf-8-sig").splitlines()
    assert document.chat_id == OWNER and len(table) == 4 and table[1].startswith("1;@u1;")


async def test_overall_stats(bot, api):
    first = await golden_giveaway(bot, people=5)
    await golden_giveaway(bot, people=3)
    assert (await api("GET", "/api/stats"))[0] == 402
    await subscribe()
    _, data, _ = await api("GET", "/api/stats?tz=-180")
    assert (data["giveaways"], data["participants"], data["people"]) == (2, 8, 5)
    assert [p["count"] for p in data["loyal"]] == [2, 2, 2] and sum(map(sum, data["heat"])) == 8
    assert (await api("GET", f"/api/giveaways/{first + 1}/insight"))[1]["audience"]["returning"] == 3


async def test_audience_does_not_leak_to_others(bot, api):
    gid = await golden_giveaway(bot, people=2)
    for path in ("insight", "export"):
        method = "GET" if path == "insight" else "POST"
        assert (await api(method, f"/api/giveaways/{gid}/{path}", 200))[0] == 404
    async with session_maker() as session:
        session.add(Participant(giveaway_id=gid, user_tg_id=OWNER + 1))
        await session.commit()
    assert (await api("GET", f"/api/join/{giveaway_code(gid)}", OWNER + 1))[1]["friends"] is None
