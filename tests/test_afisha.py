"""Афиша, жалобы, кодовое слово, панель владельца и картинка с итогами."""
import asyncio
import io
import logging
import time
from datetime import timedelta

import pytest
from aiogram import methods
from conftest import CHANNEL, OWNER, drain, edit, make_giveaway, press
from PIL import Image

from bot.database import crud
from bot.database.engine import session_maker
from bot.services import afisha, billing, card, prizes
from bot.services import scheduler as gw
from bot.services.alerts import setup_alerts
from bot.services.antifraud import giveaway_code
from bot.utils.time import utcnow

ADMIN = 900


async def listed(gid):
    async with session_maker() as session:
        return (await crud.get_giveaway(session, gid)).listed


async def test_way_to_the_directory(bot, api, telegram):
    gid = await make_giveaway(bot, people=3)
    path = f"/api/giveaways/{gid}/afisha"
    assert (await api("GET", "/api/afisha", 5))[1] == []
    assert (await api("POST", path, json={"on": True}))[0] == 200
    assert "Просится в афишу" in telegram.sent(ADMIN)[-1] and "@owner" in telegram.sent(ADMIN)[-1]
    assert (await api("POST", path, json={"on": True}))[0] == 409  # уже на проверке
    assert (await api("GET", "/api/afisha", 5))[1] == []
    await press(bot, f"rv:{gid}:1", 5)  # не администратор
    assert await listed(gid) == "pending"
    await press(bot, f"rv:{gid}:1", ADMIN)
    assert await listed(gid) == "approved" and "в афише" in telegram.sent(OWNER)[-1]
    [poster] = (await api("GET", "/api/afisha", 5))[1]
    assert (poster["code"], poster["participants"], poster["joined"]) == (giveaway_code(gid), 3, False)
    assert (await api("GET", "/api/afisha", 1))[1][0]["joined"]
    assert [p["code"] for p in (await api("GET", "/api/home?afisha=1", 77))[1]["afisha"]] == [giveaway_code(gid)]
    # изменили текст — снова на проверку
    assert (await api("PATCH", f"/api/giveaways/{gid}", json={"t": "Пришли деньги"}))[1]["listed"] == "pending"
    assert "изменили после проверки" in telegram.sent(ADMIN)[-1] and (await api("GET", "/api/afisha", 5))[1] == []
    await press(bot, f"rv:{gid}:0", ADMIN)
    assert await listed(gid) == "rejected" and "не добавил" in telegram.sent(OWNER)[-1]
    assert (await api("POST", path, json={"on": True}))[0] == 409
    assert (await api("POST", path, 200, json={"on": True}))[0] == 404


async def test_finished_leaves_the_directory(bot, api):
    gid = await make_giveaway(bot, listed="approved")
    assert len((await api("GET", "/api/afisha", 5))[1]) == 1
    await gw.finish_now(bot, gid)
    assert (await api("GET", "/api/afisha", 5))[1] == []
    assert await afisha.decide(bot, gid, approve=True) is None


async def test_private_channel_is_not_listed(bot, api):
    async with session_maker() as session:
        await crud.upsert_channel(session, OWNER, CHANNEL, "Закрытый", None)
    gid = await make_giveaway(bot)
    async with session_maker() as session:
        await crud.upsert_channel(session, OWNER, CHANNEL, "Закрытый", None)
    assert (await api("POST", f"/api/giveaways/{gid}/afisha", json={"on": True}))[0] == 409
    assert (await api("GET", f"/api/giveaways/{gid}"))[1]["can_list"] is False


