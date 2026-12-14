/* Pàgina Ajuts: subvencions una per una, agrupades per temes del fitxer config/temes/*.json. */
{
const { $, esc, euros, nf, ARREL, REPO } = PB;
const CC = ['var(--green)', 'var(--ink)', 'var(--warn)', 'var(--lime)', 'var(--faint)', 'light-dark(#5b7d9a,#9cc3e6)', 'light-dark(#8c4f7a,#e7a3d2)'];
const MOSTRA = 25;
let D, A, anys, st;

const nomOpcio = id => {
  if (id === 'tot') return 'Totes les subvencions';
  const [t, c] = id.split('.'), tema = D.temes.find(x => x.id === t);
  if (!tema) return null;
  const cat = c && tema.categories.find(x => x.id === c);
  return c ? (cat ? `${tema.nom}: ${cat.nom}` : null) : tema.nom;
};
function serie(id) {
  if (id === 'tot') return { v: D.total.slice(), n: D.nombre.slice() };
  const [t, c] = id.split('.'), ti = D.temes.findIndex(x => x.id === t);
  const ci = c ? D.temes[ti].categories.findIndex(x => x.id === c) : -1;
  const v = anys.map(() => 0), n = anys.map(() => 0);
  for (const a of A) if (a.tema === ti && (ci < 0 || a.categoria === ci)) { const i = anys.indexOf(a.any); v[i] += a.import; n[i]++; }
  return { v, n };
}
const suma = v => v.reduce((x, y) => x + y, 0);
const pct = (x, t) => t ? nf(x / t * 100, x / t < 0.001 ? 3 : 2) + ' %' : '—';
const etAny = a => a === anys.at(-1) && D.font.baixat?.startsWith(String(a)) ? `${a}*` : String(a);

function llegeixUrl() {
  const q = new URLSearchParams(location.search);
  const ok = id => id && nomOpcio(id) ? id : null;
  st = { a: ok(q.get('a')) || 'bici', b: ok(q.get('b')) || 'catala', t: D.temes.some(t => t.id === q.get('t')) ? q.get('t') : D.temes[0].id, off: new Set(), q: '', any: '', n: MOSTRA };
}
function desaUrl() {
  const q = new URLSearchParams({ a: st.a, b: st.b, t: st.t });
  history.replaceState(null, '', `?${q}`);
}

/* ---------- comparació ---------- */
function opcions(sel, val) {
  sel.innerHTML = `<option value="tot">Totes les subvencions</option>` + D.temes.map(t =>
    `<optgroup label="${esc(t.nom)}"><option value="${t.id}">${esc(t.nom)} (tot el tema)</option>${t.categories.map(c =>
      `<option value="${t.id}.${c.id}">${esc(t.nom)}: ${esc(c.nom)}</option>`).join('')}</optgroup>`).join('');
  sel.value = val;
}
function compara() {
  const sa = serie(st.a), sb = serie(st.b), na = nomOpcio(st.a), nb = nomOpcio(st.b);
  const ta = suma(sa.v), tb = suma(sb.v), tt = suma(D.total);
  $('ck').innerHTML = [
    [`A · ${na}`, euros(ta), `${suma(sa.n)} ajuts · ${pct(ta, tt)} de totes les subvencions`],
    [`B · ${nb}`, euros(tb), `${suma(sb.n)} ajuts · ${pct(tb, tt)} de totes les subvencions`],
    ['Per cada 100 € de A', ta ? `${nf(tb / ta * 100, tb / ta < 10 ? 1 : 0)} € de B` : '—', ta ? `Període ${anys[0]}–${etAny(anys.at(-1))}` : 'A no té cap ajut en aquest període'],
  ].map(([e, v, s]) => `<div class="kpi"><span>${esc(e)}</span><b>${v}</b><span>${esc(s)}</span></div>`).join('');
  const mx = Math.max(1, ...sa.v, ...sb.v);
  const b = (v, c) => `<div class="b" style="width:${v / mx * 100}%;background:${c}${v ? '' : ';min-width:0'}"></div>`;
  $('cbarres').innerHTML = anys.map((a, i) => `<div class="fila"><span>${etAny(a)}</span><div class="t">${b(sa.v[i], CC[0])}${b(sb.v[i], CC[1])}</div>
    <span class="v">${euros(sa.v[i])}<br>${euros(sb.v[i])}</span></div>`).join('');
  $('cll').innerHTML = `<span><i style="background:${CC[0]}"></i>A · ${esc(na)}</span><span><i style="background:${CC[1]}"></i>B · ${esc(nb)}</span>`
    + (etAny(anys.at(-1)).endsWith('*') ? `<span>* any en curs, dades fins al ${esc(dataCurta(D.font.baixat))}</span>` : '');
  $('ctaula').innerHTML = `<tr><th>Any</th><th class="n">A</th><th class="n">B</th><th class="n">B per cada 100 € de A</th><th class="n">A, % de totes</th><th class="n">B, % de totes</th></tr>`
    + anys.map((a, i) => `<tr><td>${etAny(a)}</td><td class="n">${euros(sa.v[i])}</td><td class="n">${euros(sb.v[i])}</td>
      <td class="n">${sa.v[i] ? nf(sb.v[i] / sa.v[i] * 100, 1) + ' €' : '—'}</td><td class="n">${pct(sa.v[i], D.total[i])}</td><td class="n">${pct(sb.v[i], D.total[i])}</td></tr>`).join('');
}
const dataCurta = iso => iso ? new Date(iso).toLocaleDateString('ca-ES', { day: 'numeric', month: 'long', year: 'numeric' }) : '';

/* ---------- un tema per dins ---------- */
function tema() {
  const ti = D.temes.findIndex(t => t.id === st.t), t = D.temes[ti];
  $('temes').innerHTML = D.temes.map(x => `<button role="tab" class="${x.id === st.t ? 'on' : ''}" data-t="${x.id}">${esc(x.nom)}</button>`).join('');
  $('tdesc').textContent = t.descripcio;
  const del = A.filter(a => a.tema === ti), vis = del.filter(a => !st.off.has(a.categoria));
  $('ttot').textContent = `${t.nom}: ${vis.length} ajuts, ${euros(suma(vis.map(a => a.import)))}`;
  const perCat = t.categories.map((c, ci) => { const x = del.filter(a => a.categoria === ci); return { c, ci, n: x.length, v: suma(x.map(a => a.import)) }; });
  $('cats').innerHTML = perCat.map(({ c, ci, n, v }) => `<button class="btn cat${st.off.has(ci) ? ' off' : ''}" data-c="${ci}" aria-pressed="${!st.off.has(ci)}">
    <i style="background:${CC[ci % CC.length]}"></i><span>${esc(c.nom)} <span class="faint">(${n})</span></span><b>${n ? euros(v) : 'cap'}</b></button>`).join('');
  const perAny = anys.map(a => t.categories.map((_, ci) => suma(vis.filter(x => x.any === a && x.categoria === ci).map(x => x.import))));
  const mx = Math.max(1, ...perAny.map(suma));
  $('tbarres').innerHTML = anys.map((a, i) => `<div class="fila"><span>${etAny(a)}</span><div class="apila">${perAny[i].map((v, ci) => v > 0
    ? `<div style="width:${v / mx * 100}%;background:${CC[ci % CC.length]}" title="${esc(t.categories[ci].nom)}: ${euros(v)}"></div>` : '').join('')}</div><span class="v">${euros(suma(perAny[i]))}</span></div>`).join('');
  $('fany').innerHTML = `<option value="">Tots els anys</option>` + anys.map(a => `<option ${String(a) === st.any ? 'selected' : ''}>${a}</option>`).join('');
  taula();
}
function filtrats() {
  const ti = D.temes.findIndex(t => t.id === st.t), q = st.q.toLowerCase();
  return A.filter(a => a.tema === ti && !st.off.has(a.categoria) && (!st.any || String(a.any) === st.any)
    && (!q || (a.objecte + ' ' + a.beneficiari + ' ' + a.gestor + ' ' + a.codi).toLowerCase().includes(q)))
    .sort((x, y) => y.any - x.any || y.import - x.import);
}
function taula() {
  const t = D.temes.find(t => t.id === st.t), f = filtrats();
  $('nfiles').textContent = `${f.length} ajuts · ${euros(suma(f.map(a => a.import)))}`;
  $('taula').innerHTML = `<tr><th>Any</th><th>Objecte</th><th>Beneficiari</th><th>Categoria</th><th class="n">Import</th></tr>`
    + f.slice(0, st.n).map(a => `<tr><td>${a.any}</td><td>${esc(a.objecte)}<small class="faint" style="display:block">${esc(a.gestor)} · ${esc(a.tipologia)}</small></td>
      <td>${esc(a.beneficiari)}</td><td><span class="etq"><i style="background:${CC[a.categoria % CC.length]}"></i>${esc(t.categories[a.categoria].nom)}</span></td>
      <td class="n"><button class="font" data-f="${a.idx}">${euros(a.import)}</button></td></tr>`).join('')
    + (f.length ? '' : '<tr><td colspan="5" class="mute">Cap ajut amb aquests filtres.</td></tr>');
  $('mes').hidden = f.length <= st.n;
}
function font(a) {
  const f = D.font, t = D.temes[a.tema];
  $('dlg-t').textContent = 'D\'on surt aquest ajut';
  $('dlg-c').innerHTML = `<table>${[
    ['Objecte', esc(a.objecte)], ['Beneficiari', esc(a.beneficiari)], ['Gestiona', esc(a.gestor)], ['Convocatòria', esc(a.tipologia)],
    ['Codi de subvenció', esc(a.codi)], ['Import', `${euros(a.import)} (atorgat menys reintegrat)`],
    ['Tema', `${esc(t.nom)}: ${esc(t.categories[a.categoria].nom)} · <a href="${REPO}/blob/main/${esc(t.fitxer)}">regles</a>`],
    ['Fitxer desat', `<a href="${REPO}/blob/main/${esc(f.fitxer)}">${esc(f.fitxer.split('/').pop())}</a>, fila ${a.fila}`],
    ['Enllaç oficial', `<a href="${esc(f.url)}">Open Data BCN</a>`], ['Baixat', esc(dataCurta(f.baixat))],
    ['SHA-256', `<code style="word-break:break-all;font-size:12px">${esc(f.sha256)}</code>`],
  ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join('')}</table>`;
  $('dlg').showModal();
}
function baixaCsv() {
  const t = D.temes.find(t => t.id === st.t), q = s => `"${String(s).replaceAll('"', '""')}"`;
  const txt = ['any;codi;objecte;beneficiari;gestor;convocatoria;categoria;import_eur', ...filtrats().map(a =>
    [a.any, a.codi, a.objecte, a.beneficiari, a.gestor, a.tipologia, t.categories[a.categoria].nom, (a.import / 100).toFixed(2).replace('.', ',')].map(q).join(';'))].join('\n');
  const el = document.createElement('a');
  el.href = URL.createObjectURL(new Blob(['﻿' + txt], { type: 'text/csv' }));
  el.download = `ajuts-${st.t}.csv`; el.click();
}

/* ---------- inici ---------- */
fetch(`${ARREL}dades/web/ajuts.json`).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(d => {
  D = d; anys = D.anys;
  A = D.ajuts.map((r, idx) => Object.fromEntries([...D.camps.map((k, i) => [k, r[i]]), ['idx', idx]]));
  llegeixUrl();
  $('periode').textContent = `Dades de ${anys[0]} a ${anys.at(-1)}${etAny(anys.at(-1)).endsWith('*') ? ` (el ${anys.at(-1)}, fins al ${dataCurta(D.font.baixat)})` : ''}. Les subvencions anteriors no es publiquen en aquest format.`;
  opcions($('sa'), st.a); opcions($('sb'), st.b);
  $('sa').onchange = e => { st.a = e.target.value; desaUrl(); compara(); };
  $('sb').onchange = e => { st.b = e.target.value; desaUrl(); compara(); };
  $('enllac').onclick = async e => { try { await navigator.clipboard.writeText(location.href); e.target.textContent = 'Copiat'; } catch { e.target.textContent = 'Copia-ho de la barra'; } };
  $('temes').onclick = e => { const b = e.target.closest('[data-t]'); if (!b) return; st.t = b.dataset.t; st.off.clear(); st.n = MOSTRA; desaUrl(); tema(); };
  $('cats').onclick = e => { const b = e.target.closest('[data-c]'); if (!b) return; const c = +b.dataset.c; st.off.has(c) ? st.off.delete(c) : st.off.add(c); st.n = MOSTRA; tema(); };
  $('filtre').oninput = e => { st.q = e.target.value; st.n = MOSTRA; taula(); };
  $('fany').onchange = e => { st.any = e.target.value; st.n = MOSTRA; taula(); };
  $('mes').onclick = () => { st.n += MOSTRA * 2; taula(); };
  $('taula').onclick = e => { const b = e.target.closest('[data-f]'); if (b) font(A[+b.dataset.f]); };
  $('csv').onclick = baixaCsv;
  $('fitxers').innerHTML = D.temes.map(t => `<li><a href="${REPO}/blob/main/${esc(t.fitxer)}">${esc(t.fitxer)}</a> (${esc(t.nom)}) · <a href="${REPO}/edit/main/${esc(t.fitxer)}">proposa un canvi</a></li>`).join('');
  $('font').innerHTML = `<p>Open Data BCN, conjunt <a href="${esc(D.font.url)}">${esc(D.font.conjunt)}</a>: ${nf(D.font.registres)} subvencions atorgades per l'Ajuntament i els seus instituts. Es baixa cada mes per l'API oficial i se'n desa una còpia: <a href="${REPO}/blob/main/${esc(D.font.fitxer)}">${esc(D.font.fitxer)}</a> (baixada el ${esc(dataCurta(D.font.baixat))}).</p>
    <p class="mute">No es desa el NIF. Quan qui rep l'ajut és una persona, en lloc del nom hi posem «Persona física».${D.fora_de_rang ? ` Hi ha ${nf(D.fora_de_rang)} registres d'anys incomplets que no es comparen.` : ''}</p>`;
  compara(); tema();
}).catch(() => { document.querySelector('main').insertAdjacentHTML('beforeend', '<p class="full">Encara no hi ha dades d\'ajuts. Es carreguen amb la propera actualització mensual.</p>'); });
}
