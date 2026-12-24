"""«Свои чернила», советник, приглашения организаторов и пятничное письмо."""
import io
from datetime import UTC, datetime, timedelta

import aiohttp
import pytest
from aiogram import methods
from aiogram.exceptions import TelegramForbiddenError
from conftest import CHANNEL, OWNER, drain, edit, make_giveaway, press
from PIL import Image
from sqlalchemy import update
from test_play import form, path

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Logo, Participant, User
from bot.i18n import TEXTS
from bot.services import advisor, afisha, billing, brand, card, invites
from bot.services import scheduler as gw
from bot.utils.time import utcnow


async def user(tg_id=OWNER):
    async with session_maker() as session:
        return await crud.get_user(session, tg_id)


async def subscribe(kind=billing.BRAND, who=OWNER, charge="b1", stars=450):
    async with session_maker() as session:
        await billing.record_payment(session, user_id=who, kind=kind, stars=stars, charge_id=charge, paid_at=utcnow(),
                                     until=utcnow() + timedelta(days=30))


def picture(size=(600, 400), color=(200, 30, 60, 255), mode="RGBA"):
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, "PNG")
    return out.getvalue()


# ---------------------------------------------------------------- свои чернила


@pytest.mark.parametrize("ink", ["#ffffff", "#ffee00", "#7fffd4", "#000000", "#2348B8"])
def test_white_text_is_always_readable(ink):
    assert brand.contrast_with_white(brand.tame(ink)) >= 4.5


def test_palette_needs_no_fixing():
    assert all(brand.tame(ink) == ink.lower() for ink in brand.PALETTE.values())


async def test_brand_settings(bot, api, telegram):
    payload = await form()
    cid = payload["ch"]
    assert (await api("POST", f"/api/brand/{cid}", json={"ink": "#FFD400"}))[0] == 200
    look = (await api("GET", "/api/brand"))[1]
    assert not look["active"] and look["channels"][0]["ink"] == brand.tame("#ffd400") and len(look["palette"]) == 10
    for bad in ({"ink": "red"}, {"ink": 5}, {"ink": "#12"}):
        assert (await api("POST", f"/api/brand/{cid}", json=bad))[0] == 400
    assert (await api("POST", f"/api/brand/{cid}", 55, json={"ink": "#112233"}))[0] == 404
    data = aiohttp.FormData()
    data.add_field("logo", picture(), filename="l.png", content_type="image/png")
    status, answer, _ = await api("POST", f"/api/brand/{cid}", data=data)
    assert status == 200 and answer["logo"].startswith("/logo/")
    response = await api.client.get(answer["logo"])
    assert Image.open(io.BytesIO(await response.read())).size == (320, 320) and "immutable" in response.headers["Cache-Control"]
    broken = aiohttp.FormData()
    broken.add_field("logo", b"<svg/>", filename="l.svg", content_type="image/svg+xml")
    assert (await api("POST", f"/api/brand/{cid}", data=broken))[0] == 400
    assert (await api("POST", f"/api/brand/{cid}", json={"avatar": True}))[0] == 400  # аватарки у канала нет
    # без тарифа розыгрыш выходит обычным, с тарифом — в цвете канала
    plain = (await api("POST", "/api/giveaways", json=payload))[1]
    assert plain["brand"] is None
    await subscribe()
    branded = (await api("POST", "/api/giveaways", json=payload))[1]
    assert branded["brand"] == {"ink": brand.tame("#ffd400"), "logo": answer["logo"]} and branded["premium"]
    view = (await api("GET", path(branded["id"]), 1))[1]
    assert view["brand"] == branded["brand"]
    # тот, что ещё ждёт выхода, показываем в нынешнем цвете
    later = (await api("POST", "/api/giveaways", json={**payload, "pa": (utcnow() + timedelta(hours=1)).isoformat()}))[1]
    assert later["status"] == "scheduled" and later["brand"] == branded["brand"]
    await api("POST", f"/api/brand/{cid}", json={"ink": None, "logo": None})
    assert (await api("GET", path(branded["id"]), 1))[1]["brand"] is None  # вернул золото — вернулось и здесь
    await api("POST", f"/api/brand/{cid}", json={"ink": "#112233"})
    assert (await api("GET", path(branded["id"]), 1))[1]["brand"]["ink"] == "#112233"
    async with session_maker() as session:
        await crud.add_participant(session, branded["id"], 1, "u1")
    await gw.finish_now(bot, branded["id"])
    await api("POST", f"/api/brand/{cid}", json={"ink": "#445566"})
    assert (await api("GET", path(branded["id"]), 1))[1]["brand"]["ink"] == "#112233"  # прошлое не меняется
    shown = await (await api.client.get(f"{path(branded['id']).replace('/api/join', '/card')}/post.jpg")).read()
    corner = Image.open(io.BytesIO(shown)).convert("RGB").getpixel((90, 700))
    assert max(abs(a - b) for a, b in zip(corner, (0x11, 0x22, 0x33), strict=True)) < 12


