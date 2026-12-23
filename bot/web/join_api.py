"""API страницы участия: карточка розыгрыша, проверка «не бот» и само участие."""
import logging
import re
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import User
from aiohttp import web
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import crud
from bot.database import gifts as gift_db
from bot.database import partners as team_db
from bot.database import play as play_db
from bot.database.engine import session_maker
from bot.database.models import GiftSend, Giveaway, GiveawayStatus, Mode, Participant
from bot.i18n import t
from bot.services import afisha, brand, fairness, gifts, instant, play, prizes
from bot.services.antifraud import (
    Protection,
    Reason,
    Signals,
    challenges,
    client_ip,
    giveaway_code,
    giveaway_lock,
    issue_device_token,
    judge,
    make_signals,
    parse_giveaway_code,
    split_ref,
    valid_device_token,
)
from bot.services.giveaway_post import (
    counter_updater,
    join_link,
    prize_for,
    resolve_channel_refs,
    verify_link,
)
from bot.services.golden import MAX_BONUS, plain_word
from bot.services.notify import prize_code
from bot.services.subscription import check_subscriptions
from bot.utils import mascot
from bot.utils.telegram import visible_text
from bot.utils.time import ensure_utc, utcnow
from bot.web.afisha_api import NEWCOMER, card_link, claimable
from bot.web.auth import json_error
from bot.web.limits import LIMITER

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()

DEVICE_COOKIE = "kl_device"
DEVICE_HEADER = "X-Klyaksa-Device"


def fail(status: int, code: str, message: str, **extra: Any) -> web.Response:
    return web.json_response({"error": message, "code": code, **extra}, status=status)


def device_token(request: web.Request) -> str | None:
    """Метка хранится в двух местах: если стёрли одно, восстановится из другого."""
    for token in (request.headers.get(DEVICE_HEADER), request.cookies.get(DEVICE_COOKIE)):
        if valid_device_token(token):
            return token
    return None


async def load_giveaway(request: web.Request) -> Giveaway | None:
    giveaway_id = parse_giveaway_code(split_ref(request.match_info["code"])[0])
    if giveaway_id is None:
        return None
    async with session_maker() as session:
        giveaway = await crud.get_giveaway(session, giveaway_id)
    return giveaway if giveaway and giveaway.message_id is not None else None


async def _inviter(session: AsyncSession, giveaway: Giveaway, request: web.Request, user_id: int) -> int | None:
    """Кто пригласил: по билету в ссылке. Самого себя пригласить нельзя."""
    ref = split_ref(request.match_info["code"]).ticket
    if not giveaway.friends or not ref:
        return None
    inviter = await crud.user_by_ticket(session, giveaway.id, ref)
    return inviter if inviter != user_id else None


async def _source(session: AsyncSession, giveaway: Giveaway, request: web.Request) -> int | None:
    """Из поста какого партнёра человек открыл приложение."""
    source = split_ref(request.match_info["code"]).source
    if source is None:
        return None
    return source if source in {p.id for p in await team_db.list_partners(session, giveaway.id)} else None


async def _verify_url(session: AsyncSession, giveaway: Giveaway) -> str | None:
    if giveaway.status != GiveawayStatus.FINISHED or giveaway.is_drawing:
        return None
    return verify_link(giveaway.id) if await crud.has_draw(session, giveaway.id) else None


def is_open(giveaway: Giveaway) -> bool:
    return giveaway.status == GiveawayStatus.ACTIVE and ensure_utc(giveaway.end_at) > utcnow()


