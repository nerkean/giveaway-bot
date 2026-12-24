/* Черновик розыгрыша: хранится только на телефоне, поэтому переживает и закрытие приложения, и плохую связь.
   Текст и настройки — в localStorage, фото — в IndexedDB. Подключается до app.js; помощники приходят в x. */
window.KlyaksaDraft = (x) => {
  "use strict";
  const { esc, ICON, L, LANG, API } = x;
  const RU = LANG === "ru";
  const short = (name) => (name.length > 22 ? name.slice(0, 20).trim() + "…" : name);
  const D = RU ? {
    mine: "Это твой черновик", saved: (when) => `сохранён ${when}`, anew: "Начать заново", anew_ask: "Стереть черновик и начать с чистого листа?",
    other: "Есть черновик", open: "Открыть", kept: "Черновик сохранён", no_photo: "Фото не сохранилось, выбери его ещё раз", untitled: "Без текста",
    home: "Черновик", home_say: "Продолжим с того же места?", go_on: "Продолжить", today: (t) => `сегодня в ${t}`, yesterday: (t) => `вчера в ${t}`,
    more: "Ещё настройки", more_t: "Призы, конкурс, вопрос, эфир, партнёры", more_on: "Уже выбрано: ", less: "Вернуться к быстрому созданию",
    look: "Посмотреть пост", say_look: "Вот так он выйдет. Публикую?", say_full: "Здесь всё, что я умею", change: "Изменить", guard: "Твинков и ботов отсею сама.",
    into: (channel) => `Розыгрыш в «${short(channel)}»`,
    names: { prizes: "призы", number: "«угадай число»", contest: "конкурс", quiz: "вопрос на входе", joint: "партнёры", plan: "выход по расписанию", repeat: "повтор", claim: "подтверждение приза", live: "прямой эфир",
      afisha: "афиша", required: (n) => `условия: ${n} ${x.plural(n, "канал", "канала", "каналов")}`, off: "защита выключена", strict: "строгая защита", card: "без картинки с итогами", instant: "мгновенные призы", word: "кодовое слово", btn: "своя кнопка", codes: "промокоды" },
  } : {
    mine: "This is your draft", saved: (when) => `saved ${when}`, anew: "Start over", anew_ask: "Erase the draft and start from scratch?",
    other: "You have a draft", open: "Open", kept: "Draft saved", no_photo: "The photo wasn't saved, please pick it again", untitled: "No text yet",
    home: "Draft", home_say: "Pick up where you left off?", go_on: "Continue", today: (t) => `today at ${t}`, yesterday: (t) => `yesterday at ${t}`,
    more: "More settings", more_t: "Prizes, contest, question, live show, partners", more_on: "Already on: ", less: "Back to quick setup",
    look: "See the post", say_look: "Here's the post. Shall I publish it?", say_full: "Everything I can do is here", change: "Edit", guard: "I'll keep the alts and bots out.",
    into: (channel) => `Giveaway in “${short(channel)}”`,
    names: { prizes: "prizes", number: "guess the number", contest: "contest", quiz: "question to join", joint: "partners", plan: "scheduled post", repeat: "repeats", claim: "prize claiming", live: "live show",
      afisha: "directory", required: (n) => `${n} required channels`, off: "protection off", strict: "strict protection", card: "no results picture", instant: "instant prizes", word: "code word", btn: "custom button", codes: "promo codes" },
  };

  // ---------------------------------------------------------------- хранение
  const DAYS = 21, VERSION = 1;
  const key = () => `kl_draft_${(API.me && API.me.user && API.me.user.id) || 0}`; // на одном телефоне бывает несколько аккаунтов
  function read() {
    try {
      const d = JSON.parse(localStorage.getItem(key()) || "null");
      if (!d || d.v !== VERSION || typeof d.t !== "string") return null;
      if (Date.now() - d.at > DAYS * 864e5) { clear(); return null; }
      return d;
    } catch (e) { return null; }
  }
  function write(d) { try { localStorage.setItem(key(), JSON.stringify({ ...d, v: VERSION, at: Date.now() })); return true; } catch (e) { return false; } } // память переполнена или закрыта
  function clear() { try { localStorage.removeItem(key()); } catch (e) {} photo.drop(); }

  // Одно фото на аккаунт. База может быть недоступна — тогда черновик живёт без фото.
  function base(mode, work) {
    return new Promise((done, fail) => {
      if (!window.indexedDB) { fail(new Error("no indexedDB")); return; }
      const open = indexedDB.open("klyaksa", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("photo");
      open.onerror = () => fail(open.error);
      open.onsuccess = () => {
        const db = open.result;
        try {
          const deal = db.transaction("photo", mode), ask = work(deal.objectStore("photo"));
          deal.oncomplete = () => { db.close(); done(ask.result); };
          deal.onerror = deal.onabort = () => { db.close(); fail(deal.error); };
        } catch (e) { db.close(); fail(e); }
      };
    });
  }
  const photo = {
    keep: (file) => base("readwrite", (s) => s.put(file, key())).catch(() => {}),
    take: () => base("readonly", (s) => s.get(key())).catch(() => null),
    drop: () => base("readwrite", (s) => s.delete(key())).catch(() => {}),
  };

  // ---------------------------------------------------------------- тексты
  function moment(at) {
    const d = new Date(at), clock = d.toLocaleTimeString(RU ? "ru-RU" : "en-GB", { hour: "2-digit", minute: "2-digit" });
    const day = new Date(); day.setHours(0, 0, 0, 0);
    return d >= day ? D.today(clock) : d >= day - 864e5 ? D.yesterday(clock) : x.fmtShort(d);
  }
  function title(d) {
    const el = document.createElement("div"); el.innerHTML = x.renderUserHtml(d.t.trim());
    return el.textContent.trim().split("\n")[0].slice(0, 90) || D.untitled;
  }
  // Что включено сверх обычного: в быстром режиме этих настроек не видно, поэтому называем их словами.
  function extras(state, golden, canList) {
    const N = D.names, go = state.go || {};
    return [
      (state.prizes.some((v) => v && v.trim()) || state.gifts.some(Boolean)) && N.prizes, state.mode !== "random" && N[state.mode], state.quiz.length && N.quiz, state.joint && N.joint,
      state.publishAt && N.plan, state.publishAt && state.repeat && N.repeat, state.claim && N.claim, state.live && N.live, state.afisha && canList && N.afisha,
      !(state.required.size === 1 && state.required.has(state.channel)) && N.required(state.required.size), state.guard !== "standard" && N[state.guard], !state.card && N.card,
      ...(golden ? [go.in && N.instant, go.kw && go.kw.trim() && N.word, ((go.bt && go.bt.trim()) || go.bs) && N.btn, go.cs && go.cs.some(Boolean) && N.codes] : []),
    ].filter(Boolean);
  }
  const more = (list) => `${ICON.tune}<span><b>${esc(D.more)}</b><small>${esc(list.length ? D.more_on + list.join(", ") : D.more_t)}</small></span>${ICON.next}`;
  const bar = (name, text, action, id) => `<div class="draft-bar">${ICON.edit}<span><b>${esc(name)}</b><small>${esc(text)}</small></span><button type="button" id="${id}">${esc(action)}</button></div>`;
  const mineBar = (d) => bar(D.mine, moment(d.at).replace(/^./, (c) => c.toUpperCase()), D.anew, "draftAnew");
  const otherBar = (d) => bar(D.other, `«${title(d)}»`, D.open, "draftOpen");
  const homeRow = (d) => `<a class="invite draft-row" href="#/new">${ICON.edit}<span><b>${esc(D.home)}: ${esc(title(d))}</b><small>${esc(D.saved(moment(d.at)))}</small></span>${ICON.next}</a>`;
  const homeHero = (d) => `<a class="ink hero" href="#/new">${x.decor("splat2")}<span class="hero-kick">${ICON.edit}${esc(D.home)}</span><span class="hero-title">${esc(title(d))}</span>
        <span class="hero-foot"><span>${esc(D.saved(moment(d.at)))}</span><span class="btn paper sm">${esc(D.go_on)}</span></span>${x.decor("drips")}</a>`;

  // Какой вид создания человек выбрал в прошлый раз.
  const full = { get() { try { return localStorage.getItem("kl_full") === "1"; } catch (e) { return false; } }, set(on) { try { on ? localStorage.setItem("kl_full", "1") : localStorage.removeItem("kl_full"); } catch (e) {} } };
  return { D, read, write, clear, photo, extras, more, mineBar, otherBar, homeRow, homeHero, full };
};
