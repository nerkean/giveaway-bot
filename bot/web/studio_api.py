"""API организатора: «Свои чернила», советник, приглашения, подарочные ссылки и письмо с новинками афиши."""
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import User
from aiohttp import BodyPartReader, web

from bot.config import settings
from bot.database import crud
from bot.database.engine import session_maker
from bot.i18n import t
from bot.services import advisor, billing, brand, invites, presents
from bot.services.giveaway_post import app_link
from bot.utils import mascot
from bot.utils.time import ensure_utc
from bot.web.auth import json_error

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

SHOWN_FREE = 1  # столько советов видно без подписки


# ---------------------------------------------------------------- свои чернила


@routes.get("/api/brand")
async def brand_view(request: web.Request) -> web.Response:
    """Настроить оформление может любой, а работает оно, пока действует тариф."""
    user: User = request["user"]
    async with session_maker() as session:
        db_user = await crud.get_user(session, user.id)
        channels = await crud.list_channels(session, user.id)
        year = await billing.years_open(session, user.id) and billing.can_take_year(db_user, billing.INK_YEAR)
    active = bool(db_user and db_user.has_brand)
    return web.json_response({
        "active": active, "until": ensure_utc(db_user.brand_until).isoformat() if active and db_user and db_user.brand_until else None,
        "price": settings.price_brand, "price_year": settings.price_brand_year if year else None, "palette": brand.PALETTE,
        "channels": [{"id": c.id, "title": c.title, "username": c.username, "ink": c.ink, "logo": brand.logo_url(c.logo)} for c in channels],
    })


async def _logo_bytes(request: web.Request) -> bytes | None:
    """Картинка из формы (поле logo). None — просят взять аватарку канала."""
    if not request.content_type.startswith("multipart/"):
        return None
    reader = await request.multipart()
    while part := await reader.next():
        if isinstance(part, BodyPartReader) and part.name == "logo":
            data = bytearray()
            while chunk := await part.read_chunk():
                data += chunk
                if len(data) > brand.MAX_LOGO_BYTES:
                    raise brand.BrandError("brand.big_logo")
            return bytes(data)
    raise brand.BrandError("wa.bad_data")


@routes.post("/api/brand/{cid}")
async def brand_change(request: web.Request) -> web.Response:
    """JSON {ink: цвет | null, logo: null} или {avatar: true}; multipart с полем logo — свой логотип."""
    user: User = request["user"]
    bot: Bot = request.app["bot"]
    lang, raw = request["lang"], request.match_info["cid"]
    async with session_maker() as session:
        channel = await crud.get_channel(session, user.id, int(raw)) if raw.isdecimal() and len(raw) < 10 else None
        if channel is None:
            return json_error(404, t(lang, "channels.not_found"))
        try:
            if (data := await _logo_bytes(request)) is not None:
                await brand.save_logo(session, channel, data)
            else:
                body = await request.json()
                if body.get("avatar") is True:
                    await brand.save_logo(session, channel, await brand.channel_avatar(bot, channel.channel_id))
                values: dict[str, object] = {}
                if "ink" in body:
                    values["ink"] = brand.tame(body["ink"]) if body["ink"] else None
                if "logo" in body and body["logo"] is None:
                    values["logo"] = None
                if values:
                    await brand.set_brand(session, channel.id, **values)
        except brand.BrandError as error:
            return json_error(400, t(lang, str(error)))
        except (ValueError, AttributeError):
            return json_error(400, t(lang, "wa.bad_data"))
        await session.refresh(channel)
        db_user = await crud.get_user(session, user.id)
        if db_user:
            await brand.refresh_running(session, db_user, channel)
    return web.json_response({"ink": channel.ink, "logo": brand.logo_url(channel.logo)})


@routes.get("/logo/{key}.jpg")
async def logo(request: web.Request) -> web.Response:
    """Открыт всем: логотип и так виден на страницах розыгрышей. Адрес — отпечаток картинки, поэтому кэш вечный."""
    async with session_maker() as session:
        data = await brand.get_logo(session, request.match_info["key"][:16])
    if data is None:
        return json_error(404, "not found")
    return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ---------------------------------------------------------------- советник