@routes.get("/api/join/{code}")
async def join_view(request: web.Request) -> web.Response:
    user: User = request["user"]
    bot: Bot = request.app["bot"]
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(request["lang"], "join.not_found"))

    async with session_maker() as session:
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        channel = channels.get(giveaway.channel_id)
        participant = await crud.get_participant(session, giveaway.id, user.id)
        block = await crud.get_block(session, giveaway.id, user.id)
        count = await crud.count_participants(session, giveaway.id)
        # Пока идёт выбор (а в эфире — показ), победителей не раскрываем даже им самим.
        winners = [] if giveaway.is_drawing else await crud.list_winners(session, giveaway.id)
        quiz_done, quiz_wrong = await play_db.quiz_state(session, giveaway.id, user.id) if giveaway.quiz else (0, 0)
        scratch = await play_db.get_scratch(session, giveaway.id, user.id) if giveaway.instant else None
        given = await play_db.prizes_given(session, giveaway.id) if giveaway.instant else 0
        sends = await gift_db.by_place(session, giveaway.id) if giveaway.gifts else {}
        works = len(await play_db.work_ids(session, giveaway.id)) if giveaway.mode == Mode.CONTEST else 0
        refs = await resolve_channel_refs(bot, session, giveaway.owner_tg_id, giveaway.required_channels)
        verified = await _verify_url(session, giveaway)
        bonus = await crud.bonus_tickets(session, giveaway.id, user.id) if giveaway.friends else []
        trust = (await crud.trust(session, [giveaway.owner_tg_id])).get(giveaway.owner_tg_id, NEWCOMER)

    conditions: list[dict[str, Any]] = [{"title": r.title, "url": r.url, "ok": None} for r in refs]
    if is_open(giveaway) and participant is None:
        check = await check_subscriptions(bot, user.id, giveaway.required_channels)
        for ref, item in zip(refs, conditions, strict=True):
            item["ok"] = None if ref.chat_id in check.unknown else ref.chat_id not in check.missing
        async with session_maker() as session:
            await crud.remember_visit(
                session, giveaway.id, user.id, check.missing, ready=check.ok, lang=user.language_code,
                tg_premium=bool(user.is_premium), invited_by=await _inviter(session, giveaway, request, user.id),
                source=await _source(session, giveaway, request))

    protected = giveaway.protection != Protection.OFF
    response = web.json_response({
        "text": giveaway.text,
        "channel": channel.title if channel else "",
        "status": giveaway.status,
        "open": is_open(giveaway),
        "drawing": giveaway.is_drawing,
        "end_at": ensure_utc(giveaway.end_at).isoformat(),
        "participants": count,
        "winners_count": giveaway.winners_count,
        "conditions": conditions,
        "joined": participant is not None,
        "notify": bool(participant and participant.notify_lang),
        "ticket": participant.ticket if participant else None,
        "verify": verified,
        "link": await join_link(bot, giveaway.id, participant.ticket if participant and giveaway.friends else None),
        "golden": giveaway.is_premium,
        "brand": brand.look_json(giveaway),
        "friends": {"tickets": bonus, "max": MAX_BONUS} if giveaway.friends else None,
        "won": bool(participant and participant.is_winner and not giveaway.is_drawing),
        "mode": giveaway.mode,
        "task": play.task_json(giveaway, participant),
        "works": works,
        "instant": instant.state(giveaway, scratch, given, joined=participant is not None),
        "live": {"code": giveaway_code(giveaway.id), "on": giveaway.is_drawing} if giveaway.live else None,
        "quiz": {
            "questions": [{"q": item["q"], "o": item["o"]} for item in giveaway.quiz], "done": quiz_done,
            "left": max(0, giveaway.quiz_tries - quiz_wrong) if giveaway.quiz_tries else None,
            "out": bool(block and block.reason == Reason.QUIZ and not block.allowed), "free": bool(block and block.allowed),
        } if giveaway.quiz and is_open(giveaway) and participant is None else None,
        "removed": bool(block and block.reason == Reason.OWNER and not block.allowed),
        "winners": [{"username": w.username, "me": w.user_tg_id == user.id, "place": w.place or number,
                     "prize": prize_for(giveaway, w.place or number), "claimed": w.claimed_at is not None,
                     "guess": w.guess, "work": w.work, "score": w.score if giveaway.mode != Mode.RANDOM else None}
                    for number, w in enumerate(winners, start=1)],
        "protected": protected,
        "tz": giveaway.tz,
        "prizes": giveaway.prizes,
        "claim_hours": giveaway.claim_hours,
        "word": {"hint": giveaway.word_hint} if giveaway.secret_word else None,
        "prize": _prize_json(giveaway, participant, sends) if participant and participant.is_winner and not giveaway.is_drawing else None,
        "card": card_link(giveaway.id) if winners and giveaway.status == GiveawayStatus.FINISHED and not giveaway.is_drawing else None,
        "trust": trust,
        "own": giveaway.owner_tg_id == user.id,
        "afisha": bool(settings.admin_ids),
    })
    # Метку ставим только там, где она нужна.
    if protected and is_open(giveaway):
        token = device_token(request) or issue_device_token()
        response.headers[DEVICE_HEADER] = token
        # SameSite=None: в веб-версии Telegram приложение открывается во фрейме чужого сайта.
        response.set_cookie(DEVICE_COOKIE, token, max_age=180 * 86400, path="/api/join",
                            httponly=True, secure=True, samesite="None")
    return response


