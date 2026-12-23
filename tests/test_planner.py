"""Выход по расписанию и серии."""
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import methods
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
)
from conftest import CHANNEL, OWNER, edit

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import GiveawayStatus, PayStatus
from bot.services import billing, planner
from bot.services import scheduler as gw
from bot.utils.time import utcnow


async def subscribe(days=30):
    async with session_maker() as session:
        await billing.record_payment(session, user_id=OWNER, kind="sub", stars=150, charge_id="sub", paid_at=utcnow(),
                                     until=utcnow() + timedelta(days=days))


async def buy_post():
    async with session_maker() as session:
        number = len(await billing.list_payments(session, OWNER))
        await billing.record_payment(session, user_id=OWNER, kind="post", stars=50, charge_id=f"post{number}", paid_at=utcnow())


async def credits():
    async with session_maker() as session:
        return len(await billing.list_credits(session, OWNER))


@pytest.fixture
def plan(api):
    async def create(hours=5, length=24, **extra):
        async with session_maker() as session:
            await crud.upsert_user(session, OWNER, "owner", "O")
            channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
        start = utcnow() + timedelta(hours=hours)
        form = {"v": 1, "ch": channel.id, "t": "Приз по расписанию", "r": [channel.id], "w": 1, "pa": start.isoformat(),
                "e": (start + timedelta(hours=length)).isoformat(), **extra}
        return await api("POST", "/api/giveaways", json=form)

    return create


async def load(gid):
    async with session_maker() as session:
        return await crud.get_giveaway(session, gid)


async def owned():
    async with session_maker() as session:
        return await crud.list_owner_giveaways(session, OWNER, limit=50)


def posts(telegram):
    return [c for c in telegram.calls if isinstance(c, (methods.SendMessage, methods.SendPhoto)) and c.chat_id == CHANNEL]


async def its_time(gid, minutes=1):
    """Наступило время публикации, и прошло ещё minutes минут."""
    item = await load(gid)
    shift = item.publish_at - utcnow() + timedelta(minutes=minutes)
    await edit(gid, publish_at=item.publish_at - shift, end_at=item.end_at - shift)


async def test_only_golden(plan, api, telegram):
    status, reply, _ = await plan()
    assert status == 400 and "золотых" in reply["error"]
    await buy_post()
    status, created, _ = await plan(pm=True)
    assert status == 201 and created["status"] == "scheduled" and created["publish_at"]
    assert not posts(telegram) and "Приз по расписанию" in telegram.sent(OWNER)[-1]  # пост пока видит только организатор
    assert await credits() == 0
    # повтор — только с подпиской
    await buy_post()
    assert "Золотой месяц" in (await plan(pm=True, rp="week"))[1]["error"] and await credits() == 1


async def test_goes_out_on_time(bot, plan, telegram):
    await subscribe()
    _, created, _ = await plan(pz=["Худи"], cl=24)
    gid = created["id"]
    await planner.publish_due(bot)
    assert not posts(telegram)
    await its_time(gid)
    assert await planner.launch(bot, gid) and not await planner.launch(bot, gid)
    [post] = posts(telegram)
    item = await load(gid)
    assert "Приз — Худи" in post.text or "🥇 Худи" in post.text
    assert item.status == GiveawayStatus.ACTIVE and item.message_id and utcnow() - item.created_at < timedelta(seconds=5)
    assert "вышел по расписанию" in telegram.sent(OWNER)[-1]
    result = await gw.finish_now(bot, gid)
    assert result.winners == []


async def test_photo_waits_at_telegram(bot, plan, telegram, api):
    await subscribe()
    async with session_maker() as session:
        await crud.upsert_user(session, OWNER, "owner", "O")
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
    import json

    import aiohttp

    start = utcnow() + timedelta(hours=2)
    form = aiohttp.FormData()
    form.add_field("form", json.dumps({"v": 1, "ch": channel.id, "t": "С фото", "r": [channel.id], "w": 1, "pa": start.isoformat(),
                                       "e": (start + timedelta(hours=3)).isoformat()}))
    form.add_field("photo", b"\xff\xd8jpeg", filename="a.jpg", content_type="image/jpeg")
    status, created, _ = await api("POST", "/api/giveaways", data=form)
    assert status == 201 and (await load(created["id"])).photo_file_id == "FILE"
    await planner.launch(bot, created["id"], now=True)
    [post] = posts(telegram)
    assert isinstance(post, methods.SendPhoto) and post.photo == "FILE"


async def test_cancel_returns_the_golden_post(bot, plan, api, telegram):
    await buy_post()
    _, created, _ = await plan(pm=True)
    assert await credits() == 0
    assert (await api("POST", f"/api/giveaways/{created['id']}/cancel"))[0] == 200
    assert await credits() == 1 and not posts(telegram)
    assert (await api("GET", "/api/giveaways"))[1] == []
    await its_time(created["id"])
    await planner.publish_due(bot)
    assert not posts(telegram)


