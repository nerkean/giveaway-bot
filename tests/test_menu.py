"""Кнопка меню: общая по-русски, личная — тем, у кого Telegram на другом языке."""
import datetime as dt

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    Chat,
    MenuButtonDefault,
    MenuButtonWebApp,
    Message,
    Update,
    User,
)
from conftest import dispatcher, init_data

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.services import menu

HERE = "https://example.test/app/"


@pytest.fixture(autouse=True)
def forget(monkeypatch):
    monkeypatch.setattr(menu, "_refused", set())


def buttons(telegram):
    """[(кому, подпись, адрес)] в порядке вызовов."""
    return [(c.chat_id, getattr(c.menu_button, "text", None), c.menu_button.web_app.url if isinstance(c.menu_button, MenuButtonWebApp) else None)
            for c in telegram.calls if isinstance(c, methods.SetChatMenuButton)]


async def start(bot, user_id, lang):
    who = User(id=user_id, is_bot=False, first_name="u", language_code=lang)
    message = Message(message_id=1, date=dt.datetime.now(dt.UTC), chat=Chat(id=user_id, type="private"), from_user=who, text="/start")
    await dispatcher().feed_update(bot, Update(update_id=1, message=message))


async def open_app(api, user_id, lang):
    response = await api.client.get("/api/me", headers={"X-Telegram-Init-Data": init_data(user_id, lang)})
    assert response.status == 200


async def test_common_button(bot, telegram, monkeypatch):
    await menu.setup(bot)
    assert buttons(telegram) == [(None, "Розыгрыши", HERE)]
    monkeypatch.setattr(settings, "public_url", None)
    await menu.setup(bot)
    assert telegram.calls[-1].menu_button.type == "commands"


async def test_own_language(bot, api, telegram):
    await start(bot, 5, "ru")
    await open_app(api, 5, "uk")
    assert buttons(telegram) == []  # общей кнопки хватает
    await start(bot, 6, "de")
    await start(bot, 6, "de")
    await open_app(api, 6, "en")
    assert buttons(telegram) == [(6, "Giveaways", HERE)]  # один раз
    await open_app(api, 6, "ru")  # сменил язык Telegram
    assert isinstance(telegram.calls[-1].menu_button, MenuButtonDefault)
    await open_app(api, 6, "ru")
    assert len(buttons(telegram)) == 2


async def test_has_not_written_yet(bot, api, telegram):
    telegram.errors[methods.SetChatMenuButton] = TelegramBadRequest(method=None, message="chat not found")
    await open_app(api, 7, "en")
    telegram.errors.clear()
    await open_app(api, 7, "en")
    assert buttons(telegram) == []  # второй раз не пробуем
    await start(bot, 7, "en")
    assert buttons(telegram) == [(7, "Giveaways", HERE)]


async def test_new_address(bot, telegram, monkeypatch):
    for user_id, lang in ((5, "ru"), (6, "en"), (7, "en")):
        await start(bot, user_id, lang)
    telegram.calls.clear()
    await menu.refresh_old(bot)
    assert telegram.calls == []
    monkeypatch.setattr(settings, "public_url", "https://klyaksa.test/")
    telegram.blocked.add(7)
    await menu.refresh_old(bot)
    assert buttons(telegram) == [(6, "Giveaways", "https://klyaksa.test/app/")]
    async with session_maker() as session:
        assert [(await crud.get_user(session, user)).menu_url for user in (5, 6, 7)] == [None, "https://klyaksa.test/app/", None]
