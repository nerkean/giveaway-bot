"""Викторина на входе, «угадай число» и конкурс с голосованием."""
import re
from datetime import timedelta

import pytest
from conftest import CHANNEL, OWNER, drain, edit, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.services import fairness, play
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow

QUIZ = [{"q": "Кто я?", "o": ["Пёс", "Кошка"], "a": 1}, {"q": "Мой цвет?", "o": ["Чёрный", "Рыжий", "Белый"], "a": 0}]
NUMBER = {"q": "Сколько конфет в банке?", "lo": 1, "hi": 1000, "answer": 417, "salt": "5a" * 16}


def path(gid, tail=""):
    return f"/api/join/{giveaway_code(gid)}{tail}"


async def form(**extra):
    async with session_maker() as session:
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
    return {"v": 1, "ch": channel.id, "t": "Приз", "r": [channel.id], "w": 1,
            "e": (utcnow() + timedelta(days=2)).isoformat(), **extra}


async def test_quiz_at_the_door(bot, api):
    gid = await make_giveaway(bot, people=0, protection="off", quiz=QUIZ, quiz_tries=3)
    view = (await api("GET", path(gid), 1))[1]
    assert view["quiz"]["done"] == 0 and view["quiz"]["left"] == 3 and '"a"' not in str(view["quiz"]).replace("'", '"')
    assert (await api("POST", path(gid), 1, json={}))[1]["code"] == "quiz"
    assert (await api("POST", path(gid, "/challenge"), 1, json={}))[1]["code"] == "quiz"
    wrong = (await api("POST", path(gid, "/quiz"), 1, json={"n": 0, "a": 0}))[1]
    assert (wrong["right"], wrong["left"], wrong["done"]) == (False, 2, 0)
    assert (await api("POST", path(gid, "/quiz"), 1, json={"n": 0, "a": 1}))[1]["done"] == 1
    # второе нажатие на тот же вопрос ничего не портит
    assert (await api("POST", path(gid, "/quiz"), 1, json={"n": 0, "a": 0}))[1] == {"right": False, "done": 1, "left": 2, "total": 2}
    assert (await api("POST", path(gid, "/quiz"), 1, json={"n": 1, "a": 0}))[1]["done"] == 2
    assert (await api("POST", path(gid), 1, json={}))[0] == 200
    for bad in ({"n": 5, "a": 0}, {"n": "0", "a": 0}, {"a": 1}, {"n": True, "a": 1}):
        assert (await api("POST", path(gid, "/quiz"), 2, json=bad))[0] == 400


async def test_quiz_attempts_end(bot, api):
    gid = await make_giveaway(bot, people=0, quiz=QUIZ[:1], quiz_tries=1)
    assert (await api("POST", path(gid, "/quiz"), 4, json={"n": 0, "a": 0}))[1]["left"] == 0
    assert (await api("POST", path(gid, "/quiz"), 4, json={"n": 0, "a": 1}))[0] == 403
    assert (await api("POST", path(gid, "/challenge"), 4, json={}))[1]["code"] == "blocked"
    assert (await api("GET", path(gid), 4))[1]["quiz"]["out"]
    # удалить данные и начать заново не выйдет: отказ хранится до конца розыгрыша
    async with session_maker() as session:
        await crud.delete_user_data(session, 4)
    assert (await api("POST", path(gid, "/quiz"), 4, json={"n": 0, "a": 1}))[0] == 403
    guard = (await api("GET", f"/api/giveaways/{gid}/protection"))[1]
    assert [b["reason"] for b in guard["blocked"]] == ["quiz"]
    assert (await api("POST", f"/api/giveaways/{gid}/protection", json={"user_id": 4, "action": "allow"}))[0] == 200
    assert (await api("POST", path(gid, "/challenge"), 4, json={}))[0] == 200


