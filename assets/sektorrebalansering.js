'use strict';
// Sektorrebalansering: /verktoy/sektorrebalansering/ og /en/tools/sector-rebalancing/.
// Språket leses fra <html lang>. Sektornavnene er norske internt, så de to sidene
// regner likt; den engelske siden viser SEKTOR_EN-navnene.

var SB_SEKTOR_EN = {
  'Energi': 'Energy', 'Energitjenester': 'Energy services', 'Finans': 'Financials',
  'Industri': 'Industrials', 'Shipping': 'Shipping', 'Havbruk': 'Seafood',
  'Informasjonsteknologi': 'Information technology', 'Materialer': 'Materials',
  'Forbruksvarer': 'Consumer goods', 'Kommunikasjonstjenester': 'Communication services',
  'Fornybar energi': 'Renewable energy', 'Eiendom': 'Real estate',
  'Helsevern': 'Health care', 'Telekommunikasjon': 'Telecommunications'
};

var SB_TEKST = {
  nb: { leggTil: '+ Legg til sektor...', selg: 'Selg ', kjop: 'Kjøp ', ok: 'OK ✓', fjern: 'Fjern rad',
        selgFor: ', selg for ', kjopFor: ', kjøp for ' },
  en: { leggTil: '+ Add a sector...', selg: 'Sell ', kjop: 'Buy ', ok: 'OK ✓', fjern: 'Remove row',
        selgFor: ', sell ', kjopFor: ', buy ' }
};

function sbPst(v, d, sprak) {
  var tall = Math.abs(v).toFixed(d);
  if (sprak === 'en') return (v < 0 ? '\u2212' : '') + tall + '%';
  return (v < 0 ? '\u2212' : '') + tall.replace('.', ',') + '\u00a0%';
}

function sbKr(v, sprak) {
  var n = Math.round(v);
  if (sprak === 'en') return 'NOK ' + n.toLocaleString('en-GB');
  return n.toLocaleString('nb') + ' kr';
}

function sbNavn(sektor, sprak) {
  return sprak === 'en' ? (SB_SEKTOR_EN[sektor] || sektor) : sektor;
}

// Ren regning, testet i tests/sektorrebalansering.test.js.
function sbBeregn(rader) {
  var total = 0, totalMaal = 0;
  rader.forEach(function (r) { total += r.verdi || 0; totalMaal += r.maal || 0; });
  var linjer = rader.map(function (r) {
    var naPct = total > 0 ? (r.verdi || 0) / total * 100 : 0;
    var diff = naPct - (r.maal || 0);
    return { sektor: r.sektor, naPct: naPct, diff: diff, kr: diff / 100 * total, maal: r.maal || 0 };
  });
  return { total: total, totalMaal: totalMaal, linjer: linjer };
}

