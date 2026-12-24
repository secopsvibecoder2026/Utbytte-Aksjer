// Tests for portefolje logic (beregnKostbasis, beregnIRR, beregnTWRSerie)
const { test } = require('node:test');
const assert = require('node:assert/strict');

// Mock localStorage (needed because storage.js is required by portefolje.js)
global.localStorage = (() => {
  let store = {};
  return {
    getItem: k => store[k] ?? null,
    setItem: (k, v) => store[k] = String(v),
    removeItem: k => delete store[k],
    clear: () => { store = {}; }
  };
})();
global.window = {};
global.document = {
  getElementById: () => null,
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener: () => {}
};
global.alleAksjer = [];
global.osebxHistorikk = {};

// portefolje.js needs ui.js globals but only uses beregnKostbasis for our tests
// Stub the ui.js functions that portefolje.js might call at parse time
global.fmt = () => '—';
global.formaterDato = () => '—';
global.yieldKlasse = () => '';
global.payoutKlasse = () => '';
global.vekstKlasse = () => '';
global.beregnScore = () => 5;
global.scoreBadge = () => '';
global.visModal = () => {};
global.SEKTOR_FARGE = {};
global.FARGE_FALLBACK = '#9ca3af';

const { aksjerTilUtbytteaaret, kjopTilSkatt, skatteaarFor, skatteaarListe, kommendeUtbytteIAaret, beregnedeUtbytter, medBeregnetUtbytte, beregnSkatteaar: _skatteaar, _kvartalSummer, beregnKostbasis, osebxForSammeKjop, beregnIRR, beregnTWRSerie, beregnUtbyttePrognose, _leggTilMnd, beregnUtbytteskatt, beregnSkatteaar, nesteUtbyttePerAksje } = require('../assets/portefolje.js');

// ── beregnKostbasis ─────────────────────────────────────────────────────────

test('beregnKostbasis: tomme transaksjoner gir nullverdier', () => {
  const result = beregnKostbasis('EQNR', {});
  assert.equal(result.antall, 0);
  assert.equal(result.totalKost, 0);
  assert.equal(result.vwap, 0);
  assert.equal(result.mottattUtbytte, 0);
});

test('beregnKostbasis: enkelt kjøp gir riktig VWAP', () => {
  const txMap = {
    EQNR: [{ id: '1', dato: '2024-01-15', type: 'kjøp', antall: 100, kurs: 300 }]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 100);
  assert.equal(result.totalKost, 30000);
  assert.equal(result.vwap, 300);
  assert.equal(result.mottattUtbytte, 0);
});

test('beregnKostbasis: kjøp deretter salg gir riktig gjenværende VWAP', () => {
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 300 },
      { id: '2', dato: '2024-06-01', type: 'salg', antall: 50, kurs: 320 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 50);
  // FIFO: 50 av 100 aksjer à 300 kr solgt — gjenværende lott 50 × 300 = 15000
  assert.equal(result.totalKost, 15000);
  assert.equal(result.vwap, 300);
});

test('beregnKostbasis: ekte FIFO — salg forbruker eldste lott først', () => {
  // Kjøp 100 @ 100, kjøp 100 @ 300, selg 100.
  // FIFO (sktl. § 10-36): den eldste lotten (100 @ 100) selges.
  // Gjenværende: 100 @ 300 = 30 000 kr (snittkost-metoden ville gitt 20 000).
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 },
      { id: '2', dato: '2024-03-01', type: 'kjøp', antall: 100, kurs: 300 },
      { id: '3', dato: '2024-06-01', type: 'salg', antall: 100, kurs: 350 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 100);
  assert.equal(result.totalKost, 30000);
  assert.equal(result.vwap, 300);
});

test('beregnKostbasis: FIFO håndterer salg på tvers av flere lotter', () => {
  // Selg 150: hele lott 1 (100 @ 100) + 50 av lott 2 (@ 300).
  // Gjenværende: 50 @ 300 = 15 000 kr.
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 },
      { id: '2', dato: '2024-03-01', type: 'kjøp', antall: 100, kurs: 300 },
      { id: '3', dato: '2024-06-01', type: 'salg', antall: 150, kurs: 350 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 50);
  assert.equal(result.totalKost, 15000);
  assert.equal(result.vwap, 300);
});

test('beregnKostbasis: FIFO sorterer på dato uavhengig av innleggsrekkefølge', () => {
  // Transaksjonene ligger i «feil» rekkefølge i listen — dato skal styre.
  const txMap = {
    EQNR: [
      { id: '3', dato: '2024-06-01', type: 'salg', antall: 100, kurs: 350 },
      { id: '2', dato: '2024-03-01', type: 'kjøp', antall: 100, kurs: 300 },
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.totalKost, 30000);
});

test('beregnKostbasis: oversalg tømmer beholdningen uten negativt antall', () => {
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 50, kurs: 200 },
      { id: '2', dato: '2024-06-01', type: 'salg', antall: 80, kurs: 220 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 0);
  assert.equal(result.totalKost, 0);
  assert.equal(result.vwap, 0);
});

test('beregnKostbasis: kjøp pluss utbytte gir riktig mottattUtbytte', () => {
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 300 },
      { id: '2', dato: '2024-06-15', type: 'utbytte', antall: 100, kurs: 8.5 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 100);
  assert.equal(result.mottattUtbytte, 850);
});

test('beregnKostbasis: multiple kjøp gir vektet snitt VWAP', () => {
  const txMap = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 200 },
      { id: '2', dato: '2024-03-01', type: 'kjøp', antall: 100, kurs: 300 }
    ]
  };
  const result = beregnKostbasis('EQNR', txMap);
  assert.equal(result.antall, 200);
  assert.equal(result.totalKost, 50000);
  assert.equal(result.vwap, 250); // (20000 + 30000) / 200
});

test('beregnKostbasis: ukjent ticker returnerer nullverdier', () => {
  const txMap = { EQNR: [] };
  const result = beregnKostbasis('DNB', txMap);
  assert.equal(result.antall, 0);
  assert.equal(result.totalKost, 0);
  assert.equal(result.vwap, 0);
  assert.equal(result.mottattUtbytte, 0);
});

// ── beregnIRR ───────────────────────────────────────────────────────────────

test('beregnIRR: ingen transaksjoner gir harNokData=false', () => {
  global.alleAksjer = [];
  const result = beregnIRR({});
  assert.equal(result.harNokData, false);
  assert.equal(result.arsak, 'ingen_transaksjoner');
});

