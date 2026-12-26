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

// Eksport for testene. Nettleseren ser ingen `module`.
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { HL_RENTEFRADRAG, HL_AKSJESKATT, huslanBeregn, huslanGrense };
}
