"""Деньги: ничего не теряется, не списывается дважды и не достаётся даром. И анализ розыгрыша."""
import asyncio
from datetime import timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import StarTransaction, TransactionPartnerUser, User
from conftest import CHANNEL, OWNER, make_giveaway

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Payment, PayStatus
from bot.services import billing, insight
from bot.services import scheduler as gw
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow


async def pay(kind="post", charge="c1", user=OWNER, days=30):
    async with session_maker() as session:
        return await billing.record_payment(
            session, user_id=user, kind=kind, stars=50, charge_id=charge, paid_at=utcnow(),
            until=utcnow() + timedelta(days=days) if kind == "sub" else None)


async def status(charge="c1"):
    async with session_maker() as session:
        return next(p for p in await billing.list_payments(session, OWNER) if p.charge_id == charge)


@pytest.fixture
async def form(bot):
    """Форма с четырьмя каналами: без Premium столько нельзя."""
    async with session_maker() as session:
        await crud.upsert_user(session, OWNER, "owner", "O")
        ids = [(await crud.upsert_channel(session, OWNER, CHANNEL - i, f"Канал {i}", None))[0].id for i in range(4)]
    end = (utcnow() + timedelta(hours=3)).isoformat()
    return {"v": 1, "ch": ids[0], "t": "Приз", "r": ids, "w": 1, "e": end}


async def test_premium_post(api, telegram, form):
    assert (await api("POST", "/api/giveaways", json=form))[0] == 400  # обычный пост: не больше двух каналов
    assert (await api("POST", "/api/giveaways", json={**form, "pm": True}))[0] == 402  # не оплачено
    assert not telegram.sent(CHANNEL)
    await pay()
    code, created, _ = await api("POST", "/api/giveaways", json={**form, "pm": True})
    assert code == 201 and created["premium"] and "klyaksaa_app" not in telegram.sent(CHANNEL)[-1]
    payment = await status()
    assert payment.status == PayStatus.USED and payment.giveaway_id == created["id"]
    assert (await api("POST", "/api/giveaways", json={**form, "pm": True}))[0] == 402  # второй раз не сработает


async def test_one_credit_two_clicks(api, form):
    await pay()
    replies = await asyncio.gather(*(api("POST", "/api/giveaways", json={**form, "pm": True}) for _ in range(3)))
    assert sorted(r[0] for r in replies) == [201, 402, 402]


async def test_credit_survives_failed_publication(api, telegram, form):
    await pay()
    telegram.errors[methods.SendMessage] = TelegramBadRequest(method=None, message="not enough rights")
    code, reply, _ = await api("POST", "/api/giveaways", json={**form, "pm": True})
    assert code == 502 and "Звёзды не пропали" in reply["error"]
    assert (await status()).status == PayStatus.PAID


async def test_refund_unused(api, telegram):
    await pay()
    pid = (await status()).id
    assert (await api("POST", f"/api/premium/refund/{pid}", 200))[0] == 409  # чужое не вернуть
    codes = await asyncio.gather(*(api("POST", f"/api/premium/refund/{pid}") for _ in range(3)))
    assert sorted(c[0] for c in codes) == [200, 409, 409]
    assert len([c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]) == 1
    assert (await status()).status == PayStatus.REFUNDED


async def test_refund_refused_and_unknown(bot, api, telegram):
    await pay()
    pid = (await status()).id
    telegram.errors[methods.RefundStarPayment] = TelegramBadRequest(method=None, message="CHARGE_ID_INVALID")
    assert (await api("POST", f"/api/premium/refund/{pid}"))[0] == 409
    assert (await status()).status == PayStatus.PAID
    # ответ потерялся, но звёзды вернулись: сверка это увидит и не отдаст премиум-пост даром
    telegram.errors[methods.RefundStarPayment] = TelegramNetworkError(method=None, message="timeout")
    assert (await api("POST", f"/api/premium/refund/{pid}"))[0] == 409
    assert (await status()).status == PayStatus.HELD
    telegram.transactions = [transaction("c1", refund=True)]
    await billing.sync_transactions(bot)
    assert (await status()).status == PayStatus.REFUNDED


def transaction(charge, payload="post:100", refund=False):
    partner = TransactionPartnerUser(
        user=User(id=OWNER, is_bot=False, first_name="O"), invoice_payload=payload, transaction_type="invoice_payment")
    side = {"receiver": partner} if refund else {"source": partner}
    return StarTransaction(id=charge, amount=50, date=utcnow(), **side)


async def test_missed_payments_are_found(bot, telegram):
    await pay(charge="c0")
    telegram.transactions = [transaction("c0"), *[transaction(f"t{i}", "post:200") for i in range(150)],
                             transaction("s1", "sub:100"), transaction("alien", "hello")]
    await billing.sync_transactions(bot)
    await billing.sync_transactions(bot)
    async with session_maker() as session:
        assert len(await billing.list_credits(session, OWNER)) == 1
        assert len(await billing.list_credits(session, 200)) == 150
        assert (await crud.get_user(session, OWNER)).has_active_premium


