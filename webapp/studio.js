/* Мастерская организатора: свой цвет и логотип, советы по прошлым розыгрышам, приглашение другого организатора.
   Подключается до app.js; помощники приходят в x. */
window.KlyaksaStudio = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG, api, API } = x;
  const RU = LANG === "ru", loc = RU ? "ru-RU" : "en-GB", n = (v, a, b, c) => x.plural(v, a, b, c);
  const D = RU ? {
    brand: "Свои чернила", brand_say: ["Каким цветом пишет твой канал?", "Красиво! Так тебя и запомнят."], sample: ["Разыгрываем худи с Кляксой!", "До итогов", "Участвовать", "Итоги в прямом эфире"], pick: "Цвет чернил", inks: { cherry: "Вишня", coral: "Коралл", rust: "Охра", pine: "Хвоя", sea: "Морская волна", cobalt: "Кобальт", violet: "Фиолет", plum: "Слива", berry: "Малина", slate: "Графит" }, own: "Свой цвет", gold: "Золото", tamed: "Чуть затемнила, чтобы текст читался",
    logo: "Логотип", logo_none: "Пока буква из названия", logo_on: "Стоит на всех страницах", avatar: "Аватарка канала", upload: "Загрузить", drop: "Убрать логотип", logo_ok: "Логотип на месте", wait: "Минутку…",
    where: "Где это видно", places: [["ticket", "Страница розыгрыша", "Билет, кнопки и печать"], ["cast", "Прямой эфир", "Вся сцена в твоём цвете"], ["image", "Картинка с итогами", "Цвет, логотип и без моей подписи"], ["poster", "Афиша", "Плакат заметен сразу"]], also: "Весь «Золотой месяц» уже внутри: все розыгрыши золотые, советник, повторы и статистика.",
    buy: (p) => `Включить за ${p} ⭐ в месяц`, buy_year: (p) => `Включить на год за ${p} ⭐`, term: ["Месяц", "Год"], try_t: "Настраивай и смотри сколько угодно. Платить нужно, только чтобы включить это в розыгрышах.", on: "Чернила твои", until: (d) => `до ${d}`, make: "Создать розыгрыш", off_t: "Подписка продлевается сама каждые 30 дней. Отключить можно в «Золотых чернилах».", nochan: "Сначала подключи канал", yours: "Чернила твои!", manage: "Подписка и оплата",
    adv: "Советник", adv_say: (k) => (k ? `Посмотрела ${k} ${n(k, "розыгрыш", "розыгрыша", "розыгрышей")}. Вот что вижу.` : "Проведи пару розыгрышей, и я пойму, что работает у тебя."), adv_none: "Пока мало данных", adv_none_t: "Мне нужно хотя бы 30 вступлений. Проведи ещё розыгрыш, и советы появятся сами.", adv_make: "Создать по советам", locked: (k) => `Ещё ${k} ${n(k, "совет", "совета", "советов")} для тебя`, locked_t: "Все советы и кнопка «Применить» входят в золотой месяц.", open: "Открыть", basis: (k) => `по ${k} ${n(k, "розыгрышу", "розыгрышам", "розыгрышам")}`, basis_j: (k) => `по ${k} ${n(k, "вступлению", "вступлениям", "вступлениям")}`, basis_all: "по всем розыгрышам Кляксы: твоих данных пока мало",
    tips: {
      when: (t) => [`${t.day}, ${t.at}`, `Больше всего людей вступает ${t.on} с ${t.from} до ${t.to}: ${t.share}%. Публикуй за час до этого.`], length: (t) => [`${t.days} ${n(t.days, "день", "дня", "дней")}`, `За это время приходит ${t.share}% участников. Дольше держать незачем: люди забывают.`],
      prize: (t) => [`«${t.title}»`, `Этот приз собрал ${t.people} ${n(t.people, "участника", "участников", "участников")}, а обычно их ${t.usual}. Повтори что-нибудь похожее.`], channels: () => ["Не больше двух каналов", "Чем короче список условий, тем больше людей доходит до конца."],
      friends: (t) => [`×${t.ratio}`, "Во столько раз больше участников, когда включены билеты за друзей."], play: (t) => [`×${t.ratio}`, "Во столько раз больше участников приходит на розыгрыши с игрой."], live: (t) => [`×${t.ratio}`, "Во столько раз больше участников, когда итоги идут в прямом эфире."],
      stay: (t) => (t.percent >= 60 ? [`${t.percent}% остаются`, "Столько новых подписчиков с тобой и через неделю. Призы выбраны верно."] : [`${t.percent}% остаются`, "Новые подписчики быстро уходят. Разыграй то, что нужно только твоей аудитории: её и притянет."]), pause: (t) => [`Пауза ${t.days} ${n(t.days, "день", "дня", "дней")}`, "Аудитория любит ритм. Самое время напомнить о себе."],
    }, few: "до двух каналов", many: "три и больше", chip: (d, h, k) => `${d} в ${h}${k ? `, на ${k} ${n(k, "день", "дня", "дней")}` : ""}`, chip_t: "Лучшее время по твоим розыгрышам", apply: "Применить", applied: "Готово, настроила",
    inv: "Позови организатора", inv_say: "Делись! Подарок получите оба.", you: "тебе", friend: "другу", inv_t: "По золотому посту каждому", steps: (d) => [["Отправь ссылку", "Тому, у кого есть свой канал и кто ещё не проводил розыгрыши со мной"], ["Друг проводит первый розыгрыш", `От ${d.need} участников, в канале от ${d.members} подписчиков`], ["Золотые посты приходят сами", "Сразу после итогов, обоим"]],
    came: (k) => `${n(k, "организатор пришёл", "организатора пришли", "организаторов пришли")}`, earned: (k) => `${n(k, "золотой пост заработан", "золотых поста заработано", "золотых постов заработано")}`, send: "Отправить ссылку", copy: "Скопировать", copied: "Ссылка скопирована", inv_text: "Это Клякса, она проводит честные розыгрыши в каналах. Если начнёшь по моей ссылке, мы оба получим по золотому посту:", guest: (d) => `Тебя тоже позвали. Проведи первый розыгрыш на ${d.need} участников, и золотой пост твой.`, gifted: "Свой подарок за первый розыгрыш ты уже получил.",
  } : {
    brand: "Your own ink", brand_say: ["What colour does your channel write in?", "Lovely! That's how they'll remember you."], sample: ["Win a Klyaksa hoodie!", "Until the results", "Join", "Results go live"], pick: "Ink colour", inks: { cherry: "Cherry", coral: "Coral", rust: "Ochre", pine: "Pine", sea: "Sea", cobalt: "Cobalt", violet: "Violet", plum: "Plum", berry: "Berry", slate: "Slate" }, own: "Your colour", gold: "Gold", tamed: "Darkened it a bit so the text stays readable",
    logo: "Logo", logo_none: "The first letter for now", logo_on: "It's on every page", avatar: "Channel photo", upload: "Upload", drop: "Remove the logo", logo_ok: "The logo is in place", wait: "One moment…",
    where: "Where it shows", places: [["ticket", "Giveaway page", "The ticket, buttons and stamp"], ["cast", "Live show", "The whole stage in your colour"], ["image", "Results picture", "Colour, logo and no signature of mine"], ["poster", "Directory", "A poster people notice"]], also: "The whole Golden month is included: every giveaway is golden, plus the advisor, repeats and statistics.",
    buy: (p) => `Turn on for ${p} ⭐ a month`, buy_year: (p) => `Turn on for a year, ${p} ⭐`, term: ["Month", "Year"], try_t: "Play with it as long as you like. You only pay to switch it on in your giveaways.", on: "The ink is yours", until: (d) => `until ${d}`, make: "Create a giveaway", off_t: "The subscription renews every 30 days. Turn it off in Golden Ink.", nochan: "Connect a channel first", yours: "The ink is yours!", manage: "Subscription and payment",
    adv: "Advisor", adv_say: (k) => (k ? `I looked at ${k} giveaway${k === 1 ? "" : "s"}. Here's what I see.` : "Run a couple of giveaways and I'll learn what works for you."), adv_none: "Not enough data yet", adv_none_t: "I need at least 30 entries. Run another giveaway and the tips will appear.", adv_make: "Create with these tips", locked: (k) => `${k} more tip${k === 1 ? "" : "s"} for you`, locked_t: "All the tips and the “Apply” button come with the golden month.", open: "Open", basis: (k) => `from ${k} giveaway${k === 1 ? "" : "s"}`, basis_j: (k) => `from ${k} entries`, basis_all: "from all of Klyaksa's giveaways: there isn't enough of your data yet",
    tips: {
      when: (t) => [`${t.day}, ${t.at}`, `Most people join ${t.on} between ${t.from} and ${t.to}: ${t.share}%. Post an hour before that.`], length: (t) => [`${t.days} day${t.days === 1 ? "" : "s"}`, `${t.share}% of participants come within that time. Longer isn't better: people forget.`],
      prize: (t) => [`“${t.title}”`, `This prize brought ${t.people} participants, while you usually get ${t.usual}. Try something similar again.`], channels: () => ["Two channels at most", "The shorter the list of conditions, the more people make it to the end."],
      friends: (t) => [`×${t.ratio}`, "That's how many more participants you get with tickets for friends."], play: (t) => [`×${t.ratio}`, "That's how many more participants come to giveaways with a game."], live: (t) => [`×${t.ratio}`, "That's how many more participants you get when the results go live."],
      stay: (t) => (t.percent >= 60 ? [`${t.percent}% stay`, "That's how many new subscribers are still with you a week later. Your prizes are right."] : [`${t.percent}% stay`, "New subscribers leave quickly. Give away something only your audience needs."]), pause: (t) => [`${t.days} days of silence`, "Audiences love a rhythm. Time to remind them about you."],
    }, few: "up to two channels", many: "three or more", chip: (d, h, k) => `${d} at ${h}${k ? `, for ${k} day${k === 1 ? "" : "s"}` : ""}`, chip_t: "Best time, judging by your giveaways", apply: "Apply", applied: "Done, all set",
    inv: "Invite an organizer", inv_say: "Share it! You both get a present.", you: "for you", friend: "for them", inv_t: "A golden post each", steps: (d) => [["Send the link", "To someone who has a channel and hasn't run a giveaway with me yet"], ["They run their first giveaway", `At least ${d.need} participants, a channel with ${d.members}+ subscribers`], ["Golden posts arrive by themselves", "Right after the results, to both of you"]],
    came: (k) => `organizer${k === 1 ? "" : "s"} came`, earned: (k) => `golden post${k === 1 ? "" : "s"} earned`, send: "Send the link", copy: "Copy", copied: "Link copied", inv_text: "This is Klyaksa, she runs fair giveaways in channels. Start with my link and we both get a golden post:", guest: (d) => `You were invited too. Run your first giveaway with ${d.need} participants and a golden post is yours.`, gifted: "You've already received your present for the first giveaway.",
  };
  const day = (iso) => new Date(iso).toLocaleDateString(loc, { day: "numeric", month: "long" });

  // ================================================================ свой цвет и логотип
  async function pageBrand() {
    const page = x.mount(`${x.inkSpot}${x.sceneHtml(esc(D.brand))}<div id="body"><div class="skel" style="height:260px"></div></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("hero");
    let d, at = 0, trying = null, busy = false, yearly = false;
    const chan = () => d.channels[at];
    // Маленький розыгрыш в цвете канала: всё, что человек настроил, видно сразу.
    const sample = (c, ink) => { const dress = x.dress({ ink, logo: c.logo });
      return `<div class="sample ${dress.cls}" ${dress.style}><div class="ink hero golden">${decor("splat2")}<span class="sample-chan">${c.logo ? `<img src="${esc(x.local(c.logo))}" alt="">` : `<i>${x.initial(c.title)}</i>`}<b>${esc(c.title)}</b></span>
          <span class="hero-title">${esc(D.sample[0])}</span><span class="hero-foot"><span>${esc(D.sample[1])}</span><b class="sample-time">02:14:08</b></span>${decor("drips")}</div>
        <div class="sample-row"><span class="btn gilt">${esc(D.sample[2])}</span><span class="sample-live">${x.GAMES.icons.cast}${esc(D.sample[3])}</span></div></div>`; };
    function draw() {
      if (!d.channels.length) {
        $("#body", page).innerHTML = `<div class="nothing">${decor("splat2")}<b>${esc(D.nochan)}</b></div>`; cat.setMood("wave", say, D.brand_say[0]); x.setMain(x.L.hm_connect, () => x.navigate("#/channels", true)); return;
      }
      const c = chan(), ink = trying || c.ink, known = Object.values(d.palette).map((v) => v.toLowerCase()), custom = ink && !known.includes(ink.toLowerCase());
      cat.setMood(ink || c.logo ? "win" : "hero", say, D.brand_say[ink || c.logo ? 1 : 0]);
      $("#body", page).innerHTML = `${d.active ? `<div class="gold-on gilt"><div><b>${esc(D.on)}</b><span>${d.until ? esc(D.until(day(d.until))) : ""}</span></div></div>` : ""}
        <div id="sample">${sample(c, ink)}</div>
        ${d.channels.length > 1 ? `<div class="chanpick section" role="radiogroup">${d.channels.map((one, i) => `<button type="button" class="chan ${i === at ? "on" : ""}" role="radio" aria-checked="${i === at}" data-chan="${i}"><div class="avatar${i === at ? " fill" : ""}">${x.initial(one.title)}</div><span>${esc(one.title)}</span></button>`).join("")}</div>` : ""}
        <div class="section">${x.heading(D.pick)}<div class="inks" role="radiogroup"><button type="button" role="radio" class="ink-dot gold-dot" aria-checked="${!ink}" data-ink=""><i></i><small>${esc(D.gold)}</small></button>${Object.entries(d.palette).map(([key, hex]) => `<button type="button" role="radio" class="ink-dot" aria-checked="${ink === hex.toLowerCase() || ink === hex}" data-ink="${hex}"><i style="background:${hex}"></i><small>${esc(D.inks[key] || key)}</small></button>`).join("")}
          <label class="ink-dot own ${custom ? "on" : ""}"><input type="color" id="own" value="${esc(ink || "#5b34b1")}"><i ${custom ? `style="background:${esc(ink)}"` : ""}>${custom ? "" : ICON.plus}</i><small>${esc(D.own)}</small></label></div></div>
        <div class="section">${x.heading(D.logo)}<div class="card logo-card"><div class="logo-now">${c.logo ? `<img src="${esc(x.local(c.logo))}" alt="">` : `<i class="avatar fill">${x.initial(c.title)}</i>`}<span>${esc(c.logo ? D.logo_on : D.logo_none)}</span>${c.logo ? `<button type="button" class="x-btn" id="dropLogo" aria-label="${esc(D.drop)}">${ICON.close}</button>` : ""}</div>
          <div class="pair"><button type="button" id="avatar">${ICON.chan}<span>${esc(D.avatar)}</span></button><label class="file-btn">${ICON.image}<span>${esc(D.upload)}</span><input type="file" class="file" id="logoFile" accept="image/*"></label></div></div></div>
        <div class="section">${x.heading(D.where)}<div class="places">${D.places.map(([icon, a, b]) => `<div>${ICON[icon] || x.GAMES.icons[icon]}<b>${esc(a)}</b><small>${esc(b)}</small></div>`).join("")}</div><p class="gold-free">${ICON.star}<span>${esc(D.also)}</span></p></div>
        ${!d.active && d.price_year ? `<div class="term big" role="radiogroup">${D.term.map((t, i) => `<button type="button" role="radio" data-term="${i}" aria-checked="${!!i === yearly}">${esc(t)} · ${i ? d.price_year : d.price} ⭐</button>`).join("")}</div>` : ""}
        <p class="hint center">${d.active ? `${esc(D.off_t)} <a href="#/gold">${esc(D.manage)}</a>` : esc(D.try_t)}</p>`;
      page.querySelectorAll("[data-term]").forEach((b) => b.addEventListener("click", () => { yearly = b.dataset.term === "1"; x.haptic("select"); page.querySelectorAll("[data-term]").forEach((o) => o.setAttribute("aria-checked", o === b)); price(); }));
      page.querySelectorAll("[data-chan]").forEach((b) => b.addEventListener("click", () => { at = Number(b.dataset.chan); trying = null; x.haptic("select"); draw(); }));
      page.querySelectorAll("[data-ink]").forEach((b) => b.addEventListener("click", () => { x.haptic("select"); save({ ink: b.dataset.ink || null }); }));
      const own = $("#own", page); own.addEventListener("input", () => { $("#sample", page).innerHTML = sample(chan(), own.value); }); own.addEventListener("change", () => save({ ink: own.value }));
      const drop = $("#dropLogo", page); if (drop) drop.addEventListener("click", () => save({ logo: null }));
      $("#avatar", page).addEventListener("click", () => save({ avatar: true }));
      $("#logoFile", page).addEventListener("change", async (e) => {
        const file = e.target.files && e.target.files[0]; e.target.value = ""; if (!file) return;
        x.toast(D.wait); let ready = null; try { ready = await x.preparePhoto(file); } catch (err) {}
        if (!ready) { x.haptic("error"); x.toast(x.L.err_photo_type); return; }
        const body = new FormData(); body.append("logo", ready, ready.name || "logo.jpg"); save(body);
      });
      if (d.active) x.setMain(D.make, () => x.navigate("#/new")); else price();
    }
    const price = () => x.setMain(yearly ? D.buy_year(d.price_year) : D.buy(d.price), purchase, true);
    async function save(body) {
      if (busy) return;
      busy = true; const c = chan(), logo = body instanceof FormData || body.avatar;
      if (logo) x.toast(D.wait); if (body.ink !== undefined) trying = body.ink;
      try {
        const res = await api("POST", `/api/brand/${c.id}`, body); Object.assign(c, res); trying = null;
        if (logo) { x.haptic("success"); x.toast(D.logo_ok); } else if (body.ink && res.ink && body.ink.toLowerCase() !== res.ink.toLowerCase()) x.toast(D.tamed);
      } catch (e) { trying = null; x.haptic("error"); x.failBox(e); }
      busy = false; if (page.isConnected) draw();
    }
    async function purchase() {
      if (busy) return;
      busy = true; x.mainProgress(true);
      try { if (await x.buy(yearly ? "inkyear" : "brand")) { x.party(D.yours, true); d = await api("GET", "/api/brand"); } } catch (e) { x.haptic("error"); x.failBox(e); }
      busy = false; x.mainProgress(false); if (page.isConnected) draw();
    }
    await (async () => { d = await api("GET", "/api/brand"); draw(); })().catch((e) => { $("#body", page).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; cat.setMood("sad"); });
  }

  // ================================================================ советник
  const TIP_ICON = { when: ICON.clock, length: ICON.bars, prize: ICON.gift, channels: ICON.chan, friends: ICON.ticket, play: ICON.star, live: ICON.story, stay: ICON.cat, pause: ICON.bell };
  const span = (h) => `${String(((h % 24) + 24) % 24).padStart(2, "0")}:00`;
  const ON = RU ? ["в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье"] : ["on Mondays", "on Tuesdays", "on Wednesdays", "on Thursdays", "on Fridays", "on Saturdays", "on Sundays"];
  const weekday = (i, style = "long") => { const s = new Date(2024, 0, 1 + i).toLocaleDateString(loc, { weekday: style }); return s[0].toUpperCase() + s.slice(1); };
  function tipHtml(tip) {
    const t = { ...tip };
    if (tip.key === "when") Object.assign(t, { day: weekday(tip.hour ? tip.weekday : (tip.weekday + 6) % 7), at: span(tip.publish), on: ON[tip.weekday], from: span(tip.hour), to: span(tip.hour + 2) });
    if (tip.ratio) t.ratio = tip.ratio.toLocaleString(loc, { maximumFractionDigits: 1 });
    const [fact, text] = D.tips[tip.key](t), long = fact.length > 18;
    const art = tip.key === "channels" ? `<div class="tip-bars">${[[D.few, tip.few], [D.many, tip.many]].map(([name, v]) => `<div><span>${esc(name)}</span><div class="hbar"><i style="width:${v}%"></i></div><b>${v}%</b></div>`).join("")}</div>`
      : tip.key === "when" ? `<div class="tip-day" aria-hidden="true">${Array.from({ length: 24 }, (_, h) => `<i class="${h === tip.publish ? "post" : h === tip.hour || h === (tip.hour + 1) % 24 ? "peak" : ""}"></i>`).join("")}</div>` : "";
    const based = tip.common ? D.basis_all : tip.joins ? D.basis_j(tip.joins.toLocaleString(loc)) : tip.based ? D.basis(tip.based) : "";
    return `<article class="tip-card">${TIP_ICON[tip.key]}<b class="${long ? "long" : ""}">${esc(fact)}</b><p>${esc(text)}</p>${art}${based ? `<small>${esc(based)}</small>` : ""}${tip.key === "prize" ? `<a href="#/new?from=${tip.id}">${esc(x.L.repeat)}</a>` : ""}</article>`;
  }
  async function pageAdvice() {
    const page = x.mount(`${x.inkSpot}${x.sceneHtml(esc(D.adv))}<div id="body"><div class="skel"></div><div class="skel"></div></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("check");
    let d;
    try { d = await api("GET", "/api/advice"); } catch (e) { $("#body", page).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; cat.setMood("sad"); return; }
    cat.setMood(d.tips.length ? "win" : "wave", say, D.adv_say(d.based));
    $("#body", page).innerHTML = d.tips.length ? `<div class="tip-list">${d.tips.map(tipHtml).join("")}</div>${d.locked ? `<div class="gold-lock">${decor("splat2")}<h2 class="gilt-text">${esc(D.locked(d.locked))}</h2><p>${esc(D.locked_t)}</p><a class="btn block gilt" href="#/gold">${esc(D.open)}</a></div>` : ""}`
      : `<div class="nothing">${decor("splat2")}<b>${esc(D.adv_none)}</b><p>${esc(D.adv_none_t)}</p><a class="btn" href="#/new">${esc(D.make)}</a></div>`;
    if (d.preset) x.setMain(D.adv_make, () => x.navigate("#/new?advice=1"), true);
  }
  // Строка-совет в создании розыгрыша: одно касание — и время с длительностью стоят.
  let presetCache = null;
  async function preset() {
    if (!API.me.premium) return null;
    if (!presetCache || Date.now() - presetCache[0] > 6e5) { const d = await api("GET", "/api/advice").catch(() => null); presetCache = [Date.now(), d && d.preset]; }
    return presetCache[1];
  }
  const presetHtml = (p, tz) => { const at = p.publish_at && new Date(p.publish_at), name = at ? at.toLocaleDateString(loc, { weekday: "long", timeZone: tz }) : "";
    return at ? `<button type="button" class="advice" id="advice">${ICON.bulb}<span><small>${esc(D.chip_t)}</small><b>${esc(D.chip(name[0].toUpperCase() + name.slice(1), at.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit", timeZone: tz }), p.days))}</b></span><i>${esc(D.apply)}</i></button>` : ""; };

  // ================================================================ приглашение организатора
  async function pageInvite() {
    const page = x.mount(`${x.inkSpot}${x.sceneHtml(esc(D.inv))}<div class="ink hero golden gift-two">${decor("splat2")}<div aria-hidden="true"><span>${decor("paw")}<small>${esc(D.you)}</small></span><em>+</em><span>${decor("paw")}<small>${esc(D.friend)}</small></span></div><span class="hero-title">${esc(D.inv_t)}</span>${decor("drips")}</div><div id="body"><div class="skel"></div></div><button type="button" class="btn block" id="fallbackMain" hidden></button>`);
    const cat = x.klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("wave", say, D.inv_say); cat.tips(say);
    let d;
    try { d = await api("GET", "/api/invites"); } catch (e) { $("#body", page).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; return; }
    $("#body", page).innerHTML = `<ol class="how-team">${D.steps(d).map(([a, b]) => `<li><b>${esc(a)}</b><small>${esc(b)}</small></li>`).join("")}</ol>
      ${d.came || d.earned ? `<div class="team-num two section"><div><b>${d.came}</b><span>${esc(D.came(d.came))}</span></div><div><b>${d.earned}</b><span>${esc(D.earned(d.earned))}</span></div></div>` : ""}
      ${d.invited ? `<p class="gold-free">${ICON.gift}<span>${esc(d.gifted ? D.gifted : D.guest(d))}</span></p>` : ""}
      <button type="button" class="link-box" id="copy"><span class="mono">${esc(d.link.replace(/^https:\/\//, ""))}</span>${ICON.copy}</button>`;
    $("#copy", page).addEventListener("click", () => x.copyText(d.link, D.copied));
    x.setMain(D.send, () => { x.haptic(); x.openTg(`https://t.me/share/url?url=${encodeURIComponent(d.link)}&text=${encodeURIComponent(D.inv_text)}`); }, true);
  }

  return { D, pageBrand, pageAdvice, pageInvite, preset, presetHtml };
};
