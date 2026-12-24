'use strict';
// Skattekalkulatoren på /verktoy/utbytteskatt/. Leseren velger aksje, antall,
// kjøpskurs og kjøpsdato, og utbyttene hentes fra dataene siden bærer med seg
// (#us-data, fylt av oppdater_utbytteskatt() i fetch_stocks.py).
//
// Reglene er sjekket mot Skatteetaten 24.12.2026: rettledningen til
// aksjeoppgaven for 2025 (post 310–323), Skatte-ABC A-6 om utbytte og T-4-4.6.1
// om hvilket år et utbytte hører til. Testene regner om eksemplene derfra.

// Samme satser som SKJERMINGSRENTER i storage.js; en test holder dem like.
// Ny sats legges inn begge steder når den er fastsatt i januar.
var US_RENTER = { 2023: 0.032, 2024: 0.039, 2025: 0.036 };
// Faktoren var 1,72 fra og med 2023. Før det gjaldt andre satser, så tidligere
// år regnes ikke her.
var US_FORSTE_AAR = 2023;
var US_SATS = 0.22 * 1.72;

function usRente(aar) {
  if (US_RENTER[aar] != null) return { sats: US_RENTER[aar], fastsatt: true, fra: aar };
  var siste = Math.max.apply(null, Object.keys(US_RENTER).map(Number));
  return { sats: US_RENTER[siste], fastsatt: false, fra: siste };
}

// Utbytte tas til inntekt det året det vedtas, uansett når det betales. Ex-datoen
// er i samme år for nesten alle. Unntakene vi vet om: Equinor vedtar utbyttet
// med ex-dato i februar i oktober året før, og en ex-dato de første dagene i
// januar er alltid kunngjort før nyttår. Resten kan leseren flytte selv.
function usSkatteaar(ticker, exDato) {
  var aar = Number(exDato.slice(0, 4)), md = exDato.slice(5);
  if (md < '01-10') return aar - 1;
  if (ticker === 'EQNR' && md < '03-01') return aar - 1;
  return aar;
}

function usKanFlyttes(exDato) { return exDato.slice(5) < '03-01'; }

/**
 * Regner ut skatten år for år, per aksje, i rekkefølgen aksjeoppgaven bruker.
 *
 * v = { kurs, kjopsaar, tilAar, ubrukt, betalt: [{ belop, kapital, aar }] }
 * `kapital` er andelen (0–1) som er tilbakebetaling av innbetalt kapital. Den
 * skattlegges ikke når den kommer, men trekker ned inngangsverdien.
 */
function usBeregn(v) {
  var inngang = v.kurs, ubrukt = v.ubrukt || 0, rader = [];
  var fra = Math.max(US_FORSTE_AAR, v.kjopsaar);
  for (var aar = fra; aar <= v.tilAar; aar++) {
    var rente = usRente(aar), utbytte = 0, kapital = 0;
    v.betalt.forEach(function (b) {
      // Et utbytte vedtatt året før kjøpet kan ikke skattlegges før man eier aksjen.
      if (Math.max(b.aar, fra) !== aar) return;
      kapital += b.belop * b.kapital;
      utbytte += b.belop * (1 - b.kapital);
    });
    inngang -= kapital;
    var fraFor = ubrukt;
    var grunnlag = Math.max(0, inngang + fraFor);
    var aarets = grunnlag * rente.sats;
    var samlet = fraFor + aarets;
    var brukt = Math.min(samlet, utbytte);
    ubrukt = samlet - brukt;
    rader.push({
      aar: aar, rente: rente, inngang: inngang, fraFor: fraFor, grunnlag: grunnlag,
      aarets: aarets, samlet: samlet, brukt: brukt, ubrukt: ubrukt,
      utbytte: utbytte, kapital: kapital, skattbart: utbytte - brukt,
      skatt: (utbytte - brukt) * US_SATS
    });
  }
  return rader;
}

