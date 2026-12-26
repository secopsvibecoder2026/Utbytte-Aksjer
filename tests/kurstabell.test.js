'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { kursTall, kursPst, nyKurs, kurstidTekst } = require('../assets/kurstabell.js');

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

test('de engelske listene får engelske tall og klokkeslett', () => {
  assert.strictEqual(kursTall(1234.5, 2, true), '1,234.50');
  assert.strictEqual(kursTall(390.7, 2, true), '390.70');
  assert.strictEqual(kursPst(-0.9632, true), '−0.96%');
  const naa = new Date('2026-12-23T15:00:00Z');
  assert.strictEqual(kurstidTekst('2026-12-23T14:07:00Z', naa, true), 'Prices updated 15:07 Oslo time. ');
  assert.strictEqual(kurstidTekst('2026-12-22T14:07:00Z', naa, true), 'Prices updated 22 Dec, 15:07 Oslo time. ');
  assert.strictEqual(kurstidTekst('2026-12-23T14:07:00Z', naa, false), 'Kursene er oppdatert kl. 15.07. ');
});
