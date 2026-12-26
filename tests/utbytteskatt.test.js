'use strict';
const test = require('node:test');
const assert = require('node:assert');
const {
  US_RENTER, US_SATS, usRente, usSkatteaar, usKanFlyttes, usBeregn, usRader, usKursVed, usKr, usPst, usDato, usStartaar,
} = require('../assets/utbytteskatt.js');

global.localStorage = { getItem: () => null, setItem: () => {}, removeItem: () => {} };
const { SKJERMINGSRENTER, skjermingsrenteFor } = require('../assets/storage.js');

const naer = (a, b, slingring = 0.005) => assert.ok(Math.abs(a - b) <= slingring, `${a} er ikke ${b}`);

test('satsene er de samme som i appen', () => {
  for (const [aar, sats] of Object.entries(US_RENTER)) assert.strictEqual(SKJERMINGSRENTER[aar], sats, aar);
  const siste = o => Math.max(...Object.keys(o).map(Number));
  assert.strictEqual(siste(US_RENTER), siste(SKJERMINGSRENTER), 'ny sats må legges inn begge steder');
  const uten = siste(US_RENTER) + 1;
  assert.strictEqual(usRente(uten).fastsatt, false);
  assert.strictEqual(usRente(uten).sats, skjermingsrenteFor(uten).sats);
  naer(US_SATS, 0.3784, 1e-9);
});

test('Skatteetatens eksempel 1 og 3 for 2025: 7,64 kr skjerming og 72 kr skattepliktig', () => {
  // 200 aksjer à 100 kr kjøpt i 2024, ingen utbytte i 2024, 8 kr i mai 2025.
  const [y24, y25] = usBeregn({ kurs: 100, kjopsaar: 2024, tilAar: 2025, betalt: [{ belop: 8, kapital: 0, aar: 2025 }] });
  naer(y24.aarets, 3.9);
  naer(y24.ubrukt, 3.9);
  naer(y25.fraFor, 3.9);
  naer(y25.grunnlag, 103.9);
  naer(y25.aarets, 3.74);
  naer(y25.samlet, 7.64);
  naer(y25.brukt, 7.64);
  naer(y25.ubrukt, 0);
  assert.strictEqual(Math.round(y25.skattbart * 200), 72);
});

test('eksempel 1 i artikkelen om utbytte og skatt: 555,34 kr for 2025', () => {
  const [y24, y25] = usBeregn({
    kurs: 1000, kjopsaar: 2024, tilAar: 2025,
    betalt: [{ belop: 30, kapital: 0, aar: 2024 }, { belop: 60, kapital: 0, aar: 2025 }],
  });
  naer(y24.skatt, 0);
  naer(y24.ubrukt * 100, 900);
  naer(y25.skatt * 100, 555.34);
});

test('tilbakebetalt kapital skattlegges ikke, men trekker ned inngangsverdien', () => {
  // Atea i 2026: 200 aksjer for 26 000 kr, 2 × 3,75 kr i tilbakebetalt kapital.
  const [r] = usBeregn({
    kurs: 130, kjopsaar: 2026, tilAar: 2026,
    betalt: [{ belop: 3.75, kapital: 1, aar: 2026 }, { belop: 3.75, kapital: 1, aar: 2026 }],
  });
  naer(r.skatt, 0);
  naer(r.utbytte, 0);
  naer(r.kapital * 200, 1500);
  naer(r.inngang * 200, 24500);
  naer(r.grunnlag * 200, 24500);
});

test('kapital over inngangsverdien gir aldri negativ skjerming', () => {
  const [r] = usBeregn({ kurs: 10, kjopsaar: 2025, tilAar: 2025, betalt: [{ belop: 12, kapital: 1, aar: 2025 }] });
  naer(r.inngang, -2);
  naer(r.aarets, 0);
  naer(r.skatt, 0);
});

test('utbyttet hører til året det er vedtatt', () => {
  assert.strictEqual(usSkatteaar('EQNR', '2026-02-16'), 2025);   // kunngjort 29.10.2025
  assert.strictEqual(usSkatteaar('EQNR', '2026-05-13'), 2026);
  assert.strictEqual(usSkatteaar('PUBLI', '2026-01-02'), 2025);
  assert.strictEqual(usSkatteaar('AKRBP', '2026-02-16'), 2026);  // kunngjort 11.02.2026
  assert.ok(usKanFlyttes('2026-02-16'));
  assert.ok(!usKanFlyttes('2026-03-11'));
});

test('et utbytte vedtatt året før kjøpet skattlegges i kjøpsåret', () => {
  const rader = usBeregn({ kurs: 300, kjopsaar: 2026, tilAar: 2026, betalt: [{ belop: 3.5, kapital: 0, aar: 2025 }] });
  assert.strictEqual(rader.length, 1);
  naer(rader[0].utbytte, 3.5);
});

