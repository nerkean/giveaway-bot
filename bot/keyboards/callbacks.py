"""CallbackData-фабрики. Префиксы короткие: лимит callback_data — 64 байта."""
from aiogram.filters.callback_data import CallbackData


class MenuCb(CallbackData, prefix="m"):
    action: str  # main | create | my | channels | broadcast


class ChannelCb(CallbackData, prefix="ch"):
    action: str  # add | del | cancel_add
    channel_id: int = 0  # id записи в БД


class CreateCb(CallbackData, prefix="gc"):
    action: str  # channel | toggle | req_done | end_quick | publish | cancel | noop | chat | no_photo
    value: int = 0


class JoinCb(CallbackData, prefix="j"):
    giveaway_id: int


class ManageCb(CallbackData, prefix="gm"):
    action: str  # list | view | finish_ask | finish | cancel_ask | cancel | reroll_menu | reroll
    giveaway_id: int = 0
    user_id: int = 0


class BroadcastCb(CallbackData, prefix="bc"):
    action: str  # send | cancel
