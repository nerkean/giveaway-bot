/* Настройки розыгрыша: строки «название — значение», каждая открывает шторку.
   Ими пользуются создание и страница розыгрыша. Подключается до app.js; помощники приходят в x. */
window.KlyaksaSetup = (x) => {
  "use strict";
  const { $, esc, ICON, API, LANG } = x;
  const RU = LANG === "ru", loc = RU ? "ru-RU" : "en-GB", DEFAULT_TZ = "Europe/Moscow";
  const S = RU ? {
    done: "Готово", none: "нет",
    prizes: "Призы по местам", p_none: "не указаны", p_one: "Приз", p_hint: "Впишу их в пост, в итоги и на картинку. Если мест больше, последний приз достанется всем остальным.",
    place: (n) => `${n} место`, rest: (a, b) => `${a}–${b} места`, p_ph: ["Худи с Кляксой", "Набор стикеров", "Открытка"], p_same: (v) => `как выше: ${v}`, p_gap: "Впиши приз и для мест выше.",
    zone: "Часовой пояс", z_hint: "В нём будет время в постах и сообщениях. А в новых Telegram каждый увидит своё, если нажмёт на дату.", z_mine: "как на телефоне", z_saved: "Пояс сохранён",
    claim: "Подтверждение приза", claims: { 0: "Не нужно", 24: "24 часа", 48: "48 часов", 72: "3 дня", 168: "7 дней" }, c_hint: "Победитель нажимает «Забираю!» в приложении. Промолчит дольше этого срока — приз сам перейдёт следующему по той же честной очереди.", c_off: "Победителя никто не торопит. Если он пропал, ты заменишь его сам.",
    plan: "Выход поста", pl_now: "Сразу", pl_later: "По расписанию", pl_hint: "Подготовь розыгрыш сейчас, а выйдет он в лучшее время. Можно запланировать на месяц вперёд.", pl_at: "Когда опубликовать", pl_end: (d) => `Итоги будут ${d}`,
    repeat: "Повторять", reps: { "": "Не повторять", day: "Каждый день", week: "Каждую неделю", weeks2: "Раз в две недели", month: "Каждый месяц" }, r_hint: "После выхода я сама запланирую следующий такой же. Остановить серию можно в любой момент.", r_sub: "Повтор работает с подпиской «Золотой месяц».",
    golden: "Настройки золотого поста", btn: "Кнопка под постом", btn_ph: "Участвовать", btn_text: "Надпись", btn_color: "Цвет", colors: { "": "Обычный", primary: "Синий", success: "Зелёный", danger: "Красный" },
    remind: "Напоминание", remind_t: "Напоминание перед итогами", reminds: { 0: "Не надо", 60: "За час", 1440: "За сутки" }, rm_hint: "Отвечу на твой пост в канале: «Скоро итоги, ещё можно успеть».",
    friends: "Билеты за друзей", friends_t: "До пяти лишних билетов тем, кто приведёт друзей",
    word: "Кодовое слово", w_hint: "Без него не вступить. Спрячь слово в посте, видео или на стриме, и люди досмотрят до конца.", w_ph: "Например: мурлыка", w_where: "Подсказка в посте", w_where_ph: "в последнем видео", w_bad: "В слове должно быть хотя бы две буквы или цифры.",
    codes: "Промокоды победителям", cs_hint: "По одному на строку: код, ссылка или ключ. Победитель увидит свой, когда нажмёт «Забираю!». Отправлять ничего не нужно.", cs_n: (a, b) => `${a} из ${b}`, cs_many: (n) => `Победителей всего ${n}, лишние коды не понадобятся.`, cs_ph: "KLYAKSA-1\nKLYAKSA-2",
    afisha: "Показать в афише", af_t: "Её видят все, кто пользуется Кляксой. Сначала посмотрит модератор", af_closed: "Только для открытых каналов",
    card: "Картинка с итогами", card_t: "Нарисую победителей прямо в пост", more: "Ещё",
  } : {
    done: "Done", none: "none",
    prizes: "Prizes by place", p_none: "not set", p_one: "Prize", p_hint: "I'll put them in the post, the results and the picture. If there are more places, the last prize goes to all the rest.",
    place: (n) => `Place ${n}`, rest: (a, b) => `Places ${a}–${b}`, p_ph: ["A Klyaksa hoodie", "A sticker pack", "A postcard"], p_same: (v) => `same as above: ${v}`, p_gap: "Fill in the prizes above first.",
    zone: "Time zone", z_hint: "Posts and messages will use it. In newer Telegram apps everyone sees their own time when they tap the date.", z_mine: "same as your phone", z_saved: "Time zone saved",
    claim: "Prize confirmation", claims: { 0: "Not needed", 24: "24 hours", 48: "48 hours", 72: "3 days", 168: "7 days" }, c_hint: "The winner taps “It's mine!” in the app. If they stay silent for longer, the prize goes to the next person in the same fair queue.", c_off: "Nobody rushes the winner. If they vanish, you replace them yourself.",
    plan: "Post goes out", pl_now: "Right away", pl_later: "On schedule", pl_hint: "Prepare the giveaway now and it goes out at the best time. Up to a month ahead.", pl_at: "When to publish", pl_end: (d) => `Results: ${d}`,
    repeat: "Repeat", reps: { "": "Don't repeat", day: "Every day", week: "Every week", weeks2: "Every two weeks", month: "Every month" }, r_hint: "Once it's out, I'll schedule the next one just like it. You can stop the series at any time.", r_sub: "Repeating needs the Golden month subscription.",
    golden: "Golden post settings", btn: "Button under the post", btn_ph: "Join", btn_text: "Text", btn_color: "Colour", colors: { "": "Default", primary: "Blue", success: "Green", danger: "Red" },
    remind: "Reminder", remind_t: "Reminder before the results", reminds: { 0: "Don't", 60: "1 hour before", 1440: "1 day before" }, rm_hint: "I'll reply to your post in the channel: “Results are coming, there's still time”.",
    friends: "Tickets for friends", friends_t: "Up to five extra for those who bring friends",
    word: "Code word", w_hint: "Nobody joins without it. Hide the word in a post, a video or a stream, and people will watch to the end.", w_ph: "For example: purring", w_where: "Hint in the post", w_where_ph: "in the latest video", w_bad: "The word needs at least two letters or digits.",
    codes: "Promo codes for winners", cs_hint: "One per line: a code, a link or a key. Winners see theirs when they tap “It's mine!”. You don't have to send anything.", cs_n: (a, b) => `${a} of ${b}`, cs_many: (n) => `There are only ${n} winners, extra codes won't be used.`, cs_ph: "KLYAKSA-1\nKLYAKSA-2",
    afisha: "Show in the directory", af_t: "Everyone who uses Klyaksa sees it. A moderator checks first", af_closed: "Public channels only",
    card: "Results picture", card_t: "I'll draw the winners right in the post", more: "More",
  };

  // ---------------------------------------------------------------- время в поясе организатора
  const zones = () => API.me && API.me.zones || [];
  const phoneZone = () => { try { const z = Intl.DateTimeFormat().resolvedOptions().timeZone; return z === "Europe/Kyiv" ? "Europe/Kiev" : z; } catch (e) { return ""; } };
  function wall(date, tz) { // цифры на часах в этом поясе
    const parts = {};
    new Intl.DateTimeFormat("en-GB", { timeZone: tz, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
      .formatToParts(date).forEach((p) => { parts[p.type] = p.value; });
    return parts;
  }
  const cityOf = (tz) => { const z = zones().find((one) => one[0] === tz); return z ? z[RU ? 1 : 2] : tz.split("/").pop().replace(/_/g, " "); };
  // «24.12.2026 21:00 (МСК)» — точно так же время напишет бот.
  function fmtPost(date, tz) {
    let zone = tz || DEFAULT_TZ, p;
    try { p = wall(date, zone); } catch (e) { zone = "UTC"; p = wall(date, zone); }
    const shift = Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - Math.floor(date / 6e4) * 6e4) / 6e4), abs = Math.abs(shift);
    const offset = shift ? `UTC${shift > 0 ? "+" : "−"}${Math.floor(abs / 60)}${abs % 60 ? ":" + String(abs % 60).padStart(2, "0") : ""}` : "UTC";
    const label = zone === DEFAULT_TZ ? (RU ? "МСК" : "MSK") : zone === "UTC" ? "UTC" : `${cityOf(zone)}, ${offset}`;
    return `${p.day}.${p.month}.${p.year} ${p.hour}:${p.minute} (${label})`;
  }

  // ---------------------------------------------------------------- строка и шторка
  const row = (id, icon, name, value, cls = "") => `<button type="button" class="opt-row ${cls}" data-opt="${id}">${icon}<span>${esc(name)}</span><b>${value}</b>${ICON.next}</button>`;
  const value = (text, before = "") => `${before}<em>${esc(text)}</em>`; // длинное значение обрежется многоточием
  const toggle = (id, icon, name, text, on, off) => `<button type="button" class="switch opt-switch" role="switch" data-opt="${id}" aria-checked="${!!on}" ${off ? "disabled" : ""}>${icon}<span>${esc(name)}<small>${esc(text)}</small></span><i></i></button>`;
  const chips = (name, options, now) => `<div class="chips" role="radiogroup" data-chips="${name}">${Object.entries(options).map(([k, n]) => `<button type="button" role="radio" class="chip ${String(k) === String(now) ? "on" : ""}" aria-checked="${String(k) === String(now)}" data-v="${esc(k)}">${esc(n)}</button>`).join("")}</div>`;
  function sheet(title, hint, body, onClose) {
    const sh = x.openSheet(`<h2>${esc(title)}</h2>${hint ? `<p class="sheet-hint">${esc(hint)}</p>` : ""}${body}<button type="button" class="btn block sheet-done" data-done>${esc(S.done)}</button>`, title);
    $("[data-done]", sh.el).addEventListener("click", () => { if (onClose && onClose() === false) return; x.haptic(); sh.close(); });
    return sh;
  }
  function bindChips(root, name, pick) {
    const box = $(`[data-chips="${name}"]`, root);
    box.querySelectorAll("[data-v]").forEach((b) => b.addEventListener("click", () => {
      if (pick(b.dataset.v) === false) return;
      x.haptic("select");
      box.querySelectorAll("[data-v]").forEach((o) => { o.classList.toggle("on", o === b); o.setAttribute("aria-checked", o === b); });
    }));
  }

  // ---------------------------------------------------------------- призы по местам
  const MAX_ROWS = 10;
  const tidy = (list, winners) => { // без пустого хвоста: последний приз и так достаётся всем остальным
    const cut = (list || []).slice(0, Math.min(winners, MAX_ROWS)).map((v) => v.trim()); while (cut.length && !cut[cut.length - 1]) cut.pop(); return cut;
  };
  const MEDALS = ["🥇", "🥈", "🥉"];
  const prizeLines = (list, winners) => list.map((v, i) => `${i === list.length - 1 && list.length < winners ? `${i + 1}–${winners}.` : MEDALS[i] || `${i + 1}.`} ${esc(v)}`).join("\n");
  function prizesSheet(state, changed) {
    const count = Math.min(state.winners, MAX_ROWS), list = Array.from({ length: count }, (_, i) => state.prizes[i] || "");
    const name = (i) => (state.winners === 1 ? S.p_one : i === MAX_ROWS - 1 && state.winners > MAX_ROWS ? S.rest(MAX_ROWS, state.winners) : S.place(i + 1));
    const sh = sheet(S.prizes, S.p_hint, `<div class="prize-rows">${list.map((v, i) => `<label><span>${MEDALS[i] || i + 1}</span><input class="field" maxlength="60" data-place="${i}" value="${esc(v)}" aria-label="${esc(name(i))}" autocomplete="off"></label>`).join("")}</div><p class="hint gap" hidden>${esc(S.p_gap)}</p>`,
      () => { const gap = tidy(list, state.winners).some((v) => !v); $(".gap", sh.el).hidden = !gap; if (gap) x.haptic("error"); return !gap; });
    const inputs = [...sh.el.querySelectorAll("[data-place]")];
    const hintUp = () => inputs.forEach((el, i) => { const above = list.slice(0, i).reverse().find((v) => v.trim()); el.placeholder = i && above ? S.p_same(above) : `${name(i)}: ${S.p_ph[i] || S.p_ph[2]}`; });
    inputs.forEach((el, i) => {
      el.addEventListener("input", () => { list[i] = el.value; state.prizes = list; hintUp(); changed(); });
      el.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); (inputs[i + 1] || el).focus(); if (!inputs[i + 1]) el.blur(); } });
    });
    hintUp();
  }

  // ---------------------------------------------------------------- часовой пояс
  function zoneSheet(now, pick) {
    const mine = phoneZone(), clock = (z) => { try { const p = wall(new Date(), z); return `${p.hour}:${p.minute}`; } catch (e) { return ""; } };
    const list = [...zones()].sort((a, b) => (b[0] === mine) - (a[0] === mine));
    const sh = x.openSheet(`<h2>${esc(S.zone)}</h2><p class="sheet-hint">${esc(S.z_hint)}</p><div class="zones" role="radiogroup">${list.map((z) => `<button type="button" role="radio" aria-checked="${z[0] === now}" data-zone="${z[0]}"><span>${esc(z[RU ? 1 : 2])}${z[0] === mine ? `<small>${esc(S.z_mine)}</small>` : ""}</span><b>${clock(z[0])}</b><i class="mark"></i></button>`).join("")}</div>`, S.zone);
    sh.el.querySelectorAll("[data-zone]").forEach((b) => b.addEventListener("click", async () => {
      x.haptic("select"); sh.close(); pick(b.dataset.zone);
      if (API.me.tz === b.dataset.zone) return;
      API.me.tz = b.dataset.zone; // запоминаем и для следующих розыгрышей
      try { await x.api("POST", "/api/me", { tz: b.dataset.zone }); x.toast(S.z_saved); } catch (e) { x.alertBox(e.message); }
    }));
    const chosen = $('[aria-checked="true"]', sh.el); if (chosen && chosen.offsetTop > 420) chosen.scrollIntoView({ block: "center" });
  }

  // ---------------------------------------------------------------- «Забираю!»
  function claimSheet(state, changed) {
    const hint = () => { $(".sheet-hint", sh.el).textContent = state.claim ? S.c_hint : S.c_off; };
    const sh = sheet(S.claim, S.c_hint, chips("claim", S.claims, state.claim));
    bindChips(sh.el, "claim", (v) => { state.claim = Number(v); hint(); changed(); });
  }

  // ---------------------------------------------------------------- расписание
  const local = (d) => new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  function nextHour(hours) { const d = new Date(Date.now() + hours * 36e5); d.setMinutes(0, 0, 0); return d; }
  // sub — действует ли подписка: повтор работает только с ней.
  function planSheet(state, sub, changed) {
    const sh = sheet(S.plan, S.pl_hint, `${chips("when", { now: S.pl_now, later: S.pl_later }, state.publishAt ? "later" : "now")}
      <div class="plan-more"><label class="opt-field"><span>${esc(S.pl_at)}</span><input class="field" type="datetime-local" data-at></label><p class="hint" data-end></p>
        <div class="opt-field"><span>${esc(S.repeat)}</span>${chips("repeat", S.reps, state.repeat || "")}</div><p class="hint" data-rep></p></div>`);
    const at = $("[data-at]", sh.el), more = $(".plan-more", sh.el);
    const draw = () => {
      more.hidden = !state.publishAt;
      if (!state.publishAt) return;
      at.value = local(state.publishAt); at.min = local(new Date(Date.now() + 2 * 6e4)); at.max = local(new Date(Date.now() + 31 * 864e5));
      $("[data-end]", sh.el).textContent = S.pl_end(x.fmtShort(state.endAt)); $("[data-rep]", sh.el).textContent = sub ? S.r_hint : S.r_sub;
      $("[data-rep]", sh.el).hidden = sub && !state.repeat;
    };
    const move = (to) => { // длительность розыгрыша не меняется: итоги едут вместе с публикацией
      const length = state.endAt - (state.publishAt || Date.now()); state.publishAt = to; state.endAt = x.roundMin(new Date((to ? to.getTime() : Date.now()) + Math.max(length, 6e4)));
      if (!to) state.repeat = ""; draw(); changed();
    };
    bindChips(sh.el, "when", (v) => move(v === "later" ? state.publishAt || nextHour(24) : null));
    at.addEventListener("change", () => { const d = new Date(at.value); if (!isNaN(d)) move(x.roundMin(d)); });
    bindChips(sh.el, "repeat", (v) => { if (v && !sub) { x.haptic("warning"); $("[data-rep]", sh.el).hidden = false; return false; } state.repeat = v; draw(); changed(); });
    draw();
  }

  // ---------------------------------------------------------------- золотой пост
  function buttonSheet(go, changed) {
    const sh = sheet(S.btn, "", `<label class="opt-field"><span>${esc(S.btn_text)}</span><input class="field" maxlength="24" data-text placeholder="${esc(S.btn_ph)}" autocomplete="off" value="${esc(go.bt)}"></label>
      <div class="opt-field"><span>${esc(S.btn_color)}</span><div class="dots" role="radiogroup">${Object.entries(S.colors).map(([k, n]) => `<button type="button" role="radio" class="dot-${k || "none"}" data-bs="${k}" aria-label="${esc(n)}" aria-checked="${k === go.bs}"></button>`).join("")}</div></div>
      <div class="post-btn sheet-btn" data-show></div>`);
    const show = () => { const el = $("[data-show]", sh.el); el.textContent = `${go.bt.trim() || S.btn_ph} (0)`; el.dataset.style = go.bs; };
    $("[data-text]", sh.el).addEventListener("input", (e) => { go.bt = e.target.value; show(); changed(); });
    sh.el.querySelectorAll("[data-bs]").forEach((b) => b.addEventListener("click", () => {
      go.bs = b.dataset.bs; x.haptic("select"); sh.el.querySelectorAll("[data-bs]").forEach((o) => o.setAttribute("aria-checked", o === b)); show(); changed();
    }));
    show();
  }
  function remindSheet(go, fits, changed) {
    const sh = sheet(S.remind_t, S.rm_hint, chips("remind", S.reminds, go.rm));
    sh.el.querySelectorAll("[data-v]").forEach((b) => { b.disabled = !fits(Number(b.dataset.v)); });
    bindChips(sh.el, "remind", (v) => { go.rm = Number(v); changed(); });
  }
  const letters = (text) => (text.match(/[\p{L}\p{N}]/gu) || []).length;
  function wordSheet(go, changed) {
    const sh = sheet(S.word, S.w_hint, `<label class="opt-field"><span>${esc(S.word)}</span><input class="field" maxlength="32" data-word placeholder="${esc(S.w_ph)}" autocomplete="off" autocapitalize="off" value="${esc(go.kw)}"></label>
      <label class="opt-field"><span>${esc(S.w_where)}</span><input class="field" maxlength="100" data-hint placeholder="${esc(S.w_where_ph)}" autocomplete="off" value="${esc(go.kh)}"></label><p class="hint bad" hidden>${esc(S.w_bad)}</p>`,
      () => { const bad = go.kw.trim() && letters(go.kw) < 2; $(".bad", sh.el).hidden = !bad; if (bad) x.haptic("error"); return !bad; });
    $("[data-word]", sh.el).addEventListener("input", (e) => { go.kw = e.target.value; changed(); });
    $("[data-hint]", sh.el).addEventListener("input", (e) => { go.kh = e.target.value; changed(); });
  }
  const codeList = (text) => text.split("\n").map((v) => v.trim()).filter(Boolean);
  // save — если розыгрыш уже создан: коды уходят на сервер по кнопке «Готово».
  function codesSheet(list, winners, changed, save) {
    let codes = [...list];
    const sh = sheet(S.codes, S.cs_hint, `<textarea class="field codes" rows="5" placeholder="${esc(S.cs_ph)}" spellcheck="false" autocapitalize="off">${esc(codes.join("\n"))}</textarea><p class="hint" data-n></p>`,
      () => { if (!save) return true; save(codes.slice(0, winners)).then(sh.close).catch((e) => x.alertBox(e.message)); return false; });
    const area = $("textarea", sh.el), note = $("[data-n]", sh.el);
    const count = () => { codes = codeList(area.value); note.textContent = codes.length > winners ? S.cs_many(winners) : S.cs_n(codes.length, winners); area.style.height = "auto"; area.style.height = Math.max(120, area.scrollHeight + 2) + "px"; };
    area.addEventListener("input", () => { count(); if (changed) changed(codes.slice(0, winners)); }); count();
  }

  const defaults = () => ({ bt: "", bs: "", rm: 60, fr: true, kw: "", kh: "", cs: [] });
  // Золотые настройки списком: видно всё сразу, а подробности — в шторках.
  function drawGolden(box, state, changed) {
    const go = state.go, hours = (state.endAt - (state.publishAt || Date.now())) / 36e5, fits = (rm) => !rm || hours * 60 > rm * 1.2;
    if (!fits(go.rm)) go.rm = 0;
    if (go.cs.length > state.winners) go.cs = go.cs.slice(0, state.winners);
    const color = go.bs ? `<i class="dot-mini dot-${go.bs}"></i>` : "";
    box.innerHTML = `<div class="gold-opts">${x.decor("drips")}<h2>${esc(S.golden)}</h2>
      ${row("btn", ICON.edit, S.btn, value(go.bt.trim() || S.btn_ph, color))}${row("remind", ICON.bell, S.remind, value(S.reminds[go.rm]))}
      ${row("word", ICON.key, S.word, value(go.kw.trim() || S.none))}${row("codes", ICON.gift, S.codes, value(go.cs.length ? S.cs_n(go.cs.length, state.winners) : S.none))}
      ${toggle("friends", ICON.ticket, S.friends, S.friends_t, go.fr)}</div>`;
    const on = (id, fn) => $(`[data-opt="${id}"]`, box).addEventListener("click", () => { x.haptic(); fn(); });
    on("btn", () => buttonSheet(go, changed)); on("remind", () => remindSheet(go, fits, changed)); on("word", () => wordSheet(go, changed));
    on("codes", () => codesSheet(go.cs, state.winners, (codes) => { go.cs = codes; changed(); })); on("friends", () => { go.fr = !go.fr; changed(); });
  }

  return { S, row, value, toggle, chips, bindChips, sheet, fmtPost, cityOf, local, tidy, prizeLines, prizesSheet, zoneSheet, claimSheet, planSheet, codesSheet, codeList, drawGolden, defaults, letters, MEDALS };
};