test('beregnIRR: positiv kontantstrøm gir positiv IRR', () => {
  const tx = { EQNR: [{ id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 120, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, true);
  assert.ok(result.irr_ar > 0, 'IRR bør være positiv ved kursgevinst');
});

test('beregnIRR: negativ kontantstrøm gir negativ IRR', () => {
  const tx = { EQNR: [{ id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 80, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, true);
  assert.ok(result.irr_ar < 0, 'IRR bør være negativ ved kurstap');
});

test('beregnIRR: salg og utbytte teller som positive kontantstrømmer', () => {
  const tx = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp',    antall: 100, kurs: 100 },
      { id: '2', dato: '2024-06-01', type: 'utbytte',  antall: 100, kurs: 5   },
      { id: '3', dato: '2024-09-01', type: 'salg',     antall: 50,  kurs: 110 }
    ]
  };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 105, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, true);
  assert.ok(typeof result.irr_ar === 'number');
  assert.ok(typeof result.periodeAr === 'number');
});

test('beregnIRR: ingen aksjer med kjent pris gir harNokData=false', () => {
  const tx = { EQNR: [{ id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 0, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, false);
  assert.equal(result.arsak, 'ingen_beholdning');
});

// Regresjonstester for B7: beregnIRR() viste tidligere «trenger transaksjoner»
// for alle fire feilårsaker under ett, selv når brukeren hadde massevis av
// registrerte transaksjoner. Hver gren skal nå ha sin egen årsakskode.
test('beregnIRR: solgt hele beholdningen gir arsak=ingen_beholdning', () => {
  const tx = {
    EQNR: [
      { id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 },
      { id: '2', dato: '2024-06-01', type: 'salg', antall: 100, kurs: 120 }
    ]
  };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 120, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, false);
  assert.equal(result.arsak, 'ingen_beholdning');
});

test('beregnIRR: periode under 30 dager gir arsak=for_kort_periode', () => {
  const for10Dager = new Date();
  for10Dager.setDate(for10Dager.getDate() - 10);
  const dato = for10Dager.toISOString().slice(0, 10);

  const tx = { EQNR: [{ id: '1', dato, type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 110, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, false);
  assert.equal(result.arsak, 'for_kort_periode');
});

test('beregnIRR: ekstremt tap som ikke konvergerer gir arsak=ingen_konvergens', () => {
  // Newton-Raphson bryter tidlig når r beveger seg forbi -1 (total ruin).
  // Verifisert manuelt: 99,5 %+ kurstap over flere år trigger dette
  // pålitelig og er datouavhengig (2020-datoen er alltid > 30 dager gammel).
  const tx = { EQNR: [{ id: '1', dato: '2020-01-01', type: 'kjøp', antall: 100, kurs: 1000 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 0.5, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, false);
  assert.equal(result.arsak, 'ingen_konvergens');
});

// Regresjonstest for at annualisering over korte perioder ikke lenger vises
// direkte som "IRR": +15 % kursgevinst på 31 dager annualisert til (1+r)^365
// blir ca. +418 %, teknisk korrekt men villedende. Under ett år skal UI-en
// vise periodeAvkastning (den faktiske gevinsten over perioden) i stedet.
test('beregnIRR: kort periode (< 1 år) gir annualisert=false og korrekt periodeAvkastning', () => {
  const for31Dager = new Date();
  for31Dager.setDate(for31Dager.getDate() - 31);
  const dato = for31Dager.toISOString().slice(0, 10);

  const tx = { EQNR: [{ id: '1', dato, type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 115, navn: 'Equinor' }]; // +15 % kursgevinst
  const result = beregnIRR(tx);

  assert.equal(result.harNokData, true);
  assert.equal(result.annualisert, false, 'periode under 1 år skal ikke annualiseres i UI');
  assert.ok(typeof result.periodeAvkastning === 'number');
  // periodeAvkastning skal reflektere den faktiske gevinsten (~15 %), ikke
  // det annualiserte tallet (~418 %) — liten toleranse for rentesrente-effekt.
  assert.ok(Math.abs(result.periodeAvkastning - 15) < 0.5,
    `periodeAvkastning bør være ~15 %, var ${result.periodeAvkastning}`);
  // irr_ar finnes fortsatt (brukes ikke i UI når annualisert=false, men skal
  // ikke fjernes — andre steder i koden kan ønske det rå annualiserte tallet).
  assert.ok(result.irr_ar > 100, 'annualisert tall over kort periode skal fortsatt være stort');
});

test('beregnIRR: lang periode (≥ 1 år) gir annualisert=true', () => {
  const tx = { EQNR: [{ id: '1', dato: '2024-01-01', type: 'kjøp', antall: 100, kurs: 100 }] };
  global.alleAksjer = [{ ticker: 'EQNR', pris: 120, navn: 'Equinor' }];
  const result = beregnIRR(tx);
  assert.equal(result.harNokData, true);
  assert.equal(result.annualisert, true);
});

// ── beregnTWRSerie ──────────────────────────────────────────────────────────

test('beregnTWRSerie: uten transaksjoner = lik prisutvikling', () => {
  const historikk = { '2024-01-01': 100000, '2024-01-02': 105000, '2024-01-03': 110000 };
  const datoer    = ['2024-01-01', '2024-01-02', '2024-01-03'];
  const serie = beregnTWRSerie(historikk, datoer, {});
  assert.equal(serie.length, 3);
  assert.equal(serie[0], 100);
  assert.ok(Math.abs(serie[1] - 105) < 0.01);
  assert.ok(Math.abs(serie[2] - 110) < 0.01);
});

test('beregnTWRSerie: kontantstrøm MELLOM snapshots justeres også ut', () => {
  // Snapshots 1. og 3. jan; kjøp 2. jan (ingen snapshot den dagen).
  // Uten fix ble hele innskuddet talt som avkastning.
  const historikk = { '2024-01-01': 100000, '2024-01-03': 115000 };
  const datoer    = ['2024-01-01', '2024-01-03'];
  const tx = { EQNR: [{ id: '1', dato: '2024-01-02', type: 'kjøp', antall: 50, kurs: 200 }] };
  const serie = beregnTWRSerie(historikk, datoer, tx);
  assert.equal(serie[0], 100);
  // 115000 / (100000 + 10000) * 100 ≈ 104.55 — ikke 115
  assert.ok(Math.abs(serie[1] - (115000 / 110000 * 100)) < 0.01);
});

test('beregnTWRSerie: kontantstrøm på siste snapshot-dato telles med', () => {
  // Kjøp samme dag som siste snapshot: snapshotet inkluderer kjøpet,
  // så innskuddet må inn i nevneren for ikke å telles som avkastning.
  const historikk = { '2024-01-01': 100000, '2024-01-05': 112000 };
  const datoer    = ['2024-01-01', '2024-01-05'];
  const tx = { EQNR: [{ id: '1', dato: '2024-01-05', type: 'kjøp', antall: 50, kurs: 200 }] };
  const serie = beregnTWRSerie(historikk, datoer, tx);
  // 112000 / (100000 + 10000) * 100 ≈ 101.82 — ikke 112
  assert.ok(Math.abs(serie[1] - (112000 / 110000 * 100)) < 0.01);
});

test('beregnTWRSerie: nyttinnskudd justeres ut av TWR', () => {
  // Dag 1: portefølje 100k. Kjøp 50 aksjer à 200 kr = 10k innskudd.
  // Dag 2: portefølje 115k. Uten TWR: 115%. Med TWR: 115/(100+10)*100 ≈ 104.55%
  const historikk = { '2024-01-01': 100000, '2024-01-02': 115000 };
  const datoer    = ['2024-01-01', '2024-01-02'];
  const tx = { EQNR: [{ id: '1', dato: '2024-01-01', type: 'kjøp', antall: 50, kurs: 200 }] };
  const serie = beregnTWRSerie(historikk, datoer, tx);
  assert.equal(serie[0], 100);
  assert.ok(Math.abs(serie[1] - (115000 / 110000 * 100)) < 0.01);
});

// ── beregnUtbyttePrognose («Min utbyttelønn») ───────────────────────────────

test('_leggTilMnd: håndterer årsskifte og klemmer dag til 28', () => {
  assert.equal(_leggTilMnd('2026-11-15', 3), '2027-02-15');
  assert.equal(_leggTilMnd('2026-01-31', 1), '2026-02-28');
  assert.equal(_leggTilMnd('2026-07-01', 12), '2027-07-01');
});

test('prognose: kvartalsvis med annonsert fremtidig betalingsdato gir 4 betalinger', () => {
  const beholdning = [{
    ticker: 'EQNR', navn: 'Equinor', antall: 100, forv_ar: 1448,
    frekvens: 'Kvartalsvis', ex_dato: '2026-08-13', betaling_dato: '2026-08-27'
  }];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.utbetalinger.length, 4);
  assert.equal(p.utbetalinger[0].dato, '2026-08-27');
  assert.equal(p.utbetalinger[0].annonsert, true);
  assert.equal(p.utbetalinger[1].annonsert, false);
  assert.ok(Math.abs(p.utbetalinger[0].belop - 362) < 0.01);
  assert.ok(Math.abs(p.bruttoAr - 1448) < 0.01);
});

test('prognose: passert betalingsdato rulles frem og mister annonsert-status', () => {
  const beholdning = [{
    ticker: 'TEL', navn: 'Telenor', antall: 50, forv_ar: 500,
    frekvens: 'Halvårlig', betaling_dato: '2026-05-20'
  }];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.utbetalinger.length, 2);
  assert.equal(p.utbetalinger[0].dato, '2026-11-20');  // +6 mnd fra passert dato
  assert.equal(p.utbetalinger[0].annonsert, false);
});

test('prognose: årlig betaler nøyaktig én gang på 12 måneder', () => {
  const beholdning = [{
    ticker: 'ORK', navn: 'Orkla', antall: 10, forv_ar: 100,
    frekvens: 'Årlig', betaling_dato: '2026-04-15'
  }];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.utbetalinger.length, 1);
  assert.equal(p.utbetalinger[0].dato, '2027-04-15');
});

test('prognose: uten datoer brukes typiske måneder som estimat', () => {
  const beholdning = [{
    ticker: 'X', navn: 'X ASA', antall: 10, forv_ar: 400, frekvens: 'Kvartalsvis'
  }];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.utbetalinger.length, 4);
  assert.ok(p.utbetalinger.every(u => u.annonsert === false));
  assert.equal(p.utbetalinger[0].dato, '2026-09-15');  // neste default-kvartalsmåned
});

test('prognose: uregelmessig uten dato havner i utenDato-listen', () => {
  const beholdning = [{
    ticker: 'Y', navn: 'Y ASA', antall: 5, forv_ar: 250, frekvens: 'Uregelmessig'
  }];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.utbetalinger.length, 0);
  assert.equal(p.utenDato.length, 1);
  assert.equal(p.utenDato[0].belop, 250);
});

test('prognose: månedssummer dekker 12 rullerende måneder og summerer til brutto', () => {
  const beholdning = [
    { ticker: 'A', navn: 'A', antall: 1, forv_ar: 1200, frekvens: 'Månedlig', betaling_dato: '2026-07-20' },
    { ticker: 'B', navn: 'B', antall: 1, forv_ar: 400,  frekvens: 'Kvartalsvis', betaling_dato: '2026-09-10' }
  ];
  const p = beregnUtbyttePrognose(beholdning, '2026-07-05');
  assert.equal(p.mndSum.length, 12);
  assert.equal(p.mndSum[0].key, '2026-07');
  assert.equal(p.mndSum[11].key, '2027-06');
  const sumMnd = p.mndSum.reduce((s, m) => s + m.belop, 0);
  assert.ok(Math.abs(sumMnd - p.bruttoAr) < 0.01);
  assert.ok(Math.abs(p.bruttoAr - 1600) < 0.01);  // 12×100 + 4×100
});

test('prognose: aksjer uten utbytte bidrar ikke', () => {
  const p = beregnUtbyttePrognose([{ ticker: 'Z', navn: 'Z', antall: 10, forv_ar: 0, frekvens: 'Årlig' }], '2026-07-05');
  assert.equal(p.utbetalinger.length, 0);
  assert.equal(p.bruttoAr, 0);
});

// ── utbetalingsmaaneder i prognosen ───────────────────────────────────────
//
// Feltet ble beregnet for 142 av 155 aksjer og brukt null steder i frontend
// fram til 15.09.2026. Fallbacken — en hardkodet tabell — bommet på samtlige
// faktiske utbetalingsmåneder for 121 av de 136 aksjene den gjaldt.
test('prognosen bruker de ekte utbetalingsmånedene', () => {
  const p = beregnUtbyttePrognose(
    [{ ticker: 'X', navn: 'X', forv_ar: 1200, frekvens: 'Halvårlig', utbetalingsmaaneder: [5, 11] }],
    '2026-09-15');
  const med = p.mndSum.filter(m => m.belop > 0).map(m => m.key);
  assert.deepEqual(med, ['2026-11', '2027-05'], JSON.stringify(med));
});

test('prognosen faller tilbake når mønsteret mangler', () => {
  // Uten mønster beholdes den gamle veien — en gjetning er bedre enn ingenting.
  const p = beregnUtbyttePrognose(
    [{ ticker: 'Y', navn: 'Y', forv_ar: 1200, frekvens: 'Halvårlig' }], '2026-09-15');
  assert.ok(p.mndSum.some(m => m.belop > 0));
});

test('årssummen er intakt selv når antall måneder ikke matcher frekvensen', () => {
  // En halvårlig betaler kan ha tre registrerte måneder fordi datoene glir
  // mellom år. Deles beløpet på frekvensen i stedet for på antall måneder,
  // blir årssummen 1,5x for høy.
  const p = beregnUtbyttePrognose(
    [{ ticker: 'Z', navn: 'Z', forv_ar: 900, frekvens: 'Halvårlig', utbetalingsmaaneder: [4, 5, 11] }],
    '2026-01-10');
  const sum = p.mndSum.reduce((s, m) => s + m.belop, 0);
  assert.equal(Math.round(sum), 900, `sum ble ${sum}`);
});

test('en annonsert betalingsdato overstyrer mønsteret for den utbetalingen', () => {
  const p = beregnUtbyttePrognose(
    [{ ticker: 'A', navn: 'A', forv_ar: 1000, frekvens: 'Årlig',
       utbetalingsmaaneder: [5], betaling_dato: '2026-05-22' }], '2026-05-01');
  const annonsert = p.utbetalinger.filter(u => u.annonsert);
  assert.equal(annonsert.length, 1);
  assert.equal(annonsert[0].dato, '2026-05-22');
});

test('søppel i utbetalingsmaaneder faller trygt tilbake', () => {
  for (const m of [null, [], 'tull', [0], [13], [NaN]]) {
    const p = beregnUtbyttePrognose(
      [{ ticker: 'S', navn: 'S', forv_ar: 600, frekvens: 'Årlig', utbetalingsmaaneder: m }],
      '2026-09-15');
    const sum = p.mndSum.reduce((s, x) => s + x.belop, 0);
    assert.ok(sum >= 0 && Number.isFinite(sum), JSON.stringify(m));
  }
});

// ── beregnUtbytteskatt — tilbakebetaling og skjerming per aksje (2026-10-03) ──
test('beregnUtbytteskatt: tilbakebetaling av kapital skattlegges ikke ved utbetaling', () => {
  const r = beregnUtbytteskatt([{ brutto: 1000, kostbasis: 0, kapitalAndel: 1 }], 0.3784, 0.031);
  assert.equal(r.skatt, 0);
  assert.equal(r.kapital, 1000);
  assert.equal(r.netto, 1000);
});

test('beregnUtbytteskatt: delt utbetaling skattlegges bare på utbyttedelen', () => {
  const r = beregnUtbytteskatt([{ brutto: 1000, kostbasis: 0, kapitalAndel: 0.25 }], 0.3784, 0.031);
  assert.ok(Math.abs(r.skatt - 750 * 0.3784) < 1e-9);
});

test('beregnUtbytteskatt: skjerming på én aksje senker ikke skatten på en annen', () => {
  // A: stor kostpris, lite utbytte → 3 100 kr skjerming, bare 100 kr å bruke den på.
  // B: 1 000 kr utbytte uten kostpris. Felles skjerming ville gitt 0 kr skatt.
  const r = beregnUtbytteskatt([
    { brutto: 100,  kostbasis: 100000, kapitalAndel: 0 },
    { brutto: 1000, kostbasis: 0,      kapitalAndel: 0 },
  ], 0.3784, 0.031);
  assert.ok(Math.abs(r.skattbart - 1000) < 1e-9);
  assert.ok(Math.abs(r.skatt - 378.4) < 1e-9);
});

test('beregnUtbytteskatt: vanlig utbytte gir samme skatt som før', () => {
  const r = beregnUtbytteskatt([{ brutto: 1000, kostbasis: 10000, kapitalAndel: 0 }], 0.3784, 0.031);
  assert.ok(Math.abs(r.skatt - (1000 - 310) * 0.3784) < 1e-9);
});

// ── Tilbakebetalt kapital, realisert gevinst og skatteåret (2026-10-03) ─────
test('beregnKostbasis: tilbakebetalt kapital trekkes fra inngangsverdien, eldste først', () => {
  const tx = { X: [
    { type: 'kjøp',    dato: '2024-01-10', antall: 100, kurs: 50 },
    { type: 'kjøp',    dato: '2024-06-10', antall: 100, kurs: 40 },
    { type: 'kapital', dato: '2025-03-01', antall: 150, kurs: 2 },
  ] };
  const kb = beregnKostbasis('X', tx);
  assert.equal(kb.antall, 200);
  assert.equal(kb.totalKost, 100 * 48 + 50 * 38 + 50 * 40);   // lott 2 deles i to
  assert.equal(kb.mottattKapital, 300);
  assert.equal(kb.skjermingsgrunnlag, kb.totalKost);
});

// Overskytende tilbakebetaling er ikke utbytte (sktl. § 10-35, Skatte-ABC
// A-6-7.1): inngangsverdien blir negativ, og alt kommer med i gevinsten.
// Til 2026-10-10 skattla appen de 20 kronene under som utbytte.
test('beregnKostbasis: kapital over inngangsverdien gir negativ inngangsverdi, ikke utbytte', () => {
  const tx = { X: [
    { type: 'kjøp',    dato: '2024-01-10', antall: 10, kurs: 3 },
    { type: 'kapital', dato: '2025-03-01', antall: 10, kurs: 5 },
    { type: 'salg',    dato: '2025-09-01', antall: 10, kurs: 4 },
  ] };
  const før = beregnKostbasis('X', tx, '2025-06-30');
  assert.equal(før.totalKost, -20);
  assert.equal(før.skjermingsgrunnlag, 0);    // negativ inngangsverdi gir ingen skjerming
  assert.equal(før.kapitalOverskudd, undefined);
  const etter = beregnKostbasis('X', tx);
  assert.deepEqual(etter.realisert, [{ dato: '2025-09-01', antall: 10, salgssum: 40, kostpris: -20, gevinst: 60 }]);
  const s = beregnSkatteaar(tx, 2025, 0.036, 0.3784);
  assert.equal(s.skattbartUtbytte, 0);
  assert.equal(s.gevinst, 60);
});

test('beregnKostbasis: kapital uten registrert kjøp gir ingen skatt nå', () => {
  const tx = { X: [{ type: 'kapital', dato: '2025-03-01', antall: 10, kurs: 5 }] };
  const s = beregnSkatteaar(tx, 2025, 0.036, 0.3784);
  assert.equal(s.skattbartUtbytte, 0);
  assert.equal(s.skatt, 0);
});

test('beregnKostbasis: salg etter tilbakebetaling gir høyere gevinst, FIFO', () => {
  const tx = { X: [
    { type: 'kjøp',    dato: '2024-01-10', antall: 100, kurs: 50 },
    { type: 'kapital', dato: '2025-03-01', antall: 100, kurs: 5 },
    { type: 'salg',    dato: '2025-09-01', antall: 40,  kurs: 60 },
  ] };
  const kb = beregnKostbasis('X', tx);
  assert.deepEqual(kb.realisert, [{ dato: '2025-09-01', antall: 40, salgssum: 2400, kostpris: 1800, gevinst: 600 }]);
  // tilDato: før salget
  assert.equal(beregnKostbasis('X', tx, '2025-06-30').antall, 100);
});

test('beregnSkatteaar: skjerming per aksje og bare for aksjer eid 31.12', () => {
  const tx = {
    A: [ { type: 'kjøp', dato: '2024-01-10', antall: 100, kurs: 100 },     // kost 10 000
         { type: 'utbytte', dato: '2025-05-01', antall: 100, kurs: 2 } ],  // 200 kr
    B: [ { type: 'kjøp', dato: '2024-01-10', antall: 10, kurs: 100 },      // kost 1 000
         { type: 'utbytte', dato: '2025-05-01', antall: 10, kurs: 10 } ],  // 100 kr
    C: [ { type: 'kjøp', dato: '2024-01-10', antall: 10, kurs: 100 },
         { type: 'utbytte', dato: '2025-04-01', antall: 10, kurs: 5 },     // 50 kr
         { type: 'salg', dato: '2025-06-01', antall: 10, kurs: 90 } ],     // tap 100, ingen skjerming
  };
  const r = beregnSkatteaar(tx, 2025, 0.036, 0.3784);
  const rad = t => r.rader.find(x => x.ticker === t);
  assert.equal(rad('A').bruktSkjerming, 200);          // 360 skjerming, bare 200 utbytte
  assert.ok(Math.abs(rad('A').ubruktSkjerming - 160) < 1e-9);
  assert.equal(rad('B').bruktSkjerming, 36);
  assert.equal(rad('C').skjerming, 0);
  assert.equal(rad('C').gevinst, -100);
  assert.ok(Math.abs(r.skattbartUtbytte - (0 + 64 + 50)) < 1e-9);
  assert.ok(Math.abs(r.grunnlag - (114 - 100)) < 1e-9);
  assert.ok(Math.abs(r.skatt - 14 * 0.3784) < 1e-9);
});

test('beregnSkatteaar: tilbakebetalt kapital er ikke skattepliktig, tap gir fradrag', () => {
  const tx = { X: [
    { type: 'kjøp',    dato: '2024-01-10', antall: 100, kurs: 50 },
    { type: 'kapital', dato: '2025-03-01', antall: 100, kurs: 5 },
    { type: 'salg',    dato: '2025-09-01', antall: 100, kurs: 30 },
  ] };
  const r = beregnSkatteaar(tx, 2025, 0.036, 0.3784);
  assert.equal(r.kapital, 500);
  assert.equal(r.skattbartUtbytte, 0);
  assert.equal(r.gevinst, 3000 - 4500);
  assert.ok(r.skatt < 0);
});


// ── Neste utbetaling: annonsert beløp, ikke forrige utbetaling (2026-10-06) ──
const TEL_OKT = {
  ticker: 'TEL', navn: 'Telenor', frekvens: 'Halvårlig', utbytte_per_aksje: 9.6, siste_utbytte: 5.0,
  ex_dato: '2026-10-15', betaling_dato: '2026-10-27', annonsert_utbytte: 4.7, annonsert_ex: '2026-10-15',
  utbetalingsmaaneder: [5, 10],
};

test('nesteUtbyttePerAksje: annonsert beløp for nettopp denne ex-datoen', () => {
  assert.deepEqual(nesteUtbyttePerAksje(TEL_OKT), { belop: 4.7, annonsert: true });
});

test('nesteUtbyttePerAksje: annonsert for en annen ex-dato brukes ikke', () => {
  const r = nesteUtbyttePerAksje({ ...TEL_OKT, annonsert_ex: '2026-05-20' });
  assert.equal(r.annonsert, false);
  assert.ok(Math.abs(r.belop - 4.8) < 1e-9);   // årsraten / 2, ikke siste_utbytte 5,00
});

test('nesteUtbyttePerAksje: uten årsrate og uten annonsering gir null', () => {
  assert.equal(nesteUtbyttePerAksje({ frekvens: 'Årlig', siste_utbytte: 21 }), null);
});

test('prognose: annonsert utbetaling bruker det annonserte beløpet', () => {
  const p = beregnUtbyttePrognose([{ ...TEL_OKT, antall: 200, forv_ar: 1920 }], '2026-10-06');
  const okt = p.utbetalinger.find(u => u.dato === '2026-10-27');
  assert.ok(okt && okt.annonsert);
  assert.ok(Math.abs(okt.belop - 940) < 0.01);   // 200 × 4,70, ikke 960 eller 1 000
});

test('_kvartalSummer: samme kvartal som månedsgrafen (DNB med ex i april havnet i K1)', () => {
  const beholdning = [
    // Årlig, ex i april, ingen kjent dato nå i oktober — som DNB
    { ticker: 'AAA', frekvens: 'Årlig', utbetalingsmaaneder: [4], ex_dato: null, forv_ar: 3600 },
    // Kvartalsvis med kjente måneder
    { ticker: 'BBB', frekvens: 'Kvartalsvis', utbetalingsmaaneder: [2, 5, 8, 11], forv_ar: 400 },
  ];
  const k = _kvartalSummer(beholdning);
  assert.deepEqual(k.map(v => Math.round(v)), [100, 3700, 100, 100]);
  // Summen av kvartalene er hele årsbeløpet
  assert.equal(Math.round(k.reduce((s, v) => s + v, 0)), 4000);
});

// ── Mottatt utbytte regnet ut av appen (2026-11-10) ─────────────────────────
// Solstad Offshore slik raden sto 09.11.2026, med utbetalingene seks år tilbake.
const SOFF_RAD = {
  ticker: 'SOFF', navn: 'Solstad Offshore ASA',
  utbetalinger: [['2025-11-25', 0.5119], ['2026-03-10', 0.4832], ['2026-05-20', 0.9169],
    ['2026-07-17', 1.4592], ['2026-11-06', 2.7683]],
};
const kjop = (dato, antall, kurs = 40) => ({ id: 'k' + dato, type: 'kjøp', dato, antall, kurs });
const datoer = l => l.map(x => [x.dato, x.antall, x.kurs, x.type]);

test('beregnedeUtbytter: antallet er beholdningen dagen før ex-datoen', () => {
  const tx = [kjop('2026-01-15', 200), kjop('2026-06-02', 100)];
  assert.deepEqual(datoer(beregnedeUtbytter(SOFF_RAD, tx, '2026-11-10')), [
    ['2026-03-10', 200, 0.4832, 'utbytte'], ['2026-05-20', 200, 0.9169, 'utbytte'],
    ['2026-07-17', 300, 1.4592, 'utbytte'], ['2026-11-06', 300, 2.7683, 'utbytte'],
  ]);
  assert.ok(beregnedeUtbytter(SOFF_RAD, tx, '2026-11-10').every(x => x.beregnet && x.id.startsWith('beregnet-SOFF-')));
});

test('beregnedeUtbytter: kjøp på ex-datoen og salg før gir ikke utbytte', () => {
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, [kjop('2026-11-06', 100)], '2026-11-10'), []);
  const solgt = [kjop('2026-01-15', 200), { id: 's', type: 'salg', dato: '2026-07-01', antall: 200, kurs: 60 }];
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, solgt, '2026-11-10').map(x => x.dato), ['2026-03-10', '2026-05-20']);
});

