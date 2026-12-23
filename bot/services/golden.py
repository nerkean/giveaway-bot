"""Возможности «Золотых чернил», которые работают в самом розыгрыше.

- своя надпись и цвет кнопки под постом;
- напоминание в канале незадолго до итогов;
- дополнительные билеты за приглашённых друзей;
- кодовое слово, без которого не вступить;
- мгновенные призы (services/instant.py);
- промокоды, которые бот сам покажет победителям (services/prizes.py);
- выход по расписанию и повтор (services/planner.py).
"""
import csv
import io
import logging
from dataclasses import dataclass
from datetime import timedelta
from functools import partial
from typing import Any

from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway
from bot.i18n import t
from bot.services import instant
from bot.services.giveaway_post import join_markup, prize_for, reply_everywhere
from bot.utils.time import ensure_utc, utcnow, zone, zone_label

logger = logging.getLogger(__name__)

BUTTON_MAX = 24
STYLES = ("primary", "success", "danger")
REMINDERS = (60, 1440)  # за час и за сутки
MAX_BONUS = 5  # больше билетов за друзей не даём: иначе исход решали бы несколько человек
WORD_MAX, HINT_MAX, CODE_MAX = 32, 100, 300
# Повтор: через сколько дней выходит следующий. Раньше его итогов новый не начинаем.
REPEATS = {"day": 1, "week": 7, "weeks2": 14, "month": 28}


@dataclass(slots=True, frozen=True)
class Options:
    button_text: str | None = None
    button_style: str | None = None
    remind_before: int | None = None
    friends: bool = False
    secret_word: str | None = None
    word_hint: str | None = None
    codes: list[str | None] | None = None
    instant: dict[str, Any] | None = None


def plain_word(text: str) -> str:
    """Слово без регистра, пробелов и знаков: «Клякса!» и «клякса » — одно и то же."""
    return "".join(ch for ch in text.casefold().replace("ё", "е") if ch.isalnum())


def parse_codes(raw: Any, winners: int) -> list[str | None] | None:
    """Промокоды по одному на место. ValueError — если их больше, чем победителей, или они слишком длинные."""
    if not raw:
        return None
    if not isinstance(raw, list) or not all(isinstance(code, str) for code in raw):
        raise ValueError("options")
    codes = [code.strip() for code in raw if code.strip()]
    if len(codes) > winners or any(len(code) > CODE_MAX for code in codes):
        raise ValueError("codes")
    return [*codes] or None


def parse_options(raw: Any, winners: int = 1) -> Options:
    """Настройки золотого поста из формы. ValueError — если данные не те."""
    if raw is None:
        return Options()
    if not isinstance(raw, dict):
        raise ValueError("options")
    text = " ".join(str(raw.get("bt") or "").split())
    style, remind = raw.get("bs") or None, raw.get("rm") or None
    if len(text) > BUTTON_MAX or style not in (None, *STYLES) or remind not in (None, *REMINDERS):
        raise ValueError("options")
    word, hint = (" ".join(str(raw.get(key) or "").split()) for key in ("kw", "kh"))
    if len(word) > WORD_MAX or len(hint) > HINT_MAX or (word and len(plain_word(word)) < 2):
        raise ValueError("word")
    return Options(
        text or None, style, remind, raw.get("fr") is True,
        secret_word=word or None, word_hint=(hint or None) if word else None, codes=parse_codes(raw.get("cs"), winners),
        instant=instant.parse(raw.get("in")))


def fmt_left(lang: str, seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    parts = [t(lang, "left.h", n=hours)] if hours else []
    if minutes and hours < 3:
        parts.append(t(lang, "left.m", n=minutes))
    return " ".join(parts)


async def send_reminders(bot: Bot) -> None:
    """Раз в минуту: «скоро итоги» ответом на пост. Каждое напоминание уходит один раз."""
    async with session_maker() as session:
        for giveaway in await crud.giveaways_to_remind(session):
            left = (ensure_utc(giveaway.end_at) - utcnow()).total_seconds()
            assert giveaway.remind_before is not None
            if left > giveaway.remind_before * 60 or not await crud.claim_reminder(session, giveaway.id):
                continue
            if left < 180:
                continue  # бот спал и проснулся перед самыми итогами: напоминать уже поздно
            count = await crud.count_participants(session, giveaway.id)
            lang = giveaway.lang or "ru"
            key = "post.remind_many" if count >= 5 else "post.remind"
            text = t(lang, key, left=fmt_left(lang, left), count=count)
            await reply_everywhere(bot, giveaway, text, partial(join_markup, bot, giveaway, count))
            logger.info("Giveaway #%s: reminder is sent", giveaway.id)


def can_remind(giveaway: Giveaway) -> bool:
    """Напоминание за час бессмысленно, если весь розыгрыш идёт час."""
    if giveaway.remind_before is None:
        return False
    start = giveaway.publish_at or utcnow()
    return ensure_utc(giveaway.end_at) - start > timedelta(minutes=giveaway.remind_before * 1.2)


async def participants_csv(session: AsyncSession, giveaway: Giveaway) -> bytes:
    """Таблица участников. BOM и «;» — чтобы Excel открыл русские буквы и колонки без настройки."""
    lang = giveaway.lang or "ru"
    invited = await crud.invites_by_user(session, giveaway.id)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    local = zone(giveaway.tz)
    writer.writerow(t(lang, "csv.header", tz=zone_label(giveaway.tz, utcnow(), lang)).split("|"))
    yes = t(lang, "csv.yes")
    for p in await crud.list_participants(session, giveaway.id):
        won = str(p.place) if p.is_winner and p.place else yes if p.is_winner else ""
        writer.writerow([
            p.user_tg_id, f"@{p.username}" if p.username else "", p.joined_at.astimezone(local).strftime("%d.%m.%Y %H:%M"),
            won, prize_for(giveaway, p.place) if p.place else "", invited.get(p.user_tg_id, 0) or "", p.ticket or "",
        ])
    return b"\xef\xbb\xbf" + out.getvalue().encode()
