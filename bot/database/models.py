"""ORM-модели. Даты хранятся в UTC через UTCDateTime (переносимо между SQLite и PostgreSQL)."""
import secrets
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from bot.utils.time import DEFAULT_TZ, ensure_utc, utcnow


class UTCDateTime(TypeDecorator[datetime]):
    """Всегда отдаёт aware-datetime в UTC.

    SQLite не хранит таймзону, поэтому пишем туда naive-UTC и при чтении
    навешиваем tzinfo=UTC. PostgreSQL получает timestamptz как есть.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        value = ensure_utc(value)
        if dialect.name == "sqlite":
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return ensure_utc(value)


class Base(DeclarativeBase):
    pass


class GiveawayStatus(StrEnum):
    SCHEDULED = "scheduled"  # пост ещё не вышел, ждёт своего времени (services/planner.py)
    ACTIVE = "active"
    FINISHED = "finished"
    CANCELLED = "cancelled"


class Stage(StrEnum):
    """Что осталось сделать после завершения. Хранится в БД, чтобы перезапуск не оборвал подведение итогов."""

    DRAWING = "drawing"  # выбрать победителей
    POSTING = "posting"  # опубликовать итоги
    LETTERS = "letters"  # разослать личные сообщения


class Listing(StrEnum):
    """Место в афише (services/afisha.py): попасть туда можно только после проверки администратором."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Delivery(StrEnum):
    """Что сказал победитель о призе."""

    YES = "yes"
    NO = "no"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    premium_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Подписка оплачена, но продлеваться не будет.
    renewal_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    # Показали ли туториал при первом открытии приложения.
    tour_seen: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Часовой пояс для постов и сообщений; пусто — московский.
    tz: Mapped[str | None] = mapped_column(String(40))

    @property
    def has_active_premium(self) -> bool:
        if not self.is_premium:
            return False
        return self.premium_until is None or self.premium_until > utcnow()


