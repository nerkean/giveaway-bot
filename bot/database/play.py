"""Данные игр: ответы викторины, работы и голоса конкурса, мгновенные призы."""
import hashlib
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Participant, Scratch, Visit, Vote

UP, FLAG = "up", "flag"


def _changed(result: object) -> bool:
    return bool(result.rowcount)  # type: ignore[attr-defined]


# ---------------------------------------------------------------- викторина


async def quiz_state(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> tuple[int, int]:
    """(на сколько вопросов ответил верно, сколько раз ошибся)."""
    row = (await session.execute(select(Visit.quiz_done, Visit.quiz_wrong).where(
        Visit.giveaway_id == giveaway_id, Visit.user_tg_id == user_tg_id))).one_or_none()
    return (row[0], row[1]) if row else (0, 0)


async def quiz_answer(session: AsyncSession, giveaway_id: int, user_tg_id: int, number: int, *, right: bool) -> bool:
    """Записывает ответ на вопрос number. False — человек уже на другом вопросе (например, нажал дважды)."""
    if await session.get(Visit, (giveaway_id, user_tg_id)) is None:
        session.add(Visit(giveaway_id=giveaway_id, user_tg_id=user_tg_id, needed=[], ready=False))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
    values = {"quiz_done": Visit.quiz_done + 1} if right else {"quiz_wrong": Visit.quiz_wrong + 1}
    result = await session.execute(update(Visit).where(
        Visit.giveaway_id == giveaway_id, Visit.user_tg_id == user_tg_id, Visit.quiz_done == number,
    ).values(**values).execution_options(synchronize_session=False))
    await session.commit()
    return _changed(result)


# ---------------------------------------------------------------- ответы и работы


async def set_play(session: AsyncSession, participant_id: int, **values: object) -> None:
    await session.execute(update(Participant).where(Participant.id == participant_id).values(**values))
    await session.commit()


async def guesses(session: AsyncSession, giveaway_id: int) -> list[tuple[int, int]]:
    rows = await session.execute(select(Participant.id, Participant.guess).where(
        Participant.giveaway_id == giveaway_id, Participant.guess.is_not(None)))
    return [(int(pid), int(guess)) for pid, guess in rows.all()]


def _shown(giveaway_id: int) -> tuple[object, ...]:
    return (Participant.giveaway_id == giveaway_id, Participant.work.is_not(None), Participant.hidden.is_(False))


async def work_ids(session: AsyncSession, giveaway_id: int) -> list[int]:
    return list(await session.scalars(select(Participant.id).where(*_shown(giveaway_id)).order_by(Participant.id)))  # type: ignore[arg-type]


async def works_for(
    session: AsyncSession, giveaway_id: int, user_tg_id: int, offset: int, limit: int
) -> tuple[list[Participant], int]:
    """Работы для голосования. Порядок у каждого зрителя свой, чтобы первые по списку не получали больше голосов."""
    def mixed(pid: int) -> str:
        return hashlib.sha256(f"{user_tg_id}:{pid}".encode()).hexdigest()

    ids = sorted(await work_ids(session, giveaway_id), key=mixed)
    page = ids[offset:offset + limit]
    found = {p.id: p for p in await session.scalars(select(Participant).where(Participant.id.in_(page)))}
    return [found[pid] for pid in page if pid in found], len(ids)


async def works_by_score(session: AsyncSession, giveaway_id: int, limit: int) -> list[Participant]:
    return list(await session.scalars(select(Participant).where(*_shown(giveaway_id)).order_by(  # type: ignore[arg-type]
        Participant.is_winner.desc(), Participant.place, Participant.score.desc(), Participant.id).limit(limit)))


async def all_works(session: AsyncSession, giveaway_id: int, limit: int = 300) -> list[Participant]:
    """Для организатора: вместе со скрытыми."""
    return list(await session.scalars(select(Participant).where(
        Participant.giveaway_id == giveaway_id, Participant.work.is_not(None)).order_by(Participant.id.desc()).limit(limit)))


async def get_work(session: AsyncSession, giveaway_id: int, participant_id: int) -> Participant | None:
    return await session.scalar(select(Participant).where(
        Participant.id == participant_id, Participant.giveaway_id == giveaway_id, Participant.work.is_not(None)))


# ---------------------------------------------------------------- голоса


async def vote_counts(session: AsyncSession, giveaway_id: int, kind: str = UP) -> dict[int, int]:
    rows = await session.execute(select(Vote.participant_id, func.count(Vote.id)).where(
        Vote.giveaway_id == giveaway_id, Vote.kind == kind).group_by(Vote.participant_id))
    return {int(pid): int(n) for pid, n in rows.all()}


async def my_votes(session: AsyncSession, giveaway_id: int, user_tg_id: int, kind: str = UP) -> set[int]:
    return set(await session.scalars(select(Vote.participant_id).where(
        Vote.giveaway_id == giveaway_id, Vote.user_tg_id == user_tg_id, Vote.kind == kind)))


async def add_vote(
    session: AsyncSession, giveaway_id: int, participant_id: int, user_tg_id: int, kind: str = UP, *,
    device_hash: str | None = None, fp_hash: str | None = None, ip_hash: str | None = None,
) -> bool:
    session.add(Vote(giveaway_id=giveaway_id, participant_id=participant_id, user_tg_id=user_tg_id, kind=kind,
                     device_hash=device_hash, fp_hash=fp_hash, ip_hash=ip_hash))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return False
    return True


async def drop_vote(session: AsyncSession, participant_id: int, user_tg_id: int) -> bool:
    result = await session.execute(delete(Vote).where(
        Vote.participant_id == participant_id, Vote.user_tg_id == user_tg_id, Vote.kind == UP))
    await session.commit()
    return _changed(result)


async def similar_voters(session: AsyncSession, giveaway_id: int, device_hash: str, ip_hash: str | None) -> list[Vote]:
    """Кто уже голосовал с этого устройства или из этой сети."""
    same = [Vote.device_hash == device_hash]
    if ip_hash:
        same.append(Vote.ip_hash == ip_hash)
    return list(await session.scalars(select(Vote).where(
        Vote.giveaway_id == giveaway_id, Vote.kind == UP, or_(*same)).order_by(Vote.id)))


async def clear_flags(session: AsyncSession, participant_id: int) -> None:
    await session.execute(delete(Vote).where(Vote.participant_id == participant_id, Vote.kind == FLAG))
    await session.commit()


# ---------------------------------------------------------------- мгновенные призы


async def get_scratch(session: AsyncSession, giveaway_id: int, user_tg_id: int) -> Scratch | None:
    return await session.scalar(select(Scratch).where(
        Scratch.giveaway_id == giveaway_id, Scratch.user_tg_id == user_tg_id).execution_options(populate_existing=True))


async def start_scratch(session: AsyncSession, giveaway_id: int, user_tg_id: int, ticket: str, number: int) -> Scratch:
    """Назначает раунд маяка. Повторный вызов прежний раунд не меняет."""
    session.add(Scratch(giveaway_id=giveaway_id, user_tg_id=user_tg_id, ticket=ticket, round=number))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
    found = await get_scratch(session, giveaway_id, user_tg_id)
    assert found is not None
    return found


async def prizes_given(session: AsyncSession, giveaway_id: int) -> int:
    return int(await session.scalar(select(func.count(Scratch.id)).where(
        Scratch.giveaway_id == giveaway_id, Scratch.code.is_not(None))) or 0)


async def open_scratch(
    session: AsyncSession, scratch_id: int, randomness: str, *, won: bool, code: str | None, number: int
) -> None:
    await session.execute(update(Scratch).where(Scratch.id == scratch_id, Scratch.won.is_(None)).values(
        randomness=randomness, won=won, code=code, round=number))
    await session.commit()


async def waiting_scratches(session: AsyncSession, before: datetime, limit: int = 100) -> Sequence[Scratch]:
    """Число уже вышло, а человек закрыл приложение и не узнал результат."""
    return list(await session.scalars(select(Scratch).where(
        Scratch.won.is_(None), Scratch.created_at < before).order_by(Scratch.id).limit(limit)))


async def scratch_log(session: AsyncSession, giveaway_id: int) -> list[Scratch]:
    return list(await session.scalars(select(Scratch).where(
        Scratch.giveaway_id == giveaway_id, Scratch.won.is_not(None)).order_by(Scratch.id)))
