'use strict';
// «Bygg utbytteåret» på /verktoy/utbytteaar/. Leseren legger til aksjer og ser
// hvilke måneder i året som har en ex-dato. Dataene ligger i siden (#by-data,
// fylt av oppdater_bygg_utbytteaar() i fetch_stocks.py): [ticker, navn, sektor,
// [måneder], år på rad], største selskap først. Søket kommer fra forside-sok.js.
//
// Utvalget står i adressen (#DNB,EQNR), så lenken kan deles, og i nettleseren,
// så det er der neste gang. Ingenting sendes noe sted.

var BY_MND = ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'desember'];
// Ordene på de to sidene. /en/tools/dividend-year/ bruker det samme skriptet;
// <html lang> avgjør. Appen er på norsk, så «er ikke med» står bare på norsk.
var BY_ORD = {
  nb: {
    mnd: BY_MND, og: ' og ', lenke: '/aksjer/', side: '/verktoy/utbytteaar/',
    alle: 'Du har en ex-dato i alle tolv månedene.', ingen: 'Legg til en aksje for å begynne.',
    tomme: function (m) { return 'Ingen ex-dato i ' + m + '.'; },
    har: function (navn, m) { return navn + ' har ex-dato i ' + m; },
    baand: function (n, tekst) { return n + ' av 12 måneder har en ex-dato. ' + tekst; },
    fjern: 'Fjern ', vis: function (n) { return 'Vis alle ' + n; },
    forslag: function (n, m) {
      return (n === 1 ? 'Ett selskap' : n + ' selskaper') + ' gikk ex-utbytte i ' + m + '. Trykk på et navn for å legge det til. Lengst utbytterekke står først.';
    },
    rad: ' år på rad', lagtTil: 'lagt til', tomt: 'Ingen aksje med utbytte det siste året har det navnet.',
    tittel: 'Utbytteåret mitt på exday.no', kopiert: 'Lenken er kopiert.'
  },
  en: {
    mnd: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    og: ' and ', lenke: '/en/stocks/', side: '/en/tools/dividend-year/',
    alle: 'You have an ex-dividend date in all twelve months.', ingen: 'Add a share to get started.',
    tomme: function (m) { return 'No ex-dividend date in ' + m + '.'; },
    har: function (navn, m) { return navn + ' has an ex-dividend date in ' + m; },
    baand: function (n, tekst) { return n + ' of 12 months have an ex-dividend date. ' + tekst; },
    fjern: 'Remove ', vis: function (n) { return 'Show all ' + n; },
    forslag: function (n, m) {
      return (n === 1 ? 'One company' : n + ' companies') + ' went ex-dividend in ' + m + '. Tap a name to add it. The longest dividend streak comes first.';
    },
    rad: ' years in a row', lagtTil: 'added', tomt: 'No share with a dividend in the past year has that name.',
    tittel: 'My dividend year on exday.no', kopiert: 'The link is copied.'
  }
};
function byOrd(sprak) { return /^en/i.test(sprak || '') ? BY_ORD.en : BY_ORD.nb; }
var BY_MAKS = 25;
var BY_EKSEMPEL = 3;
var BY_VIST = 6;

/** Tickerne i en adresse som #DNB,EQNR: bare kjente, hver av dem én gang. */
function byLesUtvalg(tekst, kjente) {
  var ut = [];
  String(tekst || '').replace(/^#/, '').toUpperCase().split(/[,;+\s]|%2C/).forEach(function (t) {
    if (kjente.has(t) && ut.indexOf(t) < 0 && ut.length < BY_MAKS) ut.push(t);
  });
  return ut;
}

/** Antall av de valgte aksjene med ex-dato i hver måned, januar først. */
function byMaaneder(valgte) {
  var n = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  valgte.forEach(function (r) { r[3].forEach(function (m) { n[m - 1]++; }); });
  return n;
}

function byListe(ord, og) {
  return ord.length < 2 ? ord.join('') : ord.slice(0, -1).join(', ') + (og || ' og ') + ord[ord.length - 1];
}

function byOppsummering(antall, o) {
  o = o || BY_ORD.nb;
  var tomme = [], fylt = 0;
  antall.forEach(function (a, i) { if (a) fylt++; else tomme.push(o.mnd[i]); });
  return {
    fylt: fylt, tomme: tomme,
    tekst: fylt === 12 ? o.alle : fylt === 0 ? o.ingen : o.tomme(byListe(tomme, o.og))
  };
}

