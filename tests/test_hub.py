"""Чат без приложения: покупка и продление, настройки, где участвую, афиша, помощь и ответ на непонятное."""
import datetime as dt
import re

import pytest
from aiogram import methods
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from conftest import CHANNEL, OWNER, dispatcher, drain, edit, make_giveaway
from sqlalchemy import select

from bot.database import crud, flags
from bot.database.engine import session_maker
from bot.database.models import Giveaway, Payment
from bot.handlers.giveaway_create import CreateGiveaway
from bot.i18n import TEXTS, t
from bot.main import COMMANDS
from bot.services import billing
from bot.services import scheduler as gw
from bot.utils.time import ZONES, utcnow

MAN, DAY = 50, dt.timedelta(days=1)


def person(user):
    return User(id=user, is_bot=False, first_name="u", language_code="ru")


@pytest.fixture
def chat(bot, telegram):
    """say и tap возвращают ответ бота: текст и кнопки {надпись: данные или ссылка}."""
    state = dispatcher().fsm.storage
    state.storage.clear()

    def last(before):
        shown = [c for c in telegram.calls[before:] if getattr(c, "reply_markup", None) and hasattr(c.reply_markup, "inline_keyboard")]
        call = shown[-1] if shown else None
        text = (getattr(call, "text", None) or getattr(call, "caption", None) or getattr(getattr(call, "media", None), "caption", None) or "") if call else ""
        buttons = {b.text: b.callback_data or b.url or b.web_app.url for row in call.reply_markup.inline_keyboard for b in row} if call else {}
        return text, buttons

    async def say(text, user=MAN):
        before = len(telegram.calls)
        message = Message(message_id=1, date=dt.datetime.now(dt.UTC), chat=Chat(id=user, type="private"), from_user=person(user), text=text)
        await dispatcher().feed_update(bot, Update(update_id=1, message=message))
        return last(before)

    async def tap(data, user=MAN):
        before = len(telegram.calls)
        post = Message(message_id=5, date=dt.datetime.now(dt.UTC), chat=Chat(id=user, type="private"), text="…")
        await dispatcher().feed_update(bot, Update(update_id=2, callback_query=CallbackQuery(
            id="1", from_user=person(user), chat_instance="x", data=data, message=post)))
        return last(before)

    say.tap = tap
    return say


def alerts(telegram):
    return [c.text for c in telegram.calls if isinstance(c, methods.AnswerCallbackQuery) and c.text]


async def pay(kind, user=MAN, stars=50, charge="c1", days=None):
    async with session_maker() as session:
        await billing.record_payment(session, user_id=user, kind=kind, stars=stars, charge_id=charge, paid_at=utcnow(),
                                     until=utcnow() + days * DAY if days else None)


async def test_every_button_of_the_menu_answers(chat, telegram):
    text, buttons = await chat("/start")
    assert "/help" in text and "✨ Золотые чернила" in buttons and "📊 Панель владельца" not in buttons
    for name, data in buttons.items():
        if not data.startswith("http"):
            await chat.tap(data)
            assert t("ru", "start.stale_button") not in alerts(telegram), name
    assert "📊 Панель владельца" in (await chat("/start", 900))[1]


async def test_commands_are_real(chat, telegram):
    """Всё, что в списке команд и в помощи, работает и описано на двух языках."""
    listed = set(re.findall(r"(?<!<)/(\w+)", t("ru", "help.text"))) | set(re.findall(r"(?<!<)/(\w+)", t("en", "help.text")))
    assert listed | {"start", "help"} == set(COMMANDS)
    for name in COMMANDS:
        assert set(TEXTS[f"cmd.{name}"]) == {"ru", "en"}
        before = len(telegram.sent(MAN))
        await chat(f"/{name}")
        answer = telegram.sent(MAN)[before:]
        assert answer and "Мяу? Я понимаю" not in answer[-1], name


async def test_silence_is_over(chat):
    text, buttons = await chat("привет, как дела?")
    assert "/help" in text and buttons


async def test_buying_in_the_chat(chat, telegram):
    text, buttons = await chat("/gold")
    assert "бесплатный всегда" in text and "Один пост · 50 ⭐" in buttons and "Весь год · 1200 ⭐" not in buttons
    text, buttons = await chat.tap(buttons["Весь месяц · 150 ⭐"])
    invoice = [c for c in telegram.calls if isinstance(c, methods.CreateInvoiceLink)][-1]
    assert invoice.payload == f"sub:{MAN}" and invoice.subscription_period and "продлевается само" in text and "Оплатить 150 ⭐" in buttons
    # год закрыт для всех, пока владелец его не включил, и подделанной кнопкой его не купить
    await chat.tap("au:buy:year:0")
    await chat.tap("au:buy:gifts:0")
    assert len([c for c in telegram.calls if isinstance(c, methods.CreateInvoiceLink)]) == 1 and t("ru", "pay.year_off") in alerts(telegram)
    async with session_maker() as session:
        await flags.turn(session, flags.YEAR, on=True)
    assert "Весь год · 1200 ⭐" in (await chat("/gold"))[1]


async def test_renewal_in_the_chat(chat, telegram):
    await pay("sub", stars=150, days=30)
    text, buttons = await chat("/gold")
    assert "Льются до" in text and "Продлеваются сами" in text and "Весь месяц · 150 ⭐" not in buttons
    text, buttons = await chat.tap(buttons["Отключить продление"])
    assert "Продление отключено" in text and "Включить продление" in buttons
    text, buttons = await chat.tap(buttons["Включить продление"])
    assert "Продлеваются сами" in text
    changes = [c.is_canceled for c in telegram.calls if isinstance(c, methods.EditUserStarSubscription)]
    assert changes == [True, False]


