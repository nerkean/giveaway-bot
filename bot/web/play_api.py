"""API игр: викторина, «угадай число», конкурс работ с голосованием."""
import logging
from typing import Any

from aiogram import Bot
from aiogram.types import User
from aiohttp import web

from bot.database import crud
from bot.database import play as db
from bot.database.engine import session_maker
from bot.database.models import Giveaway, GiveawayStatus, Mode, Participant
from bot.i18n import t
from bot.services import play
from bot.services.antifraud import Protection, Reason, giveaway_lock, judge
from bot.services.subscription import check_subscriptions
from bot.web.auth import json_error
from bot.web.join_api import fail, is_open, load_giveaway, read_signals

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

PAGE = 20


async def _body(request: web.Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        body = None
    return body if isinstance(body, dict) else {}


async def _open_giveaway(request: web.Request) -> Giveaway | web.Response:
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "join.not_found"))
    return giveaway if is_open(giveaway) else fail(409, "closed", t(request["lang"], "join.finished"))


@routes.post("/api/join/{code}/quiz")
async def quiz_answer(request: web.Request) -> web.Response:
    """Ответ на один вопрос: {n: номер вопроса, a: номер варианта}. Верный вариант не раскрываем."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await _open_giveaway(request)
    if isinstance(giveaway, web.Response):
        return giveaway
    body = await _body(request)
    number, answer, quiz = body.get("n"), body.get("a"), giveaway.quiz or []
    if type(number) is not int or type(answer) is not int or not 0 <= number < len(quiz):
        return fail(400, "bad_request", t(lang, "wa.bad_data"))
    async with giveaway_lock(giveaway.id), session_maker() as session:  # два быстрых нажатия — это один ответ
        block = await crud.get_block(session, giveaway.id, user.id)
        if block and not block.allowed:
            return fail(403, "blocked", t(lang, "play.quiz_out" if block.reason == Reason.QUIZ else "join.blocked_owner"))
        right = answer == quiz[number]["a"]
        counted = await db.quiz_answer(session, giveaway.id, user.id, number, right=right)
        done, wrong = await db.quiz_state(session, giveaway.id, user.id)
        left = max(0, giveaway.quiz_tries - wrong) if giveaway.quiz_tries else None
        if counted and not right and left == 0:
            await crud.block_user(session, giveaway.id, user.id, user.username, Reason.QUIZ)
    return web.json_response({"right": right, "done": done, "left": left, "total": len(quiz)})


@routes.post("/api/join/{code}/play")
async def change_play(request: web.Request) -> web.Response:
    """Поменять свой ответ {guess} или работу {work}, пока розыгрыш идёт."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await _open_giveaway(request)
    if isinstance(giveaway, web.Response):
        return giveaway
    body = await _body(request)
    async with giveaway_lock(giveaway.id), session_maker() as session:
        person = await crud.get_participant(session, giveaway.id, user.id)
        if person is None or giveaway.mode == Mode.RANDOM:
            return json_error(404, t(lang, "join.not_found"))
        try:
            if giveaway.mode == Mode.NUMBER:
                await db.set_play(session, person.id, guess=play.clean_guess(giveaway, body.get("guess")))
            else:
                work = play.clean_work(body.get("work"))
                if (await db.vote_counts(session, giveaway.id)).get(person.id):
                    return fail(409, "play", t(lang, "play.work_locked"))
                await db.set_play(session, person.id, work=work)
        except play.PlayError as error:
            return fail(400, "play", t(lang, str(error)))
    return web.json_response({"ok": True})


# ---------------------------------------------------------------- конкурс


async def _contest(request: web.Request) -> Giveaway | None:
    giveaway = await load_giveaway(request)
    return giveaway if giveaway and giveaway.mode == Mode.CONTEST and giveaway.status != GiveawayStatus.CANCELLED else None


@routes.get("/api/join/{code}/works")
async def works_list(request: web.Request) -> web.Response:
    """Работы. Пока идёт голосование — без имён и без счёта, чтобы голосовали за текст, а не за автора."""
    user: User = request["user"]
    giveaway = await _contest(request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "join.not_found"))
    raw = request.query.get("offset", "0")
    offset = int(raw) if raw.isdecimal() and len(raw) < 6 else 0
    over = play.is_over(giveaway)
    picked: list[dict[str, Any]] = []
    async with session_maker() as session:
        mine = await db.my_votes(session, giveaway.id, user.id)
        own_votes = 0
        if over:
            people = await db.works_by_score(session, giveaway.id, 50)
            total = len(people)
        else:
            people, total = await db.works_for(session, giveaway.id, user.id, offset, PAGE)
            # Отданные голоса — отдельно: забрать их можно, не листая всю стопку.
            chosen = [await db.get_work(session, giveaway.id, work_id) for work_id in sorted(mine)]
            picked = [{"id": work.id, "text": work.work} for work in chosen if work]
            person = await crud.get_participant(session, giveaway.id, user.id)
            if person and person.work:
                own_votes = (await db.vote_counts(session, giveaway.id)).get(person.id, 0)

    def row(p: Participant) -> dict[str, Any]:
        data: dict[str, Any] = {"id": p.id, "text": p.work, "mine": p.user_tg_id == user.id, "voted": p.id in mine}
        if over:
            data.update(votes=p.score or 0, username=p.username, place=p.place if p.is_winner else None)
        return data

    return web.json_response({
        "items": [row(p) for p in people], "total": total, "over": over, "open": is_open(giveaway),
        "left": max(0, play.VOTES - len(mine)), "votes": play.VOTES, "own": own_votes, "q": (giveaway.task or {}).get("q", ""),
        "picked": picked,
    })


