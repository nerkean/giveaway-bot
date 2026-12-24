"""Панель владельца: цифры бота, оплаты с возвратом, ошибки и проверка афиши. Только для ADMIN_IDS."""
import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta
from functools import wraps
from typing import Any

from aiogram.exceptions import TelegramAPIError
from aiohttp import web
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import backup_password, settings
from bot.database import crud, flags, growth
from bot.database.engine import session_maker
from bot.database.models import (
    ErrorNote,
    Giveaway,
    GiveawayStatus,
    GoldLink,
    Participant,
    Payment,
    PayStatus,
    User,
)
from bot.i18n import t
from bot.services import afisha, backup, billing, gifts, presents
from bot.services.antifraud import giveaway_code
from bot.services.giveaway_post import app_link
from bot.utils.telegram import post_link
from bot.utils.time import ensure_utc, utcnow
from bot.web.afisha_api import NEWCOMER
from bot.web.auth import json_error

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

STARTED = utcnow()  # с какого времени бот работает без перезапуска
DAYS = 30
PAGE = 30

Handler = Callable[[web.Request], Awaitable[web.Response]]


def admin_only(handler: Handler) -> Handler:
    """Для остальных этих адресов как будто нет."""

    @wraps(handler)
    async def guarded(request: web.Request) -> web.Response:
        if request["user"].id not in settings.admin_ids:
            return json_error(404, "not found")
        return await handler(request)

    return guarded


async def _stars(session: AsyncSession, *where: Any) -> int:
    return int(await session.scalar(select(func.coalesce(func.sum(Payment.stars), 0)).where(*where)) or 0)


@routes.get("/api/admin")
@admin_only
async def overview(request: web.Request) -> web.Response:
    """Главные цифры и три графика за месяц по дням. tz — смещение пояса в минутах, как у getTimezoneOffset."""
    try:
        offset = timedelta(minutes=max(-840, min(840, int(request.query.get("tz", 0)))))
    except ValueError:
        return json_error(400, "bad tz")
    now = utcnow()
    week, month = now - timedelta(days=7), now - timedelta(days=DAYS)
    midnight = (now - offset).replace(hour=0, minute=0, second=0, microsecond=0) + offset  # местная полночь в UTC
    edges = [midnight + timedelta(days=i) for i in range(1 - DAYS, 2)]
    kept = Payment.status != PayStatus.REFUNDED
    published = Giveaway.message_id.is_not(None)
    async with session_maker() as session:
        data = {
            "started": STARTED.isoformat(),
            "people": {"total": await crud.count_rows(session, User.id),
                       "week": await crud.count_rows(session, User.id, User.created_at >= week)},
            "giveaways": {"total": await crud.count_rows(session, Giveaway.id, published),
                          "week": await crud.count_rows(session, Giveaway.id, published, Giveaway.created_at >= week),
                          "active": await crud.count_rows(session, Giveaway.id, Giveaway.status == GiveawayStatus.ACTIVE),
                          "scheduled": await crud.count_rows(session, Giveaway.id, Giveaway.status == GiveawayStatus.SCHEDULED)},
            "joins": {"total": await crud.count_rows(session, Participant.id),
                      "week": await crud.count_rows(session, Participant.id, Participant.joined_at >= week)},
            "stars": {"total": await _stars(session, kept), "month": await _stars(session, kept, Payment.created_at >= month),
                      "refunded": await _stars(session, ~kept)},
            "golden": {
                # «Свои чернила» включают золотой месяц, поэтому тоже считаются подпиской
                "subs": await crud.count_rows(session, User.id, or_(User.brand_until > now, and_(
                    User.is_premium.is_(True), or_(User.premium_until.is_(None), User.premium_until > now)))),
                "brand": await crud.count_rows(session, User.id, User.brand_until > now),
                "credits": await crud.count_rows(session, Payment.id, Payment.kind == billing.POST, Payment.status == PayStatus.PAID)},
            "days": [ensure_utc(day).isoformat() for day in edges[:-1]],
            "series": {
                "stars": await crud.sum_by_period(session, Payment.created_at, edges, Payment.stars, kept),
                "people": await crud.sum_by_period(session, User.created_at, edges),
                "joins": await crud.sum_by_period(session, Participant.joined_at, edges)},
            "backup": {"at": ensure_utc(last.made_at).isoformat(), "size": last.size} if (last := await backup.last_copy(session)) else None,
            "backup_locked": bool(backup_password()),
            "year": {"open": await flags.is_on(session, flags.YEAR), "prices": [settings.price_year, settings.price_brand_year]},
            "path": {name: await growth.path(session, since, settings.admin_ids) for name, since in (("week", week), ("month", month), ("all", None))},
            "review": len(await crud.list_to_review(session)),
            "errors": await crud.count_rows(session, ErrorNote.id, ErrorNote.last_at >= week),
            "owed": await gifts.owed_stars(session),  # столько звёзд нельзя выводить: они ждут победителей
            "gifts": {"ready": settings.gifts_enabled and bool(settings.public_url), "open": await flags.is_on(session, flags.GIFTS)},
        }
    try:
        data["balance"] = (await request.app["bot"].get_my_star_balance()).amount
    except TelegramAPIError as error:
        logger.info("Cannot read the star balance: %s", error)
        data["balance"] = None
    return web.json_response(data)