(function () {
  if (typeof document === 'undefined') return;
  var tabell = document.getElementById('sb-tabell');
  var select = document.getElementById('sb-legg-til-select');
  if (!tabell || !select) return;
  var sprak = document.documentElement.lang === 'en' ? 'en' : 'nb';
  var T = SB_TEKST[sprak];

  var STANDARD_RADER = [
    { navn: 'Energi', verdi: 0, maal: 20 },
    { navn: 'Finans', verdi: 0, maal: 15 },
    { navn: 'Havbruk', verdi: 0, maal: 15 },
    { navn: 'Eiendom', verdi: 0, maal: 15 },
    { navn: 'Industri', verdi: 0, maal: 15 },
    { navn: 'Shipping', verdi: 0, maal: 10 },
    { navn: 'Forbruksvarer', verdi: 0, maal: 10 }
  ];

  var ALLE_SEKTORER = [
    'Energi', 'Eiendom', 'Finans', 'Forbruksvarer', 'Fornybar energi',
    'Havbruk', 'Helsevern', 'Industri', 'Informasjonsteknologi',
    'Kommunikasjonstjenester', 'Materialer', 'Shipping',
    'Energitjenester', 'Telekommunikasjon'
  ];

  function lagRadHTML(navn, verdi, maal) {
    return '<tr class="sb-rad border-b border-gray-100 dark:border-gray-800" data-sektor="' + navn + '">' +
      '<td class="py-2 pr-2 text-sm font-medium text-gray-700 dark:text-gray-300 w-36">' + sbNavn(navn, sprak) + '</td>' +
      '<td class="py-2 pr-2"><input type="number" class="sb-verdi w-28 px-2 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100" min="0" step="1000" value="' + verdi + '" /></td>' +
      '<td class="py-2 pr-2 text-sm text-gray-500 dark:text-gray-400 sb-na-pct">' + sbPst(0, 1, sprak) + '</td>' +
      '<td class="py-2 pr-2"><input type="number" class="sb-maal w-16 px-2 py-1 text-sm border border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100" min="0" max="100" step="1" value="' + maal + '" /></td>' +
      '<td class="py-2 pr-2 sb-diff text-sm font-medium text-gray-500 dark:text-gray-400">' + sbPst(0, 1, sprak) + '</td>' +
      '<td class="py-2 pr-2 sb-kr text-sm text-gray-500 dark:text-gray-400">–</td>' +
      '<td class="py-1"><button class="sb-slett text-gray-300 hover:text-red-500 dark:text-gray-600 dark:hover:text-red-400 transition-colors text-lg leading-none" title="' + T.fjern + '" aria-label="' + T.fjern + '">×</button></td>' +
    '</tr>';
  }

  function hentAktiveSektorer() {
    var rader = tabell.querySelectorAll('.sb-rad');
    var aktive = [];
    for (var i = 0; i < rader.length; i++) aktive.push(rader[i].getAttribute('data-sektor'));
    return aktive;
  }

  function oppdaterSelect() {
    var aktive = hentAktiveSektorer();
    select.innerHTML = '';
    var forste = document.createElement('option');
    forste.value = '';
    forste.textContent = T.leggTil;
    select.appendChild(forste);
    for (var i = 0; i < ALLE_SEKTORER.length; i++) {
      var s = ALLE_SEKTORER[i];
      if (aktive.indexOf(s) === -1) {
        var opt = document.createElement('option');
        opt.value = s;
        opt.textContent = sbNavn(s, sprak);
        select.appendChild(opt);
      }
    }
  }

  function byggTabell(rader) {
    var html = '';
    for (var i = 0; i < rader.length; i++) html += lagRadHTML(rader[i].navn, rader[i].verdi, rader[i].maal);
    tabell.innerHTML = html;
    oppdaterSelect();
    oppdater();
  }

  function oppdater() {
    var radEl = tabell.querySelectorAll('.sb-rad');
    var rader = [];
    var i;
    for (i = 0; i < radEl.length; i++) {
      rader.push({
        sektor: radEl[i].getAttribute('data-sektor'),
        verdi: parseFloat(radEl[i].querySelector('.sb-verdi').value) || 0,
        maal: parseFloat(radEl[i].querySelector('.sb-maal').value) || 0
      });
    }
    var r = sbBeregn(rader);

    document.getElementById('sb-total').textContent = sbKr(r.total, sprak);
    var maalEl = document.getElementById('sb-total-maal');
    maalEl.textContent = sbPst(r.totalMaal, 1, sprak);
    maalEl.className = Math.abs(r.totalMaal - 100) <= 1
      ? 'text-2xl font-semibold tabular-nums text-green-600 dark:text-green-400'
      : 'text-2xl font-semibold tabular-nums text-amber-500';

    var over = { diff: 0, navn: '', kr: 0 }, under = { diff: 0, navn: '', kr: 0 };
    for (i = 0; i < radEl.length; i++) {
      var rad = radEl[i], l = r.linjer[i];
      var navn = sbNavn(l.sektor, sprak);
      rad.querySelector('.sb-na-pct').textContent = sbPst(l.naPct, 1, sprak);
      var diffEl = rad.querySelector('.sb-diff');
      diffEl.textContent = (l.diff >= 0 ? '+' : '') + sbPst(l.diff, 1, sprak);
      diffEl.className = 'sb-diff text-sm font-medium ' + (Math.abs(l.diff) < 1 ? 'text-gray-500 dark:text-gray-400' : l.diff > 0 ? 'text-amber-500' : 'text-green-600');

      var krEl = rad.querySelector('.sb-kr');
      if (r.total === 0 || l.maal === 0) {
        krEl.textContent = '–';
        krEl.className = 'sb-kr text-sm text-gray-500 dark:text-gray-400';
      } else if (l.diff > 1) {
        krEl.textContent = T.selg + sbKr(Math.abs(l.kr), sprak);
        krEl.className = 'sb-kr text-sm font-medium text-amber-600 dark:text-amber-400';
      } else if (l.diff < -1) {
        krEl.textContent = T.kjop + sbKr(Math.abs(l.kr), sprak);
        krEl.className = 'sb-kr text-sm font-medium text-green-600 dark:text-green-400';
      } else {
        krEl.textContent = T.ok;
        krEl.className = 'sb-kr text-sm text-gray-500 dark:text-gray-400';
      }
      if (l.diff > over.diff) over = { diff: l.diff, navn: navn, kr: Math.abs(l.kr) };
      if (l.diff < under.diff) under = { diff: l.diff, navn: navn, kr: Math.abs(l.kr) };
    }

    var oppsumEl = document.getElementById('sb-oppsummering');
    if (r.total > 0 && (over.navn || under.navn)) {
      oppsumEl.classList.remove('hidden');
      document.getElementById('sb-overvekt-navn').textContent = over.navn || '–';
      document.getElementById('sb-overvekt-kr').textContent = over.navn
        ? ('+' + sbPst(over.diff, 1, sprak) + T.selgFor + sbKr(over.kr, sprak)) : '';
      document.getElementById('sb-undervekt-navn').textContent = under.navn || '–';
      document.getElementById('sb-undervekt-kr').textContent = under.navn
        ? (sbPst(under.diff, 1, sprak) + T.kjopFor + sbKr(under.kr, sprak)) : '';
    } else {
      oppsumEl.classList.add('hidden');
    }
  }

  tabell.addEventListener('input', function (e) {
    if (e.target && (e.target.classList.contains('sb-verdi') || e.target.classList.contains('sb-maal'))) oppdater();
  });
  tabell.addEventListener('click', function (e) {
    if (e.target && e.target.classList.contains('sb-slett')) {
      var rad = e.target.closest('.sb-rad');
      if (rad) { rad.parentNode.removeChild(rad); oppdaterSelect(); oppdater(); }
    }
  });
  select.addEventListener('change', function () {
    var valgt = select.value;
    if (!valgt) return;
    tabell.insertAdjacentHTML('beforeend', lagRadHTML(valgt, 0, 0));
    select.value = '';
    oppdaterSelect();
    oppdater();
  });
  document.getElementById('sb-tilbakestill').addEventListener('click', function () { byggTabell(STANDARD_RADER); });

  // Skriptet står rett etter tabellen, og knappen lenger ned på siden.
  document.addEventListener('DOMContentLoaded', function () {
    var btnTopp = document.getElementById('tilbake-topp');
    if (!btnTopp) return;
    window.addEventListener('scroll', function () { btnTopp.classList.toggle('hidden', window.scrollY < 400); }, { passive: true });
    btnTopp.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  });

  byggTabell(STANDARD_RADER);
})();

if (typeof module !== 'undefined') module.exports = { sbBeregn: sbBeregn, sbPst: sbPst, sbKr: sbKr, sbNavn: sbNavn };
