"""API совместных розыгрышей: приглашение партнёра и его статистика."""
from typing import Any

from aiogram import Bot
from aiogram.types import User
from aiohttp import web

from bot.database import crud
from bot.database import partners as db
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus
from bot.i18n import t
from bot.services import insight, team
from bot.services.antifraud import parse_partner_code
from bot.utils.telegram import post_link
from bot.utils.time import ensure_utc
from bot.web.auth import json_error

routes = web.RouteTableDef()


async def _load(request: web.Request) -> Giveaway | None:
    giveaway_id = parse_partner_code(request.match_info["code"])
    if giveaway_id is None:
        return None
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None or giveaway.status == GiveawayStatus.CANCELLED:
        return None
    return giveaway if giveaway.message_id is not None or giveaway.status == GiveawayStatus.GATHERING else None


@routes.get("/api/team/{code}")
async def team_view(request: web.Request) -> web.Response:
    user: User = request["user"]
    giveaway = await _load(request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "team.gone"))
    async with session_maker() as session:
        partners = await db.list_partners(session, giveaway.id)
        mine = next((p for p in partners if p.user_tg_id == user.id), None)
        own = giveaway.owner_tg_id == user.id
        if giveaway.status != GiveawayStatus.GATHERING and mine is None and not own:
            return json_error(404, t(request["lang"], "team.gone"))
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        connected = await crud.list_channels(session, user.id)
        busy = {*giveaway.required_channels, *(p.channel_id for p in partners)}
        owner = await crud.get_user(session, giveaway.owner_tg_id)
        started = giveaway.message_id is not None
        numbers: dict[str, Any] | None = None
        if mine and started:
            numbers = {**(await team.stats(session, giveaway))[mine.id], "participants": await crud.count_participants(session, giveaway.id),
                       "stages": {day: value[str(mine.channel_id)] for day, value in insight.stages(giveaway).items()
                                  if str(mine.channel_id) in value}}
    channel = channels.get(giveaway.channel_id)
    return web.json_response({
        "text": giveaway.text, "channel": channel.title if channel else "", "host": owner.first_name if owner else None, "own": own,
        "status": giveaway.status, "winners_count": giveaway.winners_count, "prizes": giveaway.prizes, "mode": giveaway.mode,
        "end_at": ensure_utc(giveaway.end_at).isoformat(), "tz": giveaway.tz, "golden": giveaway.is_premium,
        "partners": [{"title": p.title, "me": p.user_tg_id == user.id} for p in partners],
        "channels": [{"id": c.id, "title": c.title, "username": c.username, "busy": c.channel_id in busy} for c in connected],
        "room": team.room(giveaway, len(partners)) if giveaway.status == GiveawayStatus.GATHERING else 0,
        "me": {"title": mine.title, "post": mine.post,
               "post_url": post_link(mine.channel_id, mine.message_id, mine.username) if mine.message_id else None} if mine else None,
        "stats": numbers,
    })


@routes.post("/api/team/{code}")
async def team_join(request: web.Request) -> web.Response:
    """{ch: id канала, post: публиковать ли у себя} — согласиться участвовать."""
    user: User = request["user"]
    lang = request["lang"]
    bot: Bot = request.app["bot"]
    giveaway = await _load(request)
    if giveaway is None:
        return json_error(404, t(lang, "team.gone"))
    try:
        body = await request.json()
        channel_id, post = body["ch"], body.get("post") is not False
    except (ValueError, KeyError, TypeError, AttributeError):
        return json_error(400, t(lang, "wa.bad_data"))
    if giveaway.owner_tg_id == user.id:
        return json_error(409, t(lang, "team.yourself"))
    async with session_maker() as session:
        await crud.upsert_user(session, user.id, user.username, user.first_name)
        channel = await crud.get_channel(session, user.id, channel_id) if type(channel_id) is int else None
        if channel is None:
            return json_error(404, t(lang, "channels.not_found"))
        try:
            await team.join(bot, session, giveaway, channel, post=post)
        except team.TeamError as error:
            return json_error(409, t(lang, str(error)))
    return web.json_response({"ok": True}, status=201)


@routes.delete("/api/team/{code}")
async def team_leave(request: web.Request) -> web.Response:
    lang = request["lang"]
    giveaway = await _load(request)
    if giveaway is None:
        return json_error(404, t(lang, "team.gone"))
    async with session_maker() as session:
        done = await team.leave(request.app["bot"], session, giveaway, user_id=request["user"].id)
    return web.json_response({"ok": True}) if done else json_error(409, t(lang, "team.closed"))
