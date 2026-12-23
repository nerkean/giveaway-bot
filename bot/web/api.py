"""JSON API для Mini App. Каждый запрос уже прошёл проверку подписи (см. auth.py)."""
import html
import json
import logging
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, User
from aiohttp import BodyPartReader, web
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Participant, PayStatus
from bot.i18n import t
from bot.keyboards.inline import pick_channel_button, pick_chat_kb
from bot.services import billing, insight
from bot.services import scheduler as gw_scheduler
from bot.services.antifraud import Protection, Reason, giveaway_code
from bot.services.giveaway_flow import (
    MAX_DURATION,
    MIN_DURATION,
    FormError,
    PublishError,
    erase_user,
    publish_giveaway,
    required_chat_ids,
    text_limit,
    validate_form,
)
from bot.services.giveaway_post import (
    counter_updater,
    edit_post,
    join_markup,
    render_post,
    resolve_channel_refs,
    verify_link,
)
from bot.services.golden import participants_csv
from bot.utils.html_sanitize import sanitize_telegram_html
from bot.utils.telegram import headline, post_link, visible_len, visible_text
from bot.utils.time import ensure_utc, fmt_dt, utcnow
from bot.web.auth import json_error

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
TIMELINE_BUCKETS = 12


# ---------------------------------------------------------------- helpers


def _user(request: web.Request) -> User:
    return request["user"]


def _bot(request: web.Request) -> Bot:
    return request.app["bot"]


def _iso(value: datetime | None) -> str | None:
    return ensure_utc(value).isoformat() if value else None


async def _own_giveaway(session: AsyncSession, request: web.Request) -> Giveaway | None:
    try:
        giveaway_id = int(request.match_info["gid"])
    except ValueError:
        return None
    giveaway = await crud.get_giveaway(session, giveaway_id)
    if giveaway is None or giveaway.owner_tg_id != _user(request).id or giveaway.message_id is None:
        return None
    return giveaway


def _participant_json(p: Participant) -> dict[str, Any]:
    return {"user_id": p.user_tg_id, "username": p.username, "joined_at": _iso(p.joined_at), "is_winner": p.is_winner,
            "flagged": p.similar_to is not None}


async def _timeline(session: AsyncSession, giveaway: Giveaway) -> dict[str, Any]:
    """Число вступивших по равным отрезкам времени — для графика на странице розыгрыша."""
    start, now, end = ensure_utc(giveaway.created_at), utcnow(), ensure_utc(giveaway.end_at)
    if giveaway.status == GiveawayStatus.ACTIVE:
        end = min(now, end)
    step = max(end - start, timedelta(minutes=1)) / TIMELINE_BUCKETS
    edges = [start + step * i for i in range(TIMELINE_BUCKETS + 1)]
    # Крайние отрезки захватывают и тех, кто оказался чуть раньше начала или позже конца.
    counted = [start - timedelta(days=1), *edges[1:-1], max(edges[-1], now) + timedelta(seconds=1)]
    return {"start": _iso(start), "end": _iso(edges[-1]),
            "buckets": await crud.count_joins(session, counted, giveaway_id=giveaway.id)}