def _prize_json(giveaway: Giveaway, winner: Participant, sends: dict[int, GiftSend]) -> dict[str, Any]:
    """Всё о призе для самого победителя. Промокод показываем только после «Забираю!»."""
    code = prize_code(giveaway, winner.place)
    return {
        "name": prize_for(giveaway, winner.place or 1), "place": winner.place, "claimable": claimable(giveaway, winner),
        "claimed": winner.claimed_at is not None,
        "until": ensure_utc(winner.claim_until).isoformat() if winner.claim_until else None,
        "has_code": code is not None, "code": code if winner.claimed_at else None,
        "delivery": winner.delivery, "can_complain": prizes.can_complain(giveaway),
        "gift": gifts.state(giveaway, winner, sends.get(winner.place or 0)),
    }


@routes.get("/verify/{code}")
async def verify_data(request: web.Request) -> web.Response:
    """Протокол розыгрыша для проверки. Открыт всем, у кого есть ссылка: кроме имён победителей, которые
    и так опубликованы в канале, здесь только анонимные билеты."""
    ip = client_ip(request.headers.get(settings.client_ip_header), None) if settings.client_ip_header \
        else client_ip(request.remote, request.headers.get("X-Forwarded-For"))
    if not request.app[LIMITER].allow(f"verify:{ip}", 2.0):
        return json_error(429, "too many requests")
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, "not found")
    async with session_maker() as session:
        draw = await crud.get_draw(session, giveaway.id)
        if draw is None or giveaway.is_drawing:
            return json_error(404, "not drawn")
        names = {number: p.username for number, p in (await crud.participants_by_tickets(session, giveaway.id, draw.winners)).items()}
        channels = await crud.get_channels_by_chat_ids(session, giveaway.owner_tg_id, [giveaway.channel_id])
        scratches = await play_db.scratch_log(session, giveaway.id) if giveaway.instant else []
    channel = channels.get(giveaway.channel_id)
    response = web.json_response({
        "title": " ".join(visible_text(giveaway.text).split())[:120],
        "channel": channel.title if channel else "",
        "end_at": ensure_utc(giveaway.end_at).isoformat(),
        "closed_at": ensure_utc(draw.closed_at).isoformat(),
        "winners_count": giveaway.winners_count,
        "tickets": draw.tickets,
        "beacon": {"chain": fairness.CHAIN, "round": draw.beacon_round, "randomness": draw.randomness,
                   "signature": draw.signature},
        "winners": [{"ticket": ticket, "username": names.get(ticket)} for ticket in draw.winners],
        "passed": draw.passed,
        "swaps": draw.swaps or [],
        "prizes": giveaway.prizes,
        "mode": giveaway.mode,
        "scores": draw.scores,
        "task": play.task_json(giveaway, None),
        # Раунд 0 — маяк молчал, и число придумал бот.
        "instant": {"odds": giveaway.instant["odds"], "log": [
            {"ticket": s.ticket, "round": s.round, "randomness": s.randomness, "won": s.won} for s in scratches]}
        if giveaway.instant else None,
    }, headers={"Cache-Control": "no-cache"})
    response.enable_compression()
    return response


@routes.post("/api/join/{code}/notify")
async def join_notify(request: web.Request) -> web.Response:
    """«Сообщить об итогах»: сразу пишем человеку — так видно, что он разрешил сообщения."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(lang, "join.not_found"))
    async with session_maker() as session:
        participant = await crud.get_participant(session, giveaway.id, user.id)
        if participant is None or not is_open(giveaway):
            return fail(409, "closed", t(lang, "join.finished"))
        if participant.notify_lang is None:
            try:
                await mascot.send(request.app["bot"], user.id, "wave", t(lang, "letter.hello"))
            except TelegramAPIError as error:
                logger.info("Cannot message a participant: %s", error)
                return fail(409, "no_access", t(lang, "letter.no_access"))
            await crud.set_notify_lang(session, participant, lang)
    return web.json_response({"ok": True})


@routes.post("/api/join/{code}/scratch")
async def join_scratch(request: web.Request) -> web.Response:
    """Мгновенный приз. Первый запрос назначает раунд маяка, следующие узнают результат.

    Номер раунда человек получает раньше, чем станет известно его число: подогнать исход нельзя."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    if giveaway is None or not giveaway.instant:
        return json_error(404, t(lang, "join.not_found"))
    async with session_maker() as session:
        person = await crud.get_participant(session, giveaway.id, user.id)
        if person is None or person.ticket is None:
            return fail(409, "closed", t(lang, "instant.join_first"))
        scratch = await instant.start(session, giveaway, person)
    if scratch is not None and scratch.won is None:
        scratch = await instant.reveal(giveaway, scratch, patience=0.5)
    async with session_maker() as session:
        given = await play_db.prizes_given(session, giveaway.id)
    return web.json_response(instant.state(giveaway, scratch, given, joined=True))


