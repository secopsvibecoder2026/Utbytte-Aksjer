'use strict';

/* Nedbetaling eller investering. Samme regnestykke på
   /verktoy/huslan-vs-investering/ og i appen (Verktøy → Kalkulator → Huslån).

   Nedbetaling: spart rente over perioden, minus rentefradraget på 22 %.
   Investering: samme beløp hver måned, og 37,84 % skatt på gevinsten ved salg,
   uten skjermingsfradrag.

   Grensen der de to går likt finnes med det samme regnestykket. Til 26.12.2026
   ble den regnet som avkastning × 0,6216 / 0,78. Den tommelfingerregelen ser
   ikke at skatten på aksjer først betales til slutt, så siden oppga 6,38 % som
   grense og sa samtidig at investering vant på 6,4 %. */

const HL_RENTEFRADRAG = 0.22;
const HL_AKSJESKATT   = 0.3784;
const HL_MAKS_RENTE   = 30;     // over dette sier vi bare «over 30 %»

function huslanBeregn({ restgjeld, rentePct, lopetid, ekstra, avkPct, berAr }) {
  const rM = rentePct / 100 / 12;
  const nMnd = lopetid * 12;
  const berMnd = Math.min(berAr * 12, nMnd);
  const termin = rM > 0 ? restgjeld * rM / (1 - Math.pow(1 + rM, -nMnd)) : restgjeld / nMnd;

  let uten = restgjeld, med = restgjeld, renteUten = 0, renteMed = 0, maanederSpart = 0;
  for (let m = 0; m < berMnd; m++) {
    if (uten > 0.01) { const r = uten * rM; renteUten += r; uten = Math.max(0, uten - (termin - r)); }
    if (med > 0.01) {
      const r = med * rM;
      renteMed += r;
      med = Math.max(0, med - (termin + ekstra - r));
      if (med === 0 && maanederSpart === 0) maanederSpart = berMnd - m;
    }
  }
  const avkM = avkPct / 100 / 12;
  let pf = 0;
  for (let m = 0; m < berMnd; m++) pf = (pf + ekstra) * (1 + avkM);

  const innbetalt = ekstra * berMnd;
  const spartRente = (renteUten - renteMed) * (1 - HL_RENTEFRADRAG);
  const gevinst = (pf - innbetalt) * (1 - HL_AKSJESKATT);
  return {
    termin, innbetalt, spartRente, gevinst, pf, pfNetto: innbetalt + gevinst,
    restUten: uten, restMed: med, redusertGjeld: uten - med, maanederSpart,
    fordelInvestering: gevinst - spartRente,       // negativ når nedbetaling er best
    effRente: rentePct * (1 - HL_RENTEFRADRAG), effAvkastning: avkPct * (1 - HL_AKSJESKATT),
  };
}

/** Lånerenten der de to går likt, i prosent. null når den er over HL_MAKS_RENTE. */
function huslanGrense(inn) {
  const fordel = r => huslanBeregn({ ...inn, rentePct: r }).fordelInvestering;
  if (fordel(HL_MAKS_RENTE) > 0) return null;
  let lav = 0, hoy = HL_MAKS_RENTE;
  for (let i = 0; i < 40; i++) {
    const midt = (lav + hoy) / 2;
    if (fordel(midt) > 0) lav = midt; else hoy = midt;
  }
  return (lav + hoy) / 2;
}

/* Ordene på de to sidene. /en/tools/mortgage-vs-investing/ bruker det samme
   skriptet; <html lang> avgjør. Appen tegner svaret selv, i ui.js. */
const HL_ORD = {
  nb: {
    kr: v => Math.round(v).toLocaleString('nb-NO') + ' kr',
    pst: (v, d) => (v < 0 ? '\u2212' : '') + Math.abs(v).toFixed(d).replace('.', ',') + '\u00a0%',
    renteEtter: p => 'Rente etter fradrag: ' + p + ' i året',
    avkEtter: p => 'Avkastning etter skatt: ' + p + ' i året',
    laanBest: 'Nedbetaling av lån lønner seg best', investBest: 'Investering lønner seg best',
    laanTekst: (kr, aar) => 'Du er <strong>' + kr + '</strong> bedre stilt enn ved investering over ' + aar + ' år',
    investTekst: (kr, aar) => 'Du er <strong>' + kr + '</strong> bedre stilt enn ved nedbetaling over ' + aar + ' år',
    forutsetninger: '<strong>Forutsetninger:</strong> Rentefradrag 22&nbsp;%, skatt på gevinsten 37,84&nbsp;%, uten skjermingsfradrag',
    termin: (t, i) => 'Terminbeløp: ' + t + '/mnd · Ekstra innbetalt: ' + i,
    rest: (aar, u, m) => 'Restgjeld etter ' + aar + ' år uten ekstra: ' + u + ' · med ekstra: ' + m,
    pf: (f, e) => 'Portefølje før skatt: ' + f + ' · etter skatt: ' + e,
    ferdig: aar => 'Lånet er nedbetalt <strong>' + aar.replace('.', ',') + ' år</strong> før perioden er over. Pengene du da får til overs, er ikke regnet med, så nedbetaling er bedre enn tallet viser.',
    over: 'over ' + HL_MAKS_RENTE + '&nbsp;%',
    grense: g => 'De to går likt når lånerenten er <strong>' + g + '</strong>. Over den lønner nedbetaling seg.',
  },
  en: {
    kr: v => (Math.round(v) < 0 ? '\u2212' : '') + 'NOK\u00a0' + Math.abs(Math.round(v)).toLocaleString('en-GB'),
    pst: (v, d) => (v < 0 ? '\u2212' : '') + Math.abs(v).toFixed(d) + '%',
    renteEtter: p => 'Interest after the deduction: ' + p + ' a year',
    avkEtter: p => 'Return after tax: ' + p + ' a year',
    laanBest: 'Paying down the loan comes out best', investBest: 'Investing comes out best',
    laanTekst: (kr, aar) => 'You are <strong>' + kr + '</strong> better off than with investing over ' + aar + (aar === 1 ? ' year' : ' years'),
    investTekst: (kr, aar) => 'You are <strong>' + kr + '</strong> better off than with paying down over ' + aar + (aar === 1 ? ' year' : ' years'),
    forutsetninger: '<strong>Assumptions:</strong> Interest deduction 22%, tax on the gain 37.84%, without the shielding deduction',
    termin: (t, i) => 'Instalment: ' + t + ' a month · Extra paid in: ' + i,
    rest: (aar, u, m) => 'Remaining debt after ' + aar + (aar === 1 ? ' year' : ' years') + ' without the extra: ' + u + ' · with the extra: ' + m,
    pf: (f, e) => 'Portfolio before tax: ' + f + ' · after tax: ' + e,
    ferdig: aar => 'The loan is paid off <strong>' + aar + (aar === '1' ? ' year' : ' years') + '</strong> before the period is over. The money you then have to spare is not counted, so paying down is better than the figure shows.',
    over: 'above ' + HL_MAKS_RENTE + '%',
    grense: g => 'The two are equal when the mortgage rate is <strong>' + g + '</strong>. Above that, paying down is better.',
  },
};