async def _giveaway_json(
    session: AsyncSession, bot: Bot, giveaway: Giveaway, participants: int, *, full: bool = False
) -> dict[str, Any]:
    channels = await crud.get_channels_by_chat_ids(
        session, giveaway.owner_tg_id, [giveaway.channel_id, *giveaway.required_channels]
    )
    channel = channels.get(giveaway.channel_id)
    data: dict[str, Any] = {
        "id": giveaway.id,
        "status": giveaway.status,
        "preview": headline(giveaway.text),
        "channel": {"title": channel.title if channel else str(giveaway.channel_id), "username": channel.username if channel else None},
        "participants": participants,
        "winners_count": giveaway.winners_count,
        "end_at": _iso(giveaway.end_at),
        "created_at": _iso(giveaway.created_at),
        "has_photo": bool(giveaway.photo_file_id),
        "drawing": giveaway.is_drawing,
        "premium": giveaway.is_premium,
        "post_url": post_link(giveaway.channel_id, giveaway.message_id, channel.username if channel else None)
        if giveaway.message_id else None,
    }
    if full:
        winners = await crud.list_winners(session, giveaway.id)
        blocked, flagged = await crud.protection_counts(session, giveaway.id)
        data.update({
            "text": giveaway.text,
            "required": [
                {"title": channels[c].title if c in channels else str(c), "username": channels[c].username if c in channels else None}
                for c in giveaway.required_channels
            ],
            # для «Повторить»: те же каналы, если они ещё подключены
            "channel_id": channels[giveaway.channel_id].id if giveaway.channel_id in channels else None,
            "required_ids": [channels[c].id for c in giveaway.required_channels if c in channels],
            "winners": [_participant_json(w) for w in winners],
            "verify": verify_link(giveaway.id)
            if not giveaway.is_drawing and await crud.has_draw(session, giveaway.id) else None,
            "timeline": await _timeline(session, giveaway),
            "protection": giveaway.protection,
            "options": {"bt": giveaway.button_text or "", "bs": giveaway.button_style or "", "rm": giveaway.remind_before or 0,
                        "fr": giveaway.friends},
            "blocked": blocked,
            "flagged": flagged,
            "text_limit": text_limit(bool(giveaway.photo_file_id)),
        })
    return data


# ---------------------------------------------------------------- profile & channels


@routes.get("/api/me")
async def me(request: web.Request) -> web.Response:
    user, bot = _user(request), _bot(request)
    async with session_maker() as session:
        # Участник, пришедший из канала (?guest=1), боту ещё не писал: в базу для рассылки его не добавляем.
        if request.query.get("guest"):
            db_user = await crud.get_user(session, user.id)
        else:
            db_user = await crud.upsert_user(session, user.id, user.username, user.first_name)
        credits = len(await billing.list_credits(session, user.id))
    bot_username = (await bot.me()).username or ""
    premium = bool(db_user and db_user.has_active_premium)
    return web.json_response({
        "user": {"id": user.id, "first_name": user.first_name},
        "lang": request["lang"],
        "premium": premium,
        "limit": 0 if premium else settings.free_required_channels_limit,
        "max_winners": settings.max_winners,
        "bot": bot_username,
        "signature": not premium,
        "credits": credits,
        "tour": bool(db_user and not db_user.tour_seen),
        "support": settings.support_contact,
        "prices": {"post": settings.price_post, "sub": settings.price_subscription},
        "text_limit": text_limit(False),
        "caption_limit": text_limit(True),
        "protection": bool(settings.public_url),
    })


@routes.post("/api/me/tour")
async def tour_seen(request: web.Request) -> web.Response:
    async with session_maker() as session:
        await crud.mark_tour_seen(session, _user(request).id)
    return web.json_response({"ok": True})


@routes.delete("/api/me")
async def delete_me(request: web.Request) -> web.Response:
    """«Удалить мои данные»."""
    async with session_maker() as session:
        try:
            if not await erase_user(_bot(request), session, _user(request).id):
                return json_error(409, t(request["lang"], "privacy.active"))
        except billing.BillingError as error:
            return json_error(409, t(request["lang"], str(error)))
    return web.json_response({"ok": True})


@routes.get("/api/channels")
async def channels_list(request: web.Request) -> web.Response:
    async with session_maker() as session:
        channels = await crud.list_channels(session, _user(request).id)
    return web.json_response([{"id": c.id, "title": c.title, "username": c.username} for c in channels])


