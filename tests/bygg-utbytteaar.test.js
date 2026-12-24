'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { BY_MAKS, byLesUtvalg, byMaaneder, byOppsummering, byForslag, byFraAppen } = require('../assets/bygg-utbytteaar.js');

const data = [
  ['EQNR', 'Equinor', 'Energi', [2, 5, 8, 11], 25],
  ['DNB', 'DNB Bank', 'Finans', [4], 6],
  ['TEL', 'Telenor', 'Telekommunikasjon', [5, 10], 24],
  ['HSHP', 'Himalaya Shipping', 'Shipping', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], 3],
  ['PROT', 'Protector', 'Finans', [2, 7], 6],
];
const kjente = new Set(data.map(r => r[0]));

test('lenken leses: kjente tickere, hver av dem én gang', () => {
  assert.deepStrictEqual(byLesUtvalg('#dnb,EQNR,DNB,FINNESIKKE,<img>', kjente), ['DNB', 'EQNR']);
  assert.deepStrictEqual(byLesUtvalg('#DNB%2CEQNR', kjente), ['DNB', 'EQNR']);
  assert.deepStrictEqual(byLesUtvalg('', kjente), []);
  assert.deepStrictEqual(byLesUtvalg(null, kjente), []);
  const mange = Array.from({ length: 40 }, (_, i) => 'T' + i);
  assert.strictEqual(byLesUtvalg(mange.join(','), new Set(mange)).length, BY_MAKS);
});

test('båndet teller hvor mange selskaper som går ex hver måned', () => {
  assert.deepStrictEqual(byMaaneder(data.slice(0, 3)), [0, 1, 0, 1, 2, 0, 0, 1, 0, 1, 1, 0]);
  assert.deepStrictEqual(byMaaneder([]), Array(12).fill(0));
});

test('tomme måneder nevnes i kalenderrekkefølge', () => {
  const o = byOppsummering(byMaaneder(data.slice(0, 3)));
  assert.strictEqual(o.fylt, 6);
  assert.strictEqual(o.tekst, 'Ingen ex-dato i januar, mars, juni, juli, september og desember.');
  assert.strictEqual(byOppsummering(byMaaneder([data[3]])).tekst, 'Du har en ex-dato i alle tolv månedene.');
  assert.strictEqual(byOppsummering(byMaaneder([])).tekst, 'Legg til en aksje for å begynne.');
});

test('listen for en tom måned har lengst utbytterekke først og hopper over de valgte', () => {
  assert.deepStrictEqual(byForslag(data, ['TEL'], 2).map(r => r[0]), ['EQNR', 'PROT', 'HSHP']);
  assert.deepStrictEqual(byForslag(data, [], 7).map(r => r[0]), ['PROT', 'HSHP']);
});

test('porteføljen i appen går foran favorittene', () => {
  const lager = v => ({ getItem: n => (v[n] === undefined ? null : v[n]) });
  const pf = JSON.stringify({ default: { beholdning: { DNB: 10, TEL: 0, UKJENT: 5 } } });
  assert.deepStrictEqual(byFraAppen(lager({ pf_portefoljer: pf, fav_aksjer: '["EQNR"]' }), kjente), ['DNB']);
  assert.deepStrictEqual(byFraAppen(lager({ fav_aksjer: '["EQNR","TEL"]' }), kjente), ['EQNR', 'TEL']);
  assert.deepStrictEqual(byFraAppen(lager({ pf_portefoljer: 'null', fav_aksjer: '{ugyldig' }), kjente), []);
});
