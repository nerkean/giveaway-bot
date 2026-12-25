"""Команды в чате, вебхук и уведомления об ошибках."""
import asyncio
import datetime as dt
import logging

import aiohttp
from aiogram import methods
from aiogram.types import (
    BotSubscriptionUpdated,
    CallbackQuery,
    Chat,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    Update,
    User,
)
from aiohttp.test_utils import TestClient, TestServer
from conftest import CHANNEL, OWNER, TOKEN, dispatcher

from bot.database import crud
from bot.database.engine import session_maker
from bot.handlers.giveaway_create import CreateGiveaway
from bot.keyboards.callbacks import CreateCb
from bot.services import billing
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
    dp = dispatcher()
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

    # Premium: чужой счёт не оплатить, повтор от Telegram не задваивает покупку
    def checkout(payload):
        return PreCheckoutQuery(id="q", from_user=user(31), currency="XTR", total_amount=50, invoice_payload=payload)

    await dp.feed_update(bot, Update(update_id=20, pre_checkout_query=checkout("post:30")))
    assert telegram.calls[-1].ok is False
    await dp.feed_update(bot, Update(update_id=21, pre_checkout_query=checkout("post:31")))
    assert telegram.calls[-1].ok is True

    def paid(payload, charge, **extra):
        info = SuccessfulPayment(currency="XTR", total_amount=50, invoice_payload=payload,
                                 telegram_payment_charge_id=charge, provider_payment_charge_id="", **extra)
        return message(31, None).model_copy(update={"successful_payment": info})

    for number in (22, 23):
        await dp.feed_update(bot, Update(update_id=number, message=paid("post:31", "c1")))
    expires = int(dt.datetime.now(dt.UTC).timestamp()) + 30 * 86400
    await dp.feed_update(bot, Update(update_id=24, message=paid(
        "sub:31", "c2", subscription_expiration_date=expires, is_recurring=True, is_first_recurring=True)))
    async with session_maker() as session:
        assert len(await billing.list_credits(session, 31)) == 1
        assert (await crud.get_user(session, 31)).has_active_premium
        assert await billing.has_renewing_subscription(session, 31)
    assert len([x for x in telegram.sent(31) if "Мур" in x]) == 2
    # человек сам отключил продление в настройках Telegram
    event = BotSubscriptionUpdated(user=user(31), invoice_payload="sub:31", state="canceled")
    await dp.feed_update(bot, Update(update_id=25, subscription=event))
    async with session_maker() as session:
        assert not await billing.has_renewing_subscription(session, 31)
        assert (await crud.get_user(session, 31)).has_active_premium
    await dp.feed_update(bot, Update(update_id=26, message=message(31, "/paysupport")))
    assert "c1" in telegram.sent(31)[-1] and "@support" in telegram.sent(31)[-1]
    # возврат командой доступен только администратору
    await dp.feed_update(bot, Update(update_id=27, message=message(31, "/refund c2")))
    assert not [c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]
    await dp.feed_update(bot, Update(update_id=28, message=message(900, "/refund c2")))
    async with session_maker() as session:
        assert not (await crud.get_user(session, 31)).has_active_premium
    assert {"pre_checkout_query", "subscription", "message"} <= set(dp.resolve_used_update_types())

    # вебхук принимает обновления только с секретом Telegram
    client = TestClient(TestServer(create_app(bot, dp)), cookie_jar=aiohttp.DummyCookieJar())
    await client.start_server()
    update = Update(update_id=8, message=message(31, "/start")).model_dump(mode="json", exclude_none=True)
    assert (await client.post(WEBHOOK_PATH, json=update)).status == 401
    good = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret()}
    assert (await client.post(WEBHOOK_PATH, json=update, headers=good)).status == 200
    await client.close()


async def test_chat_preview_is_the_same_post(bot, telegram, giveaway):
    """Предпросмотр в чате собирается из черновика и должен слово в слово совпасть с постом в канале."""
    dp = dispatcher()
    async with session_maker() as session:
        channel = (await crud.list_channels(session, OWNER))[0]
    state = dp.fsm.get_context(bot, OWNER, OWNER)
    await state.set_state(CreateGiveaway.waiting_photo)
    await state.update_data(channel_chat_id=CHANNEL, channel_title="Канал", text="Просто приз", winners_count=2, required=[channel.id],
                            end_at=(dt.datetime.now(dt.UTC) + dt.timedelta(days=1)).replace(second=0, microsecond=0).isoformat())
    await dp.feed_update(bot, Update(update_id=1, callback_query=press(OWNER, CreateCb(action="no_photo").pack())))
    preview = next(text for text in telegram.sent(OWNER) if text.startswith("Просто приз"))
    await dp.feed_update(bot, Update(update_id=2, callback_query=press(OWNER, CreateCb(action="publish").pack())))
    assert telegram.sent(CHANNEL)[-1] == preview and "Конкурс" not in preview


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
        [text] = [t for t in telegram.sent(900) if "Something broke" in t]  # повторы не приходят
        assert TOKEN not in text and "RuntimeError" in text and "&lt;b&gt;" in text
        for i in range(MAX_PER_HOUR * 2):
            log.error("error %s" % i)
        await asyncio.sleep(0.05)
        assert len(telegram.sent(900)) == MAX_PER_HOUR
    finally:
        await alerts.aclose()
