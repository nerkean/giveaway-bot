"""Попытки взлома: каждая должна провалиться. Плюс пароль на копию и ключ подписей, который не зависит от токена."""
import json
import re
import zipfile
from urllib.parse import parse_qsl, urlencode

import pytest
from aiogram import methods
from aiohttp.test_utils import TestClient, TestServer
from conftest import OWNER, dispatcher, init_data, make_giveaway
from pydantic import SecretStr

from bot.config import settings
from bot.services import antifraud, backup, keys
from bot.services.antifraud import giveaway_code, parse_giveaway_code
from bot.utils import vault
from bot.web import server
from bot.web.limits import LIMITER, STRANGERS, RateLimiter

ADMIN, STRANGER = 900, 666


@pytest.fixture(autouse=True)
def fresh_key(monkeypatch):
    monkeypatch.setattr(antifraud, "_key", None)
    monkeypatch.setattr(backup, "_failed_at", None)


def endless(app):
    app[LIMITER]._capacity = app[STRANGERS]._capacity = 1e9
    app[LIMITER]._refill = app[STRANGERS]._refill = 1e9


def addresses(app):
    return sorted({(r.method, r.resource.canonical) for r in app.router.routes()
                   if r.resource and r.resource.canonical.startswith("/api/") and r.method != "HEAD"})


async def test_no_entry_without_a_signature(api):
    app = api.client.app
    endless(app)
    good = dict(parse_qsl(init_data(OWNER)))
    forged = urlencode({**good, "user": json.dumps({"id": ADMIN, "first_name": "admin"})})
    unsigned = urlencode({key: value for key, value in good.items() if key != "hash"})
    assert len(addresses(app)) > 70
    for method, path in addresses(app):
        for data in ("", "x", forged, unsigned):
            response = await api.client.request(method, re.sub(r"\{\w+\}", "1", path), headers={"X-Telegram-Init-Data": data})
            assert response.status == 401, (method, path, data[:20])


async def test_stranger_gets_nothing(bot, api):
    gid = await make_giveaway(bot)
    endless(api.client.app)
    body = {"on": True, "user_id": 1, "action": "exclude", "id": 1, "hidden": True}
    for method, path in addresses(api.client.app):
        if "/admin" in path or "{gid}" in path:
            url = path.replace("{gid}", str(gid)).replace("{pid}", "1").replace("{lid}", "1")
            status, *_ = await api(method, url, STRANGER, **({} if method in ("GET", "DELETE") else {"json": body}))
            assert status == 404, (method, path, status)


async def test_files_and_codes(bot, api):
    gid = await make_giveaway(bot)
    for path in ("/app/../.env", "/app/%2e%2e/.env", "/app/..%2f.env", "/app/%2e%2e%2fbot/config.py", "/app//etc/passwd", "/.env", "/.git/config"):
        assert (await api.client.get(path)).status == 404, path
    for code in (str(gid), f"{gid}-", f"{gid}-000000000000", "1' OR 1=1--"):
        assert (await api.client.get(f"/verify/{code}")).status == 404
        assert (await api("GET", f"/api/join/{code}", STRANGER))[0] == 404


async def test_fake_telegram(bot):
    async with TestClient(TestServer(server.create_app(bot, dispatcher()))) as client:
        for headers in ({}, {"X-Telegram-Bot-Api-Secret-Token": "guess"}):
            assert (await client.post(server.WEBHOOK_PATH, json={"update_id": 1}, headers=headers)).status == 401


async def test_guessing_is_stopped(bot, api):
    """Подбор кодов упирается в предел, а вошедших людей и зрителей эфира с того же IP это не задевает."""
    gid = await make_giveaway(bot, live=True)
    app = api.client.app
    app[LIMITER]._capacity = 1e9
    statuses = [(await api.client.get(f"/logo/{number:016x}.jpg", headers={"X-Forwarded-For": "8.8.8.8"})).status for number in range(80)]
    assert statuses[0] == 404 and statuses[-1] == 429
    assert (await api("GET", "/api/me"))[0] == 200
    assert (await api.client.get(f"/live/{giveaway_code(gid)}", headers={"X-Forwarded-For": "8.8.8.8"})).status == 200
    assert (await api.client.get("/logo/1.jpg", headers={"X-Forwarded-For": "9.9.9.9"})).status == 404


