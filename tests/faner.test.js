'use strict';
const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { FANENIVAA, faneSti, faneValg, fanerFraStart, egetSteg, naboFane } = require('../assets/faner.js');

const APP = fs.readFileSync(path.join(__dirname, '../app/index.html'), 'utf8');

// Verdiene som finnes som knapper i appen, lest av HTML-en.
function verdier(felt) {
  const attr = 'data-' + felt.replace(/[A-Z]/g, c => '-' + c.toLowerCase());
  return [...APP.matchAll(new RegExp(attr + '="([^"]+)"', 'g'))].map(m => m[1]);
}
const finnes = (nivaa, v) => verdier(FANENIVAA[nivaa].felt).includes(v);

test('adressen beskriver fanen, og startvalgene står ikke i den', () => {
  const v = fanerFraStart();
  assert.strictEqual(faneSti(v), '');
  assert.strictEqual(faneSti({ ...v, '': 'portfolio' }), 'portefolje');
  assert.strictEqual(faneSti({ ...v, '': 'portfolio', portfolio: 'statistikk' }), 'portefolje/statistikk');
  assert.strictEqual(faneSti({ ...v, '': 'portfolio', portfolio: 'statistikk', 'portfolio/statistikk': 'skatt' }),
    'portefolje/statistikk/skatt');
  // Tredje nivå trenger begge delene foran, også når den andre er startvalget.
  assert.strictEqual(faneSti({ ...v, '': 'verktoy', 'verktoy/kalkulator': 'fire' }), 'verktoy/kalkulator/fire');
});

test('hver fane i appen kan leses tilbake fra adressen sin', () => {
  let antall = 0;
  for (const [nivaa, x] of Object.entries(FANENIVAA)) {
    const alle = verdier(x.felt);
    assert.ok(alle.length > 1 && alle.includes(x.start), nivaa + ' mangler startvalget');
    for (const verdi of alle) {
      const v = fanerFraStart();
      nivaa.split('/').filter(Boolean).forEach((del, i, a) => { v[a.slice(0, i).join('/')] = del; });
      v[nivaa] = verdi;
      const tilbake = Object.fromEntries(faneValg('#' + faneSti(v), finnes));
      assert.strictEqual(tilbake[nivaa], verdi, faneSti(v));
      antall++;
    }
  }
  assert.ok(antall > 25);
});

test('en ukjent adresse gir Oversikt, og en halvkjent stopper der den er kjent', () => {
  assert.deepStrictEqual(faneValg('#tull/skatt', finnes), [['', 'oversikt'], ['oversikt', 'aksjer']]);
  assert.deepStrictEqual(faneValg('#portefolje/tull/skatt', finnes), [['', 'portfolio'], ['portfolio', 'beholdning']]);
  assert.deepStrictEqual(faneValg('', finnes), [['', 'oversikt'], ['oversikt', 'aksjer']]);
});

test('hovedfane og underfane er egne steg tilbake, kalkulatorene ikke', () => {
  assert.strictEqual(egetSteg('', 'portefolje', finnes), true);
  assert.strictEqual(egetSteg('portefolje', 'portefolje/statistikk', finnes), true);
  assert.strictEqual(egetSteg('portefolje/statistikk', 'portefolje/statistikk/skatt', finnes), false);
  // «verktoy» og «verktoy/kalkulator/fire» er samme underfane.
  assert.strictEqual(egetSteg('verktoy', 'verktoy/kalkulator/fire', finnes), false);
});

test('sveip følger rekkefølgen på fanene på skjermen', () => {
  const faner = [...APP.matchAll(/class="tab-btn[^"]*"[^>]*data-tab="([^"]+)"/g)].map(m => m[1]);
  assert.deepStrictEqual(faner, ['oversikt', 'portfolio', 'kalender', 'verktoy']);
  assert.strictEqual(naboFane(faner, 'oversikt', 1), 'portfolio');
  assert.strictEqual(naboFane(faner, 'portfolio', 1), 'kalender');
  assert.strictEqual(naboFane(faner, 'oversikt', -1), null);
  assert.strictEqual(naboFane(faner, 'verktoy', 1), null);
});

test('fanene ligger over kortene, og hvert nivå har samme form overalt', () => {
  const plass = t => { const i = APP.indexOf(t); assert.ok(i > 0, t); return i; };
  // Hovedfanene sto under fire tallkort, 309 px ned på en telefon (24.12.2026).
  assert.ok(plass('id="tab-nav"') < plass('id="oversikt-sub-nav"'));
  assert.ok(plass('id="oversikt-sub-nav"') < plass('id="oversikt-topp"'));
  assert.ok(plass('id="oversikt-topp"') < plass('id="stat-antall"'));
  const klasser = felt => [...APP.matchAll(new RegExp('<button class="([^"]*)" data-' + felt + '="', 'g'))].map(m => m[1]);
  for (const felt of ['subtab', 'pf-tab', 'kal-tab', 'verktoy-subtab']) {
    for (const k of klasser(felt)) if (!k.includes('mt-3')) assert.ok(k.split(' ').includes('sub-tab-btn'), felt + ': ' + k);
  }
  for (const felt of ['stats-tab', 'kalk-tab', 'liste']) {
    const alle = klasser(felt);
    assert.ok(alle.length > 3, felt);
    for (const k of alle) assert.ok(k.split(' ').includes('toppliste-pill'), felt + ': ' + k);
  }
});
