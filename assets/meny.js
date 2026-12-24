'use strict';

/* Menyen på alle sider utenom appen: mobilmenyen, undermenyene og temaknappen.
   Skriptet lå før som egne kopier på 35 sider og i åtte maler, og på /vilkaar/
   satte kopien klassen på feil element, så mobilmenyen åpnet seg aldri
   (24.12.2026). Lastes med defer rett etter menyen. */
(function () {
  const nav = document.querySelector('.site-nav');
  if (!nav) return;
  const knapp = nav.querySelector('.site-nav-burger');
  const liste = nav.querySelector('.site-nav-menu');
  const rot = document.documentElement;
  const stor = window.matchMedia('(min-width: 861px)');   // samme grense som i style.css

  /* ── Mobilmenyen ── */
  function settAapen(aapen) {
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
    window.addEventListener('pageshow', e => { if (e.persisted) settAapen(false); });
  }

  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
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