async def test_reports_hide(bot, api, telegram):
    gid = await make_giveaway(bot, people=0, listed="approved")
    path = f"/api/join/{giveaway_code(gid)}/report"
    assert (await api("POST", path, OWNER, json={"reason": "scam"}))[0] == 404
    assert (await api("POST", path, 5, json={"reason": "просто так"}))[0] == 400
    first = await api("POST", path, 5, json={"reason": "scam"})
    again = await api("POST", path, 5, json={"reason": "scam"})
    assert "передала" in first[1]["message"] and "уже" in again[1]["message"]
    await api("POST", path, 6, json={"reason": "prize"})
    assert await listed(gid) == "approved"
    await api("POST", path, 7, json={"reason": "scam"})
    assert await listed(gid) == "pending" and "Жалобы: 3" in telegram.sent(ADMIN)[-1]
    [row] = (await api("GET", "/api/admin/review", ADMIN))[1]
    assert row["reports"] == {"scam": 2, "prize": 1}
    assert (await api("POST", f"/api/admin/review/{gid}", ADMIN, json={"ok": True}))[0] == 200
    assert await listed(gid) == "approved" and (await api("GET", "/api/admin/review", ADMIN))[1] == []


async def test_code_word(bot, api):
    gid = await make_giveaway(bot, people=0, protection="off", is_premium=True, secret_word="Ёлка!", word_hint="в видео")
    path = f"/api/join/{giveaway_code(gid)}"
    _, view, _ = await api("GET", path, 1)
    assert view["word"] == {"hint": "в видео"} and "Ёлка" not in str(view)
    assert (await api("POST", path, 1, json={}))[1]["code"] == "word"
    assert (await api("POST", path, 1, json={"word": "сосна"}))[0] == 400
    assert (await api("POST", path, 1, json={"word": " елка "}))[0] == 200
    for _ in range(10):
        assert (await api("POST", path, 2, json={"word": "?"}))[0] == 400
    assert (await api("POST", path, 2, json={"word": "ёлка"}))[1]["code"] == "locked"


async def test_wrong_word_comes_before_the_cats(bot, api):
    gid = await make_giveaway(bot, people=0, is_premium=True, secret_word="мурлыка")
    path = f"/api/join/{giveaway_code(gid)}"
    assert (await api("POST", f"{path}/challenge", 3))[1]["code"] == "word"
    assert (await api("POST", f"{path}/challenge", 3, json={"word": "собака"}))[1]["code"] == "word"
    assert (await api("POST", f"{path}/challenge", 3, json={"word": "Мурлыка"}))[1]["options"]


async def test_code_word_in_the_post(bot, api, telegram):
    async with session_maker() as session:
        channel, _ = await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
        await billing.record_payment(session, user_id=OWNER, kind="sub", stars=150, charge_id="s", paid_at=utcnow(),
                                     until=utcnow() + timedelta(days=30))
    form = {"v": 1, "ch": channel.id, "t": "Приз", "r": [channel.id], "w": 1, "e": (utcnow() + timedelta(days=2)).isoformat()}
    assert (await api("POST", "/api/giveaways", json={**form, "go": {"kw": "!"}}))[0] == 400
    status, created, _ = await api("POST", "/api/giveaways", json={**form, "go": {"kw": "Мяу", "kh": "в <последнем> видео"}})
    post = telegram.sent(CHANNEL)[-1]
    assert status == 201 and "Кодовое слово:</b> в &lt;последнем&gt; видео" in post and "Мяу" not in post
    # старая кнопка в канале не должна пускать без слова
    await edit(created["id"], protection="off")
    await press(bot, f"j:{created['id']}", 3, CHANNEL)
    async with session_maker() as session:
        assert not await crud.is_participant(session, created["id"], 3)


async def test_winner_answers_in_chat(bot, telegram):
    gid = await make_giveaway(bot, people=3)
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        [winner] = await crud.list_winners(session, gid)
    stranger = next(u for u in (1, 2, 3) if u != winner.user_tg_id)
    await press(bot, f"got:{gid}:1", stranger)
    await press(bot, f"got:{gid}:1", winner.user_tg_id)
    async with session_maker() as session:
        assert (await crud.trust(session, [OWNER]))[OWNER]["got"] == 1


# ---------------------------------------------------------------- панель владельца


async def test_panel_is_hidden(bot, api):
    for method, path in (("GET", ""), ("GET", "/payments"), ("GET", "/errors"), ("DELETE", "/errors"), ("GET", "/review"),
                         ("POST", "/review/1"), ("POST", "/payments/1/refund")):
        assert (await api(method, f"/api/admin{path}", OWNER))[0] == 404
    assert (await api("GET", "/api/me"))[1]["admin"] is False and (await api("GET", "/api/me", ADMIN))[1]["admin"] is True