@routes.post("/api/channels/pick")
async def channels_pick(request: web.Request) -> web.Response:
    """Системный выбор канала. Возвращает id кнопки для WebApp.requestChat, а с ?chat=1 (или если
    подготовить её не вышло) присылает кнопки выбора в чат. Ответ Telegram ловит on_chat_shared."""
    bot, user, lang = _bot(request), _user(request), request["lang"]
    if not request.query.get("chat"):
        try:
            prepared = await bot.save_prepared_keyboard_button(user.id, pick_channel_button(lang))
            return web.json_response({"id": prepared.id})
        except TelegramAPIError as error:
            logger.warning("Cannot prepare the channel picker: %s", error)
    try:
        await bot.send_message(user.id, t(lang, "channels.pick"), reply_markup=pick_chat_kb(lang))
    except TelegramAPIError as error:
        logger.info("Cannot send the channel picker: %s", error)
        return json_error(409, t(lang, "api.start_first"))
    return web.json_response({"id": None})


@routes.delete("/api/channels/{cid}")
async def channels_delete(request: web.Request) -> web.Response:
    try:
        channel_id = int(request.match_info["cid"])
    except ValueError:
        return json_error(404, "not found")
    async with session_maker() as session:
        deleted = await crud.delete_channel(session, _user(request).id, channel_id)
    return web.json_response({"ok": True}) if deleted else json_error(404, t(request["lang"], "channels.not_found"))


# ---------------------------------------------------------------- giveaways


@routes.get("/api/giveaways")
async def giveaways_list(request: web.Request) -> web.Response:
    bot = _bot(request)
    async with session_maker() as session:
        giveaways = await crud.list_owner_giveaways(session, _user(request).id, limit=50)
        counts = await crud.count_participants_bulk(session, [g.id for g in giveaways])
        winners = await crud.winners_by_giveaway(session, [g.id for g in giveaways])
        items = [
            {**await _giveaway_json(session, bot, g, counts.get(g.id, 0)),
             "winners": [_participant_json(w) for w in winners.get(g.id, [])[:5]]}
            for g in giveaways
        ]
    return web.json_response(items)


@routes.get("/api/home")
async def home(request: web.Request) -> web.Response:
    """Главная: участники за неделю по дням и розыгрыши, где участвует сам человек.

    tz — смещение часового пояса в минутах (как getTimezoneOffset), чтобы дни совпадали с местными.
    """
    user = _user(request)
    try:
        offset = timedelta(minutes=max(-840, min(840, int(request.query.get("tz", 0)))))
    except ValueError:
        return json_error(400, "bad tz")
    now = utcnow()
    midnight = (now - offset).replace(hour=0, minute=0, second=0, microsecond=0) + offset  # местная полночь в UTC
    days = [midnight + timedelta(days=i) for i in range(-6, 2)]
    async with session_maker() as session:
        week = await crud.count_joins(session, days, owner_tg_id=user.id)
        joined = await crud.list_joined(session, user.id, now - timedelta(days=7))
        rows = []
        for giveaway, won in joined:
            channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
            channel = channels.get(giveaway.channel_id)
            rows.append({
                "code": giveaway_code(giveaway.id), "preview": headline(giveaway.text, 80), "status": giveaway.status,
                "end_at": _iso(giveaway.end_at), "won": won, "premium": giveaway.is_premium, "channel": channel.title if channel else "",
            })
    return web.json_response({"week": week, "joined": rows})


@routes.get("/api/giveaways/{gid}")
async def giveaway_detail(request: web.Request) -> web.Response:
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(request["lang"], "manage.not_found"))
        count = await crud.count_participants(session, giveaway.id)
        return web.json_response(await _giveaway_json(session, _bot(request), giveaway, count, full=True))


@routes.get("/api/giveaways/{gid}/participants")
async def giveaway_participants(request: web.Request) -> web.Response:
    try:
        offset = max(int(request.query.get("offset", 0)), 0)
        limit = min(max(int(request.query.get("limit", 50)), 1), 100)
    except ValueError:
        return json_error(400, "bad paging")
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(request["lang"], "manage.not_found"))
        items, total = await crud.search_participants(session, giveaway.id, request.query.get("q"), offset, limit)
    return web.json_response({"items": [_participant_json(p) for p in items], "total": total})


