'use strict';

// ── DITT UTBYTTEÅR ──────────────────────────────────────────────────────────
// En oppsummering av året i noen få kort, med et bilde til slutt som kan deles.
// Vises fra 20. desember til 31. januar for den som har aksjer i porteføljen.
//
// - Tallene bygger på de samme transaksjonene som resten av porteføljen, med
//   utbyttet appen regner ut selv (medBeregnetUtbytte() i portefolje.js).
// - Beløp er skjult til brukeren viser dem, også på bildet.
// - Importen fra Nordnet setter kjøpsdatoen til dagen du importerte. Da
//   mangler alt som ble betalt før den. manglendeUtbetalinger() finner dem, og
//   brukeren avgjør selv om de skal være med. Vi gjetter ikke.
// - Året følger ex-datoen, som i resten av appen.

const UA_NOKKEL = 'utbytteaar';
const UA_FRA_DAG = 20;                 // desember
const UA_LIK_TOLERANSE = 0.005;        // per aksje: under dette er det «det samme»
const UA_MAANEDER = ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli',
  'august', 'september', 'oktober', 'november', 'desember'];

/** Året oppsummeringen gjelder akkurat nå, eller null utenom sesongen. */
function utbytteaarNaa(idag = new Date()) {
  if (idag.getMonth() === 11 && idag.getDate() >= UA_FRA_DAG) return idag.getFullYear();
  if (idag.getMonth() === 0) return idag.getFullYear() - 1;
  return null;
}

/** Utbetalingene for en aksje som [{ex_dato, belop}]. */
function _uaUtbetalinger(aksje) {
  return ((aksje && aksje.utbetalinger) || [])
    .filter(p => Array.isArray(p) && p[0] && Number(p[1]) > 0)
    .map(p => ({ ex_dato: String(p[0]), belop: Number(p[1]) }));
}

/**
 * Utbetalinger i `aar` fra aksjer brukeren eier nå, som kom før det første
 * registrerte kjøpet. Antallet er det brukeren hadde etter den første dagen med
 * kjøp, eller dagens beholdning når ingen kjøp er registrert. `kostbasis` er
 * beregnKostbasis() fra portefolje.js.
 */
function manglendeUtbetalinger(txMap, beholdning, aksjer, aar, idagIso, kostbasis) {
  const ut = [];
  Object.entries(beholdning || {}).forEach(([ticker, eier]) => {
    if (!(Number(eier) > 0)) return;
    const aksje = (aksjer || []).find(a => a.ticker === ticker);
    const egne = ((txMap || {})[ticker] || []).filter(t => !t.beregnet);
    const kjop = egne.filter(t => t.type === 'kjøp').map(t => t.dato || '').sort();
    const forste = kjop[0] || null;
    // Et registrert utbytte dekker utbetalingen, som i beregnedeUtbytter().
    const registrert = egne.filter(t => t.type === 'utbytte' || t.type === 'kapital')
      .map(t => Date.parse(t.dato));
    const antall = forste ? kostbasis(ticker, { [ticker]: egne }, forste).antall : Number(eier);
    if (!(antall > 0)) return;
    _uaUtbetalinger(aksje).forEach(b => {
      if (!b.ex_dato.startsWith(aar + '-') || b.ex_dato > idagIso) return;
      if (forste && b.ex_dato > forste) return;
      const ex = Date.parse(b.ex_dato), dogn = 86400000;
      if (registrert.some(d => d >= ex - 5 * dogn && d <= ex + 45 * dogn)) return;
      ut.push({ ticker, dato: b.ex_dato, antall, kurs: b.belop, type: 'utbytte' });
    });
  });
  return ut;
}

/**
 * Selve året. `txMap` skal ha beregnet utbytte med, `ekstra` er utbetalingene
 * fra manglendeUtbetalinger() når brukeren har valgt å ta dem med.
 *
 * `endring` er prosent mot året før, og bare når brukeren hadde registrert kjøp
 * før fjoråret begynte og ingenting er antatt. Ellers måler den når porteføljen
 * ble lagt inn, ikke utbyttet.
 */
