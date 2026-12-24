'use strict';

/* Fanene i appen i adressen: /app/#portefolje/statistikk/skatt (24.12.2026).
   Før lå valget bare på skjermen, så en omlasting gikk til Oversikt, og
   tilbake-knappen lukket appen, også med et aksjevindu åpent.

   Fanene byttes fortsatt av lytterne i ui.js og portefolje.js. Her leses bare
   hvilken knapp som ble trykket, og adressen trykker på de samme knappene. */

// Nivå → hvilke knapper som velger der, og hva som er valgt fra start. Nøkkelen
// er stien ned til nivået, med verdiene fra data-attributtene.
const FANENIVAA = {
  '':                    { velger: '#tab-nav [data-tab]',                 felt: 'tab',           start: 'oversikt' },
  'oversikt':            { velger: '#oversikt-sub-nav [data-subtab]',     felt: 'subtab',        start: 'aksjer' },
  'portfolio':           { velger: '.pf-sub-btn[data-pf-tab]',            felt: 'pfTab',         start: 'beholdning' },
  'kalender':            { velger: '.kal-sub-btn[data-kal-tab]',          felt: 'kalTab',        start: 'alle' },
  'verktoy':             { velger: '[data-verktoy-subtab]',               felt: 'verktoySubtab', start: 'kalkulator' },
  'oversikt/topplistor': { velger: '#toppliste-pill-bar [data-liste]',    felt: 'liste',         start: 'yield' },
  'portfolio/statistikk':{ velger: '.stats-sub-btn[data-stats-tab]',      felt: 'statsTab',      start: 'oversikt' },
  'verktoy/kalkulator':  { velger: '#kalk-sub-nav [data-kalk-tab]',       felt: 'kalkTab',       start: 'utbytte' },
};
// Navnene i adressen der de i koden er engelske eller feilskrevet.
const FANENAVN = { portfolio: 'portefolje', topplistor: 'topplister', aar: 'utbytteaaret', hvis: 'hva-om' };
const FANEVERDI = Object.fromEntries(Object.entries(FANENAVN).map(([k, v]) => [v, k]));

/** Startvalget på hvert nivå. */
function fanerFraStart() {
  return Object.fromEntries(Object.entries(FANENIVAA).map(([n, x]) => [n, x.start]));
}

/** «portefolje/statistikk/skatt» for det som vises, uten startvalgene bakerst. */
function faneSti(valgt) {
  const deler = [];
  let nivaa = '';
  while (FANENIVAA[nivaa]) {
    const verdi = valgt[nivaa] || FANENIVAA[nivaa].start;
    deler.push({ verdi, start: verdi === FANENIVAA[nivaa].start });
    nivaa = nivaa ? nivaa + '/' + verdi : verdi;
  }
  while (deler.length && deler[deler.length - 1].start) deler.pop();
  return deler.map(d => FANENAVN[d.verdi] || d.verdi).join('/');
}

/** [[nivå, verdi], …] for en adresse, med startvalgene fylt inn. `finnes`
    avgjør om en verdi er en fane; en ukjent del og alt etter den overses. */
