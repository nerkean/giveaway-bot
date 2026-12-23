"""Экран прямого эфира. Открыт без Telegram: его показывают на стриме и смотрят с компьютера.

Здесь только то, что и так появится в канале: имена участников скрыты (live.masked), а победителей
сервер отдаёт лишь после начала показа. Ответ для всех одинаковый и живёт секунду, поэтому тысяча
зрителей нагружает базу так же, как один.
"""
import re
import time
from typing import Any

from aiohttp import web

from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, Mode
from bot.services import brand, live, play
from bot.services.antifraud import parse_giveaway_code
from bot.services.giveaway_post import prize_for, verify_link
from bot.utils.telegram import headline
from bot.utils.time import ensure_utc, utcnow
from bot.web.auth import json_error
from bot.web.limits import LIMITER

routes = web.RouteTableDef()

NAMES = 60  # столько имён хватает барабану
_cache: dict[int, tuple[float, dict[str, Any]]] = {}


async def _state(giveaway: Giveaway) -> dict[str, Any]:
    async with session_maker() as session:
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        count = await crud.count_participants(session, giveaway.id)
        winners = await crud.list_winners(session, giveaway.id)
        stage = live.phase(giveaway, len(winners))
        names = await crud.some_names(session, giveaway.id, NAMES)
        draw = await crud.get_draw(session, giveaway.id) if stage in ("draw", "show", "done") else None
    channel = channels.get(giveaway.channel_id)
    shown = stage in ("show", "done")
    task = giveaway.task or {}
    return {
        "title": headline(giveaway.text, 110), "channel": channel.title if channel else "", "lang": giveaway.lang or "ru",
        "phase": stage, "participants": count, "winners_count": giveaway.winners_count, "prizes": giveaway.prizes,
        "end_at": ensure_utc(giveaway.end_at).isoformat(), "show_at": ensure_utc(giveaway.show_at).isoformat() if giveaway.show_at else None,
        "timing": live.timing(len(winners)) if giveaway.show_at else None,
        "mode": giveaway.mode, "question": task.get("q"), "answer": task.get("answer") if shown and giveaway.mode == Mode.NUMBER else None,
        "names": [live.masked(name, user_id) for user_id, name in names],
        "winners": [{"name": f"@{w.username}" if w.username else f"ID {w.user_tg_id}", "place": w.place or number,
                     "prize": prize_for(giveaway, w.place or number), "guess": w.guess, "work": w.work,
                     "score": w.score if giveaway.mode != Mode.RANDOM else None}
                    for number, w in enumerate(winners, start=1)] if shown else [],
        "beacon": {"round": draw.beacon_round, "randomness": draw.randomness} if draw else None,
        "golden": giveaway.is_premium, "brand": brand.look_json(giveaway),
        "verify": verify_link(giveaway.id) if stage == "done" and play.is_over(giveaway) and draw else None,
    }


async def _load(request: web.Request) -> Giveaway | None:
    giveaway_id = parse_giveaway_code(request.match_info["code"])
    if giveaway_id is None:
        return None
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
    return giveaway if giveaway and giveaway.live and giveaway.message_id is not None else None


@routes.get("/live/{code}")
async def live_view(request: web.Request) -> web.Response:
    """v — случайная метка зрителя, чтобы посчитать, сколько людей смотрит."""
    giveaway_id = parse_giveaway_code(request.match_info["code"])
    cached = _cache.get(giveaway_id or 0)
    if cached is None or time.monotonic() - cached[0] > 1:
        giveaway = await _load(request)
        if giveaway is None:
            return json_error(404, "not found")
        cached = _cache[giveaway.id] = (time.monotonic(), await _state(giveaway))
        if len(_cache) > 200:
            _cache.pop(next(iter(_cache)))
    assert giveaway_id is not None
    hall = live.hall(giveaway_id)
    viewers = hall.enter(request.query.get("v", "")[:16])
    return web.json_response({**cached[1], "now": utcnow().isoformat(), "viewers": viewers, "paws": hall.paws},
                             headers={"Cache-Control": "no-store"})


@routes.post("/live/{code}/paw")
async def live_paw(request: web.Request) -> web.Response:
    """Лапки от зрителей: {n}. Летят на экран у всех."""
    giveaway_id, viewer = parse_giveaway_code(request.match_info["code"]), request.query.get("v", "")[:16]
    if giveaway_id is None or not re.fullmatch(r"\w{4,16}", viewer) or giveaway_id not in live._halls:
        return json_error(404, "not found")
    if not request.app[LIMITER].allow(f"paw:{viewer}", 1.0):
        return json_error(429, "slow down")
    try:
        number = (await request.json())["n"]
    except (ValueError, KeyError, TypeError):
        number = 1
    hall = live.hall(giveaway_id)
    hall.paws += min(10, max(1, number)) if type(number) is int else 1
    return web.json_response({"paws": hall.paws})
