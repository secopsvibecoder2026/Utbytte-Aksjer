'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { sbBeregn, sbPst, sbKr, sbNavn } = require('../assets/sektorrebalansering.js');

test('regner nåværende andel, avvik og beløp', () => {
  const r = sbBeregn([
    { sektor: 'Energi', verdi: 150000, maal: 20 },
    { sektor: 'Havbruk', verdi: 50000, maal: 30 },
    { sektor: 'Finans', verdi: 300000, maal: 50 },
  ]);
  assert.strictEqual(r.total, 500000);
  assert.strictEqual(r.totalMaal, 100);
  assert.strictEqual(r.linjer[0].naPct, 30);
  assert.strictEqual(Math.round(r.linjer[0].kr), 50000);
  assert.strictEqual(Math.round(r.linjer[1].kr), -100000);
});

test('tom portefølje gir ingen deling på null', () => {
  const r = sbBeregn([{ sektor: 'Energi', verdi: 0, maal: 20 }]);
  assert.strictEqual(r.linjer[0].naPct, 0);
  assert.strictEqual(r.linjer[0].kr, -0);
});

test('tall og sektornavn på begge språk', () => {
  assert.strictEqual(sbPst(-2.5, 1, 'nb'), '\u22122,5\u00a0%');
  assert.strictEqual(sbPst(-2.5, 1, 'en'), '\u22122.5%');
  assert.strictEqual(sbKr(50000, 'en'), 'NOK 50,000');
  assert.strictEqual(sbNavn('Havbruk', 'en'), 'Seafood');
  assert.strictEqual(sbNavn('Havbruk', 'nb'), 'Havbruk');
});