test('beregnedeUtbytter: uten kjøp regnes ingenting, og framtidige utbetalinger telles ikke', () => {
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, [], '2026-11-10'), []);
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, undefined, '2026-11-10'), []);
  assert.deepEqual(beregnedeUtbytter(null, [kjop('2026-01-01', 1)], '2026-11-10'), []);
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, [kjop('2026-01-15', 100)], '2026-11-05').map(x => x.dato),
    ['2026-03-10', '2026-05-20', '2026-07-17']);
});

test('beregnedeUtbytter: egen registrering går foran, også datert betalingsdagen', () => {
  const tx = [kjop('2026-01-15', 200),
    { id: 'u1', type: 'utbytte', dato: '2026-03-24', antall: 200, kurs: 0.40 },   // etter kildeskatt
    { id: 'u2', type: 'kapital', dato: '2026-11-06', antall: 200, kurs: 2.7683 }];
  assert.deepEqual(beregnedeUtbytter(SOFF_RAD, tx, '2026-11-10').map(x => x.dato), ['2026-05-20', '2026-07-17']);
});

test('beregnedeUtbytter: én registrering dekker én utbetaling hos en månedlig betaler', () => {
  const mnd = { ticker: 'HSHP', utbetalinger: [['2026-08-14', 2.1], ['2026-09-15', 2.3], ['2026-10-15', 2.6]] };
  const tx = [kjop('2026-01-15', 50), { id: 'u', type: 'utbytte', dato: '2026-08-28', antall: 50, kurs: 2.1 }];
  assert.deepEqual(beregnedeUtbytter(mnd, tx, '2026-11-10').map(x => x.dato), ['2026-09-15', '2026-10-15']);
});

