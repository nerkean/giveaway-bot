/* Силуэты для картинки с итогами (bot/services/card.py): Клякса, капли, кляксы, корона.
 * Берутся из тех же рисунков, что и в приложении: webapp/klyaksa.js и webapp/decor.js.
 * Запуск: node brand/card_assets.js (нужен Playwright). Каждый файл — маска: белое рисуем, чёрное нет. */
const { chromium } = require("playwright"), fs = require("fs"), path = require("path");
const root = path.resolve(__dirname, ".."), out = path.join(root, "bot/assets/card");
const window = {};
eval(fs.readFileSync(path.join(root, "webapp/decor.js"), "utf8")); eval(fs.readFileSync(path.join(root, "webapp/klyaksa.js"), "utf8"));

(async () => {
  const browser = await chromium.launch(), page = await browser.newPage();
  const shot = async (name, svg, width, height) => {
    await page.setViewportSize({ width, height });
    await page.setContent(`<body style="margin:0;background:#000;color:#fff">${svg.replace("<svg ", `<svg style="display:block;width:${width}px;height:${height}px" preserveAspectRatio="none" `)}</body>`);
    await page.screenshot({ path: path.join(out, name + ".png") });
  };
  const cat = window.KLYAKSA.win, DARK = /#151311/g, LIGHT = /#F2EEE5/g;
  await shot("cat-body", cat.replace(DARK, "#fff").replace(LIGHT, "#000"), 880, 856);
  await shot("cat-lines", cat.replace(DARK, "#000").replace(LIGHT, "#fff"), 880, 856);
  await shot("splat", window.DECOR.splat, 1000, 1000);
  await shot("splat2", window.DECOR.splat2, 700, 700);
  await shot("drips", window.DECOR.drips, 1280, 150);
  await shot("crown", window.DECOR.crown, 160, 122);
  await browser.close();
})();
