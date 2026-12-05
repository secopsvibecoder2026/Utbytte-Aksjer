'use strict';

// Ferske kurser i listen på forsiden (05.12.2026).
//
// Datajobben skriver kurs, dagens endring og yield inn i tabellen fire ganger
// om dagen (_forside_rad() i fetch_stocks.py). Prisjobben skriver
// data/priser.json hvert kvarter. Dette skriptet bytter tallene i en rad når
// priser.json har en nyere kurs enn den som står der, med samme regel som
// slaaSammenKurs() i app.js: en eldre børsdag skrives aldri over en nyere.
// Yielden regnes på nytt fra årsraten (data-r) og den nye kursen.
//
// Uten JavaScript, eller når priser.json ikke svarer, står tallene fra
// datajobben. Radene og lenkene er de samme i begge tilfeller.

function kursTall(v, des) {
  return Number(v).toFixed(des).replace('.', ',');
}

function kursPst(v) {
  // «+1,23 %» med ekte minus og hardt mellomrom, som _pst() i fetch_stocks.py.
  const r = Math.round(v * 100) / 100;
  const tegn = r > 0 ? '+' : r < 0 ? '−' : '';
  return tegn + kursTall(Math.abs(r), 2) + ' %';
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

function kurstidTekst(iso, naa) {
  const t = new Date(iso);
  if (isNaN(t)) return '';
  const del = (d, valg) => new Intl.DateTimeFormat('nb-NO', Object.assign({ timeZone: 'Europe/Oslo' }, valg)).format(d);
  const kl = del(t, { hour: '2-digit', minute: '2-digit', hour12: false }).replace(':', '.');
  const dag = del(t, { year: 'numeric', month: '2-digit', day: '2-digit' });
  const iDag = del(naa || new Date(), { year: 'numeric', month: '2-digit', day: '2-digit' });
  const dato = dag === iDag ? '' : del(t, { day: 'numeric', month: 'short' }).replace(/\.$/, '') + ' ';
  return 'Kursene er oppdatert ' + dato + 'kl. ' + kl + '. ';
}

function oppdaterForsideKurs(data) {
  const aksjer = (data && data.aksjer) || {};
  let endret = 0;
  document.querySelectorAll('.forside-liste tr[data-t]').forEach(tr => {
    const ny = nyKurs({ kd: tr.dataset.kd, p: Number(tr.dataset.p), r: Number(tr.dataset.r) }, aksjer[tr.dataset.t]);
    if (!ny) return;
    const kurs = tr.querySelector('.forside-liste-kurs');
    const idag = tr.querySelector('.forside-liste-idag');
    const yld = tr.querySelector('.forside-liste-yield');
    if (kurs) kurs.textContent = kursTall(ny.pris, 2);
    if (idag) {
      idag.textContent = '';
      const s = document.createElement('span');
      if (ny.endring === null) {
        s.className = 'forside-liste-ukjent';
        s.textContent = '–';
      } else {
        const r = Math.round(ny.endring * 100) / 100;
        s.className = r > 0 ? 'forside-opp' : r < 0 ? 'forside-ned' : 'forside-flat';
        s.textContent = kursPst(ny.endring);
      }
      idag.appendChild(s);
    }
    if (yld && ny.yield !== null) yld.textContent = kursTall(ny.yield, 2) + ' %';
    endret++;
  });
  const tid = document.getElementById('liste-kurstid');
  if (endret && tid && data.oppdatert) tid.textContent = kurstidTekst(data.oppdatert);
  return endret;
}

function startForsideKurs() {
  if (!document.querySelector('.forside-liste tr[data-t]') || typeof fetch !== 'function') return;
  fetch('/data/priser.json', { cache: 'no-cache' })
    .then(r => (r.ok ? r.json() : null))
    .then(d => { if (d) oppdaterForsideKurs(d); })
    .catch(() => {});
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startForsideKurs);
  else startForsideKurs();
}

if (typeof module !== 'undefined') module.exports = { kursTall, kursPst, nyKurs, kurstidTekst };
