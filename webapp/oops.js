/* Сбои приложения и «Что-то не так?». Подключается самым первым, чтобы заметить ошибку и в остальных файлах.
   В отчёт о сбое идут текст ошибки, место в коде, экран и телефон. Имени, ID и введённого текста в нём нет. */
window.KlyaksaOops = (() => {
  "use strict";
  const tg = window.Telegram && window.Telegram.WebApp, known = new Set(), MAX = 8;
  // Обрывы связи и шум браузера — не ошибки приложения.
  const NOISE = /^script error|resizeobserver loop|failed to fetch|load failed|networkerror|network connection|internet connection|aborted|aborterror|timed? ?out/i;
  let last = null;

  const screen = () => { const name = location.hash.replace(/^#\/?/, "").split(/[/?]/)[0]; return /^tgWebApp/.test(name) ? "start" : name.slice(0, 20) || "home"; };
  function phone() {
    const ua = navigator.userAgent, own = ua.match(/Telegram-Android\/([\d.]+) \(([^;)]+); Android ([\d.]+)/), droid = ua.match(/Android ([\d.]+)/), ios = ua.match(/(iPhone|iPad)[^)]*? OS ([\d_]+)/);
    if (own) return `${own[2].trim()}, Android ${own[3]}, Telegram ${own[1]}`;
    const system = droid ? `Android ${droid[1]}` : ios ? `${ios[1]}, iOS ${ios[2].replace(/_/g, ".")}` : (tg && tg.platform) || "browser";
    return `${system}, Mini Apps ${(tg && tg.version) || "?"}`;
  }
  // «at draw (https://адрес/app/app.js:10:4)» → «at draw (app.js:10:4)»: адрес лишний, а в нём могли быть данные запуска.
  const tidy = (stack, message) => String(stack || "").split("\n").map((line) => line.trim()).filter((line) => line && !(message && line.includes(message)))
    .slice(0, 5).map((line) => line.replace(/https?:\/\/[^\s/)]+/g, "").replace(/[?#][^\s:)]*/g, "").replace(/\/app\//g, "")).join("\n");

  function send(text, stack) {
    const message = String(text || "").replace(/^Uncaught (\(in promise\) )?/, "").slice(0, 300), where = tidy(stack, message), key = `${message}|${where.split("\n")[0]}`;
    if (!message || NOISE.test(message)) return;
    last = { text: message, at: Date.now() };
    if (known.has(key) || known.size >= MAX || !(tg && tg.initData)) return;
    known.add(key);
    fetch("/api/oops", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json", "X-Telegram-Init-Data": tg.initData },
      body: JSON.stringify({ m: message, s: where, p: screen(), d: phone() }) }).catch(() => {});
  }
  const report = (e) => { const text = String((e && e.message) || e || ""); send(e && e.name && !text.startsWith(e.name) ? `${e.name}: ${text}` : text, e && e.stack); };
  window.addEventListener("error", (e) => send(e.message || (e.error && e.error.message), (e.error && e.error.stack) || `${e.filename || ""}:${e.lineno}:${e.colno}`));
  window.addEventListener("unhandledrejection", (e) => { const why = e.reason; if (why && !why.status && why.code !== "offline") report(why); }); // отказы сервера он записывает сам
  return { report, screen, phone, last: () => (last && Date.now() - last.at < 10 * 6e4 ? last.text : "") };
})();

/* Форма «Что-то не так?»: сообщение уходит владельцу бота в чат, а его ответ Клякса приносит человеку. */
window.KlyaksaCare = (x) => {
  "use strict";
  const { $, esc, ICON, LANG } = x, OOPS = window.KlyaksaOops, RU = LANG === "ru";
  const C = RU ? {
    title: "Что-то не так?", hint: "Напиши, что случилось или чего не хватает. Я передам тому, кто меня создал, а ответ принесу в чат.", ph: "Например: нажимаю «Опубликовать», а ничего не происходит",
    photo: "Добавить скриншот", photo_t: "По нему сразу всё видно", photo_on: "Скриншот добавлен", send: "Отправить", with: "Приложу", screen: (name) => `экран «${name}»`, error: "последнюю ошибку", sent: "Передала. Спасибо!", direct: "Или напиши напрямую:",
    screens: { home: "Главная", new: "Создание", g: "Розыгрыш", j: "Участие", list: "Розыгрыши", channels: "Каналы", me: "Профиль", gold: "Золотые чернила", gift: "Подарок", stats: "Общая статистика", brand: "Свои чернила", advice: "Советник", invite: "Приглашения", c: "Партнёр", w: "Голосование", live: "Прямой эфир", afisha: "Афиша", admin: "Панель", start: "Запуск" },
  } : {
    title: "Something wrong?", hint: "Tell me what happened or what's missing. I'll pass it to the person who made me and bring the answer to the chat.", ph: "For example: I tap “Publish” and nothing happens",
    photo: "Add a screenshot", photo_t: "It explains everything at once", photo_on: "Screenshot added", send: "Send", with: "I'll attach", screen: (name) => `the “${name}” screen`, error: "the last error", sent: "Passed it on. Thank you!", direct: "Or write directly:",
    screens: { home: "Home", new: "New giveaway", g: "Giveaway", j: "Joining", list: "Giveaways", channels: "Channels", me: "Profile", gold: "Golden Ink", gift: "Present", stats: "Overall statistics", brand: "Your own ink", advice: "Advisor", invite: "Invitations", c: "Partner", w: "Voting", live: "Live show", afisha: "Directory", admin: "Panel", start: "Launch" },
  };
  const name = (key) => C.screens[key] || key;
  let kept = ""; // закрыли форму случайно — написанное не пропадёт
  function open() {
    if ($(".care")) return;
    const screen = OOPS.screen(), id = screen === "g" ? (location.hash.match(/\d+/) || [""])[0] : "", error = OOPS.last(), direct = x.API.me && x.API.me.support;
    const things = [C.screen(name(screen)), OOPS.phone(), ...(error ? [C.error] : [])].join(", ");
    const sh = x.openSheet(`<div class="care"><h2>${esc(C.title)}</h2><p class="sheet-hint">${esc(C.hint)}</p>
      <textarea class="field" id="careText" rows="4" maxlength="1500" placeholder="${esc(C.ph)}">${esc(kept)}</textarea>
      <div class="card photo"><input type="file" id="carePhoto" class="file" accept="image/*"><label for="carePhoto"><span class="thumb" id="careThumb">＋</span><span class="info"><b>${esc(C.photo)}</b><span>${esc(C.photo_t)}</span></span></label></div>
      <p class="hint">${esc(C.with)}: ${esc(things)}.</p><div class="errors" id="careBad" hidden></div>
      <button type="button" class="btn block" id="careSend">${ICON.send}${esc(C.send)}</button>${direct ? `<button type="button" class="quiet" id="careDirect">${esc(C.direct)} ${esc(direct)}</button>` : ""}</div>`, C.title);
    const text = $("#careText", sh.el), button = $("#careSend", sh.el), bad = $("#careBad", sh.el);
    let photo = null, url = null;
    const free = () => { kept = text.value; if (url) URL.revokeObjectURL(url); };
    sh.el.addEventListener("dismiss", free);
    $("#carePhoto", sh.el).addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0]; e.target.value = "";
      if (!file) return;
      try { photo = await x.preparePhoto(file); } catch (err) { photo = null; }
      if (!photo) return;
      if (url) URL.revokeObjectURL(url);
      url = URL.createObjectURL(photo); const thumb = $("#careThumb", sh.el); thumb.classList.add("has"); thumb.style.backgroundImage = `url("${url}")`;
      $(".info b", sh.el).textContent = C.photo_on; x.haptic();
    });
    if (direct) $("#careDirect", sh.el).addEventListener("click", () => { x.haptic(); if (direct.startsWith("@")) x.openTg(`https://t.me/${direct.slice(1)}`); else x.copyText(direct); });
    button.addEventListener("click", async () => {
      button.disabled = true; bad.hidden = true;
      const fields = { t: text.value.trim(), p: name(screen) + (id ? ` №${id}` : ""), d: OOPS.phone(), e: error };
      let body = fields;
      if (photo) { body = new FormData(); body.append("form", JSON.stringify(fields)); body.append("photo", photo, "screen.jpg"); }
      try {
        await x.api("POST", "/api/care", body);
        text.value = ""; free(); x.haptic("success"); sh.close(); x.toast(C.sent); if (!(x.tgUser && x.tgUser.allows_write_to_pm)) x.writeAccess().catch(() => {}); // иначе бот не сможет принести ответ
      } catch (e) { button.disabled = false; x.haptic("error"); bad.textContent = x.explain(e); bad.hidden = false; }
    });
    text.addEventListener("input", () => { bad.hidden = true; });
  }
  document.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("[data-care]")) { x.haptic(); open(); } });
  const line = () => `<button type="button" class="quiet care-line" data-care>${esc(C.title)}</button>`;
  return { C, open, line, name };
};
