// Tests for UI helper functions
const { test } = require('node:test');
const assert = require('node:assert/strict');

// Mock DOM / browser globals needed by ui.js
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
  addEventListener: () => {},
  documentElement: { classList: { toggle: () => {}, contains: () => false } }
};

// ui.js uses alleAksjer global — stub it
global.alleAksjer = [];

const { oppdaterModalEndring, gruppeTelling, visVarsel, nesteFokus, initVarsler, sisteUtbytteKort, annonsertTopp, utdelingerPaaPause, vekst5arVist, vekstTekst, aaretsArsutbytte, aaretsNedgang, ordinaerPerAr, ordinaerHistorikk, saerutbytteFotnote, markedsplassTekst, hendelseMerke, nyMilepel, delLenkeData, pentAkse, datoKort, aksjerTekst, fmtPst, fmtTall, dagerTil, dagerTilTekst, snittNavn, forklarRisiko, vekstFraTopp, beregnMal, forklarMal, utbytteKutt, beregnRisiko, modalHendelse,
  fmt,
  formaterDato,
  yieldKlasse,
  payoutKlasse,
  vekstKlasse,
  beregnScore,
  beregnYtdInntekt
, yieldErDelaar, utbetaltHittil, utbyttesplittStemmer, delaarMotbevist, maanederTekst, modalEkstraordinaerNote, csvFelt, delCSVLinje, parseCSV, lokalIsoDato, utbyttePerioder, vistOverBetalt, arsrateMerke, oyeblikksbilde, forsteBilde, finnEndringer, nyttSidenSistHtml, modalBetaltBoks, supplertFotnote, utbytteRekke, stabileAr, exForbeholdGjelder, kapitalAndel, modalKapitalNote, kapitalSkattTekst, aksjerMedExIMaaned, beregnHvisKjopt, hvisStartAar, beregnAskMotVanlig, fmtUtbytte, sisteUtbytteTekst, modalOmSelskapet, vekslOmSelskapet, dripGevinst, _simulerKalkulator, askStatus, askTekst, modalKontoer , bevegelserOverskrift } = require('../assets/ui.js');

// ── fmt ────────────────────────────────────────────────────────────────────
test('fmt returnerer — for null', () => {
  assert.equal(fmt(null), '—');
});

test('fmt returnerer — for 0', () => {
  assert.equal(fmt(0), '—');
});

test('fmt formaterer positivt tall med to desimaler', () => {
  const resultat = fmt(12.5);
  assert.ok(resultat.includes('12'), `forventet "12" i "${resultat}"`);
});

// ── formaterDato ────────────────────────────────────────────────────────────
test('formaterDato returnerer — for tom streng', () => {
  assert.equal(formaterDato(''), '—');
});

test('formaterDato returnerer — for null', () => {
  assert.equal(formaterDato(null), '—');
});

test('formaterDato formaterer ISO dato', () => {
  const resultat = formaterDato('2025-01-15');
  assert.ok(typeof resultat === 'string' && resultat.length > 0);
  assert.ok(resultat.includes('2025') || resultat.includes('jan'));
});

// ── yieldKlasse ─────────────────────────────────────────────────────────────
test('yieldKlasse: yield >= 10 er hoy', () => {
  assert.equal(yieldKlasse(10), 'yield-hoy');
  assert.equal(yieldKlasse(15), 'yield-hoy');
});

test('yieldKlasse: yield >= 6 er god', () => {
  assert.equal(yieldKlasse(6), 'yield-god');
  assert.equal(yieldKlasse(8), 'yield-god');
});

test('yieldKlasse: yield >= 3 er middels', () => {
  assert.equal(yieldKlasse(3), 'yield-middels');
  assert.equal(yieldKlasse(5), 'yield-middels');
});

test('yieldKlasse: yield < 3 er lav', () => {
  assert.equal(yieldKlasse(2), 'yield-lav');
  assert.equal(yieldKlasse(0), 'yield-lav');
});

// ── payoutKlasse ────────────────────────────────────────────────────────────
test('payoutKlasse: payout <= 0 er grå', () => {
  assert.ok(payoutKlasse(0).includes('gray'));
});

test('payoutKlasse: opp til 80 % er nøytralt', () => {
  for (const p of [30, 50, 75, 80]) {
    const k = payoutKlasse(p);
    assert.ok(k.includes('gray-900') && !k.includes('amber') && !k.includes('red'), `${p}: ${k}`);
  }
});

test('payoutKlasse: over 80 % advarer med amber, aldri rødt', () => {
  assert.ok(payoutKlasse(85).includes('amber'));
  assert.ok(payoutKlasse(130).includes('amber') && payoutKlasse(130).includes('font-semibold'));
  assert.ok(!payoutKlasse(130).includes('red'));
});

// ── vekstKlasse ─────────────────────────────────────────────────────────────
test('vekstKlasse: vekst er retning, grønn opp', () => {
  assert.ok(vekstKlasse(11).includes('green'));
  assert.ok(vekstKlasse(5).includes('green'));
});

test('vekstKlasse: vekst < 0 er rød', () => {
  assert.ok(vekstKlasse(-1).includes('red'));
});

test('vekstKlasse: vekst === 0 er grå', () => {
  assert.ok(vekstKlasse(0).includes('gray'));
});

// ── beregnScore ─────────────────────────────────────────────────────────────
test('beregnScore er mellom 1 og 10', () => {
  const a = { utbytte_yield: 5, payout_ratio: 40, utbytte_vekst_5ar: 3, ar_med_utbytte: 7, snitt_yield_5ar: 4.8 };
  const score = beregnScore(a);
  assert.ok(score >= 1 && score <= 10, `score ${score} er utenfor [1, 10]`);
});

test('beregnScore: perfekt aksje gir høy score', () => {
  const a = { utbytte_yield: 12, payout_ratio: 40, utbytte_vekst_5ar: 15, ar_med_utbytte: 15, snitt_yield_5ar: 11.5 };
  const score = beregnScore(a);
  assert.ok(score >= 8, `forventet score >= 8, fikk ${score}`);
});

test('beregnScore: dårlig aksje gir lav score', () => {
  const a = { utbytte_yield: 1, payout_ratio: 95, utbytte_vekst_5ar: -5, ar_med_utbytte: 1, snitt_yield_5ar: 0 };
  const score = beregnScore(a);
  assert.ok(score <= 3, `forventet score <= 3, fikk ${score}`);
});

// ── beregnYtdInntekt ────────────────────────────────────────────────────────
test('beregnYtdInntekt returnerer 0 for tom beholdning', () => {
  assert.equal(beregnYtdInntekt([]), 0);
});

test('beregnYtdInntekt inkluderer betaling som har passert i år', () => {
  // 1. januar i år. «For en måned siden» falt i fjor hver januar.
  const datoStr = `${new Date().getFullYear()}-01-01`;
  const beholdning = [{
    antall: 100,
    siste_utbytte: 5,
    betaling_dato: datoStr,
    frekvens: 'Årlig',
    utbytte_per_aksje: 5,
    historiske_utbytter: []
  }];
  const total = beregnYtdInntekt(beholdning);
  assert.equal(total, 500);
});

// ── yieldErDelaar: speiler yield_er_delaar() i scripts/fetch_stocks.py ─────
//
// Regelen finnes i to språk fordi appen og sidegeneratoren begge trenger den.
// Tilfellene her er de samme som TestYieldErDelaar dekker på Python-siden, så
// et avvik mellom implementasjonene gir rødt i minst én av dem.
test('yieldErDelaar flagger en årsrate som er mindre enn én utbetaling', () => {
  assert.equal(yieldErDelaar({ frekvens: 'Halvårlig', utbytte_per_aksje: 2.2, siste_utbytte: 5.7 }), true);
  assert.equal(yieldErDelaar({ frekvens: 'Kvartalsvis', utbytte_per_aksje: 0.46, siste_utbytte: 5.94 }), true);
  assert.equal(yieldErDelaar({ frekvens: 'Månedlig', utbytte_per_aksje: 0.47, siste_utbytte: 128.2 }), true);
});

test('yieldErDelaar lar en normal betaler i fred', () => {
  assert.equal(yieldErDelaar({ frekvens: 'Kvartalsvis', utbytte_per_aksje: 12, siste_utbytte: 3 }), false);
  assert.equal(yieldErDelaar({ frekvens: 'Halvårlig', utbytte_per_aksje: 10, siste_utbytte: 5 }), false);
});

test('yieldErDelaar sier ingenting om årlige betalere', () => {
  // For en årlig betaler ER én utbetaling hele året, så regelen har ikke
  // grunnlag — den må ikke flagge dem.
  assert.equal(yieldErDelaar({ frekvens: 'Årlig', utbytte_per_aksje: 5, siste_utbytte: 5 }), false);
  assert.equal(yieldErDelaar({ frekvens: 'Uregelmessig', utbytte_per_aksje: 1, siste_utbytte: 9 }), false);
});

test('yieldErDelaar takler manglende og ugyldige verdier', () => {
  for (const a of [null, undefined, {}, { frekvens: 'Kvartalsvis' },
                   { frekvens: 'Kvartalsvis', utbytte_per_aksje: 0, siste_utbytte: 5 },
                   { frekvens: 'Kvartalsvis', utbytte_per_aksje: null, siste_utbytte: 'x' }]) {
    assert.equal(yieldErDelaar(a), false, JSON.stringify(a));
  }
});

// ── utbetaltHittil: speiler utbetalt_hittil() i scripts/fetch_stocks.py ────
//
// Det eneste tallet vi faktisk vet når årsraten er et delår. De to vaktene
// er hele poenget, og begge har et konkret motstykke i datasettet.
const I_AAR = new Date().getFullYear();

function hafni(endring = {}) {
  const rad = Object.assign(
    { ar: I_AAR, utbytte: 8.96, yield: 10.1, maaneder: [3, 6, 9] }, endring);
  return { pris: 88.65, historiske_utbytter: [rad] };
}

test('utbetaltHittil henter årets rad med beløp, antall og yield', () => {
  const f = utbetaltHittil(hafni());
  assert.equal(f.belop, 8.96);
  assert.equal(f.antall, 3);
  assert.equal(f.yield, 10.1);
  assert.equal(f.ar, I_AAR);
});

test('utbetaltHittil gir null uten rad for i år', () => {
  // Januar-tilfellet: fjorårets total må ikke merkes «hittil i år».
  assert.equal(utbetaltHittil(hafni({ ar: I_AAR - 1 })), null);
  assert.equal(utbetaltHittil({ pris: 100, historiske_utbytter: [] }), null);
});

test('utbetaltHittil forkaster et beløp over det dobbelte av kursen', () => {
  // 2020 Bulkers etter kapitalutdelingen: 132,66 på en 4,06-kroners aksje.
  assert.equal(utbetaltHittil({
    pris: 4.06,
    historiske_utbytter: [{ ar: I_AAR, utbytte: 132.66, yield: null, maaneder: [1, 2, 3, 4] }],
  }), null);
});

test('utbetaltHittil krever både yield og kurs', () => {
  assert.equal(utbetaltHittil(hafni({ yield: null })), null);
  assert.equal(utbetaltHittil(hafni({ utbytte: 0 })), null);
  const uten = hafni();
  uten.pris = 0;
  assert.equal(utbetaltHittil(uten), null);
});

test('utbetaltHittil takler søppel', () => {
  for (const a of [null, undefined, {}, { pris: 'x' },
                   { pris: 10, historiske_utbytter: null },
                   { pris: 10, historiske_utbytter: [null] }]) {
    assert.equal(utbetaltHittil(a), null, JSON.stringify(a));
  }
});

test('utbetaltHittil gir antall 0 når maaneder mangler', () => {
  // `maaneder` kommer bare fra en full henting. Beløpet skal vises likevel.
  const rad = hafni();
  delete rad.historiske_utbytter[0].maaneder;
  assert.equal(utbetaltHittil(rad).antall, 0);
});

// ── utbyttesplittStemmer: speiler utbyttesplitt_stemmer() i fetch_stocks.py ──
//
// Sumvakten er hele poenget. En børsmelding vi har lagret er ikke nødvendigvis
// den som hører til siste_utbytte — HUNT annonserte 1,50 med ex-dato fram i tid
// mens siste_utbytte fortsatt var 1,25.
function medSplitt(endring = {}) {
  return Object.assign({
    siste_utbytte: 5.70, valuta: 'NOK',
    utbyttesplitt: { ordinaert: 2.20, ekstraordinaert: 3.50, valuta: 'NOK' },
  }, endring);
}

test('utbyttesplittStemmer godtar når summen stemmer', () => {
  const r = utbyttesplittStemmer(medSplitt());
  assert.equal(r.ordinaert, 2.20);
  assert.equal(r.ekstraordinaert, 3.50);
  assert.equal(r.valuta, 'NOK');
});

test('utbyttesplittStemmer forkaster en melding om en annen utbetaling', () => {
  assert.equal(utbyttesplittStemmer(medSplitt({ siste_utbytte: 1.25 })), null);
});