test('beregnedeUtbytter: uten «utbetalinger» brukes de siste 12 månedene', () => {
  const gammel = { ticker: 'SOFF', utbytte_12m_liste: [{ ex_dato: '2026-07-17', belop: 1.4592 }, { ex_dato: '2026-11-06', belop: 2.7683 }] };
  assert.deepEqual(beregnedeUtbytter(gammel, [kjop('2026-01-15', 100)], '2026-11-10').map(x => x.dato),
    ['2026-07-17', '2026-11-06']);
});

test('beregnedeUtbytter: meldingen gjelder alle utbetalingene etter den, ikke bare den siste', () => {
  global.kapitalAndel = a => (a.kapital_tilbake ? a.kapital_tilbake.andel : 0);
  const typer = (a, idag) => beregnedeUtbytter(a, [kjop('2025-01-15', 100)], idag).map(x => [x.dato, x.type]);
  try {
    // Ateas melding 31. mars 2026 dekker både mai og november.
    const atea = { ticker: 'ATEA', kapital_tilbake: { andel: 1, melding_dato: '2026-03-31' },
      utbetalinger: [['2025-11-19', 3.5], ['2026-05-20', 3.75], ['2026-11-18', 3.75]] };
    assert.deepEqual(typer(atea, '2026-12-24'),
      [['2025-11-19', 'utbytte'], ['2026-05-20', 'kapital'], ['2026-11-18', 'kapital']]);
    // Pexip: 67 dager fra melding til ex-dato.
    const pexip = { ticker: 'PEXIP', kapital_tilbake: { andel: 1, melding_dato: '2026-02-12' }, utbetalinger: [['2026-04-20', 4]] };
    assert.deepEqual(typer(pexip, '2026-12-24'), [['2026-04-20', 'kapital']]);
    // Stainless Tankers fastsatte kronebeløpet en uke etter ex-datoen.
    const stst = { ticker: 'STST', kapital_tilbake: { andel: 1, melding_dato: '2026-11-23' },
      utbetalinger: [['2026-08-07', 1.3], ['2026-11-16', 1.3]] };
    assert.deepEqual(typer(stst, '2026-12-24'), [['2026-08-07', 'utbytte'], ['2026-11-16', 'kapital']]);
    const bor = { ticker: 'BOR', kapital_tilbake: { andel: 1, melding_dato: '2026-10-30' },
      utbetalinger: [['2026-03-02', 0.5], ['2026-11-03', 1.5]] };
    assert.deepEqual(typer(bor, '2026-11-10'), [['2026-03-02', 'utbytte'], ['2026-11-03', 'kapital']]);
    // Uten dato på meldingen vet vi ikke hvilke den gjelder.
    assert.equal(typer({ ...bor, kapital_tilbake: { andel: 1 } }, '2026-11-10')[1][1], 'utbytte');
  } finally { delete global.kapitalAndel; }
});

