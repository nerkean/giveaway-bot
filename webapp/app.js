/* Клякса · Mini App: главная, создание, страница розыгрыша, каналы.
 *
 * Данные берутся из API бота (/api/*), каждый запрос подписан initData Telegram.
 * Если API недоступен (страница открыта с GitHub Pages), работает только создание
 * розыгрыша по-старому: параметры приходят в ?d=, а форма уходит боту через sendData.
 */
(() => {
  "use strict";
  const tg = window.Telegram && window.Telegram.WebApp;
  const inTelegram = !!(tg && tg.initData);
  const $ = (sel, root = document) => root.querySelector(sel);
  const app = $("#app");
  const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const pad = (n) => String(n).padStart(2, "0");
  const MAX_PAYLOAD_BYTES = 4096;
  const MAX_PHOTO = 10 * 1024 * 1024;

  // ---------------------------------------------------------------- параметры старого режима (?d=)
  function decodeLegacy() {
    const raw = new URLSearchParams(location.search).get("d");
    if (!raw) return null;
    try {
      let s = raw.replace(/-/g, "+").replace(/_/g, "/");
      while (s.length % 4) s += "=";
      return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s), (c) => c.charCodeAt(0))));
    } catch (e) { return null; }
  }
  const legacy = decodeLegacy();

  // ---------------------------------------------------------------- язык
  const tgUser = tg && tg.initDataUnsafe && tg.initDataUnsafe.user;
  const tgLang = (tgUser && tgUser.language_code) || navigator.language || "en";
  const LANG = (legacy && legacy.lg) || (/^(ru|uk|be|kk)/i.test(tgLang) ? "ru" : "en");
  const I18N = {
    ru: {
      brand: "Клякса", channels: "Каналы", back: "Назад",
      hello: (n) => `Привет${n ? ", " + n : ""}!`,
      hello_active: (k) => k ? `${k} ${plural(k, "розыгрыш идёт", "розыгрыша идут", "розыгрышей идут")}, я слежу` : "Тихо тут. Запустим розыгрыш?",
      pm_title: "Premium", pm_say: "Для тех, кому важен результат", pm_say_on: "Premium включён. Мур!", pm_one: "Один розыгрыш", pm_month: "Месяц", pm_month_t: "все розыгрыши, продлевается само",
      pm_one_t: "разовая оплата", pm_buy: "Купить", pm_have: (n) => `Куплено и ждёт: ${n}`, pm_what: "Что внутри", pm_free: "Защита от твинков и проверка честности бесплатны для всех.",
      pm_list: [["Любое число каналов", "без Premium — до 2"], ["Пост без подписи бота", "только твой текст"], ["Подробный анализ", "сколько подписчиков пришло и осталось"]],
      pm_until: (d) => `Действует до ${d}`, pm_renews: "Продлится само", pm_norenew: "Продление отключено", pm_off: "Отключить продление", pm_on: "Включить продление", pm_off_ask: "Отключить продление? Premium доработает оплаченные дни.",
      pm_history: "Покупки", pm_refund: "Вернуть", pm_refund_ask: "Вернуть звёзды за неиспользованный премиум-пост?", pm_refunded: "Звёзды возвращены", pm_kind: { post: "Премиум-пост", sub: "Подписка" },
      pm_status: { paid: "ждёт", held: "проверяю", used: "использован", refunded: "возвращён" }, pm_paid: "Оплачено. Мур!", pm_wait: "Telegram ещё подтверждает оплату. Загляни сюда через минуту, звёзды не пропадут.",
      pm_failed: "Оплата не прошла. Звёзды не списаны.", pm_old: "Обнови Telegram: эта версия не умеет платить звёздами.", pm_terms: "Условия и возврат", pm_home: "Сколько подписчиков принёс розыгрыш?",
      plan: "Тариф", plan_free: "Обычный", plan_free_t: (n) => `до ${n} каналов, с подписью бота`, plan_free_p: "бесплатно", plan_pm: "Премиум", plan_pm_t: "любое число каналов, без подписи, с анализом", plan_have: "оплачен",
      plan_pay: (n) => `Оплатить ${n} ⭐ и опубликовать`, plan_ask: (l, p) => `Обычный пост: до ${l} каналов. Сделать премиум-пост за ${p} ⭐? Платить нужно только при публикации.`, plan_ask_have: (l) => `Обычный пост: до ${l} каналов. Использовать твой премиум-пост?`, plan_toomany: (l) => `Для обычного поста оставь не больше ${l} каналов`,
      t_insight: "Анализ", in_new: "новых подписок", in_new_t: "Столько раз подписались ради участия", in_stay: (a, b) => `осталось ${a} из ${b}`, in_due: (d) => `Сколько останется, посчитаю ${d}.`, in_none: "Все участники уже были подписаны.",
      in_funnel: "От просмотра до участия", in_opened: "Открыли", in_joined: "Участвуют", in_hours: "Когда вступают", in_best: (a, b) => `Чаще всего с ${a} до ${b}`, in_partial: "Этот розыгрыш вышел до появления анализа, поэтому часть данных не записана.",
      in_locked: "Узнай, сколько новых подписчиков принёс розыгрыш, сколько осталось через неделю и когда люди вступают чаще.", in_open: (n) => `Открыть анализ за ${n} ⭐`, in_open_have: "Открыть за премиум-пост", in_open_sub: "Открыть анализ",
      week_title: "Участники за неделю", week_total: "за 7 дней", week_empty: "За эту неделю новых участников нет", today: "сегодня",
      ideas_title: "Быстрый старт", my_title: "Ты участвуешь", my_won: "победа", my_lost: "не в этот раз",
      tip_title: "Совет Кляксы", tip_next: "Ещё совет",
      tips: ["Перед выбором победителя я ещё раз проверяю подписки. Кто отписался, приз не получит.",
        "Победитель молчит? Открой завершённый розыгрыш и нажми «Переиграть»: выберу другого.",
        "Понравился прошлый розыгрыш? Открой его и нажми «Повторить»: всё заполню за тебя.",
        "Напиши в посте, как победитель получит приз. Меньше вопросов в личке.",
        "Участник может попросить меня написать ему об итогах, и он точно их не пропустит.",
        "Ошибка в посте? Нажми «Изменить» на странице розыгрыша: поправлю прямо в канале."],
      tpl: [
        { k: "flash", n: "Молния", d: "1 победитель · 1 час", w: 1, h: 1, t: "⚡ <b>Розыгрыш-молния!</b>\n\nПриз: …\n\nИтоги уже через час. Жми «Участвовать»!" },
        { k: "day", n: "Приз дня", d: "1 победитель · сутки", w: 1, h: 24, t: "🎁 <b>Приз дня</b>\n\nРазыгрываем: …\n\nПодпишись и жми «Участвовать». Итоги завтра!" },
        { k: "three", n: "Три везунчика", d: "3 победителя · 3 дня", w: 3, h: 72, t: "🏆 <b>Три приза, три победителя!</b>\n\n1. …\n2. …\n3. …\n\nЖми «Участвовать» и зови друзей." },
        { k: "big", n: "Большой розыгрыш", d: "5 победителей · неделя", w: 5, h: 168, t: "🎉 <b>Большой розыгрыш!</b>\n\nГлавный приз: …\nЕщё четырём победителям: …\n\nИтоги через неделю. Удачи!" }],
      repeat: "Повторить", photo_reused: "Фото из прошлого розыгрыша", repeat_fail: "Не смогла открыть прошлый розыгрыш",
      drum_wait: "Мешаю имена…", drawing: "Подвожу итоги…", data_link: "Какие данные я храню", data_del: "Удалить мои данные", data_ask: "Удалить профиль, каналы, розыгрыши и участие, в том числе выигрыши? Вернуть это нельзя.", data_done: "Готово, я всё забыла", drum_one: "Победитель", drum_many: "Победители", drum_none: "Победителей нет: условия никто не выполнил", drum_ok: "Мур, отлично!",
      j_ticket: "Твой билет", a_verify: "Проверка", j_verify: "Проверить честность", j_fair: "Победителя определит публичный маяк случайности. После итогов любой сможет пересчитать результат.",
      j_invite: "Позвать друзей", j_invite_text: "Смотри, тут розыгрыш. Я уже участвую!", j_notify: "Сообщить об итогах", j_notify_on: "Напишу тебе об итогах", j_no_access: "Без разрешения я не смогу тебе написать.",
      next_up: "Ближайшие итоги", others: "Ещё идут", done_title: "Завершённые", people_total: "Участников всего",
      steps: ["Пост", "Условия", "Итоги", "Проверка"], next: "Дальше",
      say_step: ["Что разыгрываем?", "Кто сможет участвовать?", "Сколько победителей и когда итоги?", "Всё верно? Тогда публикую!"],
      say_step_legacy: "Всё верно? Тогда отправляй!", say_ok: "Отлично, идём дальше!", say_fix: "Ой, тут кое-чего не хватает",
      t_overview: "Обзор", t_guard: "Защита", a_post: "Пост", finished_title: "Итоги подведены", cancelled_title: "Розыгрыш отменён",
      show_all: "Показать полностью", ch_say: (n) => n ? `${n} ${plural(n, "канал", "канала", "каналов")} под моей лапой` : "Куда будем публиковать?",
      ch_add: "Подключить", ch_new: "Есть новый канал!",
      stat_active: "Активных", stat_people: "Участников", stat_done: "Завершено", stat_winners: "Победителей", stat_channels: "Каналов",
      tab_active: "Активные", tab_done: "Завершённые",
      empty_active: "Здесь появятся идущие розыгрыши.", empty_done: "Завершённых пока нет.",
      new_giveaway: "Новый розыгрыш", create_btn: "＋ Новый розыгрыш",
      no_channels_title: "Сначала подключи канал", no_channels_text: "Добавь меня админом в канал — это одно касание.",
      left: "осталось", ends_in: "До итогов", ended: "Итоги подведены", cancelled: "Отменён",
      st_active: "идёт", st_finished: "завершён", st_cancelled: "отменён",
      people: (n) => plural(n, "участник", "участника", "участников"), winners_n: "победителей",
      d: "д",
      // создание
      sub: "Заполни форму — я покажу, как будет выглядеть пост.",
      sec_channel: "Канал публикации", sec_text: "Текст поста", sec_required: "Обязательная подписка",
      sec_winners: "Победители", sec_end: "Подведение итогов", sec_preview: "Так будет выглядеть пост",
      tb_b: "Ж", tb_i: "К", tb_u: "Ч", tb_s: "З", tb_spoiler: "Спойлер", tb_link: "Ссылка",
      text_ph: "Например: Разыгрываем 3 подписки Premium! 🎉\n\nВыдели слово и нажми Ж, чтобы сделать его жирным.",
      photo_add: "Добавить фото", photo_hint: "Из галереи телефона", photo_wait: "Готовлю картинку…", photo_remove: "Убрать",
      photo_legacy: "Фото можно прислать боту после этого шага",
      count: "Количество", tz_hint: "Время в твоём часовом поясе, бот хранит его в UTC.",
      join_btn: "Участвовать (0)", publish: "Опубликовать", continue: "Продолжить",
      limit_of: (n, l) => `${n} из ${l}`, premium: "Premium · без лимита",
      limit_alert: (l) => `В бесплатном режиме можно выбрать не более ${l} каналов.`,
      link_label: "ссылка", quick: ["+1 час", "+24 часа", "+3 дня", "+7 дней"],
      err_channel: "Сначала подключи канал.", err_text: "Введи текст поста.", err_long: (l) => `Текст длиннее ${l} символов.`,
      err_required: "Выбери хотя бы один канал для подписки.", err_past: "Время окончания должно быть в будущем.",
      err_far: "Розыгрыш не может длиться больше года.", err_bytes: "Текст слишком длинный — сократи его.",
      err_photo_type: "Не смогла открыть этот файл. Попробуй JPG или PNG.", err_photo_size: "Картинка больше 10 МБ.",
      ph_text: "Текст поста…", conditions: "📢 <b>Условие участия</b> — подписка на:",
      winners: "🏆 Победителей:", ends: "⏰ Итоги:", ends_short: "Итоги:",
      signature: (b) => `Розыгрыш создан через @${b}`,
      demo: "Демо-режим: страница открыта не из Telegram, данные никуда не отправятся.",
      demo_sent: "Демо-режим: данные сформированы, но не отправлены.\n",
      demo_channels: ["Мой канал", "Канал партнёра", "Новости проекта"],
      say: { wave: "Привет! Начнём с текста поста?", check: "Так-так, смотрю…", hero: "Хорошо идём. Что дальше?",
             win: "Красота! Жми «Опубликовать» внизу", sad: "Ой, кое-что не так — смотри ниже", sending: "Публикую…" },
      published: "Опубликовано!",
      // страница розыгрыша
      open_post: "Открыть пост", edit: "Изменить", finish_now: "Завершить", cancel_gw: "Отменить",
      confirm_finish: "Завершить розыгрыш сейчас и выбрать победителей?", confirm_cancel: "Отменить розыгрыш без выбора победителей?",
      confirm_reroll: (n) => `Заменить победителя ${n}? Он выбывает из розыгрыша.`,
      reroll: "Переиграть", sec_dynamics: "Динамика участников", sec_winners_list: "Победители", sec_people: "Участники",
      sec_post: "Текст поста", search_ph: "Поиск по @username или ID", load_more: "Показать ещё", nobody: "Пока никого нет.",
      nobody_found: "Никого не нашлось.", winner: "победитель",
      edit_title: "Изменить розыгрыш", save: "Сохранить", saved: "Сохранено, пост обновлён",
      finished_toast: "Итоги подведены!", cancelled_toast: "Розыгрыш отменён", rerolled_toast: "Победитель переигран",
      say_gw: { active: "Слежу за участниками", win: "Тянула честно, лапой клянусь!", sad: "Этот розыгрыш не состоялся." },
      // каналы
      ch_sub: "Каналы, где можно проводить розыгрыши и требовать подписку.",
      connect: "⚡ Подключить канал в одно касание",
      connect_hint: "Telegram покажет твои каналы и выдаст мне права. Как только подключу, канал появится здесь.",
      connect_alt: "Канал не появился?", connect_chat: "Подключить через чат", pick_sent: "Кнопка выбора ждёт в чате",
      remove: "Отключить", confirm_remove: (t) => `Отключить канал «${t}»?`, removed: "Канал отключён",
      no_channels: "Подключённых каналов пока нет.",
      // участие
      j_loading: "Смотрю, что за розыгрыш…", j_need: "Подпишись на каналы, и я тебя запишу.", j_ready: "Всё выполнено! Жми «Участвовать».",
      j_joined: "Ты в игре! Держу лапки.", j_won: "Ты победил! Организатор скоро напишет.", j_lost: "В этот раз не повезло. Лапу на удачу!",
      j_closed: "Приём участников закрыт.", j_cancelled: "Организатор отменил розыгрыш.", j_removed: "Организатор исключил тебя из розыгрыша.",
      j_conditions: "Условия", j_subscribe: "Подписаться", j_unknown: "не проверить", j_btn: "Участвовать", j_check: "Проверить подписку", j_close: "Закрыть",
      j_still: "Подписки пока не вижу", j_nowinners: "Победителей нет.", j_you: "это ты",
      j_guard: "Один человек — одно участие. Клякса проверяет, что с этого устройства не участвует другой аккаунт.", j_privacy: "Какие данные нужны",
      ch_title: "Ты точно не бот?", ch_hint: "Нажми на нужную картинку",
      ch_mood: { wave: "Найди Кляксу, которая машет одной лапкой", hero: "Найди Кляксу, которая просто сидит", check: "Найди Кляксу с лупой",
                 win: "Найди Кляксу, которая подняла обе лапки", sad: "Найди грустную Кляксу" },
      // защита
      sec_guard: "Защита от твинков", guard: { off: "Выкл", standard: "Обычная", strict: "Строгая" },
      guard_hint: { off: "Участвовать может любой аккаунт, выполнивший условия.",
        standard: "Второй аккаунт с того же устройства не пройдёт. Похожие устройства в одной сети я отмечу, а решишь ты.",
        strict: "Не пройдут и просто похожие устройства в одной сети. Может отсеять честных людей, например семью с одинаковыми телефонами." },
      g_blocked: "Не прошли защиту", g_flagged: "Похожи на другой аккаунт", g_none: "Подозрительных нет.",
      g_reason: { device: "то же устройство, что у", similar: "похожее устройство и та же сеть, что у", owner: "исключён тобой" },
      g_allow: "Допустить", g_allowed: "допущен", g_exclude: "Исключить", g_flag: "похож",
      g_confirm_exclude: (n) => `Исключить ${n} из розыгрыша?`, g_allow_toast: "Теперь может участвовать", g_exclude_toast: "Участник исключён",
      offline_title: "Нет связи с ботом", offline_text: "Открой приложение кнопкой в чате с ботом.", retry: "Повторить",
    },
    en: {
      brand: "Klyaksa", channels: "Channels", back: "Back",
      hello: (n) => `Hi${n ? ", " + n : ""}!`,
      hello_active: (k) => k ? `${k} giveaway${k === 1 ? "" : "s"} running, I'm watching` : "It's quiet here. Shall we start a giveaway?",
      pm_title: "Premium", pm_say: "For those who care about results", pm_say_on: "Premium is on. Purr!", pm_one: "One giveaway", pm_month: "A month", pm_month_t: "all giveaways, renews by itself",
      pm_one_t: "one-time payment", pm_buy: "Buy", pm_have: (n) => `Bought and waiting: ${n}`, pm_what: "What's inside", pm_free: "Alt protection and the fairness check are free for everyone.",
      pm_list: [["Any number of channels", "up to 2 without Premium"], ["No bot signature", "just your text"], ["Detailed analysis", "how many subscribers came and stayed"]],
      pm_until: (d) => `Active until ${d}`, pm_renews: "Renews by itself", pm_norenew: "Renewal is off", pm_off: "Turn renewal off", pm_on: "Turn renewal on", pm_off_ask: "Turn renewal off? Premium stays until the paid days end.",
      pm_history: "Purchases", pm_refund: "Refund", pm_refund_ask: "Get the stars back for the unused premium post?", pm_refunded: "Stars refunded", pm_kind: { post: "Premium post", sub: "Subscription" },
      pm_status: { paid: "waiting", held: "checking", used: "used", refunded: "refunded" }, pm_paid: "Paid. Purr!", pm_wait: "Telegram is still confirming the payment. Check back in a minute, your stars are safe.",
      pm_failed: "The payment didn't go through. No stars were charged.", pm_old: "Update Telegram: this version can't pay with stars.", pm_terms: "Terms and refunds", pm_home: "How many subscribers did it bring?",
      plan: "Plan", plan_free: "Regular", plan_free_t: (n) => `up to ${n} channels, with bot signature`, plan_free_p: "free", plan_pm: "Premium", plan_pm_t: "any number of channels, no signature, analysis", plan_have: "paid",
      plan_pay: (n) => `Pay ${n} ⭐ and publish`, plan_ask: (l, p) => `A regular post allows up to ${l} channels. Make it a premium post for ${p} ⭐? You only pay when publishing.`, plan_ask_have: (l) => `A regular post allows up to ${l} channels. Use your premium post?`, plan_toomany: (l) => `Keep up to ${l} channels for a regular post`,
      t_insight: "Analysis", in_new: "new subscriptions", in_new_t: "Times people subscribed to take part", in_stay: (a, b) => `${a} of ${b} stayed`, in_due: (d) => `I'll count how many stayed on ${d}.`, in_none: "All participants were already subscribed.",
      in_funnel: "From opening to joining", in_opened: "Opened", in_joined: "Joined", in_hours: "When people join", in_best: (a, b) => `Most often from ${a} to ${b}`, in_partial: "This giveaway came out before the analysis existed, so some data wasn't recorded.",
      in_locked: "See how many new subscribers the giveaway brought, how many stayed after a week, and when people join most.", in_open: (n) => `Unlock the analysis for ${n} ⭐`, in_open_have: "Unlock with my premium post", in_open_sub: "Open the analysis",
      week_title: "Participants this week", week_total: "in 7 days", week_empty: "No new participants this week", today: "today",
      ideas_title: "Quick start", my_title: "You're taking part", my_won: "won", my_lost: "not this time",
      tip_title: "Klyaksa's tip", tip_next: "Another tip",
      tips: ["I check subscriptions again before picking a winner. Anyone who unsubscribed gets no prize.",
        "Winner gone silent? Open the finished giveaway and tap “Reroll”: I'll pick someone else.",
        "Liked a past giveaway? Open it and tap “Repeat”: I'll fill everything in for you.",
        "Say in the post how the winner gets the prize. Fewer questions in your inbox.",
        "Participants can ask me to message them the results, so they never miss them.",
        "Mistake in the post? Tap “Edit” on the giveaway page: I'll fix it right in the channel."],
      tpl: [
        { k: "flash", n: "Flash", d: "1 winner · 1 hour", w: 1, h: 1, t: "⚡ <b>Flash giveaway!</b>\n\nPrize: …\n\nResults in just an hour. Tap “Join”!" },
        { k: "day", n: "Prize of the day", d: "1 winner · 1 day", w: 1, h: 24, t: "🎁 <b>Prize of the day</b>\n\nWe're giving away: …\n\nSubscribe and tap “Join”. Results tomorrow!" },
        { k: "three", n: "Lucky three", d: "3 winners · 3 days", w: 3, h: 72, t: "🏆 <b>Three prizes, three winners!</b>\n\n1. …\n2. …\n3. …\n\nTap “Join” and bring your friends." },
        { k: "big", n: "Big giveaway", d: "5 winners · 1 week", w: 5, h: 168, t: "🎉 <b>Big giveaway!</b>\n\nMain prize: …\nFour more winners get: …\n\nResults in a week. Good luck!" }],
      repeat: "Repeat", photo_reused: "Photo from the last giveaway", repeat_fail: "I couldn't open the past giveaway",
      drum_wait: "Shuffling the names…", drawing: "Picking the winners…", data_link: "What data I store", data_del: "Delete my data", data_ask: "Delete your profile, channels, giveaways and entries, including prizes you won? This can't be undone.", data_done: "Done, all forgotten", drum_one: "The winner", drum_many: "The winners", drum_none: "No winners: nobody met the conditions", drum_ok: "Purr-fect!",
      j_ticket: "Your ticket", a_verify: "Check", j_verify: "Check fairness", j_fair: "A public randomness beacon picks the winner. After the results anyone can recalculate them.",
      j_invite: "Invite friends", j_invite_text: "Look, a giveaway. I'm already in!", j_notify: "Message me the results", j_notify_on: "I'll message you the results", j_no_access: "I can't message you without permission.",
      next_up: "Ending next", others: "Also running", done_title: "Finished", people_total: "Total participants",
      steps: ["Post", "Conditions", "Draw", "Review"], next: "Next",
      say_step: ["What's the prize?", "Who can join?", "How many winners, and when?", "All good? Then I'll publish!"],
      say_step_legacy: "All good? Send it over!", say_ok: "Great, let's move on!", say_fix: "Oops, something's missing here",
      t_overview: "Overview", t_guard: "Protection", a_post: "Post", finished_title: "Winners picked", cancelled_title: "Giveaway cancelled",
      show_all: "Show all", ch_say: (n) => n ? `${n} channel${n === 1 ? "" : "s"} under my paw` : "Where shall we post?",
      ch_add: "Connect", ch_new: "A new channel!",
      stat_active: "Active", stat_people: "Participants", stat_done: "Finished", stat_winners: "Winners", stat_channels: "Channels",
      tab_active: "Active", tab_done: "Finished",
      empty_active: "Running giveaways will show up here.", empty_done: "Nothing finished yet.",
      new_giveaway: "New giveaway", create_btn: "＋ New giveaway",
      no_channels_title: "Connect a channel first", no_channels_text: "Add me as a channel admin — it takes one tap.",
      left: "left", ends_in: "Ends in", ended: "Winners picked", cancelled: "Cancelled",
      st_active: "live", st_finished: "finished", st_cancelled: "cancelled",
      people: (n) => n === 1 ? "participant" : "participants", winners_n: "winners",
      d: "d",
      sub: "Fill in the form — I'll show how the post will look.",
      sec_channel: "Publish in", sec_text: "Post text", sec_required: "Required subscriptions",
      sec_winners: "Winners", sec_end: "End time", sec_preview: "Post preview",
      tb_b: "B", tb_i: "I", tb_u: "U", tb_s: "S", tb_spoiler: "Spoiler", tb_link: "Link",
      text_ph: "For example: We're giving away 3 Premium subscriptions! 🎉\n\nSelect a word and tap B to make it bold.",
      photo_add: "Add a photo", photo_hint: "From your gallery", photo_wait: "Preparing the picture…", photo_remove: "Remove",
      photo_legacy: "You can send a photo to the bot after this step",
      count: "Number of winners", tz_hint: "Time is in your time zone; the bot stores it in UTC.",
      join_btn: "Join (0)", publish: "Publish", continue: "Continue",
      limit_of: (n, l) => `${n} of ${l}`, premium: "Premium · no limit",
      limit_alert: (l) => `The free plan allows up to ${l} channels.`,
      link_label: "link", quick: ["+1 hour", "+24 hours", "+3 days", "+7 days"],
      err_channel: "Connect a channel first.", err_text: "Enter the post text.", err_long: (l) => `The text is longer than ${l} characters.`,
      err_required: "Select at least one channel to subscribe to.", err_past: "The end time must be in the future.",
      err_far: "A giveaway can't last longer than a year.", err_bytes: "The text is too long — please shorten it.",
      err_photo_type: "I couldn't open this file. Try a JPG or PNG.", err_photo_size: "The image is larger than 10 MB.",
      ph_text: "Post text…", conditions: "📢 <b>To join</b>, subscribe to:",
      winners: "🏆 Winners:", ends: "⏰ Ends:", ends_short: "Ends:",
      signature: (b) => `Giveaway made with @${b}`,
      demo: "Demo mode: this page wasn't opened from Telegram, nothing will be sent.",
      demo_sent: "Demo mode: the data is ready but wasn't sent.\n",
      demo_channels: ["My channel", "Partner channel", "Project news"],
      say: { wave: "Hi! Shall we start with the post text?", check: "Hmm, let me see…", hero: "Good progress. What's next?",
             win: "Looks great! Tap “Publish” below", sad: "Oops, something's off — see below", sending: "Publishing…" },
      published: "Published!",
      open_post: "Open post", edit: "Edit", finish_now: "Finish", cancel_gw: "Cancel",
      confirm_finish: "End the giveaway now and pick the winners?", confirm_cancel: "Cancel the giveaway without picking winners?",
      confirm_reroll: (n) => `Replace winner ${n}? They'll be removed from the giveaway.`,
      reroll: "Reroll", sec_dynamics: "Participants over time", sec_winners_list: "Winners", sec_people: "Participants",
      sec_post: "Post text", search_ph: "Search by @username or ID", load_more: "Show more", nobody: "Nobody yet.",
      nobody_found: "No one found.", winner: "winner",
      edit_title: "Edit giveaway", save: "Save", saved: "Saved, the post is updated",
      finished_toast: "Winners picked!", cancelled_toast: "Giveaway cancelled", rerolled_toast: "Winner rerolled",
      say_gw: { active: "Watching the participants", win: "Drawn fairly, paw on heart!", sad: "This giveaway didn't happen." },
      ch_sub: "Channels where you can run giveaways and require subscriptions.",
      connect: "⚡ Connect a channel in one tap",
      connect_hint: "Telegram will list your channels and grant me the rights. The channel appears here once I connect it.",
      connect_alt: "Channel didn't show up?", connect_chat: "Connect in chat", pick_sent: "The picker is waiting in the chat",
      remove: "Disconnect", confirm_remove: (t) => `Disconnect “${t}”?`, removed: "Channel disconnected",
      no_channels: "No connected channels yet.",
      j_loading: "Checking out this giveaway…", j_need: "Subscribe to the channels and I'll sign you up.", j_ready: "All done! Tap “Join”.",
      j_joined: "You're in! Paws crossed.", j_won: "You won! The organizer will contact you soon.", j_lost: "Not this time. High paw for luck!",
      j_closed: "Entries are closed.", j_cancelled: "The organizer cancelled this giveaway.", j_removed: "The organizer removed you from this giveaway.",
      j_conditions: "Conditions", j_subscribe: "Subscribe", j_unknown: "can't check", j_btn: "Join", j_check: "Check subscription", j_close: "Close",
      j_still: "I don't see the subscription yet", j_nowinners: "No winners.", j_you: "that's you",
      j_guard: "One person, one entry. Klyaksa checks that no other account is taking part from this device.", j_privacy: "What data is used",
      ch_title: "Are you human?", ch_hint: "Tap the right picture",
      ch_mood: { wave: "Find Klyaksa waving one paw", hero: "Find Klyaksa just sitting", check: "Find Klyaksa with a magnifier",
                 win: "Find Klyaksa with both paws up", sad: "Find the sad Klyaksa" },
      sec_guard: "Anti-alt protection", guard: { off: "Off", standard: "Standard", strict: "Strict" },
      guard_hint: { off: "Any account that meets the conditions can join.",
        standard: "A second account on the same device won't get in. Similar devices on one network get flagged for you to decide.",
        strict: "Similar devices on one network won't get in either. May reject honest people, such as a family with identical phones." },
      g_blocked: "Stopped by protection", g_flagged: "Look like another account", g_none: "Nothing suspicious.",
      g_reason: { device: "same device as", similar: "similar device and same network as", owner: "removed by you" },
      g_allow: "Let in", g_allowed: "let in", g_exclude: "Remove", g_flag: "similar",
      g_confirm_exclude: (n) => `Remove ${n} from the giveaway?`, g_allow_toast: "They can join now", g_exclude_toast: "Participant removed",
      offline_title: "Can't reach the bot", offline_text: "Open the app with the button in the bot chat.", retry: "Retry",
    },
  };
  const L = I18N[LANG] || I18N.en;
  function plural(n, one, few, many) {
    const m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  document.documentElement.lang = LANG;

  // ---------------------------------------------------------------- тема
  const dark = tg && tg.colorScheme === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const BG = dark ? "#0E0E0E" : "#F6F5F1", INK = dark ? "#F2F2F2" : "#111111";
  if (tg) {
    try { tg.setHeaderColor(BG); tg.setBackgroundColor(BG); if (tg.setBottomBarColor) tg.setBottomBarColor(BG); } catch (e) {}
    tg.ready(); tg.expand();
  }

  // ---------------------------------------------------------------- мелкие помощники
  const haptic = (type) => { try {
    if (type === "select") tg.HapticFeedback.selectionChanged();
    else if (type) tg.HapticFeedback.notificationOccurred(type);
    else tg.HapticFeedback.impactOccurred("light");
  } catch (e) {} };
  let toastTimer;
  function toast(text) {
    let el = $(".toast");
    if (!el) { el = document.createElement("div"); el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
    el.textContent = text; el.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove("show"), 2400);
  }
  const confirmBox = (text) => new Promise((resolve) => {
    if (tg && tg.showConfirm && inTelegram) tg.showConfirm(text, (ok) => resolve(!!ok));
    else resolve(window.confirm(text));
  });
  const alertBox = (text) => (tg && tg.showAlert && inTelegram ? tg.showAlert(text) : window.alert(text));
  function openTg(url) {
    if (tg && tg.openTelegramLink && inTelegram && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url);
    else window.open(url, "_blank", "noopener");
  }
  // Обычная веб-страница — в браузере, чтобы было видно: проверка работает и без Telegram.
  function openPage(url) {
    if (tg && tg.openLink && inTelegram) tg.openLink(url); else window.open(url, "_blank", "noopener");
  }
  const initial = (s) => esc((s || "?").trim().replace(/^@/, "").charAt(0).toUpperCase());
  const roundMin = (d) => { const x = new Date(d); x.setSeconds(0, 0); return x; };
  const fmtUtc = (d) => `${pad(d.getUTCDate())}.${pad(d.getUTCMonth() + 1)}.${d.getUTCFullYear()} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())} (UTC)`;
  const toLocalInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const fmtShort = (d) => d.toLocaleString(LANG === "ru" ? "ru-RU" : "en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
  function fmtLeft(ms) {
    if (ms <= 0) return "00:00:00";
    const s = Math.floor(ms / 1000), days = Math.floor(s / 86400);
    const hms = `${pad(Math.floor(s % 86400 / 3600))}:${pad(Math.floor(s % 3600 / 60))}:${pad(s % 60)}`;
    return days ? `${days}${L.d} ${hms}` : hms;
  }
  function visibleLength(html) { const d = document.createElement("div"); d.innerHTML = html.replace(/<[^>]+>/g, ""); return d.textContent.length; }
  // Предпросмотр: всё экранируем и возвращаем только разрешённые теги (бот всё равно чистит текст сам).
  function renderUserHtml(src) {
    let s = esc(src);
    s = s.replace(/&lt;(\/?)(b|strong|i|em|u|ins|s|strike|del|code|pre|blockquote)&gt;/g, "<$1$2>");
    s = s.replace(/&lt;tg-spoiler&gt;/g, '<span class="spoiler">').replace(/&lt;\/tg-spoiler&gt;/g, "</span>");
    s = s.replace(/&lt;a href=&quot;((?:https?|tg):\/\/[^&"\s]+)&quot;&gt;/g, '<a href="$1" target="_blank" rel="noopener">').replace(/&lt;\/a&gt;/g, "</a>");
    return s;
  }
  const svgIcon = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICON = {
    shield: svgIcon('<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.50 7-10V6l-7-3ZM9 12l2.2 2.2L15.5 10"/>'),
    bell: svgIcon('<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15L6 16ZM10 21h4"/>'),
    check: svgIcon('<path d="m5 12.5 4.5 4.5L19 7.5"/>'),
    repeat: svgIcon('<path d="M4 11a8 8 0 0 1 14-4l2 2M20 4v5h-5M20 13a8 8 0 0 1-14 4l-2-2M4 20v-5h5"/>'),
    open: svgIcon('<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
    edit: svgIcon('<path d="M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4"/>'),
    flag: svgIcon('<path d="M5 21V4M5 4h13l-3 4.5L18 13H5"/>'),
    close: svgIcon('<path d="m6 6 12 12M18 6 6 18"/>'),
    plus: svgIcon('<path d="M12 5v14M5 12h14"/>'),
    arrow: svgIcon('<path d="M5 12h14M13 6l6 6-6 6"/>'),
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    chan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
  };

  // ---------------------------------------------------------------- API
  const API = { ok: false, me: null };
  // Метка устройства для защиты от твинков: её выдаёт и подписывает сервер.
  const device = {
    get() { try { return localStorage.getItem("kl_device") || ""; } catch (e) { return ""; } },
    set(v) { try { localStorage.setItem("kl_device", v); } catch (e) {} },
  };
  async function api(method, path, body) {
    const headers = { "X-Telegram-Init-Data": (tg && tg.initData) || "", "ngrok-skip-browser-warning": "1" };
    const opts = { method, headers };
    const isJoin = path.startsWith("/api/join/");
    if (isJoin && device.get()) headers["X-Klyaksa-Device"] = device.get();
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    const res = await fetch(path, opts);
    if (isJoin && res.headers.get("X-Klyaksa-Device")) device.set(res.headers.get("X-Klyaksa-Device"));
    if (res.ok && /^image\//.test(res.headers.get("Content-Type") || "")) return res.blob();
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) { const err = new Error((data && data.error) || `HTTP ${res.status}`); err.status = res.status; err.code = data && data.code; throw err; }
    return data;
  }

  // ---------------------------------------------------------------- главная кнопка и «Назад» Telegram
  let mainHandler = null;
  if (tg && tg.MainButton) tg.MainButton.onClick(() => mainHandler && mainHandler());
  function setMain(text, handler) {
    mainHandler = handler;
    if (tg && tg.MainButton && inTelegram) {
      tg.MainButton.setParams({ text, color: INK, text_color: BG, is_active: true, is_visible: true });
    } else {
      const btn = $("#fallbackMain");
      if (btn) { btn.textContent = text; btn.hidden = false; btn.onclick = handler; }
    }
  }
  function mainProgress(on) {
    if (tg && tg.MainButton && inTelegram) { on ? tg.MainButton.showProgress(false) : tg.MainButton.hideProgress(); }
    const btn = $("#fallbackMain"); if (btn) btn.disabled = on;
  }
  function hideMain() {
    mainHandler = null;
    if (tg && tg.MainButton) tg.MainButton.hide();
    const btn = $("#fallbackMain"); if (btn) btn.hidden = true;
  }
  if (tg && tg.BackButton) tg.BackButton.onClick(goBack);
  let backHandler = null; // экран может перехватить «Назад» (шаги создания)
  function goBack() {
    if (backHandler && backHandler()) return;
    if (history.length > 1 && sessionStorage.getItem("kl_nav")) history.back(); else navigate("#/"); }
  function navigate(hash, replace) {
    sessionStorage.setItem("kl_nav", "1");
    if (replace) location.replace(hash); else location.hash = hash;
  }

  // ---------------------------------------------------------------- Клякса
  // Сцена вверху экрана: слева слова, справа Клякса сидит на нижнем крае.
  const sceneHtml = (kick = "", extra = "") => `<header class="scene"><div class="scene-txt"><div class="scene-kick" id="kick">${kick}</div>${extra}<div class="scene-say" id="say" aria-live="polite"></div></div><div id="cat"></div></header>`;
  function klyaksa() {
    const disc = document.createElement("div");
    disc.className = "perch";
    disc.setAttribute("role", "img"); disc.setAttribute("aria-label", L.brand);
    disc.innerHTML = Object.entries(window.KLYAKSA || {}).map(([m, svg]) => `<div class="pose" data-mood="${m}">${svg}</div>`).join("");
    let current = null;
    disc.setMood = (mood, sayEl, text) => {
      if (mood !== current) {
        current = mood;
        disc.querySelectorAll(".pose").forEach((p) => p.classList.toggle("on", p.dataset.mood === mood));
      }
      if (sayEl && text !== undefined && sayEl.dataset.text !== text) {
        sayEl.dataset.text = text; sayEl.classList.toggle("long", text.length > 60);
        sayEl.classList.add("swap");
        setTimeout(() => { sayEl.textContent = text; sayEl.classList.remove("swap"); }, 160);
      }
    };
    return disc;
  }

  // ---------------------------------------------------------------- роутер
  let cleanups = [];
  const onLeave = (fn) => cleanups.push(fn);
  const every = (ms, fn) => { const id = setInterval(fn, ms); onLeave(() => clearInterval(id)); };
  function route() {
    cleanups.forEach((fn) => { try { fn(); } catch (e) {} }); cleanups = [];
    hideMain(); backHandler = null;
    const h = location.hash.replace(/^#\/?/, "");
    const [path, query] = h.split("?");
    const params = new URLSearchParams(query || "");
    app.innerHTML = "";
    const isHome = !API.ok || path === "";
    if (tg && tg.BackButton) { isHome && path !== "new" ? tg.BackButton.hide() : tg.BackButton.show(); }
    if (!API.ok) return legacy ? pageCreate() : pageOffline();
    if (path === "new") return pageCreate(params);
    if (path === "channels") return pageChannels();
    if (path === "premium") return pagePremium();
    const j = path.match(/^j\/([\w-]+)$/);
    if (j) { if (tg && tg.BackButton && !API.home) tg.BackButton.hide(); return pageJoin(j[1]); }
    const g = path.match(/^g\/(\d+)$/);
    if (g) return pageGiveaway(Number(g[1]), params.get("new") === "1");
    return pageHome();
  }
  window.addEventListener("hashchange", route);
  function mount(html) {
    const page = document.createElement("div");
    page.className = "page"; page.innerHTML = html;
    app.appendChild(page);
    window.scrollTo(0, 0);
    return page;
  }

  // ================================================================ ГЛАВНАЯ
  async function pageHome() {
    const firstName = (API.me.user && API.me.user.first_name) || "";
    const page = mount(`${sceneHtml(esc(L.hello(firstName)))}<div id="setup"></div><div id="feature"><div class="skel"></div></div>
      <div class="duo"><a class="tile" href="#/channels"><span class="tile-ico">${ICON.chan}</span><b id="nCh">·</b><span>${esc(L.channels)}</span></a>
        <div class="tile"><b id="nPeople">·</b><span>${esc(L.people_total)}</span></div></div>
      <div id="mine"></div><div id="week"></div><div id="others"></div>
      <div class="section"><div class="section-title">${esc(L.ideas_title)}<span class="rule"></span></div><div class="ideas">${L.tpl.map((x) =>
        `<a class="idea" href="#/new?t=${x.k}"><b>${esc(x.n)}</b><span>${esc(x.d)}</span>${ICON.arrow}</a>`).join("")}</div></div>
      <div id="done"></div>
      <a class="pmline section" href="#/premium"><b>Premium</b><span>${esc(API.me.premium ? L.pm_say_on : L.pm_home)}</span>${ICON.arrow}</a>
      <button type="button" class="tip" id="tip"><small>${esc(L.tip_title)}</small><span id="tipText"></span><u>${esc(L.tip_next)}</u></button>
      <div class="foot-links"><a href="privacy.html" target="_blank" rel="noopener">${esc(L.data_link)}</a><button type="button" id="wipe">${esc(L.data_del)}</button></div>`);
    $("#wipe", page).addEventListener("click", async () => {
      if (!(await confirmBox(L.data_ask))) return;
      try { await api("DELETE", "/api/me"); haptic("success"); toast(L.data_done); setTimeout(() => tg && tg.close && tg.close(), 1200); }
      catch (e) { haptic("error"); alertBox(e.message); }
    });
    API.home = true; // сюда можно вернуться кнопкой «Назад» со страницы участия
    let tipNo = Math.floor(Date.now() / 864e5) % L.tips.length;
    const showTip = () => { $("#tipText", page).textContent = L.tips[tipNo]; };
    showTip();
    $("#tip", page).addEventListener("click", () => { tipNo = (tipNo + 1) % L.tips.length; haptic("select"); showTip(); });
    const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood("wave");
    setMain(L.create_btn, () => navigate("#/new"));
    let items = [], showAll = false, picked = null, weekShown = "";
    // Участники по дням: нажатие на столбик показывает его день вместо суммы за неделю.
    function drawWeek(week) {
      const box = $("#week", page), sum = week.reduce((a, b) => a + b, 0), max = Math.max(1, ...week);
      const shown = JSON.stringify([week, picked]);
      if (shown === weekShown) return;
      weekShown = shown;
      if (!items.length) { box.innerHTML = ""; return; }
      const loc = LANG === "ru" ? "ru-RU" : "en-GB";
      const day = (i) => { const d = new Date(); d.setDate(d.getDate() - 6 + i); return d; };
      const full = (i) => i === 6 ? L.today : day(i).toLocaleDateString(loc, { weekday: "short", day: "numeric", month: "short" });
      box.innerHTML = `<div class="section"><div class="section-title">${esc(L.week_title)}<span class="rule"></span></div><div class="card week">
        <div class="week-head"><b class="mono">${picked === null ? sum : week[picked]}</b><span>${esc(picked === null ? (sum ? L.week_total : L.week_empty) : full(picked))}</span></div>
        <div class="bars">${week.map((n, i) => `<button type="button" data-day="${i}" class="${i === picked ? "on" : picked === null ? "" : "dim"}" aria-pressed="${i === picked}" aria-label="${esc(full(i))}: ${n}">
          <i style="height:${n ? Math.max(4, Math.round(n / max * 84)) : 0}px"></i><span>${esc(day(i).toLocaleDateString(loc, { weekday: "short" }))}</span></button>`).join("")}</div></div></div>`;
      box.querySelectorAll("[data-day]").forEach((b) => b.addEventListener("click", () => {
        const i = Number(b.dataset.day); picked = picked === i ? null : i; haptic("select"); drawWeek(week);
      }));
    }
    const mineLine = (g) => `<a class="line" href="#/j/${esc(g.code)}"><span class="line-main"><b>${esc(g.preview) || "—"}</b><small>${esc(g.channel)}</small></span>
        ${g.status === "active" ? `<span class="mono" data-end="${esc(g.end_at)}">${fmtLeft(new Date(g.end_at) - Date.now())}</span>`
          : g.won ? `<span class="winner-tag">${esc(L.my_won)}</span>` : `<span class="line-date">${esc(L.my_lost)}</span>`}</a>`;
    const names = (g) => (g.winners || []).map((w) => w.username ? "@" + w.username : `ID ${w.user_id}`).join(", ");
    const progress = (g) => Math.min(100, Math.max(0, (Date.now() - new Date(g.created_at)) / (new Date(g.end_at) - new Date(g.created_at)) * 100));

    const feature = (g) => `<a class="feature" href="#/g/${g.id}">
        <div class="feature-top"><span>${esc(L.next_up)}</span><span>${esc(g.channel.title)}</span></div>
        <div class="feature-time mono" data-end="${esc(g.end_at)}">${fmtLeft(new Date(g.end_at) - Date.now())}</div>
        <div class="feature-text">${esc(g.preview) || "—"}</div>
        <div class="feature-foot"><span><b class="mono">${g.participants}</b> ${esc(L.people(g.participants))}</span>${ICON.arrow}</div>
        <i class="feature-bar" style="width:${progress(g)}%"></i></a>`;
    const line = (g) => `<a class="line" href="#/g/${g.id}"><span class="line-main"><b>${esc(g.preview) || "—"}</b><small>${g.status === "finished" && g.winners.length ? "🏆 " + esc(names(g)) : `${esc(g.channel.title)} · ${g.participants} ${esc(L.people(g.participants))}`}</small></span>
        ${g.status === "active" ? `<span class="mono" data-end="${esc(g.end_at)}">${fmtLeft(new Date(g.end_at) - Date.now())}</span>`
          : g.status === "cancelled" ? `<span class="pill off">${esc(L.st_cancelled)}</span>` : `<span class="line-date">${esc(fmtShort(new Date(g.end_at)))}</span>`}</a>`;
    const block = (title, list, more) => list.length ? `<div class="section"><div class="section-title">${esc(title)}<span class="rule"></span><span class="aside">${list.length}</span></div>
        <div class="card">${(more ? list.slice(0, 4) : list).map(line).join("")}${more ? `<button class="more" id="moreDone">${esc(L.load_more)}</button>` : ""}</div></div>` : "";

    function draw() {
      const act = items.filter((g) => g.status === "active").sort((a, b) => new Date(a.end_at) - new Date(b.end_at));
      const done = items.filter((g) => g.status !== "active");
      $("#feature", page).innerHTML = act.length ? feature(act[0]) : "";
      $("#others", page).innerHTML = block(L.others, act.slice(1), false);
      $("#done", page).innerHTML = block(L.done_title, done, !showAll && done.length > 4);
      const more = $("#moreDone", page);
      if (more) more.addEventListener("click", () => { showAll = true; draw(); });
      cat.setMood(act.length ? "hero" : "wave", $("#say", page), L.hello_active(act.length));
    }
    async function load() {
      try {
        const [gs, chans, extra] = await Promise.all([api("GET", "/api/giveaways"), api("GET", "/api/channels"),
          api("GET", `/api/home?tz=${new Date().getTimezoneOffset()}`)]);
        items = gs;
        $("#nCh", page).textContent = chans.length;
        $("#nPeople", page).textContent = gs.reduce((sum, g) => sum + g.participants, 0);
        $("#setup", page).innerHTML = chans.length ? "" : `<div class="card pad section"><b>${esc(L.no_channels_title)}</b>
          <p class="hint" style="margin:4px 0 12px">${esc(L.no_channels_text)}</p><a class="btn block" href="#/channels">${esc(L.connect)}</a></div>`;
        $("#mine", page).innerHTML = extra.joined.length ? `<div class="section"><div class="section-title">${esc(L.my_title)}<span class="rule"></span></div>
          <div class="card">${extra.joined.map(mineLine).join("")}</div></div>` : "";
        drawWeek(extra.week);
        draw();
      } catch (e) { if (!items.length) { $("#feature", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; cat.setMood("sad"); } }
    }
    await load();
    every(1000, () => page.querySelectorAll("[data-end]").forEach((el) => { el.textContent = fmtLeft(new Date(el.dataset.end) - Date.now()); }));
    every(15000, load);
  }

  // ================================================================ PREMIUM
  // Счёт открывает сам Telegram. После оплаты ждём, пока бот её запишет: ответ окна оплаты — ещё не деньги.
  async function buy(kind) {
    if (!(tg && inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("6.1"))) { alertBox(L.pm_old); return false; }
    const before = await api("GET", "/api/premium");
    const { url } = await api("POST", `/api/pay/${kind}`);
    const status = await new Promise((resolve) => tg.openInvoice(url, resolve));
    if (status === "failed") { haptic("error"); alertBox(L.pm_failed); return false; }
    if (status === "cancelled") return false;
    for (let i = 0; i < 12; i++) {
      const now = await api("GET", "/api/premium").catch(() => before);
      if (kind === "sub" ? now.active : now.credits > before.credits) {
        API.me = await api("GET", "/api/me"); haptic("success"); toast(L.pm_paid); return true;
      }
      await new Promise((done) => setTimeout(done, 1000 + i * 250));
    }
    alertBox(L.pm_wait); return false;
  }

  async function pagePremium() {
    const page = mount(`${sceneHtml(esc(L.pm_title))}<div id="body"><div class="skel"></div></div>`);
    const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood("hero");
    const fmtDay = (iso) => new Date(iso).toLocaleDateString(LANG === "ru" ? "ru-RU" : "en-GB", { day: "numeric", month: "long" });
    const act = async (btn, work) => {
      btn.disabled = true;
      try { await work(); } catch (e) { haptic("error"); alertBox(e.message); }
      btn.disabled = false; if (page.isConnected) await load().catch(() => {});
    };
    async function load() {
      const d = await api("GET", "/api/premium");
      cat.setMood(d.active || d.credits ? "win" : "hero", $("#say", page), d.active ? L.pm_say_on : L.pm_say);
      const offer = (kind, name, text, dark) => `<button type="button" class="offer ${dark ? "dark" : ""}" data-buy="${kind}"><span>${esc(name)}</span><b class="mono">${d.prices[kind]} ⭐</b><small>${esc(text)}</small><i>${esc(L.pm_buy)}</i></button>`;
      $("#body", page).innerHTML = `
        ${d.active ? `<div class="fair section"><div><b>${esc(d.until ? L.pm_until(fmtDay(d.until)) : L.pm_say_on)}</b>${d.manageable ? `<small>${esc(d.renewing ? L.pm_renews : L.pm_norenew)}</small>` : ""}</div>
            ${d.manageable ? `<button type="button" class="btn sm ghost" id="renew">${esc(d.renewing ? L.pm_off : L.pm_on)}</button>` : ""}</div>`
          : `<div class="offers">${offer("post", L.pm_one, d.credits ? L.pm_have(d.credits) : L.pm_one_t, true)}${offer("sub", L.pm_month, L.pm_month_t, false)}</div>`}
        <div class="section"><div class="section-title">${esc(L.pm_what)}<span class="rule"></span></div>
          <ul class="perks">${L.pm_list.map(([a, b]) => `<li>${ICON.check}<div><b>${esc(a)}</b><span>${esc(b)}</span></div></li>`).join("")}</ul><p class="hint">${esc(L.pm_free)}</p></div>
        ${d.payments.length ? `<div class="section"><div class="section-title">${esc(L.pm_history)}<span class="rule"></span></div><div class="card">${d.payments.map((p) => `<div class="row"><div class="title">${esc(L.pm_kind[p.kind])}<small>${esc(fmtShort(new Date(p.date)))} · ${p.stars} ⭐</small></div>
          ${p.kind === "post" && p.status === "paid" ? `<button type="button" class="btn sm ghost" data-refund="${p.id}">${esc(L.pm_refund)}</button>` : p.kind === "post" || p.status === "refunded" ? `<span class="meta">${esc(L.pm_status[p.status])}</span>` : ""}</div>`).join("")}</div></div>` : ""}
        <div class="foot-links"><a href="terms.html" target="_blank" rel="noopener">${esc(L.pm_terms)}</a></div>`;
      page.querySelectorAll("[data-buy]").forEach((b) => b.addEventListener("click", () => act(b, () => buy(b.dataset.buy))));
      page.querySelectorAll("[data-refund]").forEach((b) => b.addEventListener("click", async () => {
        if (await confirmBox(L.pm_refund_ask)) act(b, async () => { await api("POST", `/api/premium/refund/${b.dataset.refund}`); API.me = await api("GET", "/api/me"); haptic("success"); toast(L.pm_refunded); });
      }));
      const renew = $("#renew", page);
      if (renew) renew.addEventListener("click", async () => {
        if (d.renewing && !(await confirmBox(L.pm_off_ask))) return;
        act(renew, () => api("POST", `/api/premium/renewal/${d.renewing ? "off" : "on"}`));
      });
    }
    await load().catch((e) => { $("#body", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; cat.setMood("sad"); });
  }

  // Небольшие JPG/PNG/WebP отправляем как есть. Крупные снимки и другие форматы, которые умеет
  // открыть телефон, превращаем в JPG до 2560 px: больше Telegram в посте всё равно не покажет.
  async function preparePhoto(file) {
    if (/^image\/(jpeg|png|webp)$/.test(file.type) && file.size <= 3 * 1024 * 1024) return file;
    const url = URL.createObjectURL(file);
    try {
      const img = new Image(); img.src = url; await img.decode();
      const k = Math.min(1, 2560 / Math.max(img.naturalWidth, img.naturalHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.naturalWidth * k); canvas.height = Math.round(img.naturalHeight * k);
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height); // прозрачность в JPG стала бы чёрной
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.88));
      return blob && new File([blob], (file.name || "photo").replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
    } finally { URL.revokeObjectURL(url); }
  }

  // ================================================================ СОЗДАНИЕ
  async function pageCreate(params = new URLSearchParams()) {
    const online = API.ok;
    let me, channels;
    if (online) {
      me = API.me;
      try { channels = await api("GET", "/api/channels"); } catch (e) { channels = []; }
    } else {
      const p = legacy || { c: [[1, L.demo_channels[0], "my_channel"], [2, L.demo_channels[1], null], [3, L.demo_channels[2], "news"]], l: 2, w: 100, b: "bot", s: true };
      me = { limit: p.l || 0, max_winners: p.w || 100, bot: p.b, signature: !!p.s, text_limit: 4096 - 300, caption_limit: 1024 - 300 };
      channels = (p.c || []).map(([id, title, username]) => ({ id, title, username }));
    }
    const guardOn = online && !!me.protection;
    const freeLimit = me.limit || 0, plans = online && !!freeLimit && !!me.prices;
    let limit = freeLimit; // 0 — без лимита: подписка или премиум-пост
    const maxWinners = me.max_winners || 100;
    const label = (text, aside = "") => `<div class="section-title">${esc(text)}<span class="rule"></span>${aside}</div>`;
    const page = mount(`${sceneHtml(esc(L.new_giveaway))}
      <nav class="steps">${L.steps.map((n, i) => `<button type="button" data-step="${i}"><i></i><span>${esc(n)}</span></button>`).join("")}</nav>
      ${!inTelegram ? `<div class="hint" style="margin:0 0 18px;text-align:center">${esc(L.demo)}</div>` : ""}
      <div class="step" data-panel="0">
        <div class="section">${label(L.sec_channel)}<div class="chanpick" id="channels" role="radiogroup"></div></div>
        <div class="section">${label(L.sec_text)}<div class="card">
          <div class="toolbar">
            <button type="button" data-tag="b"><b>${L.tb_b}</b></button><button type="button" data-tag="i"><i>${L.tb_i}</i></button>
            <button type="button" data-tag="u"><u>${L.tb_u}</u></button><button type="button" data-tag="s"><s>${L.tb_s}</s></button>
            <button type="button" data-tag="tg-spoiler">${esc(L.tb_spoiler)}</button><button type="button" data-tag="blockquote">❝</button>
            <button type="button" id="linkBtn">${esc(L.tb_link)}</button>
          </div>
          <div class="linkbar" id="linkbar" hidden><input class="field" id="linkUrl" type="url" inputmode="url" placeholder="https://…"><button type="button" class="btn sm" id="linkApply">OK</button></div>
          <textarea id="text" placeholder="${esc(L.text_ph)}"></textarea>
          <div class="meter" id="meter"><i></i></div>
          <div class="counter"><span>${online ? "" : esc(L.photo_legacy)}</span><span class="mono" id="count">0</span></div>
          ${online ? `<div class="photo"><input type="file" id="photo" class="file" accept="image/*">
            <label for="photo"><span class="thumb" id="thumb">＋</span><span class="info"><b id="photoTitle">${esc(L.photo_add)}</b><span id="photoHint">${esc(L.photo_hint)}</span></span></label>
            <button type="button" class="btn sm ghost" id="photoRemove" hidden>${esc(L.photo_remove)}</button></div>` : ""}
        </div></div></div>
      <div class="step" data-panel="1" hidden>
        <div class="section">${label(L.sec_required, '<span class="aside" id="limitNote"></span>')}<div class="card" id="required"></div></div>
        ${guardOn ? `<div class="section">${label(L.sec_guard)}<div class="tabs" id="guard" role="radiogroup">${["off", "standard", "strict"].map((g) => `<button type="button" class="tab" role="radio" data-guard="${g}">${esc(L.guard[g])}</button>`).join("")}</div>
          <p class="hint" id="guardHint"></p></div>` : ""}</div>
      <div class="step" data-panel="2" hidden>
        <div class="section">${label(L.sec_winners)}<div class="dial">
          <button type="button" id="minus" aria-label="−">−</button><span class="value" id="winners">1</span><button type="button" id="plus" aria-label="+">+</button></div></div>
        <div class="section">${label(L.sec_end)}<div class="quick" id="quick"></div>
          <input class="field" type="datetime-local" id="endAt"><p class="hint" id="utc"></p></div></div>
      <div class="step" data-panel="3" hidden>
        <div class="card preview-wrap section"><div class="post"><div class="post-head" id="previewHead"></div>
          <div class="bubble"><img id="previewImg" alt="" hidden><div class="body" id="preview"></div></div><div class="post-btn">${esc(L.join_btn)}</div></div></div>
        ${plans ? `<div class="section">${label(L.plan)}<div class="plans" id="plans" role="radiogroup"></div></div>` : ""}
        <div class="recap" id="recap"></div></div>
      <div class="errors" id="errors" hidden></div>
      <button type="button" class="btn block fallback-submit" id="fallbackMain" hidden></button>`);
    const cat = klyaksa(); $("#cat", page).appendChild(cat);
    const say = $("#say", page), ta = $("#text", page);
    const state = {
      channel: channels.length ? channels[0].id : null,
      required: new Set(channels.length ? [channels[0].id] : []),
      winners: 1, endAt: roundMin(new Date(Date.now() + 24 * 3600e3)), quick: 24, photo: null, photoUrl: null, photoFrom: null, guard: "standard", premium: false,
    };
    const setPlan = (premium) => { state.premium = premium; limit = premium ? 0 : freeLimit; };
    if (plans && me.credits) setPlan(true); // уже оплачен — используем его
    const setHours = (h) => { state.endAt = roundMin(new Date(Date.now() + h * 3600e3)); state.quick = [1, 24, 72, 168].includes(h) ? h : null; };
    const template = L.tpl.find((x) => x.k === params.get("t"));
    if (template) { ta.value = template.t; state.winners = template.w; setHours(template.h); }
    // «Повторить»: берём всё из прошлого розыгрыша, срок — такой же длины.
    async function fillFrom(id) {
      const old = await api("GET", `/api/giveaways/${id}`);
      ta.value = old.text; state.winners = Math.min(old.winners_count, maxWinners);
      if (old.channel_id && channels.some((c) => c.id === old.channel_id)) state.channel = old.channel_id;
      const req = old.required_ids.slice(0, limit || undefined);
      if (req.length) state.required = new Set(req);
      if (guardOn) state.guard = old.protection;
      setHours(Math.max(1, Math.round((new Date(old.end_at) - new Date(old.created_at)) / 3600e3)));
      if (old.has_photo) {
        state.photoFrom = id;
        try { state.photoUrl = URL.createObjectURL(await api("GET", `/api/giveaways/${id}/photo`)); } catch (e) {} // без превью тоже можно
      }
    }
    if (online && params.get("from")) await fillFrom(params.get("from")).catch(() => toast(L.repeat_fail));
    const LAST = 3;
    let step = 0;
    const triedStep = [false, false, false, false];
    let lastAct = 0, sending = false, moodTimer = null, prevWinners = 1;
    const textLimit = () => (state.photo || state.photoFrom ? me.caption_limit : me.text_limit) || 3796;

    const avatar = (c, fill) => `<div class="avatar${fill ? " fill" : ""}">${initial(c.title)}</div>`;
    function rowsHtml(isReq) {
      if (!channels.length) return `<div class="empty">${esc(L.err_channel)}${online ? ` <a href="#/channels">${esc(L.channels)} →</a>` : ""}</div>`;
      return channels.map((c) => {
        const on = isReq ? state.required.has(c.id) : state.channel === c.id;
        const blocked = isReq && !on && limit && state.required.size >= limit;
        return `<div class="row pick ${on ? "on" : ""} ${blocked ? "disabled" : ""}" data-id="${c.id}" role="${isReq ? "checkbox" : "radio"}" aria-checked="${on}" tabindex="0">
          ${avatar(c)}<div class="title">${esc(c.title)}</div>${c.username ? `<span class="meta">@${esc(c.username)}</span>` : ""}<div class="mark${isReq ? " square" : ""}"></div></div>`;
      }).join("");
    }
    const channelPick = () => channels.length ? channels.map((c) => { const on = state.channel === c.id;
        return `<button type="button" class="chan ${on ? "on" : ""}" data-id="${c.id}" role="radio" aria-checked="${on}">${avatar(c, on)}<span>${esc(c.title)}</span></button>`; }).join("") : rowsHtml(false);
    function bindRows(box, isReq) {
      box.querySelectorAll("[data-id]").forEach((row) => {
        const act = () => {
          const id = Number(row.dataset.id);
          if (isReq) {
            if (state.required.has(id)) state.required.delete(id);
            else if (limit && state.required.size >= limit) {
              if (!plans) { alertBox(L.limit_alert(limit)); return; }
              confirmBox(me.credits ? L.plan_ask_have(limit) : L.plan_ask(limit, me.prices.post)).then((yes) => { if (yes) { setPlan(true); state.required.add(id); haptic("select"); render(); } });
              return;
            }
            else state.required.add(id);
          } else {
            const prev = state.channel; state.channel = id;
            if (prev !== id && !state.required.has(id) && (!limit || state.required.size < limit)) state.required.add(id);
          }
          haptic("select"); render();
        };
        row.addEventListener("click", act);
        if (isReq) row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); } });
      });
    }

    // форматирование текста
    function wrap(open, close) {
      const s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e);
      ta.setRangeText(open + sel + close, s, e, "end");
      if (!sel) ta.setSelectionRange(s + open.length, s + open.length);
      ta.focus(); render();
    }
    page.querySelectorAll(".toolbar [data-tag]").forEach((b) => b.addEventListener("click", () => wrap(`<${b.dataset.tag}>`, `</${b.dataset.tag}>`)));
    let savedSel = [0, 0];
    $("#linkBtn", page).addEventListener("click", () => { savedSel = [ta.selectionStart, ta.selectionEnd]; const lb = $("#linkbar", page); lb.hidden = !lb.hidden; if (!lb.hidden) $("#linkUrl", page).focus(); });
    $("#linkApply", page).addEventListener("click", () => {
      let url = $("#linkUrl", page).value.trim(); if (!url) return;
      if (!/^(https?|tg):\/\//i.test(url)) url = "https://" + url;
      const label = ta.value.slice(savedSel[0], savedSel[1]) || L.link_label;
      ta.setRangeText(`<a href="${url.replace(/"/g, "%22")}">${label}</a>`, savedSel[0], savedSel[1], "end");
      $("#linkUrl", page).value = ""; $("#linkbar", page).hidden = true; render();
    });
    ta.addEventListener("input", render);

    // фото
    if (online) {
      const input = $("#photo", page);
      input.addEventListener("change", async () => {
        const picked = input.files && input.files[0]; input.value = "";
        if (!picked) return;
        $("#photoHint", page).textContent = L.photo_wait;
        let f = null;
        try { f = await preparePhoto(picked); } catch (e) {}
        if (!f || f.size > MAX_PHOTO) { haptic("error"); toast(f ? L.err_photo_size : L.err_photo_type); render(false); return; }
        if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
        state.photo = f; state.photoFrom = null; state.photoUrl = URL.createObjectURL(f); haptic(); render();
      });
      $("#photoRemove", page).addEventListener("click", (e) => {
        e.preventDefault(); if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
        state.photo = null; state.photoFrom = null; state.photoUrl = null; render();
      });
      onLeave(() => state.photoUrl && URL.revokeObjectURL(state.photoUrl));
    }

    // победители и время
    const setW = (n) => { state.winners = Math.max(1, Math.min(maxWinners, n)); haptic("select"); render(); };
    $("#minus", page).addEventListener("click", () => setW(state.winners - 1));
    $("#plus", page).addEventListener("click", () => setW(state.winners + 1));
    $("#quick", page).innerHTML = [1, 24, 72, 168].map((h, i) => `<button type="button" class="chip" data-h="${h}">${esc(L.quick[i])}</button>`).join("");
    $("#quick", page).querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
      state.quick = Number(c.dataset.h); state.endAt = roundMin(new Date(Date.now() + state.quick * 3600e3)); haptic("select"); render();
    }));
    $("#endAt", page).addEventListener("change", (e) => { const d = new Date(e.target.value); if (!isNaN(d)) { state.endAt = roundMin(d); state.quick = null; render(); } });

    page.querySelectorAll("[data-guard]").forEach((b) => b.addEventListener("click", () => { state.guard = b.dataset.guard; haptic("select"); render(); }));

    function payload() {
      const data = { v: 1, ch: state.channel, t: ta.value.trim(), r: [...state.required], w: state.winners, e: state.endAt.toISOString() };
      if (guardOn) data.p = state.guard;
      if (state.photoFrom) data.pf = Number(state.photoFrom);
      if (state.premium) data.pm = true;
      return data;
    }
    // Ошибки по шагам: каждый шаг проверяется, когда с него уходят.
    function stepErrors(i) {
      const errs = [], text = ta.value.trim();
      if (i === 0) {
        if (!channels.length) errs.push(L.err_channel);
        if (!text) errs.push(L.err_text);
        if (visibleLength(text) > textLimit()) errs.push(L.err_long(textLimit()));
        if (!online && new TextEncoder().encode(JSON.stringify(payload())).length > MAX_PAYLOAD_BYTES) errs.push(L.err_bytes);
      } else if (i === 1) {
        if (!state.required.size) errs.push(L.err_required);
      } else if (i === 2) {
        if (state.endAt.getTime() < Date.now() + 60e3) errs.push(L.err_past);
        if (state.endAt.getTime() > Date.now() + 365 * 864e5) errs.push(L.err_far);
      }
      return errs;
    }
    function updateMood() {
      if (sending) { cat.setMood("check", say, L.say.sending); return; }
      const errs = stepErrors(step);
      if (triedStep[step] && errs.length) cat.setMood("sad", say, L.say_fix);
      else if (Date.now() - lastAct < 1400) cat.setMood("check", say, L.say.check);
      else if (step === LAST) cat.setMood("win", say, online ? L.say_step[LAST] : L.say_step_legacy);
      else if (lastAct && !errs.length) cat.setMood("win", say, L.say_ok);
      else cat.setMood(step ? "hero" : "wave", say, L.say_step[step]);
    }
    const mustPay = () => state.premium && !me.credits;
    function setStepButton() {
      if (step !== LAST) setMain(L.next, () => goTo(step + 1));
      else setMain(!online ? L.continue : mustPay() ? L.plan_pay(me.prices.post) : L.publish, submit);
    }
    function drawPlans() {
      const box = $("#plans", page);
      if (!box) return;
      const card = (premium, name, text, cost) => `<button type="button" role="radio" aria-checked="${state.premium === premium}" class="plan ${state.premium === premium ? "on" : ""}" data-plan="${premium ? 1 : 0}"><b>${esc(name)}</b><span>${esc(text)}</span><i class="mono">${esc(cost)}</i></button>`;
      box.innerHTML = card(false, L.plan_free, L.plan_free_t(freeLimit), L.plan_free_p) + card(true, L.plan_pm, L.plan_pm_t, me.credits ? L.plan_have : `${me.prices.post} ⭐`);
      box.querySelectorAll("[data-plan]").forEach((b) => b.addEventListener("click", () => {
        const premium = b.dataset.plan === "1";
        if (!premium && state.required.size > freeLimit) { haptic("warning"); toast(L.plan_toomany(freeLimit)); return; }
        setPlan(premium); haptic("select"); setStepButton(); render();
      }));
    }
    function showStep(i) {
      step = i; lastAct = 0; clearTimeout(moodTimer);
      page.querySelectorAll("[data-panel]").forEach((el) => { el.hidden = Number(el.dataset.panel) !== i; });
      page.querySelectorAll("[data-step]").forEach((b) => {
        const n = Number(b.dataset.step); b.classList.toggle("on", n === i); b.classList.toggle("past", n < i);
        if (n === i) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
      });
      setStepButton();
      window.scrollTo(0, 0); render(false);
    }
    // Вперёд — только если пройденные шаги заполнены; назад — всегда.
    function goTo(target) {
      if (sending) return;
      for (let i = step; i < target; i++) {
        triedStep[i] = true;
        if (stepErrors(i).length) { showStep(i); haptic("error"); return; }
      }
      haptic("select"); showStep(target);
    }
    page.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => goTo(Number(b.dataset.step))));
    backHandler = () => { if (sending) return true; if (!step) return false; goTo(step - 1); return true; };

    function render(fromUser = true) {
      if (fromUser) { lastAct = Date.now(); clearTimeout(moodTimer); moodTimer = setTimeout(updateMood, 1450); }
      const chBox = $("#channels", page), rqBox = $("#required", page);
      const pickScroll = chBox.scrollLeft; chBox.innerHTML = channelPick(); chBox.scrollLeft = pickScroll; bindRows(chBox, false);
      rqBox.innerHTML = rowsHtml(true); bindRows(rqBox, true);
      $("#limitNote", page).textContent = limit ? L.limit_of(state.required.size, limit) : L.premium;
      const w = $("#winners", page); w.textContent = state.winners;
      if (prevWinners !== state.winners) { w.classList.remove("bump"); void w.offsetWidth; w.classList.add("bump"); prevWinners = state.winners; }
      $("#minus", page).disabled = state.winners <= 1; $("#plus", page).disabled = state.winners >= maxWinners;
      $("#quick", page).querySelectorAll(".chip").forEach((c) => c.classList.toggle("on", Number(c.dataset.h) === state.quick));
      const endInput = $("#endAt", page); endInput.value = toLocalInput(state.endAt); endInput.min = toLocalInput(new Date(Date.now() + 60e3));
      $("#utc", page).innerHTML = `${esc(L.tz_hint)}<br>${esc(L.ends_short)} <b class="mono">${fmtUtc(state.endAt)}</b>`;
      if (guardOn) {
        page.querySelectorAll("[data-guard]").forEach((b) => { const on = b.dataset.guard === state.guard; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); });
        $("#guardHint", page).textContent = L.guard_hint[state.guard];
      }
      const len = visibleLength(ta.value.trim()), lim = textLimit();
      $("#count", page).innerHTML = len > lim ? `<span class="over">${len} / ${lim}</span>` : `${len} / ${lim}`;
      $("#meter", page).classList.toggle("over", len > lim);
      $("#meter", page).firstElementChild.style.width = Math.min(100, len / lim * 100) + "%";
      ta.style.height = "auto"; ta.style.height = Math.max(136, ta.scrollHeight) + "px";
      if (online) {
        const th = $("#thumb", page);
        th.classList.toggle("has", !!state.photoUrl); th.style.backgroundImage = state.photoUrl ? `url("${state.photoUrl}")` : "";
        $("#photoTitle", page).textContent = state.photo ? state.photo.name : state.photoFrom ? L.photo_reused : L.photo_add;
        $("#photoHint", page).textContent = state.photo ? (state.photo.size < 1048576 ? `${Math.max(1, Math.round(state.photo.size / 1024))} KB` : `${(state.photo.size / 1048576).toFixed(1)} MB`) : L.photo_hint;
        $("#photoRemove", page).hidden = !(state.photo || state.photoFrom);
      }
      const img = $("#previewImg", page); img.hidden = !state.photoUrl; if (state.photoUrl) img.src = state.photoUrl;
      const ch = channels.find((c) => c.id === state.channel);
      $("#previewHead", page).innerHTML = ch ? `${avatar(ch, true)}<span>${esc(ch.title)}</span>` : "";
      const req = channels.filter((c) => state.required.has(c.id));
      const cond = req.length ? req.map((c) => "• " + (c.username ? `<a href="https://t.me/${esc(c.username)}" target="_blank" rel="noopener">${esc(c.title)}</a>` : esc(c.title))).join("\n") : "• —";
      let html = (ta.value.trim() ? renderUserHtml(ta.value.trim()) : `<span class="sig">${esc(L.ph_text)}</span>`) +
        `\n\n${L.conditions}\n${cond}\n\n${L.winners} <b>${state.winners}</b>\n${L.ends} <b>${fmtUtc(state.endAt)}</b>`;
      if (me.signature && !state.premium) html += `\n\n<i class="sig">${esc(L.signature(me.bot || "bot"))}</i>`;
      $("#preview", page).innerHTML = html;
      const recap = [[0, L.sec_channel, ch ? ch.title : "—"], [1, L.sec_required, String(req.length)], [2, L.sec_winners, String(state.winners)], [2, L.sec_end, fmtShort(state.endAt)]];
      if (guardOn) recap.push([1, L.sec_guard, L.guard[state.guard]]);
      const rc = $("#recap", page);
      rc.innerHTML = recap.map(([n, k, v]) => `<button type="button" data-go="${n}"><span>${esc(k)}</span><b>${esc(v)}</b></button>`).join("");
      rc.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => goTo(Number(b.dataset.go))));
      drawPlans();
      const errs = stepErrors(step), box = $("#errors", page);
      box.hidden = !(triedStep[step] && errs.length); if (!box.hidden) box.textContent = errs.join("\n");
      updateMood();
    }

    async function submit() {
      if (sending) return;
      const bad = [0, 1, 2].find((i) => stepErrors(i).length);
      if (bad !== undefined) { triedStep[bad] = true; showStep(bad); haptic("error"); return; }
      if (!online) {
        const data = JSON.stringify(payload());
        if (inTelegram) tg.sendData(data);
        else { const box = $("#errors", page); box.textContent = L.demo_sent + data; box.hidden = false; }
        return;
      }
      sending = true; mainProgress(true); cat.setMood("check", say, L.say.sending);
      try {
        if (mustPay()) {
          const paid = await buy("post");
          me = API.me;
          if (!paid) { sending = false; mainProgress(false); setStepButton(); render(); return; }
        }
        let body;
        if (state.photo) { body = new FormData(); body.append("form", JSON.stringify(payload())); body.append("photo", state.photo, state.photo.name); }
        else body = payload();
        const g = await api("POST", "/api/giveaways", body);
        haptic("success"); toast(L.published);
        navigate(`#/g/${g.id}?new=1`, true);
      } catch (e) {
        sending = false; mainProgress(false); haptic("error");
        me = API.me = await api("GET", "/api/me").catch(() => API.me); setStepButton(); render(false);
        const box = $("#errors", page); box.textContent = e.message; box.hidden = false;
        cat.setMood("sad", say, L.say.sad); box.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
    onLeave(() => { clearTimeout(moodTimer); mainProgress(false); });
    showStep(0);
  }

  // ================================================================ СТРАНИЦА РОЗЫГРЫША
  async function pageGiveaway(id, isNew) {
    const page = mount(`<div class="skel" style="height:180px;margin-bottom:12px"></div><div class="skel"></div>`);
    let g, query = "", offset = 0, total = 0, people = [], tab = "overview";

    function chart(tl, count) {
      const b = tl.buckets, n = b.length, cum = []; let s = 0;
      b.forEach((v) => { s += v; cum.push(s); });
      const max = Math.max(1, s), W = 300, H = 110;
      const pts = cum.map((v, i) => [(i / (n - 1)) * W, H - (v / max) * (H - 10) - 4]);
      const line = pts.map((p) => p.map((x) => x.toFixed(1)).join(",")).join(" ");
      const last = pts[pts.length - 1];
      return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${count}">
        <defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="currentColor" stroke-width="1" opacity=".25"/></pattern></defs>
        <polygon points="0,${H} ${line} ${W},${H}" fill="url(#hatch)"/>
        <polyline points="${line}" fill="none" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>
        <circle cx="${last[0]}" cy="${last[1]}" r="4" fill="currentColor"/></svg>
        ${count ? "" : `<div class="nobody">${esc(L.nobody)}</div>`}
        <div class="axis"><span>${esc(fmtShort(new Date(tl.start)))}</span><span>${esc(fmtShort(new Date(tl.end)))}</span></div>`;
    }
    const personRow = (p) => `<div class="row person">
      <div class="avatar${p.is_winner ? " fill" : ""}">${initial(p.username || String(p.user_id))}</div>
      <div class="title">${p.username ? "@" + esc(p.username) : `<span class="mono">${p.user_id}</span>`}</div>
      ${p.flagged ? `<span class="pill off">${esc(L.g_flag)}</span>` : ""}
      ${p.is_winner ? `<span class="winner-tag">${esc(L.winner)}</span>` : `<span class="when">${esc(fmtShort(new Date(p.joined_at)))}</span>`}</div>`;

    async function loadPeople(reset) {
      if (reset) { offset = 0; people = []; }
      const res = await api("GET", `/api/giveaways/${id}/participants?offset=${offset}&limit=30&q=${encodeURIComponent(query)}`);
      people = people.concat(res.items); total = res.total; offset = people.length;
      const box = $("#people", page);
      if (!box) return;
      box.innerHTML = people.length ? people.map(personRow).join("") : `<div class="empty">${esc(query ? L.nobody_found : L.nobody)}</div>`;
      $("#more", page).hidden = people.length >= total;
    }

    function draw() {
      const active = g.status === "active", end = new Date(g.end_at);
      const mood = g.drawing ? "check" : active ? (isNew ? "win" : "hero") : g.status === "cancelled" || !g.winners.length ? "sad" : "win";
      const sayText = g.drawing ? L.drawing : active ? (isNew ? L.published : L.say_gw.active) : mood === "win" ? L.say_gw.win : L.say_gw.sad;
      const pill = `<span class="pill ${active ? "live" : g.status === "cancelled" ? "off" : ""}">${esc(active ? L.st_active : g.status === "cancelled" ? L.st_cancelled : L.st_finished)}</span>`;
      const action = (idName, icon, text) => `<button type="button" id="${idName}">${icon}<span>${esc(text)}</span></button>`;
      const guard = g.protection !== "off", alarms = g.blocked + g.flagged;
      const tabs = [["overview", L.t_overview, ""], ["people", L.sec_people, g.participants], ["insight", L.t_insight, ""], ...(guard ? [["guard", L.t_guard, alarms || ""]] : [])];
      if (!tabs.some((x) => x[0] === tab)) tab = "overview";
      page.innerHTML = `
        ${sceneHtml(`${pill}<span>${esc(g.channel.title)}</span>`, `<div class="scene-big ${active ? "mono" : ""}" id="left">${active ? fmtLeft(end - Date.now()) : esc(g.status === "cancelled" ? L.cancelled_title : L.finished_title)}</div>`)}
        <h2 class="gtitle">${esc(g.preview) || "—"}</h2>
        <div class="dock section">${g.post_url ? action("openPost", ICON.open, L.a_post) : ""}${active ? action("edit", ICON.edit, L.edit) + action("finish", ICON.flag, L.finish_now) + action("cancel", ICON.close, L.cancel_gw) : (g.verify ? action("verify", ICON.shield, L.a_verify) : "") + action("repeat", ICON.repeat, L.repeat)}</div>
        <div class="tabs" role="tablist">${tabs.map(([k, n, c]) => `<button type="button" class="tab" role="tab" data-tab="${k}">${esc(n)}<span class="mono" data-n="${k}">${c}</span></button>`).join("")}</div>
        <div data-pane="overview">
          ${g.winners.length ? `<div class="card section">${g.winners.map((w, i) => `<div class="row person">
            <div class="avatar fill">${i + 1}</div>
            <div class="title">${w.username ? "@" + esc(w.username) : `<span class="mono">${w.user_id}</span>`}</div>
            ${w.flagged ? `<span class="pill off">${esc(L.g_flag)}</span>` : ""}
            ${g.status === "finished" ? `<button class="btn sm ghost" data-reroll="${w.user_id}" data-name="${esc(w.username ? "@" + w.username : w.user_id)}">${esc(L.reroll)}</button>` : ""}</div>`).join("")}</div>` : ""}
          <div class="card">
            <div class="trio"><div><b id="cnt">${g.participants}</b><span>${esc(L.stat_people)}</span></div><div><b>${g.winners_count}</b><span>${esc(L.stat_winners)}</span></div><div><b>${g.required.length}</b><span>${esc(L.stat_channels)}</span></div></div>
            <div class="chart" id="chart">${chart(g.timeline, g.participants)}</div>
            <div class="foot">${esc(active ? L.ends_in : L.ends_short.replace(":", ""))}<b class="mono">${esc(fmtUtc(end))}</b></div></div></div>
        <div data-pane="people" class="card"><label class="search">${ICON.search}<input id="q" type="search" placeholder="${esc(L.search_ph)}" value="${esc(query)}"></label>
            <div id="people"><div class="empty">…</div></div><button class="more" id="more" hidden>${esc(L.load_more)}</button></div>
        <div data-pane="insight" id="insight"><div class="skel"></div></div>
        ${guard ? `<div data-pane="guard"><div class="card" id="guardBox"><div class="empty">…</div></div><p class="hint">${esc(L.guard[g.protection])}: ${esc(L.guard_hint[g.protection])}</p></div>` : ""}`;
      const showTab = () => {
        page.querySelectorAll("[data-tab]").forEach((b) => { const sel = b.dataset.tab === tab; b.classList.toggle("on", sel); b.setAttribute("aria-selected", sel); });
        page.querySelectorAll("[data-pane]").forEach((el) => { el.hidden = el.dataset.pane !== tab; });
      };
      page.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; haptic("select"); showTab(); if (tab === "insight") loadInsight(); }));
      showTab();
      const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood(mood, $("#say", page), sayText);
      const on = (sel, fn) => { const el = $(sel, page); if (el) el.addEventListener("click", fn); };
      on("#openPost", () => openTg(g.post_url));
      on("#edit", openEditor);
      on("#verify", () => openPage(g.verify));
      on("#repeat", () => navigate(`#/new?from=${id}`));
      on("#finish", async () => {
        if (!(await confirmBox(L.confirm_finish))) return;
        cat.setMood("check", $("#say", page), L.say.check);
        const drum = openDrum(people.map(personName));
        try {
          await api("POST", `/api/giveaways/${id}/finish`);
          isNew = false; await load(); await drum.reveal(g.winners.map(personName));
        } catch (e) { drum.close(); haptic("error"); alertBox(e.message); await load(); }
      });
      on("#cancel", async () => {
        if (!(await confirmBox(L.confirm_cancel))) return;
        try { await api("POST", `/api/giveaways/${id}/cancel`); haptic("warning"); toast(L.cancelled_toast); await load(); }
        catch (e) { alertBox(e.message); }
      });
      page.querySelectorAll("[data-reroll]").forEach((b) => b.addEventListener("click", async () => {
        if (!(await confirmBox(L.confirm_reroll(b.dataset.name)))) return;
        b.disabled = true;
        try { await api("POST", `/api/giveaways/${id}/reroll`, { user_id: Number(b.dataset.reroll) }); haptic("success"); toast(L.rerolled_toast); await load(); }
        catch (e) { b.disabled = false; alertBox(e.message); }
      }));
      let debounce;
      $("#q", page).addEventListener("input", (e) => { clearTimeout(debounce); debounce = setTimeout(() => { query = e.target.value.trim(); loadPeople(true); }, 300); });
      on("#more", () => loadPeople(false));
      loadPeople(true); loadGuard();
      if (tab === "insight") loadInsight();
    }

    async function loadInsight() {
      const box = $("#insight", page);
      if (!g.premium) {
        const free = API.me.premium, have = free || API.me.credits;
        box.innerHTML = `<div class="locked"><div class="ghost-bars" aria-hidden="true">${[30, 55, 42, 78, 64, 92, 70].map((h) => `<i style="height:${h}%"></i>`).join("")}</div>
          <p>${esc(L.in_locked)}</p><button type="button" class="btn block" id="unlock">${esc(have ? L.in_open_have : L.in_open(API.me.prices.post))}</button></div>`;
        if (free) $("#unlock", box).textContent = L.in_open_sub;
        $("#unlock", box).addEventListener("click", async (e) => {
          e.currentTarget.disabled = true;
          try {
            if (have || await buy("post")) {
              await api("POST", `/api/giveaways/${id}/upgrade`); API.me = await api("GET", "/api/me"); haptic("success"); await load(); return;
            }
          } catch (err) { haptic("error"); alertBox(err.message); }
          if (box.isConnected) loadInsight();
        });
        return;
      }
      let d;
      try { d = await api("GET", `/api/giveaways/${id}/insight?tz=${new Date().getTimezoneOffset()}`); }
      catch (e) { box.innerHTML = `<div class="errors">${esc(e.message)}</div>`; return; }
      const total = d.channels.reduce((sum, c) => sum + c.gained, 0), top = Math.max(1, ...d.channels.map((c) => c.gained));
      const most = Math.max(...d.hours), best = d.hours.indexOf(most), pct = (a, b) => (b ? Math.round(a / b * 100) : 0), hh = (h) => `${pad(h % 24)}:00`;
      const bar = (value, max, extra = "") => `<div class="hbar"><i style="width:${max ? value / max * 100 : 0}%">${extra}</i></div>`;
      box.innerHTML = `${d.partial ? `<p class="hint" style="margin:0 0 14px">${esc(L.in_partial)}</p>` : ""}
        <div class="card pad section"><div class="big-new"><b class="mono">+${total}</b><span>${esc(L.in_new)}<small>${esc(L.in_new_t)}</small></span></div>
          ${total ? d.channels.map((c) => `<div class="gain"><div><span>${esc(c.title)}</span><b class="mono">+${c.gained}</b></div>${bar(c.gained, top)}
            ${c.checked ? `<small>${esc(L.in_stay(c.stayed, c.checked))} · ${pct(c.stayed, c.checked)}%</small>` : ""}</div>`).join("") : `<p class="hint">${esc(L.in_none)}</p>`}
          ${total && d.retention_due ? `<p class="hint">${esc(L.in_due(new Date(Math.max(new Date(d.retention_due), Date.now())).toLocaleDateString(LANG === "ru" ? "ru-RU" : "en-GB", { day: "numeric", month: "long" })))}</p>` : ""}</div>
        ${d.opened ? `<div class="section"><div class="section-title">${esc(L.in_funnel)}<span class="rule"></span><span class="aside">${pct(d.joined, d.opened)}%</span></div>
          <div class="funnel"><div><span>${esc(L.in_opened)}</span>${bar(d.opened, d.opened)}<b class="mono">${d.opened}</b></div><div><span>${esc(L.in_joined)}</span>${bar(d.joined, d.opened)}<b class="mono">${d.joined}</b></div></div></div>` : ""}
        ${most ? `<div class="section"><div class="section-title">${esc(L.in_hours)}<span class="rule"></span></div><div class="card pad"><p class="hours-say" id="hourSay" aria-live="polite"></p>
          <div class="hours">${d.hours.map((n, h) => `<button type="button" data-h="${h}" class="${n === most ? "top" : ""}" aria-label="${hh(h)}–${hh(h + 1)}: ${n}"><i style="height:${n ? Math.max(4, Math.round(n / most * 72)) : 0}px"></i></button>`).join("")}</div>
          <div class="hours-axis mono"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div></div></div>` : ""}`;
      const sayHour = (h) => { $("#hourSay", box).textContent = h === null ? L.in_best(hh(best), hh(best + 1)) : `${hh(h)}–${hh(h + 1)}: ${d.hours[h]}`; };
      if (most) {
        let chosen = null; sayHour(null);
        box.querySelectorAll("[data-h]").forEach((b) => b.addEventListener("click", () => {
          const h = Number(b.dataset.h); chosen = chosen === h ? null : h; haptic("select"); sayHour(chosen);
          box.querySelectorAll("[data-h]").forEach((x) => x.classList.toggle("on", Number(x.dataset.h) === chosen));
        }));
      }
    }

    // Барабан: пока сервер выбирает победителей, крутим имена, потом показываем тех, кого он выбрал.
    function openDrum(names) {
      const box = document.createElement("div"); box.className = "drum"; box.setAttribute("role", "dialog"); box.setAttribute("aria-live", "polite");
      box.innerHTML = `<div class="drum-cat"></div><p id="drumSay">${esc(L.drum_wait)}</p><div class="drum-win"><span id="drumName">🐾</span></div>
        <ol id="drumList" hidden></ol><button type="button" class="btn block" id="drumOk" hidden>${esc(L.drum_ok)}</button>`;
      const cat = klyaksa(); $(".drum-cat", box).appendChild(cat); cat.setMood("check");
      document.body.appendChild(box); hideMain();
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, el = $("#drumName", box), started = Date.now();
      // Лента: имена дважды подряд, одна непрерывная прокрутка на половину высоты — стык не виден.
      if (!calm && names.length > 1) {
        el.className = "reel"; el.style.animationDuration = `${names.length * 0.1}s`;
        el.innerHTML = names.concat(names, names[0]).map((n) => `<b>${esc(n)}</b>`).join("");
        el.style.setProperty("--shift", `${names.length * -34}px`);
      }
      const close = () => box.remove();
      onLeave(close);
      $("#drumOk", box).addEventListener("click", close);
      return {
        close,
        async reveal(winners) {
          await new Promise((done) => setTimeout(done, calm ? 0 : Math.max(0, 2200 - (Date.now() - started))));
          el.className = ""; if (calm || names.length > 1) el.textContent = "🐾";
          haptic(winners.length ? "success" : "warning");
          cat.setMood(winners.length ? "win" : "sad");
          $("#drumSay", box).textContent = !winners.length ? L.drum_none : winners.length === 1 ? L.drum_one : L.drum_many;
          if (winners.length === 1) { el.textContent = winners[0]; box.classList.add("hit"); }
          else {
            $(".drum-win", box).hidden = true;
            const list = $("#drumList", box); list.hidden = !winners.length;
            list.innerHTML = winners.map((w, n) => `<li style="animation-delay:${Math.min(n, 10) * 120}ms">${esc(w)}</li>`).join("");
          }
          $("#drumOk", box).hidden = false;
        },
      };
    }

    const personName = (p) => (p.username ? "@" + p.username : `ID ${p.user_id}`);
    async function loadGuard() {
      const box = $("#guardBox", page);
      if (!box) return;
      let data;
      try { data = await api("GET", `/api/giveaways/${id}/protection`); } catch (e) { box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
      const active = g.status === "active";
      const row = (p, reason, action) => `<div class="row person"><div class="avatar">${initial(personName(p))}</div>
        <div class="title">${esc(personName(p))}<small>${esc(L.g_reason[reason] || "")}${reason !== "owner" && p.match ? " " + esc(personName(p.match)) : ""}</small></div>${action}</div>`;
      const group = (title, rows) => rows.length ? `<div class="group-title">${esc(title)}<span class="mono">${rows.length}</span></div>${rows.join("")}` : "";
      box.innerHTML = (group(L.g_flagged, data.flagged.map((p) => row(p, "similar", active
          ? `<button class="btn sm danger" data-act="exclude" data-uid="${p.user_id}" data-name="${esc(personName(p))}">${esc(L.g_exclude)}</button>` : "")))
        + group(L.g_blocked, data.blocked.map((p) => row(p, p.reason, p.allowed ? `<span class="pill">${esc(L.g_allowed)}</span>` : active
          ? `<button class="btn sm ghost" data-act="allow" data-uid="${p.user_id}">${esc(L.g_allow)}</button>` : ""))))
        || `<div class="empty">${esc(L.g_none)}</div>`;
      box.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", async () => {
        const act = b.dataset.act;
        if (act === "exclude" && !(await confirmBox(L.g_confirm_exclude(b.dataset.name)))) return;
        b.disabled = true;
        try {
          await api("POST", `/api/giveaways/${id}/protection`, { action: act, user_id: Number(b.dataset.uid) });
          haptic("success"); toast(act === "allow" ? L.g_allow_toast : L.g_exclude_toast);
          if (act === "exclude") await load(); else await loadGuard();
        } catch (e) { b.disabled = false; alertBox(e.message); }
      }));
    }

    function openEditor() {
      const bg = document.createElement("div"); bg.className = "sheet-bg";
      const sh = document.createElement("div"); sh.className = "sheet"; sh.setAttribute("role", "dialog");
      sh.innerHTML = `<div class="grab"></div><h2>${esc(L.edit_title)}</h2>
        <div class="card section"><textarea id="eText">${esc(g.text)}</textarea><div class="meter" id="eMeter"><i></i></div>
          <div class="counter"><span></span><span class="mono" id="eCount"></span></div></div>
        <div class="card section"><div class="pad"><input class="field" type="datetime-local" id="eEnd"></div><div class="utc" id="eUtc"></div></div>
        <div class="errors" id="eErr" hidden></div>
        <button class="btn block" id="eSave">${esc(L.save)}</button>`;
      document.body.append(bg, sh);
      requestAnimationFrame(() => { bg.classList.add("show"); sh.classList.add("show"); });
      const close = () => { bg.classList.remove("show"); sh.classList.remove("show"); setTimeout(() => { bg.remove(); sh.remove(); }, 300); hideMain(); };
      bg.addEventListener("click", close);
      onLeave(() => { bg.remove(); sh.remove(); });
      const et = $("#eText", sh), ee = $("#eEnd", sh);
      let end = new Date(g.end_at);
      ee.value = toLocalInput(end); ee.min = toLocalInput(new Date(Date.now() + 60e3));
      const upd = () => {
        const len = visibleLength(et.value.trim()), lim = g.text_limit;
        $("#eCount", sh).textContent = `${len} / ${lim}`;
        $("#eMeter", sh).classList.toggle("over", len > lim);
        $("#eMeter", sh).firstElementChild.style.width = Math.min(100, len / lim * 100) + "%";
        et.style.height = "auto"; et.style.height = Math.max(136, et.scrollHeight) + "px";
        $("#eUtc", sh).innerHTML = `${esc(L.ends_short)} <b>${fmtUtc(end)}</b>`;
      };
      et.addEventListener("input", upd);
      ee.addEventListener("change", () => { const d = new Date(ee.value); if (!isNaN(d)) { end = roundMin(d); upd(); } });
      upd();
      $("#eSave", sh).addEventListener("click", async () => {
        const body = {};
        if (et.value.trim() !== g.text) body.t = et.value.trim();
        if (end.getTime() !== new Date(g.end_at).getTime()) body.e = end.toISOString();
        if (!Object.keys(body).length) { close(); return; }
        $("#eSave", sh).disabled = true;
        try { await api("PATCH", `/api/giveaways/${id}`, body); haptic("success"); toast(L.saved); close(); await load(); }
        catch (e) { $("#eSave", sh).disabled = false; const box = $("#eErr", sh); box.textContent = e.message; box.hidden = false; haptic("error"); }
      });
    }

    async function load() {
      try { g = await api("GET", `/api/giveaways/${id}`); draw(); }
      catch (e) { page.innerHTML = `<div class="errors">${esc(e.message)}</div>`; }
    }
    await load();
    every(1000, () => { if (g && g.status === "active") { const el = $("#left", page); if (el) el.textContent = fmtLeft(new Date(g.end_at) - Date.now()); } });
    // Живое обновление: счётчик участников и график, пока розыгрыш идёт.
    every(10000, async () => {
      if (!g || (g.status !== "active" && !g.drawing) || $(".sheet") || $(".drum")) return;
      try {
        const fresh = await api("GET", `/api/giveaways/${id}`);
        if (fresh.status !== g.status || fresh.drawing !== g.drawing) { g = fresh; draw(); return; }
        const guardChanged = fresh.blocked !== g.blocked || fresh.flagged !== g.flagged;
        if (guardChanged) { loadGuard(); const n = $('[data-n="guard"]', page); if (n) n.textContent = fresh.blocked + fresh.flagged || ""; }
        if (fresh.participants === g.participants) g = fresh;
        else {
          g = fresh;
          const c = $("#cnt", page); c.textContent = g.participants; c.classList.remove("bump"); void c.offsetWidth; c.classList.add("bump");
          $("#chart", page).innerHTML = chart(g.timeline, g.participants);
          $('[data-n="people"]', page).textContent = g.participants;
          if (!query && offset <= 30) loadPeople(true);
        }
      } catch (e) {}
    });
  }

  // ================================================================ КАНАЛЫ
  async function pageChannels() {
    const page = mount(`${sceneHtml(esc(L.channels))}<div class="grid2" id="list"><div class="skel"></div><div class="skel"></div></div>
      <p class="hint">${esc(L.connect_hint)}</p>
      <p class="hint">${esc(L.connect_alt)} <a href="#" id="viaChat">${esc(L.connect_chat)}</a></p>`);
    $("#viaChat", page).addEventListener("click", (e) => { e.preventDefault(); pickInChat().catch((err) => alertBox(err.message)); });
    const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("hero");
    let count = -1, poll = null;
    async function load() {
      const chans = await api("GET", "/api/channels");
      if (count >= 0 && chans.length > count) { clearInterval(poll); haptic("success"); cat.setMood("win", say, L.ch_new); }
      else if (chans.length !== count) cat.setMood("hero", say, L.ch_say(chans.length));
      count = chans.length;
      $("#list", page).innerHTML = chans.map((c) => `<div class="tile chan-tile"><div class="avatar fill">${initial(c.title)}</div>
          <button type="button" class="tile-x" data-del="${c.id}" data-title="${esc(c.title)}" aria-label="${esc(L.remove)}">${ICON.close}</button>
          <strong>${esc(c.title)}</strong><span>${c.username ? "@" + esc(c.username) : "&nbsp;"}</span></div>`).join("")
        + `<button type="button" class="tile tile-add" id="connect">${ICON.plus}<strong>${esc(L.ch_add)}</strong></button>`;
      $("#connect", page).addEventListener("click", connect);
      page.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!(await confirmBox(L.confirm_remove(b.dataset.title)))) return;
        try { await api("DELETE", `/api/channels/${b.dataset.del}`); toast(L.removed); haptic("warning"); await load(); }
        catch (e) { alertBox(e.message); }
      }));
    }
    // Бот подключает канал, когда получит выбор от Telegram, — ждём его в списке.
    function waitForChannel() {
      let n = 0; clearInterval(poll);
      poll = setInterval(() => { if (++n > 20) clearInterval(poll); load().catch(() => {}); }, 2000);
    }
    onLeave(() => clearInterval(poll));
    async function pickInChat(done) {
      if (!done) await api("POST", "/api/channels/pick?chat=1");
      toast(L.pick_sent);
      setTimeout(() => tg && tg.close && tg.close(), 900);
    }
    async function connect() {
      const btn = $("#connect", page); btn.disabled = true;
      try {
        // Системный выбор канала прямо в приложении; в старых версиях Telegram — тот же выбор в чате.
        if (tg && typeof tg.requestChat === "function") {
          const { id } = await api("POST", "/api/channels/pick");
          if (!id) return await pickInChat(true);
          try { tg.requestChat(id, (ok) => { if (ok !== false) waitForChannel(); }); return; } catch (e) {}
        }
        await pickInChat();
      } catch (e) { alertBox(e.message); }
      finally { btn.disabled = false; }
    }
    const refresh = () => { if (!document.hidden) load().catch(() => {}); };
    document.addEventListener("visibilitychange", refresh);
    if (tg && tg.onEvent) tg.onEvent("activated", refresh);
    onLeave(() => { document.removeEventListener("visibilitychange", refresh); if (tg && tg.offEvent) tg.offEvent("activated", refresh); });
    await load().catch((e) => { $("#list", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; });
  }

  // ================================================================ УЧАСТИЕ
  // Характеристики браузера сворачиваются в хэш прямо здесь: сами значения на сервер не уходят.
  async function fingerprint() {
    let gpu = "";
    try {
      const gl = document.createElement("canvas").getContext("webgl"), ext = gl.getExtension("WEBGL_debug_renderer_info");
      gpu = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : "";
    } catch (e) {}
    const sides = [screen.width, screen.height].sort((a, b) => a - b);
    const parts = [navigator.userAgent, (navigator.languages || []).join(), Intl.DateTimeFormat().resolvedOptions().timeZone, ...sides,
      window.devicePixelRatio, screen.colorDepth, navigator.hardwareConcurrency, navigator.deviceMemory, navigator.maxTouchPoints, gpu];
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(parts.join("|")));
    return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  async function pageJoin(code) {
    const page = mount(`${sceneHtml()}<div id="body"><div class="skel"></div></div>
      <button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat);
    cat.setMood("check", say, L.j_loading);
    const url = `/api/join/${code}`;
    let g = null, busy = false, blocked = null, unfolded = false;
    const ready = () => g.conditions.every((c) => c.ok);

    function draw() {
      const end = new Date(g.end_at);
      let mood = "hero", text = L.j_need, main = [L.j_close, () => tg && tg.close && tg.close()];
      if (blocked) { mood = "sad"; text = blocked; }
      else if (g.status === "cancelled") { mood = "sad"; text = L.j_cancelled; }
      else if (g.drawing) { mood = "check"; text = L.drawing; }
      else if (g.status === "finished") { mood = g.won ? "win" : g.joined ? "wave" : "hero"; text = g.won ? L.j_won : g.joined ? L.j_lost : L.j_closed; }
      else if (g.removed) { mood = "sad"; text = L.j_removed; }
      else if (g.joined) { mood = "win"; text = L.j_joined; }
      else if (!g.open) { mood = "check"; text = L.j_closed; }
      else if (ready()) { mood = "wave"; text = L.j_ready; main = [L.j_btn, () => start()]; }
      else main = [L.j_check, recheck];
      cat.setMood(mood, say, text);
      setMain(...main);
      const extras = g.joined && g.open && !blocked ? `<div class="duo"><button type="button" class="tile act" id="notify" ${g.notify ? "disabled" : ""}>${ICON[g.notify ? "check" : "bell"]}<strong>${esc(g.notify ? L.j_notify_on : L.j_notify)}</strong></button>
          <button type="button" class="tile act" id="invite">${ICON.open}<strong>${esc(L.j_invite)}</strong></button></div>` : "";
      const ticket = g.ticket || g.verify ? `<div class="fair section">${g.ticket ? `<div><small>${esc(L.j_ticket)}</small><b class="mono">${esc(g.ticket)}</b></div>` : ""}
          ${g.verify ? `<button type="button" class="btn sm" id="verify">${esc(L.j_verify)}</button>` : `<p>${esc(L.j_fair)}</p>`}</div>` : "";
      const showConditions = g.open && !g.joined && !g.removed && !blocked;
      $("#kick", page).textContent = g.channel;
      const winners = g.status === "finished" && !g.drawing ? `<div class="section"><div class="section-title">${esc(L.sec_winners_list)}<span class="rule"></span></div><div class="card">${g.winners.length
        ? g.winners.map((w, i) => `<div class="row"><div class="avatar fill">${i + 1}</div><div class="title">${w.username ? "@" + esc(w.username) : "—"}</div>${w.me ? `<span class="winner-tag">${esc(L.j_you)}</span>` : ""}</div>`).join("")
        : `<div class="empty">${esc(L.j_nowinners)}</div>`}</div></div>` : "";
      $("#body", page).innerHTML = `${winners}${extras}${ticket}
        <div class="ticket section"><div class="ticket-body ${unfolded ? "" : "fold"}" id="tbody">${renderUserHtml(g.text)}</div>
          <button type="button" class="ticket-more" id="unfold" hidden>${esc(L.show_all)}</button>
          <div class="trio ticket-stub"><div><b>${g.participants}</b><span>${esc(L.stat_people)}</span></div><div><b>${g.winners_count}</b><span>${esc(L.stat_winners)}</span></div>
            <div><b id="jleft">${g.open ? fmtLeft(end - Date.now()) : "—"}</b><span>${esc(g.open ? L.ends_in : L.ended)}</span></div></div></div>
        ${showConditions ? `<div class="section"><div class="section-title">${esc(L.j_conditions)}<span class="rule"></span><span class="aside">${esc(L.limit_of(g.conditions.filter((c) => c.ok).length, g.conditions.length))}</span></div>
          <div class="card">${g.conditions.map((c) => `<div class="row ${c.ok ? "on" : ""}"><div class="avatar">${initial(c.title)}</div><div class="title">${esc(c.title)}</div>
            ${c.ok === null ? `<span class="meta">${esc(L.j_unknown)}</span>` : ""}${!c.ok && c.url ? `<button type="button" class="btn sm" data-sub="${esc(c.url)}">${esc(L.j_subscribe)}</button>` : `<div class="mark"></div>`}</div>`).join("")}</div>
          ${g.protected ? `<p class="hint">${esc(L.j_guard)} <a href="privacy.html" target="_blank" rel="noopener">${esc(L.j_privacy)}</a></p>` : ""}</div>` : ""}`;
      if (g.verify) $("#verify", page).addEventListener("click", () => openPage(g.verify + (g.ticket ? `&t=${g.ticket}` : "")));
      if (extras) {
        $("#notify", page).addEventListener("click", askNotify);
        $("#invite", page).addEventListener("click", () => { haptic(); openTg(`https://t.me/share/url?url=${encodeURIComponent(g.link)}&text=${encodeURIComponent(L.j_invite_text)}`); });
      }
      const tb = $("#tbody", page), un = $("#unfold", page);
      un.hidden = unfolded || tb.scrollHeight <= tb.clientHeight + 4;
      un.addEventListener("click", () => { unfolded = true; tb.classList.remove("fold"); un.hidden = true; });
      page.querySelectorAll("[data-sub]").forEach((b) => b.addEventListener("click", () => { haptic(); openTg(b.dataset.sub); }));
    }

    async function load() { g = await api("GET", url); draw(); }
    async function askNotify() {
      const btn = $("#notify", page); btn.disabled = true;
      try {
        // Разрешение писать первым даёт сам Telegram; старые версии этого не умеют — тогда просто пробуем.
        if (tg && inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("6.9")) {
          const ok = await new Promise((resolve) => tg.requestWriteAccess(resolve));
          if (!ok) { toast(L.j_no_access); btn.disabled = false; return; }
        }
        await api("POST", `${url}/notify`);
        g.notify = true; haptic("success"); draw();
      } catch (e) { haptic("error"); alertBox(e.message); btn.disabled = false; }
    }
    async function recheck() {
      if (busy) return;
      busy = true; mainProgress(true); cat.setMood("check", say, L.say.check);
      try { await load(); if (g.open && !g.joined && !ready()) { haptic("warning"); toast(L.j_still); } else haptic("success"); }
      catch (e) { draw(); alertBox(e.message); }
      finally { busy = false; mainProgress(false); }
    }
    async function start(note) {
      if (busy) return;
      if (!g.protected) return submit({});
      busy = true; mainProgress(true);
      try { openChallenge(await api("POST", `${url}/challenge`), note); }
      catch (e) { haptic("error"); alertBox(e.message); }
      finally { busy = false; mainProgress(false); }
    }

    function openChallenge(ch, note) {
      const old = $(".toast"); if (old) old.classList.remove("show");
      const bg = document.createElement("div"); bg.className = "sheet-bg";
      const sh = document.createElement("div"); sh.className = "sheet"; sh.setAttribute("role", "dialog"); sh.setAttribute("aria-label", L.ch_title);
      sh.innerHTML = `<div class="grab"></div><p class="hint" style="margin:0 0 4px">${note ? `<b>${esc(note)}</b>` : esc(L.ch_title)}</p><h2>${esc(L.ch_mood[ch.mood])}</h2>
        <div class="catgrid">${ch.options.map((svg, i) => `<button type="button" data-i="${i}" aria-label="${i + 1}">${svg}</button>`).join("")}</div>
        <p class="hint" style="text-align:center">${esc(L.ch_hint)}</p>`;
      document.body.append(bg, sh);
      requestAnimationFrame(() => { bg.classList.add("show"); sh.classList.add("show"); });
      const remove = () => { bg.remove(); sh.remove(); };
      const close = () => { bg.classList.remove("show"); sh.classList.remove("show"); setTimeout(remove, 300); };
      bg.addEventListener("click", close); onLeave(remove);
      sh.querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () => {
        if (busy) return;
        b.classList.add("on"); haptic("select"); close();
        submit({ challenge: ch.id, answer: Number(b.dataset.i) });
      }));
    }

    async function submit(body) {
      if (busy) return;
      busy = true; mainProgress(true); cat.setMood("check", say, L.say.check);
      let retry = "";
      try {
        if (g.protected) body.fp = await fingerprint();
        await api("POST", url, body);
        haptic("success"); await load();
      } catch (e) {
        haptic("error");
        if (e.code === "blocked") { blocked = e.message; draw(); }
        else {
          if (e.code === "challenge") retry = e.message; else alertBox(e.message);
          await load().catch(() => draw());
        }
      } finally { busy = false; mainProgress(false); }
      if (retry) start(retry);
    }

    // Вернулись из канала — сразу перепроверяем подписку.
    const refresh = () => { if (!document.hidden && g && g.open && !g.joined && !busy && !blocked && !$(".sheet")) load().catch(() => {}); };
    document.addEventListener("visibilitychange", refresh);
    if (tg && tg.onEvent) tg.onEvent("activated", refresh);
    onLeave(() => { document.removeEventListener("visibilitychange", refresh); if (tg && tg.offEvent) tg.offEvent("activated", refresh); });
    try { await load(); }
    catch (e) { cat.setMood("sad", say, e.message); $("#body", page).innerHTML = ""; return; }
    every(1000, () => { const el = $("#jleft", page); if (el && g.open) el.textContent = fmtLeft(new Date(g.end_at) - Date.now()); });
  }

  // ================================================================ НЕТ СВЯЗИ
  function pageOffline() {
    const page = mount(`${sceneHtml(esc(L.offline_title))}
      <button class="btn block" id="retry">${esc(L.retry)}</button>`);
    const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood("sad", $("#say", page), L.offline_text);
    $("#retry", page).addEventListener("click", boot);
  }

  // ---------------------------------------------------------------- запуск
  // С какого экрана начать: ссылка t.me/бот?startapp=… или параметр ?p=… у кнопки в чате.
  function entryRoute() {
    const start = (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || new URLSearchParams(location.search).get("p") || "";
    if (start === "new") return "#/new";
    if (start === "premium") return "#/premium";
    if (/^g\d+$/.test(start)) return `#/g/${start.slice(1)}`;
    if (/^j_[\w-]+$/.test(start)) return `#/j/${start.slice(2)}`;
    return "#/";
  }
  async function boot() {
    app.innerHTML = `<div class="skel" style="height:200px;margin-top:20px"></div>`;
    // Telegram кладёт после # свои данные запуска (tgWebAppData=…). SDK их уже прочитал, а роутеру они мешают.
    if (!location.hash.startsWith("#/") || location.hash.includes("tgWebApp")) {
      history.replaceState(null, "", location.pathname + location.search + entryRoute());
    }
    if (inTelegram) {
      const guest = location.hash.startsWith("#/j/") ? "?guest=1" : "";
      try { API.me = await api("GET", "/api/me" + guest); API.ok = true; } catch (e) { API.ok = false; }
    }
    route();
  }
  boot();
})();
