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
    LargeBinary,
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
    GATHERING = "gathering"  # ждёт каналы-партнёры, пост выйдет по кнопке организатора (services/team.py)
    SCHEDULED = "scheduled"  # пост ещё не вышел, ждёт своего времени (services/planner.py)
    ACTIVE = "active"
    FINISHED = "finished"
    CANCELLED = "cancelled"


class Mode(StrEnum):
    """Как определяется победитель (services/play.py). При равенстве порядок всегда решает маяк."""

    RANDOM = "random"
    NUMBER = "number"  # чей ответ ближе к загаданному числу
    CONTEST = "contest"  # за чью работу больше голосов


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
    # Язык, который человек выбрал в приложении; пусто — как в его Telegram.
    lang: Mapped[str | None] = mapped_column(String(8))
    # Часовой пояс для постов и сообщений; пусто — московский.
    tz: Mapped[str | None] = mapped_column(String(40))
    # Тариф «Свои чернила»: включает всё из золотого месяца (services/brand.py).
    brand_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    brand_renewal_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Кто позвал в организаторы (services/invites.py).
    invited_by: Mapped[int | None] = mapped_column(BigInteger, index=True)
    # Письмо с новинками афиши: согласие и когда приходило последнее.
    digest: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    digest_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    digest_lang: Mapped[str | None] = mapped_column(String(8))
    # Адрес в личной кнопке меню (services/menu.py); пусто — у человека общая кнопка.
    menu_url: Mapped[str | None] = mapped_column(String(300))
    # Впервые открыл создание розыгрыша и впервые дошёл до готового поста (database/growth.py).
    new_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    look_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    @property
    def has_brand(self) -> bool:
        return self.brand_until is not None and self.brand_until > utcnow()

    @property
    def has_active_premium(self) -> bool:
        if self.has_brand:
            return True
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
    # Свои чернила канала: цвет «#rrggbb» и логотип (ключ в таблице logos).
    ink: Mapped[str | None] = mapped_column(String(7))
    logo: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Logo(Base):
    """Логотип канала. Ключ — отпечаток картинки, поэтому прошлые розыгрыши не меняются вместе с каналом."""

    __tablename__ = "logos"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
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
    # Как выбираем победителя и задание к нему (services/play.py):
    # number — {q, lo, hi, answer, salt}, contest — {q}.
    mode: Mapped[str] = mapped_column(String(8), default=Mode.RANDOM, server_default=Mode.RANDOM.value)
    task: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    # Викторина на входе: [{q, o: [варианты], a: номер верного}] и сколько раз можно ошибиться (пусто — сколько угодно).
    quiz: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON(none_as_null=True))
    quiz_tries: Mapped[int | None] = mapped_column(Integer)
    # Мгновенные призы: {codes: [промокоды], odds: выигрывает каждый N-й} (services/instant.py).
    instant: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    # Прямой эфир: победителей показываем всем сразу в show_at, а итоги в канал выходят после показа (services/live.py).
    live: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    show_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    live_called: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # позвали ли на эфир
    # Подарки Telegram по местам (пусто — на этом месте обычный приз) и оплата, из которой они куплены (services/gifts.py).
    gifts: Mapped[list[dict[str, Any] | None] | None] = mapped_column(JSON(none_as_null=True))
    gift_payment_id: Mapped[int | None] = mapped_column(Integer)
    # Базу восстановили из копии, и подарки могли уйти раньше: пока владелец не проверит, бот не дарит их и не возвращает звёзды.
    frozen: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Снимок оформления на момент публикации: {ink, logo} (services/brand.py).
    brand: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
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
    source: Mapped[int | None] = mapped_column(Integer)  # из поста какого партнёра пришёл (пусто — из основного)
    # Ответ в «угадай число» или работа в конкурсе; score — итог: насколько ошибся или сколько набрал голосов.
    guess: Mapped[int | None] = mapped_column(BigInteger)
    work: Mapped[str | None] = mapped_column(String(400))
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # работу скрыли
    score: Mapped[int | None] = mapped_column(BigInteger)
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


