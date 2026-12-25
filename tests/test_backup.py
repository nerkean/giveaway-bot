"""Копия базы: в файле есть всё, восстановление ничего не портит и не объявляет, не дарит и не платит второй раз."""
import asyncio
import datetime as dt
import json
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from aiogram import methods
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import (
    CallbackQuery,
    Chat,
    Document,
    Message,
    StarTransaction,
    TransactionPartnerUser,
    Update,
    User,
)
from conftest import CHANNEL, OWNER, dispatcher, drain, edit, make_giveaway
from sqlalchemy import select, update

from bot.database import crud, flags
from bot.database import gifts as gift_db
from bot.database.engine import engine, session_maker
from bot.database.models import (
    Backup,
    Draw,
    GiftSend,
    Giveaway,
    GiveawayStatus,
    Logo,
    Participant,
    Payment,
    Visit,
)
from bot.services import backup, billing, gifts, prizes
from bot.services import scheduler as gw
from bot.utils.time import ensure_utc, utcnow

ADMIN, HOUR, DAY = 900, timedelta(hours=1), timedelta(days=1)
BEAR = {"id": "bear", "stars": 15, "emoji": "🧸"}


@pytest.fixture(autouse=True)
def no_failures(monkeypatch):
    monkeypatch.setattr(backup, "_failed_at", None)


@pytest.fixture
def copy(tmp_path) -> Path:
    return tmp_path / "copy.zip"


async def everything() -> dict[str, list[dict]]:
    async with engine.connect() as conn:
        return {table.name: [dict(row._mapping) for row in await conn.execute(select(table).order_by(*table.primary_key.columns))]
                for table in backup.tables()}


async def giveaway(gid) -> Giveaway:
    async with session_maker() as session:
        found = await crud.get_giveaway(session, gid)
        assert found is not None
        return found


# ---------------------------------------------------------------- файл


async def fill(bot) -> int:
    """По записи каждого непростого вида: даты, JSON, картинка, составной ключ."""
    gid = await make_giveaway(bot, people=12, prizes=["Худи «Клякса»", "Стикеры"], winners=2)
    async with session_maker() as session:
        session.add(Logo(id="abc", data=b"\x89PNG\x00\xff"))
        session.add(Visit(giveaway_id=gid, user_tg_id=3, needed=[CHANNEL]))
        await session.commit()
        await flags.turn(session, flags.YEAR, on=True)
        await billing.record_payment(session, user_id=OWNER, kind="gifts", stars=17, charge_id="g1", paid_at=utcnow(), parts={"gifts": 15, "fee": 2, "post": 0})
        await crud.upsert_channel(session, OWNER, -1005, "Ещё один 🐈", None)
    return gid


async def test_the_same_after_restoring(bot, copy):
    await fill(bot)
    before = await everything()
    counts = await backup.dump(copy)
    assert counts["participants"] == 12 and counts["logos"] == 1 and "backups" not in counts
    meta = backup.read_meta(copy)
    assert meta and meta.counts == counts
    # после копии всё переменилось
    async with session_maker() as session:
        await crud.delete_user_data(session, 5)
        await crud.upsert_user(session, 777, "late", "Поздний")
    await edit(1, text="Другой текст")
    done = await backup.load(copy)
    assert await everything() == before and (done.moved, done.planned) == ([], [])
    # счётчики базы не сбились: новые записи получают свободные номера
    async with session_maker() as session:
        await crud.upsert_user(session, 778, "new", "Новый")
        await crud.add_participant(session, 1, 40, "u40")
    assert (await make_giveaway(bot, people=1)) == 2


async def test_all_or_nothing(bot, copy, tmp_path):
    await fill(bot)
    await backup.dump(copy)
    broken = tmp_path / "broken.zip"
    with zipfile.ZipFile(copy) as old, zipfile.ZipFile(broken, "w") as new:
        for name in old.namelist():
            data = old.read(name)
            new.writestr(name, data.replace(b'"user_tg_id": 7', b'"user_tg_id": 6') if name == "participants.jsonl" else data)  # два одинаковых участника
    await edit(1, text="Живой текст")
    before = await everything()
    with pytest.raises(Exception, match="(?i)unique|duplicate"):
        await backup.load(broken)
    assert await everything() == before


