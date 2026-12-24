"""API обратной связи: сообщения «Что-то не так?», ошибки приложения и шаги создания."""
import json
from typing import Any

from aiogram.types import BufferedInputFile
from aiohttp import BodyPartReader, web

from bot.database import growth
from bot.database.engine import session_maker
from bot.i18n import t
from bot.services import care
from bot.web.auth import json_error
from bot.web.limits import read_part

routes = web.RouteTableDef()

PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_PHOTO = 10 * 1024 * 1024


@routes.post("/api/steps/{step}")
async def step(request: web.Request) -> web.Response:
    """Человек впервые открыл создание (new) или дошёл до готового поста (look)."""
    name = request.match_info["step"]
    if name not in growth.MARKS:
        return json_error(404, "not found")
    async with session_maker() as session:
        await growth.mark(session, request["user"].id, name)
    return web.json_response({"ok": True})


@routes.post("/api/oops")
async def slip(request: web.Request) -> web.Response:
    """Ошибка в приложении: {m — текст, s — где, p — экран, d — телефон}. Кто её увидел, не записываем."""
    try:
        body = await request.json()
        message, stack, page, device = (care.clean(body.get(key), limit) for key, limit in (("m", 300), ("s", 700), ("p", 40), ("d", 80)))
    except (ValueError, AttributeError):
        return json_error(400, t(request["lang"], "wa.bad_data"))
    if message and care.slips.take(request["user"].id) and care.all_slips.take(0):
        await care.note_slip(message, stack, page or "?", device or "?")
    return web.json_response({"ok": True})


async def _letter(request: web.Request) -> tuple[Any, BufferedInputFile | None, str | None]:
    """(поля формы, скриншот, ключ ошибки)."""
    if not request.content_type.startswith("multipart/"):
        return await request.json(), None, None
    fields: Any = None
    photo: BufferedInputFile | None = None
    async for part in await request.multipart():
        if not isinstance(part, BodyPartReader):
            continue
        if part.name == "form":
            fields = json.loads((await part.read(decode=True)).decode())
        elif part.name == "photo":
            if part.headers.get("Content-Type", "") not in PHOTO_TYPES:
                return None, None, "api.bad_photo"
            data = await read_part(part, MAX_PHOTO)
            if data is None:
                return None, None, "api.photo_too_big"
            photo = BufferedInputFile(data, filename="screen.jpg")
    return fields, photo, None


@routes.post("/api/care")
async def letter(request: web.Request) -> web.Response:
    """«Что-то не так?»: {t — текст, p — экран, d — телефон, e — последняя ошибка} и, если есть, скриншот photo."""
    lang, user = request["lang"], request["user"]
    try:
        fields, photo, bad = await _letter(request)
        if bad:
            return json_error(400, t(lang, bad))
        text = care.clean(fields.get("t"), care.MAX_TEXT)
        page, device, error = (care.clean(fields.get(key), limit) for key, limit in (("p", 60), ("d", 80), ("e", 200)))
    except (ValueError, AttributeError, UnicodeDecodeError):
        return json_error(400, t(lang, "wa.bad_data"))
    if len(text) < 3 and not photo:
        return json_error(400, t(lang, "care.empty"))
    if not care.letters.take(user.id):
        return json_error(429, t(lang, "care.enough"))
    if not await care.pass_on(request.app["bot"], user, lang, text or "—", page=page, device=device, error=error, photo=photo):
        return json_error(502, t(lang, "care.failed"))
    return web.json_response({"ok": True})