test('utbyttesplittStemmer godtar hele utbetalingen som ekstraordinær', () => {
  const a = medSplitt({
    siste_utbytte: 1.25,
    utbyttesplitt: { ordinaert: 0, ekstraordinaert: 1.25, valuta: 'NOK' },
  });
  assert.equal(utbyttesplittStemmer(a).ekstraordinaert, 1.25);
});

test('utbyttesplittStemmer krever en ekstraordinær del', () => {
  const a = medSplitt({
    siste_utbytte: 2.20,
    utbyttesplitt: { ordinaert: 2.20, ekstraordinaert: 0, valuta: 'NOK' },
  });
  assert.equal(utbyttesplittStemmer(a), null);
});

test('utbyttesplittStemmer takler søppel', () => {
  for (const a of [null, undefined, {}, { utbyttesplitt: 'nei' },
                   { siste_utbytte: 0, utbyttesplitt: { ordinaert: 1, ekstraordinaert: 1 } },
                   { siste_utbytte: 5, utbyttesplitt: { ordinaert: 'x', ekstraordinaert: null } }]) {
    assert.equal(utbyttesplittStemmer(a), null, JSON.stringify(a));
  }
});

// ── delaarMotbevist: speiler delaar_motbevist() i fetch_stocks.py ───────────
//
// Var en del av utbetalingen ekstraordinær, faller slutningen «årsraten er
// mindre enn én utbetaling, altså et delår». En engangsutdeling kan godt
// overstige et helt års ordinære utbytte uten at årsraten er feil.
const KOG = {
  frekvens: 'Halvårlig', utbytte_per_aksje: 4.40, siste_utbytte: 5.70,
  utbytte_yield: 1.44, valuta: 'NOK',
  utbyttesplitt: { ordinaert: 2.20, ekstraordinaert: 3.50, valuta: 'NOK' },
};
const HUNT_A = {
  frekvens: 'Kvartalsvis', utbytte_per_aksje: 0.30, siste_utbytte: 1.25,
  utbytte_yield: 1.73, valuta: 'NOK',
  utbyttesplitt: { ordinaert: 0, ekstraordinaert: 1.25, valuta: 'NOK' },
};

test('delaarMotbevist: årsraten dekker den ordinære delen', () => {
  assert.equal(delaarMotbevist(KOG), true);
});

test('delaarMotbevist: hele utbetalingen ekstraordinær motbeviser alltid', () => {
  assert.equal(delaarMotbevist(HUNT_A), true);
});

test('delaarMotbevist: uten splitt motbevises ingenting', () => {
  const uten = Object.assign({}, KOG);
  delete uten.utbyttesplitt;
  assert.equal(delaarMotbevist(uten), false);
});

test('delaarMotbevist: årsrate under den ordinære delen står ved lag', () => {
  assert.equal(delaarMotbevist(Object.assign({}, KOG, { utbytte_per_aksje: 1.00 })), false);
});

test('delaarMotbevist: flagget og regelen er fortsatt uenige med vilje', () => {
  // yieldErDelaar skal fortsatt slå ut — den er delt med valider_data.py og
  // Sjekk 7 skal melde fra i loggen. Det er bare leseren som skjermes.
  assert.equal(yieldErDelaar(KOG), true);
  assert.equal(yieldErDelaar(KOG) && !delaarMotbevist(KOG), false);
});

// ── maanederTekst: erstatter «årlig / 12» i modalen ───────────────────────
//
// Et flatt månedssnitt antyder jevn inntekt. 47 % av norske utbetalinger ligger
// i mars–mai, så for de aller fleste er det usant.
test('maanederTekst skriver månedene som prosa', () => {
  assert.equal(maanederTekst({ utbetalingsmaaneder: [5, 11] }), 'mai og november');
  assert.equal(maanederTekst({ utbetalingsmaaneder: [4] }), 'april');
  assert.equal(maanederTekst({ utbetalingsmaaneder: [3, 5, 11] }), 'mars, mai og november');
});

test('maanederTekst sorterer og fjerner duplikater', () => {
  assert.equal(maanederTekst({ utbetalingsmaaneder: [11, 5, 5] }), 'mai og november');
});

test('maanederTekst kortes ned for hyppige betalere', () => {
  // Tolv månedsnavn på rad ville sprengt kortet i modalen.
  assert.equal(maanederTekst({ utbetalingsmaaneder: [1,2,3,4,5,6,7,8,9,10,11,12] }), '12 måneder i året');
});

test('maanederTekst gir tom streng uten mønster', () => {
  // Tom streng, ikke en halv setning — kalleren faller tilbake på snittet.
  for (const a of [null, undefined, {}, { utbetalingsmaaneder: [] },
                   { utbetalingsmaaneder: 'tull' }, { utbetalingsmaaneder: [0, 13] }]) {
    assert.equal(maanederTekst(a), '', JSON.stringify(a));
  }
});

// ── Ekstraordinær andel i annen valuta (WAWI) ─────────────────────────────
//
// WAWI erklærer USD 0,37 + 0,24 mens vi lagrer 5,75 NOK. Vi regner ikke om —
// forholdet mellom delene er valutauavhengig, og er det vi kan si.
function wawi(endring = {}) {
  return Object.assign({
    utbytte_yield: 13.46, siste_utbytte: 5.75, valuta: 'NOK',
    frekvens: 'Halvårlig', utbytte_per_aksje: 24.26,
    historiske_utbytter: [{ ar: 2026, maaneder: [3, 8] }],
    utbyttesplitt: { ordinaert: 0.37, ekstraordinaert: 0.24, valuta: 'USD', melding_dato: '2026-08-11' },
  }, endring);
}

test('annen valuta godtas som forholdstall', () => {
  const r = utbyttesplittStemmer(wawi());
  assert.equal(r.kunAndel, true);
  assert.equal(r.ekstraordinaert, 0.24);
});

test('melding fra feil måned avvises', () => {
  // Uten sumvakten er månedskoblingen alt som binder meldingen til utbetalingen.
  const a = wawi();
  a.utbyttesplitt = Object.assign({}, a.utbyttesplitt, { melding_dato: '2026-06-02' });
  assert.equal(utbyttesplittStemmer(a), null);
});

test('uten månedsdata avvises forholdstallet', () => {
  assert.equal(utbyttesplittStemmer(wawi({ historiske_utbytter: [] })), null);
});

test('et forholdstall kan ikke motbevise delår', () => {
  // delaarMotbevist trekker den ekstraordinære delen fra siste_utbytte, og
  // den subtraksjonen er meningsløs når valutaene spriker.
  assert.equal(delaarMotbevist(wawi()), false);
});

test('noten rendres for høy yield med verifisert splitt', () => {
  const h = modalEkstraordinaerNote(wawi());
  assert.match(h, /39\u00a0% av siste utbetaling/);
  assert.match(h, /13,46/);
});

test('ingen note når delårsvarselet alt gjelder', () => {
  // To bokser om samme utbetaling ville vært støy.
  assert.equal(modalEkstraordinaerNote(wawi({ utbytte_per_aksje: 1.0, siste_utbytte: 5.0 })), '');
});

test('eksakt sum bruker fortsatt beløp, ikke andel', () => {
  const kog = { siste_utbytte: 5.70, valuta: 'NOK',
                utbyttesplitt: { ordinaert: 2.20, ekstraordinaert: 3.50, valuta: 'NOK' } };
  assert.equal(utbyttesplittStemmer(kog).kunAndel, false);
});


// ── CSV ────────────────────────────────────────────────────────────────────
// Eksporten brukte komma som skilletegn og komma som desimaltegn. Kursen
// «406,20» ble to kolonner: headeren hadde 9, hver rad 13.
test('csvFelt siterer bare når det må', () => {
  assert.equal(csvFelt('406,20'), '406,20', 'desimalkomma skal ikke siteres med semikolon som skille');
  assert.equal(csvFelt('A;B'), '"A;B"');
  assert.equal(csvFelt('Si "hei"'), '"Si ""hei"""');
  assert.equal(csvFelt(null), '');
});

test('delCSVLinje respekterer anførselstegn', () => {
  assert.deepEqual(delCSVLinje('EQNR;Equinor ASA;100;406,20', ';'), ['EQNR', 'Equinor ASA', '100', '406,20']);
  assert.deepEqual(delCSVLinje('WWIB,"Wilh. Wilhelmsen Holding, B",25', ','), ['WWIB', 'Wilh. Wilhelmsen Holding, B', '25']);
  assert.deepEqual(delCSVLinje('"Si ""hei""";x', ';'), ['Si "hei"', 'x']);
});

test('parseCSV leser ny semikolonfil med URI-kodet profil', () => {
  global.alleAksjer = [{ ticker: 'EQNR' }, { ticker: 'DNB' }];
  const r = parseCSV('﻿#exday-profil;navn=Ola%20Nordmann%2C%20Bergen;sparemaal=1000000;mal_mnd=5000\n'
    + 'Ticker;Selskap;Antall;Kurs\nEQNR;Equinor ASA;100;406,20\nDNB;DNB Bank ASA;50;314,40\n');
  assert.deepEqual(r.gyldig, [{ ticker: 'EQNR', antall: 100 }, { ticker: 'DNB', antall: 50 }]);
  assert.equal(r.profil.navn, 'Ola Nordmann, Bergen', 'komma i navnet kuttet det tidligere');
});

test('parseCSV leser fortsatt gamle kommafiler, også med komma i et sitert navn', () => {
  global.alleAksjer = [{ ticker: 'EQNR' }, { ticker: 'WWIB' }];
  const r = parseCSV('#exday-profil,navn=Kari,sparemaal=500000,mal_mnd=2000\n'
    + 'Ticker,Selskap,Antall,Kurs\nEQNR,"Equinor ASA",100,406,20\nWWIB,"Wilh. Wilhelmsen Holding, B",25,300,00\n');
  assert.deepEqual(r.gyldig, [{ ticker: 'EQNR', antall: 100 }, { ticker: 'WWIB', antall: 25 }]);
  assert.equal(r.profil.navn, 'Kari');
});

test('parseCSV tåler en profilverdi med ugyldig %-koding', () => {
  global.alleAksjer = [];
  const r = parseCSV('#exday-profil,navn=100%,sparemaal=1\nTicker,Antall\n');
  assert.equal(r.profil.navn, '100%');
});

// ── Lokal dato ─────────────────────────────────────────────────────────────
// toISOString() etter setHours(0,0,0,0) ga gårsdagen i Norge, hele døgnet.
test('lokalIsoDato gir lokal dato også rett etter midnatt', () => {
  const d = new Date(2026, 8, 24, 0, 0, 0);   // lokal midnatt 24. sep
  assert.equal(lokalIsoDato(d), '2026-09-24');
  const sen = new Date(2026, 11, 31, 23, 59, 0);
  assert.equal(lokalIsoDato(sen), '2026-12-31');
});


// ── Faktisk betalt — samme tilfeller som test_fetch_stocks.py ─────────────
const KID_BETALT = { pris: 119.4, utbytte_yield: 8.38, utbytte_12m: 5.0, utbytte_12m_antall: 2,
  utbytte_per_ar: { 2021: 4.0, 2022: 6.5, 2023: 5.75, 2024: 6.5, 2025: 7.5 }, utbytte_forste_ar: 2010 };
const NY_BETALER = { pris: 50.0, utbytte_yield: 4.0, utbytte_12m: 2.0, utbytte_12m_antall: 2,
  utbytte_per_ar: { 2021: 0, 2022: 0, 2023: 0, 2024: 1.0, 2025: 2.0 }, utbytte_forste_ar: 2024 };

test('utbyttePerioder: KID, alle perioder', () => {
  const r = Object.fromEntries(utbyttePerioder(KID_BETALT).map(x => [x.periode, x]));
  assert.equal(r['12m'].belop, 5.0);
  assert.equal(r['12m'].yield, 4.19);
  assert.deepEqual([r['1'].belop, r['1'].fra, r['1'].til], [7.5, 2025, 2025]);
  assert.equal(r['3'].belop, 6.58);
  assert.deepEqual([r['5'].belop, r['5'].arBrukt], [6.05, 5]);   // 30,25 / 5
});

test('utbyttePerioder: år før første utbytte telles ikke som null', () => {
  const r = Object.fromEntries(utbyttePerioder(NY_BETALER).map(x => [x.periode, x]));
  assert.equal(r['5'].belop, 1.5);
  assert.deepEqual([r['5'].arBrukt, r['5'].arOnsket, r['5'].fra], [2, 5, 2024]);
});

test('utbyttePerioder: over 2× kursen gir ingen yield, manglende felt gir tom liste', () => {
  assert.equal(utbyttePerioder({ ...KID_BETALT, pris: 2 })[0].yield, null);
  assert.deepEqual(utbyttePerioder({ pris: 10 }), []);
});

test('vistOverBetalt: samme utfall som Python', () => {
  assert.deepEqual(vistOverBetalt(KID_BETALT), [8.38, 4.19]);
  assert.deepEqual(vistOverBetalt({ ...KID_BETALT, utbytte_12m: 0 }), [8.38, 0]);
  assert.equal(vistOverBetalt({ ...KID_BETALT, utbytte_yield: 2.0 }), null);
  assert.equal(vistOverBetalt({ ...KID_BETALT, utbytte_yield: 4.9 }), null);
  // STST: 38 % over det betalte, men 27,7 % av det viste (18.10.2026).
  const stst = { pris: 41.1, utbytte_yield: 17.4, utbytte_12m: 5.1705, utbytte_12m_antall: 4 };
  assert.deepEqual(vistOverBetalt(stst), [17.4, 12.58]);
  assert.equal(vistOverBetalt({ ...stst, utbytte_yield: 15.73 }), null);
});

