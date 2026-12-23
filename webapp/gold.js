/* «Золотые чернила»: страница покупки, настройки золотого поста, подробный анализ и общая статистика.
   Подключается до app.js; помощники (api, haptic, mount…) приходят в x. */
window.KlyaksaGold = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG } = x;
  const RU = LANG === "ru", loc = RU ? "ru-RU" : "en-GB";
  const G = RU ? {
    name: "Золотые чернила", lead: "Тот же розыгрыш, только он сам зовёт людей и показывает, кто остался с тобой.",
    side: ["Обычный", "Золотой"], d_channel: "Котики и Ко", d_text: "Разыгрываем худи с Кляксой!", d_cond: ["Подписка на 2 канала", "Подписка на 6 каналов"], d_friends: "Позови друга и получи ещё один билет", d_sign: "Розыгрыш создан через @klyaksaa_app", d_btn: ["Участвовать (128)", "Хочу худи! (128)"], d_remind: "Скоро итоги! Осталось 1 ч",
    choose: "Выбери, сколько залить", post: "Один пост", post_t: "Для одного розыгрыша", sub: "Весь месяц", sub_t: "Каждый розыгрыш золотой, плюс общая статистика", best: (n) => `по цене ${n} постов`,
    buy_post: (n) => `Золотой пост · ${n} ⭐`, buy_sub: (n) => `Золотой месяц · ${n} ⭐`,
    perks: "Что превращается в золото",
    p: { friends: ["Билеты за друзей", "Участник зовёт друзей по своей ссылке и получает до пяти лишних билетов. Розыгрыш растёт сам."], button: ["Своя кнопка", "Любая надпись и цвет вместо «Участвовать»"], remind: ["Напоминание", "За час или за сутки, ответом на твой пост"], channels: ["Каналы без лимита", "Собирай общий розыгрыш с партнёрами"], sign: ["Без моей подписи", "В посте только ты"], insight: ["Глубокий анализ", "Не просто цифры, а выводы: что сработало и что исправить."], table: ["Таблица участников", "Файлом в чат, откроется в Excel"], stats: ["Общая статистика", "Все розыгрыши вместе и самые верные участники"] },
    in_sub: "в подписке", chips: ["кто остался через день, неделю и месяц", "сколько стоил подписчик", "лучший день и час", "откуда аудитория", "кто привёл больше друзей", "сравнение с прошлыми"], sample: "пример",
    faq: [["Когда спишутся звёзды?", "Сразу при покупке, один раз. Месяц продлевается сам каждые 30 дней, отключить продление можно здесь же."], ["А если пост не выйдет?", "Золотой пост останется у тебя. Его можно использовать снова или вернуть звёзды одной кнопкой."], ["Можно позолотить уже вышедший розыгрыш?", "Да. Открой его вкладку «Анализ»: появится статистика и исчезнет моя подпись. Кнопку, напоминание и билеты за друзей настраивают при создании."], ["Билеты за друзей — это честно?", "Да. Каждый билет участвует в розыгрыше на равных, их видно на странице проверки, а приз один человек получит только один."]],
    free: "Защита от твинков и проверка честности остаются бесплатными для всех.",
    on: "Чернила льются", until: (d) => `до ${d}`, renews: "Продлятся сами", norenew: "Продление отключено", off: "Отключить продление", back_on: "Включить продление", off_ask: "Отключить продление? Оплаченные дни останутся.",
    have: (n) => n > 1 ? `Золотых постов: ${n}` : "Золотой пост готов", have_t: "Он сработает, когда опубликуешь розыгрыш", make: "Создать золотой розыгрыш", stats_open: "Общая статистика", stats_t: "Все твои розыгрыши вместе",
    history: "Покупки", kind: { post: "Золотой пост", sub: "Золотой месяц" }, status: { paid: "ждёт", held: "проверяю", used: "использован", refunded: "возвращён" }, refund: "Вернуть", refund_ask: "Вернуть звёзды за неиспользованный золотой пост?", refunded: "Звёзды возвращены", terms: "Условия и возврат", yours: "Золото твоё!",
    o_title: "Настройки золотого поста", o_btn: "Надпись на кнопке", o_btn_ph: "Участвовать", o_color: "Цвет кнопки", colors: { "": "Обычный", primary: "Синий", success: "Зелёный", danger: "Красный" }, o_remind: "Напомнить в канале", reminds: { 0: "Не надо", 60: "За час", 1440: "За сутки" }, o_friends: "Билеты за друзей", o_friends_t: "До пяти лишних билетов каждому, кто приведёт друзей",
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
    name: "Golden Ink", lead: "The same giveaway, only it brings people in by itself and shows who stayed with you.",
    side: ["Regular", "Golden"], d_channel: "Cats & Co", d_text: "Win a Klyaksa hoodie!", d_cond: ["Subscribe to 2 channels", "Subscribe to 6 channels"], d_friends: "Invite a friend and get one more ticket", d_sign: "Giveaway made with @klyaksaa_app", d_btn: ["Join (128)", "I want it! (128)"], d_remind: "Results are coming! 1 h left",
    choose: "How much to pour", post: "One post", post_t: "For a single giveaway", sub: "A whole month", sub_t: "Every giveaway is golden, plus overall statistics", best: (n) => `price of ${n} posts`,
    buy_post: (n) => `Golden post · ${n} ⭐`, buy_sub: (n) => `Golden month · ${n} ⭐`,
    perks: "What turns to gold",
    p: { friends: ["Tickets for friends", "Participants invite friends with their own link and get up to five extra tickets. The giveaway grows by itself."], button: ["Your own button", "Any text and colour instead of “Join”"], remind: ["A reminder", "An hour or a day before, as a reply to your post"], channels: ["Unlimited channels", "Run a joint giveaway with partners"], sign: ["No signature of mine", "Only you in the post"], insight: ["Deep analysis", "Not just numbers but conclusions: what worked and what to fix."], table: ["Participant table", "A file in the chat, opens in Excel"], stats: ["Overall statistics", "All giveaways together and your most loyal people"] },
    in_sub: "with the month", chips: ["who stayed after a day, a week and a month", "the price of a subscriber", "the best day and hour", "where the audience is from", "who invited the most friends", "comparison with the past"], sample: "sample",
    faq: [["When are the stars charged?", "Right at purchase, once. The month renews itself every 30 days; you can turn renewal off right here."], ["What if the post doesn't go out?", "The golden post stays yours. Use it again or get the stars back with one button."], ["Can I gild a giveaway that's already out?", "Yes. Open its “Analysis” tab: the statistics appear and my signature goes away. The button, the reminder and friend tickets are set when you create it."], ["Are friend tickets fair?", "Yes. Every ticket takes part equally, they are visible on the check page, and one person can win only one prize."]],
    free: "Alt protection and the fairness check stay free for everyone.",
    on: "The ink is flowing", until: (d) => `until ${d}`, renews: "Renews by itself", norenew: "Renewal is off", off: "Turn renewal off", back_on: "Turn renewal on", off_ask: "Turn renewal off? You keep the days you paid for.",
    have: (n) => n > 1 ? `Golden posts: ${n}` : "Your golden post is ready", have_t: "It applies when you publish a giveaway", make: "Create a golden giveaway", stats_open: "Overall statistics", stats_t: "All your giveaways together",
    history: "Purchases", kind: { post: "Golden post", sub: "Golden month" }, status: { paid: "waiting", held: "checking", used: "used", refunded: "refunded" }, refund: "Refund", refund_ask: "Get the stars back for the unused golden post?", refunded: "Stars refunded", terms: "Terms and refunds", yours: "The gold is yours!",
    o_title: "Golden post settings", o_btn: "Button text", o_btn_ph: "Join", o_color: "Button colour", colors: { "": "Default", primary: "Blue", success: "Green", danger: "Red" }, o_remind: "Remind the channel", reminds: { 0: "Don't", 60: "1 hour before", 1440: "1 day before" }, o_friends: "Tickets for friends", o_friends_t: "Up to five extra tickets for those who bring friends",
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

  const day = (iso) => new Date(iso).toLocaleDateString(loc, { day: "numeric", month: "long" });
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

  // ================================================================ страница покупки
  async function pageGold() {
    const { tg } = x;
    document.body.classList.add("goldroom");
    try { tg.setHeaderColor("#0D0A05"); tg.setBackgroundColor("#0D0A05"); if (tg.setBottomBarColor) tg.setBottomBarColor("#0D0A05"); } catch (e) {}
    x.onLeave(() => { document.body.classList.remove("goldroom"); try { tg.setHeaderColor(x.BG); tg.setBackgroundColor(x.BG); if (tg.setBottomBarColor) tg.setBottomBarColor(x.BG); } catch (e) {} });
    const page = x.mount(`<div class="pour" aria-hidden="true"><i></i>${decor("drips")}</div>
      <header class="scene gold-head"><div class="scene-txt"><h1 class="gilt-text">${esc(G.name)}</h1></div><div id="cat"></div></header>
      <div class="demo" id="demo"><div class="demo-switch" role="tablist">${G.side.map((s, i) => `<button type="button" role="tab" data-side="${i}">${esc(s)}</button>`).join("")}</div>
        <div class="demo-post"><div class="demo-head"><span class="avatar">${esc(G.d_channel[0])}</span><b>${esc(G.d_channel)}</b></div>
          <div class="demo-photo">${decor("splat2")}${decor("paw")}</div><p><b>${esc(G.d_text)}</b></p>
          <p class="two"><span>📢 ${esc(G.d_cond[0])}</span><span>📢 ${esc(G.d_cond[1])}</span></p>
          <p class="only">🎟 ${esc(G.d_friends)}</p><p class="gone"><i>${esc(G.d_sign)}</i></p>
          <div class="demo-btn two"><span>${esc(G.d_btn[0])}</span><span>${esc(G.d_btn[1])}</span></div></div>
        <div class="demo-remind only">⏰ <b>${esc(G.d_remind)}</b></div></div>
      <p class="gold-lead">${esc(G.lead)}</p><div id="body"><div class="skel"></div></div>
      <button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(); cat.classList.add("gold"); $("#cat", page).appendChild(cat); cat.setMood("hero");

    // Переключатель «обычный / золотой»: сам показывает превращение, потом слушается пальца.
    const demo = $("#demo", page);
    const side = (gold) => { demo.classList.toggle("golden", gold); page.querySelectorAll("[data-side]").forEach((b) => b.setAttribute("aria-selected", (b.dataset.side === "1") === gold)); cat.setMood(gold ? "win" : "hero"); };
    side(x.calm);
    const reveal = setTimeout(() => side(true), 1500); x.onLeave(() => clearTimeout(reveal));
    page.querySelectorAll("[data-side]").forEach((b) => b.addEventListener("click", () => { clearTimeout(reveal); x.haptic("select"); side(b.dataset.side === "1"); }));

    let choice = "post", busy = false;
    const perk = (key, art, cls = "", tag = "") => `<div class="perk ${cls}">${art}<b>${esc(G.p[key][0])}${tag ? ` <i class="tag">${esc(tag)}</i>` : ""}</b><span>${esc(G.p[key][1])}</span></div>`;
    const perks = () => `${x.heading(G.perks)}<div class="perks-grid">
        ${perk("friends", `<div class="art-tickets" aria-hidden="true">${["", "+1", "+1", "+1"].map((t) => `<i>${t || decor("paw")}</i>`).join("")}</div>`, "wide")}
        ${perk("button", `<div class="art-pills" aria-hidden="true"><i></i><i></i><i></i></div>`)}${perk("remind", ICON.bell)}
        ${perk("insight", `<div class="art-stats" aria-hidden="true"><div class="art-bars">${[26, 38, 31, 55, 49, 72, 94].map((h) => `<i style="height:${h}%"></i>`).join("")}</div><div><b>82%</b><small>${esc(G.st_stay)}</small><em>${esc(G.sample)}</em></div></div>`, "wide")}
        <div class="chips-list">${G.chips.map((c) => `<span>${esc(c)}</span>`).join("")}</div>
        ${perk("channels", `<div class="art-inf" aria-hidden="true">∞</div>`)}${perk("sign", ICON.edit)}
        ${perk("table", ICON.doc)}${perk("stats", ICON.star, "", G.in_sub)}</div>
        <p class="gold-free">${ICON.shield}<span>${esc(G.free)}</span></p>`;
    const act = async (work) => {
      if (busy) return;
      busy = true; x.mainProgress(true);
      try { await work(); } catch (e) { x.haptic("error"); x.alertBox(e.message); }
      busy = false; x.mainProgress(false);
      if (page.isConnected) await load().catch(() => {});
    };
    async function load() {
      const d = await x.api("GET", "/api/premium");
      if (!page.isConnected) return;
      const posts = d.prices.sub / d.prices.post, deal = Number.isInteger(posts) && posts > 1 ? G.best(posts) : ""; // только если это точная правда
      const plan = (kind, name, text, badge) => `<button type="button" class="pour-plan ${choice === kind ? "on" : ""}" role="radio" aria-checked="${choice === kind}" data-plan="${kind}">${badge ? `<i class="tag">${esc(badge)}</i>` : ""}<span>${esc(name)}</span><b>${d.prices[kind]} <small>⭐</small></b><em>${esc(text)}</em></button>`;
      const status = d.active ? `<div class="gold-on gilt"><div><b>${esc(G.on)}</b><span>${d.until ? esc(G.until(day(d.until))) : ""}${d.manageable ? ` · ${esc(d.renewing ? G.renews : G.norenew)}` : ""}</span></div></div>
          <button type="button" class="proof" id="toStats">${ICON.star}<span><b>${esc(G.stats_open)}</b><small>${esc(G.stats_t)}</small></span>${ICON.next}</button>`
        : `${d.credits ? `<div class="gold-on gilt"><div><b>${esc(G.have(d.credits))}</b><span>${esc(G.have_t)}</span></div></div>` : ""}
          ${x.heading(G.choose)}<div class="pour-plans" role="radiogroup">${plan("post", G.post, G.post_t)}${plan("sub", G.sub, G.sub_t, deal)}</div>`;
      $("#body", page).innerHTML = `${status}${perks()}
        <div class="faq">${G.faq.map(([q, a]) => `<details><summary>${esc(q)}${ICON.plus}</summary><p>${esc(a)}</p></details>`).join("")}</div>
        ${d.payments.length ? `${x.heading(G.history)}<div class="card">${d.payments.map((p) => `<div class="row"><div class="title">${esc(G.kind[p.kind])}<small>${esc(x.fmtShort(new Date(p.date)))} · ${p.stars} ⭐</small></div>
          ${p.kind === "post" && p.status === "paid" ? `<button type="button" class="btn sm ghost" data-refund="${p.id}">${esc(G.refund)}</button>` : p.kind === "post" || p.status === "refunded" ? `<span class="meta">${esc(G.status[p.status])}</span>` : ""}</div>`).join("")}</div>` : ""}
        ${d.manageable ? `<button type="button" class="btn ghost block renew" id="renew">${esc(d.renewing ? G.off : G.back_on)}</button>` : ""}
        <p class="hint center"><a href="terms.html" target="_blank" rel="noopener">${esc(G.terms)}</a></p>`;
      const purchase = () => act(async () => { if (await x.buy(choice)) celebrate(); });
      const button = () => {
        if (d.active || (d.credits && choice === "post")) x.setMain(G.make, () => x.navigate("#/new"), true);
        else x.setMain((choice === "post" ? G.buy_post : G.buy_sub)(d.prices[choice]), purchase, true);
      };
      button();
      page.querySelectorAll("[data-plan]").forEach((b) => b.addEventListener("click", () => {
        choice = b.dataset.plan; x.haptic("select"); button();
        page.querySelectorAll("[data-plan]").forEach((o) => { const on = o === b; o.classList.toggle("on", on); o.setAttribute("aria-checked", on); });
      }));
      page.querySelectorAll("[data-refund]").forEach((b) => b.addEventListener("click", async () => {
        if (await x.confirmBox(G.refund_ask)) act(async () => { await x.api("POST", `/api/premium/refund/${b.dataset.refund}`); x.API.me = await x.api("GET", "/api/me"); x.haptic("success"); x.toast(G.refunded); });
      }));
      const renew = $("#renew", page), stats = $("#toStats", page);
      if (stats) stats.addEventListener("click", () => x.navigate("#/stats"));
      if (renew) renew.addEventListener("click", async () => {
        if (d.renewing && !(await x.confirmBox(G.off_ask))) return;
        act(() => x.api("POST", `/api/premium/renewal/${d.renewing ? "off" : "on"}`));
      });
    }
    await load().catch((e) => { $("#body", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; cat.setMood("sad"); });
  }

  // ================================================================ настройки золотого поста (последний шаг создания)
  const defaults = () => ({ bt: "", bs: "", rm: 60, fr: true });
  function drawOptions(box, go, hoursLeft, changed) {
    const fits = (rm) => !rm || hoursLeft * 60 > rm * 1.2;
    if (!fits(go.rm)) go.rm = 0;
    if (!box.dataset.ready) {
      box.dataset.ready = 1;
      box.innerHTML = `<div class="gold-opts">${decor("drips")}<h2>${esc(G.o_title)}</h2>
        <label class="opt"><span>${esc(G.o_btn)}</span><input class="field" id="goText" maxlength="24" placeholder="${esc(G.o_btn_ph)}" autocomplete="off"></label>
        <div class="opt"><span>${esc(G.o_color)}</span><div class="dots" role="radiogroup">${Object.entries(G.colors).map(([k, n]) => `<button type="button" role="radio" class="dot-${k || "none"}" data-bs="${k}" aria-label="${esc(n)}"></button>`).join("")}</div></div>
        <div class="opt"><span>${esc(G.o_remind)}</span><div class="chips" role="radiogroup">${Object.entries(G.reminds).map(([k, n]) => `<button type="button" role="radio" class="chip" data-rm="${k}">${esc(n)}</button>`).join("")}</div></div>
        <button type="button" class="switch" role="switch" id="goFriends">${ICON.ticket}<span>${esc(G.o_friends)}<small>${esc(G.o_friends_t)}</small></span><i></i></button></div>`;
      const input = $("#goText", box); input.value = go.bt;
      input.addEventListener("input", () => { go.bt = input.value; changed(); });
      box.querySelectorAll("[data-bs]").forEach((b) => b.addEventListener("click", () => { go.bs = b.dataset.bs; x.haptic("select"); changed(); }));
      box.querySelectorAll("[data-rm]").forEach((b) => b.addEventListener("click", () => { go.rm = Number(b.dataset.rm); x.haptic("select"); changed(); }));
      $("#goFriends", box).addEventListener("click", () => { go.fr = !go.fr; x.haptic("select"); changed(); });
    }
    box.querySelectorAll("[data-bs]").forEach((b) => b.setAttribute("aria-checked", b.dataset.bs === go.bs));
    box.querySelectorAll("[data-rm]").forEach((b) => { const on = Number(b.dataset.rm) === go.rm; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); b.disabled = !fits(Number(b.dataset.rm)); });
    $("#goFriends", box).setAttribute("aria-checked", go.fr);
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
      <h2 class="gilt-text">${esc(G.t_locked)}</h2><p>${esc(G.t_locked_t)}</p><div class="chips-list">${G.chips.map((c) => `<span>${esc(c)}</span>`).join("")}</div>
      <button type="button" class="btn block gilt" id="unlock">${esc(me.premium ? G.open_sub : have ? G.open_have : G.open(me.prices.post))}</button><a class="more-gold" href="#/gold">${esc(G.name)} ${ICON.next}</a></div>`;
    $("#unlock", box).addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try { if (have || await x.buy("post")) { await onOpen(); celebrate(); return; } } catch (err) { x.haptic("error"); x.alertBox(err.message); }
      if (box.isConnected) lockedInsight(box, onOpen);
    });
  }

  async function insight(box, g) {
    let d;
    try { d = await x.api("GET", `/api/giveaways/${g.id}/insight?tz=${new Date().getTimezoneOffset()}`); }
    catch (e) { box.innerHTML = `<div class="errors">${esc(e.message)}</div>`; return; }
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
      try { await x.api("POST", `/api/giveaways/${g.id}/export`); x.haptic("success"); x.toast(G.exported); } catch (err) { x.haptic("error"); x.alertBox(err.message); }
      b.disabled = false;
    });
  }

  // ================================================================ общая статистика
  async function pageStats() {
    const page = x.mount(`<h1 class="pagetitle">${esc(G.stats_open)}${decor("stroke", "golden")}</h1><div id="body"><div class="skel"></div><div class="skel"></div></div>`);
    let d;
    try { d = await x.api("GET", `/api/stats?tz=${new Date().getTimezoneOffset()}`); }
    catch (e) {
      if (e.status !== 402) { $("#body", page).innerHTML = `<div class="errors">${esc(e.message)}</div>`; return; }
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

  return { G, pageGold, pageStats, insight, lockedInsight, drawOptions, defaults, friendsHtml };
};
