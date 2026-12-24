"""Тарифы на год: разовая оплата, что она прибавляет, как не заплатить дважды и как вернуть."""
import datetime as dt
from datetime import timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Chat, Message, SuccessfulPayment, Update, User
from conftest import OWNER, dispatcher

from bot.config import settings
from bot.database import crud, flags
from bot.database.engine import session_maker
from bot.database.models import Payment
from bot.services import billing
from bot.utils.time import ensure_utc, utcnow

ADMIN, DAY = 900, timedelta(days=1)


@pytest.fixture
async def on_sale(bot):
    async with session_maker() as session:
        await flags.turn(session, flags.YEAR, on=True)


async def pay(kind, charge, *, user=OWNER, at=None, until=None):
    async with session_maker() as session:
        await billing.record_payment(
            session, user_id=user, kind=kind, stars=billing.price(kind), charge_id=charge, paid_at=at or utcnow(), until=until)


async def month(kind="sub", charge="m1", left=20):
    await pay(kind, charge, until=utcnow() + left * DAY)


async def person(user=OWNER):
    async with session_maker() as session:
        return await crud.get_user(session, user)


async def days(user=OWNER, brand=False):
    someone = await person(user)
    until = someone.brand_until if brand else someone.premium_until
    return round((ensure_utc(until) - utcnow()) / DAY)


async def message(bot, kind, charge="y1", stars=1200):
    """Telegram сообщил об оплате."""
    paid = SuccessfulPayment(currency="XTR", total_amount=stars, invoice_payload=f"{kind}:{OWNER}", telegram_payment_charge_id=charge, provider_payment_charge_id="")
    who = User(id=OWNER, is_bot=False, first_name="u", language_code="ru")
    text = Message(message_id=1, date=dt.datetime.now(dt.UTC), chat=Chat(id=OWNER, type="private"), from_user=who, successful_payment=paid)
    await dispatcher().feed_update(bot, Update(update_id=1, message=text))


def renewals(telegram):
    return [(c.telegram_payment_charge_id, c.is_canceled) for c in telegram.calls if isinstance(c, methods.EditUserStarSubscription)]


# ---------------------------------------------------------------- продажа


async def test_closed_until_the_owner_opens(bot, api, telegram):
    assert (await api("GET", "/api/premium"))[1]["years"] == [] and (await api("POST", "/api/pay/year"))[0] == 409
    assert (await api("GET", "/api/premium", ADMIN))[1]["years"] == ["year", "inkyear"]  # владелец может проверить раньше всех
    assert (await api("POST", "/api/admin/year", json={"on": True}))[0] == 404
    assert (await api("POST", "/api/admin/year", ADMIN, json={}))[0] == 400
    assert (await api("POST", "/api/admin/year", ADMIN, json={"on": True}))[0] == 200
    assert (await api("GET", "/api/admin", ADMIN))[1]["year"] == {"open": True, "prices": [1200, 3600]}
    data = (await api("GET", "/api/premium"))[1]
    assert data["years"] == ["year", "inkyear"] and data["prices"]["year"] == 1200 and data["prices"]["inkyear"] == 3600
    for kind, stars in (("year", 1200), ("inkyear", 3600)):
        assert (await api("POST", f"/api/pay/{kind}"))[0] == 200
        invoice = telegram.calls[-1]
        assert (invoice.prices[0].amount, invoice.subscription_period, invoice.payload) == (stars, None, f"{kind}:{OWNER}")


async def test_not_twice(bot, api, on_sale):
    await pay("year", "y1")
    data = (await api("GET", "/api/premium"))[1]
    assert data["active"] and data["yearly"] and not data["manageable"] and not data["renewing"] and data["years"] == ["inkyear"]
    assert (await api("POST", "/api/pay/year"))[0] == 409 and (await api("POST", "/api/pay/sub"))[0] == 409
    await pay("inkyear", "y2")
    data = (await api("GET", "/api/premium"))[1]
    assert data["brand"]["active"] and data["brand"]["yearly"] and not data["brand"]["manageable"] and data["years"] == []
    # до конца осталось немного: следующий год уже можно взять, и он прибавится
    async with session_maker() as session:
        user = await crud.get_user(session, OWNER)
        user.brand_until = utcnow() + 30 * DAY
        await session.commit()
    assert (await api("GET", "/api/premium"))[1]["years"] == ["inkyear"]
    await pay("inkyear", "y3")
    assert await days(brand=True) == 395


# ---------------------------------------------------------------- год поверх месяца


async def test_year_after_month(bot, api, telegram, on_sale):
    await month(left=20)
    await message(bot, "year")
    assert await days() == 385 and renewals(telegram) == [("m1", True)]
    assert "Золотой год начался" in telegram.sent(OWNER)[-1] and "Мои звёзды" not in telegram.sent(OWNER)[-1]
    data = (await api("GET", "/api/premium"))[1]
    assert data["yearly"] and not data["manageable"]
    await message(bot, "year")  # Telegram повторил сообщение
    assert await days() == 385 and len(telegram.sent(OWNER)) == 1


