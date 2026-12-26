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

// Eksport for testene. Nettleseren ser ingen `module`.
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { FIRE_SKATT, fireBeregn };
}
