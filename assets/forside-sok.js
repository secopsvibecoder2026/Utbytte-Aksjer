'use strict';
// Søket etter aksje, på forsiden (05.12.2026) og i menyen (24.12.2026).
// Dataene ([ticker, navn, sektor, yield, lenke?]) lages av sokerader() i
// scripts/fetch_stocks.py: skrevet inn i forsiden, og i data/sok.json for
// menyen, som henter dem i assets/meny.js. Her gjøres bare søket.

const SOK_MAKS_TREFF = 6;

// Små bokstaver, uten aksenter, og æøå som ae/o/a, så «var energi» finner Vår Energi.
function sokNorm(s) {
  return String(s || '').toLowerCase()
    .replace(/æ/g, 'ae').replace(/ø/g, 'o').replace(/å/g, 'a')
    .normalize('NFD').replace(/[̀-ͯ]/g, '');
}

// Treff i rekkefølge: ticker som starter med søket, så navn som starter med
// det, så navn som inneholder det. Innen hver gruppe står dataene som de kom
// (største selskap først).
function sokTreff(data, sok, maks) {
  const q = sokNorm(sok).trim();
  if (!q) return [];
  const grupper = [[], [], []];
  for (const r of data) {
    const t = sokNorm(r[0]);
    const n = sokNorm(r[1]);
    if (t.startsWith(q)) grupper[0].push(r);
    else if (n.startsWith(q) || n.includes(' ' + q)) grupper[1].push(r);
    else if (n.includes(q)) grupper[2].push(r);
  }
  return grupper[0].concat(grupper[1], grupper[2]).slice(0, maks || SOK_MAKS_TREFF);
}

function sokYield(y, en) {
  if (en) return y > 0 ? y.toFixed(1) + '%' : '–';
  return y > 0 ? y.toFixed(1).replace('.', ',') + ' %' : '–';
}

function sokEsc(s) {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// Kobler et søkefelt til trefflisten under det.
function kobleSok(felt, liste, data) {
  let valgt = -1;
  const en = document.documentElement.lang === 'en';

  function lukk() {
    liste.hidden = true;
    felt.setAttribute('aria-expanded', 'false');
    felt.removeAttribute('aria-activedescendant');
    valgt = -1;
  }

  function vis() {
    const treff = sokTreff(data, felt.value);
    valgt = -1;
    felt.removeAttribute('aria-activedescendant');
    if (!felt.value.trim()) { lukk(); return; }
    liste.innerHTML = treff.length
      ? treff.map((r, i) =>
        `<li role="presentation"><a href="${r[4] || '/aksjer/' + encodeURIComponent(r[0]) + '/'}" role="option" id="${liste.id}-${i}" aria-selected="false">` +
        `<b>${sokEsc(r[0])}</b><span class="topp-treff-navn">${sokEsc(r[1])}${r[2] ? ' · ' + sokEsc(r[2]) : ''}</span>` +
        `<span class="topp-treff-yield">${sokYield(r[3], en)}</span></a></li>`).join('')
      : (en ? '<li class="topp-treff-tom" role="presentation">No stock by that name</li>'
         : '<li class="topp-treff-tom" role="presentation">Ingen aksje med det navnet</li>');
    liste.hidden = false;
    felt.setAttribute('aria-expanded', 'true');
  }

  function marker(ny) {
    const lenker = liste.querySelectorAll('a');
    if (!lenker.length) return;
    valgt = (ny + lenker.length) % lenker.length;
    lenker.forEach((a, i) => a.setAttribute('aria-selected', i === valgt ? 'true' : 'false'));
    felt.setAttribute('aria-activedescendant', liste.id + '-' + valgt);
  }

  felt.addEventListener('input', vis);
  felt.addEventListener('focus', () => { if (felt.value.trim()) vis(); });
  felt.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowDown') { ev.preventDefault(); if (liste.hidden) vis(); marker(valgt + 1); }
    else if (ev.key === 'ArrowUp') { ev.preventDefault(); marker(valgt - 1); }
    else if (ev.key === 'Escape') { lukk(); }
  });
  felt.form.addEventListener('submit', ev => {
    ev.preventDefault();
    const lenker = liste.querySelectorAll('a');
    const maal = lenker[valgt] || lenker[0];
    if (maal) location.href = maal.href;
  });
  document.addEventListener('click', ev => {
    if (!felt.form.contains(ev.target)) lukk();
  });
  if (felt.value.trim()) vis();   // skrevet mens dataene ble hentet
}

function startForsideSok() {
  const felt = document.getElementById('sok-felt');
  const liste = document.getElementById('sok-treff');
  const kilde = document.getElementById('sok-data');
  if (!felt || !liste || !kilde) return;
  let data;
  try { data = JSON.parse(kilde.textContent); } catch (e) { return; }
  kobleSok(felt, liste, data);
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startForsideSok);
  else startForsideSok();
}

if (typeof module !== 'undefined') {
  module.exports = { sokNorm, sokTreff, sokYield };
}
