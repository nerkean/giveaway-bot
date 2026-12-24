/* Панель владельца бота: цифры, проверка афиши, оплаты с возвратом и ошибки. Видна только администраторам.
   Подключается до app.js; помощники приходят в x. */
window.KlyaksaAdmin = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG, api } = x;
  const RU = LANG === "ru", loc = RU ? "ru-RU" : "en-GB";
  const T = RU ? {
    title: "Панель", tabs: { main: "Обзор", review: "Афиша", pays: "Оплаты", errors: "Ошибки" }, up: (t) => `Работает без перезапуска ${t}`,
    month: "Звёзд за месяц", total: (a, b) => `Всего ${a}${b ? `, возвращено ${b}` : ""}`, people: "Люди", gws: "Розыгрыши", joins: "Участия", subs: "Подписки", week: (v) => `+${v} за неделю`, now: (a, b) => `идут ${a}${b ? `, ждут ${b}` : ""}`, credits: (v, b) => [b ? `из них ${b} со своим цветом` : "", v ? `ещё ${v} ${x.plural(v, "золотой пост", "золотых поста", "золотых постов")} в запасе` : ""].filter(Boolean).join(", ") || "активны сейчас",
    balance: "На балансе бота", owed: (v) => `Из них ${v} ⭐ ждут победителей: это оплаченные подарки, их не выводи.`, free: "Подарков в пути нет.", gifts: "Подарки Telegram для всех", gifts_off: "Пока их видишь только ты. Проверь на самом дешёвом, потом включи", gifts_on: "Любой организатор может разыграть подарок", gifts_ask: "Включить подарки для всех организаторов? Сначала стоит самому провести розыгрыш с подарком за 15 ⭐ и забрать его.", gifts_done: ["Снова вижу только я и ты", "Подарки доступны всем"],
    chart: "Последние 30 дней", series: { stars: "Звёзды", people: "Новые люди", joins: "Участия" }, sum: (v, name) => `${name}: ${v} за 30 дней`, on: (d, v) => `${d}: ${v}`,
    path: "Где останавливаются", path_p: { week: "7 дней", month: "30 дней", all: "Всё время" }, path_s: ["Пришли", "Подключили канал", "Открыли создание", "Увидели готовый пост", "Опубликовали", "Вернулись за вторым"],
    path_l: ["пришли, но не подключили канал", "подключили канал, но не начали создавать", "начали, но не дошли до готового поста", "увидели пост, но не опубликовали", "провели один розыгрыш и пока не вернулись"], path_say: (what, n, all) => `Больше всего теряем здесь: ${what}. Таких ${n} из ${all}.`, path_few: "Пока мало людей для выводов. Хватит десяти.", path_all: "Все, кто пришёл, дошли до конца. Мур!", path_note: "Без тебя и тех, кто только участвует.",
    from_phone: "с телефона", review_none: "Проверять нечего. Мур!", reports: (v) => `${v} ${x.plural(v, "жалоба", "жалобы", "жалоб")}`, reasons: { scam: "обман", prize: "не отдал приз", other: "другое" }, pending: "просится в афишу", shown: "сейчас в афише", owner: "Организатор", post: "Открыть пост", yes: "В афишу", keep: "Оставить", no: "Отклонить", drop: "Убрать", decided: ["Отклонила", "Теперь в афише"],
    pay_none: "Оплат пока не было.", kinds: { post: "Золотой пост", sub: "Золотой месяц", brand: "Свои чернила", gifts: "Подарки" }, present: "подарок", status: { paid: "ждёт", held: "проверяю", used: "использован", refunded: "возвращён" }, refund: "Вернуть", refund_ask: (s, who) => `Вернуть ${s} ⭐ для ${who}? Подписка при этом сразу закончится.`, refunded: "Звёзды вернула", more: "Показать ещё",
    err_none: "Ошибок нет. Можно поспать.", err_t: "Одинаковые ошибки собраны вместе. Токенов и паролей в тексте нет: его можно смело переслать разработчику.", clear: "Очистить", clear_ask: "Стереть список ошибок?", copy: "Скопировать", copied: "Скопировала", times: (v) => `${v} ${x.plural(v, "раз", "раза", "раз")}`, ago: ["мин", "ч", "д"],
  } : {
    title: "Panel", tabs: { main: "Overview", review: "Directory", pays: "Payments", errors: "Errors" }, up: (t) => `Running without a restart for ${t}`,
    month: "Stars this month", total: (a, b) => `${a} in total${b ? `, ${b} refunded` : ""}`, people: "People", gws: "Giveaways", joins: "Entries", subs: "Subscriptions", week: (v) => `+${v} this week`, now: (a, b) => `${a} running${b ? `, ${b} scheduled` : ""}`, credits: (v, b) => [b ? `${b} with their own colour` : "", v ? `plus ${v} unused golden posts` : ""].filter(Boolean).join(", ") || "active now",
    balance: "On the bot's balance", owed: (v) => `${v} ⭐ of it is waiting for winners: these are prepaid gifts, don't withdraw them.`, free: "No gifts on the way.", gifts: "Telegram gifts for everyone", gifts_off: "Only you can see them for now. Try the cheapest one first, then turn them on", gifts_on: "Any organizer can give away a gift", gifts_ask: "Turn gifts on for all organizers? It's worth running a giveaway with a 15 ⭐ gift yourself first and claiming it.", gifts_done: ["Only you and I can see them again", "Everyone can use gifts"],
    chart: "Last 30 days", series: { stars: "Stars", people: "New people", joins: "Entries" }, sum: (v, name) => `${name}: ${v} in 30 days`, on: (d, v) => `${d}: ${v}`,
    path: "Where people stop", path_p: { week: "7 days", month: "30 days", all: "All time" }, path_s: ["Came", "Connected a channel", "Opened the form", "Saw the finished post", "Published", "Came back for a second"],
    path_l: ["came but didn't connect a channel", "connected a channel but didn't start creating", "started but didn't get to the finished post", "saw the post but didn't publish it", "ran one giveaway and haven't come back yet"], path_say: (what, n, all) => `The biggest loss is here: ${what}. That's ${n} of ${all}.`, path_few: "Not enough people for conclusions yet. Ten will do.", path_all: "Everyone who came made it to the end. Purr!", path_note: "Without you and those who only take part.",
    from_phone: "from a phone", review_none: "Nothing to review. Purr!", reports: (v) => `${v} report${v === 1 ? "" : "s"}`, reasons: { scam: "scam", prize: "prize not handed over", other: "other" }, pending: "wants to be listed", shown: "listed now", owner: "Organizer", post: "Open post", yes: "Approve", keep: "Keep", no: "Reject", drop: "Remove", decided: ["Rejected", "Now listed"],
    pay_none: "No payments yet.", kinds: { post: "Golden post", sub: "Golden month", brand: "Own ink", gifts: "Gifts" }, present: "present", status: { paid: "waiting", held: "checking", used: "used", refunded: "refunded" }, refund: "Refund", refund_ask: (s, who) => `Refund ${s} ⭐ to ${who}? A subscription ends right away.`, refunded: "Stars refunded", more: "Show more",
    err_none: "No errors. Time for a nap.", err_t: "Identical errors are grouped. There are no tokens or passwords in the text, so you can safely forward it to a developer.", clear: "Clear", clear_ask: "Erase the list of errors?", copy: "Copy", copied: "Copied", times: (v) => `${v} time${v === 1 ? "" : "s"}`, ago: ["min", "h", "d"],
  };
  const num = (v) => Number(v).toLocaleString(loc);
  const day = (iso) => new Date(iso).toLocaleDateString(loc, { day: "numeric", month: "short" });
  const since = (iso) => { const m = Math.max(1, Math.round((Date.now() - new Date(iso)) / 6e4)); return m < 90 ? `${m} ${T.ago[0]}` : m < 2880 ? `${Math.round(m / 60)} ${T.ago[1]}` : `${Math.round(m / 1440)} ${T.ago[2]}`; };
  const who = (p) => (p.username ? `@${p.username}` : p.name || `ID ${p.user_id || p.id}`);

  async function page(first) {
    const el = x.mount(`<h1 class="pagetitle">${esc(T.title)}${decor("stroke")}</h1><div class="tabs" role="tablist" id="tabs"></div><div id="pane"><div class="skel"></div><div class="skel"></div></div>`);
    let tab = T.tabs[first] ? first : "main", data = null;
    const pane = $("#pane", el);
    const drawTabs = () => {
      const counts = { review: data && data.review, errors: data && data.errors };
      $("#tabs", el).innerHTML = Object.entries(T.tabs).map(([k, t]) => `<button type="button" class="tab ${k === tab ? "on" : ""}" role="tab" aria-selected="${k === tab}" data-tab="${k}">${esc(t)}<span class="n">${counts[k] || ""}</span></button>`).join("");
      el.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; x.haptic("select"); drawTabs(); show(); }));
      const on = $(".tab.on", el); if (on) on.scrollIntoView({ block: "nearest", inline: "center" });
    };
    const refresh = async () => { data = await api("GET", `/api/admin?tz=${new Date().getTimezoneOffset()}`); if (el.isConnected) drawTabs(); };
    async function show() {
      const now = tab; pane.innerHTML = `<div class="skel"></div>`;
      try { await { main, review, pays, errors }[now](() => tab === now && el.isConnected); } catch (e) { pane.innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; }
    }

    // ---------------------------------------------------------------- обзор
    let series = "stars", period = "month";
    async function main(alive) {
      await refresh();
      if (!alive()) return;
      const tile = (title, value, note) => `<div class="stat"><span>${esc(title)}</span><b>${num(value)}</b><small>${esc(note)}</small></div>`;
      pane.innerHTML = `<div class="ink hero panel-hero">${decor("splat2")}<span class="hero-kick">${esc(T.month)}</span><span class="hero-time">${num(data.stars.month)} ⭐</span><span class="hero-foot"><span>${esc(T.total(num(data.stars.total), data.stars.refunded ? num(data.stars.refunded) : 0))}</span></span>${decor("drips")}</div>
        <div class="stats section">${tile(T.people, data.people.total, T.week(data.people.week))}${tile(T.gws, data.giveaways.total, T.now(data.giveaways.active, data.giveaways.scheduled))}
          ${tile(T.joins, data.joins.total, T.week(data.joins.week))}${tile(T.subs, data.golden.subs, T.credits(data.golden.credits, data.golden.brand))}</div>
        <div class="section">${x.heading(T.path)}<div class="card pad"><div class="chips" role="radiogroup" id="pathWhen"></div><p class="days-say" id="pathSay" aria-live="polite"></p><div class="lanes" id="lanes"></div><p class="hint">${esc(T.path_note)}</p></div></div>
        ${data.balance === null ? "" : `<div class="card pad section balance ${data.owed > data.balance ? "bad" : ""}"><span>${esc(T.balance)}</span><b>${num(data.balance)} ⭐</b><small>${esc(data.owed ? T.owed(num(data.owed)) : T.free)}</small></div>`}
        ${data.gifts.ready ? `<div class="opts section">${x.SETUP.toggle("gifts", ICON.gift, T.gifts, data.gifts.open ? T.gifts_on : T.gifts_off, data.gifts.open)}</div>` : ""}
        <div class="section">${x.heading(T.chart)}<div class="card pad"><div class="chips" role="radiogroup" id="series"></div><p class="days-say" id="daysSay" aria-live="polite"></p><div class="days" id="days"></div><div class="days-axis"><span>${esc(day(data.days[0]))}</span><span>${esc(day(data.days[15]))}</span><span>${esc(day(data.days[29]))}</span></div></div></div>
        <p class="hint center">${esc(T.up(since(data.started)))}</p>`;
      drawSeries(); drawPath();
      const gifts = $('[data-opt="gifts"]', pane);
      if (gifts) gifts.addEventListener("click", async () => {
        const on = !data.gifts.open; x.haptic();
        if (on && !(await x.confirmBox(T.gifts_ask))) return;
        try { await api("POST", "/api/admin/gifts", { on }); x.haptic("success"); x.toast(T.gifts_done[on ? 1 : 0]); await show(); } catch (e) { x.haptic("error"); x.failBox(e); }
      });
    }
    // Путь организатора: полосы сужаются от шага к шагу, а самую большую потерю называем словами.
    function drawPath() {
      const steps = data.path[period], came = steps[0], gone = steps.slice(1).map((n, i) => steps[i] - n);
      // За вторым розыгрышем возвращаются не сразу, поэтому про последний шаг говорим, только если до него дошли все.
      const early = Math.max(...gone.slice(0, 4)), worst = early ? gone.indexOf(early) : 4;
      $("#pathWhen", el).innerHTML = Object.entries(T.path_p).map(([k, t]) => `<button type="button" role="radio" class="chip ${k === period ? "on" : ""}" aria-checked="${k === period}" data-when="${k}">${esc(t)}</button>`).join("");
      el.querySelectorAll("[data-when]").forEach((b) => b.addEventListener("click", () => { period = b.dataset.when; x.haptic("select"); drawPath(); }));
      $("#pathSay", el).textContent = came < 10 ? T.path_few : gone[worst] ? T.path_say(T.path_l[worst], num(gone[worst]), num(steps[worst])) : T.path_all;
      $("#lanes", el).innerHTML = steps.map((n, i) => `<div class="lane ${came >= 10 && i === worst + 1 && gone[worst] ? "bad" : ""}"><span>${esc(T.path_s[i])}</span><b>${num(n)}</b><em>${i && steps[i - 1] ? `${Math.round(n / steps[i - 1] * 100)}%` : ""}</em><i><i style="width:${came ? Math.max(n ? 2 : 0, n / came * 100) : 0}%"></i></i></div>`).join("");
    }
    function drawSeries() {
      const values = data.series[series], top = Math.max(1, ...values), total = values.reduce((a, b) => a + b, 0), say = $("#daysSay", el), days = $("#days", el);
      $("#series", el).innerHTML = Object.entries(T.series).map(([k, t]) => `<button type="button" role="radio" class="chip ${k === series ? "on" : ""}" aria-checked="${k === series}" data-s="${k}">${esc(t)}</button>`).join("");
      el.querySelectorAll("[data-s]").forEach((b) => b.addEventListener("click", () => { series = b.dataset.s; x.haptic("select"); drawSeries(); }));
      const rest = () => { say.textContent = T.sum(num(total), T.series[series]); days.querySelectorAll("button").forEach((b) => b.classList.remove("on")); };
      days.innerHTML = values.map((v, i) => `<button type="button" aria-label="${esc(T.on(day(data.days[i]), num(v)))}" data-i="${i}"><i style="height:${v ? Math.max(4, Math.round(v / top * 96)) : 2}px"></i></button>`).join("");
      const pick = (b) => { say.textContent = T.on(day(data.days[b.dataset.i]), num(values[b.dataset.i])); days.querySelectorAll("button").forEach((o) => o.classList.toggle("on", o === b)); };
      days.querySelectorAll("button").forEach((b) => {
        b.addEventListener("click", () => { if (b.classList.contains("on") && b.dataset.held) { delete b.dataset.held; rest(); return; } days.querySelectorAll("button").forEach((o) => delete o.dataset.held); b.dataset.held = 1; x.haptic("select"); pick(b); });
        b.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") pick(b); });
      });
      days.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") rest(); });
      rest();
    }

    // ---------------------------------------------------------------- афиша: просьбы и жалобы
    async function review(alive) {
      const items = await api("GET", "/api/admin/review");
      if (!alive()) return;
      pane.innerHTML = items.length ? items.map((g) => {
        const reports = Object.entries(g.reports), shown = g.listed === "approved";
        return `<div class="card review section"><div class="review-head"><b>${esc(g.channel)}</b><span class="pill ${shown ? "live" : "off"}">${esc(shown ? T.shown : T.pending)}</span></div>
          <div class="review-text">${x.renderUserHtml(g.text)}</div>
          ${reports.length ? `<p class="review-bad">${ICON.flag}${esc(T.reports(reports.reduce((sum, r) => sum + r[1], 0)))}: ${esc(reports.map(([k, v]) => `${T.reasons[k]} ${v}`).join(", "))}</p>` : ""}
          <p class="hint">${esc(T.owner)}: ${esc(who(g.owner))}. ${esc(x.AFISHA.trustText(g.trust))}. ${g.participants} ${esc(x.L.people(g.participants))}.</p>
          <div class="review-acts"><button type="button" class="btn sm ghost" data-post="${esc(g.post_url)}">${esc(T.post)}</button><button type="button" class="btn sm danger" data-no="${g.id}">${esc(shown ? T.drop : T.no)}</button><button type="button" class="btn sm" data-yes="${g.id}">${esc(shown ? T.keep : T.yes)}</button></div></div>`;
      }).join("") : `<div class="nothing small">${decor("paw")}<b>${esc(T.review_none)}</b></div>`;
      pane.querySelectorAll("[data-post]").forEach((b) => b.addEventListener("click", () => x.openTg(b.dataset.post)));
      pane.querySelectorAll("[data-yes], [data-no]").forEach((b) => b.addEventListener("click", async () => {
        const ok = "yes" in b.dataset; b.disabled = true;
        try { await api("POST", `/api/admin/review/${b.dataset.yes || b.dataset.no}`, { ok }); x.haptic("success"); x.toast(T.decided[ok ? 1 : 0]); } catch (e) { x.failBox(e); }
        x.API.me.to_review = Math.max(0, (x.API.me.to_review || 1) - 1); await refresh().catch(() => {}); show();
      }));
    }

    // ---------------------------------------------------------------- оплаты
    async function pays(alive) {
      let items = [], total = 0;
      async function more() {
        const next = await api("GET", `/api/admin/payments?offset=${items.length}`);
        if (!alive()) return;
        items = items.concat(next.items); total = next.total; draw();
      }
      function draw() {
        pane.innerHTML = items.length ? `<div class="card">${items.map((p, i) => `<div class="row pay"><div class="title">${esc(who(p))}<small>${esc(T.kinds[p.kind])} · ${esc(x.fmtShort(new Date(p.date)))}${["post", "gifts"].includes(p.kind) || p.status === "refunded" ? ` · ${esc(T.status[p.status])}` : ""}</small></div><b>${p.stars ? `${num(p.stars)} ⭐` : esc(T.present)}</b>${p.status === "refunded" || !p.stars ? "" : `<button type="button" class="btn sm ghost" data-refund="${i}">${esc(T.refund)}</button>`}</div>`).join("")}</div>
          ${items.length < total ? `<button type="button" class="btn ghost block" id="morePays">${esc(T.more)}</button>` : ""}` : `<div class="nothing small">${decor("paw")}<b>${esc(T.pay_none)}</b></div>`;
        const next = $("#morePays", pane); if (next) next.addEventListener("click", () => { next.disabled = true; more().catch((e) => x.failBox(e)); });
        pane.querySelectorAll("[data-refund]").forEach((b) => b.addEventListener("click", async () => {
          const p = items[b.dataset.refund];
          if (!(await x.confirmBox(T.refund_ask(p.stars, who(p))))) return;
          b.disabled = true;
          try { await api("POST", `/api/admin/payments/${p.id}/refund`); p.status = "refunded"; x.haptic("success"); x.toast(T.refunded); draw(); } catch (e) { b.disabled = false; x.haptic("error"); x.failBox(e); }
        }));
      }
      await more();
    }

    // ---------------------------------------------------------------- ошибки
    async function errors(alive) {
      const items = await api("GET", "/api/admin/errors");
      if (!alive()) return;
      pane.innerHTML = items.length ? `<p class="hint" style="margin:0 0 14px">${esc(T.err_t)}</p>${items.map((e, i) => `<details class="card oops"><summary><span><b>${esc(e.text.split("\n")[0].slice(0, 160))}</b><small>${esc(e.source.startsWith("app:") ? `${x.CARE.name(e.source.slice(4))}, ${T.from_phone}` : e.source)} · ${esc(T.times(e.count))} · ${esc(x.fmtShort(new Date(e.last_at)))}</small></span>${ICON.plus}</summary><pre>${esc(e.text)}</pre><button type="button" class="btn sm ghost" data-copy="${i}">${esc(T.copy)}</button></details>`).join("")}
        <button type="button" class="btn ghost block" id="clear">${esc(T.clear)}</button>` : `<div class="nothing small">${decor("paw")}<b>${esc(T.err_none)}</b></div>`;
      pane.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", async () => { try { await navigator.clipboard.writeText(`${items[b.dataset.copy].source}\n${items[b.dataset.copy].text}`); x.toast(T.copied); } catch (e) {} }));
      const clear = $("#clear", pane);
      if (clear) clear.addEventListener("click", async () => { if (!(await x.confirmBox(T.clear_ask))) return; try { await api("DELETE", "/api/admin/errors"); x.haptic("warning"); await refresh(); show(); } catch (e) { x.failBox(e); } });
    }

    drawTabs(); show();
    if (tab !== "main") refresh().catch(() => {});
  }
  return { page };
};