/** Kobler skjemaet på siden (id-ene hl-*) og tegner svaret. */
function huslanSide() {
  const el = id => document.getElementById(id);
  const o = /^en/i.test(document.documentElement.lang) ? HL_ORD.en : HL_ORD.nb;
  const tall = (id, ellers) => parseFloat(el(id).value) || ellers;

  const topp = el('tilbake-topp');
  window.addEventListener('scroll', () => topp.classList.toggle('hidden', window.scrollY < 400), { passive: true });
  topp.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

  function beregn() {
    const inn = {
      restgjeld: tall('hl-restgjeld', 3000000), rentePct: tall('hl-rente', 5.5), lopetid: Math.floor(tall('hl-lopetid', 25)) || 25,
      ekstra: tall('hl-ekstra', 5000), avkPct: tall('hl-avkastning', 8), berAr: Math.floor(tall('hl-ar', 10)) || 10,
    };
    const r = huslanBeregn(inn), grense = huslanGrense(inn), laan = r.fordelInvestering <= 0;
    el('hl-A-rente').textContent = o.kr(r.spartRente);
    el('hl-A-gjeld').textContent = o.kr(r.redusertGjeld);
    el('hl-A-total').textContent = o.kr(r.spartRente);
    el('hl-A-eff').textContent = o.renteEtter(o.pst(r.effRente, 2));
    el('hl-B-verdi').textContent = o.kr(r.pfNetto);
    el('hl-B-gevinst').textContent = o.kr(r.gevinst);
    el('hl-B-total').textContent = o.kr(r.gevinst);
    el('hl-B-eff').textContent = o.avkEtter(o.pst(r.effAvkastning, 2));
    el('hl-verdict').className = 'rounded-xl p-4 text-center space-y-1 border ' + (laan ? 'hl-verdict-laan' : 'hl-verdict-invest');
    el('hl-verdict').innerHTML = '<p class="text-sm font-bold ' + (laan ? 'text-slate-700 dark:text-slate-400' : 'text-green-700 dark:text-green-400') + '">' +
      (laan ? o.laanBest : o.investBest) + '</p><p class="text-xs text-gray-600 dark:text-gray-400">' +
      (laan ? o.laanTekst : o.investTekst)(o.kr(Math.abs(r.fordelInvestering)), inn.berAr) + '</p>';
    el('hl-detaljer').innerHTML = [
      o.forutsetninger, o.termin(o.kr(r.termin), o.kr(r.innbetalt)), o.rest(inn.berAr, o.kr(r.restUten), o.kr(r.restMed)),
      o.pf(o.kr(r.pf), o.kr(r.pfNetto)),
      r.maanederSpart > 0 ? o.ferdig(String(Math.round(r.maanederSpart / 12 * 10) / 10)) : '',
      o.grense(grense === null ? o.over : o.pst(grense, 2)),
    ].filter(Boolean).map(l => '<p>' + l + '</p>').join('');
    el('hl-resultat').classList.remove('hidden');
  }

  el('hl-beregn').addEventListener('click', beregn);
  [['hl-rente', 'hl-rente-slider'], ['hl-avkastning', 'hl-avkastning-slider']].forEach(([a, b]) => {
    el(a).addEventListener('input', () => { el(b).value = el(a).value; beregn(); });
    el(b).addEventListener('input', () => { el(a).value = el(b).value; beregn(); });
  });
  document.querySelectorAll('.rente-preset').forEach(k => k.addEventListener('click', () => {
    el('hl-rente').value = el('hl-rente-slider').value = k.dataset.rente; beregn();
  }));
  ['hl-restgjeld', 'hl-lopetid', 'hl-ekstra', 'hl-ar'].forEach(id => el(id).addEventListener('input', beregn));
  beregn();
}

// Eksport for testene. Nettleseren ser ingen `module`.
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { HL_RENTEFRADRAG, HL_AKSJESKATT, HL_ORD, huslanBeregn, huslanGrense };
}