// Kursen i uken aksjen ble kjøpt. Kursfilen har ett punkt per uke, datert ukens
// siste børsdag. Ligger datoen utenfor serien, gjettes det ikke.
function usKursVed(serie, dato) {
  if (!Array.isArray(serie) || !serie.length || dato < serie[0].d) return null;
  for (var i = 0; i < serie.length; i++) if (serie[i].d >= dato) return serie[i];
  return serie[serie.length - 1];
}

function usKr(v, desimaler) {
  var s = Math.abs(v).toFixed(desimaler || 0).split('.');
  var ut = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0') + (s[1] ? ',' + s[1] : '');
  return (v < 0 && Number(Math.abs(v).toFixed(desimaler || 0)) !== 0 ? '\u2212' : '') + ut;
}

function usPst(sats) {
  return String(Math.round(sats * 10000) / 100).replace('.', ',') + '\u00a0%';
}

function usDato(iso) {
  var m = ['jan', 'feb', 'mars', 'apr', 'mai', 'juni', 'juli', 'aug', 'sep', 'okt', 'nov', 'des'];
  return Number(iso.slice(8, 10)) + '. ' + m[Number(iso.slice(5, 7)) - 1] + ' ' + iso.slice(0, 4);
}

// I skattesesongen er det fjoråret leseren skal kontrollere.
function usStartaar(idag, forste) {
  var aar = Number(idag.slice(0, 4));
  return Math.max(forste, idag.slice(5) < '07-01' ? aar - 1 : aar);
}

// Trekker ikke kildeskatt på utbytte til aksjonærer i Norge. Samme liste som
// UTEN_KILDESKATT i fetch_stocks.py.
var US_UTEN_KILDESKATT = ['Norge', 'Bermuda', 'Singapore', 'Kypros'];
var US_LAND_MED_PAA = ['Bermuda', 'Marshalløyene', 'Kypros', 'Færøyene', 'Caymanøyene', 'Jersey', 'Guernsey', 'Isle of Man', 'Island', 'Malta', 'Jomfruøyene'];

/**
 * Radene kalkulatoren trenger, bygget av aksjelisten i appen:
 * [ticker, navn, [[ex-dato, beløp, (kapitalandel)]], ({l, n})]. Det er samme form
 * som skattedata() i fetch_stocks.py skriver på siden, og en test holder dem like.
 * `andelFor(aksje, exDato)` gir andelen som er tilbakebetalt kapital.
 */
function usRader(aksjer, andelFor) {
  return (aksjer || []).map(function (a) {
    var betalt = (a.utbetalinger || []).filter(function (p) { return p[0] >= String(US_FORSTE_AAR); }).map(function (p) {
      var andel = andelFor(a, p[0]);
      return andel ? [p[0], p[1], Math.round(andel * 1e4) / 1e4] : [p[0], p[1]];
    });
    if (!betalt.length) return null;
    var land = a.inkorporeringsland || 'Norge', neste = a.ex_dato || '', ekstra = {};
    if (US_UTEN_KILDESKATT.indexOf(land) < 0) ekstra.l = (US_LAND_MED_PAA.indexOf(land) >= 0 ? 'på ' : 'i ') + land;
    if (usKanFlyttes(neste) && neste > betalt[betalt.length - 1][0]) ekstra.n = neste;
    return [a.ticker, a.navn || a.ticker, betalt].concat(Object.keys(ekstra).length ? [ekstra] : []);
  }).filter(Boolean);
}

/**
 * Starter kalkulatoren. På nettsiden lastes skriptet i <head> og kalles rett
 * etter dataene (#us-data), så resultatet er tegnet før siden vises, også på
 * tregt nett. I appen gir `app` dataene selv:
 *
 * { rader, eier: { TICKER: [{ antall, kurs, dato }] }, ticker }
 *
 * `eier` er kjøpene i porteføljen, eldste først. De fylles inn når aksjen
 * velges, og med flere kjøp får brukeren velge mellom dem: skjermingen gjelder
 * den enkelte aksjen, så ett kjøp regnes om gangen.
 */