function beregnUtbytteaar(txMap, aksjer, aar, ekstra = []) {
  const alle = [];
  let forsteKjop = null;
  Object.entries(txMap || {}).forEach(([ticker, liste]) => (liste || []).forEach(t => {
    if (t.type === 'kjøp' && t.dato && (!forsteKjop || t.dato < forsteKjop)) forsteKjop = t.dato;
    if (t.type === 'utbytte' || t.type === 'kapital') alle.push({ ...t, ticker });
  }));
  alle.push(...ekstra);
  const belop = t => (Number(t.antall) || 0) * (Number(t.kurs) || 0);
  const iAar = y => alle.filter(t => (t.dato || '').startsWith(y + '-') && belop(t) > 0);
  const poster = iAar(aar);
  const sum = poster.reduce((s, t) => s + belop(t), 0);

  // En utbetaling som er delt i utbytte og kapital, er to rader og én utbetaling.
  const sett = new Set();
  const perMnd = Array(12).fill(0), antallMnd = Array(12).fill(0), perAksje = {};
  poster.forEach(t => {
    const m = Number(t.dato.slice(5, 7)) - 1;
    perMnd[m] += belop(t);
    if (!sett.has(t.ticker + t.dato)) { sett.add(t.ticker + t.dato); antallMnd[m] += 1; }
    perAksje[t.ticker] = (perAksje[t.ticker] || 0) + belop(t);
  });
  const beste = perMnd.indexOf(Math.max(...perMnd));
  const betalere = Object.entries(perAksje).sort((a, b) => b[1] - a[1])
    .map(([ticker, b]) => ({
      ticker, belop: b, andel: sum > 0 ? b / sum * 100 : 0,
      navn: ((aksjer || []).find(a => a.ticker === ticker) || {}).navn || ticker,
    }));

  // Per aksje, uavhengig av hvor mange brukeren eier.
  const mot = { mer: 0, mindre: 0, likt: 0, antall: 0 };
  betalere.forEach(({ ticker }) => {
    const u = _uaUtbetalinger((aksjer || []).find(a => a.ticker === ticker));
    const aarssum = y => u.filter(b => b.ex_dato.startsWith(y + '-')).reduce((s, b) => s + b.belop, 0);
    const naa = aarssum(aar), foer = aarssum(aar - 1);
    if (!(naa > 0 && foer > 0)) return;
    const d = naa / foer - 1;
    mot.antall++;
    if (d > UA_LIK_TOLERANSE) mot.mer++; else if (d < -UA_LIK_TOLERANSE) mot.mindre++; else mot.likt++;
  });

  const fjor = iAar(aar - 1).reduce((s, t) => s + belop(t), 0);
  const kanMales = !ekstra.length && fjor > 0 && forsteKjop && forsteKjop < `${aar - 1}-01-01`;
  return {
    aar, sum, antall: sett.size, betalere, perMnd, antallMnd, beste, fjor,
    mndMedUtbytte: perMnd.filter(v => v > 0).length,
    kapital: poster.filter(t => t.type === 'kapital').reduce((s, t) => s + belop(t), 0),
    endring: kanMales ? (sum / fjor - 1) * 100 : null, mot,
  };
}

// ── Tekst ───────────────────────────────────────────────────────────────────
const _uaKr = v => Math.round(v).toLocaleString('nb-NO') + '\u00a0kr';
const _uaPst = v => Math.round(Math.abs(v)).toLocaleString('nb-NO') + '\u00a0%';
const _uaAntall = (n, en, flere) => `${n}\u00a0${n === 1 ? en : flere}`;
const _uaStor = s => s.charAt(0).toUpperCase() + s.slice(1);
const _uaEndring = v => (Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '\u2212' : '') + _uaPst(v);

