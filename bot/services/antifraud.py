"""Защита розыгрышей от твинков и скриптов.

Telegram не раскрывает боту телефон, IP и другие аккаунты человека, поэтому твинк
определяется по косвенным признакам, которые видны при открытии Mini App:

* device — метка устройства. Подписанный сервером случайный токен, лежит в хранилище
  браузера и в cookie. Тот же токен у другого аккаунта = почти наверняка твинк.
* fp + ip — одинаковые характеристики браузера И одна сеть. Признак слабее: так совпадают
  и твинки, и, например, два одинаковых телефона в одной семье.

Сами признаки не хранятся: в базу попадают только HMAC-хэши с солью розыгрыша (связать
человека между розыгрышами по ним нельзя), и они стираются при подведении итогов.
"""
import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import random
import re
import secrets
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

from bot.config import settings
from bot.database.models import Participant, Vote

logger = logging.getLogger(__name__)


class Protection(StrEnum):
    OFF = "off"
    STANDARD = "standard"  # то же устройство — блок, похожее — метка организатору
    STRICT = "strict"  # похожее устройство — тоже блок


class Reason(StrEnum):
    DEVICE = "device"
    SIMILAR = "similar"
    OWNER = "owner"  # исключён организатором
    QUIZ = "quiz"  # закончились попытки в викторине


_key: bytes | None = None  # из базы, см. services/keys.py


def token_key() -> bytes:
    """Ключ, с которым бот начинал: выводится из токена."""
    return hmac.new(settings.bot_token.get_secret_value().encode(), b"klyaksa-antifraud", hashlib.sha256).digest()


def current_key() -> bytes:
    return _key or token_key()


def use_key(key: bytes | None) -> None:
    global _key
    _key = key


