"""Игры внутри розыгрыша: викторина на входе, «угадай число» и конкурс работ с голосованием.

Победителя всё равно выбирает общая очередь билетов (services/scheduler.py): здесь только считается результат
каждого билета. Поэтому проверка подписки, места, «Забираю!» и замены работают одинаково во всех режимах.
"""
import html
import re
import secrets
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database import play as db
from bot.database.models import Giveaway, GiveawayStatus, Mode, Participant
from bot.i18n import t
from bot.services import fairness

ASK_MAX, OPTION_MAX, WORK_MAX = 200, 60, 280
NUMBER_LIMIT = 1_000_000_000
QUIZ_FREE, QUIZ_GOLDEN = 1, 3  # сколько вопросов можно задать
TRIES = (1, 3)
VOTES = 3  # голосов у каждого зрителя
HIDE_AFTER = 3  # столько жалоб скрывают работу, пока её не посмотрит организатор
_LINKS = re.compile(r"https?://|www\.|t\.me/|telegram\.me|@\w{4,}", re.IGNORECASE)


class PlayError(ValueError):
    """Ключ текста ошибки из i18n."""


def _line(raw: Any, limit: int) -> str:
    text = " ".join(str(raw or "").split())
    if not text or len(text) > limit:
        raise PlayError("play.bad_question")
    return text


def _number(raw: Any) -> int:
    if type(raw) is not int or abs(raw) > NUMBER_LIMIT:
        raise PlayError("play.bad_number")
    return raw


def parse_mode(payload: dict[str, Any], *, golden: bool) -> tuple[str, dict[str, Any] | None]:
    """Как выбираем победителя и задание к этому. Загаданное число сразу «запечатываем» солью."""
    mode, raw = payload.get("md") or Mode.RANDOM, payload.get("tk")
    if mode == Mode.RANDOM:
        return Mode.RANDOM, None
    if mode not in (Mode.NUMBER, Mode.CONTEST) or not isinstance(raw, dict) or not settings.public_url:
        raise PlayError("wa.outdated")
    question = _line(raw.get("q"), ASK_MAX)
    if mode == Mode.CONTEST:
        if not golden:
            raise PlayError("play.contest_golden")
        return Mode.CONTEST, {"q": question}
    low, high, answer = (_number(raw.get(key)) for key in ("lo", "hi", "an"))
    if not low <= answer <= high or high - low < 2:
        raise PlayError("play.bad_number")
    return Mode.NUMBER, {"q": question, "lo": low, "hi": high, "answer": answer, "salt": secrets.token_hex(16)}


def parse_quiz(payload: dict[str, Any], *, golden: bool) -> tuple[list[dict[str, Any]] | None, int | None]:
    raw, tries = payload.get("qz"), payload.get("qt") or None
    if not raw:
        return None, None
    if not isinstance(raw, list) or not settings.public_url or tries not in (None, *TRIES):
        raise PlayError("wa.outdated")
    if len(raw) > (QUIZ_GOLDEN if golden else QUIZ_FREE):
        raise PlayError("play.quiz_golden" if len(raw) <= QUIZ_GOLDEN else "wa.outdated")
    quiz = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("o"), list) or not 2 <= len(item["o"]) <= 4:
            raise PlayError("play.bad_question")
        options = [_line(option, OPTION_MAX) for option in item["o"]]
        if len({option.casefold() for option in options}) != len(options):
            raise PlayError("play.same_options")
        right = item.get("a")
        if type(right) is not int or not 0 <= right < len(options):
            raise PlayError("play.bad_question")
        quiz.append({"q": _line(item.get("q"), ASK_MAX), "o": options, "a": right})
    return quiz, tries


def clean_work(raw: Any) -> str:
    """Работа для конкурса: без ссылок и чужих имён, чтобы конкурс не стал рекламной доской."""
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(" ".join(line.split()) for line in str(raw or "").splitlines())).strip()
    if len(text) < 2 or len(text) > WORK_MAX:
        raise PlayError("play.work_length")
    if _LINKS.search(text):
        raise PlayError("play.work_links")
    return text


def clean_guess(giveaway: Giveaway, raw: Any) -> int:
    task = giveaway.task or {}
    if type(raw) is not int or not task["lo"] <= raw <= task["hi"]:
        raise PlayError("play.guess_range")
    return raw


# ---------------------------------------------------------------- что видят люди


def is_over(giveaway: Giveaway) -> bool:
    return giveaway.status == GiveawayStatus.FINISHED and not giveaway.is_drawing


def grouped(number: int) -> str:
    """12 500 — с тонкими пробелами."""
    return f"{number:,}".replace(",", "\u202f")


def task_json(giveaway: Giveaway, person: Participant | None) -> dict[str, Any] | None:
    """Задание для страницы участника. Загаданное число — только после итогов, до них — его отпечаток."""
    task = giveaway.task
    if not task:
        return None
    data: dict[str, Any] = {"q": task["q"]}
    if giveaway.mode == Mode.NUMBER:
        data.update(lo=task["lo"], hi=task["hi"], seal=fairness.seal(task["answer"], task["salt"]),
                    mine=person.guess if person else None)
        if is_over(giveaway):
            data.update(answer=task["answer"], salt=task["salt"])
    else:
        data.update(max=WORK_MAX, mine=person.work if person else None, hidden=bool(person and person.hidden))
    if is_over(giveaway) and person:
        data["score"] = person.score
    return data


def quiz_text(giveaway: Giveaway, lang: str) -> str:
    quiz = giveaway.quiz or []
    if len(quiz) == 1:
        return t(lang, "post.quiz", question=html.escape(quiz[0]["q"]))
    return t(lang, "post.quiz_many", count=len(quiz))


def task_text(giveaway: Giveaway, lang: str) -> str:
    """Строка с заданием в посте."""
    task = giveaway.task or {}
    question = html.escape(task.get("q", ""))
    if giveaway.mode == Mode.NUMBER:
        return t(lang, "post.number", question=question, low=grouped(task["lo"]), high=grouped(task["hi"]))
    return t(lang, "post.contest", question=question)


def result_note(giveaway: Giveaway, winner: Participant, lang: str, *, room: int = 90) -> str:
    """Чем человек победил: его ответ или начало работы и число голосов. Уже готовый HTML."""
    if giveaway.mode == Mode.NUMBER and winner.guess is not None:
        return t(lang, "play.answered", guess=grouped(winner.guess))
    if giveaway.mode == Mode.CONTEST and winner.work:
        work = " ".join(winner.work.split())
        work = work if len(work) <= room else work[:room].rstrip() + "…"
        return t(lang, "play.voted", work=html.escape(work), votes=winner.score or 0)
    return ""


async def final_scores(session: AsyncSession, giveaway: Giveaway) -> dict[int, int] | None:
    """Результат каждого участника при закрытии: {id участника: ошибка или голоса}. None — обычный розыгрыш."""
    if giveaway.mode == Mode.NUMBER and giveaway.task:
        answer = giveaway.task["answer"]
        return {pid: abs(guess - answer) for pid, guess in await db.guesses(session, giveaway.id)}
    if giveaway.mode == Mode.CONTEST:
        votes = await db.vote_counts(session, giveaway.id)
        return {pid: votes.get(pid, 0) for pid in await db.work_ids(session, giveaway.id)}
    return None