/** «5 betalte mer per aksje enn i 2025, 2 mindre og 1 det samme.» */
function motFjoraaretTekst(mot, aar) {
  const deler = [];
  if (mot.mer) deler.push(`${mot.mer} betalte mer per aksje enn i ${aar - 1}`);
  if (mot.mindre) deler.push(mot.mer ? `${mot.mindre} mindre` : `${mot.mindre} betalte mindre per aksje enn i ${aar - 1}`);
  if (mot.likt) deler.push(deler.length ? `${mot.likt} det samme` : `${mot.likt} betalte det samme per aksje som i ${aar - 1}`);
  const siste = deler.pop();
  return `Av ${_uaAntall(mot.antall, 'selskap', 'selskaper')} som betalte begge årene: `
    + (deler.length ? deler.join(', ') + ' og ' : '') + siste + '.';
}

/** Kortene som [{etikett, stort, tekst, visual}]. Ren funksjon, uten DOM. */
function utbytteaarKort(d, visBelop, idagIso, mangler = 0) {
  if (!d.antall) {
    return [{ type: 'spor', etikett: `Ditt utbytteår ${d.aar}`, stort: _uaAntall(mangler, 'utbetaling', 'utbetalinger'),
      tekst: [`Så mange ganger betalte aksjene dine utbytte i ${d.aar} før kjøpsdatoen du har registrert.`] }];
  }
  const kort = [];
  const selskaper = _uaAntall(d.betalere.length, 'selskap', 'selskaper');
  kort.push({
    type: 'sum', etikett: `Ditt utbytteår ${d.aar}`,
    stort: visBelop ? _uaKr(d.sum) : _uaAntall(d.antall, 'utbetaling', 'utbetalinger'),
    tekst: [visBelop ? `${_uaAntall(d.antall, 'utbetaling', 'utbetalinger')} fra ${selskaper}, før skatt.` : `Fra ${selskaper} i porteføljen din.`,
      d.portefolje ? `Gjelder porteføljen «${d.portefolje}».` : '',
      visBelop && d.kapital > 0 ? `Av dette er ${_uaKr(d.kapital)} tilbakebetalt kapital.` : '',
      idagIso < `${d.aar}-12-31` ? 'Året er ikke over ennå, så tallene kan endre seg.' : ''],
  });
  const topp = d.perMnd[d.beste];
  kort.push({
    type: 'maaned', etikett: 'Beste måned', stort: _uaStor(UA_MAANEDER[d.beste]),
    tekst: [`${_uaPst(topp / d.sum * 100)} av årets utbytte${visBelop ? `, ${_uaKr(topp)}` : ''}, fra ${_uaAntall(d.antallMnd[d.beste], 'utbetaling', 'utbetalinger')}.`,
      `Du hadde utbytte i ${d.mndMedUtbytte} av 12 måneder, regnet etter ex-dato.`],
  });
  const s = d.betalere[0];
  kort.push({
    type: 'betaler', etikett: 'Største betaler', stort: s.ticker,
    tekst: [d.betalere.length > 1
      ? `${s.navn} sto for ${_uaPst(s.andel)} av utbyttet ditt${visBelop ? `, ${_uaKr(s.belop)}` : ''}.`
      : `Alt utbyttet ditt kom fra ${s.navn}.`],
  });
  if (d.endring != null || d.mot.antall) {
    const egen = d.endring != null;
    kort.push({
      type: 'endring', etikett: `Mot ${d.aar - 1}`,
      stort: egen ? _uaEndring(d.endring) : `${d.mot.mer} av ${d.mot.antall}`,
      tekst: [
        egen ? (visBelop ? `${_uaKr(d.sum)} mot ${_uaKr(d.fjor)} i ${d.aar - 1}. ` : '') + 'Kjøp og salg teller også med i tallet.'
          : `selskaper betalte mer per aksje enn i ${d.aar - 1}.`,
        egen && d.mot.antall ? motFjoraaretTekst(d.mot, d.aar) : ''],
    });
  }
  kort.push({ type: 'bilde', etikett: 'Del året ditt', stort: '', tekst: [] });
  kort.forEach(k => { k.tekst = k.tekst.filter(Boolean); });
  return kort;
}