async def test_refund_in_the_chat(chat, telegram):
    await pay("post")
    text, buttons = await chat("/gold")
    assert "в запасе: <b>1</b>" in text
    text, buttons = await chat.tap(buttons["Вернуть звёзды за пост"])
    assert not [c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]  # сначала вопрос
    yes = buttons["✅ Да"]
    await chat.tap(yes, user=51)  # чужой возврат не получить
    assert not [c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]
    text, buttons = await chat.tap(yes)
    assert len([c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]) == 1 and "в запасе" not in text


async def test_settings(chat, telegram):
    text, buttons = await chat("/settings")
    assert "✅ Русский" in buttons and "МСК" in text
    _, zones = await chat.tap(buttons["🕐 Часовой пояс: Москва"])
    assert len(zones) == len(ZONES) + 1 and all(len(data.encode()) <= 64 for data in zones.values())
    text, buttons = await chat.tap(zones["Варшава"])
    assert "Варшава" in text
    text, buttons = await chat.tap(buttons["🔕 Письма по пятницам: выключены"])
    assert "🔔 Письма по пятницам: включены" in buttons
    text, buttons = await chat.tap(buttons["English"])
    assert "Settings" in text and "✅ English" in buttons and "🕐 Time zone: Warsaw" in buttons
    async with session_maker() as session:
        user = await crud.get_user(session, MAN)
        assert (user.lang, user.tz, user.digest) == ("en", "Europe/Warsaw", True)
    assert "Meow" in (await chat("/start"))[0]
    await chat.tap("st:tz:Mars")
    await chat.tap("st:lang:xx")
    async with session_maker() as session:
        user = await crud.get_user(session, MAN)
        assert (user.lang, user.tz) == ("en", "Europe/Warsaw")


async def test_joined_and_directory(bot, chat, telegram):
    assert "нигде не участвуешь" in (await chat("/joined"))[0]
    gid = await make_giveaway(bot, people=3, text="Худи <b>даром</b>")
    text, _ = await chat("/joined", 1)
    assert "🟢" in text and "Худи даром" in text and "j_" in text
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        winner = (await crud.list_winners(session, gid))[0].user_tg_id
    loser = next(user for user in (1, 2, 3) if user != winner)
    assert "Приз твой" in (await chat("/joined", winner))[0] and "без приза" in (await chat("/joined", loser))[0]
    # пока идёт эфир, чат не выдаёт победителя раньше времени
    await edit(gid, stage="drawing")
    assert "Приз твой" not in (await chat("/joined", winner))[0]

    assert "пока нет" in (await chat("/afisha"))[0]
    other = await make_giveaway(bot, people=1, text="Книга")
    await edit(other, listed="approved")
    assert "Книга" in (await chat("/afisha"))[0] and "Книга" not in (await chat("/afisha", OWNER))[0]


async def test_commands_do_not_break_creation(bot, chat, telegram, giveaway):
    """Посреди создания можно заглянуть в настройки, а команда не станет текстом розыгрыша."""
    state = dispatcher().fsm.get_context(bot, OWNER, OWNER)
    await state.set_state(CreateGiveaway.entering_text)
    for command in ("/settings", "/my", "/gold", "/oops"):
        await chat(command, OWNER)
        assert await state.get_state() == CreateGiveaway.entering_text.state and "text" not in await state.get_data(), command


async def draft(bot, winners=1):
    async with session_maker() as session:
        channel = (await crud.list_channels(session, OWNER))[0]
    state = dispatcher().fsm.get_context(bot, OWNER, OWNER)
    await state.set_state(CreateGiveaway.waiting_photo)
    await state.update_data(channel_chat_id=CHANNEL, channel_title="Канал", text="Просто приз", winners_count=winners, required=[channel.id],
                            end_at=(utcnow() + DAY).isoformat())


async def test_golden_post_from_the_chat(bot, chat, telegram, giveaway):
    await draft(bot)
    _, buttons = await chat.tap("gc:no_photo:0", OWNER)
    assert "🚀 Опубликовать" in buttons and not any("золотым" in name for name in buttons) and any("викторина" in name for name in buttons)
    await pay("post", OWNER)
    await draft(bot)
    _, buttons = await chat.tap("gc:no_photo:0", OWNER)
    await chat.tap(buttons["✨ Опубликовать золотым постом"], OWNER)
    assert "Розыгрыш создан через" not in telegram.sent(CHANNEL)[-1]
    async with session_maker() as session:
        item = await session.scalar(select(Giveaway).order_by(Giveaway.id.desc()).limit(1))
        payment = await session.scalar(select(Payment).where(Payment.charge_id == "c1"))
        assert item.is_premium and (payment.status, payment.giveaway_id) == ("used", item.id)
    # второй раз тот же пост не потратить: розыгрыш не выходит
    posts = len(telegram.sent(CHANNEL))
    await draft(bot)
    await chat.tap("gc:no_photo:0", OWNER)
    await chat.tap("gc:publish:1", OWNER)
    assert len(telegram.sent(CHANNEL)) == posts


async def test_plain_post_keeps_the_golden_one(bot, chat, telegram, giveaway):
    await pay("post", OWNER)
    await draft(bot)
    await chat.tap("gc:no_photo:0", OWNER)
    await chat.tap("gc:publish:0", OWNER)
    assert "Розыгрыш создан через" in telegram.sent(CHANNEL)[-1]
    async with session_maker() as session:
        assert len(await billing.list_credits(session, OWNER)) == 1