test('modalBetaltBoks: forklaring bare når vist er over betalt', () => {
  assert.match(modalBetaltBoks(KID_BETALT), /tilsvarer 4,19/);
  assert.doesNotMatch(modalBetaltBoks({ ...KID_BETALT, utbytte_yield: 4.2 }), /Direkteavkastningen over/);
  assert.match(modalBetaltBoks({ ...KID_BETALT, utbytte_12m: 0 }), /ikke hatt noe utbytte/);
  assert.equal(modalBetaltBoks({ pris: 10 }), '');
});

test('supplertFotnote: sier hvilke utbetalinger som kom fra børsmeldingen', () => {
  assert.equal(supplertFotnote(KID_BETALT), '');
  const en = supplertFotnote({ utbytte_supplert: [{ ex_dato: '2026-03-10', belop: 0.4832 }] });
  assert.match(en, /^Utbetalingen med ex-dato 10\. mar/);
  const to = supplertFotnote({ utbytte_supplert: [
    { ex_dato: '2026-03-10', belop: 0.48 }, { ex_dato: '2025-11-12', belop: 8 }] });
  assert.match(to, /^Utbetalingene med ex-dato 12\. nov.* og 10\. mar/);
});

test('supplertFotnote: nevner kronebeløp hentet fra selskapets melding (EQNR 2023)', () => {
  const t = supplertFotnote({ utbytte_korrigert: [
    { ex_dato: '2023-05-11', yahoo: 8.42, belop: 9.58 }, { ex_dato: '2023-01-09', yahoo: 8.42, belop: 9.02 }] });
  assert.match(t, /^For utbetalingene med ex-dato 9\. jan.* og 11\. mai/);
  assert.match(t, /Yahoo har et annet beløp\.$/);
  assert.match(supplertFotnote({ utbytte_omregnet: 4 }), /Norges Banks kurs på ex-datoen\.$/);
  assert.doesNotMatch(t, /mangler i Yahoos/);
});

// Samme tilfeller som TestUtbetalingsrunde i scripts/test_fetch_stocks.py.
test('arsrateMerke: 12 mnd når runden er vinduet, ellers antall utbetalinger', () => {
  assert.equal(arsrateMerke({ arsrate_kilde: 'betalt_12m' }), 'siste 12 mnd');
  assert.equal(arsrateMerke({ arsrate_kilde: 'betalt_12m', arsrate_ekstra_trukket: 0.8 }),
    'siste 12 mnd, uten engangsutbytte');
  // SOFF 09.11.2026: fem utbetalinger i vinduet, fire i runden.
  assert.equal(arsrateMerke({ arsrate_kilde: 'siste_utbetalinger', arsrate_antall: 4 }),
    'siste fire utbetalinger');
  assert.equal(arsrateMerke({ arsrate_kilde: 'siste_utbetalinger', arsrate_antall: 12 }),
    'siste 12 utbetalinger');
  assert.equal(arsrateMerke({ arsrate_kilde: 'siste_utbetalinger', arsrate_antall: 1 }),
    'siste utbetaling');
  assert.equal(arsrateMerke({ arsrate_kilde: 'stoppet' }), '');
  assert.equal(arsrateMerke({}), '');
  assert.equal(arsrateMerke(null), '');
});

test('modalBetaltBoks: forklarer at raten er de siste utbetalingene', () => {
  // STST: raten er de fire siste, den eldste ligger like utenfor vinduet.
  const stst = { pris: 42.0, utbytte_yield: 12.31, utbytte_12m: 3.7847, utbytte_12m_antall: 3,
    arsrate_kilde: 'siste_utbetalinger', arsrate_antall: 4,
    utbytte_per_ar: { 2021: 0, 2022: 0, 2023: 0, 2024: 10.9835, 2025: 12.7382 }, utbytte_forste_ar: 2024 };
  assert.match(modalBetaltBoks(stst), /bygger på de fire siste utbetalingene/);
  assert.match(modalBetaltBoks(stst), /rett før tolvmånedersvinduet/);
  assert.doesNotMatch(modalBetaltBoks({ ...stst, arsrate_kilde: 'betalt_12m' }), /bygger på/);
});

test('modalBetaltBoks: fotnoten står bare der noe er lagt til', () => {
  global.escHtml = s => String(s);
  try {
    assert.doesNotMatch(modalBetaltBoks(KID_BETALT), /Yahoos utbytteserie/);
    const h = modalBetaltBoks({ ...KID_BETALT, utbytte_supplert: [{ ex_dato: '2026-03-10', belop: 0.48 }] });
    assert.match(h, /mangler i Yahoos utbytteserie og er hentet fra selskapets melding til Oslo Børs/);
  } finally {
    delete global.escHtml;
  }
});

test('modalBetaltBoks: null betalt vises som 0,00 kr, ikke som strek', () => {
  const h = modalBetaltBoks({ ...KID_BETALT, utbytte_12m: 0 });
  assert.match(h, /0,00 kr/);
  assert.doesNotMatch(h, /—\s*kr/);
});

// ── utbytteRekke — «år på rad» fra rekken, ikke antallet (2026-09-26) ────────
// Samme tilfeller som TestUtbytterekke i scripts/test_fetch_stocks.py.
const I_DAG = new Date(2026, 8, 26);
const DNB_AAR = [];
for (let y = 2003; y <= 2026; y++) if (y !== 2009 && y !== 2020) DNB_AAR.push(y);

test('utbytteRekke: DNB-rekken starter etter pandemien', () => {
  const r = utbytteRekke({ utbytteaar: DNB_AAR }, I_DAG);
  assert.deepEqual([r.rad, r.fra, r.totalt, r.brutt], [6, 2021, 22, true]);
});

test('utbytteRekke: årlig betaler teller fra i fjor', () => {
  assert.equal(utbytteRekke({ utbytteaar: [2022, 2023, 2024, 2025] }, I_DAG).rad, 4);
});

test('utbytteRekke: stoppet utbytte gir null', () => {
  const r = utbytteRekke({ utbytteaar: [2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023] }, I_DAG);
  assert.deepEqual([r.rad, r.siste], [0, 2023]);
});

test('utbytteRekke: uten felt ingen rekke, stabileAr faller tilbake på antallet', () => {
  assert.equal(utbytteRekke({ ar_med_utbytte: 21 }), null);
  assert.equal(stabileAr({ ar_med_utbytte: 21 }), 21);
});

// ── exForbeholdGjelder — foreslått, ikke vedtatt (2026-09-26) ────────────────
test('exForbeholdGjelder: gjelder til generalforsamlingen, ikke etter', () => {
  const a = { ex_dato: '2026-10-16', ex_forbehold: '2026-10-15' };
  assert.equal(exForbeholdGjelder(a, new Date(2026, 8, 26)), '2026-10-15');
  assert.equal(exForbeholdGjelder(a, new Date(2026, 9, 16)), null);
  assert.equal(exForbeholdGjelder({ ex_dato: '2026-10-16' }, new Date(2026, 8, 26)), null);
});

// ── Tilbakebetaling av innbetalt kapital (2026-10-03) ────────────────────────
// Speiler kapital_andel() / lag_kapital_note() i fetch_stocks.py.
test('kapitalAndel: leser feltet og avviser ugyldige verdier', () => {
  assert.equal(kapitalAndel({}), 0);
  assert.equal(kapitalAndel({ kapital_tilbake: { andel: 1.5 } }), 0);
  assert.equal(kapitalAndel({ kapital_tilbake: { andel: 'x' } }), 0);
  assert.equal(kapitalAndel({ kapital_tilbake: { andel: 0.86 } }), 0.86);
});

test('kapitalSkattTekst: sier ikke 37,84 % om en tilbakebetaling', () => {
  assert.equal(kapitalSkattTekst({}), '37,84\u00a0% skatt');
  assert.equal(kapitalSkattTekst({ kapital_tilbake: { andel: 1 } }), 'skatt utsatt til salg');
  assert.equal(kapitalSkattTekst({ kapital_tilbake: { andel: 0.862 } }), '37,84\u00a0% på 14\u00a0% av beløpet');
});

test('modalKapitalNote: bare for aksjer med feltet', () => {
  assert.equal(modalKapitalNote({ ticker: 'EQNR' }), '');
  const h = modalKapitalNote({ kapital_tilbake: { andel: 1, melding_dato: '2026-08-25' } });
  assert.match(h, /tilbakebetaling av innbetalt kapital/);
  assert.match(modalKapitalNote({ kapital_tilbake: { andel: 0.862 } }), /om lag 86\u00a0%/);
});

// ── Rapportbunken 22.11.2026: ARCH (pause) og VISTIN (delt årsutbetaling) ────
test('utbytte_pause: hendelsen tar bort målene og rangeringen, og har eget merke', () => {
  global.escHtml = x => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const { hendelseUtenMal, iRangering } = require('../assets/ui.js');
  const arch = { ticker: 'ARCH', utbytte_yield: 0, hendelse: { type: 'utbytte_pause', tekst: 'Utdelingene er satt på pause.' } };
  assert.equal(hendelseUtenMal(arch), true);
  assert.equal(iRangering(arch), false);
  assert.match(hendelseMerke(arch), />utdeling på pause</);
  assert.match(modalHendelse(arch), /Selskapet har satt utdelingene på pause/);
});

test('modalKapitalNote: «betaler ut» sies ikke om utdelinger på pause', () => {
  const k = { andel: 1, melding_dato: '2026-08-13' };
  assert.match(modalKapitalNote({ kapital_tilbake: k }), /betaler selskapet ut/);
  const pause = modalKapitalNote({ kapital_tilbake: k, arsrate_kilde: 'pause' });
  assert.match(pause, /var den siste utbetalingen/);
  assert.doesNotMatch(pause, /betaler selskapet ut/);
});

test('arsrateMerke: «betalt og kunngjort» for en delt årsutbetaling (VISTIN)', () => {
  assert.equal(arsrateMerke({ arsrate_kilde: 'betalt_og_kunngjort' }), 'betalt og kunngjort');
  assert.equal(arsrateMerke({ arsrate_kilde: 'pause' }), 'utdelinger på pause');
  const v = { pris: 19.0, utbytte_yield: 7.89, utbytte_per_aksje: 1.5, utbytte_12m: 1.0,
              arsrate_kilde: 'betalt_og_kunngjort', utbytte_12m_antall: 1,
              utbytte_per_ar: { 2025: 1.25 }, utbytte_forste_ar: 2016 };
  const boks = modalBetaltBoks(v);
  assert.match(boks, /kunngjort, men ennå ikke har gått ex/);
  assert.match(boks, /5,26\u00a0%/);
});

// ── aksjerMedExIMaaned — «Måneder uten ex-dato» (2026-10-03) ─────────────────
test('aksjerMedExIMaaned: bare aksjer med måneden i mønsteret og betaling siste 12 mnd', () => {
  const iAar = new Date().getFullYear();
  const aksjer = [
    { ticker: 'JUL', navn: 'Juli ASA', pris: 100, utbytte_12m: 5, utbetalingsmaaneder: [7],
      utbytteaar: [iAar - 3, iAar - 2, iAar - 1] },
    { ticker: 'MAI', navn: 'Mai ASA', pris: 100, utbytte_12m: 5, utbetalingsmaaneder: [5] },
    { ticker: 'STOPP', navn: 'Stoppet ASA', pris: 100, utbytte_12m: 0, utbetalingsmaaneder: [7] },
    { ticker: 'MANGLER', navn: 'Uten felt ASA', pris: 100, utbetalingsmaaneder: [7] },
    { ticker: 'KAPITAL', navn: '2020-type', pris: 4, utbytte_12m: 130, utbetalingsmaaneder: [7] },
    { ticker: 'EID', navn: 'Eid ASA', pris: 100, utbytte_12m: 5, utbetalingsmaaneder: [7] },
  ];
  const r = aksjerMedExIMaaned(aksjer, 7, new Set(['EID']));
  assert.deepEqual(r.map(x => x.ticker), ['JUL']);
  assert.equal(r[0].betaltYield, 5);
  assert.equal(r[0].rekke, 3);
});

test('aksjerMedExIMaaned: lengst rekke først, så høyest betalt yield', () => {
  const iAar = new Date().getFullYear();
  const aar = n => Array.from({ length: n }, (_, i) => iAar - 1 - i);
  const r = aksjerMedExIMaaned([
    { ticker: 'HOY', pris: 100, utbytte_12m: 9, utbetalingsmaaneder: [10], utbytteaar: aar(2) },
    { ticker: 'LANG', pris: 100, utbytte_12m: 3, utbetalingsmaaneder: [10], utbytteaar: aar(15) },
    { ticker: 'MIDT', pris: 100, utbytte_12m: 6, utbetalingsmaaneder: [10], utbytteaar: aar(2) },
    { ticker: 'UKJENT', pris: 100, utbytte_12m: 12, utbetalingsmaaneder: [10] },
  ], 10);
  assert.deepEqual(r.map(x => x.ticker), ['LANG', 'HOY', 'MIDT', 'UKJENT']);
  assert.equal(r[3].rekke, null);
});