// ── Lagring ─────────────────────────────────────────────────────────────────
function _uaLes(aar) {
  try {
    const v = JSON.parse(localStorage.getItem(UA_NOKKEL) || 'null');
    return v && v.aar === aar ? v : { aar };
  } catch { return { aar }; }
}
function _uaLagre(v) { try { localStorage.setItem(UA_NOKKEL, JSON.stringify(v)); } catch { /* privat vindu */ } }

/** Alt som trengs for å tegne, eller null når det ikke er noe å vise. */
function _uaData() {
  const aar = utbytteaarNaa();
  const aksjer = window.alleAksjer || [];
  if (!aar || !aksjer.length || typeof medBeregnetUtbytte !== 'function') return null;
  const pf = hentAktivPF();
  const idagIso = lokalIsoDato(new Date());
  const valg = _uaLes(aar);
  const mangler = manglendeUtbetalinger(pf.transaksjoner, pf.beholdning, aksjer, aar, idagIso, beregnKostbasis);
  const txMap = medBeregnetUtbytte(pf.transaksjoner || {}, aksjer, idagIso);
  const d = beregnUtbytteaar(txMap, aksjer, aar, valg.hele ? mangler : []);
  // Med flere porteføljer må det stå hvilken tallene gjelder.
  if (Object.keys(hentPortefoljer()).length > 1) d.portefolje = pf.navn;
  return d.antall || mangler.length ? { d, valg, mangler: mangler.length, idagIso } : null;
}

// ── Inngangene: kortet øverst i appen og raden under Inntekt ────────────────
function visUtbytteaarInngang() {
  const topp = document.getElementById('utbytteaar-kort');
  const rad = document.getElementById('pf-utbytteaar');
  if (!topp && !rad) return;
  const u = _uaData();
  const html = lukk => `<div class="ua-inngang">
      <div class="ua-inngang-tekst">
        <p class="ua-inngang-tittel">Ditt utbytteår ${u.d.aar}</p>
        <p>${u.d.antall ? `${_uaAntall(u.d.antall, 'utbetaling', 'utbetalinger')} fra ${_uaAntall(u.d.betalere.length, 'selskap', 'selskaper')}.` : 'Se hva aksjene dine betalte i løpet av året.'}</p>
      </div>
      <button type="button" class="ua-knapp" data-ua-apne>Se året</button>
      ${lukk ? `<button type="button" class="ua-lukk" data-ua-skjul aria-label="Skjul utbytteåret">${UA_KRYSS}</button>` : ''}
    </div>`;
  if (topp) {
    const vis = !!u && !u.valg.lukket;
    topp.classList.toggle('hidden', !vis);
    topp.innerHTML = vis ? html(true) : '';
  }
  if (rad) {
    rad.classList.toggle('hidden', !u);
    rad.innerHTML = u ? html(false) : '';
  }
}

const UA_KRYSS = '<svg class="w-5 h-5" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>';

// ── Vinduet ─────────────────────────────────────────────────────────────────
let _uaKortNr = 0, _uaVisBelop = false, _uaBlob = null, _uaTegning = 0;

