"""Подарки Telegram и Premium: оплата, вручение, сбои связи и возвраты."""
import datetime as dt
from datetime import timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import StarTransaction, TransactionPartnerUser, User
from conftest import CHANNEL, OWNER, drain, edit
from test_play import form, path

from bot.database import crud, flags
from bot.database import gifts as db
from bot.database.engine import session_maker
from bot.database.models import GiftStatus, GiveawayStatus
from bot.services import billing, gifts, prizes
from bot.services import scheduler as gw
from bot.utils.time import utcnow

BEAR, YEAR = {"id": "bear"}, {"premium": 12}


@pytest.fixture(autouse=True)
async def opened(bot):
    """Владелец уже проверил подарки и включил их для всех."""
    async with session_maker() as session:
        await flags.turn(session, flags.GIFTS, on=True)


async def pay(gifts_, fee, post=0, charge="g1", user=OWNER):
    async with session_maker() as session:
        await billing.record_payment(
            session, user_id=user, kind=billing.GIFTS, stars=gifts_ + fee + post, charge_id=charge, paid_at=utcnow(),
            parts={"gifts": gifts_, "fee": fee, "post": post})


async def payments():
    async with session_maker() as session:
        return [(p.kind, p.status) for p in await billing.list_payments(session, OWNER)]


async def create(api, gf, winners=1, **extra):
    return await api("POST", "/api/giveaways", json=await form(gf=gf, w=winners, **extra))


async def play(bot, api, gid, people):
    await edit(gid, protection="off")
    for user in range(1, people + 1):
        async with session_maker() as session:
            await crud.add_participant(session, gid, user, f"u{user}")
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        return await crud.list_winners(session, gid)


def sent(telegram):
    return [(c.user_id, getattr(c, "gift_id", None) or c.month_count) for c in telegram.calls
            if isinstance(c, (methods.SendGift, methods.GiftPremiumSubscription))]


def refunds(telegram):
    return [c.telegram_payment_charge_id for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]


async def test_invoice(bot, api, telegram):
    catalog = (await api("GET", "/api/gifts"))[1]
    assert [g["id"] for g in catalog["gifts"]] == ["bear", "cake"] and catalog["fee"] == 10  # редких, которые кончатся, нет
    assert [p["stars"] for p in catalog["premium"]] == [1000, 1500, 2500]
    status, answer, _ = await api("POST", "/api/pay/gifts", json={"gf": [YEAR, BEAR], "w": 3, "post": True})
    assert status == 200 and answer["parts"] == {"gifts": 2530, "fee": 253, "post": 50} and answer["url"]
    [invoice] = [c for c in telegram.calls if isinstance(c, methods.CreateInvoiceLink)]
    assert invoice.prices[0].amount == 2833 and len(invoice.description) <= 255 and len(invoice.payload.encode()) <= 128
    parsed = billing.parse_payload(invoice.payload)
    assert parsed.parts == answer["parts"] and parsed.user_id == OWNER
    waiting = (await api("POST", "/api/pay/gifts", json={"gf": [YEAR, BEAR], "w": 3, "post": True, "check": True}))[1]
    assert not waiting["paid"] and waiting["url"] is None  # ждём оплату, новых счетов не создаём
    assert len([c for c in telegram.calls if isinstance(c, methods.CreateInvoiceLink)]) == 1
    await pay(2530, 253, 50)
    assert (await api("POST", "/api/pay/gifts", json={"gf": [YEAR, BEAR], "w": 3, "post": True}))[1]["paid"]
    for bad in ({"gf": [{"id": "rare"}], "w": 1}, {"gf": [{"premium": 5}], "w": 1}, {"gf": [None], "w": 1}, {"gf": [YEAR], "w": 3}, {"gf": "x", "w": 1}):
        assert (await api("POST", "/api/pay/gifts", json=bad))[0] == 400, bad


@pytest.mark.parametrize("payload", ["gifts:5", "post:5:1.2.3", "gifts:5:1.2", "gifts:x:1.2.3", "gold:5"])
def test_foreign_payloads(payload):
    assert billing.parse_payload(payload) is None


