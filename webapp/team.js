/* Совместные розыгрыши: приглашение и статистика партнёра, сбор партнёров у организатора.
   Подключается до app.js; помощники приходят в x. */
window.KlyaksaTeam = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG, api, API } = x;
  const RU = LANG === "ru", n = (v, a, b, c) => x.plural(v, a, b, c);
  const C = RU ? {
    kick: "Совместный розыгрыш", say: (h) => `${h || "Организатор"} зовёт тебя в команду!`, say_in: "Ты в деле! Жду остальных.", say_run: "Вот кто к тебе пришёл", say_over: "Розыгрыш завершён. Вот что он принёс", say_own: "Это приглашение для партнёров. Отправь его!", say_full: "Все места уже заняты.",
    you: "твой канал", how: [["Твой канал станет условием", "Участвовать смогут только его подписчики"], ["Пост опубликую сама", "Такой же, как у всех, и тоже с кнопкой"], ["Видно, кто пришёл", "Покажу новых подписчиков и сколько осталось"]],
    pick: "Какой канал участвует", none: "Сначала подключи канал", none_t: "Это одно касание, права выдаст Telegram. Потом вернись сюда по той же ссылке.", connect: "Подключить канал", busy: "уже участвует", post: "Опубликовать пост у меня", post_t: "Выйдет одновременно с остальными. Если выключить, канал будет только в условиях",
    join: "Участвовать каналом", leave: "Выйти из розыгрыша", leave_ask: "Выйти из совместного розыгрыша? Вернуться можно по той же ссылке, пока он не вышел.", left: "Канал больше не участвует", what: "Что разыгрываем", ends: "Итоги", winners: "Победителей", with: "Уже в команде",
    came: "пришли из твоего поста", gained: "новых подписок", all: "участников всего", stay: "Остались через", days: { 1: "день", 7: "неделю", 30: "месяц" }, open_post: "Открыть мой пост", no_post: "Свой пост ты не публиковал, поэтому переходы из него не считаю.", stay_wait: "Через день после итогов покажу, сколько новых подписчиков осталось.", make: "Провести свой розыгрыш",
    g_kick: "Собираю партнёров", g_title: (k) => (k ? `${k} ${n(k, "канал", "канала", "каналов")} с нами` : "Пока никого"), g_say: "Зови партнёров, а потом жми «Выпустить».", g_new: "Готово! Теперь зови партнёров.", g_room: (k) => `Свободных мест: ${k}`, g_full: "Все места заняты", g_send: "Позвать партнёра", g_text: "Давай проведём розыгрыш вместе? Условия здесь:", g_go: "Выпустить", g_soon: "До итогов меньше пяти минут, люди не успеют вступить. Выбрать время попозже?", g_ask: "Опубликовать розыгрыш сразу во всех каналах? Состав потом не изменить.", g_ask_none: "Партнёров пока нет. Выпустить розыгрыш только у себя?", mine_post: "Пост у тебя опубликую сама, как только всё начнётся.", mine_nopost: "Твой канал будет в условиях, а пост у тебя не появится.", g_posts: "опубликую пост", g_noposts: "только в условиях", g_out: (t) => `Убрать «${t}» из розыгрыша?`, g_cancel: "Отменить сбор", g_cancel_ask: "Отменить розыгрыш? Партнёры больше не смогут присоединиться.", g_copy: "Скопировать ссылку", g_copied: "Ссылка скопирована", g_wait: "Сбор закроется сам через месяц.", g_more: "Больше мест — с золотым постом", kicked: "Убрала",
    s_title: "Партнёры", s_own: "Мой пост", s_came: "Пришли", s_new: "Подписались", s_none: "Как только кто-нибудь вступит, станет видно, из какого канала он пришёл.", tab: "Партнёр",
  } : {
    kick: "Joint giveaway", say: (h) => `${h || "An organizer"} wants you on the team!`, say_in: "You're in! Waiting for the rest.", say_run: "Here's who came to you", say_over: "The giveaway is over. Here's what it brought", say_own: "This is an invitation for partners. Send it!", say_full: "All the places are taken.",
    you: "your channel", how: [["Your channel becomes a condition", "Only its subscribers can take part"], ["I'll publish the post myself", "The same one, with its own button"], ["You see who came", "New subscribers and how many stayed"]],
    pick: "Which channel takes part", none: "Connect a channel first", none_t: "One tap, Telegram grants the rights. Then come back here with the same link.", connect: "Connect a channel", busy: "already in", post: "Publish the post in my channel", post_t: "It goes out together with the others. If off, the channel is only in the conditions",
    join: "Join with this channel", leave: "Leave the giveaway", leave_ask: "Leave the joint giveaway? You can come back with the same link until it's out.", left: "The channel is out", what: "What's up for grabs", ends: "Results", winners: "Winners", with: "Already on the team",
    came: "came from your post", gained: "new subscriptions", all: "participants in total", stay: "Stayed after", days: { 1: "a day", 7: "a week", 30: "a month" }, open_post: "Open my post", no_post: "You didn't publish the post, so I don't count visits from it.", stay_wait: "A day after the results I'll show how many new subscribers stayed.", make: "Run your own giveaway",
    g_kick: "Gathering partners", g_title: (k) => (k ? `${k} channel${k === 1 ? "" : "s"} in` : "Nobody yet"), g_say: "Invite partners, then tap “Publish”.", g_new: "Done! Now invite your partners.", g_room: (k) => `Places left: ${k}`, g_full: "All the places are taken", g_send: "Invite a partner", g_text: "Shall we run a giveaway together? Details here:", g_go: "Publish", g_soon: "The results are less than five minutes away, people won't have time to join. Pick a later time?", g_ask: "Publish the giveaway in all the channels now? The line-up can't be changed later.", g_ask_none: "No partners yet. Publish the giveaway in your channel only?", mine_post: "I'll publish the post in your channel as soon as it starts.", mine_nopost: "Your channel will be in the conditions, without a post.", g_posts: "gets the post", g_noposts: "conditions only", g_out: (t) => `Remove “${t}” from the giveaway?`, g_cancel: "Cancel the gathering", g_cancel_ask: "Cancel the giveaway? Partners won't be able to join any more.", g_copy: "Copy the link", g_copied: "Link copied", g_wait: "Gathering closes by itself after a month.", g_more: "More places come with a golden post", kicked: "Removed",
    s_title: "Partners", s_own: "My post", s_came: "Came", s_new: "Subscribed", s_none: "As soon as someone joins, you'll see which channel they came from.", tab: "Partner",
  };
  const blob = (title, cls = "") => `<i class="avatar fill ${cls}">${x.initial(title)}</i>`;
  // «Канал × канал × ?»: кто проводит розыгрыш вместе.
  const TIMES = '<em aria-hidden="true">×</em>';
  const crew = (names, seat) => `<div class="crew">${names.map((t, i) => `<span>${i ? TIMES : ""}${blob(t)}<b>${esc(t)}</b></span>`).join("")}${seat ? `<span class="seat">${TIMES}<i class="avatar">?</i><b>${esc(seat)}</b></span>` : ""}</div>`;
  const share = (link) => x.openTg(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(C.g_text)}`);

  // ================================================================ страница партнёра
  async function page(code) {
    const url = `/api/team/${code}`;
    const el = x.mount(`${x.inkSpot}${x.sceneHtml(esc(C.kick))}<div id="body"><div class="skel" style="height:180px"></div></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(), say = $("#say", el); $("#cat", el).appendChild(cat); cat.setMood("wave");
    let d, chosen = null, post = true, busy = false;
    const terms = () => `<div class="ticket section ${d.golden ? "golden" : ""}"><div class="ticket-body">${x.renderUserHtml(d.text)}</div>${d.prizes ? `<div class="ticket-prizes">${x.SETUP.prizeLines(d.prizes, d.winners_count).split("\n").map((v) => `<span>${v}</span>`).join("")}</div>` : ""}
      <div class="ticket-stub"><div class="team-terms"><div><span>${esc(C.winners)}</span><b>${d.winners_count}</b></div><div><span>${esc(C.ends)}</span><b>${esc(x.SETUP.fmtPost(new Date(d.end_at), d.tz))}</b></div></div></div></div>`;

    function draw() {
      const names = [d.channel, ...d.partners.filter((p) => !p.me).map((p) => p.title)], gathering = d.status === "gathering"; x.hideMain();
      if (d.me && !gathering) return results(names);
      if (d.me) {
        cat.setMood("win", say, C.say_in);
        $("#body", el).innerHTML = `<div class="ink crew-card section ${d.golden ? "golden" : ""}">${decor("splat2")}${crew([...names, d.me.title])}${decor("drips")}</div>
          <p class="team-note">${esc(d.me.post ? C.mine_post : C.mine_nopost)}</p>${terms()}<button type="button" class="quiet danger" id="leave">${esc(C.leave)}</button>`;
        $("#leave", el).addEventListener("click", async () => {
          if (!(await x.confirmBox(C.leave_ask))) return;
          try { await api("DELETE", url); x.haptic("warning"); x.toast(C.left); await load(); } catch (e) { x.alertBox(e.message); }
        });
        return undefined;
      }
      const free = d.channels.filter((c) => !c.busy), full = d.room <= 0 && !d.own;
      if (!free.some((c) => c.id === chosen)) chosen = free.length ? free[0].id : null;
      cat.setMood(full ? "sad" : "wave", say, d.own ? C.say_own : full ? C.say_full : C.say(d.host));
      const form = d.own || full ? "" : `<div class="section">${x.heading(C.pick)}${d.channels.length ? `<div class="chanpick" role="radiogroup">${d.channels.map((c) => `<button type="button" class="chan ${c.id === chosen ? "on" : ""}" role="radio" aria-checked="${c.id === chosen}" data-ch="${c.id}" ${c.busy ? "disabled" : ""}><div class="avatar${c.id === chosen ? " fill" : ""}">${x.initial(c.title)}</div><span>${esc(c.title)}${c.busy ? `<small>${esc(C.busy)}</small>` : ""}</span></button>`).join("")}</div>
          <div class="opts" style="margin-top:12px">${x.SETUP.toggle("post", ICON.send, C.post, C.post_t, post)}</div>` : `<div class="nothing small">${decor("paw")}<b>${esc(C.none)}</b><p>${esc(C.none_t)}</p></div>`}</div>`;
      $("#body", el).innerHTML = `<div class="ink crew-card section ${d.golden ? "golden" : ""}">${decor("splat2")}${crew(names, d.own || full ? "" : C.you)}${decor("drips")}</div>
        ${full ? "" : `<ol class="how-team">${C.how.map(([a, b]) => `<li><b>${esc(a)}</b><small>${esc(b)}</small></li>`).join("")}</ol>`}${form}<div class="section">${x.heading(C.what)}${terms()}</div>`;
      el.querySelectorAll("[data-ch]").forEach((b) => b.addEventListener("click", () => { chosen = Number(b.dataset.ch); x.haptic("select"); draw(); }));
      const toggle = $('[data-opt="post"]', el); if (toggle) toggle.addEventListener("click", () => { post = !post; x.haptic("select"); toggle.setAttribute("aria-checked", post); });
      if (d.own || full) return undefined;
      if (!d.channels.length) x.setMain(C.connect, () => x.navigate("#/channels"));
      else if (chosen !== null) x.setMain(C.join, join, d.golden);
      return undefined;
    }
    async function join() {
      if (busy) return;
      busy = true; x.mainProgress(true);
      try { await api("POST", url, { ch: chosen, post }); x.haptic("success"); x.sound.play("thud", 0.5); }
      catch (e) { x.haptic("error"); x.alertBox(e.message); }
      busy = false; x.mainProgress(false); await load().catch(() => {});
    }
    function results(names) {
      const s = d.stats || {}, over = d.status === "finished", known = Object.entries(s.stages || {}).filter(([, v]) => v[0]);
      cat.setMood("win", say, over ? C.say_over : C.say_run);
      $("#body", el).innerHTML = `<div class="ink crew-card section ${d.golden ? "golden" : ""}">${decor("splat2")}${crew([d.me.title, ...names])}${decor("drips")}</div>
        <div class="team-num section"><div><b>${s.came || 0}</b><span>${esc(C.came)}</span></div><div><b>+${s.gained || 0}</b><span>${esc(C.gained)}</span></div><div><b>${s.participants || 0}</b><span>${esc(C.all)}</span></div></div>
        ${known.length ? `<div class="card pad section"><div class="stages"><span>${esc(C.stay)}</span>${[1, 7, 30].map((k) => { const v = (s.stages || {})[k]; const share = v && v[0] ? Math.round(v[1] / v[0] * 100) : null; return `<div class="${share === null ? "wait" : ""}"><b>${share === null ? "…" : share + "%"}</b><small>${esc(C.days[k])}</small><i style="--h:${share || 0}%"></i></div>`; }).join("")}</div></div>` : `<p class="hint">${esc(C.stay_wait)}</p>`}
        ${d.me.post_url ? `<button type="button" class="proof" id="myPost">${ICON.open}<span><b>${esc(C.open_post)}</b></span>${ICON.next}</button>` : `<p class="hint">${esc(C.no_post)}</p>`}
        <div class="section" style="margin-top:22px">${x.heading(C.what)}${terms()}</div><a class="invite" href="#/new">${decor("paw")}<span><b>${esc(C.make)}</b></span>${ICON.next}</a>`;
      const post_ = $("#myPost", el); if (post_) post_.addEventListener("click", () => x.openTg(d.me.post_url));
    }
    async function load() { d = await api("GET", url); draw(); }
    await load().catch((e) => { cat.setMood("sad", say, e.message); $("#body", el).innerHTML = ""; });
    const refresh = () => { if (!document.hidden && d && !d.me && !busy) load().catch(() => {}); }; // вернулся после подключения канала
    document.addEventListener("visibilitychange", refresh); x.onLeave(() => document.removeEventListener("visibilitychange", refresh));
  }

  // ================================================================ сбор партнёров на странице розыгрыша
  function gathering(page, g, fresh, { reload, edit }) {
    const { S } = x.SETUP, id = g.id, rows = [[x.L.gw_ends_at, x.SETUP.fmtPost(new Date(g.end_at), g.tz)], [x.L.sec_winners, String(g.winners_count)], ...(g.prizes ? [[S.prizes, g.prizes.filter(Boolean).join(", ")]] : []), ...(g.claim_hours ? [[S.claim, S.claims[g.claim_hours]]] : [])];
    const action = (key, icon, text) => `<button type="button" id="${key}">${icon}<span>${esc(text)}</span></button>`;
    page.innerHTML = `${x.sceneHtml(`<span class="dot"></span><span>${esc(g.channel.title)}</span>`)}
      <div class="ink hero ${g.premium ? "golden" : ""}">${decor("splat2")}<span class="hero-kick">${x.GAMES.icons.hands}${esc(C.g_kick)}</span><span class="hero-title">${esc(C.g_title(g.partners.length))}</span>
        <span class="hero-name plain">${esc(g.room > 0 ? C.g_room(g.room) : C.g_full)}</span>${g.room > 0 ? `<span class="hero-foot"><button type="button" class="btn paper block" id="callHero">${ICON.send}${esc(C.g_send)}</button></span>` : ""}${decor("drips")}</div>
      <h1 class="gtitle">${esc(g.preview) || "—"}</h1>
      <div class="dock section">${action("launch", ICON.send, C.g_go)}${action("edit", ICON.edit, x.L.edit)}${action("more", ICON.dots, x.L.more)}</div>
      <div class="card section">${`<div class="row on"><div class="avatar">${x.initial(g.channel.title)}</div><div class="title">${esc(g.channel.title)}<small>${esc(C.g_posts)}</small></div></div>`}${g.partners.map((p) => `<div class="row"><div class="avatar">${x.initial(p.title)}</div><div class="title">${esc(p.title)}<small>${esc(p.post ? C.g_posts : C.g_noposts)}</small></div><button type="button" class="x-btn" data-out="${p.id}" data-name="${esc(p.title)}" aria-label="${esc(C.g_out(p.title))}">${ICON.close}</button></div>`).join("")}
        ${g.room > 0 ? `<button type="button" class="row go seat-row" id="call"><span class="avatar">+</span><span class="title">${esc(C.g_send)}<small>${esc(C.g_room(g.room))}</small></span>${ICON.next}</button>` : ""}</div>
      ${g.room <= 0 && !g.premium ? `<p class="hint">${esc(C.g_more)}</p>` : ""}
      <div class="recap still">${rows.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>
      <div class="section">${x.heading(x.L.pl_text)}<div class="card pad plan-text">${x.renderUserHtml(g.text)}</div></div><p class="hint center">${esc(C.g_wait)}</p>`;
    const cat = x.klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood(fresh ? "win" : g.partners.length ? "hero" : "wave", say, fresh ? C.g_new : C.g_say); cat.tips(say);
    const act = async (question, work) => { if (!(await x.confirmBox(question))) return; try { await work(); } catch (e) { x.haptic("error"); x.alertBox(e.message); await reload(); } };
    ["#call", "#callHero"].forEach((sel) => { const b = $(sel, page); if (b) b.addEventListener("click", () => { x.haptic(); share(g.invite); }); });
    $("#launch", page).addEventListener("click", async () => {
      if (new Date(g.end_at) - Date.now() < 5 * 6e4) { x.haptic("warning"); if (await x.confirmBox(C.g_soon)) edit(); return; }
      await act(g.partners.length ? C.g_ask : C.g_ask_none, async () => { cat.setMood("check", say, x.L.say.sending); await api("POST", `/api/giveaways/${id}/publish`); x.haptic("success"); await reload(true); });
    });
    $("#edit", page).addEventListener("click", edit);
    $("#more", page).addEventListener("click", () => x.openMenu(g.preview, [[ICON.copy, C.g_copy, () => x.copyText(g.invite, C.g_copied)],
      [ICON.trash, C.g_cancel, () => act(C.g_cancel_ask, async () => { await api("POST", `/api/giveaways/${id}/cancel`); x.haptic("warning"); API.me = await api("GET", "/api/me"); x.navigate("#/list", true); }), true]]));
    page.querySelectorAll("[data-out]").forEach((b) => b.addEventListener("click", () => act(C.g_out(b.dataset.name), async () => { await api("DELETE", `/api/giveaways/${id}/partners/${b.dataset.out}`); x.toast(C.kicked); await reload(); })));
  }
  // Что принёс каждый партнёр — в обзоре вышедшего розыгрыша.
  function statsHtml(g) {
    if (!g.partners || !g.partners.length || g.status === "gathering") return "";
    const own = g.came || { came: 0, gained: 0 }, list = [{ title: g.channel.title, ...own, own: true }, ...g.partners], some = list.some((p) => p.came || p.gained);
    return `<div class="section">${x.heading(C.s_title)}<div class="card team-table"><div class="team-head"><span></span><span>${esc(C.s_came)}</span><span>${esc(C.s_new)}</span></div>${list.map((p) => `<div class="team-row"><span>${blob(p.title)}<b>${esc(p.title)}${p.own ? `<small>${esc(C.s_own)}</small>` : p.post ? "" : `<small>${esc(C.g_noposts)}</small>`}</b></span><em>${p.came || 0}</em><em>+${p.gained || 0}</em></div>`).join("")}</div>${some ? "" : `<p class="hint">${esc(C.s_none)}</p>`}</div>`;
  }
  return { C, page, gathering, statsHtml };
};