async def test_stuck_credit_is_released(bot):
    await pay("post", "free")
    await pay("post", "spent")
    old = utcnow() - billing.HOLD_FOR - timedelta(minutes=1)
    gid = await make_giveaway(bot, people=0)
    async with session_maker() as session:
        for payment in await billing.list_credits(session, OWNER):
            (await session.get(Payment, payment.id)).status = PayStatus.HELD
            (await session.get(Payment, payment.id)).held_at = old
        await session.commit()
        await crud.update_giveaway(session, gid, payment_id=(await status("spent")).id)
    await billing.sync_transactions(bot)
    assert (await status("free")).status == PayStatus.PAID
    assert (await status("spent")).status == PayStatus.USED


async def test_subscription(api, telegram, form):
    code, reply, _ = await api("POST", "/api/pay/sub")
    assert code == 200 and reply["url"]
    invoice = telegram.calls[-1]
    assert (invoice.currency, invoice.prices[0].amount, invoice.subscription_period) == ("XTR", settings.price_subscription, 2592000)
    await pay("sub", "s1")
    assert (await api("POST", "/api/pay/sub"))[0] == 409  # второй раз не продаём
    assert (await api("POST", "/api/giveaways", json=form))[1]["premium"] is True
    assert (await api("POST", "/api/premium/renewal/off"))[0] == 200
    _, state, _ = await api("GET", "/api/premium")
    assert state["active"] and not state["renewing"] and state["manageable"]


async def test_deleting_data_stops_the_subscription(api, telegram):
    await pay("sub", "s1")
    telegram.errors[methods.EditUserStarSubscription] = TelegramBadRequest(method=None, message="nope")
    assert (await api("DELETE", "/api/me"))[0] == 409  # иначе звёзды списывались бы дальше
    telegram.errors.clear()
    assert (await api("DELETE", "/api/me"))[0] == 200
    assert [c.is_canceled for c in telegram.calls if isinstance(c, methods.EditUserStarSubscription)] == [True]


async def test_refunded_month_keeps_the_other_one():
    await pay("sub", "s1", days=10)
    await pay("sub", "s2", days=40)
    async with session_maker() as session:
        await billing.mark_refunded(session, "s2")
        left = (await crud.get_user(session, OWNER)).premium_until - utcnow()
        assert timedelta(days=9) < left <= timedelta(days=10)
        await billing.mark_refunded(session, "s1")
        assert not (await crud.get_user(session, OWNER)).has_active_premium


async def test_insight(bot, api, telegram):
    gid = await make_giveaway(bot, people=0, protection="off")
    path = f"/api/join/{giveaway_code(gid)}"
    telegram.subscribers -= {1, 2, 3, 4}
    for person in range(1, 7):
        await api("GET", path, person)
    telegram.subscribers |= {1, 2, 3}  # трое подписались ради участия, четвёртый ушёл
    for person in (1, 2, 3, 5, 6):
        await api("GET", path, person)
        assert (await api("POST", path, person, json={}))[0] == 200
    assert (await api("GET", f"/api/giveaways/{gid}/insight"))[0] == 402
    assert (await api("POST", f"/api/giveaways/{gid}/upgrade"))[0] == 402
    await pay()
    assert (await api("POST", f"/api/giveaways/{gid}/upgrade"))[0] == 200
    _, data, _ = await api("GET", f"/api/giveaways/{gid}/insight?tz=0")
    assert (data["opened"], data["ready"], data["joined"], data["channels"][0]["gained"]) == (6, 5, 5, 3)
    assert sum(map(sum, data["heat"])) == data["first_day"] == 5
    assert data["audience"]["langs"] == {"ru": 5} and data["audience"]["named"] == 5
    assert (await api("GET", f"/api/giveaways/{gid}/insight", 200))[0] == 404

    await gw.finish_now(bot, gid)
    await gw.close_background()
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, stage=None)
    await insight.update_insights(bot)
    assert (await api("GET", f"/api/giveaways/{gid}/insight"))[1]["channels"][0]["stages"] == {}  # рано
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, closed_at=utcnow() - timedelta(days=8))
    telegram.subscribers -= {2}
    await insight.update_insights(bot)
    _, data, _ = await api("GET", f"/api/giveaways/{gid}/insight")
    assert data["channels"][0]["stages"] == {"7": [3, 2]}  # замер на следующий день уже не наверстать
    assert "67%" in telegram.sent(OWNER)[-1] and "+3" in telegram.sent(OWNER)[-1]  # отчёт пришёл сам
    before = len(telegram.sent(OWNER))
    await insight.update_insights(bot)
    assert len(telegram.sent(OWNER)) == before

    # через месяц личные записи стёрты, числа остались
    async with session_maker() as session:
        await crud.update_giveaway(session, gid, closed_at=utcnow() - timedelta(days=32))
    await insight.update_insights(bot)
    async with session_maker() as session:
        assert await crud.visits_with_joins(session, gid) == []
    _, later, _ = await api("GET", f"/api/giveaways/{gid}/insight")
    assert later["opened"] == 6 and later["audience"] == data["audience"]
    assert later["channels"][0]["gained"] == 3 and later["channels"][0]["stages"] == {"7": [3, 2], "30": [3, 2]}
