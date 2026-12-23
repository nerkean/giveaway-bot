"""Советник: смотрит на прошлые розыгрыши организатора и говорит, что повторить, а что поменять.

Никаких догадок: каждый совет опирается на числа, и вместе с ним приходит, на скольких розыгрышах он построен.
Пока своих данных мало, время берём по всем розыгрышам бота (без имён), и это прямо сказано.
Тексты советов — в приложении (webapp/studio.js), здесь только ключи и числа.
"""
from collections.abc import Sequence
from datetime import datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import crud
from bot.database.models import Giveaway, GiveawayStatus, Mode, Participant
from bot.services import insight
from bot.utils.telegram import headline
from bot.utils.time import ensure_utc, utcnow, zone

LAST = 20  # столько последних розыгрышей смотрим
MIN_CROWD = 5  # в меньших случайность важнее закономерностей
MIN_JOINS = 30  # столько вступлений нужно, чтобы говорить о лучшем времени
COMMON_JOINS, COMMON_OWNERS = 300, 5  # то же для общей картины по боту
DAYS = (1, 2, 3, 5, 7)
ENOUGH = 0.85  # срок, за который приходит такая доля участников


def best_time(moments: Sequence[datetime], tz: str) -> dict[str, Any] | None:
    """Самый людный день недели и двухчасовой отрезок по часам организатора."""
    if not moments:
        return None
    local = [ensure_utc(moment).astimezone(zone(tz)) for moment in moments]
    days = [0] * 7
    for moment in local:
        days[moment.weekday()] += 1
    day = max(range(7), key=lambda i: days[i])
    hours = [0] * 24
    for moment in local:
        hours[moment.hour] += 1
    start = max(range(24), key=lambda h: hours[h] + hours[(h + 1) % 24])
    share = (hours[start] + hours[(start + 1) % 24]) / len(local)
    return {"weekday": day, "hour": start, "share": round(share * 100), "joins": len(local)}


def next_moment(weekday: int, hour: int, tz: str) -> datetime:
    """Ближайший такой день и час, не раньше чем через полчаса."""
    now = utcnow().astimezone(zone(tz))
    moment = now.replace(hour=hour, minute=0, second=0, microsecond=0) + timedelta(days=(weekday - now.weekday()) % 7)
    if moment < now + timedelta(minutes=30):
        moment += timedelta(days=7)
    return ensure_utc(moment)


def best_length(rows: Sequence[tuple[datetime, datetime, Sequence[datetime]]]) -> dict[str, Any] | None:
    """rows — (начало, конец, вступления). За сколько дней приходит почти вся аудитория."""
    long = [(start, joins) for start, end, joins in rows if end - start >= timedelta(days=2.5) and joins]
    if len(long) < 2:
        return None
    for days in DAYS:
        share = median(sum(join - start <= timedelta(days=days) for join in joins) / len(joins) for start, joins in long)
        if share >= ENOUGH:
            return {"days": days, "share": round(share * 100), "based": len(long)}
    return None


def compare(groups: tuple[Sequence[float], Sequence[float]], least: int = 2, gap: float = 1.15) -> float | None:
    """Во сколько раз первая группа лучше второй. None — данных мало или разница невелика."""
    with_, without = groups
    if len(with_) < least or len(without) < least or not median(without):
        return None
    ratio = median(with_) / median(without)
    return round(ratio, 2) if ratio >= gap or ratio <= 1 / gap else None


async def _joins(session: AsyncSession, giveaway_ids: Sequence[int]) -> dict[int, list[datetime]]:
    result: dict[int, list[datetime]] = {gid: [] for gid in giveaway_ids}
    if giveaway_ids:
        for gid, at in (await session.execute(select(Participant.giveaway_id, Participant.joined_at).where(
                Participant.giveaway_id.in_(giveaway_ids)))).all():
            result[gid].append(ensure_utc(at))
    return result


