'use strict';
const { test } = require('node:test');
const assert = require('node:assert');
const { sokNorm, sokTreff, sokYield } = require('../assets/forside-sok.js');

const DATA = [
  ['EQNR', 'Equinor', 'Energi', 3.94],
  ['VAR', 'Vår Energi', 'Energi', 12.34],
  ['SB1NO', 'SpareBank 1 Sør-Norge', 'Finans', 6.1],
  ['EQVA', 'EQVA', 'Industri', 0],
  ['ODL', 'Odfjell Drilling', 'Energitjenester', 8.2],
];

test('sokNorm tåler manglende æøå', () => {
  assert.strictEqual(sokNorm('Vår Energi'), 'var energi');
  assert.strictEqual(sokNorm('Sør-Norge'), 'sor-norge');
  assert.strictEqual(sokNorm('Ærø'), 'aero');
});

test('ticker først, så navn som starter med søket, så navn som inneholder det', () => {
  assert.deepStrictEqual(sokTreff(DATA, 'eq').map(r => r[0]), ['EQNR', 'EQVA']);
  assert.deepStrictEqual(sokTreff(DATA, 'var en').map(r => r[0]), ['VAR']);
  assert.deepStrictEqual(sokTreff(DATA, 'energi').map(r => r[0]), ['VAR']);
  assert.deepStrictEqual(sokTreff(DATA, 'sor').map(r => r[0]), ['SB1NO']);
  assert.deepStrictEqual(sokTreff(DATA, 'drill').map(r => r[0]), ['ODL']);
});

test('tomt søk gir ingen treff, og maks begrenser', () => {
  assert.deepStrictEqual(sokTreff(DATA, '   '), []);
  assert.strictEqual(sokTreff(DATA, 'e', 2).length, 2);
});

test('yield med komma og hardt mellomrom, strek uten utbytte', () => {
  assert.strictEqual(sokYield(12.34), '12,3 %');
  assert.strictEqual(sokYield(0), '–');
});
