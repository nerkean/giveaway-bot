"""Ответы на «Что-то не так?»: администратор отвечает на сообщение бота, а бот передаёт ответ человеку."""
from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import settings
from bot.i18n import t
from bot.keyboards.callbacks import CareCb
from bot.services import care
from bot.utils.telegram import user_mention

router = Router(name="care")
router.message.filter(F.chat.type == ChatType.PRIVATE, F.from_user.id.in_(settings.admin_ids))
router.callback_query.filter(F.from_user.id.in_(settings.admin_ids))


class Answer(StatesGroup):
    writing = State()


class ReplyToLetter(BaseFilter):
    """Сообщение — ответ на письмо из приложения. Кому оно, написано в кнопке под письмом."""

    async def __call__(self, message: Message) -> bool | dict[str, CareCb]:
        letter = message.reply_to_message
        if letter is None or letter.reply_markup is None or (message.text or "").startswith("/"):
            return False
        buttons = [button.callback_data or "" for row in letter.reply_markup.inline_keyboard for button in row]
        found = next((data for data in buttons if data.startswith(f"{CareCb.__prefix__}:")), None)
        return {"letter": CareCb.unpack(found)} if found else False


async def _pass(message: Message, bot: Bot, lang: str, letter: CareCb) -> None:
    passed = await care.answer(bot, letter.user_id, letter.lang, message)
    await message.reply(t(lang, "care.passed") if passed else t(lang, "care.not_passed", who=user_mention(letter.user_id, None, lang)))


@router.message(ReplyToLetter())
async def on_reply(message: Message, letter: CareCb, state: FSMContext, bot: Bot, lang: str) -> None:
    if await state.get_state() == Answer.writing.state:
        await state.clear()
    await _pass(message, bot, lang, letter)


@router.callback_query(CareCb.filter())
async def cb_answer(callback: CallbackQuery, callback_data: CareCb, state: FSMContext, bot: Bot, lang: str) -> None:
    await state.set_state(Answer.writing)
    await state.update_data(letter=callback_data.pack())
    await callback.answer()
    await bot.send_message(callback.from_user.id, t(lang, "care.write"))


@router.message(Answer.writing)
async def on_answer(message: Message, state: FSMContext, bot: Bot, lang: str) -> None:
    letter = CareCb.unpack((await state.get_data())["letter"])
    await state.clear()
    await _pass(message, bot, lang, letter)
