"""Тексты новых возможностей: игры, эфир, партнёры, подарки, оформление. Вливаются в общий словарь bot/i18n.py."""

MORE: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ «Что-то не так?»
    "care.new": {
        "ru": "💬 <b>Что-то не так?</b>\n\n{text}\n\n{who} · <code>{id}</code>\nЭкран: {page}\nТелефон: {device}{error}\n\n<i>Ответь на это сообщение, и я передам.</i>",
        "en": "💬 <b>Something's wrong?</b>\n\n{text}\n\n{who} · <code>{id}</code>\nScreen: {page}\nPhone: {device}{error}\n\n<i>Reply to this message and I'll pass it on.</i>"},
    "care.error": {"ru": "\nПеред этим: <code>{text}</code>", "en": "\nJust before: <code>{text}</code>"},
    "care.reply": {"ru": "Ответить", "en": "Reply"},
    "care.write": {
        "ru": "Напиши ответ следующим сообщением: можно текст, фото или видео. Передумать — /cancel.",
        "en": "Write the answer in your next message: text, a photo or a video. Changed your mind? /cancel."},
    "care.answer": {"ru": "💌 <b>Ответ на твоё сообщение</b>", "en": "💌 <b>An answer to your message</b>"},
    "care.more": {"ru": "Написать ещё", "en": "Write again"},
    "care.passed": {"ru": "Передала. Мур!", "en": "Passed it on. Purr!"},
    "care.not_passed": {
        "ru": "Не получилось: этот человек не начинал чат со мной или заблокировал меня. Попробуй написать напрямую: {who}.",
        "en": "It didn't work: this person never started a chat with me or has blocked me. Try writing directly: {who}."},
    "care.empty": {"ru": "Напиши хотя бы пару слов, что случилось.", "en": "Write at least a couple of words about what happened."},
    "care.enough": {"ru": "Сообщений уже много. Дай мне немного времени, чтобы передать их.", "en": "That's a lot of messages. Give me a little time to pass them on."},
    "care.failed": {"ru": "Не получилось передать. Попробуй ещё раз чуть позже.", "en": "I couldn't pass it on. Please try again a bit later."},

    "menu.app": {"ru": "Розыгрыши", "en": "Giveaways"},  # кнопка у поля ввода
    # ------------------------------------------------------------ викторина, число, конкурс
    "play.bad_question": {
        "ru": "Проверь вопрос: он и все варианты должны быть заполнены, а верный ответ отмечен.",
        "en": "Check the question: fill in every option and mark the right one."},
    "play.same_options": {"ru": "Варианты ответа не должны повторяться.", "en": "The answers must differ from each other."},
    "play.bad_number": {
        "ru": "Проверь числа: ответ должен быть внутри диапазона, а в диапазоне — хотя бы три числа.",
        "en": "Check the numbers: the answer must be inside the range, and the range needs at least three numbers."},
    "play.contest_golden": {"ru": "Конкурс с голосованием входит в «Золотые чернила».", "en": "Contests with voting come with Golden Ink."},
    "play.quiz_golden": {
        "ru": "Один вопрос бесплатно, до трёх — в «Золотых чернилах».", "en": "One question is free, up to three come with Golden Ink."},
    "play.number_once": {
        "ru": "«Угадай число» нельзя повторять по расписанию: ответ после первого раза все уже знают.",
        "en": "A guessing game can't repeat on schedule: everyone knows the answer after the first time."},
    "play.guess_range": {"ru": "Впиши целое число из диапазона.", "en": "Enter a whole number within the range."},
    "play.work_length": {"ru": "Напиши от 2 до 280 символов.", "en": "Write 2 to 280 characters."},
    "play.work_links": {"ru": "Без ссылок и @имён: это конкурс, а не реклама.", "en": "No links or @names: it's a contest, not an ad."},
    "play.work_locked": {
        "ru": "За эту работу уже голосуют, поэтому менять её нельзя.", "en": "People are already voting for this entry, so it can't be changed."},
    "play.quiz_first": {"ru": "Сначала ответь на вопросы.", "en": "Answer the questions first."},
    "play.quiz_out": {
        "ru": "Попытки закончились, поэтому участвовать не получится. Бывает! В другой раз повезёт.",
        "en": "You're out of attempts, so you can't join this one. It happens! Better luck next time."},
    "play.vote_self": {"ru": "За себя голосовать нельзя, даже если работа лучшая.", "en": "You can't vote for yourself, even if yours is the best."},
    "play.vote_spent": {"ru": "Все голоса потрачены. Забери один, чтобы отдать другому.", "en": "You're out of votes. Take one back to give it to someone else."},
    "play.vote_twin": {"ru": "С этого устройства уже голосовали с другого аккаунта.", "en": "Someone has already voted from this device with another account."},
    "play.no_work": {"ru": "Этой работы больше нет.", "en": "This entry is gone."},
    "play.flagged": {"ru": "Спасибо! Передала организатору.", "en": "Thanks! I've told the organizer."},
    "play.answered": {"ru": "ответ {guess}", "en": "answered {guess}"},
    "play.voted": {"ru": "«{work}», голосов: {votes}", "en": "“{work}”, votes: {votes}"},
    "post.quiz": {"ru": "❓ <b>Вопрос на входе:</b> {question}", "en": "❓ <b>Question to join:</b> {question}"},
    "post.quiz_many": {"ru": "❓ <b>На входе викторина:</b> вопросов — {count}", "en": "❓ <b>Quiz to join:</b> {count} questions"},
    "post.number": {
        "ru": "🔢 <b>Угадай число от {low} до {high}</b>\n{question}\nПобедит самый близкий ответ.",
        "en": "🔢 <b>Guess the number from {low} to {high}</b>\n{question}\nThe closest answer wins."},
    "post.contest": {
        "ru": "✍️ <b>Конкурс:</b> {question}\nПобедителей выберут голосованием.",
        "en": "✍️ <b>Contest:</b> {question}\nThe winners are chosen by vote."},
    # ------------------------------------------------------------ мгновенные призы
    "post.instant": {
        "ru": "⚡️ <b>Мгновенные призы:</b> {count}. Вступи, сотри чернила и сразу узнай, выиграл ли.",
        "en": "⚡️ <b>Instant prizes:</b> {count}. Join, rub off the ink and find out at once."},
    "instant.bad": {
        "ru": "Проверь мгновенные призы: до 300 кодов, каждый до 300 символов.", "en": "Check the instant prizes: up to 300 codes, 300 characters each."},
    "instant.join_first": {"ru": "Сначала вступи в розыгрыш.", "en": "Join the giveaway first."},
    "instant.letter": {
        "ru": "Мур-р! Под чернилами был <b>мгновенный приз</b>, и он твой ⚡️\n\nКод ждёт в приложении.",
        "en": "Purr! There was an <b>instant prize</b> under the ink, and it's yours ⚡️\n\nThe code is waiting in the app."},
    # ------------------------------------------------------------ прямой эфир
    "kb.live": {"ru": "🔴 Смотреть эфир", "en": "🔴 Watch live"},
    "post.live": {"ru": "🔴 Итоги в прямом эфире", "en": "🔴 Results go live"},
    "live.soon": {
        "ru": "🔴 <b>Скоро прямой эфир!</b>\n\nПобедителей выберем через {left}, и все увидят это одновременно. Вступить ещё можно.",
        "en": "🔴 <b>Going live soon!</b>\n\nThe winners will be picked in {left}, and everyone will see it at the same time. You can still join."},
    "live.open": {"ru": "Места в первом ряду ещё есть! Эфир открывается кнопкой ниже.", "en": "There are front-row seats left! The show opens with the button below."},
    # ------------------------------------------------------------ совместные розыгрыши
    "kb.team": {"ru": "Открыть статистику", "en": "Open statistics"},
    "manage.status_gathering": {"ru": "🤝 собирает партнёров", "en": "🤝 gathering partners"},
    "team.open": {
        "ru": "Тебя зовут в совместный розыгрыш! Условия и канал — в приложении.",
        "en": "You're invited to a joint giveaway! The terms and the channel are in the app."},
    "team.gone": {"ru": "Это приглашение больше не действует.", "en": "This invitation is no longer valid."},
    "team.closed": {"ru": "Состав уже не изменить: розыгрыш вышел или отменён.", "en": "The line-up is final: the giveaway is out or cancelled."},
    "team.already": {"ru": "Этот канал уже участвует.", "en": "This channel is already in."},
    "team.one_channel": {"ru": "От одного человека — один канал.", "en": "One channel per person."},
    "team.full": {
        "ru": "Мест больше нет. Организатор может открыть ещё с «Золотыми чернилами».",
        "en": "No places left. The organizer can open more with Golden Ink."},
    "team.no_room": {
        "ru": "Бесплатно в розыгрыше до двух каналов вместе с партнёрами. Убери лишний канал или выбери «Золотые чернила».",
        "en": "Free giveaways have up to two channels, partners included. Remove one or choose Golden Ink."},
    "team.no_plan": {
        "ru": "Совместный розыгрыш выходит по твоей кнопке, поэтому расписание для него не нужно.",
        "en": "A joint giveaway goes out when you tap the button, so it doesn't need a schedule."},
    "team.yourself": {"ru": "Это твой собственный розыгрыш. Отправь ссылку партнёру.", "en": "This is your own giveaway. Send the link to a partner."},
    "team.end_past": {"ru": "До итогов меньше пяти минут, или их время уже прошло. Нажми «Изменить», выбери время попозже и выпускай.", "en": "The results are less than five minutes away or already past. Tap “Edit”, pick a later time, then publish."},
    "team.joined": {"ru": "🤝 <b>{channel}</b> с нами! Каналов-партнёров теперь: {count}.", "en": "🤝 <b>{channel}</b> is in! Partner channels now: {count}."},
    "team.left": {"ru": "<b>{channel}</b> больше не участвует в совместном розыгрыше.", "en": "<b>{channel}</b> has left the joint giveaway."},
    "team.started": {
        "ru": "🚀 <b>Совместный розыгрыш начался!</b>\n\n{title}\n\nКанал <b>{channel}</b> в условиях, итоги {end}. Сколько людей пришло к тебе, видно в приложении.",
        "en": "🚀 <b>The joint giveaway has started!</b>\n\n{title}\n\n<b>{channel}</b> is in the conditions, results {end}. The app shows how many people came to you."},
    "team.not_posted": {
        "ru": "Совместный розыгрыш начался, но в <b>{channel}</b> я не смогла опубликовать пост. Проверь мои права в канале и перешли пост сам.\n\n{title}",
        "en": "The joint giveaway has started, but I couldn't post in <b>{channel}</b>. Check my rights in the channel and forward the post yourself.\n\n{title}"},
    "team.some_failed": {"ru": "Розыгрыш вышел, но не во всех каналах. Не получилось: {list}.", "en": "The giveaway is out, but not in every channel. Failed: {list}."},
    "team.expired": {
        "ru": "Партнёры так и не собрались за месяц, и я закрыла сбор: «{title}». Золотой пост, если он был, вернулся к тебе.",
        "en": "The partners didn't gather within a month, so I closed it: “{title}”. The golden post, if there was one, is back with you."},
    # ------------------------------------------------------------ подарки Telegram
    "gift.name": {"ru": "Подарок Telegram {emoji} за {stars} ⭐", "en": "Telegram gift {emoji} worth {stars} ⭐"},
    "gift.premium_3": {"ru": "Telegram Premium на 3 месяца", "en": "Telegram Premium for 3 months"},
    "gift.premium_6": {"ru": "Telegram Premium на 6 месяцев", "en": "Telegram Premium for 6 months"},
    "gift.premium_12": {"ru": "Telegram Premium на год", "en": "Telegram Premium for a year"},
    "gift.text": {"ru": "Твой приз от Кляксы. Мур!", "en": "Your prize from Klyaksa. Purr!"},
    "gift.text_back": {"ru": "Этот подарок никто не забрал, поэтому он твой.", "en": "Nobody claimed this gift, so it's yours."},
    "gift.off": {"ru": "Подарки Telegram сейчас выключены.", "en": "Telegram gifts are switched off right now."},
    "gift.unavailable": {"ru": "Telegram не показал список подарков. Попробуй через пару минут.", "en": "Telegram didn't show the list of gifts. Try again in a couple of minutes."},
    "gift.gone": {"ru": "Одного из подарков больше нет в Telegram. Выбери другой.", "en": "One of the gifts is gone from Telegram. Pick another one."},
    "gift.too_much": {"ru": "Все подарки вместе — не дороже {limit} ⭐ за один розыгрыш.", "en": "All the gifts together can't cost more than {limit} ⭐ per giveaway."},
    "gift.no_repeat": {
        "ru": "Розыгрыш с подарками Telegram нельзя повторять по расписанию: каждый раз их нужно оплатить.",
        "en": "A giveaway with Telegram gifts can't repeat on schedule: they have to be paid for each time."},
    "gift.not_paid": {"ru": "Подарки ещё не оплачены или их цена изменилась. Проверь призы.", "en": "The gifts aren't paid for yet, or their price has changed. Check the prizes."},
    "gift.kept": {
        "ru": "\n\nОплата за подарки осталась у тебя: её можно использовать снова или вернуть в «Золотых чернилах».",
        "en": "\n\nYour payment for the gifts is safe: use it again or get it back in Golden Ink."},
    "gift.refunded": {
        "ru": "Победителей в розыгрыше «{title}» нет, поэтому все звёзды за подарки вернулись к тебе.",
        "en": "The giveaway “{title}” has no winners, so all the stars for the gifts are back with you."},
    "gift.returned": {
        "ru": "В розыгрыше «{title}» остались подарки без хозяина: {count}. Отправила их тебе, они в твоём профиле Telegram.",
        "en": "The giveaway “{title}” had gifts without an owner: {count}. I've sent them to you, they're in your Telegram profile."},
    "manage.err_gift_sent": {"ru": "Этот победитель уже получил подарок, заменить его нельзя.", "en": "This winner already has the gift, so they can't be replaced."},
    "pay.gifts_title": {"ru": "Подарки победителям", "en": "Gifts for the winners"},
    "pay.gifts_text": {
        "ru": "Подарки — {gifts} ⭐, сервис — {fee} ⭐. Никто не победит или отменишь розыгрыш — всё вернётся.",
        "en": "Gifts {gifts} ⭐, service {fee} ⭐. No winners or you cancel: everything comes back."},
    "pay.gifts_post": {"ru": " Золотой пост — {post} ⭐.", "en": " Golden post {post} ⭐."},
    "pay.thanks_gifts": {
        "ru": "Подарки оплачены 🎁 Осталось опубликовать розыгрыш. Передумаешь — звёзды можно вернуть в «Золотых чернилах».",
        "en": "The gifts are paid for 🎁 Now publish the giveaway. Changed your mind? Get the stars back in Golden Ink."},
    "pay.admin_free": {"ru": "Это подарочный золотой пост: звёзд за него не платили.", "en": "This golden post was a present: no stars were paid for it."},
    "pay.admin_gifts": {
        "ru": "Часть подарков из этого счёта уже у победителей, поэтому вернуть его нельзя.",
        "en": "Some gifts from this payment are already with the winners, so it can't be refunded."},
    # ------------------------------------------------------------ свои чернила
    "pay.brand_title": {"ru": "Свои чернила на месяц", "en": "Your own ink for a month"},
    "pay.brand_text": {
        "ru": "Цвет и логотип канала на страницах розыгрышей, в эфире и на картинке с итогами. Весь золотой месяц внутри.",
        "en": "Your channel's colour and logo on giveaway pages, live shows and the results picture. The golden month is included."},
    "pay.thanks_brand": {
        "ru": "Мур-р! «Свои чернила» твои до {until} 🎨 Цвет и логотип выбираются в приложении. Золотой месяц уже внутри: если он продлевался сам, я это отключила.",
        "en": "Purr! Your own ink is yours until {until} 🎨 Pick the colour and the logo in the app. The golden month is included: if it was renewing, I've turned that off."},
    "brand.big_logo": {"ru": "Картинка слишком большая. Подойдёт до 5 МБ.", "en": "The picture is too big. Up to 5 MB will do."},
    "brand.bad_logo": {"ru": "Не смогла открыть картинку. Нужен JPG, PNG или WebP.", "en": "I couldn't open the picture. JPG, PNG or WebP will do."},
    "brand.no_avatar": {"ru": "У канала нет аватарки, или я её не вижу. Загрузи логотип сам.", "en": "The channel has no photo, or I can't see it. Upload a logo yourself."},
    # ------------------------------------------------------------ приглашения и письма
    "invite.welcome": {
        "ru": "Привет! Тебя позвал другой организатор 🐾\n\nПодключи канал и проведи первый розыгрыш: когда наберётся {need} участников, после итогов вы оба получите по золотому посту.",
        "en": "Hi! Another organizer has invited you 🐾\n\nConnect a channel and run your first giveaway: once {need} people take part, you'll both get a golden post after the results."},
    "invite.host": {
        "ru": "Мур-р! Организатор, которого ты позвал, провёл первый розыгрыш. Держи <b>золотой пост</b> ✨",
        "en": "Purr! The organizer you invited has run their first giveaway. Here's a <b>golden post</b> ✨"},
    "invite.guest": {
        "ru": "Первый розыгрыш позади, и тебя за него ждёт подарок: <b>золотой пост</b> ✨ Попробуй в нём кодовое слово или мгновенные призы.",
        "en": "Your first giveaway is done, and there's a present for it: a <b>golden post</b> ✨ Try a code word or instant prizes in it."},
    "kb.digest_open": {"ru": "Открыть афишу", "en": "Open the directory"},
    "kb.digest_off": {"ru": "Больше не присылать", "en": "Stop sending these"},
    "digest.hello": {
        "ru": "Договорились! По пятницам буду приносить новые розыгрыши из афиши. Отказаться можно в любом письме.",
        "en": "Deal! I'll bring you new giveaways from the directory on Fridays. You can opt out in any of the letters."},
    "digest.off": {"ru": "Больше не присылаю. Афиша всегда открыта в приложении.", "en": "No more letters. The directory is always open in the app."},
    "digest.line": {"ru": "<b>{title}</b>\n{channel}, итоги {end}", "en": "<b>{title}</b>\n{channel}, results {end}"},
    "digest.text": {"ru": "Пятничная добыча! Вот что разыгрывают прямо сейчас:\n\n{list}", "en": "Friday's catch! Here's what's up for grabs right now:\n\n{list}"},
    "results.answer": {"ru": "🔢 Правильный ответ: <b>{answer}</b>", "en": "🔢 The right answer: <b>{answer}</b>"},
}
