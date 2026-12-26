'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { bevGrupper, bevRad } = require('../assets/bevegelser.js');

// Samme eksempel som TestUkeOgBevegelser i test_fetch_stocks.py.
const INFO = { AAA: ['AAA', 5], BBB: ['BBB', 5], CCC: ['CCC', 5], DDD: ['DDD', 5] };
const PRISER = {
  AAA: { pris: 1434.5, endring_pct: 2.345, dato: '2026-12-04' },
  BBB: { pris: 50, endring_pct: -1.004, dato: '2026-12-04' },
  CCC: { pris: 20, endring_pct: 0.001, dato: '2026-12-04' },
  DDD: { pris: 10, endring_pct: 9.9, dato: '2026-12-03' },
  UKJENT: { pris: 10, endring_pct: 9.9, dato: '2026-12-04' },
};

test('bare den nyeste børsdagen, og uendret er det som viser 0,00', () => {
  const g = bevGrupper(PRISER, INFO);
  assert.equal(g.dag, '2026-12-04');
  assert.deepEqual(g.rader.map(b => b.t), ['AAA', 'CCC', 'BBB']);
  assert.deepEqual([g.opp.map(b => b.t), g.ned.map(b => b.t), g.uendret], [['AAA'], ['BBB'], 1]);
});

test('raden er lik den datajobben skriver', () => {
  const g = bevGrupper(PRISER, INFO);
  assert.equal(bevRad(g.ned[0]), '<tr><td><a href="/aksjer/BBB/"><span class="tett-ticker">BBB</span><span class="tett-navn">BBB</span></a></td>' +
    '<td class="tall tett-idag"><span class="tett-ned">−1,00\u00a0%</span></td><td class="tall">50,00</td>' +
    '<td class="tall tett-yield">10,00\u00a0%</td></tr>');
  assert.match(bevRad(g.opp[0]), /1\u00a0434,50/);
  assert.match(bevRad(g.rader[1]), /tett-flat">0,00/);
});

test('navn blir tekst, ikke HTML, og ukjent årsrate gir strek', () => {
  const rad = bevRad({ t: 'AAA', navn: '<img src=x>', rate: 0, pris: 10, pct: 0 });
  assert.match(rad, /&lt;img/);
  assert.match(rad, /tett-yield">–</);
});

test('raden er på engelsk på den engelske siden, og lenker til norsk når engelsk side mangler', () => {
  const { bevOrd, BEV_ORD } = require('../assets/bevegelser.js');
  const o = bevOrd('en');
  assert.deepEqual(Object.keys(BEV_ORD.nb).sort(), Object.keys(BEV_ORD.en).sort());
  const g = bevGrupper(PRISER, { ...INFO, BBB: ['BBB (Norwegian page)', 5, '/aksjer/BBB/'] });
  assert.equal(bevRad(g.opp[0], o), '<tr><td><a href="/en/stocks/AAA/"><span class="tett-ticker">AAA</span><span class="tett-navn">AAA</span></a></td>' +
    '<td class="tall tett-idag"><span class="tett-opp">+2.35%</span></td><td class="tall">1,434.50</td>' +
    '<td class="tall tett-yield">0.35%</td></tr>');
  assert.match(bevRad(g.ned[0], o), /<a href="\/aksjer\/BBB\/" hreflang="nb">/);
  assert.equal(o.under(new Date(2026, 11, 4), '14:05'), 'Change from the previous close, Friday 4 December. Updated at 14:05.');
});
