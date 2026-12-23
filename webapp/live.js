/* Прямой эфир итогов. Одна и та же сцена открывается в приложении (#/live/…) и в браузере (live.html).
   Всё происходящее считается от времени сервера, поэтому победителя все зрители видят одновременно. */
window.KlyaksaLive = (x) => {
  "use strict";
  const { esc, decor, ICON, haptic, calm, fx } = x;
  const T = {
    ru: {
      wait: "До прямого эфира", waitsay: "Занимай место поудобнее!", finalsay: "Держим лапки!", closing: "Приём закрыт", closesay: "Тише! Жду число маяка…", close_t: "Публичный маяк случайности вот-вот выпустит число. До этой секунды его не знает никто.",
      beacon: "Число маяка", beacon_t: (r) => `Раунд ${r}. По этому числу любой пересчитает итоги.`, beaconsay: "Вот оно!", answer: "Правильный ответ", place: (k) => `${k} место`, only: "Победитель", rest: (a, b) => (a === b ? `${a} место` : `Места с ${a} по ${b}`),
      placesay: ["Кто же это?", "Кручу, кручу…", "Ого, а тут кто?"], landsay: "Есть!", winners: "Победители", winner: "Победитель", donesay: "Мур! Поздравляю!", nobody: "Победителей нет", nobody_t: "Условия никто не выполнил.", nobodysay: "Эх…", cancelled: "Розыгрыш отменили", cancelsay: "Эфира не будет.",
      none: "Такого эфира нет", none_t: "Проверь ссылку: возможно, розыгрыш удалён.", offline: "Нет связи. Пробую ещё раз…", again: "Посмотреть ещё раз", verify: "Проверить честность", join: "Открыть розыгрыш", paw: "Отправить лапку", eyes: "Смотрят", sound: "Звук", full: "Во весь экран",
      people: ["участник", "участника", "участников"], prizes: ["победитель", "победителя", "победителей"], units: { d: ["день", "дня", "дней"], h: ["час", "часа", "часов"], m: ["минута", "минуты", "минут"], s: ["секунда", "секунды", "секунд"] }, votes: ["голос", "голоса", "голосов"], guess: (v) => `Ответ: ${v}`, hidden: "Ответ откроется прямо в эфире",
    },
    en: {
      wait: "Going live in", waitsay: "Get comfortable!", finalsay: "Paws crossed!", closing: "Entries are closed", closesay: "Shh! Waiting for the beacon…", close_t: "A public randomness beacon is about to release a number. Until this second nobody knows it.",
      beacon: "The beacon's number", beacon_t: (r) => `Round ${r}. With it, anyone can recount the results.`, beaconsay: "Here it is!", answer: "The right answer", place: (k) => `Place ${k}`, only: "The winner", rest: (a, b) => (a === b ? `Place ${a}` : `Places ${a} to ${b}`),
      placesay: ["Who is it?", "Spinning…", "Ooh, who's here?"], landsay: "Got it!", winners: "The winners", winner: "The winner", donesay: "Purr! Congratulations!", nobody: "No winners", nobody_t: "Nobody met the conditions.", nobodysay: "Oh well…", cancelled: "The giveaway was cancelled", cancelsay: "There won't be a show.",
      none: "No such show", none_t: "Check the link: the giveaway may have been removed.", offline: "No connection. Trying again…", again: "Watch it again", verify: "Check it's fair", join: "Open the giveaway", paw: "Send a paw", eyes: "Watching", sound: "Sound", full: "Full screen",
      people: ["participant", "participants", "participants"], prizes: ["winner", "winners", "winners"], units: { d: ["day", "days", "days"], h: ["hour", "hours", "hours"], m: ["minute", "minutes", "minutes"], s: ["second", "seconds", "seconds"] }, votes: ["vote", "votes", "votes"], guess: (v) => `Answer: ${v}`, hidden: "The answer is revealed live",
    },
  }[x.LANG === "ru" ? "ru" : "en"];
  const RU = x.LANG === "ru", MEDALS = ["🥇", "🥈", "🥉"];
  const num = (v) => Number(v).toLocaleString(RU ? "ru-RU" : "en-GB");
  const plural = (v, [a, b, c]) => { if (!RU) return v === 1 ? a : b; const t = v % 10, h = v % 100; return t === 1 && h !== 11 ? a : t >= 2 && t <= 4 && (h < 12 || h > 14) ? b : c; };
  const EYE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12Z"/><circle cx="12" cy="12" r="2.800"/></svg>';
  const FULL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';

  function viewerId() {
    try { const saved = sessionStorage.getItem("kl_viewer"); if (saved) return saved; } catch (e) {}
    const id = Array.from(crypto.getRandomValues(new Uint8Array(10)), (b) => "abcdefghijkmnpqrstuvwxyz23456789"[b % 32]).join("");
    try { sessionStorage.setItem("kl_viewer", id); } catch (e) {}
    return id;
  }

  // opts: joinHref — ссылка на страницу участия; full() — развернуть на весь экран.
  function open(box, code, opts = {}) {
    const viewer = viewerId(), base = `/live/${encodeURIComponent(code)}`;
    let d = null, offset = 0, best = Infinity, scene = "", stopped = false, pollTimer, reel = null, replay = null, seen = null, mine = 0, unsent = 0, lock = null, clockText = "";
    const stage = document.createElement("div"); stage.className = "stage"; stage.dataset.scene = "load";
    stage.innerHTML = `<div class="stage-ink" aria-hidden="true">${decor("splat")}${decor("splat2")}</div><div class="stage-crowd" aria-hidden="true"></div>
      <header class="stage-top"><span class="stage-chan"></span><span class="stage-eyes" title="${esc(T.eyes)}">${EYE}<b>·</b></span>
        <button type="button" class="stage-icon" data-sound aria-label="${esc(T.sound)}"></button>${opts.full ? `<button type="button" class="stage-icon" data-full aria-label="${esc(T.full)}">${FULL}</button>` : ""}</header>
      <main class="stage-main" aria-live="polite"></main>
      <footer class="stage-foot"><div class="stage-cat"><div class="perch">${Object.entries(window.KLYAKSA || {}).map(([m, svg]) => `<div class="pose" data-mood="${m}">${svg}</div>`).join("")}</div><p></p></div>
        <button type="button" class="stage-paw" aria-label="${esc(T.paw)}">${decor("blot")}${decor("paw")}<b></b></button></footer><div class="stage-fly" aria-hidden="true"></div>`;
    box.appendChild(stage);
    const $ = (sel) => stage.querySelector(sel), main = $(".stage-main");
    const cat = (mood, text) => { stage.querySelectorAll(".pose").forEach((p) => p.classList.toggle("on", p.dataset.mood === mood)); const p = $(".stage-cat p"); if (p.textContent !== text) { p.textContent = text; p.classList.remove("say"); void p.offsetWidth; p.classList.add("say"); } };
    const now = () => Date.now() + offset;

    // ---------------------------------------------------------------- лапки
    function fly(count, x0) {
      if (calm) return;
      const layer = $(".stage-fly");
      for (let i = 0; i < count && layer.childElementCount < 60; i++) {
        const el = document.createElement("i"); el.innerHTML = (window.DECOR || {}).paw || "";
        el.style.cssText = `left:${x0 !== undefined ? x0 + (Math.random() * 8 - 4) : 6 + Math.random() * 88}%;--drift:${Math.round(Math.random() * 90 - 45)}px;--turn:${Math.round(Math.random() * 70 - 35)}deg;--size:${22 + Math.round(Math.random() * 24)}px;animation-delay:${i * 90}ms`;
        layer.appendChild(el); setTimeout(() => el.remove(), 3200 + i * 90);
      }
    }
    const pawCount = () => { const total = (d ? d.paws : 0) + unsent; $(".stage-paw b").textContent = total ? num(total) : ""; };
    $(".stage-paw").addEventListener("click", () => { haptic(); fx.sound.play("tick", 0.3, 0.8); const b = $(".stage-paw"); b.classList.remove("tap"); void b.offsetWidth; b.classList.add("tap"); fly(1, 88); unsent = Math.min(10, unsent + 1); pawCount(); });
    const pawTimer = setInterval(async () => {
      if (!unsent) return;
      const n = unsent; unsent = 0; mine += n;
      try { const res = await fetch(`${base}/paw?v=${viewer}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ n }) }); if (res.ok && d) { d.paws = Math.max(d.paws, (await res.json()).paws); pawCount(); } } catch (e) {}
    }, 1200);

    // ---------------------------------------------------------------- сцены
    const head = (kick, title) => `<span class="stage-kick">${kick}</span>${title ? `<h1 class="stage-title">${esc(title)}</h1>` : ""}`;
    const facts = () => `<p class="stage-facts"><span><b>${num(d.participants)}</b> ${plural(d.participants, T.people)}</span><span><b>${num(d.winners_count)}</b> ${plural(d.winners_count, T.prizes)}</span></p>`;
    const prizeList = () => (d.prizes ? `<ul class="stage-prizes">${d.prizes.slice(0, 5).map((p, i) => `<li><i>${MEDALS[i] || i + 1}</i>${esc(p)}</li>`).join("")}</ul>` : "");
    const joinLink = () => (opts.joinHref ? `<a class="btn stage-btn" href="${esc(opts.joinHref)}">${esc(T.join)}</a>` : "");
    function clock(ms) { // дни и часы пропадают, когда заканчиваются: цифры становятся крупнее
      const s = Math.max(0, Math.ceil(ms / 1000)), parts = [["d", Math.floor(s / 86400)], ["h", Math.floor(s % 86400 / 3600)], ["m", Math.floor(s % 3600 / 60)], ["s", s % 60]];
      while (parts.length > 2 && !parts[0][1]) parts.shift();
      return `<div class="clock n${parts.length}" role="timer">${parts.map(([k, v]) => `<div><b>${String(v).padStart(2, "0")}</b><small>${esc(plural(v, T.units[k]))}</small></div>`).join("")}</div>`;
    }
    const SCENES = {
      wait() { main.innerHTML = `${head(esc(T.wait), "")}<div data-clock></div><h1 class="stage-title">${esc(d.title)}</h1>${d.question ? `<p class="stage-q">${esc(d.question)}${d.mode === "number" ? `<small>${esc(T.hidden)}</small>` : ""}</p>` : ""}${facts()}${prizeList()}${joinLink()}`; clockText = ""; cat("wave", T.waitsay); },
      final() { main.innerHTML = `<div class="stage-count" role="timer"></div>`; clockText = ""; cat("check", T.finalsay); },
      close() { main.innerHTML = `${head(esc(T.closing), "")}<div class="stage-wait">${[0, 1, 2, 3].map(() => decor("paw")).join("")}</div><p class="stage-text">${esc(T.close_t)}</p>${facts()}`; cat("check", T.closesay); },
      intro(into) {
        const hex = (d.beacon && d.beacon.randomness) || "";
        main.innerHTML = `${head(esc(T.beacon), "")}<div class="stage-hex mono" aria-label="${esc(hex)}">${[...hex].map(() => "<i>0</i>").join("")}</div>${d.beacon && d.beacon.round ? `<p class="stage-text">${esc(T.beacon_t(num(d.beacon.round)))}</p>` : ""}
          ${d.answer !== null && d.answer !== undefined ? `<div class="stage-answer"><span>${esc(T.answer)}</span><b>${num(d.answer)}</b></div>` : ""}`;
        cat("hero", T.beaconsay); haptic("heavy"); fx.sound.play("thud", 0.4);
        const cells = main.querySelectorAll(".stage-hex i"), from = performance.now() - into * 1000, abc = "0123456789abcdef";
        const run = () => { // символы встают на место слева направо
          if (stopped || scene !== "intro") return;
          const done = calm ? hex.length : (performance.now() - from) / 1000 / 3.2 * hex.length;
          cells.forEach((cell, i) => { const ok = i < done; if (ok && cell.dataset.ok) return; cell.textContent = ok ? hex[i] : abc[Math.floor(Math.random() * 16)]; if (ok) { cell.dataset.ok = 1; cell.className = "ok"; } });
          if (done < hex.length) setTimeout(run, 55);
        };
        run();
      },
      group(into) {
        const rest = d.winners.slice(d.timing.solo), a = rest[0].place, b = rest[rest.length - 1].place;
        main.innerHTML = `${head(esc(T.rest(a, b)), "")}<ol class="stage-group" data-many="${rest.length > 12 ? 1 : ""}">${rest.map((w, i) => `<li style="animation-delay:${into > 1 ? 0 : Math.min(i * 90, 2200)}ms"><i>${w.place}</i><b>${esc(w.name)}</b></li>`).join("")}</ol>`;
        cat("hero", T.landsay); fx.sound.play("tick", 0.4);
      },
      place(into, index) {
        const w = d.winners[index], single = d.winners.length === 1;
        const note = w.guess !== null && w.guess !== undefined ? T.guess(num(w.guess)) : w.work ? `«${w.work.length > 140 ? w.work.slice(0, 140).trim() + "…" : w.work}» · ${num(w.score || 0)} ${plural(w.score || 0, T.votes)}` : "";
        main.innerHTML = `${head(`${single ? "" : `<i class="medal">${MEDALS[w.place - 1] || w.place}</i>`}${esc(single ? T.only : T.place(w.place))}`, "")}${w.prize ? `<p class="stage-prize">${esc(w.prize)}</p>` : ""}
          <div class="stage-drum"><div class="reel"><b>${decor("paw")}</b></div></div><p class="stage-note">${esc(note)}</p>`;
        const drum = main.querySelector(".stage-drum"), line = drum.querySelector(".reel"), names = d.names.length > 1 ? d.names : ["••••", w.name];
        const landed = (loud) => {
          main.classList.add("hit"); cat("win", T.landsay);
          if (loud) { haptic("success"); fx.sound.play("thud", 0.6); setTimeout(() => fx.sound.play("meow", 0.5), 240); fly(16); }
        };
        if (into > 3.4) { line.innerHTML = `<b>${esc(w.name)}</b>`; landed(false); fit(line); return; }
        cat("check", T.placesay[index % 3]);
        reel = fx.spinReel(line, names, 13, 64);
        const mark = scene; reel.land(w.name).then(() => { if (!stopped && scene === mark) { landed(true); fit(line); } });
      },
      done() {
        if (!d.winners.length) { main.innerHTML = `${head("", T.nobody)}<p class="stage-text">${esc(T.nobody_t)}</p>`; cat("sad", T.nobodysay); return; }
        const top = d.winners.slice(0, 3), order = top.length === 3 ? [1, 0, 2] : top.length === 2 ? [1, 0] : [0], rest = d.winners.slice(3);
        const extra = (w) => (w.guess !== null && w.guess !== undefined ? T.guess(num(w.guess)) : w.work ? `${num(w.score || 0)} ${plural(w.score || 0, T.votes)}` : "");
        main.innerHTML = `${head(`${decor("crown")}${esc(d.winners.length > 1 ? T.winners : T.winner)}`, "")}
          <div class="podium n${top.length}">${order.map((i) => `<div class="pod p${i + 1}"><b>${esc(top[i].name)}</b>${top[i].prize ? `<small>${esc(top[i].prize)}</small>` : ""}${extra(top[i]) ? `<small>${esc(extra(top[i]))}</small>` : ""}<i>${top[i].place}</i></div>`).join("")}</div>
          ${rest.length ? `<ol class="stage-rest">${rest.map((w) => `<li><i>${w.place}</i><b>${esc(w.name)}</b>${w.prize ? `<small>${esc(w.prize)}</small>` : ""}</li>`).join("")}</ol>` : ""}
          <div class="stage-acts"><button type="button" class="btn stage-btn" data-again>${ICON.repeat}${esc(T.again)}</button>${d.verify ? `<a class="btn stage-btn ghost" href="${esc(d.verify)}" target="_blank" rel="noopener">${ICON.shield}${esc(T.verify)}</a>` : ""}</div>`;
        cat("win", T.donesay);
        main.querySelector("[data-again]").addEventListener("click", () => { haptic("select"); replay = Date.now(); scene = ""; step(); });
        const verify = main.querySelector("a[href]"); if (verify && opts.openPage) verify.addEventListener("click", (e) => { e.preventDefault(); opts.openPage(verify.href); });
      },
      cancelled() { main.innerHTML = head("", T.cancelled); cat("sad", T.cancelsay); },
      none() { main.innerHTML = `${head("", T.none)}<p class="stage-text">${esc(T.none_t)}</p>`; cat("sad", ""); $(".stage-paw").hidden = true; },
    };
    const fit = (line) => { const b = line.querySelector("b:last-child"); if (b) { const wide = b.scrollWidth / b.clientWidth; if (wide > 1) b.style.fontSize = `${Math.max(0.5, 1 / wide) * 100}%`; } };

    // Где мы сейчас: сцена и сколько секунд она уже идёт.
    function where() {
      const show = replay !== null ? (Date.now() - replay) / 1000 : d.show_at && d.timing && (d.phase === "show" || d.phase === "done") ? (now() - Date.parse(d.show_at)) / 1000 : null;
      if (d.phase === "cancelled") return ["cancelled", 0];
      if (show !== null && d.timing && d.winners.length) {
        const { intro, each, solo, group } = d.timing;
        if (show < 0) return ["close", 0];
        if (show < intro) return ["intro", show];
        const k = Math.floor((show - intro) / each), into = (show - intro) % each;
        if (group && k === 0) return ["group", into];
        const index = solo - 1 - (k - group);
        if (index >= 0) return [`place:${index}`, into];
        replay = null; return ["done", 0];
      }
      if (d.phase === "wait") { const left = Date.parse(d.end_at) - now(); return [left > 10000 ? "wait" : left > 0 ? "final" : "close", 0]; }
      return [d.phase === "draw" ? "close" : "done", 0];
    }
    function step() {
      if (stopped || !d) return;
      const [name, into] = where();
      if (name !== scene) {
        if (reel) { reel.stop(); reel = null; }
        scene = name; const [key, index] = name.split(":"); stage.dataset.scene = key; main.classList.remove("hit", "in"); void main.offsetWidth; main.classList.add("in");
        SCENES[key](into, Number(index)); if (key === "done" && replay === null) fly(8);
      }
      if (scene === "wait") {
        const html = clock(Date.parse(d.end_at) - now()); if (html !== clockText) { clockText = html; main.querySelector("[data-clock]").innerHTML = html; }
      } else if (scene === "final") {
        const left = String(Math.max(1, Math.ceil((Date.parse(d.end_at) - now()) / 1000)));
        if (left !== clockText) { clockText = left; const el = main.querySelector(".stage-count"); el.textContent = left; el.classList.remove("beat"); void el.offsetWidth; el.classList.add("beat"); haptic(Number(left) < 4 ? "heavy" : "soft"); fx.sound.play("tick", 0.5, 0.75); }
      }
    }
    function dress() {
      const look = d.brand, chan = $(".stage-chan"); stage.classList.toggle("golden", d.golden); stage.classList.toggle("inked", !!(look && look.ink));
      if (look && look.ink) stage.style.cssText = fx.inkVars(look.ink, true);
      chan.innerHTML = `${look && look.logo ? `<img src="${esc(new URL(look.logo, location.href).pathname)}" alt="">` : `<i>${esc((d.channel || "?").trim().charAt(0).toUpperCase())}</i>`}<b>${esc(d.channel)}</b>`;
      const crowd = $(".stage-crowd"); // имена зрителей плывут за сценой
      if (!crowd.innerHTML && d.names.length > 5) { const half = Math.ceil(d.names.length / 2), line = (list) => { const row = Array.from({ length: Math.ceil(14 / list.length) }, () => list).flat().map((v) => `<span>${esc(v)}</span>`).join(""); return `<div><p>${row}</p><p>${row}</p></div>`; }; crowd.innerHTML = line(d.names.slice(0, half)) + line(d.names.slice(half)); }
    }

    // ---------------------------------------------------------------- связь с сервером
    const pause = () => { if (!d || d.phase === "draw") return 1500; if (d.phase === "wait") { const left = Date.parse(d.end_at) - now(); return left > 90e3 ? 10e3 : left > 6e3 ? 3e3 : 1500; } if (d.phase === "cancelled") return 60e3; return d.phase === "show" || (d.winners.length && !d.verify) ? 4000 : 15e3; };
    async function poll() {
      clearTimeout(pollTimer);
      const from = Date.now();
      try {
        const res = await fetch(`${base}?v=${viewer}`, { cache: "no-store", headers: { "ngrok-skip-browser-warning": "1" } });
        if (stopped) return;
        if (res.status === 404) { stage.dataset.scene = "none"; SCENES.none(); return; }
        if (!res.ok) throw new Error(res.status);
        const fresh = await res.json(), to = Date.now();
        if (stopped) return;
        if (to - from < best + 40) { best = Math.min(best, to - from); offset = Date.parse(fresh.now) - (from + to) / 2; } // самый быстрый ответ точнее всего сверяет часы
        const others = seen === null ? 0 : fresh.paws - seen - mine; seen = fresh.paws; mine = 0; d = fresh; if (others > 0) fly(Math.min(10, others));
        if (scene === "done" && d.verify && !main.querySelector("a[href]") && replay === null) scene = ""; // проверка честности открывается чуть позже показа
        dress(); $(".stage-eyes b").textContent = num(Math.max(1, d.viewers)); pawCount(); step();
      } catch (e) { if (!d) { main.innerHTML = `<p class="stage-text">${esc(T.offline)}</p>`; cat("sad", ""); } }
      if (!stopped) pollTimer = setTimeout(poll, pause());
    }

    const soundButton = $("[data-sound]"), drawSound = () => { soundButton.innerHTML = fx.sound.on ? ICON.sound : ICON.mute; soundButton.setAttribute("aria-pressed", fx.sound.on); };
    soundButton.addEventListener("click", () => { fx.sound.set(!fx.sound.on); haptic("select"); drawSound(); }); drawSound();
    if (opts.full) $("[data-full]").addEventListener("click", () => opts.full(stage));
    const awake = async () => { try { if (navigator.wakeLock && !document.hidden && !lock) { lock = await navigator.wakeLock.request("screen"); lock.addEventListener("release", () => { lock = null; }); } } catch (e) {} };
    const back = () => { if (!document.hidden) { awake(); poll(); } }; // вернулись на вкладку — сразу догоняем эфир
    document.addEventListener("visibilitychange", back); awake(); poll();
    const beat = setInterval(step, 200);
    return { stop() { stopped = true; clearInterval(beat); clearInterval(pawTimer); clearTimeout(pollTimer); if (reel) reel.stop(); document.removeEventListener("visibilitychange", back); if (lock) lock.release().catch(() => {}); stage.remove(); } };
  }

  return { open };
};