test('kjøp før 2023 begynner i 2023 med skjermingen leseren oppgir', () => {
  const rader = usBeregn({ kurs: 100, kjopsaar: 2021, tilAar: 2024, ubrukt: 2, betalt: [] });
  assert.deepStrictEqual(rader.map(r => r.aar), [2023, 2024]);
  naer(rader[0].samlet, 2 + 102 * 0.032);
});

test('kursen hentes fra uken aksjen ble kjøpt, aldri fra før serien begynner', () => {
  const serie = [{ d: '2024-01-05', k: 215.5 }, { d: '2024-01-12', k: 216.6 }];
  assert.strictEqual(usKursVed(serie, '2024-01-08').k, 216.6);
  assert.strictEqual(usKursVed(serie, '2024-01-05').k, 215.5);
  assert.strictEqual(usKursVed(serie, '2024-02-01').k, 216.6);
  assert.strictEqual(usKursVed(serie, '2023-12-01'), null);
  assert.strictEqual(usKursVed(null, '2024-01-08'), null);
});

test('norsk tallformat', () => {
  assert.strictEqual(usKr(1234567.4), '1\u00a0234\u00a0567');
  assert.strictEqual(usKr(3.7404, 2), '3,74');
  assert.strictEqual(usKr(-2, 2), '\u22122,00');
  assert.strictEqual(usKr(-0.001, 2), '0,00');
  assert.strictEqual(usPst(0.036), '3,6\u00a0%');
  assert.strictEqual(usPst(US_SATS), '37,84\u00a0%');
  assert.strictEqual(usDato('2026-02-16'), '16. feb 2026');
});

test('fjoråret er valgt i skattesesongen', () => {
  assert.strictEqual(usStartaar('2027-03-20', 2024), 2026);
  assert.strictEqual(usStartaar('2026-12-24', 2024), 2026);
  assert.strictEqual(usStartaar('2027-03-20', 2027), 2027);
});

// ── Verktøyet i appen ───────────────────────────────────────────────────────

const lesFil = f => require('node:fs').readFileSync(require('node:path').join(__dirname, '..', f), 'utf8');

test('usRader: appen gir kalkulatoren samme data som siden har', () => {
  // Siden fylles av skattedata() i fetch_stocks.py i samme kjøring som aksjer.json.
  global.localStorage = { getItem: () => null, setItem: () => {} };
  global.window = global.window || {};
  global.kapitalAndel = a => (a.kapital_tilbake && a.kapital_tilbake.andel) || 0;
  const { _kapitalAndelFor } = require('../assets/portefolje.js');
  const side = JSON.parse(lesFil('verktoy/utbytteskatt/index.html').match(/id="us-data">(.*?)<\/script>/s)[1]);
  const app = usRader(JSON.parse(lesFil('data/aksjer.json')).aksjer, _kapitalAndelFor);
  const form = rader => Object.fromEntries(rader.map(r => [r[0], [r[2], r[3] || {}]]));
  assert.ok(app.length > 100);
  assert.deepEqual(form(app), form(side));
});

test('kalkulatoren har samme HTML på siden og i appen', () => {
  const blokk = f => lesFil(f).match(/<!--US-KALK:START-->.*?<!--US-KALK:SLUTT-->/s)[0];
  assert.equal(blokk('app/index.html'), blokk('verktoy/utbytteskatt/index.html'));
  const app = lesFil('app/index.html');
  assert.ok(app.indexOf('/assets/utbytteskatt.js') < app.indexOf('/assets/portefolje.js'));   // skatteaarFor leser regelen derfra
  assert.match(app, /data-kalk-tab="skatt"/);
});

test('de to språkene har de samme tekstene, og engelsk har engelsk tallformat', () => {
  const { US_ORD, usOrd } = require('../assets/utbytteskatt.js');
  assert.deepStrictEqual(Object.keys(US_ORD.nb).sort(), Object.keys(US_ORD.en).sort());
  assert.strictEqual(US_ORD.nb.poster.length, US_ORD.en.poster.length);
  assert.strictEqual(usOrd('en'), US_ORD.en);
  assert.strictEqual(usOrd('nb'), US_ORD.nb);
  assert.strictEqual(US_ORD.en.tall(1234.5, 2), '1,234.50');
  assert.strictEqual(US_ORD.en.kr(1234567), 'NOK\u00a01,234,567');
  assert.strictEqual(US_ORD.en.pst(0.3784), '37.84%');
  assert.strictEqual(US_ORD.en.dato('2026-05-04'), '4 May 2026');
});