test('regelen for tilbakebetalt kapital er den samme som i fetch_stocks.py', () => {
  const les = f => require('node:fs').readFileSync(require('node:path').join(__dirname, '..', f), 'utf8');
  const dager = f => les(f).match(/KAPITAL_ETTER_EX_DAGER = (\d+)/)[1];
  assert.equal(dager('assets/portefolje.js'), dager('scripts/fetch_stocks.py'));
});

test('beregnedeUtbytter: en delvis tilbakebetaling deles i utbytte og kapital', () => {
  global.kapitalAndel = a => (a.kapital_tilbake ? a.kapital_tilbake.andel : 0);
  try {
    const cmbto = { ticker: 'CMBTO', kapital_tilbake: { andel: 0.75, melding_dato: '2026-12-08' },
      utbetalinger: [['2026-10-15', 6], ['2026-12-08', 8]] };
    const r = beregnedeUtbytter(cmbto, [kjop('2026-01-15', 100)], '2026-12-24');
    assert.deepEqual(r.map(x => [x.dato, x.type, x.kurs]),
      [['2026-10-15', 'utbytte', 6], ['2026-12-08', 'utbytte', 2], ['2026-12-08', 'kapital', 6]]);
    assert.equal(new Set(r.map(x => x.id)).size, 3);
    // Én egen registrering dekker hele utbetalingen.
    const egen = [kjop('2026-01-15', 100), { id: 'e', type: 'utbytte', dato: '2026-12-08', antall: 100, kurs: 7 }];
    assert.deepEqual(beregnedeUtbytter(cmbto, egen, '2026-12-24').map(x => x.dato), ['2026-10-15']);
  } finally { delete global.kapitalAndel; }
});

