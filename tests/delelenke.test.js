'use strict';
// Skriptet øverst i <head> i appen tar en delt portefølje ut av nettadressen
// før Google-skriptene laster. 26.12.2026 fulgte hele porteføljen med i
// adressen Analytics sendte, også uten samtykke.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const APP = fs.readFileSync(path.join(__dirname, '..', 'app', 'index.html'), 'utf8');
const SKRIPT = (APP.match(/<script id="delelenke">([\s\S]*?)<\/script>/) || [])[1] || '';

function kjor(adresse) {
  const u = new URL(adresse, 'https://exday.no');
  const s = { location: { href: u.href, hash: u.hash, reload() { s.lastet = true; } }, URL, RegExp, lyttere: {},
    history: { replaceState(a, b, ny) { s.adresse = ny; } } };
  s.window = s;
  s.addEventListener = (n, f) => { s.lyttere[n] = f; };
  vm.runInNewContext(SKRIPT, s);
  return s;
}

test('delelenken tas ut av adressen, både ny og gammel form', () => {
  for (const [lenke, etter] of [['/app/#del=YWJj', '/app/'], ['/app/?del=YWJj', '/app/'],
    ['/app/?del=YWJj&aksje=EQNR#portefolje', '/app/?aksje=EQNR#portefolje']]) {
    const s = kjor(lenke);
    assert.equal(s.fraLenken.del, 'YWJj');
    assert.equal(s.adresse, etter);
  }
});

test('plusstegn i base64 overlever', () => {
  assert.equal(kjor('/app/#pf=' + encodeURIComponent('a+b/c==')).fraLenken.pf, 'a+b/c==');
  assert.equal(kjor('/app/?pf=a+b/c==').fraLenken.pf, 'a+b/c==');
});

test('uten delelenke røres ikke adressen', () => {
  const s = kjor('/app/?aksje=EQNR#portefolje/statistikk');
  assert.equal(s.adresse, undefined);
  assert.equal(Object.keys(s.fraLenken).length, 0);
});

test('en lenke åpnet i en åpen fane laster siden på nytt', () => {
  const s = kjor('/app/');
  s.location.hash = '#del=YWJj'; s.lyttere.hashchange();
  assert.equal(s.lastet, true);
});

test('skriptet står før alle Google-skript, og ingen leser adressen selv', () => {
  assert.ok(SKRIPT, 'skriptet finnes ikke');
  const her = APP.indexOf('<script id="delelenke">');
  assert.equal(APP.slice(0, her).includes('<script'), false);
  const js = ['app.js', 'ui.js'].map(f => fs.readFileSync(path.join(__dirname, '..', 'assets', f), 'utf8')).join('');
  assert.doesNotMatch(js, /\?(del|pf)=\$\{/);
  assert.doesNotMatch(js, /get\('(del|pf)'\)/);
});