@routes.post("/api/join/{code}/claim")
async def join_claim(request: web.Request) -> web.Response:
    """Победитель забирает приз. В ответе — промокод, если организатор его положил."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(lang, "join.not_found"))
    if giveaway.status != GiveawayStatus.FINISHED or giveaway.is_drawing:
        return fail(409, "late", t(lang, "join.claim_late"))
    done = await prizes.claim(request.app["bot"], giveaway, user.id)
    async with session_maker() as session:
        winner = await crud.get_participant(session, giveaway.id, user.id)
        if winner and winner.is_winner and winner.claimed_at and giveaway.gifts and not done:
            await gifts.award(request.app["bot"], giveaway, winner)  # разрешил подарки и нажал ещё раз
        sends = await gift_db.by_place(session, giveaway.id) if giveaway.gifts else {}
    if winner is None or not winner.is_winner or not (done or winner.claimed_at):
        return fail(409, "late", t(lang, "join.claim_late"))
    return web.json_response({"ok": True, "prize": _prize_json(giveaway, winner, sends)})


@routes.post("/api/join/{code}/received")
async def join_received(request: web.Request) -> web.Response:
    """Победитель говорит, дошёл ли приз: {ok}. Пожаловаться можно не сразу — приз могут ещё вручать."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    try:
        got = (await request.json())["ok"] is True
    except (ValueError, KeyError, TypeError):
        return fail(400, "bad_request", t(lang, "wa.bad_data"))
    if giveaway is None:
        return json_error(404, t(lang, "join.not_found"))
    async with session_maker() as session:
        winner = await crud.get_participant(session, giveaway.id, user.id)
    if winner is None or not winner.is_winner or (not got and not prizes.can_complain(giveaway)):
        return fail(409, "late", t(lang, "join.claim_late"))
    await prizes.answer_delivery(request.app["bot"], giveaway, user.id, user.username, got=got)
    return web.json_response({"ok": True})


@routes.post("/api/join/{code}/report")
async def join_report(request: web.Request) -> web.Response:
    """Жалоба на розыгрыш: {reason}. Уходит администраторам бота, организатор о ней не узнаёт."""
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    try:
        reason = (await request.json())["reason"]
    except (ValueError, KeyError, TypeError):
        reason = None
    if reason not in afisha.REASONS:
        return fail(400, "bad_request", t(lang, "wa.bad_data"))
    if giveaway is None or giveaway.owner_tg_id == user.id:
        return json_error(404, t(lang, "join.not_found"))
    fresh = await afisha.report(request.app["bot"], giveaway, user.id, reason)
    return web.json_response({"ok": True, "message": t(lang, "report.thanks" if fresh else "report.twice")})


def _wrong_word(giveaway: Giveaway, user_id: int, word: object, lang: str) -> web.Response | None:
    """Отказ, если кодовое слово не то или его слишком долго подбирают."""
    if not giveaway.secret_word:
        return None
    if challenges.locked(user_id, "word"):
        return fail(429, "locked", t(lang, "join.too_many"))
    if plain_word(str(word or "")) != plain_word(giveaway.secret_word):
        challenges.fail(user_id, "word")
        return fail(400, "word", t(lang, "join.wrong_word"))
    return None


async def _check_tasks(giveaway: Giveaway, user_id: int, body: dict[str, Any], lang: str) -> web.Response | dict[str, Any]:
    """Кодовое слово, викторина и ответ в игре. Возвращает поля участника (guess, work) или отказ."""
    if wrong := _wrong_word(giveaway, user_id, body.get("word"), lang):
        return wrong
    if giveaway.quiz:
        async with session_maker() as session:
            done, _ = await play_db.quiz_state(session, giveaway.id, user_id)
            block = await crud.get_block(session, giveaway.id, user_id)
        if block and block.reason == Reason.QUIZ and not block.allowed:
            return fail(403, "blocked", t(lang, "play.quiz_out"))
        if done < len(giveaway.quiz) and not (block and block.allowed):
            return fail(409, "quiz", t(lang, "play.quiz_first"))
    try:
        if giveaway.mode == Mode.NUMBER:
            return {"guess": play.clean_guess(giveaway, body.get("guess"))}
        if giveaway.mode == Mode.CONTEST:
            return {"work": play.clean_work(body.get("work"))}
    except play.PlayError as error:
        return fail(400, "play", t(lang, str(error)))
    return {}


def read_signals(request: web.Request, giveaway: Giveaway, fingerprint: object) -> Signals | None:
    """Признаки устройства из запроса. None — приложение прислало не то, что должно."""
    token = device_token(request)
    if token is None or not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        return None
    if settings.client_ip_header:
        ip = client_ip(request.headers.get(settings.client_ip_header), None)
    else:
        ip = client_ip(request.remote, request.headers.get("X-Forwarded-For"))
    return make_signals(giveaway.id, token, fingerprint, ip)


