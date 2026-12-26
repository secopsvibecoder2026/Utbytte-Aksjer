'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { huslanBeregn, huslanGrense } = require('../assets/huslan.js');

const les = (...sti) => fs.readFileSync(path.join(__dirname, '..', ...sti), 'utf8');
const SIDE = les('verktoy', 'huslan-vs-investering', 'index.html');
const inn = (rentePct, avkPct = 8, berAr = 10) => ({ restgjeld: 3e6, rentePct, lopetid: 25, ekstra: 5000, avkPct, berAr });

test('standardtallene gir 45 347 kroner i fordel til investering', () => {
  assert.equal(Math.round(huslanBeregn(inn(5.5)).fordelInvestering), 45347);
  assert.equal(Math.round(huslanBeregn(inn(7)).fordelInvestering), -7604);
});

test('på grensen går de to likt, og svaret snur der', () => {
  // Til 26.12.2026 sto det 6,38 % som grense, mens investering vant på 6,4 %.
  for (const [avk, aar] of [[8, 10], [6, 10], [8, 5], [10, 15]]) {
    const g = huslanGrense(inn(5, avk, aar));
    assert.ok(Math.abs(huslanBeregn(inn(g, avk, aar)).fordelInvestering) < 1);
    assert.ok(huslanBeregn(inn(g - 0.05, avk, aar)).fordelInvestering > 0);
    assert.ok(huslanBeregn(inn(g + 0.05, avk, aar)).fordelInvestering < 0);
  }
  assert.equal(huslanGrense(inn(5, 200)), null);
});

test('renten 0 % og et lån som blir ferdig før tiden', () => {
  assert.equal(huslanBeregn(inn(0)).spartRente, 0);
  assert.ok(huslanBeregn(inn(5.5, 8, 20)).maanederSpart > 0);
  assert.equal(huslanBeregn(inn(5.5, 8, 10)).maanederSpart, 0);
});

test('hvert tall i teksten er det kalkulatoren gir', () => {
  const kr = v => Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+$)/g, '&nbsp;');
  const p = (v, d) => v.toFixed(d).replace('.', ',') + '&nbsp;%';
  const tall = [...SIDE.matchAll(/<span data-hl="([^"]+)" data-felt="(\w+)">([^<]*)<\/span>/g)];
  assert.ok(tall.length >= 7, 'fant bare ' + tall.length);
  for (const [, nokkel, felt, vist] of tall) {
    const i = inn(...nokkel.split(',').map(Number)), r = huslanBeregn(i);
    const ventet = { fordel: kr(r.fordelInvestering), grense: p(huslanGrense(i), 1), effRente: p(r.effRente, 2), effAvk: p(r.effAvkastning, 2) }[felt];
    assert.equal(vist, ventet, nokkel + ' ' + felt);
  }
});

test('siden og appen bruker samme fil, og ingen av dem regner selv', () => {
  for (const s of [SIDE, les('app', 'index.html')]) assert.match(s, /<script src="\/assets\/huslan\.js"><\/script>/);
  assert.match(les('assets', 'ui.js'), /huslanBeregn\(/);
  assert.doesNotMatch(SIDE, /Math\.pow|selskapsskatt|120.130/);
});