@routes.post("/api/join/{code}/vote")
async def vote(request: web.Request) -> web.Response:
    """{id, on, fp}: отдать голос работе или забрать его. Голосовать может любой, кто выполнил условия."""
    user: User = request["user"]
    lang = request["lang"]
    bot: Bot = request.app["bot"]
    giveaway = await _contest(request)
    if giveaway is None or not is_open(giveaway):
        return fail(409, "closed", t(lang, "join.finished"))
    body = await _body(request)
    work_id, on = body.get("id"), body.get("on") is not False
    if type(work_id) is not int:
        return fail(400, "bad_request", t(lang, "wa.bad_data"))
    if on:
        check = await check_subscriptions(bot, user.id, giveaway.required_channels)
        if not check.ok:
            return fail(409, "conditions", t(lang, "join.need_subs" if check.missing else "join.unavailable"))
    signals = read_signals(request, giveaway, body.get("fp")) if giveaway.protection != Protection.OFF else None
    if on and giveaway.protection != Protection.OFF and signals is None:
        return fail(400, "bad_request", t(lang, "wa.bad_data"))
    async with giveaway_lock(giveaway.id), session_maker() as session:
        work = await db.get_work(session, giveaway.id, work_id)
        if not on:
            await db.drop_vote(session, work_id, user.id)
        else:
            if work is None or work.hidden:
                return fail(404, "gone", t(lang, "play.no_work"))
            if work.user_tg_id == user.id:
                return fail(409, "self", t(lang, "play.vote_self"))
            block = await crud.get_block(session, giveaway.id, user.id)
            if block and not block.allowed and block.reason != Reason.QUIZ:
                return fail(403, "blocked", t(lang, "join.blocked_twin"))
            mine = await db.my_votes(session, giveaway.id, user.id)
            if work_id not in mine and len(mine) >= play.VOTES:
                return fail(409, "spent", t(lang, "play.vote_spent"))
            if signals:
                near = await db.similar_voters(session, giveaway.id, signals.device_hash, signals.ip_hash)
                if judge(giveaway.protection, signals, user.id, near).blocked:
                    return fail(403, "twin", t(lang, "play.vote_twin"))
            await db.add_vote(
                session, giveaway.id, work_id, user.id, device_hash=signals.device_hash if signals else None,
                fp_hash=signals.fp_hash if signals else None, ip_hash=signals.ip_hash if signals else None)
        left = max(0, play.VOTES - len(await db.my_votes(session, giveaway.id, user.id)))
    return web.json_response({"ok": True, "left": left})


@routes.post("/api/join/{code}/flag")
async def flag(request: web.Request) -> web.Response:
    """Пожаловаться на работу {id}. Несколько жалоб скрывают её, пока не посмотрит организатор."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await _contest(request)
    work_id = (await _body(request)).get("id")
    if giveaway is None or not is_open(giveaway) or type(work_id) is not int:
        return fail(409, "closed", t(lang, "join.finished"))
    async with session_maker() as session:
        work = await db.get_work(session, giveaway.id, work_id)
        if work is None or work.user_tg_id == user.id:
            return fail(404, "gone", t(lang, "play.no_work"))
        await db.add_vote(session, giveaway.id, work_id, user.id, db.FLAG)
        if (await db.vote_counts(session, giveaway.id, db.FLAG)).get(work_id, 0) >= play.HIDE_AFTER:
            await db.set_play(session, work_id, hidden=True)
            logger.info("Giveaway #%s: an entry is hidden after reports", giveaway.id)
    return web.json_response({"ok": True, "message": t(lang, "play.flagged")})


# ---------------------------------------------------------------- организатору


async def _own_contest(request: web.Request) -> Giveaway | None:
    raw = request.match_info["gid"]
    if not raw.isdecimal() or len(raw) > 9:
        return None
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, int(raw))
    if giveaway is None or giveaway.owner_tg_id != request["user"].id or giveaway.mode != Mode.CONTEST:
        return None
    return giveaway


@routes.get("/api/giveaways/{gid}/works")
async def owner_works(request: web.Request) -> web.Response:
    """Все работы с голосами и жалобами: лидеры сверху, а те, на кого пожаловались, — ещё выше."""
    giveaway = await _own_contest(request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "manage.not_found"))
    async with session_maker() as session:
        people = await db.all_works(session, giveaway.id)
        votes = await db.vote_counts(session, giveaway.id)
        flags = await db.vote_counts(session, giveaway.id, db.FLAG)
    rows = [{"id": p.id, "text": p.work, "username": p.username, "user_id": p.user_tg_id, "hidden": p.hidden,
             "votes": votes.get(p.id, 0), "flags": flags.get(p.id, 0), "place": p.place if p.is_winner and not giveaway.is_drawing else None}
            for p in people]
    return web.json_response(sorted(rows, key=lambda row: (-min(row["flags"], 1), -row["votes"], row["id"])))


@routes.post("/api/giveaways/{gid}/works")
async def owner_hide(request: web.Request) -> web.Response:
    """{id, hidden} — скрыть работу или вернуть. Вернул — прежние жалобы больше не считаются."""
    lang = request["lang"]
    giveaway = await _own_contest(request)
    if giveaway is None:
        return json_error(404, t(lang, "manage.not_found"))
    body = await _body(request)
    if giveaway.status != GiveawayStatus.ACTIVE:
        return json_error(409, t(lang, "manage.not_active"))
    async with session_maker() as session:
        work = await db.get_work(session, giveaway.id, body["id"]) if type(body.get("id")) is int else None
        if work is None:
            return json_error(404, t(lang, "play.no_work"))
        hidden = body.get("hidden") is True
        await db.set_play(session, work.id, hidden=hidden)
        if not hidden:
            await db.clear_flags(session, work.id)
    return web.json_response({"ok": True})