function apneUtbytteaar() {
  if (!_uaData()) return;
  let v = document.getElementById('utbytteaar-vindu');
  if (!v) {
    v = document.createElement('div');
    v.id = 'utbytteaar-vindu';
    v.className = 'ua-vindu hidden';
    v.setAttribute('role', 'dialog');
    v.setAttribute('aria-modal', 'true');
    v.setAttribute('aria-label', 'Ditt utbytteår');
    v.innerHTML = '<div class="ua-panel" tabindex="-1" data-vindu-fokus></div>';
    document.body.appendChild(v);
    v.addEventListener('click', _uaKlikk);
    v.addEventListener('keydown', e => {
      if (e.key === 'ArrowRight') _uaGaa(1);
      if (e.key === 'ArrowLeft') _uaGaa(-1);
    });
    let x0 = null, y0 = null;
    v.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; }, { passive: true });
    v.addEventListener('touchend', e => {
      if (x0 == null) return;
      const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
      x0 = null;
      if (Math.abs(dx) > 50 && Math.abs(dx) > 2 * Math.abs(dy)) _uaGaa(dx < 0 ? 1 : -1);
    }, { passive: true });
  }
  _uaKortNr = 0;
  _uaVisBelop = false;
  _uaTegn();
  const varApen = vinduApent(v);
  v.classList.remove('hidden');
  flyttFokusInn(v, varApen);
}

function lukkUtbytteaar() {
  const v = document.getElementById('utbytteaar-vindu');
  v?.classList.add('hidden');
  flyttFokusTilbake();
  // Inngangen kan være tegnet på nytt mens vinduet var åpent.
  if (document.activeElement === document.body || v?.contains(document.activeElement)) {
    [...document.querySelectorAll('[data-ua-apne]')].find(x => x.offsetParent !== null)?.focus({ preventScroll: true });
  }
}

function _uaKlikk(e) {
  const knapp = e.target.closest('[data-ua]');
  if (!knapp) { if (e.target.id === 'utbytteaar-vindu') lukkUtbytteaar(); return; }
  const hva = knapp.dataset.ua;
  if (hva === 'lukk') return lukkUtbytteaar();
  if (hva === 'neste') return _uaGaa(1);
  if (hva === 'forrige') return _uaGaa(-1);
  if (hva === 'del' || hva === 'last') return _uaLever(hva === 'del');
  if (hva === 'belop') _uaVisBelop = !_uaVisBelop;
  if (hva === 'hele') {
    const valg = _uaLes(utbytteaarNaa());
    _uaLagre({ ...valg, hele: !valg.hele });
    _uaKortNr = 0;
    visUtbytteaarInngang();
  }
  _uaTegn(hva);
}

function _uaGaa(steg) {
  const u = _uaData();
  if (!u) return;
  const n = utbytteaarKort(u.d, _uaVisBelop, u.idagIso, u.mangler).length;
  const ny = Math.min(n - 1, Math.max(0, _uaKortNr + steg));
  if (ny === _uaKortNr) return;
  _uaKortNr = ny;
  _uaTegn(steg > 0 ? 'neste' : 'forrige');
}

function _uaVisual(k, d) {
  if (k.type === 'maaned') {
    const maks = Math.max(...d.perMnd);
    return `<div class="ua-soyler" aria-hidden="true">${d.perMnd.map((v, i) =>
      `<div${i === d.beste ? ' class="ua-beste"' : v > 0 ? '' : ' class="ua-tom"'}><i style="height:${(v / maks * 100).toFixed(1)}%"></i><span>${UA_MAANEDER[i].charAt(0).toUpperCase()}</span></div>`).join('')}</div>`;
  }
  if (k.type === 'betaler' && d.betalere.length > 1) {
    const maks = d.betalere[0].andel;
    return `<ul class="ua-betalere">${d.betalere.slice(0, 5).map(b =>
      `<li><span>${escHtml(b.ticker)}</span><i style="width:${(b.andel / maks * 100).toFixed(1)}%"></i><b>${_uaPst(b.andel)}</b></li>`).join('')}</ul>`;
  }
  return '';
}

