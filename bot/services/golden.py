"""Возможности «Золотых чернил», которые работают в самом розыгрыше.

- своя надпись и цвет кнопки под постом;
- напоминание в канале незадолго до итогов;
- дополнительные билеты за приглашённых друзей.
"""
import csv
import io
import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway
from bot.i18n import t
from bot.services.giveaway_post import join_markup, reply_in_channel
from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

BUTTON_MAX = 24
STYLES = ("primary", "success", "danger")
REMINDERS = (60, 1440)  # за час и за сутки
MAX_BONUS = 5  # больше билетов за друзей не даём: иначе исход решали бы несколько человек


@dataclass(slots=True, frozen=True)
class Options:
    button_text: str | None = None
    button_style: str | None = None
    remind_before: int | None = None
    friends: bool = False


def parse_options(raw: Any) -> Options:
    """Настройки золотого поста из формы. ValueError — если данные не те."""
    if raw is None:
        return Options()
    if not isinstance(raw, dict):
        raise ValueError("options")
    text = " ".join(str(raw.get("bt") or "").split())
    style, remind = raw.get("bs") or None, raw.get("rm") or None
    if len(text) > BUTTON_MAX or style not in (None, *STYLES) or remind not in (None, *REMINDERS):
        raise ValueError("options")
    return Options(text or None, style, remind, raw.get("fr") is True)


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
            await reply_in_channel(bot, giveaway, text, await join_markup(bot, giveaway, count))
            logger.info("Giveaway #%s: reminder is sent", giveaway.id)


def can_remind(giveaway: Giveaway) -> bool:
    """Напоминание за час бессмысленно, если весь розыгрыш идёт час."""
    if giveaway.remind_before is None:
        return False
    return ensure_utc(giveaway.end_at) - utcnow() > timedelta(minutes=giveaway.remind_before * 1.2)


async def participants_csv(session: AsyncSession, giveaway: Giveaway) -> bytes:
    """Таблица участников. BOM и «;» — чтобы Excel открыл русские буквы и колонки без настройки."""
    lang = giveaway.lang or "ru"
    invited = await crud.invites_by_user(session, giveaway.id)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(t(lang, "csv.header").split("|"))
    yes = t(lang, "csv.yes")
    for p in await crud.list_participants(session, giveaway.id):
        writer.writerow([
            p.user_tg_id, f"@{p.username}" if p.username else "", ensure_utc(p.joined_at).strftime("%d.%m.%Y %H:%M"),
            yes if p.is_winner else "", invited.get(p.user_tg_id, 0) or "", p.ticket or "",
        ])
    return b"\xef\xbb\xbf" + out.getvalue().encode()