def test_empty_bucket_refuses_free_requests():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0], capacity=2, refill=1)
    assert limiter.allow("a", 1) and limiter.allow("a", 1) and not limiter.allow("a", 0)
    now[0] = 5
    assert limiter.allow("a", 0)


async def test_page_headers(api):
    for path in ("/app/", "/app/app.js", "/app/privacy.html", "/api/me", "/health"):
        headers = (await api.client.get(path)).headers
        assert "'unsafe-inline'" not in headers["Content-Security-Policy"].split("script-src")[1].split(";")[0]
        assert "telegram.org" in headers["Content-Security-Policy"].split("frame-ancestors")[1]
        assert headers["X-Content-Type-Options"] == "nosniff" and "aiohttp" not in headers["Server"]
    for page in server.WEBAPP_DIR.glob("*.html"):  # встроенный код эти правила не пропустят
        assert not re.search(r"<script>|<script [^>]*>[^<]|\son\w+=", page.read_text(encoding="utf-8")), page.name
    for script in server.WEBAPP_DIR.glob("*.js"):
        assert not re.search(r"""<[^>]*\son[a-z]{4,}=\\?["']""", script.read_text(encoding="utf-8")), script.name


# ---------------------------------------------------------------- ключ подписей


async def test_links_survive_a_new_token(monkeypatch):
    await keys.load()
    code = giveaway_code(7)
    monkeypatch.setattr(antifraud, "_key", None)  # перезапуск с новым токеном
    monkeypatch.setattr(settings, "bot_token", SecretStr("43:NEW"))
    assert parse_giveaway_code(code) is None
    await keys.load()
    assert parse_giveaway_code(code) == 7


def test_old_links_still_work(monkeypatch):
    """Первый запуск этой версии: ключ тот же, что выводился из токена."""
    assert antifraud.current_key() == antifraud.token_key()


# ---------------------------------------------------------------- пароль на копию


def test_vault(tmp_path):
    source, locked, opened = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    source.write_bytes(b"secret people" * 1000)
    vault.lock(source, locked, "пароль")
    assert vault.is_locked(locked) and not vault.is_locked(source) and b"secret" not in locked.read_bytes()
    assert vault.unlock(locked, opened, "пароль") and opened.read_bytes() == source.read_bytes()
    assert not vault.unlock(locked, opened, "другой")
    data = bytearray(locked.read_bytes())
    data[-20] ^= 1
    locked.write_bytes(data)
    assert not vault.unlock(locked, opened, "пароль")


async def test_locked_copy(bot, api, telegram, monkeypatch, tmp_path):
    from test_backup import press, send_file

    gid = await make_giveaway(bot, people=4)
    assert (await api("GET", "/api/admin", ADMIN))[1]["backup_locked"] is False
    monkeypatch.setattr(settings, "backup_password", SecretStr("длинный пароль"))
    assert (await api("GET", "/api/admin", ADMIN))[1]["backup_locked"] is True
    await backup.send(bot)
    sent = [c for c in telegram.calls if isinstance(c, methods.SendDocument)][-1]
    raw = telegram.files[ADMIN][-1]
    assert sent.document.filename.endswith(".klyaksa") and "под паролем" in sent.caption and b"users.jsonl" not in raw
    telegram.stored["FILE1"] = raw
    monkeypatch.setattr(settings, "backup_password", None)
    await send_file(bot, name="k.klyaksa")
    assert "BACKUP_PASSWORD" in telegram.sent(ADMIN)[-1]
    monkeypatch.setattr(settings, "backup_password", SecretStr("не тот"))
    await send_file(bot, name="k.klyaksa")
    assert "другой пароль" in telegram.sent(ADMIN)[-1]
    monkeypatch.setattr(settings, "backup_password", SecretStr("длинный пароль"))
    await send_file(bot, name="k.klyaksa")
    await press(bot, ADMIN, "bk:restore:0")
    assert "База восстановлена" in telegram.sent(ADMIN)[-1]
    assert (await api("GET", f"/api/giveaways/{gid}"))[0] == 200


async def test_plain_copy_is_a_zip(bot, telegram):
    await make_giveaway(bot, people=1)
    await backup.send(bot)
    import io
    assert "meta.json" in zipfile.ZipFile(io.BytesIO(telegram.files[ADMIN][-1])).namelist()
