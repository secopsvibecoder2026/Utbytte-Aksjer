'use strict';

// Ferske kurser i de tette aksjetabellene (forsiden 05.12.2026, /aksjer/ 06.12.2026).
//
// Datajobben skriver kurs, dagens endring og yield inn i tabellen fire ganger
// om dagen (tett_rad() i fetch_stocks.py). Prisjobben skriver
// data/priser.json hvert kvarter. Dette skriptet bytter tallene i en rad når
// priser.json har en nyere kurs enn den som står der, med samme regel som
// slaaSammenKurs() i app.js: en eldre børsdag skrives aldri over en nyere.
// Yielden regnes på nytt fra årsraten (data-r) og den nye kursen.
//
// Uten JavaScript, eller når priser.json ikke svarer, står tallene fra
// datajobben. Radene og lenkene er de samme i begge tilfeller.

// De engelske listene (<html lang="en">) har samme tabell og samme skript, men
// skriver «1,234.50» og «+1.23%», som nf() og pst() i engelsk.py.
function kursEngelsk() {
  return typeof document !== 'undefined' && !!document.documentElement && document.documentElement.lang === 'en';
}

function kursTall(v, des, en = kursEngelsk()) {
  const t = Number(v).toFixed(des);
  return en ? t.replace(/\B(?=(\d{3})+(?!\d)(?=\.|$))/g, ',') : t.replace('.', ',');
}

function kursPst(v, en = kursEngelsk()) {
  // «+1,23 %» med ekte minus og hardt mellomrom, som _pst() i fetch_stocks.py.
  const r = Math.round(v * 100) / 100;
  const tegn = r > 0 ? '+' : r < 0 ? '−' : '';
  return tegn + kursTall(Math.abs(r), 2, en) + (en ? '%' : ' %');
}

// Ny verdi for raden, eller null når priser.json ikke har noe nyere.
// rad: {kd, p, r}. p: raden i priser.json.
function nyKurs(rad, p) {
  if (!p || !p.dato || !(p.pris > 0)) return null;
  if (!rad.kd || p.dato < rad.kd) return null;
  if (p.dato === rad.kd && Math.abs(p.pris - rad.p) < 0.005) return null;
  const endring = (p.endring_pct === null || p.endring_pct === undefined) ? null : Number(p.endring_pct);
  return {
    pris: p.pris,
    endring: Number.isFinite(endring) ? endring : null,
    yield: rad.r > 0 ? rad.r / p.pris * 100 : null,
  };
}

function kurstidTekst(iso, naa, en = kursEngelsk()) {
  const t = new Date(iso);
  if (isNaN(t)) return '';
  const del = (d, valg) => new Intl.DateTimeFormat(en ? 'en-GB' : 'nb-NO', Object.assign({ timeZone: 'Europe/Oslo' }, valg)).format(d);
  const tid = del(t, { hour: '2-digit', minute: '2-digit', hour12: false });
  const kl = tid.replace(':', '.');
  const dag = del(t, { year: 'numeric', month: '2-digit', day: '2-digit' });
  const iDag = del(naa || new Date(), { year: 'numeric', month: '2-digit', day: '2-digit' });
  const dato = dag === iDag ? '' : del(t, { day: 'numeric', month: 'short' }).replace(/\.$/, '') + ' ';
  if (en) return 'Prices updated ' + dato.trim() + (dato ? ', ' : '') + tid + ' Oslo time. ';
  return 'Kursene er oppdatert ' + dato + 'kl. ' + kl + '. ';
}

function oppdaterKurstabell(data) {
  const aksjer = (data && data.aksjer) || {};
  let endret = 0;
  document.querySelectorAll('table.tett-tabell tr[data-t]').forEach(tr => {
    const ny = nyKurs({ kd: tr.dataset.kd, p: Number(tr.dataset.p), r: Number(tr.dataset.r) }, aksjer[tr.dataset.t]);
    if (!ny) return;
    const kurs = tr.querySelector('.tett-kurs');
    const idag = tr.querySelector('.tett-idag');
    const yld = tr.querySelector('.tett-yield');
    if (kurs) kurs.textContent = kursTall(ny.pris, 2);
    if (idag) {
      idag.textContent = '';
      const s = document.createElement('span');
      if (ny.endring === null) {
        s.className = 'tett-ukjent';
        s.textContent = '–';
      } else {
        const r = Math.round(ny.endring * 100) / 100;
        s.className = r > 0 ? 'tett-opp' : r < 0 ? 'tett-ned' : 'tett-flat';
        s.textContent = kursPst(ny.endring);
      }
      idag.appendChild(s);
    }
    if (yld && ny.yield !== null) yld.textContent = kursTall(ny.yield, 2) + (kursEngelsk() ? '%' : ' %');
    endret++;
  });
  if (endret && data.oppdatert) {
    const tekst = kurstidTekst(data.oppdatert);
    document.querySelectorAll('[data-kurstid]').forEach(el => { el.textContent = tekst; });
  }
  return endret;
}

function startKurstabell() {
  if (!document.querySelector('table.tett-tabell tr[data-t]') || typeof fetch !== 'function') return;
  fetch('/data/priser.json', { cache: 'no-cache' })
    .then(r => (r.ok ? r.json() : null))
    .then(d => { if (d) oppdaterKurstabell(d); })
    .catch(() => {});
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startKurstabell);
  else startKurstabell();
}

if (typeof module !== 'undefined') module.exports = { kursTall, kursPst, nyKurs, kurstidTekst };
