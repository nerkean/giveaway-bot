/* Афиша, приз победителя, репутация организатора, жалобы и картинка с итогами.
   Подключается до app.js; помощники приходят в x. */
window.KlyaksaAfisha = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG, API, api } = x;
  const RU = LANG === "ru", n = (v, a, b, c) => x.plural(v, a, b, c);
  const A = RU ? {
    title: "Афиша", say: (k) => (k ? `${k} ${n(k, "розыгрыш идёт", "розыгрыша идут", "розыгрышей идут")} прямо сейчас` : "Пока пусто, загляни позже"), sorts: { soon: "Скоро итоги", fresh: "Новые", top: "Популярные" },
    checked: "Каждый розыгрыш здесь посмотрел модератор. За приз отвечает организатор.", empty: "Афиша пока пустая", empty_t: "Стань первым: создай розыгрыш и включи «Показать в афише».", create: "Создать розыгрыш", joined: "ты участвуешь", golden: "золотой", share: "Поделиться афишей", share_text: "Розыгрыши, которые идут прямо сейчас",
    more: "Ещё розыгрыши", more_t: "Загляни в афишу, пока ждёшь итогов", more_done: "Посмотри, что разыгрывают сейчас",
    newbie: "Первый розыгрыш организатора", held: (k) => `Провёл ${k} ${n(k, "розыгрыш", "розыгрыша", "розыгрышей")}`, got: (a, b) => `вручение подтвердили ${a} из ${b}`, none: "подтверждений пока нет",
    prize: "Твой приз", place: (k) => `${k} место`, take: "Забираю!", take_t: "Нажми «Забираю!», и приз останется за тобой.", until: (d) => `Успей до ${d}: потом приз перейдёт следующему.`, taken: "Приз твой! Организатор уже знает, что ты на связи.", wait: "Организатор скоро напишет. Можешь написать ему и сам: канал — в посте.",
    code: "Это твой код, его видишь только ты. Нажми, чтобы скопировать.", copied: "Скопировала", ask: "Приз уже у тебя?", ask_t: "По таким ответам люди решают, верить ли организатору.", yes: "Да, получил", no: "Не пришёл", yes_done: "Записала: приз у тебя. Мур!", no_done: "Напомнила организатору. Когда приз придёт, отметь это здесь.", came: "Приз пришёл", brag: "Похвастаться в сторис", brag_text: "Я победил!",
    word: "Кодовое слово", word_ph: "Впиши слово", word_hint: (h) => h || "Ищи его в публикациях канала",
    report: "Пожаловаться на розыгрыш", report_t: "Что не так? Жалобу увидит модератор, организатор о ней не узнает.", reasons: { scam: "Похоже на обман", prize: "Раньше не отдал приз", other: "Другое" },
  } : {
    title: "Directory", say: (k) => (k ? `${k} giveaway${k === 1 ? "" : "s"} running right now` : "Empty for now, come back later"), sorts: { soon: "Ending soon", fresh: "New", top: "Popular" },
    checked: "A moderator has looked at every giveaway here. The organizer is responsible for the prize.", empty: "Nothing here yet", empty_t: "Be the first: create a giveaway and turn on “Show in the directory”.", create: "Create a giveaway", joined: "you're in", golden: "golden", share: "Share the directory", share_text: "Giveaways running right now",
    more: "More giveaways", more_t: "Have a look at the directory while you wait", more_done: "See what's running right now",
    newbie: "The organizer's first giveaway", held: (k) => `Ran ${k} giveaway${k === 1 ? "" : "s"}`, got: (a, b) => `${a} of ${b} winners confirmed the prize`, none: "no confirmations yet",
    prize: "Your prize", place: (k) => `Place ${k}`, take: "It's mine!", take_t: "Tap “It's mine!” to keep the prize.", until: (d) => `Hurry until ${d}: after that it goes to the next one.`, taken: "The prize is yours! The organizer knows you're here.", wait: "The organizer will write soon. You can write first: the channel is in the post.",
    code: "This is your code, only you can see it. Tap to copy.", copied: "Copied", ask: "Do you have the prize yet?", ask_t: "Answers like this help people decide whether to trust the organizer.", yes: "Yes, I got it", no: "It never came", yes_done: "Noted: you have the prize. Purr!", no_done: "I've reminded the organizer. When it arrives, mark it here.", came: "It arrived", brag: "Share to stories", brag_text: "I won!",
    word: "Code word", word_ph: "Enter the word", word_hint: (h) => h || "Look for it in the channel's posts",
    report: "Report this giveaway", report_t: "What's wrong? The moderator will see it, the organizer won't know.", reasons: { scam: "Looks like a scam", prize: "Didn't hand over a prize before", other: "Something else" },
  };

  // ---------------------------------------------------------------- репутация
  // Только факты: сколько провёл и сколько победителей подтвердили приз.
  const trustText = (t) => (!t || !t.held ? A.newbie : `${A.held(t.held)}, ${t.prizes ? A.got(t.got, t.prizes) : A.none}`);
  const trustMark = (t) => (t && t.held && t.prizes && t.got / t.prizes >= 0.8 ? ICON.shield : t && t.held ? ICON.flag : ICON.star);

  // ---------------------------------------------------------------- плакат
  const poster = (g, i = 1) => `<a class="poster ${g.golden ? "golden" : i % 3 === 0 ? "dark" : ""}" href="#/j/${esc(g.code)}">${decor("splat2")}
      <span class="poster-chan"><i class="avatar fill">${x.initial(g.channel)}</i><b>${esc(g.channel)}</b>${g.golden ? `<i class="tag">${esc(A.golden)}</i>` : ""}</span>
      <span class="poster-title">${esc(g.title) || "—"}</span>
      ${g.trust ? `<span class="poster-trust">${trustMark(g.trust)}<span>${esc(trustText(g.trust))}</span></span>` : ""}
      <span class="poster-foot"><span>${g.joined ? `${ICON.check}${esc(A.joined)}` : `<b>${g.participants}</b> ${esc(x.L.people(g.participants))}`}</span><span>${ICON.clock}${x.timer(g.end_at)}</span></span></a>`;

  async function page() {
    const el = x.mount(`<div class="bg" aria-hidden="true">${decor("splat")}</div><header class="scene"><div class="scene-txt"><div class="scene-kick">${esc(A.title)}</div><div class="scene-say" id="say" aria-live="polite"></div></div><div id="cat"></div></header>
      <div id="list"><div class="skel"></div><div class="skel"></div></div>`);
    const cat = x.klyaksa(); $("#cat", el).appendChild(cat); cat.setMood("wave");
    let items = [], sort = "soon";
    const order = { soon: (a, b) => new Date(a.end_at) - new Date(b.end_at), fresh: (a, b) => new Date(b.created_at) - new Date(a.created_at), top: (a, b) => b.participants - a.participants };
    function draw() {
      const list = [...items].sort((a, b) => b.golden - a.golden || order[sort](a, b)); // золотые всегда выше и помечены
      const sorts = list.length > 3 ? `<div class="chips sorts" role="radiogroup">${Object.entries(A.sorts).map(([k, t]) => `<button type="button" class="chip ${k === sort ? "on" : ""}" role="radio" aria-checked="${k === sort}" data-sort="${k}">${esc(t)}</button>`).join("")}</div>` : "";
      $("#list", el).innerHTML = list.length ? `${sorts}<div class="posters">${list.map(poster).join("")}</div><p class="hint center">${esc(A.checked)}</p><button type="button" class="btn ghost block" id="share">${esc(A.share)}</button>`
        : `<div class="nothing">${decor("splat2")}<b>${esc(A.empty)}</b><p>${esc(A.empty_t)}</p><a class="btn" href="#/new">${esc(A.create)}</a></div>`;
      el.querySelectorAll("[data-sort]").forEach((b) => b.addEventListener("click", () => { sort = b.dataset.sort; x.haptic("select"); draw(); }));
      const share = $("#share", el);
      if (share) share.addEventListener("click", () => { x.haptic(); x.openTg(`https://t.me/share/url?url=${encodeURIComponent(`https://t.me/${API.me.bot}?start=afisha`)}&text=${encodeURIComponent(A.share_text)}`); });
    }
    async function load() {
      const fresh = await api("GET", "/api/afisha");
      if (JSON.stringify(fresh) === JSON.stringify(items) && items.length) return;
      items = fresh; cat.setMood(items.length ? "hero" : "sad", $("#say", el), A.say(items.length)); draw();
    }
    await load().catch((e) => { $("#list", el).innerHTML = `<div class="errors">${esc(e.message)}</div>`; cat.setMood("sad"); });
    x.tick(el); x.every(30000, () => load().catch(() => {}));
  }

  // ---------------------------------------------------------------- приз победителя (страница участия)
  function prizeHtml(g) {
    const p = g.prize, waiting = p.claimable && !p.claimed;
    const place = g.winners_count > 1 && p.place ? `${x.SETUP.MEDALS[p.place - 1] || ""} ${A.place(p.place)}` : "";
    const main = waiting ? `<p>${esc(p.until ? A.until(x.fmtShort(new Date(p.until))) : A.take_t)}</p>${p.until ? `<div class="prize-left">${ICON.clock}${x.timer(p.until, true)}</div>` : ""}`
      : p.code ? `<button type="button" class="prize-code" id="prizeCode"><span class="mono">${esc(p.code)}</span>${ICON.copy}</button><p>${esc(A.code)}</p>` : `<p>${esc(p.claimed ? A.taken : A.wait)}</p>`;
    const delivery = waiting || p.code ? "" : p.delivery === "yes" ? `<p class="prize-note">${ICON.check}${esc(A.yes_done)}</p>`
      : `<div class="prize-ask"><b>${esc(p.delivery === "no" ? A.no_done : A.ask)}</b>${p.delivery === "no" ? "" : `<small>${esc(A.ask_t)}</small>`}<div><button type="button" class="btn sm" data-got="1">${esc(p.delivery === "no" ? A.came : A.yes)}</button>${p.delivery !== "no" && p.can_complain ? `<button type="button" class="btn sm ghost" data-got="0">${esc(A.no)}</button>` : ""}</div></div>`;
    return `<div class="prize section ${g.golden ? "golden" : ""} ${waiting ? "waiting" : ""}">${decor("crown")}<span class="prize-kick">${esc(A.prize)}${place ? ` · ${esc(place.trim())}` : ""}</span>${p.name ? `<b class="prize-name">${esc(p.name)}</b>` : ""}${main}${delivery}</div>
      ${g.card ? `<button type="button" class="proof brag" id="brag">${ICON.story}<span><b>${esc(A.brag)}</b><small>${esc(x.L.pic_text(g.channel))}</small></span>${ICON.next}</button>` : ""}`;
  }
  function bindPrize(el, g, url, reload) {
    const code = $("#prizeCode", el), brag = $("#brag", el);
    if (code) code.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(g.prize.code); } catch (e) { const r = document.createRange(); r.selectNodeContents($(".mono", code)); getSelection().removeAllRanges(); getSelection().addRange(r); try { document.execCommand("copy"); } catch (err) {} }
      x.haptic("success"); x.toast(A.copied);
    });
    if (brag) brag.addEventListener("click", () => toStory(g.card, A.brag_text));
    el.querySelectorAll("[data-got]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      try { await api("POST", `${url}/received`, { ok: b.dataset.got === "1" }); x.haptic("success"); if (b.dataset.got === "1") x.sound.play("meow", 0.5); await reload(); }
      catch (e) { b.disabled = false; x.alertBox(e.message); }
    }));
  }

  // ---------------------------------------------------------------- картинка с итогами
  const local = (card) => { try { return new URL(card).pathname; } catch (e) { return card; } }; // показываем со своего же сервера
  const pictureHtml = (card) => `<div class="picture section"><img src="${esc(local(card))}/post.jpg" alt="${esc(x.L.pic_text(""))}" loading="lazy" onerror="this.closest('.picture').hidden=true"><div class="pair"><button type="button" id="toStory">${ICON.story}<span>${esc(x.L.pic_story)}</span></button><button type="button" id="toChat">${ICON.send}<span>${esc(x.L.pic_chat)}</span></button></div></div>`;
  function toStory(card, text) {
    x.haptic();
    const { tg } = x;
    if (!(tg && x.inTelegram && tg.isVersionAtLeast && tg.isVersionAtLeast("7.8") && tg.shareToStory)) { x.alertBox(x.L.pic_old); return; }
    // Ссылку на истории Telegram разрешает только подписчикам Telegram Premium.
    const link = x.tgUser && x.tgUser.is_premium ? { widget_link: { url: `https://t.me/${API.me.bot}`, name: "Klyaksa" } } : {};
    try { tg.shareToStory(`${card}/story.jpg`, { text, ...link }); } catch (e) { x.alertBox(x.L.pic_old); }
  }
  function bindPicture(el, card, channel, send) {
    $("#toStory", el).addEventListener("click", () => toStory(card, x.L.pic_text(channel)));
    $("#toChat", el).addEventListener("click", async (e) => {
      const b = e.currentTarget; b.disabled = true;
      try { await send(); x.haptic("success"); x.toast(x.L.pic_sent); } catch (err) { x.haptic("error"); x.alertBox(err.message); }
      b.disabled = false;
    });
  }

  // ---------------------------------------------------------------- жалоба
  function reportSheet(url) {
    const sh = x.openSheet(`<h2>${esc(A.report)}</h2><p class="sheet-hint">${esc(A.report_t)}</p><div class="menu">${Object.entries(A.reasons).map(([k, t]) => `<button type="button" data-reason="${k}">${ICON.flag}<span>${esc(t)}</span></button>`).join("")}</div>`, A.report);
    sh.el.querySelectorAll("[data-reason]").forEach((b) => b.addEventListener("click", async () => {
      sh.close();
      try { const { message } = await api("POST", `${url}/report`, { reason: b.dataset.reason }); x.haptic("success"); x.toast(message); } catch (e) { x.alertBox(e.message); }
    }));
  }

  return { A, page, poster, trustText, trustMark, prizeHtml, bindPrize, pictureHtml, bindPicture, reportSheet };
};