async def test_people_join_meanwhile(bot, copy):
    """Базу меняют на ходу: чужие записи ждут и не срывают восстановление, а номера не путаются."""
    gid = await make_giveaway(bot, people=50)
    await backup.dump(copy)

    async def join(user):
        await asyncio.sleep(user % 7 / 200)
        async with session_maker() as session:
            if user % 2:  # встречный порядок таблиц: сначала дочерняя, потом родительская
                session.add(Participant(giveaway_id=gid, user_tg_id=user))
                await session.flush()
                await session.execute(update(Giveaway).where(Giveaway.id == gid).values(text="Правка"))
                return await session.commit()
            return await crud.add_participant(session, gid, user, f"u{user}")

    results = await asyncio.gather(backup.load(copy), *(join(user) for user in range(100, 130)), return_exceptions=True)
    assert not isinstance(results[0], BaseException), results[0]
    async with session_maker() as session:
        people = list(await session.scalars(select(Participant.user_tg_id).where(Participant.giveaway_id == gid)))
        assert set(range(1, 51)) <= set(people) and len(people) == len(set(people))
        assert await crud.add_participant(session, gid, 200, "last")


async def test_older_and_foreign_files(bot, copy, tmp_path):
    await fill(bot)
    await backup.dump(copy)

    def change(edit_meta=None, drop=(), rows=None):
        path = tmp_path / "changed.zip"
        with zipfile.ZipFile(copy) as old, zipfile.ZipFile(path, "w") as new:
            for name in old.namelist():
                if name in drop:
                    continue
                data = old.read(name)
                if name == "meta.json" and edit_meta:
                    data = json.dumps({**json.loads(data), **edit_meta}).encode()
                if name == "users.jsonl" and rows:
                    data = b"\n".join(json.dumps(rows(json.loads(line))).encode() for line in data.splitlines())
                new.writestr(name, data)
        return path

    assert backup.read_meta(change({"app": "other"})) is None
    for path in (change({"format": 2}), change(drop=("giveaways.jsonl",))):
        with pytest.raises(backup.BadCopy):
            backup.read_meta(path)
    plain = tmp_path / "plain.zip"
    with zipfile.ZipFile(plain, "w") as archive:
        archive.writestr("a.txt", "привет")
    (tmp_path / "text.zip").write_text("не архив")
    assert backup.read_meta(plain) is None and backup.read_meta(tmp_path / "text.zip") is None

    # копия прежней версии: без новых таблиц и колонок, зато с колонкой, которой больше нет
    def older(row):
        return {**{key: value for key, value in row.items() if key not in ("menu_url", "digest", "new_at")}, "gone": 1}

    await backup.load(change(drop=("gold_links.jsonl", "gold_visits.jsonl"), rows=older))
    async with session_maker() as session:
        user = await crud.get_user(session, OWNER)
        assert user and user.digest is False and user.menu_url is None


# ---------------------------------------------------------------- прошлое не повторяется


async def test_overdue_is_moved(bot, api, telegram, copy):
    late = await make_giveaway(bot, people=3)
    fine = await make_giveaway(bot, people=3)
    halfway = await make_giveaway(bot, people=3)
    plan = await make_giveaway(bot, people=0)
    await edit(late, end_at=utcnow() - HOUR)
    await edit(halfway, status=GiveawayStatus.FINISHED, stage="drawing", stage_at=utcnow(), closed_at=utcnow(), end_at=utcnow())
    now = utcnow()
    await edit(plan, status=GiveawayStatus.SCHEDULED, message_id=None, publish_at=now - HOUR, end_at=now + 2 * HOUR)
    async with session_maker() as session:
        session.add(Draw(giveaway_id=halfway, beacon_round=5, tickets=["a"], closed_at=utcnow(), frozen_at=utcnow()))
        await session.commit()
    await backup.dump(copy)
    telegram.calls.clear()
    report = await backup.restore(bot, copy)
    assert "Розыгрышей с прошедшим сроком: 3" in report
    for gid in (late, halfway):
        g = await giveaway(gid)
        assert g.status == GiveawayStatus.ACTIVE and timedelta(hours=23) < ensure_utc(g.end_at) - utcnow() < timedelta(hours=25)
        assert g.stage is None and g.closed_at is None
    g = await giveaway(plan)
    assert g.status == GiveawayStatus.SCHEDULED and ensure_utc(g.end_at) - ensure_utc(g.publish_at) == 3 * HOUR and g.publish_at > utcnow() + 20 * HOUR
    assert ensure_utc((await giveaway(fine)).end_at) < utcnow() + 23 * HOUR
    async with session_maker() as session:
        assert await crud.get_draw(session, halfway) is None
    jobs = {job.id for job in gw.scheduler.get_jobs()}
    assert {f"giveaway_finish:{late}", f"giveaway_finish:{fine}", f"giveaway_finish:{halfway}"} <= jobs
    assert len([text for text in telegram.sent(OWNER) if "восстановить базу" in text]) == 3
    assert telegram.sent(CHANNEL) == [] and [c for c in telegram.calls if isinstance(c, methods.EditMessageText)]  # новый срок — в посте, а не новым постом
    for job in gw.scheduler.get_jobs():
        job.remove()


