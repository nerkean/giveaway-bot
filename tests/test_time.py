"""Время показываем в поясе организатора, по умолчанию — московском."""
from datetime import UTC, datetime

from aiogram import methods
from aiogram.exceptions import TelegramBadRequest
from conftest import CHANNEL, OWNER, make_giveaway

from bot.database import crud
from bot.database.engine import session_maker
from bot.utils.time import ZONES, fmt_dt, parse_user_datetime, tg_time, zone

EVENING = datetime(2026, 12, 24, 18, 0, tzinfo=UTC)


def test_moscow_by_default():
    assert fmt_dt(EVENING) == "24.12.2026 21:00 (МСК)" and fmt_dt(EVENING, None, "en").endswith("(MSK)")
    assert fmt_dt(EVENING, "Asia/Yekaterinburg") == "24.12.2026 23:00 (Екатеринбург, UTC+5)"
    assert fmt_dt(EVENING, "Нет такого") == fmt_dt(EVENING)
    assert parse_user_datetime("24.12.2026 21:00") == EVENING == parse_user_datetime("24.12.2026 23:00", "Asia/Yekaterinburg")
    assert parse_user_datetime("завтра") is None


def test_daylight_saving():
    summer, winter = datetime(2027, 7, 1, 12, tzinfo=UTC), datetime(2027, 1, 1, 12, tzinfo=UTC)
    assert "UTC+2" in fmt_dt(summer, "Europe/Berlin") and "UTC+1" in fmt_dt(winter, "Europe/Berlin")


def test_every_zone_exists():
    for name in ZONES:
        assert str(zone(name)) == name


async def test_owner_picks_a_zone(bot, api, telegram):
    gid = await make_giveaway(bot)
    assert "(МСК)</tg-time>" in telegram.sent(CHANNEL)[-1]
    assert (await api("POST", "/api/me", json={"tz": "Mars/Base"}))[0] == 400
    assert (await api("POST", "/api/me", json={"tz": "Asia/Omsk"}))[0] == 200
    assert (await api("GET", "/api/me"))[1]["tz"] == "Asia/Omsk"
    second = await make_giveaway(bot)
    assert "(Омск, UTC+6)" in telegram.sent(CHANNEL)[-1]
    async with session_maker() as session:  # у вышедшего раньше пояс прежний
        assert (await crud.get_giveaway(session, gid)).tz == "Europe/Moscow"
        assert (await crud.get_giveaway(session, second)).tz == "Asia/Omsk"


async def test_old_telegram_without_time_tag(bot, telegram):
    """Если Telegram не понял разметку времени, пост всё равно выходит — просто с обычным текстом."""
    ordinary = telegram.make_request

    async def picky(bot_, method, timeout=None):
        if "<tg-time" in (getattr(method, "text", None) or ""):
            raise TelegramBadRequest(method=method, message="Bad Request: can't parse entities: Unsupported start tag \"tg-time\"")
        return await ordinary(bot_, method, timeout)

    telegram.make_request = picky
    await make_giveaway(bot)
    [post] = [c for c in telegram.calls if isinstance(c, methods.SendMessage) and c.chat_id == CHANNEL]
    assert "tg-time" not in post.text and "(МСК)" in post.text


def test_tag_keeps_the_moment():
    assert tg_time(EVENING) == f'<tg-time unix="{int(EVENING.timestamp())}">24.12.2026 21:00 (МСК)</tg-time>'


async def test_wizard_uses_the_zone(bot):
    async with session_maker() as session:
        assert await crud.user_tz(session, OWNER) == "Europe/Moscow"
        await crud.upsert_user(session, OWNER, "o", "O")
        await crud.set_tz(session, OWNER, "Europe/Kiev")
        assert await crud.user_tz(session, OWNER) == "Europe/Kiev"