class Vote(Base):
    """Голос за работу в конкурсе (up) или жалоба на неё (flag). Признаки устройства стираются после итогов."""

    __tablename__ = "votes"
    __table_args__ = (Index("ix_vote_unique", "participant_id", "user_tg_id", "kind", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    participant_id: Mapped[int] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"))
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(4), default="up")
    device_hash: Mapped[str | None] = mapped_column(String(32))
    fp_hash: Mapped[str | None] = mapped_column(String(32))
    ip_hash: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Scratch(Base):
    """Мгновенный приз: раунд маяка назначается до того, как его число станет известно."""

    __tablename__ = "scratches"
    __table_args__ = (Index("ix_scratch_unique", "giveaway_id", "user_tg_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    ticket: Mapped[str] = mapped_column(String(16))
    round: Mapped[int] = mapped_column(BigInteger)
    randomness: Mapped[str | None] = mapped_column(String(64))
    won: Mapped[bool | None] = mapped_column(Boolean)  # пусто — число ещё не вышло
    code: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Partner(Base):
    """Канал-партнёр в совместном розыгрыше. Название храним здесь: канал принадлежит другому человеку."""

    __tablename__ = "partners"
    __table_args__ = (Index("ix_partner_unique", "giveaway_id", "channel_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    channel_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(String(256))
    username: Mapped[str | None] = mapped_column(String(64))
    post: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())  # публиковать ли пост и у него
    message_id: Mapped[int | None] = mapped_column(BigInteger)
    results_message_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class GiftStatus(StrEnum):
    PENDING = "pending"  # можно отправлять
    SENDING = "sending"  # отправляем прямо сейчас или не знаем, дошёл ли запрос
    SENT = "sent"
    REFUSED = "refused"  # человек запретил подарки: ждём, пока разрешит


class GiftSend(Base):
    """Один подарок Telegram за одно место. Удаляется только вместе с розыгрышем."""

    __tablename__ = "gift_sends"
    __table_args__ = (Index("ix_gift_place", "giveaway_id", "place", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    giveaway_id: Mapped[int] = mapped_column(ForeignKey("giveaways.id", ondelete="CASCADE"), index=True)
    place: Mapped[int] = mapped_column(Integer)
    user_tg_id: Mapped[int] = mapped_column(BigInteger)
    gift: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(8), index=True)
    tries: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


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
    # Для «угадай число» и конкурса: билет -> на сколько ошибся или сколько набрал голосов.
    scores: Mapped[dict[str, int] | None] = mapped_column(JSON(none_as_null=True))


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
    kind: Mapped[str] = mapped_column(String(8))  # post | sub | brand | gifts | year | inkyear
    parts: Mapped[dict[str, int] | None] = mapped_column(JSON(none_as_null=True))  # для gifts: {gifts, fee, post}
    stars: Mapped[int] = mapped_column(Integer)
    charge_id: Mapped[str] = mapped_column(String(256), unique=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    held_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    giveaway_id: Mapped[int | None] = mapped_column(Integer)
    until: Mapped[datetime | None] = mapped_column(UTCDateTime)  # для подписки и года: оплачено до
    told: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # напомнили, что год заканчивается
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class GoldLink(Base):
    """Подарочная ссылка владельца бота: золотой пост тем, кто открыл её первыми (services/presents.py)."""

    __tablename__ = "gold_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(60))  # кому или откуда, видит только владелец
    places: Mapped[int] = mapped_column(Integer)
    taken: Mapped[int] = mapped_column(Integer, default=0)
    closed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class GoldVisit(Base):
    """Человек открыл подарочную ссылку и, может быть, забрал подарок."""

    __tablename__ = "gold_visits"
    __table_args__ = (UniqueConstraint("link_id", "user_tg_id", name="uq_gold_visit"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    link_id: Mapped[int] = mapped_column(ForeignKey("gold_links.id", ondelete="CASCADE"), index=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    claimed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Secret(Base):
    """Ключи, которые бот создал сам (services/keys.py)."""

    __tablename__ = "secrets"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[str] = mapped_column(String(128))


class Backup(Base):
    """Копия базы, отправленная владельцу (services/backup.py). Сама в копию не входит."""

    __tablename__ = "backups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    made_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    size: Mapped[int] = mapped_column(Integer)
    counts: Mapped[dict[str, int]] = mapped_column(JSON)  # сколько строк в главных таблицах
    messages: Mapped[list[list[int]]] = mapped_column(JSON)  # [[чат, сообщение], …]
    keep: Mapped[bool] = mapped_column(Boolean, default=False)  # недельная: из чата её не убираем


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
    source: Mapped[int | None] = mapped_column(Integer)  # из поста какого партнёра
    # Викторина: на сколько вопросов уже ответил верно и сколько раз ошибся.
    quiz_done: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    quiz_wrong: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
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


class Flag(Base):
    """Переключатель владельца бота: меняется в панели, без перезапуска."""

    __tablename__ = "flags"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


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