@routes.post("/api/giveaways")
async def giveaway_create(request: web.Request) -> web.Response:
    """Создание и публикация. JSON-тело {v,ch,t,r,w,e} или multipart: поле form (JSON) + photo (файл)."""
    lang, user, bot = request["lang"], _user(request), _bot(request)
    photo: BufferedInputFile | None = None
    if request.content_type.startswith("multipart/"):
        form_raw: str | None = None
        reader = await request.multipart()
        while True:
            part = await reader.next()
            if part is None:
                break
            if not isinstance(part, BodyPartReader):
                continue
            if part.name == "form":
                form_raw = (await part.read(decode=True)).decode()
            elif part.name == "photo":
                ctype = part.headers.get("Content-Type", "")
                if ctype not in PHOTO_TYPES:
                    return json_error(400, t(lang, "api.bad_photo"))
                data = await part.read(decode=False)
                if len(data) > MAX_PHOTO_BYTES:
                    return json_error(400, t(lang, "api.photo_too_big"))
                photo = BufferedInputFile(bytes(data), filename=part.filename or "photo.jpg")
        try:
            payload = json.loads(form_raw or "")
        except ValueError:
            return json_error(400, t(lang, "wa.bad_data"))
    else:
        try:
            payload = await request.json()
        except ValueError:
            return json_error(400, t(lang, "wa.bad_data"))

    async with session_maker() as session:
        # «Повторить» розыгрыш: фото берём из прошлого, если он принадлежит этому же человеку.
        reused: str | None = None
        source = payload.get("pf") if isinstance(payload, dict) else None
        if photo is None and type(source) is int:
            previous = await crud.get_giveaway(session, source)
            if previous and previous.owner_tg_id == user.id:
                reused = previous.photo_file_id
        try:
            premium = isinstance(payload, dict) and payload.get("pm") is True
            form = await validate_form(
                payload, session, user.id, lang, with_photo=bool(photo or reused), premium=premium)
        except FormError as error:
            return json_error(400, str(error))
        await crud.upsert_user(session, user.id, user.username, user.first_name)
        required = await required_chat_ids(session, user.id, form.required_db_ids)
        publish = partial(
            publish_giveaway, bot, session,
            owner_tg_id=user.id, lang=lang, channel_chat_id=form.channel.channel_id, text=form.text,
            winners=form.winners, end_at=form.end_at, required=required, photo=photo or reused,
            protection=form.protection, options=form.options,
        )
        try:
            if premium:
                async with billing.premium_for_one(session, user.id) as hold:
                    giveaway = await publish(hold=hold)
            else:
                giveaway = await publish()
        except PublishError as error:
            text = t(lang, "create.publish_failed", error=html.escape(str(error)))
            return json_error(502, text + (t(lang, "pay.kept") if premium else ""))
        except billing.BillingError as error:
            return json_error(402, t(lang, str(error)))
        return web.json_response(await _giveaway_json(session, bot, giveaway, 0), status=201)


@routes.get("/api/giveaways/{gid}/photo")
async def giveaway_photo(request: web.Request) -> web.Response:
    """Фото розыгрыша для «Повторить». Файл хранит Telegram, отдаём его только владельцу."""
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
    if giveaway is None or not giveaway.photo_file_id:
        return json_error(404, t(request["lang"], "manage.not_found"))
    try:
        data = await _bot(request).download(giveaway.photo_file_id)
    except TelegramAPIError as error:
        logger.info("Cannot download a photo: %s", error)
        return json_error(502, "photo")
    return web.Response(body=data.read() if data else b"", content_type="image/jpeg")