// ── beregnHvisKjopt — «Hva om jeg hadde kjøpt?» (2026-10-03) ─────────────────
const HVIS_IDAG = new Date(2026, 9, 3);
const hvisKurs = (start, slutt) => {
  const ut = [];
  const d = new Date(2022, 0, 7);
  const uker = 247;
  for (let i = 0; i < uker; i++) {
    const x = new Date(d.getTime() + i * 7 * 864e5);
    ut.push({ d: lokalIsoDato(x), k: start + (slutt - start) * i / (uker - 1) });
  }
  return ut;
};

test('beregnHvisKjopt: kursverdi pluss utbytte per år, hele aksjer, mot OSEBX', () => {
  const a = { ticker: 'X', pris: 150, utbytte_per_ar: { '2022': 5, '2023': 5, '2024': 6, '2025': 6 },
    historiske_utbytter: [{ ar: 2026, utbytte: 3 }] };
  const r = beregnHvisKjopt(a, hvisKurs(100, 150), hvisKurs(1000, 1500), 10050, 2022, HVIS_IDAG);
  assert.equal(r.feil, undefined);
  assert.equal(r.antall, 100);               // 10 050 kr à 100 → 100 aksjer, 50 kr igjen
  assert.equal(r.rest, 50);
  assert.equal(r.kursverdi, 15000);
  assert.equal(r.utbytteSum, (5 + 5 + 6 + 6 + 3) * 100);
  assert.equal(r.total, 17500);
  assert.ok(Math.abs(r.pst - 75) < 1e-9);
  assert.ok(Math.abs(r.osebx.pst - 50) < 1e-9);
  assert.equal(r.utbytte[r.utbytte.length - 1].hittil, true);
});

test('beregnHvisKjopt: brudd i kursserien gir intet svar (splitt / kapitalutdeling)', () => {
  const kurs = hvisKurs(100, 120);
  kurs[150].k = kurs[149].k / 30;            // 2020 Bulkers: 117 → 3 på én uke
  for (let i = 151; i < kurs.length; i++) kurs[i].k = 4;
  const r = beregnHvisKjopt({ pris: 4, utbytte_per_ar: { '2022': 1, '2023': 1, '2024': 1, '2025': 1 } },
    kurs, [], 10000, 2022, HVIS_IDAG);
  assert.match(r.feil, /brudd/);
});

test('beregnHvisKjopt: utbytte over 2× kursen og manglende år gir intet svar', () => {
  const kurs = hvisKurs(100, 100);
  assert.match(beregnHvisKjopt({ pris: 100, utbytte_per_ar: { '2022': 1, '2023': 250, '2024': 1, '2025': 1 } },
    kurs, [], 10000, 2022, HVIS_IDAG).feil, /kapitalutdeling/);
  assert.match(beregnHvisKjopt({ pris: 100, utbytte_per_ar: { '2023': 1, '2024': 1, '2025': 1 } },
    kurs, [], 10000, 2022, HVIS_IDAG).feil, /mangler utbyttetall for 2022/);
  // Før første utbytte er null, ikke ukjent.
  const r = beregnHvisKjopt({ pris: 100, utbytte_forste_ar: 2024, utbytte_per_ar: { '2024': 1, '2025': 1 } },
    kurs, [], 10000, 2022, HVIS_IDAG);
  assert.equal(r.feil, undefined);
  assert.equal(r.utbytteSum, 200);
});

test('hvisStartAar: serien må dekke begynnelsen av året', () => {
  const kurs = [{ d: '2021-10-15', k: 1 }, { d: '2026-10-02', k: 1 }];
  assert.deepEqual(hvisStartAar(kurs, HVIS_IDAG), [2022, 2023, 2024, 2025]);
  assert.match(beregnHvisKjopt({ pris: 1 }, kurs, [], 100, 2021, HVIS_IDAG).feil, /går ikke tilbake/);
});

// ── beregnAskMotVanlig — ASK eller vanlig konto? (2026-10-04) ────────────────
const ASK_T = 0.3784;
test('beregnAskMotVanlig: uten avkastning gir begge nøyaktig innskuddet', () => {
  const r = beregnAskMotVanlig({ start: 1000, arlig: 500, yieldPst: 0, vekstPst: 0, aar: 10, rente: 0.036, skattesats: ASK_T });
  assert.equal(r.innskutt, 6000);   // 1 000 + 10 × 500
  assert.ok(Math.abs(r.ask.netto - 6000) < 1e-9);
  assert.ok(Math.abs(r.vanlig.netto - 6000) < 1e-9);
});

test('beregnAskMotVanlig: ett år uten skjerming gir samme netto — satsen er lik', () => {
  const r = beregnAskMotVanlig({ start: 1000, arlig: 0, yieldPst: 10, vekstPst: 0, aar: 1, rente: 0, skattesats: ASK_T });
  assert.ok(Math.abs(r.vanlig.netto - (1000 + 100 * (1 - ASK_T))) < 1e-9);
  assert.ok(Math.abs(r.ask.netto - r.vanlig.netto) < 1e-9);
});

test('beregnAskMotVanlig: over mange år vinner ASK på utsatt skatt', () => {
  const r = beregnAskMotVanlig({ start: 100000, arlig: 24000, yieldPst: 5, vekstPst: 3, aar: 20, rente: 0.036, skattesats: ASK_T });
  assert.ok(r.forskjell > 0);
  assert.ok(r.vanlig.skattUnderveis > 0);
  assert.equal(r.rader.length, 20);
});

test('beregnAskMotVanlig: skjerming som dekker utbyttet gir ingen skatt underveis', () => {
  const r = beregnAskMotVanlig({ start: 1000, arlig: 0, yieldPst: 3, vekstPst: 0, aar: 5, rente: 0.05, skattesats: ASK_T });
  assert.equal(r.vanlig.skattUnderveis, 0);
});

test('beregnHvisKjopt: ugyldig startår gir ikke «begynnelsen av 0»', () => {
  const r = beregnHvisKjopt({ pris: 1 }, [{ d: '2025-10-03', k: 1 }], [], 100, 0, HVIS_IDAG);
  assert.equal(r.feil, 'Velg et år.');
  // Notert oktober 2025: ingen hele kalenderår ennå.
  assert.deepEqual(hvisStartAar([{ d: '2025-10-03', k: 1 }, { d: '2026-10-02', k: 1 }], HVIS_IDAG), []);
});


// ── Siste utbytte: fire desimaler, og året når det er gammelt (2026-10-06) ──
test('fmtUtbytte: 0,375 vises ikke som 0,38', () => {
  assert.equal(fmtUtbytte(0.375), '0,375');
  assert.equal(fmtUtbytte(5), '5,00');
  assert.equal(fmtUtbytte(0), '—');
});

test('sisteUtbytteTekst: året står når ingenting er betalt siste 12 mnd', () => {
  const otec = { siste_utbytte: 21, valuta: 'NOK', utbytte_12m: 0, utbytteaar: [2009, 2016, 2022] };
  assert.equal(sisteUtbytteTekst(otec), '21,00 NOK (2022)');
  const tel = { siste_utbytte: 5, valuta: 'NOK', utbytte_12m: 9.6, utbytteaar: [2025, 2026] };
  assert.equal(sisteUtbytteTekst(tel), '5,00 NOK');
  assert.equal(sisteUtbytteTekst({ siste_utbytte: 0 }), '—');
});

// ── modalOmSelskapet — selskapsteksten i flere avsnitt, minimert (2026-10-07) ──
test('modalOmSelskapet: første avsnitt synlig, resten bak «Les mer», Yahoo-avsnittet borte', () => {
  global.escHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const h = modalOmSelskapet({ beskrivelse_intro: 'Første <b>avsnitt</b>.\n\nAndre avsnitt.', beskrivelse_fakta: 'Fakta.' });
  assert.match(h, /om-selskap-boks om-selskap-lukket/);
  assert.match(h, /&lt;b&gt;/);
  const [for_, mer] = h.split('<div class="om-selskap-mer"');
  assert.match(for_, /Første/);
  assert.match(mer, /Andre avsnitt\./);
  assert.doesNotMatch(h, /Fakta\./);
  assert.match(h, /aria-expanded="false"/);
  assert.equal(modalOmSelskapet({}), '');
  delete global.escHtml;
});

