/* Игры участника: вопросы на входе, «угадай число», конкурс с голосованием, мгновенный приз под чернилами.
   Здесь же работы конкурса для организатора. Подключается до app.js; помощники приходят в x. */
window.KlyaksaPlay = (x) => {
  "use strict";
  const { $, esc, ICON, decor, LANG, api } = x;
  const RU = LANG === "ru", n = (v, a, b, c) => x.plural(v, a, b, c);
  const num = (v) => Number(v).toLocaleString(RU ? "ru-RU" : "en-GB");
  const P = RU ? {
    quiz: "Вопрос на входе", quizzes: "Вопросы на входе", quiz_of: (a, b) => `Вопрос ${a} из ${b}`, quiz_t: "Ответь верно, и дверь откроется", tries: (k) => `осталось попыток: ${k}`, go: "Ответить", done: "Готово",
    say: "Подумай и выбери ответ.", right: ["Верно!", "В точку!", "Знаешь толк!"], wrong: "Не то. Попробуй ещё!", wrong_last: "Не то. Осталась одна попытка!", out: "Попытки закончились. Бывает!", pass: "Всё верно, проходи!",
    guess: "Твой ответ", guess_ph: (a, b) => `от ${a} до ${b}`, guess_bad: "Впиши целое число из диапазона.", sealed: "Верный ответ уже запечатан, и подменить его нельзя. После итогов я его открою, а ты сможешь сверить отпечаток:",
    work: "Твой вариант", work_ph: "Пиши здесь. Можно с юмором!", work_bad: "Напиши хотя бы пару символов.", change: "Изменить", save: "Сохранить", saved: "Сохранила", mine_guess: "Твой ответ", mine_work: "Твоя работа", hidden: "Организатор скрыл её от голосования.",
    until: "Менять ответ можно до самых итогов.", need_quiz: "Осталось ответить на вопрос.", need_guess: "Осталось назвать число. Как думаешь, сколько?", need_work: "Осталось придумать свой вариант!",
    vote_go: "Выбирать победителей", vote_t: (k) => `${k} ${n(k, "работа ждёт", "работы ждут", "работ ждут")} голосов`, vote_none: "Работ пока нет. Стань первым!", board: "Все работы и голоса", board_t: "Кто сколько собрал",
    answer: "Правильный ответ", you: "ты", hit: "В точку! Ровно столько и было.", off: (k) => `Твой ответ отличается на ${k}.`, votes: (k) => `${k} ${n(k, "голос", "голоса", "голосов")}`, w_guess: (v) => `ответ ${v}`, my_votes: (k) => `Твоя работа набрала ${k} ${n(k, "голос", "голоса", "голосов")}.`,
    works: "Голосование", works_say: (k) => (k ? `${n(k, "Остался", "Осталось", "Осталось")} ${k} ${n(k, "голос", "голоса", "голосов")}. Кому лапу?` : "Все голоса розданы. Мур!"), works_over: "Голоса посчитаны!", works_shut: "Приём голосов закрыт, считаю.", works_empty: "Работ пока нет", works_empty_t: "Как только кто-нибудь пришлёт свою, она появится здесь.",
    of: (a, b) => `${a} из ${b}`, own: "Это твоя работа. За неё голосуют другие.", give: "Отдать голос", back: "Забрать голос", next: "Следующая", prev: "Предыдущая", flag: "Пожаловаться на работу", flag_ask: "Пожаловаться на эту работу? Организатор её проверит.", rules: "Имена авторов откроются после итогов. Голос можно забрать и отдать другому.", picked: "Твои голоса", noname: "без @username", got: (k) => `Твоя работа: ${k} ${n(k, "голос", "голоса", "голосов")}`,
    ins: "Мгновенные призы", ins_t: (l, t, o) => `Осталось ${l} из ${t}. Выигрывает каждый ${o}-й. Вступи, сотри чернила и сразу узнай.`, ins_over: "Мгновенные призы закончились, но главные ещё впереди.", rub: "Сотри чернила", rub_t: "Под ними может быть приз", rub_for: "Стереть за меня", wait: "Проявляется…", wait_t: (r) => `Решает маяк случайности, раунд ${r}. Это пара секунд.`, silent: "Маяк задумался. Загляни чуть позже: результат никуда не денется.",
    won: "Есть приз!", won_t: "Нажми на код, чтобы скопировать. Он останется здесь.", lost: "Здесь пусто", lost_t: "Зато билет на главный приз у тебя в лапах.", missed: "Число твоё, а призы уже разобрали", missed_t: "Обидно! Главный розыгрыш ещё впереди.",
    live: "Итоги в прямом эфире", live_t: "Победителей все увидят одновременно", live_on: "Прямой эфир идёт!", live_go: "Смотреть эфир", replay: "Посмотреть, как это было", replay_t: "Запись эфира с итогами",
    tab: "Работы", t_flags: (k) => `жалоб: ${k}`, t_hidden: "скрыта", hide: "Скрыть", show: "Вернуть", t_none: "Работ пока нет", t_none_t: "Они появятся, когда участники пришлют свои варианты.", t_hint: "Скрытая работа не участвует в голосовании и не победит. Автор узнает, что она скрыта.",
  } : {
    quiz: "Question to join", quizzes: "Questions to join", quiz_of: (a, b) => `Question ${a} of ${b}`, quiz_t: "Answer it right and you're in", tries: (k) => `attempts left: ${k}`, go: "Answer", done: "Done",
    say: "Think and pick an answer.", right: ["Right!", "Spot on!", "You know your stuff!"], wrong: "Not that one. Try again!", wrong_last: "Not that one. One attempt left!", out: "You're out of attempts. It happens!", pass: "All correct, come in!",
    guess: "Your answer", guess_ph: (a, b) => `from ${a} to ${b}`, guess_bad: "Enter a whole number within the range.", sealed: "The right answer is already sealed and can't be swapped. I'll open it after the results, and you can compare its fingerprint:",
    work: "Your entry", work_ph: "Write here. Make it fun!", work_bad: "Write at least a couple of characters.", change: "Change", save: "Save", saved: "Saved", mine_guess: "Your answer", mine_work: "Your entry", hidden: "The organizer has hidden it from the vote.",
    until: "You can change it right up to the results.", need_quiz: "Just the question left.", need_guess: "Just name a number. How many, do you think?", need_work: "Just come up with your entry!",
    vote_go: "Pick the winners", vote_t: (k) => `${k} ${k === 1 ? "entry is" : "entries are"} waiting for votes`, vote_none: "No entries yet. Be the first!", board: "All entries and votes", board_t: "Who got how many",
    answer: "The right answer", you: "you", hit: "Spot on! Exactly that many.", off: (k) => `Your answer was off by ${k}.`, votes: (k) => `${k} vote${k === 1 ? "" : "s"}`, w_guess: (v) => `answered ${v}`, my_votes: (k) => `Your entry got ${k} vote${k === 1 ? "" : "s"}.`,
    works: "Voting", works_say: (k) => (k ? `${k} vote${k === 1 ? "" : "s"} left. Who gets a paw?` : "All votes given. Purr!"), works_over: "The votes are counted!", works_shut: "Voting is closed, I'm counting.", works_empty: "No entries yet", works_empty_t: "As soon as someone sends theirs, it will show up here.",
    of: (a, b) => `${a} of ${b}`, own: "This one is yours. Others vote for it.", give: "Vote", back: "Take the vote back", next: "Next", prev: "Previous", flag: "Report this entry", flag_ask: "Report this entry? The organizer will check it.", rules: "Authors are revealed after the results. You can take a vote back and give it to someone else.", picked: "Your votes", noname: "no @username", got: (k) => `Your entry: ${k} vote${k === 1 ? "" : "s"}`,
    ins: "Instant prizes", ins_t: (l, t, o) => `${l} of ${t} left, 1 in ${o} wins. Join, rub off the ink and find out at once.`, ins_over: "The instant prizes are gone, but the main ones are still ahead.", rub: "Rub off the ink", rub_t: "There may be a prize under it", rub_for: "Do it for me", wait: "Developing…", wait_t: (r) => `The randomness beacon decides, round ${r}. It takes a few seconds.`, silent: "The beacon is taking its time. Come back a bit later: the result won't go anywhere.",
    won: "It's a prize!", won_t: "Tap the code to copy it. It stays here.", lost: "Nothing here", lost_t: "But you still hold a ticket for the main prize.", missed: "Your number came up, but the prizes are gone", missed_t: "What a shame! The main draw is still ahead.",
    live: "Results go live", live_t: "Everyone sees the winners at the same time", live_on: "The live show is on!", live_go: "Watch live", replay: "Watch how it went", replay_t: "A replay of the results show",
    tab: "Entries", t_flags: (k) => `reports: ${k}`, t_hidden: "hidden", hide: "Hide", show: "Bring back", t_none: "No entries yet", t_none_t: "They'll appear when participants send theirs.", t_hint: "A hidden entry leaves the vote and can't win. Its author will see that it's hidden.",
  };
  const icons = () => x.GAMES.icons;

  // ================================================================ задания до вступления
  const quizDone = (g) => !g.quiz || g.quiz.free || g.quiz.done >= g.quiz.questions.length;
  const parseGuess = (text, task) => { const v = String(text).replace(/[\s\u202f\u00a0]/g, ""); const k = /^-?\d{1,10}$/.test(v) ? Number(v) : NaN; return k >= task.lo && k <= task.hi ? k : null; };
  // Чего не хватает, кроме подписок: quiz | word | guess | work | null.
  function missing(g, draft) {
    if (!quizDone(g)) return "quiz";
    if (g.word && !draft.word.trim()) return "word";
    if (g.mode === "number" && parseGuess(draft.guess, g.task) === null) return "guess";
    if (g.mode === "contest" && draft.work.trim().length < 2) return "work";
    return null;
  }
  const extras = (g) => [g.quiz && !g.quiz.free, g.word, g.mode === "number" || g.mode === "contest"].filter(Boolean).length;
  const answer = (g, draft) => ({ ...(g.word ? { word: draft.word } : {}), ...(g.mode === "number" ? { guess: parseGuess(draft.guess, g.task) } : {}), ...(g.mode === "contest" ? { work: draft.work.trim() } : {}) });
  const sealHtml = (task) => `<p class="seal">${ICON.lock}<span>${esc(P.sealed)} <b class="mono">${esc(task.seal.slice(0, 12))}…</b></span></p>`;

  function rowsHtml(g, draft) {
    const quiz = g.quiz && !g.quiz.free ? (() => {
      const ok = quizDone(g), many = g.quiz.questions.length > 1;
      return `<div class="row task ${ok ? "on" : ""}"><div class="avatar">${icons().quiz}</div><div class="title">${esc(many && ok ? P.quizzes : many ? P.quiz_of(Math.min(g.quiz.done + 1, g.quiz.questions.length), g.quiz.questions.length) : P.quiz)}
        <small>${esc(ok ? P.done : g.quiz.left !== null ? P.tries(g.quiz.left) : P.quiz_t)}</small></div>${ok ? `<div class="mark"></div>` : `<button type="button" class="btn sm" id="quizGo">${esc(P.go)}</button>`}</div>`;
    })() : "";
    const play = g.mode === "number" ? `<div class="word-row play-row"><label for="guess">${icons().mode.number}<span>${esc(P.guess)}<small>${esc(g.task.q)}</small></span></label>
        <input class="field guess" id="guess" inputmode="numeric" maxlength="14" autocomplete="off" enterkeyhint="done" placeholder="${esc(P.guess_ph(num(g.task.lo), num(g.task.hi)))}" value="${esc(draft.guess)}"><p class="word-bad" id="playBad" hidden></p>${sealHtml(g.task)}</div>`
      : g.mode === "contest" ? `<div class="word-row play-row"><label for="work">${icons().mode.contest}<span>${esc(P.work)}<small>${esc(g.task.q)}</small></span></label>
        <textarea class="field" id="work" rows="3" maxlength="${g.task.max}" placeholder="${esc(P.work_ph)}">${esc(draft.work)}</textarea><div class="work-count mono" id="workCount">${draft.work.length} / ${g.task.max}</div><p class="word-bad" id="playBad" hidden></p></div>` : "";
    return { quiz, play };
  }
  function bindRows(page, g, draft, { changed, quizOver }) {
    const go = $("#quizGo", page), guess = $("#guess", page), work = $("#work", page), bad = $("#playBad", page);
    if (go) go.addEventListener("click", () => { x.haptic(); quizSheet(x.joinUrl(), g, quizOver); });
    if (guess) {
      guess.addEventListener("input", () => { draft.guess = guess.value; bad.hidden = true; changed(); });
      guess.addEventListener("blur", () => { if (guess.value.trim() && parseGuess(guess.value, g.task) === null) complain(page, P.guess_bad); });
      guess.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); guess.blur(); } });
    }
    if (work) {
      const fit = () => { work.style.height = "auto"; work.style.height = Math.max(92, work.scrollHeight + 2) + "px"; $("#workCount", page).textContent = `${work.value.length} / ${g.task.max}`; };
      work.addEventListener("input", () => { draft.work = work.value; bad.hidden = true; fit(); changed(); }); fit();
    }
  }
  function complain(page, text) { const bad = $("#playBad", page); if (bad) { bad.textContent = text; bad.hidden = false; } }
  // Подвести человека к тому, чего не хватает.
  function lead(page, g, draft, key, quizOver) {
    x.haptic("warning");
    if (key === "quiz") return quizSheet(x.joinUrl(), g, quizOver);
    const el = $(`#${key}`, page); if (!el) return undefined;
    if (key === "guess" && draft.guess.trim()) complain(page, P.guess_bad);
    if (key === "work" && draft.work.trim()) complain(page, P.work_bad);
    el.focus(); el.scrollIntoView({ block: "center" }); return undefined;
  }

  // ---------------------------------------------------------------- викторина: один вопрос — одна карточка
  function quizSheet(url, g, over) {
    const { questions } = g.quiz, tried = questions.map(() => new Set());
    let at = g.quiz.done, left = g.quiz.left, busy = false;
    const sh = x.openSheet(`<div class="quiz"><div class="quiz-top"><div class="quiz-dots" aria-hidden="true">${questions.length > 1 ? questions.map(() => "<i></i>").join("") : ""}</div><div class="quiz-cat"></div></div><h2></h2><div class="quiz-answers"></div><p class="quiz-say" aria-live="polite"></p></div>`, P.quiz);
    const cat = x.klyaksa(); $(".quiz-cat", sh.el).appendChild(cat);
    const say = (text) => { $(".quiz-say", sh.el).textContent = text; };
    function draw() {
      cat.setMood("check"); $("h2", sh.el).textContent = questions[at].q; say(left !== null ? `${P.say} ${P.tries(left)[0].toUpperCase()}${P.tries(left).slice(1)}.` : P.say);
      sh.el.querySelectorAll(".quiz-dots i").forEach((dot, i) => { dot.className = i < at ? "past" : i === at ? "now" : ""; });
      $(".quiz-answers", sh.el).innerHTML = questions[at].o.map((text, i) => `<button type="button" data-a="${i}" ${tried[at].has(i) ? "disabled" : ""}><i>${RU ? "АБВГ"[i] : "ABCD"[i]}</i><span>${esc(text)}</span></button>`).join("");
      sh.el.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => choose(b)));
    }
    async function choose(button) {
      if (busy) return;
      busy = true; button.classList.add("wait"); x.haptic("select");
      let res;
      try { res = await api("POST", `${url}/quiz`, { n: at, a: Number(button.dataset.a) }); }
      catch (e) { busy = false; button.classList.remove("wait"); x.haptic("error"); if (e.code === "blocked" || e.code === "closed") { sh.close(); over(); } else x.alertBox(e.message); return; }
      button.classList.remove("wait"); left = res.left;
      if (res.right) {
        button.classList.add("right"); cat.setMood("win"); x.haptic("success"); x.sound.play("thud", 0.45);
        const last = res.done >= questions.length; say(last ? P.pass : P.right[at % P.right.length]);
        await new Promise((done) => setTimeout(done, 1000));
        if (last || !sh.el.isConnected) { sh.close(); over(); return; }
        at = res.done; busy = false; draw(); return;
      }
      tried[at].add(Number(button.dataset.a)); button.classList.add("wrong"); button.disabled = true; cat.setMood("sad"); x.haptic("error");
      if (left === 0) { say(P.out); await new Promise((done) => setTimeout(done, 1500)); sh.close(); over(); return; }
      say(left === 1 ? P.wrong_last : `${P.wrong}${left !== null ? ` ${P.tries(left)[0].toUpperCase()}${P.tries(left).slice(1)}.` : ""}`); busy = false;
      setTimeout(() => { if (!busy) cat.setMood("check"); }, 1300);
    }
    draw();
  }

  // ================================================================ после вступления
  function mineHtml(g) {
    if (g.mode === "random" || !g.joined || !g.task || g.task.mine === null || g.task.mine === undefined || !g.open) return "";
    const number = g.mode === "number";
    return `<div class="mine section"><div class="mine-head"><span>${esc(number ? P.mine_guess : P.mine_work)}</span><button type="button" class="btn sm ghost" id="mineEdit">${esc(P.change)}</button></div>
      <b class="${number ? "" : fit(g.task.mine)}">${esc(number ? num(g.task.mine) : g.task.mine)}</b>${g.task.hidden ? `<p class="word-bad">${esc(P.hidden)}</p>` : ""}${number ? sealHtml(g.task) : ""}</div>`;
  }
  const fit = (text) => (text.length <= 42 ? "short" : text.length <= 120 ? "mid" : "long"); // короткая фраза — крупно
  function mineSheet(g, url, reload) {
    const number = g.mode === "number";
    const sh = x.openSheet(`<h2>${esc(number ? P.mine_guess : P.mine_work)}</h2><p class="sheet-hint">${esc(g.task.q)}</p>
      ${number ? `<input class="field guess" inputmode="numeric" maxlength="14" autocomplete="off" value="${g.task.mine}" placeholder="${esc(P.guess_ph(num(g.task.lo), num(g.task.hi)))}">` : `<textarea class="field" rows="4" maxlength="${g.task.max}">${esc(g.task.mine)}</textarea>`}
      <p class="hint">${esc(number ? P.until : `${g.task.max}`)}</p><p class="word-bad" hidden></p><button type="button" class="btn block sheet-done">${esc(P.save)}</button>`, P.change);
    const field = $(".field", sh.el), bad = $(".word-bad", sh.el), hint = $(".hint", sh.el);
    if (!number) { const count = () => { hint.textContent = `${field.value.length} / ${g.task.max}`; }; field.addEventListener("input", count); count(); }
    $(".sheet-done", sh.el).addEventListener("click", async (e) => {
      const value = number ? parseGuess(field.value, g.task) : field.value.trim();
      if (value === null || (!number && value.length < 2)) { bad.textContent = number ? P.guess_bad : P.work_bad; bad.hidden = false; x.haptic("error"); return; }
      const button = e.currentTarget; button.disabled = true;
      try { await api("POST", `${url}/play`, number ? { guess: value } : { work: value }); x.haptic("success"); x.toast(P.saved); sh.close(); await reload(); }
      catch (err) { button.disabled = false; bad.textContent = err.message; bad.hidden = false; x.haptic("error"); }
    });
  }
  // Приглашение проголосовать: видно и тем, кто ещё не вступил.
  function voteHtml(g, code) {
    if (g.mode !== "contest" || (!g.open && !g.drawing && g.status !== "finished")) return "";
    const over = g.status === "finished" && !g.drawing;
    if (!g.works && g.open) return g.joined ? "" : `<p class="hint">${esc(P.vote_none)}</p>`;
    if (!g.works) return "";
    return over ? `<a class="proof" href="#/w/${esc(code)}">${icons().mode.contest}<span><b>${esc(P.board)}</b><small>${esc(P.board_t)}</small></span>${ICON.next}</a>`
      : `<a class="ink vote-card section ${g.golden ? "golden" : ""}" href="#/w/${esc(code)}">${decor("splat2")}<span><b>${esc(P.vote_go)}</b><small>${esc(P.vote_t(g.works))}</small></span><i>${decor("paw")}${decor("paw")}${decor("paw")}</i>${ICON.arrow}</a>`;
  }
  // Итоги игры: правильное число на шкале или сколько голосов собрала работа.
  function outcomeHtml(g) {
    if (g.status !== "finished" || g.drawing || !g.task) return "";
    if (g.mode === "contest") return g.joined && g.task.score !== undefined && g.task.score !== null ? `<p class="outcome-line">${icons().mode.contest}<span>${esc(P.my_votes(g.task.score))}</span></p>` : "";
    const { lo, hi, answer: right, mine } = g.task, at = (v) => Math.min(100, Math.max(0, (v - lo) / (hi - lo) * 100)).toFixed(1);
    if (right === undefined) return "";
    const guessed = g.joined && mine !== null && mine !== undefined;
    return `<div class="outcome section"><span>${esc(P.answer)}</span><b>${num(right)}</b>
      <div class="scale" aria-hidden="true"><i class="fill" style="width:${at(right)}%"></i><em class="right" style="left:${at(right)}%">${decor("paw")}</em>${guessed ? `<em class="me" style="left:${at(mine)}%"><span>${esc(P.you)}</span></em>` : ""}<small>${num(lo)}</small><small>${num(hi)}</small></div>
      ${guessed ? `<p>${esc(mine === right ? P.hit : P.off(num(Math.abs(mine - right))))}</p>` : ""}</div>`;
  }
  const winnerNote = (g, w) => (g.mode === "number" && w.guess !== null && w.guess !== undefined ? P.w_guess(num(w.guess)) : g.mode === "contest" && w.work ? `«${w.work}» · ${P.votes(w.score || 0)}` : "");

  // ================================================================ мгновенный приз
  function instantHtml(g) {
    const s = g.instant;
    if (!s) return "";
    if (!g.joined) return g.open ? `<div class="bolt section">${icons().bolt}<span><b>${esc(P.ins)}</b><small>${esc(s.left ? P.ins_t(num(s.left), num(s.total), s.odds) : P.ins_over)}</small></span></div>` : "";
    if (s.state === "won") return `<div class="scratch open section"><div class="scratch-under">${underHtml(s)}</div></div>`;
    if (s.state === "over") return g.open ? `<p class="hint">${esc(P.ins_over)}</p>` : "";
    if (s.state === "lost" || s.state === "missed") return g.open ? `<div class="scratch open flat section"><div class="scratch-under">${underHtml(s)}</div></div>` : "";
    return `<div class="scratch section" id="scratch"><div class="scratch-under" aria-live="polite">${underHtml({ ...s, state: "waiting" })}</div><canvas aria-hidden="true"></canvas></div>
      <button type="button" class="quiet scratch-for" id="scratchFor">${esc(P.rub_for)}</button>`;
  }
  function underHtml(s) {
    if (s.state === "won") return `<b class="scratch-title">${decor("crown")}${esc(P.won)}</b><button type="button" class="prize-code" data-copy><span class="mono">${esc(s.code)}</span>${ICON.copy}</button><small>${esc(P.won_t)}</small>`;
    if (s.state === "lost") return `<b class="scratch-title">${esc(P.lost)}</b><small>${esc(P.lost_t)}</small>`;
    if (s.state === "missed") return `<b class="scratch-title">${esc(P.missed)}</b><small>${esc(P.missed_t)}</small>`;
    return `<b class="scratch-title dots-wait">${esc(P.wait)}</b><small>${esc(s.round ? P.wait_t(num(s.round)) : P.rub_t)}</small>`;
  }
  function bindCopy(root) {
    root.querySelectorAll("[data-copy]:not([data-bound])").forEach((b) => { b.dataset.bound = 1; b.addEventListener("click", () => x.copy($(".mono", b))); });
  }
  // Чернила — холст поверх карточки. Палец стирает, а результат тем временем приходит с сервера.
  function bindScratch(page, g, url) {
    bindCopy(page);
    const box = $("#scratch", page);
    if (!box) return;
    const canvas = $("canvas", box), under = $(".scratch-under", box), help = $("#scratchFor", page), ctx = canvas.getContext("2d");
    let asked = false, open = false, result = null, last = null, moves = 0;
    const ratio = Math.min(2, window.devicePixelRatio || 1), w = canvas.clientWidth, h = canvas.clientHeight;
    canvas.width = w * ratio; canvas.height = h * ratio; ctx.scale(ratio, ratio);
    x.paintInk(ctx, w, h, g.golden ? x.look() : null, g.golden);
    ctx.textAlign = "center"; ctx.fillStyle = g.golden ? x.inkText() : "#F6F5F1"; ctx.font = '400 24px "Dela Gothic One", sans-serif'; ctx.fillText(P.rub, w / 2, h / 2 + 2);
    ctx.font = '500 14px "Golos Text", sans-serif'; ctx.globalAlpha = 0.8; ctx.fillText(P.rub_t, w / 2, h / 2 + 26); ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "destination-out"; ctx.lineCap = ctx.lineJoin = "round";
    const probe = document.createElement("canvas"); probe.width = 44; probe.height = 18; const look = probe.getContext("2d", { willReadFrequently: true });
    const cleared = () => { look.clearRect(0, 0, 44, 18); look.drawImage(canvas, 0, 0, 44, 18); const d = look.getImageData(0, 0, 44, 18).data; let free = 0; for (let i = 3; i < d.length; i += 4) if (d[i] < 110) free++; return free / (d.length / 4); };
    const show = () => { if (!result || !box.isConnected) return; under.innerHTML = underHtml(result); under.classList.add("pop"); bindCopy(box); };
    const finish = () => { // чернила сошли и результат известен
      if (!open || !result) return;
      const won = result.state === "won"; box.classList.add("open"); g.instant = { ...g.instant, ...result };
      if (won) { x.haptic("success"); x.sound.play("meow", 0.55); x.party(P.won, g.golden); } else x.haptic("warning");
    };
    async function ask() {
      if (asked) return;
      asked = true;
      for (let i = 0; i < 40 && box.isConnected; i++) {
        try {
          const s = await api("POST", `${url}/scratch`);
          if (s.state !== "waiting") { result = s; show(); finish(); return; }
          if (!i) under.innerHTML = underHtml(s);
        } catch (e) { if (e.status === 409) { x.alertBox(e.message); return; } }
        await new Promise((done) => setTimeout(done, 1300));
      }
      if (box.isConnected) $("small", under).textContent = P.silent;
    }
    function reveal() {
      if (open) return;
      open = true; help.hidden = true; canvas.classList.add("gone"); setTimeout(() => canvas.remove(), 700); ask(); finish();
    }
    const rub = (e) => {
      const r = canvas.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
      ctx.lineWidth = 40 + Math.random() * 12; ctx.beginPath(); ctx.moveTo(last ? last[0] : px, last ? last[1] : py); ctx.lineTo(px + 0.1, py); ctx.stroke();
      for (let i = 0; i < 3; i++) { const a = Math.random() * 6.3, d = 20 + Math.random() * 14; ctx.beginPath(); ctx.arc(px + Math.cos(a) * d, py + Math.sin(a) * d, 2 + Math.random() * 6, 0, 7); ctx.fill(); }
      last = [px, py];
      if (++moves % 5 === 0) x.haptic("soft");
      if (moves % 8 === 0 && cleared() > 0.55) reveal();
    };
    const swipes = (on) => { try { const { tg } = x; if (tg && tg.isVersionAtLeast && tg.isVersionAtLeast("7.7")) on ? tg.enableVerticalSwipes() : tg.disableVerticalSwipes(); } catch (e) {} };
    canvas.addEventListener("pointerdown", (e) => { try { canvas.setPointerCapture(e.pointerId); } catch (err) {} swipes(false); last = null; ask(); rub(e); });
    canvas.addEventListener("pointermove", (e) => { if (last) rub(e); });
    const up = () => { last = null; swipes(true); if (!open && cleared() > 0.55) reveal(); };
    canvas.addEventListener("pointerup", up); canvas.addEventListener("pointercancel", up); x.onLeave(() => swipes(true));
    help.addEventListener("click", () => { x.haptic(); reveal(); });
    if (g.instant.state === "waiting") ask(); // уже начинал стирать — результат скоро будет
  }

  // ================================================================ прямой эфир на странице участия
  function liveHtml(g) {
    if (!g.live || g.status === "cancelled") return "";
    const over = g.status === "finished" && !g.drawing;
    return `<a class="proof live-row ${g.live.on ? "on" : ""}" href="#/live/${esc(g.live.code)}">${icons().cast}<span><b>${esc(g.live.on ? P.live_on : over ? P.replay : P.live)}</b><small>${esc(over ? P.replay_t : P.live_t)}</small></span>${ICON.next}</a>`;
  }

  // ================================================================ голосование: работы стопкой, по одной
  async function pageWorks(code) {
    const url = `/api/join/${code}`;
    const page = x.mount(`${x.sceneHtml(esc(P.works))}<div id="body"><div class="skel" style="height:300px"></div></div>`);
    const cat = x.klyaksa(), say = $("#say", page); $("#cat", page).appendChild(cat); cat.setMood("check");
    let d = null, at = 0, busy = false;
    const more = async () => { if (d.items.length >= d.total) return; const next = await api("GET", `${url}/works?offset=${d.items.length}`); const have = new Set(d.items.map((w) => w.id)); d.items.push(...next.items.filter((w) => !have.has(w.id))); d.total = next.total; };
    const speak = () => (d.over ? cat.setMood("win", say, P.works_over) : !d.open ? cat.setMood("check", say, P.works_shut) : cat.setMood(d.left ? "wave" : "win", say, P.works_say(d.left)));

    function board() {
      $("#body", page).innerHTML = `<p class="contest-q">${esc(d.q)}</p><div class="board">${d.items.map((w, i) => `<article class="board-row ${w.place ? "won" : ""} ${w.mine ? "mine" : ""}"><i>${w.place ? x.SETUP.MEDALS[w.place - 1] || w.place : i + 1}</i><div><p>${esc(w.text)}</p><small>${esc(w.username ? "@" + w.username : P.noname)}${w.mine ? ` · ${esc(P.you)}` : ""}</small></div><b>${decor("paw")}${w.votes}</b></article>`).join("")}</div>`;
    }
    function draw(from) {
      speak();
      if (!d.items.length) { $("#body", page).innerHTML = `<div class="nothing">${decor("splat2")}<b>${esc(P.works_empty)}</b><p>${esc(P.works_empty_t)}</p></div>`; return; }
      if (d.over) { board(); return; }
      const w = d.items[at], picked = d.picked || [];
      $("#body", page).innerHTML = `<p class="contest-q">${esc(d.q)}</p>
        <div class="deck"><i class="under two"></i><i class="under one"></i><article class="work ${w.voted ? "voted" : ""} ${from || ""}" id="card"><p class="${fit(w.text)}">${esc(w.text)}</p>
          <footer><span class="mono">${esc(P.of(at + 1, d.total))}</span>${w.mine ? "" : `<button type="button" id="flag" aria-label="${esc(P.flag)}">${ICON.flag}</button>`}</footer><span class="work-paw" aria-hidden="true">${decor("paw")}</span></article></div>
        ${w.mine ? `<p class="own-note">${esc(P.own)}${d.own ? ` ${esc(P.got(d.own))}.` : ""}</p>` : ""}
        <div class="deck-acts"><button type="button" class="round" id="prev" aria-label="${esc(P.prev)}" ${at ? "" : "disabled"}>${ICON.arrow}</button>
          <button type="button" class="paw-btn ${w.voted ? "on" : ""}" id="vote" ${w.mine || !d.open ? "disabled" : ""} aria-pressed="${w.voted}" aria-label="${esc(w.voted ? P.back : P.give)}">${decor("blot")}${decor("paw")}</button>
          <button type="button" class="round" id="next" aria-label="${esc(P.next)}" ${at < d.total - 1 ? "" : "disabled"}>${ICON.arrow}</button></div>
        <div class="votes" role="img" aria-label="${esc(P.works_say(d.left))}">${Array.from({ length: d.votes }, (_, i) => `<i class="${i < d.votes - d.left ? "spent" : ""}">${decor("paw")}</i>`).join("")}</div>
        ${picked.length ? `${x.heading(P.picked)}<div class="card">${picked.map((v) => `<div class="row"><div class="title">${esc(v.text)}</div><button type="button" class="btn sm ghost" data-back="${v.id}">${esc(P.back)}</button></div>`).join("")}</div>` : ""}
        <p class="hint center">${esc(P.rules)}</p>`;
      const on = (sel, fn) => { const el = $(sel, page); if (el) el.addEventListener("click", fn); };
      on("#prev", () => step(-1)); on("#next", () => step(1)); on("#vote", () => vote(w, !w.voted)); on("#flag", () => flag(w));
      page.querySelectorAll("[data-back]").forEach((b) => b.addEventListener("click", () => { const id = Number(b.dataset.back); vote(d.items.find((v) => v.id === id) || { id }, false); }));
      swipe($("#card", page));
    }
    async function step(by) {
      const to = at + by;
      if (busy || to < 0 || to >= d.total) return;
      if (to >= d.items.length) { busy = true; try { await more(); } catch (e) { x.alertBox(e.message); } busy = false; if (to >= d.items.length) return; }
      x.haptic("select"); at = to; draw(by > 0 ? "from-right" : "from-left");
      if (at > d.items.length - 5) more().catch(() => {});
    }
    // Карточку можно смахнуть пальцем: влево — дальше, вправо — назад.
    function swipe(card) {
      let start = null, dx = 0;
      card.addEventListener("pointerdown", (e) => { if (e.target.closest("button")) return; start = [e.clientX, e.clientY]; dx = 0; });
      card.addEventListener("pointermove", (e) => {
        if (!start) return;
        dx = e.clientX - start[0]; if (Math.abs(dx) < 8) return;
        try { card.setPointerCapture(e.pointerId); } catch (err) {}
        card.style.transition = "none"; card.style.transform = `translateX(${dx}px) rotate(${dx / 26}deg)`;
      });
      const end = () => {
        if (!start) return;
        start = null; const by = dx < -70 ? 1 : dx > 70 ? -1 : 0, to = at + by;
        card.style.transition = "";
        if (!by || to < 0 || to >= d.total) { card.style.transform = ""; return; }
        card.style.transform = `translateX(${-by * 120}%) rotate(${-by * 12}deg)`; setTimeout(() => step(by), 150);
      };
      card.addEventListener("pointerup", end); card.addEventListener("pointercancel", end);
    }
    async function vote(w, on) {
      if (busy) return;
      busy = true;
      try {
        const body = { id: w.id, on }; if (on) body.fp = await x.fingerprint().catch(() => null); // без защиты метка и не нужна
        const res = await api("POST", `${url}/vote`, body); d.left = res.left; w.voted = on;
        d.picked = on ? [...(d.picked || []).filter((v) => v.id !== w.id), { id: w.id, text: w.text }] : (d.picked || []).filter((v) => v.id !== w.id);
        x.haptic(on ? "heavy" : "select"); if (on) x.sound.play("thud", 0.6);
        busy = false; draw(on && d.items[at] === w ? "stamped" : "");
      } catch (e) { busy = false; x.haptic("error"); x.alertBox(e.message); if (e.code === "closed" || e.code === "gone") load().catch(() => {}); if (e.code === "conditions") x.navigate(`#/j/${code}`, true); }
    }
    async function flag(w) {
      if (!(await x.confirmBox(P.flag_ask))) return;
      try { const { message } = await api("POST", `${url}/flag`, { id: w.id }); x.haptic("success"); x.toast(message); } catch (e) { x.alertBox(e.message); }
    }
    async function load() { d = await api("GET", `${url}/works`); at = Math.min(at, Math.max(0, d.items.length - 1)); draw(); }
    try { await load(); } catch (e) { cat.setMood("sad", say, e.message); $("#body", page).innerHTML = ""; }
  }

  // ================================================================ работы для организатора
  async function ownerWorks(box, id, live) {
    let list;
    try { list = await api("GET", `/api/giveaways/${id}/works`); } catch (e) { box.innerHTML = `<div class="errors">${esc(e.message)}</div>`; return; }
    if (!box.isConnected) return;
    if (!list.length) { box.innerHTML = `<div class="nothing small">${decor("paw")}<b>${esc(P.t_none)}</b><p>${esc(P.t_none_t)}</p></div>`; return; }
    // Сверху те, на кого жалуются, поэтому место считаем по голосам, а не по порядку в списке.
    const rank = (w) => (w.hidden ? "–" : 1 + list.filter((o) => !o.hidden && o.votes > w.votes).length);
    box.innerHTML = `<div class="board">${list.map((w) => `<article class="board-row ${w.place ? "won" : ""} ${w.hidden ? "hid" : ""}"><i>${w.place ? x.SETUP.MEDALS[w.place - 1] || w.place : rank(w)}</i><div><p>${esc(w.text)}</p><small>${esc(w.username ? "@" + w.username : `ID ${w.user_id}`)}${w.hidden ? ` · ${esc(P.t_hidden)}` : ""}</small>${w.flags ? `<small class="word-bad">${esc(P.t_flags(w.flags))}</small>` : ""}
        ${live ? `<button type="button" class="link" data-work="${w.id}" data-hide="${w.hidden ? "" : 1}">${esc(w.hidden ? P.show : P.hide)}</button>` : ""}</div><b>${decor("paw")}${w.votes}</b></article>`).join("")}</div>${live ? `<p class="hint">${esc(P.t_hint)}</p>` : ""}`;
    box.querySelectorAll("[data-work]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      try { await api("POST", `/api/giveaways/${id}/works`, { id: Number(b.dataset.work), hidden: !!b.dataset.hide }); x.haptic("success"); await ownerWorks(box, id, live); }
      catch (e) { b.disabled = false; x.alertBox(e.message); }
    }));
  }

  return { P, quizDone, missing, extras, answer, rowsHtml, bindRows, lead, complain, mineHtml, mineSheet, voteHtml, outcomeHtml, winnerNote, instantHtml, bindScratch, liveHtml, pageWorks, ownerWorks, num };
};