@routes.patch("/api/giveaways/{gid}")
async def giveaway_update(request: web.Request) -> web.Response:
    """Правка активного розыгрыша: текст (t) и/или время окончания (e). Пост в канале обновляется."""
    lang, bot = request["lang"], _bot(request)
    try:
        body = await request.json()
    except ValueError:
        return json_error(400, t(lang, "wa.bad_data"))
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(lang, "manage.not_found"))
        if giveaway.status != GiveawayStatus.ACTIVE:
            return json_error(409, t(lang, "manage.not_active"))
        values: dict[str, Any] = {}
        if "t" in body:
            text = sanitize_telegram_html(str(body["t"] or ""))
            if not visible_text(text).strip():
                return json_error(400, t(lang, "wa.empty_text"))
            limit = text_limit(bool(giveaway.photo_file_id))
            if visible_len(text) > limit:
                return json_error(400, t(lang, "wa.long_text", limit=limit))
            values["text"] = text
        if "e" in body:
            try:
                end_at = ensure_utc(datetime.fromisoformat(str(body["e"]))).replace(second=0, microsecond=0)
            except ValueError:
                return json_error(400, t(lang, "wa.bad_date"))
            now = utcnow()
            if end_at < now + MIN_DURATION:
                return json_error(400, t(lang, "create.date_past", now=fmt_dt(now)))
            if end_at > ensure_utc(giveaway.created_at) + MAX_DURATION:
                return json_error(400, t(lang, "create.date_too_far"))
            values["end_at"] = end_at
        if not values:
            return json_error(400, t(lang, "wa.bad_data"))

        await crud.update_giveaway(session, giveaway.id, **values)
        giveaway = await crud.get_giveaway(session, giveaway.id)
        assert giveaway is not None
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
        count = await crud.count_participants(session, giveaway.id)
        text = render_post(giveaway, refs, (await bot.me()).username or "")
        post_ok = await edit_post(bot, giveaway, text, reply_markup=await join_markup(bot, giveaway, count))
        if "end_at" in values:
            gw_scheduler.schedule_finish(bot, giveaway)
        data = await _giveaway_json(session, bot, giveaway, count, full=True)
    data["post_updated"] = post_ok
    return web.json_response(data)


@routes.get("/api/giveaways/{gid}/protection")
async def giveaway_protection(request: web.Request) -> web.Response:
    """Кого не пустила защита и кто из участников похож на другого."""
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(request["lang"], "manage.not_found"))
        blocked = await crud.list_blocked(session, giveaway.id)
        flagged = await crud.list_flagged(session, giveaway.id)
        ids = [i for i in [b.match_user_id for b in blocked] + [p.similar_to for p in flagged] if i]
        names = await crud.usernames_by_id(session, giveaway.id, ids)

    def match(user_id: int | None) -> dict[str, Any] | None:
        return {"user_id": user_id, "username": names.get(user_id)} if user_id else None

    return web.json_response({
        "blocked": [{"user_id": b.user_tg_id, "username": b.username, "reason": b.reason, "allowed": b.allowed,
                     "match": match(b.match_user_id)} for b in blocked],
        "flagged": [{**_participant_json(p), "match": match(p.similar_to)} for p in flagged],
    })


@routes.post("/api/giveaways/{gid}/protection")
async def giveaway_protection_action(request: web.Request) -> web.Response:
    """action=allow — допустить заблокированного, action=exclude — исключить участника."""
    lang = request["lang"]
    try:
        body = await request.json()
        user_id, action = int(body["user_id"]), body["action"]
    except (ValueError, KeyError, TypeError):
        return json_error(400, t(lang, "wa.bad_data"))
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(lang, "manage.not_found"))
        if giveaway.status != GiveawayStatus.ACTIVE or giveaway.protection == Protection.OFF:
            return json_error(409, t(lang, "manage.not_active"))
        if action == "allow":
            done = await crud.allow_blocked(session, giveaway.id, user_id)
        elif action == "exclude":
            participant = await crud.get_participant(session, giveaway.id, user_id)
            done = participant is not None
            if participant:
                username, match = participant.username, participant.similar_to
                await crud.remove_participant(session, participant)
                await crud.block_user(session, giveaway.id, user_id, username, Reason.OWNER, match)
                counter_updater.request(_bot(request), giveaway.id)
        else:
            return json_error(400, t(lang, "wa.bad_data"))
    return web.json_response({"ok": True}) if done else json_error(404, t(lang, "manage.not_found"))