@routes.post("/api/admin/gifts")
@admin_only
async def open_gifts(request: web.Request) -> web.Response:
    """{on} — подарки Telegram для всех организаторов. До этого их видят только администраторы."""
    try:
        on = (await request.json())["on"] is True
    except (ValueError, KeyError, TypeError):
        return json_error(400, "bad request")
    async with session_maker() as session:
        await flags.turn(session, flags.GIFTS, on=on)
    logger.info("Telegram gifts are %s for everyone", "on" if on else "off")
    return web.json_response({"ok": True})


@routes.post("/api/admin/year")
@admin_only
async def open_years(request: web.Request) -> web.Response:
    """{on} — продажа тарифов на год. До этого их видят только администраторы."""
    try:
        on = (await request.json())["on"] is True
    except (ValueError, KeyError, TypeError):
        return json_error(400, "bad request")
    async with session_maker() as session:
        await flags.turn(session, flags.YEAR, on=on)
    logger.info("Yearly plans are %s for everyone", "on" if on else "off")
    return web.json_response({"ok": True})


@routes.post("/api/admin/backup")
@admin_only
async def make_backup(request: web.Request) -> web.Response:
    """Прислать копию базы сейчас, не дожидаясь ночи."""
    try:
        copy = await backup.send(request.app["bot"], asked=True)
    except backup.BadCopy as error:
        return json_error(502, t(request["lang"], str(error)))
    return web.json_response({"at": ensure_utc(copy.made_at).isoformat(), "size": copy.size})


@routes.get("/api/admin/links")
@admin_only
async def links(request: web.Request) -> web.Response:
    """Подарочные ссылки и что было с людьми, которые их открыли."""
    async with session_maker() as session:
        items = await presents.summary(session, settings.admin_ids)
    for item in items:
        item["url"] = await app_link(request.app["bot"], presents.param(item.pop("code")))
    return web.json_response(items)


@routes.post("/api/admin/links")
@admin_only
async def create_link(request: web.Request) -> web.Response:
    """{name — кому или откуда, places — скольким людям}."""
    try:
        body = await request.json()
        name, places = " ".join(str(body["name"]).split())[:60], body["places"]
    except (ValueError, KeyError, TypeError):
        return json_error(400, t(request["lang"], "wa.bad_data"))
    if not name or type(places) is not int or not 1 <= places <= presents.MAX_PLACES:
        return json_error(400, t(request["lang"], "wa.bad_data"))
    async with session_maker() as session:
        link = await presents.create(session, name, places)
    return web.json_response({"id": link.id, "url": await app_link(request.app["bot"], presents.param(link.code))}, status=201)


@routes.post("/api/admin/links/{lid}")
@admin_only
async def close_link(request: web.Request) -> web.Response:
    """{closed} — закрыть ссылку или открыть снова. Забранные подарки остаются у людей."""
    lid = request.match_info["lid"]
    try:
        closed = (await request.json())["closed"] is True
    except (ValueError, KeyError, TypeError):
        return json_error(400, "bad request")
    async with session_maker() as session:
        link = await session.get(GoldLink, int(lid)) if lid.isdecimal() and len(lid) < 10 else None
        if link is None:
            return json_error(404, "not found")
        link.closed = closed
        await session.commit()
    return web.json_response({"ok": True})


