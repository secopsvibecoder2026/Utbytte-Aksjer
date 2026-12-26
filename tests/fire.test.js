'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { fireBeregn } = require('../assets/fire.js');

const les = (...sti) => fs.readFileSync(path.join(__dirname, '..', ...sti), 'utf8');
const SIDE = les('verktoy', 'fire-kalkulator', 'index.html');
const GRUNN = { maaned: 20000, yieldPct: 5, portefolje: 0, sparing: 5000 };

test('kapitalen er lik på begge kontoer, men vanlig konto bruker lengre tid', () => {
  // Til 26.12.2026 ga ASK og vanlig konto nøyaktig samme svar.
  const ask = fireBeregn({ ...GRUNN, konto: 'ask' });
  const vanlig = fireBeregn({ ...GRUNN, konto: 'vanlig' });
  const ingen = fireBeregn({ ...GRUNN, konto: 'ingen' });
  assert.equal(Math.round(ask.kapital), 7722008);
  assert.equal(vanlig.kapital, ask.kapital);
  assert.deepEqual([ingen.aar, ask.aar, vanlig.aar], [33, 42, 53]);
});

test('lavere yield gir lengre tid, aldri kortere', () => {
  const aar = y => fireBeregn({ ...GRUNN, yieldPct: y }).aar;
  assert.ok(aar(3) > aar(4) && aar(4) > aar(5) && aar(5) > aar(7));
});

test('grenser: i mål, ingen sparing og null yield', () => {
  assert.equal(fireBeregn({ ...GRUNN, portefolje: 8e6 }).aar, 0);
  assert.equal(fireBeregn({ ...GRUNN, sparing: 0 }).aar, null);
  assert.equal(fireBeregn({ ...GRUNN, yieldPct: 0 }).aar, null);
});

test('hvert tall i teksten er det kalkulatoren gir', () => {
  const felt = {
    aar: r => String(r.aar), halvveis: r => String(r.halvveis),
    mill: r => (r.kapital / 1e6).toFixed(2).replace('.', ','),
    brutto: r => Math.round(r.brutto).toString().replace(/\B(?=(\d{3})+$)/g, '&nbsp;'),
  };
  const tall = [...SIDE.matchAll(/<span data-fire="([^"]+)" data-felt="(\w+)">([^<]*)<\/span>/g)];
  assert.ok(tall.length >= 15, 'fant bare ' + tall.length);
  for (const [, inn, navn, vist] of tall) {
    const [maaned, yieldPct, portefolje, sparing] = inn.split(',').map(Number);
    const r = fireBeregn({ maaned, yieldPct, portefolje, sparing, konto: inn.split(',')[4] });
    assert.equal(vist, felt[navn](r), inn + ' ' + navn);
  }
});

test('siden og appen bruker samme fil, og ingen av dem regner selv', () => {
  for (const s of [SIDE, les('app', 'index.html')]) assert.match(s, /<script src="\/assets\/fire\.js"><\/script>/);
  assert.match(les('assets', 'ui.js'), /fireBeregn\(/);
  assert.doesNotMatch(SIDE, /Math\.pow/);
  assert.doesNotMatch(SIDE, /legge til 2.3 prosentpoeng|Aksjesparkonto|selskapsskatt|\(REIT\)/);
});

test('FIRE og huslån har de samme tekstene på begge språk', () => {
  const { FIRE_ORD } = require('../assets/fire.js'), { HL_ORD } = require('../assets/huslan.js');
  for (const ord of [FIRE_ORD, HL_ORD]) assert.deepStrictEqual(Object.keys(ord.nb).sort(), Object.keys(ord.en).sort());
  assert.strictEqual(FIRE_ORD.en.kr(7720000), 'NOK\u00a07.72 million');
  assert.strictEqual(HL_ORD.en.pst(-1.5, 2), '\u22121.50%');
  assert.strictEqual(FIRE_ORD.en.aar(1), '1 year');
});