function _uaTegn(fokus) {
  const panel = document.querySelector('#utbytteaar-vindu .ua-panel');
  const u = _uaData();
  if (!panel || !u) return;
  const kort = utbytteaarKort(u.d, _uaVisBelop, u.idagIso, u.mangler);
  _uaKortNr = Math.min(_uaKortNr, kort.length - 1);
  const k = kort[_uaKortNr], sist = _uaKortNr === kort.length - 1, d = u.d;

  // Utbetalingene fra før kjøpsdatoen: bare på første kort, og valget er brukerens.
  let spor = '';
  if (_uaKortNr === 0 && u.mangler) {
    spor = u.valg.hele && d.antall
      ? `<div class="ua-spor"><p>${_uaAntall(u.mangler, 'utbetaling', 'utbetalinger')} fra før kjøpsdatoen din er tatt med.</p><button type="button" data-ua="hele">Ta ut igjen</button></div>`
      : `<div class="ua-spor"><p>${d.antall ? `${_uaAntall(u.mangler, 'utbetaling', 'utbetalinger')} i ${d.aar} kom før kjøpsdatoen du har registrert. ` : ''}Importerer du fra Nordnet, blir datoen satt til dagen du importerte. Eide du aksjene hele året?</p><button type="button" data-ua="hele">Ja, ta dem med</button></div>`;
  }

  const kanDele = k.type === 'bilde' && _uaKanDele();
  panel.innerHTML = `
    <div class="ua-topp">
      <div class="ua-framdrift" aria-hidden="true">${kort.map((_, i) => `<i${i <= _uaKortNr ? ' class="paa"' : ''}></i>`).join('')}</div>
      <button type="button" class="ua-lukk" data-ua="lukk" aria-label="Lukk">${UA_KRYSS}</button>
    </div>
    <div class="ua-kort" aria-live="polite">
      <p class="ua-etikett">${escHtml(k.etikett)}</p>
      ${k.stort ? `<p class="ua-stort">${escHtml(k.stort)}</p>` : ''}
      ${k.tekst.map(t => `<p>${escHtml(t)}</p>`).join('')}
      ${k.type === 'bilde' ? '<div class="ua-bilde"><canvas width="1080" height="1350" role="img" aria-label="Bilde med oppsummeringen av året ditt"></canvas></div>' : _uaVisual(k, d)}
      ${spor}
    </div>
    <div class="ua-bunn">
      ${d.antall ? `<button type="button" class="ua-belop" data-ua="belop" aria-pressed="${_uaVisBelop}">${_uaVisBelop ? 'Skjul beløp' : 'Vis beløp'}</button>` : ''}
      <span class="ua-nav">
        ${_uaKortNr > 0 ? '<button type="button" class="ua-tilbake" data-ua="forrige">Forrige</button>' : ''}
        ${!sist ? '<button type="button" class="ua-knapp" data-ua="neste">Neste</button>'
          : k.type === 'bilde' ? `<button type="button" class="ua-knapp" data-ua="${kanDele ? 'del' : 'last'}">${kanDele ? 'Del bildet' : 'Last ned'}</button>` : ''}
      </span>
    </div>`;
  if (k.type === 'bilde') _uaTegnBilde(panel.querySelector('canvas'), d);
  // Knappen som ble trykket, er tegnet på nytt. Uten dette havner fokus på siden bak.
  if (fokus) (panel.querySelector(`[data-ua="${fokus}"]`) || panel.querySelector('.ua-bunn .ua-knapp') || panel).focus({ preventScroll: true });
}