async def test_winners_are_not_replaced(bot, telegram, copy):
    """Срок «Забираю!» прошёл, пока базы не было: победитель мог забрать приз, поэтому публично его не меняем."""
    gid = await make_giveaway(bot, people=5, claim_hours=24)
    await gw.finish_now(bot, gid)
    await drain()
    await edit(gid, announce=[[1, 2]], announce_at=utcnow() - DAY)
    async with session_maker() as session:
        winner = (await crud.list_winners(session, gid))[0]
        winner.claim_until = utcnow() - HOUR
        await session.commit()
    await backup.dump(copy)
    await backup.restore(bot, copy)
    telegram.calls.clear()
    await prizes.expire_claims(bot)
    await gw.announce_missed(bot)
    async with session_maker() as session:
        same = (await crud.list_winners(session, gid))[0]
        assert same.user_tg_id == winner.user_tg_id and same.claim_until is None and same.claimed_at is None
        assert await crud.claim_prize(session, gid, same.user_tg_id, delivered=False)  # забрать ещё можно
    assert telegram.sent(CHANNEL) == []


# ---------------------------------------------------------------- подарки за звёзды


def purchase(user_id, stars=15, at=None, kind="gift_purchase", number=1):
    who = User(id=user_id, is_bot=False, first_name="w")
    return StarTransaction(id=f"t{number}", amount=stars, date=at or dt.datetime.now(dt.UTC), receiver=TransactionPartnerUser(transaction_type=kind, user=who))


async def with_gift(bot, people=4, finished=True) -> tuple[int, int]:
    """Розыгрыш с оплаченным мишкой: (номер, победитель)."""
    async with session_maker() as session:
        await billing.record_payment(session, user_id=OWNER, kind="gifts", stars=17, charge_id="g1", paid_at=utcnow(), parts={"gifts": 15, "fee": 2, "post": 0})
        payment = await session.scalar(select(Payment).where(Payment.charge_id == "g1"))
        payment.status = "used"
        await session.commit()
        payment_id = payment.id
    gid = await make_giveaway(bot, people=people)
    await edit(gid, gifts=[BEAR], gift_payment_id=payment_id, claim_hours=72)
    if not finished:
        return gid, 0
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        return gid, (await crud.list_winners(session, gid))[0].user_tg_id


def presents(telegram):
    return [c for c in telegram.calls if isinstance(c, methods.SendGift)]


async def claim(bot, gid, user):
    async with session_maker() as session:
        winner = await crud.get_participant(session, gid, user)
    await gifts.award(bot, await giveaway(gid), winner)


async def test_gift_is_not_sent_twice(bot, telegram, copy):
    gid, winner = await with_gift(bot)
    await backup.dump(copy)
    telegram.transactions = [purchase(winner)]  # победитель забрал подарок уже после копии
    report = await backup.restore(bot, copy)
    assert "вручить уже после копии: 1" in report and not (await giveaway(gid)).frozen
    telegram.calls.clear()
    await claim(bot, gid, winner)
    assert presents(telegram) == []
    async with session_maker() as session:
        person = await crud.get_participant(session, gid, winner)
        assert person.claimed_at and person.delivery == "yes" and await gifts.owed_stars(session) == 0