/** Aksjer med ex-dato i måneden som ikke er valgt, lengst utbytterekke først. */
function byForslag(data, valgte, maaned) {
  return data.filter(function (r) { return r[3].indexOf(maaned) >= 0 && valgte.indexOf(r[0]) < 0; })
    .map(function (r, i) { return [r, i]; })
    .sort(function (a, b) { return b[0][4] - a[0][4] || a[1] - b[1]; })
    .map(function (x) { return x[0]; });
}

/** Tickerne leseren har i porteføljen og blant favorittene i appen. */
function byFraAppen(lager, kjente) {
  function les(n, reserve) { try { return JSON.parse(lager.getItem(n)) || reserve; } catch (e) { return reserve; } }
  var pf = les('pf_portefoljer', {}), alle = [];
  Object.keys(pf).forEach(function (id) {
    var b = (pf[id] || {}).beholdning || {};
    Object.keys(b).forEach(function (t) { if (Number(typeof b[t] === 'object' && b[t] ? b[t].antall : b[t]) > 0) alle.push(t); });
  });
  if (!alle.length) alle = [].concat(les('fav_aksjer', []));
  return byLesUtvalg(alle.join(','), kjente);
}

/**
 * Radene verktøyet trenger, bygget av aksjelisten i appen. Samme form og utvalg
 * som bygg_aar_data() i fetch_stocks.py skriver på siden; en test holder dem like.
 * `iRang(a)` og `rekke(a)` er iRangering() og utbytteRekke() i ui.js.
 */
function byRader(aksjer, iRang, rekke) {
  return (aksjer || []).filter(function (a) { return iRang(a) && a.utbytte_per_aksje > 0; })
    .sort(function (a, b) { return (b.markedsverdi_mrd || 0) - (a.markedsverdi_mrd || 0); })
    .map(function (a) {
      var mnd = [];
      (a.utbytte_12m_liste || []).forEach(function (b) {
        var m = Number(String(b.ex_dato || '').slice(5, 7));
        if (m && mnd.indexOf(m) < 0) mnd.push(m);
      });
      mnd.sort(function (x, y) { return x - y; });
      return [a.ticker, a.navn || a.ticker, a.sektor || '', mnd, (rekke(a) || {}).rad || 0];
    }).filter(function (r) { return r[3].length; });
}

/** Utvalget appen starter med: det lagrede når det har alle brukerens aksjer, ellers aksjene. */
function byStartutvalg(mine, lagret) {
  return mine.length && !mine.every(function (t) { return lagret.indexOf(t) >= 0; }) ? mine.slice() : lagret;
}

/**
 * Starter verktøyet. På nettsiden lastes skriptet i <head> og kalles rett etter
 * dataene (#by-data), så resultatet er tegnet før siden vises, også på tregt
 * nett. I appen gir `app` dataene selv:
 *
 * { rader, mine: [tickere], utenfor: [tickere], rot, aapne(ticker) }
 *
 * `mine` er aksjene i porteføljen, `utenfor` de av dem som ikke er i dataene. Porteføljen endres aldri herfra.
 */
