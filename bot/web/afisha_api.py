"""API афиши и картинка с итогами по открытой ссылке."""
import logging
from collections.abc import Mapping
from typing import Any

from aiogram import Bot
from aiogram.types import User
from aiohttp import web
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant
from bot.i18n import t
from bot.services import brand
from bot.services.antifraud import client_ip, giveaway_code, parse_giveaway_code
from bot.services.card import SIZES, results_card
from bot.services.gifts import gift_for
from bot.services.notify import prize_code
from bot.utils.telegram import headline
from bot.utils.time import ensure_utc
from bot.web.auth import json_error
from bot.web.limits import LIMITER

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

NEWCOMER = {"held": 0, "prizes": 0, "got": 0}


def claimable(giveaway: Giveaway, person: Participant) -> bool:
    """Нужно ли победителю нажимать «Забираю!»: так просил организатор или его ждёт промокод."""
    return bool(giveaway.claim_hours or prize_code(giveaway, person.place) or gift_for(giveaway, person.place))


async def poster_json(
    session: AsyncSession, giveaway: Giveaway, participants: int, trust: Mapping[str, int] | None
) -> dict[str, Any]:
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)
    return {
        "code": giveaway_code(giveaway.id), "title": headline(giveaway.text, 90),
        "channel": channel.title if channel else "", "username": channel.username if channel else None,
        "participants": participants, "winners_count": giveaway.winners_count, "golden": giveaway.is_premium,
        "end_at": ensure_utc(giveaway.end_at).isoformat(), "created_at": ensure_utc(giveaway.created_at).isoformat(),
        "lang": giveaway.lang or "ru", "trust": trust, "mode": giveaway.mode, "brand": brand.look_json(giveaway),
    }


@routes.get("/api/afisha")
async def afisha_list(request: web.Request) -> web.Response:
    """Проверенные розыгрыши, которые идут прямо сейчас."""
    user: User = request["user"]
    async with session_maker() as session:
        items = await crud.list_afisha(session)
        sizes = await crud.count_participants_bulk(session, [g.id for g in items])
        trust = await crud.trust(session, list({g.owner_tg_id for g in items}))
        joined = await crud.joined_among(session, user.id, [g.id for g in items])
        rows = [{**await poster_json(session, g, sizes.get(g.id, 0), trust.get(g.owner_tg_id, NEWCOMER)), "joined": g.id in joined}
                for g in items]
    return web.json_response(rows)


# ---------------------------------------------------------------- картинка с итогами


def card_link(giveaway_id: int) -> str | None:
    """Открытый адрес картинки: по нему её забирает редактор сторис. Без адреса сервера картинки нет."""
    if not settings.public_url:
        return None
    return f"{settings.public_url.rstrip('/')}/card/{giveaway_code(giveaway_id)}"


async def draw_card(session: AsyncSession, bot: Bot, giveaway: Giveaway, kind: str) -> bytes | None:
    if giveaway.status != GiveawayStatus.FINISHED or giveaway.is_drawing:
        return None
    winners = await crud.list_winners(session, giveaway.id)
    if not winners:
        return None
    channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
    channel = channels.get(giveaway.channel_id)
    count = await crud.count_participants(session, giveaway.id)
    return await results_card(giveaway, channel.title if channel else "", winners, count, (await bot.me()).username or "", kind)


@routes.get("/card/{code}/{kind}.jpg")
async def card_picture(request: web.Request) -> web.Response:
    """Открыта всем, у кого есть ссылка: на картинке только то, что уже опубликовано в канале."""
    kind = request.match_info["kind"]
    ip = client_ip(request.headers.get(settings.client_ip_header), None) if settings.client_ip_header \
        else client_ip(request.remote, request.headers.get("X-Forwarded-For"))
    if not request.app[LIMITER].allow(f"card:{ip}", 3.0):
        return json_error(429, "too many requests")
    giveaway_id = parse_giveaway_code(request.match_info["code"])
    if giveaway_id is None or kind not in SIZES:
        return json_error(404, "not found")
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
        picture = await draw_card(session, request.app["bot"], giveaway, kind) if giveaway else None
    if picture is None:
        return json_error(404, t("en", "manage.not_found"))
    return web.Response(body=picture, content_type="image/jpeg", headers={"Cache-Control": "no-cache"})