async def test_gift_from_the_copy_is_known(bot, telegram, copy):
    """Подарок ушёл до копии: в списке операций он есть, но это не новый подарок, и вопросов нет."""
    gid, winner = await with_gift(bot)
    await claim(bot, gid, winner)
    telegram.transactions = [purchase(winner)]
    await backup.dump(copy)
    report = await backup.restore(bot, copy)
    assert "после копии" not in report and not (await giveaway(gid)).frozen


async def test_nothing_was_sent_after_the_copy(bot, telegram, copy):
    gid, winner = await with_gift(bot)
    await backup.dump(copy)
    await backup.restore(bot, copy)
    telegram.calls.clear()
    await claim(bot, gid, winner)
    assert len(presents(telegram)) == 1  # обычный порядок: победитель получает подарок


async def test_unclear_gift_waits_for_the_owner(bot, telegram, copy):
    """Подарок ушёл кому-то, кого в копии победителем ещё не было: ничего не дарим и не возвращаем, пока владелец не разрешит."""
    gid, _ = await with_gift(bot, finished=False)
    await edit(gid, end_at=utcnow() - HOUR)
    await backup.dump(copy)
    telegram.transactions = [purchase(3)]
    telegram.calls.clear()
    await backup.restore(bot, copy)
    assert (await giveaway(gid)).frozen and "оплачены подарки" in telegram.sent(ADMIN)[-1]
    assert not await gifts.refund(bot, await giveaway(gid))
    await gw.finish_now(bot, gid)
    await drain()
    async with session_maker() as session:
        winner = (await crud.list_winners(session, gid))[0].user_tg_id
    await claim(bot, gid, winner)
    assert presents(telegram) == [] and not [c for c in telegram.calls if isinstance(c, methods.RefundStarPayment)]
    await press(bot, ADMIN, f"bk:thaw:{gid}")
    async with session_maker() as session:
        send = (await gift_db.by_place(session, gid))[1]
        send.at = utcnow() - HOUR
        await session.commit()
    await gifts.settle(bot)
    assert [c.user_id for c in presents(telegram)] == [winner]


async def test_telegram_did_not_answer(bot, telegram, copy):
    gid, _ = await with_gift(bot)
    await backup.dump(copy)
    telegram.errors[methods.GetStarTransactions] = TelegramNetworkError(method=None, message="offline")
    assert "придержала" in await backup.restore(bot, copy)
    assert (await giveaway(gid)).frozen


async def test_payment_after_the_copy_is_found(bot, telegram, copy):
    await make_giveaway(bot, people=1)
    await backup.dump(copy)
    payer = TransactionPartnerUser(transaction_type="invoice_payment", user=User(id=OWNER, is_bot=False, first_name="o"), invoice_payload=f"post:{OWNER}")
    telegram.transactions = [StarTransaction(id="late", amount=50, date=dt.datetime.now(dt.UTC), source=payer)]
    await billing.sync_transactions(bot)
    await backup.restore(bot, copy)
    async with session_maker() as session:
        assert [p.charge_id for p in await billing.list_credits(session, OWNER)] == ["late"]


# ---------------------------------------------------------------- каждую ночь


def copies(telegram, chat=ADMIN):
    return [c for c in telegram.calls if isinstance(c, methods.SendDocument) and c.chat_id == chat]


def removed(telegram):
    return [c.message_id for c in telegram.calls if isinstance(c, methods.DeleteMessage)]