def sign(purpose: str, value: str) -> str:
    return hmac.new(current_key(), f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------- ссылка на розыгрыш


def giveaway_code(giveaway_id: int) -> str:
    """Код для ссылки. Подпись не даёт перебирать номера и смотреть чужие (в т.ч. приватные) розыгрыши."""
    return f"{giveaway_id}-{sign('code', str(giveaway_id))[:12]}"


class Ref(NamedTuple):
    code: str
    ticket: str | None  # билет пригласившего
    source: int | None  # пост какого партнёра привёл


def split_ref(code: str) -> Ref:
    """«1-abc-r<билет>-s<партнёр>» → («1-abc», билет, партнёр). Хвосты необязательны."""
    match = re.fullmatch(r"(.+?)(?:-r([0-9a-f]{16}))?(?:-s([0-9]{1,9}))?", code)
    return Ref(match[1], match[2], int(match[3]) if match[3] else None) if match else Ref(code, None, None)


def partner_code(giveaway_id: int) -> str:
    """Приглашение каналу-партнёру. Подпись другая, поэтому из ссылки для участников его не получить."""
    return f"{giveaway_id}-{sign('partner', str(giveaway_id))[:12]}"


def parse_partner_code(code: str) -> int | None:
    head = code.split("-", 1)[0]
    if not re.fullmatch(r"[0-9]{1,9}", head):
        return None
    return int(head) if hmac.compare_digest(code.encode(), partner_code(int(head)).encode()) else None


def parse_giveaway_code(code: str) -> int | None:
    head = code.split("-", 1)[0]
    if not re.fullmatch(r"[0-9]{1,12}", head):
        return None
    return int(head) if hmac.compare_digest(code.encode(), giveaway_code(int(head)).encode()) else None


# ---------------------------------------------------------------- признаки


def issue_device_token() -> str:
    raw = secrets.token_hex(16)
    return f"{raw}.{sign('device', raw)[:24]}"


def valid_device_token(token: str | None) -> bool:
    if not token or not re.fullmatch(r"[0-9a-f]{32}\.[0-9a-f]{24}", token):
        return False
    raw, sig = token.split(".")
    return hmac.compare_digest(sig, sign("device", raw)[:24])


def client_ip(remote: str | None, forwarded: str | None) -> str | None:
    """IP клиента. X-Forwarded-For верим, только если запрос пришёл от локального прокси (ngrok, nginx),
    и берём последний адрес: его дописал сам прокси, а предыдущие клиент мог подделать."""
    try:
        addr = ipaddress.ip_address(remote or "")
        if forwarded and (addr.is_loopback or addr.is_private):
            addr = ipaddress.ip_address(forwarded.split(",")[-1].strip())
    except ValueError:
        return None
    if not addr.is_global:
        return None
    # В IPv6 каждое устройство меняет адрес внутри своей /64 — сравниваем сеть целиком.
    return str(ipaddress.ip_network(f"{addr}/64", strict=False)) if addr.version == 6 else str(addr)


@dataclass(slots=True, frozen=True)
class Signals:
    device_hash: str
    fp_hash: str
    ip_hash: str | None


def make_signals(giveaway_id: int, device_token: str, fingerprint: str, ip: str | None) -> Signals:
    def h(kind: str, value: str) -> str:
        return sign(f"{kind}:{giveaway_id}", value)[:32]

    return Signals(h("d", device_token), h("f", fingerprint), h("i", ip) if ip else None)


@dataclass(slots=True, frozen=True)
class Verdict:
    blocked: bool
    reason: Reason | None = None
    match_user_id: int | None = None


def judge(level: str, signals: Signals, user_id: int, similar: Sequence[Participant | Vote]) -> Verdict:
    """similar — участники этого розыгрыша, у которых совпал хотя бы один признак."""
    others = [p for p in similar if p.user_tg_id != user_id]
    for p in others:
        if p.device_hash == signals.device_hash:
            return Verdict(True, Reason.DEVICE, p.user_tg_id)
    for p in others:
        if signals.ip_hash and p.ip_hash == signals.ip_hash and p.fp_hash == signals.fp_hash:
            return Verdict(level == Protection.STRICT, Reason.SIMILAR, p.user_tg_id)
    return Verdict(False)


# ---------------------------------------------------------------- проверка «не бот»: найди нужную Кляксу


class _Poses:
    """Позы маскота из webapp/klyaksa.js — читаются один раз."""

    def __init__(self) -> None:
        self._data: dict[str, str] | None = None

    def get(self) -> dict[str, str]:
        if self._data is None:
            path = Path(__file__).resolve().parents[2] / "webapp" / "klyaksa.js"
            source = path.read_text(encoding="utf-8")
            self._data = json.loads(source[source.index("{"): source.rindex("}") + 1])
        return self._data


_poses = _Poses()
_rng = random.SystemRandom()

CHALLENGE_TTL = 180
CHALLENGE_SIZE = 6
MAX_FAILS = 5
MAX_WORDS = 10  # столько раз можно ошибиться в кодовом слове
FAIL_WINDOW = 600


def _redraw(svg: str) -> str:
    """Чуть сдвигает линии рисунка, чтобы картинку нельзя было узнать простым сравнением текста."""
    def path(match: re.Match[str]) -> str:
        return 'd="' + re.sub(r"\d+\.\d", lambda n: f"{float(n.group()) + _rng.uniform(-0.3, 0.3):.1f}", match.group(1)) + '"'

    body = re.sub(r'd="([^"]+)"', path, svg)
    inner = body[body.index(">") + 1: body.rindex("</svg>")]
    angle, scale, flip = _rng.uniform(-12, 12), _rng.uniform(0.82, 0.96), _rng.choice((1, -1))
    return ('<svg viewBox="0 0 220 214" aria-hidden="true">'
            f'<g transform="translate(110 107) rotate({angle:.1f}) scale({scale * flip:.2f} {scale:.2f}) translate(-110 -107)">'
            f"{inner}</g></svg>")


@dataclass(slots=True)
class _Challenge:
    id: str
    answer: int
    expires: float


class ChallengeStore:
    """Задания в памяти: на пару (розыгрыш, человек) живёт одно, каждое — на одну попытку."""

    def __init__(self) -> None:
        self._items: OrderedDict[tuple[int, int], _Challenge] = OrderedDict()
        self._fails: dict[tuple[str, int], list[float]] = {}

    def locked(self, user_id: int, what: str = "cat") -> bool:
        """Слишком много ошибок за последние минуты. what — где: cat (найди Кляксу) или word (кодовое слово)."""
        fresh = [x for x in self._fails.get((what, user_id), []) if time.monotonic() - x < FAIL_WINDOW]
        if fresh:
            self._fails[(what, user_id)] = fresh
        else:
            self._fails.pop((what, user_id), None)
        return len(fresh) >= (MAX_FAILS if what == "cat" else MAX_WORDS)

    def fail(self, user_id: int, what: str = "cat") -> None:
        self._fails.setdefault((what, user_id), []).append(time.monotonic())

    def create(self, giveaway_id: int, user_id: int) -> tuple[str, str, list[str]]:
        now = time.monotonic()
        while self._items and next(iter(self._items.values())).expires < now:
            self._items.popitem(last=False)
        poses = _poses.get()
        target = _rng.choice(list(poses))
        rest = [m for m in poses if m != target]
        wrong = rest + [_rng.choice(rest) for _ in range(CHALLENGE_SIZE - 1 - len(rest))]
        moods = [target, *wrong[: CHALLENGE_SIZE - 1]]
        _rng.shuffle(moods)
        item = _Challenge(secrets.token_urlsafe(12), moods.index(target), now + CHALLENGE_TTL)
        self._items.pop((giveaway_id, user_id), None)
        self._items[(giveaway_id, user_id)] = item
        return item.id, target, [_redraw(poses[m]) for m in moods]

    def check(self, giveaway_id: int, user_id: int, challenge_id: object, answer: object) -> bool:
        item = self._items.pop((giveaway_id, user_id), None)
        if item is None or item.id != challenge_id or item.expires < time.monotonic():
            return False
        if type(answer) is int and answer == item.answer:
            return True
        self.fail(user_id)
        return False


challenges = ChallengeStore()

# Два аккаунта с одного устройства могут нажать «Участвовать» одновременно: сверку и запись
# делаем по очереди в пределах розыгрыша. Замков немного, поэтому они не удаляются.
_locks: dict[int, asyncio.Lock] = {}


def giveaway_lock(giveaway_id: int) -> asyncio.Lock:
    return _locks.setdefault(giveaway_id, asyncio.Lock())
