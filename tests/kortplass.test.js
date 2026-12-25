'use strict';
const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { KORT_PLASS } = require('../assets/ui.js');

const APP = fs.readFileSync(path.join(__dirname, '../app/index.html'), 'utf8');
const HODE = APP.slice(0, APP.indexOf('</head>'));

// Kjører skriptet i <head> slik nettleseren gjør, og gir stilen det lager.
function reservert(lagret, bredde = 390) {
  const skript = [...HODE.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).find(s => s.includes('kort_plass'));
  assert.ok(skript, 'skriptet som holder av plassen, står ikke i <head>');
  let stil = null;
  vm.runInNewContext(skript, {
    innerWidth: bredde,
    localStorage: { getItem: n => (n === 'kort_plass' ? lagret : null) },
    document: { createElement: () => ({}), head: { appendChild: s => { stil = s; } } },
  });
  return stil && stil.textContent;
}
const lagre = (h, bredde = 390) => JSON.stringify({ bredde, h });

test('appen holder av plass til kortene før dataene er lest', () => {
  const css = reservert(lagre({ 'nytt-siden-sist': 124, 'utbytteaar-kort': 89, tallkort: 194, 'sparemaal-bar-wrapper': 0 }));
  assert.match(css, /#nytt-siden-sist\{min-height:124px;display:block\}/);
  assert.match(css, /#utbytteaar-kort\{min-height:89px;display:block\}/);
  // Tallkortene er et rutenett og må ikke bli en blokk.
  assert.match(css, /#tallkort\{min-height:194px\}/);
  // Et kort som ikke ble vist sist, får ingen plass.
  assert.ok(!css.includes('sparemaal'));
});

test('uten et mål for denne bredden holdes ingenting av', () => {
  assert.strictEqual(reservert(null), null);
  assert.strictEqual(reservert('ikke json'), null);
  assert.strictEqual(reservert(lagre({ tallkort: 194 }, 768)), null);
  // Det som ligger lagret, skrives aldri rått inn i stilen.
  assert.strictEqual(reservert(lagre({ 'x{}body': 9, tallkort: '1px}body{color:red' })) || '', '');
});

test('kortene som måles, finnes i toppen av appen', () => {
  const topp = APP.slice(APP.indexOf('id="oversikt-topp"'), APP.indexOf('/oversikt-topp'));
  KORT_PLASS.forEach(id => assert.ok(topp.includes(`id="${id}"`), id));
});

test('«til toppen»-knappen er skjult til leseren har rullet', () => {
  const knapp = APP.match(/<button id="tilbake-topp"[\s\S]*?>/)[0];
  assert.match(knapp, /class="hidden /);
});