async def test_owner_cannot_be_written_to(plan, telegram):
    await buy_post()
    telegram.blocked.add(OWNER)
    assert (await plan(pm=True))[0] == 502 and await credits() == 1 and await owned() == []


async def test_channel_refuses(bot, plan, telegram):
    await buy_post()
    _, created, _ = await plan(pm=True)
    await its_time(created["id"])
    telegram.blocked.add(CHANNEL)
    await planner.publish_due(bot)
    assert (await load(created["id"])).status == GiveawayStatus.CANCELLED and await credits() == 1
    assert "не вышел" in telegram.sent(OWNER)[-1]


async def test_telegram_is_down(bot, plan, telegram):
    await subscribe()
    _, created, _ = await plan()
    gid = created["id"]
    await its_time(gid, minutes=2)
    telegram.errors[methods.SendMessage] = TelegramNetworkError(method=None, message="offline")
    end = (await load(gid)).end_at
    await planner.publish_due(bot)
    item = await load(gid)
    assert item.status == GiveawayStatus.SCHEDULED and item.end_at == end  # попробуем ещё
    telegram.errors.clear()
    await planner.publish_due(bot)
    assert len(posts(telegram)) == 1 and (await load(gid)).status == GiveawayStatus.ACTIVE


async def test_telegram_is_down_for_too_long(bot, plan, telegram):
    await subscribe()
    _, created, _ = await plan()
    await its_time(created["id"], minutes=90)
    telegram.errors[methods.SendMessage] = TelegramNetworkError(method=None, message="offline")
    await planner.publish_due(bot)
    assert (await load(created["id"])).status == GiveawayStatus.CANCELLED


async def test_late_start_keeps_the_length(bot, plan):
    """Бот спал и опоздал: если времени на розыгрыш почти не осталось, итоги сдвигаются."""
    await subscribe()
    _, short, _ = await plan(length=2)
    await its_time(short["id"], minutes=100)
    await planner.publish_due(bot)
    assert timedelta(minutes=115) < (await load(short["id"])).end_at - utcnow() < timedelta(minutes=125)
    _, long, _ = await plan(length=48)
    await its_time(long["id"], minutes=100)
    end = (await load(long["id"])).end_at
    await planner.publish_due(bot)
    assert (await load(long["id"])).end_at == end


async def test_series(bot, plan, telegram):
    await subscribe()
    _, created, _ = await plan(length=24, rp="week", pz=["Худи"], go={"bt": "Хочу!", "kw": "мяу", "cs": ["CODE"]}, af=True)
    gid = created["id"]
    assert created["repeat"] == "week"
    first = await load(gid)
    await its_time(gid)
    moved = await load(gid)
    await planner.publish_due(bot)
    following = next(g for g in await owned() if g.id != gid)
    assert following.status == GiveawayStatus.SCHEDULED and following.publish_at == moved.publish_at + timedelta(days=7)
    assert following.end_at == moved.end_at + timedelta(days=7) and following.repeat == "week"
    assert (following.prizes, following.button_text, following.secret_word) == (["Худи"], "Хочу!", "мяу")
    assert following.codes is None and following.is_premium and following.message_id is None and first.codes == ["CODE"]
    assert "Следующий в серии" in telegram.sent(OWNER)[-1] and "Промокоды одноразовые" in telegram.sent(OWNER)[-1]
    # подписка закончилась — серия останавливается
    async with session_maker() as session:
        (await crud.get_user(session, OWNER)).premium_until = utcnow() - timedelta(days=1)
        await session.commit()
    await its_time(following.id)
    await planner.publish_due(bot)
    assert (await load(following.id)).status == GiveawayStatus.CANCELLED and "серия работает только с ней" in telegram.sent(OWNER)[-1]
    assert len([g for g in await owned() if g.status == GiveawayStatus.SCHEDULED]) == 0


async def test_long_sleep_does_not_flood(bot, plan, telegram):
    """Бот молчал три недели: выходит один пост, а не три."""
    await subscribe()
    _, created, _ = await plan(rp="week")
    await its_time(created["id"], minutes=21 * 24 * 60 + 30)
    await edit(created["id"], publish_at=utcnow() - timedelta(minutes=30))
    async with session_maker() as session:
        item = await crud.get_giveaway(session, created["id"])
    await edit(created["id"], end_at=item.publish_at + timedelta(hours=24))
    await planner.publish_due(bot)
    waiting = [g for g in await owned() if g.status == GiveawayStatus.SCHEDULED]
    assert len(posts(telegram)) == 1 and len(waiting) == 1 and waiting[0].publish_at > utcnow() + timedelta(days=6)


