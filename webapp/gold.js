/* «Золотые чернила»: страница покупки, настройки золотого поста, подробный анализ и общая статистика.
   Подключается до app.js; помощники (api, haptic, mount…) приходят в x. */
window.KlyaksaGold = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG } = x;
  const RU = LANG === "ru", loc = RU ? "ru-RU" : "en-GB";
  const G = RU ? {
    name: "Золотые чернила",
    side: ["Обычный", "Золотой"], d_channel: "Котики и Ко", d_text: "Разыгрываем худи с Кляксой!", d_cond: ["Подписка на 2 канала", "Подписка на 6 каналов"], d_friends: "Позови друга и получи ещё один билет", d_sign: "Розыгрыш создан через @klyaksaa_app", d_btn: ["Участвовать (128)", "Хочу худи! (128)"], d_remind: "Скоро итоги! Осталось 1 ч",
    choose: "Сколько залить", term: ["Месяц", "Год"], year: "Весь год", year_t: "Все розыгрыши золотые", inkyear_t: "Год в цвете канала", free_months: (n) => `${n} ${x.plural(n, "месяц", "месяца", "месяцев")} в подарок`,
    buy_year: (n) => `Золотой год · ${n} ⭐`, buy_inkyear: (n) => `Свои чернила на год · ${n} ⭐`, to_year: "Перейти на год", more_year: "Взять ещё год", to_year_t: (y, m) => `${y} ⭐ один раз вместо ${m} ⭐ каждый месяц`,
    year_ask: (n, day, stop) => `Год начнётся ${day ? `после того, что уже оплачено, ${day}` : "сразу"}, и сам не продлится.${stop ? " Продление месяца я отключу." : ""} Оплатить ${n} ⭐?`, year_q: ["Чем год отличается от месяца?", "Год оплачивается один раз и сам не продлевается, за две недели до конца я напомню. Если месяц уже оплачен, год начнётся после него. Передумаешь в первые 14 дней — напиши через «Что-то не так?», и вернём всю сумму."],
    gf: { kick: "Золотой розыгрыш", title: "Тебе подарок!", ticket: "Золотой пост", instead: (n) => `0 ⭐ вместо ${n}`, what: ["Конкурс, викторина и мгновенные призы", "Билеты за друзей, расписание и своя кнопка", "Анализ: кто пришёл и кто остался"], take: "Забрать подарок", note: "Платить ничего не нужно, и продлеваться нечему. Подарок сработает, когда опубликуешь розыгрыш.", mine: "Он твой!", mine_t: "Осталось провести розыгрыш", used: (n) => `Этот подарок уже использован. Надеюсь, было здорово! Ещё один золотой пост стоит ${n} ⭐.`, busy: "Подарок уже есть", busy_t: "Сначала проведи с ним розыгрыш, а потом возвращайся по этой ссылке.", over: "Всё разобрали", over_t: "Подарки по этой ссылке закончились. Зато обычный розыгрыш всегда бесплатный, а вот что умеет золотой.", lost: "Не нашла", chan: "Подключить канал", make: "Создать розыгрыш", home: "Посмотреть, что я умею", preview: "Так страницу увидит тот, кому ты отправишь ссылку. Тебе подарок не начисляется, и в счёт ты не идёшь.", steps: [["Подключи канал", "Одно касание, права выдаст Telegram"], ["Напиши, что разыгрываешь", "Пост сразу будет золотым"], ["Смотри, как приходят люди", "Победителя выберу честно"]] }, get: { year: ["Повторы, советник и общая картина", "Платишь один раз, само не продлится", "Передумаешь в первые 14 дней — верну всё"], inkyear: ["Всё из золотого года", "Цвет и логотип на страницах, в эфире и на картинке с итогами", "Платишь один раз, само не продлится"], post: ["Не пригодится — верну звёзды"], sub: ["Повторы, советник и общая картина", "Продлевается сам, отключить можно в любой день"], brand: ["Всё из золотого месяца", "Цвет и логотип на страницах, в эфире и на картинке с итогами"] }, post: "Один пост", post_t: "Для одного розыгрыша", sub: "Весь месяц", sub_t: "Все розыгрыши золотые", best: (n) => `по цене ${n} постов`,
    brand: "Свои чернила", brand_t: "Месяц в цвете канала", month: "в месяц",
    buy_post: (n) => `Золотой пост · ${n} ⭐`, buy_sub: (n) => `Золотой месяц · ${n} ⭐`, buy_brand: (n) => `Свои чернила · ${n} ⭐`, on_brand: "Твои чернила льются", brand_open: "Цвет и логотип", brand_open_t: "Поменять оформление", up: "Добавь свой цвет", up_t: (n) => `«Свои чернила» за ${n} ⭐ в месяц, золотой месяц внутри`,
    inside: "Что внутри", topics: { play: ["Игра", "Скучно не будет"], people: ["Люди", "Людей всё больше"], self: ["Сама", "Всё сделаю сама"], style: ["Стиль", "Выглядит как твоё"], data: ["Цифры", "Видно, что сработало"] },
    p: { instant: ["Мгновенные призы", "Участник стирает чернила пальцем и сразу видит, выиграл ли промокод."], contest: ["Конкурс", "Люди присылают свои идеи, а победителя выбирают голосованием."], quiz: ["Викторина", "До трёх вопросов на входе вместо одного."], word: ["Кодовое слово", "Вступит только тот, кто досмотрел видео или дочитал пост."],
      friends: ["Билеты за друзей", "За каждого друга участник получает ещё один билет, до пяти. Розыгрыш растёт сам."], channels: ["Без лимитов", "Сколько угодно каналов в условиях и до десяти партнёров вместе с тобой."], top: ["Первым в афише", "Золотые розыгрыши стоят в афише выше остальных."], remind: ["Напоминание", "За час или за сутки до итогов отвечу на твой пост, чтобы успели все."],
      plan: ["По расписанию", "Подготовь розыгрыш днём, а выйдет он в лучший час. Можно на месяц вперёд."], again: ["Повторы", "Например, каждую пятницу. Настроить нужно только один раз."], codes: ["Раздача промокодов", "Победитель нажал «Забираю!» и сразу получил код. Тебе писать не нужно."],
      button: ["Своя кнопка", "Любая надпись и цвет вместо обычного «Участвовать»."], sign: ["Без моей подписи", "Ни слова обо мне: ни в посте, ни на картинке с итогами."], ink: ["Цвет и логотип", "Страницы, эфир и картинка с итогами в цвете твоего канала."],
      insight: ["Глубокий анализ", "Кто остался через неделю, сколько стоил подписчик и что исправить в следующий раз."], advisor: ["Советник", "По твоим прошлым розыгрышам подскажу день, час и приз."], stats: ["Общая картина", "Все розыгрыши вместе и твои самые верные участники."], table: ["Таблица", "Список участников файлом в чат, откроется в Excel."] },
    tier: { month: "входит в месяц", brand: "входит в «Свои чернила»" }, art: { promo: "SKIDKA-20", works: ["Пушок", "Барон Мяу", "Уголёк"], ask: "Как зовут кота?", opts: ["Барсик", "Клякса", "Пушок"], word: "мурлыка", mine: "Забираю!", code: "Твой код", btns: ["Хочу худи!", "Мне повезёт", "Участвую"], best: "Пятница, 18:00", fans: ["@evelyn", "@mark", "@lina"], cols: ["Имя", "Билет", "Откуда"], first: "твой" },
    lock: ["Кто остался через неделю и месяц", "Сколько стоил один подписчик", "Лучший день и час для следующего"], sample: "пример", a_days: ["пт", "18:00"],
    faq: [["Когда спишутся звёзды?", "Сразу при покупке, один раз. Месяц продлевается сам каждые 30 дней, отключить продление можно здесь же."], ["А если пост не выйдет?", "Золотой пост останется у тебя. Его можно использовать снова или вернуть звёзды одной кнопкой."], ["Можно позолотить уже вышедший розыгрыш?", "Да. Открой его вкладку «Анализ»: появится статистика и исчезнет моя подпись. Кнопку, расписание, кодовое слово, напоминание и билеты за друзей настраивают при создании."], ["А если передумаю после того, как запланирую?", "Убери розыгрыш из расписания, и золотой пост вернётся к тебе. Звёзды за него можно вернуть."], ["Билеты за друзей — это честно?", "Да. Каждый билет участвует в розыгрыше на равных, их видно на странице проверки, а приз один человек получит только один."]],
    free: "Эфир, «Угадай число», вопрос на входе, защита и проверка честности бесплатны всегда.",
    on: "Чернила льются", until: (d) => `до ${d}`, renews: "Продлятся сами", norenew: "Продление отключено", off: "Отключить продление", back_on: "Включить продление", off_ask: "Отключить продление? Оплаченные дни останутся.",
    have: (n) => n > 1 ? `Золотых постов: ${n}` : "Золотой пост готов", have_t: "Он сработает, когда опубликуешь розыгрыш", make: "Создать золотой розыгрыш", stats_open: "Общая статистика", stats_t: "Все твои розыгрыши вместе",
    history: "Покупки", kind: { post: "Золотой пост", sub: "Золотой месяц", brand: "Свои чернила", year: "Золотой год", inkyear: "Свои чернила на год", gifts: "Подарки победителям" }, present: "подарок", status: { paid: "ждёт", held: "проверяю", used: "использован", refunded: "возвращён" }, refund: "Вернуть", refund_ask: "Вернуть звёзды за неиспользованный золотой пост?", refund_gifts: "Вернуть звёзды за подарки? Розыгрыш с ними ещё не вышел.", refunded: "Звёзды возвращены", terms: "Условия и возврат", yours: "Золото твоё!",
    t_locked: "Открой золотой анализ", t_locked_t: "Кто пришёл, кто остался и что сделать лучше в следующий раз.", open: (n) => `Открыть за ${n} ⭐`, open_have: "Открыть золотым постом", open_sub: "Открыть анализ",
    sum: "Главное", few: "Пока мало данных для выводов. Загляни, когда наберётся хотя бы десяток участников.",
    s_stay_hi: (p) => `${p}% новых подписчиков остались. Приз привёл твоих людей.`, s_stay_lo: (p) => `Осталось ${p}% новых подписчиков. Попробуй приз, который интересен только твоей аудитории.`, s_time: (d, h) => `Больше всего вступлений: ${d}, ${h}. Публикуй следующий розыгрыш незадолго до этого времени.`, s_drop: (p) => `${p}% открыли розыгрыш, но не выполнили условия. Возможно, каналов многовато.`, s_first: (p) => `${p}% участников пришли в первые сутки. Срок можно смело делать короче.`, s_friends: (p) => `${p}% участников привели друзья.`, s_more: (p) => `Участников на ${p}% больше, чем обычно. Запомни, что сработало.`, s_less: (p) => `Участников на ${p}% меньше, чем обычно.`,
    new_subs: "новых подписок", new_subs_t: "Столько раз подписались ради участия", none: "Все участники уже были подписаны.", days: { 1: "день", 7: "неделя", 30: "месяц" }, stay: "Остались через", next_check: (d) => `Следующий замер — ${d}. О недельном напишу тебе сама.`,
    cost: "Сколько стоил подписчик", cost_ph: "Цена приза", cost_new: "за нового", cost_stay: "за оставшегося", cost_hint: "Введи цену приза в любой валюте. Она останется только на твоём телефоне.",
    funnel: "Путь участника", f: ["Открыли", "Выполнили условия", "Вступили"], blocked: (n) => `Защита не пустила: ${n}`, median: (t) => `Обычно от открытия до участия проходит ${t}.`,
    heat: "Когда вступают", heat_best: (d, h) => `Лучшее время: ${d}, ${h}`, aud: "Кто пришёл", a_prem: "с Telegram Premium", a_back: "уже участвовали у тебя", a_name: "с @username", langs: "Язык Telegram",
    fr: "Приглашения", fr_n: "пришли по приглашению", fr_off: "Билеты за друзей в этом розыгрыше были выключены.", vs: "По сравнению с прошлыми", vs_now: "Этот", vs_avg: "Обычно", export: "Таблица участников", export_t: "Пришлю файлом в чат", exported: "Файл ждёт в чате", partial: "Этот розыгрыш вышел до появления анализа, поэтому часть данных не записана.",
    st_people: "разных людей", st_joins: "участий", st_gained: "новых подписок", st_stay: "остались через неделю", st_each: "По розыгрышам", st_loyal: "Самые верные", st_loyal_n: (n) => `${n} ${x.plural(n, "розыгрыш", "розыгрыша", "розыгрышей")}`, st_empty: "Проведи пару розыгрышей, и здесь появится общая картина.", st_running: "идёт", st_locked: "Общая статистика входит в золотой месяц",
    fr_title: (n, m) => `Билетов: ${n} из ${m}`, fr_text: "Друг вступит по твоей ссылке, и у тебя станет на билет больше.", fr_full: "Максимум билетов! Держу лапки изо всех сил.", fr_share: "Позвать друга", golden: "золотой", sec: ["с", "мин", "ч"],
  } : {
    name: "Golden Ink",
    side: ["Regular", "Golden"], d_channel: "Cats & Co", d_text: "Win a Klyaksa hoodie!", d_cond: ["Subscribe to 2 channels", "Subscribe to 6 channels"], d_friends: "Invite a friend and get one more ticket", d_sign: "Giveaway made with @klyaksaa_app", d_btn: ["Join (128)", "I want it! (128)"], d_remind: "Results are coming! 1 h left",
    choose: "How much to pour", term: ["Month", "Year"], year: "A whole year", year_t: "Every giveaway is golden", inkyear_t: "A year in your colour", free_months: (n) => `${n} month${n === 1 ? "" : "s"} free`,
    buy_year: (n) => `Golden year · ${n} ⭐`, buy_inkyear: (n) => `Your own ink for a year · ${n} ⭐`, to_year: "Switch to a year", more_year: "Take another year", to_year_t: (y, m) => `${y} ⭐ once instead of ${m} ⭐ every month`,
    year_ask: (n, day, stop) => `The year starts ${day ? `after what you've already paid for, on ${day}` : "right away"} and doesn't renew by itself.${stop ? " I'll turn off the monthly renewal." : ""} Pay ${n} ⭐?`, year_q: ["How is a year different from a month?", "You pay for a year once and it doesn't renew by itself; I'll remind you two weeks before the end. If a month is already paid for, the year starts after it. Changed your mind within the first 14 days? Write to us through “Something wrong?” and you'll get everything back."],
    gf: { kick: "A golden giveaway", title: "A gift for you!", ticket: "Golden post", instead: (n) => `0 ⭐ instead of ${n}`, what: ["Contest, quiz and instant prizes", "Friend tickets, a schedule and your own button", "Analysis: who came and who stayed"], take: "Claim the present", note: "Nothing to pay and nothing to renew. The present works when you publish a giveaway.", mine: "It's yours!", mine_t: "Now run a giveaway", used: (n) => `This present has been used. I hope it went well! Another golden post is ${n} ⭐.`, busy: "You already have one", busy_t: "Run a giveaway with it first, then come back with this link.", over: "All gone", over_t: "The presents behind this link have run out. A regular giveaway is always free though, and here's what a golden one can do.", lost: "Not found", chan: "Connect a channel", make: "Create a giveaway", home: "See what I can do", preview: "This is what the person you send the link to will see. You don't get the present and you don't count.", steps: [["Connect a channel", "One tap, Telegram grants the rights"], ["Write what you're giving away", "The post will be golden right away"], ["Watch people come", "I'll pick the winner fairly"]] }, get: { year: ["Repeats, the advisor and the big picture", "You pay once, it doesn't renew by itself", "Changed your mind within 14 days? Full refund"], inkyear: ["Everything from the golden year", "Your colour and logo on the pages, in the live show and on the results picture", "You pay once, it doesn't renew by itself"], post: ["Not used? I'll return the stars"], sub: ["Repeats, the advisor and the big picture", "Renews by itself, turn it off any day"], brand: ["Everything from the golden month", "Your colour and logo on the pages, in the live show and on the results picture"] }, post: "One post", post_t: "For a single giveaway", sub: "A whole month", sub_t: "Every giveaway is golden", best: (n) => `price of ${n} posts`,
    brand: "Your own ink", brand_t: "A month in your colour", month: "a month",
    buy_post: (n) => `Golden post · ${n} ⭐`, buy_sub: (n) => `Golden month · ${n} ⭐`, buy_brand: (n) => `Your own ink · ${n} ⭐`, on_brand: "Your ink is flowing", brand_open: "Colour and logo", brand_open_t: "Change the look", up: "Add your colour", up_t: (n) => `Your own ink for ${n} ⭐ a month, golden month included`,
    inside: "What's inside", topics: { play: ["Play", "Never boring"], people: ["Reach", "More people come"], self: ["Auto", "I'll do it myself"], style: ["Style", "It looks like yours"], data: ["Insight", "You see what worked"] },
    p: { instant: ["Instant prizes", "People rub off the ink and see at once if they've won a promo code."], contest: ["Contest", "People send their ideas and the winner is chosen by vote."], quiz: ["Quiz", "Up to three questions to join instead of one."], word: ["Code word", "Only those who watched the video or read the post can join."],
      friends: ["Friend tickets", "Every friend brings the participant one more ticket, up to five. The giveaway grows by itself."], channels: ["No limits", "Any number of channels in the conditions and up to ten partners with you."], top: ["First in line", "In the directory golden giveaways stand above the rest."], remind: ["Reminder", "An hour or a day before the results I reply to your post so that nobody misses out."],
      plan: ["On schedule", "Prepare it during the day and it goes out at the best hour. Up to a month ahead."], again: ["Repeats", "Every Friday, for example. You only set it up once."], codes: ["Promo codes", "The winner taps “It's mine!” and gets the code at once. You don't have to write."],
      button: ["Your own button", "Any text and colour instead of the usual “Join”."], sign: ["No signature", "Not a word about me, neither in the post nor on the results picture."], ink: ["Colour and logo", "The pages, the live show and the results picture in your channel's colour."],
      insight: ["Deep analysis", "Who stayed after a week, what a subscriber cost and what to fix next time."], advisor: ["Advisor", "I'll suggest the day, the hour and the prize from your past giveaways."], stats: ["The big picture", "All your giveaways together and your most loyal people."], table: ["Table", "The list of participants as a file in the chat, opens in Excel."] },
    tier: { month: "comes with the month", brand: "comes with “Your own ink”" }, art: { promo: "SALE-20", works: ["Fluffy", "Baron Meow", "Ember"], ask: "What's the cat's name?", opts: ["Felix", "Klyaksa", "Fluffy"], word: "purring", mine: "It's mine!", code: "Your code", btns: ["I want it!", "Feeling lucky", "I'm in"], best: "Friday, 18:00", fans: ["@evelyn", "@mark", "@lina"], cols: ["Name", "Ticket", "From"], first: "yours" },
    lock: ["Who stayed after a week and a month", "What one subscriber cost", "The best day and hour for the next one"], sample: "sample",
    faq: [["When are the stars charged?", "Right at purchase, once. The month renews itself every 30 days; you can turn renewal off right here."], ["What if the post doesn't go out?", "The golden post stays yours. Use it again or get the stars back with one button."], ["Can I gild a giveaway that's already out?", "Yes. Open its “Analysis” tab: the statistics appear and my signature goes away. The button, the schedule, the code word, the reminder and friend tickets are set when you create it."], ["What if I change my mind after scheduling?", "Remove the giveaway from the schedule and the golden post comes back to you. You can get its stars refunded."], ["Are friend tickets fair?", "Yes. Every ticket takes part equally, they are visible on the check page, and one person can win only one prize."]],
    free: "The live show, “Guess the number”, a question to join, protection and the fairness check are always free.", a_days: ["Fri", "18:00"],
    on: "The ink is flowing", until: (d) => `until ${d}`, renews: "Renews by itself", norenew: "Renewal is off", off: "Turn renewal off", back_on: "Turn renewal on", off_ask: "Turn renewal off? You keep the days you paid for.",
    have: (n) => n > 1 ? `Golden posts: ${n}` : "Your golden post is ready", have_t: "It applies when you publish a giveaway", make: "Create a golden giveaway", stats_open: "Overall statistics", stats_t: "All your giveaways together",
    history: "Purchases", kind: { post: "Golden post", sub: "Golden month", brand: "Your own ink", year: "Golden year", inkyear: "Your own ink for a year", gifts: "Gifts for winners" }, present: "present", status: { paid: "waiting", held: "checking", used: "used", refunded: "refunded" }, refund: "Refund", refund_ask: "Get the stars back for the unused golden post?", refund_gifts: "Get the stars back for the gifts? The giveaway with them isn't out yet.", refunded: "Stars refunded", terms: "Terms and refunds", yours: "The gold is yours!",
    t_locked: "Unlock the golden analysis", t_locked_t: "Who came, who stayed and what to do better next time.", open: (n) => `Unlock for ${n} ⭐`, open_have: "Unlock with my golden post", open_sub: "Open the analysis",
    sum: "In short", few: "Not enough data for conclusions yet. Come back when there are at least ten participants.",
    s_stay_hi: (p) => `${p}% of new subscribers stayed. The prize brought your kind of people.`, s_stay_lo: (p) => `${p}% of new subscribers stayed. Try a prize that only your audience wants.`, s_time: (d, h) => `Most people joined on ${d}, ${h}. Post the next giveaway shortly before that.`, s_drop: (p) => `${p}% opened the giveaway but didn't meet the conditions. Maybe there are too many channels.`, s_first: (p) => `${p}% of participants came on the first day. You can safely make it shorter.`, s_friends: (p) => `${p}% of participants were brought by friends.`, s_more: (p) => `${p}% more participants than usual. Remember what worked.`, s_less: (p) => `${p}% fewer participants than usual.`,
    new_subs: "new subscriptions", new_subs_t: "Times people subscribed to take part", none: "All participants were already subscribed.", days: { 1: "a day", 7: "a week", 30: "a month" }, stay: "Stayed after", next_check: (d) => `Next check on ${d}. I'll message you the weekly one.`,
    cost: "Price of a subscriber", cost_ph: "Prize cost", cost_new: "per new one", cost_stay: "per one kept", cost_hint: "Enter the prize cost in any currency. It stays on your phone only.",
    funnel: "The way in", f: ["Opened", "Met the conditions", "Joined"], blocked: (n) => `Stopped by protection: ${n}`, median: (t) => `It usually takes ${t} from opening to joining.`,
    heat: "When people join", heat_best: (d, h) => `Best time: ${d}, ${h}`, aud: "Who came", a_prem: "with Telegram Premium", a_back: "joined you before", a_name: "with a @username", langs: "Telegram language",
    fr: "Invitations", fr_n: "came by invitation", fr_off: "Friend tickets were off in this giveaway.", vs: "Compared with the past", vs_now: "This one", vs_avg: "Usual", export: "Participant table", export_t: "I'll send a file to the chat", exported: "The file is in the chat", partial: "This giveaway came out before the analysis existed, so some data wasn't recorded.",
    st_people: "different people", st_joins: "entries", st_gained: "new subscriptions", st_stay: "stayed after a week", st_each: "By giveaway", st_loyal: "Most loyal", st_loyal_n: (n) => `${n} giveaways`, st_empty: "Run a couple of giveaways and the big picture will appear here.", st_running: "running", st_locked: "Overall statistics come with the golden month",
    fr_title: (n, m) => `Tickets: ${n} of ${m}`, fr_text: "When a friend joins with your link, you get one more ticket.", fr_full: "All the tickets! Paws crossed as hard as I can.", fr_share: "Invite a friend", golden: "golden", sec: ["s", "min", "h"],
  };

  // Золото для рисунков: Клякса и чернила заливаются одним градиентом.
  document.body.insertAdjacentHTML("beforeend", `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <linearGradient id="kl-gold" gradientUnits="userSpaceOnUse" x1="40" y1="10" x2="180" y2="205"><stop offset="0" stop-color="#FFF1BF"/><stop offset=".3" stop-color="#E9BC55"/><stop offset=".62" stop-color="#B57C1F"/><stop offset=".82" stop-color="#F3CF77"/><stop offset="1" stop-color="#9A6414"/></linearGradient>
    <linearGradient id="kl-gold-box" x1="0" y1="0" x2="1" y2=".25"><stop offset="0" stop-color="#A9721B"/><stop offset=".25" stop-color="#E5B650"/><stop offset=".45" stop-color="#FFF0B8"/><stop offset=".62" stop-color="#DDA942"/><stop offset="1" stop-color="#9A6414"/></linearGradient></defs></svg>`);

  const day = (iso) => { const d = new Date(iso); return d.toLocaleDateString(loc, { day: "numeric", month: "long", ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) }); };
  const pct = (a, b) => (b ? Math.round(a / b * 100) : 0);
  const num = (n) => Number(n).toLocaleString(loc, { maximumFractionDigits: n < 10 ? 1 : 0 });
  const weekday = (i, style = "short") => new Date(2024, 0, 1 + i).toLocaleDateString(loc, { weekday: style }); // 1 января 2024 — понедельник
  const span2 = (h) => `${String(h).padStart(2, "0")}:00–${String((h + 2) % 24).padStart(2, "0")}:00`;
  const bar = (value, max) => `<div class="hbar"><i style="width:${max ? Math.max(value ? 2 : 0, value / max * 100) : 0}%"></i></div>`;
  const duration = (s) => (s < 90 ? `${Math.max(1, Math.round(s))} ${G.sec[0]}` : s < 5400 ? `${Math.round(s / 60)} ${G.sec[1]}` : `${Math.round(s / 3600)} ${G.sec[2]}`);

  function celebrate() {
    x.haptic("success"); x.sound.play("meow", 0.5);
    if (x.calm) return;
    const el = document.createElement("div"); el.className = "party golden"; el.innerHTML = `${decor("splat")}<b>${esc(G.yours)}</b>`;
    document.body.appendChild(el); setTimeout(() => el.remove(), 2300);
  }

  // ================================================================ «Что внутри»: пять тем, и на экране всегда одна мысль
  const PEOPLE = x.svgIcon('<circle cx="9" cy="8.500" r="3.200"/><path d="M3.500 19c0-3.400 2.400-5.500 5.500-5.500s5.500 2.100 5.500 5.500M15.500 5.700a3 3 0 0 1 0 5.600M17 13.900c2.200.600 3.500 2.500 3.500 5.100"/>');
  const TOPICS = { play: ["instant", "contest", "quiz", "word"], people: ["friends", "channels", "top", "remind"], self: ["plan", "again", "codes"], style: ["button", "sign", "ink"], data: ["insight", "advisor", "stats", "table"] };
  const TIER = { again: "month", advisor: "month", stats: "month", ink: "brand" };
  const A = G.art, week = (time) => `<i><b>${esc(G.a_days[0])}</b><span>${time ? esc(G.a_days[1]) : decor("paw")}</span></i>`;
  const ART = {
    instant: () => `<div class="art-rub"><b class="mono">${A.promo}</b><svg viewBox="0 0 300 74" preserveAspectRatio="none"><defs><mask id="rub"><rect width="300" height="74" fill="#fff"/><path class="rubbing" pathLength="1" d="M58 24 236 17 66 37 246 35 60 53 228 57" fill="none" stroke="#000" stroke-width="21" stroke-linecap="round" stroke-linejoin="round"/></mask></defs><rect width="300" height="74" fill="url(#kl-gold-box)" mask="url(#rub)"/></svg>${decor("paw")}</div>`,
    contest: () => `<div class="ga-works">${[9, 14, 7].map((n, i) => `<i class="${i === 1 ? "best" : ""}"><b>${esc(A.works[i])}</b><span>${decor("paw")}${n}</span></i>`).join("")}</div>`,
    quiz: () => `<div class="ga-quiz"><b>${esc(A.ask)}</b><div>${A.opts.map((t, i) => `<i class="${i === 1 ? "yes" : ""}">${esc(t)}${i === 1 ? ICON.check : ""}</i>`).join("")}</div></div>`,
    word: () => `<div class="ga-word">${[...A.word].map((c, i) => `<i style="--i:${i}">${esc(c)}</i>`).join("")}</div>`,
    friends: () => `<div class="art-tickets">${["", "+1", "+1", "+1"].map((t) => `<i>${t || decor("paw")}</i>`).join("")}</div>`,
    channels: () => `<div class="ga-crew">${[...(RU ? "КНМДА" : "CBMHA")].map((c) => `<i>${c}</i>`).join("")}<b>∞</b></div>`,
    top: () => `<div class="ga-top"><i>${decor("paw")}</i><i class="first">${decor("crown")}${decor("paw")}<b>${esc(A.first)}</b></i><i>${decor("paw")}</i></div>`,
    remind: () => `<div class="ga-chat"><i class="in"><em></em>⏰ <b>${esc(G.d_remind)}</b></i></div>`,
    plan: () => `<div class="ga-page"><b>${esc(G.a_days[0])}</b><span>${esc(G.a_days[1])}</span></div>`,
    again: () => `<div class="art-days">${[1, 0, 0, 0].map(week).join("")}</div>`,
    codes: () => `<div class="ga-chat"><i class="out">${esc(A.mine)}</i><i class="in">${esc(A.code)}: <b class="mono">${A.promo}</b></i></div>`,
    button: () => `<div class="ga-btns">${A.btns.map((t, i) => `<i class="${["green", "blue", "red"][i]}">${esc(t)}</i>`).join("")}</div>`,
    sign: () => `<div class="ga-sign"><i>${esc(G.d_sign)}</i>${decor("stroke")}</div>`,
    ink: () => `<div class="ga-inks">${["#9B1B3B", "#C2412D", "#1E6B4A", "#2348B8", "#5B34B1"].map((c) => `<i style="background:${c}"></i>`).join("")}</div>`,
    insight: () => `<div class="art-stats"><div class="art-bars">${[26, 38, 31, 55, 49, 72, 94].map((h, i) => `<i style="height:${h}%;--i:${i}"></i>`).join("")}</div><div><b>82%</b><small>${esc(G.st_stay)}</small><em>${esc(G.sample)}</em></div></div>`,
    advisor: () => `<div class="ga-best"><b>${esc(A.best)}</b><div>${Array.from({ length: 24 }, (_, i) => `<i class="${i === 18 ? "now" : i > 18 && i < 22 ? "hot" : ""}"></i>`).join("")}</div></div>`,
    stats: () => `<div class="ga-fans">${A.fans.map((n, i) => `<i><em>${i + 1}</em><b>${n}</b><span>${[9, 7, 6][i]} ${decor("paw")}</span></i>`).join("")}</div>`,
    table: () => `<div class="ga-table">${A.cols.map((c) => `<b>${esc(c)}</b>`).join("")}${Array.from({ length: 9 }, (_, i) => `<i style="--w:${[70, 52, 84, 58, 64, 44, 78, 46, 60][i]}%"></i>`).join("")}</div>`,
  };
  function inside(box) {
    const icons = { play: x.GAMES.icons.bolt, people: PEOPLE, self: ICON.clock, style: ICON.drop, data: ICON.bars }, all = Object.values(TOPICS).flat();
    let now = all[0];
    const topicOf = (key) => Object.keys(TOPICS).find((t) => TOPICS[t].includes(key));
    box.innerHTML = `<div class="topics" role="tablist">${Object.keys(TOPICS).map((t) => `<button type="button" role="tab" data-topic="${t}"><i>${icons[t]}</i><span>${esc(G.topics[t][0])}</span></button>`).join("")}</div>
      <div class="stage-gold"><h3 id="topicName"></h3><div class="ga" id="topicArt" aria-hidden="true"></div>
        <div class="says" aria-live="polite">${all.map((k) => `<p data-says="${k}"><b>${esc(G.p[k][0])}.</b> ${esc(G.p[k][1])}${TIER[k] ? ` <i class="tag">${esc(G.tier[TIER[k]])}</i>` : ""}</p>`).join("")}</div>
        <div class="picks">${Object.keys(TOPICS).map((t) => `<div data-picks="${t}">${TOPICS[t].map((k) => `<button type="button" data-pick="${k}">${esc(G.p[k][0])}</button>`).join("")}</div>`).join("")}</div></div>`;
    const art = $("#topicArt", box), stage = $(".stage-gold", box);
    function show(key, quiet) {
      const topic = topicOf(key); now = key;
      $("#topicName", box).textContent = G.topics[topic][1]; art.innerHTML = ART[key]();
      box.querySelectorAll("[data-topic]").forEach((b) => { const on = b.dataset.topic === topic; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
      box.querySelectorAll("[data-picks]").forEach((el) => { el.classList.toggle("on", el.dataset.picks === topic); });
      box.querySelectorAll("[data-pick]").forEach((b) => { const on = b.dataset.pick === key; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
      box.querySelectorAll("[data-says]").forEach((p) => p.classList.toggle("on", p.dataset.says === key));
      if (!quiet) x.haptic("select");
    }
    box.querySelectorAll("[data-topic]").forEach((b) => b.addEventListener("click", () => show(TOPICS[b.dataset.topic][0])));
    box.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => show(b.dataset.pick)));
    // Можно и листать пальцем: мысль за мыслью, тема за темой.
    let from = null;
    stage.addEventListener("touchstart", (e) => { from = e.touches.length === 1 ? [e.touches[0].clientX, e.touches[0].clientY] : null; }, { passive: true });
    stage.addEventListener("touchend", (e) => {
      if (!from) return;
      const dx = e.changedTouches[0].clientX - from[0], dy = e.changedTouches[0].clientY - from[1]; from = null;
      if (Math.abs(dx) < 45 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      const next = all[all.indexOf(now) + (dx < 0 ? 1 : -1)]; if (next) show(next);
    }, { passive: true });
    show(now, true);
  }

  // ================================================================ страница покупки
  function goldroom() {
    const { tg } = x, bars = (color) => { try { tg.setHeaderColor(color); tg.setBackgroundColor(color); if (tg.setBottomBarColor) tg.setBottomBarColor(color); } catch (e) {} };
    document.body.classList.add("goldroom"); bars("#0D0A05");
    x.onLeave(() => { document.body.classList.remove("goldroom"); bars(x.BG); });
  }
  async function pageGold() {
    goldroom();
    const page = x.mount(`<div class="pour" aria-hidden="true"><i></i>${decor("drips")}</div>
      <header class="scene gold-head"><div class="scene-txt"><h1 class="gilt-text">${esc(G.name)}</h1></div><div id="cat"></div></header>
      <div class="demo" id="demo"><div class="demo-switch" role="tablist">${G.side.map((s, i) => `<button type="button" role="tab" data-side="${i}">${esc(s)}</button>`).join("")}</div>
        <div class="demo-post"><div class="demo-head"><span class="avatar">${esc(G.d_channel[0])}</span><b>${esc(G.d_channel)}</b></div>
          <div class="demo-photo">${decor("splat2")}${decor("paw")}</div><p><b>${esc(G.d_text)}</b></p>
          <p class="two"><span>📢 ${esc(G.d_cond[0])}</span><span>📢 ${esc(G.d_cond[1])}</span></p>
          <p class="only">🎟 ${esc(G.d_friends)}</p><p class="gone"><i>${esc(G.d_sign)}</i></p>
          <div class="demo-btn two"><span>${esc(G.d_btn[0])}</span><span>${esc(G.d_btn[1])}</span></div></div>
        <div class="demo-remind only">⏰ <b>${esc(G.d_remind)}</b></div></div>
      <div id="body"><div class="skel"></div></div>
      <button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(); cat.classList.add("gold"); $("#cat", page).appendChild(cat); cat.setMood("hero");

    // Переключатель «обычный / золотой»: сам показывает превращение, потом слушается пальца.
    const demo = $("#demo", page);
    const side = (gold) => { demo.classList.toggle("golden", gold); page.querySelectorAll("[data-side]").forEach((b) => b.setAttribute("aria-selected", (b.dataset.side === "1") === gold)); cat.setMood(gold ? "win" : "hero"); };
    side(x.calm);
    const reveal = setTimeout(() => side(true), 1500); x.onLeave(() => clearTimeout(reveal));
    page.querySelectorAll("[data-side]").forEach((b) => b.addEventListener("click", () => { clearTimeout(reveal); x.haptic("select"); side(b.dataset.side === "1"); }));

    let choice = "post", busy = false, yearly = false; // yearly — показываем цены за год
    const act = async (work) => {
      if (busy) return;
      busy = true; x.mainProgress(true);
      try { await work(); } catch (e) { x.haptic("error"); x.failBox(e); }
      busy = false; x.mainProgress(false);
      if (page.isConnected) await load().catch(() => {});
    };
    async function load() { const d = await x.api("GET", "/api/premium"); if (page.isConnected) paint(d); }
    function paint(d) {
      if (yearly && !d.years.length) { yearly = false; choice = "post"; }
      const posts = d.prices.sub / d.prices.post, deal = Number.isInteger(posts) && posts > 1 ? G.best(posts) : ""; // только если это точная правда
      const MONTH = { year: "sub", inkyear: "brand" }, full = (kind) => (MONTH[kind] ? d.prices[MONTH[kind]] * 12 : 0); // сколько вышло бы помесячно
      const present = (kind) => { const months = 12 - d.prices[kind] / d.prices[MONTH[kind]]; return Number.isInteger(months) && months > 0 ? G.free_months(months) : ""; }; // тоже только точная правда
      const plan = (kind, name, text, badge = "") => `<button type="button" class="pour-row ${choice === kind ? "on" : ""}" role="radio" aria-checked="${choice === kind}" data-plan="${kind}">
          <i class="pr-mark"></i><span class="pr-name"><b>${esc(name)}</b><small>${esc(text)}</small></span><span class="pr-cost">${full(kind) > d.prices[kind] ? `<s>${full(kind)}</s>` : ""}${d.prices[kind]} <small>⭐</small></span>
          <span class="pr-more"><span>${badge ? `<i class="tag">${esc(badge)}</i>` : ""}${G.get[kind].map((t) => `<em>${ICON.check}${esc(t)}</em>`).join("")}</span></span></button>`;
      const own = d.brand.active, paid = own ? d.brand : d; // «Свои чернила» включают золотой месяц, поэтому показываем их
      const next = d.active ? [own ? "inkyear" : "year"].find((kind) => d.years.includes(kind)) : null; // год поверх того, что есть
      const link = (href, icon, name, text) => `<a class="proof" href="${href}">${icon}<span><b>${esc(name)}</b><small>${esc(text)}</small></span>${ICON.next}</a>`;
      const status = d.active ? `<div class="gold-on gilt"><div><b>${esc(own ? G.on_brand : G.on)}</b><span>${paid.until ? esc(G.until(day(paid.until))) : ""}${paid.manageable ? ` · ${esc(paid.renewing ? G.renews : G.norenew)}` : ""}</span></div></div>
          ${next ? `<button type="button" class="proof gold-year" id="toYear">${ICON.clock}<span><b>${esc(paid.yearly ? G.more_year : G.to_year)}</b><small>${esc(G.to_year_t(d.prices[next], d.prices[MONTH[next]]))}</small></span>${ICON.next}</button>` : ""}
          ${own ? link("#/brand", ICON.drop, G.brand_open, G.brand_open_t) : link("#/brand", ICON.drop, G.up, G.up_t(d.prices.brand))}${link("#/stats", ICON.star, G.stats_open, G.stats_t)}`
        : `${d.credits ? `<div class="gold-on gilt"><div><b>${esc(G.have(d.credits))}</b><span>${esc(G.have_t)}</span></div></div>` : ""}
          <div id="prices"></div>`;
      const prices = () => `${x.heading(G.choose, d.years.length ? `<div class="term" role="radiogroup">${G.term.map((t, i) => `<button type="button" role="radio" data-term="${i}" aria-checked="${!!i === yearly}">${esc(t)}</button>`).join("")}</div>` : "")}<div class="pour-list" role="radiogroup">${plan("post", G.post, G.post_t)}${yearly ? plan("year", G.year, G.year_t, present("year")) + plan("inkyear", G.brand, G.inkyear_t, present("inkyear")) : plan("sub", G.sub, G.sub_t, deal) + plan("brand", G.brand, G.brand_t)}</div>`;
      const window_ = `${x.heading(G.inside)}<div id="inside"></div>`;
      demo.hidden = d.active; // кто уже купил, тому показывать «было — стало» незачем
      $("#body", page).innerHTML = `${d.active ? status + window_ : window_ + status}
        <p class="gold-free">${ICON.shield}<span>${esc(G.free)}</span></p>
        <div class="faq">${[...(d.years.length || paid.yearly ? [G.year_q] : []), ...G.faq].map(([q, a]) => `<details><summary>${esc(q)}${ICON.plus}</summary><p>${esc(a)}</p></details>`).join("")}</div>
        ${d.payments.length ? `${x.heading(G.history)}<div class="card">${d.payments.map((p) => `<div class="row"><div class="title">${esc(G.kind[p.kind])}<small>${esc(x.fmtShort(new Date(p.date)))} · ${p.stars ? `${p.stars} ⭐` : esc(G.present)}</small></div>
          ${["post", "gifts"].includes(p.kind) && p.status === "paid" && p.stars ? `<button type="button" class="btn sm ghost" data-refund="${p.id}" data-kind="${p.kind}">${esc(G.refund)}</button>` : ["post", "gifts"].includes(p.kind) || p.status === "refunded" ? `<span class="meta">${esc(G.status[p.status])}</span>` : ""}</div>`).join("")}</div>` : ""}
        ${paid.manageable ? `<button type="button" class="btn ghost block renew" id="renew">${esc(paid.renewing ? G.off : G.back_on)}</button>` : ""}
        <p class="hint center"><a href="terms.html" target="_blank" rel="noopener">${esc(G.terms)}</a></p>${x.CARE.line()}`;
      inside($("#inside", page));
      const purchase = () => act(async () => { if (await x.buy(choice)) celebrate(); });
      const toYear = $("#toYear", page);
      if (toYear) toYear.addEventListener("click", async () => {
        x.haptic(); if (await x.confirmBox(G.year_ask(d.prices[next], paid.until ? day(paid.until) : "", paid.renewing))) act(async () => { if (await x.buy(next)) celebrate(); });
      });
      const button = () => {
        if (d.active || (d.credits && choice === "post")) x.setMain(G.make, () => x.navigate("#/new"), true);
        else x.setMain(G[`buy_${choice}`](d.prices[choice]), purchase, true);
      };
      function drawPrices() {
        const box = $("#prices", page); if (!box) return;
        box.innerHTML = prices();
        box.querySelectorAll("[data-term]").forEach((b) => b.addEventListener("click", () => {
          if ((b.dataset.term === "1") === yearly) return;
          yearly = !yearly; choice = { sub: "year", brand: "inkyear", year: "sub", inkyear: "brand" }[choice] || choice; x.haptic("select"); drawPrices(); button();
        }));
        box.querySelectorAll("[data-plan]").forEach((b) => b.addEventListener("click", () => {
          choice = b.dataset.plan; x.haptic("select"); button();
          box.querySelectorAll("[data-plan]").forEach((o) => { const on = o === b; o.classList.toggle("on", on); o.setAttribute("aria-checked", on); });
        }));
      }
      drawPrices(); button();
      page.querySelectorAll("[data-refund]").forEach((b) => b.addEventListener("click", async () => {
        if (await x.confirmBox(b.dataset.kind === "gifts" ? G.refund_gifts : G.refund_ask)) act(async () => { await x.api("POST", `/api/premium/refund/${b.dataset.refund}`); x.API.me = await x.api("GET", "/api/me"); x.haptic("success"); x.toast(G.refunded); });
      }));
      const renew = $("#renew", page);
      if (renew) renew.addEventListener("click", async () => {
        if (paid.renewing && !(await x.confirmBox(G.off_ask))) return;
        act(() => x.api("POST", `/api/premium/renewal/${paid.renewing ? "off" : "on"}?kind=${own ? "brand" : "sub"}`));
      });
    }
    await load().catch((e) => { $("#body", page).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; cat.setMood("sad"); });
  }

  // ================================================================ подарочная ссылка
  async function pagePresent(code) {
    goldroom();
    const F = G.gf, url = `/api/presents/${code}`;
    const page = x.mount(`<div class="pour" aria-hidden="true"><i></i>${decor("drips")}</div>
      <header class="scene gold-head present-head"><div class="scene-txt"><div class="scene-kick">${esc(F.kick)}</div><h1 class="gilt-text" id="presentTitle">${esc(F.title)}</h1></div><div id="cat"></div></header>
      <div id="body"><div class="skel" style="height:190px"></div></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(); cat.classList.add("gold"); $("#cat", page).appendChild(cat); cat.setMood("wave");
    let busy = false, d = null;
    const go = () => (d.channels ? x.setMain(F.make, () => x.navigate("#/new"), true) : x.setMain(F.chan, () => x.navigate("#/channels"), true));
    function draw(fresh) {
      const ready = d.state === "ready", mine = d.state === "mine" && !d.used, title = ready ? F.title : mine ? F.mine : d.state === "mine" ? F.ticket : F[d.state];
      $("#presentTitle", page).textContent = title; cat.setMood(ready || mine ? "win" : d.state === "over" ? "sad" : "hero");
      const ticket = `<div class="present ${mine ? "taken" : ""} ${fresh ? "fresh" : ""}"><div class="present-main">${decor("splat2")}<b>${esc(F.ticket)}</b><span>${esc(mine ? F.mine_t : F.instead(x.API.me.prices.post))}</span></div><div class="present-stub">${decor("paw")}</div></div>`;
      $("#body", page).innerHTML = `${d.preview ? `<p class="present-note">${ICON.hide}<span>${esc(F.preview)}</span></p>` : ""}${ready || mine ? ticket : `<p class="present-say">${esc(d.state === "mine" ? F.used(x.API.me.prices.post) : F[`${d.state}_t`])}</p>${x.heading(G.inside)}<div id="inside"></div>`}
        ${ready ? `<ul class="lock-list present-list">${F.what.map((t) => `<li>${ICON.check}${esc(t)}</li>`).join("")}</ul><p class="hint center">${esc(F.note)}</p>` : ""}
        ${mine ? `<ol class="way present-way">${F.steps.slice(d.channels ? 1 : 0).map(([a, b]) => `<li><b>${esc(a)}</b><small>${esc(b)}</small></li>`).join("")}</ol>` : ""}`;
      if (!ready && !mine) inside($("#inside", page));
      if (ready) x.setMain(F.take, take, true); else if (d.state === "over") x.setMain(F.home, () => x.navigate("#/"), true); else go();
    }
    async function take() {
      if (busy) return;
      busy = true; x.mainProgress(true);
      try {
        const res = await x.api("POST", url); d = res;
        if (d.state === "mine") { draw(true); celebrate(); if (!d.preview) x.API.me = await x.api("GET", "/api/me").catch(() => x.API.me); } else { x.haptic("warning"); draw(); }
      } catch (e) { x.haptic("error"); x.failBox(e); }
      busy = false; x.mainProgress(false);
    }
    try { d = await x.api("GET", url); if (page.isConnected) draw(); }
    catch (e) { cat.setMood("sad"); $("#presentTitle", page).textContent = F.lost; $("#body", page).innerHTML = `<p class="present-say">${esc(x.explain(e))}</p>${x.heading(G.inside)}<div id="inside"></div>`; inside($("#inside", page)); x.setMain(F.home, () => x.navigate("#/"), true); }
  }

  // ================================================================ анализ
  function heatmap(heat) {
    const grid = heat.map((row) => Array.from({ length: 12 }, (_, i) => row[i * 2] + row[i * 2 + 1]));
    const max = Math.max(1, ...grid.flat()); let best = [0, 0];
    grid.forEach((row, d) => row.forEach((n, h) => { if (n > grid[best[0]][best[1]]) best = [d, h]; }));
    const html = `<div class="heat" role="img" aria-label="${esc(G.heat_best(weekday(best[0], "long"), span2(best[1] * 2)))}">${grid.map((row, d) => `<span>${esc(weekday(d))}</span>${row.map((n, h) => `<i data-n="${n}" data-at="${esc(weekday(d))}, ${span2(h * 2)}" class="${d === best[0] && h === best[1] && n ? "top" : ""}" style="--o:${n ? (0.16 + 0.84 * n / max).toFixed(2) : 0}"></i>`).join("")}`).join("")}
      <span></span>${["00", "", "", "06", "", "", "12", "", "", "18", "", ""].map((t) => `<small>${t}</small>`).join("")}</div>`;
    return { html, day: weekday(best[0], "long"), hours: span2(best[1] * 2), max: grid[best[0]][best[1]] };
  }
  function bindHeat(box, say) {
    box.querySelectorAll(".heat i").forEach((cell) => cell.addEventListener("click", () => {
      x.haptic("select"); box.querySelectorAll(".heat i").forEach((c) => c.classList.toggle("on", c === cell)); say.textContent = `${cell.dataset.at}: ${cell.dataset.n}`;
    }));
  }
  const inviters = (top) => `<div class="card">${top.map((p, i) => `<div class="row"><div class="avatar ${i ? "" : "fill"}">${i + 1}</div><div class="title">${p.username ? "@" + esc(p.username) : `ID ${p.user_id}`}</div><b class="count">+${p.count}</b></div>`).join("")}</div>`;

  // Выводы: только то, что следует из чисел, и не больше четырёх.
  function conclusions(d, g, heat, total, week) {
    if (d.participants < 10) return [G.few];
    const out = [], days = (new Date(g.end_at) - new Date(g.created_at)) / 864e5, first = pct(d.first_day, d.participants), drop = pct(d.opened - d.ready, d.opened);
    if (total >= 5 && week[0]) { const p = pct(week[1], week[0]); if (p >= 70) out.push(G.s_stay_hi(p)); else if (p < 55) out.push(G.s_stay_lo(p)); }
    if (d.past.count >= 2 && d.past.participants) { const diff = Math.round((d.participants / d.past.participants - 1) * 100); if (diff >= 15) out.push(G.s_more(diff)); else if (diff <= -15 && g.status !== "active") out.push(G.s_less(-diff)); }
    if (d.opened >= 10 && drop >= 35) out.push(G.s_drop(drop));
    if (d.friends.invited && pct(d.friends.invited, d.participants) >= 5) out.push(G.s_friends(pct(d.friends.invited, d.participants)));
    if (heat.max >= 3) out.push(G.s_time(heat.day, heat.hours));
    if (days > 2.5 && first >= 75 && g.status !== "active") out.push(G.s_first(first));
    return out.length ? out.slice(0, 4) : [G.few];
  }

  function lockedInsight(box, onOpen) {
    const me = x.API.me, have = me.premium || me.credits;
    box.innerHTML = `<div class="gold-lock">${decor("splat2")}<div class="art-stats" aria-hidden="true"><div class="art-bars">${[26, 38, 31, 55, 49, 72, 94].map((h) => `<i style="height:${h}%"></i>`).join("")}</div><div><b>82%</b><small>${esc(G.st_stay)}</small><em>${esc(G.sample)}</em></div></div>
      <h2 class="gilt-text">${esc(G.t_locked)}</h2><p>${esc(G.t_locked_t)}</p><ul class="lock-list">${G.lock.map((c) => `<li>${ICON.check}${esc(c)}</li>`).join("")}</ul>
      <button type="button" class="btn block gilt" id="unlock">${esc(me.premium ? G.open_sub : have ? G.open_have : G.open(me.prices.post))}</button><a class="more-gold" href="#/gold">${esc(G.name)} ${ICON.next}</a></div>`;
    $("#unlock", box).addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try { if (have || await x.buy("post")) { await onOpen(); celebrate(); return; } } catch (err) { x.haptic("error"); x.failBox(err); }
      if (box.isConnected) lockedInsight(box, onOpen);
    });
  }

  async function insight(box, g) {
    let d;
    try { d = await x.api("GET", `/api/giveaways/${g.id}/insight?tz=${new Date().getTimezoneOffset()}`); }
    catch (e) { box.innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; return; }
    if (!box.isConnected) return;
    const total = d.channels.reduce((sum, c) => sum + c.gained, 0), top = Math.max(1, ...d.channels.map((c) => c.gained));
    const stage = (key) => d.channels.reduce(([a, b], c) => { const s = c.stages[key] || [0, 0]; return [a + s[0], b + s[1]]; }, [0, 0]);
    const known = [1, 7, 30].filter((k) => stage(k)[0]), last = known[known.length - 1], week = stage(7)[0] ? stage(7) : last ? stage(last) : [0, 0];
    const heat = heatmap(d.heat), a = d.audience, langs = Object.entries(a.langs), langMax = Math.max(1, ...langs.map((l) => l[1]));
    const langName = (code) => { try { const n = new Intl.DisplayNames([LANG], { type: "language" }).of(code); return n[0].toUpperCase() + n.slice(1); } catch (e) { return code; } };
    const part = (title, body, aside) => `<div class="section">${x.heading(title, aside)}${body}</div>`;
    box.innerHTML = `${d.partial ? `<p class="hint" style="margin:0 0 14px">${esc(G.partial)}</p>` : ""}
      <div class="gold-sum section"><h2>${decor("paw")}${esc(G.sum)}</h2><ul>${conclusions(d, g, heat, total, week).map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>
      <div class="card pad section"><div class="big-new"><b class="gilt-text">+${total}</b><span>${esc(G.new_subs)}<small>${esc(G.new_subs_t)}</small></span></div>
        ${total ? d.channels.map((c) => `<div class="gain"><div><span>${esc(c.title)}</span><b>+${c.gained}</b></div>${bar(c.gained, top)}</div>`).join("") : `<p class="hint">${esc(G.none)}</p>`}
        ${total && known.length ? `<div class="stages"><span>${esc(G.stay)}</span>${[1, 7, 30].map((k) => { const s = stage(k); return `<div class="${s[0] ? "" : "wait"}"><b>${s[0] ? pct(s[1], s[0]) + "%" : "…"}</b><small>${esc(G.days[k])}</small><i style="--h:${s[0] ? pct(s[1], s[0]) : 0}%"></i></div>`; }).join("")}</div>` : ""}
        ${total && d.next_check ? `<p class="hint">${esc(G.next_check(day(d.next_check)))}</p>` : ""}</div>
      ${total ? part(G.cost, `<div class="cost"><input class="field" id="cost" type="number" inputmode="decimal" min="0" placeholder="${esc(G.cost_ph)}"><div><b id="costNew">—</b><small>${esc(G.cost_new)}</small></div><div><b id="costStay">—</b><small>${esc(G.cost_stay)}</small></div></div><p class="hint">${esc(G.cost_hint)}</p>`) : ""}
      ${d.opened ? part(G.funnel, `<div class="funnel">${[d.opened, d.ready, d.joined].map((n, i) => `<div><span>${esc(G.f[i])}</span>${bar(n, d.opened)}<b>${n}<small>${i ? pct(n, d.opened) + "%" : ""}</small></b></div>`).join("")}</div>
        <p class="hint">${[d.median_sec ? G.median(duration(d.median_sec)) : "", d.blocked ? G.blocked(d.blocked) : ""].filter(Boolean).map(esc).join(" ")}</p>`) : ""}
      ${heat.max ? part(G.heat, `<div class="card pad"><p class="hours-say" id="heatSay" aria-live="polite">${esc(G.heat_best(heat.day, heat.hours))}</p>${heat.html}</div>`) : ""}
      ${d.participants ? part(G.aud, `<div class="aud">${[[a.tg_premium, G.a_prem, d.joined], [a.returning, G.a_back, d.participants], [a.named, G.a_name, d.participants]].filter((r) => r[0] !== null && r[2]).map(([n, t, of]) => `<div><b>${pct(n, of)}%</b><span>${esc(t)}</span></div>`).join("")}</div>
        ${langs.length > 1 ? `<p class="aud-title">${esc(G.langs)}</p><div class="funnel">${langs.slice(0, 5).map(([code, n]) => `<div><span>${esc(langName(code))}</span>${bar(n, langMax)}<b>${n}</b></div>`).join("")}</div>` : ""}`) : ""}
      ${d.friends.on ? part(G.fr, `<div class="big-new"><b class="gilt-text">${d.friends.invited}</b><span>${esc(G.fr_n)}<small>${pct(d.friends.invited, d.participants)}%</small></span></div>${d.friends.top.length ? inviters(d.friends.top) : ""}`) : ""}
      ${d.past.count ? part(G.vs, `<div class="funnel">${[[G.vs_now, d.participants], [G.vs_avg, d.past.participants]].map(([t, n]) => `<div><span>${esc(t)}</span>${bar(n, Math.max(d.participants, d.past.participants))}<b>${n}</b></div>`).join("")}</div>`) : ""}
      <button type="button" class="proof" id="export">${ICON.doc}<span><b>${esc(G.export)}</b><small>${esc(G.export_t)}</small></span>${ICON.next}</button>`;
    const say = $("#heatSay", box); if (say) bindHeat(box, say);
    const cost = $("#cost", box);
    if (cost) {
      const key = `kl_cost_${g.id}`, share = week[0] ? week[1] / week[0] : null;
      const count = () => { const v = parseFloat(String(cost.value).replace(",", ".")); $("#costNew", box).textContent = v > 0 ? num(v / total) : "—"; $("#costStay", box).textContent = v > 0 && share ? num(v / (total * share)) : "—"; };
      try { cost.value = localStorage.getItem(key) || ""; } catch (e) {}
      cost.addEventListener("input", () => { try { localStorage.setItem(key, cost.value); } catch (e) {} count(); }); count();
    }
    $("#export", box).addEventListener("click", async (e) => {
      const b = e.currentTarget; b.disabled = true;
      try { await x.api("POST", `/api/giveaways/${g.id}/export`); x.haptic("success"); x.toast(G.exported); } catch (err) { x.haptic("error"); x.failBox(err); }
      b.disabled = false;
    });
  }

  // ================================================================ общая статистика
  async function pageStats() {
    const page = x.mount(`<h1 class="pagetitle">${esc(G.stats_open)}${decor("stroke", "golden")}</h1><div id="body"><div class="skel"></div><div class="skel"></div></div>`);
    let d;
    try { d = await x.api("GET", `/api/stats?tz=${new Date().getTimezoneOffset()}`); }
    catch (e) {
      if (e.status !== 402) { $("#body", page).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; return; }
      $("#body", page).innerHTML = `<div class="nothing">${decor("splat2")}<div id="cat"></div><b>${esc(G.st_locked)}</b><p>${esc(G.p.stats[1])}</p><a class="btn gilt" href="#/gold">${esc(G.name)}</a></div>`;
      const cat = x.klyaksa(); cat.classList.add("gold"); $("#cat", page).appendChild(cat); cat.setMood("hero"); return;
    }
    if (!d.participants) { $("#body", page).innerHTML = `<div class="nothing">${decor("splat2")}<div id="cat"></div><p>${esc(G.st_empty)}</p></div>`; const cat = x.klyaksa(); cat.classList.add("gold"); $("#cat", page).appendChild(cat); cat.setMood("wave"); return; }
    const heat = heatmap(d.heat), max = Math.max(1, ...d.rows.map((r) => r.participants));
    $("#body", page).innerHTML = `<div class="gold-on gilt big"><div><b>${num(d.people)}</b><span>${esc(G.st_people)}</span></div><div><b>+${num(d.gained)}</b><span>${esc(G.st_gained)}</span></div>${d.checked ? `<div><b>${pct(d.stayed, d.checked)}%</b><span>${esc(G.st_stay)}</span></div>` : `<div><b>${num(d.participants)}</b><span>${esc(G.st_joins)}</span></div>`}</div>
      <div class="section">${x.heading(G.st_each)}<div class="st-rows">${d.rows.map((r) => `<a href="#/g/${r.id}"><span>${esc(r.title)}${r.active ? `<i>${esc(G.st_running)}</i>` : ""}</span>${bar(r.participants, max)}<b>${r.participants}<small>${r.gained ? "+" + r.gained : ""}</small></b></a>`).join("")}</div></div>
      <div class="section">${x.heading(G.heat)}<div class="card pad"><p class="hours-say" id="heatSay" aria-live="polite">${esc(G.heat_best(heat.day, heat.hours))}</p>${heat.html}</div></div>
      ${d.loyal.length ? `<div class="section">${x.heading(G.st_loyal)}<div class="card">${d.loyal.map((p, i) => `<div class="row"><div class="avatar ${i ? "" : "fill"}">${i + 1}</div><div class="title">${p.username ? "@" + esc(p.username) : `ID ${p.user_id}`}</div><span class="meta">${esc(G.st_loyal_n(p.count))}</span></div>`).join("")}</div></div>` : ""}${x.paws}`;
    bindHeat(page, $("#heatSay", page));
  }

  // Билеты за друзей на странице участия.
  function friendsHtml(g) {
    const have = 1 + g.friends.tickets.length, max = 1 + g.friends.max;
    return `<div class="friends section"><div class="friends-row" aria-hidden="true">${Array.from({ length: max }, (_, i) => `<i class="${i < have ? "on" : ""}">${i < have ? decor("paw") : "+1"}</i>`).join("")}</div>
      <b>${esc(G.fr_title(have, max))}</b><p>${esc(have >= max ? G.fr_full : G.fr_text)}</p><button type="button" class="btn block gilt" id="invite">${esc(G.fr_share)}</button></div>`;
  }

  return { G, pageGold, pagePresent, pageStats, insight, lockedInsight, friendsHtml };
};
