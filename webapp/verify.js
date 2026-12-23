/* Проверка розыгрыша: страница сама пересчитывает итоги в браузере.
   Число маяка берётся напрямую у drand, а не у бота, — поэтому боту не нужно верить на слово.
   Правила — в bot/services/fairness.py. */
(() => {
  "use strict";
  const CHAIN = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971", GENESIS = 1692803367, PERIOD = 3;
  const HOSTS = ["https://api.drand.sh", "https://drand.cloudflare.com", "https://api2.drand.sh", "https://api3.drand.sh"];
  let answered = HOSTS[0]; // какой сервер маяка ответил: на него и даём ссылку
  const RU = /^(ru|uk|be|kk)/i.test(navigator.language || "");
  document.documentElement.lang = RU ? "ru" : "en";
  document.documentElement.dataset.theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  const T = RU ? {
    title: "Проверка розыгрыша", work: "Пересчитываю…", ok: "Итоги сошлись! Проверено лапой.", bad: "Итоги не сошлись. Спроси организатора.",
    part: "Расчёт сошёлся, но случайное число проверить не удалось.", notfound: "Не нашла такой розыгрыш или итоги ещё не подведены.", offline: "Не могу загрузить данные. Попробуй позже.",
    checks: "Что я проверила", round: "Номер раунда следует из времени окончания", round_d: (n, t) => `Приём закрылся ${t}. Первый раунд маяка после этого: ${n}.`,
    beacon: "Случайное число совпадает с маяком drand", beacon_d: "Взяла число прямо у drand, без бота.", beacon_off: "Маяк сейчас не ответил этой странице. Открой число сама по ссылке ниже и сравни.",
    beacon_bot: "Маяк не работал, число придумал бот", beacon_bot_d: "Такое бывает редко. Итоги посчитаны по правилам, но случайность проверить нельзя.",
    order: "Победители — первые в очереди", order_d: (n) => `Пересчитала очередь из ${n} билетов. Все, кто стоял раньше победителей, отмечены причиной. Места и замены идут по той же очереди.`,
    winners: "Победители", place: "место", find: "Найди свой билет", find_ph: "Например, 7f3a91c2…", find_hint: "Номер билета виден в приложении на странице розыгрыша.",
    found: (p, n) => `Билет участвовал: ${p}-е место в очереди из ${n}.`, best: "Лучший из твоих билетов.", missing: "Такого билета в списке нет. Проверь номер.",
    queue: "Начало очереди", won: "победа", unsubscribed: "нет подписки", gone: "удалил данные", replaced: "приз передан другому", silent: "не забрал приз вовремя", again: "ещё один билет того же человека", noname: "без @username",
    how: "Как это устроено", how_t: ["Каждый участник получает случайный анонимный билет. В золотых розыгрышах за приглашённых друзей дают ещё, до пяти, но приз один человек получает только один.", "Когда приём закрыт, список билетов замораживается.",
      "Дальше берётся число публичного маяка drand, которое появилось уже после закрытия. Предсказать или выбрать его не может ни бот, ни организатор.",
      "Для каждого билета считается SHA-256 от строки «число:билет». По этим значениям билеты выстраиваются в очередь, и побеждают первые, кто выполнил условия: первый в очереди получает первое место.", "Если победителя заменили или он не забрал приз вовремя, его место занимает следующий по той же очереди."],
    limits: "Чего эта проверка не доказывает: что все участники — разные люди и что отметка «нет подписки» верна. Если ты был подписан, а тебя так отметили, напиши организатору.",
    score_off: (k) => `ошибка: ${k}`, score_votes: (k) => `голосов: ${k}`, order_score: { number: (n) => `Пересчитала ${n} билетов: первыми стоят те, чей ответ ближе к правильному. При равенстве порядок решает маяк.`, contest: (n) => `Пересчитала ${n} билетов: первыми стоят те, у кого больше голосов. При равенстве порядок решает маяк.` },
    how_score: { number: "Это розыгрыш «Угадай число»: сначала билеты выстраиваются по точности ответа, и только равные делит маяк.", contest: "Это конкурс: сначала билеты выстраиваются по числу голосов, и только равные делит маяк." },
    seal: "Ответ не подменили", seal_d: (a) => `Правильный ответ: ${a}. Его отпечаток совпал с тем, что показывали до итогов.`, seal_bad: "Отпечаток ответа не совпал с тем, что показывали до итогов.",
    inst: "Мгновенные призы честные", inst_d: (a, b, k) => `Пересчитала попыток: ${a}, выиграли ${b}. Шанс был один к ${k}.`, inst_bad: "Одна из попыток посчитана неверно.", inst_t: "Попытки мгновенных призов", inst_h: "Номер раунда называется до того, как станет известно его число. Билет выигрывает, если SHA-256 от «число:билет:instant» делится на шанс без остатка.", inst_own: "маяк молчал, число бота", yes: "приз", no: "пусто",
    raw: "Данные для своей проверки", drand: "Число на сайте drand", print: "Отпечаток списка", num: "Случайное число", rnd: "Раунд",
  } : {
    title: "Giveaway check", work: "Recalculating…", ok: "The results match! Paw-checked.", bad: "The results don't match. Ask the organizer.",
    part: "The maths matches, but the random number couldn't be verified.", notfound: "I can't find this giveaway, or the results aren't in yet.", offline: "I can't load the data. Try again later.",
    checks: "What I checked", round: "The round follows from the closing time", round_d: (n, t) => `Entries closed ${t}. The first beacon round after that: ${n}.`,
    beacon: "The random number matches the drand beacon", beacon_d: "I took the number straight from drand, not from the bot.", beacon_off: "The beacon didn't answer this page. Open the number with the link below and compare.",
    beacon_bot: "The beacon was down, so the bot made up the number", beacon_bot_d: "This is rare. The results follow the rules, but the randomness can't be verified.",
    order: "The winners are first in the queue", order_d: (n) => `I rebuilt the queue of ${n} tickets. Everyone ahead of the winners has a reason next to them. Places and replacements follow the same queue.`,
    winners: "Winners", place: "place", find: "Find your ticket", find_ph: "For example, 7f3a91c2…", find_hint: "Your ticket number is on the giveaway page in the app.",
    found: (p, n) => `The ticket took part: place ${p} of ${n} in the queue.`, best: "The best of your tickets.", missing: "This ticket isn't on the list. Check the number.",
    queue: "Front of the queue", won: "won", unsubscribed: "not subscribed", gone: "deleted their data", replaced: "prize passed on", silent: "didn't claim the prize in time", again: "another ticket of the same person", noname: "no @username",
    how: "How it works", how_t: ["Every participant gets a random anonymous ticket. Golden giveaways give up to five more for invited friends, but one person wins only one prize.", "When entries close, the list of tickets is frozen.",
      "Then a number from the public drand beacon is used, one that appeared after closing. Neither the bot nor the organizer can predict or choose it.",
      "For each ticket, SHA-256 of “number:ticket” is calculated. The tickets line up by these values, and the first ones who met the conditions win: the first in the queue takes first place.", "If a winner is replaced or doesn't claim the prize in time, the next one in the same queue takes their place."],
    limits: "What this check doesn't prove: that all participants are different people, or that a “not subscribed” mark is right. If you were subscribed but got that mark, contact the organizer.",
    score_off: (k) => `off by ${k}`, score_votes: (k) => `votes: ${k}`, order_score: { number: (n) => `I rebuilt the queue of ${n} tickets: those closest to the right answer come first. The beacon settles ties.`, contest: (n) => `I rebuilt the queue of ${n} tickets: those with more votes come first. The beacon settles ties.` },
    how_score: { number: "This is a “Guess the number” giveaway: tickets first line up by how close the answer is, and the beacon only splits equal ones.", contest: "This is a contest: tickets first line up by votes, and the beacon only splits equal ones." },
    seal: "The answer wasn't swapped", seal_d: (a) => `The right answer: ${a}. Its fingerprint matches the one shown before the results.`, seal_bad: "The answer's fingerprint doesn't match the one shown before the results.",
    inst: "Instant prizes are fair", inst_d: (a, b, k) => `I recalculated ${a} attempts, ${b} of them won. The odds were 1 in ${k}.`, inst_bad: "One of the attempts was counted wrong.", inst_t: "Instant prize attempts", inst_h: "The round is named before its number is known. A ticket wins if SHA-256 of “number:ticket:instant” divides evenly by the odds.", inst_own: "the beacon was silent, the bot's number", yes: "prize", no: "nothing",
    raw: "Data for your own check", drand: "The number on drand", print: "List fingerprint", num: "Random number", rnd: "Round",
  };
  const app = document.getElementById("app"), $ = (s) => app.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  const sha = async (data) => hex(await crypto.subtle.digest("SHA-256", typeof data === "string" ? new TextEncoder().encode(data) : data));
  const params = new URLSearchParams(location.search), code = params.get("g") || "";

  app.innerHTML = `<div class="page"><header class="scene"><div class="scene-txt"><div class="scene-kick">${esc(T.title)}</div><div class="scene-say" id="say" aria-live="polite">${esc(T.work)}</div></div>
    <div id="cat"><div class="perch">${Object.entries(window.KLYAKSA || {}).map(([m, svg]) => `<div class="pose${m === "check" ? " on" : ""}" data-mood="${m}">${svg}</div>`).join("")}</div></div></header><div id="body"></div></div>`;
  function mood(name, text) {
    app.querySelectorAll(".pose").forEach((p) => p.classList.toggle("on", p.dataset.mood === name));
    $("#say").textContent = text; $("#say").classList.toggle("long", text.length > 60);
  }

  // Спрашиваем все серверы сразу и берём первый верный ответ. Повторы обходят кэш: в нём мог застрять пустой ответ.
  async function askDrand(host, round, attempt) {
    const res = await fetch(`${host}/${CHAIN}/public/${round}${attempt ? `?try=${attempt}` : ""}`, { signal: AbortSignal.timeout(6000) }), data = await res.json();
    if (!res.ok || data.round !== round) throw new Error("wrong round");
    const value = await sha(Uint8Array.from(data.signature.match(/../g), (b) => parseInt(b, 16)));
    answered = host; return value;
  }
  async function beaconFromDrand(round) {
    let found = false;
    const later = (ms) => new Promise((done) => setTimeout(done, ms));
    const tries = [0, 1500, 4000].flatMap((wait, attempt) => HOSTS.map(async (host) => { await later(wait); if (found) throw new Error("done"); return askDrand(host, round, attempt); }));
    try { return await Promise.any(tries); } catch (e) { return null; } finally { found = true; }
  }

  async function check(d) {
    const closed = Math.floor(Date.parse(d.closed_at) / 1000);
    const round = Math.floor((closed - GENESIS) / PERIOD) + 2;
    const real = d.beacon.signature ? await beaconFromDrand(round) : null;
    const scored = await Promise.all(d.tickets.map(async (t) => [await sha(`${d.beacon.randomness}:${t}`), t]));
    // В играх сначала смотрим на результат: ошибка — чем меньше, тем лучше, голоса — чем больше. Равных делит маяк.
    const score = (t) => (d.scores ? (d.mode === "contest" ? -1 : 1) * (d.scores[t] || 0) : 0);
    const queue = scored.sort((a, b) => score(a[1]) - score(b[1]) || (a[0] < b[0] ? -1 : 1)).map((x) => x[1]);
    const winners = new Set(d.winners.map((w) => w.ticket));
    // Идём по очереди: до последнего победителя каждый — либо победитель, либо пропущен с причиной.
    let left = winners.size, orderOk = left === d.winners.length && left <= d.winners_count && new Set(queue).size === queue.length;
    for (const t of queue) {
      if (!left && winners.size === d.winners_count) break;
      if (winners.has(t)) left--;
      else if (!Object.hasOwn(d.passed, t)) { orderOk = false; break; }
    }
    // Места: разматываем замены назад — сначала призы достались первым по порядку, а каждая замена брала следующего.
    const swaps = d.swaps || [], origin = d.winners.map((w) => w.ticket);
    [...swaps].reverse().forEach(([before, after]) => { const at = origin.indexOf(after); if (at >= 0) origin[at] = before; });
    const line = [...origin, ...swaps.map((x) => x[1])].map((t) => queue.indexOf(t));
    const old = swaps.length < Object.values(d.passed).filter((r) => r === "replaced" || r === "silent").length; // раньше порядок замен не записывался
    if (!old && line.some((at, i) => at < 0 || (i && at <= line[i - 1]))) orderOk = false;
    return { queue, winners, round, print: await sha([...d.tickets].sort().join("\n")),
      roundOk: d.beacon.chain === CHAIN && d.beacon.round === round && closed <= Date.parse(d.end_at) / 1000,
      beacon: !d.beacon.signature ? "bot" : real === null ? "off" : real === d.beacon.randomness ? "ok" : "bad",
      orderOk: orderOk && left === 0,
      seal: d.task && d.task.salt !== undefined ? (await sha(`${d.task.answer}:${d.task.salt}`)) === d.task.seal : null,
      instant: d.instant && d.instant.log.length ? (await Promise.all(d.instant.log.map(async (s) => s.won === null || (BigInt("0x" + await sha(`${s.randomness}:${s.ticket}:instant`)) % BigInt(d.instant.odds) === 0n) === s.won))).every(Boolean) : null };
  }

  function draw(d, r) {
    const loc = RU ? "ru-RU" : "en-GB", when = new Date(d.closed_at).toLocaleString(loc, { dateStyle: "medium", timeStyle: "medium" });
    const failed = !r.roundOk || r.beacon === "bad" || !r.orderOk || r.seal === false || r.instant === false;
    const result = (t) => (d.scores ? (d.mode === "contest" ? T.score_votes : T.score_off)((d.scores[t] || 0).toLocaleString(loc)) : ""), done = d.instant ? d.instant.log.filter((s) => s.won !== null) : [];
    failed ? mood("sad", T.bad) : r.beacon === "ok" ? mood("win", T.ok) : mood("hero", T.part);
    const item = (state, name, text) => `<div class="verdict ${state}"><i aria-label="${state}">${state === "ok" ? "✓" : state === "bad" ? "✕" : "?"}</i><div><b>${esc(name)}</b><p>${esc(text)}</p></div></div>`;
    const title = (t) => `<div class="section-title">${esc(t)}<span class="rule"></span></div>`;
    const place = (t) => r.queue.indexOf(t) + 1;
    const names = Object.fromEntries(d.winners.map((w) => [w.ticket, w.username ? "@" + w.username : T.noname]));
    const reason = (t) => (r.winners.has(t) ? T.won : { unsubscribed: T.unsubscribed, gone: T.gone, replaced: T.replaced, silent: T.silent, again: T.again }[d.passed[t]] || "");
    const row = (t) => `<div class="row ${r.winners.has(t) ? "on" : ""}"><div class="avatar">${place(t)}</div><div class="title mono ticket-no">${esc(t)}${d.scores ? `<small>${esc(result(t))}</small>` : ""}</div><span class="${r.winners.has(t) ? "winner-tag" : "meta"}">${esc(reason(t))}</span></div>`;
    const last = Math.max(0, ...d.winners.map((w) => place(w.ticket)));
    const drandUrl = `${answered}/${CHAIN}/public/${r.round}`;
    $("#body").innerHTML = `<h2 class="gtitle">${esc(d.title)}</h2>
      <div class="section">${title(T.checks)}<div class="card">
        ${item(r.roundOk ? "ok" : "bad", T.round, T.round_d(r.round, when))}
        ${r.beacon === "bot" ? item("unknown", T.beacon_bot, T.beacon_bot_d) : item(r.beacon === "off" ? "unknown" : r.beacon, T.beacon, r.beacon === "off" ? T.beacon_off : T.beacon_d)}
        ${item(r.orderOk ? "ok" : "bad", T.order, (d.scores ? T.order_score[d.mode] : T.order_d)(d.tickets.length))}
        ${r.seal === null ? "" : item(r.seal ? "ok" : "bad", T.seal, r.seal ? T.seal_d(d.task.answer.toLocaleString(loc)) : T.seal_bad)}
        ${r.instant === null ? "" : item(r.instant ? "ok" : "bad", T.inst, r.instant ? T.inst_d(done.length, done.filter((s) => s.won).length, d.instant.odds) : T.inst_bad)}</div></div>
      <div class="section">${title(T.winners)}<div class="card">${d.winners.map((w, i) => `<div class="row on"><div class="avatar">${i + 1}</div><div class="title">${esc(names[w.ticket])}${d.prizes ? `<small>${esc(d.prizes[Math.min(i, d.prizes.length - 1)])}</small>` : ""}${d.scores ? `<small>${esc(result(w.ticket))}</small>` : ""}<small class="mono">${esc(w.ticket)}</small></div></div>`).join("") || `<div class="empty">—</div>`}</div></div>
      <div class="section">${title(T.find)}<input class="field mono" id="mine" placeholder="${esc(T.find_ph)}" autocomplete="off" autocapitalize="off" spellcheck="false"><p class="hint" id="answer" aria-live="polite">${esc(T.find_hint)}</p></div>
      <div class="section">${title(T.queue)}<div class="card">${r.queue.slice(0, Math.min(Math.max(last + 3, 10), 100)).map(row).join("")}</div></div>
      ${done.length ? `<div class="section">${title(T.inst_t)}<div class="card">${done.slice(0, 60).map((s) => `<div class="row ${s.won ? "on" : ""}"><div class="title mono ticket-no">${esc(s.ticket)}<small>${s.round ? `<a href="${answered}/${CHAIN}/public/${s.round}" target="_blank" rel="noopener">${esc(T.rnd)} ${s.round}</a>` : esc(T.inst_own)}</small></div><span class="${s.won ? "winner-tag" : "meta"}">${esc(s.won ? T.yes : T.no)}</span></div>`).join("")}</div><p class="hint">${esc(T.inst_h)}</p></div>` : ""}
      <div class="section">${title(T.how)}<ol class="how">${[...T.how_t.slice(0, 4), ...(d.scores ? [T.how_score[d.mode]] : []), ...T.how_t.slice(4)].map((x) => `<li>${esc(x)}</li>`).join("")}</ol><p class="hint">${esc(T.limits)}</p></div>
      <dl class="raw"><dt>${esc(T.rnd)}</dt><dd class="mono">${r.round}</dd><dt>${esc(T.num)}</dt><dd class="mono">${esc(d.beacon.randomness)}</dd><dt>${esc(T.print)}</dt><dd class="mono">${r.print}</dd></dl>
      <div class="foot-links"><a href="${drandUrl}" target="_blank" rel="noopener">${esc(T.drand)}</a><a href="/verify/${encodeURIComponent(code)}" target="_blank" rel="noopener">${esc(T.raw)}</a></div>`;
    const input = $("#mine"), answer = $("#answer");
    const look = () => {
      const all = input.value.toLowerCase().split(/[\s,]+/).filter(Boolean), known = all.filter(place).sort((a, b) => place(a) - place(b));
      const t = known.find((x) => r.winners.has(x)) || known[0]; // у человека может быть несколько билетов: показываем лучший
      answer.textContent = !all.length ? T.find_hint : t ? `${all.length > 1 ? T.best + " " : ""}${T.found(place(t), r.queue.length)} ${reason(t) ? "(" + reason(t) + ")" : ""}` : T.missing;
    };
    input.addEventListener("input", look);
    input.value = params.get("t") || ""; look();
  }

  (async () => {
    let data;
    try {
      const res = await fetch(`/verify/${encodeURIComponent(code)}`);
      if (res.status === 404) { mood("sad", T.notfound); return; }
      if (!res.ok) throw new Error(res.status);
      data = await res.json();
    } catch (e) { mood("sad", T.offline); return; }
    draw(data, await check(data));
  })();
})();
