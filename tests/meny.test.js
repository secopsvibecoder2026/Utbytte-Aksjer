'use strict';
// En tabell uten lenker kunne ikke rulles sideveis med tastaturet. Den får fokus
// og et navn når den er bredere enn plassen (sak 14 i revisjonen, 26.12.2026).
const { test } = require('node:test');
const assert = require('node:assert/strict');

global.document = undefined;
const { navnPaaTabell } = require('../assets/meny.js');

const el = (tagName, tekst = '', o = {}) => ({ tagName, textContent: tekst, previousElementSibling: null, parentElement: null,
  getAttribute: () => o.label || null, querySelector: () => (o.caption ? { textContent: o.caption } : null) });

test('navnet kommer fra tabellen selv når den har et', () => {
  assert.equal(navnPaaTabell(el('TABLE', '', { label: 'Ex-datoer' }), false), 'Ex-datoer, kan rulles sideveis');
  assert.equal(navnPaaTabell(el('TABLE', '', { caption: ' Ex-\n datoer ' }), true), 'Ex- datoer, scrolls sideways');
});

test('ellers fra nærmeste overskrift over, og til slutt et vanlig ord', () => {
  global.document = { body: {} };
  const tabell = el('TABLE'), ramme = el('DIV'), seksjon = el('SECTION'), p = el('P', 'tekst'), h2 = el('H2', 'Nøkkeltall');
  tabell.parentElement = ramme; ramme.parentElement = seksjon; ramme.previousElementSibling = p; p.previousElementSibling = h2;
  assert.equal(navnPaaTabell(tabell, false), 'Nøkkeltall, kan rulles sideveis');
  assert.equal(navnPaaTabell(el('TABLE'), false), 'Tabell, kan rulles sideveis');
});
