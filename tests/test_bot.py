"""Команды в чате, вебхук и уведомления об ошибках."""
import asyncio
import datetime as dt
import logging

import aiohttp
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from aiohttp.test_utils import TestClient, TestServer
from conftest import CHANNEL, OWNER, TOKEN

from bot.database import crud
from bot.database.engine import session_maker
from bot.main import create_dispatcher
from bot.services.alerts import MAX_PER_HOUR, setup_alerts
from bot.services.antifraud import giveaway_code
from bot.web.server import WEBHOOK_PATH, create_app, webhook_secret


def user(user_id):
    return User(id=user_id, is_bot=False, first_name="x", language_code="ru")


def message(user_id, text):
    return Message(message_id=1, date=dt.datetime.now(dt.UTC), chat=Chat(id=user_id, type="private"), from_user=user(user_id), text=text)


def press(user_id, data, chat_id=None):
    chat = Chat(id=chat_id or user_id, type="channel" if chat_id else "private")
    post = Message(message_id=5, date=dt.datetime.now(dt.UTC), chat=chat, text="p")
    return CallbackQuery(id="1", from_user=user(user_id), chat_instance="x", data=data, message=post)


async def test_chat(bot, telegram, giveaway):
    # Роутеры aiogram подключаются к диспетчеру один раз за процесс, поэтому сценарии чата — в одном тесте.
    dp = create_dispatcher()
    await dp.feed_update(bot, Update(update_id=1, message=message(30, "/start")))
    assert "Клякса" in telegram.sent(30)[-1]

    code = giveaway_code(giveaway)
    await dp.feed_update(bot, Update(update_id=2, message=message(30, f"/start j_{code}")))
    button = telegram.calls[-1].reply_markup.inline_keyboard[0][0]
    assert button.web_app.url == f"https://example.test/app/?p=j_{code}"

    # старая кнопка прямо в канале не обходит защиту
    await dp.feed_update(bot, Update(update_id=3, callback_query=press(30, f"j:{giveaway}", CHANNEL)))
    assert telegram.calls[-1].url.endswith(f"j_{code}")
    async with session_maker() as session:
        assert not await crud.is_participant(session, giveaway, 30)

    await dp.feed_update(bot, Update(update_id=4, message=message(30, "/privacy")))
    assert "@support" in telegram.sent(30)[-1]
    delete = telegram.calls[-1].reply_markup.inline_keyboard[-1][0].callback_data
    await dp.feed_update(bot, Update(update_id=5, callback_query=press(30, delete)))
    async with session_maker() as session:
        assert await crud.get_user(session, 30)  # пока только вопрос
    await dp.feed_update(bot, Update(update_id=6, callback_query=press(30, "m:privacy_delete")))
    await dp.feed_update(bot, Update(update_id=7, callback_query=press(OWNER, "m:privacy_delete")))
    async with session_maker() as session:
        assert await crud.get_user(session, 30) is None
        assert await crud.get_user(session, OWNER)  # у организатора идёт розыгрыш

    # вебхук принимает обновления только с секретом Telegram
    client = TestClient(TestServer(create_app(bot, dp)), cookie_jar=aiohttp.DummyCookieJar())
    await client.start_server()
    update = Update(update_id=8, message=message(31, "/start")).model_dump(mode="json", exclude_none=True)
    assert (await client.post(WEBHOOK_PATH, json=update)).status == 401
    good = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret()}
    assert (await client.post(WEBHOOK_PATH, json=update, headers=good)).status == 200
    await client.close()


async def test_alerts(bot, telegram):
    alerts = setup_alerts(bot)
    log = logging.getLogger("test")
    try:
        for _ in range(3):
            try:
                raise RuntimeError(f"https://api.telegram.org/bot{TOKEN}/x <b>")
            except RuntimeError:
                log.exception("Something broke")
        await asyncio.sleep(0.05)
        [text] = telegram.sent(900)  # повторы не приходят
        assert TOKEN not in text and "RuntimeError" in text and "&lt;b&gt;" in text
        for i in range(MAX_PER_HOUR * 2):
            log.error("error %s" % i)
        await asyncio.sleep(0.05)
        assert len(telegram.sent(900)) == MAX_PER_HOUR
    finally:
        await alerts.aclose()
