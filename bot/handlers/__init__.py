from aiogram import Router

from bot.handlers import (
    backup,
    broadcast,
    care,
    channels,
    giveaway_create,
    giveaway_manage,
    giveaway_participate,
    moderation,
    payments,
    privacy,
    start,
)


def get_routers() -> list[Router]:
    # start — первым: /start и /cancel должны срабатывать в любом FSM-состоянии.
    return [
        start.router,
        privacy.router,
        payments.router,
        care.router,
        backup.router,
        giveaway_participate.router,
        moderation.router,
        channels.router,
        giveaway_create.router,
        giveaway_manage.router,
        broadcast.router,
        start.fallback_router,
    ]
