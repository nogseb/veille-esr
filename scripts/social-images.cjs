// Génère les vignettes de partage (1200 × 630) de chaque édition dans assets/social/.
// Usage : NODE_PATH=$(npm root -g) node scripts/social-images.cjs [identifiant…]
// Sans argument, toutes les éditions sont (re)générées. Nécessite Playwright et Chromium.
// La compilation du site (scripts/build.py) n'appelle pas ce script : les PNG produits sont versionnés.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const DATA = JSON.parse(fs.readFileSync(path.join(ROOT, 'content/editions.json'), 'utf8'));
const OUT = path.join(ROOT, 'assets/social');
const font = (name) => pathToFileURL(path.join(ROOT, 'assets', name)).href;

const esc = (value) => String(value)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// Mêmes règles que share_label() et share_period() dans scripts/build.py.
function label(edition) {
  const match = /S(\d+)/.exec(edition.status || '') || /-s(\d+)/.exec(edition.id);
  return match ? `S${match[1]}` : `Édition du ${edition.dateLabel}`;
}

function period(edition) {
  const raw = edition.period.split(' · ')[0];
  return raw.includes(' – ') ? raw.replace(' – ', ' au ') : raw.replace('–', ' au ');
}

function headline(edition) {
  const short = edition.title.split(' — ')[0];
  const cut = short.lastIndexOf(' et ');
  if (cut <= 0) return esc(short);
  return `${esc(short.slice(0, cut))}<br><span>${esc(short.slice(cut + 1))}.</span>`;
}

function page(edition) {
  const count = edition.signals.length;
  const actions = edition.actions.length;
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><style>
@font-face{font-family:Oswald;src:url('${font('oswald-bold.woff2')}');font-weight:700}
@font-face{font-family:'Playfair Display';src:url('${font('playfair-display-extrabold-italic.woff2')}');font-weight:800;font-style:italic}
@font-face{font-family:Manrope;src:url('${font('manrope.woff2')}');font-weight:200 800}
*{box-sizing:border-box}html,body{margin:0;width:1200px;height:630px;overflow:hidden}
body{background:#f5f5ef;font-family:Manrope,Arial,sans-serif;color:#151715}
.canvas{width:1200px;height:630px;padding:50px 70px 46px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;font-size:15px;font-weight:800;letter-spacing:1px}
.top .brand{display:flex;align-items:center;gap:12px}.top .dot{width:22px;height:22px;border-radius:50%;background:#ff3e52}
.top .org{background:#151715;color:#fff;border-radius:8px;padding:8px 15px}
.main{flex:1;display:flex;flex-direction:column;justify-content:center;min-height:0}
.kicker{font-size:15px;font-weight:800;letter-spacing:1.4px;color:#686b65;margin:0 0 14px}
h1{font-family:Oswald,Arial,sans-serif;font-size:74px;line-height:1.08;letter-spacing:-1.5px;margin:0;font-weight:700}
h1 span{color:#ff3e52;font-family:'Playfair Display',Georgia,serif;font-weight:800;font-style:italic;letter-spacing:-1px}
.featured{display:flex;gap:30px;align-items:center;border-top:1px solid #dcded5;padding-top:22px;margin-top:26px}
.featured .fact{flex:0 1 auto;max-width:400px;font-family:Oswald,Arial,sans-serif;font-weight:700;font-size:46px;line-height:1.02;color:#ff3e52;letter-spacing:-.5px}
.featured .text{flex:1;min-width:0}.featured small{display:block;font-size:13px;font-weight:800;letter-spacing:1.4px;color:#686b65;margin-bottom:6px}
.featured p{margin:0;font-size:22px;line-height:1.3;font-weight:700;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.bottom{display:flex;justify-content:space-between;align-items:center;border-top:1px solid #dcded5;padding-top:18px;margin-top:22px;font-size:17px}
.bottom strong{font-weight:800}.bottom span{font-size:15px;color:#686b65;font-weight:700}
</style></head><body><main class="canvas">
<div class="top"><span class="brand"><span class="dot"></span>VEILLE CONCURRENTS &amp; ESR · ${esc(label(edition))}</span><span class="org">TBS Education</span></div>
<div class="main"><p class="kicker">${esc(('Semaine du ' + period(edition)).toUpperCase().replace(/\b1ER\b/g, '1er'))}</p><h1>${headline(edition)}</h1>
<div class="featured"><div class="fact">${esc(edition.featuredFact)}</div><div class="text"><small>LE SIGNAL À RETENIR</small><p>${esc(edition.featuredTitle)}</p></div></div></div>
<div class="bottom"><strong>${count} signaux sourcés · ${actions} suite${actions > 1 ? 's' : ''} proposée${actions > 1 ? 's' : ''}</strong><span>nogues.app/veille-esr</span></div>
</main><script>
document.fonts.ready.then(() => {
  const canvas = document.querySelector('.canvas');
  const h1 = document.querySelector('h1');
  let size = 74;
  while (canvas.scrollHeight > 630 && size > 46) { size -= 2; h1.style.fontSize = size + 'px'; }
  document.body.dataset.ready = canvas.scrollHeight <= 630 ? 'ok' : 'overflow';
});
</script></body></html>`;
}

(async () => {
  const wanted = process.argv.slice(2);
  const editions = DATA.editions.filter((edition) => !wanted.length || wanted.includes(edition.id));
  if (wanted.length && editions.length !== wanted.length) throw new Error('Identifiant d’édition inconnu');
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const tab = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  for (const edition of editions) {
    const file = path.join(os.tmpdir(), `veille-esr-social-${edition.id}.html`);
    fs.writeFileSync(file, page(edition));
    await tab.goto(pathToFileURL(file).href, { waitUntil: 'load' });
    await tab.waitForSelector('body[data-ready]');
    const state = await tab.evaluate(() => document.body.dataset.ready);
    if (state !== 'ok') throw new Error(`Texte trop long pour la vignette : ${edition.id}`);
    await tab.screenshot({ path: path.join(OUT, `${edition.id}.png`) });
    fs.unlinkSync(file);
    console.log(`assets/social/${edition.id}.png`);
  }
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