@routes.post("/api/giveaways/{gid}/finish")
async def giveaway_finish(request: web.Request) -> web.Response:
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "manage.not_found"))
    try:
        result = await gw_scheduler.finish_now(_bot(request), giveaway.id)
    except Exception:  # записано в лог; бот сам доведёт дело до конца
        return json_error(503, t(request["lang"], "manage.finish_later"))
    if result is None:
        return json_error(409, t(request["lang"], "manage.already_done"))
    return web.json_response({"ok": True, "winners": [_participant_json(w) for w in result.winners],
                              "disqualified": result.disqualified, "post_updated": result.post_updated})


@routes.post("/api/giveaways/{gid}/cancel")
async def giveaway_cancel(request: web.Request) -> web.Response:
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "manage.not_found"))
    if not await gw_scheduler.cancel_giveaway(_bot(request), giveaway.id):
        return json_error(409, t(request["lang"], "manage.not_active"))
    return web.json_response({"ok": True})


@routes.post("/api/giveaways/{gid}/reroll")
async def giveaway_reroll(request: web.Request) -> web.Response:
    lang = request["lang"]
    try:
        body = await request.json()
        old_winner = int(body["user_id"])
    except (ValueError, KeyError, TypeError):
        return json_error(400, t(lang, "wa.bad_data"))
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
    if giveaway is None:
        return json_error(404, t(lang, "manage.not_found"))
    try:
        new_winner = await gw_scheduler.reroll_winner(_bot(request), giveaway.id, old_winner)
    except ValueError as error:
        return json_error(409, t(lang, f"manage.err_{error}"))
    if new_winner is None:
        return json_error(409, t(lang, "manage.no_candidates"))
    return web.json_response({"ok": True, "winner": _participant_json(new_winner)})


# ---------------------------------------------------------------- Premium


@routes.get("/api/premium")
async def premium_view(request: web.Request) -> web.Response:
    user = _user(request)
    async with session_maker() as session:
        db_user = await crud.get_user(session, user.id)
        payments = await billing.list_payments(session, user.id)
        credits = await billing.list_credits(session, user.id)
        renewing = await billing.has_renewing_subscription(session, user.id)
    active = bool(db_user and db_user.has_active_premium)
    paid = any(p.kind == billing.SUB and p.until and p.until > utcnow() and p.status != PayStatus.REFUNDED for p in payments)
    return web.json_response({
        "active": active,
        "until": _iso(db_user.premium_until) if active and db_user else None,
        "renewing": renewing,
        "manageable": active and paid,  # подписку оформили за звёзды, а не выдали вручную
        "credits": len(credits),
        "prices": {"post": settings.price_post, "sub": settings.price_subscription},
        "payments": [{"id": p.id, "kind": p.kind, "stars": p.stars, "status": p.status, "date": _iso(p.created_at),
                      "giveaway": p.giveaway_id} for p in payments],
    })


@routes.post("/api/pay/{kind}")
async def pay(request: web.Request) -> web.Response:
    kind, lang = request.match_info["kind"], request["lang"]
    if kind not in (billing.POST, billing.SUB):
        return json_error(404, "not found")
    async with session_maker() as session:
        try:
            url = await billing.create_invoice(_bot(request), session, _user(request).id, kind, lang)
        except billing.BillingError as error:
            return json_error(409, t(lang, str(error)))
        except TelegramAPIError as error:
            logger.error("Cannot create an invoice: %s", error)
            return json_error(502, t(lang, "pay.unavailable"))
    return web.json_response({"url": url})


@routes.post("/api/premium/refund/{pid}")
async def premium_refund(request: web.Request) -> web.Response:
    lang, pid = request["lang"], request.match_info["pid"]
    if not pid.isdecimal() or len(pid) > 9:
        return json_error(404, t(lang, "pay.refund_no"))
    async with session_maker() as session:
        try:
            await billing.refund_credit(_bot(request), session, _user(request).id, int(pid))
        except billing.BillingError as error:
            return json_error(409, t(lang, str(error)))
    return web.json_response({"ok": True})


