/* Туториал для первого открытия. С каждым шагом чернил на экране больше, в конце они заливают его целиком.
 *
 * Сцена: { art() — картинка на бумаге, run(el, t) — что в ней происходит, mood — настроение Кляксы }.
 * t — таймеры сцены: сами останавливаются при переходе. При отключённых анимациях сцена сразу показывает итог.
 */
(() => {
  "use strict";
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const TEXT = {
    ru: {
      label: "Знакомство с приложением", skip: "Пропустить", next: "Дальше", step: (a, b) => `Шаг ${a} из ${b}`,
      hello: ["Привет, я Клякса", "Провожу розыгрыши в Telegram: собираю участников, не пускаю хитрецов и честно выбираю победителя. Что тебе интереснее?"], own: "Проводить розыгрыши", join: "Участвовать",
      channel: ["Подключи канал", "Вкладка «Каналы» → «Подключить канал». Telegram покажет твои каналы и сам выдаст мне права. Прошу только два: публиковать посты и приглашать людей."],
      post: ["Собери пост за минуту", "Жми чёрную кляксу внизу. Напиши, что разыгрываешь, или возьми шаблон. Потом выбери каналы, срок и призы, а если хочешь, добавь игру: число, конкурс или викторину."],
      crowd: ["Люди вступают сами", "Под постом будет кнопка «Участвовать». Я проверю подписку каждого и запишу его, а ты смотри, как растёт счётчик."],
      twins: ["Твинки не пройдут", "Один человек — одно участие. Второй аккаунт с того же телефона я остановлю. Попробуй сам: найди два одинаковых телефона и нажми на лишний."],
      twins_no: "Это честный участник. Ищи одинаковые чехлы.", twins_yes: "Попался! Так я делаю сама, тебе ловить никого не нужно.",
      drum: ["Честный барабан", "В назначенный час я выберу победителя. Случайное число даёт публичный маяк drand, а не я, поэтому итог может пересчитать любой."], spin: "Крутить", again: "Ещё раз",
      results: ["Итоги без тебя", "Победителей объявлю ответом на твой пост, с картинкой, а захочешь — в прямом эфире. Кто-то не забрал приз вовремя? Он уйдёт следующему в очереди."],
      insight: ["Узнай, что это дало", (p) => `А это уже «Золотые чернила»: кто остался через месяц, сколько стоил подписчик, выход по расписанию и билеты за друзей. ${p.post} ⭐ за розыгрыш или ${p.sub} ⭐ в месяц.`], insight_free: (n) => `Всё, что было до этого шага, бесплатно${n ? `, до ${n} каналов в условиях` : ""}.`,
      map: ["Всё под лапой", "Пять вкладок внизу. Нажми на любую, и я расскажу, что там."],
      map_t: { home: "Самое важное сейчас: ближайшие итоги и что делать дальше.", list: "Все розыгрыши: идущие, завершённые и те, где участвуешь ты.", add: "Новый розыгрыш: текст, срок и готово. Остальное — в «Ещё настройках».", channels: "Твои каналы. Здесь их подключают и отключают.", me: "Золотые чернила, часовой пояс, звуки, поддержка. И этот туториал, если захочешь повторить." },
      ready: ["Готово! Начнём?", "Первый шаг — подключить канал. Это одно касание."], ready_join: ["Готово! Удачи", "Мои розыгрыши узнаешь по кнопке «Участвовать». Всё, где ты участвуешь, собрано во вкладке «Розыгрыши»."],
      sounds: "Включить звуки", sounds_t: "Тихие: барабан, печать и мяу", go: "Подключить канал", look: "Сначала осмотрюсь", done: "Поехали",
      find: ["Нажми «Участвовать»", "Кнопка живёт под постом в канале. Она откроет меня прямо поверх чата, выходить никуда не нужно."],
      terms: ["Выполни условия", "Обычно это подписка на каналы. Подпишись, вернись, и я сама отмечу галочки."],
      human: ["Докажи, что ты не робот", "Я попрошу найти нужную Кляксу. Потренируемся: какая из них радуется?"], human_no: "Не та. Посмотри на лапки!", human_yes: "Она самая! Вот и вся проверка.",
      ticket: ["Получи билет", "На нём твой номер и печать моей лапы. Попроси сообщить об итогах, и я напишу тебе. Победишь — нажми «Забираю!», и приз твой."],
      proof: ["Проверь, что всё честно", "Под итогами есть кнопка «Проверить честность». Страница сама пересчитает результат и покажет твоё место в очереди."],
      a_chan: ["Котики и Ко", "Кофе и книги", "Закрытый клуб"], a_admin: "готово", a_text: "🎁 Разыгрываем худи с Кляксой!", a_when: ["Подписка на канал", "Итоги завтра в 18:00"], a_join: "Участвовать", a_won: "🏆 Итоги розыгрыша", a_reply: "Ответ на пост", a_winner: "Победитель:", a_check: "Проверить честность", a_letter: "Мяу! Ты победил!", a_new: "новых подписок", a_stay: "остались через неделю", a_ticket: "Твой билет", a_place: "место", a_ok: "Итоги сошлись",
    },
    en: {
      label: "Getting started", skip: "Skip", next: "Next", step: (a, b) => `Step ${a} of ${b}`,
      hello: ["Hi, I'm Klyaksa", "I run giveaways in Telegram: gather participants, keep cheaters out and pick the winner fairly. What are you here for?"], own: "To run giveaways", join: "To take part",
      channel: ["Connect a channel", "“Channels” tab → “Connect a channel”. Telegram lists your channels and grants the rights itself. I only ask for two: to post and to invite people."],
      post: ["Build a post in a minute", "Tap the black blot below. Write what you're giving away or take a template. Then pick the channels, the end time and the prizes, and add a game if you like: a number, a contest or a quiz."],
      crowd: ["People join by themselves", "There's a “Join” button under the post. I check everyone's subscription and sign them up while you watch the counter grow."],
      twins: ["No second accounts", "One person, one entry. I stop a second account from the same phone. Try it: find two identical phones and tap the extra one."],
      twins_no: "That's an honest participant. Look for matching cases.", twins_yes: "Gotcha! I do this myself, you don't have to catch anyone.",
      drum: ["A fair drum", "At the set time I pick the winner. The random number comes from the public drand beacon, not from me, so anyone can recalculate it."], spin: "Spin", again: "Once more",
      results: ["Results without you", "I announce the winners as a reply to your post, with a picture, or in a live show if you like. Prize not claimed in time? It goes to the next in line."],
      insight: ["See what it brought", (p) => `This is Golden Ink: who stayed after a month, the price of a subscriber, a schedule and friend tickets. ${p.post} ⭐ per giveaway or ${p.sub} ⭐ a month.`], insight_free: (n) => `Everything before this step is free${n ? `, with up to ${n} required channels` : ""}.`,
      map: ["Everything at paw", "Five tabs at the bottom. Tap any of them and I'll explain."],
      map_t: { home: "What matters now: the next results and what to do next.", list: "All giveaways: running, finished and the ones you joined.", add: "A new giveaway: text, end time, done. The rest is in “More settings”.", channels: "Your channels. Connect and disconnect them here.", me: "Golden Ink, time zone, sounds, support. And this tour, if you want it again." },
      ready: ["Ready! Shall we?", "The first step is to connect a channel. It takes one tap."], ready_join: ["Ready! Good luck", "You'll know my giveaways by the “Join” button. Everything you've joined is in the “Giveaways” tab."],
      sounds: "Turn sounds on", sounds_t: "Quiet ones: drum, stamp and a meow", go: "Connect a channel", look: "I'll look around first", done: "Let's go",
      find: ["Tap “Join”", "The button lives under the post in the channel. It opens me right over the chat, no need to leave."],
      terms: ["Meet the conditions", "Usually it's subscribing to channels. Subscribe, come back, and I'll tick the boxes."],
      human: ["Prove you're not a robot", "I'll ask you to find the right Klyaksa. Let's practise: which one is happy?"], human_no: "Not her. Look at the paws!", human_yes: "That's her! And that's the whole check.",
      ticket: ["Get your ticket", "It has your number and my paw stamp. Ask me to message you the results. If you win, tap “It's mine!” and the prize is yours."],
      proof: ["Check that it's fair", "There's a “Check fairness” button under the results. The page recalculates everything and shows your place in the queue."],
      a_chan: ["Cats & Co", "Coffee and books", "Private club"], a_admin: "done", a_text: "🎁 Win a Klyaksa hoodie!", a_when: ["Subscribe to the channel", "Results tomorrow at 18:00"], a_join: "Join", a_won: "🏆 Giveaway results", a_reply: "Reply to the post", a_winner: "The winner:", a_check: "Check fairness", a_letter: "Meow! You won!", a_new: "new subscriptions", a_stay: "stayed after a week", a_ticket: "Your ticket", a_place: "place", a_ok: "The results match",
    },
  };
  const NAMES = ["@alina_k", "@maxon", "@tanya_s", "@bookworm", "@kofeman", "@oleg77", "@mi_mi_mi", "@pasha_g", "@sonya", "@vera"];

  function open(o) {
    const T = TEXT[o.lang] || TEXT.en, { calm, decor, ICON } = o;
    const wave = (n) => `<svg class="wave w${n}" viewBox="0 0 1200 40" preserveAspectRatio="none" aria-hidden="true"><path fill="currentColor" d="M0,${n === 1 ? 22 : 16} C75,${n === 1 ? 6 : 28} 125,${n === 1 ? 34 : 4} 200,20 S325,${n === 1 ? 8 : 32} 400,20 S525,34 600,${n === 1 ? 22 : 16} C675,${n === 1 ? 6 : 28} 725,${n === 1 ? 34 : 4} 800,20 S925,${n === 1 ? 8 : 32} 1000,20 S1125,34 1200,${n === 1 ? 22 : 16} V40 H0Z"/></svg>`;
    const root = document.createElement("div");
    root.className = "tour"; root.setAttribute("role", "dialog"); root.setAttribute("aria-modal", "true"); root.setAttribute("aria-label", T.label);
    root.innerHTML = `<div class="tour-top"><div class="tour-bar" id="tourBar"></div><button type="button" id="tourSkip">${esc(T.skip)}</button></div>
      <div class="tour-stage"><div class="tour-box"><div class="tour-art" id="tourArt" aria-hidden="true"></div><div class="tour-cat" id="tourCat"></div></div></div>
      <div class="tour-ink">${wave(2)}${wave(1)}<div class="tour-copy" id="tourCopy" aria-live="polite"></div><div class="tour-acts" id="tourActs"></div></div>`;
    document.body.appendChild(root); document.body.classList.add("touring");
    const $ = (s, el = root) => el.querySelector(s), $$ = (s, el = root) => [...el.querySelectorAll(s)];
    const art = $("#tourArt"), copy = $("#tourCopy"), acts = $("#tourActs"), cat = o.klyaksa();
    $("#tourCat").appendChild(cat);

    // ------------------------------------------------ картинки
    const blob = (text, cls = "") => `<span class="t-ava ${cls}">${text}</span>`;
    const post = (button, extra = "") => `<div class="t-post"><div class="t-photo">${decor("splat2")}${decor("paw")}</div><p class="t-text"></p>${extra}<div class="t-btn">${button}</div></div>`;
    const phone = (skin, i) => `<button type="button" class="t-phone s${skin}" data-i="${i}"><i></i><span></span></button>`;
    const say = (text) => { const p = $("p", copy); p.classList.remove("swap"); void p.offsetWidth; p.classList.add("swap"); p.textContent = text; };

    const SCENES = {
      hello: { mood: "wave", cat: "rise", art: () => `<i class="t-drop"></i>${decor("splat")}` , run(el, t) { t.after(560, () => o.haptic("soft")); } },
      channel: { mood: "hero", cat: "right", art: () => `<div class="t-card">${T.a_chan.map((n, i) => `<div class="t-row" data-i="${i}">${blob(esc(n[0]), i === 1 ? "alt" : "")}<b>${esc(n)}</b><i class="t-mark">${ICON.check}</i></div>`).join("")}</div>${decor("paw", "t-hand")}<span class="t-stamp">${esc(T.a_admin)}</span>`,
        run(el, t) {
          const pick = () => { $(".t-row", el).classList.add("on"); el.classList.add("picked"); cat.setMood("win"); };
          if (calm) return pick();
          t.after(500, () => el.classList.add("reach")); t.after(1350, () => { o.haptic("soft"); pick(); }); t.after(3600, () => cat.setMood("hero"));
        } },
      post: { mood: "check", cat: "right", art: () => post(esc(T.a_join), `<ul>${T.a_when.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`),
        run(el, t) {
          const letters = Array.from(T.a_text), out = $(".t-text", el);
          const finish = () => { out.textContent = T.a_text; el.classList.add("typed"); };
          if (calm) return finish();
          let n = 0; t.after(500, () => t.every(48, (stop) => { out.textContent = letters.slice(0, ++n).join(""); if (n >= letters.length) { stop(); finish(); cat.setMood("hero"); } }));
        } },
      crowd: { mood: "win", cat: "right", art: () => `<div class="t-crowd">${Array.from({ length: 13 }, (_, i) => blob("АМОВКСЛДТЯНРГ"[i], i % 3 === 1 ? "alt" : "")).join("")}</div><b class="t-count">0</b><div class="t-btn wide">${esc(T.a_join)}</div>`,
        run(el, t) {
          const all = $$(".t-ava", el), count = $(".t-count", el);
          if (calm) { all.forEach((x) => x.classList.add("in")); count.textContent = "128"; return; }
          all.forEach((x, i) => t.after(350 + i * 170, () => x.classList.add("in")));
          let n = 0; t.after(400, () => t.every(40, (stop) => { n = Math.min(128, n + 1 + Math.floor(n / 26)); count.textContent = n; if (n === 128) { stop(); count.classList.add("pop"); o.haptic("soft"); } }));
        } },
      twins: { mood: "check", cat: "right", touch: true, art: () => `<div class="t-phones">${[1, 2, 3, 2, 4].map(phone).join("")}</div>`,
        run(el, t) {
          let caught = false;
          $$(".t-phone", el).forEach((b) => b.addEventListener("click", () => {
            if (caught) return;
            if (!b.classList.contains("s2")) { b.classList.remove("no"); void b.offsetWidth; b.classList.add("no"); o.haptic("warning"); say(T.twins_no); return; }
            caught = true; b.classList.add("out"); b.insertAdjacentHTML("beforeend", decor("paw")); cat.setMood("win");
            t.after(calm ? 0 : 170, () => { o.haptic("heavy"); o.sound.play("thud", 0.6); }); say(T.twins_yes);
          }));
          if (!calm) t.after(4500, () => { if (!caught) $$(".s2", el).forEach((b) => b.classList.add("hint")); });
        } },
      drum: { mood: "check", cat: "right", touch: true, art: () => `<div class="t-drum"><div class="drum-win"><div id="tourReel"><b>${esc(NAMES[0])}</b></div></div></div><button type="button" class="t-spin">${esc(T.spin)}</button>`,
        run(el, t) {
          const button = $(".t-spin", el), reelBox = $("#tourReel", el); let reel = null;
          button.addEventListener("click", async () => {
            if (o.sound.on) o.sound.arm();
            button.disabled = true; el.classList.remove("won"); cat.setMood("check"); o.haptic("soft");
            reel = o.spinReel(reelBox, NAMES); await reel.land(NAMES[Math.floor(Math.random() * NAMES.length)]);
            if (!el.isConnected || !root.isConnected || !button.isConnected) return;
            el.classList.add("won"); cat.setMood("win"); o.haptic("success"); o.sound.play("meow", 0.5); button.disabled = false; button.textContent = T.again;
          });
          t.onStop(() => reel && reel.stop());
        } },
      results: { mood: "hero", cat: "right", art: () => `<div class="t-chat"><small>${esc(T.a_reply)}</small><b>${esc(T.a_won)}</b><p>${esc(T.a_winner)} <u>@tanya_s</u></p><div class="t-btn">${esc(T.a_check)}</div></div><div class="t-letter">${decor("crown")}<span>${esc(T.a_letter)}</span></div>`,
        run(el, t) { const show = () => { el.classList.add("sent"); cat.setMood("win"); }; calm ? show() : t.after(1300, () => { show(); o.haptic("soft"); }); } },
      insight: { mood: "hero", cat: "right", art: () => `<div class="t-chart">${[22, 34, 28, 52, 46, 71, 88].map((h, i) => `<i style="--h:${h}%;--d:${i * 90}ms"></i>`).join("")}</div><div class="t-gain"><b>+<span>39</span></b><small>${esc(T.a_new)}</small></div><div class="t-stay"><b>82%</b><small>${esc(T.a_stay)}</small></div>`,
        run(el, t) {
          el.classList.add("grow"); if (calm) return;
          const n = $(".t-gain span", el); let k = 0; n.textContent = 0; t.after(300, () => t.every(32, (stop) => { n.textContent = ++k; if (k === 39) stop(); }));
        } },
      map: { mood: "hero", cat: "center", touch: true, art: () => `<div class="t-nav">${o.navItems.map(([key, icon, name]) => `<button type="button" data-key="${key}" class="${key === "add" ? "plus" : ""}">${key === "add" ? decor("blot") : ""}<i>${icon}</i><span>${esc(name)}</span></button>`).join("")}</div>`,
        run(el, t) {
          const all = $$("[data-key]", el); let auto = true;
          const show = (b) => { all.forEach((x) => x.classList.toggle("on", x === b)); say(T.map_t[b.dataset.key]); };
          all.forEach((b) => b.addEventListener("click", () => { auto = false; o.haptic("select"); show(b); }));
          if (!calm) { let i = -1; t.after(1700, () => t.every(2600, (stop) => { if (!auto) return stop(); show(all[++i % all.length]); if (i === all.length - 1) stop(); })); }
        } },
      find: { mood: "wave", cat: "right", art: () => post(esc(T.a_join)), run(el, t) { $(".t-text", el).textContent = T.a_text; el.classList.add("typed"); if (calm) return; t.after(700, () => el.insertAdjacentHTML("beforeend", decor("paw", "t-hand low"))); t.after(1700, () => { el.classList.add("pressed"); o.haptic("soft"); cat.setMood("win"); }); } },
      terms: { mood: "check", cat: "right", art: () => `<div class="t-card">${T.a_chan.slice(0, 2).map((n, i) => `<div class="t-row" data-i="${i}">${blob(esc(n[0]), i === 1 ? "alt" : "")}<b>${esc(n)}</b><i class="t-mark">${ICON.check}</i></div>`).join("")}</div>`,
        run(el, t) { const rows = $$(".t-row", el); rows.forEach((r, i) => calm ? r.classList.add("on") : t.after(900 + i * 900, () => { r.classList.add("on"); o.haptic("soft"); if (i === rows.length - 1) cat.setMood("win"); })); } },
      human: { mood: "none", cat: "hide", touch: true, art: () => `<div class="t-cats">${["sad", "win", "check"].map((m) => `<button type="button" data-m="${m}">${(window.KLYAKSA || {})[m] || ""}</button>`).join("")}</div>`,
        run(el) {
          $$("button", el).forEach((b) => b.addEventListener("click", () => {
            const yes = b.dataset.m === "win"; b.classList.remove("no"); void b.offsetWidth; b.classList.add(yes ? "yes" : "no");
            o.haptic(yes ? "success" : "warning"); say(yes ? T.human_yes : T.human_no);
          }));
        } },
      ticket: { mood: "win", cat: "right", art: () => `<div class="t-ticket"><b>${esc(T.a_text)}</b><div><small>${esc(T.a_ticket)}</small><u>7f3a 91c2 e05d</u></div><span class="t-paw">${decor("paw")}</span></div>`,
        run(el, t) { calm ? el.classList.add("stamped") : t.after(800, () => { el.classList.add("stamped"); t.after(170, () => { o.haptic("heavy"); o.sound.play("thud", 0.6); }); }); } },
      proof: { mood: "check", cat: "right", art: () => `<div class="t-card">${["@tanya_s", "@bookworm", "@maxon"].map((n, i) => `<div class="t-row" data-i="${i}"><span class="t-ava">${i + 1}</span><b>${n}</b><i class="t-mark">${ICON.check}</i></div>`).join("")}</div><span class="t-stamp">${esc(T.a_ok)}</span>`,
        run(el, t) { const done = () => { el.classList.add("picked"); cat.setMood("win"); }; if (calm) { $(".t-row", el).classList.add("on"); return done(); } t.after(900, () => $(".t-row", el).classList.add("on")); t.after(1700, () => { done(); o.haptic("soft"); }); } },
      ready: { mood: "win", full: true, art: () => "", run() {} },
      ready_join: { mood: "win", full: true, art: () => "", run() {} },
    };
    const PATHS = { own: ["hello", "channel", "post", "crowd", "twins", "drum", "results", "insight", "map", "ready"], join: ["hello", "find", "terms", "human", "ticket", "proof", "ready_join"] };

    // ------------------------------------------------ движение по шагам
    let path = PATHS.own, at = 0, stops = [], closed = false;
    const timers = () => {
      const t = {
        onStop: (fn) => stops.push(fn),
        after(ms, fn) { const id = setTimeout(fn, ms); stops.push(() => clearTimeout(id)); },
        every(ms, fn) { const id = setInterval(() => fn(() => clearInterval(id)), ms); stops.push(() => clearInterval(id)); },
      };
      return t;
    };
    const stop = () => { stops.forEach((fn) => fn()); stops = []; };
    const button = (text, fn, cls = "") => { const b = document.createElement("button"); b.type = "button"; b.className = `tour-btn ${cls}`; b.textContent = text; b.addEventListener("click", fn); acts.appendChild(b); return b; };

    function show(i) {
      stop(); at = i;
      const key = path[i], scene = SCENES[key], [title, body] = T[key], full = !!scene.full;
      root.classList.toggle("full", full); root.classList.toggle("golden", key === "insight"); root.classList.toggle("first", i === 0);
      root.style.setProperty("--fill", path.length > 1 ? i / (path.length - 1) : 0);
      $("#tourBar").innerHTML = path.slice(1).map((_, n) => `<i class="${n < i ? "on" : ""}">${decor("stroke")}</i>`).join("");
      $("#tourBar").setAttribute("aria-label", i ? T.step(i, path.length - 1) : "");
      art.className = `tour-art s-${key}`; art.innerHTML = scene.art();
      art.toggleAttribute("aria-hidden", !scene.touch); if (!scene.touch) art.setAttribute("aria-hidden", "true");
      $("#tourCat").className = `tour-cat c-${full ? "hide" : scene.cat}`; if (scene.mood !== "none") cat.setMood(scene.mood);
      copy.innerHTML = `${full ? `<div class="tour-end">${decor("splat2")}</div>` : ""}<h2>${esc(title)}</h2><p>${esc(typeof body === "function" ? body(o.prices || { post: 50, sub: 150 }) : body)}</p>${key === "insight" ? `<p class="free">${esc(T.insight_free(o.limit))}</p>` : ""}`;
      acts.innerHTML = "";
      if (key === "hello") {
        button(T.own, () => { path = PATHS.own; o.haptic(); show(1); }); button(T.join, () => { path = PATHS.join; o.haptic(); show(1); }, "soft");
      } else if (full) {
        const end = o.klyaksa(); end.classList.add("inverse"); end.setMood("win"); $(".tour-end").appendChild(end);
        const sw = document.createElement("button"); sw.type = "button"; sw.className = "switch"; sw.setAttribute("role", "switch"); sw.setAttribute("aria-checked", o.sound.on);
        sw.innerHTML = `${ICON.sound}<span>${esc(T.sounds)}<small>${esc(T.sounds_t)}</small></span><i></i>`;
        sw.addEventListener("click", () => { o.sound.set(!o.sound.on); o.haptic("select"); sw.setAttribute("aria-checked", o.sound.on); if (o.sound.on) setTimeout(() => o.sound.play("meow", 0.5), 260); });
        acts.appendChild(sw);
        if (key === "ready") { button(T.go, () => close("#/channels")); button(T.look, () => close(), "soft"); } else button(T.done, () => close());
        o.haptic("success");
      } else button(T.next, () => { o.haptic(); show(at + 1); });
      o.onStep(i === 0); fit();
      scene.run(art, timers());
      const first = $(".tour-btn", acts); if (first && i) first.focus({ preventScroll: true });
    }
    // Картинки нарисованы в рамке 340×320 и масштабируются под свободное место.
    function fit() {
      const stage = $(".tour-stage"), scale = Math.min(1.2, stage.clientWidth / 340, stage.clientHeight / 320);
      root.style.setProperty("--s", Math.max(0.5, scale).toFixed(3));
    }
    const back = () => { if (at) { o.haptic("select"); show(at - 1); } };
    function remove() { if (closed) return; closed = true; stop(); removeEventListener("resize", fit); removeEventListener("keydown", keys); root.remove(); document.body.classList.remove("touring"); }
    function close(next) { if (closed) return; if (calm) { remove(); o.onClose(next); return; } root.classList.add("bye"); setTimeout(() => { remove(); o.onClose(next); }, 260); }
    const keys = (e) => { if (e.key === "ArrowRight" && at && at < path.length - 1) show(at + 1); else if (e.key === "ArrowLeft") back(); else if (e.key === "Escape") close(); };
    $("#tourSkip").addEventListener("click", () => close());
    addEventListener("resize", fit); addEventListener("keydown", keys);
    let start = null; // листать можно и пальцем
    root.addEventListener("pointerdown", (e) => { start = [e.clientX, e.clientY]; });
    root.addEventListener("pointerup", (e) => {
      if (!start) return;
      const dx = e.clientX - start[0], dy = e.clientY - start[1]; start = null;
      if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      if (dx > 0) back(); else if (at && at < path.length - 1) { o.haptic(); show(at + 1); }
    });
    show(0);
    return { back, close, remove };
  }
  window.KlyaksaTour = { open };
})();
