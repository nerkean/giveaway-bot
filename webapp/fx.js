/* Эффекты и чернила: звуки, барабан имён, чернильный взрыв, оттенки фирменного цвета.
   Общие для приложения и экрана эфира (live.html). Помощники приходят в x: haptic, esc, decor, calm. */
window.KlyaksaFx = (x) => {
  "use strict";
  const { haptic, esc, decor, calm } = x;
  // Звуки (CC0, см. sounds/SOURCES.md) выключены, пока человек сам их не включит в туториале, профиле или барабане.
  const sound = {
    on: false, ctx: null, buffers: {},
    init() {
      try { this.on = localStorage.getItem("kl_sound") === "1"; } catch (e) {}
      // Браузер разрешает звук только после касания, поэтому готовим его при первом же.
      document.addEventListener("pointerdown", () => { if (this.on) this.arm(); }, { passive: true });
    },
    set(on) { this.on = on; try { localStorage.setItem("kl_sound", on ? "1" : "0"); } catch (e) {} if (on) this.arm(); },
    arm() {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!this.ctx) {
        this.ctx = new Ctx();
        for (const [name, file] of [["tick", "tick.wav"], ["thud", "thud.wav"], ["meow", "meow.mp3"]]) {
          fetch(`sounds/${file}`).then((res) => res.arrayBuffer()).then((data) => new Promise((ok, no) => this.ctx.decodeAudioData(data, ok, no)))
            .then((buffer) => { this.buffers[name] = buffer; }).catch(() => {}); // без звука приложение работает как обычно
        }
      }
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
    },
    play(name, volume = 0.5, rate = 1) {
      if (!this.on || !this.ctx || !this.buffers[name]) return;
      const source = this.ctx.createBufferSource(), gain = this.ctx.createGain();
      source.buffer = this.buffers[name]; source.playbackRate.value = rate; gain.gain.value = volume;
      source.connect(gain).connect(this.ctx.destination); source.start();
    },
  };
  sound.init();

  // Лента имён. Крутится ровно, пока не известен победитель; land(имя) плавно тормозит на нём.
  // Каждое промелькнувшее имя — щелчок, а на торможении ещё и лёгкая вибрация.
  function spinReel(el, names, speed = 13, ROW = 38) {
    const SLOW = 2.4, started = performance.now();
    let frame = 0, stopped = false;
    if (calm || names.length < 2) {
      return { stop() {}, async land(name) { await new Promise((done) => setTimeout(done, calm ? 0 : 900)); el.innerHTML = `<b>${esc(name)}</b>`; } };
    }
    let list = [...names].sort(() => Math.random() - 0.5), base = 0, last = -1, ease = null;
    const show = (pos) => { // видно только соседние строки: длинная лента не нужна
      const top = Math.floor(pos);
      if (top !== last) {
        last = top;
        el.innerHTML = [top - 1, top, top + 1, top + 2].map((k) => `<b>${esc(list[((k % list.length) + list.length) % list.length])}</b>`).join("");
        const slow = ease ? Math.min(1, (performance.now() - ease.at) / ease.ms) : 0;
        sound.play("tick", ease ? 0.28 + slow * 0.3 : 0.16, 1.15 - slow * 0.3);
        if (ease) haptic("soft");
      }
      el.style.transform = `translateY(${-(pos - top + 1) * ROW}px)`;
    };
    const run = (now) => {
      if (stopped) return;
      if (!ease) show(base = (now - started) / 1000 * speed);
      else {
        const t = Math.min(1, (now - ease.at) / ease.ms);
        show(ease.from + ease.rows * (1 - Math.pow(1 - t, SLOW)));
        if (t === 1) { ease.done(); return; }
      }
      frame = requestAnimationFrame(run);
    };
    frame = requestAnimationFrame(run);
    return {
      stop() { stopped = true; cancelAnimationFrame(frame); if (ease) ease.done(); },
      async land(name) {
        await new Promise((done) => setTimeout(done, Math.max(0, 1300 - (performance.now() - started))));
        if (stopped) return;
        const rows = 13, from = Math.floor(base), next = [];
        for (let k = 0; k <= rows + 2; k++) next.push(list[(from + k) % list.length]);
        next[rows] = name; // соседи победителя — случайные участники, а не он сам
        if (next[rows - 1] === name) next[rows - 1] = names.find((n) => n !== name);
        if (next[rows + 1] === name) next[rows + 1] = names.find((n) => n !== name);
        const shift = base - from; list = next; last = -1;
        // Торможение начинается со скоростью SLOW·rows/ms: подбираем время, чтобы не было рывка.
        await new Promise((done) => { ease = { at: performance.now(), ms: SLOW * (rows - shift) / speed * 1000, from: shift, rows: rows - shift, done }; });
        if (stopped) return;
        el.innerHTML = `<b></b><b>${esc(name)}</b>`; el.style.transform = `translateY(${-ROW}px)`; // остаётся один победитель
      },
    };
  }
  // Чернильный взрыв: клякса разрастается и заливает экран.
  function inkBurst(box) {
    box.classList.add("won");
    if (calm) return;
    const el = document.createElement("div"); el.className = "burst"; el.innerHTML = decor("splat");
    box.prepend(el); setTimeout(() => box.classList.add("flooded"), 420);
  }

  function party(text, gold) { // праздник на весь экран: победа или забранный приз
    if (calm) return;
    const el = document.createElement("div"); el.className = `party ${gold ? "golden" : ""}`; el.innerHTML = `${decor("splat")}<b>${esc(text)}</b>`;
    document.body.appendChild(el); setTimeout(() => el.remove(), 2300);
  }

  // ---------------------------------------------------------------- фирменные чернила
  // Золото прописано в стилях руками, а для цвета канала те же переменные считаются из одного оттенка.
  const mix = (from, to, share) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(from.slice(i, i + 2), 16) * (1 - share) + parseInt(to.slice(i, i + 2), 16) * share).toString(16).padStart(2, "0")).join("");
  const GOLD = ["#96651A", "#D9A441", "#FFF0B8", "#E5B650", "#A9721B", "#F0CC77", "#B98225"], AT = [0, 16, 32, 46, 64, 82, 100];
  const shades = (ink) => (ink ? [mix(ink, "#000000", 0.16), ink, mix(ink, "#FFFFFF", 0.1), ink, mix(ink, "#000000", 0.12), mix(ink, "#FFFFFF", 0.05), mix(ink, "#000000", 0.08)] : GOLD);
  function inkVars(ink, dark) {
    const vars = {
      "--gold": `linear-gradient(100deg, ${shades(ink).map((c, i) => `${c} ${AT[i]}%`).join(", ")})`, "--gold-ink": "#FFFFFF", "--gold-soft": ink, "--gold-splash": ink,
      "--gold-solid": dark ? mix(ink, "#FFFFFF", 0.28) : ink, "--gold-word": dark ? mix(ink, "#FFFFFF", 0.55) : ink, "--night": mix(ink, "#070605", 0.8), "--glow": mix(ink, "#FFFFFF", 0.5),
    };
    return Object.entries(vars).map(([k, v]) => `${k}:${v}`).join(";");
  }
  // Чернила на холсте (мгновенный приз): переливы и бледные следы лап.
  function paintInk(ctx, w, h, look, golden) {
    const list = shades(look && look.ink), fill = ctx.createLinearGradient(0, 0, w, h * 0.5);
    list.forEach((c, i) => fill.addColorStop(AT[i] / 100, golden ? c : "#111111"));
    ctx.fillStyle = fill; ctx.fillRect(0, 0, w, h);
    const svg = (window.DECOR || {}).paw || "", box = ((svg.match(/viewBox="([^"]+)"/) || [])[1] || "0 0 100 100").split(/[\s,]+/).map(Number), paths = [...svg.matchAll(/ d="([^"]+)"/g)].map((m) => new Path2D(m[1]));
    ctx.fillStyle = look && look.ink ? "#FFFFFF" : golden ? "#211603" : "#F6F5F1"; ctx.globalAlpha = 0.09;
    for (let i = 0; i < Math.ceil(w / 62) * 3; i++) {
      const size = 30, k = size / box[2], x0 = (i % Math.ceil(w / 62)) * 62 + (Math.floor(i / Math.ceil(w / 62)) % 2) * 31, y0 = Math.floor(i / Math.ceil(w / 62)) * 58 + 8;
      ctx.save(); ctx.translate(x0, y0); ctx.rotate(((i * 37) % 60 - 30) / 57); ctx.scale(k, k); paths.forEach((path) => ctx.fill(path)); ctx.restore();
    }
    ctx.globalAlpha = 1;
  }

  // Картинки со своего же сервера берём по короткому адресу: так они откроются и за ngrok, и на своём домене.
  const local = (url) => { try { const u = new URL(url, location.href); return /^https?:$/.test(u.protocol) ? u.pathname : url; } catch (e) { return url; } };

  return { sound, spinReel, inkBurst, party, mix, shades, inkVars, paintInk, local };
};
