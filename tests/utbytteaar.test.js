'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { utbytteaarNaa, manglendeUtbetalinger, beregnUtbytteaar, utbytteaarKort, motFjoraaretTekst } = require('../assets/utbytteaar.js');
global.localStorage = { getItem: () => null, setItem: () => {} };
global.window = global.window || {};
const { beregnKostbasis, medBeregnetUtbytte } = require('../assets/portefolje.js');

const aksjer = [
  { ticker: 'AAA', navn: 'Alfa ASA', utbetalinger: [['2025-05-10', 2], ['2026-05-08', 3], ['2026-11-06', 1]] },
  { ticker: 'BBB', navn: 'Beta ASA', utbetalinger: [['2025-04-10', 5], ['2026-04-10', 4]] },
];
const kjop = (dato, antall) => ({ id: dato, dato, type: 'kjøp', antall, kurs: 10 });
const IDAG = '2026-12-23';

test('sesongen: 20. desember til 31. januar', () => {
  assert.strictEqual(utbytteaarNaa(new Date(2026, 11, 19)), null);
  assert.strictEqual(utbytteaarNaa(new Date(2026, 11, 20)), 2026);
  assert.strictEqual(utbytteaarNaa(new Date(2027, 0, 31)), 2026);
  assert.strictEqual(utbytteaarNaa(new Date(2027, 1, 1)), null);
});

test('året regnes av samme transaksjoner som porteføljen', () => {
  const tx = medBeregnetUtbytte({ AAA: [kjop('2024-01-02', 100)], BBB: [kjop('2024-01-02', 50)] }, aksjer, IDAG);
  const d = beregnUtbytteaar(tx, aksjer, 2026);
  assert.strictEqual(d.sum, 300 + 100 + 200);
  assert.strictEqual(d.antall, 3);
  assert.strictEqual(d.beste, 4);
  assert.strictEqual(d.mndMedUtbytte, 3);
  assert.deepStrictEqual(d.betalere.map(b => b.ticker), ['AAA', 'BBB']);
  assert.strictEqual(d.fjor, 450);
  assert.ok(Math.abs(d.endring - (600 / 450 - 1) * 100) < 1e-9);
  assert.deepStrictEqual(d.mot, { mer: 1, mindre: 1, likt: 0, antall: 2 });
});

test('ingen prosent mot fjoråret når porteføljen begynte i fjor', () => {
  const tx = medBeregnetUtbytte({ AAA: [kjop('2025-03-01', 100)] }, aksjer, IDAG);
  const d = beregnUtbytteaar(tx, aksjer, 2026);
  assert.strictEqual(d.fjor, 200);
  assert.strictEqual(d.endring, null);
});

test('importert i november: utbetalingene før kjøpsdatoen finnes, og tas bare med på forespørsel', () => {
  const tx = { AAA: [kjop('2026-11-20', 100)] };
  const mangler = manglendeUtbetalinger(tx, { AAA: 100 }, aksjer, 2026, IDAG, beregnKostbasis);
  assert.deepStrictEqual(mangler.map(m => m.dato), ['2026-05-08', '2026-11-06']);
  assert.strictEqual(beregnUtbytteaar(medBeregnetUtbytte(tx, aksjer, IDAG), aksjer, 2026).sum, 0);
  const d = beregnUtbytteaar(medBeregnetUtbytte(tx, aksjer, IDAG), aksjer, 2026, mangler);
  assert.strictEqual(d.sum, 400);
  assert.strictEqual(d.endring, null);
});

test('beholdning uten kjøp bruker dagens antall, og et registrert utbytte telles ikke to ganger', () => {
  const uten = manglendeUtbetalinger({}, { BBB: 10 }, aksjer, 2026, IDAG, beregnKostbasis);
  assert.deepStrictEqual(uten.map(m => m.antall), [10]);
  const tx = { AAA: [kjop('2026-11-20', 100), { dato: '2026-05-20', type: 'utbytte', antall: 100, kurs: 3 }] };
  assert.deepStrictEqual(manglendeUtbetalinger(tx, { AAA: 100 }, aksjer, 2026, IDAG, beregnKostbasis).map(m => m.dato), ['2026-11-06']);
  assert.deepStrictEqual(manglendeUtbetalinger({}, { AAA: 0 }, aksjer, 2026, IDAG, beregnKostbasis), []);
});

test('ingen kort viser kroner før brukeren ber om det', () => {
  const tx = medBeregnetUtbytte({ AAA: [kjop('2024-01-02', 100)], BBB: [kjop('2024-01-02', 50)] }, aksjer, IDAG);
  const d = beregnUtbytteaar(tx, aksjer, 2026);
  const tekst = vis => utbytteaarKort(d, vis, IDAG).map(k => [k.stort, ...k.tekst].join(' ')).join(' ');
  assert.ok(!/\bkr\b/.test(tekst(false)));
  assert.match(tekst(true), /600\u00a0kr/);
  assert.deepStrictEqual(utbytteaarKort(d, false, IDAG).map(k => k.type), ['sum', 'maaned', 'betaler', 'endring', 'bilde']);
  assert.match(tekst(false), /Året er ikke over ennå/);
  assert.ok(!/ikke over/.test(utbytteaarKort(d, false, '2027-01-03')[0].tekst.join(' ')));
});

test('uten sammenligning faller kortet mot fjoråret bort', () => {
  const nye = [{ ticker: 'CCC', navn: 'C', utbetalinger: [['2026-03-02', 1]] }];
  const d = beregnUtbytteaar(medBeregnetUtbytte({ CCC: [kjop('2026-01-05', 10)] }, nye, IDAG), nye, 2026);
  const kort = utbytteaarKort(d, false, IDAG);
  assert.deepStrictEqual(kort.map(k => k.type), ['sum', 'maaned', 'betaler', 'bilde']);
  assert.strictEqual(kort[0].stort, '1\u00a0utbetaling');
  assert.match(kort[2].tekst[0], /Alt utbyttet ditt kom fra C\./);
});

test('teksten om selskapene', () => {
  const t = (mer, mindre, likt) => motFjoraaretTekst({ mer, mindre, likt, antall: mer + mindre + likt }, 2026);
  assert.strictEqual(t(5, 2, 1), 'Av 8\u00a0selskaper som betalte begge årene: 5 betalte mer per aksje enn i 2025, 2 mindre og 1 det samme.');
  assert.match(t(0, 0, 1), /1 betalte det samme per aksje som i 2025\.$/);
  assert.match(t(0, 2, 0), /2 betalte mindre per aksje enn i 2025\.$/);
});

test('en utbetaling delt i utbytte og kapital telles én gang', () => {
  const tx = { BBB: [kjop('2024-01-02', 100),
    { type: 'utbytte', dato: '2026-04-10', antall: 100, kurs: 1 },
    { type: 'kapital', dato: '2026-04-10', antall: 100, kurs: 3 }] };
  const d = beregnUtbytteaar(tx, aksjer, 2026);
  assert.strictEqual(d.antall, 1);
  assert.strictEqual(d.antallMnd[3], 1);
  assert.strictEqual(d.sum, 400);
  assert.strictEqual(d.kapital, 300);
});
