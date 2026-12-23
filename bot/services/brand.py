"""«Свои чернила»: цвет и логотип канала вместо чёрных чернил Кляксы.

Оформление настраивается у каждого канала отдельно. В момент публикации в розыгрыш попадает его снимок
(Giveaway.brand), поэтому прошлые страницы и картинки не меняются, даже если тариф закончился.
"""
import colorsys
import hashlib
import io
import logging
import re
from datetime import timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from PIL import Image, UnidentifiedImageError
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.engine import session_maker
from bot.database.models import Channel, Giveaway, GiveawayStatus, Logo, User
from bot.utils.time import utcnow

logger = logging.getLogger(__name__)

# Готовые чернила: ключ названия в приложении и цвет.
PALETTE = {
    "cherry": "#9B1B3B", "coral": "#C2412D", "rust": "#9A4B14", "pine": "#1E6B4A", "sea": "#0F6A73",
    "cobalt": "#2348B8", "violet": "#5B34B1", "plum": "#7D2A78", "berry": "#B0246B", "slate": "#3D4A5C",
}
LOGO_SIZE = 320
MAX_LOGO_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
KEEP_LOGO = timedelta(days=1)  # столько храним логотип, который уже нигде не стоит


class BrandError(ValueError):
    """Ключ текста ошибки из i18n."""


def _rgb(ink: str) -> tuple[int, int, int]:
    return int(ink[1:3], 16), int(ink[3:5], 16), int(ink[5:7], 16)


def _luminance(rgb: tuple[int, int, int]) -> float:
    parts = [(c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in rgb]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast_with_white(ink: str) -> float:
    return 1.05 / (_luminance(_rgb(ink)) + 0.05)


def tame(ink: Any) -> str:
    """Любой цвет → чернила, на которых читается белый текст: слишком светлые мягко затемняем, сохраняя оттенок."""
    if not isinstance(ink, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", ink):
        raise BrandError("wa.bad_data")
    ink = ink.lower()
    hue, light, saturation = colorsys.rgb_to_hls(*(c / 255 for c in _rgb(ink)))
    while contrast_with_white(ink) < 4.6 and light > 0:
        light = max(0.0, light - 0.01)
        ink = "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(hue, light, saturation))
    return ink


def prepare_logo(raw: bytes) -> bytes:
    """Квадрат 320×320 из любой картинки. Заодно пропадают метаданные."""
    if len(raw) > MAX_LOGO_BYTES:
        raise BrandError("brand.big_logo")
    try:
        with Image.open(io.BytesIO(raw)) as picture:
            if picture.width * picture.height > MAX_PIXELS:
                raise BrandError("brand.big_logo")
            image = picture.convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as error:
        raise BrandError("brand.bad_logo") from error
    side = min(image.size)
    left, top = (image.width - side) // 2, (image.height - side) // 2
    square = image.crop((left, top, left + side, top + side)).resize((LOGO_SIZE, LOGO_SIZE), Image.Resampling.LANCZOS)
    paper = Image.new("RGB", square.size, (255, 255, 255))  # прозрачный логотип ложится на белый круг
    paper.paste(square, mask=square.getchannel("A"))
    out = io.BytesIO()
    paper.save(out, "JPEG", quality=90)
    return out.getvalue()


async def save_logo(session: AsyncSession, channel: Channel, raw: bytes) -> str:
    data = prepare_logo(raw)
    key = hashlib.sha256(data).hexdigest()[:16]
    if await session.get(Logo, key) is None:
        session.add(Logo(id=key, data=data))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
    else:  # снова понадобился: уборка его пока не тронет
        await session.execute(update(Logo).where(Logo.id == key).values(created_at=utcnow()))
        await session.commit()
    await set_brand(session, channel.id, logo=key)
    return key


async def sweep(_: Bot | None = None) -> None:
    """Стирает логотипы, которых больше нигде нет: их сменили, канал отключили или человек удалил свои данные."""
    async with session_maker() as session:
        old = Logo.created_at < utcnow() - KEEP_LOGO
        if (await session.scalar(select(Logo.id).where(old).limit(1))) is None:
            return
        used = set(await session.scalars(select(Channel.logo).where(Channel.logo.is_not(None))))
        used |= {look["logo"] for look in await session.scalars(select(Giveaway.brand).where(Giveaway.brand.is_not(None))) if look and look["logo"]}
        await session.execute(delete(Logo).where(old, Logo.id.not_in(used)))
        await session.commit()


async def channel_avatar(bot: Bot, chat_id: int) -> bytes:
    """Аватарка канала. BrandError — её нет или Telegram не отдал."""
    try:
        chat = await bot.get_chat(chat_id)
        data = await bot.download(chat.photo.big_file_id) if chat.photo else None
    except TelegramAPIError as error:
        logger.info("Cannot take the channel photo: %s", error)
        data = None
    if data is None:
        raise BrandError("brand.no_avatar")
    return data.read()


async def set_brand(session: AsyncSession, channel_db_id: int, **values: object) -> None:
    await session.execute(update(Channel).where(Channel.id == channel_db_id).values(**values))
    await session.commit()


async def get_logo(session: AsyncSession, key: str) -> bytes | None:
    return await session.scalar(select(Logo.data).where(Logo.id == key))


def snapshot(user: User | None, channel: Channel | None) -> dict[str, Any] | None:
    if user is None or channel is None or not user.has_brand or not (channel.ink or channel.logo):
        return None
    return {"ink": channel.ink, "logo": channel.logo}


async def refresh_running(session: AsyncSession, user: User, channel: Channel) -> None:
    """Сменили цвет или логотип — идущие розыгрыши этого канала меняются вместе с ним."""
    if user.has_brand:  # вернул золото и убрал логотип — оформление снимается
        await session.execute(update(Giveaway).where(
            Giveaway.owner_tg_id == user.tg_id, Giveaway.channel_id == channel.channel_id,
            Giveaway.status == GiveawayStatus.ACTIVE).values(brand=snapshot(user, channel)))
        await session.commit()


def logo_url(key: str | None) -> str | None:
    return f"/logo/{key}.jpg" if key else None


def look(brand: dict[str, Any] | None) -> dict[str, Any] | None:
    """Оформление для страниц: {ink, logo — адрес}."""
    return {"ink": brand.get("ink"), "logo": logo_url(brand.get("logo"))} if brand else None


def look_json(giveaway: Giveaway) -> dict[str, Any] | None:
    return look(giveaway.brand)


def is_on() -> bool:
    return bool(settings.public_url)