function usStart(app) {
  var kilde = document.getElementById('us-data');
  if (!kilde && !app) return null;
  function el(id) { return document.getElementById(id); }
  function rens(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }
  var aksjer = {};
  var eier = (app && app.eier) || {};
  (app ? app.rader : JSON.parse(kilde.textContent)).forEach(function (r) {
    aksjer[r[0]] = { ticker: r[0], navn: r[1], betalt: r[2], land: (r[3] || {}).l || '', neste: (r[3] || {}).n || '' };
  });
  var naa = new Date();
  var idag = naa.getFullYear() + '-' + ('0' + (naa.getMonth() + 1)).slice(-2) + '-' + ('0' + naa.getDate()).slice(-2);
  var valgtAar = null, valg = {}, egenKurs = false, venter = false, valgtKjop = 0, utenDato = false, fylt = false;

  // DNB står i HTML-en fra før, så feltet har innhold uten skript. Aksjene
  // brukeren eier, står øverst.
  var velger = el('us-aksje');
  function fyllVelger() {
    var valgt = velger.value, mine = [], andre = [];
    Object.keys(aksjer).map(function (t) { return aksjer[t]; })
      .sort(function (a, b) { return a.navn.localeCompare(b.navn, 'nb'); })
      .forEach(function (a) {
        (eier[a.ticker] ? mine : andre).push('<option value="' + rens(a.ticker) + '">' + rens(a.navn) + ' (' + rens(a.ticker) + ')</option>');
      });
    velger.innerHTML = mine.length
      ? '<optgroup label="Aksjene dine">' + mine.join('') + '</optgroup><optgroup label="Andre aksjer">' + andre.join('') + '</optgroup>'
      : andre.join('');
    if (aksjer[valgt]) velger.value = valgt;
  }
  fyllVelger();
  el('us-dato').max = idag;

  function tall(id) { return parseFloat(String(el(id).value).replace(',', '.')) || 0; }

  function betaltFor(a, dato) {
    return a.betalt.map(function (b, nr) {
      var n = a.ticker + b[0] + nr, v = valg[n] || {};
      return {
        nokkel: n, ex: b[0], belop: b[1],
        kapital: v.kapital != null ? v.kapital : (b[2] || 0),
        aar: v.aar || usSkatteaar(a.ticker, b[0])
      };
      // Kjøper man på ex-datoen eller senere, går utbyttet til den som solgte.
    }).filter(function (b) { return b.ex > dato && b.ex <= idag; });
  }

  // Kjøpet i porteføljen fylles inn. Uten registrert kjøpsdato har vi bare
  // antallet, og da må brukeren rette datoen før svaret betyr noe. Velges en
  // aksje brukeren ikke eier, skal ikke tallene fra den forrige bli stående.
  function fyllKjop(nr) {
    var mine = eier[velger.value] || [], k = mine[nr];
    valgtKjop = nr; utenDato = !!k && !k.dato;
    el('us-kjop').hidden = mine.length < 2;
    el('us-kjop').innerHTML = mine.length < 2 ? '' : mine.map(function (m, i) {
      return '<button type="button" class="kal-knapp" data-kjop="' + i + '" aria-pressed="' + (i === nr) + '">' +
        usKr(m.antall) + ' stk. ' + usDato(m.dato) + '</button>';
    }).join('');
    if (fylt) ['us-antall', 'us-dato'].forEach(function (id) { el(id).value = el(id).defaultValue; });
    fylt = !!k;
    if (!k) return;
    el('us-antall').value = k.antall;
    if (utenDato) return;
    el('us-dato').value = k.dato;
    el('us-kurs').value = String(Math.round(k.kurs * 100) / 100);
    egenKurs = true; venter = false;
    el('us-kurs-note').textContent = mine.length > 1
      ? 'Du har kjøpt ' + mine.length + ' ganger. Her regnes ett kjøp om gangen, fordi skjermingen følger hver aksje.'
      : 'Fylt ut fra porteføljen din. Kursen skal være det du betalte, med kurtasje.';
  }

  function velgAksje(t) {
    velger.value = t; egenKurs = false; venter = false; valgtAar = null; el('us-kurs').value = '';
    fyllKjop(0);
    hentKurs();
  }

  function rad(post, navn, verdi) {
    return '<tr><td>' + navn + (post ? '<span class="us-post">post ' + post + '</span>' : '') +
      '</td><td class="tall">' + verdi + '</td></tr>';
  }

  function tegn() {
    var a = aksjer[velger.value], antall = Math.floor(tall('us-antall')), kurs = tall('us-kurs');
    var dato = el('us-dato').value || '';
    // Mens kursen hentes, tegnes resultatet med en tenkt kurs og holdes skjult,
    // så plassen er satt av og siden ikke hopper når svaret kommer.
    if (venter) kurs = 100;
    el('us-ut').classList.toggle('us-venter', venter);
    var gyldig = a && antall > 0 && kurs > 0 && /^\d{4}-\d\d-\d\d$/.test(dato) && dato <= idag;
    el('us-ut').hidden = !gyldig;
    el('us-mangler').hidden = !!gyldig;
    el('us-for').hidden = !(dato && Number(dato.slice(0, 4)) < US_FORSTE_AAR);
    if (!gyldig) return;

    var kjopsaar = Number(dato.slice(0, 4)), tilAar = Number(idag.slice(0, 4));
    var betalt = betaltFor(a, dato);
    var rader = usBeregn({
      kurs: kurs, kjopsaar: kjopsaar, tilAar: tilAar, betalt: betalt,
      ubrukt: kjopsaar < US_FORSTE_AAR ? tall('us-ubrukt') : 0
    });
    var forste = rader[0].aar;
    if (valgtAar == null || valgtAar < forste) valgtAar = usStartaar(idag, forste);
    var r = rader[valgtAar - forste];

    el('us-aar').innerHTML = rader.map(function (x) {
      return '<button type="button" class="kal-knapp" data-aar="' + x.aar + '" aria-pressed="' + (x.aar === valgtAar) + '">' + x.aar + '</button>';
    }).join('');

    el('us-skatt').textContent = usKr(r.skatt * antall) + ' kr';
    el('us-skatt-note').textContent = usPst(US_SATS) + ' av ' + usKr(r.skattbart * antall) + ' kr';
    el('us-utbytte').textContent = usKr(r.utbytte * antall) + ' kr';
    el('us-utbytte-note').textContent = r.kapital ? 'og ' + usKr(r.kapital * antall) + ' kr i tilbakebetalt kapital' : 'før skatt';
    el('us-fradrag').textContent = usKr(r.brukt * antall) + ' kr';
    el('us-fradrag-note').textContent = 'sparer ' + usKr(r.brukt * antall * US_SATS) + ' kr skatt';
    el('us-ubrukt-ut').textContent = usKr(r.ubrukt * antall) + ' kr';

    var merk = [];
    if (!r.rente.fastsatt) {
      merk.push('Skjermingsrenten for ' + r.aar + ' fastsettes i januar ' + (r.aar + 1) + '. Til da bruker vi satsen for ' +
        r.rente.fra + ', ' + usPst(r.rente.sats) + ', så tallene er et anslag.');
    }
    if (r.aar === tilAar) merk.push('Fradraget forutsetter at du eier aksjene 31. desember.');
    if (a.neste > idag && usSkatteaar(a.ticker, a.neste) === r.aar) {
      merk.push('Utbyttet med ex-dato ' + usDato(a.neste) + ' hører til ' + r.aar +
        ' hvis det er vedtatt før nyttår. Det kommer med her når ex-datoen er passert.');
    }
    if (a.land) {
      merk.push(rens(a.navn) + ' er registrert ' + rens(a.land) + '. Der kan det være trukket kildeskatt. Den er ikke med her, men kan gi kreditfradrag i Norge.');
    }
    el('us-merk').innerHTML = merk.map(function (m) { return '<p>' + m + '</p>'; }).join('');

    var iAar = betalt.filter(function (b) {
      return Math.max(b.aar, forste) === valgtAar || Number(b.ex.slice(0, 4)) === valgtAar;
    });
    el('us-tom').hidden = iAar.length > 0;
    el('us-betalt-ramme').hidden = !iAar.length;
    el('us-tom').textContent = a.navn + ' har ingen utbetaling i ' + valgtAar + ' for aksjer kjøpt ' + usDato(dato) +
      '. Skjermingen for året føres videre.';
    el('us-betalt').innerHTML = iAar.map(function (b) {
      var exAar = Number(b.ex.slice(0, 4)), aar = String(Math.max(b.aar, forste));
      if (usKanFlyttes(b.ex) && exAar > forste) {
        aar = '<select class="us-flytt" data-nokkel="' + b.nokkel + '" aria-label="Skatteår for utbyttet med ex-dato ' + usDato(b.ex) + '">' +
          [exAar - 1, exAar].map(function (y) { return '<option' + (y === b.aar ? ' selected' : '') + '>' + y + '</option>'; }).join('') + '</select>';
      }
      return '<tr' + (Math.max(b.aar, forste) !== valgtAar ? ' class="us-annet"' : '') + '><td>' + usDato(b.ex) + '</td><td class="tall">' +
        usKr(b.belop, 2) + '</td><td class="tall">' + usKr(b.belop * antall) + '</td><td class="tall">' + aar +
        '</td><td class="tall"><label class="us-hake"><input type="checkbox" class="us-kapital" data-nokkel="' + b.nokkel + '"' +
        (b.kapital > 0 ? ' checked' : '') + ' aria-label="Tilbakebetalt kapital, ex-dato ' + usDato(b.ex) + '">' +
        (b.kapital > 0 && b.kapital < 1 ? '<span>' + Math.round(b.kapital * 100) + '\u00a0%</span>' : '') + '</label></td></tr>';
    }).join('');

    el('us-poster-tittel').textContent = 'Per aksje i ' + r.aar;
    el('us-poster').innerHTML =
      rad(310, 'Inngangsverdi', usKr(r.inngang, 2)) +
      rad(311, 'Ubenyttet skjerming fra før', usKr(r.fraFor, 2)) +
      rad(312, 'Skjermingsgrunnlag', usKr(r.grunnlag, 2)) +
      rad(313, 'Årets skjerming (' + usPst(r.rente.sats) + ')', usKr(r.aarets, 2)) +
      rad(314, 'Samlet skjerming', usKr(r.samlet, 2)) +
      rad(320, 'Mottatt utbytte', usKr(r.utbytte, 2)) +
      rad(321, 'Skjerming du får brukt', usKr(r.brukt, 2)) +
      rad(322, 'Skattepliktig utbytte', usKr(r.skattbart, 2)) +
      rad(316, 'Ubenyttet skjerming til neste år', usKr(r.ubrukt, 2));
    el('us-regnestykke').textContent = r.skattbart < 0.005
      ? (r.utbytte ? 'Utbyttet er ikke høyere enn skjermingen, så du betaler ingen skatt av det.' : 'Ingen skattepliktig utbytte i ' + r.aar + '.')
      : usKr(r.skattbart, 2) + ' kr × ' + usKr(antall) + ' aksjer = ' + usKr(r.skattbart * antall) +
      ' kr skattepliktig. Ganget med 1,72 og 22\u00a0% blir det ' + usKr(r.skatt * antall) + ' kr i skatt.';

    el('us-alle').innerHTML = rader.map(function (x) {
      return '<tr><td>' + x.aar + (x.rente.fastsatt ? '' : ' <span class="us-post">anslag</span>') + '</td>' +
        [x.utbytte, x.brukt, x.skattbart, x.skatt].map(function (v) { return '<td class="tall">' + usKr(v * antall) + '</td>'; }).join('') + '</tr>';
    }).join('');
  }

  function hentKurs() {
    var t = velger.value, dato = el('us-dato').value, note = el('us-kurs-note');
    if (egenKurs || !aksjer[t] || !dato) return;
    venter = true;
    fetch('/data/kurs/' + encodeURIComponent(t) + '.json').then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; })
      .then(function (serie) {
        if (velger.value !== t || el('us-dato').value !== dato) return;
        venter = false;
        if (egenKurs) { tegn(); return; }
        var p = usKursVed(serie, dato);
        el('us-kurs').value = p ? String(Math.round(p.k * 100) / 100) : '';
        note.textContent = (utenDato ? 'Porteføljen mangler kjøpsdatoen, så rett den først. ' : '') + (p ? 'Sluttkursen ' + usDato(p.d) + '. Rett den til det du betalte, med kurtasje.'
          : 'Vi har ikke kursen for denne datoen. Skriv inn det du betalte, med kurtasje.');
        tegn();
      });
  }

  velger.addEventListener('change', function () { velgAksje(velger.value); tegn(); });
  el('us-kjop').addEventListener('click', function (e) {
    var k = e.target.closest('[data-kjop]');
    if (!k) return;
    valgtAar = null; fyllKjop(Number(k.dataset.kjop)); tegn();
    el('us-kjop').querySelector('[data-kjop="' + valgtKjop + '"]').focus();
  });
  el('us-dato').addEventListener('change', function () { valgtAar = null; utenDato = false; hentKurs(); tegn(); });
  el('us-kurs').addEventListener('input', function () { egenKurs = true; venter = false; tegn(); });
  el('us-antall').addEventListener('input', tegn);
  el('us-ubrukt').addEventListener('input', tegn);
  el('us-aar').addEventListener('click', function (e) {
    var k = e.target.closest('[data-aar]');
    if (!k) return;
    valgtAar = Number(k.dataset.aar); tegn();
    el('us-aar').querySelector('[data-aar="' + valgtAar + '"]').focus();
  });
  el('us-betalt').addEventListener('change', function (e) {
    var n = e.target.dataset.nokkel;
    if (!n) return;
    valg[n] = valg[n] || {};
    if (e.target.classList.contains('us-kapital')) valg[n].kapital = e.target.checked ? 1 : 0;
    else valg[n].aar = Number(e.target.value);
    var type = e.target.classList.contains('us-kapital') ? '.us-kapital' : '.us-flytt';
    tegn();
    var igjen = el('us-betalt').querySelector(type + '[data-nokkel="' + n + '"]');
    if (igjen) igjen.focus();
  });

  // Appen kaller denne hver gang verktøyet åpnes. Feltene står som brukeren
  // forlot dem, med mindre kjøpene i aksjen er endret eller en annen er valgt.
  if (app) {
    var forste = velger.querySelector('optgroup option') || velger.querySelector('option[value="DNB"]') || velger.options[0];
    velgAksje(aksjer[app.ticker] ? app.ticker : forste.value);
    tegn();
    return {
      oppdater: function (nyeKjop, t) {
        var naa = velger.value, foer = JSON.stringify(eier[naa] || null);
        eier = nyeKjop;
        fyllVelger();
        if (aksjer[t] && t !== naa) velgAksje(t);
        else if (JSON.stringify(eier[naa] || null) !== foer) velgAksje(naa);
        tegn();
      }
    };
  }

  // Knappen «til toppen» står etter skriptet og kobles når siden er lest.
  document.addEventListener('DOMContentLoaded', function () {
    var topp = el('tilbake-topp');
    if (!topp) return;
    window.addEventListener('scroll', function () { topp.classList.toggle('hidden', window.scrollY < 400); }, { passive: true });
    topp.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
  });

  // Aksjesiden lenker hit med tickeren som anker: /verktoy/utbytteskatt/#EQNR.
  function fraAnker() {
    var t = location.hash.slice(1).toUpperCase();
    if (!Object.prototype.hasOwnProperty.call(aksjer, t) || t === velger.value) return false;
    velgAksje(t);
    return true;
  }
  window.addEventListener('hashchange', function () { if (fraAnker()) tegn(); });
  fraAnker();
  tegn();
  return null;
}

if (typeof module !== 'undefined') {
  module.exports = { US_RENTER, US_SATS, usRente, usSkatteaar, usKanFlyttes, usBeregn, usRader, usKursVed, usKr, usPst, usDato, usStartaar };
}
