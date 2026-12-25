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
    # ------------------------------------------------------------ тарифы на год
    "pay.year_title": {"ru": "Золотые чернила на год", "en": "Golden Ink for a year"},
    "pay.year_text": {
        "ru": "Все твои розыгрыши золотые 365 дней: конкурсы, мгновенные призы, расписание, повторы, советник и анализ. Сам год не продлевается.",
        "en": "All your giveaways are golden for 365 days: contests, instant prizes, schedule, repeats, the advisor and the analysis. It doesn't renew by itself."},
    "pay.inkyear_title": {"ru": "Свои чернила на год", "en": "Your own ink for a year"},
    "pay.inkyear_text": {
        "ru": "365 дней в цвете твоего канала и с его логотипом. Всё золотое внутри. Сам год не продлевается.",
        "en": "365 days in your channel's colour, with its logo. Everything golden is included. It doesn't renew by itself."},
    "pay.thanks_year": {
        "ru": "Мур-р-р! Золотой год начался ✨ Всё золотое твоё до {until}. Сам он не продлится, поэтому напомню за две недели до конца.",
        "en": "Purr-r-r! Your golden year has begun ✨ Everything golden is yours until {until}. It doesn't renew by itself, so I'll remind you two weeks before the end."},
    "pay.thanks_inkyear": {
        "ru": "Мур-р-р! «Свои чернила» твои до {until} 🎨 Цвет и логотип выбираются в приложении. Сам год не продлится, напомню за две недели до конца.",
        "en": "Purr-r-r! Your own ink is yours until {until} 🎨 Pick the colour and the logo in the app. The year doesn't renew by itself, I'll remind you two weeks before the end."},
    "pay.stop_by_hand": {
        "ru": "\n\n⚠️ Продлевается ещё и месяц, а отключить его у меня не вышло. Отключи его в Telegram: Настройки → Мои звёзды. Иначе звёзды спишутся ещё раз.",
        "en": "\n\n⚠️ Your monthly plan still renews and I couldn't turn that off. Do it in Telegram: Settings → My Stars. Otherwise you'll be charged again."},
    "pay.ending_year": {
        "ru": "Золотой год заканчивается {until}. Сам он не продлится: если хочешь, чтобы повторы, советник и анализ остались, загляни в «Золотые чернила».",
        "en": "Your golden year ends on {until}. It won't renew by itself: if you'd like to keep repeats, the advisor and the analysis, look into Golden Ink."},
    "pay.ending_inkyear": {
        "ru": "Год «Своих чернил» заканчивается {until}. Сам он не продлится: если хочешь, чтобы новые розыгрыши выходили в цвете канала, загляни в «Золотые чернила».",
        "en": "Your year of own ink ends on {until}. It won't renew by itself: if you'd like new giveaways to keep your channel's colour, look into Golden Ink."},
    "pay.year_off": {"ru": "Оплата на год пока закрыта.", "en": "Yearly plans aren't available yet."},
    "pay.already_year": {
        "ru": "У тебя уже оплачено надолго вперёд. Следующий год можно взять за полтора месяца до конца.",
        "en": "You're already paid up for a long time. You can take the next year a month and a half before the end."},
    # ------------------------------------------------------------ копия базы
    "backup.counts": {
        "ru": "Люди: {users}, каналы: {channels}, розыгрыши: {giveaways}, участия: {participants}",
        "en": "People: {users}, channels: {channels}, giveaways: {giveaways}, entries: {participants}"},
    "backup.caption": {
        "ru": "🗂 <b>Копия базы</b>, {at}\n{counts}\nРазмер: {size}\n\nВнутри данные участников, поэтому никому её не пересылай. Чтобы восстановить базу, отправь этот файл мне сюда.",
        "en": "🗂 <b>Database copy</b>, {at}\n{counts}\nSize: {size}\n\nIt holds participants' data, so don't forward it to anyone. To restore the database, send this file to me here."},
    "backup.shrunk": {
        "ru": "⚠️ Данных стало заметно меньше: было {was} записей, стало {now}. Прежнюю копию из чата не убираю. Если это неожиданно, напиши разработчику.",
        "en": "⚠️ There's noticeably less data: {was} records before, {now} now. I'm keeping the previous copy in the chat. If you didn't change anything, tell the developer."},
    "backup.locked": {"ru": "🔒 Файл под паролем из BACKUP_PASSWORD.", "en": "🔒 The file is locked with BACKUP_PASSWORD."},
    "backup.no_password": {
        "ru": "Эта копия под паролем. Задай тот же пароль в настройке BACKUP_PASSWORD на хостинге и пришли файл ещё раз.",
        "en": "This copy is locked. Set the same password as BACKUP_PASSWORD on the hosting and send the file again."},
    "backup.wrong_password": {
        "ru": "Копия не открылась: сейчас в BACKUP_PASSWORD другой пароль или файл повреждён.",
        "en": "The copy didn't open: BACKUP_PASSWORD is different now, or the file is damaged."},
    "backup.growing": {
        "ru": "⚠️ Файл уже большой. Если он станет больше 20 МБ, Telegram не даст мне скачать его обратно, и восстановить базу через чат не получится. Напиши разработчику заранее.",
        "en": "⚠️ The file is getting big. Once it's over 20 MB, Telegram won't let me download it back, and the database can't be restored in the chat. Tell the developer in advance."},
    "backup.too_big": {"ru": "Копия получилась больше 50 МБ, а такие файлы Telegram от ботов не принимает.", "en": "The copy is over 50 MB, and Telegram doesn't accept such files from bots."},
    "backup.not_sent": {"ru": "Не получилось отправить копию. Проверь, что чат со мной не заблокирован.", "en": "I couldn't send the copy. Check that you haven't blocked me."},
    "backup.big_file": {"ru": "Файл больше 20 МБ, такой Telegram не даёт мне скачать.", "en": "The file is over 20 MB, Telegram won't let me download it."},
    "backup.broken": {"ru": "Файл повреждён, восстановить базу из него нельзя.", "en": "The file is damaged, the database can't be restored from it."},
    "backup.newer": {"ru": "Эту копию сделала более новая версия бота. Сначала обнови меня.", "en": "This copy was made by a newer version of the bot. Update me first."},
    "backup.ask": {
        "ru": "Это копия базы от {at}.\n\n<b>В копии</b>\n{copy}\n\n<b>Сейчас у меня</b>\n{now}\n\nЕсли восстановить, всё нынешнее заменится тем, что в копии. На всякий случай я сначала пришлю копию того, что есть сейчас.",
        "en": "This is a database copy from {at}.\n\n<b>In the copy</b>\n{copy}\n\n<b>What I have now</b>\n{now}\n\nIf you restore it, everything I have now is replaced by the copy. Just in case, I'll first send you a copy of the current data."},
    "kb.restore": {"ru": "Заменить базу этой копией", "en": "Replace the database with this copy"},
    "kb.no_restore": {"ru": "Ничего не менять", "en": "Change nothing"},
    "backup.kept": {"ru": "Хорошо, ничего не меняю.", "en": "All right, nothing changes."},
    "backup.working": {"ru": "Восстанавливаю. Это займёт немного времени.", "en": "Restoring. This will take a little while."},
    "backup.failed": {"ru": "Не получилось, база осталась прежней. Подробности — в панели, на вкладке «Ошибки».", "en": "It didn't work, the database is unchanged. See the “Errors” tab in the panel."},
    "backup.stale": {"ru": "Отправь мне файл с копией ещё раз.", "en": "Send me the copy file again."},
    "backup.restored": {"ru": "✅ <b>База восстановлена</b> из копии от {at}.\n{counts}", "en": "✅ <b>The database is restored</b> from the copy of {at}.\n{counts}"},
    "backup.gifts_found": {"ru": "Подарков, которые я успела вручить уже после копии: {count}. Второй раз их не отправлю.", "en": "Gifts I had already handed over after the copy: {count}. I won't send them again."},
    "backup.not_checked": {
        "ru": "Telegram не ответил, поэтому подарки, оплаченные звёздами, я пока придержала.", "en": "Telegram didn't answer, so I'm holding the gifts paid with stars for now."},
    "backup.moved_all": {
        "ru": "Розыгрышей с прошедшим сроком: {count}. Их итоги и посты могли уже выйти, поэтому я перенесла их на сутки и написала организаторам.",
        "en": "Giveaways past their time: {count}. Their results or posts may already be out, so I moved them by a day and wrote to the organizers."},
    "backup.moved": {
        "ru": "Мне пришлось восстановить базу из копии. Срок розыгрыша «{title}» прошёл, пока её не было, поэтому итоги перенесены на {at}.\n\nЕсли победителей уже объявили, нажми «Итоги уже были», и я ничего объявлять не буду. Если нет, можно дождаться или завершить розыгрыш сейчас в приложении.",
        "en": "I had to restore the database from a copy. The time of the giveaway “{title}” passed meanwhile, so the results are moved to {at}.\n\nIf the winners have already been announced, tap “Results are already out” and I won't announce anything. If not, wait or end the giveaway now in the app."},
    "backup.moved_post": {
        "ru": "Мне пришлось восстановить базу из копии. Пост «{title}» должен был выйти, пока её не было, поэтому выход перенесён на {at}.\n\nЕсли он уже вышел, убери розыгрыш из расписания в приложении.",
        "en": "I had to restore the database from a copy. The post “{title}” was due meanwhile, so it's moved to {at}.\n\nIf it's already out, remove the giveaway from the schedule in the app."},
    "kb.was": {"ru": "Итоги уже были", "en": "Results are already out"},
    "backup.was": {"ru": "Поняла, больше ничего не объявлю.", "en": "Got it, I won't announce anything."},
    "backup.frozen": {
        "ru": "🎁 В розыгрыше №{id} «{title}» оплачены подарки. После копии базы я вручала подарки, но не могу понять, были ли среди них эти. Поэтому пока ничего здесь не дарю и звёзды не возвращаю.\n\nПроверь список операций бота со звёздами. Если подарки из этого розыгрыша не уходили, разреши мне продолжить.",
        "en": "🎁 Gifts are paid for in giveaway #{id} “{title}”. I handed over gifts after the copy was made but can't tell if these were among them. So I'm neither sending gifts nor refunding stars here for now.\n\nCheck the bot's list of star transactions. If the gifts from this giveaway were not sent, let me go on."},
    "kb.thaw": {"ru": "Не уходили, можно дарить", "en": "Not sent, go on"},
    "backup.thawed": {"ru": "Хорошо, продолжаю дарить.", "en": "All right, I'll go on with the gifts."},
    # ------------------------------------------------------------ подарочные ссылки
    "present.open": {"ru": "🎁 Тебе дарят золотой розыгрыш! Забери его в приложении.", "en": "🎁 You've been given a golden giveaway! Claim it in the app."},
    "present.gone": {"ru": "Такой ссылки нет. Возможно, в ней опечатка.", "en": "There's no such link. Maybe it has a typo."},
    "present.taken": {"ru": "🎁 По ссылке «{name}» забрали золотой пост: {who}. Осталось: {left}.", "en": "🎁 A golden post was claimed with the link “{name}”: {who}. Left: {left}."},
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
    # ------------------------------------------------------------ разделы чата (handlers/hub.py)
    "cmd.joined": {"ru": "Где я участвую", "en": "Giveaways I joined"},
    "cmd.afisha": {"ru": "Афиша розыгрышей", "en": "Giveaway directory"},
    "cmd.settings": {"ru": "Язык и часовой пояс", "en": "Language and time zone"},
    "cmd.help": {"ru": "Что я умею", "en": "What I can do"},
    "kb.joined": {"ru": "🎟 Где участвую", "en": "🎟 Joined"},
    "kb.afisha_menu": {"ru": "🎪 Афиша", "en": "🎪 Directory"},
    "kb.gold": {"ru": "✨ Золотые чернила", "en": "✨ Golden Ink"},
    "kb.settings": {"ru": "⚙️ Настройки", "en": "⚙️ Settings"},
    "kb.help": {"ru": "💡 Помощь", "en": "💡 Help"},
    "kb.buy_post": {"ru": "Один пост · {price} ⭐", "en": "One post · {price} ⭐"},
    "kb.buy_sub": {"ru": "Весь месяц · {price} ⭐", "en": "A whole month · {price} ⭐"},
    "kb.buy_brand": {"ru": "Свои чернила на месяц · {price} ⭐", "en": "Your own ink, a month · {price} ⭐"},
    "kb.buy_year": {"ru": "Весь год · {price} ⭐", "en": "A whole year · {price} ⭐"},
    "kb.buy_inkyear": {"ru": "Свои чернила на год · {price} ⭐", "en": "Your own ink, a year · {price} ⭐"},
    "kb.pay": {"ru": "Оплатить {price} ⭐", "en": "Pay {price} ⭐"},
    "kb.terms": {"ru": "Условия и возврат", "en": "Terms and refunds"},
    "kb.renew_off": {"ru": "Отключить продление", "en": "Turn renewal off"},
    "kb.renew_on": {"ru": "Включить продление", "en": "Turn renewal on"},
    "kb.refund_post": {"ru": "Вернуть звёзды за пост", "en": "Refund the unused post"},
    "kb.gold_inside": {"ru": "👀 Посмотреть, что внутри", "en": "👀 See what's inside"},
    "kb.zone": {"ru": "🕐 Часовой пояс: {city}", "en": "🕐 Time zone: {city}"},
    "kb.letters_on": {"ru": "🔔 Письма по пятницам: включены", "en": "🔔 Friday letters: on"},
    "kb.letters_off": {"ru": "🔕 Письма по пятницам: выключены", "en": "🔕 Friday letters: off"},
    "kb.my_data": {"ru": "🔒 Мои данные", "en": "🔒 My data"},
    "kb.write_us": {"ru": "💬 Что-то не так? Напиши нам", "en": "💬 Something wrong? Write to us"},
    "kb.publish_golden": {"ru": "✨ Опубликовать золотым постом", "en": "✨ Publish as a golden post"},
    "kb.more_kinds": {"ru": "🎲 Конкурс, викторина, эфир: в приложении", "en": "🎲 Contest, quiz, live show: in the app"},
    "gold.title": {"ru": "✨ <b>Золотые чернила</b>", "en": "✨ <b>Golden Ink</b>"},
    "gold.about": {
        "ru": "Делают розыгрыш заметнее:\n\n🎲 конкурсы, викторины и мгновенные призы\n🎟 билеты за приглашённых друзей\n🗓 выход по расписанию, без моей подписи\n📈 анализ: кто пришёл и кто остался\n\nОбычный розыгрыш бесплатный всегда.",
        "en": "Make a giveaway stand out:\n\n🎲 contests, quizzes and instant prizes\n🎟 tickets for invited friends\n🗓 scheduling, no signature of mine\n📈 analysis: who came and who stayed\n\nA regular giveaway is always free."},
    "gold.on": {"ru": "Льются до <b>{until}</b>. Все твои новые розыгрыши золотые.", "en": "Flowing until <b>{until}</b>. All your new giveaways are golden."},
    "gold.own": {"ru": "«Свои чернила» твои до <b>{until}</b>. Всё золотое внутри.", "en": "Your own ink is on until <b>{until}</b>. Everything golden is included."},
    "gold.forever": {"ru": "Включены без срока. Все твои новые розыгрыши золотые.", "en": "On with no end date. All your new giveaways are golden."},
    "gold.renews": {"ru": "Продлеваются сами каждые 30 дней.", "en": "They renew by themselves every 30 days."},
    "gold.ends": {"ru": "Продление отключено: сами звёзды не спишутся.", "en": "Renewal is off: no stars will be charged."},
    "gold.credits": {"ru": "🎁 Золотых постов в запасе: <b>{count}</b>. Используй при публикации.", "en": "🎁 Golden posts in stock: <b>{count}</b>. Use them when you publish."},
    "gold.once": {"ru": "Стоит <b>{price} ⭐</b>, платишь один раз.", "en": "It costs <b>{price} ⭐</b>, you pay once."},
    "gold.each_month": {
        "ru": "Стоит <b>{price} ⭐</b> за 30 дней и продлевается само. Отключить продление можно здесь в любой момент.",
        "en": "It costs <b>{price} ⭐</b> for 30 days and renews by itself. You can turn renewal off here at any time."},
    "gold.year_later": {
        "ru": "Год начнётся после того, что уже оплачено, а продление месяца я отключу.",
        "en": "The year starts after what you've already paid for, and I'll turn off the monthly renewal."},
    "gold.renewal_on": {"ru": "Продление включено", "en": "Renewal is on"},
    "gold.renewal_off": {"ru": "Продление отключено", "en": "Renewal is off"},
    "gold.refund_ask": {"ru": "Вернуть звёзды за неиспользованный золотой пост? Поста у тебя больше не будет.", "en": "Refund the stars for the unused golden post? You won't have the post any more."},
    "gold.refunded": {"ru": "Звёзды вернулись на твой баланс.", "en": "The stars are back on your balance."},
    "set.title": {
        "ru": "⚙️ <b>Настройки</b>\n\nСейчас у тебя {now}.\nНа выбранном языке будут мои сообщения, приложение и твои новые посты.",
        "en": "⚙️ <b>Settings</b>\n\nYour time now: {now}.\nThe language is used for my messages, the app and your new posts."},
    "set.zones": {"ru": "🕐 По какому городу считать время?", "en": "🕐 Which city's time should I use?"},
    "set.saved": {"ru": "Запомнила", "en": "Saved"},
    "joined.title": {"ru": "🎟 <b>Где ты участвуешь</b>", "en": "🎟 <b>Giveaways you joined</b>"},
    "joined.going": {"ru": '🟢 <a href="{link}">{title}</a>\n{channel}, итоги {end}', "en": '🟢 <a href="{link}">{title}</a>\n{channel}, results {end}'},
    "joined.won": {"ru": '🏆 <a href="{link}">{title}</a>\n{channel}. <b>Приз твой!</b>', "en": '🏆 <a href="{link}">{title}</a>\n{channel}. <b>You won!</b>'},
    "joined.lost": {"ru": '🏁 <a href="{link}">{title}</a>\n{channel}. В этот раз без приза.', "en": '🏁 <a href="{link}">{title}</a>\n{channel}. No prize this time.'},
    "joined.empty": {
        "ru": "🎟 Пока ты нигде не участвуешь. Жми «Участвовать» под постом с розыгрышем, и он появится здесь.",
        "en": "🎟 You haven't joined any giveaways yet. Tap “Join” under a giveaway post and it will show up here."},
    "afisha.now": {"ru": "🎪 <b>Разыгрывают прямо сейчас</b>", "en": "🎪 <b>Up for grabs right now</b>"},
    "afisha.empty": {"ru": "🎪 Новых розыгрышей в афише пока нет. Загляни позже.", "en": "🎪 No new giveaways in the directory yet. Come back later."},
    "help.text": {
        "ru": "💡 <b>Что я умею</b>\n\n<b>Для каналов</b>\n/new создать розыгрыш\n/my твои розыгрыши: завершить, отменить, заменить победителя\n/channels подключить канал\n/gold золотые чернила: купить, продлить, отключить\n\n<b>Для участников</b>\n/joined где ты участвуешь\n/afisha что разыгрывают сейчас\n\n<b>Остальное</b>\n/settings язык и часовой пояс\n/paysupport вопросы об оплате\n/privacy твои данные\n/cancel отменить начатое",
        "en": "💡 <b>What I can do</b>\n\n<b>For channels</b>\n/new create a giveaway\n/my your giveaways: finish, cancel, replace a winner\n/channels connect a channel\n/gold Golden Ink: buy, renew, turn off\n\n<b>For participants</b>\n/joined giveaways you joined\n/afisha what's up for grabs\n\n<b>The rest</b>\n/settings language and time zone\n/paysupport payment questions\n/privacy your data\n/cancel drop what you started"},
    "start.unclear": {"ru": "Мяу? Я понимаю кнопки и команды. Вот список: /help", "en": "Meow? I understand buttons and commands. Here's the list: /help"},
    "start.unclear_busy": {"ru": "Мы не закончили предыдущее. Ответь на мой последний вопрос или нажми /cancel.", "en": "We haven't finished the last thing. Answer my last question or tap /cancel."},
}
