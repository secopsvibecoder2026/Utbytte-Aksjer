'use strict';

/* Menyen på alle sider utenom appen: mobilmenyen, undermenyene og temaknappen.
   Skriptet lå før som egne kopier på 35 sider og i åtte maler, og på /vilkaar/
   satte kopien klassen på feil element, så mobilmenyen åpnet seg aldri
   (24.12.2026). Lastes med defer rett etter menyen. */
(function () {
  if (typeof document === 'undefined') return;   // testene
  const nav = document.querySelector('.site-nav');
  if (!nav) return;
  const knapp = nav.querySelector('.site-nav-burger');
  const liste = nav.querySelector('.site-nav-menu');
  const rot = document.documentElement;
  const stor = window.matchMedia('(min-width: 861px)');   // samme grense som i style.css

  /* ── Søket ──
     Feltet lages først når leseren åpner det, og aksjene (data/sok.json, om lag
     3 kB) hentes samtidig, så sidene ikke blir tyngre av at søket finnes. */
  const en = rot.lang === 'en';
  const sokKnapp = nav.querySelector('.site-sok-btn');
  let sokPanel = null;

  function lagSokPanel() {
    const tekst = en ? 'Search for a stock or ticker' : 'Søk etter aksje eller ticker';
    sokPanel = document.createElement('div');
    sokPanel.className = 'site-nav-sok';
    sokPanel.id = 'meny-sok';
    sokPanel.innerHTML =
      `<form class="topp-sok" role="search" action="${sokKnapp.getAttribute('href')}">` +
      `<label for="meny-sok-felt" class="sr-only">${tekst}</label>` +
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>' +
      `<input id="meny-sok-felt" type="search" autocomplete="off" spellcheck="false" placeholder="${tekst}" role="combobox" aria-autocomplete="list" aria-controls="meny-sok-treff" aria-expanded="false">` +
      `<ul id="meny-sok-treff" class="topp-treff" role="listbox" aria-label="${en ? 'Results' : 'Treff'}" hidden></ul></form>`;
    nav.appendChild(sokPanel);
    sokKnapp.setAttribute('aria-controls', 'meny-sok');
    const skript = typeof kobleSok === 'function' ? Promise.resolve() : new Promise((ok, feil) => {
      const s = document.createElement('script');
      s.src = '/assets/forside-sok.js'; s.onload = ok; s.onerror = feil;
      document.head.appendChild(s);
    });
    const data = fetch(en ? '/data/sok-en.json' : '/data/sok.json')
      .then(r => { if (!r.ok) throw new Error('søkedata ' + r.status); return r.json(); });
    const felt = sokPanel.querySelector('input');
    const treff = sokPanel.querySelector('ul');
    Promise.all([data, skript]).then(([rader]) => kobleSok(felt, treff, rader)).catch(() => {
      // Uten data går Enter til listen over alle aksjene (skjemaets action).
      treff.innerHTML = `<li class="topp-treff-tom" role="presentation">${en ? 'The search could not be loaded. Press Enter for the list of stocks.' : 'Søket kunne ikke lastes. Trykk Enter for listen over aksjene.'}</li>`;
      treff.hidden = false;
    });
  }
  const sokErAapent = () => nav.classList.contains('sok-aapent');

  function settSok(aapent) {
    if (!sokKnapp) return;
    if (aapent && !sokPanel) lagSokPanel();
    if (aapent && erAapen()) settAapen(false);
    nav.classList.toggle('sok-aapent', aapent);
    sokKnapp.setAttribute('aria-expanded', String(aapent));
    if (aapent) sokPanel.querySelector('input').focus();
  }
  if (sokKnapp) {
    sokKnapp.setAttribute('role', 'button');
    sokKnapp.setAttribute('aria-expanded', 'false');
    sokKnapp.addEventListener('click', e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;     // ny fane: gå til listen
      e.preventDefault();
      settSok(!sokErAapent());
    });
    document.addEventListener('click', e => {
      if (sokErAapent() && (e.target === nav || !nav.contains(e.target))) settSok(false);
    });
    // «/» åpner søket, som på mange andre nettsteder, men ikke mens noen skriver.
    document.addEventListener('keydown', e => {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.target.closest('input, textarea, select, [contenteditable]')) return;
      e.preventDefault();
      settSok(true);
    });
  }

  /* ── Mobilmenyen ── */
  function settAapen(aapen) {
    if (aapen && sokErAapent()) settSok(false);
    nav.classList.toggle('open', aapen);
    rot.classList.toggle('meny-aapen', aapen);             // siden bak står stille
    knapp.setAttribute('aria-expanded', String(aapen));
  }
  const erAapen = () => nav.classList.contains('open');

  if (knapp && liste) {
    knapp.addEventListener('click', e => {
      settAapen(!erAapen());
      // Åpnet med tastatur: gå rett til første punkt. Lista ligger foran
      // knappen i HTML-en, så Tab ville ellers gått videre til siden bak.
      if (erAapen() && e.detail === 0) liste.querySelector('a').focus();
    });
    document.addEventListener('click', e => {
      if (!erAapen()) return;
      if (e.target === nav || !nav.contains(e.target)) { e.preventDefault(); settAapen(false); }
    });
    nav.addEventListener('focusout', e => {
      if (erAapen() && e.relatedTarget && !nav.contains(e.relatedTarget)) settAapen(false);
    });
    stor.addEventListener('change', () => settAapen(false));
    // Tilbake-knappen kan hente siden fram igjen slik den sto, med menyen åpen.
    window.addEventListener('pageshow', e => { if (e.persisted) { settAapen(false); settSok(false); } });
  }

  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    if (sokErAapent()) { settSok(false); sokKnapp.focus(); return; }
    if (erAapen()) { settAapen(false); knapp.focus(); return; }
    nav.querySelectorAll('.has-dropdown:hover, .has-dropdown:focus-within')
      .forEach(li => li.classList.add('lukket'));
  });

  /* ── Undermenyene på bred skjerm ── */
  nav.querySelectorAll('.has-dropdown').forEach(li => {
    const forelder = li.querySelector('a');
    const under = li.querySelector('.nav-dropdown');
    let varSynlig = true;
    li.addEventListener('mouseenter', () => li.classList.remove('lukket'));
    li.addEventListener('focusout', e => { if (!li.contains(e.relatedTarget)) li.classList.remove('lukket'); });
    // På nettbrett finnes ingen peker å holde over: første trykk viser
    // undermenyen, det neste går til siden.
    forelder.addEventListener('pointerdown', e => {
      varSynlig = e.pointerType !== 'touch' || getComputedStyle(under).display !== 'none';
    });
    forelder.addEventListener('click', e => {
      if (stor.matches && !varSynlig) { e.preventDefault(); forelder.focus(); }
      varSynlig = true;
    });
  });

  /* ── Lyst og mørkt tema. Ikonet følger .dark i style.css. ── */
  const tema = nav.querySelector('.site-dark-btn');
  if (tema) tema.addEventListener('click', () => {
    const mork = rot.classList.toggle('dark');
    try { localStorage.setItem('tema', mork ? 'dark' : 'light'); } catch (e) { /* privat vindu */ }
  });
})();