async def test_every_night(bot, telegram, monkeypatch):
    await make_giveaway(bot, people=3)
    clock = dt.datetime(2026, 12, 25, 15, 0, tzinfo=dt.UTC)  # 18:00 по Москве

    def at(moment):
        monkeypatch.setattr(backup, "utcnow", lambda: moment)

    at(clock)
    await backup.nightly(bot)
    await backup.nightly(bot)
    first = copies(telegram)
    assert len(first) == 1 and first[0].disable_notification and "участия: 3" in first[0].caption and "данные участников" in first[0].caption
    assert first[0].document.filename == "klyaksa-2026-12-25-1800.zip"
    async with session_maker() as session:
        ids = [(await backup.last_copy(session)).messages[0][1]]
    night = dt.datetime(2026, 12, 26, 1, 10, tzinfo=dt.UTC)  # 04:10 по Москве
    at(night - 2 * HOUR)
    await backup.nightly(bot)
    assert len(copies(telegram)) == 1  # ещё не ночь, и суток не прошло
    for number in range(1, 9):  # восемь ночей подряд
        at(night + (number + 0) * DAY)
        await backup.nightly(bot)
        async with session_maker() as session:
            ids.append((await backup.last_copy(session)).messages[0][1])
    assert len(copies(telegram)) == 9
    async with session_maker() as session:
        kept = [c.messages[0][1] for c in await session.scalars(select(Backup).order_by(Backup.id))]
    assert ids[0] in kept and ids[-1] in kept and len(kept) == 3  # первая, недельная и последняя
    assert set(removed(telegram)) == set(ids) - set(kept)
    at(night + 10 * DAY + 9 * HOUR)  # ночь пропустили
    await backup.nightly(bot)
    assert len(copies(telegram)) == 10


async def test_shrunk_database(bot, telegram, monkeypatch):
    """Данные пропали: предупреждаем со звуком и прежнюю копию из чата не убираем."""
    await make_giveaway(bot, people=30)
    await backup.send(bot, asked=True)
    start = utcnow()
    monkeypatch.setattr(backup, "utcnow", lambda: start + DAY)
    await backup.send(bot)
    async with session_maker() as session:
        for user in range(1, 30):
            await crud.delete_user_data(session, user)
    monkeypatch.setattr(backup, "utcnow", lambda: start + 2 * DAY)
    await backup.send(bot)
    warned = copies(telegram)[-1]
    assert "стало заметно меньше" in warned.caption and not warned.disable_notification and removed(telegram) == []


async def test_nobody_to_send(bot, telegram, monkeypatch):
    telegram.blocked.add(ADMIN)
    with pytest.raises(backup.BadCopy):
        await backup.send(bot)
    await backup.nightly(bot)  # не роняет остальную работу
    telegram.blocked.clear()
    monkeypatch.setattr(backup.settings, "backup_enabled", False)
    await backup.nightly(bot)
    assert copies(telegram) == []
    monkeypatch.setattr(backup, "WARN_SIZE", 10)
    await backup.send(bot)
    assert "больше 20 МБ" in copies(telegram)[-1].caption
    monkeypatch.setattr(backup, "SEND_LIMIT", 10)
    with pytest.raises(backup.BadCopy, match="too_big"):
        await backup.send(bot)


async def test_failed_copy_waits(bot, telegram, monkeypatch):
    """Копия не ушла: бот не готовит её заново каждые десять минут, но и не забывает."""
    made = []
    real = backup.dump

    async def dump(path):
        made.append(path)
        return await real(path)

    monkeypatch.setattr(backup, "dump", dump)
    telegram.blocked.add(ADMIN)
    start = utcnow()
    for minutes in (0, 10, 20, 170):
        monkeypatch.setattr(backup, "utcnow", lambda minutes=minutes: start + timedelta(minutes=minutes))
        await backup.nightly(bot)
    assert len(made) == 1
    telegram.blocked.clear()
    monkeypatch.setattr(backup, "utcnow", lambda: start + timedelta(hours=3, minutes=5))
    await backup.nightly(bot)
    assert len(made) == 2 and len(copies(telegram)) == 1


async def test_from_the_panel(bot, api, telegram):
    assert (await api("GET", "/api/admin", ADMIN))[1]["backup"] is None
    assert (await api("POST", "/api/admin/backup"))[0] == 404
    status, data, _ = await api("POST", "/api/admin/backup", ADMIN)
    assert status == 200 and data["size"] > 100 and len(copies(telegram)) == 1
    assert (await api("GET", "/api/admin", ADMIN))[1]["backup"] == data


# ---------------------------------------------------------------- восстановление в чате


def message(sender, name="klyaksa-2026-12-25.zip", size=1000, **extra):
    who = User(id=sender, is_bot=False, first_name="u", language_code="ru")
    file = Document(file_id="FILE1", file_unique_id="u", file_name=name, file_size=size)
    return Message(message_id=5, date=dt.datetime.now(dt.UTC), chat=Chat(id=sender, type="private"), from_user=who, document=file, **extra)