async def test_publish_now_and_skip(bot, plan, api, telegram):
    await subscribe()
    _, created, _ = await plan(hours=48, rp="week")
    gid, path = created["id"], f"/api/giveaways/{created['id']}"
    planned = (await load(gid)).publish_at
    assert (await api("POST", f"{path}/skip"))[0] == 200
    assert (await load(gid)).publish_at == planned + timedelta(days=7)
    assert (await api("POST", f"{path}/publish"))[0] == 200 and (await api("POST", f"{path}/publish"))[0] == 409
    assert len(posts(telegram)) == 1
    [following] = [g for g in await owned() if g.status == GiveawayStatus.SCHEDULED]
    assert following.publish_at == planned + timedelta(days=14)
    assert (await api("POST", f"{path}/skip"))[0] == 409


async def test_edit_scheduled(plan, api, telegram):
    await subscribe()
    _, created, _ = await plan()
    path = f"/api/giveaways/{created['id']}"
    later = utcnow() + timedelta(days=3)
    assert (await api("PATCH", path, json={"pa": later.isoformat()}))[0] == 400  # итоги оказались бы раньше
    body = {"t": "Новый текст", "pa": later.isoformat(), "e": (later + timedelta(days=1)).isoformat(), "rp": "day"}
    status, data, _ = await api("PATCH", path, json=body)
    assert status == 200 and data["preview"] == "Новый текст" and data["repeat"] == "day" and not posts(telegram)
    assert (await api("PATCH", path, json={"e": (later + timedelta(days=2)).isoformat()}))[0] == 400  # дольше суток, а повтор каждый день
    assert (await api("PATCH", path, json={"rp": None}))[1]["repeat"] is None
    assert (await api("GET", path, 200))[0] == 404


async def test_channel_disconnected(bot, plan, api, telegram):
    await subscribe()
    _, created, _ = await plan()
    [channel] = (await api("GET", "/api/channels"))[1]
    assert (await api("DELETE", f"/api/channels/{channel['id']}"))[0] == 200
    await its_time(created["id"])
    await planner.publish_due(bot)
    assert not posts(telegram) and "больше не подключён" in telegram.sent(OWNER)[-1]


async def test_restart_in_the_middle(bot, plan, telegram):
    """Бота остановили между «публикую» и «опубликовал»: второй пост не выходит, золотой пост возвращается."""
    await buy_post()
    _, created, _ = await plan(pm=True)
    async with session_maker() as session:
        assert await crud.begin_publish(session, created["id"], utcnow() + timedelta(days=1))
    await planner.drop_unpublished(bot)
    assert (await load(created["id"])).status == GiveawayStatus.ACTIVE  # возможно, над ним ещё работают
    await edit(created["id"], created_at=utcnow() - timedelta(minutes=11))
    await planner.drop_unpublished(bot)
    assert (await load(created["id"])).status == GiveawayStatus.CANCELLED and await credits() == 1 and not posts(telegram)


async def test_held_credit_is_not_released(bot, plan):
    """Бот перезапустился сразу после планирования: сверка не должна вернуть уже потраченный золотой пост."""
    await buy_post()
    _, created, _ = await plan(pm=True)
    async with session_maker() as session:
        [payment] = await billing.list_payments(session, OWNER)
        payment.status, payment.held_at = PayStatus.HELD, utcnow() - timedelta(minutes=20)
        await session.commit()
    await billing.sync_transactions(bot)
    async with session_maker() as session:
        [payment] = await billing.list_payments(session, OWNER)
        assert payment.status == PayStatus.USED and payment.giveaway_id == created["id"]


def test_same_hour_after_clock_change():
    """Каждую неделю в 20:00 по Берлину — и летом, и зимой."""
    before = datetime(2026, 10, 20, 18, 0, tzinfo=UTC)  # 20:00, летнее время
    assert planner.next_moment(before, "week", "Europe/Berlin") == datetime(2026, 10, 27, 19, 0, tzinfo=UTC)
    assert planner.next_moment(datetime(2027, 1, 31, 9, 0, tzinfo=UTC), "month", None) == datetime(2027, 2, 28, 9, 0, tzinfo=UTC)
    assert planner.next_moment(datetime(2026, 12, 15, 9, 0, tzinfo=UTC), "month", None) == datetime(2027, 1, 15, 9, 0, tzinfo=UTC)


async def test_bad_dates(plan):
    await subscribe()
    assert (await plan(hours=-1))[0] == (await plan(hours=24 * 40))[0] == (await plan(length=-2))[0] == 400
    assert "длиннее" in (await plan(length=200, rp="week"))[1]["error"]
    assert (await plan(rp="hour"))[0] == 400


async def test_refused_right_away(plan, telegram):
    """Обычная публикация без расписания: ошибка Telegram по-прежнему сразу видна."""
    telegram.errors[methods.SendMessage] = TelegramBadRequest(method=None, message="chat not found")
    assert (await plan(pa=None))[0] == 502
    telegram.errors[methods.SendMessage] = TelegramForbiddenError(method=None, message="kicked")
    assert (await plan(pa=None))[0] == 502