async def test_forgotten_logos_are_erased(bot, api):
    payload = await form()
    cid = payload["ch"]
    await subscribe()
    links = []
    for color in ("red", "green", "blue"):
        data = aiohttp.FormData()
        data.add_field("logo", picture(color=color), filename="l.png", content_type="image/png")
        links.append((await api("POST", f"/api/brand/{cid}", data=data))[1]["logo"])
        if color == "green":
            await api("POST", "/api/giveaways", json=payload)
            await gw.finish_now(bot, 1)
    await brand.sweep()
    assert [(await api.client.get(link)).status for link in links] == [200, 200, 200]  # свежие не трогаем
    async with session_maker() as session:
        await session.execute(update(Logo).values(created_at=utcnow() - timedelta(days=2)))
        await session.commit()
    await brand.sweep()
    # красный нигде не остался, зелёный — на странице прошлого розыгрыша, синий — у канала
    assert [(await api.client.get(link)).status for link in links] == [404, 200, 200]


async def test_brand_includes_golden_month(bot, api, telegram):
    await form()
    await subscribe(billing.SUB, charge="s1", stars=150)
    await subscribe()
    async with session_maker() as session:
        await billing.stop_covered(bot, session, OWNER, billing.BRAND)
    person = await user()
    assert person.has_brand and person.has_active_premium and person.renewal_off and not person.brand_renewal_off
    assert [c.is_canceled for c in telegram.calls if isinstance(c, methods.EditUserStarSubscription)] == [True]
    data = (await api("GET", "/api/premium"))[1]
    assert data["brand"]["renewing"] and data["brand"]["manageable"] and not data["renewing"]
    assert (await api("POST", "/api/pay/brand"))[0] == 409
    assert (await api("POST", "/api/premium/renewal/off?kind=brand"))[0] == 200 and (await user()).brand_renewal_off
    async with session_maker() as session:
        await billing.mark_refunded(session, "b1")
    person = await user()
    assert not person.has_brand and person.has_active_premium  # золотой месяц оплачен отдельно


@pytest.mark.parametrize("kind", ["post", "story"])
def test_brand_picture(kind):
    base = dict(kind=kind, gold=True, lang="ru", title="Розыгрыш", channel="Канал", winners=((1, "@anna", "Худи"),), participants=9,
                places=False, signature=None)
    logo = brand.prepare_logo(picture((300, 500), (10, 200, 90, 120)))
    plain = card.render(card.CardData(**base))
    branded = card.render(card.CardData(**base, ink="#2348b8", logo=logo))
    assert plain != branded and Image.open(io.BytesIO(branded)).size == card.SIZES[kind]


# ---------------------------------------------------------------- советник


async def past(bot, hours, people, start, **values):
    """Завершённый розыгрыш: people вступили через hours часов после начала."""
    gid = await make_giveaway(bot, people=0)
    await edit(gid, status="finished", created_at=start, end_at=start + timedelta(days=5), closed_at=start + timedelta(days=5), **values)
    async with session_maker() as session:
        for number in range(people):
            session.add(Participant(giveaway_id=gid, user_tg_id=5000 + number, username=None, joined_at=start + timedelta(hours=hours)))
        await session.commit()
    return gid