// ── Bildet ──────────────────────────────────────────────────────────────────
async function _uaTegnBilde(canvas, d) {
  const nr = ++_uaTegning;
  _uaBlob = null;
  try { await Promise.all(['600 40px Inter', '700 40px Inter'].map(f => document.fonts.load(f))); } catch { /* systemfont */ }
  if (nr !== _uaTegning) return;
  const c = canvas.getContext('2d'), B = 1080, V = 84, H = B - V;
  const skriv = (t, x, y, str, vekt, farge, just = 'left', maks = H - V) => {
    c.textAlign = just; c.fillStyle = farge;
    do { c.font = `${vekt} ${str}px Inter, system-ui, sans-serif`; str -= 2; } while (c.measureText(t).width > maks && str > 20);
    c.fillText(t, x, y);
  };
  const LYS = '#f3f7f5', DEMPET = '#9cc2ad', GRONN = '#6fa98a';
  c.fillStyle = '#0f251b'; c.fillRect(0, 0, B, 1350);
  skriv('exday.no', V, 126, 38, 700, LYS);
  skriv(`Mitt utbytteår ${d.aar}`, V, 262, 52, 600, DEMPET);
  skriv(_uaVisBelop ? _uaKr(d.sum) : _uaAntall(d.antall, 'utbetaling', 'utbetalinger'), V, 392, 130, 700, LYS);
  skriv(_uaVisBelop ? `${_uaAntall(d.antall, 'utbetaling', 'utbetalinger')} fra ${_uaAntall(d.betalere.length, 'selskap', 'selskaper')}` : `fra ${_uaAntall(d.betalere.length, 'selskap', 'selskaper')}`, V, 462, 42, 600, DEMPET);

  const maks = Math.max(...d.perMnd), bunn = 850, hoyde = 270, steg = (H - V) / 12;
  d.perMnd.forEach((v, i) => {
    const x = V + i * steg, h = v > 0 ? Math.max(8, v / maks * hoyde) : 4;
    c.fillStyle = v > 0 ? (i === d.beste ? LYS : GRONN) : '#27493a';
    c.fillRect(x + 6, bunn - h, steg - 12, h);
    skriv(UA_MAANEDER[i].charAt(0).toUpperCase(), x + steg / 2, bunn + 46, 30, 600, i === d.beste ? LYS : DEMPET, 'center');
  });

  const rader = [['Beste måned', _uaStor(UA_MAANEDER[d.beste])],
    ['Største betaler', d.betalere.length > 1 ? `${d.betalere[0].ticker}, ${_uaPst(d.betalere[0].andel)}` : d.betalere[0].ticker]];
  if (d.endring != null) rader.push([`Mot ${d.aar - 1}`, _uaEndring(d.endring)]);
  else if (d.mot.antall) rader.push([`Betalte mer enn i ${d.aar - 1}`, `${d.mot.mer} av ${d.mot.antall}`]);
  rader.forEach(([navn, verdi], i) => {
    const y = 1010 + i * 92;
    c.fillStyle = '#27493a'; c.fillRect(V, y - 62, H - V, 2);
    skriv(navn, V, y, 40, 600, DEMPET);
    skriv(verdi, H, y, 44, 700, LYS, 'right', 460);
  });
  skriv('Regnet etter ex-dato, før skatt', V, 1290, 28, 600, DEMPET);
  canvas.toBlob(b => { if (nr === _uaTegning) _uaBlob = b; }, 'image/png');
}

function _uaFil() { return new File([_uaBlob || new Blob([])], `mitt-utbytteaar-${utbytteaarNaa()}.png`, { type: 'image/png' }); }
function _uaKanDele() {
  // Bare på berøringsskjerm: på PC er en fil mer nyttig enn delevinduet.
  try { return matchMedia('(pointer: coarse)').matches && !!navigator.canShare && navigator.canShare({ files: [_uaFil()] }); } catch { return false; }
}

async function _uaLever(del) {
  if (!_uaBlob) return;
  const fil = _uaFil();
  if (del) {
    try { await navigator.share({ files: [fil] }); return; } catch (e) { if (e.name === 'AbortError') return; }
  }
  const url = URL.createObjectURL(fil);
  const a = document.createElement('a');
  a.href = url; a.download = fil.name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

if (typeof document !== 'undefined' && document.addEventListener) {
  document.addEventListener('click', e => {
    if (e.target.closest?.('[data-ua-apne]')) return apneUtbytteaar();
    if (e.target.closest?.('[data-ua-skjul]')) {
      const aar = utbytteaarNaa();
      _uaLagre({ ..._uaLes(aar), lukket: true });
      visUtbytteaarInngang();
    }
  });
}

if (typeof module !== 'undefined') module.exports = { utbytteaarNaa, manglendeUtbetalinger, beregnUtbytteaar, utbytteaarKort, motFjoraaretTekst };