test('modalOmSelskapet: uten egen tekst vises Yahoo-avsnittet, uten knapp', () => {
  global.escHtml = s => String(s);
  const h = modalOmSelskapet({ beskrivelse_fakta: 'Fakta.' });
  assert.match(h, /om-selskap-fakta">Fakta\./);
  assert.doesNotMatch(h, /om-selskap-vis-mer/);
  delete global.escHtml;
});

test('modalOmSelskapet: ett avsnitt og ingen fakta gir ingen knapp', () => {
  global.escHtml = s => String(s);
  const h = modalOmSelskapet({ beskrivelse_intro: 'Bare ett avsnitt.' });
  assert.doesNotMatch(h, /om-selskap-vis-mer|om-selskap-lukket/);
  delete global.escHtml;
});

test('vekslOmSelskapet: åpner og lukker, og oppdaterer aria og tekst', () => {
  const klasser = new Set(['om-selskap-boks', 'om-selskap-lukket']);
  const boks = { classList: { toggle: c => (klasser.has(c) ? (klasser.delete(c), false) : (klasser.add(c), true)) } };
  const attr = {};
  const knapp = { closest: () => boks, setAttribute: (k, v) => { attr[k] = v; }, textContent: '' };
  vekslOmSelskapet(knapp);
  assert.equal(attr['aria-expanded'], 'true');
  assert.equal(knapp.textContent, 'Vis mindre');
  vekslOmSelskapet(knapp);
  assert.equal(attr['aria-expanded'], 'false');
  assert.equal(knapp.textContent, 'Les mer om selskapet');
});

// ── DRIP-gevinst: utbetalt utbytte er ikke tapt (2026-10-08) ─────────────────
test('dripGevinst: 100 000 kr, 5 %, 20 år gir rentes rente-effekten, ikke hele forskjellen', () => {
  const med  = _simulerKalkulator(100000, 0.05, 0, 0, 20, true,  0, 0);
  const uten = _simulerKalkulator(100000, 0.05, 0, 0, 20, false, 0, 0);
  assert.equal(Math.round(med.verdi), 265330);
  assert.equal(Math.round(uten.verdi), 100000);
  assert.equal(Math.round(dripGevinst(med, uten)), 65330);
});

test('dripGevinst: med skatt sammenlignes netto mot netto', () => {
  const med  = _simulerKalkulator(100000, 0.05, 0, 0, 10, true,  0.3784, 0);
  const uten = _simulerKalkulator(100000, 0.05, 0, 0, 10, false, 0.3784, 0);
  // Uten DRIP: 10 år × 5 000 × 0,6216 = 31 080 kr på kontoen.
  assert.equal(Math.round(uten.totUtbytteNetto), 31080);
  assert.ok(dripGevinst(med, uten) > 0);
});

// ── ASK: EØS-hjemsted og regulert marked (2026-10-09) ────────────────────────
// Samme tilfeller og ordlyd som TestAskStatus i scripts/test_fetch_stocks.py.
test('askStatus: feltet fra aksjer.json vinner, ellers regnes det ut', () => {
  const for27 = new Date(2026, 11, 31), etter27 = new Date(2027, 0, 1);
  assert.equal(askStatus({ ask_status: 'utenfor_eos', ask_egnet: true }), 'utenfor_eos');
  assert.equal(askStatus({ ask_status: 'growth', ask_egnet: true }, for27), 'growth');
  // En rad regnet ut før nyttår skal ikke si nei etter at ASK åpnet for Growth.
  assert.equal(askStatus({ ask_status: 'growth', ask_egnet: true }, etter27), 'ja');
  assert.equal(askStatus({ ask_status: 'growth', ask_egnet: null }, etter27), 'uavklart');
  assert.equal(askStatus({ ask_egnet: true, bors: 'Oslo Børs' }), 'ja');
  assert.equal(askStatus({ ask_egnet: true, bors: 'Euronext Growth Oslo' }, for27), 'growth');
  assert.equal(askStatus({ ask_egnet: false, bors: 'Euronext Growth Oslo' }), 'utenfor_eos');
  assert.equal(askStatus({ ask_egnet: null, bors: 'Oslo Børs' }), 'uavklart');
  assert.equal(askStatus({ bors: 'Oslo Børs' }), 'ja');
});

test('askTekst: samme setninger som aksjesiden', () => {
  const for27 = new Date(2026, 9, 9), etter27 = new Date(2027, 0, 2);
  const growth = { ask_egnet: true, bors: 'Euronext Growth Oslo' };
  assert.match(askTekst(growth, for27).tekst, /Det vedtok Stortinget 14\. desember 2026/);
  assert.match(askTekst(growth, etter27).tekst, /aksjen handles på Euronext Growth, så den kan holdes i ASK/);
  assert.match(askTekst({ ask_egnet: false, inkorporeringsland: 'Bermuda' }).tekst,
    /registrert på Bermuda, utenfor EØS/);
  assert.equal(askTekst({ ask_egnet: true, inkorporeringsland: 'Sverige', bors: 'Oslo Børs' }).tekst,
    'Selskapet er registrert i Sverige og aksjen er notert på Oslo Børs, så den kan holdes i ASK.');
});

test('modalKontoer: uavklart hjemsted får egen rad, ikke kryss', () => {
  global.escHtml = s => String(s);
  const h = modalKontoer({ ask_egnet: null, inkorporeringsland: 'Marshalløyene', bors: 'Oslo Børs' });
  assert.match(h, /modal-konto-rad uavklart/);
  assert.match(h, /ikke fått bekreftet/);
  assert.match(modalKontoer({ ask_status: 'utenfor_eos', inkorporeringsland: 'Bermuda' }), /modal-konto-rad ikke/);
  delete global.escHtml;
});

// ── Engangsutbytte trukket fra årsraten (FRO, WAWI — 2026-10-09) ─────────────
test('modalEkstraordinaerNote: sier ikke at yielden inneholder et fratrukket engangsutbytte', () => {
  global.escHtml = s => String(s);
  const a = { utbytte_yield: 5.05, utbytte_per_aksje: 8.73, siste_utbytte: 5.8256, valuta: 'NOK',
    frekvens: 'Halvårlig', arsrate_kilde: 'betalt_12m', arsrate_ekstra_trukket: 6.78,
    utbyttesplitt: { ordinaert: 0.37, ekstraordinaert: 0.24, valuta: 'USD', melding_dato: '2026-08-11' },
    historiske_utbytter: [{ ar: 2026, utbytte: 15.47, maaneder: [3, 8] }] };
  const h = modalEkstraordinaerNote(a);
  assert.match(h, /holdt utenfor/);
  assert.doesNotMatch(h, /inneholder den/);
  delete a.arsrate_ekstra_trukket;
  assert.match(modalEkstraordinaerNote(a), /inneholder den/);
  delete global.escHtml;
});

// «Dagens bevegelser» sa det samme på lørdag som på fredag, og fram til
// prisjobben hadde gått hver dag. Datoen står når prisene ikke er fra i dag.
test('bevegelser: overskriften har datoen når prisene ikke er fra i dag', () => {
  assert.equal(bevegelserOverskrift('2026-10-09', '2026-10-09'), 'Dagens bevegelser');
  assert.equal(bevegelserOverskrift('2026-10-09', '2026-10-10'), 'Bevegelser fredag 9. oktober');
  assert.equal(bevegelserOverskrift('', '2026-10-10'), 'Dagens bevegelser');
});

// ── vekstFraTopp: femårsvekst fra et bunnår (2026-10-11) ────────────────────
// Samme tilfeller som TestVekstFraTopp i scripts/test_fetch_stocks.py.
const EQNR_VEKST = { sektor: 'Energi', utbytte_vekst_5ar: 40.1, utbytte_yield: 3.48, frekvens: 'Kvartalsvis',
  utbytte_per_ar: { 2021: 4.9699, 2022: 16.5531, 2023: 35.6415, 2024: 32.1646, 2025: 19.1553 } };
const DNB_VEKST = { sektor: 'Finans', utbytte_vekst_5ar: 19.8, utbytte_yield: 6.0, frekvens: 'Årlig',
  utbytte_per_ar: { 2021: 17.4, 2022: 9.75, 2023: 12.5, 2024: 16.0, 2025: 16.75 } };

test('vekstFraTopp: EQNR har falt fra toppen i 2023', () => {
  const t = vekstFraTopp(EQNR_VEKST);
  assert.equal(t.toppAr, 2023);
  assert.equal(t.sisteAr, 2025);
});

test('vekstFraTopp: første år er startpunkt, liten dupp er fortsatt vekst, kort serie gir null', () => {
  assert.equal(vekstFraTopp(DNB_VEKST), null);
  assert.equal(vekstFraTopp({ utbytte_per_ar: { 2021: 4.45, 2022: 7.35, 2023: 7.2, 2024: 6.6, 2025: 6.65 } }), null);
  assert.equal(vekstFraTopp({ utbytte_per_ar: { 2024: 1, 2025: 0.5 } }), null);
  assert.equal(vekstFraTopp({}), null);
});

test('beregnMal/forklarMal: ingen vekstmål for EQNR, dobling som betingelse for DNB', () => {
  assert.ok(!beregnMal(EQNR_VEKST).includes('vekst'));
  assert.ok(beregnMal(DNB_VEKST).includes('vekst'));
  const tekst = forklarMal(DNB_VEKST).find(f => f.mal === 'Utbyttevekst').tekst;
  assert.ok(tekst.includes('Holder veksten på +19,8\u00a0% per år seg, dobles utbyttet på ca. 4 år.'), tekst);
});

// ── Tallkontrollen 2026-10-12: snittets navn og brudd i rekken ──────────────
// Samme regler som TestTallkontroll1210 i scripts/test_fetch_stocks.py.
test('snittNavn: antall år fra tre og opp, ellers 5-årssnitt', () => {
  assert.equal(snittNavn({ snitt_yield_ar: 5 }), '5-årssnitt');
  assert.equal(snittNavn({ snitt_yield_ar: 4 }), '4-årssnitt');
  assert.equal(snittNavn({ snitt_yield_ar: 3 }), '3-årssnitt');
  assert.equal(snittNavn({ snitt_yield_ar: 1 }), '5-årssnitt');
  assert.equal(snittNavn({}), '5-årssnitt');
});

test('forklarRisiko: et brudd nevnes også når den nåværende rekken er lang (SOGN)', () => {
  const iAar = new Date().getFullYear();
  const aar = [];
  for (let y = iAar - 24; y <= iAar - 16; y++) aar.push(y);
  for (let y = iAar - 7; y <= iAar; y++) aar.push(y);
  const punkter = forklarRisiko({ sektor: 'Finans', ar_med_utbytte: 17, utbytteaar: aar, ask_status: 'ja' });
  assert.ok(punkter.some(p => p.includes(`med brudd — sammenhengende siden ${iAar - 7}`)), punkter.join(' | '));
  assert.ok(!punkter.some(p => p.includes('vist evne til stabil utbetaling')));
});

test('forklarRisiko: lengden bygger på rekken uten brudd', () => {
  const iAar = new Date().getFullYear();
  const aar = [];
  for (let y = iAar - 6; y <= iAar; y++) aar.push(y);
  const punkter = forklarRisiko({ sektor: 'Shipping', ar_med_utbytte: 7, utbytteaar: aar, ask_status: 'ja' });
  assert.ok(punkter.includes('Lang utbyttehistorikk (7 år på rad)'), punkter.join(' | '));
});

// ── Tallkontrollen 19.10.2026 ──────────────────────────────────────────────
function histMed(belop, iAarBelop) {
  const iAar = new Date().getFullYear();
  const rader = belop.map((b, i) => ({ ar: iAar - belop.length + i, utbytte: b }));
  if (iAarBelop != null) rader.push({ ar: iAar, utbytte: iAarBelop });
  return rader;
}

test('utbytteKutt: delårsraden for i år er ikke et kutt (TGS)', () => {
  assert.equal(utbytteKutt({ historiske_utbytter: histMed([5.47, 5.91, 6.03, 6.46], 4.40) }).length, 0);
  assert.equal(utbytteKutt({ historiske_utbytter: histMed([5.0, 3.25, 3.75, 4.25], 4.75) }).length, 1);
});

test('utbytteKutt: et hull er ikke et kutt det året utbyttet kom tilbake (ENTR)', () => {
  const i = new Date().getFullYear();
  const a = { historiske_utbytter: [
    { ar: i - 4, utbytte: 5.0 }, { ar: i - 3, utbytte: 2.5 }, { ar: i - 1, utbytte: 1.1 }] };
  const kutt = utbytteKutt(a);
  assert.equal(kutt.length, 1);
  assert.equal(kutt[0][1].ar, i - 3);
});

test('vekstFraTopp: siste hele år under toppen bryter veksten selv om årets er høyere (EPR)', () => {
  const i = new Date().getFullYear();
  const per = {};
  [2.7, 4.0, 3.8, 3.6, 3.5].forEach((v, n) => { per[String(i - 5 + n)] = v; });
  const a = { frekvens: 'Årlig', utbytte_per_ar: per,
    historiske_utbytter: [...Object.entries(per).map(([y, v]) => ({ ar: Number(y), utbytte: v })), { ar: i, utbytte: 3.75 }] };
  assert.ok(vekstFraTopp(a));
});

test('beregnRisiko: nedgang i år er ikke lav risiko (EIOF)', () => {
  const i = new Date().getFullYear();
  const per = { [i - 2]: 0.25, [i - 1]: 0.30 };
  const a = { sektor: 'Finans', frekvens: 'Årlig', ar_med_utbytte: 12, payout_ratio: 30, markedsverdi: 20e9,
    utbytte_per_ar: per,
    historiske_utbytter: [{ ar: i - 2, utbytte: 0.25 }, { ar: i - 1, utbytte: 0.30 }, { ar: i, utbytte: 0.20 }] };
  assert.notEqual(beregnRisiko(a), 'lav');
});

test('utenfor rangering får ikke høy-yield-mål eller «Svært høy yield» (AKAST)', () => {
  const a = { utbytte_yield: 45.1, utenfor_rangering: { grunn: 'salgsproveny' }, frekvens: 'Uregelmessig' };
  assert.ok(!beregnMal(a).includes('hoy_yield'));
  assert.ok(beregnMal({ utbytte_yield: 45.1, frekvens: 'Uregelmessig' }).includes('hoy_yield'));
});

test('kutt gir verken «Stabil inntekt» eller «Lav risiko» (SRHA)', () => {
  const iAar = new Date().getFullYear();
  const aar = [];
  for (let y = iAar - 10; y <= iAar; y++) aar.push(y);
  const a = { sektor: 'Finans', payout_ratio: 40, markedsverdi: 20e9, utbytteaar: aar,
    ar_med_utbytte: aar.length, historiske_utbytter: histMed([16.2, 13.1, 14.0, 15.0], 9.0) };
  assert.ok(!beregnMal(a).includes('stabil'));
  assert.notEqual(beregnRisiko(a), 'lav');
  assert.ok(forklarRisiko(a).some(p => p.startsWith('Utbyttet er satt ned før')));
  a.historiske_utbytter = histMed([12.0, 13.1, 14.0, 15.0], 9.0);
  assert.ok(beregnMal(a).includes('stabil'));
  assert.equal(beregnRisiko(a), 'lav');
});

test('forklarMal: ingen doblingstid over 25 % i året (SUBC)', () => {
  const tekst = forklarMal({ utbytte_vekst_5ar: 59.7 }).map(f => f.tekst).join(' ');
  assert.ok(!tekst.includes('dobles utbyttet'), tekst);
  assert.ok(tekst.includes('regner den ikke fram'));
  assert.ok(forklarMal({ utbytte_vekst_5ar: 10 }).map(f => f.tekst).join(' ').includes('dobles utbyttet på ca. 7 år'));
});

test('modalHendelse og beregnMal: selskapshendelse fra tickers.json', () => {
  global.escHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  try {
    const h = { type: 'oppkjop', dato: '2026-10-02', melding: '683486', tekst: 'Bud på <161> kroner.' };
    const html = modalHendelse({ hendelse: h });
    assert.ok(html.includes('Selskapet er i ferd med å bli kjøpt opp'));
    assert.ok(html.includes('&lt;161&gt;'));
    assert.ok(html.includes('https://newsweb.oslobors.no/message/683486'));
    assert.ok(!modalHendelse({ hendelse: { ...h, melding: '1"><x' } }).includes('newsweb'));
    assert.equal(modalHendelse({ hendelse: { type: 'ukjent', tekst: 'x' } }), '');
    const a = { sektor: 'Finans', utbytte_yield: 7, frekvens: 'Kvartalsvis' };
    assert.ok(beregnMal(a).length > 0);
    assert.deepEqual(beregnMal({ ...a, hendelse: h }), []);
    assert.ok(beregnMal({ ...a, hendelse: { ...h, type: 'mulig_fusjon' } }).length > 0);
  } finally {
    delete global.escHtml;
  }
});

// ── Tallformat og dager (app-gjennomgangen 20.10.2026) ─────────────────────
test('fmtPst: desimalkomma og hardt mellomrom, aldri punktum', () => {
  assert.equal(fmtPst(3.48), '3,48\u00a0%');
  assert.equal(fmtPst(61.3, 1), '61,3\u00a0%');
  assert.equal(fmtPst(-0.76), '\u22120,76\u00a0%');
  assert.equal(fmtPst(-0.001, 1), '0,0\u00a0%');
  assert.equal(fmtPst(null), '—');
  assert.equal(fmtPst(NaN), '—');
  assert.ok(!fmtPst(112.9, 1).includes('.'));
});

test('fmtTall: tusenskille i markedsverdi', () => {
  assert.equal(fmtTall(1030.31, 1).replace(/\s/g, ' '), '1 030,3');
  assert.equal(fmtTall(undefined), '—');
});

test('dagerTil: sommertidsslutt gir ikke en dag for mye (ENH 20.10 → 9.11)', () => {
  const idag = new Date(2026, 9, 20, 13, 30);
  assert.equal(dagerTil('2026-11-09', idag), 20);
  assert.equal(dagerTil('2026-10-20', idag), 0);
  assert.equal(dagerTil('2026-10-21', idag), 1);
  assert.equal(dagerTil('2026-10-19', idag), -1);
  assert.equal(dagerTil(new Date(2027, 3, 1), new Date(2027, 2, 20)), 12);
  assert.equal(dagerTil(null), null);
  assert.equal(dagerTilTekst(0), 'i dag');
  assert.equal(dagerTilTekst(1), 'i morgen');
  assert.equal(dagerTilTekst(20), 'om 20 dager');
  assert.equal(dagerTilTekst(-2), '');
});

test('pentAkse: runde verdier som dekker hele kurven', () => {
  const a = pentAkse(226.4, 440.3);
  assert.deepEqual(a.verdier, [200, 250, 300, 350, 400, 450]);
  assert.equal(a.desimaler, 0);
  // Små kurser får desimaler, og aksen dekker alltid min og maks
  const b = pentAkse(1.12, 1.87);
  assert.ok(b.fra <= 1.12 && b.til >= 1.87);
  assert.ok(b.verdier.length >= 3 && b.verdier.length <= 6);
  assert.ok(b.desimaler >= 1);
  // Flat kurve gir likevel en akse, ikke deling på null
  const c = pentAkse(100, 100);
  assert.ok(c.fra < 100 && c.til > 100);
  assert.equal(pentAkse(NaN, 5), null);
});

test('datoKort: år bare når datoen er et annet år', () => {
  const idag = new Date(2026, 9, 20);
  assert.equal(datoKort('2026-11-09', idag).replace(/\s/g, ' '), '9. nov.');
  assert.match(datoKort('2027-02-03', idag), /2027/);
  assert.equal(datoKort(null, idag), '—');
  assert.equal(datoKort('ikke-en-dato', idag), '—');
});

test('aksjerTekst: entall og flertall', () => {
  assert.equal(aksjerTekst(1), '1 aksje');
  assert.equal(aksjerTekst(0), '0 aksjer');
  assert.equal(aksjerTekst(12), '12 aksjer');
});

test('delLenkeData: utbytte og yield regnes fra utbytte_per_aksje', () => {
  const aksjer = [
    { ticker: 'AAA', pris: 200, utbytte_per_aksje: 10, utbytte_yield: 5 },
    { ticker: 'BBB', pris: 50,  utbytte_per_aksje: 1,  utbytte_yield: 2 },
  ];
  const d = delLenkeData('Test', { AAA: 10, BBB: 40, UKJENT: 5 }, aksjer, new Date(2026, 9, 20, 0, 30));
  assert.equal(d.v, 4000);          // 2 000 + 2 000
  assert.equal(d.y, 140);           // 100 + 40 — var 0 med feil feltnavn
  assert.equal(d.yp, 3.5);
  assert.deepEqual(d.t.map(x => x[0]).sort(), ['AAA', 'BBB']);
  assert.equal(d.t[0][1], 50);      // andel i prosent med én desimal
  assert.equal(d.d, '2026-10-20');  // lokal dato, også rett etter midnatt
});

test('nyMilepel: melder den høyeste som er nådd, ikke den laveste', () => {
  const r = nyMilepel(12478, []);
  assert.equal(r.vis, 10000);
  assert.deepEqual(r.oppnaadde, [1000, 5000, 10000]);
  // Neste besøk: ingenting nytt å melde
  assert.equal(nyMilepel(12478, r.oppnaadde).vis, null);
  // Vokser porteføljen forbi neste grense, meldes den
  assert.equal(nyMilepel(26000, r.oppnaadde).vis, 25000);
  assert.equal(nyMilepel(500, []).vis, null);
});

test('hendelseMerke: kort merke i lista, tomt uten gyldig hendelse', () => {
  global.escHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  assert.match(hendelseMerke({ hendelse: { type: 'avvikling', tekst: 'Flåten selges.' } }), />avvikles</);
  assert.match(hendelseMerke({ hendelse: { type: 'oppkjop', tekst: 'Bud.' } }), />oppkjøp</);
  assert.match(hendelseMerke({ hendelse: { type: 'bytte_av_hjemland', tekst: 'Til Storbritannia.' } }), />bytter hjemland</);
  assert.equal(hendelseMerke({ hendelse: { type: 'ukjent', tekst: 'x' } }), '');
  assert.equal(hendelseMerke({ hendelse: { type: 'fusjon', tekst: '  ' } }), '');
  assert.equal(hendelseMerke({}), '');
  delete global.escHtml;
});

test('markedsplassTekst: Growth nevnes når katalogen har Growth-aksjer', () => {
  assert.equal(markedsplassTekst([{ bors: 'Oslo Børs' }]), 'Oslo Børs');
  assert.equal(markedsplassTekst([{ bors: 'Oslo Børs' }, { bors: 'Euronext Growth Oslo' }]), 'Oslo Børs og Euronext Growth');
  assert.equal(markedsplassTekst([]), 'Oslo Børs');
  assert.equal(markedsplassTekst(null), 'Oslo Børs');
});

test('tallkontroll 2026-10-26: årets utbytte, særutbytte og vekst fra topp', () => {
  const dag = new Date(2026, 9, 26);
  const tinde = {
    frekvens: 'Årlig',
    historiske_utbytter: [{ ar: 2024, utbytte: 7.63 }, { ar: 2025, utbytte: 9.0 }, { ar: 2026, utbytte: 4.9 }],
    utbytte_per_ar: { 2023: 8.37, 2024: 7.63, 2025: 9.0 },
  };
  assert.deepEqual(aaretsArsutbytte(tinde, dag), [2026, 4.9]);
  assert.equal(aaretsArsutbytte({ ...tinde, ex_dato: '2026-11-20' }, dag), null);
  assert.deepEqual(aaretsNedgang(tinde, dag), [2026, 4.9, 2025, 9.0]);
  assert.deepEqual(vekstFraTopp(tinde, dag), { toppAr: 2025, topp: 9.0, sisteAr: 2026, siste: 4.9 });

  const vend = {
    saerutbytte: [{ ex_dato: '2024-05-30', belop: 77.1 }, { ex_dato: '2024-09-03', belop: 8.56 }],
    utbytte_per_ar: { 2023: 2.0, 2024: 87.66 },
    historiske_utbytter: [{ ar: 2023, utbytte: 2.0 }, { ar: 2024, utbytte: 87.66 }, { ar: 2025, utbytte: 4.47 }],
  };
  assert.ok(Math.abs(ordinaerPerAr(vend)['2024'] - 2.0) < 1e-9);
  assert.ok(Math.abs(ordinaerHistorikk(vend)[1].utbytte - 2.0) < 1e-9);
  assert.match(saerutbytteFotnote(vend, dag), /85,66 kr i 2024/);
});

test('rangering: aksjer under oppkjøp, fusjon eller avvikling er ikke «Høyeste yield»', () => {
  const { iRangering, hoyestYield, hendelseUtenMal } = require('../assets/ui.js');
  const h = (type) => ({ type, dato: '2026-08-24', melding: '1', tekst: 'Meldt.' });
  const bnor = { ticker: 'BNOR', utbytte_yield: 28.53, hendelse: h('fusjon') };
  const stst = { ticker: 'STST', utbytte_yield: 12.25, hendelse: h('avvikling') };
  const trsb = { ticker: 'TRSB', utbytte_yield: 9.1, hendelse: h('fusjon_overtar') };
  const parb = { ticker: 'PARB', utbytte_yield: 17.06 };
  assert.equal(hendelseUtenMal(bnor), true);
  assert.equal(iRangering(stst), false);
  assert.equal(iRangering(trsb), true);           // den som overtar, fortsetter
  assert.equal(hoyestYield([bnor, stst, parb, trsb]).ticker, 'PARB');
  assert.equal(hoyestYield([bnor]), null);
});

test('ingen UTC-dato som «i dag» i appen og innstillingene', () => {
  // toISOString() gir UTC-datoen: mellom midnatt og kl. 01/02 ble kjøp fra
  // Nordnet-importen og backupfilen datert i går (30.10.2026).
  const fs = require('node:fs');
  const path = require('node:path');
  const rot = path.join(__dirname, '..');
  for (const fil of ['assets/ui.js', 'innstillinger/index.html']) {
    const kode = fs.readFileSync(path.join(rot, fil), 'utf8');
    assert.doesNotMatch(kode, /new Date\(\)\.toISOString\(\)\.(slice\(0, ?10\)|split\('T'\)\[0\])/, fil);
  }
});

test('prosent i appens tekster har hardt mellomrom', () => {
  // «${fmt(y)} %» med vanlig mellomrom lot «%» brytes alene ned på neste
  // linje. Sto i elleve tekster i ui.js og én i portefolje.js (31.10.2026);
  // fmtPst() og malene på aksjesidene hadde det allerede riktig.
  const fs = require('node:fs');
  const path = require('node:path');
  const rot = path.join(__dirname, '..');
  for (const fil of ['assets/ui.js', 'assets/portefolje.js', 'assets/app.js']) {
    const kode = fs.readFileSync(path.join(rot, fil), 'utf8')
      .split('\n').filter(l => !/^\s*(\/\/|\*)/.test(l)).join('\n');
    assert.doesNotMatch(kode, /\} %|\+ ' %'|'[^'\n]*\d %[^'\n]*'/, fil);
  }
});

