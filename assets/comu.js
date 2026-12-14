/* Codi compartit per totes les pàgines: capçalera, dades, formats, gràfics i panell de la font. */
(() => {
const ARREL = new URL('..', document.currentScript.src).href;
const REPO = 'https://github.com/pressupostosbarcelona/pressupostosbarcelona.github.io';
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const nf = (v, d = 0) => v.toLocaleString('ca-ES', { minimumFractionDigits: d, maximumFractionDigits: d });

/* ---------- capçalera i peu ---------- */
const PAGINES = [['', 'Inici'], ['explorar/', 'Explorar'], ['comparar/', 'Comparar'], ['cistelles/', 'Cistelles'], ['fonts/', 'Fonts'], ['metodologia/', 'Metodologia']];
function marc() {
  const actual = document.body.dataset.pagina || '';
  document.body.insertAdjacentHTML('afterbegin',
    `<div class="avis">Web en construcció. Les xifres surten de les dades oficials, però encara s'estan revisant.</div>
    <header><div class="wrap"><a class="marca" href="${ARREL}"><i>€</i>Pressupostos de Barcelona</a>
    <nav>${PAGINES.map(([h, n]) => `<a href="${ARREL}${h}" class="${h.split('/')[0] === actual ? 'on' : ''}">${n}</a>`).join('')}</nav></div></header>`);
  document.body.insertAdjacentHTML('beforeend',
    `<footer><div class="wrap">Web independent i sense afiliació política. Dades: Ajuntament de Barcelona, Open Data BCN (CC BY 4.0).
    · <a href="${ARREL}metodologia/">Metodologia</a> · <a href="${ARREL}fonts/">Fonts</a> · <a href="${REPO}">Codi i dades a GitHub</a></div></footer>
    <dialog id="dlg"><h3 id="dlg-t"></h3><div id="dlg-c"></div><p style="margin-top:16px"><button class="btn pri" id="dlg-x">Tancar</button></p></dialog>`);
  $('dlg-x').onclick = () => $('dlg').close();
}

/* ---------- dades ---------- */
const cache = {};
const carrega = nom => cache[nom] ??= fetch(`${ARREL}dades/web/${nom}.json`).then(r => {
  if (!r.ok) throw new Error(`No s'ha pogut carregar ${nom}.json`); return r.json(); });
let R = null, E = null, P = null, PIDX = null;
async function base() { [R, E] = await Promise.all([carrega('resum'), carrega('elements')]); return { R, E }; }
async function partides() {
  if (!P) { P = await carrega('partides'); PIDX = new Map(P.k.map((k, i) => [k, i])); }
  return P;
}

/* Un identificador pot ser: codi de programa (1 a 5 xifres), partida "subprograma.subconcepte.organic",
   cistella de referència (lletres) o una suma de tots aquests amb "+". */
function tipusId(id) {
  if (/^\d{1,5}$/.test(id)) return 'element';
  if (/^\d{5}\.\d+\.\d+$/.test(id)) return 'partida';
  return 'cistella';
}
const NIVELL = ['', 'Àrea', 'Política', 'Grup de programes', 'Programa', 'Subprograma'];
async function serie(id) {
  if (id.includes('+')) {
    const parts = (await Promise.all(id.split('+').map(serie))).filter(Boolean);
    if (!parts.length) return null;
    const suma = t => R.anys.map((_, i) => parts.every(p => p[t][i] == null) ? null : parts.reduce((a, p) => a + (p[t][i] || 0), 0));
    return { id, n: 'Cistella pròpia', codi: parts.map(p => p.codi).join(' + '), tipus: 'Cistella pròpia', ini: suma('ini'), exe: suma('exe'), parts };
  }
  const t = tipusId(id);
  if (t === 'element') { const e = E[id]; return e && { id, n: e.n, codi: id, tipus: NIVELL[e.nv], ini: e.ini, exe: e.exe, e }; }
  if (t === 'partida') {
    await partides(); const i = PIDX.get(id); if (i == null) return null;
    const [sp, sc, og] = id.split('.');
    return { id, n: P.n[i], codi: `${sp} · ${sc} · ${og}`, tipus: 'Partida', ini: P.ini[i], exe: P.exe[i], r: P.r[i] };
  }
  const c = R.cistelles.find(c => c.id === id);
  return c && { id, n: c.nom, codi: 'cistella', tipus: 'Cistella', ini: c.ini, exe: c.exe, c };
}

/* ---------- formats i mesures ---------- */
function euros(c) {
  if (c == null) return '—';
  const v = c / 100, a = Math.abs(v);
  if (a >= 1e8) return nf(v / 1e6, 0) + ' M€';
  if (a >= 1e6) return nf(v / 1e6, 1) + ' M€';
  if (a >= 1e4) return nf(v / 1e3, 0) + ' mil €';
  return nf(v, 0) + ' €';
}
const MESURES = [['eur', '€'], ['pct', '% del total'], ['hab', '€/habitant'], ['idx', 'Índex 100'], ['con', '€ constants']];
function mesuraDisponible(m) {
  if (m === 'hab') return R.poblacio.some(v => v);
  if (m === 'con') return R.ipc.some(v => v);
  return true;
}
function aplica(valors, m, t) {
  const tot = R.total[t];
  const baseIpc = (() => { for (let i = R.ipc.length - 1; i >= 0; i--) if (R.ipc[i]) return R.ipc[i]; })();
  let primer = null;
  return valors.map((v, i) => {
    if (v == null) return null;
    if (m === 'eur') return v;
    if (m === 'pct') return tot[i] ? v / tot[i] * 100 : null;
    if (m === 'hab') return R.poblacio[i] ? v / 100 / R.poblacio[i] : null;
    if (m === 'con') return R.ipc[i] ? v * baseIpc / R.ipc[i] : null;
    if (primer == null) { if (!v) return null; primer = v; }
    return v / primer * 100;
  });
}
function format(v, m) {
  if (v == null) return '—';
  if (m === 'eur' || m === 'con') return euros(v);
  if (m === 'pct') return nf(v, v < 0.1 ? 3 : 2) + ' %';
  if (m === 'hab') return nf(v, 2) + ' €';
  return nf(v, 0);
}
function eix(v, m) {
  if (!v) return '0';
  if (m === 'eur' || m === 'con') { const e = v / 100; return Math.abs(e) >= 1e6 ? nf(e / 1e6, e < 1e7 ? 1 : 0) + ' M' : nf(e / 1e3, 0) + ' mil'; }
  if (m === 'pct') return nf(v, v < 1 ? 2 : 1);
  return nf(v, v < 10 ? 1 : 0);
}

/* ---------- gràfics ---------- */
const COLORS = ['var(--green)', 'var(--ink)', 'var(--warn)', 'var(--faint)'];
function linies(svg, series, m, anys) {
  const W = svg.clientWidth || 600, H = svg.clientHeight || 340, estret = W < 560, L = estret ? 48 : 64, Rm = estret ? 84 : 160, T = 16, B = 30, mxc = estret ? 9 : 20;
  const tot = series.flatMap(s => s.v).filter(v => v != null);
  if (!tot.length) { svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" text-anchor="middle">No hi ha dades per a aquesta selecció</text>`; return; }
  const mx = Math.max(...tot) * 1.08 || 1, mn = Math.min(0, ...tot);
  const x = i => L + i / (anys.length - 1) * (W - L - Rm), y = v => T + (1 - (v - mn) / (mx - mn)) * (H - T - B);
  let g = '';
  for (let k = 0; k <= 4; k++) { const v = mn + (mx - mn) * k / 4; g += `<line x1="${L}" x2="${W - Rm}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${eix(v, m)}</text>`; }
  g += anys.map((a, i) => (W > 640 || i % 2 === 0) ? `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${W > 640 ? a : "'" + String(a).slice(2)}</text>` : '').join('');
  const etiq = [];
  series.forEach((s, j) => {
    let tram = [];
    const tanca = () => { if (tram.length) g += `<polyline fill="none" stroke="${COLORS[j]}" stroke-width="2.5" points="${tram.join(' ')}"/>`; tram = []; };
    s.v.forEach((v, i) => v == null ? tanca() : tram.push(`${x(i)},${y(v)}`)); tanca();
    g += s.v.map((v, i) => v == null ? '' : `<circle cx="${x(i)}" cy="${y(v)}" r="5" fill="var(--sheet)" stroke="${COLORS[j]}" stroke-width="2.5" data-font="${esc(s.id)}|${anys[i]}" style="cursor:pointer"><title>${esc(s.n)} ${anys[i]}: ${format(v, m)}. Clica per veure la font.</title></circle>`).join('');
    let u = s.v.length - 1; while (u >= 0 && s.v[u] == null) u--;
    if (u >= 0) etiq.push({ j, y: y(s.v[u]), x: x(u), n: s.n });
  });
  etiq.sort((a, b) => a.y - b.y);
  for (let k = 1; k < etiq.length; k++) if (etiq[k].y - etiq[k - 1].y < 18) etiq[k].y = etiq[k - 1].y + 18;
  g += etiq.map(e => `<text x="${e.x + 10}" y="${e.y + 4}" style="fill:${COLORS[e.j]};font-weight:600">${esc(e.n.length > mxc ? e.n.slice(0, mxc - 1) + '…' : e.n)}</text>`).join('');
  svg.innerHTML = g;
}
/* Barres per any, pressupostat (gris) i executat (verd). */
function barresAnys(el, id, ini, exe) {
  const mx = Math.max(1, ...ini.filter(v => v != null), ...exe.filter(v => v != null));
  // Sense valor: si l'any no té dades publicables és "pendent"; si en té, l'element no existia aquell any.
  const b = (v, cls, t, i) => v != null ? `<div class="b ${cls}" style="width:${Math.max(0, v) / mx * 100}%"></div>`
    : R.total[t][i] == null ? '<div class="b na" title="Sense dada oficial publicable"></div>' : '<div style="height:11px"></div>';
  const v = (x, a, t, i) => x == null && R.total[t][i] != null ? '<span>—</span>'
    : `<button class="font" data-font="${esc(id)}|${a}|${t}" style="color:var(--mute)">${x == null ? (t === 'exe' && a >= 2026 ? 'en curs' : 'pendent') : euros(x)}</button>`;
  el.innerHTML = R.anys.map((a, i) => `<div class="fila"><span>${a}</span><div class="t">${b(ini[i], 'ini', 'ini', i)}${b(exe[i], '', 'exe', i)}</div><div class="v">${v(ini[i], a, 'ini', i)}<br>${v(exe[i], a, 'exe', i)}</div></div>`).join('');
}
function sparkline(v) {
  const p = v.map((x, i) => x == null ? null : [i, x]).filter(Boolean);
  if (p.length < 2) return '<svg></svg>';
  const mx = Math.max(...p.map(q => q[1])), mn = Math.min(...p.map(q => q[1])) * .9, n = v.length - 1;
  return `<svg viewBox="0 0 300 56" preserveAspectRatio="none"><polyline fill="none" stroke="var(--green)" stroke-width="2.5" vector-effect="non-scaling-stroke" points="${p.map(([i, x]) => `${i / n * 300},${52 - (x - mn) / (mx - mn || 1) * 46}`).join(' ')}"/></svg>`;
}

/* ---------- panell "veure la font" ---------- */
function rangs(files) {
  const out = []; let a = null, b = null;
  for (const f of files) { if (a != null && f === b + 1) b = f; else { if (a != null) out.push(a === b ? a : `${a}–${b}`); a = b = f; } }
  if (a != null) out.push(a === b ? a : `${a}–${b}`);
  return out.join(', ');
}
async function mostraFont(id, any, t) {
  await base();
  const i = R.anys.indexOf(+any), fi = R.fitxer_any[i], f = fi == null ? null : R.fitxers[fi];
  const tipus = t === 'ini' ? 'Pressupostat (crèdit inicial)' : 'Executat (obligacions reconegudes, columna «Obligat»)';
  const s = id === 'total' ? { n: 'Despesa total', ini: R.total.ini, exe: R.total.exe } : await serie(id);
  $('dlg-t').textContent = `${s ? s.n : id} · ${any}`;
  const val = s ? s[t][i] : null;
  let files = '';
  if (s?.r) files = s.r[i] ? `Fila ${s.r[i]}` : '';
  else if (s?.e?.f) files = s.e.f[i]?.length ? `${s.e.f[i].length} línies: files ${rangs(s.e.f[i])}` : '';
  else if (s?.e) files = s.e.l[i] ? `Suma de ${nf(s.e.l[i])} línies amb codi ${s.codi}…` : '';
  else if (s?.c) files = `Suma de les partides de la cistella (vegeu-ne la fitxa)`;
  else if (s?.parts) files = `Suma de: ${s.parts.map(p => p.n).join(', ')}`;
  else if (id === 'total') files = 'Suma de totes les línies del fitxer';
  const motiu = R.motius[t]?.[any];
  const linkFila = f && s?.r?.[i] ? `${REPO}/blob/main/${f.ruta}#L${s.r[i]}` : f ? `${REPO}/blob/main/${f.ruta}` : null;
  const rows = val == null
    ? [['Valor', 'Sense dada publicable'], ['Motiu', motiu || (+any >= 2026 ? "Encara no hi ha dades oficials d'aquest any en format obert." : "Aquesta partida no existeix aquest any.")]]
    : [['Valor', euros(val)], ['Què és', tipus], ['Fitxer', f ? f.nom : '—'], ['Línies', files || '—'],
       ['Enllaç oficial', f?.url ? `<a href="${esc(f.url)}">Open Data BCN</a>` : '—'],
       ['Còpia desada', linkFila ? `<a href="${esc(linkFila)}">${esc(f.ruta.split('/').pop())}</a>` : '—'],
       ['Baixat', f?.baixat ? new Date(f.baixat).toLocaleDateString('ca-ES') : '—'],
       ['SHA-256', f ? `<code>${esc(f.sha256)}</code>` : '—']];
  $('dlg-c').innerHTML = `<dl>${rows.map(([a, b]) => `<dt>${a}</dt><dd>${a === 'Enllaç oficial' || a === 'Còpia desada' || a === 'SHA-256' ? b : esc(b)}</dd>`).join('')}</dl>`;
  $('dlg').showModal();
}
/* Qualsevol element amb data-font="id|any" obre el panell. El tipus el decideix la pàgina. */
document.addEventListener('click', e => {
  const b = e.target.closest('[data-font]'); if (!b) return;
  const [id, any, t] = b.dataset.font.split('|');
  mostraFont(id, any, t || window.PB_TIPUS?.() || 'exe');
});

/* ---------- cercador ---------- */
function cercador(inp, res, tria) {
  let ultima = '';
  const mostra = async () => {
    const q = inp.value.trim().toLowerCase(); ultima = q;
    if (q.length < 2) { res.classList.remove('on'); return; }
    await base();
    const norm = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    const nq = norm(q);
    const hits = [];
    for (const c of R.cistelles) if (norm(c.nom + ' ' + c.id).includes(nq)) hits.push({ id: c.id, n: c.nom, c: 'cistella', t: 'Cistella' });
    for (const [k, e] of Object.entries(E)) if (k.startsWith(q) || norm(e.n).includes(nq)) hits.push({ id: k, n: e.n, c: k, t: NIVELL[e.nv] });
    pinta(hits);
    if (q.length >= 3) {
      await partides(); if (ultima !== q) return;
      const ph = [];
      for (let i = 0; i < P.k.length && ph.length < 60; i++) if (P.k[i].startsWith(q) || norm(P.n[i]).includes(nq)) ph.push({ id: P.k[i], n: P.n[i], c: P.k[i].replaceAll('.', ' · '), t: 'Partida' });
      pinta(hits.concat(ph));
    }
  };
  const pinta = hits => {
    res.innerHTML = hits.length ? hits.slice(0, 80).map(h => `<button data-id="${esc(h.id)}"><span>${esc(h.n)} <span class="faint">${esc(h.c)}</span></span><span class="etq">${h.t}</span></button>`).join('')
      : `<p class="faint" style="padding:12px">Cap resultat.</p>`;
    res.classList.add('on');
  };
  inp.addEventListener('input', mostra); inp.addEventListener('focus', mostra);
  res.addEventListener('click', e => { const b = e.target.closest('button'); if (b) { tria(b.dataset.id); inp.value = ''; res.classList.remove('on'); } });
  document.addEventListener('click', e => { if (!e.target.closest('.cerca')) res.classList.remove('on'); });
}

function darrerAny(t) { const v = R.total[t]; for (let i = v.length - 1; i >= 0; i--) if (v[i] != null) return i; return -1; }

marc();
window.PB = { ARREL, REPO, $, esc, nf, base, partides, serie, euros, MESURES, mesuraDisponible, aplica, format, COLORS, linies, barresAnys, sparkline, cercador, darrerAny, NIVELL, get R() { return R; }, get E() { return E; } };
})();