class Channel(Base):
    __tablename__ = "channels"
    __table_args__ = (UniqueConstraint("owner_tg_id", "channel_id", name="uq_channel_owner"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, index=True)
    title: Mapped[str] = mapped_column(String(256))
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Giveaway(Base):
    __tablename__ = "giveaways"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    channel_id: Mapped[int] = mapped_column(BigInteger)
    message_id: Mapped[int | None] = mapped_column(BigInteger)
    # Сообщение с итогами — ответ на пост розыгрыша.
    results_message_id: Mapped[int | None] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(Text)
    photo_file_id: Mapped[str | None] = mapped_column(String(256))
    winners_count: Mapped[int] = mapped_column(Integer)
    end_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str] = mapped_column(String(16), default=GiveawayStatus.ACTIVE, index=True)
    required_channels: Mapped[list[int]] = mapped_column(JSON, default=list)
    # Фиксируем на момент публикации, чтобы при редактировании поста подпись не «прыгала».
    with_signature: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Язык поста и итогов: язык создателя на момент публикации.
    lang: Mapped[str] = mapped_column(String(8), default="ru", server_default="ru")
    # Защита от твинков: off | standard | strict (см. services/antifraud.py).
    protection: Mapped[str] = mapped_column(String(16), default="off", server_default="off")
    # Подведение итогов: на каком шаге (пусто — всё сделано) и когда над ним в последний раз работали.
    stage: Mapped[str | None] = mapped_column(String(16), index=True)
    stage_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Когда завершён или отменён на самом деле (end_at — когда планировали).
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Premium-розыгрыш и оплата, за счёт которой он вышел (пусто — по подписке).
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    payment_id: Mapped[int | None] = mapped_column(Integer)
    # Настройки золотого поста (services/golden.py).
    button_text: Mapped[str | None] = mapped_column(String(32))
    button_style: Mapped[str | None] = mapped_column(String(8))
    remind_before: Mapped[int | None] = mapped_column(Integer)  # минут до итогов
    reminded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    friends: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    secret_word: Mapped[str | None] = mapped_column(String(40))  # без него не вступить
    word_hint: Mapped[str | None] = mapped_column(String(120))  # где его искать
    codes: Mapped[list[str | None] | None] = mapped_column(JSON(none_as_null=True))  # промокоды по местам
    # Пояс, в котором указано время в посте.
    tz: Mapped[str] = mapped_column(String(40), default=DEFAULT_TZ, server_default=DEFAULT_TZ)
    # Призы по местам. Если победителей больше, последний приз — для всех остальных мест.
    prizes: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True))
    # Сколько часов есть у победителя, чтобы нажать «Забираю!» (пусто — подтверждать не нужно).
    claim_hours: Mapped[int | None] = mapped_column(Integer)
    claim_rounds: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # сколько раз приз переходил сам
    # Счётчик замен: по нему видно, что список победителей уже поменял кто-то другой.
    rerolls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Замены, о которых ещё не написали в канале: [[кто был, кто стал, 1 — если не забрал приз], …],
    # и когда над этим в последний раз работали.
    announce: Mapped[list[list[int]] | None] = mapped_column(JSON(none_as_null=True))
    announce_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Картинка с итогами: рисовать ли её и вышли ли итоги картинкой.
    card: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    results_photo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Выход по расписанию и повтор: day | week | weeks2 | month.
    publish_at: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    repeat: Mapped[str | None] = mapped_column(String(8))
    # Афиша: pending | approved | rejected, пусто — организатор не просил.
    listed: Mapped[str | None] = mapped_column(String(10), index=True)
    # Анализ: итоговые числа после удаления Visit и [проверено, осталось] подписчиков через неделю.
    insight: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    retention: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    retention_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    disqualified: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    @property
    def is_drawing(self) -> bool:
        """Завершён, но итоги ещё не опубликованы."""
        return self.stage in (Stage.DRAWING, Stage.POSTING)


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (Index("ix_participant_unique", "giveaway_id", "user_tg_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger)
    username: Mapped[str | None] = mapped_column(String(64))
    joined_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # Анонимный билет для открытой проверки итогов.
    ticket: Mapped[str | None] = mapped_column(String(16), default=lambda: secrets.token_hex(8))
    is_winner: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Хэши признаков устройства с солью розыгрыша; стираются при подведении итогов.
    device_hash: Mapped[str | None] = mapped_column(String(32))
    fp_hash: Mapped[str | None] = mapped_column(String(32))
    ip_hash: Mapped[str | None] = mapped_column(String(32))
    # Похож на другого участника (его ID) — подсказка организатору, не блокировка.
    similar_to: Mapped[int | None] = mapped_column(BigInteger)
    # Язык личного сообщения об итогах; пусто — человек о нём не просил.
    notify_lang: Mapped[str | None] = mapped_column(String(8))
    invited_by: Mapped[int | None] = mapped_column(BigInteger)  # чья ссылка привела
    notified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Для победителя: место, срок «Забираю!», когда забрал, получил ли приз на самом деле и когда об этом спросили.
    place: Mapped[int | None] = mapped_column(Integer)
    claim_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    claimed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    delivery: Mapped[str | None] = mapped_column(String(8))
    asked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class BonusTicket(Base):
    """Дополнительный билет за друга, который вступил по ссылке. Участвует наравне с основным."""

    __tablename__ = "bonus_tickets"
    __table_args__ = (Index("ix_bonus_friend", "giveaway_id", "friend_tg_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger)
    friend_tg_id: Mapped[int] = mapped_column(BigInteger)
    ticket: Mapped[str] = mapped_column(String(16), default=lambda: secrets.token_hex(8))


class Draw(Base):
    """Протокол розыгрыша для открытой проверки (см. services/fairness.py). Только билеты, без имён и ID."""

    __tablename__ = "draws"

    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), primary_key=True)
    closed_at: Mapped[datetime] = mapped_column(UTCDateTime)  # когда закрылся приём участников
    frozen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    tickets: Mapped[list[str]] = mapped_column(JSON)
    beacon_round: Mapped[int] = mapped_column(BigInteger)
    randomness: Mapped[str | None] = mapped_column(String(64))
    signature: Mapped[str | None] = mapped_column(String(96))  # пусто — маяк не ответил, число придумал бот
    winners: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Кто стоял в очереди раньше, но не получил приз: билет -> unsubscribed | gone | replaced | silent | again
    # (silent — не забрал приз вовремя, again — ещё один билет человека, который уже был выбран).
    passed: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    # Замены по порядку: [[прежний билет, новый билет], …]. Новый победитель занимает место прежнего.
    swaps: Mapped[list[list[str]] | None] = mapped_column(JSON(none_as_null=True))


class PayStatus(StrEnum):
    PAID = "paid"  # премиум-пост куплен и ждёт розыгрыша
    HELD = "held"  # прямо сейчас тратится или возвращается
    USED = "used"
    REFUNDED = "refunded"


class Payment(Base):
    """Оплата звёздами. Записи не удаляются вместе с профилем: без них нельзя вернуть деньги."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(8))  # post | sub
    stars: Mapped[int] = mapped_column(Integer)
    charge_id: Mapped[str] = mapped_column(String(256), unique=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    held_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    giveaway_id: Mapped[int | None] = mapped_column(Integer)
    until: Mapped[datetime | None] = mapped_column(UTCDateTime)  # для подписки: оплачено до
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Visit(Base):
    """Кто открыл розыгрыш и на какие каналы был ещё не подписан. Нужен для анализа, потом стирается."""

    __tablename__ = "visits"

    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), primary_key=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    needed: Mapped[list[int]] = mapped_column(JSON, default=list)
    ready: Mapped[bool | None] = mapped_column(Boolean)  # выполнил все условия
    lang: Mapped[str | None] = mapped_column(String(8))
    tg_premium: Mapped[bool | None] = mapped_column(Boolean)
    invited_by: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class BlockedJoin(Base):
    """Кого не пустили в розыгрыш. Организатор может допустить человека (allowed)."""

    __tablename__ = "blocked_joins"
    __table_args__ = (Index("ix_blocked_unique", "giveaway_id", "user_tg_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger)
    username: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str] = mapped_column(String(16))
    match_user_id: Mapped[int | None] = mapped_column(BigInteger)
    allowed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Report(Base):
    """Жалоба участника на розыгрыш. Одна от человека."""

    __tablename__ = "reports"
    __table_args__ = (Index("ix_report_unique", "giveaway_id", "user_tg_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ErrorNote(Base):
    """Ошибка из лога для панели владельца. Одинаковые складываются в одну запись со счётчиком."""

    __tablename__ = "error_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    source: Mapped[str] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(Text)
    count: Mapped[int] = mapped_column(Integer, default=1)
    first_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