@routes.get("/api/advice")
async def advice(request: web.Request) -> web.Response:
    """Советы по прошлым розыгрышам. Все — с подпиской, без неё — первый и сколько ещё есть."""
    user: User = request["user"]
    async with session_maker() as session:
        db_user = await crud.get_user(session, user.id)
        data = await advisor.advise(session, user.id, await crud.user_tz(session, user.id))
    full = bool(db_user and db_user.has_active_premium)
    tips = data["tips"] if full else data["tips"][:SHOWN_FREE]
    return web.json_response({**data, "tips": tips, "locked": len(data["tips"]) - len(tips), "full": full,
                              "preset": data["preset"] if full else None})


# ---------------------------------------------------------------- приглашения


@routes.get("/api/invites")
async def invites_view(request: web.Request) -> web.Response:
    user: User = request["user"]
    async with session_maker() as session:
        db_user = await crud.upsert_user(session, user.id, user.username, user.first_name)
        data = await invites.summary(session, db_user)
    return web.json_response({**data, "link": await app_link(request.app["bot"], f"o_{data.pop('code')}")})


@routes.post("/api/invites/{code}")
async def invites_accept(request: web.Request) -> web.Response:
    """Человек открыл приложение по ссылке другого организатора."""
    user: User = request["user"]
    async with session_maker() as session:
        await crud.upsert_user(session, user.id, user.username, user.first_name)
        done = await invites.accept(session, user.id, request.match_info["code"])
    return web.json_response({"ok": done})


# ---------------------------------------------------------------- письмо по пятницам


@routes.post("/api/me/digest")
async def digest(request: web.Request) -> web.Response:
    """{on}. При включении сразу пишем человеку: так видно, что он разрешил сообщения."""
    user: User = request["user"]
    lang = request["lang"]
    try:
        on = (await request.json())["on"] is True
    except (ValueError, KeyError, TypeError):
        return json_error(400, t(lang, "wa.bad_data"))
    if on:
        try:
            await mascot.send(request.app["bot"], user.id, "wave", t(lang, "digest.hello"))
        except TelegramAPIError as error:
            logger.info("Cannot message a digest reader: %s", error)
            return json_error(409, t(lang, "letter.no_access"))
    async with session_maker() as session:
        await crud.upsert_user(session, user.id, user.username, user.first_name)
        await crud.set_digest(session, user.id, on=on, lang=lang)
    return web.json_response({"ok": True})


# ---------------------------------------------------------------- подарочные ссылки


def _present_json(gift: presents.Gift, *, channels: bool, preview: bool = False) -> web.Response:
    return web.json_response({"state": gift.state, "used": gift.used, "channels": channels, "preview": preview})


@routes.get("/api/presents/{code}")
async def present_view(request: web.Request) -> web.Response:
    """Что по этой ссылке: {state: ready | mine | busy | over, used, channels — есть ли у человека канал}."""
    user: User = request["user"]
    async with session_maker() as session:
        link = await presents.find(session, request.match_info["code"])
        if link is None:
            return json_error(404, t(request["lang"], "present.gone"))
        channels = bool(await crud.list_channels(session, user.id))
        if user.id in settings.admin_ids:  # владелец смотрит, как это выглядит: в счёт он не идёт
            return _present_json(presents.Gift("ready"), channels=channels, preview=True)
        return _present_json(await presents.look(session, link, user.id), channels=channels)


@routes.post("/api/presents/{code}")
async def present_claim(request: web.Request) -> web.Response:
    user: User = request["user"]
    async with session_maker() as session:
        link = await presents.find(session, request.match_info["code"])
        if link is None:
            return json_error(404, t(request["lang"], "present.gone"))
        channels = bool(await crud.list_channels(session, user.id))
        if user.id in settings.admin_ids:
            return _present_json(presents.Gift("mine"), channels=channels, preview=True)
        before = await presents.look(session, link, user.id)
        gift = await presents.claim(session, link, user.id)
        fresh = await presents.find(session, request.match_info["code"])
    if gift.state == "mine" and before.state == "ready" and fresh:
        await presents.tell_owner(request.app["bot"], fresh, user.id, user.username)
    return _present_json(gift, channels=channels)