// ── Hvilket skatteår et utbytte hører til ───────────────────────────────────

test('skatteaarFor: Equinor i februar og de første dagene i januar hører til året før', () => {
  assert.equal(skatteaarFor, require('../assets/utbytteskatt.js').usSkatteaar);   // én regel, ikke to
  assert.equal(skatteaarFor('EQNR', '2026-02-16'), 2025);   // vedtatt i oktober 2025
  assert.equal(skatteaarFor('PUBLI', '2026-01-02'), 2025);
  assert.equal(skatteaarFor('AKRBP', '2026-02-16'), 2026);
  assert.equal(skatteaarFor('EQNR', '2026-05-18'), 2026);
});

test('kjopTilSkatt: det som er igjen av hvert kjøp, uten trekk for kapital', () => {
  const tx = {
    EQNR: [kjop('2024-06-03', 100, 300), kjop('2025-03-03', 50, 280),
      { type: 'salg', dato: '2025-06-02', antall: 40, kurs: 320 }],
    ATEA: [kjop('2025-01-15', 100, 140), { type: 'kapital', dato: '2026-05-20', antall: 100, kurs: 3.75 }],
    SOLGT: [kjop('2025-01-15', 10), { type: 'salg', dato: '2025-06-02', antall: 10, kurs: 50 }],
    BARE_UTBYTTE: [{ type: 'utbytte', dato: '2026-05-20', antall: 5, kurs: 1 }],
  };
  assert.deepEqual(kjopTilSkatt(tx, { EQNR: 110, DNB: 25, TEL: 0 }), {
    EQNR: [{ antall: 60, kurs: 300, dato: '2024-06-03' }, { antall: 50, kurs: 280, dato: '2025-03-03' }],
    // Kalkulatoren trekker kapitalen selv; trukket her også ville den telt to ganger.
    ATEA: [{ antall: 100, kurs: 140, dato: '2025-01-15' }],
    DNB: [{ antall: 25 }],
  });
});

