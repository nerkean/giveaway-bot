"""Тесты не ходят в интернет: Telegram заменён объектом FakeTelegram.

По умолчанию база — временный SQLite. Чтобы проверить на PostgreSQL: TEST_DATABASE_URL=postgresql://…
(тесты полностью очищают эту базу, поэтому рабочую не указывайте).
"""
import asyncio
import datetime as dt
import functools
import hashlib
import hmac
import itertools
import json
import os
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

TOKEN = "42:TESTTOKEN"
os.environ.update(
    BOT_TOKEN=TOKEN,
    ADMIN_IDS="900",
    WEB_PORT="0",
    PUBLIC_URL="https://example.test",
    SUPPORT_CONTACT="@support",
    BROADCAST_DELAY="0",
    PRICE_POST="50",  # тесты не зависят от того, какие цены стоят сейчас
    PRICE_SUBSCRIPTION="150",
    PRICE_BRAND="450",
    PRICE_YEAR="1200",
    PRICE_BRAND_YEAR="3600",
    COUNTER_UPDATE_INTERVAL="0",
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL")
    or f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/test.db",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aiohttp
import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher, methods
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
)
from aiogram.types import (
    CallbackQuery,
    Chat,
    ChatMemberLeft,
    ChatMemberMember,
    File,
    FSInputFile,
    Gift,
    Gifts,
    Message,
    PhotoSize,
    StarAmount,
    StarTransactions,
    Sticker,
    Update,
    User,
)
from aiohttp.test_utils import TestClient, TestServer

from bot.database import crud
from bot.database.engine import engine, init_db, session_maker
from bot.database.models import Base
from bot.main import create_dispatcher
from bot.services import antifraud, fairness, giveaway_post
from bot.services import scheduler as gw_scheduler
from bot.services.giveaway_flow import publish_giveaway
from bot.web.server import create_app

OWNER, CHANNEL = 100, -1001