async def test_forms(bot, api, telegram):
    number = {"md": "number", "tk": {"q": "Сколько?", "lo": 1, "hi": 100, "an": 42}}
    status, created, _ = await api("POST", "/api/giveaways", json=await form(**number, qz=QUIZ[:1], qt=3))
    post = telegram.sent(CHANNEL)[-1]
    assert status == 201 and "Угадай число от 1 до 100" in post and "Кто я?" in post
    assert "42" not in re.sub(r"<tg-time.*?</tg-time>", "", post)  # ответа в посте нет, а время итогов бывает и 19:42
    detail = (await api("GET", f"/api/giveaways/{created['id']}"))[1]
    assert detail["task"]["answer"] == 42 and "salt" not in detail["task"] and detail["quiz"][0]["a"] == 1
    bad = (
        {"md": "number", "tk": {"q": "Сколько?", "lo": 1, "hi": 100, "an": 420}}, {"md": "number", "tk": {"q": "", "lo": 1, "hi": 9, "an": 4}},
        {"md": "number", "tk": {"q": "x", "lo": 1, "hi": "9", "an": 4}}, {"md": "dice"}, {"md": "contest", "tk": {"q": "Кличка"}},
        {"qz": QUIZ}, {"qz": [{"q": "a", "o": ["да", "Да"], "a": 0}]}, {"qz": [{"q": "a", "o": ["да"], "a": 0}]},
        {"qz": [{"q": "a", "o": ["да", "нет"], "a": 2}]}, {"qz": QUIZ[:1], "qt": 7},
    )
    for extra in bad:
        assert (await api("POST", "/api/giveaways", json=await form(**extra)))[0] == 400, extra


async def test_closest_number_wins(bot, api, telegram):
    gid = await make_giveaway(bot, people=0, winners=2, protection="off", mode="number", task=NUMBER, prizes=["Худи", "Стикер"])
    for user, guess in ((1, 100), (2, 400), (3, 430), (4, 999)):
        assert (await api("POST", path(gid), user, json={"guess": guess}))[0] == 200
    assert (await api("POST", path(gid), 5, json={"guess": 1001}))[1]["code"] == "play"
    assert (await api("POST", path(gid), 5, json={}))[0] == 400
    assert (await api("POST", path(gid, "/play"), 4, json={"guess": 418}))[0] == 200  # передумал
    task = (await api("GET", path(gid), 4))[1]["task"]
    assert task["mine"] == 418 and "answer" not in task and task["seal"] == fairness.seal(417, NUMBER["salt"])
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        winners = await crud.list_winners(session, gid)
    assert [(w.user_tg_id, w.place, w.score) for w in winners] == [(4, 1, 1), (3, 2, 13)]
    text = telegram.sent(CHANNEL)[-1]
    assert "Правильный ответ: <b>417</b>" in text and "ответ 418" in text
    after = (await api("GET", path(gid), 2))[1]["task"]
    assert after["answer"] == 417 and after["score"] == 17
    data = await (await api.client.get(f"/verify/{giveaway_code(gid)}")).json()
    assert fairness.seal(data["task"]["answer"], data["task"]["salt"]) == task["seal"]
    order = fairness.draw_order(data["tickets"], data["beacon"]["randomness"], data["scores"])
    assert order[:2] == [w["ticket"] for w in data["winners"]]
    # замена — следующий по точности
    new = await gw.reroll_winner(bot, gid, 4)
    assert new.user_tg_id == 2 and (await api("POST", path(gid, "/play"), 2, json={"guess": 5}))[0] == 409


async def test_equal_answers_are_decided_by_the_beacon(bot):
    gid = await make_giveaway(bot, people=12, protection="off", mode="number", task=NUMBER)
    async with session_maker() as session:
        for person in await crud.list_participants(session, gid):
            person.guess = 417
        await session.commit()
    await gw.finish_now(bot, gid)
    async with session_maker() as session:
        draw = await crud.get_draw(session, gid)
    assert draw.winners == fairness.draw_order(draw.tickets, draw.randomness)[:1]


async def contest(bot, api, people=4, **values):
    gid = await make_giveaway(bot, people=0, protection="off", mode="contest", task={"q": "Придумай кличку"}, **values)
    for user in range(1, people + 1):
        assert (await api("POST", path(gid), user, json={"work": f"Кличка номер {user}"}))[0] == 200
    works = {}
    for user in range(1, people + 1):
        for item in (await api("GET", path(gid, "/works"), user))[1]["items"]:
            if item["mine"]:
                works[user] = item["id"]
    return gid, works


