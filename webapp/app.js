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
  const LANG_KEY = `kl_lang_${(tgUser && tgUser.id) || 0}`; // у каждого аккаунта на телефоне свой
  const picked = (() => { try { const v = localStorage.getItem(LANG_KEY); return v === "ru" || v === "en" ? v : ""; } catch (e) { return ""; } })(); // язык, выбранный в профиле
  const LANG = (legacy && legacy.lg) || picked || (/^(ru|uk|be|kk)/i.test(tgLang) ? "ru" : "en");
  const I18N = {
    ru: {
      brand: "Клякса", channels: "Каналы", back: "Назад",
      hello: (n) => `Привет${n ? ", " + n : ""}!`,
      hello_active: (k) => k ? `${k} ${plural(k, "розыгрыш идёт", "розыгрыша идут", "розыгрышей идут")}, я слежу` : "Тихо тут. Запустим розыгрыш?",
      nav: { home: "Главная", list: "Розыгрыши", add: "Создать", channels: "Каналы", me: "Профиль" },
      hm_quiet: "Тихо тут. Запустим розыгрыш?", hm_first: "Давай начнём!", hm_next: "Скоро итоги", hm_mine: "Ты участвуешь", hm_all: "Все розыгрыши", hm_also: "Ещё идут",
      hm_new: "Создать розыгрыш", hm_new_t: "Займёт минуту: текст, канал, срок. Остальное сделаю я.", hm_ideas: "Или начни с шаблона",
      hm_steps_title: "Три шага до розыгрыша", hm_steps: [["Подключи канал", "Одно касание, права выдаст Telegram"], ["Создай розыгрыш", "Есть готовые шаблоны"], ["Отдыхай", "Итоги я подведу сама и вовремя"]], hm_connect: "Подключить канал",
      hm_own: "Проведи свой розыгрыш", hm_own_t: "Подключи канал, и я помогу", hm_week: (n) => `${plural(n, "новый участник", "новых участника", "новых участников")} за неделю`, cat_tap: "Клякса. Нажми, чтобы получить совет",
      ls_run: "Идут", ls_done: "Завершены", ls_mine: "Участвую", ls_empty_run: "Сейчас ничего не идёт", ls_empty_run_t: "Нажми «Создать» внизу, и я прослежу за всем.", ls_empty_done: "Итогов пока не было", ls_empty_done_t: "Здесь останутся все завершённые розыгрыши и победители.",
      ls_empty_mine: "Ты нигде не участвуешь", ls_empty_mine_t: "Нажми «Участвовать» под постом в канале, и розыгрыш появится здесь.", ls_won: "Ты победил", ls_lost: "Не в этот раз", ls_people: "участников",
      me_free: "Бесплатный тариф", me_pm_t: "Мгновенные призы, конкурсы, расписание и глубокий анализ", me_pm_from: (n) => `от ${n} ⭐`, me_pm_on: "включены", me_tips: "Советы Кляксы", me_total: "Розыгрышей",
      ch_run: "Провести здесь розыгрыш", ch_open: "Открыть в Telegram", ch_private: "закрытый канал", ch_help: "Не получилось?",
      me_work: "Инструменты", me_set: "Настройки", me_theme: "Тема", me_theme_t: "Выбор действует на этом устройстве.", themes: { auto: "Как в Telegram", light: "Светлая", dark: "Тёмная" }, me_lang: "Язык", me_lang_t: "На нём будут приложение, мои сообщения и твои новые посты с розыгрышами.", me_help: "Помощь", me_on: "включены", me_digest: "Письма по пятницам", me_digest_t: "Новые розыгрыши из афиши", me_digest_on: "По пятницам буду писать", me_digest_off: "Больше не присылаю", hm_adv: "Когда публиковать и что разыгрывать, по твоим же розыгрышам", hm_air: "Скорее, началось!",
      inv_hello: "Тебя позвал организатор! После первого розыгрыша вас обоих ждёт золотой пост.", ls_gather: "сбор", ls_air: "в эфире", ls_empty_team: "", ls_empty_team_t: "", air_now: "Начать эфир сейчас", air_ask: "Начать прямой эфир? Приём участников закроется, и победителей увидят все одновременно.",
      j_fair_number: "Победит самый близкий ответ. Если ответы одинаковые, решит публичный маяк случайности.", j_fair_contest: "Победителей выбирают голосованием. При равных голосах решит публичный маяк случайности.",
      me_tour: "Как всё устроено", sounds: "Звуки", sounds_t: "Барабан, печать и мяу",
      more: "Ещё", gw_until: "До итогов", gw_at: (d) => `Итоги ${d}`, gw_was: (d) => `Итоги подведены ${d}`, gw_more_w: (n) => `Ещё ${n}`, gw_nobody: "Пока никого", gw_nobody_t: "Перешли пост друзьям или в другие чаты: первые участники приходят оттуда.", gw_fair_t: "Любой может пересчитать итоги", gw_guard: (x) => `Защита от твинков: ${x}`,
      tpl_title: "Заполнить по шаблону", cr_nochan: "Сначала подключи канал", 
      pm_paid: "Оплачено. Мур!", pm_wait: "Telegram ещё подтверждает оплату. Загляни сюда через минуту, звёзды не пропадут.",
      pm_failed: "Оплата не прошла. Звёзды не списаны.", pm_old: "Обнови Telegram: эта версия не умеет платить звёздами.", pm_terms: "Условия и возврат",
      plan: "Какими чернилами писать", plan_free: "Чёрные", plan_free_t: (n) => `до ${n} каналов, с моей подписью`, plan_free_p: "бесплатно", plan_pm: "Золотые", plan_pm_t: "конкурс, мгновенные призы, расписание, анализ", plan_have: "оплачено",
      plan_pay: (n) => `Оплатить ${n} ⭐ и опубликовать`, plan_ask: (l, p) => `Обычный пост: до ${l} каналов. Сделать золотой пост за ${p} ⭐? Платить нужно только при публикации.`, plan_ask_have: (l) => `Обычный пост: до ${l} каналов. Использовать твой золотой пост?`, plan_toomany: (l) => `Для обычного поста оставь не больше ${l} каналов`,
      t_insight: "Анализ", friends_line: "🎟 <b>Больше шансов:</b> позови друга по своей ссылке и получи ещё один билет, до пяти.",
      go_plan: "Запланировать", go_plan_pay: (n) => `Оплатить ${n} ⭐ и запланировать`, planned: "Поставила в расписание!", plan_ask_time: (p) => `Выход по расписанию входит в золотой пост. Сделать его золотым за ${p} ⭐? Платить нужно только в конце.`, plan_ask_time_have: "Выход по расписанию входит в золотой пост. Использовать твой?", plan_now_again: "Выйдет сразу: расписание есть только у золотого поста",
      word_line: (h) => `🔑 <b>Кодовое слово:</b> ${h || "ищи его в публикациях канала"}`, claim_line: (x) => `🎁 Забрать приз нужно за ${x}, иначе он перейдёт следующему`, prizes_line: "🏆 <b>Призы</b>",
      err_plan: "Время публикации уже прошло.", err_end_first: "Итоги получаются раньше публикации.", err_overlap: "Розыгрыш длиннее, чем пауза между повторами.", err_prizes: "Впиши приз для каждого места или убери лишнее.",
      week_title: "Участники за неделю", week_total: "за 7 дней", week_empty: "За эту неделю новых участников нет", today: "сегодня",
      ideas_title: "Быстрый старт", my_title: "Ты участвуешь", my_won: "победа", my_lost: "не в этот раз",
      tip_title: "Совет Кляксы", tip_next: "Ещё совет",
      tips: ["Перед выбором победителя я ещё раз проверяю подписки. Кто отписался, приз не получит.",
        "Победитель молчит? Открой завершённый розыгрыш и нажми «Переиграть»: выберу другого. А с «Подтверждением приза» это случится само.",
        "Время в постах идёт по твоему часовому поясу. Поменять его можно в профиле.",
        "Впиши призы по местам: они попадут в пост, в итоги и на картинку.",
        "Понравился прошлый розыгрыш? Открой его и нажми «Повторить»: всё заполню за тебя.",
        "Напиши в посте, как победитель получит приз. Меньше вопросов в личке.",
        "Участник может попросить меня написать ему об итогах, и он точно их не пропустит.",
        "Ошибка в посте? Нажми «Изменить» на странице розыгрыша: поправлю прямо в канале.",
        "«Угадай число» оживляет комментарии: спроси, сколько конфет в банке, и победит самый близкий.",
        "Включи прямой эфир, и все увидят победителя в одну секунду. Экран можно вывести на стрим.",
        "Проводи розыгрыш вместе с другим каналом: я покажу, сколько подписчиков принёс каждый."],
      tpl: [
        { k: "flash", n: "Молния", d: "1 победитель · 1 час", w: 1, h: 1, t: "⚡ <b>Розыгрыш-молния!</b>\n\nПриз: …\n\nИтоги уже через час. Жми «Участвовать»!" },
        { k: "day", n: "Приз дня", d: "1 победитель · сутки", w: 1, h: 24, t: "🎁 <b>Приз дня</b>\n\nРазыгрываем: …\n\nПодпишись и жми «Участвовать». Итоги завтра!" },
        { k: "three", n: "Три везунчика", d: "3 победителя · 3 дня", w: 3, h: 72, t: "🏆 <b>Три приза, три победителя!</b>\n\n1. …\n2. …\n3. …\n\nЖми «Участвовать» и зови друзей." },
        { k: "big", n: "Большой розыгрыш", d: "5 победителей · неделя", w: 5, h: 168, t: "🎉 <b>Большой розыгрыш!</b>\n\nГлавный приз: …\nЕщё четырём победителям: …\n\nИтоги через неделю. Удачи!" }],
      repeat: "Повторить", photo_reused: "Фото из прошлого розыгрыша", repeat_fail: "Не смогла открыть прошлый розыгрыш",
      drum_wait: "Мешаю имена…", drawing: "Подвожу итоги…", data_link: "Какие данные я храню", data_del: "Удалить мои данные", data_ask: "Удалить профиль, каналы, розыгрыши и участие, в том числе выигрыши? Вернуть это нельзя.", data_done: "Готово, я всё забыла", drum_one: "Победитель", drum_many: "Победители", drum_none: "Победителей нет: условия никто не выполнил", drum_ok: "Мур, отлично!",
      j_ticket: "Твой билет", j_tickets: "Твои билеты", prize_1: "победитель", prize_2: "победителя", prize_5: "победителей", a_verify: "Проверка", j_verify: "Проверить честность", j_fair: "Победителя определит публичный маяк случайности. После итогов любой сможет пересчитать результат.",
      j_invite: "Позвать друзей", j_invite_text: "Смотри, тут розыгрыш. Я уже участвую!", j_notify: "Сообщить об итогах", j_notify_on: "Напишу тебе об итогах", j_no_access: "Без разрешения я не смогу тебе написать.",
      next_up: "Ближайшие итоги", others: "Ещё идут", done_title: "Завершённые", people_total: "Участников всего",
      steps: ["Пост", "Канал", "Итоги", "Проверка"], next: "Дальше",
      say_step: ["Что разыгрываем?", "Где и на каких условиях?", "Когда итоги и сколько победителей?", "Всё верно? Тогда публикую!"],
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
      count: "Количество", tz_hint: "Время по твоим часам.", tz_post: "В посте будет", 
      join_btn: "Участвовать (0)", publish: "Опубликовать", continue: "Продолжить",
      limit_of: (n, l) => `${n} из ${l}`, premium: "без лимита",
      limit_alert: (l) => `В бесплатном режиме можно выбрать не более ${l} каналов.`,
      link_label: "ссылка", quick: ["+1 час", "+24 часа", "+3 дня", "+7 дней"],
      err_channel: "Сначала подключи канал.", err_text: "Введи текст поста.", err_long: (l) => `Текст длиннее ${l} символов.`,
      err_required: "Выбери хотя бы один канал для подписки.", err_past: "Время окончания должно быть в будущем.",
      err_far: "Розыгрыш не может длиться больше года.", err_bytes: "Текст слишком длинный — сократи его.",
      err_photo_type: "Не смогла открыть этот файл. Попробуй JPG или PNG.", err_photo_size: "Картинка больше 10 МБ.",
      ph_text: "Текст поста…", conditions: "📢 <b>Условие участия</b> — подписка на:",
      winners: "🏆 Победителей:", ends: "⏰ Итоги:",
      signature: (b) => `Розыгрыш создан через @${b}`,
      demo: "Демо-режим: страница открыта не из Telegram, данные никуда не отправятся.",
      demo_sent: "Демо-режим: данные сформированы, но не отправлены.\n",
      demo_channels: ["Мой канал", "Канал партнёра", "Новости проекта"],
      say: { wave: "Привет! Начнём с текста поста?", check: "Так-так, смотрю…", hero: "Хорошо идём. Что дальше?",
             win: "Красота! Жми «Опубликовать» внизу", sad: "Ой, кое-что не так — смотри ниже", sending: "Публикую…" },
      published: "Опубликовано!",
      // страница розыгрыша
      open_post: "Открыть пост", edit: "Изменить", finish_now: "Завершить и выбрать победителей", cancel_gw: "Отменить розыгрыш",
      confirm_finish: "Завершить розыгрыш сейчас и выбрать победителей?", confirm_cancel: "Отменить розыгрыш без выбора победителей?",
      confirm_reroll: (n) => `Заменить победителя ${n}? Он выбывает из розыгрыша.`,
      reroll: "Переиграть", sec_dynamics: "Динамика участников", sec_winners_list: "Победители", sec_people: "Участники",
      sec_post: "Текст поста", search_ph: "Поиск по @username или ID", load_more: "Показать ещё", nobody: "Пока никого нет.",
      nobody_found: "Никого не нашлось.", winner: "победитель",
      edit_title: "Изменить розыгрыш", save: "Сохранить", saved: "Сохранено, пост обновлён", saved_short: "Сохранено",
      finished_toast: "Итоги подведены!", cancelled_toast: "Розыгрыш отменён", rerolled_toast: "Победитель переигран",
      say_gw: { active: "Слежу за участниками", win: "Тянула честно, лапой клянусь!", sad: "Этот розыгрыш не состоялся.", plan: "Сижу, жду своего часа" },
      gw_out: "Выйдет через", gw_ends_at: "Итоги", pl_publish: "Выпустить", ask_publish: "Опубликовать прямо сейчас, не дожидаясь срока?", pl_skip: "Пропустить один раз", pl_skipped: (d) => `Теперь выйдет ${d}`, pl_remove: "Убрать из расписания", ask_remove: "Убрать розыгрыш из расписания? В канале он не появится.", pl_removed: "Убрала из расписания", pl_text: "Что выйдет",
      w_claimed: "забирает приз", w_wait: (d) => `ждём ответа до ${d}`, w_got: "приз вручён", w_lost: "пишет, что приз не дошёл", reroll_claimed: (n) => `${n} уже забирает приз. Всё равно заменить?`,
      pic_story: "В сторис", pic_chat: "Прислать в чат", pic_sent: "Картинки ждут в чате", pic_old: "Обнови Telegram: эта версия не умеет делиться в сторис.", pic_text: (c) => `Итоги розыгрыша${c ? ` в канале «${c}»` : ""}`,
      af_row: "Афиша", af_state: { none: "не показываем", pending: "на проверке", approved: "показываем", rejected: "не прошёл проверку", closed: "закрытый канал" }, af_ask: "Попросить место в афише? Её видят все, кто пользуется Кляксой. Сначала розыгрыш посмотрит модератор.", af_off: "Убрать розыгрыш из афиши?", af_sent: "Отправила модератору", af_gone: "Убрала из афиши",
      ls_plan: "Ждут", ls_out: "до выхода", hm_plan: "В расписании", hm_afisha: "Афиша", hm_afisha_all: "Вся афиша", hm_prize: "Твой приз ждёт!", hm_prize_t: (d) => d ? `Забери до ${d}` : "Открой и забери", hm_claim: "Забрать", me_zone: "Часовой пояс", me_admin: "Панель владельца",
      // каналы
      ch_sub: "Каналы, где можно проводить розыгрыши и требовать подписку.",
      connect: "⚡ Подключить канал в одно касание",
      connect_hint: "Telegram покажет твои каналы и выдаст мне права. Как только подключу, канал появится здесь.",
      connect_alt: "Канал не появился?", connect_chat: "Подключить через чат", pick_sent: "Кнопка выбора ждёт в чате",
      remove: "Отключить", confirm_remove: (t) => `Отключить канал «${t}»?`, removed: "Канал отключён",
      no_channels: "Подключённых каналов пока нет.",
      // участие
      j_loading: "Смотрю, что за розыгрыш…", j_need: "Подпишись на каналы, и я тебя запишу.", j_ready: "Всё выполнено! Жми «Участвовать».",
      j_joined: "Ты в игре! Держу лапки.", j_won: "Ты победил! Организатор скоро напишет.", j_won_short: "Ты победил! Мур-р!", j_lost: "В этот раз не повезло. Лапу на удачу!",
      j_won_claim: "Ты победил! Забирай скорее.", j_won_mine: "Приз твой. Мур-р!", j_word: "Осталось кодовое слово. Знаешь его?", j_word_go: "Проверим слово? Жми «Участвовать».", j_word_bad: "Хм, не то слово…",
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
      no_net: "Нет связи. Проверь интернет и попробуй ещё раз.", no_server: "Не могу ответить прямо сейчас. Попробуй через минуту.", broke: "Ой, у меня что-то сломалось. Я уже записала, что именно, и мы это починим.",
    },
    en: {
      brand: "Klyaksa", channels: "Channels", back: "Back",
      hello: (n) => `Hi${n ? ", " + n : ""}!`,
      hello_active: (k) => k ? `${k} giveaway${k === 1 ? "" : "s"} running, I'm watching` : "It's quiet here. Shall we start a giveaway?",
      nav: { home: "Home", list: "Giveaways", add: "Create", channels: "Channels", me: "Profile" },
      hm_quiet: "It's quiet here. Shall we start a giveaway?", hm_first: "Let's get started!", hm_next: "Ending soon", hm_mine: "You're in", hm_all: "All giveaways", hm_also: "Also running",
      hm_new: "Create a giveaway", hm_new_t: "Takes a minute: text, channel, end time. I do the rest.", hm_ideas: "Or start from a template",
      hm_steps_title: "Three steps to a giveaway", hm_steps: [["Connect a channel", "One tap, Telegram grants the rights"], ["Create a giveaway", "Templates included"], ["Relax", "I'll pick the winners on time"]], hm_connect: "Connect a channel",
      hm_own: "Run your own giveaway", hm_own_t: "Connect a channel and I'll help", hm_week: (n) => `new participant${n === 1 ? "" : "s"} this week`, cat_tap: "Klyaksa. Tap for a tip",
      ls_run: "Running", ls_done: "Finished", ls_mine: "Joined", ls_empty_run: "Nothing is running", ls_empty_run_t: "Tap “Create” below and I'll look after everything.", ls_empty_done: "No results yet", ls_empty_done_t: "Finished giveaways and their winners will stay here.",
      ls_empty_mine: "You haven't joined any", ls_empty_mine_t: "Tap “Join” under a post in a channel and it will show up here.", ls_won: "You won", ls_lost: "Not this time", ls_people: "participants",
      me_free: "Free plan", me_pm_t: "Instant prizes, contests, a schedule and a deep analysis", me_pm_from: (n) => `from ${n} ⭐`, me_pm_on: "active", me_tips: "Klyaksa's tips", me_total: "Giveaways",
      ch_run: "Run a giveaway here", ch_open: "Open in Telegram", ch_private: "private channel", ch_help: "Didn't work?",
      me_work: "Tools", me_set: "Settings", me_theme: "Theme", me_theme_t: "Applies to this device.", themes: { auto: "Same as Telegram", light: "Light", dark: "Dark" }, me_lang: "Language", me_lang_t: "For the app, my messages and your new giveaway posts.", me_help: "Help", me_on: "on", me_digest: "Friday letters", me_digest_t: "New giveaways from the directory", me_digest_on: "I'll write on Fridays", me_digest_off: "No more letters", hm_adv: "When to post and what to give away, based on your own giveaways", hm_air: "Quick, it's starting!",
      inv_hello: "An organizer invited you! After your first giveaway you both get a golden post.", ls_gather: "gathering", ls_air: "live", ls_empty_team: "", ls_empty_team_t: "", air_now: "Go live now", air_ask: "Start the live show? Entries will close and everyone will see the winners at the same time.",
      j_fair_number: "The closest answer wins. If answers are equal, a public randomness beacon decides.", j_fair_contest: "The winners are chosen by vote. If votes are equal, a public randomness beacon decides.",
      me_tour: "How it works", sounds: "Sounds", sounds_t: "The drum, the stamp and a meow",
      more: "More", gw_until: "Ends in", gw_at: (d) => `Results ${d}`, gw_was: (d) => `Finished ${d}`, gw_more_w: (n) => `${n} more`, gw_nobody: "Nobody yet", gw_nobody_t: "Forward the post to friends or other chats: that's where the first participants come from.", gw_fair_t: "Anyone can recalculate the results", gw_guard: (x) => `Alt protection: ${x}`,
      tpl_title: "Fill from a template", cr_nochan: "Connect a channel first", 
      pm_paid: "Paid. Purr!", pm_wait: "Telegram is still confirming the payment. Check back in a minute, your stars are safe.",
      pm_failed: "The payment didn't go through. No stars were charged.", pm_old: "Update Telegram: this version can't pay with stars.", pm_terms: "Terms and refunds",
      plan: "Which ink to use", plan_free: "Black", plan_free_t: (n) => `up to ${n} channels, with my signature`, plan_free_p: "free", plan_pm: "Golden", plan_pm_t: "contests, instant prizes, schedule, analysis", plan_have: "paid",
      plan_pay: (n) => `Pay ${n} ⭐ and publish`, plan_ask: (l, p) => `A regular post allows up to ${l} channels. Make it a golden post for ${p} ⭐? You only pay when publishing.`, plan_ask_have: (l) => `A regular post allows up to ${l} channels. Use your golden post?`, plan_toomany: (l) => `Keep up to ${l} channels for a regular post`,
      t_insight: "Analysis", friends_line: "🎟 <b>More chances:</b> invite a friend with your link and get one more ticket, up to five.",
      go_plan: "Schedule", go_plan_pay: (n) => `Pay ${n} ⭐ and schedule`, planned: "It's on the schedule!", plan_ask_time: (p) => `Scheduling comes with a golden post. Make it golden for ${p} ⭐? You only pay at the end.`, plan_ask_time_have: "Scheduling comes with a golden post. Use yours?", plan_now_again: "It will go out right away: only golden posts can be scheduled",
      word_line: (h) => `🔑 <b>Code word:</b> ${h || "look for it in the channel's posts"}`, claim_line: (x) => `🎁 The prize must be claimed within ${x}, or it goes to the next one`, prizes_line: "🏆 <b>Prizes</b>",
      err_plan: "The publishing time has already passed.", err_end_first: "The results would come before the post.", err_overlap: "The giveaway is longer than the pause between repeats.", err_prizes: "Fill in a prize for every place or remove the extra ones.",
      week_title: "Participants this week", week_total: "in 7 days", week_empty: "No new participants this week", today: "today",
      ideas_title: "Quick start", my_title: "You're taking part", my_won: "won", my_lost: "not this time",
      tip_title: "Klyaksa's tip", tip_next: "Another tip",
      tips: ["I check subscriptions again before picking a winner. Anyone who unsubscribed gets no prize.",
        "Winner gone silent? Open the finished giveaway and tap “Reroll”: I'll pick someone else. With “Prize confirmation” on, it happens by itself.",
        "Times in posts follow your time zone. You can change it in your profile.",
        "Fill in prizes by place: they go into the post, the results and the picture.",
        "Liked a past giveaway? Open it and tap “Repeat”: I'll fill everything in for you.",
        "Say in the post how the winner gets the prize. Fewer questions in your inbox.",
        "Participants can ask me to message them the results, so they never miss them.",
        "Mistake in the post? Tap “Edit” on the giveaway page: I'll fix it right in the channel.",
        "“Guess the number” wakes up the comments: ask how many sweets are in the jar and the closest wins.",
        "Turn on the live show and everyone sees the winner in the same second. You can put it on a stream.",
        "Run a giveaway together with another channel: I'll show how many subscribers each one brought."],
      tpl: [
        { k: "flash", n: "Flash", d: "1 winner · 1 hour", w: 1, h: 1, t: "⚡ <b>Flash giveaway!</b>\n\nPrize: …\n\nResults in just an hour. Tap “Join”!" },
        { k: "day", n: "Prize of the day", d: "1 winner · 1 day", w: 1, h: 24, t: "🎁 <b>Prize of the day</b>\n\nWe're giving away: …\n\nSubscribe and tap “Join”. Results tomorrow!" },
        { k: "three", n: "Lucky three", d: "3 winners · 3 days", w: 3, h: 72, t: "🏆 <b>Three prizes, three winners!</b>\n\n1. …\n2. …\n3. …\n\nTap “Join” and bring your friends." },
        { k: "big", n: "Big giveaway", d: "5 winners · 1 week", w: 5, h: 168, t: "🎉 <b>Big giveaway!</b>\n\nMain prize: …\nFour more winners get: …\n\nResults in a week. Good luck!" }],
      repeat: "Repeat", photo_reused: "Photo from the last giveaway", repeat_fail: "I couldn't open the past giveaway",
      drum_wait: "Shuffling the names…", drawing: "Picking the winners…", data_link: "What data I store", data_del: "Delete my data", data_ask: "Delete your profile, channels, giveaways and entries, including prizes you won? This can't be undone.", data_done: "Done, all forgotten", drum_one: "The winner", drum_many: "The winners", drum_none: "No winners: nobody met the conditions", drum_ok: "Purr-fect!",
      j_ticket: "Your ticket", j_tickets: "Your tickets", prize_1: "winner", prize_2: "winners", prize_5: "winners", a_verify: "Check", j_verify: "Check fairness", j_fair: "A public randomness beacon picks the winner. After the results anyone can recalculate them.",
      j_invite: "Invite friends", j_invite_text: "Look, a giveaway. I'm already in!", j_notify: "Message me the results", j_notify_on: "I'll message you the results", j_no_access: "I can't message you without permission.",
      next_up: "Ending next", others: "Also running", done_title: "Finished", people_total: "Total participants",
      steps: ["Post", "Channel", "Draw", "Review"], next: "Next",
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
      count: "Number of winners", tz_hint: "Your local time.", tz_post: "The post will say",
      join_btn: "Join (0)", publish: "Publish", continue: "Continue",
      limit_of: (n, l) => `${n} of ${l}`, premium: "no limit",
      limit_alert: (l) => `The free plan allows up to ${l} channels.`,
      link_label: "link", quick: ["+1 hour", "+24 hours", "+3 days", "+7 days"],
      err_channel: "Connect a channel first.", err_text: "Enter the post text.", err_long: (l) => `The text is longer than ${l} characters.`,
      err_required: "Select at least one channel to subscribe to.", err_past: "The end time must be in the future.",
      err_far: "A giveaway can't last longer than a year.", err_bytes: "The text is too long — please shorten it.",
      err_photo_type: "I couldn't open this file. Try a JPG or PNG.", err_photo_size: "The image is larger than 10 MB.",
      ph_text: "Post text…", conditions: "📢 <b>To join</b>, subscribe to:",
      winners: "🏆 Winners:", ends: "⏰ Ends:",
      signature: (b) => `Giveaway made with @${b}`,
      demo: "Demo mode: this page wasn't opened from Telegram, nothing will be sent.",
      demo_sent: "Demo mode: the data is ready but wasn't sent.\n",
      demo_channels: ["My channel", "Partner channel", "Project news"],
      say: { wave: "Hi! Shall we start with the post text?", check: "Hmm, let me see…", hero: "Good progress. What's next?",
             win: "Looks great! Tap “Publish” below", sad: "Oops, something's off — see below", sending: "Publishing…" },
      published: "Published!",
      open_post: "Open post", edit: "Edit", finish_now: "Finish and pick the winners", cancel_gw: "Cancel the giveaway",
      confirm_finish: "End the giveaway now and pick the winners?", confirm_cancel: "Cancel the giveaway without picking winners?",
      confirm_reroll: (n) => `Replace winner ${n}? They'll be removed from the giveaway.`,
      reroll: "Reroll", sec_dynamics: "Participants over time", sec_winners_list: "Winners", sec_people: "Participants",
      sec_post: "Post text", search_ph: "Search by @username or ID", load_more: "Show more", nobody: "Nobody yet.",
      nobody_found: "No one found.", winner: "winner",
      edit_title: "Edit giveaway", save: "Save", saved: "Saved, the post is updated", saved_short: "Saved",
      finished_toast: "Winners picked!", cancelled_toast: "Giveaway cancelled", rerolled_toast: "Winner rerolled",
      say_gw: { active: "Watching the participants", win: "Drawn fairly, paw on heart!", sad: "This giveaway didn't happen.", plan: "Waiting for its moment" },
      gw_out: "Comes out in", gw_ends_at: "Results", pl_publish: "Publish", ask_publish: "Publish it right now, without waiting?", pl_skip: "Skip once", pl_skipped: (d) => `Now comes out ${d}`, pl_remove: "Remove from the schedule", ask_remove: "Remove the giveaway from the schedule? It won't appear in the channel.", pl_removed: "Removed from the schedule", pl_text: "What goes out",
      w_claimed: "claims the prize", w_wait: (d) => `waiting until ${d}`, w_got: "prize delivered", w_lost: "says the prize hasn't arrived", reroll_claimed: (n) => `${n} is already claiming the prize. Replace anyway?`,
      pic_story: "To stories", pic_chat: "Send to chat", pic_sent: "The pictures are in the chat", pic_old: "Update Telegram: this version can't share to stories.", pic_text: (c) => `Giveaway results${c ? ` in “${c}”` : ""}`,
      af_row: "Directory", af_state: { none: "not listed", pending: "in review", approved: "listed", rejected: "didn't pass review", closed: "private channel" }, af_ask: "Ask for a place in the directory? Everyone who uses Klyaksa sees it. A moderator checks the giveaway first.", af_off: "Take the giveaway off the directory?", af_sent: "Sent to the moderator", af_gone: "Taken off the directory",
      ls_plan: "Scheduled", ls_out: "to go out", hm_plan: "On the schedule", hm_afisha: "Directory", hm_afisha_all: "See all", hm_prize: "Your prize is waiting!", hm_prize_t: (d) => d ? `Claim it by ${d}` : "Open and claim it", hm_claim: "Claim", me_zone: "Time zone", me_admin: "Owner panel",
      ch_sub: "Channels where you can run giveaways and require subscriptions.",
      connect: "⚡ Connect a channel in one tap",
      connect_hint: "Telegram will list your channels and grant me the rights. The channel appears here once I connect it.",
      connect_alt: "Channel didn't show up?", connect_chat: "Connect in chat", pick_sent: "The picker is waiting in the chat",
      remove: "Disconnect", confirm_remove: (t) => `Disconnect “${t}”?`, removed: "Channel disconnected",
      no_channels: "No connected channels yet.",
      j_loading: "Checking out this giveaway…", j_need: "Subscribe to the channels and I'll sign you up.", j_ready: "All done! Tap “Join”.",
      j_joined: "You're in! Paws crossed.", j_won: "You won! The organizer will contact you soon.", j_won_short: "You won! Purr!", j_lost: "Not this time. High paw for luck!",
      j_won_claim: "You won! Quick, claim it.", j_won_mine: "The prize is yours. Purr!", j_word: "Just the code word left. Do you know it?", j_word_go: "Shall we check the word? Tap “Join”.", j_word_bad: "Hmm, that's not it…",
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
      no_net: "No connection. Check the internet and try again.", no_server: "I can't answer right now. Try again in a minute.", broke: "Oops, something broke on my side. I've already noted what it was, and we'll fix it.",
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
  const theme = (() => { try { const v = localStorage.getItem("kl_theme"); return v === "light" || v === "dark" ? v : "auto"; } catch (e) { return "auto"; } })(); // выбор на этом телефоне
  const dark = theme === "auto" ? !!(tg && tg.colorScheme === "dark") : theme === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const BG = dark ? "#0E0E0E" : "#F6F5F1", INK = dark ? "#F2F2F2" : "#111111";
  if (tg) {
    try { tg.setHeaderColor(BG); tg.setBackgroundColor(BG); if (tg.setBottomBarColor) tg.setBottomBarColor(BG); } catch (e) {}
    tg.ready(); tg.expand();
  }

  // ---------------------------------------------------------------- мелкие помощники
  const haptic = (type) => { try {
    if (type === "select") tg.HapticFeedback.selectionChanged();
    else if (type === "heavy" || type === "soft") tg.HapticFeedback.impactOccurred(type);
    else if (type) tg.HapticFeedback.notificationOccurred(type);
    else tg.HapticFeedback.impactOccurred("light");
  } catch (e) {} };
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches; // эффекты отключены в телефоне
  let toastTimer;
  function toast(text) {
    let el = $(".toast");
    if (!el) { el = document.createElement("div"); el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
    el.textContent = text; el.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove("show"), 2400);
  }
  // Свои окна вместо окон Telegram: второе окно сразу после первого Telegram теряет, а потом считает открытым и не показывает новых.
  let asking = null; // открытое окно; сообщения ждут своей очереди, а второй вопрос поверх первого не задаём
  function dialog(text, confirm, help = false) {
    const last = document.activeElement, bg = document.createElement("div"); bg.className = "dlg-bg";
    bg.innerHTML = `<div class="dlg" role="alertdialog" aria-modal="true" aria-describedby="dlgText"><p id="dlgText">${renderUserHtml(String(text))}</p><div class="dlg-btns">${confirm ? `<button type="button" class="btn ghost" data-no>${LANG === "ru" ? "Отмена" : "Cancel"}</button>` : ""}<button type="button" class="btn" data-ok>${confirm ? "OK" : LANG === "ru" ? "Понятно" : "Got it"}</button></div>${help ? `<button type="button" class="quiet" data-help>${esc(CARE.C.title)}</button>` : ""}</div>`;
    asking = new Promise((resolve) => {
      let done = false;
      const close = (ok) => {
        if (done) return;
        done = true; asking = null; document.removeEventListener("keydown", key, true); bg.classList.remove("show"); setTimeout(() => bg.remove(), 200);
        if (last && last.isConnected && last.focus) last.focus({ preventScroll: true });
        resolve(ok);
      };
      const key = (ev) => {
        if (ev.key === "Escape") { ev.stopPropagation(); close(false); }
        if (ev.key === "Tab") { ev.preventDefault(); const all = [...bg.querySelectorAll("button")]; all[(all.indexOf(document.activeElement) + 1) % all.length].focus(); }
      };
      bg.dismiss = () => close(false);
      bg.addEventListener("click", (ev) => { if (ev.target === bg || ev.target.closest("[data-no]")) close(false); else if (ev.target.closest("[data-ok]")) close(true); else if (ev.target.closest("[data-help]")) { close(false); haptic(); CARE.open(); } });
      document.addEventListener("keydown", key, true);
      if (confirm) onLeave(() => close(false)); // ушли со страницы — вопрос больше не нужен, а сообщение дочитают
    });
    document.body.append(bg); $("[data-ok]", bg).focus({ preventScroll: true }); requestAnimationFrame(() => bg.classList.add("show"));
    return asking;
  }
  const confirmBox = async (text) => (asking ? false : dialog(text, true));
  const alertBox = async (text, help) => { while (asking) await asking; return dialog(text, false, help); };
  // Отказ сервера показываем его словами, обрыв связи — по-человечески, а сбой в самом приложении записываем и не пугаем английским текстом.
  const refused = (e) => !!e && (!!e.status || e.code === "offline");
  function explain(e) { if (refused(e)) return e.message; window.KlyaksaOops.report(e); return L.broke; }
  // Участникам помощь предлагаем только при настоящем сбое: «подпишись на канал» — не повод писать владельцу бота.
  const failBox = (e) => alertBox(explain(e), !refused(e) || e.status >= 500 || !["j", "w", "live"].includes(window.KlyaksaOops.screen()));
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
  const toLocalInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const fmtShort = (d) => d.toLocaleString(LANG === "ru" ? "ru-RU" : "en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
  function fmtLeft(ms) {
    if (ms <= 0) return "00:00:00";
    const s = Math.floor(ms / 1000), days = Math.floor(s / 86400);
    const hms = `${pad(Math.floor(s % 86400 / 3600))}:${pad(Math.floor(s % 3600 / 60))}:${pad(s % 60)}`;
    return days ? `${days}${L.d} ${hms}` : hms;
  }
  // Для списков и крупного таймера: «2 д 4 ч», а в последние сутки — с секундами.
  function fmtIn(ms) {
    const m = Math.max(0, Math.floor(ms / 60000)), days = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60);
    const [D, H, M] = LANG === "ru" ? ["д", "ч", "мин"] : ["d", "h", "min"];
    return days ? `${days} ${D}${h ? ` ${h} ${H}` : ""}` : h ? `${h} ${H} ${m % 60} ${M}` : `${m} ${M}`;
  }
  const fmtBig = (ms) => (ms >= 864e5 ? fmtIn(ms) : fmtLeft(ms));
  const timer = (end, big) => `<span data-end="${esc(end)}"${big ? " data-big" : ""}>${(big ? fmtBig : fmtIn)(new Date(end) - Date.now())}</span>`;
  const tick = (page) => every(1000, () => page.querySelectorAll("[data-end]").forEach((el) => {
    const text = ("big" in el.dataset ? fmtBig : fmtIn)(new Date(el.dataset.end) - Date.now());
    if (el.textContent !== text) el.textContent = text;
  }));
  // Шторка снизу. Возвращает { el, close }.
  function openSheet(html, label) {
    const bg = document.createElement("div"); bg.className = "sheet-bg";
    const el = document.createElement("div"); el.className = "sheet"; el.setAttribute("role", "dialog"); if (label) el.setAttribute("aria-label", label);
    el.innerHTML = `<div class="grab"></div>${html}`;
    document.body.append(bg, el);
    requestAnimationFrame(() => { bg.classList.add("show"); el.classList.add("show"); });
    const remove = () => { bg.remove(); el.remove(); };
    const close = () => { bg.classList.remove("show"); el.classList.remove("show"); setTimeout(remove, 300); };
    // Закрыли без кнопки: нажали мимо, потянули вниз или нажали «Назад». Шторка успевает сохранить введённое (событие dismiss).
    el.dismiss = () => { el.dispatchEvent(new Event("dismiss")); close(); };
    bg.addEventListener("click", el.dismiss); onLeave(remove);
    const grab = $(".grab", el); let from = null;
    grab.addEventListener("pointerdown", (e) => { from = e.clientY; try { grab.setPointerCapture(e.pointerId); } catch (err) {} el.style.transition = "none"; });
    grab.addEventListener("pointermove", (e) => { if (from !== null) el.style.transform = `translateY(${Math.max(0, e.clientY - from)}px)`; });
    const drop = (e) => { if (from === null) return; const far = e.clientY - from > 70; from = null; el.style.transition = ""; el.style.transform = ""; if (far) el.dismiss(); };
    grab.addEventListener("pointerup", drop); grab.addEventListener("pointercancel", drop);
    return { el, close };
  }
  // Меню действий: [иконка, название, обработчик, опасное?]
  function openMenu(title, items) {
    const sh = openSheet(`${title ? `<h2>${esc(title)}</h2>` : ""}<div class="menu">${items.map(([icon, name, , danger], i) => `<button type="button" class="${danger ? "danger" : ""}" data-i="${i}">${icon}<span>${esc(name)}</span></button>`).join("")}</div>`, title || L.more);
    sh.el.querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () => { haptic(); sh.close(); items[Number(b.dataset.i)][2](); }));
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
  const DECOR = window.DECOR || {};
  const decor = (name, cls = "") => `<span class="decor ${name} ${cls}" aria-hidden="true">${DECOR[name] || ""}</span>`;
  const { sound, spinReel, inkBurst, party, inkVars, paintInk, local } = window.KlyaksaFx({ haptic, esc, decor, calm });
  // Фирменный цвет канала («Свои чернила»): те же «золотые» элементы, но в других чернилах.
  const inkOf = (look) => (look && look.ink) || null;
  const dress = (look) => (inkOf(look) ? { cls: "inked", style: `style="${inkVars(look.ink, dark)}"` } : { cls: "", style: "" });
  let pageLook = null;
  function dressPage(look) { // страница вместе со шторками и праздником
    pageLook = look || null;
    document.body.classList.toggle("inked", !!inkOf(look)); document.body.style.cssText = inkOf(look) ? inkVars(look.ink, dark) : "";
  }
  async function copyText(text, note, el) {
    try { await navigator.clipboard.writeText(text); }
    catch (e) { // старый способ: выделяем и копируем
      const box = el || document.body.appendChild(Object.assign(document.createElement("span"), { textContent: text })), range = document.createRange();
      range.selectNodeContents(box); getSelection().removeAllRanges(); getSelection().addRange(range);
      try { document.execCommand("copy"); } catch (err) {}
      if (!el) box.remove();
    }
    haptic("success"); toast(note);
  }
  const inkSpot = `<div class="bg" aria-hidden="true">${decor("splat")}</div>`; // большое бледное пятно за Кляксой
  const paws = `<div class="paws" aria-hidden="true">${(DECOR.paw || "").repeat(4)}</div>`;
  const ICON = {
    quote: svgIcon('<path d="M10 7H5v5h4c0 3-1.5 4.5-3.5 5M19 7h-5v5h4c0 3-1.5 4.5-3.5 5"/>'),
    link: svgIcon('<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>'),
    hide: svgIcon('<path d="M4 4l16 16M9.8 6.3A9 9 0 0 1 12 6c5 0 8 4.5 9 6a16 16 0 0 1-2.7 3.3M6.2 8.2A15 15 0 0 0 3 12c1 1.5 4 6 9 6a9 9 0 0 0 3.8-.8M10 10.2a2.7 2.7 0 0 0 3.8 3.8"/>'),
    home: svgIcon('<path d="M4 11.5 5.5 5l4 3.2h5L18.5 5 20 11.5V18a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-6.5Z"/><path d="M9.5 20v-4.5h5V20"/>'),
    ticket: svgIcon('<path d="M3.5 8.5a1.5 1.5 0 0 1 1.5-1.5h14a1.5 1.5 0 0 1 1.5 1.5v1.700a2 2 0 0 0 0 3.700v1.600a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5v-1.600a2 2 0 0 0 0-3.700V8.5Z"/><path d="M14.5 7.5v1.5M14.5 11.2v1.600M14.5 15v1.5"/>'),
    cat: svgIcon('<path d="M5 9.5 5.5 4l4.2 3a9 9 0 0 1 4.600 0l4.2-3 .5 5.5c1 5.5-2 10.5-7 10.5S4 15 5 9.5Z"/><path d="M9.3 12.5v.8M14.700 12.5v.8M11 16c.6.6 1.400.6 2 0"/>'),
    dots: svgIcon('<path d="M5.5 12h.01M12 12h.01M18.5 12h.01" stroke-width="3"/>'),
    next: svgIcon('<path d="m9.5 5.5 6.5 6.5-6.5 6.5"/>'),
    star: svgIcon('<path d="m12 4 2.3 5 5.400.6-4 3.700 1.100 5.400L12 16l-4.800 2.700 1.100-5.400-4-3.700 5.400-.6L12 4Z"/>'),
    lock: svgIcon('<path d="M6 11h12v8.5H6V11ZM8.5 11V8a3.5 3.5 0 0 1 7 0v3"/>'),
    doc: svgIcon('<path d="M7 3.5h7l4 4v13H7v-17ZM14 3.5v4h4M10 12.5h5M10 16h5"/>'),
    chat: svgIcon('<path d="M4 5.5h16v11h-9l-4.5 4v-4H4v-11Z"/>'),
    trash: svgIcon('<path d="M5 7h14M9.5 7V4.5h5V7M7 7l.8 12.5h8.400L17 7M10.5 10.5v5.5M13.5 10.5v5.5"/>'),
    sound: svgIcon('<path d="M4 9.5v5h3.5l5 4v-13l-5 4H4ZM16 9a4.5 4.5 0 0 1 0 6M18.7 6.5a8 8 0 0 1 0 11"/>'),
    mute: svgIcon('<path d="M4 9.5v5h3.5l5 4v-13l-5 4H4ZM16.5 9.5l5 5M21.5 9.5l-5 5"/>'),
    bulb: svgIcon('<path d="M9 17.5c0-2.5-3-3.800-3-7.5a6 6 0 0 1 12 0c0 3.700-3 5-3 7.5H9ZM10 20.5h4"/>'),
    shield: svgIcon('<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.50 7-10V6l-7-3ZM9 12l2.2 2.2L15.5 10"/>'),
    bell: svgIcon('<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15L6 16ZM10 21h4"/>'),
    check: svgIcon('<path d="m5 12.5 4.5 4.5L19 7.5"/>'),
    repeat: svgIcon('<path d="M4 11a8 8 0 0 1 14-4l2 2M20 4v5h-5M20 13a8 8 0 0 1-14 4l-2-2M4 20v-5h5"/>'),
    open: svgIcon('<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
    edit: svgIcon('<path d="M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4"/>'),
    flag: svgIcon('<path d="M5 21V4M5 4h13l-3 4.5L18 13H5"/>'),
    close: svgIcon('<path d="m6 6 12 12M18 6 6 18"/>'),
    tune: svgIcon('<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.500" cy="7" r="2.500"/><circle cx="8.500" cy="17" r="2.500"/>'),
    plus: svgIcon('<path d="M12 5v14M5 12h14"/>'),
    arrow: svgIcon('<path d="M5 12h14M13 6l6 6-6 6"/>'),
    key: svgIcon('<circle cx="8" cy="15.5" r="4"/><path d="m11 12.500 8.500-8.500M16 7.500l2.500 2.500M13.200 10.300l1.800 1.800"/>'),
    gift: svgIcon('<path d="M4.500 11h15v9h-15v-9ZM3.500 7.500h17V11h-17V7.500ZM12 7.500V20M12 7.500C10.500 3.500 6.500 3 6.500 5.500c0 1.500 2 2 5.500 2ZM12 7.500c1.500-4 5.500-4.500 5.500-2 0 1.500-2 2-5.500 2Z"/>'),
    clock: svgIcon('<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5.200l3.500 2"/>'),
    globe: svgIcon('<circle cx="12" cy="12" r="8.500"/><path d="M3.500 12h17M12 3.500c3.200 3 3.200 14 0 17M12 3.500c-3.200 3-3.200 14 0 17"/>'),
    medal: svgIcon('<circle cx="12" cy="15.500" r="5"/><path d="M8.700 11.500 5.500 3.500h4l2.500 6 2.500-6h4l-3.200 8"/>'),
    poster: svgIcon('<path d="M5.500 3.500h13v17h-13v-17ZM8.500 8h7M8.500 11.500h7M8.500 15H12"/>'),
    image: svgIcon('<path d="M4 5h16v14H4V5ZM4.500 16l4.500-4.500 4 4 2.500-2.500 4 4"/><circle cx="15.500" cy="9" r="1.300"/>'),
    bars: svgIcon('<path d="M5.500 20v-8M12 20V5M18.500 20v-5"/>'),
    send: svgIcon('<path d="M20.500 4 3.500 11l6 2.500L12 20l3-5.500M20.500 4l-11 9.500"/>'),
    skip: svgIcon('<path d="m6.500 6 7.500 6-7.500 6V6ZM17.500 6v12"/>'),
    copy: svgIcon('<path d="M9 9h10.500v11H9V9ZM6 15H4.500V4H15v2"/>'),
    story: svgIcon('<circle cx="12" cy="12" r="8.500" stroke-dasharray="6.500 2.500"/><path d="M12 8.700v6.600M8.700 12h6.600"/>'),
    warn: svgIcon('<path d="M12 4 3.500 19.500h17L12 4ZM12 10v4.500M12 17.200v.1"/>'),
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    drop: svgIcon('<path d="M12 3.500s6.500 6.800 6.500 11a6.500 6.500 0 0 1-13 0c0-4.200 6.500-11 6.500-11ZM8.800 14.800a3.300 3.300 0 0 0 2.700 3"/>'),
    paw: svgIcon('<path d="M12 12.500c-2.500 0-5 2.200-5 4.500 0 1.500 1 2.500 2.500 2.500 1 0 1.500-.500 2.500-.500s1.500.500 2.500.500c1.500 0 2.500-1 2.500-2.500 0-2.300-2.500-4.500-5-4.500ZM5.500 9.500v1M9.500 5.500v1.500M14.500 5.500v1.500M18.500 9.500v1" stroke-width="2.200"/>'),
    moon: svgIcon('<path d="M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500Z"/>'),
    chan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
  };

  // Картинка не загрузилась: прячем её блок или ставим вместо неё эмодзи. Обработчики прямо в разметке запрещены правилами страниц.
  document.addEventListener("error", (e) => {
    const img = e.target, miss = img && img.dataset && img.dataset.miss;
    if (miss === "hide") img.closest(".picture").hidden = true; else if (miss) img.replaceWith(document.createTextNode(miss));
  }, true);

  // ---------------------------------------------------------------- API
  const API = { ok: false, me: null };
  // Метка устройства для защиты от твинков: её выдаёт и подписывает сервер.
  const device = {
    get() { try { return localStorage.getItem("kl_device") || ""; } catch (e) { return ""; } },
    set(v) { try { localStorage.setItem("kl_device", v); } catch (e) {} },
  };
  async function api(method, path, body) {
    const headers = { "X-Telegram-Init-Data": (tg && tg.initData) || "", "X-Klyaksa-Lang": LANG, "ngrok-skip-browser-warning": "1" };
    const opts = { method, headers };
    const isJoin = path.startsWith("/api/join/");
    if (isJoin && device.get()) headers["X-Klyaksa-Device"] = device.get();
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(path, opts); } catch (e) { throw Object.assign(new Error(L.no_net), { code: "offline" }); }
    if (isJoin && res.headers.get("X-Klyaksa-Device")) device.set(res.headers.get("X-Klyaksa-Device"));
    if (res.ok && /^image\//.test(res.headers.get("Content-Type") || "")) return res.blob();
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) { const err = new Error((data && data.error) || (res.status >= 500 ? L.no_server : `HTTP ${res.status}`)); err.status = res.status; err.code = data && data.code; throw err; }
    return data;
  }

  // ---------------------------------------------------------------- главная кнопка и «Назад» Telegram
  let mainHandler = null;
  if (tg && tg.MainButton) tg.MainButton.onClick(() => mainHandler && mainHandler());
  function setMain(text, handler, gold = false) {
    mainHandler = handler;
    if (tg && tg.MainButton && inTelegram) {
      const ink = gold && inkOf(pageLook);
      tg.MainButton.setParams({ text, color: ink || (gold ? "#E0AE49" : INK), text_color: ink ? "#FFFFFF" : gold ? "#211603" : BG, has_shine_effect: gold, is_active: true, is_visible: true });
    } else {
      const btn = $("#fallbackMain");
      if (btn) { btn.textContent = text; btn.hidden = false; btn.onclick = handler; btn.classList.toggle("gilt", gold); }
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
  let trail = []; // путь по экранам: вкладка начинает его заново
  function goBack() {
    const box = document.querySelector(".dlg-bg.show");
    if (box) { box.dismiss(); return; }
    const sheet = [...document.querySelectorAll(".sheet.show")].pop();
    if (sheet) { sheet.dismiss(); return; }
    if (backHandler && backHandler()) return;
    location.replace(trail.length > 1 ? trail[trail.length - 2] : "#/");
  }
  function navigate(hash, replace) {
    if (replace) { trail.pop(); location.replace(hash); } else location.hash = hash;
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
    // Долго ничего не происходит — засыпает; любое касание будит.
    if (!calm) {
      let sleepTimer;
      const wake = () => { disc.classList.remove("asleep"); clearTimeout(sleepTimer); sleepTimer = setTimeout(() => { if (current === "hero") disc.classList.add("asleep"); }, 25000); };
      disc.insertAdjacentHTML("beforeend", '<span class="zzz" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>');
      document.addEventListener("pointerdown", wake, { passive: true }); wake();
      onLeave(() => { clearTimeout(sleepTimer); document.removeEventListener("pointerdown", wake); });
    }
    // Нажатие — совет: Клякса говорит его вместо обычной фразы.
    disc.tips = (sayEl) => {
      let no = Math.floor(Date.now() / 864e5), timerId;
      const box = disc.parentElement;
      box.setAttribute("role", "button"); box.setAttribute("tabindex", "0"); box.setAttribute("aria-label", L.cat_tap);
      const tell = () => {
        haptic(); disc.classList.remove("poke"); void disc.offsetWidth; disc.classList.add("poke");
        const before = disc.said; clearTimeout(timerId);
        if (!disc.telling) disc.back = [current, before];
        disc.telling = true; disc.pose("wave"); disc.speak(sayEl, L.tips[no++ % L.tips.length]);
        timerId = setTimeout(() => { disc.telling = false; disc.pose(disc.back[0]); disc.speak(sayEl, disc.back[1]); }, 7000);
      };
      box.addEventListener("click", tell);
      box.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tell(); } });
      onLeave(() => clearTimeout(timerId));
    };
    disc.pose = (mood) => { current = mood; disc.querySelectorAll(".pose").forEach((p) => p.classList.toggle("on", p.dataset.mood === mood)); };
    disc.speak = (sayEl, text) => {
      if (sayEl.dataset.text === text) return;
      sayEl.dataset.text = disc.said = text; sayEl.classList.toggle("long", text.length > 44); sayEl.classList.toggle("tale", text.length > 74);
      sayEl.classList.add("swap");
      setTimeout(() => { sayEl.textContent = text; sayEl.classList.remove("swap"); }, 160);
    };
    disc.setMood = (mood, sayEl, text) => {
      if (disc.telling) { disc.back = [mood, text === undefined ? disc.back[1] : text]; return; } // договорит совет — вернётся
      if (mood !== current) disc.pose(mood);
      if (sayEl && text !== undefined) disc.speak(sayEl, text);
    };
    return disc;
  }

  // ---------------------------------------------------------------- роутер
  const TABS = [["home", "", ICON.home], ["list", "list", ICON.ticket], ["add", "new", ICON.plus], ["channels", "channels", ICON.chan], ["me", "me", ICON.cat]];
  const nav = document.createElement("nav");
  nav.className = "nav"; nav.hidden = true;
  nav.innerHTML = TABS.map(([key, path, icon]) => `<a href="#/${path}" data-nav="${key}">${key === "add" ? decor("blot") : ""}<i>${icon}</i><span>${esc(L.nav[key])}</span></a>`).join("");
  document.body.appendChild(nav);
  nav.querySelectorAll("a").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault(); haptic("select");
    if (a.getAttribute("aria-current")) { window.scrollTo({ top: 0, behavior: "smooth" }); return; }
    navigate(a.getAttribute("href"), a.dataset.nav !== "add"); // вкладки не копятся в истории: «Назад» ведёт из розыгрыша в список
  }));
  function setNav(tab) {
    nav.hidden = !tab; document.body.classList.toggle("has-nav", !!tab);
    nav.querySelectorAll("a").forEach((a) => (a.dataset.nav === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  }
  let cleanups = [];
  const onLeave = (fn) => cleanups.push(fn);
  const every = (ms, fn) => { const id = setInterval(fn, ms); onLeave(() => clearInterval(id)); };
  function route() {
    cleanups.forEach((fn) => { try { fn(); } catch (e) {} }); cleanups = [];
    hideMain(); backHandler = null; dressPage(null);
    const h = location.hash.replace(/^#\/?/, "");
    const [path, query] = h.split("?");
    const params = new URLSearchParams(query || "");
    app.innerHTML = "";
    const tab = API.ok ? { "": "home", list: "list", channels: "channels", me: "me" }[path] : null;
    setNav(tab);
    const here = location.hash;
    if (tab) trail = [here];
    else if (trail[trail.length - 2] === here) trail.pop();
    else if (trail[trail.length - 1] !== here) trail.push(here);
    if (tg && tg.BackButton) { tab || !API.ok ? tg.BackButton.hide() : tg.BackButton.show(); }
    if (!API.ok) return legacy ? pageCreate() : pageOffline();
    if (path === "new") return pageCreate(params);
    if (path === "list") return pageList();
    if (path === "channels") return pageChannels();
    if (path === "me") return pageProfile();
    if (path === "gold" || path === "premium") return GOLD.pageGold();
    if (path.startsWith("gift/")) return GOLD.pagePresent(path.slice(5));
    if (path === "stats") return GOLD.pageStats();
    if (path === "afisha") return AFISHA.page();
    if (path === "brand") return STUDIO.pageBrand();
    if (path === "advice") return STUDIO.pageAdvice();
    if (path === "invite") return STUDIO.pageInvite();
    if (path === "admin" && API.me.admin) return ADMIN.page(params.get("tab"));
    const deep = path.match(/^(j|w|c|live)\/([\w-]+)$/);
    if (deep) {
      if (tg && tg.BackButton && trail.length < 2) tg.BackButton.hide(); // пришёл по ссылке: возвращаться некуда
      return { j: pageJoin, w: PLAY.pageWorks, c: TEAM.page, live: pageLive }[deep[1]](deep[2]);
    }
    const g = path.match(/^g\/(\d+)$/);
    if (g) return pageGiveaway(Number(g[1]), params.get("new") === "1");
    pageHome();
    if (API.me.tour) startTour(); // первое знакомство; тех, кто пришёл участвовать по ссылке, не задерживаем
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
  // Отвечает на один вопрос: что сейчас важно и что сделать дальше.
  const winnersLine = (g) => (g.winners || []).map((w) => w.username ? "@" + w.username : `ID ${w.user_id}`).join(", ");
  const progress = (g) => Math.min(100, Math.max(2, (Date.now() - new Date(g.created_at)) / (new Date(g.end_at) - new Date(g.created_at)) * 100));
  const heading = (text, link) => `<div class="heading"><h2>${esc(text)}</h2>${link || ""}</div>`;
  const templates = () => `<div class="tpls">${L.tpl.map((x) => `<a href="#/new?t=${x.k}"><b>${esc(x.n)}</b><small>${esc(x.d)}</small></a>`).join("")}</div>`;

  // Билет в списке: слева что разыгрываем, справа на корешке — главное число.
  function ticket(g, kind) {
    const mine = kind === "mine", team = kind === "team", live = g.status === "active", planned = g.status === "scheduled", ink = dress(g.brand);
    const stub = g.status === "gathering" ? `${GAMES.icons.hands}<small>${esc(L.ls_gather)}</small>` : g.on_air ? `${GAMES.icons.cast}<small>${esc(L.ls_air)}</small>` : planned ? `${timer(g.publish_at)}<small>${esc(L.ls_out)}</small>` : mine && g.claim ? `${ICON.gift}<small>${esc(L.hm_claim)}</small>` : live ? `${timer(g.end_at)}<small>${esc(L.left)}</small>`
      : mine ? (g.won ? `${decor("crown")}<small>${esc(L.ls_won)}</small>` : `<small>${esc(L.ls_lost)}</small>`)
        : team ? `<small>${esc(L.ended)}</small>` : g.status === "cancelled" ? `<small>${esc(L.st_cancelled)}</small>` : `<b>${g.participants}</b><small>${esc(L.people(g.participants))}</small>`;
    const sub = mine || team ? `<span>${esc(g.channel)}</span>` : g.status === "finished" && g.winners.length ? `${ICON.star}<span>${esc(winnersLine(g))}</span>`
      : `<span>${esc(g.channel.title)}</span>${live ? `<i>· ${g.participants} ${esc(L.people(g.participants))}</i>` : ""}`;
    return `<a class="tk ${g.premium ? "golden" : ""} ${ink.cls} ${live ? "live" : ""} ${mine && g.won ? "won" : ""}" ${ink.style} href="#/${mine ? "j/" + esc(g.code) : team ? "c/" + esc(g.code) : "g/" + g.id}">
      <span class="tk-main"><b>${esc(g.preview) || "—"}</b><small>${sub}</small></span><span class="tk-stub">${stub}</span></a>`;
  }

  async function pageHome() {
    const firstName = (API.me.user && API.me.user.first_name) || "";
    const page = mount(`${inkSpot}${sceneHtml(esc(L.hello(firstName)))}<div id="hero"><div class="skel" style="height:190px"></div></div><div id="rest"></div>`);
    const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("wave"); cat.tips(say);

    const inkGiveaway = (g, mine) => `<a class="ink hero ${g.premium ? "golden" : ""} ${dress(g.brand).cls}" ${dress(g.brand).style} href="#/${mine ? "j/" + esc(g.code) : "g/" + g.id}">${decor("splat2")}
        <span class="hero-kick">${esc(mine ? L.hm_mine : L.hm_next)}</span>
        <span class="hero-time">${timer(g.end_at, true)}</span>
        <span class="hero-name">${esc(g.preview) || "—"}</span>
        <span class="hero-foot"><span>${mine ? esc(g.channel) : `<b>${g.participants}</b> ${esc(L.people(g.participants))}`}</span>${ICON.arrow}</span>
        ${mine ? "" : `<i class="hero-bar"><i style="width:${progress(g)}%"></i></i>`}${decor("drips")}</a>`;
    const inkGather = (g) => `<a class="ink hero ${g.premium ? "golden" : ""}" href="#/g/${g.id}">${decor("splat2")}<span class="hero-kick">${GAMES.icons.hands}${esc(TEAM.C.g_kick)}</span><span class="hero-title">${esc(g.preview) || "—"}</span>
        <span class="hero-foot"><span>${esc(g.channel.title)}</span>${ICON.arrow}</span>${decor("drips")}</a>`;
    const inkPlanned = (g) => g.status === "gathering" ? inkGather(g) : `<a class="ink hero golden ${dress(g.brand).cls}" ${dress(g.brand).style} href="#/g/${g.id}">${decor("splat2")}<span class="hero-kick">${esc(L.gw_out)}</span><span class="hero-time">${timer(g.publish_at, true)}</span>
        <span class="hero-name">${esc(g.preview) || "—"}</span><span class="hero-foot"><span>${esc(g.channel.title)}</span>${ICON.arrow}</span>${decor("drips")}</a>`;
    const inkPrize = (g) => `<a class="ink hero ${g.premium ? "golden" : ""} ${dress(g.brand).cls}" ${dress(g.brand).style} href="#/j/${esc(g.code)}">${decor("splat2")}<span class="hero-kick">${decor("crown")}${esc(L.ls_won)}</span><span class="hero-title">${esc(L.hm_prize)}</span>
        <span class="hero-name plain">${esc(g.prize || g.preview)}</span><span class="hero-foot"><span>${esc(L.hm_prize_t(g.claim_until ? fmtShort(new Date(g.claim_until)) : ""))}</span><span class="btn paper sm">${ICON.gift}${esc(L.hm_claim)}</span></span>${decor("drips")}</a>`;
    const inkAir = (g, mine) => `<a class="ink hero ${g.premium ? "golden" : ""} ${dress(g.brand).cls}" ${dress(g.brand).style} href="#/live/${esc(g.code)}">${decor("splat2")}<span class="hero-kick on-air">${GAMES.icons.cast}${esc(PLAY.P.live_on)}</span><span class="hero-title">${esc(g.preview) || "—"}</span>
        <span class="hero-foot"><span>${esc(mine ? g.channel : g.channel.title)}</span><span class="btn paper sm">${esc(PLAY.P.live_go)}</span></span>${decor("drips")}</a>`;
    const inkCreate = () => `<a class="ink hero" href="#/new">${decor("splat2")}<span class="hero-title">${esc(L.hm_new)}</span><span class="hero-name plain">${esc(L.hm_new_t)}</span>
        <span class="hero-foot"><span class="btn paper">${ICON.plus}${esc(L.nav.add)}</span></span>${decor("drips")}</a>`;
    const inkSteps = () => `<div class="ink hero">${decor("splat2")}<span class="hero-title">${esc(L.hm_steps_title)}</span>
        <ol class="way">${L.hm_steps.map(([a, b]) => `<li><b>${esc(a)}</b><small>${esc(b)}</small></li>`).join("")}</ol>
        <a class="btn paper block" href="#/channels">${esc(L.hm_connect)}</a>${decor("drips")}</div>`;
    const week = (days) => {
      const sum = days.reduce((a, b) => a + b, 0), max = Math.max(1, ...days);
      if (!sum) return "";
      const name = (i) => { const d = new Date(); d.setDate(d.getDate() - 6 + i); return d.toLocaleDateString(LANG === "ru" ? "ru-RU" : "en-GB", { weekday: "short" }); };
      return `<div class="weekly"><div><b>${sum}</b><span>${esc(L.hm_week(sum))}</span></div>
        <div class="weekly-bars" role="img" aria-label="${days.map((n, i) => `${esc(name(i))}: ${n}`).join(", ")}">${days.map((n, i) => `<span class="${i === 6 ? "now" : ""}"><i style="height:${n ? Math.max(4, Math.round(n / max * 52)) : 2}px"></i>${esc(name(i))}</span>`).join("")}</div></div>`;
    };
    const allLink = `<a href="#/list">${esc(L.hm_all)}</a>`;

    async function load() {
      const [items, chans, extra] = await Promise.all([api("GET", "/api/giveaways"), api("GET", "/api/channels"),
        api("GET", `/api/home?tz=${new Date().getTimezoneOffset()}${API.me.afisha ? "&afisha=1" : ""}`)]);
      const act = items.filter((g) => g.status === "active").sort((a, b) => new Date(a.end_at) - new Date(b.end_at));
      const planned = items.filter(isWaiting).sort(bySoon);
      const draft = chans.length ? DRAFT.read() : null;
      const joined = extra.joined.filter((g) => g.status === "active" || g.won), prize = joined.find((g) => g.claim);
      const air = items.find((g) => g.on_air), airMine = extra.joined.find((g) => g.on_air);
      let hero, rest = "", mood = "hero", text;
      if (air || airMine) { // эфир идёт пару минут: всё остальное подождёт
        hero = inkAir(air || airMine, !air); text = L.hm_air; mood = "win";
        if (act.length) rest += `${heading(L.hm_also, allLink)}<div class="tks">${act.slice(0, 3).map((g) => ticket(g)).join("")}</div>`;
      } else if (prize) { // приз ждать не будет — это важнее всего
        hero = inkPrize(prize); text = L.j_won_short; mood = "win";
        if (act.length || planned.length) rest += `${heading(L.nav.list, allLink)}<div class="tks">${[...act, ...planned].slice(0, 3).map((g) => ticket(g)).join("")}</div>`;
        else rest += `<a class="invite" href="#/channels">${decor("paw")}<span><b>${esc(L.hm_own)}</b><small>${esc(L.hm_own_t)}</small></span>${ICON.next}</a>`;
      } else if (act.length) {
        hero = inkGiveaway(act[0]); text = L.hello_active(act.length);
        if (act.length > 1) rest += `${heading(L.hm_also, allLink)}<div class="tks">${act.slice(1, 3).map((g) => ticket(g)).join("")}</div>`;
        if (planned.length) rest += `${heading(L.hm_plan, allLink)}<div class="tks">${planned.slice(0, 2).map((g) => ticket(g)).join("")}</div>`;
        rest += week(extra.week);
        if (joined.length) rest += `${heading(L.hm_mine)}<div class="tks">${joined.slice(0, 2).map((g) => ticket(g, "mine")).join("")}</div>`;
      } else if (planned.length) {
        hero = inkPlanned(planned[0]); text = L.say_gw.plan;
        if (planned.length > 1) rest += `${heading(L.hm_plan, allLink)}<div class="tks">${planned.slice(1, 3).map((g) => ticket(g)).join("")}</div>`;
        rest += week(extra.week);
      } else if (joined.length && !items.length) { // пришёл как участник
        const first = joined.find((g) => g.status === "active");
        hero = first ? inkGiveaway(first, true) : inkCreate(); text = first ? L.j_joined : L.j_won; mood = "win";
        const others = joined.filter((g) => g !== first);
        if (others.length) rest += `<div class="tks">${others.slice(0, 3).map((g) => ticket(g, "mine")).join("")}</div>`;
        rest += `<a class="invite" href="#/channels">${decor("paw")}<span><b>${esc(L.hm_own)}</b><small>${esc(L.hm_own_t)}</small></span>${ICON.next}</a>`;
      } else if (!chans.length) { hero = inkSteps(); text = L.hm_first; mood = "wave"; }
      else {
        hero = draft ? DRAFT.homeHero(draft) : inkCreate(); text = draft ? DRAFT.D.home_say : L.hm_quiet; mood = "wave";
        rest += `${heading(L.hm_ideas)}${templates()}`;
        if (items.length) rest += `<a class="invite" href="#/advice">${ICON.bulb}<span><b>${esc(STUDIO.D.adv)}</b><small>${esc(L.hm_adv)}</small></span>${ICON.next}</a>`;
        if (items.length) rest += `${heading(L.done_title, allLink)}<div class="tks">${items.slice(0, 2).map((g) => ticket(g)).join("")}</div>`;
      }
      if (draft && !hero.includes('href="#/new"')) rest = DRAFT.homeRow(draft) + rest;
      if ((extra.afisha || []).length) rest += `${heading(L.hm_afisha, `<a href="#/afisha">${esc(L.hm_afisha_all)}</a>`)}<div class="posters">${extra.afisha.map((g) => AFISHA.poster(g)).join("")}</div>`;
      const html = hero + "|" + rest;
      if (page.dataset.html !== html) { page.dataset.html = html; $("#hero", page).innerHTML = hero; $("#rest", page).innerHTML = rest + paws; }
      cat.setMood(mood, say, text);
    }
    await load().catch((e) => { $("#hero", page).innerHTML = `<div class="errors">${esc(explain(e))}</div>`; cat.setMood("sad"); });
    tick(page);
    every(15000, () => load().catch(() => {}));
  }

  // ================================================================ СПИСОК РОЗЫГРЫШЕЙ
  const isWaiting = (g) => g.status === "scheduled" || g.status === "gathering"; // ещё не вышел: ждёт срока или партнёров
  const bySoon = (a, b) => new Date(a.publish_at || a.created_at) - new Date(b.publish_at || b.created_at);
  async function pageList() {
    const page = mount(`<h1 class="pagetitle">${esc(L.nav.list)}${decor("stroke")}</h1><div class="tabs" role="tablist" id="seg"></div><div id="list"><div class="skel"></div><div class="skel"></div></div>`);
    let items = [], joined = [], teams = [];
    const lists = () => [["run", L.ls_run, items.filter((g) => g.status === "active").sort((a, b) => new Date(a.end_at) - new Date(b.end_at))],
      ["done", L.ls_done, items.filter((g) => g.status !== "active" && !isWaiting(g))], ["mine", L.ls_mine, joined],
      ["plan", L.ls_plan, items.filter(isWaiting).sort(bySoon)], ["team", TEAM.C.tab, teams]];
    function draw() {
      const all = lists().filter((x) => (x[0] !== "plan" && x[0] !== "team") || x[2].length); // «Ждут» и «Партнёр» появляются вместе с первым розыгрышем
      const has = (key) => (all.find((x) => x[0] === key) || [0, 0, []])[2].length > 0, auto = ["run", "plan", "done", "team", "mine"].find(has) || "run";
      const now = all.some((x) => x[0] === API.listTab) ? API.listTab : auto, plan = all.findIndex((x) => x[0] === "plan");
      if (plan > 0) all.splice(1, 0, ...all.splice(plan, 1));
      $("#seg", page).innerHTML = all.map(([k, n, l]) => `<button type="button" class="tab ${k === now ? "on" : ""}" role="tab" aria-selected="${k === now}" data-seg="${k}">${esc(n)}<span class="n">${l.length || ""}</span></button>`).join("");
      $("#seg", page).querySelectorAll("[data-seg]").forEach((b) => b.addEventListener("click", () => { API.listTab = b.dataset.seg; haptic("select"); draw(); }));
      const list = all.find((x) => x[0] === now)[2];
      $("#list", page).innerHTML = list.length ? `<div class="tks">${list.map((g) => ticket(g, now === "mine" || now === "team" ? now : "")).join("")}</div>${paws}`
        : `<div class="nothing">${decor("splat2")}<div id="cat"></div><b>${esc(L["ls_empty_" + now])}</b><p>${esc(L["ls_empty_" + now + "_t"])}</p></div>`;
      if (!list.length) { const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood(now === "run" ? "wave" : "check"); }
    }
    async function load() {
      const [gs, extra] = await Promise.all([api("GET", "/api/giveaways"), api("GET", "/api/home?tz=0")]);
      const fresh = JSON.stringify([gs, extra.joined, extra.teams]);
      if (page.dataset.data === fresh) return;
      page.dataset.data = fresh; items = gs; joined = extra.joined; teams = extra.teams; draw();
    }
    await load().catch((e) => { $("#list", page).innerHTML = `<div class="errors">${esc(explain(e))}</div>`; });
    tick(page);
    every(15000, () => load().catch(() => {}));
  }

  // ================================================================ ПРОФИЛЬ
  function remember(key, value) { // тексты и цвета выбраны при загрузке, поэтому страницу открываем заново
    try { localStorage.setItem(key, value); if (localStorage.getItem(key) !== value) return false; } catch (e) { return false; }
    location.reload(); return true;
  }
  const useLang = (lang) => remember(LANG_KEY, lang);
  function choiceSheet(title, hint, options, now, pick) {
    const sh = openSheet(`<h2>${esc(title)}</h2><p class="sheet-hint">${esc(hint)}</p><div class="zones" role="radiogroup">${Object.entries(options).map(([k, n]) => `<button type="button" role="radio" aria-checked="${k === now}" data-pick="${k}"><span>${esc(n)}</span><i class="mark"></i></button>`).join("")}</div>`, title);
    sh.el.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => { haptic("select"); sh.close(); if (b.dataset.pick !== now) pick(b.dataset.pick); }));
  }
  const LANGS = { ru: "Русский", en: "English" };
  const langSheet = () => choiceSheet(L.me_lang, L.me_lang_t, LANGS, LANG, async (lang) => {
    try { await api("POST", "/api/me", { lang }); useLang(lang); } catch (e) { haptic("error"); failBox(e); }
  });
  const themeSheet = () => choiceSheet(L.me_theme, L.me_theme_t, L.themes, theme, (v) => remember("kl_theme", v));
  async function pageProfile() {
    const user = API.me.user || {}, name = user.first_name || L.brand;
    const page = mount(`<div class="who ${API.me.premium ? "golden" : ""}"><div class="avatar big fill">${initial(name)}</div><div><h1>${esc(name)}</h1><span>${esc(API.me.premium ? GOLD.G.name : L.me_free)}</span></div></div>
      <a class="ink promo golden" href="#/gold">${decor("splat2")}<b>${esc(GOLD.G.name)}</b><span>${esc(L.me_pm_t)}</span><i class="btn paper sm">${esc(API.me.premium ? L.me_pm_on : L.me_pm_from(API.me.prices.post))}</i></a>
      <div class="facts" id="facts"><div><b>·</b><span>${esc(L.me_total)}</span></div><div><b>·</b><span>${esc(L.people_total)}</span></div><div><b>·</b><span>${esc(L.channels)}</span></div></div>
      <div id="menu"></div>${paws}`);
    // Три коротких списка вместо одного длинного: работа, настройки, помощь.
    const groups = [
      [L.me_work, [...(API.me.admin ? [[ICON.bars, L.me_admin, () => navigate("#/admin"), false, API.me.to_review || ""]] : []),
        [ICON.bulb, STUDIO.D.adv, () => navigate("#/advice")], [ICON.star, GOLD.G.stats_open, () => navigate("#/stats")],
        [ICON.drop, STUDIO.D.brand, () => navigate("#/brand"), false, API.me.brand ? `<i class="tag gilt">${esc(L.me_on)}</i>` : ""],
        ...(API.me.afisha ? [[ICON.poster, L.hm_afisha, () => navigate("#/afisha")]] : [])]],
      [L.me_set, [[ICON.chat, L.me_lang, langSheet, false, LANGS[LANG]], [ICON.moon, L.me_theme, themeSheet, false, esc(L.themes[theme])], [ICON.globe, L.me_zone, () => SETUP.zoneSheet(API.me.tz, (tz) => { $("#menu .zone-now", page).textContent = SETUP.cityOf(tz); }), false, `<span class="zone-now">${esc(SETUP.cityOf(API.me.tz))}</span>`],
        [ICON.sound, L.sounds, flipSound, false, null, sound.on, L.sounds_t], ...(API.me.afisha ? [[ICON.bell, L.me_digest, flipDigest, false, null, API.me.digest, L.me_digest_t]] : [])]],
      [L.me_help, [[ICON.cat, L.me_tour, () => startTour()], [ICON.paw, L.me_tips, showTips], [ICON.chat, CARE.C.title, () => CARE.open()],
        [ICON.lock, L.data_link, () => openPage(new URL("privacy.html", location.href).href)], [ICON.doc, L.pm_terms, () => openPage(new URL("terms.html", location.href).href)],
        [ICON.trash, L.data_del, wipe, true]]],
    ];
    const gift = `<a class="invite gift-card" href="#/invite">${ICON.gift}<span><b>${esc(STUDIO.D.inv)}</b><small>${esc(STUDIO.D.inv_t)}</small></span>${ICON.next}</a>`;
    $("#menu", page).innerHTML = groups.map(([title, items], n) => `${heading(title)}<div class="menu card">${items.map(([icon, text, , danger, value, on, note], i) => on === undefined
      ? `<button type="button" class="${danger ? "danger" : ""}" data-i="${n}.${i}">${icon}<span>${esc(text)}</span>${value ? `<b class="menu-value">${value}</b>` : ""}${ICON.next}</button>`
      : `<button type="button" class="switch" role="switch" aria-checked="${on}" data-i="${n}.${i}">${icon}<span>${esc(text)}<small>${esc(note)}</small></span><i></i></button>`).join("")}</div>${n ? "" : gift}`).join("");
    page.querySelectorAll("#menu [data-i]").forEach((b) => b.addEventListener("click", () => { const [n, i] = b.dataset.i.split("."); haptic(); groups[n][1][i][2](b); }));
    function flipSound(b) { sound.set(!sound.on); b.setAttribute("aria-checked", sound.on); if (sound.on) setTimeout(() => sound.play("meow", 0.5), 250); }
    async function flipDigest(b) { if (await setDigest(!API.me.digest)) b.setAttribute("aria-checked", API.me.digest); }
    function showTips() {
      openSheet(`<h2>${esc(L.me_tips)}</h2><ul class="tips">${L.tips.map((x) => `<li>${decor("paw")}<span>${esc(x)}</span></li>`).join("")}</ul>`, L.me_tips);
    }
    async function wipe() {
      if (!(await confirmBox(L.data_ask))) return;
      try { await api("DELETE", "/api/me"); DRAFT.clear(); haptic("success"); toast(L.data_done); setTimeout(() => tg && tg.close && tg.close(), 1200); }
      catch (e) { haptic("error"); failBox(e); }
    }
    try {
      const [gs, chans] = await Promise.all([api("GET", "/api/giveaways"), api("GET", "/api/channels")]);
      const values = [gs.length, gs.reduce((sum, g) => sum + g.participants, 0), chans.length];
      page.querySelectorAll("#facts b").forEach((b, i) => { b.textContent = values[i]; });
    } catch (e) {}
  }

  // ================================================================ ОПЛАТА (сама страница — в gold.js)
  // Счёт открывает сам Telegram. После оплаты ждём, пока бот её запишет: ответ окна оплаты — ещё не деньги.
  const canPay = () => { const ok = !!(tg && inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("6.1")); if (!ok) alertBox(L.pm_old); return ok; };
  async function payInvoice(url, arrived) {
    const status = await new Promise((resolve) => tg.openInvoice(url, resolve));
    if (status === "failed") { haptic("error"); alertBox(L.pm_failed); return false; }
    if (status === "cancelled") return false;
    for (let i = 0; i < 12; i++) {
      if (await arrived().catch(() => false)) { API.me = await api("GET", "/api/me"); haptic("success"); toast(L.pm_paid); return true; }
      await new Promise((done) => setTimeout(done, 1000 + i * 250));
    }
    alertBox(L.pm_wait); return false;
  }
  async function buy(kind) { // post | sub | brand | year | inkyear
    if (!canPay()) return false;
    const before = await api("GET", "/api/premium"), { url } = await api("POST", `/api/pay/${kind}`);
    return payInvoice(url, async () => { // оплата дошла: прибавился пост или сдвинулся срок
      const now = await api("GET", "/api/premium");
      return kind === "post" ? now.credits > before.credits : /^(brand|inkyear)$/.test(kind) ? now.brand.until !== before.brand.until : now.until !== before.until;
    });
  }
  async function buyGifts(order) { // подарки победителям, комиссия и, если нужно, золотой пост — одним счётом
    const bill = await api("POST", "/api/pay/gifts", order);
    if (bill.paid) return true; // оплачено раньше, но розыгрыш тогда не вышел
    return canPay() && payInvoice(bill.url, async () => (await api("POST", "/api/pay/gifts", { ...order, check: true })).paid);
  }

  // Докуда человек дошёл в создании: отмечаем по одному разу, чтобы владелец бота видел, где люди бросают.
  function reach(step) {
    const seen = API.me && API.me.steps;
    if (!seen || seen[step]) return;
    seen[step] = true; api("POST", `/api/steps/${step}`).catch(() => { seen[step] = false; });
  }
  // Письмо с новинками афиши по пятницам. Разрешение писать первым даёт сам Telegram.
  async function writeAccess() {
    if (!(tg && inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("6.9"))) return true;
    return new Promise((resolve) => tg.requestWriteAccess((ok) => resolve(!!ok)));
  }
  async function setDigest(on) {
    try {
      if (on && !(await writeAccess())) { toast(L.j_no_access); return false; }
      await api("POST", "/api/me/digest", { on }); API.me.digest = on; haptic("success"); toast(on ? L.me_digest_on : L.me_digest_off); return true;
    } catch (e) { haptic("error"); failBox(e); return false; }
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
    let limit = freeLimit; // 0 — без лимита: подписка или золотой пост
    const maxWinners = me.max_winners || 100;
    if (online && !channels.length) { // без канала публиковать некуда — говорим об этом сразу, а не в конце
      const page = mount(`<div class="nothing tall">${decor("splat2")}<div id="cat"></div><b>${esc(L.cr_nochan)}</b><p>${esc(L.no_channels_text)}</p></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
      const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood("wave");
      setMain(L.hm_connect, () => navigate("#/channels", true));
      return;
    }
    if (online) reach("new");
    const label = (text, aside = "") => `<div class="heading"><h2>${esc(text)}</h2>${aside}</div>`;
    const only = online && channels.length === 1 ? channels[0].title : ""; // выбирать не из чего
    const page = mount(`${sceneHtml(only ? `<span class="lite">${esc(DRAFT.D.into(only))}</span><span class="full">${esc(L.new_giveaway)}</span>` : esc(L.new_giveaway))}
      <nav class="steps full">${L.steps.map((n, i) => `<button type="button" data-step="${i}"><i>${decor("stroke")}</i><span>${esc(n)}</span></button>`).join("")}</nav>
      ${!inTelegram ? `<div class="hint" style="margin:0 0 18px;text-align:center">${esc(L.demo)}</div>` : ""}
      <div class="step" data-panel="0">
        <div id="draftBar"></div>
        <div class="section" id="textSec"><div class="card">
          <div class="toolbar">
            <button type="button" data-tag="b"><b>${L.tb_b}</b></button><button type="button" data-tag="i"><i>${L.tb_i}</i></button>
            <button type="button" data-tag="u"><u>${L.tb_u}</u></button><button type="button" data-tag="s"><s>${L.tb_s}</s></button>
            <button type="button" data-tag="blockquote" aria-label="❝">${ICON.quote}</button><button type="button" id="linkBtn" aria-label="${esc(L.tb_link)}">${ICON.link}</button>
            <button type="button" data-tag="tg-spoiler" aria-label="${esc(L.tb_spoiler)}">${ICON.hide}</button>
          </div>
          <div class="linkbar" id="linkbar" hidden><input class="field" id="linkUrl" type="url" inputmode="url" placeholder="https://…"><button type="button" class="btn sm" id="linkApply">OK</button></div>
          <textarea id="text" placeholder="${esc(L.text_ph)}"></textarea>
          <div class="meter" id="meter"><i></i></div>
          <div class="counter"><span>${online ? "" : esc(L.photo_legacy)}</span><span class="mono" id="count">0</span></div>
          ${online ? `<div class="photo"><input type="file" id="photo" class="file" accept="image/*">
            <label for="photo"><span class="thumb" id="thumb">＋</span><span class="info"><b id="photoTitle">${esc(L.photo_add)}</b><span id="photoHint">${esc(L.photo_hint)}</span></span></label>
            <button type="button" class="btn sm ghost" id="photoRemove" hidden>${esc(L.photo_remove)}</button></div>` : ""}
        </div></div>
        <div class="section" id="tpls">${label(L.tpl_title)}<div class="chips">${L.tpl.map((x) => `<button type="button" class="chip" data-tpl="${x.k}">${esc(x.n)}</button>`).join("")}</div></div>
        ${online ? `<button type="button" class="quiet full" id="toLite">${esc(DRAFT.D.less)}</button>` : ""}</div>
      <div class="step" data-panel="1" hidden>
        <div class="section ${only ? "full" : ""}">${label(L.sec_channel)}<div class="chanpick" id="channels" role="radiogroup"></div></div>
        <div class="section full">${label(L.sec_required, '<span class="aside" id="limitNote"></span>')}<div class="card" id="required"></div>${online ? `<div class="opts" id="joinRows"></div>` : ""}</div>
        ${guardOn ? `<div class="section full">${label(L.sec_guard)}<div class="tabs" id="guard" role="radiogroup">${["off", "standard", "strict"].map((g) => `<button type="button" class="tab" role="radio" data-guard="${g}">${esc(L.guard[g])}</button>`).join("")}</div>
          <p class="hint" id="guardHint"></p></div>` : ""}</div>
      <div class="step" data-panel="2" hidden>
        ${online ? `<div class="section full">${label(GAMES.T.how)}<div id="modes"></div></div>` : ""}
        <div class="section win-sec">${label(L.sec_winners)}<div class="dial">
          <button type="button" id="minus" aria-label="−">−</button><span class="value" id="winners">1</span><button type="button" id="plus" aria-label="+">+</button></div>
          ${online ? `<div class="opts full" id="prizeRow"></div>` : ""}</div>
        <div class="section" id="timeSec">${label(L.sec_end)}<div id="tip" class="full"></div><div class="quick" id="quick"></div>
          <input class="field" type="datetime-local" id="endAt"><p class="hint" id="utc"></p>${online ? `<div class="opts full" id="timeRows"></div>` : ""}</div>
        ${online ? '<button type="button" class="proof more-set lite" data-more-set="1"></button>' : ""}</div>
      <div class="step" data-panel="3" hidden>
        <div class="card preview-wrap section"><div class="post"><div class="post-head" id="previewHead"></div>
          <div class="bubble"><img id="previewImg" alt="" hidden><div class="body" id="preview"></div></div><div class="post-btn" id="postBtn"></div></div></div>
        <div class="lite after-post"><p class="hint" id="guardLine"></p><button type="button" class="quiet" id="toEdit">${ICON.edit}${esc(DRAFT.D.change)}</button></div>
        ${plans ? `<div class="section">${label(L.plan)}<div class="plans" id="plans" role="radiogroup"></div></div>` : ""}
        <div id="golden" hidden></div>
        ${online ? `<div class="opts section full" id="moreRows"></div><button type="button" class="proof more-set lite" data-more-set="3"></button>` : ""}
        <div class="recap full" id="recap"></div></div>
      <div class="errors" id="errors" hidden></div>
      <button type="button" class="btn block fallback-submit" id="fallbackMain" hidden></button>${online ? CARE.line() : ""}`);
    const cat = klyaksa(); $("#cat", page).appendChild(cat);
    const say = $("#say", page), ta = $("#text", page);
    const state = {
      channel: channels.length ? channels[0].id : null,
      required: new Set(channels.length ? [channels[0].id] : []),
      winners: 1, endAt: roundMin(new Date(Date.now() + 24 * 3600e3)), quick: 24, photo: null, photoUrl: null, photoFrom: null, guard: "standard", premium: false,
      go: SETUP.defaults(), tz: me.tz, prizes: [], claim: 0, publishAt: null, repeat: "", afisha: false, card: true,
      mode: "random", task: null, quiz: [], tries: 3, gifts: [], live: false, joint: false,
    };
    const LAST = 3, triedStep = [false, false, false, false];
    let step = 0, lastAct = 0, sending = false, moodTimer = null, prevWinners = 1;
    // Быстрый вид: текст, канал, победители и срок на одной странице, потом сразу пост. Это те же поля, лишние просто спрятаны (.full).
    let lite = online && !params.get("advice") && !DRAFT.full.get();
    page.classList.toggle("lite-on", lite);
    const golden = () => online && (state.premium || me.premium); // золотой пост: куплен или по подписке
    const setPlan = (premium) => { state.premium = premium; limit = premium ? 0 : freeLimit; };
    const roomFor = () => (limit ? limit - (state.joint ? 1 : 0) : 0); // партнёру тоже нужно место в бесплатном розыгрыше
    // Предлагает золотой пост, если выбранное бывает только в нём.
    async function askGolden(reason) {
      if (golden()) return true;
      if (!plans || !(await confirmBox(me.credits ? GAMES.T.golden_have : GAMES.T.golden_ask[reason](me.prices.post)))) return false;
      setPlan(true); return true;
    }
    if (plans && me.credits) setPlan(true); // уже оплачен — используем его
    const startAt = () => (state.publishAt || new Date()).getTime(); // срок считаем от выхода поста
    const setHours = (h) => { state.endAt = roundMin(new Date(startAt() + h * 3600e3)); state.quick = [1, 24, 72, 168].includes(h) ? h : null; };
    const useTemplate = (key) => {
      const x = L.tpl.find((one) => one.k === key);
      if (x) { ta.value = x.t; state.winners = x.w; setHours(x.h); }
    };
    useTemplate(params.get("t"));
    const wanted = Number(params.get("ch")); // «Провести здесь розыгрыш»
    if (channels.some((c) => c.id === wanted)) { state.channel = wanted; state.required = new Set([wanted]); }
    page.querySelectorAll("[data-tpl]").forEach((b) => b.addEventListener("click", () => { useTemplate(b.dataset.tpl); haptic("select"); render(); }));
    // «Повторить»: берём всё из прошлого розыгрыша, срок — такой же длины.
    async function fillFrom(id) {
      const old = await api("GET", `/api/giveaways/${id}`);
      ta.value = old.text; state.winners = Math.min(old.winners_count, maxWinners);
      if (old.channel_id && channels.some((c) => c.id === old.channel_id)) state.channel = old.channel_id;
      const req = old.required_ids.slice(0, limit || undefined);
      if (req.length) state.required = new Set(req);
      if (guardOn) state.guard = old.protection;
      if (old.premium && old.options) state.go = { ...SETUP.defaults(), ...old.options, cs: [] }; // промокоды одноразовые
      state.gifts = me.gifts ? old.gifts || [] : [];
      state.prizes = (old.prizes || []).map((name, i) => (state.gifts[i] ? "" : name)); state.claim = old.claim_hours || 0; state.tz = old.tz || state.tz; state.card = old.picture !== false;
      state.quiz = (old.quiz || []).slice(0, golden() ? 3 : 1); state.tries = old.quiz_tries === null ? 0 : old.quiz_tries; state.live = !!old.live;
      if (old.mode === "contest" && golden()) { state.mode = "contest"; state.task = { q: old.task.q }; } // загаданное число уже все знают — его не повторяем
      setHours(Math.max(1, Math.round((new Date(old.end_at) - new Date(old.created_at)) / 3600e3)));
      if (old.has_photo) {
        state.photoFrom = id;
        try { state.photoUrl = URL.createObjectURL(await api("GET", `/api/giveaways/${id}/photo`)); } catch (e) {} // без превью тоже можно
      }
    }
    // Призы, подсказка и другие строки бота занимают место в посте — столько же остаётся меньше для текста.
    const taskLine = () => (state.mode === "number" ? GAMES.T.line_number(esc(state.task.q), GAMES.num(state.task.lo), GAMES.num(state.task.hi)) : state.mode === "contest" ? GAMES.T.line_contest(esc(state.task.q)) : "");
    const quizLine = () => (!state.quiz.length ? "" : state.quiz.length > 1 ? GAMES.T.line_quizzes(state.quiz.length) : GAMES.T.line_quiz(esc(state.quiz[0].q)));
    const goldLines = () => (!golden() ? [] : [state.go.kw.trim() ? L.word_line(esc(state.go.kh.trim())) : "", state.go.fr && state.mode === "random" ? L.friends_line : "", state.go.in ? GAMES.T.line_instant(state.go.in.codes.length) : ""]);
    const tailLines = () => [state.claim ? L.claim_line(SETUP.S.claims[state.claim]) : "", state.live ? GAMES.T.line_live : ""];
    const botLines = () => [taskLine(), quizLine(), ...goldLines(), prizeText(), ...tailLines()].filter(Boolean);
    const textLimit = () => ((state.photo || state.photoFrom ? me.caption_limit : me.text_limit) || 3796) - (online ? Math.max(0, visibleLength(botLines().join("\n\n")) - 60) : 0);
    const prizes = () => (online ? GAMES.listed(state) : []), prizeText = () => (prizes().length ? `${L.prizes_line}\n${SETUP.prizeLines(prizes(), state.winners)}` : "");

    const avatar = (c, fill) => `<div class="avatar${fill ? " fill" : ""}">${initial(c.title)}</div>`;
    function rowsHtml(isReq) {
      if (!channels.length) return `<div class="empty">${esc(L.err_channel)}${online ? ` <a href="#/channels">${esc(L.channels)} →</a>` : ""}</div>`;
      return channels.map((c) => {
        const on = isReq ? state.required.has(c.id) : state.channel === c.id;
        const blocked = isReq && !on && limit && state.required.size >= roomFor();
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
            state.ownTerms = true;
            if (state.required.has(id)) state.required.delete(id);
            else if (limit && state.required.size >= roomFor()) {
              if (!plans) { alertBox(L.limit_alert(limit)); return; }
              confirmBox(me.credits ? L.plan_ask_have(limit) : L.plan_ask(limit, me.prices.post)).then((yes) => { if (yes) { setPlan(true); state.required.add(id); haptic("select"); render(); } });
              return;
            }
            else state.required.add(id);
          } else {
            const prev = state.channel; state.channel = id;
            if (prev !== id && !state.ownTerms && state.required.size === 1 && state.required.has(prev)) state.required = new Set([id]); // условия человек не трогал
            else if (prev !== id && !state.required.has(id) && (!limit || state.required.size < roomFor())) state.required.add(id);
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
        state.photo = f; state.photoFrom = null; state.photoUrl = URL.createObjectURL(f); DRAFT.photo.keep(f); haptic(); render();
      });
      $("#photoRemove", page).addEventListener("click", (e) => {
        e.preventDefault(); if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
        state.photo = null; state.photoFrom = null; state.photoUrl = null; DRAFT.photo.drop(); render();
      });
      onLeave(() => state.photoUrl && URL.revokeObjectURL(state.photoUrl));
    }

    // победители и время
    const setW = (n) => { state.winners = Math.max(1, Math.min(maxWinners, n)); haptic("select"); render(); };
    $("#minus", page).addEventListener("click", () => setW(state.winners - 1));
    $("#plus", page).addEventListener("click", () => setW(state.winners + 1));
    $("#quick", page).innerHTML = [1, 24, 72, 168].map((h, i) => `<button type="button" class="chip" data-h="${h}">${esc(L.quick[i])}</button>`).join("");
    $("#quick", page).querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
      setHours(Number(c.dataset.h)); haptic("select"); render();
    }));
    $("#endAt", page).addEventListener("change", (e) => { const d = new Date(e.target.value); if (!isNaN(d)) { state.endAt = roundMin(d); state.quick = null; render(); } });

    page.querySelectorAll("[data-guard]").forEach((b) => b.addEventListener("click", () => { state.guard = b.dataset.guard; haptic("select"); render(); }));

    function payload() {
      const data = { v: 1, ch: state.channel, t: ta.value.trim(), r: [...state.required], w: state.winners, e: state.endAt.toISOString() };
      if (guardOn) data.p = state.guard;
      if (state.photoFrom) data.pf = Number(state.photoFrom);
      if (state.premium) data.pm = true;
      if (golden()) data.go = state.go;
      if (!online) return data;
      data.tz = state.tz;
      const list = prizes(), gift = list.map((_, i) => state.gifts[i]);
      if (list.length) data.pz = list.map((name, i) => (gift[i] ? "" : name));
      if (gift.some(Boolean)) data.gf = giftOrder(gift);
      if (state.mode !== "random") { data.md = state.mode; data.tk = state.task; }
      if (state.quiz.length) { data.qz = state.quiz; data.qt = state.tries || null; }
      if (state.live) data.lv = true;
      if (state.joint) data.jt = true;
      if (state.claim) data.cl = state.claim;
      if (state.publishAt) { data.pa = state.publishAt.toISOString(); if (state.repeat) data.rp = state.repeat; }
      if (state.afisha && canList()) data.af = true;
      if (!state.card) data.cd = false;
      return data;
    }
    const giftOrder = (list) => list.map((g) => (!g ? null : g.premium ? { premium: g.premium } : { id: g.id }));
    // Ошибки по шагам: каждый шаг проверяется, когда с него уходят.
    function stepErrors(i) {
      const errs = [], text = ta.value.trim();
      if (i === 0) {
        if (!text) errs.push(L.err_text);
        if (visibleLength(text) > textLimit()) errs.push(L.err_long(textLimit()));
        if (!online && new TextEncoder().encode(JSON.stringify(payload())).length > MAX_PAYLOAD_BYTES) errs.push(L.err_bytes);
      } else if (i === 1) {
        if (!channels.length) errs.push(L.err_channel);
        else if (!state.required.size) errs.push(L.err_required);
      } else if (i === 2) {
        if (state.publishAt && state.publishAt < Date.now() + 60e3) errs.push(L.err_plan);
        if (state.endAt.getTime() < startAt() + 60e3) errs.push(state.publishAt ? L.err_end_first : L.err_past);
        if (state.endAt.getTime() > startAt() + 365 * 864e5) errs.push(L.err_far);
        if (state.repeat && state.endAt - startAt() > { day: 1, week: 7, weeks2: 14, month: 28 }[state.repeat] * 864e5) errs.push(L.err_overlap);
        if (prizes().some((v) => !v)) errs.push(L.err_prizes);
        if (state.gifts.some(Boolean) && GAMES.overLimit(state)) errs.push(GAMES.overLimit(state));
      }
      return errs;
    }
    // В быстром виде первые три шага на одной странице.
    const errorsOf = (i) => (lite && i === 0 ? [0, 1, 2].flatMap(stepErrors) : stepErrors(i));
    function updateMood() {
      if (sending) { cat.setMood("check", say, L.say.sending); return; }
      const errs = errorsOf(step);
      if (triedStep[step] && errs.length) cat.setMood("sad", say, L.say_fix);
      else if (Date.now() - lastAct < 1400) cat.setMood("check", say, L.say.check);
      else if (step === LAST) cat.setMood("win", say, lite && !state.joint && !state.publishAt ? DRAFT.D.say_look : online ? L.say_step[LAST] : L.say_step_legacy);
      else if (lastAct && !errs.length) cat.setMood("win", say, L.say_ok);
      else cat.setMood(step ? "hero" : "wave", say, L.say_step[step]);
    }
    const mustPay = () => state.premium && !me.credits;
    const due = () => (online ? GAMES.bill(state).sum : 0) + (mustPay() ? me.prices.post : 0); // подарки, комиссия и золотой пост
    function finalText() {
      const sum = due();
      if (!online) return L.continue;
      if (state.joint) return sum ? GAMES.T.pay_joint(sum) : GAMES.T.joint_go;
      if (state.publishAt) return sum ? L.go_plan_pay(sum) : L.go_plan;
      return sum ? L.plan_pay(sum) : L.publish;
    }
    function setStepButton() {
      if (step !== LAST) setMain(lite ? DRAFT.D.look : L.next, () => goTo(lite ? LAST : step + 1));
      else setMain(finalText(), submit, golden());
    }
    function drawPlans() {
      const box = $("#plans", page);
      if (!box) return;
      const card = (premium, name, text, cost) => `<button type="button" role="radio" aria-checked="${state.premium === premium}" class="plan ${premium ? "golden" : ""} ${state.premium === premium ? "on" : ""}" data-plan="${premium ? 1 : 0}"><b>${esc(name)}</b><span>${esc(text)}</span><i class="mono">${esc(cost)}</i></button>`;
      box.innerHTML = card(false, L.plan_free, L.plan_free_t(freeLimit), L.plan_free_p) + card(true, L.plan_pm, L.plan_pm_t, me.credits ? L.plan_have : `${me.prices.post} ⭐`);
      box.querySelectorAll("[data-plan]").forEach((b) => b.addEventListener("click", () => {
        const premium = b.dataset.plan === "1";
        if (!premium && state.required.size > freeLimit - (state.joint ? 1 : 0)) { haptic("warning"); toast(L.plan_toomany(freeLimit - (state.joint ? 1 : 0))); return; }
        setPlan(premium); haptic("select");
        if (!premium && !golden()) { // убираем то, что бывает только в золотом посте
          const extra = state.mode === "contest" || state.quiz.length > 1 || state.publishAt;
          if (state.publishAt) publishNow();
          if (state.mode === "contest") { state.mode = "random"; state.task = null; }
          state.quiz = state.quiz.slice(0, 1); if (extra) toast(GAMES.T.back_black);
        }
        setStepButton(); render();
      }));
    }
    function publishNow() { const length = state.endAt - state.publishAt; state.publishAt = null; state.repeat = ""; state.endAt = roundMin(new Date(Date.now() + length)); }
    const noRepeat = () => (!me.premium ? SETUP.S.r_sub : state.mode === "number" ? GAMES.T.number_once : state.gifts.some(Boolean) ? GAMES.T.no_repeat : ""); // почему нельзя повторять
    // Кто победит: случай, самый близкий ответ или голосование.
    function drawModes() {
      const box = $("#modes", page); box.innerHTML = GAMES.modeTiles(state, golden() || !plans);
      box.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", async () => {
        const mode = b.dataset.mode, done = () => { if (noRepeat()) state.repeat = ""; setStepButton(); render(); }; haptic("select");
        if (mode === "random") { state.mode = "random"; state.task = null; done(); return; }
        if (mode === "contest" && !(await askGolden("contest"))) return;
        done(); (mode === "number" ? GAMES.numberSheet : GAMES.contestSheet)(state, done);
      }));
    }
    // Строки «название — значение»: призы, время, афиша. Подробности — в шторках (setup.js, games.js).
    const canList = () => { const c = channels.find((one) => one.id === state.channel); return !!(me.afisha && c && c.username); };
    function drawRows() {
      const { S, row, value, toggle } = SETUP, on = (box, id, fn) => { const el = $(`[data-opt="${id}"]`, box); if (el) el.addEventListener("click", () => { haptic(); fn(); }); };
      const list = prizes(), prizeBox = $("#prizeRow", page), timeBox = $("#timeRows", page), moreBox = $("#moreRows", page), joinBox = $("#joinRows", page), G = GAMES.T, redraw = () => { if (noRepeat()) state.repeat = ""; setStepButton(); render(); };
      joinBox.innerHTML = row("quiz", GAMES.icons.quiz, G.quiz, value(state.quiz.length ? G.quiz_n(state.quiz.length) : G.quiz_none)) + (guardOn ? toggle("joint", GAMES.icons.hands, G.joint, state.joint ? G.joint_note : G.joint_t, state.joint) : "");
      on(joinBox, "quiz", () => GAMES.quizSheet(state, golden, askGolden, redraw));
      on(joinBox, "joint", async () => {
        if (!state.joint && limit && state.required.size >= limit && !(await askGolden("joint"))) return;
        state.joint = !state.joint; if (state.joint && state.publishAt) publishNow(); redraw();
      });
      const total = GAMES.bill(state).stars;
      prizeBox.innerHTML = row("prizes", ICON.medal, S.prizes, total ? `<i class="tag stars">${GAMES.num(total)} ⭐</i>` : value(list.length ? list.filter(Boolean).join(", ") : S.p_none));
      on(prizeBox, "prizes", () => GAMES.prizesSheet(state, redraw));
      const when = state.joint ? G.joint_plan : state.publishAt ? fmtShort(state.publishAt) : S.pl_now;
      timeBox.innerHTML = row("plan", ICON.clock, S.plan, value(when, state.repeat ? ICON.repeat : ""), state.joint ? "still" : "", golden() || state.joint ? "" : GOLD.G.golden)
        + row("zone", ICON.globe, S.zone, value(SETUP.cityOf(state.tz))) + (guardOn ? row("claim", ICON.gift, S.claim, value(S.claims[state.claim])) : "");
      on(timeBox, "plan", async () => {
        if (state.joint) return; // выйдет по кнопке, когда соберутся партнёры
        if (!golden()) {
          if (!plans || !(await confirmBox(me.credits ? L.plan_ask_time_have : L.plan_ask_time(me.prices.post)))) return;
          setPlan(true); redraw();
        }
        SETUP.planSheet(state, noRepeat(), () => { state.quick = [1, 24, 72, 168].find((h) => Math.abs(state.endAt - startAt() - h * 36e5) < 6e4) || null; redraw(); });
      });
      on(timeBox, "zone", () => SETUP.zoneSheet(state.tz, (tz) => { state.tz = tz; redraw(); }));
      on(timeBox, "claim", () => SETUP.claimSheet(state, redraw, state.gifts.some(Boolean)));
      moreBox.innerHTML = (guardOn ? toggle("live", GAMES.icons.cast, G.live, G.live_t, state.live) : "") + (me.afisha ? toggle("afisha", ICON.poster, S.afisha, canList() ? S.af_t : S.af_closed, state.afisha && canList(), !canList()) : "")
        + toggle("card", ICON.image, S.card, S.card_t, state.card);
      on(moreBox, "live", () => { state.live = !state.live; redraw(); }); on(moreBox, "afisha", () => { state.afisha = !state.afisha; redraw(); }); on(moreBox, "card", () => { state.card = !state.card; redraw(); });
    }
    function showStep(i) {
      if (lite && i !== LAST) i = 0;
      if (online && i === LAST) reach("look");
      step = i; lastAct = 0; clearTimeout(moodTimer);
      page.classList.toggle("lite-on", lite);
      page.querySelectorAll("[data-panel]").forEach((el) => { const n = Number(el.dataset.panel); el.hidden = lite && !i ? n === LAST : n !== i; });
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
      for (let i = step; i < (lite ? Math.min(target, 1) : target); i++) {
        triedStep[i] = true;
        if (errorsOf(i).length) { showStep(i); haptic("error"); if (lite) showError(); return; }
      }
      haptic("select"); showStep(target);
    }
    // На длинной странице ошибка встаёт рядом с тем полем, где её исправляют.
    const errorHome = $("#errors", page).nextElementSibling;
    function placeError() {
      const box = $("#errors", page);
      if (lite && step === 0) $(stepErrors(0).length || !stepErrors(2).length ? "#textSec" : "#timeSec", page).after(box); else errorHome.before(box);
    }
    function showError() { $("#errors", page).previousElementSibling.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "center" }); if (stepErrors(0).length && !ta.value.trim()) ta.focus({ preventScroll: true }); }
    function setLite(on, i) {
      lite = on; DRAFT.full.set(!on); haptic("select"); showStep(i);
      if (!on && i !== LAST) { clearTimeout(moodTimer); cat.setMood("hero", say, DRAFT.D.say_full); }
    }
    page.querySelectorAll("[data-more-set]").forEach((b) => b.addEventListener("click", () => { if (!sending) setLite(false, Number(b.dataset.moreSet)); }));
    if (online) { $("#toLite", page).addEventListener("click", () => setLite(true, 0)); $("#toEdit", page).addEventListener("click", () => goTo(0)); }
    page.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => goTo(Number(b.dataset.step))));
    backHandler = () => { if (sending) return true; if (!step) return false; goTo(lite ? 0 : step - 1); return true; };

    function render(fromUser = true) {
      if (fromUser) { lastAct = Date.now(); clearTimeout(moodTimer); moodTimer = setTimeout(updateMood, 1450); }
      const chBox = $("#channels", page), rqBox = $("#required", page);
      const pickScroll = chBox.scrollLeft; chBox.innerHTML = channelPick(); chBox.scrollLeft = pickScroll; bindRows(chBox, false);
      rqBox.innerHTML = rowsHtml(true); bindRows(rqBox, true);
      $("#limitNote", page).textContent = limit ? L.limit_of(state.required.size, roomFor()) : L.premium;
      const w = $("#winners", page); w.textContent = state.winners;
      if (prevWinners !== state.winners) { w.classList.remove("bump"); void w.offsetWidth; w.classList.add("bump"); prevWinners = state.winners; }
      $("#minus", page).disabled = state.winners <= 1; $("#plus", page).disabled = state.winners >= maxWinners;
      $("#quick", page).querySelectorAll(".chip").forEach((c) => c.classList.toggle("on", Number(c.dataset.h) === state.quick));
      const endInput = $("#endAt", page); endInput.value = toLocalInput(state.endAt); endInput.min = toLocalInput(new Date(Date.now() + 60e3));
      const inPost = SETUP.fmtPost(state.endAt, state.tz), [ymd, hm] = endInput.value.split("T");
      $("#utc", page).textContent = `${L.tz_hint} ${L.tz_post}: ${inPost}`;
      $("#utc", page).classList.toggle("full", inPost.startsWith(`${ymd.split("-").reverse().join(".")} ${hm}`)); // часы те же — пояснять нечего
      if (guardOn) {
        page.querySelectorAll("[data-guard]").forEach((b) => { const on = b.dataset.guard === state.guard; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); });
        $("#guardHint", page).textContent = L.guard_hint[state.guard];
      }
      // Шаблоны предлагаем, пока человек не начал писать своё.
      const own = ta.value.trim() && !L.tpl.some((x) => x.t.trim() === ta.value.trim());
      $("#tpls", page).hidden = !!own;
      page.querySelectorAll("[data-tpl]").forEach((b) => b.classList.toggle("on", L.tpl.some((x) => x.k === b.dataset.tpl && x.t.trim() === ta.value.trim())));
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
        `\n\n${L.conditions}\n${cond}`;
      html += [taskLine(), quizLine(), ...goldLines()].filter(Boolean).map((line) => `\n\n${line}`).join(""); // тот же порядок, что у бота
      html += `\n\n${prizeText() || `${L.winners} <b>${state.winners}</b>`}\n${L.ends} <b>${esc(SETUP.fmtPost(state.endAt, state.tz))}</b>${tailLines().filter(Boolean).map((line) => `\n${line}`).join("")}`;
      if (me.signature && !golden()) html += `\n\n<i class="sig">${esc(L.signature(me.bot || "bot"))}</i>`;
      $("#preview", page).innerHTML = html;
      const recap = [[1, L.sec_channel, ch ? ch.title : "—"], [1, L.sec_required, String(req.length)], [2, L.sec_winners, String(state.winners)], [2, L.sec_end, fmtShort(state.endAt)]];
      if (guardOn) recap.push([1, L.sec_guard, L.guard[state.guard]]);
      if (state.publishAt) recap.splice(3, 0, [2, SETUP.S.plan, fmtShort(state.publishAt)]);
      if (state.mode !== "random") recap.splice(2, 0, [2, GAMES.T.how, GAMES.T.modes[state.mode][0]]);
      if (state.quiz.length) recap.push([1, GAMES.T.quiz, GAMES.T.quiz_n(state.quiz.length)]);
      if (state.joint) recap.push([1, TEAM.C.s_title, GAMES.T.joint_plan]);
      const cost = online ? GAMES.bill(state) : { stars: 0 };
      if (cost.stars) recap.push([2, GAMES.T.total, `${GAMES.num(cost.stars)} + ${GAMES.num(cost.fee)} ⭐`]);
      const rc = $("#recap", page);
      rc.innerHTML = recap.map(([n, k, v]) => `<button type="button" data-go="${n}"><span>${esc(k)}</span><b>${esc(v)}</b></button>`).join("");
      rc.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => goTo(Number(b.dataset.go))));
      drawPlans();
      const gold = $("#golden", page); gold.hidden = !golden() || (lite && !state.premium); // по подписке золотые настройки ждут в полном виде
      if (golden()) SETUP.drawGolden(gold, state, () => render());
      if (online) {
        drawModes(); drawRows();
        const chosen = DRAFT.more(DRAFT.extras(state, golden(), canList())); page.querySelectorAll("[data-more-set]").forEach((b) => { b.innerHTML = chosen; });
        const line = $("#guardLine", page); line.hidden = !guardOn || state.guard === "off"; line.textContent = DRAFT.D.guard;
      }
      const postBtn = $("#postBtn", page), caption = golden() && state.go.bt.trim();
      postBtn.textContent = caption ? `${caption} (0)` : L.join_btn; postBtn.dataset.style = golden() ? state.go.bs : "";
      const errs = errorsOf(step), box = $("#errors", page);
      placeError(); box.hidden = !(triedStep[step] && errs.length); if (!box.hidden) box.textContent = errs.join("\n");
      updateMood(); if (fromUser) changed();
    }

    async function submit() {
      if (sending) return;
      const bad = [0, 1, 2].find((i) => stepErrors(i).length);
      if (bad !== undefined) { triedStep[lite ? 0 : bad] = true; showStep(bad); haptic("error"); if (lite) showError(); return; }
      if (!online) {
        const data = JSON.stringify(payload());
        if (inTelegram) tg.sendData(data);
        else { const box = $("#errors", page); box.textContent = L.demo_sent + data; box.hidden = false; }
        return;
      }
      sending = true; mainProgress(true); cat.setMood("check", say, L.say.sending);
      try {
        if (due()) {
          const gift = prizes().map((_, i) => state.gifts[i]);
          const paid = gift.some(Boolean) ? await buyGifts({ gf: giftOrder(gift), w: state.winners, post: state.premium }) : await buy("post");
          me = API.me;
          if (!paid) { sending = false; mainProgress(false); setStepButton(); render(); return; }
        }
        let body;
        if (state.photo) { body = new FormData(); body.append("form", JSON.stringify(payload())); body.append("photo", state.photo, state.photo.name); }
        else body = payload();
        const g = await api("POST", "/api/giveaways", body);
        haptic("success"); // что получилось, скажет Клякса на странице розыгрыша
        finished = true; DRAFT.clear();
        navigate(`#/g/${g.id}?new=1`, true);
      } catch (e) {
        sending = false; mainProgress(false); haptic("error");
        me = API.me = await api("GET", "/api/me").catch(() => API.me); setStepButton(); render(false);
        const box = $("#errors", page); box.textContent = explain(e); box.hidden = false;
        cat.setMood("sad", say, L.say.sad); box.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
    // ---- черновик: сохраняем после каждой правки, а при входе возвращаем
    let finished = false, touched = false, edited = false, saveTimer = null, mine = false; // mine — на телефоне лежит то, что сейчас в форме
    const ownText = () => !!ta.value.trim() && !L.tpl.some((one) => one.t.trim() === ta.value.trim());
    const worth = () => ownText() || !!state.photo || !!state.photoFrom || DRAFT.extras(state, golden(), canList()).length > 0;
    function keepDraft() {
      clearTimeout(saveTimer);
      if (!touched || finished || !online) return;
      touched = false;
      if (!worth()) { if (mine) { DRAFT.clear(); mine = false; } return; }
      mine = DRAFT.write({
        t: ta.value, ch: state.channel, r: [...state.required], own: !!state.ownTerms, w: state.winners, q: state.quick, e: state.endAt.getTime(), len: state.endAt - startAt(),
        pa: state.publishAt ? state.publishAt.getTime() : null, rp: state.repeat, g: state.guard, pm: state.premium, go: state.go, tz: state.tz, pz: state.prizes, gf: state.gifts, cl: state.claim,
        af: state.afisha, cd: state.card, md: state.mode, tk: state.task, qz: state.quiz, qt: state.tries, lv: state.live, jt: state.joint, ph: !!state.photo, pf: state.photoFrom,
      });
    }
    function changed() { touched = edited = true; clearTimeout(saveTimer); saveTimer = setTimeout(keepDraft, 350); }
    async function restore(d, file) {
      ta.value = d.t; state.winners = Math.min(d.w || 1, maxWinners);
      if (channels.some((c) => c.id === d.ch)) state.channel = d.ch;
      if (plans) setPlan(!!d.pm);
      const terms = (d.r || []).filter((id) => channels.some((c) => c.id === id)).slice(0, limit ? limit - (d.jt ? 1 : 0) : undefined);
      state.required = new Set(terms.length ? terms : [state.channel]); state.ownTerms = !!d.own;
      Object.assign(state, { guard: d.g || "standard", go: { ...SETUP.defaults(), ...d.go }, tz: d.tz || state.tz, prizes: d.pz || [], gifts: me.gifts ? d.gf || [] : [], claim: d.cl || 0, afisha: !!d.af, card: d.cd !== false,
        mode: d.md || "random", task: d.tk || null, quiz: d.qz || [], tries: d.qt === undefined ? 3 : d.qt, live: !!d.lv, joint: !!d.jt });
      if (!golden()) { state.quiz = state.quiz.slice(0, 1); if (state.mode === "contest") { state.mode = "random"; state.task = null; } } // подписка могла закончиться
      state.publishAt = d.pa && golden() && d.pa > Date.now() + 6e4 ? new Date(d.pa) : null; state.repeat = state.publishAt && !noRepeat() ? d.rp || "" : "";
      if (d.q) setHours(d.q); // «+24 часа» — от сегодняшнего дня, а не от вчерашнего
      else { state.quick = null; state.endAt = d.e > startAt() + 6e5 ? new Date(d.e) : roundMin(new Date(startAt() + Math.max(d.len || 0, 36e5))); }
      if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
      state.photo = file || null; state.photoFrom = d.pf || null; state.photoUrl = file ? URL.createObjectURL(file) : null;
      if (d.ph && !file) toast(DRAFT.D.no_photo);
      if (d.pf) try { state.photoUrl = URL.createObjectURL(await api("GET", `/api/giveaways/${d.pf}/photo`)); } catch (e) { state.photoFrom = null; toast(DRAFT.D.no_photo); }
      mine = true;
    }
    async function openDraft(d, file) {
      page.inert = true; await restore(d, file); page.inert = false;
      if (!page.isConnected) return;
      const bar = $("#draftBar", page); bar.innerHTML = DRAFT.mineBar(d);
      $("#draftAnew", bar).addEventListener("click", async () => {
        if (!(await confirmBox(DRAFT.D.anew_ask))) return;
        finished = true; DRAFT.clear(); haptic("warning"); if (location.hash === "#/new") route(); else navigate("#/new", true);
      });
    }
    const flush = () => { if (document.hidden) keepDraft(); };
    document.addEventListener("visibilitychange", flush); window.addEventListener("pagehide", keepDraft);
    onLeave(() => {
      keepDraft(); if (mine && edited && !finished) toast(DRAFT.D.kept);
      document.removeEventListener("visibilitychange", flush); window.removeEventListener("pagehide", keepDraft);
    });
    onLeave(() => { clearTimeout(moodTimer); mainProgress(false); });
    const draft = online ? DRAFT.read() : null, draftPhoto = draft && draft.ph ? await DRAFT.photo.take() : null;
    if (!page.isConnected) return;
    if (draft && ["from", "t", "ch", "advice"].some((name) => params.get(name))) { // пришли за новым — старый черновик только предлагаем
      $("#draftBar", page).innerHTML = DRAFT.otherBar(draft); $("#draftOpen", page).addEventListener("click", async () => { haptic(); await openDraft(draft, draftPhoto); showStep(0); changed(); });
    } else if (draft) await openDraft(draft, draftPhoto);
    if (!page.isConnected) return;
    if (online && params.get("from")) { // пока прошлый розыгрыш открывается, форму не трогаем
      page.inert = true; await fillFrom(params.get("from")).catch(() => toast(L.repeat_fail)); page.inert = false;
      if (!page.isConnected) return;
    }
    showStep(0);
    // Совет по прошлым розыгрышам: лучший день, час и срок ставятся одним касанием.
    const advice = online ? await STUDIO.preset() : null;
    if (advice && advice.publish_at && page.isConnected) {
      const apply = () => { const hours = advice.days ? advice.days * 24 : (state.endAt - startAt()) / 36e5; if (state.joint) return; state.publishAt = new Date(advice.publish_at); setHours(hours); haptic("success"); toast(STUDIO.D.applied); $("#tip", page).innerHTML = ""; setStepButton(); render(); };
      $("#tip", page).innerHTML = STUDIO.presetHtml(advice, state.tz); $("#advice", page).addEventListener("click", apply);
      if (params.get("advice")) apply();
    }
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
      <div class="title">${p.username ? "@" + esc(p.username) : `<span class="mono">${p.user_id}</span>`}${p.guess !== null || p.work ? `<small>${esc(p.work || PLAY.P.w_guess(PLAY.num(p.guess)))}</small>` : ""}</div>
      ${p.flagged ? `<span class="pill off">${esc(L.g_flag)}</span>` : ""}
      ${p.is_winner ? `<button type="button" class="btn sm ghost" data-reroll="${p.user_id}" data-name="${esc(personName(p))}">${esc(L.reroll)}</button>` : `<span class="when">${esc(fmtShort(new Date(p.joined_at)))}</span>`}</div>`;

    async function loadPeople(reset) {
      if (reset) { offset = 0; people = []; }
      const res = await api("GET", `/api/giveaways/${id}/participants?offset=${offset}&limit=30&q=${encodeURIComponent(query)}`);
      people = people.concat(res.items); total = res.total; offset = people.length;
      const box = $("#people", page);
      if (!box) return;
      box.innerHTML = people.length ? people.map(personRow).join("") : `<div class="empty">${esc(query ? L.nobody_found : L.nobody)}</div>`;
      $("#morePeople", page).hidden = people.length >= total; bindReroll(box);
    }

    // График — когда есть что показать; пустому розыгрышу полезнее подсказка.
    const chartBox = () => g.participants ? `<div class="card chart">${chart(g.timeline, g.participants)}</div>`
      : `<div class="nothing small">${decor("paw")}<b>${esc(L.gw_nobody)}</b>${g.status === "active" ? `<p>${esc(L.gw_nobody_t)}</p>` : ""}</div>`;
    function draw() {
      const active = g.status === "active", end = new Date(g.end_at);
      dressPage(g.brand);
      if (g.status === "scheduled") return drawPlanned();
      if (g.status === "gathering") return TEAM.gathering(page, g, isNew, { edit: openEditor, reload: async (out) => { isNew = !!out; await load(); } });
      const mood = g.drawing ? "check" : active ? (isNew ? "win" : "hero") : g.status === "cancelled" || !g.winners.length ? "sad" : "win";
      const air = g.live && g.drawing, sayText = air ? PLAY.P.live_on : g.drawing ? L.drawing : active ? (isNew ? L.published : L.say_gw.active) : mood === "win" ? L.say_gw.win : L.say_gw.sad;
      const action = (idName, icon, text) => `<button type="button" id="${idName}">${icon}<span>${esc(text)}</span></button>`;
      const guard = g.protection !== "off", alarms = g.blocked + g.flagged, finished = g.status === "finished" && !g.drawing;
      const tabs = [["overview", L.t_overview, ""], ["people", L.sec_people, g.participants], ...(g.mode === "contest" ? [["works", PLAY.P.tab, ""]] : []), ["insight", L.t_insight, ""]];
      if (!tabs.some((x) => x[0] === tab)) tab = "overview";
      const kick = g.drawing ? L.drawing : active ? L.gw_until : g.status === "cancelled" ? L.cancelled_title : g.winners.length ? (g.winners.length > 1 ? L.drum_many : L.drum_one) : L.finished_title;
      const inside = active ? `<span class="hero-time">${timer(g.end_at, true)}</span><span class="hero-foot"><span>${esc(L.gw_at(fmtShort(end)))}</span></span><i class="hero-bar"><i style="width:${progress(g)}%"></i></i>`
        : finished && g.winners.length ? `<div class="winners">${g.winners.slice(0, 3).map((w) => `<div><span>${esc(personName(w))}${winnerNote(w)}</span><button type="button" data-reroll="${w.user_id}" data-name="${esc(personName(w))}" data-claimed="${w.claimed ? 1 : ""}" aria-label="${esc(L.reroll)}">${ICON.repeat}<small>${esc(L.reroll)}</small></button></div>`).join("")}
            ${g.winners.length > 3 ? `<button type="button" class="more-w" id="allWinners">${esc(L.gw_more_w(g.winners.length - 3))}${ICON.next}</button>` : ""}</div>`
          : air ? `<span class="hero-title">${esc(PLAY.P.live_on)}</span><span class="hero-foot"><a class="btn paper" href="#/live/${esc(g.code)}">${GAMES.icons.cast}${esc(PLAY.P.live_go)}</a></span>`
          : `<span class="hero-name plain">${esc(g.drawing ? "" : g.status === "cancelled" ? L.say_gw.sad : L.drum_none)}</span>`;
      const acts = (g.post_url ? action("openPost", ICON.open, L.a_post) : "")
        + (active ? action("edit", ICON.edit, L.edit) + action("more", ICON.dots, L.more) : (g.verify ? action("verify", ICON.shield, L.a_verify) : "") + action("repeat", ICON.repeat, L.repeat));
      page.innerHTML = `${sceneHtml(`<span class="dot ${active ? "live" : ""}"></span><span>${esc(g.channel.title)}</span>`)}
        <div class="ink hero ${g.premium ? "golden" : ""} ${finished && g.winners.length ? "won" : ""}">${decor("splat2")}<span class="hero-kick">${finished && g.winners.length ? decor("crown") : ""}${esc(kick)}</span>${inside}${decor("drips")}</div>
        <h1 class="gtitle">${esc(g.preview) || "—"}</h1>
        <div class="dock section">${acts}</div>
        <div class="tabs" role="tablist">${tabs.map(([k, n, c]) => `<button type="button" class="tab" role="tab" data-tab="${k}">${esc(n)}<span class="n" data-n="${k}">${c}</span>${k === "people" ? `<i class="alarm" id="alarm" ${alarms ? "" : "hidden"}></i>` : ""}</button>`).join("")}</div>
        <div data-pane="overview">
          <div class="facts"><div><b id="cnt">${g.participants}</b><span>${esc(L.stat_people)}</span></div><div><b>${g.winners_count}</b><span>${esc(L.stat_winners)}</span></div><div><b>${g.required.length}</b><span>${esc(L.stat_channels)}</span></div></div>
          ${finished && g.card ? AFISHA.pictureHtml(g.card) : ""}
          <div id="chartBox">${chartBox()}</div><div class="opts" id="gwRows"></div>${TEAM.statsHtml(g)}
          <p class="hint center">${esc(active ? L.gw_at(fmtShort(end)) : L.gw_was(fmtShort(end)))} · ${esc(L.gw_guard(L.guard[g.protection]))}</p>${CARE.line()}</div>
        <div data-pane="people">${guard ? `<div id="guardBox"></div>` : ""}<div class="card"><label class="search">${ICON.search}<input id="q" type="search" placeholder="${esc(L.search_ph)}" value="${esc(query)}"></label>
            <div id="people"><div class="empty">…</div></div><button class="more" id="morePeople" hidden>${esc(L.load_more)}</button></div>
          ${guard ? `<p class="hint">${esc(L.guard[g.protection])}: ${esc(L.guard_hint[g.protection])}</p>` : ""}</div>
        ${g.mode === "contest" ? `<div data-pane="works" id="works"><div class="skel"></div></div>` : ""}<div data-pane="insight" id="insight"><div class="skel"></div></div>`;
      const showTab = () => {
        page.querySelectorAll("[data-tab]").forEach((b) => { const sel = b.dataset.tab === tab; b.classList.toggle("on", sel); b.setAttribute("aria-selected", sel); });
        page.querySelectorAll("[data-pane]").forEach((el) => { el.hidden = el.dataset.pane !== tab; });
      };
      const fillTab = () => { if (tab === "insight") loadInsight(); if (tab === "works") PLAY.ownerWorks($("#works", page), id, active); };
      page.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; haptic("select"); showTab(); fillTab(); }));
      showTab();
      const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood(mood, $("#say", page), sayText); cat.tips($("#say", page));
      const on = (sel, fn) => { const el = $(sel, page); if (el) el.addEventListener("click", fn); };
      on("#openPost", () => openTg(g.post_url));
      on("#edit", openEditor);
      on("#verify", () => openPage(g.verify));
      on("#repeat", () => navigate(`#/new?from=${id}`));
      on("#more", () => openMenu(g.preview, [[g.live ? GAMES.icons.cast : ICON.flag, g.live ? L.air_now : L.finish_now, finishNow], [ICON.close, L.cancel_gw, cancelNow, true]]));
      on("#allWinners", () => { tab = "people"; showTab(); });
      if (finished && g.card) AFISHA.bindPicture(page, g.card, g.channel.title, () => api("POST", `/api/giveaways/${id}/card`));
      drawRows();
      const finishNow = async () => {
        if (!(await confirmBox(g.live ? L.air_ask : L.confirm_finish))) return;
        if (g.live) { // эфир: победителей увидим вместе со всеми
          try { await api("POST", `/api/giveaways/${id}/finish`); haptic("success"); navigate(`#/live/${g.code}`); } catch (e) { haptic("error"); failBox(e); await load(); }
          return;
        }
        cat.setMood("check", $("#say", page), L.say.check);
        const drum = openDrum(people.map(personName), g.premium);
        try {
          await api("POST", `/api/giveaways/${id}/finish`);
          isNew = false; tab = "overview"; await load(); await drum.reveal(g.winners.map(personName));
        } catch (e) { drum.close(); haptic("error"); failBox(e); await load(); }
      };
      const cancelNow = async () => {
        if (!(await confirmBox(L.confirm_cancel))) return;
        try { await api("POST", `/api/giveaways/${id}/cancel`); haptic("warning"); toast(L.cancelled_toast); await load(); }
        catch (e) { failBox(e); }
      };
      bindReroll(page);
      let debounce;
      $("#q", page).addEventListener("input", (e) => { clearTimeout(debounce); debounce = setTimeout(() => { query = e.target.value.trim(); loadPeople(true).catch(() => {}); }, 300); });
      on("#morePeople", () => loadPeople(false).catch((e) => failBox(e)));
      loadPeople(true).catch(() => {}); loadGuard(); fillTab();
    }
    // Под именем победителя: место, приз и что с ним сейчас.
    function winnerNote(w) {
      const medal = g.prizes && g.winners_count > 1 ? (SETUP.MEDALS[w.place - 1] || `${w.place}.`) + " " : "";
      const state = w.delivery === "yes" ? L.w_got : w.delivery === "no" ? L.w_lost : w.claimed ? L.w_claimed : w.claim_until ? L.w_wait(fmtShort(new Date(w.claim_until))) : "";
      return [medal + (w.prize || ""), PLAY.winnerNote(g, w), state].filter((v) => v.trim()).map((v) => `<small class="winner-note">${esc(v.trim())}</small>`).join("");
    }
    // Задание, эфир, промокоды и афиша: строки под графиком и у запланированного розыгрыша.
    function drawRows() {
      const box = $("#gwRows", page), { S, row, value } = SETUP;
      const listed = !g.can_list ? "closed" : g.listed || "none", codes = g.options.cs.filter(Boolean);
      const going = g.status === "active" || g.status === "scheduled";
      box.innerHTML = GAMES.infoRows(g) + (API.me.afisha && g.status === "active" ? row("afisha", ICON.poster, L.af_row, value(L.af_state[listed])) : "")
        + (g.premium && going ? row("codes", ICON.gift, S.codes, value(codes.length ? S.cs_n(codes.length, g.winners_count) : S.none)) : "");
      box.hidden = !box.innerHTML;
      const on = (key, fn) => { const el = $(`[data-opt="${key}"]`, box); if (el) el.addEventListener("click", () => { haptic(); fn(); }); };
      GAMES.bindInfo(box, g);
      on("codes", () => SETUP.codesSheet(codes, g.winners_count, null, async (list) => { g = await api("PATCH", `/api/giveaways/${id}`, { cs: list }); haptic("success"); toast(L.saved_short); drawRows(); }));
      on("afisha", async () => {
        if (listed === "closed" || listed === "rejected") { alertBox(listed === "closed" ? S.af_closed : L.af_state.rejected); return; }
        const add = listed === "none";
        if (!(await confirmBox(add ? L.af_ask : L.af_off))) return;
        try { await api("POST", `/api/giveaways/${id}/afisha`, { on: add }); g.listed = add ? "pending" : null; haptic("success"); toast(add ? L.af_sent : L.af_gone); drawRows(); } catch (e) { failBox(e); }
      });
    }
    // Ещё не вышел: сколько ждать, что внутри и что с этим можно сделать.
    function drawPlanned() {
      const at = new Date(g.publish_at), { S } = SETUP, action = (idName, icon, text) => `<button type="button" id="${idName}">${icon}<span>${esc(text)}</span></button>`;
      const facts = [[L.gw_ends_at, fmtShort(new Date(g.end_at))], [L.sec_winners, String(g.winners_count)], [L.sec_required, g.required.map((c) => c.title).join(", ")],
        ...(g.prizes ? [[S.prizes, g.prizes.join(", ")]] : []), ...(g.claim_hours ? [[S.claim, S.claims[g.claim_hours]]] : []), ...(g.options.kw ? [[S.word, g.options.kw]] : [])];
      page.innerHTML = `${sceneHtml(`<span class="dot"></span><span>${esc(g.channel.title)}</span>`)}
        <div class="ink hero golden">${decor("splat2")}<span class="hero-kick">${ICON.clock}${esc(L.gw_out)}</span><span class="hero-time">${timer(g.publish_at, true)}</span>
          <span class="hero-foot"><span>${esc(fmtShort(at))}</span>${g.repeat ? `<span class="again">${ICON.repeat}${esc(S.reps[g.repeat])}</span>` : ""}</span>${decor("drips")}</div>
        <h1 class="gtitle">${esc(g.preview) || "—"}</h1>
        <div class="dock section">${action("publishNow", ICON.send, L.pl_publish)}${action("edit", ICON.edit, L.edit)}${action("more", ICON.dots, L.more)}</div>
        <div class="opts section" id="gwRows"></div>
        <div class="recap still">${facts.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>
        <div class="section">${heading(L.pl_text)}<div class="card pad plan-text">${renderUserHtml(g.text)}</div></div>`;
      const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood(isNew ? "win" : "hero", say, isNew ? L.planned : L.say_gw.plan); cat.tips(say);
      const act = async (question, work) => { if (question && !(await confirmBox(question))) return; try { await work(); } catch (e) { haptic("error"); failBox(e); await load(); } };
      $("#publishNow", page).addEventListener("click", () => act(L.ask_publish, async () => { cat.setMood("check", say, L.say.sending); await api("POST", `/api/giveaways/${id}/publish`); haptic("success"); isNew = true; await load(); }));
      $("#edit", page).addEventListener("click", openEditor);
      $("#more", page).addEventListener("click", () => openMenu(g.preview, [
        ...(g.repeat ? [[ICON.skip, L.pl_skip, () => act("", async () => { await api("POST", `/api/giveaways/${id}/skip`); isNew = false; await load(); haptic("success"); toast(L.pl_skipped(fmtShort(new Date(g.publish_at)))); })]] : []),
        [ICON.trash, L.pl_remove, () => act(L.ask_remove, async () => { await api("POST", `/api/giveaways/${id}/cancel`); haptic("warning"); toast(L.pl_removed); API.me = await api("GET", "/api/me"); navigate("#/list", true); }), true]]));
      drawRows();
    }

    function bindReroll(root) {
      root.querySelectorAll("[data-reroll]:not([data-bound])").forEach((b) => { b.dataset.bound = 1; b.addEventListener("click", async () => {
        if (!(await confirmBox((b.dataset.claimed ? L.reroll_claimed : L.confirm_reroll)(b.dataset.name)))) return;
        b.disabled = true;
        try { await api("POST", `/api/giveaways/${id}/reroll`, { user_id: Number(b.dataset.reroll) }); haptic("success"); toast(L.rerolled_toast); await load(); }
        catch (e) { b.disabled = false; failBox(e); }
      }); });
    }

    async function loadInsight() {
      const box = $("#insight", page);
      if (g.premium) return GOLD.insight(box, g);
      GOLD.lockedInsight(box, async () => { await api("POST", `/api/giveaways/${id}/upgrade`); API.me = await api("GET", "/api/me"); await load(); });
    }

    // Барабан: пока сервер выбирает победителей, крутим имена; лента тормозит на том, кого он выбрал.
    function openDrum(names, golden) {
      const box = document.createElement("div"); box.className = `drum ${golden ? "golden" : ""}`; box.setAttribute("role", "dialog"); box.setAttribute("aria-live", "polite");
      const soundIcon = () => (sound.on ? ICON.sound : ICON.mute);
      box.innerHTML = `<button type="button" class="drum-sound" id="drumSound" aria-label="${esc(L.sounds)}" aria-pressed="${sound.on}">${soundIcon()}</button>
        <div class="drum-cat"></div><p id="drumSay">${esc(L.drum_wait)}</p><div class="drum-win"><div id="drumName"><b>${decor("paw")}</b></div></div>
        <ol id="drumList" hidden></ol><button type="button" class="btn block" id="drumOk" hidden>${esc(L.drum_ok)}</button>`;
      const cat = klyaksa(); $(".drum-cat", box).appendChild(cat); cat.setMood("check");
      document.body.appendChild(box); hideMain();
      const reel = spinReel($("#drumName", box), names);
      const close = () => { reel.stop(); box.remove(); };
      onLeave(close);
      $("#drumSound", box).addEventListener("click", (e) => { sound.set(!sound.on); haptic("select"); e.currentTarget.innerHTML = soundIcon(); e.currentTarget.setAttribute("aria-pressed", sound.on); });
      $("#drumOk", box).addEventListener("click", close);
      return {
        close,
        async reveal(winners) {
          if (!winners.length) {
            reel.stop(); haptic("warning"); cat.setMood("sad"); $("#drumSay", box).textContent = L.drum_none; $(".drum-win", box).hidden = true; $("#drumOk", box).hidden = false; return;
          }
          await reel.land(winners[0]);
          if (!box.isConnected) return;
          inkBurst(box); haptic("success"); sound.play("thud", 0.5); setTimeout(() => sound.play("meow", 0.55), 260);
          cat.setMood("win");
          $("#drumSay", box).innerHTML = `${decor("crown")}${esc(winners.length === 1 ? L.drum_one : L.drum_many)}`;
          if (winners.length > 1) {
            $(".drum-win", box).hidden = true;
            const list = $("#drumList", box); list.hidden = false;
            list.innerHTML = winners.map((w, n) => `<li style="animation-delay:${300 + Math.min(n, 10) * 120}ms">${esc(w)}</li>`).join("");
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
      try { data = await api("GET", `/api/giveaways/${id}/protection`); } catch (e) { box.innerHTML = `<div class="empty">${esc(explain(e))}</div>`; return; }
      const active = g.status === "active";
      const row = (p, reason, action) => `<div class="row person"><div class="avatar">${initial(personName(p))}</div>
        <div class="title">${esc(personName(p))}<small>${esc(L.g_reason[reason] || "")}${reason !== "owner" && p.match ? " " + esc(personName(p.match)) : ""}</small></div>${action}</div>`;
      const group = (title, rows) => rows.length ? `<div class="group-title">${esc(title)}<span class="mono">${rows.length}</span></div>${rows.join("")}` : "";
      box.innerHTML = (group(L.g_flagged, data.flagged.map((p) => row(p, "similar", active
          ? `<button class="btn sm danger" data-act="exclude" data-uid="${p.user_id}" data-name="${esc(personName(p))}">${esc(L.g_exclude)}</button>` : "")))
        + group(L.g_blocked, data.blocked.map((p) => row(p, p.reason, p.allowed ? `<span class="pill">${esc(L.g_allowed)}</span>` : active
          ? `<button class="btn sm ghost" data-act="allow" data-uid="${p.user_id}">${esc(L.g_allow)}</button>` : ""))))
        || "";
      box.className = box.innerHTML ? "card section" : ""; // подозрительных нет — и карточки нет
      box.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", async () => {
        const act = b.dataset.act;
        if (act === "exclude" && !(await confirmBox(L.g_confirm_exclude(b.dataset.name)))) return;
        b.disabled = true;
        try {
          await api("POST", `/api/giveaways/${id}/protection`, { action: act, user_id: Number(b.dataset.uid) });
          haptic("success"); toast(act === "allow" ? L.g_allow_toast : L.g_exclude_toast);
          if (act === "exclude") await load(); else await loadGuard();
        } catch (e) { b.disabled = false; failBox(e); }
      }));
    }

    function openEditor() {
      const planned = g.status === "scheduled", { S } = SETUP;
      const { el: sh, close } = openSheet(`<h2>${esc(L.edit_title)}</h2>
        <div class="card section"><textarea id="eText">${esc(g.text)}</textarea><div class="meter" id="eMeter"><i></i></div>
          <div class="counter"><span></span><span id="eCount"></span></div></div>
        ${planned ? `<label class="opt-field"><span>${esc(S.pl_at)}</span><input class="field" type="datetime-local" id="ePub"></label>` : ""}
        <label class="opt-field"><span>${esc(L.sec_end)}</span><input class="field" type="datetime-local" id="eEnd"></label><p class="hint" id="eUtc"></p>
        ${planned ? `<div class="opt-field"><span>${esc(S.repeat)}</span>${SETUP.chips("repeat", S.reps, g.repeat || "")}</div>${API.me.premium ? "" : `<p class="hint">${esc(S.r_sub)}</p>`}` : ""}
        <div class="errors" id="eErr" hidden></div>
        <button class="btn block" id="eSave">${esc(L.save)}</button>`, L.edit_title);
      const et = $("#eText", sh), ee = $("#eEnd", sh), ep = $("#ePub", sh);
      let end = new Date(g.end_at), out = planned ? new Date(g.publish_at) : null, repeat = g.repeat || "";
      const upd = () => {
        const len = visibleLength(et.value.trim()), lim = g.text_limit;
        ee.value = toLocalInput(end); ee.min = toLocalInput(new Date((out || Date.now()) - 0 + 60e3)); if (ep) { ep.value = toLocalInput(out); ep.min = toLocalInput(new Date(Date.now() + 60e3)); }
        $("#eCount", sh).textContent = `${len} / ${lim}`;
        $("#eMeter", sh).classList.toggle("over", len > lim);
        $("#eMeter", sh).firstElementChild.style.width = Math.min(100, len / lim * 100) + "%";
        et.style.height = "auto"; et.style.height = Math.max(136, et.scrollHeight) + "px";
        $("#eUtc", sh).textContent = `${L.tz_post}: ${SETUP.fmtPost(end, g.tz)}`;
      };
      et.addEventListener("input", upd);
      ee.addEventListener("change", () => { const d = new Date(ee.value); if (!isNaN(d)) { end = roundMin(d); upd(); } });
      if (planned) {
        ep.addEventListener("change", () => { const d = new Date(ep.value); if (!isNaN(d)) { end = roundMin(new Date(end - out + d.getTime())); out = roundMin(d); upd(); } }); // длительность та же
        SETUP.bindChips(sh, "repeat", (v) => { if (v && !API.me.premium) { haptic("warning"); return false; } repeat = v; });
      }
      upd();
      $("#eSave", sh).addEventListener("click", async () => {
        const body = {};
        if (et.value.trim() !== g.text) body.t = et.value.trim();
        if (end.getTime() !== new Date(g.end_at).getTime()) body.e = end.toISOString();
        if (planned && out.getTime() !== new Date(g.publish_at).getTime()) body.pa = out.toISOString();
        if (planned && repeat !== (g.repeat || "")) body.rp = repeat || null;
        if (!Object.keys(body).length) { close(); return; }
        $("#eSave", sh).disabled = true;
        try { await api("PATCH", `/api/giveaways/${id}`, body); haptic("success"); toast(g.status === "active" ? L.saved : L.saved_short); close(); await load(); }
        catch (e) { $("#eSave", sh).disabled = false; const box = $("#eErr", sh); box.textContent = explain(e); box.hidden = false; haptic("error"); }
      });
    }

    async function load() {
      try { g = await api("GET", `/api/giveaways/${id}`); draw(); }
      catch (e) { page.innerHTML = `<div class="errors">${esc(explain(e))}</div>`; }
    }
    await load();
    tick(page);
    // Живое обновление: счётчик участников и график, пока розыгрыш идёт.
    every(10000, async () => {
      if (!g || (!["active", "scheduled", "gathering"].includes(g.status) && !g.drawing) || $(".sheet") || $(".drum")) return;
      try {
        const fresh = await api("GET", `/api/giveaways/${id}`);
        if (fresh.status !== g.status || fresh.drawing !== g.drawing) { g = fresh; draw(); return; }
        if (fresh.status === "scheduled") { if (fresh.publish_at !== g.publish_at) { g = fresh; draw(); } return; }
        if (fresh.status === "gathering") { // к нам присоединились — порадуемся
          if (JSON.stringify(fresh.partners) !== JSON.stringify(g.partners)) { if (fresh.partners.length > g.partners.length) haptic("success"); isNew = false; g = fresh; draw(); } return;
        }
        const guardChanged = fresh.blocked !== g.blocked || fresh.flagged !== g.flagged;
        if (guardChanged) { loadGuard(); const n = $("#alarm", page); if (n) n.hidden = !(fresh.blocked + fresh.flagged); }
        if (fresh.participants === g.participants) g = fresh;
        else {
          g = fresh;
          const c = $("#cnt", page); c.textContent = g.participants; c.classList.remove("bump"); void c.offsetWidth; c.classList.add("bump");
          $("#chartBox", page).innerHTML = chartBox();
          $('[data-n="people"]', page).textContent = g.participants;
          if (!query && offset <= 30) loadPeople(true);
        }
      } catch (e) {}
    });
  }

  // ================================================================ КАНАЛЫ
  async function pageChannels() {
    const page = mount(`${inkSpot}${sceneHtml(esc(L.channels))}<div class="card" id="list"><div class="skel"></div></div>
      <button type="button" class="add" id="connect">${decor("blot")}<i>${ICON.plus}</i><span><b>${esc(L.hm_connect)}</b><small>${esc(L.connect_hint)}</small></span></button>
      <p class="hint center">${esc(L.ch_help)} <a href="#" id="viaChat">${esc(L.connect_chat)}</a></p>${CARE.line()}`);
    $("#viaChat", page).addEventListener("click", (e) => { e.preventDefault(); pickInChat().catch((err) => failBox(err)); });
    $("#connect", page).addEventListener("click", () => connect());
    const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("hero"); cat.tips(say);
    let count = -1, poll = null;
    async function load() {
      const chans = await api("GET", "/api/channels");
      if (count >= 0 && chans.length > count) { clearInterval(poll); haptic("success"); cat.setMood("win", say, L.ch_new); }
      else if (chans.length !== count) cat.setMood(chans.length ? "hero" : "wave", say, L.ch_say(chans.length));
      count = chans.length;
      const box = $("#list", page);
      box.classList.toggle("bare", !count);
      box.innerHTML = chans.map((c, i) => `<button type="button" class="row go" data-i="${i}"><span class="avatar fill">${initial(c.title)}</span>
          <span class="title">${esc(c.title)}<small>${c.username ? "@" + esc(c.username) : esc(L.ch_private)}</small></span>${ICON.dots}</button>`).join("");
      box.querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () => {
        const c = chans[Number(b.dataset.i)]; haptic();
        openMenu(c.title, [[ICON.ticket, L.ch_run, () => navigate(`#/new?ch=${c.id}`)], ...(c.username ? [[ICON.open, L.ch_open, () => openTg(`https://t.me/${c.username}`)]] : []),
          [ICON.trash, L.remove, async () => {
            if (!(await confirmBox(L.confirm_remove(c.title)))) return;
            try { await api("DELETE", `/api/channels/${c.id}`); toast(L.removed); haptic("warning"); await load(); }
            catch (e) { failBox(e); }
          }, true]]);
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
      } catch (e) { failBox(e); }
      finally { btn.disabled = false; }
    }
    const refresh = () => { if (!document.hidden) load().catch(() => {}); };
    document.addEventListener("visibilitychange", refresh);
    if (tg && tg.onEvent) tg.onEvent("activated", refresh);
    onLeave(() => { document.removeEventListener("visibilitychange", refresh); if (tg && tg.offEvent) tg.offEvent("activated", refresh); });
    await load().catch((e) => { $("#list", page).innerHTML = `<div class="errors">${esc(explain(e))}</div>`; });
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

  let joinUrl = "";
  async function pageJoin(code) {
    const page = mount(`${inkSpot}${sceneHtml()}<div id="body"><div class="skel"></div></div>
      <button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat);
    cat.setMood("check", say, L.j_loading);
    const url = joinUrl = `/api/join/${code}`, draft = { word: "", guess: "", work: "" }; // ответы, которые человек ещё не отправил
    let g = null, busy = false, blocked = null, unfolded = false, fresh = false, wordError = "";
    const ready = () => g.conditions.every((c) => c.ok), toClaim = () => g.prize && ((g.prize.claimable && !g.prize.claimed) || (g.prize.gift && g.prize.gift.state === "refused"));
    const left = () => PLAY.missing(g, draft);
    const readyText = () => ({ quiz: PLAY.P.need_quiz, word: L.j_word, guess: PLAY.P.need_guess, work: PLAY.P.need_work }[left()] || (g.word ? L.j_word_go : L.j_ready));
    const quizOver = () => load().catch(() => {});
    const join = () => { const key = left(); if (key) PLAY.lead(page, g, draft, key, quizOver); else start(); };

    function draw() {
      const end = new Date(g.end_at);
      let mood = "hero", text = L.j_need, main = [L.j_close, () => tg && tg.close && tg.close()];
      if (blocked) { mood = "sad"; text = blocked; }
      else if (g.quiz && g.quiz.out) { mood = "sad"; text = PLAY.P.out; }
      else if (g.status === "cancelled") { mood = "sad"; text = L.j_cancelled; }
      else if (g.drawing) { mood = "check"; text = g.live ? PLAY.P.live_on : L.drawing; if (g.live) main = [PLAY.P.live_go, () => navigate(`#/live/${g.live.code}`), g.golden]; }
      else if (g.status === "finished") {
        mood = g.won ? "win" : g.joined ? "wave" : "hero"; text = g.won ? (toClaim() ? L.j_won_claim : g.prize && g.prize.claimed ? L.j_won_mine : L.j_won) : g.joined ? L.j_lost : L.j_closed;
        if (toClaim()) main = [g.prize.claimed ? AFISHA.A.gift_again : AFISHA.A.take, takePrize, g.golden];
      }
      else if (g.removed) { mood = "sad"; text = L.j_removed; }
      else if (g.joined) { mood = "win"; text = L.j_joined; }
      else if (!g.open) { mood = "check"; text = L.j_closed; }
      else if (ready()) { mood = "wave"; text = readyText(); main = [L.j_btn, join]; }
      else main = [L.j_check, recheck];
      cat.setMood(mood, say, text);
      setMain(...main);
      const extras = g.joined && g.open && !blocked ? `<div class="pair"><button type="button" id="notify" ${g.notify ? "disabled" : ""}>${ICON[g.notify ? "check" : "bell"]}<span>${esc(g.notify ? L.j_notify_on : L.j_notify)}</span></button>
          ${g.friends ? "" : `<button type="button" id="invite">${ICON.open}<span>${esc(L.j_invite)}</span></button>`}</div>${g.friends ? GOLD.friendsHtml(g) : ""}` : "";
      const showConditions = g.open && !g.joined && !g.removed && !blocked && !(g.quiz && g.quiz.out), done = g.status === "finished" && !g.drawing;
      const tickets = [g.ticket, ...(g.friends ? g.friends.tickets : [])].filter(Boolean);
      $("#kick", page).innerHTML = `${g.brand && g.brand.logo ? `<img class="logo" src="${esc(local(g.brand.logo))}" alt="">` : g.golden && !(g.brand && g.brand.ink) ? `<i class="tag gilt">${esc(GOLD.G.golden)}</i>` : ""}<span>${esc(g.channel)}</span>`;
      const winners = done ? `<div class="section">${heading(L.sec_winners_list)}<div class="card">${g.winners.length
        ? g.winners.map((w) => `<div class="row"><div class="avatar fill">${w.place}</div><div class="title">${w.username ? "@" + esc(w.username) : esc(PLAY.P.noname)}${w.prize ? `<small>${esc(w.prize)}</small>` : ""}${PLAY.winnerNote(g, w) ? `<small class="play-note">${esc(PLAY.winnerNote(g, w))}</small>` : ""}</div>${w.me ? `<span class="winner-tag">${esc(L.j_you)}</span>` : w.claimed ? `<span class="meta claimed">${ICON.check}</span>` : ""}</div>`).join("")
        : `<div class="empty">${esc(L.j_nowinners)}</div>`}</div></div>` : "";
      const prize = g.prize && !blocked ? AFISHA.prizeHtml(g) : "", tasks = showConditions ? PLAY.rowsHtml(g, draft) : null; // приз победителя — первым на экране
      const count = tasks ? [g.conditions.filter((c) => c.ok).length + (g.quiz && !g.quiz.free && PLAY.quizDone(g) ? 1 : 0), g.conditions.length + PLAY.extras(g)] : [0, 0];
      $("#body", page).innerHTML = `${prize}
        <div class="ticket section ${g.golden ? "golden" : ""} ${g.joined && g.open ? "in" : ""} ${fresh ? "fresh" : ""}"><div class="ticket-body ${unfolded ? "" : "fold"}" id="tbody">${renderUserHtml(g.text)}</div>
          <button type="button" class="ticket-more" id="unfold" hidden>${esc(L.show_all)}</button>
          ${g.prizes && !done ? `<div class="ticket-prizes">${SETUP.prizeLines(g.prizes, g.winners_count).split("\n").map((v) => `<span>${v}</span>`).join("")}</div>` : ""}
          <div class="ticket-stub"><div class="facts"><div><b>${g.participants}</b><span>${esc(L.people(g.participants))}</span></div><div><b>${g.winners_count}</b><span>${esc(plural(g.winners_count, L.prize_1, L.prize_2, L.prize_5))}</span></div>
            <div><b>${g.open ? timer(g.end_at) : "—"}</b><span>${esc(g.open ? L.ends_in : L.ended)}</span></div></div>
            ${g.ticket ? `<div class="ticket-id"><small>${esc(tickets.length > 1 ? L.j_tickets : L.j_ticket)}</small><b class="mono">${tickets.map(esc).join("<br>")}</b></div>` : ""}</div>
          ${g.joined && g.open ? `<span class="stamp" aria-hidden="true">${DECOR.paw || ""}</span>` : ""}</div>
        ${blocked ? "" : PLAY.instantHtml(g)}${PLAY.liveHtml(g)}${PLAY.mineHtml(g)}${PLAY.outcomeHtml(g)}${blocked ? "" : PLAY.voteHtml(g, code)}${extras}${winners}
        ${showConditions ? `<div class="section">${heading(L.j_conditions, `<span class="aside">${esc(L.limit_of(...count))}</span>`)}
          <div class="card">${g.conditions.map((c) => `<div class="row ${c.ok ? "on" : ""}"><div class="avatar">${initial(c.title)}</div><div class="title">${esc(c.title)}</div>
            ${c.ok === null ? `<span class="meta">${esc(L.j_unknown)}</span>` : ""}${!c.ok && c.url ? `<button type="button" class="btn sm" data-sub="${esc(c.url)}">${esc(L.j_subscribe)}</button>` : `<div class="mark"></div>`}</div>`).join("")}
            ${tasks.quiz}${g.word ? `<div class="word-row"><label>${ICON.key}<span>${esc(AFISHA.A.word)}<small>${esc(AFISHA.A.word_hint(g.word.hint))}</small></span></label><input class="field" id="word" maxlength="40" placeholder="${esc(AFISHA.A.word_ph)}" autocomplete="off" autocapitalize="off" enterkeyhint="done" value="${esc(draft.word)}"><p class="word-bad" id="wordBad" ${wordError ? "" : "hidden"}>${esc(wordError)}</p></div>` : ""}${tasks.play}</div></div>` : ""}
        ${g.open && !blocked ? `<p class="trust">${AFISHA.trustMark(g.trust)}<span>${esc(AFISHA.trustText(g.trust))}</span></p>` : ""}
        ${g.verify ? `<button type="button" class="proof" id="verify">${ICON.shield}<span><b>${esc(L.j_verify)}</b><small>${esc(L.gw_fair_t)}</small></span>${ICON.next}</button>` : g.open ? `<p class="hint">${esc(g.mode === "random" ? L.j_fair : g.mode === "number" ? L.j_fair_number : L.j_fair_contest)}</p>` : ""}
        ${showConditions && g.protected ? `<p class="hint">${esc(L.j_guard)} <a href="privacy.html" target="_blank" rel="noopener">${esc(L.j_privacy)}</a></p>` : ""}
        ${g.afisha && (g.joined || !g.open) ? `<a class="invite" href="#/afisha">${ICON.poster}<span><b>${esc(AFISHA.A.more)}</b><small>${esc(g.open ? AFISHA.A.more_t : AFISHA.A.more_done)}</small></span>${ICON.next}</a>` : ""}
        ${g.afisha && !g.own ? `<button type="button" class="quiet" id="report">${esc(AFISHA.A.report)}</button>` : ""}`;
      if (g.verify) $("#verify", page).addEventListener("click", () => openPage(g.verify + (g.ticket ? `&t=${tickets.join(",")}` : "")));
      if (g.prize && !blocked) AFISHA.bindPrize(page, g, url, load);
      const wordBox = $("#word", page), report = $("#report", page);
      const speak = () => { if (ready()) cat.setMood("wave", say, readyText()); };
      if (tasks) PLAY.bindRows(page, g, draft, { changed: speak, quizOver });
      PLAY.bindScratch(page, g, url);
      const edit = $("#mineEdit", page); if (edit) edit.addEventListener("click", () => { haptic(); PLAY.mineSheet(g, url, load); });
      if (wordBox) {
        wordBox.addEventListener("input", () => { draft.word = wordBox.value; wordError = ""; $("#wordBad", page).hidden = true; speak(); });
        wordBox.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); wordBox.blur(); } });
      }
      if (report) report.addEventListener("click", () => { haptic(); AFISHA.reportSheet(url); });
      if (extras) {
        $("#notify", page).addEventListener("click", askNotify);
        $("#invite", page).addEventListener("click", () => { haptic(); openTg(`https://t.me/share/url?url=${encodeURIComponent(g.link)}&text=${encodeURIComponent(L.j_invite_text)}`); });
      }
      const tb = $("#tbody", page), un = $("#unfold", page);
      un.hidden = unfolded || tb.scrollHeight <= tb.clientHeight + 4;
      un.addEventListener("click", () => { unfolded = true; tb.classList.remove("fold"); un.hidden = true; });
      page.querySelectorAll("[data-sub]").forEach((b) => b.addEventListener("click", () => { haptic(); openTg(b.dataset.sub); }));
    }

    async function load() { g = await api("GET", url); dressPage(g.brand); draw(); }
    // «Забираю!»: приз закреплён, промокод открыт.
    async function takePrize() {
      if (busy) return;
      busy = true; mainProgress(true);
      try {
        if (g.prize.gift) await giftAccess();
        g.prize = (await api("POST", `${url}/claim`)).prize; g.winners.forEach((w) => { if (w.me) w.claimed = true; });
        if (g.prize.gift && g.prize.gift.state === "refused") { haptic("warning"); alertBox(AFISHA.A.gift_refused); }
        else { haptic("success"); sound.play("thud", 0.6); setTimeout(() => sound.play("meow", 0.5), 280); party(L.j_won_mine, g.golden); }
      } catch (e) { haptic("error"); failBox(e); await load().catch(() => {}); }
      busy = false; mainProgress(false); draw();
    }
    // Подарок может прийти сообщением от бота, поэтому заранее просим разрешение ему писать. Отказ не помеха.
    async function giftAccess() { // не дождались ответа — приз всё равно вручаем
      if (tgUser && !tgUser.allows_write_to_pm) await Promise.race([writeAccess().catch(() => {}), new Promise((done) => setTimeout(done, 15000))]);
    }
    async function askNotify() {
      const btn = $("#notify", page); btn.disabled = true;
      try {
        if (!(await writeAccess())) { toast(L.j_no_access); btn.disabled = false; return; }
        await api("POST", `${url}/notify`);
        g.notify = true; haptic("success"); draw();
      } catch (e) { haptic("error"); failBox(e); btn.disabled = false; }
    }
    async function recheck() {
      if (busy) return;
      busy = true; mainProgress(true); cat.setMood("check", say, L.say.check);
      try { await load(); if (g.open && !g.joined && !ready()) { haptic("warning"); toast(L.j_still); } else haptic("success"); }
      catch (e) { draw(); failBox(e); }
      finally { busy = false; mainProgress(false); }
    }
    function badWord(message) {
      wordError = message; draw(); cat.setMood("sad", say, L.j_word_bad);
      const box = $("#word", page); if (box) { box.focus(); box.select(); }
    }
    // Сервер отказал: слово и ответ — поправить на месте, вопросы — вернуться к ним.
    async function refuse(e) {
      if (e.code === "blocked") { blocked = e.message; draw(); return; }
      if (e.code === "word") { badWord(e.message); return; }
      if (e.code === "play") { PLAY.complain(page, e.message); const box = $("#guess", page) || $("#work", page); if (box) box.focus(); return; }
      failBox(e); if (e.code === "quiz" || e.code === "closed") await load().catch(() => {});
    }
    async function start(note) {
      if (busy) return;
      if (!g.protected) return submit({});
      busy = true; mainProgress(true);
      try { openChallenge(await api("POST", `${url}/challenge`, PLAY.answer(g, draft)), note); }
      catch (e) { haptic("error"); await refuse(e); }
      finally { busy = false; mainProgress(false); }
    }

    function openChallenge(ch, note) {
      const old = $(".toast"); if (old) old.classList.remove("show");
      const { el: sh, close } = openSheet(`<p class="hint" style="margin:0 0 4px">${note ? `<b>${esc(note)}</b>` : esc(L.ch_title)}</p><h2>${esc(L.ch_mood[ch.mood])}</h2>
        <div class="catgrid">${ch.options.map((svg, i) => `<button type="button" data-i="${i}" aria-label="${i + 1}">${svg}</button>`).join("")}</div>
        <p class="hint center">${esc(L.ch_hint)}</p>`, L.ch_title);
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
        await api("POST", url, Object.assign(body, PLAY.answer(g, draft)));
        fresh = true; await load(); fresh = false;
        setTimeout(() => { haptic("heavy"); sound.play("thud", 0.7); }, calm ? 0 : 260);
      } catch (e) {
        haptic("error");
        if (e.code === "challenge") retry = e.message;
        await load().catch(() => draw());
        if (!retry) await refuse(e);
      } finally { busy = false; mainProgress(false); }
      if (retry) start(retry);
    }

    // Вернулись из канала — сразу перепроверяем подписку (но не посреди набора ответа).
    const refresh = () => { if (!document.hidden && g && g.open && !g.joined && !busy && !blocked && !$(".sheet") && !["word", "guess", "work"].includes((document.activeElement || {}).id)) load().catch(() => {}); };
    document.addEventListener("visibilitychange", refresh);
    if (tg && tg.onEvent) tg.onEvent("activated", refresh);
    onLeave(() => { document.removeEventListener("visibilitychange", refresh); if (tg && tg.offEvent) tg.offEvent("activated", refresh); });
    try { await load(); }
    catch (e) { cat.setMood("sad", say, explain(e)); $("#body", page).innerHTML = ""; return; }
    if (g.won) { // праздник — один раз, при первом открытии итогов
      const key = `kl_won_${code}`; let seen = true;
      try { seen = !!localStorage.getItem(key); localStorage.setItem(key, "1"); } catch (e) {}
      if (!seen) {
        haptic("success"); sound.play("meow", 0.55);
        party(`${L.ls_won}!`, g.golden);
      }
    }
    tick(page);
  }

  // ================================================================ НЕТ СВЯЗИ
  function pageOffline() {
    const page = mount(`${sceneHtml(esc(L.offline_title))}
      <button class="btn block" id="retry">${esc(L.retry)}</button>`);
    const cat = klyaksa(); $("#cat", page).appendChild(cat); cat.setMood("sad", $("#say", page), L.offline_text);
    $("#retry", page).addEventListener("click", boot);
  }

  // ---------------------------------------------------------------- модули экранов. Набор помощников у всех один
  const kit = {
    LANG, L, API, api, $, esc, ICON, svgIcon, decor, inkSpot, paws, tg, tgUser, inTelegram, BG, calm, haptic, sound, spinReel, inkBurst, party, paintInk, inkVars, local, dress, dressPage,
    look: () => pageLook, inkText: () => (inkOf(pageLook) ? "#FFFFFF" : "#211603"), toast, confirmBox, alertBox, failBox, explain, writeAccess, openSheet, openMenu, openTg, openPage, copyText,
    copy: (el) => copyText(el.textContent, AFISHA.A.copied, el), mount, sceneHtml, klyaksa, onLeave, every, timer, tick, setMain, hideMain, mainProgress, navigate, buy, setDigest, heading, fmtShort,
    plural, initial, renderUserHtml, roundMin, preparePhoto, fingerprint, joinUrl: () => joinUrl,
  };
  const CARE = kit.CARE = window.KlyaksaCare(kit); // «Что-то не так?»
  const SETUP = kit.SETUP = window.KlyaksaSetup(kit); // настройки розыгрыша
  const DRAFT = kit.DRAFT = window.KlyaksaDraft(kit); // черновик и быстрое создание
  const GAMES = kit.GAMES = window.KlyaksaGames(kit); // игры, мгновенные призы и подарки при создании
  const GOLD = kit.GOLD = window.KlyaksaGold(kit); // «Золотые чернила»
  const AFISHA = kit.AFISHA = window.KlyaksaAfisha(kit); // афиша и приз победителя
  const PLAY = kit.PLAY = window.KlyaksaPlay(kit); // игры участника
  const TEAM = kit.TEAM = window.KlyaksaTeam(kit); // совместные розыгрыши
  const STUDIO = kit.STUDIO = window.KlyaksaStudio(kit); // свой цвет, советник, приглашения
  const ADMIN = kit.ADMIN = window.KlyaksaAdmin(kit); // панель владельца

  // Прямой эфир: та же сцена, что и в live.html, только внутри приложения.
  function pageLive(code) {
    const bars = (color) => { try { tg.setHeaderColor(color); tg.setBackgroundColor(color); if (tg.setBottomBarColor) tg.setBottomBarColor(color); } catch (e) {} };
    const full = tg && inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0") ? () => { try { tg.isFullscreen ? tg.exitFullscreen() : tg.requestFullscreen(); } catch (e) {} } : null;
    const show = window.KlyaksaLive({ ...kit, fx: kit }).open(app, code, { joinHref: `#/j/${code}`, openPage, full });
    bars("#0F0E0C");
    onLeave(() => { show.stop(); bars(BG); try { if (tg.isFullscreen) tg.exitFullscreen(); } catch (e) {} });
  }

  // ---------------------------------------------------------------- туториал (tour.js)
  function startTour() {
    if (!window.KlyaksaTour) return;
    const main = [tg && tg.MainButton && tg.MainButton.isVisible, mainHandler, tg && tg.MainButton && tg.MainButton.text];
    hideMain(); setNav(null);
    const tour = window.KlyaksaTour.open({
      lang: LANG, prices: API.me.prices, limit: API.me.limit, calm, sound, haptic, decor, DECOR, ICON, klyaksa, spinReel, inkBurst,
      navItems: TABS.map(([key, , icon]) => [key, icon, L.nav[key]]),
      onStep(first) { if (tg && tg.BackButton) first ? tg.BackButton.hide() : tg.BackButton.show(); },
      onClose(next) {
        backHandler = null;
        if (API.me.tour) { API.me.tour = false; api("POST", "/api/me/tour").catch(() => {}); }
        if (next && location.hash !== next) navigate(next); else route();
        if (main[0] && !next) setMain(main[2], main[1]);
      },
    });
    backHandler = () => { tour.back(); return true; };
    onLeave(() => tour.remove());
  }

  // ---------------------------------------------------------------- запуск
  // С какого экрана начать: ссылка t.me/бот?startapp=… или параметр ?p=… у кнопки в чате.
  const startParam = () => (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || new URLSearchParams(location.search).get("p") || "";
  function entryRoute() {
    const start = startParam();
    if (start === "new") return "#/new";
    if (start === "premium" || start === "gold") return "#/gold";
    if (["afisha", "admin", "brand", "advice", "invite"].includes(start)) return `#/${start}`;
    if (/^g\d+$/.test(start)) return `#/g/${start.slice(1)}`;
    const gift = start.match(/^gift_([a-z0-9]+)$/); // подарочная ссылка на золотой пост
    if (gift) return `#/gift/${gift[1]}`;
    const deep = start.match(/^([jlc])_([\w-]+)$/); // участие, прямой эфир, приглашение партнёру
    return deep ? `#/${{ j: "j", l: "live", c: "c" }[deep[1]]}/${deep[2]}` : "#/";
  }
  async function boot() {
    app.innerHTML = `<div class="skel" style="height:200px;margin-top:20px"></div>`;
    // Telegram кладёт после # свои данные запуска (tgWebAppData=…). SDK их уже прочитал, а роутеру они мешают.
    if (!location.hash.startsWith("#/") || location.hash.includes("tgWebApp")) {
      history.replaceState(null, "", location.pathname + location.search + entryRoute());
    }
    if (inTelegram) {
      const guest = /^#\/(j|w|live)\//.test(location.hash) ? "?guest=1" : "";
      try { API.me = await api("GET", "/api/me" + guest); API.ok = true; } catch (e) { API.ok = false; }
      if (API.ok && !legacy && API.me.my_lang && API.me.my_lang !== LANG && useLang(API.me.my_lang)) return; // язык выбрали на другом устройстве
      if (API.ok && !guest && LANG === "en" && !API.me.tz_set) { // московское время — привычка русскоязычных каналов, остальным ставим время телефона
        const tz = SETUP.nearZone();
        if (tz && tz !== API.me.tz) { API.me.tz = tz; api("POST", "/api/me", { tz }).catch(() => {}); }
      }
      const host = (startParam().match(/^o_([\w-]+)$/) || [])[1]; // пришёл по ссылке другого организатора
      if (API.ok && host) api("POST", `/api/invites/${host}`).then((res) => { if (res.ok) toast(L.inv_hello); }).catch(() => {});
    }
    route();
    if (API.ok && startParam() === "oops") CARE.open(); // «Написать ещё» под ответом владельца
  }
  boot();
})();
