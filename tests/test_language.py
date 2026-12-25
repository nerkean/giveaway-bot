"""Язык: выбранный в приложении главнее языка Telegram — в приложении, в чате, в постах и письмах."""
import datetime as dt
from pathlib import Path

from aiogram import methods
from aiogram.types import Chat, Message, Update, User
from conftest import OWNER, dispatcher, edit, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.services import afisha
from bot.utils.time import ZONES, utcnow, zone


async def start(bot, user=OWNER, code="ru"):
    who = User(id=user, is_bot=False, first_name="u", language_code=code)
    message = Message(message_id=1, date=dt.datetime.now(dt.UTC), chat=Chat(id=user, type="private"), from_user=who, text="/privacy")
    await dispatcher().feed_update(bot, Update(update_id=1, message=message))


async def test_choice_beats_telegram(bot, api, telegram):
    me = (await api("GET", "/api/me"))[1]
    assert me["lang"] == "ru" and me["my_lang"] is None and me["tz_set"] is False
    await start(bot)
    russian = telegram.sent(OWNER)[-1]
    assert (await api("POST", "/api/me", json={"lang": "en"}))[0] == 200
    assert (await api("GET", "/api/me"))[1]["my_lang"] == "en"
    await start(bot)
    english = telegram.sent(OWNER)[-1]
    assert english != russian and not any("а" <= letter <= "я" for letter in english.lower())
    # личная кнопка меню сменилась сразу
    assert [c.menu_button.text for c in telegram.calls if isinstance(c, methods.SetChatMenuButton) and c.chat_id == OWNER]


async def test_bad_settings(api):
    for body in ({}, {"lang": "xx"}, {"tz": "Mars"}, {"lang": "en", "tz": "Mars"}, []):
        assert (await api("POST", "/api/me", json=body))[0] == 400, body
    assert (await api("GET", "/api/me"))[1]["my_lang"] is None


async def test_directory_starts_with_own_language(bot, api):
    ids = [await make_giveaway(bot, people=1) for _ in range(3)]
    for number, gid in enumerate(ids):
        await edit(gid, listed="approved", lang="en" if number == 2 else "ru", end_at=utcnow() + dt.timedelta(hours=5 + number), text=f"G{number}")
    assert {row["title"]: row["lang"] for row in (await api("GET", "/api/afisha", 50))[1]} == {"G0": "ru", "G1": "ru", "G2": "en"}
    assert [row["title"] for row in (await api("GET", "/api/home?afisha=1", 50))[1]["afisha"]] == ["G0", "G1", "G2"]


async def test_friday_letter(bot, telegram, monkeypatch):
    ids = [await make_giveaway(bot, people=1) for _ in range(2)]
    await edit(ids[0], listed="approved", lang="ru", text="Русский")
    await edit(ids[1], listed="approved", lang="en", text="English one", end_at=utcnow() + dt.timedelta(hours=9))
    await edit(ids[0], end_at=utcnow() + dt.timedelta(hours=8))
    async with session_maker() as session:
        await crud.upsert_user(session, 60, "x", "X")
        await crud.set_digest(session, 60, on=True, lang="ru")
        await crud.set_lang(session, 60, "en")
        await session.execute(crud.update(crud.User).values(digest_at=utcnow() - dt.timedelta(days=8)))
        await session.commit()
    monkeypatch.setattr(afisha, "last_digest_time", lambda now: now - dt.timedelta(minutes=5))
    await afisha.send_digest(bot)
    letter = telegram.sent(60)[-1]
    assert letter.index("English one") < letter.index("Русский") and "MSK" in letter


def test_zones_exist():
    assert all(zone(name).key == name for name in ZONES) and "Europe/Warsaw" in ZONES


def test_header_name_is_the_same():
    from bot.web.auth import LANG_HEADER
    assert LANG_HEADER in (Path(__file__).parents[1] / "webapp" / "app.js").read_text(encoding="utf-8")
