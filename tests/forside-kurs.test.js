'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { kursTall, kursPst, nyKurs } = require('../assets/forside-kurs.js');

test('kursTall og kursPst skriver desimalkomma, ekte minus og hardt mellomrom', () => {
  assert.strictEqual(kursTall(390.7, 2), '390,70');
  assert.strictEqual(kursPst(-0.9632), '−0,96 %');
  assert.strictEqual(kursPst(1.5), '+1,50 %');
  assert.strictEqual(kursPst(0), '0,00 %');
});

test('nyKurs bytter bare til en nyere kurs', () => {
  const rad = { kd: '2026-12-04', p: 390.7, r: 15.41 };
  // Samme børsdag og samme kurs: ingenting å bytte.
  assert.strictEqual(nyKurs(rad, { pris: 390.7, dato: '2026-12-04', endring_pct: -0.96 }), null);
  // Eldre børsdag skrives aldri over en nyere.
  assert.strictEqual(nyKurs(rad, { pris: 380, dato: '2026-12-03', endring_pct: 1 }), null);
  assert.strictEqual(nyKurs(rad, null), null);
  // Nyere dag: ny kurs, endring fra priser.json, yield regnet fra årsraten.
  const ny = nyKurs(rad, { pris: 400, dato: '2026-12-07', endring_pct: 2.38 });
  assert.strictEqual(ny.pris, 400);
  assert.strictEqual(ny.endring, 2.38);
  assert.ok(Math.abs(ny.yield - 3.8525) < 1e-9);
  // Samme dag, senere kurs.
  assert.strictEqual(nyKurs(rad, { pris: 392, dato: '2026-12-04', endring_pct: -0.6 }).pris, 392);
});

test('nyKurs uten kjent endring eller årsrate', () => {
  const ny = nyKurs({ kd: '2026-12-04', p: 100, r: 0 }, { pris: 101, dato: '2026-12-05' });
  assert.strictEqual(ny.endring, null);
  assert.strictEqual(ny.yield, null);
});