@routes.post("/api/premium/renewal/{state}")
async def premium_renewal(request: web.Request) -> web.Response:
    on = {"on": True, "off": False}.get(request.match_info["state"])
    if on is None:
        return json_error(404, "not found")
    async with session_maker() as session:
        done = await billing.set_renewal(_bot(request), session, _user(request).id, on=on)
    return web.json_response({"ok": True}) if done else json_error(502, t(request["lang"], "pay.renewal_failed"))


@routes.post("/api/giveaways/{gid}/upgrade")
async def giveaway_upgrade(request: web.Request) -> web.Response:
    """Делает уже вышедший розыгрыш премиальным: открывает анализ и убирает подпись бота."""
    bot, lang = _bot(request), request["lang"]
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(lang, "manage.not_found"))
        if not giveaway.is_premium:
            try:
                async with billing.premium_for_one(session, giveaway.owner_tg_id) as hold:
                    await crud.update_giveaway(
                        session, giveaway.id, is_premium=True, with_signature=False, payment_id=hold.payment_id)
                    hold.spend(giveaway.id)
            except billing.BillingError as error:
                return json_error(402, t(lang, str(error)))
            giveaway = await crud.get_giveaway(session, giveaway.id)
            assert giveaway is not None
            if giveaway.status == GiveawayStatus.ACTIVE:
                refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
                count = await crud.count_participants(session, giveaway.id)
                text = render_post(giveaway, refs, (await bot.me()).username or "")
                await edit_post(bot, giveaway, text, reply_markup=await join_markup(bot, giveaway, count))
    return web.json_response({"ok": True})


@routes.get("/api/giveaways/{gid}/insight")
async def giveaway_insight(request: web.Request) -> web.Response:
    """Подробный анализ. tz — смещение часового пояса в минутах, как у getTimezoneOffset."""
    lang = request["lang"]
    try:
        offset = timedelta(minutes=max(-840, min(840, int(request.query.get("tz", 0)))))
    except ValueError:
        return json_error(400, "bad tz")
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(lang, "manage.not_found"))
        if not giveaway.is_premium:
            return json_error(402, t(lang, "pay.locked"))
        data = await insight.collect(session, giveaway)
        times = [ensure_utc(moment) for moment in await crud.join_times(session, giveaway.id)]
        named, returning = await crud.audience(session, giveaway)
        invites = await crud.invites_by_user(session, giveaway.id)
        names = await crud.usernames_by_id(session, giveaway.id, list(invites)[:5])
        blocked, _ = await crud.protection_counts(session, giveaway.id)
        past = [g for g in await crud.list_owner_giveaways(session, giveaway.owner_tg_id, limit=12)
                if g.id != giveaway.id and g.status == GiveawayStatus.FINISHED][:10]
        sizes = await crud.count_participants_bulk(session, [g.id for g in past])
        refs = await resolve_channel_refs(_bot(request), session, giveaway.owner_tg_id, giveaway.required_channels)
    measured = insight.stages(giveaway)
    started = ensure_utc(giveaway.created_at)
    next_day = next((d for d in insight.RETENTION_DAYS if str(d) not in measured and giveaway.closed_at
                     and ensure_utc(giveaway.closed_at) + timedelta(days=d) > utcnow()), None)
    return web.json_response({
        "opened": data["opened"], "ready": data.get("ready", data["joined"]), "joined": data["joined"], "blocked": blocked,
        "participants": len(times),
        "heat": _heat(times, offset),
        "first_day": sum(moment - started <= timedelta(days=1) for moment in times),
        "median_sec": data.get("median_sec"),
        "channels": [{"title": r.title, "gained": data["gained"].get(str(r.chat_id), 0),
                      "stages": {day: value[str(r.chat_id)] for day, value in measured.items() if str(r.chat_id) in value}}
                     for r in refs],
        "next_check": _iso(giveaway.closed_at + timedelta(days=next_day)) if next_day and giveaway.closed_at
        and giveaway.status == GiveawayStatus.FINISHED and giveaway.insight is None else None,
        "audience": {"langs": data.get("langs", {}), "tg_premium": data.get("tg_premium"), "named": named, "returning": returning},
        "friends": {"on": giveaway.friends, "invited": sum(invites.values()),
                    "top": [{"username": names.get(uid), "user_id": uid, "count": n} for uid, n in list(invites.items())[:5]]},
        "past": {"count": len(past), "participants": round(sum(sizes.values()) / len(past)) if past else 0},
        # Розыгрыш вышел до появления анализа — посещения не записывались.
        "partial": data["joined"] < len(times) and data["opened"] == 0,
    })