async def test_paid_gift_reaches_the_winner(bot, api, telegram):
    assert (await create(api, [BEAR]))[0] == 402  # сначала деньги
    await pay(15, 2)
    status, created, _ = await create(api, [BEAR])
    gid = created["id"]
    post = telegram.sent(CHANNEL)[-1]
    assert status == 201 and "Подарок Telegram 🧸 за 15 ⭐" in post and "за 3 дня" in post
    assert await payments() == [("gifts", "used")]
    [winner] = await play(bot, api, gid, 4)
    assert sent(telegram) == []  # сам по себе подарок не уходит
    view = (await api("GET", path(gid), winner.user_tg_id))[1]["prize"]
    assert view["claimable"] and view["gift"]["state"] == "wait"
    answer = (await api("POST", path(gid, "/claim"), winner.user_tg_id))[1]["prize"]
    assert answer["gift"]["state"] == "sent" and answer["delivery"] == "yes"
    assert (await api("POST", path(gid, "/claim"), winner.user_tg_id))[0] == 200
    assert sent(telegram) == [(winner.user_tg_id, "bear")]  # два нажатия — один подарок
    assert (await api("POST", f"/api/giveaways/{gid}/reroll", json={"user_id": winner.user_tg_id}))[0] == 409
    await edit(gid, closed_at=utcnow() - timedelta(days=31))
    await gifts.settle(bot)
    assert len(sent(telegram)) == 1 and refunds(telegram) == []


async def test_bundle_with_golden_post(bot, api):
    await pay(15, 2, 50)
    status, created, _ = await create(api, [BEAR], pm=True, go={"bt": "Хочу!"})
    assert status == 201 and created["premium"]
    async with session_maker() as session:
        item = await crud.get_giveaway(session, created["id"])
    assert item.button_text == "Хочу!" and item.payment_id is None and item.gift_payment_id


async def test_failed_publication_keeps_the_money(bot, api, telegram):
    await pay(15, 2)
    telegram.errors[methods.SendMessage] = TelegramBadRequest(method=None, message="no rights")
    status, answer, _ = await create(api, [BEAR])
    assert status == 502 and "осталась у тебя" in answer["error"] and await payments() == [("gifts", "paid")]
    telegram.errors.clear()
    async with session_maker() as session:
        [payment] = await billing.list_payments(session, OWNER)
    assert (await api("POST", f"/api/premium/refund/{payment.id}"))[0] == 200 and refunds(telegram) == ["g1"]


