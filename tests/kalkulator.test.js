'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { kSim, kKr, kDripGevinst } = require('../assets/kalkulator.js');

test('DRIP-gevinsten regnes mot utbyttet som er tatt ut', () => {
  // 100 000 kr, 5 % yield, ingen kursvekst, 20 år: 65 330 kr, ikke 165 330 kr.
  const med = kSim(100000, 0.05, 0, 0, 20, true, 0, 0);
  const uten = kSim(100000, 0.05, 0, 0, 20, false, 0, 0);
  assert.strictEqual(Math.round(med.v), 265330);
  assert.strictEqual(Math.round(uten.v), 100000);
  assert.strictEqual(Math.round(kDripGevinst(med, uten)), 65330);
});

test('skatten trekkes fra utbyttet med satsen leseren oppgir', () => {
  const r = kSim(100000, 0.06, 0, 0, 1, false, 0.25, 0);
  assert.strictEqual(Math.round(r.totS), 1500);
  assert.strictEqual(Math.round(r.rows[0].net), 4500);
});

test('kroner på begge språk', () => {
  assert.strictEqual(kKr(1234567, 'nb'), '1\u00a0234\u00a0567\u00a0kr');
  assert.strictEqual(kKr(1234567, 'en'), 'NOK 1,234,567');
  assert.strictEqual(kKr(-500, 'nb'), '\u2212500\u00a0kr');
});
