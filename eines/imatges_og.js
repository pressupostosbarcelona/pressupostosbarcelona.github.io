// Genera les imatges de previsualització (1200×630) per a WhatsApp i xarxes a assets/og/.
// Ús (cal Node i Playwright):  node eines/imatges_og.js
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const ARREL = path.resolve(__dirname, '..');
const R = JSON.parse(fs.readFileSync(path.join(ARREL, 'dades/web/resum.json'), 'utf8'));
const euros = c => (c / 1e8).toLocaleString('ca-ES', { maximumFractionDigits: c >= 1e10 ? 0 : 1 }) + ' M€';

function linia(v) {
  const p = v.map((x, i) => x == null ? null : [i, x]).filter(Boolean);
  const mx = Math.max(...p.map(q => q[1])), n = v.length - 1;
  // Trams separats quan falta un any: no s'uneix el que no hi és.
  let d = '', ant = null;
  for (const [i, x] of p) { d += `${ant != null && i === ant + 1 ? 'L' : 'M'}${i / n * 1000},${200 - x / mx * 180} `; ant = i; }
  const W = 1072, x = i => 10 + i / n * (W - 20), y = x2 => 200 - x2 / mx * 180;
  d = ''; ant = null;
  for (const [i, v2] of p) { d += `${ant != null && i === ant + 1 ? 'L' : 'M'}${x(i)},${y(v2)} `; ant = i; }
  const punts = p.map(([i, v2]) => `<circle cx="${x(i)}" cy="${y(v2)}" r="8" fill="#0d1210" stroke="#45ddd3" stroke-width="5"/>`).join('');
  return `<svg width="${W}" height="210"><path d="${d}" fill="none" stroke="#45ddd3" stroke-width="6" stroke-linejoin="round"/>${punts}</svg>`;
}
function pagina(titol, sub, v) {
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;600;700&display=swap" rel="stylesheet">
  <style>body{margin:0;width:1200px;height:630px;background:#0d1210;color:#e9efec;font-family:"Instrument Sans",sans-serif;display:flex;flex-direction:column;justify-content:space-between;padding:56px 64px;box-sizing:border-box}
  .m{display:flex;align-items:center;gap:14px;font-weight:700;font-size:28px}.m i{width:42px;height:42px;border-radius:10px;background:#45ddd3;color:#0d1210;display:grid;place-items:center;font-style:normal;font-size:24px}
  h1{font-size:64px;line-height:1.05;margin:0 0 10px}p{margin:0;color:#a2aba6;font-size:28px}</style></head>
  <body><div class="m"><i>€</i>Pressupostos de Barcelona</div><div><h1>${titol}</h1><p>${sub}</p></div>${v ? linia(v) : '<div></div>'}</body></html>`;
}
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  const ie = R.total.exe.findLastIndex(v => v != null), pr = R.total.exe.findIndex(v => v != null);
  const imatges = {
    general: pagina("Quant gasta l'Ajuntament de Barcelona", `${euros(R.total.exe[ie])} executats el ${R.anys[ie]}. Cada xifra, amb la seva font.`, R.total.exe),
    comparar: pagina('Compara qualsevol partida del pressupost', 'Any per any, pressupostat i executat, amb la font de cada xifra.', null),
    ajuts: pagina('Ajuts, un per un', "Cada subvenció de l'Ajuntament, per temes que es poden comparar.", null),
  };
  for (const c of R.cistelles) {
    const i = c.exe.findLastIndex(v => v != null);
    imatges[c.id] = pagina(c.nom, `${euros(c.exe[i])} executats el ${R.anys[i]} · Evolució ${R.anys[pr]}–${R.anys[i]}`, c.exe);
  }
  fs.mkdirSync(path.join(ARREL, 'assets/og'), { recursive: true });
  for (const [nom, html] of Object.entries(imatges)) {
    await p.setContent(html, { waitUntil: 'networkidle' });
    await p.screenshot({ path: path.join(ARREL, `assets/og/${nom}.png`) });
    console.log(`assets/og/${nom}.png`);
  }
  await b.close();
})();