async def test_cancel_returns_everything(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    assert (await api("POST", f"/api/giveaways/{gid}/cancel"))[0] == 200
    assert refunds(telegram) == ["g1"] and await payments() == [("gifts", "refunded")]
    await pay(15, 2, charge="g2")
    later = (utcnow() + timedelta(days=1)).isoformat()
    await pay(15, 2, 50, charge="g3")
    planned = (await create(api, [BEAR], pm=True, pa=later))[1]["id"]
    assert (await api("POST", f"/api/giveaways/{planned}/cancel"))[0] == 200 and refunds(telegram)[-1] == "g3"


async def test_nobody_won(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    await play(bot, api, gid, 0)
    assert refunds(telegram) == ["g1"] and "вернулись к тебе" in telegram.sent(OWNER)[-1]


async def test_spare_gifts_go_to_the_organizer(bot, api, telegram):
    await pay(15 * 3, 5)
    gid = (await create(api, [BEAR], winners=3))[1]["id"]
    winners = await play(bot, api, gid, 2)
    assert sent(telegram) == [(OWNER, "bear")] and "без хозяина: 1" in telegram.sent(OWNER)[-1]
    await api("POST", path(gid, "/claim"), winners[0].user_tg_id)
    async with session_maker() as session:
        assert await gifts.owed_stars(session) == 15 and await gifts.owed_stars(session, OWNER) == 15
    assert (await api("DELETE", "/api/me"))[0] == 409  # пока подарок не вручён, данные не стираем
    await edit(gid, closed_at=utcnow() - timedelta(days=31))
    await gifts.settle(bot)
    await gifts.settle(bot)
    assert sorted(sent(telegram)) == sorted([(OWNER, "bear"), (winners[0].user_tg_id, "bear"), (OWNER, "bear")]) and refunds(telegram) == []


async def test_nobody_claimed_for_a_month(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    await play(bot, api, gid, 3)
    await edit(gid, closed_at=utcnow() - timedelta(days=31))
    telegram.errors[methods.RefundStarPayment] = TelegramNetworkError(method=None, message="offline")
    await gifts.settle(bot)
    assert await payments() == [("gifts", "used")]
    telegram.errors.clear()
    await gifts.settle(bot)  # Telegram ответил со второго раза
    assert await payments() == [("gifts", "refunded")] and refunds(telegram) == ["g1"]
    async with session_maker() as session:
        [winner] = await crud.list_winners(session, gid)
        await crud.lift_deadline(session, gid, [winner.user_tg_id])
    await api("POST", path(gid, "/claim"), winner.user_tg_id)
    assert sent(telegram) == []  # звёзды уже вернулись организатору: за счёт бота не дарим


async def test_unclaimed_gift_moves_on(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    [first] = await play(bot, api, gid, 5)
    async with session_maker() as session:
        (await crud.get_participant(session, gid, first.user_tg_id)).claim_until = utcnow() - timedelta(minutes=1)
        await session.commit()
    await prizes.expire_claims(bot)
    await drain()
    async with session_maker() as session:
        [second] = await crud.list_winners(session, gid)
    assert second.user_tg_id != first.user_tg_id
    await api("POST", path(gid, "/claim"), second.user_tg_id)
    assert sent(telegram) == [(second.user_tg_id, "bear")]


async def test_winner_forbids_gifts(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    [winner] = await play(bot, api, gid, 1)
    telegram.errors[methods.SendGift] = TelegramBadRequest(method=None, message="Bad Request: USER_DISALLOWED_STARGIFTS")
    answer = (await api("POST", path(gid, "/claim"), winner.user_tg_id))[1]["prize"]
    assert answer["claimed"] and answer["gift"]["state"] == "refused" and answer["delivery"] is None
    telegram.errors.clear()
    assert (await api("POST", path(gid, "/claim"), winner.user_tg_id))[1]["prize"]["gift"]["state"] == "sent"


async def test_empty_balance_is_retried(bot, api, telegram, caplog):
    await pay(2500, 250)
    gid = (await create(api, [YEAR]))[1]["id"]
    [winner] = await play(bot, api, gid, 1)
    telegram.errors[methods.GiftPremiumSubscription] = TelegramBadRequest(method=None, message="Bad Request: BALANCE_TOO_LOW")
    assert (await api("POST", path(gid, "/claim"), winner.user_tg_id))[1]["prize"]["gift"]["state"] == "soon"
    assert "not enough stars" in caplog.text
    telegram.errors.clear()
    await gifts.settle(bot)
    assert sent(telegram) == []  # рано
    async with session_maker() as session:
        (await db.by_place(session, gid))[1].at = utcnow() - timedelta(minutes=20)
        await session.commit()
    await gifts.settle(bot)
    assert sent(telegram) == [(winner.user_tg_id, 12)]


def purchase_of(user, stars, at):
    who = TransactionPartnerUser(user=User(id=user, is_bot=False, first_name="u"), transaction_type="gift_purchase")
    return StarTransaction(id=f"t{user}", amount=stars, date=at, receiver=who)


@pytest.mark.parametrize("really_sent", [True, False])
async def test_unknown_result_is_never_guessed(bot, api, telegram, really_sent):
    """Связь оборвалась на отправке: второй раз отправляем, только если в операциях бота подарка нет."""
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    [winner] = await play(bot, api, gid, 1)
    telegram.errors[methods.SendGift] = TelegramNetworkError(method=None, message="timeout")
    assert (await api("POST", path(gid, "/claim"), winner.user_tg_id))[1]["prize"]["gift"]["state"] == "soon"
    telegram.errors.clear()
    await api("POST", path(gid, "/claim"), winner.user_tg_id)
    await gifts.settle(bot)
    assert sent(telegram) == []
    if really_sent:
        telegram.transactions = [purchase_of(winner.user_tg_id, 15, dt.datetime.now(dt.UTC))]
    async with session_maker() as session:
        send = (await db.by_place(session, gid))[1]
        assert send.status == GiftStatus.SENDING
        if not really_sent:
            send.at = utcnow() - timedelta(minutes=30)
            await session.commit()
    await billing.sync_transactions(bot)
    await gifts.settle(bot)
    async with session_maker() as session:
        assert (await db.by_place(session, gid))[1].status == GiftStatus.SENT
        assert (await crud.get_participant(session, gid, winner.user_tg_id)).delivery == "yes"
    assert len(sent(telegram)) == (0 if really_sent else 1)


async def test_admin_refund(bot, api, telegram):
    await pay(15, 2)
    gid = (await create(api, [BEAR]))[1]["id"]
    async with session_maker() as session:
        assert await billing.refund_by_admin(bot, session, "g1") == "pay.admin_done"
    [winner] = await play(bot, api, gid, 1)
    await api("POST", path(gid, "/claim"), winner.user_tg_id)
    assert sent(telegram) == []
    await pay(15, 2, charge="g2")
    second = (await create(api, [BEAR]))[1]["id"]
    [winner] = await play(bot, api, second, 1)
    await api("POST", path(second, "/claim"), winner.user_tg_id)
    async with session_maker() as session:
        assert await billing.refund_by_admin(bot, session, "g2") == "pay.admin_gifts"


async def test_bad_combinations(bot, api):
    await pay(15, 2)
    later = (utcnow() + timedelta(days=1)).isoformat()
    async with session_maker() as session:
        await billing.record_payment(session, user_id=OWNER, kind=billing.SUB, stars=150, charge_id="s", paid_at=utcnow(), until=utcnow() + timedelta(days=30))
    assert (await create(api, [BEAR], pa=later, rp="week"))[0] == 400
    assert (await create(api, [{"premium": 12}], winners=3))[0] == 400  # дороже предела
    assert (await create(api, [None, BEAR], winners=2))[0] == 400  # у первого места приза нет
    status, created, _ = await create(api, [None, BEAR], winners=2, pz=["Худи"])
    assert status == 201
    async with session_maker() as session:
        item = await crud.get_giveaway(session, created["id"])
        assert item.prizes == ["Худи", "Подарок Telegram 🧸 за 15 ⭐"] and item.status == GiveawayStatus.ACTIVE and gifts.gift_for(item, 1) is None


async def test_owner_tries_gifts_first(bot, api):
    """Пока владелец не включил подарки для всех, их видит и может разыграть только он сам."""
    admin = 900
    assert (await api("POST", "/api/admin/gifts", json={"on": False}))[0] == 404  # чужим панель недоступна
    assert (await api("POST", "/api/admin/gifts", admin, json={"on": False}))[0] == 200
    assert not (await api("GET", "/api/me"))[1]["gifts"] and (await api("GET", "/api/me", admin))[1]["gifts"]
    closed, opened_ = (await api("GET", "/api/gifts"))[1], (await api("GET", "/api/gifts", admin))[1]
    assert not closed["on"] and closed["gifts"] == closed["premium"] == [] and len(opened_["gifts"]) == 2
    order = {"gf": [BEAR], "w": 1}
    assert (await api("POST", "/api/pay/gifts", json=order))[0] == 400 and (await api("POST", "/api/pay/gifts", admin, json=order))[0] == 200
    assert (await create(api, [BEAR]))[0] == 400
    panel = (await api("GET", "/api/admin", admin))[1]["gifts"]
    assert panel == {"ready": True, "open": False}
    assert (await api("POST", "/api/admin/gifts", admin, json={}))[0] == 400
    await api("POST", "/api/admin/gifts", admin, json={"on": True})
    assert (await api("GET", "/api/me"))[1]["gifts"] and (await api("POST", "/api/pay/gifts", json=order))[0] == 200
