"""Картинка с итогами: для поста (1280×960) и для сторис (1080×1920).

Чёрно-белая у обычных розыгрышей, золотая у золотых, а со «Своими чернилами» — в цвете канала и с его логотипом. Силуэты Кляксы, капель и клякс лежат в
bot/assets/card (их делает brand/card_assets.js), шрифты — в bot/assets/fonts. Нарисованное хранится
в памяти: одну и ту же картинку просят и канал, и приложение, и сторис.
"""
import asyncio
import io
import logging
import re
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select

from bot.database.engine import session_maker
from bot.database.models import Giveaway, Logo, Participant
from bot.i18n import t
from bot.utils.telegram import headline

logger = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SIZES = {"post": (1280, 960), "story": (1080, 1920)}
DISPLAY, BOLD, MEDIUM = "DelaGothicOne", "GolosText-Bold", "GolosText-Medium"
KEEP = 16

# Всё, что умеют шрифты: эмодзи и редкие письменности на картинке не нарисовать.
_UNKNOWN = re.compile(r"[^\u0020-\u007E\u00A1-\u00AC\u00AE-\u00FF\u0401-\u040C\u040E-\u044F\u0451-\u045C\u045E\u045F"
                      r"\u0490-\u0493\u049A\u049B\u04A2\u04A3\u04AE-\u04B1\u04BA\u04BB\u04D8\u04D9\u04E8\u04E9"
                      r"\u2013\u2014\u2018-\u201A\u201C-\u201E\u2022\u2026\u2116\u20AC\u20BD]+")

Color = tuple[int, int, int]


@dataclass(slots=True, frozen=True)
class Look:
    paper: Color  # фон
    text: Color  # текст на фоне
    muted: Color
    panel: Color  # плашка с победителями
    ink: Color  # текст на плашке
    gold: bool
    cat: Color = (21, 19, 17)


BLACK = Look((246, 245, 241), (17, 17, 17), (107, 107, 107), (17, 17, 17), (246, 245, 241), False)
GOLD = Look((13, 10, 5), (248, 233, 194), (176, 156, 112), (217, 164, 65), (33, 22, 3), True)
_SHINE = ((0.0, 0x96651A), (0.16, 0xD9A441), (0.32, 0xFFF0B8), (0.46, 0xE5B650), (0.64, 0xA9721B), (0.82, 0xF0CC77), (1.0, 0xB98225))


@dataclass(slots=True, frozen=True)
class CardData:
    kind: str
    gold: bool
    lang: str
    title: str
    channel: str
    winners: tuple[tuple[int, str, str | None], ...]  # место, имя, приз
    participants: int
    places: bool  # показывать ли места
    signature: str | None
    ink: str | None = None  # свои чернила канала: «#rrggbb»
    logo: bytes | None = None


def look_for(data: CardData) -> Look:
    if data.ink:
        color = (int(data.ink[1:3], 16), int(data.ink[3:5], 16), int(data.ink[5:7], 16))
        return Look(_mix(color, (250, 249, 246), 0.06), _mix(color, (12, 12, 12), 0.35), _mix(color, (105, 105, 105), 0.3), color,
                    (252, 251, 248), False, color)
    return GOLD if data.gold and data.logo is None else BLACK


# ---------------------------------------------------------------- инструменты


@lru_cache(maxsize=64)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(ASSETS / "fonts" / f"{name}.ttf"), size)


@lru_cache(maxsize=16)
def _shape(name: str) -> Image.Image:
    return Image.open(ASSETS / "card" / f"{name}.png").convert("L")


def clean(text: str) -> str:
    return " ".join(_UNKNOWN.sub(" ", text).split())


def _width(text: str, font: ImageFont.FreeTypeFont) -> float:
    return font.getlength(text)


def _cut(text: str, font: ImageFont.FreeTypeFont, width: float) -> str:
    """Обрезает с многоточием, если не помещается."""
    if _width(text, font) <= width:
        return text
    while text and _width(text + "…", font) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _fit(text: str, name: str, width: float, biggest: int, smallest: int) -> tuple[str, ImageFont.FreeTypeFont]:
    """Самый крупный размер, при котором строка помещается."""
    for size in range(biggest, smallest - 1, -2):
        if _width(text, _font(name, size)) <= width:
            return text, _font(name, size)
    return _cut(text, _font(name, smallest), width), _font(name, smallest)


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: float, lines: int) -> list[str]:
    result: list[str] = []
    words = text.split()
    while words and len(result) < lines:
        line = words.pop(0)
        while words and _width(f"{line} {words[0]}", font) <= width:
            line += " " + words.pop(0)
        if words and len(result) == lines - 1:
            line = _cut(f"{line} {' '.join(words)}", font, width)
        result.append(_cut(line, font, width))
    return result