test('importvisningen på /innstillinger/ setter ikke filens tekst inn som HTML', () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const kode = fs.readFileSync(path.join(__dirname, '..', 'innstillinger/index.html'), 'utf8');
  assert.doesNotMatch(kode, /importer-json-innhold'\)\.innerHTML/);
});

test('gamle tall: merke i lista og boks i modalen bare for raden som ikke er hentet', () => {
  const { utdatertMerke, modalUtdatert } = require('../assets/ui.js');
  global.tallUtdatert = require('../assets/app.js').tallUtdatert;
  global.escHtml = require('../assets/app.js').escHtml;
  global.aksjerSistOppdatert = '2026-11-02T10:41:00Z';
  try {
    const gammel = { ticker: 'TST', navn: 'Test ASA', hentet: '2026-10-29T15:41:00Z' };
    const fersk = { ticker: 'NY', navn: 'Ny ASA', hentet: '2026-11-02T10:41:00Z' };
    assert.match(utdatertMerke(gammel), /gamle tall/);
    assert.match(modalUtdatert(gammel), /Tallene for denne aksjen er ikke oppdatert/);
    assert.match(modalUtdatert(gammel), /Test ASA siden 29\.\u00a0okt\.\u00a02026/);
    assert.equal(utdatertMerke(fersk), '');
    assert.equal(modalUtdatert(fersk), '');
    assert.equal(modalUtdatert({ ticker: 'X', navn: 'Uten felt' }), '');
    assert.doesNotMatch(modalUtdatert({ ...gammel, navn: '<img src=x onerror=1>' }), /<img/);
  } finally {
    delete global.tallUtdatert;
    delete global.escHtml;
    delete global.aksjerSistOppdatert;
  }
});

test('sektorsnittet: bare betalende, uten aksjer på vei ut (som sektorsidene)', () => {
  const { sektorSnittYield, hoyestYield } = require('../assets/ui.js');
  const bnor = { ticker: 'BNOR', utbytte_yield: 28.53, hendelse: { type: 'fusjon', dato: '2026-10-20', tekst: 'Fusjon.' } };
  const VAR = { ticker: 'VAR', utbytte_yield: 9.26 };
  const akrbp = { ticker: 'AKRBP', utbytte_yield: 6.27 };
  const null0 = { ticker: 'NULL', utbytte_yield: 0 };
  assert.ok(Math.abs(sektorSnittYield([bnor, VAR, akrbp, null0]) - (9.26 + 6.27) / 2) < 1e-9);
  assert.equal(sektorSnittYield([bnor, null0]), 0);
  assert.equal(hoyestYield([bnor, VAR, akrbp]).ticker, 'VAR');
});

