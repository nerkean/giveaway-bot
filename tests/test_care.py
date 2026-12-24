"""Где организаторы останавливаются, ошибки с телефонов, «Что-то не так?» и ответы владельца."""
import datetime as dt
import json
from datetime import timedelta

import aiohttp
import pytest
from aiogram import methods
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from conftest import dispatcher, edit, make_giveaway

from bot.database import crud, growth
from bot.database.engine import session_maker
from bot.services import care
from bot.utils.time import utcnow

ADMIN = 900


@pytest.fixture(autouse=True)
def fresh_quotas(monkeypatch):
    for name in ("letters", "slips", "all_slips"):
        monkeypatch.setattr(care, name, care.Quota(getattr(care, name).count))


async def people(*ids, days=0):
    async with session_maker() as session:
        for user_id in ids:
            user = await crud.upsert_user(session, user_id, f"u{user_id}", f"u{user_id}")
            user.created_at = utcnow() - timedelta(days=days)
        await session.commit()


async def path(**kw):
    async with session_maker() as session:
        return await growth.path(session, **kw)


# ---------------------------------------------------------------- путь организатора


async def test_path(bot, api):
    assert await path() == [0, 0, 0, 0, 0, 0]
    await people(11, 12, 13, 14)
    await people(15, days=20)
    async with session_maker() as session:
        for user_id in (12, 13, 14):
            await crud.upsert_channel(session, user_id, -100 - user_id, "Канал", None)
    assert await path() == [5, 3, 0, 0, 0, 0]
    assert (await api("GET", "/api/me", 13))[1]["steps"] == {"new": False, "look": False}
    for user_id, step in ((13, "new"), (14, "new"), (14, "look"), (14, "look")):
        assert (await api("POST", f"/api/steps/{step}", user_id))[0] == 200
    assert (await api("GET", "/api/me", 14))[1]["steps"] == {"new": True, "look": True}
    assert await path() == [5, 3, 2, 1, 0, 0]
    assert await path(since=utcnow() - timedelta(days=7)) == [4, 3, 2, 1, 0, 0]
    assert await path(skip=[14, 15]) == [3, 2, 1, 0, 0, 0]
    # розыгрыш без отметок (создан в чате или до их появления) всё равно считается пройденным путём
    await make_giveaway(bot, people=3)
    assert await path() == [6, 4, 3, 2, 1, 0]
    second = await make_giveaway(bot, people=0)
    assert await path() == [6, 4, 3, 2, 1, 1]
    await edit(second, message_id=None)  # так и не вышел
    assert await path() == [6, 4, 3, 2, 1, 0]


async def test_participants_are_not_organizers(bot):
    """Участник, заглянувший в приложение, не портит картину, пока не подключит канал."""
    await make_giveaway(bot, people=3)
    before = await path()
    await people(1, 2, 3)
    assert await path() == before
    async with session_maker() as session:
        await crud.upsert_channel(session, 2, -777, "Свой", None)
    assert await path() == [before[0] + 1, before[1] + 1, *before[2:]]


async def test_path_in_the_panel(bot, api):
    await people(11)
    await people(ADMIN)
    data = (await api("GET", "/api/admin", ADMIN))[1]["path"]
    assert data == {"week": [1, 0, 0, 0, 0, 0], "month": [1, 0, 0, 0, 0, 0], "all": [1, 0, 0, 0, 0, 0]}  # без самого владельца
    assert (await api("POST", "/api/steps/other", 11))[0] == 404


# ---------------------------------------------------------------- ошибки с телефонов


async def notes(api):
    return (await api("GET", "/api/admin/errors", ADMIN))[1]


async def test_phone_errors(bot, api, telegram):
    slip = {"m": "TypeError: x is null", "s": "at draw (app.js:10:4)\nat load (app.js:90:1)", "p": "new", "d": "android 11.2"}
    for user_id in (11, 12):
        assert (await api("POST", "/api/oops", user_id, json=slip))[0] == 200
    await api("POST", "/api/oops", 11, json={**slip, "s": "at other (play.js:1:1)"})
    found = await notes(api)
    assert [(n["source"], n["count"]) for n in found] == [("app:new", 1), ("app:new", 2)]
    assert "x is null" in found[1]["text"] and "android 11.2" in found[1]["text"] and "11" not in found[1]["text"].replace("11.2", "")
    assert not telegram.calls  # в чат такие ошибки не сыплются
    assert (await api("POST", "/api/oops", 11, data="{"))[0] == 400
    assert (await api("POST", "/api/oops", 11, json=[]))[0] == 400
    assert (await api("POST", "/api/oops", 11, json={"m": ""}))[0] == 200 and len(await notes(api)) == 2


async def test_phone_errors_are_limited(bot, api, monkeypatch):
    monkeypatch.setattr(care, "slips", care.Quota(3))
    for number in range(6):
        await api("POST", "/api/oops", 11, json={"m": f"Error {number}"})
    assert len(await notes(api)) == 3
    monkeypatch.setattr(care, "all_slips", care.Quota(1))
    for user_id in (21, 22):
        await api("POST", "/api/oops", user_id, json={"m": f"From {user_id}"})
    assert len(await notes(api)) == 4


