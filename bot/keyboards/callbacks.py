"""CallbackData-фабрики. Префиксы короткие: лимит callback_data — 64 байта."""
from aiogram.filters.callback_data import CallbackData


class MenuCb(CallbackData, prefix="m"):
    action: str  # main | create | my | channels | joined | afisha | gold | settings | help | broadcast | privacy…


class GoldCb(CallbackData, prefix="au"):
    """Золотые чернила: buy (kind), renew_on и renew_off (kind), refund_ask и refund (value — номер оплаты)."""

    action: str
    kind: str = ""
    value: int = 0


class SetCb(CallbackData, prefix="st"):
    """Настройки: lang, zones, tz, digest."""

    action: str
    value: str = ""


class ChannelCb(CallbackData, prefix="ch"):
    action: str  # add | del | cancel_add
    channel_id: int = 0  # id записи в БД


class CreateCb(CallbackData, prefix="gc"):
    action: str  # channel | toggle | req_done | end_quick | publish | cancel | noop | chat | no_photo
    value: int = 0


class JoinCb(CallbackData, prefix="j"):
    giveaway_id: int


class ReviewCb(CallbackData, prefix="rv"):
    """Решение администратора: пустить ли розыгрыш в афишу."""

    giveaway_id: int
    ok: bool


class GotCb(CallbackData, prefix="got"):
    """«Приз уже у тебя?»"""

    giveaway_id: int
    ok: bool


class CareCb(CallbackData, prefix="care"):
    """Ответить человеку, который написал через «Что-то не так?»."""

    user_id: int
    lang: str


class ManageCb(CallbackData, prefix="gm"):
    action: str  # list | view | finish_ask | finish | cancel_ask | cancel | publish_ask | publish | reroll_menu | reroll
    giveaway_id: int = 0
    user_id: int = 0


class BroadcastCb(CallbackData, prefix="bc"):
    action: str  # send | cancel


class BackupCb(CallbackData, prefix="bk"):
    """Копия базы: restore и cancel — ответ на присланный файл; was — «итоги уже были»; thaw — подарки можно дарить."""

    action: str
    giveaway_id: int = 0