async def test_advice(bot, api):
    assert (await api("GET", "/api/advice"))[1]["tips"] == []
    monday = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    for week, (people, values) in enumerate(((20, {}), (22, {}), (60, {"prizes": ["Худи"], "friends": True}), (48, {"friends": True}))):
        await past(bot, 6, people, monday + timedelta(days=7 * week), **values)
    free = (await api("GET", "/api/advice"))[1]
    assert len(free["tips"]) == 1 and free["locked"] >= 3 and free["preset"] is None and not free["full"]
    await subscribe(billing.SUB, charge="s", stars=150)
    full = (await api("GET", "/api/advice"))[1]
    tips = {tip["key"]: tip for tip in full["tips"]}
    assert (tips["when"]["weekday"], tips["when"]["share"], tips["when"]["common"]) == (0, 100, False)
    assert tips["when"]["hour"] in (17, 18)  # вступали в 18:00 по Москве
    assert tips["length"] == {"key": "length", "days": 1, "share": 100, "based": 4}
    assert tips["prize"]["title"] == "Худи" and tips["prize"]["people"] == 60 and tips["friends"]["ratio"] == 2.57
    assert tips["pause"]["days"] > 14
    moment = datetime.fromisoformat(full["preset"]["publish_at"])
    assert moment > utcnow() and moment.weekday() == 0


def test_time_near_midnight():
    moments = [datetime(2026, 12, 1, 21, 30, tzinfo=UTC)] * 5  # 00:30 среды в Москве
    best = advisor.best_time(moments, "Europe/Moscow")
    assert best["weekday"] == 2 and best["hour"] in (0, 23)
    assert advisor.best_time([], "Europe/Moscow") is None


# ---------------------------------------------------------------- приглашения


async def test_invitation(bot, api, telegram):
    async with session_maker() as session:
        host = await crud.upsert_user(session, 300, "host", "H")
        code = invites.code_for(host)
    assert (await api("GET", "/api/invites", 300))[1]["link"].endswith(f"o_{code}")
    assert (await api("POST", f"/api/invites/{code}", 300))[1]["ok"] is False  # сам себя
    assert (await api("POST", f"/api/invites/{host.id}-0000000000", OWNER))[1]["ok"] is False
    assert (await api("POST", f"/api/invites/{code}", OWNER))[1]["ok"]
    assert (await api("POST", f"/api/invites/{code}", OWNER))[1]["ok"] is False
    real = type(telegram).make_request

    async def crowd(self, bot, method, timeout=None):
        return 500 if isinstance(method, methods.GetChatMemberCount) else await real(self, bot, method, timeout)

    type(telegram).make_request, original = crowd, real
    try:
        await gw.finish_now(bot, await make_giveaway(bot, people=3))
        await drain()
        assert (await api("GET", "/api/invites", 300))[1]["earned"] == 0  # слишком мало участников
        gid = await make_giveaway(bot, people=12)
        await gw.finish_now(bot, gid)
        await drain()
        await gw.finish_now(bot, await make_giveaway(bot, people=12))  # второй раз не дарим
        await drain()
    finally:
        type(telegram).make_request = original
    data = (await api("GET", "/api/invites", 300))[1]
    assert (data["came"], data["earned"]) == (1, 1) and "золотой пост" in telegram.sent(300)[-1]
    for who in (300, OWNER):
        async with session_maker() as session:
            [credit] = await billing.list_credits(session, who)
        assert credit.stars == 0
    assert (await api("POST", f"/api/premium/refund/{credit.id}"))[0] == 409  # подарок в звёзды не превратить
    async with session_maker() as session:
        assert await billing.refund_by_admin(bot, session, credit.charge_id) == "pay.admin_free"
    status, created, _ = await api("POST", "/api/giveaways", json=await form(pm=True))
    assert status == 201 and created["premium"]


async def test_own_channel_is_not_a_guest(bot, api, telegram):
    async with session_maker() as session:
        host = await crud.upsert_user(session, 300, "host", "H")
        await crud.upsert_channel(session, 300, CHANNEL, "Канал", "testch")
        await crud.upsert_user(session, OWNER, "owner", "O")
        assert await invites.accept(session, OWNER, invites.code_for(host))
    gid = await make_giveaway(bot, people=15)
    await gw.finish_now(bot, gid)
    await drain()
    assert (await api("GET", "/api/invites", 300))[1]["earned"] == 0