async def test_panel_numbers_and_refund(bot, api, telegram):
    gid = await make_giveaway(bot, people=4)
    async with session_maker() as session:
        await billing.record_payment(session, user_id=OWNER, kind="post", stars=50, charge_id="c1", paid_at=utcnow())
        await billing.record_payment(session, user_id=OWNER, kind="sub", stars=150, charge_id="c2", paid_at=utcnow(),
                                     until=utcnow() + timedelta(days=30))
    await edit(gid, created_at=utcnow() - timedelta(days=9))
    _, data, _ = await api("GET", "/api/admin?tz=-180", ADMIN)
    assert data["stars"] == {"total": 200, "month": 200, "refunded": 0} and data["golden"] == {"subs": 1, "credits": 1, "brand": 0}
    assert data["giveaways"] == {"total": 1, "week": 0, "active": 1, "scheduled": 0} and data["joins"]["total"] == 4
    assert len(data["days"]) == 30 == len(data["series"]["stars"]) and data["series"]["stars"][-1] == 200
    _, page, _ = await api("GET", "/api/admin/payments", ADMIN)
    assert page["total"] == 2 and page["items"][0]["kind"] == "sub" and page["items"][0]["username"] == "owner"
    path = f"/api/admin/payments/{page['items'][0]['id']}/refund"
    assert (await api("POST", path, ADMIN))[0] == 200 and (await api("POST", path, ADMIN))[0] == 409
    assert [c.telegram_payment_charge_id for c in telegram.calls if isinstance(c, methods.RefundStarPayment)] == ["c2"]
    assert (await api("GET", "/api/admin", ADMIN))[1]["stars"] == {"total": 50, "month": 50, "refunded": 150}
    assert (await api("GET", "/api/premium"))[1]["active"] is False  # подписка закончилась сразу
    assert (await api("POST", "/api/admin/payments/999/refund", ADMIN))[0] == 409


async def test_errors_are_kept(bot, api, telegram):
    handler = setup_alerts(bot)
    try:
        for _ in range(3):
            logging.getLogger("bot.test").error("Всё пропало: %s", "42:TESTTOKEN")
            await asyncio.sleep(0.05)
        try:
            raise ZeroDivisionError
        except ZeroDivisionError:
            logging.getLogger("bot.test").exception("Другая")
        await asyncio.sleep(0.1)
    finally:
        await handler.aclose()
    _, items, _ = await api("GET", "/api/admin/errors", ADMIN)
    assert sorted(e["count"] for e in items) == [1, 3] and not any("TESTTOKEN" in e["text"] for e in items)
    assert len([t for t in telegram.sent(ADMIN) if "Всё пропало" in t]) == 1  # в чат — один раз
    assert (await api("DELETE", "/api/admin/errors", ADMIN))[0] == 200 and (await api("GET", "/api/admin/errors", ADMIN))[1] == []


async def test_only_recent_errors(bot):
    async with session_maker() as session:
        for number in range(8):
            await crud.note_error(session, str(number), "s", f"e{number}", keep=5)
        assert [e.text for e in await crud.list_errors(session)] == ["e7", "e6", "e5", "e4", "e3"]


async def test_same_error_at_once(bot):
    async def note():
        async with session_maker() as session:
            await crud.note_error(session, "k", "s", "boom")

    await asyncio.gather(*(note() for _ in range(5)))
    async with session_maker() as session:
        assert [(e.text, e.count) for e in await crud.list_errors(session)] == [("boom", 5)]


# ---------------------------------------------------------------- картинка


def data(**extra):
    base = dict(kind="post", gold=False, lang="ru", title="Приз", channel="Канал", winners=((1, "@anna", "Худи"),),
                participants=5, places=False, signature="@bot")
    return card.CardData(**{**base, **extra})


