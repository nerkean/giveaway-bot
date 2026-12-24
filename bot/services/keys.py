"""Ключ, которым подписаны ссылки на розыгрыши и метки устройств.

Раньше он выводился из токена бота, и после замены токена перестали бы открываться ссылки во всех вышедших постах.
Теперь при первом запуске он сохраняется в базу и дальше от токена не зависит. Вместе с базой он попадает в её копию.
"""
from sqlalchemy.exc import IntegrityError

from bot.database.engine import session_maker
from bot.database.models import Secret
from bot.services import antifraud

SIGN = "sign"


async def load() -> None:
    """Берёт ключ из базы. Если его там нет, оставляет нынешний и запоминает."""
    async with session_maker() as session:
        saved = await session.get(Secret, SIGN)
        if saved is None:
            session.add(Secret(key=SIGN, value=antifraud.current_key().hex()))
            try:
                await session.commit()
            except IntegrityError:  # второй процесс успел раньше
                await session.rollback()
            saved = await session.get(Secret, SIGN)
            assert saved is not None
        antifraud.use_key(bytes.fromhex(saved.value))