@routes.get("/api/admin/payments")
@admin_only
async def payments(request: web.Request) -> web.Response:
    try:
        offset = max(int(request.query.get("offset", 0)), 0)
    except ValueError:
        return json_error(400, "bad paging")
    async with session_maker() as session:
        total = await crud.count_rows(session, Payment.id)
        rows = (await session.execute(
            select(Payment, User).outerjoin(User, User.tg_id == Payment.user_tg_id)
            .order_by(Payment.id.desc()).offset(offset).limit(PAGE))).all()
    return web.json_response({"total": total, "items": [{
        "id": p.id, "kind": p.kind, "stars": p.stars, "status": p.status, "date": ensure_utc(p.created_at).isoformat(),
        "giveaway": p.giveaway_id, "user_id": p.user_tg_id, "username": user.username if user else None,
        "name": user.first_name if user else None,
    } for p, user in rows]})


@routes.post("/api/admin/payments/{pid}/refund")
@admin_only
async def refund(request: web.Request) -> web.Response:
    """Возврат любой оплаты — то же, что команда /refund. Подписка при этом сразу заканчивается."""
    lang, pid = request["lang"], request.match_info["pid"]
    async with session_maker() as session:
        payment = await session.get(Payment, int(pid)) if pid.isdecimal() and len(pid) < 10 else None
        key = await billing.refund_by_admin(request.app["bot"], session, payment.charge_id) if payment else "pay.admin_unknown"
    if key != "pay.admin_done":
        return json_error(409, t(lang, key))
    logger.info("Payment #%s is refunded from the panel", pid)
    return web.json_response({"ok": True})


@routes.get("/api/admin/errors")
@admin_only
async def errors(request: web.Request) -> web.Response:
    async with session_maker() as session:
        items = await crud.list_errors(session)
    return web.json_response([{"source": e.source, "text": e.text, "count": e.count,
                               "first_at": ensure_utc(e.first_at).isoformat(), "last_at": ensure_utc(e.last_at).isoformat()}
                              for e in items])


@routes.delete("/api/admin/errors")
@admin_only
async def forget_errors(request: web.Request) -> web.Response:
    async with session_maker() as session:
        await crud.clear_errors(session)
    return web.json_response({"ok": True})


@routes.get("/api/admin/review")
@admin_only
async def review(request: web.Request) -> web.Response:
    """Кто просится в афишу и на кого пожаловались."""
    async with session_maker() as session:
        items = await crud.list_to_review(session)
        sizes = await crud.count_participants_bulk(session, [g.id for g in items])
        reports = await crud.reports_by_giveaway(session, [g.id for g in items])
        trust = await crud.trust(session, list({g.owner_tg_id for g in items}))
        rows = []
        for g in items:
            channels = await crud.get_channels_by_chat_ids(session, g.owner_tg_id, [g.channel_id])
            channel, owner = channels.get(g.channel_id), await crud.get_user(session, g.owner_tg_id)
            assert g.message_id is not None
            rows.append({
                "id": g.id, "code": giveaway_code(g.id), "text": g.text, "listed": g.listed, "golden": g.is_premium,
                "channel": channel.title if channel else str(g.channel_id),
                "post_url": post_link(g.channel_id, g.message_id, channel.username if channel else None),
                "owner": {"id": g.owner_tg_id, "username": owner.username if owner else None, "name": owner.first_name if owner else None},
                "participants": sizes.get(g.id, 0), "end_at": ensure_utc(g.end_at).isoformat(),
                "reports": reports.get(g.id, {}), "trust": trust.get(g.owner_tg_id, NEWCOMER),
            })
    return web.json_response(rows)


@routes.post("/api/admin/review/{gid}")
@admin_only
async def decide(request: web.Request) -> web.Response:
    lang, gid = request["lang"], request.match_info["gid"]
    try:
        approve = (await request.json())["ok"] is True
    except (ValueError, KeyError, TypeError):
        return json_error(400, t(lang, "wa.bad_data"))
    done = await afisha.decide(request.app["bot"], int(gid), approve=approve) if gid.isdecimal() and len(gid) < 10 else None
    return web.json_response({"ok": True}) if done else json_error(409, t(lang, "afisha.too_late"))