test('appens «Gj.snitt yield» bruker samme regel som sektorsidene', () => {
  // Kortet regnet snittet over alle som betaler, også BlueNord på vei ut
  // (vedlikeholdsrapporten 05.11.2026).
  const fsMod = require('fs');
  const path = require('path');
  const kode = fsMod.readFileSync(path.join(__dirname, '..', 'assets', 'ui.js'), 'utf8');
  const start = kode.indexOf('function oppdaterGeneriskSammendrag(');
  const kropp = kode.slice(start, kode.indexOf('\n}\n', start));
  assert.match(kropp, /stat-snitt-yield[\s\S]*sektorSnittYield\(|sektorSnittYield\([\s\S]*stat-snitt-yield/);
  assert.doesNotMatch(kropp, /medYield\.reduce\(/);
});

// ── Nytt siden sist (2026-11-10) ───────────────────────────────────────────
const NSS_FOR = [
  { ticker: 'SOFF', navn: 'Solstad Offshore ASA', utbytte_per_aksje: 0.51, siste_utbytte: 1.4592, siste_utbytte_dato: '2026-07-17' },
  { ticker: 'STST', navn: 'Stainless Tankers ASA', utbytte_per_aksje: 12.74, siste_utbytte_dato: '2026-08-07' },
  { ticker: 'OKEA', navn: 'OKEA ASA', utbytte_per_aksje: 0, siste_utbytte_dato: '2023-12-01' },
  { ticker: 'DNB', navn: 'DNB Bank ASA', utbytte_per_aksje: 16.75, siste_utbytte_dato: '2026-04-24' },
  { ticker: 'ZAL', navn: 'Zalaris ASA', utbytte_per_aksje: 0.9, siste_utbytte_dato: '2025-05-20' },
];
const NSS_NAA = [
  { ...NSS_FOR[0], utbytte_per_aksje: 5.63, siste_utbytte: 2.7683, siste_utbytte_dato: '2026-11-06' },
  { ...NSS_FOR[1], utbytte_per_aksje: 5.17, hendelse: { type: 'avvikling', dato: '2026-08-05', tekst: 'x', melding: '1' } },
  { ...NSS_FOR[2], utbytte_per_aksje: 2.0, ex_dato: '2026-12-02', annonsert_utbytte: 2.0, annonsert_ex: '2026-12-02' },
  { ...NSS_FOR[3], utbytte_per_aksje: 16.9 },                      // 0,9 % opp: ikke verdt en linje
  { ...NSS_FOR[4], utbytte_per_aksje: 0 },
];

test('finnEndringer: utbetaling, ny ex-dato, årsrate og hendelse for mine aksjer', () => {
  const forrige = oyeblikksbilde(NSS_FOR);
  const alle = new Set(['SOFF', 'STST', 'OKEA', 'DNB', 'ZAL']);
  const e = finnEndringer(forrige, NSS_NAA, alle, '2026-11-09', '2026-11-02');
  assert.deepEqual(e.map(x => [x.ticker, x.type]), [
    ['STST', 'hendelse'], ['SOFF', 'utbetalt'], ['OKEA', 'exdato'],
    ['OKEA', 'rate'], ['SOFF', 'rate'], ['STST', 'rate'], ['ZAL', 'rate'],
  ]);
  const tekst = t => e.find(x => x.ticker === t[0] && x.type === t[1]).tekst;
  assert.equal(tekst(['SOFF', 'utbetalt']), 'Gikk ex-utbytte 6. nov. med 2,7683 kr per aksje');
  assert.equal(tekst(['SOFF', 'rate']), 'Utbytte per aksje (årsrate) opp fra 0,51 til 5,63 kr');
  assert.equal(tekst(['STST', 'rate']), 'Utbytte per aksje (årsrate) ned fra 12,74 til 5,17 kr');
  assert.equal(tekst(['OKEA', 'exdato']), 'Ny ex-dato 2. des.: 2,00 kr per aksje');
  assert.equal(tekst(['OKEA', 'rate']), 'Årsrate 2,00 kr per aksje. Før viste vi ingen');
  assert.equal(tekst(['ZAL', 'rate']), 'Ingen årsrate lenger. Den var 0,90 kr per aksje');
  assert.equal(tekst(['STST', 'hendelse']), 'Virksomheten skal avvikles');
});

test('finnEndringer: bare mine aksjer, og ingenting uten noe å måle mot', () => {
  const forrige = oyeblikksbilde(NSS_FOR);
  assert.deepEqual(finnEndringer(forrige, NSS_NAA, new Set(['DNB']), '2026-11-09', '2026-11-02'), []);
  assert.deepEqual(finnEndringer(forrige, NSS_NAA, new Set(), '2026-11-09', '2026-11-02'), []);
  // En aksje som ikke var med i bildet, har ingen endring.
  assert.deepEqual(finnEndringer({}, NSS_NAA, new Set(['SOFF']), '2026-11-09', '2026-11-02'), []);
  // Uendret datasett gir ingenting.
  assert.deepEqual(finnEndringer(forrige, NSS_FOR, new Set(['SOFF', 'STST', 'OKEA']), '2026-11-09', '2026-11-02'), []);
});

test('finnEndringer: en passert ex-dato er ikke «ny», og et forslag sier at det er et forslag', () => {
  const forrige = oyeblikksbilde([{ ticker: 'GOD', utbytte_per_aksje: 0.5 }]);
  const passert = [{ ticker: 'GOD', utbytte_per_aksje: 0.5, ex_dato: '2026-10-16' }];
  assert.deepEqual(finnEndringer(forrige, passert, new Set(['GOD']), '2026-11-09', '2026-11-02'), []);
  const foreslaatt = [{ ticker: 'GOD', utbytte_per_aksje: 0.5, ex_dato: '2026-12-10', ex_forbehold: '2026-12-09' }];
  assert.equal(finnEndringer(forrige, foreslaatt, new Set(['GOD']), '2026-11-09', '2026-11-02')[0].tekst,
    'Ny ex-dato 10. des. (foreslått, ikke vedtatt)');
  // Første utbetaling noensinne teller bare når den kom etter at bildet ble tatt.
  const forste = [{ ticker: 'GOD', utbytte_per_aksje: 0.5, siste_utbytte: 0.5, siste_utbytte_dato: '2026-10-16' }];
  assert.deepEqual(finnEndringer(forrige, forste, new Set(['GOD']), '2026-11-09', '2026-11-02'), []);
  assert.equal(finnEndringer(forrige, forste, new Set(['GOD']), '2026-11-09', '2026-10-10').length, 1);
});

test('nyttSidenSistHtml: seks rader, resten bak «Vis flere», og teksten er escapet', () => {
  global.escHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  try {
    const e = Array.from({ length: 8 }, (_, i) => ({ ticker: 'T' + i, navn: 'N<b>', type: 'rate', tekst: 'a<b' }));
    const html = nyttSidenSistHtml(e, '2026-11-02', new Date('2026-11-09T12:00:00'));
    assert.match(html, /siden 2\. nov\./);
    assert.match(html, /Vis 2 til/);
    assert.match(html, /Merk som sett/);
    assert.doesNotMatch(html, /a<b/);
    assert.doesNotMatch(nyttSidenSistHtml(e.slice(0, 6), '2026-11-02'), /<details/);
  } finally { delete global.escHtml; }
});

test('forsteBilde: første besøk viser utbetalinger siste 14 dager og kommende ex-datoer, ikke årsrater', () => {
  const b = forsteBilde(NSS_NAA, '2026-11-10');
  assert.equal(b.tid, '2026-10-27');
  assert.equal(b.v, 2);
  const e = finnEndringer(b.aksjer, NSS_NAA, new Set(['SOFF', 'STST', 'OKEA', 'DNB', 'ZAL']), '2026-11-10', b.tid);
  assert.deepEqual(e.map(x => [x.ticker, x.type]), [['SOFF', 'utbetalt'], ['OKEA', 'exdato']]);
  // Eldre enn 14 dager er ikke med.
  const eldre = finnEndringer(forsteBilde(NSS_NAA, '2026-11-25').aksjer, NSS_NAA, new Set(['SOFF']), '2026-11-25', '2026-11-11');
  assert.deepEqual(eldre, []);
});

// ── Rapportbunken 22.11.2026 ────────────────────────────────────────────────
test('utbyttePerioder: ett år over 2× kursen gir ingen snitt-yield (HUNT 115,86 %)', () => {
  const hunt = { pris: 16.26, utbytte_12m: 4.03, utbytte_forste_ar: 2021,
    utbytte_per_ar: { 2021: 26.5247, 2022: 26.5247, 2023: 40.8481, 2024: 0, 2025: 0.3 } };
  const r = Object.fromEntries(utbyttePerioder(hunt).map(x => [x.periode, x]));
  assert.notEqual(r['2'].yield, null);
  for (const p of ['3', '4', '5']) assert.equal(r[p].yield, null, p);
});

test('arsrateMerke: én kunngjort utbetaling er ikke annualisert (OKEA)', () => {
  assert.equal(arsrateMerke({ arsrate_kilde: 'kunngjort' }), 'kunngjort utbetaling');
  assert.equal(arsrateMerke({ arsrate_kilde: 'kunngjort', arsrate_ekstra_trukket: 1 }), 'kunngjort utbetaling');
});

test('Fikser 22.11.2026: Borgestad, bare engangsutbytte siste 12 mnd', () => {
  const { arsrateMerke } = require('../assets/ui.js');
  // Alt betalt siste 12 mnd var tilleggs- eller ekstraordinært utbytte (666876, 685169).
  assert.equal(arsrateMerke({ arsrate_kilde: 'kun_engangs' }), 'bare engangsutbytte siste 12 mnd');
});

test('Fikser 22.11.2026: Akastor står utenfor rangeringene', () => {
  const { iRangering, hoyestYield, sektorSnittYield } = require('../assets/ui.js');
  // Akastor betaler ut salgsproveny (686167). Tallet står, men ikke i rangeringene.
  const akast = { ticker: 'AKAST', utbytte_yield: 48.86, utenfor_rangering: 'salgsproveny' };
  const akso = { ticker: 'AKSO', utbytte_yield: 5.0 };
  assert.equal(iRangering(akast), false);
  assert.equal(iRangering(akso), true);
  assert.equal(hoyestYield([akast, akso]).ticker, 'AKSO');
  assert.equal(sektorSnittYield([akast, akso]), 5.0);
});

// Designrunden 22.11.2026: dagens endring i modalens kurshode, med dato.
test('modalEndring viser endring med dato, grønt opp og rødt ned', () => {
  const { modalEndring } = require('../assets/ui.js');
  global.escHtml = s => String(s);
  try {
    const ned = modalEndring({ endring_krs: -5.9, endring_pct: -1.5159, kurs_dato: '2026-11-20' });
    assert.match(ned, /−5,90 \(−1,52 %\)/);
    assert.match(ned, /text-red-700/);
    assert.match(ned, /20\. nov/);
    const opp = modalEndring({ endring_krs: 2, endring_pct: 0.5, kurs_dato: '2026-11-20' });
    assert.match(opp, /\+2,00 \(\+0,50 %\)/);
    assert.match(opp, /text-green-700/);
    // Uten dato eller endring: ingenting. En endring uten dag sier ikke hvilken dag.
    assert.equal(modalEndring({ endring_krs: -5.9, endring_pct: -1.5 }), '');
    assert.equal(modalEndring({ kurs_dato: '2026-11-20' }), '');
  } finally {
    delete global.escHtml;
  }
});

// ── Utdelinger på pause (eierens valg 30.11.2026, rettet 02.12) ────────────
// Samme regel som TestPauseSider i scripts/test_fetch_stocks.py. ENH
// (mulig_fusjon) beholdt «Kvartalsvis utbytte … fire ganger i året», og HSPG
// fikk «lite buffer ved inntjeningsfall» om et utbytte banken ikke betaler.
test('pause: ingen «Passer for» og ingen payout-punkter (ENH, HSPG)', () => {
  const enh = { sektor: 'Energi', frekvens: 'Kvartalsvis', payout_ratio: 104, utbytte_yield: 0,
    arsrate_kilde: 'pause', ask_status: 'ja',
    hendelse: { type: 'mulig_fusjon', tekst: 'Intensjonsavtale.', ingen_utbytte: true } };
  assert.equal(utdelingerPaaPause(enh), true);
  assert.deepEqual(beregnMal(enh), []);
  assert.deepEqual(forklarMal(enh), []);
  assert.ok(!forklarRisiko(enh).some(p => p.includes('payout')), forklarRisiko(enh).join(' | '));
  const aktiv = { ...enh, arsrate_kilde: 'betalt_12m' };
  delete aktiv.hendelse;
  assert.equal(utdelingerPaaPause(aktiv), false);
  assert.ok(beregnMal(aktiv).includes('kvartalsvis'));
  assert.ok(forklarRisiko(aktiv).some(p => p.startsWith('Svært høy payout ratio')));
});

// ── Ingen frekvens uten utbytte (tallkontrollen 30.11.2026) ───────────────
// Samme regel som uten_utbyttebevis() i fetch_stocks.py og TestTallkontroll3011.
// KMAR, BWE, CDLR, ISLAX, AFISH og ACR har aldri betalt, og «Uregelmessig» er
// bare standardverdien når utbytteserien er tom.
test('frekvens: ingen etikett på en aksje som aldri har betalt (KMAR)', () => {
  const { utenUtbyttebevis, frekvensTekst, frekvensBadge } = require('../assets/ui.js');
  global.escHtml = s => String(s);
  try {
    const kmar = { ticker: 'KMAR', frekvens: 'Uregelmessig', historiske_utbytter: [],
      ar_med_utbytte: 0, utbytte_yield: 0, utbytte_per_aksje: 0 };
    assert.equal(utenUtbyttebevis(kmar), true);
    assert.equal(frekvensTekst(kmar), '—');
    assert.equal(frekvensBadge(kmar), '');
    const west = { ...kmar, ticker: 'WEST', ar_med_utbytte: 3, utbytte_yield: 10.8, utbytte_per_aksje: 2.6,
      historiske_utbytter: [{ ar: 2026, utbytte: 2.6 }] };
    assert.equal(utenUtbyttebevis(west), false);
    assert.equal(frekvensTekst(west), 'Uregelmessig');
    assert.ok(frekvensBadge(west).includes('Uregelmessig'));
  } finally {
    delete global.escHtml;
  }
});

// ── Femårsvekst uten løpende utbytte (eierens valg 08.12.2026) ─────────────
// Samme regel som TestVekstNaarUtbyttetErStoppet. REACH fikk målet
// «Utbyttevekst» med 29,5 % og ELK viste +18,9 % med utbyttet stoppet.
test('vekst: vises ikke når utbyttet er stoppet, på pause eller engangs (ELK, REACH)', () => {
  const reach = { sektor: 'Energitjenester', frekvens: 'Uregelmessig', utbytte_yield: 0,
    utbytte_vekst_5ar: 29.5, arsrate_kilde: 'stoppet', payout_ratio: 40, ar_med_utbytte: 4 };
  for (const kilde of ['stoppet', 'pause', 'kun_engangs']) {
    assert.equal(vekst5arVist({ ...reach, arsrate_kilde: kilde }), 0, kilde);
    assert.equal(vekstTekst({ ...reach, arsrate_kilde: kilde }), '—', kilde);
  }
  assert.ok(!beregnMal(reach).includes('vekst'));
  const aktiv = { ...reach, arsrate_kilde: 'betalt_12m', utbytte_yield: 9.2 };
  assert.equal(vekst5arVist(aktiv), 29.5);
  assert.equal(vekstTekst(aktiv, ' p.a.'), '+29,5\u00a0% p.a.');
  assert.ok(beregnMal(aktiv).includes('vekst'));
});

// ── Verktøy → Annonsert følger rangeringsregelen (vedlikeholdet 2026-12-08) ─
test('annonsertTopp: AKAST og STST står ikke i lista', () => {
  const alle = [
    { ticker: 'AKAST', utbytte_yield: 45.1, utenfor_rangering: { grunn: 'salgsproveny' } },
    { ticker: 'STST', utbytte_yield: 12.1, hendelse: { type: 'avvikling', tekst: 'x' } },
    { ticker: 'OET', utbytte_yield: 19.34 },
    { ticker: 'DNB', utbytte_yield: 6.2 },
    { ticker: 'NULL', utbytte_yield: 0 },
  ];
  assert.deepEqual(annonsertTopp(alle).map(a => a.ticker), ['OET', 'DNB']);
});

// ── Årstallet i «Siste utbytte» står på egen linje (vedlikeholdet 2026-12-08) ─
test('sisteUtbytteKort: året kuttes ikke av truncate', () => {
  global.escHtml = x => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const elk = { siste_utbytte: 0.2991, valuta: 'NOK', utbytteaar: [2023, 2025], utbytte_12m: 0 };
  const html = sisteUtbytteKort(elk);
  const avkuttet = html.match(/<p class="[^"]*truncate[^"]*">([^<]*)<\/p>/)[1];
  assert.equal(avkuttet, '0,2991 NOK');
  assert.ok(html.includes('sist betalt i 2025'), html);
  const fersk = sisteUtbytteKort({ ...elk, utbytte_12m: 0.3 });
  assert.ok(!fersk.includes('sist betalt'), fersk);
  assert.ok(sisteUtbytteKort({}).includes('—'));
  delete global.escHtml;
});

test('utbytteKutt: årets kutt hos en årlig betaler som har betalt (JIN, tallkontrollen 2026-12-21)', () => {
  const a = { frekvens: 'Årlig', historiske_utbytter: [
    { ar: 2024, utbytte: 0.40 }, { ar: 2025, utbytte: 0.30 }, { ar: 2026, utbytte: 0.18 }] };
  const kutt = utbytteKutt(a, new Date(2026, 11, 21));
  assert.equal(kutt[kutt.length - 1][1].ar, 2026);
  // Med en ex-dato igjen i år kan mer komme, og året er fortsatt «hittil».
  assert.equal(utbytteKutt({ ...a, ex_dato: '2026-12-28' }, new Date(2026, 11, 21)).length, 1);
});

// ── Service Worker: omlasting bare når en ny versjon tar over ────────────────

async function _swOmlastinger(kontroller, antallBytter) {
  const foer = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  let lytter = null, omlastinger = 0;
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { serviceWorker: {
    controller: kontroller,
    register: async () => {},
    addEventListener: (_, f) => { lytter = f; },
  } } });
  global.window.location = { reload: () => { omlastinger++; } };
  try {
    await initVarsler();
    for (let i = 0; i < antallBytter; i++) lytter();
  } finally {
    if (foer) Object.defineProperty(globalThis, 'navigator', foer); else delete globalThis.navigator;
    delete global.window.location;
  }
  return omlastinger;
}

test('initVarsler: første besøk laster ikke appen på nytt', async () => {
  assert.equal(await _swOmlastinger(null, 1), 0);
});

test('initVarsler: en ny versjon laster appen på nytt én gang', async () => {
  assert.equal(await _swOmlastinger({}, 2), 1);
  assert.equal(await _swOmlastinger(null, 2), 1);
});

// ── Delt lenke: kurs og endring hører sammen ─────────────────────────────────

test('oppdaterModalEndring: samme kurs bytter bare endringen', () => {
  const el = { dataset: { ticker: 'EQNR', pris: '381.9' }, innerHTML: '' };
  const foer = global.document.getElementById;
  global.document.getElementById = id => {
    if (id === 'modal-endring') return el;
    throw new Error('tegnet på nytt: ' + id);
  };
  const a = { ticker: 'EQNR', pris: 381.9, endring_krs: -5.9, endring_pct: -1.52, kurs_dato: '2026-12-22' };
  global.window.alleAksjer = [a];
  const escFoer = global.escHtml;
  global.escHtml = s => String(s);
  try {
    oppdaterModalEndring();
    assert.match(el.innerHTML, /5,90/);
    // Ny kurs: hele vinduet skal tegnes på nytt, ikke bare endringen.
    a.pris = 380.1;
    assert.throws(() => oppdaterModalEndring(), /tegnet på nytt: modal-overlay/);
  } finally {
    global.document.getElementById = foer;
    delete global.window.alleAksjer;
    global.escHtml = escFoer;
  }
});

test('gruppeTelling: sier fra når resten av gruppen står på en annen side', () => {
  assert.equal(gruppeTelling(1, 3), '1 av 3 aksjer');
  assert.equal(gruppeTelling(3, 3), '3 aksjer');
  assert.equal(gruppeTelling(1, 1), '1 aksje');
});

// ── Varsler: Service Worker først, Android tillater ikke konstruktøren ───────

test('visVarsel: Service Worker først, ellers konstruktøren, ellers false', async () => {
  const foer = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  const sett = v => Object.defineProperty(globalThis, 'navigator', { configurable: true, value: v });
  const vist = [];
  const android = function () { throw new TypeError('Illegal constructor'); };
  const reg = { active: {}, showNotification: async t => { vist.push('sw ' + t); } };
  try {
    global.Notification = android;
    sett({ serviceWorker: { getRegistration: async () => reg } });
    assert.equal(await visVarsel('A', {}), true);
    sett({ serviceWorker: { getRegistration: async () => undefined } });
    assert.equal(await visVarsel('B', {}), false);
    global.Notification = function (t) { vist.push('direkte ' + t); };
    assert.equal(await visVarsel('C', {}), true);
    sett({});
    assert.equal(await visVarsel('D', {}), true);
    assert.deepEqual(vist, ['sw A', 'direkte C', 'direkte D']);
  } finally {
    delete global.Notification;
    if (foer) Object.defineProperty(globalThis, 'navigator', foer); else delete globalThis.navigator;
  }
});

test('nesteFokus: Tab blir i vinduet og går rundt i begge retninger', () => {
  const [a, b, c] = ['a', 'b', 'c'];
  assert.equal(nesteFokus([a, b, c], c, false), a);
  assert.equal(nesteFokus([a, b, c], a, true), c);
  assert.equal(nesteFokus([a, b, c], a, false), null);      // nettleseren tar det
  assert.equal(nesteFokus([a, b, c], 'bak vinduet', false), a);
  assert.equal(nesteFokus([a, b, c], 'bak vinduet', true), c);
  assert.equal(nesteFokus([], a, false), null);
});

test('utbyttePerioder: år før snitt_fra_aar gir ingen direkteavkastning', () => {
  const hunt = { pris: 30.9, utbytte_12m: 4.03, utbytte_forste_ar: 2021,
    utbytte_per_ar: { 2021: 26.5247, 2022: 26.5247, 2023: 40.8481, 2024: 0, 2025: 0.3 } };
  assert.ok(utbyttePerioder(hunt).find(r => r.periode === '5').yield > 60);
  const r = Object.fromEntries(utbyttePerioder({ ...hunt, snitt_fra_aar: 2024 }).map(x => [x.periode, x.yield]));
  assert.deepEqual([r['3'], r['4'], r['5']], [null, null, null]);
  assert.ok(r['12m'] > 13 && r['1'] > 0 && r['2'] > 0);
});

// Eieren 24.12.2026: med egen portefølje toppet STST (under avvikling) kortet
// «Høyeste yield», mens resten av appen holdt den utenfor.
test('hoyestYieldKort: aksjer på vei ut topper ikke kortet for egne aksjer', () => {
  const { hoyestYieldKort } = require('../assets/ui.js');
  const stst = { ticker: 'STST', navn: 'Stainless Tankers ASA', utbytte_yield: 11.46, hendelse: { type: 'avvikling', tekst: 'Selger flåten.' } };
  const akast = { ticker: 'AKAST', navn: 'Akastor ASA', utbytte_yield: 42.21, utenfor_rangering: 'salgsproveny' };
  const dnb = { ticker: 'DNB', navn: 'DNB Bank ASA', utbytte_yield: 5.6 };
  const nod = { ticker: 'NOD', navn: 'Nordic Semiconductor ASA', utbytte_yield: 0 };
  assert.deepEqual(hoyestYieldKort([stst, akast, dnb, nod]), { verdi: '5,60\u00a0%', tekst: 'DNB · DNB Bank ASA' });
  // Bare slike aksjer: streken får en grunn, ikke «Legg til aksjer».
  assert.deepEqual(hoyestYieldKort([stst, akast]), { verdi: '—', tekst: 'STST: avvikles, AKAST: utdeling fra salg' });
  assert.deepEqual(hoyestYieldKort([nod]), { verdi: '—', tekst: 'Ingen med utbytte nå' });
  assert.deepEqual(hoyestYieldKort([]), { verdi: '—', tekst: 'Legg til aksjer' });
});

test('besteYieldTekst: Porteføljeprofil viser samme aksje som kortet', () => {
  const { besteYieldTekst, hoyestYieldKort } = require('../assets/ui.js');
  const stst = { ticker: 'STST', navn: 'Stainless Tankers ASA', utbytte_yield: 11.46, hendelse: { type: 'avvikling', tekst: 'Selger flåten.' } };
  const dnb = { ticker: 'DNB', navn: 'DNB Bank ASA', utbytte_yield: 5.6 };
  assert.equal(besteYieldTekst([stst, dnb]), 'DNB — 5,60\u00a0%');
  assert.ok(hoyestYieldKort([stst, dnb]).tekst.startsWith('DNB'));
  assert.equal(besteYieldTekst([stst]), 'STST: avvikles');
});

test('QR-import: forhåndsvisningen kommer uten en liste over ukjente aksjer', () => {
  // QR-lenken sender bare to lister. Fram til 26.12.2026 stoppet importen på
  // «ukjent.length», så en QR-kode ga aldri noe vindu.
  const { visImportPreview } = require('../assets/ui.js');
  const noder = {};
  const lag = () => ({ klasser: new Set(['hidden']), classList: { add(k) { this.eier.klasser.add(k); }, remove(k) { this.eier.klasser.delete(k); } }, scrollIntoView() {} });
  const gammelt = { d: global.document, w: global.window, p: global.hentPortefoljer, i: global.hentAktivPFId, e: global.escHtml };
  global.window = global.window || {};
  global.document = { getElementById(id) { const n = noder[id] = noder[id] || lag(); n.classList.eier = n; return n; } };
  global.hentPortefoljer = () => ({ default: { navn: 'Min portefølje' } });
  global.hentAktivPFId = () => 'default';
  global.escHtml = s => String(s);
  try {
    visImportPreview([{ ticker: 'EQNR', antall: 100 }], []);
    assert.match(noder['pf-importer-innhold'].innerHTML, /EQNR[\s\S]*100 aksjer/);
    assert.equal(noder['pf-importer-preview'].klasser.has('hidden'), false);
  } finally {
    global.document = gammelt.d; global.window = gammelt.w; global.hentPortefoljer = gammelt.p; global.hentAktivPFId = gammelt.i; global.escHtml = gammelt.e;
  }
});
