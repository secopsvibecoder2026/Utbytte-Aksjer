'use strict';
// Utbyttekalkulatoren: /verktoy/kalkulator/ og /en/tools/dividend-calculator/.
// Språket leses fra <html lang>. Regnestykket er det samme på begge sider;
// bare tallformat og etiketter skifter.

var K_TEKST = {
  nb: { reell: 'Reell verdi: ', netto: 'Netto: ' },
  en: { reell: 'Real value: ', netto: 'Net: ' }
};

function kKr(v, sprak) {
  var n = Math.round(v);
  if (sprak === 'en') return 'NOK ' + n.toLocaleString('en-GB');
  // Mellomrom som tusenskille uavhengig av nettleserens locale-data.
  var s = Math.abs(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
  return (n < 0 ? '\u2212' : '') + s + '\u00a0kr';
}

// Ett år om gangen: sparing legges til, utbyttet beregnes av snittverdien i
// året, og med DRIP kjøpes utbyttet etter skatt tilbake. Uten DRIP tas det ut
// og vokser ikke videre (samme regel som _simulerKalkulator() i appen).
function kSim(start, yF, vF, sAr, n, drip, skF, inF) {
  var v = start, totU = 0, totN = 0, totS = 0, totI = start;
  var rows = [];
  for (var a = 1; a <= n; a++) {
    var u = (v + sAr * 0.5) * yF;
    var s = u * skF;
    var net = u - s;
    v += sAr;
    if (drip) v += net;
    v *= (1 + vF);
    totU += u; totN += net; totS += s; totI += sAr;
    rows.push({ a: a, v: v, vR: v / Math.pow(1 + inF, a), u: u, net: net });
  }
  return { rows: rows, totU: totU, totN: totN, totS: totS, totI: totI, v: v };
}

// Uten DRIP er utbyttet utbetalt, ikke tapt. Gevinsten er det reinvesteringen
// ga utover det: 65 330 kr, ikke 165 330 kr, for 100 000 kr i 20 år med 5 %
// (samme regel som dripGevinst() i appen).
function kDripGevinst(medDrip, utenDrip) {
  return medDrip.v - (utenDrip.v + utenDrip.totN);
}

(function () {
  if (typeof document === 'undefined') return;
  var knapp = document.getElementById('k-beregn');
  if (!knapp) return;
  var sprak = (document.documentElement.lang || 'nb').slice(0, 2) === 'en' ? 'en' : 'nb';
  var T = K_TEKST[sprak];
  function fmt(v) { return kKr(v, sprak); }
  function el(id) { return document.getElementById(id); }
  function tall(id) { return parseFloat(el(id).value) || 0; }

  // Skriptet lastes rett etter resultatblokken, uten defer, så resultatet er
  // tegnet før siden vises (CLS 0,19–0,23 før 21.12.2026). Knappen «til
  // toppen» står lenger ned og kobles når resten av siden er lest.
  function koblTopp() {
    var btnTopp = el('tilbake-topp');
    if (!btnTopp) return;
    window.addEventListener('scroll', function () { btnTopp.classList.toggle('hidden', window.scrollY < 400); }, { passive: true });
    btnTopp.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', koblTopp);
  else koblTopp();

  el('avansert-toggle').addEventListener('click', function () {
    var p = el('avansert-panel');
    p.classList.toggle('hidden');
    el('avansert-chevron').style.transform = p.classList.contains('hidden') ? '' : 'rotate(90deg)';
    this.setAttribute('aria-expanded', String(!p.classList.contains('hidden')));
  });

  function beregn() {
    var start = tall('k-start');
    var yF = tall('k-yield') / 100;
    var n = Math.min(Math.max(parseInt(el('k-ar').value, 10) || 10, 1), 50);
    var vF = tall('k-vekst') / 100;
    var sAr = tall('k-sparing') * 12;
    var drip = el('k-drip').checked;
    var skattAktiv = el('k-skatt-aktiv').checked;
    var skF = skattAktiv ? tall('k-skatt') / 100 : 0;
    var inflAktiv = el('k-infl-aktiv').checked;
    var inF = inflAktiv ? tall('k-infl') / 100 : 0;

    var r = kSim(start, yF, vF, sAr, n, drip, skF, inF);
    // Samme skatt som hovedberegningen, så «uten DRIP» er det samme valget
    // med utbyttet tatt ut.
    var rRef = kSim(start, yF, vF, sAr, n, false, skF, inF);
    var siste = r.rows[r.rows.length - 1];

    el('k-verdi').textContent = fmt(r.v);
    el('k-utbytte').textContent = fmt(siste.u);
    el('k-verdi-real').textContent = inflAktiv ? T.reell + fmt(siste.vR) : '';
    el('k-utbytte-netto').textContent = skattAktiv ? T.netto + fmt(siste.net) : '';
    el('k-innbetalt').textContent = fmt(r.totI);
    el('k-drip-gevinst').textContent = drip ? fmt(kDripGevinst(r, rRef)) : '–';

    el('k-skatt-kort').classList.toggle('hidden', !skattAktiv);
    if (skattAktiv) el('k-skatt-total').textContent = fmt(r.totS);
    document.querySelectorAll('.k-kol-netto').forEach(function (c) { c.classList.toggle('hidden', !skattAktiv); });

    var tbody = el('k-tbody');
    tbody.innerHTML = '';
    r.rows.forEach(function (row, i) {
      var tr = document.createElement('tr');
      tr.className = i % 2 === 1 ? 'bg-gray-50 dark:bg-gray-800/50' : '';
      tr.innerHTML =
        '<td class="px-4 py-2 font-medium">' + row.a + '</td>' +
        '<td class="px-4 py-2 text-right">' + fmt(row.v) + (inflAktiv ? '<br><span class="text-xs text-gray-500 dark:text-gray-400">' + fmt(row.vR) + '</span>' : '') + '</td>' +
        '<td class="px-4 py-2 text-right">' + fmt(row.u) + '</td>' +
        '<td class="px-4 py-2 text-right k-kol-netto' + (skattAktiv ? '' : ' hidden') + '">' + fmt(row.net) + '</td>';
      tbody.appendChild(tr);
    });

    // SVG-koordinater med punktum, aldri med locale.
    var allV = r.rows.map(function (x) { return x.v; }).concat(rRef.rows.map(function (x) { return x.v; }));
    var maxV = Math.max.apply(null, allV.concat([start, 1]));
    var W = 560, H = 180, pad = 10;
    function xS(a) { return pad + (a / n) * (W - 2 * pad); }
    function yS(v) { return H - pad - (v / maxV) * (H - 2 * pad); }
    function sti(rader) {
      return rader.map(function (row, i) { return (i === 0 ? 'M' : 'L') + xS(row.a).toFixed(1) + ',' + yS(row.v).toFixed(1); }).join(' ');
    }
    var mork = document.documentElement.classList.contains('dark');
    el('k-chart').innerHTML =
      '<path d="' + sti(rRef.rows) + '" fill="none" stroke="' + (mork ? '#6b7280' : '#9ca3af') + '" stroke-width="2" stroke-dasharray="6,4"/>' +
      '<path d="' + sti(r.rows) + '" fill="none" stroke="' + (mork ? '#94a3b8' : '#64748b') + '" stroke-width="2.5"/>';

    el('k-resultat').classList.remove('hidden');
  }

  knapp.addEventListener('click', beregn);
  ['k-start', 'k-yield', 'k-ar', 'k-vekst', 'k-sparing', 'k-skatt', 'k-infl'].forEach(function (id) {
    el(id).addEventListener('input', beregn);
  });
  ['k-drip', 'k-skatt-aktiv', 'k-infl-aktiv'].forEach(function (id) {
    el(id).addEventListener('change', beregn);
  });
  beregn();
})();

if (typeof module !== 'undefined') module.exports = { kSim: kSim, kKr: kKr, kDripGevinst: kDripGevinst };