@pytest.mark.parametrize("kind", ["post", "story"])
@pytest.mark.parametrize("people", [1, 3, 5, 12, 100])
def test_picture_sizes(kind, people):
    winners = tuple((n, f"@{'w' * (n % 30 + 2)}", "Приз" if n % 2 else None) for n in range(1, people + 1))
    picture = Image.open(io.BytesIO(card.render(data(kind=kind, gold=people % 2 == 0, winners=winners, places=people > 3))))
    assert picture.size == card.SIZES[kind] and picture.format == "JPEG"


def test_picture_without_emoji():
    assert card.clean("🎁 Приз — «худи» №1 🎉 日本") == "Приз — «худи» №1"
    font = card._font(card.BOLD, 40)
    blank = font.getmask("\uffff").getbbox()
    for letter in "АяЁёЇїҚқӘә@#№—«»…₽":
        assert font.getmask(letter).getbbox() not in (None, blank), letter


async def test_picture_by_link(bot, api, telegram):
    gid = await make_giveaway(bot, people=5, winners=2)
    url = f"/card/{giveaway_code(gid)}/story.jpg"
    assert (await api.client.get(url)).status == 404  # итогов ещё нет
    await gw.finish_now(bot, gid)
    await drain()
    response = await api.client.get(url)
    assert response.status == 200 and response.content_type == "image/jpeg"
    assert Image.open(io.BytesIO(await response.read())).size == (1080, 1920)
    for bad in (f"/card/{gid}-000000000000/story.jpg", f"/card/{giveaway_code(gid)}/poster.jpg"):
        assert (await api.client.get(bad)).status == 404
    assert (await api("GET", f"/api/giveaways/{gid}"))[1]["card"].endswith(f"/card/{giveaway_code(gid)}")
    assert (await api("POST", f"/api/giveaways/{gid}/card"))[0] == 200
    assert len([c for c in telegram.calls if isinstance(c, methods.SendDocument) and c.chat_id == OWNER]) == 2


async def test_results_without_a_picture(bot, telegram, monkeypatch):
    """Картинку не нарисовать или фото в группе запрещены — итоги всё равно выходят текстом."""
    async def broken(*args, **kwargs):
        return None

    plain = await make_giveaway(bot, card=False)
    await gw.finish_now(bot, plain)
    monkeypatch.setattr(card, "results_card", broken)
    await gw.finish_now(bot, await make_giveaway(bot))
    monkeypatch.undo()
    assert [type(c) for c in telegram.calls if getattr(c, "chat_id", 0) == CHANNEL and "Итоги розыгрыша" in str(c)].count(methods.SendPhoto) == 0
    assert len([t for t in telegram.sent(CHANNEL) if "Итоги розыгрыша" in t]) == 2


async def test_slow_picture_does_not_hold_the_results(bot, telegram, monkeypatch):
    monkeypatch.setattr(card, "DRAW_FOR", 0.05)
    monkeypatch.setattr(card, "render", lambda data: time.sleep(0.4) or b"late")
    gid = await make_giveaway(bot, text="Долгая картинка")
    await gw.finish_now(bot, gid)
    assert "Итоги розыгрыша" in telegram.sent(CHANNEL)[-1]
    assert not [c for c in telegram.calls if isinstance(c, methods.SendPhoto) and c.chat_id == CHANNEL]


async def test_long_list_goes_as_text(bot, telegram):
    gid = await make_giveaway(bot, people=59, winners=59, prizes=["Очень длинное название приза для каждого победителя"])
    await gw.finish_now(bot, gid)
    last = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == CHANNEL][-1]
    assert "59. " in last.text


def test_reputation_window():
    assert prizes.ASK_AFTER < timedelta(days=7) < prizes.ASK_UNTIL


async def test_listed_until_the_very_end(bot, api):
    """Одобренный розыгрыш виден до самых итогов, даже если до них осталась минута."""
    gid = await make_giveaway(bot)
    await edit(gid, listed="approved", end_at=utcnow() + timedelta(seconds=40))
    assert len((await api("GET", "/api/afisha", 555))[1]) == 1
    await edit(gid, end_at=utcnow() - timedelta(seconds=1))
    assert (await api("GET", "/api/afisha", 555))[1] == []
