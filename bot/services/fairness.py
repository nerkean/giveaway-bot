"""Проверяемая честность: победителей определяет публичный маяк случайности drand, а не бот.

1. Каждый участник получает случайный анонимный билет.
2. Когда приём закрыт, список билетов замораживается.
3. Берётся число маяка из первого раунда ПОСЛЕ закрытия. Номер раунда однозначно следует из времени,
   поэтому «перебросить» его нельзя, а предсказать заранее не может никто, включая владельца бота.
4. Билеты сортируются по SHA-256("<число маяка>:<билет>"). Побеждают первые, кто выполнил условия;
   при замене победителя берётся следующий по этому же порядку.

В «угадай число» и в конкурсе билеты сначала сортируются по результату (меньше ошибка или больше голосов),
а число маяка решает только при равенстве. Загаданное число заранее «запечатано» отпечатком (seal).

Повторить расчёт может кто угодно: webapp/verify.html делает это в браузере.
"""
import asyncio
import hashlib
import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

import aiohttp

from bot.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

# Сеть quicknet: https://docs.drand.love — раунд каждые 3 секунды.
CHAIN = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
GENESIS, PERIOD = 1692803367, 3
# Официальные адреса из docs.drand.love. Спрашиваем все сразу: ответ у них один и тот же.
HOSTS = ("https://api.drand.sh", "https://drand.cloudflare.com", "https://api2.drand.sh", "https://api3.drand.sh")
# Если маяк недоступен дольше, итоги не держим: число придумает бот, и страница проверки честно это покажет.
GIVE_UP_AFTER = timedelta(minutes=10)


class BeaconUnavailable(Exception):
    """Маяк пока не ответил — попробуем позже."""


@dataclass(slots=True, frozen=True)
class Beacon:
    round: int
    randomness: str
    signature: str


def round_after(moment: datetime) -> int:
    """Первый раунд, который выйдет строго позже moment. Раунд n выходит в GENESIS + (n - 1) * PERIOD."""
    return (int(ensure_utc(moment).timestamp()) - GENESIS) // PERIOD + 2


def round_time(number: int) -> float:
    return GENESIS + (number - 1) * PERIOD


def draw_order(tickets: Iterable[str], randomness: str, scores: Mapping[str, int] | None = None, *, most: bool = False) -> list[str]:
    """scores — результат каждого билета: побеждает меньший (ошибка), а при most — больший (голоса)."""
    def key(ticket: str) -> tuple[int, str]:
        score = (scores or {}).get(ticket, 0)
        return (-score if most else score), hashlib.sha256(f"{randomness}:{ticket}".encode()).hexdigest()

    return sorted(tickets, key=key)


def seal(answer: int, salt: str) -> str:
    """Отпечаток загаданного числа. Публикуется сразу, а число и соль — вместе с итогами: подменить ответ нельзя."""
    return hashlib.sha256(f"{answer}:{salt}".encode()).hexdigest()


def fingerprint(tickets: Iterable[str]) -> str:
    """Отпечаток списка: изменится, если добавить, убрать или заменить хотя бы один билет."""
    return hashlib.sha256("\n".join(sorted(tickets)).encode()).hexdigest()


def parse_beacon(data: object, number: int) -> Beacon:
    if not isinstance(data, dict) or data.get("round") != number:
        raise ValueError("wrong round")
    signature = str(data.get("signature", ""))
    if not re.fullmatch(r"[0-9a-f]{96}", signature):
        raise ValueError("bad signature")
    # Число маяка — это всегда SHA-256 его подписи.
    randomness = hashlib.sha256(bytes.fromhex(signature)).hexdigest()
    if data.get("randomness", randomness) != randomness:
        raise ValueError("randomness does not match the signature")
    return Beacon(number, randomness, signature)


async def _ask(http: aiohttp.ClientSession, host: str, number: int, attempt: int) -> Beacon:
    # Со второй попытки обходим кэш сервера: он мог запомнить пустой ответ, если раунд спросили на миг раньше.
    async with http.get(f"{host}/{CHAIN}/public/{number}" + (f"?try={attempt}" if attempt else "")) as response:
        response.raise_for_status()
        return parse_beacon(await response.json(content_type=None), number)


async def fetch_beacon(number: int) -> Beacon:
    """Ждёт выхода раунда и берёт первый верный ответ. BeaconUnavailable — если не ответил ни один сервер.

    Зависший сервер никого не задерживает: через пару секунд спрашиваем снова, а его ответ продолжаем ждать."""
    await asyncio.sleep(max(0.0, round_time(number) - utcnow().timestamp()) + 1)
    clock = asyncio.get_running_loop().time
    asked: set[asyncio.Task[Beacon]] = set()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6), trust_env=True) as http:
        try:
            for attempt in range(6):
                asked |= {asyncio.create_task(_ask(http, host, number, attempt)) for host in HOSTS}
                until = clock() + 1.5 + attempt / 2
                while asked and until > clock():
                    done, asked = await asyncio.wait(asked, timeout=until - clock(), return_when=asyncio.FIRST_COMPLETED)
                    for task in done:
                        try:
                            return task.result()
                        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
                            logger.info("drand round %s: %s", number, type(error).__name__)
                await asyncio.sleep(max(0.0, until - clock()))
        finally:
            for task in asked:
                task.cancel()
            await asyncio.gather(*asked, return_exceptions=True)
    raise BeaconUnavailable(f"drand round {number} is not available")