@routes.post("/api/join/{code}/challenge")
async def join_challenge(request: web.Request) -> web.Response:
    user: User = request["user"]
    lang = request["lang"]
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(lang, "join.not_found"))
    if not is_open(giveaway):
        return fail(409, "closed", t(lang, "join.finished"))
    if challenges.locked(user.id):
        return fail(429, "locked", t(lang, "join.too_many"))
    try:
        body = await request.json()
    except ValueError:
        body = None
    # Слово и задания раньше картинок: незачем искать Кляксу, если участвовать ещё рано.
    ready = await _check_tasks(giveaway, user.id, body if isinstance(body, dict) else {}, lang)
    if isinstance(ready, web.Response):
        return ready
    challenge_id, mood, options = challenges.create(giveaway.id, user.id)
    return web.json_response({"id": challenge_id, "mood": mood, "options": options})


@routes.post("/api/join/{code}")
async def join_submit(request: web.Request) -> web.Response:
    user: User = request["user"]
    lang = request["lang"]
    bot: Bot = request.app["bot"]
    giveaway = await load_giveaway(request)
    if giveaway is None:
        return json_error(404, t(lang, "join.not_found"))
    if not is_open(giveaway):
        return fail(409, "closed", t(lang, "join.finished"))
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return fail(400, "bad_request", t(lang, "wa.bad_data"))

    async with session_maker() as session:
        if await crud.is_participant(session, giveaway.id, user.id):
            return web.json_response({"ok": True})

    # Подписка — раньше задания: незачем тратить попытку, если условия ещё не выполнены.
    check = await check_subscriptions(bot, user.id, giveaway.required_channels)
    if not check.ok:
        return fail(409, "conditions", t(lang, "join.need_subs" if check.missing else "join.unavailable"))

    ready = await _check_tasks(giveaway, user.id, body, lang)
    if isinstance(ready, web.Response):
        return ready

    protected = giveaway.protection != Protection.OFF
    signals = None
    if protected:
        signals = read_signals(request, giveaway, body.get("fp"))
        if signals is None:
            return fail(400, "bad_request", t(lang, "wa.bad_data"))
        if challenges.locked(user.id):
            return fail(429, "locked", t(lang, "join.too_many"))
        if not challenges.check(giveaway.id, user.id, body.get("challenge"), body.get("answer")):
            return fail(400, "challenge", t(lang, "join.wrong_cat"))

    async with giveaway_lock(giveaway.id), session_maker() as session:
        fresh = await crud.get_giveaway(session, giveaway.id)
        if fresh is None or not is_open(fresh):  # завершили, пока человек проходил проверку
            return fail(409, "closed", t(lang, "join.finished"))
        block = await crud.get_block(session, giveaway.id, user.id)
        allowed = bool(block and block.allowed)
        if block and block.reason == Reason.OWNER and not allowed:
            return fail(403, "blocked", t(lang, "join.blocked_owner"))
        similar_to: int | None = None
        if signals and not allowed:
            similar = await crud.find_similar(session, giveaway.id, signals.device_hash, signals.ip_hash)
            verdict = judge(giveaway.protection, signals, user.id, similar)
            if verdict.blocked and verdict.reason:
                await crud.block_user(session, giveaway.id, user.id, user.username, verdict.reason, verdict.match_user_id)
                logger.info("Giveaway #%s: blocked a second account (%s)", giveaway.id, verdict.reason)
                return fail(403, "blocked", t(lang, "join.blocked_twin"))
            similar_to = verdict.match_user_id
        # Пригласивший — тот, чья ссылка была первой: перехватить чужого друга своей ссылкой нельзя.
        visit = await crud.get_visit(session, giveaway.id, user.id)
        invited_by = visit.invited_by if visit and giveaway.friends else None
        added = await crud.add_checked_participant(
            session, giveaway.id, user.id, user.username, invited_by=invited_by,
            device_hash=signals.device_hash if signals else None,
            fp_hash=signals.fp_hash if signals else None,
            ip_hash=signals.ip_hash if signals else None,
            similar_to=similar_to, source=visit.source if visit else None, **ready,
        )
        if added and invited_by and similar_to != invited_by:  # за похожий на свой аккаунт билет не даём
            await crud.add_bonus_ticket(session, giveaway.id, invited_by, user.id, MAX_BONUS)
    counter_updater.request(bot, giveaway.id)
    return web.json_response({"ok": True})

