'use strict';

/* /bevegelser/: tabellene er ferdig utfylt av datajobben (oppdater_bevegelser()
   i fetch_stocks.py), så siden er hel uten JavaScript. Prisjobben går oftere.
   Har den nyere kurser enn siden, tegnes de tre listene på nytt her. Ellers
   røres ingenting. Navn og årsrate står i #bev-data. */

const BEV_TOPP = 10;

function bevTall(v, desimaler) {
  const [hel, des] = Math.abs(v).toFixed(desimaler).split('.');
  return hel.replace(/\B(?=(\d{3})+$)/g, '\u00a0') + (des ? ',' + des : '');
}
const bevEsc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* Ordene på de to sidene. /en/movers/ bruker det samme skriptet; <html lang> avgjør. */
const BEV_ORD = {
  nb: {
    lenke: '/aksjer/', tall: bevTall, pst: v => bevTall(v, 2) + '\u00a0%',
    under: (d, kl) => 'Endring fra forrige sluttkurs, ' +
      d.toLocaleDateString('nb-NO', { weekday: 'long', day: 'numeric', month: 'long' }) + '. Oppdatert kl. ' + kl.replace(':', '.') + '.',
  },
  en: {
    lenke: '/en/stocks/', tall: (v, d) => bevTall(v, d).replace(',', '.').replace(/\u00a0/g, ','),
    pst: v => BEV_ORD.en.tall(v, 2) + '%',
    under: (d, kl) => 'Change from the previous close, ' +
      d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '') + '. Updated at ' + kl + '.',
  },
};
const bevOrd = sprak => (/^en/i.test(sprak || '') ? BEV_ORD.en : BEV_ORD.nb);

/** Samme regel som bevegelser_utvalg() i fetch_stocks.py: bare den nyeste børsdagen. */
function bevGrupper(priser, info) {
  const alle = Object.entries(priser || {})
    .filter(([t, p]) => info[t] && p && p.dato && p.pris > 0)
    .map(([t, p]) => ({ t, navn: info[t][0], rate: info[t][1], url: info[t][2], pris: p.pris, pct: p.endring_pct, dato: p.dato }));
  const dag = alle.reduce((m, b) => (b.dato > m ? b.dato : m), '');
  const rader = alle.filter(b => b.dato === dag && b.pct != null)
    .sort((a, b) => b.pct - a.pct || (a.t < b.t ? -1 : 1));
  const rund = b => Math.round(b.pct * 100) / 100;
  const opp = rader.filter(b => rund(b) > 0);
  const ned = rader.filter(b => rund(b) < 0).reverse();
  return { dag, rader, opp, ned, uendret: rader.length - opp.length - ned.length };
}

function bevRad(b, o = BEV_ORD.nb) {
  const t = bevEsc(b.t), v = Math.round(b.pct * 100) / 100;
  const klasse = v > 0 ? 'tett-opp' : v < 0 ? 'tett-ned' : 'tett-flat';
  const tegn = v > 0 ? '+' : v < 0 ? '\u2212' : '';
  return `<tr><td><a href="${b.url ? bevEsc(b.url) + '" hreflang="nb' : o.lenke + t + '/'}"><span class="tett-ticker">${t}</span><span class="tett-navn">${bevEsc(b.navn)}</span></a></td>` +
    `<td class="tall tett-idag"><span class="${klasse}">${tegn}${o.pst(v)}</span></td>` +
    `<td class="tall">${o.tall(b.pris, 2)}</td>` +
    `<td class="tall tett-yield">${b.rate > 0 ? o.pst(b.rate / b.pris * 100) : '–'}</td></tr>`;
}

async function bevOppdater() {
  const under = document.getElementById('undertittel');
  const data = document.getElementById('bev-data');
  if (!under || !data) return;
  const svar = await fetch('/data/priser.json');
  if (!svar.ok) return;
  const priser = await svar.json();
  if (!priser.oppdatert || priser.oppdatert <= (under.dataset.oppdatert || '')) return;
  const g = bevGrupper(priser.aksjer, JSON.parse(data.textContent));
  if (!g.rader.length || g.dag < (under.dataset.dag || '')) return;

  const [aar, mnd, d] = g.dag.split('-').map(Number);
  const o = bevOrd(document.documentElement.lang);
  const kl = new Date(priser.oppdatert).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Oslo' });
  under.textContent = o.under(new Date(aar, mnd - 1, d), kl);
  document.getElementById('stat-vinnere').textContent = g.opp.length;
  document.getElementById('stat-uendret').textContent = g.uendret;
  document.getElementById('stat-tapere').textContent = g.ned.length;
  for (const [navn, liste] of [['vinnere', g.opp.slice(0, BEV_TOPP)], ['tapere', g.ned.slice(0, BEV_TOPP)], ['alle', g.rader]]) {
    document.getElementById(navn + '-liste').innerHTML = liste.map(b => bevRad(b, o)).join('');
    document.getElementById('seksjon-' + navn).hidden = !liste.length;
  }
}

if (typeof document !== 'undefined') bevOppdater().catch(() => { /* tabellene fra datajobben står */ });

// Eksport for testene. Nettleseren ser ingen `module`.
if (typeof module !== 'undefined' && module.exports) module.exports = { bevGrupper, bevRad, bevOrd, BEV_ORD };