async def send_file(bot, **kw):
    await dispatcher().feed_update(bot, Update(update_id=1, message=message(kw.pop("sender", ADMIN), **kw)))


async def press(bot, user, data):
    who = User(id=user, is_bot=False, first_name="u", language_code="ru")
    text = Message(message_id=6, date=dt.datetime.now(dt.UTC), chat=Chat(id=user, type="private"), text="…")
    await dispatcher().feed_update(bot, Update(update_id=2, callback_query=CallbackQuery(id="1", from_user=who, chat_instance="x", data=data, message=text)))


async def test_restore_in_the_chat(bot, api, telegram, copy):
    gid = await make_giveaway(bot, people=4)
    await edit(gid, end_at=utcnow() - HOUR)
    await backup.dump(copy)
    telegram.stored["FILE1"] = copy.read_bytes()
    async with session_maker() as session:
        for user in range(1, 5):
            await crud.delete_user_data(session, user)
    telegram.calls.clear()
    await send_file(bot, sender=OWNER)  # чужой файл не трогаем
    assert not [c for c in telegram.calls if isinstance(c, methods.GetFile)]
    await send_file(bot)
    question = telegram.sent(ADMIN)[-1]
    assert "участия: 4" in question and "участия: 0" in question
    await press(bot, ADMIN, "bk:cancel:0")
    await press(bot, ADMIN, "bk:restore:0")  # после отмены кнопка уже ничего не делает
    assert copies(telegram) == []
    await send_file(bot)
    await press(bot, OWNER, "bk:restore:0")
    assert copies(telegram) == []
    await press(bot, ADMIN, "bk:restore:0")
    assert len(copies(telegram)) == 1  # сначала копия того, что было
    assert "База восстановлена" in telegram.sent(ADMIN)[-1]
    async with session_maker() as session:
        assert await crud.count_participants(session, gid) == 4
    # организатор говорит, что итоги уже были
    await press(bot, 1, f"bk:was:{gid}")
    assert (await giveaway(gid)).status == GiveawayStatus.ACTIVE
    telegram.calls.clear()
    await press(bot, OWNER, f"bk:was:{gid}")
    assert (await giveaway(gid)).status == GiveawayStatus.FINISHED
    assert telegram.sent(CHANNEL) == [] and not [c for c in telegram.calls if getattr(c, "chat_id", None) == CHANNEL]
    for job in gw.scheduler.get_jobs():
        job.remove()


async def test_bad_files_in_the_chat(bot, telegram, copy, tmp_path):
    await make_giveaway(bot, people=1)
    await send_file(bot, size=21 * 1024 * 1024)
    assert "20 МБ" in telegram.sent(ADMIN)[-1]
    told = len(telegram.sent(ADMIN))
    telegram.stored["FILE1"] = b"PK not a zip"
    await send_file(bot)
    await send_file(bot, name="photo.png")
    assert all("/help" in text for text in telegram.sent(ADMIN)[told:])  # не наша копия: обычный ответ на непонятное
    await backup.dump(copy)
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as new, zipfile.ZipFile(copy) as old:
        for name in old.namelist():
            new.writestr(name, old.read(name) if name != "meta.json" else json.dumps({**json.loads(old.read(name)), "format": 9}))
    telegram.stored["FILE1"] = (tmp_path / "x.zip").read_bytes()
    await send_file(bot)
    assert "новая версия" in telegram.sent(ADMIN)[-1]


async def test_restore_fails_safely(bot, telegram, copy, monkeypatch):
    gid = await make_giveaway(bot, people=4)
    await backup.dump(copy)
    telegram.stored["FILE1"] = copy.read_bytes()
    await send_file(bot)

    async def broken(path):
        raise RuntimeError("disk")

    monkeypatch.setattr(backup, "load", broken)
    await press(bot, ADMIN, "bk:restore:0")
    assert "осталась прежней" in telegram.sent(ADMIN)[-1]
    async with session_maker() as session:
        assert await crud.count_participants(session, gid) == 4


def test_gift_send_place():
    assert GiftSend(place=gift_db.CLOSED).place == 0 and Participant.__tablename__ == "participants"