async def _common_time(session: AsyncSession, tz: str) -> dict[str, Any] | None:
    since = utcnow() - timedelta(days=60)
    owners = await session.scalar(select(func.count(func.distinct(Giveaway.owner_tg_id))).join(
        Participant, Participant.giveaway_id == Giveaway.id).where(Participant.joined_at > since))
    if not owners or owners < COMMON_OWNERS:
        return None
    moments = list(await session.scalars(select(Participant.joined_at).where(
        Participant.joined_at > since).order_by(Participant.id.desc()).limit(5000)))
    return best_time(moments, tz) if len(moments) >= COMMON_JOINS else None


def _conversion(data: dict[str, Any]) -> float | None:
    return data["ready"] / data["opened"] if data["opened"] >= 20 else None


async def advise(session: AsyncSession, owner_tg_id: int, tz: str) -> dict[str, Any]:
    """{based, joins, tips: [{key, …числа}], preset: {publish_at, hour, days}}."""
    items = [g for g in await crud.list_owner_giveaways(session, owner_tg_id, limit=LAST + 10)
             if g.status in (GiveawayStatus.FINISHED, GiveawayStatus.ACTIVE)]
    done = [g for g in items if g.status == GiveawayStatus.FINISHED][:LAST]
    joins = await _joins(session, [g.id for g in items])
    known = [g for g in done if len(joins[g.id]) >= MIN_CROWD]
    size = {g.id: len(joins[g.id]) for g in known}
    everyone = [at for moments in joins.values() for at in moments]
    tips: list[dict[str, Any]] = []
    preset: dict[str, Any] = {}

    time = best_time(everyone, tz) if len(everyone) >= MIN_JOINS else None
    common = None if time else await _common_time(session, tz)
    if when := time or common:
        # Пост должен успеть попасться на глаза до самого людного времени.
        hour, day = (when["hour"] - 1) % 24, when["weekday"] if when["hour"] else (when["weekday"] - 1) % 7
        tips.append({"key": "when", **when, "publish": hour, "common": common is not None})
        preset.update(publish_at=next_moment(day, hour, tz).isoformat(), hour=hour)

    if length := best_length([(ensure_utc(g.created_at), ensure_utc(g.closed_at or g.end_at), joins[g.id]) for g in known]):
        tips.append({"key": "length", **length})
        preset["days"] = length["days"]

    if len(known) >= 3:
        best = max(known, key=lambda g: size[g.id])
        usual = median(size[g.id] for g in known if g.id != best.id)
        if usual and size[best.id] >= usual * 1.25:
            tips.append({"key": "prize", "title": (best.prizes or [headline(best.text, 60)])[0], "people": size[best.id],
                         "usual": round(usual), "id": best.id, "based": len(known)})

    data = {g.id: await insight.collect(session, g) for g in known}
    few = [c for g in known if len(g.required_channels) <= 2 and (c := _conversion(data[g.id])) is not None]
    many = [c for g in known if len(g.required_channels) > 2 and (c := _conversion(data[g.id])) is not None]
    if (ratio := compare((few, many), least=1)) and ratio > 1:
        tips.append({"key": "channels", "few": round(median(few) * 100), "many": round(median(many) * 100), "based": len(few) + len(many)})

    for key, chosen in (("friends", lambda g: g.friends), ("play", lambda g: g.mode != Mode.RANDOM or bool(g.instant)),
                        ("live", lambda g: g.live)):
        ratio = compare(([size[g.id] for g in known if chosen(g)], [size[g.id] for g in known if not chosen(g)]))
        if ratio and ratio > 1:
            tips.append({"key": key, "ratio": ratio, "based": len(known)})

    stayed = [(checked, left) for g in known for checked, left in insight.stages(g).get("7", {}).values()]
    if (checked := sum(c for c, _ in stayed)) >= 20:
        tips.append({"key": "stay", "percent": round(sum(left for _, left in stayed) / checked * 100), "checked": checked})

    if done and not any(g.status == GiveawayStatus.ACTIVE for g in items):
        rest = (utcnow() - ensure_utc(done[0].closed_at or done[0].end_at)).days
        if rest >= 14:
            tips.append({"key": "pause", "days": rest})
    return {"based": len(known), "joins": len(everyone), "tips": tips, "preset": preset or None}