test('aksjerTilUtbytteaaret: porteføljen, ellers favorittene, og de som ikke er i dataene', () => {
  const rader = [['EQNR'], ['DNB'], ['TEL']];
  assert.deepEqual(aksjerTilUtbytteaaret({ EQNR: 10, DNB: 5, STST: 3, TEL: 0 }, new Set(['TEL']), rader),
    { mine: ['DNB', 'EQNR'], utenfor: ['STST'] });
  assert.deepEqual(aksjerTilUtbytteaaret({}, new Set(['TEL', 'STST']), rader), { mine: ['TEL'], utenfor: [] });
});

test('beregnSkatteaar: Equinors utbytte i februar hører til året før', () => {
  const tx = { EQNR: [kjop('2024-06-03', 100, 300),
    { type: 'utbytte', dato: '2025-02-14', antall: 100, kurs: 4 },
    { type: 'utbytte', dato: '2025-05-15', antall: 100, kurs: 3 },
    { type: 'utbytte', dato: '2026-02-16', antall: 100, kurs: 5 },
    { type: 'utbytte', dato: '2026-05-18', antall: 100, kurs: 6 }] };
  assert.equal(beregnSkatteaar(tx, 2024, 0.039, 0.3784).utbytte, 400);
  assert.equal(beregnSkatteaar(tx, 2025, 0.036, 0.3784).utbytte, 800);
  const i26 = beregnSkatteaar(tx, 2026, 0.036, 0.3784);
  assert.equal(i26.utbytte, 600);
  assert.deepEqual(i26.flyttet, [{ ticker: 'EQNR', dato: '2026-02-16', aar: 2025, delt: false }]);
  assert.deepEqual(skatteaarListe(tx), [2024, 2025, 2026]);
});

test('beregnSkatteaar: aksjer kjøpt etter vedtaket skattlegges i ex-året', () => {
  // 100 eid ved nyttår og 50 kjøpt i januar: bare de første hører til 2025.
  const feb = { type: 'utbytte', dato: '2026-02-16', antall: 150, kurs: 5 };
  const tx = { EQNR: [kjop('2025-06-02', 100, 300), kjop('2026-01-12', 50, 300), feb] };
  assert.equal(beregnSkatteaar(tx, 2025, 0.036, 0.3784).utbytte, 500);
  assert.equal(beregnSkatteaar(tx, 2025, 0.036, 0.3784).flyttet[0].delt, true);
  assert.equal(beregnSkatteaar(tx, 2026, 0.036, 0.3784).utbytte, 250);
  const nytt = { EQNR: [kjop('2026-01-12', 50, 300), { ...feb, antall: 50 }] };
  assert.equal(beregnSkatteaar(nytt, 2025, 0.036, 0.3784).utbytte, 0);
  assert.equal(beregnSkatteaar(nytt, 2026, 0.036, 0.3784).utbytte, 250);
  assert.deepEqual(skatteaarListe(nytt), [2026]);
  // Et registrert utbytte uten kjøp forsvinner ikke mellom to år.
  const uten = { EQNR: [{ ...feb, antall: 50 }] };
  assert.equal(beregnSkatteaar(uten, 2025, 0.036, 0.3784).utbytte, 250);
  assert.equal(beregnSkatteaar(uten, 2026, 0.036, 0.3784).utbytte, 0);
  assert.deepEqual(skatteaarListe(uten), [2025, 2026]);
});

test('kommendeUtbytteIAaret: et kunngjort utbytte som hører til året, men ikke er med', () => {
  const eqnr = { ticker: 'EQNR', ex_dato: '2027-02-15' }, dnb = { ticker: 'DNB', ex_dato: '2027-04-28' };
  const tx = { EQNR: [kjop('2026-06-01', 10)], DNB: [kjop('2026-06-01', 10)] };
  assert.deepEqual(kommendeUtbytteIAaret(tx, [eqnr, dnb], 2026, '2026-12-24'), [{ ticker: 'EQNR', dato: '2027-02-15' }]);
  assert.deepEqual(kommendeUtbytteIAaret(tx, [eqnr, dnb], 2027, '2026-12-24'), []);
  assert.deepEqual(kommendeUtbytteIAaret(tx, [eqnr, dnb], 2026, '2027-02-15'), []);   // er med fra ex-datoen
  const solgt = { EQNR: [kjop('2026-06-01', 10), { type: 'salg', dato: '2026-11-02', antall: 10, kurs: 300 }] };
  assert.deepEqual(kommendeUtbytteIAaret(solgt, [eqnr], 2026, '2026-12-24'), []);
});