def _shine(size: tuple[int, int]) -> Image.Image:
    """Золотой перелив наискосок."""
    steps = 512
    strip = Image.new("RGB", (steps, 3))
    for x in range(steps):
        at = x / (steps - 1)
        (a, first), (b, last) = next((p, q) for p, q in zip(_SHINE, _SHINE[1:], strict=False) if at <= q[0])
        k = (at - a) / (b - a)
        color = tuple(round(((first >> s) & 255) * (1 - k) + ((last >> s) & 255) * k) for s in (16, 8, 0))
        for y in range(3):
            strip.putpixel((x, y), color)
    width, height = size
    full = width + height * 0.35
    return strip.transform(size, Image.Transform.AFFINE, (steps / full, steps * 0.35 / full, 0, 0, 0, 1),
                           Image.Resampling.BILINEAR)


class _Sheet:
    """Лист, на котором рисуем: заливка силуэтов цветом или золотом и текст."""

    def __init__(self, size: tuple[int, int], look: Look) -> None:
        self.look = look
        self.image = Image.new("RGB", size, look.paper)
        self.draw = ImageDraw.Draw(self.image)

    def fill(self, mask: Image.Image, at: tuple[int, int], color: Color | None, opacity: float = 1.0) -> None:
        """color=None — залить золотом."""
        if opacity < 1:
            mask = mask.point([round(v * opacity) for v in range(256)])
        paint = _shine(mask.size) if color is None else Image.new("RGB", mask.size, color)
        self.image.paste(paint, at, mask)

    def shape(self, name: str, size: tuple[int, int], at: tuple[int, int], color: Color | None,
              opacity: float = 1.0, turn: float = 0, mirror: bool = False) -> None:
        mask = _shape(name).resize(size, Image.Resampling.LANCZOS)
        if mirror:
            mask = mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if turn:  # поворачиваем вокруг середины и ничего не обрезаем
            mask = mask.rotate(turn, Image.Resampling.BICUBIC, expand=True)
            at = (at[0] - (mask.width - size[0]) // 2, at[1] - (mask.height - size[1]) // 2)
        self.fill(mask, at, color, opacity)

    def panel(self, box: tuple[int, int, int, int]) -> None:
        """Плашка с чуть разными углами, как в приложении. Рисуем втрое крупнее, чтобы края были гладкими."""
        x0, y0, x1, y1 = box
        width, height = (x1 - x0) * 3, (y1 - y0) * 3
        big = Image.new("L", (width, height), 255)
        pen = ImageDraw.Draw(big)
        for right, bottom, rx, ry in ((0, 0, 210, 186), (1, 0, 174, 228), (1, 1, 222, 180), (0, 1, 186, 216)):
            x, y = (width - rx if right else 0), (height - ry if bottom else 0)
            pen.rectangle((x, y, x + rx, y + ry), fill=0)
            left, top = (width - 2 * rx if right else 0), (height - 2 * ry if bottom else 0)
            pen.ellipse((left, top, left + 2 * rx - 1, top + 2 * ry - 1), fill=255)
        mask = big.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        self.fill(mask, (x0, y0), None if self.look.gold else self.look.panel)

    def text(self, at: tuple[float, float], text: str, font: ImageFont.FreeTypeFont, color: Color, anchor: str = "la") -> None:
        self.draw.text(at, text, font=font, fill=color, anchor=anchor)

    def cat(self, width: int, at: tuple[int, int]) -> None:
        size = (width, round(width * 856 / 880))
        self.shape("cat-body", size, at, None if self.look.gold else self.look.cat)
        self.shape("cat-lines", size, at, (42, 27, 4) if self.look.gold else (242, 238, 229))


    def logo(self, data: bytes, size: int, at: tuple[int, int]) -> None:
        """Логотип канала в круге."""
        with Image.open(io.BytesIO(data)) as picture:
            image = picture.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        self.image.paste(image, at, mask.resize((size, size), Image.Resampling.LANCZOS))


def _mix(a: Color, b: Color, k: float) -> Color:
    return (round(a[0] * k + b[0] * (1 - k)), round(a[1] * k + b[1] * (1 - k)), round(a[2] * k + b[2] * (1 - k)))


# ---------------------------------------------------------------- сама картинка


def _names(sheet: _Sheet, data: CardData, box: tuple[int, int, int, int]) -> None:
    """Имена победителей внутри плашки: чем их меньше, тем они крупнее."""
    x0, y0, x1, y1 = box
    look, width, height = sheet.look, x1 - x0, y1 - y0
    soft = _mix(look.ink, look.panel, 0.74)
    winners = data.winners
    if len(winners) == 1:
        _, name, prize = winners[0]
        name, big = _fit(name, DISPLAY, width, 116, 44)
        lines = _wrap(prize, _font(MEDIUM, 42), width, 2) if prize else []
        block = big.size * 1.1 + len(lines) * 52 + (14 if lines else 0)
        y = y0 + (height - block) / 2
        sheet.text((x0, y + big.size * 0.55), name, big, look.ink, "lm")
        for number, line in enumerate(lines):
            sheet.text((x0, y + big.size * 1.1 + 14 + number * 52), line, _font(MEDIUM, 42), soft)
        return
    columns = 1 if len(winners) <= (4 if height < 440 else 5) else 2
    slots = 12 if height < 440 else 14
    shown = winners if len(winners) <= slots else winners[:slots - 1]
    rows = -(-(len(shown) + (len(winners) > slots)) // columns)
    step = min(height / rows, 118)
    size = int(min(60, step * (0.47 if columns == 1 else 0.58)))
    top = y0 + (height - step * rows) / 2
    cell = (width - (columns - 1) * 40) / columns
    badge = size * 1.14
    shift = badge + size * 0.36 if data.places else 0
    # Размер один на всех; только редкие очень длинные имена мельче остальных.
    usual = [_fit(name, DISPLAY, cell - shift, size, int(size * 0.62))[1].size for _, name, _ in shown if len(name) <= 20]
    size = int(min(usual, default=size))
    for number, (place, name, prize) in enumerate(shown):
        column, row = divmod(number, rows)
        x, middle = x0 + column * (cell + 40), top + step * (row + 0.5)
        if data.places:
            sheet.draw.ellipse((x, middle - badge / 2, x + badge, middle + badge / 2), fill=look.ink)
            digits = _font(DISPLAY, int(badge * (0.55 if place < 10 else 0.42)))
            sheet.text((x + badge / 2, middle - 1), str(place), digits, look.panel if not look.gold else (240, 204, 119), "mm")
        with_prize = bool(prize) and columns == 1
        name, font = _fit(name, DISPLAY, cell - shift, size, max(22, int(size * 0.6)))
        small = _font(MEDIUM, max(30, int(size * 0.66)))
        sheet.text((x + shift, middle - (small.size * 0.56 if with_prize else 0)), name, font, look.ink, "lm")
        if prize and with_prize:
            sheet.text((x + shift, middle + size * 0.62), _cut(prize, small, cell - shift), small, soft, "lm")
    if len(winners) > slots:
        column, row = divmod(len(shown), rows)
        rest = t(data.lang, "card.more", n=len(winners) - len(shown))
        sheet.text((x0 + column * (cell + 40), top + step * (row + 0.5)), rest, _font(BOLD, int(size * 0.8)), soft, "lm")


def render(data: CardData) -> bytes:
    look = look_for(data)
    width, height = SIZES[data.kind]
    story = data.kind == "story"
    sheet = _Sheet((width, height), look)
    margin = 72 if story else 64

    # Фон: большая бледная клякса, а у золота ещё и свет из угла.
    if look.gold:
        glow = Image.radial_gradient("L").resize((width * 2, width * 2)).point([max(0, 150 - v) // 2 for v in range(256)])
        sheet.fill(glow, (width // 2 - width // 3, -width // 2 - (0 if story else width // 6)), (217, 164, 65), 0.8)
    if story:
        sheet.shape("splat", (1180, 1180), (190, 250), None if look.gold else look.text, 0.09 if look.gold else 0.05, 24)
    else:
        sheet.shape("splat", (900, 900), (600, -330), None if look.gold else look.text, 0.1 if look.gold else 0.05, 24)

    many = len(data.winners) > 1
    if story:
        top, tall = (930, 610 if len(data.winners) > 3 else 520) if many else (980, 430)
        head, title_size, title_width, title_lines, cat_x, cat_width = 200, 62, width - 2 * margin, 2, 450, 560
    else:
        top, tall = (366, 456) if many else (396, 410)
        head, title_size, title_width, title_lines, cat_x, cat_width = 66, 54, 740, 3, 842, 384 if not many else 356
    panel = (margin - 14, top, width - margin + 14, top + tall)
    cat = (cat_x, top - round(cat_width * 856 / 880 * 0.955))  # лапы стоят на краю плашки

    if look.gold:  # сверху стекает золото
        sheet.fill(Image.new("L", (width, 18), 255), (0, 0), None)
        sheet.shape("drips", (width, 96 if story else 50), (0, 16), None, mirror=not story)
    sheet.text((margin, head), t(data.lang, "card.results"), _font(MEDIUM, 40 if story else 36), look.muted)
    font = _font(BOLD, title_size)
    for number, line in enumerate(_wrap(data.title or data.channel, font, title_width, title_lines)):
        sheet.text((margin, head + (66 if story else 54) + number * title_size * 1.18), line, font, look.text)

    x0, y0, x1, y1 = panel
    sheet.cat(cat_width, cat)
    sheet.panel(panel)
    sheet.shape("drips", (x1 - x0 - 164, 104 if story else 88), (x0 + 82, y1 - 12), None if look.gold else look.panel)
    if look.gold:  # верх капель лежит на плашке, и оттенок там другой — прячем стык
        sheet.panel(panel)
    sheet.shape("splat2", (420, 420), (x1 - 440, y1 - 420 if story else y0 - 10), look.ink, 0.09 if look.gold else 0.08, -30)

    kick = _font(MEDIUM, 38 if story else 34)
    sheet.shape("crown", (58, 44), (x0 + 50, y0 + 40), look.ink)
    sheet.text((x0 + 124, y0 + 62), t(data.lang, "card.many" if many else "card.one"), kick, _mix(look.ink, look.panel, 0.78), "lm")
    _names(sheet, data, (x0 + 50, y0 + 96, x1 - 50, y1 - 30))

    foot = y1 + (150 if story else 114)
    people = t(data.lang, "card.people", n=data.participants)
    small, bold = _font(MEDIUM, 38 if story else 34), _font(BOLD, 44 if story else 36)
    left = margin
    if data.logo:
        foot -= 0 if story else 14  # круг ниже строки: оставляем воздух до края
        size = 124 if story else 64
        sheet.logo(data.logo, size, (margin, foot - (8 if story else 46)))
        left += size + (28 if story else 18)
    if story:
        sheet.text((left, foot), _cut(data.channel, bold, width - margin - left), bold, look.text)
        sheet.text((left, foot + 60), f"{people} · {data.signature}" if data.signature else people, small, look.muted)
    else:
        right = data.signature or ""
        room = width - margin - left - _width(people, small) - (_width(right, small) if right else 0) - 90
        channel = _cut(data.channel, bold, room)
        sheet.text((left, foot), channel, bold, look.text, "ls")
        sheet.text((left + _width(channel, bold) + 26, foot), people, small, look.muted, "ls")
        if right:
            sheet.text((width - margin, foot), right, small, look.muted, "rs")

    out = io.BytesIO()
    sheet.image.save(out, "JPEG", quality=92, subsampling=0, optimize=True)
    return out.getvalue()


# ---------------------------------------------------------------- снаружи

_cache: OrderedDict[CardData, bytes] = OrderedDict()
_lock = asyncio.Lock()  # рисуем по одной: на бесплатном сервере один слабый процессор
DRAW_FOR = 40  # секунд: дольше итоги картинку не ждут


def card_data(
    giveaway: Giveaway, channel_title: str, winners: Sequence[Participant], participants: int, bot_username: str, kind: str,
    logo: bytes | None = None,
) -> CardData:
    lang = giveaway.lang or "ru"
    prizes = giveaway.prizes or []
    people = []
    for number, winner in enumerate(winners, start=1):
        place = winner.place or number
        name = f"@{winner.username}" if winner.username else t(lang, "card.noname", tail=str(winner.user_tg_id)[-4:])
        prize = clean(prizes[min(place, len(prizes)) - 1]) if prizes else ""
        people.append((place, name, prize or None))
    return CardData(
        kind=kind, gold=giveaway.is_premium, lang=lang, title=clean(headline(giveaway.text, 90)), channel=clean(channel_title),
        winners=tuple(people), participants=participants, places=bool(prizes) and giveaway.winners_count > 1,
        signature=None if giveaway.is_premium or not bot_username else f"@{bot_username}",
        ink=(giveaway.brand or {}).get("ink"), logo=logo,
    )


async def results_card(
    giveaway: Giveaway, channel_title: str, winners: Sequence[Participant], participants: int, bot_username: str,
    kind: str = "post",
) -> bytes | None:
    """JPEG или None, если нарисовать не вышло: без картинки итоги всё равно должны выйти."""
    try:
        key, logo = (giveaway.brand or {}).get("logo"), None
        if key:
            async with session_maker() as session:
                logo = await session.scalar(select(Logo.data).where(Logo.id == key))
        data = card_data(giveaway, channel_title, winners, participants, bot_username, kind, logo)
        async with asyncio.timeout(DRAW_FOR), _lock:
            if data not in _cache:
                _cache[data] = await asyncio.to_thread(render, data)
                while len(_cache) > KEEP:
                    _cache.popitem(last=False)
            _cache.move_to_end(data)
            return _cache[data]
    except TimeoutError:
        logger.error("The results picture of giveaway #%s took too long, publishing without it", giveaway.id)
        return None
    except Exception:
        logger.exception("Cannot draw the results picture of giveaway #%s", giveaway.id)
        return None