async def test_contest(bot, api, telegram):
    gid, works = await contest(bot, api, winners=2)
    listing = (await api("GET", path(gid, "/works"), 20))[1]
    assert listing["total"] == 4 and listing["left"] == 3 and not {"votes", "username"} & set(listing["items"][0])
    orders = {tuple(i["id"] for i in (await api("GET", path(gid, "/works"), u))[1]["items"]) for u in range(20, 32)}
    assert len(orders) > 1  # порядок у зрителей разный

    async def vote(user, author, on=True):
        return await api("POST", path(gid, "/vote"), user, json={"id": works[author], "on": on})

    assert (await vote(3, 3))[1]["code"] == "self"
    for user, authors in ((20, (3, 1, 2)), (21, (3, 1)), (22, (3,))):
        for author in authors:
            assert (await vote(user, author))[0] == 200
    assert (await vote(20, 4))[1]["code"] == "spent"
    mine = (await api("GET", path(gid, "/works"), 20))[1]["picked"]
    assert {item["id"] for item in mine} == {works[1], works[2], works[3]} and mine[0]["text"].startswith("Кличка")
    assert (await vote(20, 2, on=False))[1]["left"] == 1 and (await vote(20, 4))[0] == 200
    assert (await vote(21, 3))[1]["left"] == 1  # второй раз за то же — не второй голос
    telegram.subscribers.discard(30)
    assert (await vote(30, 1))[1]["code"] == "conditions"
    assert (await api("GET", path(gid, "/works"), 3))[1]["own"] == 3
    assert (await api("POST", path(gid, "/play"), 3, json={"work": "Подменю текст"}))[1]["code"] == "play"
    assert (await api("POST", path(gid, "/play"), 2, json={"work": "Уголёк"}))[0] == 200
    board = (await api("GET", f"/api/giveaways/{gid}/works"))[1]
    assert [row["votes"] for row in board] == [3, 2, 1, 0] and (await api("GET", f"/api/giveaways/{gid}/works", 20))[0] == 404
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        assert [(w.user_tg_id, w.score) for w in await crud.list_winners(session, gid)] == [(3, 3), (1, 2)]
    assert "«Кличка номер 3», голосов: 3" in telegram.sent(CHANNEL)[-1]
    final = (await api("GET", path(gid, "/works"), 20))[1]
    assert final["over"] and [i["votes"] for i in final["items"]] == [3, 2, 1, 0] and final["items"][0]["username"] == "u3"
    data = await (await api.client.get(f"/verify/{giveaway_code(gid)}")).json()
    order = fairness.draw_order(data["tickets"], data["beacon"]["randomness"], data["scores"], most=True)
    assert order[:2] == [w["ticket"] for w in data["winners"]]


async def test_hidden_work_cannot_win(bot, api):
    gid, works = await contest(bot, api, people=3)
    await api("POST", path(gid, "/vote"), 20, json={"id": works[1]})
    for user in (21, 22, 23, 23):
        assert (await api("POST", path(gid, "/flag"), user, json={"id": works[1]}))[0] == 200
    assert (await api("GET", path(gid, "/works"), 20))[1]["total"] == 2
    assert (await api("GET", path(gid), 1))[1]["task"]["hidden"]
    board = (await api("GET", f"/api/giveaways/{gid}/works"))[1]
    assert board[0]["flags"] == 3 and board[0]["hidden"]
    assert (await api("POST", f"/api/giveaways/{gid}/works", json={"id": works[1], "hidden": False}))[0] == 200
    assert (await api("GET", path(gid, "/works"), 20))[1]["total"] == 3
    await api("POST", f"/api/giveaways/{gid}/works", json={"id": works[1], "hidden": True})
    await gw.finish_now(bot, gid)
    async with session_maker() as session:
        [winner] = await crud.list_winners(session, gid)
        assert winner.user_tg_id != 1 and len((await crud.get_draw(session, gid)).tickets) == 2


async def test_one_device_one_voter(bot, api):
    gid, works = await contest(bot, api, people=2)
    await edit(gid, protection="standard")
    _, _, device = await api("GET", path(gid), 20)
    body = {"id": works[1], "fp": "a" * 64}
    assert (await api("POST", path(gid, "/vote"), 20, json=body))[0] == 400  # без метки устройства
    assert (await api("POST", path(gid, "/vote"), 20, device=device, json=body))[0] == 200
    assert (await api("POST", path(gid, "/vote"), 21, device=device, json=body))[1]["code"] == "twin"
    assert (await api("POST", path(gid, "/vote"), 20, device=device, json={**body, "id": works[2]}))[0] == 200


@pytest.mark.parametrize("text", ["a", "x" * 281, "Заходи на t.me/spam", "пиши @my_channel", "https://x.example"])
def test_bad_works(text):
    with pytest.raises(play.PlayError):
        play.clean_work(text)


def test_good_work():
    assert play.clean_work("  Чёрная   клякса \n\n\n\n спит ") == "Чёрная клякса\n\nспит"