function byStart(app) {
  var kilde = document.getElementById('by-data');
  if (!kilde && !app) return null;
  function el(id) { return document.getElementById(id); }
  var o = byOrd(document.documentElement.lang);
  function rens(s) { return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  var data = app ? app.rader : JSON.parse(kilde.textContent), radFor = {}, kjente = new Set();
  data.forEach(function (r) { radFor[r[0]] = r; kjente.add(r[0]); });
  var lager = { getItem: function (n) { try { return localStorage.getItem(n); } catch (e) { return null; } } };

  var rot = (app && app.rot) || document, maks = app ? data.length : BY_MAKS;
  var mine = app ? app.mine : byFraAppen(lager, kjente);
  var valgte = app ? [] : byLesUtvalg(location.hash, kjente), eksempel = false, aapen = null, visAlle = false;
  if (!valgte.length) valgte = byLesUtvalg(lager.getItem('bygg_utbytteaar'), kjente);
  if (app) valgte = byStartutvalg(mine, valgte);
  if (!valgte.length) { eksempel = true; valgte = data.slice(0, BY_EKSEMPEL).map(function (r) { return r[0]; }); }

  function lagre() {
    if (!app) history.replaceState(null, '', location.pathname + (valgte.length && !eksempel ? '#' + valgte.join(',') : ''));
    try { localStorage.setItem('bygg_utbytteaar', eksempel ? '' : valgte.join(',')); } catch (e) { /* privat vindu */ }
  }

  function leggTil(t) {
    if (!kjente.has(t) || (valgte.indexOf(t) >= 0 && !eksempel)) return;
    if (eksempel) { valgte = []; eksempel = false; }
    if (valgte.length < maks) valgte.push(t);
    lagre(); tegn();
  }

  function ruter(maaneder, navn) {
    var ut = '';
    for (var m = 1; m <= 12; m++) ut += '<i' + (maaneder.indexOf(m) >= 0 ? ' class="by-ja"' : '') + '></i>';
    return '<span class="by-ruter" role="img" aria-label="' +
      o.har(rens(navn), byListe(maaneder.map(function (x) { return o.mnd[x - 1]; }), o.og)) + '">' + ut + '</span>';
  }

  function tegn() {
    var rader = valgte.map(function (t) { return radFor[t]; });
    var antall = byMaaneder(rader), sum = byOppsummering(antall, o);
    el('by-fylt').textContent = sum.fylt;
    el('by-tekst').textContent = sum.tekst;
    el('by-baand').innerHTML = antall.map(function (a, i) {
      return '<span' + (a ? ' class="by-ja"' : '') + '><i style="height:' + (a ? Math.min(2.75, 0.9 + a * 0.35).toFixed(2) + 'rem' : '4px') +
        '"></i>' + o.mnd[i].charAt(0).toUpperCase() + '<small>' + (a || '') + '</small></span>';
    }).join('');
    el('by-baand').setAttribute('aria-label', o.baand(sum.fylt, sum.tekst));
    el('by-eksempel').hidden = !eksempel;
    el('by-rader').innerHTML = rader.map(function (r) {
      return '<li><a href="' + (r[5] || o.lenke + encodeURIComponent(r[0]) + '/') + '" title="' + rens(r[1]) + '">' + rens(r[0]) + '</a>' + ruter(r[3], r[1]) +
        '<button type="button" data-fjern="' + rens(r[0]) + '" aria-label="' + o.fjern + rens(r[1]) + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button></li>';
    }).join('');

    var tomme = [];
    antall.forEach(function (a, i) { if (!a) tomme.push(i + 1); });
    if (aapen && tomme.indexOf(aapen) < 0) { aapen = null; visAlle = false; }
    el('by-tomme').hidden = !tomme.length || !valgte.length;
    el('by-mnd').innerHTML = tomme.map(function (m) {
      return '<button type="button" class="kal-knapp" data-mnd="' + m + '" aria-pressed="' + (m === aapen) + '">' + o.mnd[m - 1] + '</button>';
    }).join('');
    var f = aapen ? byForslag(data, valgte, aapen) : [];
    el('by-forslag').innerHTML = !aapen ? '' :
      '<p>' + o.forslag(f.length, o.mnd[aapen - 1]) + '</p><ul>' +
      f.slice(0, visAlle ? f.length : BY_VIST).map(function (r) {
        return '<li><button type="button" data-legg="' + rens(r[0]) + '"><b>' + rens(r[0]) + '</b><span>' + rens(r[1]) + ' · ' + rens(r[2]) + '</span><small>' +
          (r[4] > 1 ? r[4] + o.rad : '') + '</small></button></li>';
      }).join('') + '</ul>' + (f.length > BY_VIST && !visAlle ? '<button type="button" class="kal-knapp" data-alle>' + o.vis(f.length) + '</button>' : '');
    el('by-tom-knapp').hidden = eksempel || !valgte.length;
    el('by-del').hidden = eksempel || !valgte.length;
    el('by-mine').hidden = !mine.length || (!eksempel && mine.join() === valgte.join());
    var utenfor = (app && app.utenfor) || [];
    el('by-utenfor').hidden = !utenfor.length;
    el('by-utenfor').textContent = byListe(utenfor) + ' er ikke med. Her står bare selskaper som har et løpende utbytte og ikke er på vei ut av børsen.';
  }

  // ── søk ──
  var felt = el('by-felt'), treff = el('by-treff');
  function visTreff() {
    var q = felt.value.trim();
    treff.hidden = !q;
    if (!q) return;
    var t = sokTreff(data, q, 6);
    treff.innerHTML = t.length ? t.map(function (r) {
      return '<li><button type="button" data-legg="' + rens(r[0]) + '"><b>' + rens(r[0]) + '</b><span class="topp-treff-navn">' + rens(r[1]) + ' · ' + rens(r[2]) +
        '</span><span>' + (valgte.indexOf(r[0]) >= 0 && !eksempel ? o.lagtTil : '+') + '</span></button></li>';
    }).join('') : '<li class="topp-treff-tom">' + o.tomt + '</li>';
  }
  felt.addEventListener('input', visTreff);
  felt.addEventListener('focus', visTreff);
  felt.addEventListener('keydown', function (e) { if (e.key === 'Escape') treff.hidden = true; });
  felt.form.addEventListener('submit', function (e) {
    e.preventDefault();
    var t = felt.value.trim() && sokTreff(data, felt.value, 1)[0];
    if (t) { leggTil(t[0]); felt.value = ''; treff.hidden = true; }
  });

  document.addEventListener('click', function (e) {
    var k = e.target.closest('button');
    if (!e.target.closest('.by-sok')) treff.hidden = true;
    var lenke = app && e.target.closest('#by-rader a');
    if (lenke) { e.preventDefault(); app.aapne(lenke.textContent); return; }
    if (!k || !rot.contains(k)) return;
    if (k.dataset.legg) {
      var fraSok = !!k.closest('.by-sok');
      leggTil(k.dataset.legg);
      if (fraSok) { felt.value = ''; treff.hidden = true; felt.focus(); }
      else (el('by-mnd').querySelector('button') || el('by-del')).focus({ preventScroll: true });
    } else if (k.dataset.fjern) {
      var nr = valgte.indexOf(k.dataset.fjern);
      valgte.splice(nr, 1);
      eksempel = false;
      lagre(); tegn();
      var neste = el('by-rader').querySelectorAll('button')[Math.max(0, nr - 1)];
      (neste || felt).focus();
    } else if (k.dataset.mnd) {
      aapen = Number(k.dataset.mnd) === aapen ? null : Number(k.dataset.mnd); visAlle = false; tegn();
      el('by-mnd').querySelector('[data-mnd="' + k.dataset.mnd + '"]').focus();
    } else if (k.hasAttribute('data-alle')) { visAlle = true; tegn(); }
  });

  el('by-tom-knapp').addEventListener('click', function () { valgte = []; aapen = null; lagre(); tegn(); felt.focus(); });
  el('by-mine').addEventListener('click', function () { valgte = mine.slice(); eksempel = false; lagre(); tegn(); });

  el('by-del').addEventListener('click', function () {
    var lenke = location.origin + o.side + '#' + valgte.join(','), svar = el('by-svar');
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      navigator.share({ title: o.tittel, url: lenke }).catch(function () { /* avbrutt */ });
      return;
    }
    (navigator.clipboard ? navigator.clipboard.writeText(lenke) : Promise.reject())
      .then(function () { svar.textContent = o.kopiert; })
      .catch(function () { svar.textContent = lenke; });
  });

  if (app) {
    tegn();
    return {
      // Kalles hver gang verktøyet åpnes. Utvalget står, med mindre porteføljen er endret.
      oppdater: function (nyeMine, utenfor) {
        app.utenfor = utenfor;
        if (nyeMine.join() !== mine.join()) {
          mine = nyeMine;
          if (mine.length) { valgte = mine.slice(); eksempel = false; aapen = null; }
        }
        tegn();
      }
    };
  }

  window.addEventListener('hashchange', function () {
    var ny = byLesUtvalg(location.hash, kjente);
    if (ny.length && ny.join() !== valgte.join()) { valgte = ny; eksempel = false; lagre(); tegn(); }
  });
  document.addEventListener('DOMContentLoaded', function () {
    var topp = el('tilbake-topp');
    if (!topp) return;
    window.addEventListener('scroll', function () { topp.classList.toggle('hidden', window.scrollY < 400); }, { passive: true });
    topp.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  });
  tegn();
  return null;
}

if (typeof module !== 'undefined') {
  module.exports = { BY_MND, BY_MAKS, BY_ORD, byOrd, byLesUtvalg, byMaaneder, byListe, byOppsummering, byForslag, byFraAppen, byRader, byStartutvalg };
}
