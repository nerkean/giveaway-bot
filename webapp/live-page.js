/* Экран эфира для стрима и компьютера: та же сцена, что в приложении, но без Telegram. */
(() => {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const decor = (name) => `<span class="decor ${name}" aria-hidden="true">${(window.DECOR || {})[name] || ""}</span>`;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, haptic = () => {};
  const LANG = /^(ru|uk|be|kk)/i.test(navigator.language || "") ? "ru" : "en";
  document.documentElement.lang = LANG;
  const ICON = {
    sound: icon('<path d="M4 9.500v5h3.500l5 4v-13l-5 4H4ZM16 9a4.500 4.500 0 0 1 0 6M18.700 6.500a8 8 0 0 1 0 11"/>'), mute: icon('<path d="M4 9.500v5h3.500l5 4v-13l-5 4H4ZM16.500 9.500l5 5M21.500 9.500l-5 5"/>'),
    repeat: icon('<path d="M4 11a8 8 0 0 1 14-4l2 2M20 4v5h-5M20 13a8 8 0 0 1-14 4l-2-2M4 20v-5h5"/>'), shield: icon('<path d="M12 3 5 6v5c0 4.500 3 8 7 10 4-2 7-5.500 7-10V6l-7-3ZM9 12l2.200 2.200L15.500 10"/>'),
  };
  const full = document.fullscreenEnabled ? () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {}) : null;
  window.KlyaksaLive({ esc, decor, ICON, haptic, calm, LANG, fx: window.KlyaksaFx({ haptic, esc, decor, calm }) }).open(document.body, new URLSearchParams(location.search).get("g") || "", { full });
})();
