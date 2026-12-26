'use strict';
// «Åpne appen direkte» flyttet leseren til appen hver gang hen trykket på
// logoen på nettsiden, og appen hadde ingen vei tilbake (rettet 26.12.2026).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const les = (...del) => fs.readFileSync(path.join(__dirname, '..', ...del), 'utf8');
const SKRIPT = (les('index.html').match(/<script id="startside">([\s\S]*?)<\/script>/) || [])[1] || '';

function aapne(startSide, referrer) {
  let flyttet = null;
  const location = { origin: 'https://exday.no', replace(u) { flyttet = u; } };
  const s = { location, localStorage: { getItem: k => (k === 'start_side' ? startSide : null) },
    document: { referrer, documentElement: { classList: { add() {} } } } };
  s.window = s;
  vm.runInNewContext(SKRIPT, s);
  return flyttet;
}

test('den som kommer utenfra, går rett til appen når hen har valgt det', () => {
  for (const fra of ['', 'https://www.google.com/', 'https://exday.no.eksempel.com/']) {
    assert.equal(aapne('app', fra), '/app/', fra);
    assert.equal(aapne(null, fra), null, fra);
  }
});

test('logoen på nettsiden og i appen fører til forsiden', () => {
  for (const fra of ['https://exday.no/aksjer/EQNR/', 'https://exday.no/app/']) assert.equal(aapne('app', fra), null, fra);
  assert.match(les('app', 'index.html'), /<a href="\/" class="app-logo"/);
});

test('knappene som hører til appen, fører til appen', () => {
  assert.doesNotMatch(les('innstillinger', 'index.html'), /location\.href = '\/'/);
  assert.match(les('app', 'index.html'), /<a href="\/app\/"[^>]*>Opprett din egen portefølje/);
});