def _heat(times: list[datetime], offset: timedelta) -> list[list[int]]:
    """Вступления по дням недели (с понедельника) и часам — по местному времени."""
    grid = [[0] * 24 for _ in range(7)]
    for moment in times:
        local = ensure_utc(moment) - offset
        grid[local.weekday()][local.hour] += 1
    return grid


@routes.post("/api/giveaways/{gid}/export")
async def giveaway_export(request: web.Request) -> web.Response:
    """Присылает владельцу таблицу участников файлом в чат."""
    bot, lang = _bot(request), request["lang"]
    async with session_maker() as session:
        giveaway = await _own_giveaway(session, request)
        if giveaway is None:
            return json_error(404, t(lang, "manage.not_found"))
        if not giveaway.is_premium:
            return json_error(402, t(lang, "pay.locked"))
        table = await participants_csv(session, giveaway)
    try:
        await bot.send_document(
            giveaway.owner_tg_id, BufferedInputFile(table, f"klyaksa-{giveaway.id}.csv"),
            caption=t(lang, "csv.caption", title=html.escape(headline(giveaway.text, 80))))
    except TelegramAPIError as error:
        logger.info("Cannot send the table: %s", error)
        return json_error(409, t(lang, "api.start_first"))
    return web.json_response({"ok": True})


@routes.get("/api/stats")
async def stats(request: web.Request) -> web.Response:
    """Сводка по всем розыгрышам — для подписчиков «Золотых чернил»."""
    lang, user = request["lang"], _user(request)
    try:
        offset = timedelta(minutes=max(-840, min(840, int(request.query.get("tz", 0)))))
    except ValueError:
        return json_error(400, "bad tz")
    async with session_maker() as session:
        db_user = await crud.get_user(session, user.id)
        if not (db_user and db_user.has_active_premium):
            return json_error(402, t(lang, "pay.stats_locked"))
        giveaways = [g for g in await crud.list_owner_giveaways(session, user.id, limit=50)
                     if g.status != GiveawayStatus.CANCELLED]
        sizes = await crud.count_participants_bulk(session, [g.id for g in giveaways])
        people, loyal = await crud.owner_people(session, user.id)
        times = await crud.owner_join_times(session, user.id)
        rows, week = [], [0, 0]
        for giveaway in giveaways[:12]:
            data = await insight.collect(session, giveaway)
            after = insight.stages(giveaway).get("7", {})
            week[0] += sum(value[0] for value in after.values())
            week[1] += sum(value[1] for value in after.values())
            rows.append({"id": giveaway.id, "title": headline(giveaway.text, 60), "participants": sizes.get(giveaway.id, 0),
                         "gained": sum(data["gained"].values()), "opened": data["opened"], "joined": data["joined"],
                         "end_at": _iso(giveaway.end_at), "active": giveaway.status == GiveawayStatus.ACTIVE})
    return web.json_response({
        "giveaways": len(giveaways), "people": people, "participants": sum(sizes.values()),
        "gained": sum(row["gained"] for row in rows), "checked": week[0], "stayed": week[1],
        "rows": rows, "heat": _heat(times, offset),
        "loyal": [{"username": name, "user_id": uid, "count": n} for name, uid, n in loyal],
    })
