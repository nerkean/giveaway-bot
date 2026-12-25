"""Локализация: все тексты бота на русском и английском.

Язык пользователя определяется по language_code из Telegram (см. LanguageMiddleware):
русский — для ru/uk/be/kk, английский — для всех остальных. Пост в канале и итоги
розыгрыша пишутся на языке создателя (поле Giveaway.lang).
"""
from typing import Any

from bot.i18n_more import MORE

DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("ru", "en")
_RU_LIKE = {"ru", "uk", "be", "kk"}


LANGS = ("ru", "en")


def detect_lang(language_code: str | None) -> str:
    if not language_code:
        return DEFAULT_LANG
    base = language_code.split("-")[0].lower()
    return "ru" if base in _RU_LIKE else "en"


def t(lang: str, key: str, **kwargs: Any) -> str:
    """Текст по ключу. Неизвестный язык — английский; неизвестный ключ — сам ключ (видно в логах и тестах)."""
    entry = TEXTS.get(key)
    if entry is None:
        return key
    text = entry.get(lang) or entry[DEFAULT_LANG]
    return text.format(**kwargs) if kwargs else text


TEXTS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ команды меню
    "cmd.start": {"ru": "Главное меню", "en": "Main menu"},
    "cmd.new": {"ru": "Создать розыгрыш", "en": "Create a giveaway"},
    "cmd.my": {"ru": "Мои розыгрыши", "en": "My giveaways"},
    "cmd.channels": {"ru": "Мои каналы", "en": "My channels"},
    "cmd.premium": {"ru": "Золотые чернила", "en": "Golden Ink"},
    "cmd.paysupport": {"ru": "Вопросы об оплате", "en": "Payment support"},
    "cmd.privacy": {"ru": "Мои данные", "en": "My data"},
    "cmd.cancel": {"ru": "Отменить действие", "en": "Cancel current action"},

    # ------------------------------------------------------------ кнопки
    "kb.create": {"ru": "➕ Создать розыгрыш", "en": "➕ Create a giveaway"},
    "kb.my_giveaways": {"ru": "🎁 Мои розыгрыши", "en": "🎁 My giveaways"},
    "kb.my_channels": {"ru": "📢 Мои каналы", "en": "📢 My channels"},
    "kb.broadcast": {"ru": "📨 Рассылка", "en": "📨 Broadcast"},
    "kb.to_menu": {"ru": "⬅️ В меню", "en": "⬅️ Menu"},
    "kb.add_channel": {"ru": "➕ Подключить канал", "en": "➕ Connect a channel"},
    "kb.open_app": {"ru": "🐾 Открыть приложение", "en": "🐾 Open the app"},
    "kb.pick_channel": {"ru": "📢 Выбрать канал", "en": "📢 Choose a channel"},
    "kb.pick_group": {"ru": "👥 Выбрать группу", "en": "👥 Choose a group"},
    "kb.connect_channel": {"ru": "📢 Подключить канал", "en": "📢 Connect a channel"},
    "kb.cancel": {"ru": "✖️ Отмена", "en": "✖️ Cancel"},
    "kb.cancel_create": {"ru": "✖️ Отменить создание", "en": "✖️ Cancel"},
    "kb.open_builder": {"ru": "🎁 Открыть конструктор розыгрыша", "en": "🎁 Open giveaway builder"},
    "kb.open_builder_hint": {"ru": "Жми кнопку ниже ⬇️", "en": "Tap the button below ⬇️"},
    "kb.create_in_chat": {"ru": "💬 Создать пошагово в чате", "en": "💬 Create step by step in chat"},
    "kb.no_photo": {"ru": "➡️ Без фото", "en": "➡️ No photo"},
    "kb.done": {"ru": "➡️ Готово", "en": "➡️ Done"},
    "kb.plus_1h": {"ru": "+1 час", "en": "+1 hour"},
    "kb.plus_24h": {"ru": "+24 часа", "en": "+24 hours"},
    "kb.plus_3d": {"ru": "+3 дня", "en": "+3 days"},
    "kb.participate": {"ru": "Участвовать ({count})", "en": "Join ({count})"},
    "kb.join_app": {"ru": "🎁 Участвовать", "en": "🎁 Join"},
    "kb.results": {"ru": "🐾 Проверить себя", "en": "🐾 Did I win?"},
    "kb.claim": {"ru": "🎁 Забрать приз", "en": "🎁 Claim the prize"},
    "kb.join_page": {"ru": "🐾 Открыть розыгрыш", "en": "🐾 Open the giveaway"},
    "kb.open_giveaway": {"ru": "🐾 Открыть розыгрыш", "en": "🐾 Open the giveaway"},
    "kb.got_yes": {"ru": "Да, приз у меня", "en": "Yes, I have it"},
    "kb.got_no": {"ru": "Ещё нет", "en": "Not yet"},
    "kb.review_yes": {"ru": "✅ В афишу", "en": "✅ Approve"},
    "kb.review_no": {"ru": "❌ Отклонить", "en": "❌ Reject"},
    "kb.panel": {"ru": "📊 Панель владельца", "en": "📊 Owner panel"},
    "kb.afisha": {"ru": "🎪 Открыть афишу", "en": "🎪 Open the directory"},
    "kb.publish_now": {"ru": "🚀 Опубликовать сейчас", "en": "🚀 Publish now"},
    "kb.unschedule": {"ru": "❌ Убрать из расписания", "en": "❌ Remove from the schedule"},
    "kb.verify": {"ru": "🔍 Проверить честность", "en": "🔍 Check fairness"},
    "kb.publish": {"ru": "🚀 Опубликовать", "en": "🚀 Publish"},
    "kb.finish_now": {"ru": "🏁 Завершить сейчас", "en": "🏁 Finish now"},
    "kb.cancel_giveaway": {"ru": "❌ Отменить розыгрыш", "en": "❌ Cancel giveaway"},
    "kb.reroll": {"ru": "🔄 Переиграть победителя", "en": "🔄 Reroll a winner"},
    "kb.to_list": {"ru": "⬅️ К списку", "en": "⬅️ Back to list"},
    "kb.yes": {"ru": "✅ Да", "en": "✅ Yes"},
    "kb.no": {"ru": "⬅️ Нет", "en": "⬅️ No"},
    "kb.replace_winner": {"ru": "🔄 Заменить {name}", "en": "🔄 Replace {name}"},
    "kb.back": {"ru": "⬅️ Назад", "en": "⬅️ Back"},
    "kb.manage": {"ru": "⚙️ Управление розыгрышем", "en": "⚙️ Manage giveaway"},
    "kb.send_broadcast": {"ru": "📨 Отправить ({count})", "en": "📨 Send ({count})"},

    # ------------------------------------------------------------ общее и /start
    "common.cancelled": {"ru": "Отменено", "en": "Cancelled"},
    "start.welcome": {
        "ru": (
            "Мяу! Я Клякса 🐾\n"
            "Провожу розыгрыши в Telegram-каналах, а ты отдыхаешь.\n\n"
            "<b>Как это работает</b>\n"
            "1. Добавь меня админом в канал.\n"
            "2. Расскажи, что разыгрываем и до какого числа.\n"
            "3. Я опубликую пост, проверю подписки и честно вытяну победителей.\n\n"
            "/new — новый розыгрыш\n"
            "/my — мои розыгрыши\n"
            "/channels — каналы\n"
            "/cancel — передумать"
        ),
        "en": (
            "Meow! I'm Klyaksa 🐾\n"
            "I run giveaways in Telegram channels while you relax.\n\n"
            "<b>How it works</b>\n"
            "1. Make me an admin in your channel.\n"
            "2. Tell me the prize and the deadline.\n"
            "3. I'll publish the post, check subscriptions and fairly draw the winners.\n\n"
            "/new — new giveaway\n"
            "/my — my giveaways\n"
            "/channels — channels\n"
            "/cancel — change your mind"
        ),
    },
    "start.cancelled": {"ru": "Ладно, забыли. Я уже свернулась обратно клубком.", "en": "Okay, forgotten. I'm already curled up again."},
    "start.main_menu": {"ru": "Чем займёмся?", "en": "What shall we do?"},
    "start.stale_button": {
        "ru": "Эта кнопка уже не работает. Открой меню заново: /start",
        "en": "This button no longer works. Open the menu again: /start",
    },

    # ------------------------------------------------------------ каналы
    "channels.list": {
        "ru": (
            "📢 <b>Каналы под моей лапой</b>\n\n"
            "{channels}\n\n"
            "Нажми на канал, чтобы отключить его."
        ),
        "en": (
            "📢 <b>Channels under my paw</b>\n\n"
            "{channels}\n\n"
            "Tap a channel to disconnect it."
        ),
    },
    "channels.empty": {
        "ru": "Каналов пока нет, и мне негде точить когти. Подключим первый?",
        "en": "No channels yet, so I have nowhere to sharpen my claws. Shall we connect one?",
    },
    "channels.add_help": {
        "ru": (
            "📢 <b>Подключаем канал</b>\n\n"
            "1. Сделай меня админом с правом <b>публикации сообщений</b>.\n"
            "2. Перешли мне любое сообщение из канала. Подойдёт и @username, ссылка t.me/… или ID (например, <code>-1001234567890</code>).\n\n"
            "Для группы пришли её @username или ID, я тоже должна быть там админом."
        ),
        "en": (
            "📢 <b>Let's connect a channel</b>\n\n"
            "1. Make me an admin with permission to <b>post messages</b>.\n"
            "2. Forward me any message from the channel. Its @username, a t.me/… link or ID (e.g. <code>-1001234567890</code>) works too.\n\n"
            "For a group, send its @username or ID. I need to be an admin there as well."
        ),
    },
    "channels.pick": {
        "ru": "Жми «Выбрать канал» внизу экрана: Telegram покажет твои каналы и сам выдаст мне права. Сработает, даже если я там уже админ.",
        "en": "Tap “Choose a channel” at the bottom: Telegram will list your channels and grant me the rights. It works even if I'm already an admin there.",
    },
    "channels.deleted": {"ru": "Канал отключён", "en": "Channel disconnected"},
    "channels.not_found": {"ru": "Канал не найден", "en": "Channel not found"},
    "channels.err_unrecognized": {
        "ru": "Не поняла, что это за канал. Перешли сообщение из него или пришли @username / ID.",
        "en": "I can't tell which channel that is. Forward a message from it or send its @username / ID.",
    },
    "channels.err_not_found": {
        "ru": "Не нашла такой канал. Меня точно добавили туда админом?",
        "en": "I can't find that channel. Am I definitely an admin there?",
    },
    "channels.err_wrong_type": {
        "ru": "Это не канал и не группа. С остальным я не дружу.",
        "en": "That's neither a channel nor a group. I don't do anything else.",
    },
    "channels.err_rights_unknown": {
        "ru": "Не получилось проверить мои права. Убедись, что я админ, и попробуй снова.",
        "en": "I couldn't check my rights. Make sure I'm an admin and try again.",
    },
    "channels.err_not_admin": {
        "ru": "Я там не админ. Выдай мне права и возвращайся.",
        "en": "I'm not an admin there. Give me the rights and come back.",
    },
    "channels.err_no_post_right": {
        "ru": "Мне не хватает права «Публикация сообщений». Включи его в настройках админа.",
        "en": "I'm missing the “Post messages” right. Turn it on in my admin settings.",
    },
    "channels.err_user_not_admin": {
        "ru": "⚠️ Ты не админ этого канала, поэтому подключить его не могу. Чужое не трогаю.",
        "en": (
            "⚠️ You're not an admin of this channel, so I can't connect it. I don't touch what isn't yours."
        ),
    },
    "channels.connected": {
        "ru": "✅ Канал «{title}» подключён. Уже обнюхала, мне нравится.",
        "en": "✅ “{title}” is connected. I've sniffed around, I like it.",
    },
    "channels.updated": {"ru": "✅ Канал «{title}» обновлён.", "en": "✅ “{title}” is updated."},

    # ------------------------------------------------------------ создание розыгрыша
    "create.need_channel": {
        "ru": "Сначала нужен канал, иначе куда публиковать? Подключим?",
        "en": "We need a channel first, or where would I post? Shall we connect one?",
    },
    "create.open_builder": {
        "ru": (
            "🎁 <b>Новый розыгрыш</b>\n\n"
            "Жми «Открыть конструктор» внизу экрана. Там форма, а я сижу рядом и подсказываю."
        ),
        "en": (
            "🎁 <b>New giveaway</b>\n\n"
            "Tap “Open giveaway builder” at the bottom of the screen. There's a form, and I'll sit next to it and help."
        ),
    },
    "create.open_app": {
        "ru": (
            "🎁 <b>Новый розыгрыш</b>\n\n"
            "Открывай конструктор: четыре коротких шага, и пост в канале. Я рядом."
        ),
        "en": (
            "🎁 <b>New giveaway</b>\n\n"
            "Open the builder: four short steps and the post is in your channel. I'll be right there."
        ),
    },
    "create.or_in_chat": {"ru": "Или давай по шагам прямо здесь:", "en": "Or let's go step by step right here:"},
    "create.in_chat_ok": {"ru": "Хорошо, давай в чате. Усаживаюсь поудобнее.", "en": "Okay, in the chat then. Getting comfy."},
    "create.step1": {
        "ru": (
            "🎁 <b>Новый розыгрыш</b>\n\n"
            "<b>Шаг 1/6.</b> Где публикуем пост?"
        ),
        "en": (
            "🎁 <b>New giveaway</b>\n\n"
            "<b>Step 1/6.</b> Where do we post it?"
        ),
    },
    "create.cancelled": {"ru": "Отменила, как будто ничего и не было.", "en": "Cancelled, as if nothing ever happened."},
    "create.builder_hidden": {"ru": "Кнопку конструктора убрала.", "en": "I've put the builder button away."},
    "create.preview_button": {
        "ru": "Это пока только предпросмотр. Кнопка оживёт после публикации.",
        "en": "This is only a preview. The button comes alive after publishing.",
    },
    "create.step2": {
        "ru": (
            "Канал: <b>{channel}</b>\n\n"
            "<b>Шаг 2/6.</b> Что разыгрываем? Пришли текст поста.\n"
            "Можно фото с подписью. Жирный шрифт и ссылки сохраню."
        ),
        "en": (
            "Channel: <b>{channel}</b>\n\n"
            "<b>Step 2/6.</b> What's the prize? Send me the post text.\n"
            "A photo with a caption works too. I'll keep bold text and links."
        ),
    },
    "create.need_caption": {
        "ru": "Фото красивое, но нужна подпись: она и станет текстом поста.",
        "en": "Nice photo, but it needs a caption: that will be the post text.",
    },
    "create.need_text": {"ru": "Мне нужен текст или фото с подписью.", "en": "I need text or a photo with a caption."},
    "create.too_long_text": {
        "ru": "Многовато: помещается максимум {limit} символов. Сократи и пришли ещё раз.",
        "en": "A bit much: {limit} characters is the most I can fit. Shorten it and send again.",
    },
    "create.too_long_caption": {
        "ru": "Для подписи к фото многовато: максимум {limit} символов. Сократи и пришли ещё раз.",
        "en": "Too much for a photo caption: {limit} characters max. Shorten it and send again.",
    },
    "create.limit_premium": {"ru": "без ограничений (Золотые чернила)", "en": "no limit (Golden Ink)"},
    "create.limit_free": {"ru": "до {limit} в бесплатном режиме", "en": "up to {limit} on the free plan"},
    "create.step3": {
        "ru": (
            "<b>Шаг 3/6.</b> На какие каналы нужно подписаться участникам? Отметь их ({hint}) и нажми «Готово»."
        ),
        "en": (
            "<b>Step 3/6.</b> Which channels should participants subscribe to? Pick them ({hint}) and tap “Done”."
        ),
    },
    "create.limit_reached": {
        "ru": "В бесплатном режиме можно выбрать не более {limit} каналов. С «Золотыми чернилами» — без ограничений.",
        "en": "The free plan allows up to {limit} channels. Golden Ink has no limit.",
    },
    "join.need_subs": {"ru": "Сначала подпишись на все каналы из условий.", "en": "Subscribe to all the required channels first."},
    "create.pick_one": {"ru": "Выбери хотя бы один канал для подписки.", "en": "Pick at least one channel to subscribe to."},
    "create.step4": {
        "ru": "<b>Шаг 4/6.</b> Сколько будет победителей? Пришли число от 1 до {max}.",
        "en": "<b>Step 4/6.</b> How many winners? Send a number from 1 to {max}.",
    },
    "create.winners_invalid": {
        "ru": "Победителей может быть от 1 до {max}. Нужно целое число: половинок не бывает.",
        "en": "There can be 1 to {max} winners. Whole numbers only, no halves.",
    },
    "create.step5": {
        "ru": (
            "<b>Шаг 5/6.</b> Когда тянем победителей?\n\n"
            "Пришли дату и время: <code>ДД.ММ.ГГГГ ЧЧ:ММ</code>, например <code>{example}</code>. Или выбери вариант ниже.\n\n"
            "Сейчас: {now}. Другой часовой пояс можно выбрать в приложении, в профиле."
        ),
        "en": (
            "<b>Step 5/6.</b> When do we draw the winners?\n\n"
            "Send the date and time: <code>DD.MM.YYYY HH:MM</code>, e.g. <code>{example}</code>. Or pick an option below.\n\n"
            "Now: {now}. You can pick another time zone in the app, in your profile."
        ),
    },
    "create.date_invalid": {
        "ru": "Не разобрала дату. Нужно вот так: <code>31.12.2026 18:00</code>.",
        "en": "I can't read that date. It should look like this: <code>31.12.2026 18:00</code>.",
    },
    "create.date_past": {
        "ru": "Это время уже прошло, а назад я не умею. Сейчас {now}.",
        "en": "That time has passed, and I can't go back. Now: {now}.",
    },
    "create.date_too_far": {
        "ru": "Больше года ждать не готова даже я. Выбери дату поближе.",
        "en": "More than a year is too long even for me. Pick a closer date.",
    },
    "create.channels_gone": {
        "ru": "Выбранные каналы уже отключены. Давай начнём заново.",
        "en": "The channels you picked are disconnected. Let's start over.",
    },
    "create.post_too_long": {
        "ru": "Вместе с условиями пост не влезает в лимит Telegram. Пришли текст покороче.",
        "en": "With the conditions added, the post exceeds Telegram's limit. Send a shorter text.",
    },
    "create.step6": {
        "ru": (
            "<b>Шаг 6/6.</b> Вот что получилось ☝️\n\n"
            "Канал: <b>{channel}</b>\n"
            "Подписка на: {required}\n"
            "Победителей: <b>{winners}</b>\n"
            "Итоги: <b>{end}</b>\n\n"
            "Публикую?"
        ),
        "en": (
            "<b>Step 6/6.</b> Here's what we've got ☝️\n\n"
            "Channel: <b>{channel}</b>\n"
            "Subscribe to: {required}\n"
            "Winners: <b>{winners}</b>\n"
            "Ends: <b>{end}</b>\n\n"
            "Shall I publish it?"
        ),
    },
    "create.end_passed": {
        "ru": "Пока мы думали, время итогов прошло. Создай розыгрыш заново.",
        "en": "While we were thinking, the end time passed. Please create the giveaway again.",
    },
    "create.publish_failed": {
        "ru": (
            "⚠️ Канал меня не пустил. Проверь, что я там админ с правом публикации.\n\n"
            "Telegram ответил: <code>{error}</code>"
        ),
        "en": (
            "⚠️ The channel wouldn't let me in. Check that I'm an admin there with permission to post.\n\n"
            "Telegram said: <code>{error}</code>"
        ),
    },
    "create.published_toast": {"ru": "Опубликовано!", "en": "Published!"},
    "create.published": {
        "ru": (
            "✅ Розыгрыш #{id} уже в канале!\n\n"
            '<a href="{link}">Открыть пост</a>\n'
            "Итоги подведу <b>{end}</b>, можешь не караулить."
        ),
        "en": (
            "✅ Giveaway #{id} is live!\n\n"
            '<a href="{link}">Open the post</a>\n'
            "I'll draw the winners on <b>{end}</b>, no need to keep watch."
        ),
    },

    # ------------------------------------------------------------ расписание
    "plan.past": {"ru": "Выход поста должен быть в будущем. Сейчас {now}.", "en": "The post must come out in the future. Now: {now}."},
    "plan.too_far": {"ru": "Запланировать можно не дальше, чем на {days} день вперёд.", "en": "You can schedule up to {days} days ahead."},
    "plan.end_first": {"ru": "Итоги получаются раньше публикации. Поправь время.", "en": "The results would come before the post. Fix the time."},
    "plan.overlap": {
        "ru": "Розыгрыш длиннее, чем пауза между повторами: новый начнётся раньше, чем закончится этот.",
        "en": "The giveaway is longer than the pause between repeats: a new one would start before this one ends.",
    },
    "plan.golden": {"ru": "Выход по расписанию доступен в золотых розыгрышах.", "en": "Scheduling is available for golden giveaways."},
    "plan.repeat_sub": {"ru": "Повтор работает с подпиской «Золотой месяц».", "en": "Repeating needs the Golden month subscription."},
    "plan.no_channel": {"ru": "Канал больше не подключён.", "en": "The channel is no longer connected."},
    "plan.no_sub": {"ru": "Подписка «Золотые чернила» закончилась, а серия работает только с ней.", "en": "The Golden Ink subscription has ended, and a series needs it."},
    "plan.stuck": {
        "ru": "Меня перезапустили прямо во время публикации. Проверь канал: если пост всё-таки вышел, удали его и создай розыгрыш заново.",
        "en": "I was restarted right while publishing. Check the channel: if the post did come out, delete it and create the giveaway again.",
    },
    "plan.failed": {
        "ru": "⚠️ <b>Розыгрыш не вышел</b>\n\n{title}\n\nПричина: {reason}",
        "en": "⚠️ <b>The giveaway didn't come out</b>\n\n{title}\n\nReason: {reason}",
    },
    "plan.published": {
        "ru": '🚀 <b>Розыгрыш вышел по расписанию</b>\n\n{title}\n<a href="{link}">Открыть пост</a>\n\nИтоги подведу {end}.',
        "en": '🚀 <b>The scheduled giveaway is live</b>\n\n{title}\n<a href="{link}">Open the post</a>\n\nResults: {end}.',
    },
    "plan.next": {"ru": "Следующий в серии выйдет {at}.", "en": "The next one in the series comes out on {at}."},
    "plan.new_codes": {"ru": "Промокоды одноразовые: добавь новые на его странице.", "en": "Promo codes are single-use: add new ones on its page."},

    # ------------------------------------------------------------ Mini App
    "wa.bad_data": {"ru": "Не смогла прочитать данные из конструктора.", "en": "I couldn't read the data from the builder."},
    "wa.outdated": {"ru": "Конструктор устарел. Открой его заново.", "en": "The builder is outdated. Please open it again."},
    "wa.no_channel": {
        "ru": "Не вижу канал публикации среди подключённых.",
        "en": "The publishing channel isn't among your connected ones.",
    },
    "wa.channel_gone": {"ru": "Один из каналов для подписки уже отключён.", "en": "One of the required channels is disconnected."},
    "wa.limit": {
        "ru": "В бесплатном режиме — не более {limit} каналов для подписки.",
        "en": "The free plan allows up to {limit} required channels.",
    },
    "wa.prizes": {"ru": "Впиши приз для каждого места, до {max} символов.", "en": "Fill in a prize for every place, up to {max} characters."},
    "wa.word": {"ru": "Кодовое слово — от 2 до 32 букв или цифр, подсказка — до 100 символов.", "en": "The code word needs 2 to 32 letters or digits, the hint up to 100 characters."},
    "wa.codes": {"ru": "Промокодов не может быть больше, чем победителей, и каждый — до 300 символов.", "en": "There can't be more promo codes than winners, and each one is up to 300 characters."},
    "wa.empty_text": {"ru": "Текст поста пустой. Что разыгрываем-то?", "en": "The post is empty. So what's the prize?"},
    "wa.long_text": {"ru": "Текст длиннее {limit} символов.", "en": "The text is longer than {limit} characters."},
    "wa.bad_date": {"ru": "Неверная дата окончания.", "en": "Invalid end date."},
    "wa.error": {
        "ru": (
            "⚠️ {error}\n\n"
            "Открой конструктор ещё раз кнопкой внизу экрана."
        ),
        "en": (
            "⚠️ {error}\n\n"
            "Open the builder again with the button at the bottom of the screen."
        ),
    },
    "wa.received": {"ru": "✅ Форму получила, спасибо!", "en": "✅ Got the form, thanks!"},
    "wa.photo_step": {
        "ru": (
            "🖼 <b>Добавим картинку?</b>\n\n"
            "Пришли фото для поста или нажми «Без фото»."
        ),
        "en": (
            "🖼 <b>Shall we add a picture?</b>\n\n"
            "Send a photo for the post or tap “No photo”."
        ),
    },
    "wa.caption_too_long": {
        "ru": (
            "С фото помещается не больше {limit} символов, а текст длиннее. Убери фото или сократи текст."
        ),
        "en": (
            "With a photo I can fit up to {limit} characters, and your text is longer. Drop the photo or shorten the text."
        ),
    },
    "wa.photo_or_skip": {"ru": "Жду фото или кнопку «Без фото».", "en": "I'm waiting for a photo or the “No photo” button."},

    "api.oops": {"ru": "Ой, у меня что-то сломалось. Попробуй ещё раз чуть позже.", "en": "Oops, something broke on my side. Try again a bit later."},
    "api.slow_down": {"ru": "Слишком быстро, лапы не успевают. Подожди несколько секунд.", "en": "Too fast, my paws can't keep up. Wait a few seconds."},
    "privacy.text": {
        "ru": "🔒 <b>Твои данные</b>\n\nЯ храню твой Telegram ID, имя, подключённые каналы, розыгрыши и участие в них. Всё это можно удалить в любой момент.",
        "en": "🔒 <b>Your data</b>\n\nI store your Telegram ID, name, connected channels, giveaways and your entries. You can delete all of it at any time.",
    },
    "privacy.contact": {"ru": "\n\nВопросы о данных: {contact}", "en": "\n\nQuestions about data: {contact}"},
    "privacy.ask": {
        "ru": "Точно удалить? Исчезнут профиль, «Золотые чернила», каналы, розыгрыши и твоё участие, <b>в том числе выигрыши</b>. Вернуть это нельзя. Посты в каналах останутся.",
        "en": "Delete for sure? Your profile, Golden Ink, channels, giveaways and entries will be gone, <b>including prizes you won</b>. This can't be undone. Posts in channels stay.",
    },
    "privacy.active": {
        "ru": "У тебя есть идущий розыгрыш, и люди ждут итогов. Сначала заверши или отмени его, а потом удаляй данные.",
        "en": "You have a running giveaway and people are waiting for the results. Finish or cancel it first, then delete your data.",
    },
    "privacy.done": {"ru": "Готово, я всё о тебе забыла. Захочешь вернуться — /start.", "en": "Done, I've forgotten everything about you. Come back any time: /start."},
    "kb.premium": {"ru": "✨ Открыть «Золотые чернила»", "en": "✨ Open Golden Ink"},
    "pay.post_title": {"ru": "Золотой пост", "en": "Golden post"},
    "pay.post_text": {
        "ru": "Один розыгрыш: билеты за друзей, кодовое слово, автовыдача промокодов, расписание, своя кнопка и подробный анализ.",
        "en": "One giveaway: friend tickets, a code word, automatic promo codes, scheduling, your own button and a deep analysis.",
    },
    "pay.sub_title": {"ru": "Золотые чернила на месяц", "en": "Golden Ink for a month"},
    "pay.sub_text": {
        "ru": "Все розыгрыши золотые, плюс серии по расписанию и общая статистика. Продлевается каждые 30 дней, отключить можно в любой момент.",
        "en": "All your giveaways are golden, plus repeating series and overall statistics. Renews every 30 days, cancel any time.",
    },
    "pay.menu": {
        "ru": "✨ <b>Золотые чернила</b>\n\nПревращают обычный розыгрыш в золотой:\n\n🎟 билеты за приглашённых друзей\n🔑 кодовое слово, спрятанное в твоём посте или видео\n🎁 промокоды победителям выдаю сама\n🗓 выход по расписанию и повтор каждую неделю\n🎨 своя надпись и цвет кнопки, напоминание перед итогами\n📢 сколько угодно каналов, без моей подписи\n📈 подробный анализ и выгрузка участников\n\nОдин розыгрыш: <b>{post} ⭐</b>\nВсе розыгрыши месяца: <b>{sub} ⭐</b>",
        "en": "✨ <b>Golden Ink</b>\n\nTurns a regular giveaway into a golden one:\n\n🎟 tickets for invited friends\n🔑 a code word hidden in your post or video\n🎁 I hand promo codes to the winners myself\n🗓 scheduling and weekly repeats\n🎨 your own button text and colour, a reminder before the results\n📢 any number of channels, no signature of mine\n📈 a deep analysis and participant export\n\nOne giveaway: <b>{post} ⭐</b>\nEvery giveaway for a month: <b>{sub} ⭐</b>",
    },
    "pay.no_app": {"ru": "«Золотые чернила» пока недоступны: у бота не настроено приложение.", "en": "Golden Ink isn't available yet: the bot has no app configured."},
    "pay.thanks_post": {
        "ru": "Мур! Золотой пост твой ✨ Он сработает при публикации розыгрыша в приложении. Передумаешь — верни звёзды в разделе «Золотые чернила», пока не потратил.",
        "en": "Purr! The golden post is yours ✨ It applies when you publish a giveaway in the app. Changed your mind? Get the stars back in the Golden Ink section while it's unused.",
    },
    "pay.thanks_sub": {
        "ru": "Мур! Золотые чернила льются до {until} ✨ Дальше они продлеваются сами, отключить можно в приложении.",
        "en": "Purr! Golden Ink flows until {until} ✨ It then renews by itself; you can turn that off in the app.",
    },
    "pay.sub_failed": {
        "ru": "Не получилось продлить «Золотые чернила»: не хватило звёзд. Оформить их снова можно в приложении.",
        "en": "Golden Ink couldn't be renewed: not enough stars. You can subscribe again in the app.",
    },
    "pay.wrong_user": {"ru": "Этот счёт выписан другому человеку. Открой «Золотые чернила» у себя.", "en": "This invoice belongs to someone else. Open Golden Ink yourself."},
    "pay.already_sub": {"ru": "Золотые чернила уже включены, второй раз платить не нужно.", "en": "Golden Ink is already on, no need to pay twice."},
    "pay.unavailable": {"ru": "Не получилось выставить счёт. Попробуй чуть позже.", "en": "Couldn't create an invoice. Try again a bit later."},
    "pay.no_credit": {"ru": "Нет оплаченного золотого поста. Оплати его или выбери обычный пост.", "en": "You have no paid golden post. Buy one or choose a regular post."},
    "pay.kept": {"ru": "\n\nЗвёзды не пропали: золотой пост остался у тебя, его можно использовать снова или вернуть.", "en": "\n\nYour stars are safe: the golden post is still yours to use again or refund."},
    "pay.locked": {"ru": "Это доступно в золотых розыгрышах.", "en": "This is available for golden giveaways."},
    "pay.refund_no": {"ru": "Этот золотой пост уже использован или возвращён.", "en": "This golden post has already been used or refunded."},
    "pay.refund_failed": {"ru": "Telegram не дал вернуть звёзды. Напиши в поддержку: /paysupport.", "en": "Telegram refused the refund. Contact support: /paysupport."},
    "pay.refund_later": {"ru": "Telegram не ответил. Возврат проверю сама в течение 20 минут.", "en": "Telegram didn't answer. I'll check the refund myself within 20 minutes."},
    "pay.renewal_failed": {"ru": "Не получилось изменить продление. Это можно сделать в Telegram: Настройки → Мои звёзды.", "en": "Couldn't change the renewal. You can do it in Telegram: Settings → My Stars."},
    "pay.cancel_first": {"ru": "Сначала отключи продление «Золотых чернил»: иначе звёзды будут списываться и дальше.", "en": "Turn off the Golden Ink renewal first, otherwise stars will keep being charged."},
    "pay.support": {
        "ru": "💬 <b>Вопросы об оплате</b>\n\nЗолотой пост, который ты ещё не потратил, можно вернуть самому: приложение → Профиль → «Золотые чернила» → «Вернуть». Продление подписки отключается там же.",
        "en": "💬 <b>Payment support</b>\n\nYou can refund an unused golden post yourself: app → Profile → Golden Ink → “Refund”. Subscription renewal is turned off there too.",
    },
    "pay.support_contact": {"ru": "\n\nПо остальным вопросам пиши: {contact}. Приложи номер оплаты.", "en": "\n\nFor anything else, contact {contact}. Include the payment number."},
    "pay.support_list": {"ru": "\n\nТвои последние оплаты:\n{list}", "en": "\n\nYour recent payments:\n{list}"},
    "pay.stats_locked": {"ru": "Общая статистика открыта, пока действует подписка «Золотые чернила».", "en": "Overall statistics are open while the Golden Ink subscription is active."},
    "insight.report": {
        "ru": "📈 <b>Прошла неделя</b>\n\nРозыгрыш: {title}\nНовых подписок: <b>+{gained}</b>\nИз них осталось: <b>{stayed}%</b>",
        "en": "📈 <b>A week has passed</b>\n\nGiveaway: {title}\nNew subscriptions: <b>+{gained}</b>\nStill subscribed: <b>{stayed}%</b>",
    },
    "kb.insight": {"ru": "📈 Открыть анализ", "en": "📈 Open the analysis"},
    "csv.header": {"ru": "ID|Username|Вступил ({tz})|Место|Приз|Привёл друзей|Билет", "en": "ID|Username|Joined ({tz})|Place|Prize|Friends invited|Ticket"},
    "csv.yes": {"ru": "да", "en": "yes"},
    "csv.caption": {"ru": "Участники розыгрыша: {title}", "en": "Giveaway participants: {title}"},
    "left.h": {"ru": "{n} ч", "en": "{n} h"},
    "left.m": {"ru": "{n} мин", "en": "{n} min"},
    "post.friends": {
        "ru": "🎟 <b>Больше шансов:</b> позови друга по своей ссылке и получи ещё один билет, до пяти.",
        "en": "🎟 <b>More chances:</b> invite a friend with your link and get one more ticket, up to five.",
    },
    "post.remind": {"ru": "⏰ <b>Скоро итоги!</b>\n\nОсталось {left}. Ещё можно успеть.", "en": "⏰ <b>Results are coming!</b>\n\n{left} left. There's still time to join."},
    "post.remind_many": {"ru": "⏰ <b>Скоро итоги!</b>\n\nОсталось {left}, участников уже {count}. Ещё можно успеть.", "en": "⏰ <b>Results are coming!</b>\n\n{left} left, {count} people are in. There's still time to join."},
    "pay.terms": {"ru": "Условия «Золотых чернил»: {url}", "en": "Golden Ink terms: {url}"},
    "pay.admin_usage": {"ru": "Пришли так: /refund номер_оплаты", "en": "Usage: /refund payment_number"},
    "pay.admin_unknown": {"ru": "Не нашла такую оплату.", "en": "I can't find this payment."},
    "pay.admin_already": {"ru": "Эти звёзды уже вернули.", "en": "These stars have already been refunded."},
    "pay.admin_done": {"ru": "Звёзды вернула.", "en": "The stars are refunded."},
    "kb.privacy_more": {"ru": "Подробнее", "en": "Details"},
    "kb.privacy_delete": {"ru": "🗑 Удалить мои данные", "en": "🗑 Delete my data"},
    "kb.privacy_confirm": {"ru": "Да, удалить всё", "en": "Yes, delete everything"},
    "api.start_first": {"ru": "Сначала напиши мне в чат /start, а потом вернись сюда.", "en": "Send me /start in the chat first, then come back here."},
    "api.bad_photo": {"ru": "Нужна картинка JPG, PNG или WebP.", "en": "Please use a JPG, PNG or WebP image."},
    "api.photo_too_big": {"ru": "Картинка больше 10 МБ.", "en": "The image is larger than 10 MB."},

    # ------------------------------------------------------------ пост в канале (язык создателя)
    "post.conditions": {
        "ru": "📢 <b>Условие участия</b> — подписка на:\n{channels}",
        "en": "📢 <b>To join</b>, subscribe to:\n{channels}",
    },
    "post.winners": {"ru": "🏆 Победителей: <b>{winners}</b>", "en": "🏆 Winners: <b>{winners}</b>"},
    "post.prizes": {"ru": "🏆 <b>Призы</b>\n{prizes}", "en": "🏆 <b>Prizes</b>\n{prizes}"},
    "post.end": {"ru": "⏰ Итоги: <b>{end}</b>", "en": "⏰ Ends: <b>{end}</b>"},
    "post.claim": {"ru": "🎁 Забрать приз нужно за {time}, иначе он перейдёт следующему", "en": "🎁 The prize must be claimed within {time}, or it goes to the next one"},
    "post.word": {"ru": "🔑 <b>Кодовое слово:</b> {hint}", "en": "🔑 <b>Code word:</b> {hint}"},
    "post.word_hint": {"ru": "ищи его в публикациях канала", "en": "look for it in the channel's posts"},
    "claim.24": {"ru": "24 часа", "en": "24 hours"},
    "claim.48": {"ru": "48 часов", "en": "48 hours"},
    "claim.72": {"ru": "3 дня", "en": "3 days"},
    "claim.168": {"ru": "7 дней", "en": "7 days"},
    "post.finished": {"ru": "✅ <b>Розыгрыш завершён!</b>", "en": "✅ <b>The giveaway is over!</b>"},
    "post.finished_link": {
        "ru": '✅ <b>Розыгрыш завершён!</b> <a href="{link}">Смотреть итоги</a>',
        "en": '✅ <b>The giveaway is over!</b> <a href="{link}">See the results</a>',
    },
    "results.one": {
        "ru": "🏆 <b>Итоги розыгрыша</b>\n\nПобедитель:\n{winners}\n\nУчаствовало: <b>{participants}</b>. Поздравляем!",
        "en": "🏆 <b>Giveaway results</b>\n\nThe winner:\n{winners}\n\nParticipants: <b>{participants}</b>. Congratulations!",
    },
    "results.many": {
        "ru": "🏆 <b>Итоги розыгрыша</b>\n\nПобедители:\n{winners}\n\nУчаствовало: <b>{participants}</b>. Поздравляем!",
        "en": "🏆 <b>Giveaway results</b>\n\nThe winners:\n{winners}\n\nParticipants: <b>{participants}</b>. Congratulations!",
    },
    "card.results": {"ru": "Итоги розыгрыша", "en": "Giveaway results"},
    "card.one": {"ru": "Победитель", "en": "The winner"},
    "card.many": {"ru": "Победители", "en": "The winners"},
    "card.people": {"ru": "участвовало {n}", "en": "{n} took part"},
    "card.more": {"ru": "и ещё {n}", "en": "and {n} more"},
    "card.noname": {"ru": "участник …{tail}", "en": "participant …{tail}"},
    "results.nobody": {
        "ru": "🏁 <b>Розыгрыш завершён</b>\n\nПобедителей нет: условия не выполнил ни один участник.",
        "en": "🏁 <b>The giveaway is over</b>\n\nNo winners: no participant met the conditions.",
    },
    "results.claim": {
        "ru": "🎁 Забрать приз нужно до <b>{until}</b> кнопкой ниже, потом он перейдёт следующему.",
        "en": "🎁 Claim the prize with the button below by <b>{until}</b>, then it goes to the next one.",
    },
    "results.claim_some": {"ru": "🎁 Забрать приз можно кнопкой ниже.", "en": "🎁 Claim the prize with the button below."},
    "results.all_claimed": {"ru": "🎉 Все призы забрали.", "en": "🎉 All prizes are claimed."},
    "results.claim_new": {"ru": "🎁 Забрать приз нужно до <b>{until}</b>.", "en": "🎁 The prize must be claimed by <b>{until}</b>."},
    "results.reroll_many": {"ru": "🔄 <b>Замена победителей</b>\n\n{list}\n\nПоздравляем!", "en": "🔄 <b>Winners replaced</b>\n\n{list}\n\nCongratulations!"},
    "results.silent": {
        "ru": "⏰ <b>Приз переходит дальше</b>\n\nЕго не забрали вовремя, поэтому вместо {old} побеждает {new}. Поздравляем!",
        "en": "⏰ <b>The prize moves on</b>\n\nIt wasn't claimed in time, so {new} wins instead of {old}. Congratulations!",
    },
    "results.silent_many": {
        "ru": "⏰ <b>Призы переходят дальше</b>\n\nИх не забрали вовремя:\n{list}\n\nПоздравляем новых победителей!",
        "en": "⏰ <b>The prizes move on</b>\n\nThey weren't claimed in time:\n{list}\n\nCongratulations to the new winners!",
    },
    "results.reroll": {
        "ru": "🔄 <b>Замена победителя</b>\n\nВместо {old} приз получает {new}. Поздравляем!",
        "en": "🔄 <b>Winner replaced</b>\n\n{new} gets the prize instead of {old}. Congratulations!",
    },
    "letter.hello": {
        "ru": "Договорились! Как только подведу итоги, сразу напишу тебе сюда.",
        "en": "Deal! I'll message you here as soon as the results are in.",
    },
    "letter.won": {"ru": "Мяу-у-у! Ты победил! 🏆", "en": "Meow! You won! 🏆"},
    "letter.prize": {"ru": "Твой приз: <b>{prize}</b>", "en": "Your prize: <b>{prize}</b>"},
    "letter.claim": {
        "ru": "Забери его до <b>{until}</b>: жми кнопку ниже. Не успеешь — приз перейдёт следующему.",
        "en": "Claim it by <b>{until}</b> with the button below. If you don't, it goes to the next one.",
    },
    "letter.code": {"ru": "Он уже ждёт тебя в приложении, жми кнопку ниже.", "en": "It's already waiting for you in the app, tap the button below."},
    "letter.contact": {"ru": "Организатор свяжется с тобой, а можешь написать ему и сам.", "en": "The organizer will contact you, or you can write to them first."},
    "letter.link": {"ru": '<a href="{link}">Итоги розыгрыша</a>', "en": '<a href="{link}">Giveaway results</a>'},
    "letter.missed": {
        "ru": 'Приз ждал тебя, но время вышло, и он перешёл другому участнику. Очень жаль!\n\n<a href="{link}">Итоги розыгрыша</a>',
        "en": 'The prize was waiting for you, but time ran out and it went to another participant. So sorry!\n\n<a href="{link}">Giveaway results</a>',
    },
    "letter.lost": {
        "ru": 'Итоги готовы, и в этот раз не ты. Лапа на удачу в следующий раз!\n\n<a href="{link}">Посмотреть, кто победил</a>',
        "en": 'The results are in, and it\'s not you this time. High paw for next time!\n\n<a href="{link}">See who won</a>',
    },
    "letter.replaced": {
        "ru": 'Прости, организатор передал твой приз другому участнику. Если это ошибка, напиши ему.\n\n<a href="{link}">Итоги розыгрыша</a>',
        "en": 'Sorry, the organizer passed your prize to another participant. If that\'s a mistake, contact them.\n\n<a href="{link}">Giveaway results</a>',
    },
    "letter.no_access": {
        "ru": "Не могу тебе написать. Разреши мне сообщения или напиши боту /start.",
        "en": "I can't message you. Allow messages from me or send the bot /start.",
    },
    # ------------------------------------------------------------ «Забираю!» и вручение приза
    "claim.taken": {
        "ru": "🎁 {name} забирает приз{prize}. Напиши победителю, если он не написал первым.",
        "en": "🎁 {name} claims the prize{prize}. Write to the winner if they haven't written first.",
    },
    "claim.taken_code": {"ru": "🎁 {name} забирает приз{prize}. Промокод я уже показала, делать ничего не нужно.", "en": "🎁 {name} claims the prize{prize}. I've shown the promo code already, nothing to do."},
    "claim.all_taken": {"ru": "🎉 Все победители забрали призы.", "en": "🎉 Every winner has claimed the prize."},
    "claim.passed": {
        "ru": "⏰ <b>Приз не забрали вовремя</b>\n{old}\n\nПо той же очереди вытянула дальше:\n{new}\n\nНа «Забираю!» есть {time}.",
        "en": "⏰ <b>Not claimed in time</b>\n{old}\n\nI went on down the same queue:\n{new}\n\nThey have {time} to claim.",
    },
    "claim.left": {
        "ru": "🙀 <b>Приз так и не забрали</b>\n{names}\n\nДальше сама не передаю: победитель ещё может забрать приз без срока. Заменить его можно на странице розыгрыша.",
        "en": "🙀 <b>Still not claimed</b>\n{names}\n\nI won't pass it on by myself any more: the winner can still claim it with no deadline. You can replace them on the giveaway page.",
    },
    "delivery.ask": {
        "ru": "Недавно ты победил в розыгрыше «{title}». Приз уже у тебя?\n\nОтвет увидят будущие участники: так понятно, кому из организаторов можно верить.",
        "en": "You recently won the giveaway “{title}”. Do you have the prize yet?\n\nFuture participants will see the answer: it shows which organizers can be trusted.",
    },
    "delivery.yes": {"ru": "Мур! Рада за тебя. Записала, что приз вручён.", "en": "Purr! Happy for you. I've noted that the prize arrived."},
    "delivery.no": {"ru": "Поняла. Напомню организатору. Когда приз придёт, отметь это на странице розыгрыша.", "en": "Got it. I'll remind the organizer. When it arrives, mark it on the giveaway page."},
    "delivery.missing": {
        "ru": "📦 {name} пишет, что ещё не получил приз.\nРозыгрыш: {title}\n\nСвяжись с победителем: от этого зависит твоя репутация у будущих участников.",
        "en": "📦 {name} says the prize hasn't arrived yet.\nGiveaway: {title}\n\nContact the winner: your reputation with future participants depends on it.",
    },

    # ------------------------------------------------------------ афиша
    "afisha.open": {"ru": "Мяу! В афише собраны розыгрыши, которые идут прямо сейчас. Каждый я показала модератору.", "en": "Meow! The directory lists giveaways running right now. A moderator has checked every one."},
    "afisha.review_new": {
        "ru": '🎪 <b>Просится в афишу</b>\n\n<blockquote expandable>{text}</blockquote>\nКанал: <a href="{link}">{channel}</a>\nОрганизатор: {owner}\nРанее: розыгрышей {held}, призов подтверждено {got} из {prizes}',
        "en": '🎪 <b>Wants into the directory</b>\n\n<blockquote expandable>{text}</blockquote>\nChannel: <a href="{link}">{channel}</a>\nOrganizer: {owner}\nBefore: {held} giveaways, {got} of {prizes} prizes confirmed',
    },
    "afisha.review_edited": {
        "ru": '✏️ <b>Текст изменили после проверки</b>\n\n<blockquote expandable>{text}</blockquote>\nКанал: <a href="{link}">{channel}</a>\nОрганизатор: {owner}\nПока ты не решишь, в афише его нет.',
        "en": '✏️ <b>The text was edited after approval</b>\n\n<blockquote expandable>{text}</blockquote>\nChannel: <a href="{link}">{channel}</a>\nOrganizer: {owner}\nIt stays out of the directory until you decide.',
    },
    "afisha.review_reported": {
        "ru": '🚩 <b>Жалобы: {reports}</b>\n\n<blockquote expandable>{text}</blockquote>\nКанал: <a href="{link}">{channel}</a>\nОрганизатор: {owner}\nРанее: розыгрышей {held}, призов подтверждено {got} из {prizes}',
        "en": '🚩 <b>Reports: {reports}</b>\n\n<blockquote expandable>{text}</blockquote>\nChannel: <a href="{link}">{channel}</a>\nOrganizer: {owner}\nBefore: {held} giveaways, {got} of {prizes} prizes confirmed',
    },
    "afisha.approved": {"ru": "🎪 Твой розыгрыш в афише!\n\n{title}\n\nТеперь его увидят и те, кто ещё не знает о канале.", "en": "🎪 Your giveaway is in the directory!\n\n{title}\n\nNow people who don't know your channel yet will see it."},
    "afisha.rejected": {"ru": "Модератор не добавил розыгрыш в афишу:\n\n{title}\n\nВ канале он идёт как обычно.", "en": "The moderator didn't add this giveaway to the directory:\n\n{title}\n\nIt keeps running in the channel as usual."},
    "afisha.too_late": {"ru": "Решать уже нечего: розыгрыш закончился или его убрали.", "en": "Nothing to decide: the giveaway has ended or was withdrawn."},
    "afisha.done_yes": {"ru": "✅ Теперь в афише", "en": "✅ Now in the directory"},
    "afisha.done_no": {"ru": "❌ Отклонено", "en": "❌ Rejected"},
    "afisha.closed": {"ru": "В афишу берём только открытые каналы.", "en": "Only public channels can be listed."},
    "afisha.asked": {"ru": "Этот розыгрыш уже проверяли или он ещё на проверке.", "en": "This giveaway has been reviewed already or is still in review."},
    "report.thanks": {"ru": "Спасибо, передала модератору.", "en": "Thanks, I've told the moderator."},
    "report.twice": {"ru": "Твоя жалоба на этот розыгрыш уже у модератора.", "en": "The moderator already has your report on this giveaway."},

    "post.cancelled": {"ru": "❌ <b>Розыгрыш отменён организатором.</b>", "en": "❌ <b>The giveaway was cancelled by the organizer.</b>"},
    "post.signature": {"ru": "<i>Розыгрыш создан через @{bot}</i>", "en": "<i>Giveaway made with @{bot}</i>"},

    # ------------------------------------------------------------ участие (язык нажавшего)
    "join.finished": {"ru": "Опоздание! Этот розыгрыш уже завершён.", "en": "Too late! This giveaway is already over."},
    "join.closing": {"ru": "Двери закрыты: я уже тяну победителей.", "en": "Doors are closed: I'm already drawing the winners."},
    "join.already": {"ru": "Я тебя помню, ты уже участвуешь!", "en": "I remember you, you're already in!"},
    "join.subscribe": {
        "ru": (
            "Сначала подпишись на:\n"
            "{channels}\n\n"
            "Потом жми кнопку ещё раз."
        ),
        "en": (
            "First subscribe to:\n"
            "{channels}\n\n"
            "Then tap the button again."
        ),
    },
    "join.cannot_verify": {
        "ru": (
            "Не могу проверить подписку на:\n"
            "{channels}\n\n"
            "Загляни чуть позже."
        ),
        "en": (
            "I can't check your subscription to:\n"
            "{channels}\n\n"
            "Come back a bit later."
        ),
    },
    "join.open_app": {
        "ru": "Мяу! Ты по поводу розыгрыша? Открывай, я проверю условия и запишу тебя.",
        "en": "Meow! Here for the giveaway? Open up, I'll check the conditions and sign you up.",
    },
    "join.unavailable": {
        "ru": "Сейчас записать не могу. Загляни чуть позже.",
        "en": "I can't sign you up right now. Come back a bit later.",
    },
    "join.not_found": {"ru": "Не нашла такой розыгрыш.", "en": "I can't find that giveaway."},
    "join.blocked_twin": {
        "ru": "Похоже, с этого устройства уже участвует другой аккаунт. Правило одно: один человек — одно участие. Если это ошибка, напиши организатору.",
        "en": "Another account seems to be taking part from this device already. One person, one entry. If this is a mistake, contact the organizer.",
    },
    "join.blocked_owner": {"ru": "Организатор исключил тебя из этого розыгрыша.", "en": "The organizer removed you from this giveaway."},
    "join.wrong_word": {"ru": "Это не то слово. Поищи ещё, подсказка в посте.", "en": "That's not the word. Keep looking, the hint is in the post."},
    "join.claim_late": {"ru": "Время вышло, или приз уже перешёл другому. Обнови страницу.", "en": "Time is up, or the prize has gone to someone else. Refresh the page."},
    "join.wrong_cat": {"ru": "Это не та Клякса. Попробуй ещё раз.", "en": "That's not the right Klyaksa. Try again."},
    "join.too_many": {"ru": "Слишком много попыток. Вернись минут через десять.", "en": "Too many attempts. Come back in about ten minutes."},
    "join.ok": {"ru": "Записала! Держу лапки за тебя.", "en": "You're in! Paws crossed for you."},

    # ------------------------------------------------------------ итоги (уведомление создателю)
    "finish.no_winners": {"ru": "— никого: условия не выполнил ни один участник", "en": "— nobody: no participant met the conditions"},
    "finish.summary": {
        "ru": (
            "🏁 <b>Розыгрыш #{id}: итоги готовы</b>\n"
            "{time}\n\n"
            "Участников: <b>{participants}</b>\n"
            "Выбыли при проверке подписки: <b>{disqualified}</b>\n\n"
            "🏆 Вытянула:\n"
            "{winners}"
        ),
        "en": (
            "🏁 <b>Giveaway #{id}: results are in</b>\n"
            "{time}\n\n"
            "Participants: <b>{participants}</b>\n"
            "Dropped at the subscription check: <b>{disqualified}</b>\n\n"
            "🏆 I drew:\n"
            "{winners}"
        ),
    },
    "finish.claim": {"ru": "\n\nПризы нужно забрать за {time}. Кто не успеет, того я заменю сама.", "en": "\n\nPrizes must be claimed within {time}. I'll replace anyone who misses it."},
    "finish.post_not_updated": {
        "ru": (
            "\n\n"
            "⚠️ Пост в канале обновить не смогла: его удалили или мне не хватает прав."
        ),
        "en": (
            "\n\n"
            "⚠️ I couldn't update the channel post: it was deleted or I lack rights."
        ),
    },

    # ------------------------------------------------------------ управление
    "manage.status_scheduled": {"ru": "🕒 ждёт публикации", "en": "🕒 scheduled"},
    "manage.publish_at": {"ru": "Выйдет: <b>{at}</b>", "en": "Comes out: <b>{at}</b>"},
    "manage.ask_publish": {"ru": "Опубликовать прямо сейчас, не дожидаясь срока?", "en": "Publish right now, without waiting?"},
    "manage.ask_unschedule": {"ru": "Убрать из расписания? В канале он не появится, а золотой пост вернётся тебе.", "en": "Remove it from the schedule? It won't appear in the channel, and a golden post comes back to you."},
    "manage.status_active": {"ru": "🟢 активен", "en": "🟢 active"},
    "manage.status_finished": {"ru": "🏁 завершён", "en": "🏁 finished"},
    "manage.status_cancelled": {"ru": "❌ отменён", "en": "❌ cancelled"},
    "manage.list": {"ru": "🎁 <b>Твои розыгрыши</b> (последние 10)", "en": "🎁 <b>Your giveaways</b> (last 10)"},
    "manage.list_empty": {
        "ru": "Розыгрышей пока нет, скучаю. Начнём с /new?",
        "en": "No giveaways yet and I'm bored. Shall we start with /new?",
    },
    "manage.details": {
        "ru": (
            "🎁 <b>Розыгрыш #{id}</b>\nСтатус: {status}\nКанал: {channel}\n"
            "Участников: <b>{participants}</b>\nПобедителей: <b>{winners}</b>\nИтоги: <b>{end}</b>"
        ),
        "en": (
            "🎁 <b>Giveaway #{id}</b>\nStatus: {status}\nChannel: {channel}\n"
            "Participants: <b>{participants}</b>\nWinners: <b>{winners}</b>\nEnds: <b>{end}</b>"
        ),
    },
    "manage.open_post": {"ru": '<a href="{link}">Открыть пост</a>', "en": '<a href="{link}">Open the post</a>'},
    "manage.no_winners": {"ru": "— нет", "en": "— none"},
    "manage.winners": {"ru": "🏆 Победители:\n{winners}", "en": "🏆 Winners:\n{winners}"},
    "manage.not_found": {"ru": "Не нашла такой розыгрыш.", "en": "I can't find that giveaway."},
    "manage.ask": {"ru": "Розыгрыш #{id}\n\n{question}", "en": "Giveaway #{id}\n\n{question}"},
    "manage.ask_finish": {
        "ru": "Тянуть победителей прямо сейчас? Отменить это уже не получится.",
        "en": "Draw the winners right now? There's no undo.",
    },
    "manage.ask_cancel": {
        "ru": "Отменить совсем, без победителей? Вернуть уже не получится.",
        "en": "Cancel it for good, with no winners? There's no undo.",
    },
    "manage.finishing": {"ru": "Тяну победителей…", "en": "Drawing the winners…"},
    "manage.already_done": {"ru": "Этот розыгрыш уже завершён или отменён.", "en": "This giveaway is already finished or cancelled."},
    "manage.finish_later": {
        "ru": "Не получается закончить прямо сейчас: связь барахлит. Приём закрыт, итоги я подведу сама через пару минут.",
        "en": "I can't finish right now: the connection is unstable. Entries are closed, and I'll post the results myself in a couple of minutes.",
    },
    "manage.cancelled": {"ru": "Розыгрыш отменён", "en": "Giveaway cancelled"},
    "manage.not_active": {"ru": "Розыгрыш уже не активен", "en": "The giveaway is no longer active"},
    "manage.reroll_ask": {
        "ru": (
            "🔄 Кого заменить? Нового победителя вытяну случайно среди остальных и заново проверю подписку. Прежний из розыгрыша выбывает."
        ),
        "en": (
            "🔄 Who should be replaced? I'll draw a new winner at random from the others and check their subscription again. The old one is out."
        ),
    },
    "manage.err_not_finished": {"ru": "Розыгрыш не завершён", "en": "The giveaway hasn't finished"},
    "manage.err_not_a_winner": {"ru": "Этот пользователь не является победителем", "en": "This user is not a winner"},
    "manage.err_changed": {"ru": "Победители только что изменились. Обнови страницу и посмотри ещё раз.", "en": "The winners have just changed. Refresh the page and look again."},
    "manage.no_candidates": {
        "ru": "Заменить не на кого: подходящих участников не осталось.",
        "en": "There's nobody to swap in: no eligible participants left.",
    },
    "manage.rerolled_toast": {"ru": "Готово, вытянула другого!", "en": "Done, I drew someone else!"},
    "manage.rerolled": {
        "ru": "🔄 Новый победитель: {winner}. В канале об этом уже написала.",
        "en": "🔄 New winner: {winner}. I've already announced it in the channel.",
    },

    # ------------------------------------------------------------ рассылка
    "bc.prompt": {
        "ru": (
            "📨 <b>Рассылка</b>\n\n"
            "Что всем передать? Пришли текст или фото с подписью."
        ),
        "en": (
            "📨 <b>Broadcast</b>\n\n"
            "What should I tell everyone? Send text or a photo with a caption."
        ),
    },
    "bc.only_text_photo": {"ru": "Разношу только текст и фото с подписью.", "en": "I only deliver text and photos with a caption."},
    "bc.preview": {"ru": "Вот так это увидят:", "en": "This is how they'll see it:"},
    "bc.confirm": {"ru": "Разнести {count} пользователям?", "en": "Deliver it to {count} users?"},
    "bc.cancelled": {"ru": "Никуда не несу, отменила.", "en": "Not delivering anything, cancelled."},
    "bc.busy": {
        "ru": "Я ещё разношу прошлую рассылку. Дождись отчёта.",
        "en": "I'm still delivering the previous one. Wait for the report.",
    },
    "bc.started": {"ru": "🚀 Побежала! Вернусь с отчётом.", "en": "🚀 Off I go! I'll be back with a report."},
    "bc.report": {
        "ru": (
            "📊 <b>Рассылку разнесла</b>\n\n"
            "Получателей: {total}\n"
            "✅ Доставлено: {sent}\n"
            "❌ Не дошло: {errors} (заблокировали бота: {blocked}, прочее: {failed})"
        ),
        "en": (
            "📊 <b>Broadcast delivered</b>\n\n"
            "Recipients: {total}\n"
            "✅ Delivered: {sent}\n"
            "❌ Not delivered: {errors} (blocked the bot: {blocked}, other: {failed})"
        ),
    },
}
TEXTS.update(MORE)