function faneValg(sti, finnes) {
  const deler = String(sti || '').replace(/^#/, '').split('/').filter(Boolean);
  const ut = [];
  let nivaa = '';
  while (FANENIVAA[nivaa]) {
    let verdi = deler.shift();
    if (verdi !== undefined) verdi = FANEVERDI[verdi] || verdi;
    if (verdi === undefined || !finnes(nivaa, verdi)) { verdi = FANENIVAA[nivaa].start; deler.length = 0; }
    ut.push([nivaa, verdi]);
    nivaa = nivaa ? nivaa + '/' + verdi : verdi;
  }
  return ut;
}

/** Hovedfane og underfane er egne steg for tilbake-knappen, tredje nivå ikke:
    ellers måtte man gått tilbake gjennom hver kalkulator man var innom. */
function egetSteg(fra, til, finnes) {
  const toFoerste = sti => faneValg(sti, finnes).slice(0, 2).map(x => x[1]).join('/');
  return toFoerste(fra) !== toFoerste(til);
}

const _faneValgt = fanerFraStart();
let _faneSkriver = null;       // en ventende oppdatering av adressen
let _vinduLukkes = false;      // vi har selv bedt om å gå tilbake ut av et aksjevindu

const _faneKnapp = (nivaa, verdi) => [...document.querySelectorAll(FANENIVAA[nivaa].velger)]
  .find(b => b.dataset[FANENIVAA[nivaa].felt] === verdi);

function _skrivFaneadresse() {
  _faneSkriver = null;
  if (_vinduLukkes) return;                               // popstate skriver den etterpå
  const finnes = (n, v) => !!_faneKnapp(n, v);
  const ny = faneSti(_faneValgt);
  const naa = faneSti(Object.fromEntries(faneValg(location.hash, finnes)));
  if (ny === naa) return;
  const url = location.pathname + location.search + (ny ? '#' + ny : '');
  if (egetSteg(naa, ny, finnes)) history.pushState(null, '', url);
  else history.replaceState(history.state, '', url);
}

/** Sier fra til skjermlesere hvilken fane som er valgt på et nivå. */
function _merkValgt(nivaa) {
  document.querySelectorAll(FANENIVAA[nivaa].velger).forEach(b => {
    if (b.dataset[FANENIVAA[nivaa].felt] === _faneValgt[nivaa]) b.setAttribute('aria-current', 'true');
    else b.removeAttribute('aria-current');
  });
}

/** Viser fanene adressen peker på. Trykker bare på knapper som gir en endring. */
function visFanerFraAdressen() {
  for (const [nivaa, verdi] of faneValg(location.hash, (n, v) => !!_faneKnapp(n, v))) {
    if (_faneValgt[nivaa] !== verdi) _faneKnapp(nivaa, verdi).click();
  }
}

/* ── Aksjevinduet som eget steg ── */

/** Kalles av visModal(): vinduet får ?aksje=, og tilbake-knappen lukker det. */
function vinduIAdressen(ticker) {
  const url = new URL(location.href);
  const fra = url.searchParams.get('aksje');
  if (fra === ticker) return;                             // delt lenke, eller tegnet på nytt
  url.searchParams.set('aksje', ticker);
  if (fra) history.replaceState(history.state, '', url);  // fra ett vindu til et annet
  else history.pushState({ vindu: true }, '', url);
}

/** Kalles av lukkModal() når leseren lukker vinduet på siden. */
function vinduUtAvAdressen() {
  const url = new URL(location.href);
  if (!url.searchParams.has('aksje')) return;
  if (history.state && history.state.vindu) { _vinduLukkes = true; history.back(); return; }
  url.searchParams.delete('aksje');
  history.replaceState(null, '', url.pathname + url.search + url.hash);
}

function initFaner() {
  Object.keys(FANENIVAA).forEach(_merkValgt);
  // Fanger både leserens trykk og snarveiene i appen, som trykker på knappene
  // etter hverandre. Adressen skrives én gang, når alle er ferdige.
  document.addEventListener('click', e => {
    for (const [nivaa, x] of Object.entries(FANENIVAA)) {
      const knapp = e.target.closest(x.velger);
      if (!knapp) continue;
      _faneValgt[nivaa] = knapp.dataset[x.felt];
      _merkValgt(nivaa);
      if (_faneSkriver === null) _faneSkriver = setTimeout(_skrivFaneadresse, 0);
      return;
    }
  });
  window.addEventListener('popstate', () => {
    if (_vinduLukkes) { _vinduLukkes = false; _skrivFaneadresse(); return; }
    const ticker = new URLSearchParams(location.search).get('aksje');
    const aapent = !document.getElementById('modal-overlay').classList.contains('hidden');
    if (!ticker && aapent) skjulModal();
    visFanerFraAdressen();
    if (ticker && !aapent) {
      const treff = (window.alleAksjer || []).find(a => a.ticker.toUpperCase() === ticker.toUpperCase());
      if (treff) visModal(treff);
    }
  });
}

/* ── Sveip mellom hovedfanene ── */

/** Fanen til høyre (1) eller venstre (-1) for den aktive, i rekkefølgen på skjermen. */
function naboFane(faner, aktiv, retning) {
  const i = faner.indexOf(aktiv);
  return i < 0 ? null : faner[i + retning] || null;
}

/** Et sveip som starter i noe som selv ruller sidelengs, skal ikke bytte fane. */
function sveipKanBytteFane(maal) {
  if (maal.closest('input, select, textarea, canvas, [role="dialog"], #modal-overlay')) return false;
  for (let e = maal; e && e !== document.body; e = e.parentElement) {
    if (e.scrollWidth > e.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(e).overflowX)) return false;
  }
  return true;
}

if (typeof module !== 'undefined') {
  module.exports = { FANENIVAA, faneSti, faneValg, fanerFraStart, egetSteg, naboFane };
}