test('medBeregnetUtbytte: inn i kostbasis og skatteår, uten å røre de lagrede transaksjonene', () => {
  const lagret = { SOFF: [kjop('2026-01-15', 200, 38)] };
  const kopi = JSON.parse(JSON.stringify(lagret));
  const m = medBeregnetUtbytte(lagret, [SOFF_RAD], '2026-11-10');
  assert.deepEqual(lagret, kopi);
  assert.equal(m.SOFF.length, 5);
  const kb = beregnKostbasis('SOFF', m);
  assert.equal(Math.round(kb.mottattUtbytte * 100) / 100, Math.round(200 * (0.4832 + 0.9169 + 1.4592 + 2.7683) * 100) / 100);
  assert.equal(kb.antall, 200);
  const r = _skatteaar(m, 2026, 0.036, 0.3784);
  assert.ok(r.utbytte > 1100 && r.utbytte < 1130, r.utbytte);
  // En beregnet rad i inndata blir ikke regnet to ganger.
  assert.equal(medBeregnetUtbytte(m, [SOFF_RAD], '2026-11-10').SOFF.length, 5);
});

// ── OSEBX for de samme kjøpene ──────────────────────────────────────────────

const OSEBX_SERIE = { '2023-01-02': 100, '2025-01-02': 180, '2026-01-02': 200 };
const naer = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} ≠ ${b}`);

test('osebxForSammeKjop: hvert kjøp måles fra sin egen dato', () => {
  const { lotter } = beregnKostbasis('EQNR', { EQNR: [
    { dato: '2023-01-02', type: 'kjøp', antall: 10, kurs: 100 },
    { dato: '2025-01-02', type: 'kjøp', antall: 30, kurs: 100 },
  ] });
  const r = osebxForSammeKjop(lotter, OSEBX_SERIE);
  // 1 000 kr doblet, 3 000 kr opp en niendedel. Fra første kjøp ville alt gitt +100 %.
  naer(r.pct, ((2000 + 3000 * 200 / 180) / 4000 - 1) * 100);
  assert.equal(r.startDato, '2023-01-02');
  assert.equal(r.sluttDato, '2026-01-02');
});

test('osebxForSammeKjop: solgte aksjer teller ikke med', () => {
  const { lotter } = beregnKostbasis('EQNR', { EQNR: [
    { dato: '2023-01-02', type: 'kjøp', antall: 10, kurs: 100 },
    { dato: '2025-01-02', type: 'kjøp', antall: 30, kurs: 100 },
    { dato: '2025-06-02', type: 'salg', antall: 10, kurs: 150 },
  ] });
  const r = osebxForSammeKjop(lotter, OSEBX_SERIE);
  naer(r.pct, (200 / 180 - 1) * 100);
  assert.equal(r.forsteKjop, '2025-01-02');
});

test('osebxForSammeKjop: delvis tilbakebetalt kapital beholder kjøpsdatoen', () => {
  const { lotter } = beregnKostbasis('STST', { STST: [
    { dato: '2025-01-02', type: 'kjøp', antall: 30, kurs: 100 },
    { dato: '2025-06-02', type: 'kapital', antall: 10, kurs: 5 },
  ] });
  assert.deepEqual(lotter.map(l => [l.antall, l.kurs, l.dato]),
    [[10, 95, '2025-01-02'], [20, 100, '2025-01-02']]);
  naer(osebxForSammeKjop(lotter, OSEBX_SERIE).pct, (200 / 180 - 1) * 100);
});

test('osebxForSammeKjop: før serien, etter serien og uten data', () => {
  const lott = dato => [{ antall: 1, kurs: 100, dato }];
  const for_ = osebxForSammeKjop(lott('2020-05-04'), OSEBX_SERIE);
  assert.equal(for_.startDato, '2023-01-02');
  assert.equal(for_.forsteKjop, '2020-05-04');
  naer(osebxForSammeKjop(lott('2026-02-02'), OSEBX_SERIE).pct, 0);
  const uke = { '2023-05-05': 100, '2023-05-12': 110, '2023-05-19': 120 };
  assert.equal(osebxForSammeKjop(lott('2023-05-08'), uke).startDato, '2023-05-05');
  assert.equal(osebxForSammeKjop(lott('2023-05-10'), uke).startDato, '2023-05-12');
  assert.equal(osebxForSammeKjop(lott('2025-01-02'), {}), null);
  assert.equal(osebxForSammeKjop([], OSEBX_SERIE), null);
});

// ── Utbytte på aksjene som fortsatt eies ────────────────────────────────────

test('beregnKostbasis: utbytte på solgte aksjer er ikke med i utbytteEide', () => {
  const kjop  = { dato: '2024-01-02', type: 'kjøp', antall: 100, kurs: 50 };
  const utb   = { dato: '2024-05-02', type: 'utbytte', antall: 100, kurs: 4 };
  const salg  = { dato: '2024-06-03', type: 'salg', antall: 75, kurs: 60 };
  const etter = { dato: '2025-05-02', type: 'utbytte', antall: 25, kurs: 5 };
  const kb = beregnKostbasis('EQNR', { EQNR: [kjop, utb, salg, etter] });
  assert.equal(kb.mottattUtbytte, 525);
  assert.equal(kb.utbytteEide, 25 * 4 + 25 * 5);
  // Uten salg er de to like.
  assert.equal(beregnKostbasis('EQNR', { EQNR: [kjop, utb] }).utbytteEide, 400);
  // Alt solgt, eller utbytte uten registrert kjøp: ingenting eies.
  assert.equal(beregnKostbasis('EQNR', { EQNR: [kjop, utb, { ...salg, antall: 100 }] }).utbytteEide, 0);
  assert.equal(beregnKostbasis('EQNR', { EQNR: [utb] }).utbytteEide, 0);
});

test('beregnKostbasis: et senere kjøp får ikke del i et tidligere utbytte', () => {
  const kb = beregnKostbasis('EQNR', { EQNR: [
    { dato: '2024-01-02', type: 'kjøp', antall: 100, kurs: 50 },
    { dato: '2024-05-02', type: 'utbytte', antall: 100, kurs: 4 },
    { dato: '2024-06-03', type: 'kjøp', antall: 100, kurs: 50 },
    { dato: '2024-07-03', type: 'kapital', antall: 40, kurs: 5 },
    { dato: '2024-08-03', type: 'salg', antall: 100, kurs: 60 },
  ] });
  // FIFO: de solgte er dem som fikk utbyttet.
  assert.equal(kb.utbytteEide, 0);
  assert.equal(kb.antall, 100);
});