/* ── Tabeller som ruller sideveis ──
   En tabell uten lenker kan ikke rulles med tastaturet i alle nettlesere. Den
   får fokus og et navn, men bare når den faktisk er bredere enn plassen, så en
   PC-bruker slipper ekstra stopp på hver tabell. */
function rullendeRamme(tabell) {
  for (let e = tabell; e && e !== document.body; e = e.parentElement) {
    if (e.scrollWidth > e.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(e).overflowX)) return e;
  }
  return null;
}

function navnPaaTabell(tabell, en) {
  const tekst = e => (e ? e.textContent.trim().replace(/\s+/g, ' ') : '');
  let navn = tabell.getAttribute('aria-label') || tekst(tabell.querySelector('caption'));
  for (let e = tabell; !navn && e && e.tagName !== 'MAIN' && e !== document.body; e = e.parentElement) {
    for (let f = e.previousElementSibling; !navn && f; f = f.previousElementSibling) {
      if (/^H[1-6]$/.test(f.tagName)) navn = tekst(f);
    }
  }
  return `${navn || (en ? 'Table' : 'Tabell')}, ${en ? 'scrolls sideways' : 'kan rulles sideveis'}`;
}

function gjorTabellerRullbare() {
  const en = document.documentElement.lang === 'en';
  document.querySelectorAll('table').forEach(tabell => {
    const ramme = rullendeRamme(tabell);
    if (!ramme || ramme.hasAttribute('tabindex') || ramme.querySelector('a[href], button, input, select')) return;
    ramme.tabIndex = 0;
    ramme.setAttribute('aria-label', navnPaaTabell(tabell, en));
    if (ramme !== tabell) ramme.setAttribute('role', 'region');   // tabellen beholder rollen sin
  });
}

if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  let ventende;
  window.addEventListener('load', gjorTabellerRullbare);
  window.addEventListener('resize', () => { clearTimeout(ventende); ventende = setTimeout(gjorTabellerRullbare, 200); });
  document.addEventListener('toggle', gjorTabellerRullbare, true);   // tabeller inni <details>
}

if (typeof module !== 'undefined' && module.exports) module.exports = { navnPaaTabell };