async def test_renewal_did_not_stop(bot, api, telegram, on_sale):
    """Telegram не дал отключить продление месяца: человек должен об этом узнать и увидеть кнопку."""
    await month()
    telegram.errors[methods.EditUserStarSubscription] = TelegramBadRequest(method=None, message="nope")
    await message(bot, "year")
    assert "Мои звёзды" in telegram.sent(OWNER)[-1]
    data = (await api("GET", "/api/premium"))[1]
    assert data["yearly"] and data["manageable"] and data["renewing"]
    telegram.errors.clear()
    assert (await api("POST", "/api/premium/renewal/off"))[0] == 200
    assert not (await api("GET", "/api/premium"))[1]["manageable"]


async def test_payment_found_by_the_check_first(bot, telegram, on_sale):
    """Оплату записала сверка, а сообщение пришло потом: год не удваивается, продление месяца всё равно отключается."""
    await month()
    await pay("year", "y1")
    await message(bot, "year")
    assert await days() == 385 and renewals(telegram) == [("m1", True)] and not telegram.sent(OWNER)


async def test_ink_year_stops_both(bot, telegram, on_sale):
    await month("sub", "m1", left=10)
    await month("brand", "b1", left=5)
    await message(bot, "inkyear", "y1", 3600)
    assert await days(brand=True) == 370 and sorted(renewals(telegram)) == [("b1", True), ("m1", True)]


async def test_golden_year_waits_for_own_ink(bot, on_sale):
    """Поверх золотого года купили «Свои чернила»: дни года не сгорают."""
    await pay("year", "y1")
    await month("brand", "b1", left=30)
    assert await days() == 395
    await month("brand", "b2", left=60)  # продлились
    assert await days() == 425
    await pay("inkyear", "y2")
    assert await days() == 790 and await days(brand=True) == 425


async def test_given_by_hand_stays(bot, on_sale):
    async with session_maker() as session:
        await crud.upsert_user(session, OWNER, "u", "u")
        user = await crud.get_user(session, OWNER)
        user.is_premium, user.premium_until = True, None
        await session.commit()
        assert not billing.can_take_year(user, billing.YEAR)
    await pay("year", "y1")
    assert (await person()).premium_until is None


# ---------------------------------------------------------------- возврат и сверка


async def refund(bot, charge):
    async with session_maker() as session:
        return await billing.refund_by_admin(bot, session, charge)


async def test_refund(bot, telegram, on_sale):
    await month(left=20)
    await pay("year", "y1")
    telegram.calls.clear()
    assert await refund(bot, "y1") == "pay.admin_done" and renewals(telegram) == []
    assert await days() == 20  # оплаченный месяц остался
    await pay("year", "y2")
    await pay("year", "y3")
    assert await days() == 750
    await refund(bot, "y2")
    assert await days() == 385
    await refund(bot, "y3")
    await refund(bot, "m1")
    assert not (await person()).has_active_premium


async def test_month_refund_keeps_the_year(bot, on_sale):
    await month(left=20)
    await pay("year", "y1")
    await refund(bot, "m1")
    assert (await person()).has_active_premium and await days() > 360


async def test_ink_year_refund(bot, on_sale):
    await pay("inkyear", "y1")
    await refund(bot, "y1")
    someone = await person()
    assert not someone.has_brand and not someone.has_active_premium


# ---------------------------------------------------------------- напоминание


async def test_reminder(bot, telegram, on_sale):
    await pay("year", "y1", at=utcnow() - 340 * DAY)
    await billing.remind_years(bot)
    assert telegram.sent(OWNER) == []  # ещё 25 дней
    async with session_maker() as session:
        user, payment = await crud.get_user(session, OWNER), (await billing.list_payments(session, OWNER))[0]
        user.premium_until = payment.until = utcnow() + 10 * DAY
        await session.commit()
    await billing.remind_years(bot)
    await billing.remind_years(bot)
    assert len(telegram.sent(OWNER)) == 1 and "Золотой год заканчивается" in telegram.sent(OWNER)[0]


async def test_no_reminder_when_extended(bot, telegram, on_sale):
    await pay("inkyear", "y1", at=utcnow() - 355 * DAY)
    await pay("inkyear", "y2")
    await billing.remind_years(bot)
    assert telegram.sent(OWNER) == []
    async with session_maker() as session:
        first = next(p for p in await billing.list_payments(session, OWNER) if p.charge_id == "y1")
        assert isinstance(first, Payment) and first.told


def test_price_of_a_year():
    assert billing.price("year") == settings.price_subscription * 8 and billing.price("inkyear") == settings.price_brand * 8
    assert billing.parse_payload("inkyear:7") == ("inkyear", 7, None) and billing.parse_payload("year:7:1.2.3") is None
