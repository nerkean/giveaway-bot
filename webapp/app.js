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
      hello_active: (k) => k ? `У тебя ${k} ${plural(k, "активный розыгрыш", "активных розыгрыша", "активных розыгрышей")}.` : "Активных розыгрышей пока нет — давай запустим?",
      stat_active: "Активных", stat_people: "Участников", stat_done: "Завершено", stat_winners: "Победителей", stat_channels: "Каналов",
      tab_active: "Активные", tab_done: "Завершённые",
      empty_active: "Здесь появятся идущие розыгрыши.", empty_done: "Завершённых пока нет.",
      new_giveaway: "Новый розыгрыш", create_btn: "＋ Новый розыгрыш",
      no_channels_title: "Сначала подключи канал", no_channels_text: "Добавь меня админом в канал — это одно касание.",
      left: "осталось", ends_in: "До итогов", ended: "Итоги подведены", cancelled: "Отменён",
      st_active: "идёт", st_finished: "завершён", st_cancelled: "отменён",
      people: "участников", winners_n: "победителей",
      d: "д",
      // создание
      sub: "Заполни форму — я покажу, как будет выглядеть пост.",
      sec_channel: "Канал публикации", sec_text: "Текст поста", sec_required: "Обязательная подписка",
      sec_winners: "Победители", sec_end: "Подведение итогов", sec_preview: "Так будет выглядеть пост",
      tb_b: "Ж", tb_i: "К", tb_u: "Ч", tb_s: "З", tb_spoiler: "Спойлер", tb_link: "Ссылка",
      text_ph: "Например: Разыгрываем 3 подписки Premium! 🎉\n\nВыдели слово и нажми Ж, чтобы сделать его жирным.",
      photo_add: "Добавить фото", photo_hint: "JPG, PNG или WebP до 10 МБ", photo_remove: "Убрать",
      photo_legacy: "Фото можно прислать боту после этого шага",
      count: "Количество", tz_hint: "Время в твоём часовом поясе, бот хранит его в UTC.",
      join_btn: "Участвовать (0)", publish: "Опубликовать", continue: "Продолжить",
      limit_of: (n, l) => `${n} из ${l}`, premium: "Premium · без лимита",
      limit_alert: (l) => `В бесплатном режиме можно выбрать не более ${l} каналов.`,
      link_label: "ссылка", quick: ["+1 час", "+24 часа", "+3 дня", "+7 дней"],
      err_channel: "Сначала подключи канал.", err_text: "Введи текст поста.", err_long: (l) => `Текст длиннее ${l} символов.`,
      err_required: "Выбери хотя бы один канал для подписки.", err_past: "Время окончания должно быть в будущем.",
      err_far: "Розыгрыш не может длиться больше года.", err_bytes: "Текст слишком длинный — сократи его.",
      err_photo_type: "Нужна картинка JPG, PNG или WebP.", err_photo_size: "Картинка больше 10 МБ.",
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
      say_gw: { active: "Слежу за участниками 👀", win: "Победители выбраны!", sad: "Этот розыгрыш не состоялся." },
      // каналы
      ch_sub: "Каналы, где можно проводить розыгрыши и требовать подписку.",
      connect: "⚡ Подключить канал в одно касание",
      connect_hint: "Telegram предложит выбрать канал и выдать мне права. Я подключу его сам и напишу тебе в чат.",
      connect_alt: "Или перешли боту любое сообщение из канала.",
      remove: "Отключить", confirm_remove: (t) => `Отключить канал «${t}»?`, removed: "Канал отключён",
      no_channels: "Подключённых каналов пока нет.",
      offline_title: "Нет связи с ботом", offline_text: "Открой приложение кнопкой в чате с ботом.", retry: "Повторить",
    },
    en: {
      brand: "Klyaksa", channels: "Channels", back: "Back",
      hello: (n) => `Hi${n ? ", " + n : ""}!`,
      hello_active: (k) => k ? `You have ${k} active giveaway${k === 1 ? "" : "s"}.` : "No active giveaways yet — shall we start one?",
      stat_active: "Active", stat_people: "Participants", stat_done: "Finished", stat_winners: "Winners", stat_channels: "Channels",
      tab_active: "Active", tab_done: "Finished",
      empty_active: "Running giveaways will show up here.", empty_done: "Nothing finished yet.",
      new_giveaway: "New giveaway", create_btn: "＋ New giveaway",
      no_channels_title: "Connect a channel first", no_channels_text: "Add me as a channel admin — it takes one tap.",
      left: "left", ends_in: "Ends in", ended: "Winners picked", cancelled: "Cancelled",
      st_active: "live", st_finished: "finished", st_cancelled: "cancelled",
      people: "participants", winners_n: "winners",
      d: "d",
      sub: "Fill in the form — I'll show how the post will look.",
      sec_channel: "Publish in", sec_text: "Post text", sec_required: "Required subscriptions",
      sec_winners: "Winners", sec_end: "End time", sec_preview: "Post preview",
      tb_b: "B", tb_i: "I", tb_u: "U", tb_s: "S", tb_spoiler: "Spoiler", tb_link: "Link",
      text_ph: "For example: We're giving away 3 Premium subscriptions! 🎉\n\nSelect a word and tap B to make it bold.",
      photo_add: "Add a photo", photo_hint: "JPG, PNG or WebP up to 10 MB", photo_remove: "Remove",
      photo_legacy: "You can send a photo to the bot after this step",
      count: "Number of winners", tz_hint: "Time is in your time zone; the bot stores it in UTC.",
      join_btn: "Join (0)", publish: "Publish", continue: "Continue",
      limit_of: (n, l) => `${n} of ${l}`, premium: "Premium · no limit",
      limit_alert: (l) => `The free plan allows up to ${l} channels.`,
      link_label: "link", quick: ["+1 hour", "+24 hours", "+3 days", "+7 days"],
      err_channel: "Connect a channel first.", err_text: "Enter the post text.", err_long: (l) => `The text is longer than ${l} characters.`,
      err_required: "Select at least one channel to subscribe to.", err_past: "The end time must be in the future.",
      err_far: "A giveaway can't last longer than a year.", err_bytes: "The text is too long — please shorten it.",
      err_photo_type: "Please use a JPG, PNG or WebP image.", err_photo_size: "The image is larger than 10 MB.",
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
      say_gw: { active: "Watching the participants 👀", win: "Winners are picked!", sad: "This giveaway didn't happen." },
      ch_sub: "Channels where you can run giveaways and require subscriptions.",
      connect: "⚡ Connect a channel in one tap",
      connect_hint: "Telegram will ask you to pick a channel and grant me rights. I'll connect it and message you.",
      connect_alt: "Or forward any message from the channel to the bot.",
      remove: "Disconnect", confirm_remove: (t) => `Disconnect “${t}”?`, removed: "Channel disconnected",
      no_channels: "No connected channels yet.",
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
  const ICON = {
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    chan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
  };

  // ---------------------------------------------------------------- API
  const API = { ok: false, me: null };
  async function api(method, path, body) {
    const headers = { "X-Telegram-Init-Data": (tg && tg.initData) || "", "ngrok-skip-browser-warning": "1" };
    const opts = { method, headers };
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    const res = await fetch(path, opts);
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) { const err = new Error((data && data.error) || `HTTP ${res.status}`); err.status = res.status; throw err; }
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
  function goBack() { if (history.length > 1 && sessionStorage.getItem("kl_nav")) history.back(); else navigate("#/"); }
  function navigate(hash, replace) {
    sessionStorage.setItem("kl_nav", "1");
    if (replace) location.replace(hash); else location.hash = hash;
  }

  // ---------------------------------------------------------------- Клякса
  function klyaksa(small) {
    const disc = document.createElement("div");
    disc.className = "disc" + (small ? " sm" : "");
    disc.setAttribute("role", "img"); disc.setAttribute("aria-label", L.brand);
    disc.innerHTML = Object.entries(window.KLYAKSA || {}).map(([m, svg]) => `<div class="pose" data-mood="${m}">${svg}</div>`).join("");
    let current = null;
    disc.setMood = (mood, sayEl, text) => {
      if (mood !== current) {
        current = mood;
        disc.querySelectorAll(".pose").forEach((p) => p.classList.toggle("on", p.dataset.mood === mood));
      }
      if (sayEl && text !== undefined && sayEl.dataset.text !== text) {
        sayEl.dataset.text = text;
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
    hideMain();
    const h = location.hash.replace(/^#\/?/, "");
    const [path, query] = h.split("?");
    const params = new URLSearchParams(query || "");
    app.innerHTML = "";
    const isHome = !API.ok || path === "";
    if (tg && tg.BackButton) { isHome && path !== "new" ? tg.BackButton.hide() : tg.BackButton.show(); }
    if (!API.ok) return legacy ? pageCreate() : pageOffline();
    if (path === "new") return pageCreate();
    if (path === "channels") return pageChannels();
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
    const page = mount(`
      <div class="topbar"><div class="brand"><span class="dot"></span>${esc(L.brand)}</div>
        <a class="icon-btn" href="#/channels">${ICON.chan}<span>${esc(L.channels)}</span></a></div>
      <div class="hello"><div id="cat"></div><div class="say" id="say"></div></div>
      <div id="setup"></div>
      <div class="stats" id="stats">${'<div class="stat"><b>·</b><span>&nbsp;</span></div>'.repeat(3)}</div>
      <div class="tabs" role="tablist">
        <button class="tab on" data-tab="active" role="tab">${esc(L.tab_active)}<span class="mono" id="nA"></span></button>
        <button class="tab" data-tab="done" role="tab">${esc(L.tab_done)}<span class="mono" id="nD"></span></button>
      </div>
      <div class="glist" id="list"><div class="skel"></div><div class="skel"></div></div>`);
    const cat = klyaksa(true); $("#cat", page).appendChild(cat);
    const firstName = (API.me.user && API.me.user.first_name) || "";
    cat.setMood("wave", $("#say", page), L.hello(firstName));
    setMain(L.create_btn, () => navigate("#/new"));
    let tab = "active", items = [];
    page.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
      tab = b.dataset.tab; haptic("select");
      page.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === b)); draw();
    }));

    function card(g) {
      const end = new Date(g.end_at), created = new Date(g.created_at);
      const pill = g.status === "active" ? `<span class="pill live">${esc(L.st_active)}</span>`
        : `<span class="pill ${g.status === "cancelled" ? "off" : ""}">${esc(g.status === "cancelled" ? L.st_cancelled : L.st_finished)}</span>`;
      const progress = g.status === "active" ? Math.min(100, Math.max(0, (Date.now() - created) / (end - created) * 100)) : 100;
      return `<a class="gcard" href="#/g/${g.id}">
        <div class="top"><span class="chan">${esc(g.channel.title)}</span>${pill}</div>
        <div class="text">${esc(g.preview) || "—"}</div>
        <div class="meta"><span><b>${g.participants}</b> ${esc(L.people)}</span>
          ${g.status === "active" ? `<span><b data-end="${esc(g.end_at)}">${fmtLeft(end - Date.now())}</b> ${esc(L.left)}</span>` : `<span>${esc(fmtShort(end))}</span>`}</div>
        ${g.status === "active" ? `<div class="timebar"><i data-from="${esc(g.created_at)}" data-to="${esc(g.end_at)}" style="width:${progress}%"></i></div>` : ""}
      </a>`;
    }
    function draw() {
      const act = items.filter((g) => g.status === "active"), done = items.filter((g) => g.status !== "active");
      $("#nA", page).textContent = act.length ? " " + act.length : "";
      $("#nD", page).textContent = done.length ? " " + done.length : "";
      const list = tab === "active" ? act : done;
      $("#list", page).innerHTML = list.length ? list.map(card).join("")
        : `<div class="card empty">${esc(tab === "active" ? L.empty_active : L.empty_done)}</div>`;
    }
    async function load() {
      try {
        const [gs, chans] = await Promise.all([api("GET", "/api/giveaways"), api("GET", "/api/channels")]);
        items = gs;
        const act = gs.filter((g) => g.status === "active");
        $("#stats", page).innerHTML = [
          [act.length, L.stat_active], [gs.reduce((s, g) => s + g.participants, 0), L.stat_people], [gs.length - act.length, L.stat_done],
        ].map(([v, l]) => `<div class="stat"><b>${v}</b><span>${esc(l)}</span></div>`).join("");
        $("#setup", page).innerHTML = chans.length ? "" : `<div class="card pad section"><b>${esc(L.no_channels_title)}</b>
          <p class="hint" style="margin:4px 0 12px">${esc(L.no_channels_text)}</p><a class="btn block" href="#/channels">${esc(L.connect)}</a></div>`;
        cat.setMood(act.length ? "hero" : "wave", $("#say", page), `${L.hello(firstName)} ${L.hello_active(act.length)}`);
        draw();
      } catch (e) { $("#list", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; }
    }
    await load();
    every(1000, () => page.querySelectorAll("[data-end]").forEach((el) => { el.textContent = fmtLeft(new Date(el.dataset.end) - Date.now()); }));
    every(15000, load);
  }

  // ================================================================ СОЗДАНИЕ
  async function pageCreate() {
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
    const limit = me.limit || 0, maxWinners = me.max_winners || 100;
    const page = mount(`
      <header class="stage"><div id="cat"></div><div class="say" id="say" aria-live="polite"></div>
        <h1>${esc(L.new_giveaway)}</h1><p class="sub">${esc(L.sub)}</p></header>
      ${!inTelegram ? `<div class="hint" style="margin:0 0 18px;text-align:center">${esc(L.demo)}</div>` : ""}
      <div class="section"><div class="section-title"><span class="num">01</span>${esc(L.sec_channel)}<span class="rule"></span></div><div class="card" id="channels"></div></div>
      <div class="section"><div class="section-title"><span class="num">02</span>${esc(L.sec_text)}<span class="rule"></span></div>
        <div class="card">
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
          ${online ? `<label class="photo"><span class="thumb" id="thumb">＋</span><span class="info"><b id="photoTitle">${esc(L.photo_add)}</b><span id="photoHint">${esc(L.photo_hint)}</span></span>
            <button type="button" class="btn sm ghost" id="photoRemove" hidden>${esc(L.photo_remove)}</button>
            <input type="file" id="photo" accept="image/jpeg,image/png,image/webp" hidden></label>` : ""}
        </div></div>
      <div class="section"><div class="section-title"><span class="num">03</span>${esc(L.sec_required)}<span class="rule"></span><span class="aside" id="limitNote"></span></div><div class="card" id="required"></div></div>
      <div class="section"><div class="section-title"><span class="num">04</span>${esc(L.sec_winners)}<span class="rule"></span></div>
        <div class="card"><div class="stepper"><span>${esc(L.count)}</span><div class="controls">
          <button type="button" id="minus" aria-label="−">−</button><span class="value" id="winners">1</span><button type="button" id="plus" aria-label="+">+</button></div></div></div></div>
      <div class="section"><div class="section-title"><span class="num">05</span>${esc(L.sec_end)}<span class="rule"></span></div>
        <div class="card"><div class="chips" id="quick"></div><div class="pad"><input class="field" type="datetime-local" id="endAt"></div><div class="utc" id="utc"></div></div>
        <p class="hint">${esc(L.tz_hint)}</p></div>
      <div class="section"><div class="section-title"><span class="num">06</span>${esc(L.sec_preview)}<span class="rule"></span></div>
        <div class="card preview-wrap"><div class="post"><div class="post-head" id="previewHead"></div>
          <div class="bubble"><img id="previewImg" alt="" hidden><div class="body" id="preview"></div></div><div class="post-btn">${esc(L.join_btn)}</div></div></div></div>
      <div class="errors" id="errors" hidden></div>
      <button type="button" class="btn block fallback-submit" id="fallbackMain" hidden></button>`);
    const cat = klyaksa(false); $("#cat", page).appendChild(cat);
    const say = $("#say", page), ta = $("#text", page);
    const state = {
      channel: channels.length ? channels[0].id : null,
      required: new Set(channels.length ? [channels[0].id] : []),
      winners: 1, endAt: roundMin(new Date(Date.now() + 24 * 3600e3)), quick: 24, photo: null, photoUrl: null,
    };
    let lastAct = 0, tried = false, sending = false, moodTimer = null, prevWinners = 1;
    const textLimit = () => (state.photo ? me.caption_limit : me.text_limit) || 3796;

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
    function bindRows(box, isReq) {
      box.querySelectorAll(".row").forEach((row) => {
        const act = () => {
          const id = Number(row.dataset.id);
          if (isReq) {
            if (state.required.has(id)) state.required.delete(id);
            else if (limit && state.required.size >= limit) { alertBox(L.limit_alert(limit)); return; }
            else state.required.add(id);
          } else {
            const prev = state.channel; state.channel = id;
            if (prev !== id && !state.required.has(id) && (!limit || state.required.size < limit)) state.required.add(id);
          }
          haptic("select"); render();
        };
        row.addEventListener("click", act);
        row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); } });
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
      input.addEventListener("change", () => {
        const f = input.files && input.files[0]; input.value = "";
        if (!f) return;
        if (!/^image\/(jpeg|png|webp)$/.test(f.type)) { toast(L.err_photo_type); return; }
        if (f.size > MAX_PHOTO) { toast(L.err_photo_size); return; }
        if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
        state.photo = f; state.photoUrl = URL.createObjectURL(f); haptic(); render();
      });
      $("#photoRemove", page).addEventListener("click", (e) => {
        e.preventDefault(); if (state.photoUrl) URL.revokeObjectURL(state.photoUrl);
        state.photo = null; state.photoUrl = null; render();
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

    function payload() {
      return { v: 1, ch: state.channel, t: ta.value.trim(), r: [...state.required], w: state.winners, e: state.endAt.toISOString() };
    }
    function validate() {
      const errs = [], text = ta.value.trim();
      if (!channels.length) errs.push(L.err_channel);
      if (!text) errs.push(L.err_text);
      if (visibleLength(text) > textLimit()) errs.push(L.err_long(textLimit()));
      if (!state.required.size) errs.push(L.err_required);
      if (state.endAt.getTime() < Date.now() + 60e3) errs.push(L.err_past);
      if (state.endAt.getTime() > Date.now() + 365 * 864e5) errs.push(L.err_far);
      if (!online && new TextEncoder().encode(JSON.stringify(payload())).length > MAX_PAYLOAD_BYTES) errs.push(L.err_bytes);
      return errs;
    }
    function moodFor(errs) {
      if (sending) return "check";
      if (tried && errs.length) return "sad";
      if (Date.now() - lastAct < 1400) return "check";
      if (!ta.value.trim()) return "wave";
      return errs.length ? "hero" : "win";
    }
    const sayFor = (mood) => (online ? L.say[mood] : L.say[mood].replace(L.publish, L.continue));
    function updateMood() { const m = moodFor(validate()); cat.setMood(m, say, sending ? L.say.sending : sayFor(m)); }

    function render(fromUser = true) {
      if (fromUser) { lastAct = Date.now(); clearTimeout(moodTimer); moodTimer = setTimeout(updateMood, 1450); }
      const chBox = $("#channels", page), rqBox = $("#required", page);
      chBox.innerHTML = rowsHtml(false); bindRows(chBox, false);
      rqBox.innerHTML = rowsHtml(true); bindRows(rqBox, true);
      $("#limitNote", page).textContent = limit ? L.limit_of(state.required.size, limit) : L.premium;
      const w = $("#winners", page); w.textContent = state.winners;
      if (prevWinners !== state.winners) { w.classList.remove("bump"); void w.offsetWidth; w.classList.add("bump"); prevWinners = state.winners; }
      $("#minus", page).disabled = state.winners <= 1; $("#plus", page).disabled = state.winners >= maxWinners;
      $("#quick", page).querySelectorAll(".chip").forEach((c) => c.classList.toggle("on", Number(c.dataset.h) === state.quick));
      const endInput = $("#endAt", page); endInput.value = toLocalInput(state.endAt); endInput.min = toLocalInput(new Date(Date.now() + 60e3));
      $("#utc", page).innerHTML = `${esc(L.ends_short)} <b>${fmtUtc(state.endAt)}</b>`;
      const len = visibleLength(ta.value.trim()), lim = textLimit();
      $("#count", page).innerHTML = len > lim ? `<span class="over">${len} / ${lim}</span>` : `${len} / ${lim}`;
      $("#meter", page).classList.toggle("over", len > lim);
      $("#meter", page).firstElementChild.style.width = Math.min(100, len / lim * 100) + "%";
      ta.style.height = "auto"; ta.style.height = Math.max(136, ta.scrollHeight) + "px";
      if (online) {
        const th = $("#thumb", page);
        th.classList.toggle("has", !!state.photo); th.style.backgroundImage = state.photoUrl ? `url("${state.photoUrl}")` : "";
        $("#photoTitle", page).textContent = state.photo ? state.photo.name : L.photo_add;
        $("#photoHint", page).textContent = state.photo ? (state.photo.size < 1048576 ? `${Math.max(1, Math.round(state.photo.size / 1024))} KB` : `${(state.photo.size / 1048576).toFixed(1)} MB`) : L.photo_hint;
        $("#photoRemove", page).hidden = !state.photo;
      }
      const img = $("#previewImg", page); img.hidden = !state.photoUrl; if (state.photoUrl) img.src = state.photoUrl;
      const ch = channels.find((c) => c.id === state.channel);
      $("#previewHead", page).innerHTML = ch ? `${avatar(ch, true)}<span>${esc(ch.title)}</span>` : "";
      const req = channels.filter((c) => state.required.has(c.id));
      const cond = req.length ? req.map((c) => "• " + (c.username ? `<a href="https://t.me/${esc(c.username)}" target="_blank" rel="noopener">${esc(c.title)}</a>` : esc(c.title))).join("\n") : "• —";
      let html = (ta.value.trim() ? renderUserHtml(ta.value.trim()) : `<span class="sig">${esc(L.ph_text)}</span>`) +
        `\n\n${L.conditions}\n${cond}\n\n${L.winners} <b>${state.winners}</b>\n${L.ends} <b>${fmtUtc(state.endAt)}</b>`;
      if (me.signature) html += `\n\n<i class="sig">${esc(L.signature(me.bot || "bot"))}</i>`;
      $("#preview", page).innerHTML = html;
      const errs = validate(), box = $("#errors", page);
      if (tried && errs.length) { box.textContent = errs.join("\n"); box.hidden = false; } else if (!sending) { box.hidden = true; }
      if (!sending) cat.setMood(moodFor(errs), say, sayFor(moodFor(errs)));
    }

    async function submit() {
      if (sending) return;
      tried = true;
      const errs = validate();
      if (errs.length) { render(false); haptic("error"); $("#errors", page).scrollIntoView({ behavior: "smooth", block: "center" }); return; }
      if (!online) {
        const data = JSON.stringify(payload());
        if (inTelegram) tg.sendData(data);
        else { const box = $("#errors", page); box.textContent = L.demo_sent + data; box.hidden = false; }
        return;
      }
      sending = true; mainProgress(true); cat.setMood("check", say, L.say.sending);
      try {
        let body;
        if (state.photo) { body = new FormData(); body.append("form", JSON.stringify(payload())); body.append("photo", state.photo, state.photo.name); }
        else body = payload();
        const g = await api("POST", "/api/giveaways", body);
        haptic("success"); toast(L.published);
        navigate(`#/g/${g.id}?new=1`, true);
      } catch (e) {
        sending = false; mainProgress(false); haptic("error");
        const box = $("#errors", page); box.textContent = e.message; box.hidden = false;
        cat.setMood("sad", say, L.say.sad);
      }
    }
    setMain(online ? L.publish : L.continue, submit);
    onLeave(() => { clearTimeout(moodTimer); mainProgress(false); });
    render(false);
  }

  // ================================================================ СТРАНИЦА РОЗЫГРЫША
  async function pageGiveaway(id, isNew) {
    const page = mount(`<div class="skel" style="height:180px;margin-bottom:12px"></div><div class="skel"></div>`);
    let g, query = "", offset = 0, total = 0, people = [];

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
      const mood = active ? (isNew ? "win" : "hero") : g.status === "cancelled" || !g.winners.length ? "sad" : "win";
      const sayText = active ? (isNew ? L.published : L.say_gw.active) : mood === "win" ? L.say_gw.win : L.say_gw.sad;
      page.innerHTML = `
        <div class="ghead"><div id="cat"></div><div class="txt">
          <div class="chan">${esc(g.channel.title)} · <span class="pill ${active ? "live" : g.status === "cancelled" ? "off" : ""}">${esc(active ? L.st_active : g.status === "cancelled" ? L.st_cancelled : L.st_finished)}</span></div>
          <h2>${esc(g.preview) || "—"}</h2>
          <div class="say" id="say" style="margin-top:12px;text-align:left"></div></div></div>
        <div class="stats">
          <div class="stat"><b id="cnt">${g.participants}</b><span>${esc(L.stat_people)}</span></div>
          <div class="stat"><b>${g.winners_count}</b><span>${esc(L.stat_winners)}</span></div>
          <div class="stat"><b>${g.required.length}</b><span>${esc(L.stat_channels)}</span></div></div>
        <div class="card pad section">
          <div class="hint" style="margin:0">${esc(active ? L.ends_in : g.status === "cancelled" ? L.cancelled : L.ended)}</div>
          <div class="count-big"><span class="mono" id="left">${active ? fmtLeft(end - Date.now()) : esc(fmtShort(end))}</span><span class="utc-line">${esc(fmtUtc(end))}</span></div>
        </div>
        <div class="actions section">
          ${g.post_url ? `<button class="btn ghost ${active ? "" : "wide"}" id="openPost">${esc(L.open_post)}</button>` : ""}
          ${active ? `<button class="btn ghost" id="edit">${esc(L.edit)}</button>
            <button class="btn" id="finish">${esc(L.finish_now)}</button><button class="btn danger" id="cancel">${esc(L.cancel_gw)}</button>` : ""}
        </div>
        <div class="section"><div class="section-title">${esc(L.sec_dynamics)}<span class="rule"></span><span class="aside">${g.participants}</span></div>
          <div class="card chart" id="chart">${chart(g.timeline, g.participants)}</div></div>
        ${g.winners.length ? `<div class="section"><div class="section-title">${esc(L.sec_winners_list)}<span class="rule"></span><span class="aside">${g.winners.length}</span></div>
          <div class="card">${g.winners.map((w) => `<div class="row person">
            <div class="avatar fill">${initial(w.username || String(w.user_id))}</div>
            <div class="title">${w.username ? "@" + esc(w.username) : `<span class="mono">${w.user_id}</span>`}</div>
            ${g.status === "finished" ? `<button class="btn sm ghost" data-reroll="${w.user_id}" data-name="${esc(w.username ? "@" + w.username : w.user_id)}">${esc(L.reroll)}</button>` : ""}</div>`).join("")}</div></div>` : ""}
        <div class="section"><div class="section-title">${esc(L.sec_people)}<span class="rule"></span><span class="aside" id="ptotal">${g.participants}</span></div>
          <div class="card"><label class="search">${ICON.search}<input id="q" type="search" placeholder="${esc(L.search_ph)}" value="${esc(query)}"></label>
            <div id="people"><div class="empty">…</div></div><button class="more" id="more" hidden>${esc(L.load_more)}</button></div></div>
        <div class="section"><div class="section-title">${esc(L.sec_post)}<span class="rule"></span></div>
          <div class="card preview-wrap"><div class="post"><div class="bubble"><div class="body">${renderUserHtml(g.text)}</div></div></div></div></div>`;
      const cat = klyaksa(true); $("#cat", page).appendChild(cat); cat.setMood(mood, $("#say", page), sayText);
      const on = (sel, fn) => { const el = $(sel, page); if (el) el.addEventListener("click", fn); };
      on("#openPost", () => openTg(g.post_url));
      on("#edit", openEditor);
      on("#finish", async () => {
        if (!(await confirmBox(L.confirm_finish))) return;
        cat.setMood("check", $("#say", page), L.say.check);
        try { await api("POST", `/api/giveaways/${id}/finish`); haptic("success"); toast(L.finished_toast); isNew = false; await load(); }
        catch (e) { haptic("error"); alertBox(e.message); await load(); }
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
      loadPeople(true);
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
      if (!g || g.status !== "active" || $(".sheet")) return;
      try {
        const fresh = await api("GET", `/api/giveaways/${id}`);
        if (fresh.status !== g.status) { g = fresh; draw(); return; }
        if (fresh.participants !== g.participants) {
          g = fresh;
          const c = $("#cnt", page); c.textContent = g.participants; c.classList.remove("bump"); void c.offsetWidth; c.classList.add("bump");
          $("#chart", page).innerHTML = chart(g.timeline, g.participants);
          $("#ptotal", page).textContent = g.participants;
          if (!query && offset <= 30) loadPeople(true);
        }
      } catch (e) {}
    });
  }

  // ================================================================ КАНАЛЫ
  async function pageChannels() {
    const page = mount(`
      <div class="ghead"><div id="cat"></div><div class="txt"><h2>${esc(L.channels)}</h2><p class="sub" style="margin-top:6px">${esc(L.ch_sub)}</p></div></div>
      <div class="card section" id="list"><div class="empty">…</div></div>
      <button class="btn block" id="connect">${esc(L.connect)}</button>
      <p class="hint">${esc(L.connect_hint)}</p><p class="hint">${esc(L.connect_alt)}</p>`);
    const cat = klyaksa(true); $("#cat", page).appendChild(cat); cat.setMood("hero");
    let count = -1;
    async function load() {
      const chans = await api("GET", "/api/channels");
      if (count >= 0 && chans.length > count) { haptic("success"); cat.setMood("win"); }
      count = chans.length;
      $("#list", page).innerHTML = chans.length ? chans.map((c) => `<div class="row">
          <div class="avatar fill">${initial(c.title)}</div><div class="title">${esc(c.title)}</div>
          ${c.username ? `<span class="meta">@${esc(c.username)}</span>` : ""}
          <button class="btn sm danger" data-del="${c.id}" data-title="${esc(c.title)}">${esc(L.remove)}</button></div>`).join("")
        : `<div class="empty">${esc(L.no_channels)}</div>`;
      page.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
        if (!(await confirmBox(L.confirm_remove(b.dataset.title)))) return;
        try { await api("DELETE", `/api/channels/${b.dataset.del}`); toast(L.removed); haptic("warning"); await load(); }
        catch (e) { alertBox(e.message); }
      }));
    }
    $("#connect", page).addEventListener("click", () => {
      openTg(API.me.connect_link);
      // После возврата из выбора канала — обновляем список несколько раз, пока бот его подключает.
      let n = 0; const id = setInterval(() => { n++; load().catch(() => {}); if (n > 20) clearInterval(id); }, 3000);
      onLeave(() => clearInterval(id));
    });
    const refresh = () => { if (!document.hidden) load().catch(() => {}); };
    document.addEventListener("visibilitychange", refresh);
    if (tg && tg.onEvent) tg.onEvent("activated", refresh);
    onLeave(() => { document.removeEventListener("visibilitychange", refresh); if (tg && tg.offEvent) tg.offEvent("activated", refresh); });
    await load().catch((e) => { $("#list", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; });
  }

  // ================================================================ НЕТ СВЯЗИ
  function pageOffline() {
    const page = mount(`<header class="stage"><div id="cat"></div><h1>${esc(L.offline_title)}</h1><p class="sub">${esc(L.offline_text)}</p></header>
      <button class="btn block" id="retry">${esc(L.retry)}</button>`);
    const cat = klyaksa(false); $("#cat", page).appendChild(cat); cat.setMood("sad");
    $("#retry", page).addEventListener("click", boot);
  }

  // ---------------------------------------------------------------- запуск
  async function boot() {
    app.innerHTML = `<div class="skel" style="height:200px;margin-top:20px"></div>`;
    if (inTelegram) {
      try { API.me = await api("GET", "/api/me"); API.ok = true; } catch (e) { API.ok = false; }
    }
    // Открыли с параметром startapp=new (ссылка t.me/бот/app?startapp=new) — сразу на создание.
    const start = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    if (API.ok && start && !location.hash) {
      if (start === "new") navigate("#/new", true);
      else if (/^g\d+$/.test(start)) navigate(`#/g/${start.slice(1)}`, true);
    }
    route();
  }
  boot();
})();
