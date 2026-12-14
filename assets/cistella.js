/* Fitxa d'una cistella de referència. La pàgina diu quina amb <body data-cistella="id">. */
{
const { $, esc, euros, nf, base, partides, barresAnys, darrerAny, ARREL, REPO } = PB;
const id = document.body.dataset.cistella;
const regla = r => ['subprograma', 'subconcepte', 'organic'].filter(k => r[k]).map(k => `${k} ${r[k]}`).join(' · ') + (r.anys ? ` (${r.anys.join(', ')})` : '');
base().then(async ({ R }) => {
  const c = R.cistelles.find(c => c.id === id);
  if (!c) { $('t').textContent = 'No s\'ha trobat la cistella'; return; }
  const ie = c.exe.findLastIndex(v => v != null), ii = c.ini.findLastIndex(v => v != null);
  $('t').textContent = c.nom; $('d').textContent = c.descripcio;
  $('fitxer').innerHTML = `<a href="${REPO}/blob/main/${esc(c.fitxer)}">${esc(c.fitxer)}</a>`;
  const k = [[`Pressupostat ${R.anys[ii]}`, euros(c.ini[ii])], [`Executat ${R.anys[ie]}`, euros(c.exe[ie])]];
  if (R.poblacio[ie]) k.push([`Per habitant ${R.anys[ie]}`, nf(c.exe[ie] / 100 / R.poblacio[ie], 2) + ' €']);
  $('k').innerHTML = k.map(([a, b]) => `<div class="kpi"><span>${a}</span><b>${b}</b></div>`).join('');
  $('cmp').href = `${ARREL}comparar/?a=${encodeURIComponent(id)}`;
  barresAnys($('barres'), id, c.ini, c.exe);
  $('regles').innerHTML = '<tr><th>Regla</th><th>Què és</th></tr>' + c.inclou.map(r => `<tr><td><code style="white-space:nowrap">${esc(regla(r))}</code></td><td>${esc(r.nota || '')}</td></tr>`).join('');
  $('no').textContent = c.no_inclou || '';
  const eq = R.equivalencies.filter(e => c.inclou.some(r => e.codi_antic.includes(r.subprograma || r.subconcepte || '—') || e.codi_nou.includes(r.subprograma || r.subconcepte || '—')));
  $('eq').textContent = eq.length ? eq.map(e => `${e.codi_antic} → ${e.codi_nou} des del ${e.des_de}: ${e.motiu}.`).join(' ') : 'Cap canvi de codi registrat per a aquesta cistella.';
  const anys = R.anys.filter((_, i) => R.total.exe[i] != null && c.linies.some(l => l.ini[i] != null || l.exe[i] != null));
  const ai = anys.map(a => R.anys.indexOf(a));
  $('linies').innerHTML = `<tr><th>Partida</th>${anys.map(a => `<th class="n">${a}</th>`).join('')}</tr>` + c.linies.map(l => `<tr><td>${esc(l.n)}<br><span class="faint">${esc(l.k.replaceAll('.', ' · '))}</span></td>${ai.map((i, j) => `<td class="n">${l.exe[i] == null ? (l.ini[i] == null ? '' : '—') : `<button class="font" data-font="${esc(l.k)}|${anys[j]}|exe">${euros(l.exe[i])}</button>`}</td>`).join('')}</tr>`).join('');
});
}