def test_clean():
    assert care.clean("at https://a.b/app/#tgWebAppData=user%3D1&hash=2 end\x00\nx", 100) == "at https://a.b/app/#… end\nx"
    assert care.clean(None, 5) == care.clean({"a": 1}, 5) == "" and care.clean("abcdef", 3) == "abc"


# ---------------------------------------------------------------- «Что-то не так?»


def letters(telegram):
    return [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == ADMIN]


async def test_letter(bot, api, telegram):
    status, answer, _ = await api("POST", "/api/care", 11, json={"t": "Не выбирается <b>канал</b>", "p": "Создание", "d": "Android 14", "e": "HTTP 502"})
    assert (status, answer) == (200, {"ok": True})
    letter = letters(telegram)[0]
    for part in ("Не выбирается &lt;b&gt;канал&lt;/b&gt;", "@u11", "<code>11</code>", "Создание", "Android 14", "HTTP 502"):
        assert part in letter.text
    assert letter.reply_markup.inline_keyboard[0][0].callback_data == "care:11:ru"
    assert (await api("POST", "/api/care", 11, json={"t": " а "}))[0] == 400
    assert (await api("POST", "/api/care", 11, json="?"))[0] == 400
    assert len(letters(telegram)) == 1


async def test_letter_with_a_screenshot(bot, api, telegram):
    def form(ctype):
        data = aiohttp.FormData()
        data.add_field("form", json.dumps({"t": "", "p": "Каналы"}))
        data.add_field("photo", b"\xff\xd8JPEG", filename="s.jpg", content_type=ctype)
        return data

    assert (await api("POST", "/api/care", 11, data=form("image/jpeg")))[0] == 200
    text, photo = telegram.calls[-2:]
    assert isinstance(text, methods.SendMessage) and isinstance(photo, methods.SendPhoto) and photo.reply_parameters.message_id
    assert (await api("POST", "/api/care", 11, data=form("text/html")))[0] == 400


async def test_huge_picture(bot, api, telegram):
    for path, fields in (("/api/care", {"t": "Смотри"}), ("/api/giveaways", {})):
        data = aiohttp.FormData()
        data.add_field("form", json.dumps(fields))
        data.add_field("photo", b"x" * (10 * 1024 * 1024 + 1), filename="s.jpg", content_type="image/jpeg")
        status, answer, _ = await api("POST", path, 11, data=data)
        assert status == 400 and "10 МБ" in answer["error"]
    assert not letters(telegram)


async def test_letter_did_not_reach(bot, api, telegram):
    telegram.blocked.add(ADMIN)
    assert (await api("POST", "/api/care", 11, json={"t": "Помоги"}))[0] == 502
    telegram.blocked.clear()
    for _ in range(care.letters.count - 1):
        assert (await api("POST", "/api/care", 11, json={"t": "Помоги"}))[0] == 200
    assert (await api("POST", "/api/care", 11, json={"t": "Помоги"}))[0] == 429
    assert (await api("POST", "/api/care", 12, json={"t": "Помоги"}))[0] == 200


# ---------------------------------------------------------------- ответы владельца


def message(sender, text, reply_to=None):
    who = User(id=sender, is_bot=False, first_name="u", username=f"u{sender}", language_code="ru")
    return Message(message_id=77, date=dt.datetime.now(dt.UTC), chat=Chat(id=sender, type="private"), from_user=who, text=text, reply_to_message=reply_to)


async def feed(bot, **update):
    await dispatcher().feed_update(bot, Update(update_id=1, **update))


async def sent_letter(api, telegram, lang_user=11):
    await api("POST", "/api/care", lang_user, json={"t": "Помоги"})
    call = letters(telegram)[-1]
    return Message(message_id=70, date=dt.datetime.now(dt.UTC), chat=Chat(id=ADMIN, type="private"), text="Письмо", reply_markup=call.reply_markup)


async def test_answer_by_reply(bot, api, telegram):
    letter = await sent_letter(api, telegram)
    await feed(bot, message=message(ADMIN, "Уже починила", letter))
    assert "Уже починила" in telegram.sent(11)[-1] and "Ответ" in telegram.sent(11)[-1]
    assert telegram.sent(ADMIN)[-1] == "Передала. Мур!"
    await feed(bot, message=message(12, "Я не админ", letter))
    assert len(telegram.sent(11)) == 1


async def test_answer_by_button(bot, api, telegram):
    letter = await sent_letter(api, telegram)
    who = User(id=ADMIN, is_bot=False, first_name="a", language_code="ru")
    query = CallbackQuery(id="1", from_user=who, chat_instance="x", data="care:11:ru", message=letter)
    await feed(bot, callback_query=query)
    assert "следующим сообщением" in telegram.sent(ADMIN)[-1]
    await feed(bot, message=message(ADMIN, "Держи"))
    assert "Держи" in telegram.sent(11)[-1]
    await feed(bot, message=message(ADMIN, "Это уже не ответ"))
    assert len(telegram.sent(11)) == 1
    await feed(bot, callback_query=query)
    await feed(bot, message=message(ADMIN, "/cancel"))
    await feed(bot, message=message(ADMIN, "Передумала"))
    assert len(telegram.sent(11)) == 1


async def test_answer_does_not_reach(bot, api, telegram):
    letter = await sent_letter(api, telegram)
    telegram.blocked.add(11)
    await feed(bot, message=message(ADMIN, "Ты где?", letter))
    assert "tg://user?id=11" in telegram.sent(ADMIN)[-1]