# ---------------------------------------------------------------- письмо по пятницам

FRIDAY = datetime(2026, 12, 25, 15, 5, tzinfo=UTC)  # 18:05 в Москве


async def test_digest(bot, api, telegram, monkeypatch):
    first = await make_giveaway(bot, people=2, listed="approved")
    second = await make_giveaway(bot, people=0, listed="approved")
    await edit(first, end_at=FRIDAY + timedelta(days=2), text="Первый приз")
    await edit(second, end_at=FRIDAY + timedelta(days=1), text="Второй приз")
    for reader in (1, 50, 51):
        assert (await api("POST", "/api/me/digest", reader, json={"on": True}))[0] == 200
        assert "По пятницам" in telegram.sent(reader)[-1]
    assert (await api("GET", "/api/me", 50))[1]["digest"]
    async with session_maker() as session:
        for person in [await crud.get_user(session, i) for i in (1, 50, 51)]:
            person.digest_at = FRIDAY - timedelta(days=3)
        await session.commit()
    monkeypatch.setattr(afisha, "utcnow", lambda: FRIDAY - timedelta(hours=1))
    await afisha.send_digest(bot)
    assert "добыча" not in telegram.sent(50)[-1]  # ещё не время
    monkeypatch.setattr(afisha, "utcnow", lambda: FRIDAY)
    monkeypatch.setattr(crud, "utcnow", lambda: FRIDAY)
    await press(bot, "m:digest_off", 51)
    await afisha.send_digest(bot)
    await afisha.send_digest(bot)
    assert "Первый приз" in telegram.sent(50)[-1] and "Второй приз" in telegram.sent(50)[-1]
    assert "Первый приз" not in telegram.sent(1)[-1] and "Второй приз" in telegram.sent(1)[-1]  # в первом уже участвует
    assert len(telegram.sent(50)) == 2 and len(telegram.sent(51)) == 1
    telegram.blocked.add(50)
    monkeypatch.setattr(afisha, "utcnow", lambda: FRIDAY + timedelta(days=7))
    monkeypatch.setattr(crud, "utcnow", lambda: FRIDAY + timedelta(hours=1))
    await edit(second, end_at=FRIDAY + timedelta(days=9))
    await afisha.send_digest(bot)
    assert not (await user(50)).digest  # заблокировал бота — больше не пишем


async def test_digest_needs_permission(bot, api, telegram):
    telegram.errors[methods.SendPhoto] = telegram.errors[methods.SendMessage] = TelegramForbiddenError(method=None, message="bot can't initiate")
    assert (await api("POST", "/api/me/digest", 60, json={"on": True}))[0] == 409


def test_digest_time():
    assert afisha.last_digest_time(FRIDAY) == datetime(2026, 12, 25, 15, 0, tzinfo=UTC)
    assert afisha.last_digest_time(FRIDAY - timedelta(minutes=10)) == datetime(2026, 12, 18, 15, 0, tzinfo=UTC)


async def test_owner_panel_shows_debts(bot, api):
    data = (await api("GET", "/api/admin", 900))[1]
    assert data["owed"] == 0 and data["balance"] == 1234 and data["golden"]["brand"] == 0 and data["golden"]["subs"] == 0
    await form()
    await subscribe()
    golden = (await api("GET", "/api/admin", 900))[1]["golden"]
    assert golden["brand"] == golden["subs"] == 1  # «Свои чернила» — это тоже подписка


def test_all_texts_have_both_languages():
    assert not [key for key, text in TEXTS.items() if set(text) != {"ru", "en"}]


async def test_forgetting_everything(bot, api):
    async with session_maker() as session:
        await crud.upsert_user(session, 300, "host", "H")
        session.add(User(tg_id=301, invited_by=300))
        await session.commit()
        await crud.delete_user_data(session, 300)
        assert (await crud.get_user(session, 301)).invited_by is None
