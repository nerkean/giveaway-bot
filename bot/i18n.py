"""Локализация: все тексты бота на русском и английском.

Язык пользователя определяется по language_code из Telegram (см. LanguageMiddleware):
русский — для ru/uk/be/kk, английский — для всех остальных. Пост в канале и итоги
розыгрыша пишутся на языке создателя (поле Giveaway.lang).
"""
from typing import Any

DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("ru", "en")
_RU_LIKE = {"ru", "uk", "be", "kk"}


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
    "cmd.cancel": {"ru": "Отменить действие", "en": "Cancel current action"},

    # ------------------------------------------------------------ кнопки
    "kb.create": {"ru": "➕ Создать розыгрыш", "en": "➕ Create a giveaway"},
    "kb.my_giveaways": {"ru": "🎁 Мои розыгрыши", "en": "🎁 My giveaways"},
    "kb.my_channels": {"ru": "📢 Мои каналы", "en": "📢 My channels"},
    "kb.broadcast": {"ru": "📨 Рассылка", "en": "📨 Broadcast"},
    "kb.to_menu": {"ru": "⬅️ В меню", "en": "⬅️ Menu"},
    "kb.add_channel": {"ru": "➕ Подключить канал", "en": "➕ Connect a channel"},
    "kb.open_app": {"ru": "🐾 Открыть приложение", "en": "🐾 Open the app"},
    "kb.add_channel_one_tap": {"ru": "⚡ Подключить в одно касание", "en": "⚡ Connect in one tap"},
    "kb.connect_channel": {"ru": "📢 Подключить канал", "en": "📢 Connect a channel"},
    "kb.cancel": {"ru": "✖️ Отмена", "en": "✖️ Cancel"},
    "kb.cancel_create": {"ru": "✖️ Отменить создание", "en": "✖️ Cancel"},
    "kb.open_builder": {"ru": "🎁 Открыть конструктор розыгрыша", "en": "🎁 Open giveaway builder"},
    "kb.open_builder_hint": {"ru": "Нажмите кнопку ниже ⬇️", "en": "Tap the button below ⬇️"},
    "kb.create_in_chat": {"ru": "💬 Создать пошагово в чате", "en": "💬 Create step by step in chat"},
    "kb.no_photo": {"ru": "➡️ Без фото", "en": "➡️ No photo"},
    "kb.done": {"ru": "➡️ Готово", "en": "➡️ Done"},
    "kb.plus_1h": {"ru": "+1 час", "en": "+1 hour"},
    "kb.plus_24h": {"ru": "+24 часа", "en": "+24 hours"},
    "kb.plus_3d": {"ru": "+3 дня", "en": "+3 days"},
    "kb.participate": {"ru": "Участвовать ({count})", "en": "Join ({count})"},
    "kb.join_app": {"ru": "🎁 Участвовать", "en": "🎁 Join"},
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
            "👋 <b>Бот для розыгрышей в Telegram-каналах</b>\n\n"
            "1. Подключите канал: добавьте бота в администраторы с правом публикации.\n"
            "2. Создайте розыгрыш: текст, каналы для подписки, число победителей и время итогов.\n"
            "3. Бот опубликует пост с кнопкой «Участвовать», проверит подписки и сам подведёт итоги.\n\n"
            "Команды: /new — новый розыгрыш, /my — мои розыгрыши, /channels — каналы, /cancel — отмена."
        ),
        "en": (
            "👋 <b>Giveaways for Telegram channels</b>\n\n"
            "1. Connect a channel: add the bot as an admin with permission to post.\n"
            "2. Create a giveaway: text, channels to subscribe to, number of winners and end time.\n"
            "3. The bot publishes a post with a “Join” button, checks subscriptions and picks the winners itself.\n\n"
            "Commands: /new — new giveaway, /my — my giveaways, /channels — channels, /cancel — cancel."
        ),
    },
    "start.cancelled": {"ru": "Действие отменено.", "en": "Cancelled."},
    "start.main_menu": {"ru": "Главное меню:", "en": "Main menu:"},
    "start.stale_button": {"ru": "Кнопка устарела или недоступна.", "en": "This button is outdated or unavailable."},

    # ------------------------------------------------------------ каналы
    "channels.list": {
        "ru": "📢 <b>Ваши каналы</b>\n\n{channels}\n\nНажмите на канал, чтобы отключить его.",
        "en": "📢 <b>Your channels</b>\n\n{channels}\n\nTap a channel to disconnect it.",
    },
    "channels.empty": {"ru": "У вас пока нет подключённых каналов.", "en": "You have no connected channels yet."},
    "channels.add_help": {
        "ru": (
            "📢 <b>Подключение канала</b>\n\n"
            "1. Добавьте бота в администраторы канала с правом <b>публикации сообщений</b>.\n"
            "2. Перешлите сюда любое сообщение из канала — или отправьте его @username, "
            "ссылку t.me/… или числовой ID (например, <code>-1001234567890</code>).\n\n"
            "Для групп: отправьте @username или ID группы (бот должен быть админом)."
        ),
        "en": (
            "📢 <b>Connect a channel</b>\n\n"
            "1. Add the bot to the channel admins with permission to <b>post messages</b>.\n"
            "2. Forward any message from the channel here — or send its @username, "
            "a t.me/… link or the numeric ID (e.g. <code>-1001234567890</code>).\n\n"
            "For groups: send the group's @username or ID (the bot must be an admin)."
        ),
    },
    "channels.deleted": {"ru": "Канал отключён", "en": "Channel disconnected"},
    "channels.not_found": {"ru": "Канал не найден", "en": "Channel not found"},
    "channels.err_unrecognized": {
        "ru": "Не понял, какой это канал. Перешлите сообщение из канала или пришлите @username / ID.",
        "en": "I couldn't tell which channel this is. Forward a message from the channel or send its @username / ID.",
    },
    "channels.err_not_found": {
        "ru": "Канал не найден или бот в нём не состоит. Сначала добавьте бота в администраторы.",
        "en": "Channel not found or the bot isn't in it. Add the bot as an admin first.",
    },
    "channels.err_wrong_type": {"ru": "Можно подключить только канал или группу.", "en": "Only channels and groups can be connected."},
    "channels.err_rights_unknown": {
        "ru": "Не удалось проверить права бота. Убедитесь, что бот добавлен в администраторы.",
        "en": "Couldn't check the bot's permissions. Make sure the bot is an admin.",
    },
    "channels.err_not_admin": {
        "ru": "Бот не является администратором. Выдайте ему права админа и попробуйте снова.",
        "en": "The bot is not an admin. Make it an admin and try again.",
    },
    "channels.err_no_post_right": {
        "ru": "У бота нет права «Публикация сообщений». Включите его в настройках администратора.",
        "en": "The bot can't post messages. Enable “Post messages” in its admin rights.",
    },
    "channels.err_user_not_admin": {
        "ru": "⚠️ Вы не администратор этого канала, подключить его нельзя.",
        "en": "⚠️ You are not an admin of this channel, so you can't connect it.",
    },
    "channels.connected": {"ru": "✅ Канал «{title}» подключён.", "en": "✅ Channel “{title}” connected."},
    "channels.updated": {"ru": "✅ Канал «{title}» обновлён.", "en": "✅ Channel “{title}” updated."},

    # ------------------------------------------------------------ создание розыгрыша
    "create.need_channel": {
        "ru": "Чтобы создать розыгрыш, сначала подключите хотя бы один канал.",
        "en": "Connect at least one channel before creating a giveaway.",
    },
    "create.open_builder": {
        "ru": "🎁 <b>Новый розыгрыш</b>\n\nНажмите кнопку «Открыть конструктор» внизу экрана — там удобная форма с предпросмотром поста.",
        "en": "🎁 <b>New giveaway</b>\n\nTap “Open giveaway builder” at the bottom of the screen — it's a handy form with a live post preview.",
    },
    "create.open_app": {
        "ru": "🎁 <b>Новый розыгрыш</b>\n\nОткройте конструктор — там форма с предпросмотром, загрузкой фото и публикацией в одно касание.",
        "en": "🎁 <b>New giveaway</b>\n\nOpen the builder — a form with live preview, photo upload and one-tap publishing.",
    },
    "create.or_in_chat": {"ru": "Или создайте розыгрыш по шагам прямо в чате:", "en": "Or create it step by step right here in the chat:"},
    "create.in_chat_ok": {"ru": "Хорошо, создаём в чате.", "en": "Okay, let's do it in the chat."},
    "create.step1": {
        "ru": "🎁 <b>Новый розыгрыш</b>\n\n<b>Шаг 1/6.</b> Выберите канал, где будет опубликован пост:",
        "en": "🎁 <b>New giveaway</b>\n\n<b>Step 1/6.</b> Choose the channel to publish the post in:",
    },
    "create.cancelled": {"ru": "Создание розыгрыша отменено.", "en": "Giveaway creation cancelled."},
    "create.builder_hidden": {"ru": "Кнопка конструктора скрыта.", "en": "Builder button hidden."},
    "create.preview_button": {
        "ru": "Это предпросмотр — кнопка заработает после публикации.",
        "en": "This is a preview — the button will work after publishing.",
    },
    "create.step2": {
        "ru": (
            "Канал: <b>{channel}</b>\n\n<b>Шаг 2/6.</b> Отправьте текст поста.\n"
            "Можно прислать фото с подписью. Форматирование (жирный, ссылки и т.д.) сохранится."
        ),
        "en": (
            "Channel: <b>{channel}</b>\n\n<b>Step 2/6.</b> Send the post text.\n"
            "You can send a photo with a caption. Formatting (bold, links, etc.) is kept."
        ),
    },
    "create.need_caption": {
        "ru": "Добавьте к фото подпись — это и будет текст поста.",
        "en": "Add a caption to the photo — it will be the post text.",
    },
    "create.need_text": {"ru": "Пришлите текст или фото с подписью.", "en": "Send text or a photo with a caption."},
    "create.too_long_text": {
        "ru": "Текст слишком длинный: максимум {limit} символов. Сократите и пришлите снова.",
        "en": "The text is too long: {limit} characters max. Shorten it and send again.",
    },
    "create.too_long_caption": {
        "ru": "Подпись к фото слишком длинная: максимум {limit} символов. Сократите и пришлите снова.",
        "en": "The photo caption is too long: {limit} characters max. Shorten it and send again.",
    },
    "create.limit_premium": {"ru": "без ограничений (Premium)", "en": "no limit (Premium)"},
    "create.limit_free": {"ru": "до {limit} в бесплатном режиме", "en": "up to {limit} on the free plan"},
    "create.step3": {
        "ru": "<b>Шаг 3/6.</b> Отметьте каналы, на которые нужно подписаться участникам ({hint}), и нажмите «Готово».",
        "en": "<b>Step 3/6.</b> Select the channels participants must subscribe to ({hint}) and tap “Done”.",
    },
    "create.limit_reached": {
        "ru": "В бесплатном режиме можно выбрать не более {limit} каналов. С Premium — без ограничений.",
        "en": "The free plan allows up to {limit} channels. Premium has no limit.",
    },
    "join.need_subs": {"ru": "Сначала подпишись на все каналы из условий.", "en": "Subscribe to all the required channels first."},
    "create.pick_one": {"ru": "Выберите хотя бы один канал.", "en": "Select at least one channel."},
    "create.step4": {
        "ru": "<b>Шаг 4/6.</b> Сколько будет победителей? Отправьте число от 1 до {max}.",
        "en": "<b>Step 4/6.</b> How many winners? Send a number from 1 to {max}.",
    },
    "create.winners_invalid": {"ru": "Нужно целое число от 1 до {max}.", "en": "Please send a whole number from 1 to {max}."},
    "create.step5": {
        "ru": (
            "<b>Шаг 5/6.</b> Когда подвести итоги?\n\n"
            "Отправьте дату и время <b>в UTC</b> в формате <code>ДД.ММ.ГГГГ ЧЧ:ММ</code> "
            "(например, <code>{example}</code>) или выберите вариант ниже.\n\nСейчас: {now}"
        ),
        "en": (
            "<b>Step 5/6.</b> When should the giveaway end?\n\n"
            "Send the date and time <b>in UTC</b> as <code>DD.MM.YYYY HH:MM</code> "
            "(e.g. <code>{example}</code>) or pick an option below.\n\nNow: {now}"
        ),
    },
    "create.date_invalid": {
        "ru": "Неверный формат. Пример: <code>31.12.2026 18:00</code> (UTC).",
        "en": "Wrong format. Example: <code>31.12.2026 18:00</code> (UTC).",
    },
    "create.date_past": {
        "ru": "Время окончания должно быть в будущем. Сейчас {now}.",
        "en": "The end time must be in the future. Now: {now}.",
    },
    "create.date_too_far": {"ru": "Розыгрыш не может длиться больше года.", "en": "A giveaway can't last longer than a year."},
    "create.channels_gone": {
        "ru": "Выбранные каналы больше не подключены. Начните заново.",
        "en": "The selected channels are no longer connected. Please start over.",
    },
    "create.post_too_long": {
        "ru": "Пост вместе с условиями не помещается в лимит Telegram. Пришлите более короткий текст.",
        "en": "The post with its conditions exceeds Telegram's limit. Send a shorter text.",
    },
    "create.step6": {
        "ru": (
            "<b>Шаг 6/6. Предпросмотр</b> ☝️\n\n"
            "Канал публикации: <b>{channel}</b>\nПодписка на: {required}\n"
            "Победителей: <b>{winners}</b>\nИтоги: <b>{end}</b>\n\nПубликуем?"
        ),
        "en": (
            "<b>Step 6/6. Preview</b> ☝️\n\n"
            "Publishing in: <b>{channel}</b>\nSubscription required: {required}\n"
            "Winners: <b>{winners}</b>\nEnds: <b>{end}</b>\n\nPublish it?"
        ),
    },
    "create.end_passed": {
        "ru": "Время окончания уже прошло. Создайте розыгрыш заново.",
        "en": "The end time has already passed. Please create the giveaway again.",
    },
    "create.publish_failed": {
        "ru": (
            "⚠️ Не удалось опубликовать пост. Проверьте, что бот — администратор канала "
            "с правом публикации.\n\nОшибка Telegram: <code>{error}</code>"
        ),
        "en": (
            "⚠️ Couldn't publish the post. Make sure the bot is a channel admin "
            "with permission to post.\n\nTelegram error: <code>{error}</code>"
        ),
    },
    "create.published_toast": {"ru": "Опубликовано!", "en": "Published!"},
    "create.published": {
        "ru": '✅ Розыгрыш #{id} опубликован!\n\n<a href="{link}">Открыть пост</a>\nИтоги: <b>{end}</b>',
        "en": '✅ Giveaway #{id} is live!\n\n<a href="{link}">Open the post</a>\nEnds: <b>{end}</b>',
    },

    # ------------------------------------------------------------ Mini App
    "wa.bad_data": {"ru": "Не удалось прочитать данные из конструктора.", "en": "Couldn't read the data from the builder."},
    "wa.outdated": {"ru": "Конструктор устарел — откройте его заново.", "en": "The builder is outdated — please open it again."},
    "wa.no_channel": {"ru": "Канал публикации не найден среди подключённых.", "en": "The publishing channel isn't among your connected channels."},
    "wa.channel_gone": {"ru": "Один из каналов для подписки больше не подключён.", "en": "One of the required channels is no longer connected."},
    "wa.limit": {
        "ru": "В бесплатном режиме — не более {limit} каналов для подписки.",
        "en": "The free plan allows up to {limit} required channels.",
    },
    "wa.empty_text": {"ru": "Текст поста пустой.", "en": "The post text is empty."},
    "wa.long_text": {"ru": "Текст длиннее {limit} символов.", "en": "The text is longer than {limit} characters."},
    "wa.bad_date": {"ru": "Неверная дата окончания.", "en": "Invalid end date."},
    "wa.error": {
        "ru": "⚠️ {error}\n\nОткройте конструктор ещё раз кнопкой внизу экрана.",
        "en": "⚠️ {error}\n\nOpen the builder again with the button at the bottom of the screen.",
    },
    "wa.received": {"ru": "✅ Данные из конструктора получены.", "en": "✅ Got your giveaway from the builder."},
    "wa.photo_step": {
        "ru": "🖼 <b>Фото к посту</b>\n\nПришлите картинку, если хотите пост с фото, или нажмите «Без фото».",
        "en": "🖼 <b>Post photo</b>\n\nSend a picture if you want the post to have one, or tap “No photo”.",
    },
    "wa.caption_too_long": {
        "ru": "У постов с фото подпись не длиннее {limit} символов, а ваш текст длиннее. Нажмите «Без фото» или сократите текст в конструкторе.",
        "en": "Posts with a photo allow up to {limit} characters, and your text is longer. Tap “No photo” or shorten the text in the builder.",
    },
    "wa.photo_or_skip": {"ru": "Пришлите фото или нажмите «Без фото».", "en": "Send a photo or tap “No photo”."},

    "api.bad_photo": {"ru": "Нужна картинка JPG, PNG или WebP.", "en": "Please use a JPG, PNG or WebP image."},
    "api.photo_too_big": {"ru": "Картинка больше 10 МБ.", "en": "The image is larger than 10 MB."},

    # ------------------------------------------------------------ пост в канале (язык создателя)
    "post.conditions": {
        "ru": "📢 <b>Условие участия</b> — подписка на:\n{channels}",
        "en": "📢 <b>To join</b>, subscribe to:\n{channels}",
    },
    "post.summary": {
        "ru": "🏆 Победителей: <b>{winners}</b>\n⏰ Итоги: <b>{end}</b>",
        "en": "🏆 Winners: <b>{winners}</b>\n⏰ Ends: <b>{end}</b>",
    },
    "post.finished_no_winners": {
        "ru": "✅ <b>Розыгрыш завершён!</b>\nПобедителей нет: никто из участников не выполнил условия.",
        "en": "✅ <b>The giveaway is over!</b>\nNo winners: no participant met the conditions.",
    },
    "post.finished_winners": {
        "ru": "✅ <b>Розыгрыш завершён!</b>\n🏆 <b>Победители:</b>\n",
        "en": "✅ <b>The giveaway is over!</b>\n🏆 <b>Winners:</b>\n",
    },
    "post.results_below": {
        "ru": "✅ <b>Розыгрыш завершён!</b> Победители — в сообщении ниже 👇",
        "en": "✅ <b>The giveaway is over!</b> Winners are in the message below 👇",
    },
    "post.cancelled": {"ru": "❌ <b>Розыгрыш отменён организатором.</b>", "en": "❌ <b>The giveaway was cancelled by the organizer.</b>"},
    "post.signature": {"ru": "<i>Розыгрыш создан через @{bot}</i>", "en": "<i>Giveaway made with @{bot}</i>"},

    # ------------------------------------------------------------ участие (язык нажавшего)
    "join.finished": {"ru": "Этот розыгрыш уже завершён.", "en": "This giveaway is already over."},
    "join.closing": {"ru": "Приём участников закрыт — подводим итоги.", "en": "Entries are closed — picking the winners."},
    "join.already": {"ru": "Вы уже участвуете!", "en": "You're already in!"},
    "join.subscribe": {
        "ru": "Чтобы участвовать, подпишитесь на:\n{channels}\n\nЗатем нажмите кнопку ещё раз.",
        "en": "To join, subscribe to:\n{channels}\n\nThen tap the button again.",
    },
    "join.cannot_verify": {
        "ru": "Не удалось проверить подписку на:\n{channels}\n\nПопробуйте позже.",
        "en": "Couldn't check your subscription to:\n{channels}\n\nPlease try again later.",
    },
    "join.open_app": {
        "ru": "🐾 Клякса ждёт! Открой приложение, чтобы участвовать в розыгрыше.",
        "en": "🐾 Klyaksa is waiting! Open the app to join the giveaway.",
    },
    "join.unavailable": {"ru": "Участие сейчас недоступно. Попробуйте позже.", "en": "Joining is unavailable right now. Please try again later."},
    "join.not_found": {"ru": "Розыгрыш не найден.", "en": "Giveaway not found."},
    "join.blocked_twin": {
        "ru": "Похоже, с этого устройства уже участвует другой аккаунт. Правило одно: один человек — одно участие. Если это ошибка, напиши организатору.",
        "en": "Another account seems to be taking part from this device already. One person, one entry. If this is a mistake, contact the organizer.",
    },
    "join.blocked_owner": {"ru": "Организатор исключил тебя из этого розыгрыша.", "en": "The organizer removed you from this giveaway."},
    "join.wrong_cat": {"ru": "Это не та Клякса. Попробуй ещё раз.", "en": "That's not the right Klyaksa. Try again."},
    "join.too_many": {"ru": "Слишком много попыток. Вернись минут через десять.", "en": "Too many attempts. Come back in about ten minutes."},
    "join.ok": {"ru": "✅ Вы участвуете в розыгрыше! Удачи!", "en": "✅ You're in! Good luck!"},

    # ------------------------------------------------------------ итоги (уведомление создателю)
    "finish.no_winners": {"ru": "— нет (никто не выполнил условия)", "en": "— none (nobody met the conditions)"},
    "finish.summary": {
        "ru": (
            "🏁 <b>Розыгрыш #{id} завершён</b> — {time}\n\n"
            "Участников: <b>{participants}</b>\nОтсеяно при проверке подписки: <b>{disqualified}</b>\n\n"
            "🏆 Победители:\n{winners}"
        ),
        "en": (
            "🏁 <b>Giveaway #{id} has ended</b> — {time}\n\n"
            "Participants: <b>{participants}</b>\nRemoved by subscription check: <b>{disqualified}</b>\n\n"
            "🏆 Winners:\n{winners}"
        ),
    },
    "finish.post_not_updated": {
        "ru": "\n\n⚠️ Не удалось обновить пост в канале (удалён или у бота нет прав).",
        "en": "\n\n⚠️ Couldn't update the channel post (it was deleted or the bot lacks rights).",
    },

    # ------------------------------------------------------------ управление
    "manage.status_active": {"ru": "🟢 активен", "en": "🟢 active"},
    "manage.status_finished": {"ru": "🏁 завершён", "en": "🏁 finished"},
    "manage.status_cancelled": {"ru": "❌ отменён", "en": "❌ cancelled"},
    "manage.list": {"ru": "🎁 <b>Ваши розыгрыши</b> (последние 10):", "en": "🎁 <b>Your giveaways</b> (last 10):"},
    "manage.list_empty": {"ru": "У вас пока нет розыгрышей. Создайте первый: /new", "en": "You have no giveaways yet. Create your first one: /new"},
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
    "manage.not_found": {"ru": "Розыгрыш не найден.", "en": "Giveaway not found."},
    "manage.ask": {"ru": "Розыгрыш #{id}\n\n{question}", "en": "Giveaway #{id}\n\n{question}"},
    "manage.ask_finish": {"ru": "Завершить розыгрыш сейчас и выбрать победителей?", "en": "End the giveaway now and pick the winners?"},
    "manage.ask_cancel": {"ru": "Отменить розыгрыш без выбора победителей?", "en": "Cancel the giveaway without picking winners?"},
    "manage.finishing": {"ru": "Подводим итоги…", "en": "Picking the winners…"},
    "manage.already_done": {"ru": "Розыгрыш уже завершён или отменён.", "en": "The giveaway is already finished or cancelled."},
    "manage.cancelled": {"ru": "Розыгрыш отменён", "en": "Giveaway cancelled"},
    "manage.not_active": {"ru": "Розыгрыш уже не активен", "en": "The giveaway is no longer active"},
    "manage.reroll_ask": {
        "ru": (
            "🔄 Кого заменить? Новый победитель будет выбран случайно среди остальных "
            "участников (с повторной проверкой подписки). Заменённый победитель выбывает из розыгрыша."
        ),
        "en": (
            "🔄 Who should be replaced? A new winner will be picked at random from the other "
            "participants (with a fresh subscription check). The replaced winner is removed from the giveaway."
        ),
    },
    "manage.err_not_finished": {"ru": "Розыгрыш не завершён", "en": "The giveaway hasn't finished"},
    "manage.err_not_a_winner": {"ru": "Этот пользователь не является победителем", "en": "This user is not a winner"},
    "manage.no_candidates": {"ru": "Нет подходящих участников для замены.", "en": "No eligible participants to pick from."},
    "manage.rerolled_toast": {"ru": "Победитель переигран!", "en": "Winner rerolled!"},
    "manage.rerolled": {"ru": "🔄 Новый победитель: {winner}. Пост обновлён.", "en": "🔄 New winner: {winner}. The post is updated."},

    # ------------------------------------------------------------ рассылка
    "bc.prompt": {
        "ru": "📨 <b>Рассылка</b>\n\nПришлите сообщение для рассылки: текст или фото с подписью.",
        "en": "📨 <b>Broadcast</b>\n\nSend the message to broadcast: text or a photo with a caption.",
    },
    "bc.only_text_photo": {"ru": "Поддерживается только текст или фото с подписью.", "en": "Only text or a photo with a caption is supported."},
    "bc.preview": {"ru": "Так сообщение увидят пользователи:", "en": "This is how users will see it:"},
    "bc.confirm": {"ru": "Отправить рассылку {count} пользователям?", "en": "Send the broadcast to {count} users?"},
    "bc.cancelled": {"ru": "Рассылка отменена.", "en": "Broadcast cancelled."},
    "bc.busy": {"ru": "Другая рассылка ещё идёт, дождитесь отчёта.", "en": "Another broadcast is still running — wait for its report."},
    "bc.started": {"ru": "🚀 Рассылка запущена. Пришлю отчёт, когда закончу.", "en": "🚀 Broadcast started. I'll send a report when it's done."},
    "bc.report": {
        "ru": (
            "📊 <b>Рассылка завершена</b>\n\nВсего получателей: {total}\n✅ Отправлено: {sent}\n"
            "❌ Ошибок: {errors} (заблокировали бота: {blocked}, прочие: {failed})"
        ),
        "en": (
            "📊 <b>Broadcast finished</b>\n\nRecipients: {total}\n✅ Sent: {sent}\n"
            "❌ Errors: {errors} (blocked the bot: {blocked}, other: {failed})"
        ),
    },
}
