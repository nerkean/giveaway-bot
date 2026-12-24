/* Игры и подарки при создании розыгрыша: режим победы, викторина на входе, мгновенные призы, подарки Telegram.
   Подключается до app.js; помощники приходят в x. Строки и шторки — в том же стиле, что в setup.js. */
window.KlyaksaGames = (x) => {
  "use strict";
  const { $, esc, ICON, decor, API, LANG } = x;
  const RU = LANG === "ru", n = (v, a, b, c) => x.plural(v, a, b, c);
  const T = RU ? {
    how: "Кто победит", modes: { random: ["Случайный", "выберет маяк"], number: ["Угадай число", "кто ближе"], contest: ["Конкурс", "голосование"] },
    golden_ask: { contest: (p) => `Конкурс с голосованием входит в золотой пост. Сделать его золотым за ${p} ⭐? Платить нужно только в конце.`, instant: (p) => `Мгновенные призы входят в золотой пост. Сделать его золотым за ${p} ⭐? Платить нужно только в конце.`, quiz: (p) => `Один вопрос бесплатно, до трёх — в золотом посте. Сделать его золотым за ${p} ⭐? Платить нужно только в конце.`, joint: (p) => `Бесплатно в розыгрыше до двух каналов вместе с партнёрами. Сделать пост золотым за ${p} ⭐ и позвать до десяти? Платить нужно только в конце.` },
    golden_have: "Это входит в золотой пост. Использовать твой?", back_black: "Убрала то, что бывает только в золотом посте",
    num_t: "Угадай число", num_h: "Победит тот, чей ответ ближе. Если ответы равны, решит маяк.", q: "Вопрос", num_ph: "Сколько конфет в банке?", answer: "Правильный ответ", from: "От", to: "До",
    sealed: "Ответ видишь только ты. Участникам я покажу его отпечаток, и подменить число потом не получится. Но в тексте поста его не пиши!", num_bad: "Ответ должен быть внутри диапазона, а в нём — хотя бы три числа.", q_bad: "Напиши вопрос.",
    con_t: "Конкурс с голосованием", con_h: "Люди присылают свои варианты, а победителей выбирают зрители.", con_q: "Задание", con_ph: "Придумай кличку для кота", ideas: ["Придумай кличку для кота", "Подпиши эту картинку", "Расскажи историю в одно предложение"],
    con_rules: ["До 280 символов, без ссылок и @имён", "У каждого зрителя три голоса, за себя нельзя", "Имена авторов скрыты до итогов", "Плохую работу можешь скрыть"],
    line_number: (q, a, b) => `🔢 <b>Угадай число от ${a} до ${b}</b>\n${q}\nПобедит самый близкий ответ.`, line_contest: (q) => `✍️ <b>Конкурс:</b> ${q}\nПобедителей выберут голосованием.`,
    quiz: "Вопрос на входе", quiz_none: "нет", quiz_n: (v) => `${v} ${n(v, "вопрос", "вопроса", "вопросов")}`, quiz_h: "Вступит только тот, кто ответит верно. Отметь правильный вариант кружком.", quiz_ph: ["Как зовут кота канала?", "Второй вопрос", "Третий вопрос"], opt_ph: (i) => `Вариант ${i + 1}`, opt_add: "Ещё вариант", q_add: "Ещё вопрос", q_no: (i) => `Вопрос ${i + 1}`, tries: "Попыток", tries_o: { 1: "Одна", 3: "Три", 0: "Сколько угодно" }, quiz_bad: "Заполни вопрос, хотя бы два разных варианта и отметь верный.", remove: "Убрать", quiz_off: "Без вопроса",
    line_quiz: (q) => `❓ <b>Вопрос на входе:</b> ${q}`, line_quizzes: (v) => `❓ <b>На входе викторина:</b> вопросов — ${v}`,
    instant: "Мгновенные призы", ins_n: (v) => `${v} ${n(v, "приз", "приза", "призов")}`, ins_h: "Участник вступает, стирает чернила пальцем и сразу видит, выиграл ли код. Главные призы разыграются как обычно.", ins_codes: "Коды или ссылки, по одному на строку", ins_ph: "SKIDKA-20\nSKIDKA-20\nKNIGA-1", ins_odds: "Выигрывает", odds: (v) => `каждый ${v}-й`, ins_mean: (c, p) => `${c} ${n(c, "приз хватит", "приза хватит", "призов хватит")} примерно на ${p} участников. Кто выиграл, решает маяк, а не я.`, line_instant: (v) => `⚡️ <b>Мгновенные призы:</b> ${v}. Вступи, сотри чернила и сразу узнай, выиграл ли.`,
    ins_given: (a, b) => `${a} из ${b}`, ins_left: "Осталось", range: "Диапазон", live_past: "запись", live_open: "открыть", live_watch: "Открыть эфир", live_share: "Позвать зрителей", live_text: "Итоги розыгрыша в прямом эфире. Приходи смотреть!", live_screen: "Скопировать ссылку для стрима", live_copied: "Открой её на компьютере: экран готов для OBS",
    live: "Прямой эфир", live_t: "Победителей все увидят одновременно, на общем экране", line_live: "🔴 Итоги в прямом эфире",
    joint: "Вместе с другими каналами", joint_t: "Партнёры получат тот же пост, а ты — их подписчиков", joint_plan: "Когда соберутся партнёры", joint_go: "Позвать партнёров", joint_note: "Партнёров позовёшь на следующем экране. Срок итогов можно поправить перед выпуском.",
    prizes: "Призы по местам", prizes_h: "Напиши приз сам или нажми на коробку и выбери подарок Telegram: я вручу его победителю сама.", gift_pick: "Подарок за место", gift_h: "Победитель нажмёт «Забираю!», и подарок сразу окажется у него в профиле.", gifts: "Подарки", premium: "Telegram Premium", months: (v) => (v === 12 ? "на год" : `на ${v} ${n(v, "месяц", "месяца", "месяцев")}`), own: "Обычный приз", gift_short: "Подарок Telegram", premium_short: (v) => `Premium ${v === 12 ? "на год" : `на ${v} ${v === 6 ? "месяцев" : "месяца"}`}`, gift_name: (e, s) => `Подарок Telegram ${e} за ${s} ⭐`, premium_name: (v) => `Telegram Premium ${v === 12 ? "на год" : `на ${v} ${v === 6 ? "месяцев" : "месяца"}`}`, gift_drop: "Убрать подарок", choose: "Выбрать подарок",
    total: "Подарки", fee: (p) => `Сервис, ${p}%`, sum: "Всего", back: "Отменишь розыгрыш или никто не победит — вернутся все звёзды. Если часть подарков не заберут, они придут тебе.", too_much: (l) => `Все подарки вместе — не дороже ${l} ⭐`, no_repeat: "С подарками Telegram повтор не работает: каждый раз их нужно оплатить.", claim_forced: "Подарок вручается по кнопке «Забираю!», поэтому победитель подтверждает приз за 3 дня. Срок можно поменять.",
    pay_joint: (s) => `Оплатить ${s} ⭐ и позвать`, number_once: "«Угадай число» не повторяется само: ответ после первого раза все уже знают.",
  } : {
    how: "Who wins", modes: { random: ["Random", "the beacon picks"], number: ["Guess a number", "the closest"], contest: ["Contest", "by vote"] },
    golden_ask: { contest: (p) => `Contests with voting come with a golden post. Make it golden for ${p} ⭐? You only pay at the end.`, instant: (p) => `Instant prizes come with a golden post. Make it golden for ${p} ⭐? You only pay at the end.`, quiz: (p) => `One question is free, up to three come with a golden post. Make it golden for ${p} ⭐? You only pay at the end.`, joint: (p) => `Free giveaways have up to two channels, partners included. Make the post golden for ${p} ⭐ and invite up to ten? You only pay at the end.` },
    golden_have: "This comes with a golden post. Use yours?", back_black: "Removed what only golden posts can have",
    num_t: "Guess the number", num_h: "The closest answer wins. The beacon settles ties.", q: "Question", num_ph: "How many sweets are in the jar?", answer: "The right answer", from: "From", to: "To",
    sealed: "Only you can see the answer. I'll show people its fingerprint, so it can't be swapped later. Just don't write it in the post!", num_bad: "The answer must be inside the range, and the range needs at least three numbers.", q_bad: "Write a question.",
    con_t: "Contest with voting", con_h: "People send in their ideas and the audience picks the winners.", con_q: "Task", con_ph: "Come up with a name for the cat", ideas: ["Come up with a name for the cat", "Caption this picture", "Tell a story in one sentence"],
    con_rules: ["Up to 280 characters, no links or @names", "Everyone has three votes, none for yourself", "Authors stay hidden until the results", "You can hide a bad entry"],
    line_number: (q, a, b) => `🔢 <b>Guess the number from ${a} to ${b}</b>\n${q}\nThe closest answer wins.`, line_contest: (q) => `✍️ <b>Contest:</b> ${q}\nThe winners are chosen by vote.`,
    quiz: "Question to join", quiz_none: "none", quiz_n: (v) => `${v} question${v === 1 ? "" : "s"}`, quiz_h: "Only those who answer correctly can join. Mark the right answer with the circle.", quiz_ph: ["What's the channel's cat called?", "Second question", "Third question"], opt_ph: (i) => `Answer ${i + 1}`, opt_add: "Another answer", q_add: "Another question", q_no: (i) => `Question ${i + 1}`, tries: "Attempts", tries_o: { 1: "One", 3: "Three", 0: "Unlimited" }, quiz_bad: "Fill in the question and at least two different answers, and mark the right one.", remove: "Remove", quiz_off: "No question",
    line_quiz: (q) => `❓ <b>Question to join:</b> ${q}`, line_quizzes: (v) => `❓ <b>Quiz to join:</b> ${v} questions`,
    instant: "Instant prizes", ins_n: (v) => `${v} prize${v === 1 ? "" : "s"}`, ins_h: "People join, rub off the ink and see at once if they've won a code. The main prizes are drawn as usual.", ins_codes: "Codes or links, one per line", ins_ph: "SALE-20\nSALE-20\nBOOK-1", ins_odds: "The winner is", odds: (v) => `1 in ${v}`, ins_mean: (c, p) => `${c} prize${c === 1 ? "" : "s"} will last for about ${p} participants. The beacon decides who wins, not me.`, line_instant: (v) => `⚡️ <b>Instant prizes:</b> ${v}. Join, rub off the ink and find out at once.`,
    ins_given: (a, b) => `${a} of ${b}`, ins_left: "Left", range: "Range", live_past: "replay", live_open: "open", live_watch: "Open the show", live_share: "Invite viewers", live_text: "Giveaway results, live. Come and watch!", live_screen: "Copy the link for a stream", live_copied: "Open it on a computer: the screen is ready for OBS",
    live: "Live show", live_t: "Everyone sees the winners at the same time, on a shared screen", line_live: "🔴 Results go live",
    joint: "Together with other channels", joint_t: "Partners get the same post, you get their subscribers", joint_plan: "When the partners gather", joint_go: "Invite partners", joint_note: "You'll invite the partners on the next screen. The end time can be changed before publishing.",
    prizes: "Prizes by place", prizes_h: "Type a prize or tap the box to pick a Telegram gift: I'll hand it to the winner myself.", gift_pick: "Gift for this place", gift_h: "The winner taps “It's mine!” and the gift appears in their profile at once.", gifts: "Gifts", premium: "Telegram Premium", months: (v) => (v === 12 ? "for a year" : `for ${v} months`), own: "A regular prize", gift_short: "Telegram gift", premium_short: (v) => `Premium ${v === 12 ? "for a year" : `for ${v} months`}`, gift_name: (e, s) => `Telegram gift ${e} worth ${s} ⭐`, premium_name: (v) => `Telegram Premium ${v === 12 ? "for a year" : `for ${v} months`}`, gift_drop: "Remove the gift", choose: "Pick a gift",
    total: "Gifts", fee: (p) => `Service, ${p}%`, sum: "Total", back: "If you cancel or nobody wins, all the stars come back. Gifts that nobody claims go to you.", too_much: (l) => `All the gifts together can't cost more than ${l} ⭐`, no_repeat: "Repeating doesn't work with Telegram gifts: they're paid for each time.", claim_forced: "Gifts are handed over with the “It's mine!” button, so winners confirm within 3 days. You can change that.",
    pay_joint: (s) => `Pay ${s} ⭐ and invite`, number_once: "Guessing games don't repeat: everyone knows the answer after the first time.",
  };
  const S = () => x.SETUP;
  // Приз на каждом месте: подарок Telegram называю сама, остальное написал организатор.
  const names = (state) => Array.from({ length: Math.min(state.winners, 10) }, (_, i) => (state.gifts[i] ? giftName(state.gifts[i]) : (state.prizes[i] || "").trim()));
  const listed = (state) => S().tidy(names(state), state.winners);
  const num = (v) => Number(v).toLocaleString(RU ? "ru-RU" : "en-GB");
  const MODE_ICON = { random: ICON.ticket, number: x.svgIcon('<path d="M9.500 4 7.500 20M16.500 4l-2 16M4.500 9h16M3.500 15h16"/>'), contest: x.svgIcon('<path d="M12 20s-7.500-4.500-7.500-10A4.200 4.200 0 0 1 12 7.500 4.200 4.200 0 0 1 19.500 10c0 5.500-7.500 10-7.500 10Z"/>') };
  const BOLT = x.svgIcon('<path d="M13 3 5.500 13.500H12L11 21l7.500-10.500H12L13 3Z"/>'), CAST = x.svgIcon('<circle cx="12" cy="12" r="2.500"/><path d="M7.500 16.500a6.400 6.400 0 0 1 0-9M16.500 7.500a6.400 6.400 0 0 1 0 9M4.700 19.300a10.300 10.300 0 0 1 0-14.600M19.300 4.700a10.300 10.300 0 0 1 0 14.600"/>'), HANDS = x.svgIcon('<path d="M3.500 8.500 8 6.500l4 2 4-2 4.500 2v7L17 17l-4.500 3L8 17l-4.500-1.500v-7ZM12 8.500l-3 3.500 2 1.500 2.500-2 3.500 3.500"/>'), QUIZ = x.svgIcon('<circle cx="12" cy="12" r="8.500"/><path d="M9.700 9.600a2.400 2.400 0 1 1 3.500 2.200c-.8.400-1.200.900-1.200 1.900M12 16.600v.1"/>');

  // ---------------------------------------------------------------- кто победит
  function modeTiles(state, golden) {
    return `<div class="modes" role="radiogroup" aria-label="${esc(T.how)}">${Object.entries(T.modes).map(([k, [name, text]]) => `<button type="button" role="radio" class="mode ${state.mode === k ? "on" : ""}" aria-checked="${state.mode === k}" data-mode="${k}">
        ${MODE_ICON[k]}<b>${esc(name)}</b><small>${esc(text)}</small>${k === "contest" && !golden ? `<i class="tag gilt">${esc(x.GOLD.G.golden)}</i>` : ""}</button>`).join("")}</div>
      ${state.task ? `<button type="button" class="task-line" data-mode="${state.mode}">${ICON.edit}<span>${esc(state.task.q)}${state.mode === "number" ? `<small>${esc(`${num(state.task.lo)}–${num(state.task.hi)}, ${T.answer.toLowerCase()}: ${num(state.task.an)}`)}</small>` : ""}</span></button>` : ""}`;
  }
  const whole = (el) => { const v = el.value.replace(/[\s\u202f\u00a0]/g, ""); return /^-?\d{1,10}$/.test(v) ? Number(v) : null; };
  function numberSheet(state, done) {
    const old = state.mode === "number" && state.task || { q: "", lo: 1, hi: 1000, an: "" };
    const sh = S().sheet(T.num_t, T.num_h, `<label class="opt-field"><span>${esc(T.q)}</span><input class="field" maxlength="200" data-q placeholder="${esc(T.num_ph)}" autocomplete="off" value="${esc(old.q)}"></label>
      <label class="opt-field big-answer"><span>${esc(T.answer)}</span><input class="field" inputmode="numeric" data-an autocomplete="off" placeholder="417" value="${old.an}"></label>
      <div class="two-fields"><label class="opt-field"><span>${esc(T.from)}</span><input class="field" inputmode="numeric" data-lo value="${old.lo}"></label><label class="opt-field"><span>${esc(T.to)}</span><input class="field" inputmode="numeric" data-hi value="${old.hi}"></label></div>
      <p class="seal-note">${ICON.lock}<span>${esc(T.sealed)}</span></p><p class="hint bad" hidden></p>`, () => save());
    const save = (quiet) => {
      const q = $("[data-q]", sh.el).value.trim(), [an, lo, hi] = ["an", "lo", "hi"].map((k) => whole($(`[data-${k}]`, sh.el)));
      const bad = !q ? T.q_bad : [an, lo, hi].includes(null) || an < lo || an > hi || hi - lo < 2 || Math.max(Math.abs(lo), Math.abs(hi)) > 1e9 ? T.num_bad : "";
      const box = $(".bad", sh.el); box.textContent = bad; box.hidden = !bad;
      if (bad) { if (!quiet) x.haptic("error"); return false; }
      state.mode = "number"; state.task = { q, lo, hi, an }; done(); return true;
    };
    sh.el.addEventListener("dismiss", () => save(true));
    // Ответ больше диапазона — расширяем его сами: 1 500 → до 2 000.
    $("[data-an]", sh.el).addEventListener("change", (e) => { const v = whole(e.target), hi = $("[data-hi]", sh.el); if (v !== null && v >= (whole(hi) || 0)) { const step = 10 ** Math.max(1, String(Math.abs(v)).length - 1); hi.value = Math.ceil((v * 1.2) / step) * step; } });
  }
  function contestSheet(state, done) {
    const old = state.mode === "contest" && state.task || { q: "" };
    const sh = S().sheet(T.con_t, T.con_h, `<label class="opt-field"><span>${esc(T.con_q)}</span><textarea class="field" rows="2" maxlength="200" data-q placeholder="${esc(T.con_ph)}">${esc(old.q)}</textarea></label>
      <div class="chips">${T.ideas.map((t) => `<button type="button" class="chip" data-idea>${esc(t)}</button>`).join("")}</div>
      <ul class="rules">${T.con_rules.map((t) => `<li>${decor("paw")}<span>${esc(t)}</span></li>`).join("")}</ul><p class="hint bad" hidden>${esc(T.q_bad)}</p>`, () => save());
    const save = (quiet) => {
      const q = $("[data-q]", sh.el).value.replace(/\s+/g, " ").trim(); $(".bad", sh.el).hidden = !!q;
      if (!q) { if (!quiet) x.haptic("error"); return false; }
      state.mode = "contest"; state.task = { q }; done(); return true;
    };
    sh.el.addEventListener("dismiss", () => save(true));
    sh.el.querySelectorAll("[data-idea]").forEach((b) => b.addEventListener("click", () => { $("[data-q]", sh.el).value = b.textContent; x.haptic("select"); }));
  }

  // ---------------------------------------------------------------- вопрос на входе
  function quizSheet(state, golden, askGolden, changed) {
    const blank = () => ({ q: "", o: ["", ""], a: -1 });
    const list = state.quiz.length ? state.quiz.map((q) => ({ ...q, o: [...q.o] })) : [blank()];
    let now = 0, tries = state.tries;
    const isFull = (q) => { const o = q.o.map((v) => v.trim()).filter(Boolean); return q.q.trim() && o.length >= 2 && q.a >= 0 && (q.o[q.a] || "").trim() && new Set(o.map((v) => v.toLowerCase())).size === o.length; };
    const sh = S().sheet(T.quiz, T.quiz_h, `<div data-body></div><p class="hint bad" hidden>${esc(T.quiz_bad)}</p>${state.quiz.length ? `<button type="button" class="quiet danger" data-off>${esc(T.quiz_off)}</button>` : ""}`, () => save());
    const save = (quiet) => {
      const bad = list.findIndex((q) => !isFull(q)); if (bad >= 0 && quiet) return false;
      $(".bad", sh.el).hidden = bad < 0; if (bad >= 0) { now = bad; draw(); x.haptic("error"); return false; }
      // пустые варианты выбрасываем, номер верного сдвигается вместе с ними
      state.quiz = list.map((q) => { const right = q.o[q.a].trim(), o = q.o.map((v) => v.trim()).filter(Boolean); return { q: q.q.trim(), o, a: o.indexOf(right) }; });
      state.tries = tries; changed(); return true;
    };
    sh.el.addEventListener("dismiss", () => save(true));
    const off = $("[data-off]", sh.el); if (off) off.addEventListener("click", () => { state.quiz = []; x.haptic("warning"); changed(); sh.close(); });
    function draw() {
      const q = list[now], box = $("[data-body]", sh.el);
      box.innerHTML = `${list.length > 1 ? `<div class="chips quiz-tabs">${list.map((_, i) => `<button type="button" class="chip ${i === now ? "on" : ""}" data-tab="${i}">${esc(T.q_no(i))}</button>`).join("")}</div>` : ""}
        <input class="field quiz-q" maxlength="200" data-q placeholder="${esc(T.quiz_ph[now])}" value="${esc(q.q)}" autocomplete="off">
        <div class="quiz-opts" role="radiogroup">${q.o.map((v, i) => `<div class="quiz-opt ${q.a === i ? "on" : ""}"><button type="button" role="radio" class="mark" aria-checked="${q.a === i}" aria-label="${esc(T.opt_ph(i))}" data-a="${i}"></button><input class="field" maxlength="60" data-o="${i}" placeholder="${esc(T.opt_ph(i))}" value="${esc(v)}" autocomplete="off"></div>`).join("")}</div>
        <div class="quiz-acts">${q.o.length < 4 ? `<button type="button" class="chip" data-more>${esc(T.opt_add)}</button>` : ""}${list.length < 3 ? `<button type="button" class="chip" data-next>${esc(T.q_add)}${golden() ? "" : ` <i class="tag gilt">${esc(x.GOLD.G.golden)}</i>`}</button>` : ""}${list.length > 1 ? `<button type="button" class="chip" data-del>${esc(T.remove)}</button>` : ""}</div>
        <div class="opt-field"><span>${esc(T.tries)}</span>${S().chips("tries", T.tries_o, tries)}</div>`;
      $("[data-q]", box).addEventListener("input", (e) => { q.q = e.target.value; });
      box.querySelectorAll("[data-o]").forEach((el) => el.addEventListener("input", () => { q.o[el.dataset.o] = el.value; }));
      box.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => { q.a = Number(b.dataset.a); x.haptic("select"); draw(); }));
      box.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { now = Number(b.dataset.tab); x.haptic("select"); draw(); }));
      const on = (sel, fn) => { const el = $(sel, box); if (el) el.addEventListener("click", () => { x.haptic("select"); fn(); }); };
      on("[data-more]", () => { q.o.push(""); draw(); $(`[data-o="${q.o.length - 1}"]`, box).focus(); });
      on("[data-next]", async () => { if (!golden() && !(await askGolden("quiz"))) return; list.push(blank()); now = list.length - 1; draw(); });
      on("[data-del]", () => { list.splice(now, 1); now = 0; draw(); });
      S().bindChips(box, "tries", (v) => { tries = Number(v); });
    }
    draw();
  }

  // ---------------------------------------------------------------- мгновенные призы
  const ODDS = [3, 5, 10, 20, 50];
  function instantSheet(go, changed) {
    const now = { codes: [...(go.in ? go.in.codes : [])], odds: go.in ? go.in.odds : 10 };
    const sh = S().sheet(T.instant, T.ins_h, `<label class="opt-field"><span>${esc(T.ins_codes)}</span><textarea class="field codes" rows="5" spellcheck="false" autocapitalize="off" placeholder="${esc(T.ins_ph)}">${esc(now.codes.join("\n"))}</textarea></label>
      <div class="opt-field"><span>${esc(T.ins_odds)}</span>${S().chips("odds", Object.fromEntries(ODDS.map((v) => [v, T.odds(v)])), now.odds)}</div><p class="hint" data-mean></p>`, () => save());
    const save = () => { go.in = now.codes.length ? now : null; changed(); return true; }; sh.el.addEventListener("dismiss", save);
    const area = $("textarea", sh.el), mean = $("[data-mean]", sh.el);
    const count = () => { now.codes = S().codeList(area.value).slice(0, 300); mean.hidden = !now.codes.length; mean.textContent = T.ins_mean(now.codes.length, num(now.codes.length * now.odds)); area.style.height = "auto"; area.style.height = Math.max(120, area.scrollHeight + 2) + "px"; };
    area.addEventListener("input", count); S().bindChips(sh.el, "odds", (v) => { now.odds = Number(v); count(); }); count();
  }

  // ---------------------------------------------------------------- призы по местам, в том числе подарки Telegram
  let shop = null;
  const loadShop = async () => (shop = shop || await x.api("GET", "/api/gifts"));
  const giftName = (g) => (g.premium ? T.premium_name(g.premium) : T.gift_name(g.emoji, g.stars));
  const giftShort = (g) => (g.premium ? T.premium_short(g.premium) : T.gift_short);
  const giftArt = (g) => (g.premium ? `<span class="gift-art premium">${ICON.star}</span>` : `<span class="gift-art">${g.thumb ? `<img src="${esc(g.thumb)}" alt="" loading="lazy" onerror="this.replaceWith(document.createTextNode('${esc(g.emoji)}'))">` : esc(g.emoji)}</span>`);
  // Последний приз достаётся всем остальным местам, поэтому и платить за него нужно столько же раз.
  function bill(state) {
    const list = state.gifts.slice(0, listed(state).length), places = list.length;
    let stars = 0;
    if (places) for (let i = 0; i < state.winners; i++) { const g = list[Math.min(i, places - 1)]; if (g) stars += g.stars; }
    const fee = stars ? Math.ceil(stars * (shop ? shop.fee : 10) / 100) : 0;
    return { stars, fee, sum: stars + fee };
  }
  const overLimit = (state) => (shop && bill(state).stars > shop.limit ? T.too_much(num(shop.limit)) : "");
  function prizesSheet(state, changed) {
    const MAX = 10, count = Math.min(state.winners, MAX), list = Array.from({ length: count }, (_, i) => state.prizes[i] || "");
    state.gifts.length = Math.min(state.gifts.length, count);
    const { S: W, MEDALS } = S(), name = (i) => (state.winners === 1 ? W.p_one : i === MAX - 1 && state.winners > MAX ? W.rest(MAX, state.winners) : W.place(i + 1));
    const can = API.me.gifts;
    const sh = S().sheet(T.prizes, can ? T.prizes_h : W.p_hint, `<div class="prize-rows"></div><div class="bill" hidden></div><p class="hint gap" hidden>${esc(W.p_gap)}</p>`, () => {
      const all = listed(state), gap = all.some((v) => !v), over = shop && bill(state).stars > shop.limit; $(".gap", sh.el).hidden = !gap;
      if (gap || over) x.haptic("error"); return !gap && !over;
    });
    function draw(focus) {
      const box = $(".prize-rows", sh.el);
      box.innerHTML = list.map((v, i) => { const g = state.gifts[i];
        return `<div class="prize-row"><span>${MEDALS[i] || i + 1}</span>${g ? `<button type="button" class="gift-chip" data-pick="${i}">${giftArt(g)}<b>${esc(giftShort(g))}</b><i>${num(g.stars)} ⭐</i></button>` : `<input class="field" maxlength="60" data-place="${i}" value="${esc(v)}" aria-label="${esc(name(i))}" autocomplete="off">`}
          ${can ? `<button type="button" class="gift-btn ${g ? "on" : ""}" data-pick="${i}" aria-label="${esc(T.choose)}">${ICON.gift}</button>` : ""}</div>`; }).join("");
      const inputs = [...box.querySelectorAll("[data-place]")];
      const hints = () => inputs.forEach((el) => { const i = Number(el.dataset.place), above = names(state).slice(0, i).map((v, k) => (state.gifts[k] ? giftShort(state.gifts[k]) : v)).reverse().find(Boolean); el.placeholder = i && above ? W.p_same(above) : `${name(i)}: ${W.p_ph[i] || W.p_ph[2]}`; });
      inputs.forEach((el, k) => {
        el.addEventListener("input", () => { list[el.dataset.place] = el.value; state.prizes = [...list]; hints(); sum(); changed(); });
        el.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); (inputs[k + 1] || el).focus(); if (!inputs[k + 1]) el.blur(); } });
      });
      box.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => { x.haptic(); giftSheet(Number(b.dataset.pick), state, () => { draw(); changed(); }); }));
      hints(); sum();
      if (focus !== undefined && inputs[focus]) inputs[focus].focus();
    }
    function sum() {
      const b = bill(state), box = $(".bill", sh.el); box.hidden = !b.stars; if (!b.stars) return;
      const over = shop && b.stars > shop.limit;
      box.innerHTML = `<div><span>${esc(T.total)}</span><b>${num(b.stars)} ⭐</b></div><div><span>${esc(T.fee(shop ? shop.fee : 10))}</span><b>${num(b.fee)} ⭐</b></div><div class="sum"><span>${esc(T.sum)}</span><b>${num(b.sum)} ⭐</b></div><p class="${over ? "over" : ""}">${esc(over ? T.too_much(num(shop.limit)) : T.back)}</p>${over ? "" : `<p>${esc(T.claim_forced)}</p>`}`;
    }
    draw();
  }
  function giftSheet(place, state, picked) {
    const now = state.gifts[place];
    const sh = x.openSheet(`<h2>${esc(T.gift_pick)}</h2><p class="sheet-hint">${esc(T.gift_h)}</p><div data-shop><div class="skel"></div></div>${now ? `<button type="button" class="btn ghost block" data-none>${esc(T.own)}</button>` : ""}`, T.gift_pick);
    const set = (g) => { while (state.gifts.length < place) state.gifts.push(null); state.gifts[place] = g; if (g && !state.claim) state.claim = 72; x.haptic("select"); sh.close(); picked(); };
    if (now) $("[data-none]", sh.el).addEventListener("click", () => set(null));
    loadShop().then((d) => {
      const items = [...d.premium.map((p) => ({ premium: p.months, stars: p.stars })), ...d.gifts], same = (a) => now && (a.premium ? a.premium === now.premium : a.id === now.id);
      const cell = (g, i) => `<button type="button" class="gift ${g.premium ? "wide" : ""} ${same(g) ? "on" : ""}" data-g="${i}">${giftArt(g)}${g.premium ? `<b>${esc(T.months(g.premium))}</b>` : ""}<i>${num(g.stars)} ⭐</i></button>`;
      const box = $("[data-shop]", sh.el);
      box.innerHTML = `<h3 class="shop-t">${esc(T.premium)}</h3><div class="shop three">${items.map((g, i) => (g.premium ? cell(g, i) : "")).join("")}</div><h3 class="shop-t">${esc(T.gifts)}</h3><div class="shop">${items.map((g, i) => (g.premium ? "" : cell(g, i))).join("")}</div>`;
      box.querySelectorAll("[data-g]").forEach((b) => b.addEventListener("click", () => set(items[b.dataset.g])));
    }).catch((e) => { $("[data-shop]", sh.el).innerHTML = `<div class="errors">${esc(x.explain(e))}</div>`; });
  }

  // ---------------------------------------------------------------- вышедший розыгрыш: что в нём за игра
  function infoRows(g) {
    const { row, value } = S(), out = [];
    if (g.mode !== "random" && g.task) out.push(row("task", MODE_ICON[g.mode], T.modes[g.mode][0], value(g.task.q)));
    if (g.quiz) out.push(row("quiz", QUIZ, T.quiz, value(T.quiz_n(g.quiz.length))));
    if (g.instant) out.push(row("instant", BOLT, T.instant, value(T.ins_given(g.instant.given, g.instant.total))));
    if (g.live && g.status !== "cancelled") out.push(row("live", CAST, T.live, value(g.status === "finished" && !g.drawing ? T.live_past : T.live_open)));
    return out.join("");
  }
  function bindInfo(box, g) {
    const on = (key, fn) => { const el = $(`[data-opt="${key}"]`, box); if (el) el.addEventListener("click", () => { x.haptic(); fn(); }); };
    const facts = (rows) => `<div class="recap still">${rows.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>`;
    on("task", () => S().sheet(g.mode === "number" ? T.num_t : T.con_t, g.mode === "number" ? T.num_h : T.con_h, facts([[g.mode === "number" ? T.q : T.con_q, g.task.q], ...(g.mode === "number" ? [[T.answer, num(g.task.answer)], [T.range, `${num(g.task.lo)}–${num(g.task.hi)}`]] : [])])
      + (g.mode === "number" && g.status !== "finished" ? `<p class="seal-note">${ICON.lock}<span>${esc(T.sealed)}</span></p>` : "")));
    on("quiz", () => S().sheet(T.quiz, `${T.tries}: ${T.tries_o[g.quiz_tries || 0].toLowerCase()}`, g.quiz.map((q) => `<div class="quiz-info"><b>${esc(q.q)}</b><ul>${q.o.map((o, i) => `<li class="${i === q.a ? "on" : ""}">${i === q.a ? ICON.check : ""}<span>${esc(o)}</span></li>`).join("")}</ul></div>`).join("")));
    on("instant", () => S().sheet(T.instant, T.ins_h, facts([[T.ins_left, String(Math.max(0, g.instant.total - g.instant.given))], [T.ins_odds, T.odds(g.instant.odds)]])));
    on("live", () => x.openMenu(T.live, [[CAST, T.live_watch, () => x.navigate(`#/live/${g.code}`)], ...(g.live_url ? [[ICON.send, T.live_share, () => x.openTg(`https://t.me/share/url?url=${encodeURIComponent(g.live_url)}&text=${encodeURIComponent(T.live_text)}`)]] : []),
      ...(g.screen ? [[ICON.copy, T.live_screen, () => x.copyText(g.screen, T.live_copied)]] : [])]));
  }

  return { T, infoRows, bindInfo, names, listed, modeTiles, numberSheet, contestSheet, quizSheet, instantSheet, prizesSheet, bill, overLimit, giftName, giftShort, giftArt, loadShop, num, icons: { bolt: BOLT, cast: CAST, hands: HANDS, quiz: QUIZ, mode: MODE_ICON } };
};