class FakeTelegram(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[Any] = []
        self.subscribers: set[int] = set(range(1, 60)) | {OWNER}
        self.offline = False  # нет связи с Telegram
        self.blocked: set[int] = set()  # кто заблокировал бота
        self._ids = itertools.count(500)
        self.transactions: list[Any] = []  # список операций со звёздами
        self.errors: dict[type, Exception] = {}  # какой метод какой ошибкой ответит
        self.files: dict[int, list[bytes]] = defaultdict(list)  # присланные файлы по чатам
        self.stored: dict[str, bytes] = {}  # что бот скачает по file_id

    async def close(self) -> None: ...

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncIterator[bytes]:
        url = str(kwargs.get("url") or args[0])
        yield next((data for name, data in self.stored.items() if url.endswith(name)), b"JPEG")

    def sent(self, chat_id: int) -> list[str]:
        """Тексты новых сообщений в чат."""
        return [
            getattr(c, "text", None) or c.caption for c in self.calls
            if isinstance(c, (methods.SendMessage, methods.SendPhoto)) and c.chat_id == chat_id
        ]

    async def make_request(self, bot: Bot, method: Any, timeout: int | None = None) -> Any:
        if isinstance(method, methods.GetMe):
            return User(id=42, is_bot=True, first_name="K", username="klyaksaa_app")
        if self.offline:
            raise TelegramNetworkError(method=method, message="offline")
        if getattr(method, "chat_id", None) in self.blocked:
            raise TelegramForbiddenError(method=method, message="bot was blocked by the user")
        if type(method) in self.errors:
            raise self.errors[type(method)]
        self.calls.append(method)
        now = dt.datetime.now(dt.UTC)
        if isinstance(method, methods.CreateInvoiceLink):
            return "https://t.me/$invoice"
        if isinstance(method, methods.GetStarTransactions):
            return StarTransactions(transactions=self.transactions[method.offset:method.offset + method.limit])
        if isinstance(method, methods.GetMyStarBalance):
            return StarAmount(amount=1234)
        if isinstance(method, methods.GetAvailableGifts):
            return Gifts(gifts=[make_gift(*item) for item in (("bear", 15, "🧸"), ("cake", 50, "🎂"), ("rare", 100, "💎", 500))])
        if isinstance(method, methods.GetChat):
            raise TelegramBadRequest(method=method, message="chat not found")
        if isinstance(method, methods.GetChatMember):
            user = User(id=method.user_id, is_bot=False, first_name="u")
            return ChatMemberMember(user=user) if user.id in self.subscribers else ChatMemberLeft(user=user)
        if isinstance(method, methods.SendDocument) and isinstance(method.document, FSInputFile):
            self.files[method.chat_id].append(Path(method.document.path).read_bytes())
        if isinstance(method, methods.GetFile):
            return File(file_id=method.file_id, file_unique_id="u", file_path=method.file_id)
        if isinstance(method, (methods.SendPhoto, methods.SendMessage, methods.SendDocument)):
            chat = Chat(id=method.chat_id, type="private" if method.chat_id > 0 else "channel")
            extra = (
                {"photo": [PhotoSize(file_id="FILE", file_unique_id="u", width=1, height=1)]}
                if isinstance(method, methods.SendPhoto) else {"text": getattr(method, "text", None)}
            )
            return Message(message_id=next(self._ids), date=now, chat=chat, **extra)
        return True


def make_gift(gift_id: str, stars: int, emoji: str, supply: int | None = None) -> Gift:
    sticker = Sticker(file_id=f"S{gift_id}", file_unique_id="s", type="regular", width=1, height=1, is_animated=True, is_video=False, emoji=emoji)
    return Gift(id=gift_id, sticker=sticker, star_count=stars, total_count=supply)


def init_data(user_id: int, lang: str = "ru", age: int = 0) -> str:
    """Подписанные данные запуска, как их присылает Telegram."""
    fields = {
        "auth_date": str(int(time.time()) - age),
        "user": json.dumps({"id": user_id, "first_name": f"u{user_id}", "username": f"u{user_id}", "language_code": lang}),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    return urlencode({**fields, "hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()})


async def fake_beacon(number: int) -> fairness.Beacon:
    """Маяк без интернета: для каждого раунда всегда одно и то же число."""
    signature = hashlib.sha384(str(number).encode()).hexdigest()
    return fairness.parse_beacon({"round": number, "signature": signature}, number)


class Api:
    def __init__(self, client: TestClient) -> None:
        self.client = client

    async def __call__(
        self, method: str, path: str, user: int = OWNER, *, device: str | None = None, ip: str = "8.8.8.8", **kw: Any
    ) -> tuple[int, Any, str | None]:
        """(статус, JSON, выданная метка устройства)."""
        headers = {"X-Telegram-Init-Data": init_data(user), "X-Forwarded-For": ip}
        if device:
            headers["X-Klyaksa-Device"] = device
        response = await self.client.request(method, path, headers=headers, **kw)
        return response.status, await response.json(), response.headers.get("X-Klyaksa-Device")


@pytest_asyncio.fixture(autouse=True)
async def database() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await init_db()
    yield
    # Порядок как при остановке бота. Прерванная правка сообщения иначе оставила бы открытую транзакцию,
    # и PostgreSQL не дал бы следующему тесту пересоздать таблицы.
    await gw_scheduler.close_background()
    await giveaway_post.counter_updater.close()
    await giveaway_post.results_updater.close()
    await engine.dispose()


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(antifraud, "challenges", antifraud.ChallengeStore())
    monkeypatch.setattr("bot.web.join_api.challenges", antifraud.challenges)
    monkeypatch.setattr(antifraud, "_locks", {})
    monkeypatch.setattr(gw_scheduler, "CHECK_DELAY", 0)
    monkeypatch.setattr("bot.services.insight.CHECK_DELAY", 0)
    monkeypatch.setattr("bot.services.billing._offset", 0)
    monkeypatch.setattr("bot.services.gifts._catalog", (0.0, []))
    monkeypatch.setattr(fairness, "fetch_beacon", fake_beacon)
    # Таймеры в тестах не нужны: завершение вызываем сами.
    monkeypatch.setattr("bot.services.giveaway_flow.schedule_finish", lambda *a, **k: None)
    for place in ("giveaway_flow", "planner", "scheduler"):
        monkeypatch.setattr(f"bot.services.{place}.schedule_publish", lambda *a, **k: None)


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
def bot(telegram: FakeTelegram) -> Bot:
    return Bot(TOKEN, session=telegram, default=DefaultBotProperties(parse_mode="HTML"))


@pytest_asyncio.fixture
async def api(bot: Bot) -> AsyncIterator[Api]:
    client = TestClient(TestServer(create_app(bot)), cookie_jar=aiohttp.DummyCookieJar())
    await client.start_server()
    yield Api(client)
    await client.close()


@pytest_asyncio.fixture
async def giveaway(bot: Bot) -> int:
    return await make_giveaway(bot)


@functools.lru_cache
def dispatcher() -> Dispatcher:
    """Один на все тесты: роутеры aiogram подключаются к диспетчеру один раз за процесс."""
    return create_dispatcher()


async def press(bot: Bot, data: str, user: int, chat: int | None = None) -> None:
    """Нажатие кнопки под сообщением бота (chat — если оно в канале)."""
    who = User(id=user, is_bot=False, first_name="u", username=f"u{user}", language_code="ru")
    place = Chat(id=chat or user, type="channel" if chat else "private")
    message = Message(message_id=5, date=dt.datetime.now(dt.UTC), chat=place, text="…")
    query = CallbackQuery(id="1", from_user=who, chat_instance="x", data=data, message=message)
    await dispatcher().feed_update(bot, Update(update_id=1, callback_query=query))


async def drain() -> None:
    """Дожидается фоновой работы: личных сообщений и правок."""
    while tasks := [*gw_scheduler._tasks, *giveaway_post.results_updater.tasks, *giveaway_post.counter_updater.tasks]:
        await asyncio.gather(*tasks)
        await asyncio.sleep(0)  # gather уже законченных задач не отдаёт управление, и отметка о них не снялась бы никогда


async def edit(giveaway_id: int, **values: Any) -> None:
    async with session_maker() as session:
        await crud.update_giveaway(session, giveaway_id, **values)


async def make_giveaway(
    bot: Bot, *, people: int = 5, winners: int = 1, protection: str = "standard", **values: Any
) -> int:
    """Опубликованный розыгрыш OWNER в канале CHANNEL с участниками 1…people. values — прямо в запись."""
    async with session_maker() as session:
        await crud.upsert_user(session, OWNER, "owner", "O")
        await crud.upsert_channel(session, OWNER, CHANNEL, "Канал", "testch")
        item = await publish_giveaway(
            bot, session, owner_tg_id=OWNER, lang="ru", channel_chat_id=CHANNEL, text="Приз", winners=winners,
            end_at=dt.datetime.now(dt.UTC) + dt.timedelta(hours=3), required=[CHANNEL], protection=protection,
        )
        for user_id in range(1, people + 1):
            await crud.add_participant(session, item.id, user_id, f"u{user_id}")
    if values:
        await edit(item.id, **values)
    return item.id
