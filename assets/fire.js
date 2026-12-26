'use strict';

/* FIRE-kalkulatoren. Samme regnestykke på /verktoy/fire-kalkulator/ og i appen
   (Verktøy → Kalkulator → FIRE), så regelen finnes ett sted.

   Forutsetninger, som også står på siden:
   - kursen står stille, og alt utbytte kjøpes inn igjen til det er nok;
   - sparingen legges til én gang i året;
   - målet er månedsbeløpet etter 37,84 % skatt på hele utbyttet, uten
     skjermingsfradrag.
   Kontotypen avgjør hva som vokser underveis. På ASK utsettes skatten, så hele
   utbyttet reinvesteres. På vanlig konto trekkes skatten hvert år. Til
   26.12.2026 ga de to valgene samme svar. */

const FIRE_SKATT = 0.3784;
const FIRE_MAKS_AAR = 100;

function fireBeregn({ maaned, yieldPct, portefolje = 0, sparing = 0, konto = 'ask' }) {
  const y = yieldPct / 100;
  const skatt = konto === 'ingen' ? 0 : FIRE_SKATT;
  const brutto = maaned * 12 / (1 - skatt);
  const kapital = y > 0 ? brutto / y : Infinity;
  const vekst = konto === 'vanlig' ? y * (1 - FIRE_SKATT) : y;
  const aarTil = maal => {
    let verdi = portefolje;
    if (verdi >= maal) return 0;
    for (let n = 1; n <= FIRE_MAKS_AAR; n++) {
      verdi = verdi * (1 + vekst) + sparing * 12;
      if (verdi >= maal) return n;
    }
    return null;
  };
  return {
    brutto, kapital,
    aar: aarTil(kapital),
    halvveis: aarTil(kapital / 2),
    prosent: kapital > 0 ? Math.min(100, portefolje / kapital * 100) : 0,
  };
}

/* Ordene på de to sidene. /en/tools/fire-calculator/ bruker det samme skriptet;
   <html lang> avgjør. Appen tegner svaret selv, i ui.js. */
const FIRE_ORD = {
  nb: {
    kr: v => (v >= 1e6 ? (v / 1e6).toLocaleString('nb', { maximumFractionDigits: 2 }) + ' mill. kr' : Math.round(v).toLocaleString('nb') + ' kr'),
    pst: v => v.toFixed(1).replace('.', ',') + '\u00a0%',
    over: '> ' + FIRE_MAKS_AAR + ' år', framme: 'Allerede FIRE!', aar: n => n + ' år',
    halvveis: (n, aarstall) => '📍 Halvveis om ' + n + ' år (' + aarstall + ')',
    dato: aarstall => '🏁 FIRE-dato: ' + aarstall,
    netto: kr => '💡 Netto månedlig utbytte ved FIRE: ' + kr,
    dekket: '🎉 Porteføljen din dekker allerede målet ditt!',
    fyllInn: 'Fyll inn månedlig sparing eller nåværende portefølje for å beregne tid til FIRE.',
  },
  en: {
    kr: v => 'NOK\u00a0' + (v >= 1e6 ? (v / 1e6).toLocaleString('en-GB', { maximumFractionDigits: 2 }) + ' million' : Math.round(v).toLocaleString('en-GB')),
    pst: v => v.toFixed(1) + '%',
    over: '> ' + FIRE_MAKS_AAR + ' years', framme: 'Already FIRE!', aar: n => n + (n === 1 ? ' year' : ' years'),
    halvveis: (n, aarstall) => '📍 Halfway in ' + n + (n === 1 ? ' year (' : ' years (') + aarstall + ')',
    dato: aarstall => '🏁 FIRE date: ' + aarstall,
    netto: kr => '💡 Net monthly dividend at FIRE: ' + kr,
    dekket: '🎉 Your portfolio already covers your target!',
    fyllInn: 'Enter a monthly saving or your current portfolio to calculate the time to FIRE.',
  },
};

/** Kobler skjemaet på siden (id-ene f-*) og tegner svaret. */
function fireSide() {
  const el = id => document.getElementById(id);
  const o = /^en/i.test(document.documentElement.lang) ? FIRE_ORD.en : FIRE_ORD.nb;
  const tall = (id, ellers) => parseFloat(el(id).value) || ellers;

  const topp = el('tilbake-topp');
  window.addEventListener('scroll', () => topp.classList.toggle('hidden', window.scrollY < 400), { passive: true });
  topp.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

  function beregn() {
    const maaned = tall('f-maaned', 0), iAar = new Date().getFullYear();
    const r = fireBeregn({
      maaned, yieldPct: tall('f-yield', 5), portefolje: tall('f-portefolje', 0), sparing: tall('f-sparing', 0),
      konto: document.querySelector('input[name="f-konto"]:checked').value,
    });
    el('f-ut-kapital').textContent = o.kr(r.kapital);
    el('f-ut-brutto').textContent = o.kr(r.brutto);
    el('f-ut-ar').textContent = r.aar === null ? o.over : r.aar === 0 ? o.framme : o.aar(r.aar);
    el('f-ut-prosent').textContent = o.pst(r.prosent);
    el('f-ut-bar').style.width = r.prosent.toFixed(1) + '%';
    const linjer = r.aar ? [r.halvveis ? o.halvveis(r.halvveis, iAar + r.halvveis) : '', o.dato(iAar + r.aar), o.netto(o.kr(maaned))]
      : [r.aar === 0 ? o.dekket : o.fyllInn];
    el('f-ut-tidslinje').innerHTML = linjer.filter(Boolean).map(l => '<p>' + l + '</p>').join('');
  }

  const felt = el('f-yield'), skyver = el('f-yield-slider');
  ['f-maaned', 'f-yield', 'f-portefolje', 'f-sparing'].forEach(id => el(id).addEventListener('input', beregn));
  skyver.addEventListener('input', () => { felt.value = skyver.value; beregn(); });
  felt.addEventListener('input', () => { skyver.value = felt.value; });
  document.querySelectorAll('.yield-preset').forEach(k => k.addEventListener('click', () => {
    felt.value = skyver.value = k.dataset.yield; beregn();
  }));
  document.querySelectorAll('input[name="f-konto"]').forEach(k => k.addEventListener('change', beregn));
  beregn();
}

// Eksport for testene. Nettleseren ser ingen `module`.
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { FIRE_SKATT, FIRE_ORD, fireBeregn };
}
