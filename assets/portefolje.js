'use strict';

// Dagens dato i lokal tid, «ÅÅÅÅ-MM-DD». toISOString() gir UTC-datoen, som
// i Norge er gårsdagen mellom midnatt og kl. 01 (vinter) eller 02 (sommer):
// en transaksjon registrert da fikk gårsdagens dato.
function _idagIso(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

// Holder styr på hvilke detail-rader som er åpne på tvers av re-renders
const _aapneDetailRader = new Set();

// Lagrer OSEBX-tilstand for periodebytte uten full re-render av portefølje
let _pfOsebxState = null;

// Ukentlig OSEBX fem år tilbake (data/kurs/OSEBX.json). Den daglige serien i
// aksjer.json dekker to år, og et kjøp i 2022 ble stille målt mot OSEBX fra
// oktober 2024 — med datolinjen «1. okt. – 2. okt.» uten årstall, som så ut
// som én dag (2026-10-06). Lastes bare når første kjøp er eldre enn den.
let _osebxUkentlig = null;

function _osebxSerie() {
  if (!_osebxUkentlig) return osebxHistorikk;
  const forsteDaglig = Object.keys(osebxHistorikk).sort()[0] || '9999';
  const ut = {};
  for (const [d, v] of Object.entries(_osebxUkentlig)) if (d < forsteDaglig) ut[d] = v;
  return Object.assign(ut, osebxHistorikk);
}

function _lastOsebxUkentlig() {
  if (_osebxUkentlig || typeof hentKursHistorikk !== 'function') return;
  _osebxUkentlig = {};   // hindrer dobbel henting mens den første pågår
  hentKursHistorikk({ ticker: 'OSEBX' }).then(liste => {
    liste.forEach(p => { if (p && p.d && p.k > 0) _osebxUkentlig[p.d] = p.k; });
    if (_pfOsebxState) _oppdaterOsebxPeriode(_pfOsebxState.aktivPeriode);
  });
}

/**
 * FIFO-kostbasis for én aksje (sktl. § 10-36), og det som trengs for skatten.
 *
 * `tilDato` (ISO) tar bare med transaksjoner til og med den datoen — slik
 * finnes beholdning og inngangsverdi ved årsslutt for skjermingsfradraget.
 *
 * Tre transaksjonstyper påvirker skatten ulikt:
 * - **utbytte** er skattepliktig når det utbetales.
 * - **kapital** — tilbakebetaling av innbetalt kapital — er ikke det. Den
 *   trekkes fra inngangsverdien til aksjene den gjelder (eldste først, samme
 *   FIFO som salg). Overstiger den inngangsverdien, blir inngangsverdien
 *   negativ, og alt kommer med i gevinsten ved salg (sktl. § 10-35, Skatte-ABC
 *   A-6-7.1). Til 2026-10-10 skattla vi det overskytende som utbytte; det er
 *   regelen et høringsforslag fra 2025 ville innføre, ikke gjeldende rett.
 *   `skjermingsgrunnlag` regner en negativ inngangsverdi som 0.
 * - **salg** realiserer gevinst eller tap mot de eldste lottenes inngangsverdi,
 *   redusert for eventuell tilbakebetaling (`realisert`).
 */
function beregnKostbasis(ticker, txMap, tilDato) {
  const tx = txMap !== undefined
    ? (txMap[ticker] || [])
    : _medBeregnet(ticker, hentTransaksjoner()[ticker], window.alleAksjer || [], _idagIso());
  // Krever kronologisk rekkefølge — sortér på dato (stabil ved lik dato).
  const sortert = tx.slice()
    .filter(t => !tilDato || (t.dato || '') <= tilDato)
    .sort((a, b) => (a.dato || '').localeCompare(b.dato || ''));
  const lotter = [];  // { antall, kurs, dato, utbytte } — eldste først; kurs er inngangsverdi per aksje
  let mottattUtbytte = 0, mottattKapital = 0;
  const realisert = [];          // { dato, antall, salgssum, kostpris, gevinst }
  sortert.forEach(t => {
    if (t.type === 'kjøp') {
      lotter.push({ antall: t.antall, kurs: t.kurs, dato: t.dato, utbytte: 0 });
    } else if (t.type === 'salg') {
      let rest = t.antall, kostpris = 0, solgtTotalt = 0;
      while (rest > 0 && lotter.length > 0) {
        const lott  = lotter[0];
        const solgt = Math.min(rest, lott.antall);
        kostpris   += solgt * lott.kurs;
        solgtTotalt += solgt;
        lott.utbytte *= 1 - solgt / lott.antall;   // utbyttet på de solgte følger med ut
        lott.antall -= solgt;
        rest        -= solgt;
        if (lott.antall === 0) lotter.shift();
      }
      if (solgtTotalt > 0) {
        const salgssum = solgtTotalt * t.kurs;
        realisert.push({ dato: t.dato, antall: solgtTotalt, salgssum, kostpris, gevinst: salgssum - kostpris });
      }
    } else if (t.type === 'utbytte') {
      mottattUtbytte += t.antall * t.kurs;
      // Fordelt på de eldste aksjene, så det går an å si hva de aksjene
      // brukeren fortsatt eier, har gitt.
      let rest = t.antall;
      for (const lott of lotter) {
        const med = Math.min(rest, lott.antall);
        if (med <= 0) break;
        lott.utbytte += med * t.kurs;
        rest -= med;
      }
    } else if (t.type === 'kapital') {
      mottattKapital += t.antall * t.kurs;
      // Trekk beløpet per aksje fra de `antall` eldste aksjene. En lott som
      // bare delvis omfattes, deles i to. Inngangsverdien kan bli negativ.
      // Tilbakebetaling på aksjer uten registrert kjøp har ingen
      // inngangsverdi vi kan trekke fra, og gir heller ingen skatt nå.
      let rest = t.antall;
      for (let i = 0; i < lotter.length && rest > 0; i++) {
        const lott = lotter[i];
        if (lott.antall > rest) {
          const utbyttePer = lott.utbytte / lott.antall;
          lotter.splice(i + 1, 0, { ...lott, antall: lott.antall - rest, utbytte: utbyttePer * (lott.antall - rest) });
          lott.utbytte = utbyttePer * rest;
          lott.antall = rest;
        }
        lott.kurs -= t.kurs;
        rest -= lott.antall;
      }
    }
  });
  let antall = 0, totalKost = 0, skjermingsgrunnlag = 0, utbytteEide = 0;
  lotter.forEach(l => {
    utbytteEide += l.utbytte;
    antall += l.antall;
    totalKost += l.antall * l.kurs;
    skjermingsgrunnlag += l.antall * Math.max(0, l.kurs);
  });
  const vwap = antall > 0 ? totalKost / antall : 0;
  return { antall, totalKost, vwap, skjermingsgrunnlag, mottattUtbytte, utbytteEide, mottattKapital, realisert, lotter };
}

// ── Hvilket skatteår et utbytte hører til ─────────────────────────────────
// Utbytte tas til inntekt det året det vedtas, uansett når det betales
// (Skatte-ABC T-4-4.6.1). Ex-datoen er i samme år for nesten alle. Regelen står i
// utbytteskatt.js, som appen laster før denne filen, så kalkulatoren og
// Skatt-fanen ikke kan gi ulike år. Mangler filen, for eksempel fordi
// nettleseren har en eldre side liggende, brukes året i ex-datoen.
const skatteaarFor = typeof usSkatteaar === 'function' ? usSkatteaar
  : typeof require === 'function' ? require('./utbytteskatt.js').usSkatteaar
  : (_ticker, dato) => Number(dato.slice(0, 4));

/**
 * Utbyttene for én aksje fordelt på skatteår: [{aar, belop, dato}]. Er
 * utbyttet vedtatt året før, hører bare aksjene brukeren eide ved nyttår dit.
 * De som er kjøpt senere, kan ikke skattlegges før man eide dem.
 */
function _utbyttePerSkatteaar(ticker, txMap) {
  const liste = txMap[ticker] || [], ut = [];
  liste.filter(t => t.type === 'utbytte' && t.dato).forEach(t => {
    const exAar = Number(t.dato.slice(0, 4)), vedtatt = skatteaarFor(ticker, t.dato);
    let tidlig = vedtatt === exAar ? 0 : t.antall;
    if (tidlig && liste.some(k => k.type === 'kjøp' && (k.dato || '') <= t.dato)) {
      tidlig = Math.min(t.antall, beregnKostbasis(ticker, txMap, `${vedtatt}-12-31`).antall);
    }
    if (tidlig > 0) ut.push({ aar: vedtatt, belop: tidlig * t.kurs, dato: t.dato });
    if (t.antall > tidlig) ut.push({ aar: exAar, belop: (t.antall - tidlig) * t.kurs, dato: t.dato });
  });
  return ut;
}

/** Årene skattekortet kan vise, fra det første med en transaksjon til det siste. */
function skatteaarListe(txMap) {
  const aar = [];
  Object.entries(txMap || {}).forEach(([ticker, liste]) => {
    (liste || []).forEach(t => { if (t.dato) aar.push(Number(t.dato.slice(0, 4))); });
    _utbyttePerSkatteaar(ticker, txMap).forEach(u => aar.push(u.aar));
  });
  if (!aar.length) return [];
  const ut = [];
  for (let y = Math.min(...aar); y <= Math.max(...aar); y++) ut.push(y);
  return ut;
}

/** Kunngjorte utbytter som hører til `aar`, men som ikke har gått ex ennå. */
function kommendeUtbytteIAaret(txMap, aksjer, aar, idagIso) {
  return Object.keys(txMap || {}).map(ticker => {
    const ex = ((aksjer || []).find(a => a.ticker === ticker) || {}).ex_dato || '';
    if (!(ex > idagIso) || Number(ex.slice(0, 4)) === aar || skatteaarFor(ticker, ex) !== aar) return null;
    return beregnKostbasis(ticker, txMap, `${aar}-12-31`).antall > 0
      && beregnKostbasis(ticker, txMap).antall > 0 ? { ticker, dato: ex } : null;
  }).filter(Boolean);
}

/**
 * Skatteåret `aar` for en hel portefølje, ut fra registrerte transaksjoner.
 *
 * Per aksje: mottatt utbytte, tilbakebetalt kapital (ikke skattepliktig ved
 * utbetaling, se beregnKostbasis()), skjermingsfradrag og realisert gevinst/tap.
 *
 * - **Skjerming gis bare for aksjer eid 31.12**, beregnet av inngangsverdien da,
 *   med årets sats fra skjermingsrenteFor(). Den kan bare brukes mot utbytte på
 *   *samme* aksje; det som ikke brukes, framføres (`ubruktSkjerming`) — det
 *   følger vi ikke over flere år, og det står i kortet.
 * - **Utbytte hører til året det er vedtatt** (skatteaarFor()). `flyttet` er
 *   utbyttene som derfor står i et annet år enn ex-datoen, inn i eller ut av `aar`.
 * - **Tap trekkes fra** — netto negativ gir et fradrag, ikke null.
 * - Ingenting gjettes: en aksje uten registrerte transaksjoner er ikke med.
 */
function beregnSkatteaar(txMap, aar, rente, skattesats) {
  const fra = `${aar}-01-01`, til = `${aar}-12-31`;
  const iAar = d => d >= fra && d <= til;
  const rader = [], flyttet = [];
  Object.keys(txMap || {}).forEach(ticker => {
    const liste = txMap[ticker] || [];
    const kb = beregnKostbasis(ticker, txMap, til);
    const fordelt = _utbyttePerSkatteaar(ticker, txMap);
    const utbytte = fordelt.filter(u => u.aar === aar).reduce((s, u) => s + u.belop, 0);
    fordelt.forEach(u => {
      const exAar = Number(u.dato.slice(0, 4));
      if (u.aar === exAar || (u.aar !== aar && exAar !== aar)) return;
      const delt = fordelt.some(v => v.dato === u.dato && v.aar === exAar);
      flyttet.push({ ticker, dato: u.dato, aar: u.aar, delt });
    });
    const kapital = liste.filter(t => t.type === 'kapital' && iAar(t.dato)).reduce((s, t) => s + t.antall * t.kurs, 0);
    const salg = kb.realisert.filter(r => iAar(r.dato));
    const gevinst = salg.reduce((s, r) => s + r.gevinst, 0);
    const skjerming = kb.antall > 0 ? kb.skjermingsgrunnlag * rente : 0;
    const grunnlag = utbytte;
    const bruktSkjerming = Math.min(skjerming, grunnlag);
    if (!utbytte && !kapital && !salg.length && !skjerming) return;
    rader.push({
      ticker, utbytte, kapital, gevinst, salg,
      skjerming, bruktSkjerming, ubruktSkjerming: skjerming - bruktSkjerming,
      skattbartUtbytte: grunnlag - bruktSkjerming,
    });
  });
  rader.sort((a, b) => a.ticker.localeCompare(b.ticker, 'nb'));
  const sum = k => rader.reduce((s, r) => s + r[k], 0);
  const skattbartUtbytte = sum('skattbartUtbytte');
  const gevinst = sum('gevinst');
  const grunnlag = skattbartUtbytte + gevinst;
  return {
    aar, rader, flyttet,
    utbytte: sum('utbytte'), kapital: sum('kapital'),
    skjerming: sum('skjerming'), bruktSkjerming: sum('bruktSkjerming'), ubruktSkjerming: sum('ubruktSkjerming'),
    skattbartUtbytte, gevinst, grunnlag,
    skatt: grunnlag * skattesats,   // negativ = fradrag
  };
}

/**
 * Skatt på forventet utbytte etter aksjonærmodellen, posisjon for posisjon.
 *
 * `poster` er [{ brutto, kostbasis, kapitalAndel }]. To ting skiller dette fra
 * den gamle utregningen, som trakk 37,84 % av summen minus samlet skjerming:
 *
 * - **Tilbakebetaling av innbetalt kapital er ikke skattepliktig ved
 *   utbetaling** — den reduserer inngangsverdien og skattlegges som gevinst
 *   ved salg. Åtte selskaper betaler slik i dag (STST, ATEA, SATS m.fl.), og
 *   porteføljen viste skatt på alt sammen. `kapitalAndel` kommer fra
 *   `kapitalAndel()` i ui.js, som leser selskapets siste utbyttemelding.
 * - **Skjermingsfradraget gjelder aksjen det er beregnet for.** Ubrukt
 *   skjerming på én aksje kan ikke trekkes fra utbytte på en annen, så en
 *   posisjon med stor kostpris og lite utbytte skal ikke senke skatten på
 *   resten av porteføljen. Skjerming brukes heller ikke mot den delen som er
 *   tilbakebetaling — den er ikke skattepliktig i utgangspunktet.
 */
function beregnUtbytteskatt(poster, skattesats, skjermingsrente) {
  let brutto = 0, kapital = 0, skattbart = 0;
  (poster || []).forEach(p => {
    const b = Number(p && p.brutto) || 0;
    if (b <= 0) return;
    const andel = Math.min(1, Math.max(0, Number(p.kapitalAndel) || 0));
    const kap = b * andel;
    const skjerming = Math.max(0, Number(p.kostbasis) || 0) * skjermingsrente;
    brutto += b;
    kapital += kap;
    skattbart += Math.max(0, b - kap - skjerming);
  });
  const skatt = skattbart * skattesats;
  return { brutto, kapital, skattbart, skatt, netto: brutto - skatt };
}

function _skatteposter(beholdning, bruttoPerTicker) {
  return beholdning.map(a => ({
    ticker: a.ticker,
    brutto: bruttoPerTicker ? (bruttoPerTicker[a.ticker] || 0) : a.forv_ar,
    kostbasis: beregnKostbasis(a.ticker).skjermingsgrunnlag,
    kapitalAndel: typeof kapitalAndel === 'function' ? kapitalAndel(a) : 0,
  }));
}



// ── MOTTATT UTBYTTE, REGNET UT AV APPEN ─────────────────────────────────────
// Kostbasis, avkastning, IRR og skatteåret bygget før bare på utbytte
// brukeren selv hadde registrert. Det var dobbeltarbeid: megleren har
// tallene, og appen vet alt som trengs. Transaksjonene sier hvor mange aksjer
// brukeren eide dagen før hver ex-dato, og dataene har hver utbetaling med
// dato og beløp (`utbetalinger`, seks år tilbake). Utbyttet regnes derfor ut
// og legges inn som beregnede transaksjoner der det trengs, uten å lagres.
//
// - Bare for aksjer med registrerte kjøp eller salg. Uten kjøpsdato vet vi
//   ikke hva brukeren eide da, og et anslag ville vært en påstand om pengene
//   deres.
// - En utbetaling brukeren har registrert selv, går foran: en utbytte- eller
//   kapitaltransaksjon fra fem dager før ex-datoen til 45 dager etter dekker
//   den, men aldri lenger enn til neste utbetaling. Slik retter man et beløp
//   etter kildeskatt.
// - Tilbakebetalt kapital settes på utbetalingene selskapets nyeste melding
//   gjelder: alle etter den, siden én melding kan dekke flere (Atea, mai og
//   november 2026). Eldre utbetalinger regnes som utbytte, og kortet for
//   skatteåret sier fra når det kan være feil. Er bare en del kapital
//   (CMB.TECH), blir utbetalingen to rader.
// - Beløpet er Yahoos kronebeløp per aksje, før eventuell kildeskatt, og
//   datoen er ex-datoen.

const BEREGNET_FOR_EX_DAGER = 5;
const BEREGNET_ETTER_EX_DAGER = 45;
// Meldingen kan komme noen dager etter ex-datoen når den fastsetter kronebeløpet.
// Samme tall og regel som kapital_per_utbetaling() i fetch_stocks.py.
const KAPITAL_ETTER_EX_DAGER = 10;

/** Andelen kapital i utbetalingen med denne ex-datoen, 0 når vi ikke vet. */
function _kapitalAndelFor(aksje, exDato) {
  const melding = aksje && aksje.kapital_tilbake && aksje.kapital_tilbake.melding_dato;
  if (!melding || typeof kapitalAndel !== 'function') return 0;
  return exDato >= _leggTilDager(melding, -KAPITAL_ETTER_EX_DAGER) ? kapitalAndel(aksje) : 0;
}

/** Utbetalingene for en aksje som [{ex_dato, belop}], eldste først. */
function _utbetalingerFor(aksje) {
  if (Array.isArray(aksje.utbetalinger) && aksje.utbetalinger.length) {
    return aksje.utbetalinger
      .filter(p => Array.isArray(p) && p[0] && Number(p[1]) > 0)
      .map(p => ({ ex_dato: String(p[0]), belop: Number(p[1]) }));
  }
  // Før datajobben har skrevet `utbetalinger`: de siste 12 månedene.
  return (aksje.utbytte_12m_liste || [])
    .filter(b => b && b.ex_dato && Number(b.belop) > 0)
    .map(b => ({ ex_dato: b.ex_dato, belop: Number(b.belop) }));
}

/**
 * Utbetalinger brukeren har fått og ikke registrert selv, for én aksje.
 * Returnerer transaksjoner {id, dato, antall, kurs, type, beregnet: true}.
 */
function beregnedeUtbytter(aksje, txListe, idagIso) {
  if (!aksje || !aksje.ticker) return [];
  const tx = txListe || [];
  if (!tx.some(t => t.type === 'kjøp' || t.type === 'salg')) return [];
  const betalt = _utbetalingerFor(aksje)
    .filter(b => b.ex_dato <= idagIso)
    .sort((x, y) => x.ex_dato.localeCompare(y.ex_dato));
  if (!betalt.length) return [];
  const ticker = aksje.ticker;
  const egne = tx.filter(t => (t.type === 'utbytte' || t.type === 'kapital') && !t.beregnet)
    .map(t => t.dato || '').sort();
  const brukt = new Set();
  const ut = [];
  betalt.forEach((b, i) => {
    const fra = _leggTilDager(b.ex_dato, -BEREGNET_FOR_EX_DAGER);
    let til = _leggTilDager(b.ex_dato, BEREGNET_ETTER_EX_DAGER);
    if (betalt[i + 1]) {
      const forNeste = _leggTilDager(betalt[i + 1].ex_dato, -BEREGNET_FOR_EX_DAGER);
      if (forNeste < til) til = forNeste;
    }
    const treff = egne.findIndex((d, j) => !brukt.has(j) && d >= fra && d < til);
    if (treff >= 0) { brukt.add(treff); return; }
    const antall = beregnKostbasis(ticker, { [ticker]: tx.filter(t => !t.beregnet) },
      _leggTilDager(b.ex_dato, -1)).antall;
    if (!(antall > 0)) return;
    const andel = _kapitalAndelFor(aksje, b.ex_dato), kapital = andel >= 0.99 ? b.belop : b.belop * andel;
    const rad = { id: `beregnet-${ticker}-${b.ex_dato}`, dato: b.ex_dato, antall, beregnet: true };
    if (kapital < b.belop) ut.push({ ...rad, kurs: b.belop - kapital, type: 'utbytte' });
    if (kapital > 0) ut.push({ ...rad, id: rad.id + '-kapital', kurs: kapital, type: 'kapital' });
  });
  return ut;
}

/** Transaksjonslisten for én aksje med beregnet utbytte lagt til, sortert på dato. */
function _medBeregnet(ticker, liste, aksjer, idagIso) {
  const aksje = (aksjer || []).find(a => a.ticker === ticker);
  const egne = (liste || []).filter(t => !t.beregnet);
  const beregnet = beregnedeUtbytter(aksje, egne, idagIso);
  if (!beregnet.length) return egne;
  return egne.concat(beregnet).sort((a, b) => (a.dato || '').localeCompare(b.dato || ''));
}

/** Hele transaksjonskartet med beregnet utbytte. Lagres aldri. */
function medBeregnetUtbytte(txMap, aksjer, idagIso) {
  const ut = {};
  Object.entries(txMap || {}).forEach(([ticker, liste]) => {
    ut[ticker] = _medBeregnet(ticker, liste, aksjer, idagIso);
  });
  return ut;
}

/** Den aktive porteføljens transaksjoner med beregnet utbytte, til utregninger. */
function hentTransaksjonerMedUtbytte() {
  return medBeregnetUtbytte(hentTransaksjoner(), window.alleAksjer || [], _idagIso());
}


// Leser "Ny transaksjon"-skjemaet i en detail-rad og registrerer transaksjonen.
// Delt av kortvisning (mobil) og tabellvisning (desktop) sine onclick-handlere.
function _registrerTransaksjonFraRad(leggTilBtn, rad) {
  const ticker  = leggTilBtn.dataset.ticker;
  const type    = rad.querySelector('.pf-detail-type').value;
  const datoRaw = rad.querySelector('.pf-detail-dato').value;
  const dato    = datoRaw || _idagIso();
  const antall  = parseInt(rad.querySelector('.pf-detail-antall').value, 10);
  const kurs    = parseFloat(rad.querySelector('.pf-detail-kurs').value);
  if (!antall || antall < 1 || !kurs || kurs <= 0) return;

  const txData = hentTransaksjoner();

  // Salg kan ikke overstige gjeldende beholdning. Uten denne sjekken tømmer
  // beregnKostbasis() FIFO-lottene og kaster resten av salgsantallet uten
  // varsel — en skrivefeil (1000 i stedet for 100) gir da bare 0 i
  // beholdning, uten forklaring på hvorfor.
  if (type === 'salg') {
    const eidAntall = beregnKostbasis(ticker, txData).antall;
    if (antall > eidAntall) {
      alert(`Kan ikke selge ${antall} aksjer — du eier ${eidAntall}.`);
      return;
    }
  }

  if (!txData[ticker]) txData[ticker] = [];
  txData[ticker].push({ id: Date.now().toString(), dato, antall, kurs, type });
  txData[ticker].sort((a, b) => a.dato.localeCompare(b.dato));
  lagreTransaksjoner(txData);
  _aapneDetailRader.add(ticker);
  visPortefolje();
}


// Bygger HTML-innholdet for en rad sin detail-panel (kostbasis + tx-form + logg)
function byggDetailHtml(ticker, kb, marked) {
  const fmtKr   = v => v.toLocaleString('nb-NO', { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + '\u00a0kr';
  const fmtKurs = v => v.toLocaleString('nb-NO', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const txListe = _medBeregnet(ticker, hentTransaksjoner()[ticker], window.alleAksjer || [], _idagIso())
    .slice().sort((a, b) => b.dato.localeCompare(a.dato));

  const harKb  = kb && kb.antall > 0 && kb.totalKost > 0;
  const gevinst = harKb ? marked - kb.totalKost : null;
  const gevPct  = harKb && kb.totalKost > 0 ? (gevinst / kb.totalKost * 100) : null;
  const gevFarge = gevinst !== null
    ? (gevinst >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-500') : '';

  const kostbasisHtml = harKb ? `
    <div class="flex flex-wrap gap-x-4 gap-y-1 text-xs py-2 border-b border-gray-100 dark:border-gray-800">
      <span class="text-gray-500 dark:text-gray-400">Sn.kurs: <span class="font-medium text-gray-700 dark:text-gray-300">${kb.vwap.toLocaleString('nb-NO', { maximumFractionDigits: 2 })} kr</span></span>
      <span class="text-gray-500 dark:text-gray-400">Kostpris: <span class="font-medium text-gray-700 dark:text-gray-300">${fmtKr(kb.totalKost)}</span></span>
      <span class="text-gray-500 dark:text-gray-400">Gev./tap: <span class="font-semibold ${gevFarge}">${gevinst >= 0 ? '+' : ''}${fmtKr(gevinst)} (${gevPct >= 0 ? '+' : ''}${fmtPst(gevPct, 1)})</span></span>
      ${kb.mottattUtbytte > 0 ? `<span class="text-gray-500 dark:text-gray-400">Utbytte mottatt: <span class="font-medium text-gray-900 dark:text-gray-100">${fmtKr(kb.mottattUtbytte)}</span></span>` : ''}
    </div>` : '';

  const idag = _idagIso();
  const beholdningAntall = hentPF()[ticker] || '';
  // Selskapets siste utbyttemelding sier tilbakebetaling — si fra, men la
  // brukeren velge type per utbetaling: et selskap kan veksle (BOR, HUNT).
  const aksjen = (window.alleAksjer || []).find(x => x.ticker === ticker);
  const kapitalHint = aksjen && typeof kapitalAndel === 'function' && kapitalAndel(aksjen) > 0
    ? `<p class="text-xs text-gray-500 dark:text-gray-400 -mt-1">Siste utbyttemelding fra selskapet sier at utbetalingen ${kapitalAndel(aksjen) >= 0.99 ? 'er' : 'delvis er'} tilbakebetaling av innbetalt kapital. Den trekkes fra kostprisen i stedet for å skattlegges som utbytte. Appen gjør det selv når kjøpet er registrert.</p>`
    : '';
  const prefillKurs = kb && kb.vwap > 0 ? kb.vwap.toFixed(2) : '';

  const txLoggHtml = txListe.length > 0
    ? txListe.map(t => {
        const isKjøp    = t.type === 'kjøp';
        const isUtbytte = t.type === 'utbytte';
        const isKapital = t.type === 'kapital';
        const badge = isKjøp
          ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
          : isUtbytte
            ? 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300'
            : isKapital
              ? 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300'
              : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400';
        const label = isKjøp ? 'Kjøp' : isUtbytte ? 'Utbytte' : isKapital ? 'Kapital' : 'Salg';
        // Regnet ut av appen (beregnedeUtbytter()): kan ikke slettes, men en
        // egen registrering av samme utbetaling tar plassen.
        const beregnetMerke = t.beregnet
          ? '<span class="text-[10px] text-gray-500 dark:text-gray-400" title="Regnet ut fra kjøpene dine og utbetalingen. Registrer selv for å rette beløpet.">beregnet</span>' : '';
        const [y, m, d] = t.dato.split('-');
        return `<div class="flex items-center gap-2 py-1.5 text-xs border-b border-gray-100 dark:border-gray-800 last:border-0">
          <span class="text-gray-500 dark:text-gray-400 min-w-[4.5rem]">${d}.${m}.${y}</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-medium ${badge}">${label}</span>
          <span class="flex-1 text-gray-600 dark:text-gray-400">${t.antall} × ${fmtKurs(t.kurs)} kr ${beregnetMerke}</span>
          <span class="font-medium">${fmtKr(t.antall * t.kurs)}</span>
          ${t.beregnet ? '<span class="w-[18px] shrink-0" aria-hidden="true"></span>' : `<button class="pf-tx-slett p-0.5 text-gray-300 hover:text-red-500 transition-colors" data-ticker="${escHtml(ticker)}" data-id="${escHtml(t.id)}" aria-label="Slett transaksjon">
            <svg class="w-3.5 h-3.5 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>`}
        </div>`;
      }).join('')
    : '<p class="text-xs text-gray-500 dark:text-gray-400 py-2">Ingen transaksjoner ennå.</p>';

  return `<div class="pt-2 space-y-3">
    ${kostbasisHtml}
    <div>
      <p class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-1.5">Ny transaksjon</p>
      <div class="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
        <select class="pf-detail-type filter-input text-xs py-1.5">
          <option value="kjøp">Kjøp</option>
          <option value="salg">Salg</option>
          <option value="utbytte">Utbytte</option>
          <option value="kapital">Tilbakebetalt kapital</option>
        </select>
        <input type="date" class="pf-detail-dato filter-input text-xs py-1.5" value="${idag}" />
        <input type="number" min="1" class="pf-detail-antall filter-input text-xs py-1.5" placeholder="Antall" value="${beholdningAntall}" />
        <input type="number" min="0" step="0.01" class="pf-detail-kurs filter-input text-xs py-1.5" placeholder="Kurs / GAV (kr)" value="${prefillKurs}" />
        <button class="pf-detail-legg-til bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium px-3 py-1.5 rounded-lg transition-colors" data-ticker="${escHtml(ticker)}">+ Legg til</button>
      </div>
    </div>
    ${kapitalHint}
    <div>
      <p class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-1">Historikk</p>
      <div class="divide-y divide-gray-100 dark:divide-gray-800">${txLoggHtml}</div>
      ${txListe.some(t => t.beregnet) ? '<p class="text-xs text-gray-500 dark:text-gray-400 mt-1.5 leading-relaxed">Utbytte merket «beregnet» er regnet ut fra kjøpene dine og selskapets utbetaling, før eventuell kildeskatt. Viser megleren et annet beløp, registrerer du det selv, så tar det plassen.</p>' : ''}
    </div>
  </div>`;
}


const STATS_TABS = ['oversikt', 'inntekt', 'beholdning', 'sektorer', 'skatt'];
let aktivStatsTab = 'oversikt';

function byttStatsSubTab(tab) {
  aktivStatsTab = tab;
  document.querySelectorAll('.stats-sub-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.statsTab === tab);
  });
  STATS_TABS.forEach(t => {
    const el = document.getElementById('stats-sub-' + t);
    if (el) el.classList.toggle('hidden', t !== tab);
  });
  // Tegn charts på nytt når tab aktiveres
  if (window._pfSisteData) {
    const { beholdning, totalAr } = window._pfSisteData;
    if (tab === 'oversikt')      visYieldChart(beholdning);
    if (tab === 'inntekt')       { visUtbyttePrognose(beholdning); visMaanedChart(beholdning); visTommeMaaneder(beholdning); }
    if (tab === 'beholdning')    { visVerdiChart(beholdning); visCharts(beholdning, totalAr); }
    if (tab === 'sektorer')      { visHHI(beholdning); visSektorYieldChart(beholdning); visCharts(beholdning, totalAr); }
    if (tab === 'skatt')         visSkatteaar();
  }
}

function initPFSubTabs() {
  function byttSubTab(tab) {
    document.querySelectorAll('.pf-sub-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.pfTab === tab);
    });
    document.getElementById('pf-sub-beholdning').classList.toggle('hidden', tab !== 'beholdning');
    document.getElementById('pf-sub-statistikk').classList.toggle('hidden', tab !== 'statistikk');
    document.getElementById('pf-sub-watchlister').classList.toggle('hidden', tab !== 'watchlister');
    document.getElementById('pf-sub-analyse').classList.toggle('hidden', tab !== 'analyse');
    if (tab === 'statistikk') visPortefolje();
    if (tab === 'watchlister') visWatchlister();
    if (tab === 'analyse') visAnalyse();
  }

  document.getElementById('tab-portfolio').addEventListener('click', e => {
    const btn = e.target.closest('.pf-sub-btn');
    if (btn) byttSubTab(btn.dataset.pfTab);
    const sBtn = e.target.closest('.stats-sub-btn');
    if (sBtn) byttStatsSubTab(sBtn.dataset.statsTab);
    const periodeBtn = e.target.closest('[data-osebx-periode]');
    if (periodeBtn) _oppdaterOsebxPeriode(periodeBtn.dataset.osebxPeriode);
  });
}


function initPortefolje() {
  document.getElementById('pf-legg-til').addEventListener('click', () => {
    const sel       = document.getElementById('pf-velg-aksje');
    const antallEl  = document.getElementById('pf-antall');
    const datoEl    = document.getElementById('pf-kjoepsdato');
    const kursEl    = document.getElementById('pf-kjoepskurs');
    const feilEl    = document.getElementById('pf-feil');
    const ticker    = sel.value;
    const antall    = parseInt(antallEl.value, 10);
    feilEl.classList.add('hidden');
    if (!ticker) { feilEl.textContent = 'Velg en aksje.'; feilEl.classList.remove('hidden'); return; }
    if (!antall || antall < 1) { feilEl.textContent = 'Skriv inn gyldig antall aksjer.'; feilEl.classList.remove('hidden'); return; }

    const pf = hentPF();
    pf[ticker] = antall;
    lagrePF(pf);

    // Valgfritt: lag kjøpstransaksjon hvis dato og kurs er fylt ut
    const dato = datoEl?.value;
    const kurs = parseFloat(kursEl?.value);
    if (dato && kurs > 0) {
      const txData = hentTransaksjoner();
      if (!txData[ticker]) txData[ticker] = [];
      txData[ticker].push({ id: Date.now().toString(), dato, antall, kurs, type: 'kjøp' });
      txData[ticker].sort((a, b) => a.dato.localeCompare(b.dato));
      lagreTransaksjoner(txData);
      // Auto-åpne detail-raden for denne tickeren
      _aapneDetailRader.add(ticker);
    }

    sel.value = '';
    antallEl.value = '';
    if (datoEl) datoEl.value = '';
    if (kursEl) kursEl.value = '';
    visPortefolje();
  });

  document.getElementById('pf-antall').addEventListener('keydown', e => {
    if (e.key === 'Enter') document.getElementById('pf-legg-til').click();
  });

  // Skjul/vis valgfri kostbasis-seksjon
  document.getElementById('pf-kjop-toggle')?.addEventListener('click', () => {
    const valgfritt = document.getElementById('pf-kjop-valgfritt');
    const chevron   = document.getElementById('pf-kjop-chevron');
    const toggle    = document.getElementById('pf-kjop-toggle');
    const aapen = !valgfritt.classList.contains('hidden');
    valgfritt.classList.toggle('hidden', aapen);
    if (chevron) chevron.style.transform = aapen ? '' : 'rotate(180deg)';
    toggle.setAttribute('aria-expanded', !aapen);
  });

  document.getElementById('pf-eksport-csv')?.addEventListener('click', eksporterCSV);

  // ── CSV-IMPORT ─────────────────────────────────────────────────────────────
  const filInput = document.getElementById('pf-importer-fil');

  document.getElementById('pf-importer-csv')?.addEventListener('click', () => filInput.click());

  const tomKnapp = document.getElementById('pf-importer-csv-tom');
  if (tomKnapp) tomKnapp.addEventListener('click', () => document.getElementById('json-importer-fil')?.click());

  filInput.addEventListener('change', () => {
    const fil = filInput.files[0];
    if (!fil) return;
    const reader = new FileReader();
    reader.onload = e => {
      const buf = e.target.result;
      const bytes = new Uint8Array(buf);
      // Detekter UTF-16 LE BOM (FF FE) — brukt av Nordnet
      const erUTF16 = bytes[0] === 0xFF && bytes[1] === 0xFE;
      let tekst = new TextDecoder(erUTF16 ? 'utf-16le' : 'utf-8').decode(buf);
      if (tekst.charCodeAt(0) === 0xFEFF) tekst = tekst.slice(1); // fjern BOM
      // Nordnet-format: tab-separert med 'Navn'-kolonne
      const forsteLinje = tekst.split(/\r?\n/)[0] || '';
      const erNordnet = forsteLinje.includes('\t') && /navn/i.test(forsteLinje);
      const result = erNordnet ? parseNordnetCSV(tekst) : parseCSV(tekst);
      window._importProfil = result.profil;
      visImportPreview(result.gyldig, result.dummy || [], result.ukjent);
    };
    reader.readAsArrayBuffer(fil);
    filInput.value = '';
  });

  document.getElementById('pf-importer-bekreft-legg-til').addEventListener('click', () => {
    bekreftImport(window._importData, false);
  });
  document.getElementById('pf-importer-bekreft-erstatt').addEventListener('click', () => {
    bekreftImport(window._importData, true);
  });
  document.getElementById('pf-importer-bekreft-ny').addEventListener('click', () => {
    const navnInput = document.getElementById('pf-importer-ny-navn');
    const navn = navnInput.value.trim();
    if (!navn) { navnInput.focus(); return; }
    bekreftImport(window._importData, false, navn);
  });
  document.getElementById('pf-importer-ny-navn').addEventListener('keydown', e => {
    if (e.key === 'Enter') document.getElementById('pf-importer-bekreft-ny').click();
  });
  document.getElementById('pf-importer-avbryt').addEventListener('click', () => {
    document.getElementById('pf-importer-preview').classList.add('hidden');
    window._importData = null;
  });

  // ── QR-KODE ────────────────────────────────────────────────────────────────
  document.getElementById('pf-qr-btn')?.addEventListener('click', visQRModal);
  document.getElementById('qr-lukk').addEventListener('click', () => {
    clearInterval(document.getElementById('qr-modal')._timer);
    document.getElementById('qr-modal').classList.add('hidden');
    document.getElementById('qr-modal').classList.remove('flex');
  });

  // ── INNTEKTSTELLER-MÅL / SPAREMÅL — naviger til innstillinger ────────────────
  const navTilInnst = () => { window.location.href = '/innstillinger/'; };
  const settBtn = document.getElementById('pf-inntekt-mal-sett');
  if (settBtn) settBtn.addEventListener('click', navTilInnst);
  const spareSettBtnInit = document.getElementById('pf-stat-sparemaal-sett');
  if (spareSettBtnInit) spareSettBtnInit.addEventListener('click', navTilInnst);
}


function fyllPFDropdown() {
  const sel = document.getElementById('pf-velg-aksje');
  const pf = hentPF();
  const valgt = sel.value;
  sel.innerHTML = '<option value="">Velg aksje…</option>';
  [...alleAksjer]
    .sort((a, b) => a.ticker.localeCompare(b.ticker, 'nb'))
    .forEach(a => {
      const opt = document.createElement('option');
      opt.value = a.ticker;
      opt.textContent = `${a.ticker} – ${a.navn}`;
      if (pf[a.ticker]) opt.textContent += ` (${pf[a.ticker]} aksjer)`;
      sel.appendChild(opt);
    });
  if (valgt) sel.value = valgt;
}


function lagrePortefoljeSnapshot(verdi) {
  const idag = _idagIso();
  let historikk = {};
  try { historikk = JSON.parse(localStorage.getItem('pf_historikk') || '{}'); } catch(e) {}
  historikk[idag] = Math.round(verdi);
  const datoer = Object.keys(historikk).sort();
  if (datoer.length > 30) {
    datoer.slice(0, datoer.length - 30).forEach(d => delete historikk[d]);
  }
  localStorage.setItem('pf_historikk', JSON.stringify(historikk));
}


// ── TWR: beregn normalisert TWR-serie fra daglige snapshots + transaksjoner ──
function beregnTWRSerie(historikk, datoer, txMap) {
  const tx = txMap !== undefined ? txMap : hentTransaksjoner();
  const cfPerDag = {};
  Object.values(tx).forEach(liste => {
    liste.forEach(t => {
      if (t.dato < datoer[0]) return;
      if (!cfPerDag[t.dato]) cfPerDag[t.dato] = 0;
      const v = t.antall * t.kurs;
      if (t.type === 'kjøp')       cfPerDag[t.dato] += v;  // nytt kapital inn
      else if (t.type === 'salg')  cfPerDag[t.dato] -= v;  // kapital ut
      // utbytte er intern avkastning — justeres ikke
    });
  });

  // Snapshots lagres bare de dagene brukeren åpner appen, så transaksjoner
  // kan lande på datoer UTEN snapshot. Summer derfor alle kontantstrømmer i
  // vinduet [forrige snapshot, neste snapshot⟩ — ikke bare på snapshot-datoen.
  const cfDatoer = Object.keys(cfPerDag).sort();
  const serie = [100];
  for (let i = 1; i < datoer.length; i++) {
    const V0 = historikk[datoer[i - 1]];
    const V1 = historikk[datoer[i]];
    let CF = 0;
    cfDatoer.forEach(d => {
      if (d >= datoer[i - 1] && d < datoer[i]) CF += cfPerDag[d];
    });
    // Siste periode: ta også med flows på sluttdatoen, ellers mistes de helt
    if (i === datoer.length - 1) CF += cfPerDag[datoer[i]] || 0;
    const denom = V0 + CF;
    serie.push(denom > 0 ? serie[i - 1] * (V1 / denom) : serie[i - 1]);
  }
  return serie;
}

// ── IRR: Newton-Raphson fra transaksjonshistorikk + nåværende porteføljeverdi ──
function beregnIRR(txMap) {
  const tx = txMap !== undefined ? txMap : hentTransaksjonerMedUtbytte();
  const alle = Object.entries(tx).flatMap(([ticker, liste]) =>
    liste.map(t => ({ ...t, ticker }))
  ).sort((a, b) => a.dato.localeCompare(b.dato));

  if (alle.length === 0) return { harNokData: false, arsak: 'ingen_transaksjoner' };

  // Kontantstrømmer: negative = penger ut (kjøp), positive = penger inn (salg, utbytte)
  const cashflows = [];
  alle.forEach(t => {
    const v = t.antall * t.kurs;
    if      (t.type === 'kjøp')    cashflows.push({ dato: t.dato, cf: -v });
    else if (t.type === 'salg')    cashflows.push({ dato: t.dato, cf: +v });
    // Tilbakebetalt kapital er kontanter ut til eieren, akkurat som utbytte.
    else if (t.type === 'utbytte' || t.type === 'kapital') cashflows.push({ dato: t.dato, cf: +v });
  });

  // Terminalverdi: nåværende markedsverdi av beholdning
  const pfMap = {};
  alle.forEach(t => {
    if (!pfMap[t.ticker]) pfMap[t.ticker] = 0;
    if      (t.type === 'kjøp') pfMap[t.ticker] += t.antall;
    else if (t.type === 'salg') pfMap[t.ticker] = Math.max(0, pfMap[t.ticker] - t.antall);
  });
  let terminalVerdi = 0;
  Object.entries(pfMap).forEach(([ticker, antall]) => {
    if (antall <= 0) return;
    const aksje = alleAksjer.find(a => a.ticker === ticker);
    if (aksje?.pris > 0) terminalVerdi += antall * aksje.pris;
  });

  // Ikke nødvendigvis "trenger transaksjoner" — brukeren kan ha solgt hele
  // beholdningen, eller aksjen mangler prisdata. Egen årsakskode slik at
  // UI-en kan vise en presis melding i stedet for en generisk en.
  if (terminalVerdi <= 0) return { harNokData: false, arsak: 'ingen_beholdning' };

  const idag = _idagIso();
  cashflows.push({ dato: idag, cf: +terminalVerdi });

  const dag0 = new Date(cashflows[0].dato);
  const cfArr = cashflows.map(c => ({
    t: Math.max(0, (new Date(c.dato) - dag0) / 86400000),
    cf: c.cf
  }));

  const totalDager = cfArr[cfArr.length - 1].t;
  if (totalDager < 30) return { harNokData: false, arsak: 'for_kort_periode' };  // IRR er ikke meningsfull under 30 dager

  const npv  = r => cfArr.reduce((s, {t, cf}) => s + cf / Math.pow(1 + r, t), 0);
  const dnpv = r => cfArr.reduce((s, {t, cf}) => s - t * cf / Math.pow(1 + r, t + 1), 0);

  let r = 0.0003;
  let konvergen = false;
  for (let i = 0; i < 200; i++) {
    const f = npv(r), df = dnpv(r);
    if (Math.abs(df) < 1e-12) break;
    const rNy = r - f / df;
    if (rNy <= -1) break;
    if (Math.abs(rNy - r) < 1e-10) { r = rNy; konvergen = true; break; }
    r = rNy;
  }

  if (!konvergen) return { harNokData: false, arsak: 'ingen_konvergens' };

  const periodeAr = totalDager / 365;
  return {
    harNokData: true,
    // Årlig rate — meningsfull først når perioden nærmer seg eller
    // overstiger ett år. Vises derfor kun når annualisert === true.
    irr_ar: (Math.pow(1 + r, 365) - 1) * 100,
    // Faktisk avkastning over den reelle perioden (ikke annualisert).
    // For korte perioder gir annualisering absurde tall — en helt normal
    // +15 % over 31 dager blir +418 % annualisert, teknisk korrekt men
    // villedende. periodeAvkastning viser i stedet den ekte gevinsten.
    periodeAvkastning: (Math.pow(1 + r, totalDager) - 1) * 100,
    annualisert: periodeAr >= 1,
    periodeAr,
    forsteDato: cashflows[0].dato
  };
}


function _osebxStartForPeriode(periode, osebxDatoer, osebxSluttDato, forsteTxDato) {
  let startDato;
  if (periode === 'ytd') {
    const ar = new Date(osebxSluttDato).getFullYear();
    startDato = osebxDatoer.find(d => d >= ar + '-01-01') || osebxDatoer[0];
  } else if (periode === '1ar') {
    const for1ar = new Date(osebxSluttDato);
    for1ar.setFullYear(for1ar.getFullYear() - 1);
    startDato = osebxDatoer.find(d => d >= for1ar.toISOString().slice(0, 10)) || osebxDatoer[0];
  } else { // 'kjop'
    if (forsteTxDato) {
      startDato = osebxDatoer.find(d => d >= forsteTxDato) || osebxDatoer[0];
      if (startDato === osebxSluttDato && osebxDatoer.length > 1) {
        startDato = osebxDatoer[osebxDatoer.length - 2];
      }
    } else {
      const for12mnd = new Date(osebxSluttDato);
      for12mnd.setFullYear(for12mnd.getFullYear() - 1);
      startDato = osebxDatoer.find(d => d >= for12mnd.toISOString().slice(0, 10)) || osebxDatoer[0];
    }
  }
  return startDato;
}


/**
 * OSEBX for de samme pengene på de samme datoene.
 *
 * Hver kjøpslott som fortsatt eies (`lotter` fra beregnKostbasis()), måles fra
 * sin egen kjøpsdato, og prosenten vektes med inngangsverdien. Porteføljetallet
 * er regnet av samme inngangsverdi, så de to kan settes opp mot hverandre. Til
 * 2026-12-23 ble alt målt fra det aller første kjøpet: penger satt inn i 2025
 * ble sammenlignet med OSEBX siden 2023.
 *
 * Et kjøp før serien starter måles fra seriens første dag. `forsteKjop` er
 * datoen for den eldste lotten, så visningen kan si fra om det.
 */
function osebxForSammeKjop(lotter, serie) {
  const datoer = Object.keys(serie || {}).sort();
  const slutt  = datoer[datoer.length - 1];
  const med    = (lotter || []).filter(l => l.dato && l.antall > 0 && l.kurs > 0);
  if (datoer.length < 2 || !med.length) return null;
  // Nærmeste dato: før den daglige serien begynner, har vi bare ett punkt i uka.
  const naermest = dato => {
    const i = datoer.findIndex(d => d >= dato);
    if (i <= 0) return i < 0 ? slutt : datoer[0];
    const tid = d => new Date(d + 'T12:00:00Z').getTime();
    return tid(dato) - tid(datoer[i - 1]) < tid(datoer[i]) - tid(dato) ? datoer[i - 1] : datoer[i];
  };
  let kost = 0, verdi = 0, forsteKjop = null;
  med.forEach(l => {
    const start = naermest(l.dato);
    const belop = l.antall * l.kurs;
    kost  += belop;
    verdi += belop * serie[slutt] / serie[start];
    if (!forsteKjop || l.dato < forsteKjop) forsteKjop = l.dato;
  });
  return {
    pct: (verdi / kost - 1) * 100,
    forsteKjop,
    startDato: naermest(forsteKjop),
    sluttDato: slutt,
  };
}


function _oppdaterOsebxPeriode(periode) {
  if (!_pfOsebxState) return;
  const { alleBeholdning, invKost, totalReturnKr, lotter } = _pfOsebxState;
  let { forsteTxDato } = _pfOsebxState;
  // Porteføljetallet er avkastningen *siden kjøp*. YTD og 1 år satte det opp
  // mot OSEBX for perioden — en sammenligning av to ulike tidsrom. For de
  // periodene vises OSEBX alene til vi kan regne porteføljen for perioden.
  const pfPct = periode === 'kjop' ? _pfOsebxState.pfPct : null;
  const serie          = _osebxSerie();
  const osebxDatoer    = Object.keys(serie).sort();
  const osebxSluttDato = osebxDatoer[osebxDatoer.length - 1];
  let startDato        = _osebxStartForPeriode(periode, osebxDatoer, osebxSluttDato, forsteTxDato);
  let osebxPct = null;
  const likt = pfPct !== null ? osebxForSammeKjop(lotter, serie) : null;
  if (likt) {
    osebxPct     = likt.pct;
    startDato    = likt.startDato;
    forsteTxDato = likt.forsteKjop;
  } else if (startDato && osebxSluttDato && startDato !== osebxSluttDato) {
    osebxPct = (serie[osebxSluttDato] - serie[startDato]) / serie[startDato] * 100;
  }
  _pfOsebxState.aktivPeriode = periode;
  visOsebxSammenligning(alleBeholdning, pfPct, osebxPct, invKost, totalReturnKr, forsteTxDato, startDato, osebxSluttDato, periode);

  // Oppdater stat-kortet
  const osebxEl    = document.getElementById('pf-stat-osebx');
  const osebxTekst = document.getElementById('pf-stat-osebx-tekst');
  if (!osebxEl) return;
  if (osebxPct !== null) {
    if (pfPct !== null) {
      const diff  = pfPct - osebxPct;
      const slaer = diff >= 0;
      osebxEl.textContent = slaer ? '✓ Ja' : '✗ Nei';
      osebxEl.className   = 'stat-value text-base ' + (slaer ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400');
      if (osebxTekst) osebxTekst.textContent = (diff >= 0 ? '+' : '') + fmtPst(diff, 1) + ' vs indeks';
    } else {
      osebxEl.textContent = (osebxPct >= 0 ? '+' : '') + fmtPst(osebxPct, 1);
      osebxEl.className   = 'stat-value text-base ' + (osebxPct >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400');
      const label = { ytd: 'OSEBX YTD', '1ar': 'OSEBX 1 år', kjop: 'OSEBX siden kjøp' }[periode] || 'OSEBX';
      if (osebxTekst) osebxTekst.textContent = label;
    }
  } else {
    osebxEl.textContent = '—';
    osebxEl.className   = 'stat-value text-base';
    if (osebxTekst) osebxTekst.textContent = 'oppdateres daglig';
  }
}


function visOsebxSammenligning(alleBeholdning, pfPct, osebxPct, invKost, totalReturnKr, forsteTxDato, osebxStartDato, osebxSluttDato, aktivPeriode) {
  const wrapper = document.getElementById('pf-osebx-sammenligning');
  const innhold = document.getElementById('pf-osebx-innhold');
  if (!wrapper || !innhold) return;

  const periode = aktivPeriode || 'kjop';
  const fmtDato = d => new Date(d + 'T00:00:00').toLocaleDateString('nb-NO', { day: 'numeric', month: 'short', year: 'numeric' });

  const periodeKnapper = `
    <div class="flex gap-1 mb-3" role="group" aria-label="Velg tidsperiode">
      ${forsteTxDato ? `<button class="text-xs px-2 py-1 rounded ${periode === 'kjop' ? 'bg-green-700 text-white' : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700'}" data-osebx-periode="kjop">Siden kjøp</button>` : ''}
      <button class="text-xs px-2 py-1 rounded ${periode === 'ytd' ? 'bg-green-700 text-white' : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700'}" data-osebx-periode="ytd">YTD</button>
      <button class="text-xs px-2 py-1 rounded ${periode === '1ar' ? 'bg-green-700 text-white' : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700'}" data-osebx-periode="1ar">1 år</button>
    </div>`;

  if (osebxPct === null) {
    wrapper.classList.remove('hidden');
    innhold.innerHTML = `<p class="text-sm text-gray-500 dark:text-gray-400">Ingen OSEBX-data tilgjengelig.</p>`;
    return;
  }

  const datoLabel = (osebxStartDato && osebxSluttDato)
    ? `${fmtDato(osebxStartDato)} – ${fmtDato(osebxSluttDato)}`
    : '—';
  // Starter OSEBX-serien etter første kjøp, sier vi det — ellers ser det ut
  // som om sammenligningen dekker hele perioden.
  const kortSerie = periode === 'kjop' && forsteTxDato && osebxStartDato && osebxStartDato > forsteTxDato
    && (new Date(osebxStartDato) - new Date(forsteTxDato)) > 14 * 86400000;
  const serieMerknad = kortSerie
    ? ` · OSEBX-tallene våre starter ${fmtDato(osebxStartDato)}, etter ditt første kjøp ${fmtDato(forsteTxDato)}`
    : '';

  // Kun OSEBX – ingen porteføljedata ennå
  if (pfPct === null) {
    const fmtPct = v => (v >= 0 ? '+' : '') + fmtPst(v, 2);
    wrapper.classList.remove('hidden');
    innhold.innerHTML = `
      <div class="space-y-3">
        ${periodeKnapper}
        <div>
          <div class="flex justify-between text-xs mb-1">
            <span class="text-gray-500 dark:text-gray-400">OSEBX (Oslo Børs)</span>
            <span class="font-semibold ${osebxPct >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400'}">${fmtPct(osebxPct)}</span>
          </div>
          <div class="h-2 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
            <div class="h-full rounded-full ${osebxPct >= 0 ? 'bg-gray-400 dark:bg-gray-600' : 'bg-red-300 dark:bg-red-800'}" style="width:100%"></div>
          </div>
        </div>
        <p class="text-xs text-gray-500 dark:text-gray-400">${datoLabel} · ${forsteTxDato && periode !== 'kjop'
          ? 'Porteføljens avkastning regnes bare siden kjøp — velg «Siden kjøp» for å sammenligne.'
          : 'Legg til transaksjoner for å sammenligne mot din portefølje.'}</p>
      </div>`;
    return;
  }

  const diff   = pfPct - osebxPct;
  const slaer  = diff >= 0;
  const hypoOsebx = invKost * (1 + osebxPct / 100);
  const totalVerdi = invKost + totalReturnKr;
  const diffKr = totalVerdi - hypoOsebx;

  const fmtPct = v => (v >= 0 ? '+' : '') + fmtPst(v, 2);
  const fmtKr  = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';

  const maks = Math.max(Math.abs(pfPct), Math.abs(osebxPct), 0.01);
  const pfW  = Math.min(100, Math.abs(pfPct)    / maks * 100);
  const oxW  = Math.min(100, Math.abs(osebxPct) / maks * 100);

  wrapper.classList.remove('hidden');
  innhold.innerHTML = `
    <div class="space-y-3">
      ${periodeKnapper}
      <div>
        <div class="flex justify-between text-xs mb-1">
          <span class="text-gray-500 dark:text-gray-400">Din portefølje</span>
          <span class="font-semibold ${pfPct >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400'}">${fmtPct(pfPct)}</span>
        </div>
        <div class="h-2 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full rounded-full ${pfPct >= 0 ? 'bg-gray-700 dark:bg-gray-300' : 'bg-red-400'}" style="width:${pfW}%"></div>
        </div>
      </div>
      <div>
        <div class="flex justify-between text-xs mb-1">
          <span class="text-gray-500 dark:text-gray-400">OSEBX (Oslo Børs)</span>
          <span class="font-semibold ${osebxPct >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400'}">${fmtPct(osebxPct)}</span>
        </div>
        <div class="h-2 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full rounded-full ${osebxPct >= 0 ? 'bg-gray-400 dark:bg-gray-600' : 'bg-red-300 dark:bg-red-800'}" style="width:${oxW}%"></div>
        </div>
      </div>
      <div class="pt-2 border-t border-gray-100 dark:border-gray-800 flex justify-between items-start gap-3">
        <span class="text-xs text-gray-500 dark:text-gray-400 min-w-0">${datoLabel}${serieMerknad}</span>
        <span class="text-sm font-bold whitespace-nowrap shrink-0 tabular-nums ${slaer ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400'}">
          ${fmtPct(diff)} (${diffKr >= 0 ? '+' : ''}${fmtKr(diffKr)})
        </span>
      </div>
      <p class="text-xs text-gray-500 dark:text-gray-400">OSEBX viser hva de samme beløpene ville gitt, satt inn i indeksen på de samme datoene.</p>
    </div>`;
}

function visHistorikkKurve() {
  const wrapper = document.getElementById('pf-historikk-wrapper');
  if (!wrapper) return;

  let historikk = {};
  try { historikk = JSON.parse(localStorage.getItem('pf_historikk') || '{}'); } catch(e) {}

  const datoer = Object.keys(historikk).sort();
  if (datoer.length < 2) { wrapper.classList.add('hidden'); return; }
  wrapper.classList.remove('hidden');

  // Normalisér porteføljelinjen til 100 ved første dato
  const verdier = datoer.map(d => historikk[d]);
  const pf0 = verdier[0];
  const pfNorm = verdier.map(v => v / pf0 * 100);

  // TWR-serie: eliminerer effekten av nye innskudd/uttak
  const twrSerie = beregnTWRSerie(historikk, datoer);
  const twrAvviker = twrSerie.some((v, i) => Math.abs(v - pfNorm[i]) > 0.5);

  // OSEBX: finn felles datoer
  const osebxDatoer = datoer.filter(d => osebxHistorikk[d] != null);
  let osebxPts = null;
  if (osebxDatoer.length >= 2) {
    const osebx0 = osebxHistorikk[osebxDatoer[0]];
    osebxPts = datoer.map((d, i) => {
      if (!osebxHistorikk[d]) return null;
      return [i, osebxHistorikk[d] / osebx0 * 100];
    }).filter(Boolean);
  }

  // Samlet min/max for skalering
  const alleVerdier = [
    ...pfNorm,
    ...(twrAvviker ? twrSerie : []),
    ...(osebxPts ? osebxPts.map(p => p[1]) : [])
  ];
  const min = Math.min(...alleVerdier);
  const max = Math.max(...alleVerdier);
  const range = max - min || 1;

  const W = 800, H = 100, pad = 4;
  const n = datoer.length;
  const xStep = (W - pad * 2) / (n - 1);

  const toSvg = (idx, val) => [
    pad + idx * xStep,
    pad + (1 - (val - min) / range) * (H - pad * 2)
  ];

  const pfPts    = pfNorm.map((v, i) => toSvg(i, v));
  const polyline = pfPts.map(p => p.join(',')).join(' ');
  const areaD    = `M${pfPts[0][0]},${H} ` + pfPts.map(p => `L${p[0]},${p[1]}`).join(' ') + ` L${pfPts[pfPts.length-1][0]},${H} Z`;

  const endring    = pfNorm[pfNorm.length - 1] - 100;
  const endringPct = fmtPst(endring, 1);
  const positiv    = endring >= 0;
  const farge      = positiv ? '#2f7352' : '#a8433b';
  const fargeLys   = positiv ? '#e3eee8' : '#f6e4e2';

  // TWR SVG-linje (skifergrå) — vises kun hvis den avviker fra porteføljelinjen
  let twrSvg = '';
  if (twrAvviker) {
    const twrPts = twrSerie.map((v, i) => toSvg(i, v));
    twrSvg = `<polyline points="${twrPts.map(p => p.join(',')).join(' ')}"
      fill="none" stroke="#64748b" stroke-width="1.5" stroke-dasharray="3 2"
      stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
  }

  // OSEBX SVG-linje (grå stiplet)
  let osebxSvg = '';
  if (osebxPts) {
    const obxSvgPts = osebxPts.map(([idx, val]) => toSvg(idx, val));
    osebxSvg = `<polyline points="${obxSvgPts.map(p => p.join(',')).join(' ')}"
      fill="none" stroke="#9ca3af" stroke-width="1.5" stroke-dasharray="4 3"
      stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
  }

  document.getElementById('pf-historikk-chart').innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="hgrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${farge}" stop-opacity="0.2"/>
          <stop offset="100%" stop-color="${farge}" stop-opacity="0.02"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#hgrad)"/>
      ${osebxSvg}
      ${twrSvg}
      <polyline points="${polyline}" fill="none" stroke="${farge}" stroke-width="2.5"
                stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
      <circle cx="${pfPts[pfPts.length-1][0]}" cy="${pfPts[pfPts.length-1][1]}" r="4" fill="${farge}" vector-effect="non-scaling-stroke"/>
    </svg>`;

  const endringEl = document.getElementById('pf-historikk-endring');
  if (endringEl) {
    endringEl.textContent = (positiv ? '+' : '') + endringPct;
    endringEl.style.backgroundColor = fargeLys;
    endringEl.style.color = farge;
  }

  // Legend
  const legendEl = document.getElementById('pf-historikk-legend');
  if (legendEl) {
    const osebxLegend = osebxPts
      ? `<span class="flex items-center gap-1"><span class="inline-block w-5 border-t-2 border-dashed border-gray-400"></span> OSEBX</span>`
      : '';
    const twrLegend = twrAvviker
      ? `<span class="flex items-center gap-1"><span class="inline-block w-5 border-t-2 border-dashed border-slate-400"></span> TWR</span>`
      : '';
    legendEl.innerHTML = [twrLegend, osebxLegend].filter(Boolean).join('');
  }

  const fmtDato = iso => { const [y,m,d] = iso.split('-'); return d+'.'+m+'.'+y; };
  const fraEl = document.getElementById('pf-historikk-dato-fra');
  const tilEl = document.getElementById('pf-historikk-dato-til');
  if (fraEl) fraEl.textContent = fmtDato(datoer[0]);
  if (tilEl) tilEl.textContent = fmtDato(datoer[datoer.length - 1]);
}


function visMiniSektorChart(beholdning) {
  const container = document.getElementById('pf-mini-sektor-chart');
  if (!container || !beholdning || !beholdning.length) return;

  const sektorMap = {};
  let totVerdi = 0;
  beholdning.forEach(a => {
    const s = a.sektor || 'Annet';
    const v = a.antall * (a.pris || 0);
    sektorMap[s] = (sektorMap[s] || 0) + v;
    totVerdi += v;
  });
  if (totVerdi === 0) return;

  const sortert = Object.entries(sektorMap).sort((a, b) => b[1] - a[1]);
  const farger = ['#3f8a63', '#56708c', '#b98a3a', '#8a6a8f', '#64748b', '#b0705a', '#7d8f4e', '#94a3b8', '#4b5d73', '#c2a878', '#7b6a9b', '#9a8478'];

  container.innerHTML = sortert.map(([sektor, verdi], i) => {
    const pct = (verdi / totVerdi * 100);
    const farge = farger[i % farger.length];
    return `<div class="flex items-center gap-2 text-xs">
      <span class="w-28 shrink-0 text-gray-600 dark:text-gray-400 truncate">${escHtml(sektor)}</span>
      <div class="flex-1 bg-gray-100 dark:bg-gray-800 rounded-full h-2 overflow-hidden">
        <div class="h-2 rounded-full" style="width:${pct.toFixed(1)}%;background:${farge}"></div>
      </div>
      <span class="w-9 text-right text-gray-500 dark:text-gray-400">${fmtPst(pct, 0)}</span>
    </div>`;
  }).join('');
}

// Sjekk om noen dummy-aksjer nå har blitt lagt til i appen, migrer dem automatisk
function sjekkDummyAktivering() {
  const meta = hentDummyMeta();
  if (!Object.keys(meta).length) return false;
  const pf = hentPF();
  const tx = hentTransaksjoner();
  function norm(n) { return n.toLowerCase().replace(/\b(asa|as)\b\.?/g, '').replace(/\s+/g, ' ').trim(); }
  const navnMap = {};
  (window.alleAksjer || []).forEach(a => { navnMap[norm(a.navn)] = a.ticker; });
  let aktivert = false;
  Object.entries(meta).forEach(([dummyTicker, info]) => {
    const realTicker = navnMap[norm(info.nordnetNavn)];
    if (!realTicker || !pf[dummyTicker]) return;
    // Migrer beholdning
    pf[realTicker] = (pf[realTicker] || 0) + pf[dummyTicker];
    delete pf[dummyTicker];
    // Migrer transaksjoner
    if (tx[dummyTicker]) {
      if (!tx[realTicker]) tx[realTicker] = [];
      tx[realTicker] = tx[realTicker].concat(tx[dummyTicker]);
      tx[realTicker].sort((a, b) => a.dato.localeCompare(b.dato));
      delete tx[dummyTicker];
    }
    delete meta[dummyTicker];
    aktivert = true;
    const toast = document.getElementById('milestone-toast');
    const text  = document.getElementById('milestone-toast-text');
    if (toast && text) {
      text.textContent = `${info.nordnetNavn} er nå tilgjengelig i appen (${realTicker}) — porteføljen er oppdatert!`;
      toast.classList.remove('hidden');
      setTimeout(() => toast.classList.add('hidden'), 8000);
    }
  });
  if (aktivert) { lagrePF(pf); lagreTransaksjoner(tx); lagreDummyMeta(meta); }
  return aktivert;
}

function visPortefolje() {
  if (typeof visUtbytteaarInngang === 'function') visUtbytteaarInngang();
  if (sjekkDummyAktivering()) return visPortefolje();
  fyllPFDropdown();
  const pf = hentPF();
  const sok = (document.getElementById('sok')?.value || '').toLowerCase().trim();
  const idag = new Date(); idag.setHours(0,0,0,0);

  const dummyMeta = hentDummyMeta();
  const alleBeholdning = Object.entries(pf)
    .filter(([ticker]) => !ticker.startsWith('_'))
    .map(([ticker, antall]) => {
      const a = alleAksjer.find(x => x.ticker === ticker);
      if (!a || antall < 1) return null;
      return { ...a, antall, forv_ar: antall * (a.utbytte_per_aksje || 0) };
    })
    .filter(Boolean)
    .sort((a, b) => b.forv_ar - a.forv_ar);

  const dummyBeholdning = Object.entries(pf)
    .filter(([ticker]) => ticker.startsWith('_'))
    .map(([ticker, antall]) => {
      if (antall < 1) return null;
      const meta = dummyMeta[ticker] || {};
      return { ticker, navn: meta.nordnetNavn || ticker, antall, erDummy: true };
    })
    .filter(Boolean);

  const beholdning = sok
    ? alleBeholdning.filter(a => a.ticker.toLowerCase().includes(sok) || a.navn.toLowerCase().includes(sok))
    : alleBeholdning;

  const harBeholdning = alleBeholdning.length > 0 || dummyBeholdning.length > 0;
  document.getElementById('pf-tom').classList.toggle('hidden', harBeholdning);
  document.getElementById('pf-beholdning-wrapper').classList.toggle('hidden', !harBeholdning);
  document.getElementById('pf-tidslinje-wrapper').classList.toggle('hidden', !harBeholdning);
  document.getElementById('pf-inntekt-wrapper').classList.toggle('hidden', !harBeholdning);
  document.getElementById('pf-statistikk-tom').classList.toggle('hidden', harBeholdning);
  document.getElementById('pf-top-strip')?.classList.toggle('hidden', !harBeholdning);
  document.getElementById('pf-mini-sektor-wrapper')?.classList.toggle('hidden', !harBeholdning);
  // Vis/skjul stats-sub-tabs og sett standard til oversikt ved første lasting
  STATS_TABS.forEach(t => {
    const el = document.getElementById('stats-sub-' + t);
    if (el) el.classList.toggle('hidden', t !== aktivStatsTab);
  });
  oppdaterSammendrag();

  if (!harBeholdning) {
    ['pf-stat-ar','pf-stat-mnd','pf-stat-antall','pf-stat-neste','pf-stat-yield','pf-stat-verdi']
      .forEach(id => { document.getElementById(id).textContent = '—'; });
    document.getElementById('pf-stat-neste-navn').textContent = '';
    return;
  }

  // ── SAMMENDRAG ────────────────────────────────────────────────────────────
  const totalAr = alleBeholdning.reduce((s, a) => s + a.forv_ar, 0);
  const totalVerdi = alleBeholdning.reduce((s, a) => s + a.antall * (a.pris || 0), 0);
  const fmtKr = v => v.toLocaleString('nb-NO', { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + ' kr';

  sjekkMilepeler(totalAr);
  document.getElementById('pf-stat-ar').textContent = fmtKr(totalAr);
  document.getElementById('pf-stat-mnd').textContent = fmtKr(totalAr / 12);

  const totalArVedtatt  = alleBeholdning.filter(a => a.ex_dato).reduce((s, a) => s + a.forv_ar, 0);
  const totalArEstimert = alleBeholdning.filter(a => !a.ex_dato).reduce((s, a) => s + a.forv_ar, 0);
  const breakdownEl = document.getElementById('pf-stat-ar-breakdown');
  if (breakdownEl && totalArVedtatt > 0 && totalArEstimert > 0) {
    document.getElementById('pf-stat-ar-vedtatt').textContent = fmtKr(totalArVedtatt);
    document.getElementById('pf-stat-ar-estimert').textContent = fmtKr(totalArEstimert);
    breakdownEl.classList.remove('hidden');
  } else if (breakdownEl) {
    breakdownEl.classList.add('hidden');
  }
  document.getElementById('pf-stat-antall').textContent = alleBeholdning.length;
  document.getElementById('pf-stat-verdi').textContent = fmtKr(totalVerdi);

  // Månedlig mål fra profil
  const { malMnd } = hentProfil();
  const mndMalEl = document.getElementById('pf-mnd-mål');
  if (mndMalEl) {
    if (malMnd > 0) {
      const mndPct = Math.min(100, ((totalAr / 12) / malMnd) * 100);
      document.getElementById('pf-mnd-mål-pct').textContent = fmtPst(mndPct, 0);
      document.getElementById('pf-mnd-mål-tekst').textContent = 'av ' + malMnd.toLocaleString('nb-NO') + ' kr';
      document.getElementById('pf-mnd-mål-bar').style.width = mndPct + '%';
      mndMalEl.classList.remove('hidden');
    } else {
      mndMalEl.classList.add('hidden');
    }
  }

  // Vektet yield = totalAr / totalVerdi × 100
  const vektetYield = totalVerdi > 0 ? (totalAr / totalVerdi * 100) : 0;
  document.getElementById('pf-stat-yield').textContent = vektetYield > 0 ? fmtPst(vektetYield, 2) : '—';

  // Fyll sammendrag-strip øverst i Beholdning-fanen
  const topVerdiEl = document.getElementById('pf-top-verdi');
  if (topVerdiEl) topVerdiEl.textContent = fmtKr(totalVerdi);
  const topArEl = document.getElementById('pf-top-ar');
  if (topArEl) topArEl.textContent = fmtKr(totalAr);
  const topYieldEl = document.getElementById('pf-top-yield');
  if (topYieldEl) topYieldEl.textContent = vektetYield > 0 ? fmtPst(vektetYield, 2) : '—';
  const topAntallEl = document.getElementById('pf-top-antall');
  if (topAntallEl) topAntallEl.textContent = alleBeholdning.length;

  // ── INNTEKTSTELLER ────────────────────────────────────────────────────────
  const ytdInntekt = beregnYtdInntekt(alleBeholdning);
  document.getElementById('pf-inntekt-ar').textContent = fmtKr(ytdInntekt);
  const { malMnd: profilMalMnd } = hentProfil();
  const malRaw = profilMalMnd > 0 ? profilMalMnd * 12 : 0;
  const malVisEl  = document.getElementById('pf-inntekt-mal-vis');
  const settBtn2  = document.getElementById('pf-inntekt-mal-sett');
  const progEl    = document.getElementById('pf-inntekt-progresjon');
  if (malRaw > 0) {
    if (malVisEl) malVisEl.textContent = fmtKr(malRaw);
    if (settBtn2) settBtn2.classList.add('hidden');
    const pct = Math.min(100, (ytdInntekt / malRaw) * 100);
    document.getElementById('pf-inntekt-pct-tekst').textContent = fmtPst(pct, 0);
    document.getElementById('pf-inntekt-mal-tekst').textContent = 'Mål: ' + fmtKr(malRaw);
    document.getElementById('pf-inntekt-bar').style.width = pct + '%';
    progEl.classList.remove('hidden');
  } else {
    if (malVisEl) malVisEl.textContent = '—';
    if (settBtn2) settBtn2.classList.remove('hidden');
    progEl.classList.add('hidden');
  }

  // Neste utbetaling: bruk betaling_dato, fallback til ex_dato
  const nesteRef = a => {
    if (a.betaling_dato && new Date(a.betaling_dato) >= idag) return new Date(a.betaling_dato);
    if (a.ex_dato && new Date(a.ex_dato) >= idag) return new Date(a.ex_dato);
    return null;
  };
  const nestePayout = [...alleBeholdning]
    .map(a => ({ a, dato: nesteRef(a) }))
    .filter(x => x.dato)
    .sort((x, y) => x.dato - y.dato)[0];
  if (nestePayout) {
    const erBetaling = nestePayout.a.betaling_dato && new Date(nestePayout.a.betaling_dato) >= idag;
    document.getElementById('pf-stat-neste').textContent = formaterDato(erBetaling ? nestePayout.a.betaling_dato : nestePayout.a.ex_dato);
    document.getElementById('pf-stat-neste-navn').textContent = nestePayout.a.ticker + (erBetaling ? '' : ' (ex)');
  } else {
    document.getElementById('pf-stat-neste').textContent = '—';
    document.getElementById('pf-stat-neste-navn').textContent = '';
  }

  // ── EKSTRA NØKKELTALL ─────────────────────────────────────────────────────
  const frekvMap = { 'Månedlig': 12, 'Kvartalsvis': 4, 'Halvårlig': 2, 'Årlig': 1, 'Uregelmessig': 1 };

  document.getElementById('pf-extra-stats').classList.toggle('hidden', !harBeholdning);
  document.getElementById('pf-profil-seksjon').classList.toggle('hidden', !harBeholdning);

  if (harBeholdning) {
    // Estimert beløp neste utbetaling
    if (nestePayout) {
      const neste = nesteUtbyttePerAksje(nestePayout.a);
      const perUtbetaling = neste ? nestePayout.a.antall * neste.belop : 0;
      document.getElementById('pf-stat-neste-belop').textContent = fmtKr(perUtbetaling);
      document.getElementById('pf-stat-neste-belop-navn').textContent = nestePayout.a.ticker;
    }

    // Vektet P/E (veid etter posisjonsstørrelse, kun aksjer med gyldig P/E)
    const medPE = alleBeholdning.filter(a => a.pe_ratio && a.pe_ratio > 0 && a.pe_ratio < 200);
    const totalVerdiPE = medPE.reduce((s, a) => s + a.antall * (a.pris || 0), 0);
    const vektetPE = totalVerdiPE > 0
      ? medPE.reduce((s, a) => s + (a.antall * (a.pris || 0) / totalVerdiPE) * a.pe_ratio, 0)
      : 0;
    document.getElementById('pf-stat-pe').textContent = vektetPE > 0 ? vektetPE.toFixed(1).replace('.', ',') : '—';

    // Totale utbetalingshendelser per år
    const totalUtbetalinger = alleBeholdning.reduce((s, a) => s + (frekvMap[a.frekvens] || 1), 0);
    document.getElementById('pf-stat-utbetalinger').textContent = totalUtbetalinger;

    // Sparemål-fremgang
    const { spareMaal } = hentProfil();
    const sparePctEl  = document.getElementById('pf-stat-sparemaal-pct');
    const spareTekstEl = document.getElementById('pf-stat-sparemaal-tekst');
    const spareSettBtn = document.getElementById('pf-stat-sparemaal-sett');
    if (spareMaal > 0) {
      const sparePct = (totalVerdi / spareMaal * 100);
      sparePctEl.textContent   = fmtPst(sparePct, 1);
      spareTekstEl.textContent = 'av ' + spareMaal.toLocaleString('nb-NO') + ' kr';
      if (spareSettBtn) spareSettBtn.classList.add('hidden');
    } else {
      sparePctEl.textContent   = '—';
      spareTekstEl.textContent = '';
      if (spareSettBtn) spareSettBtn.classList.remove('hidden');
    }

    // Porteføljeprofil: beste/laveste yield, største posisjon, sektorer
    const sortYield = [...alleBeholdning].sort((a, b) => b.utbytte_yield - a.utbytte_yield);
    const lav  = sortYield[sortYield.length - 1];
    document.getElementById('pf-profil-best-yield').textContent  = besteYieldTekst(alleBeholdning);
    document.getElementById('pf-profil-lav-yield').textContent   = `${lav.ticker} — ${fmtPst(lav.utbytte_yield, 2)}`;

    const storst = [...alleBeholdning].sort((a, b) => (b.antall * (b.pris||0)) - (a.antall * (a.pris||0)))[0];
    const storstPct = fmtPst(totalVerdi > 0 ? storst.antall * (storst.pris||0) / totalVerdi * 100 : 0, 1);
    document.getElementById('pf-profil-storst').textContent = `${storst.ticker} — ${storstPct}`;

    const antallSektorer = new Set(alleBeholdning.map(a => a.sektor).filter(Boolean)).size;
    document.getElementById('pf-profil-sektorer').textContent = antallSektorer + ' sektorer';

    // ── FAKTISK AVKASTNING + OSEBX-SAMMENLIGNING ─────────────────────────────
    // Beregnes samlet for å dele data mellom stat-kortene
    const faktiskEl   = document.getElementById('pf-stat-faktisk');
    const faktiskTekst = document.getElementById('pf-stat-faktisk-tekst');
    const osebxEl     = document.getElementById('pf-stat-osebx');
    const osebxTekst  = document.getElementById('pf-stat-osebx-tekst');

    const txMap = hentTransaksjonerMedUtbytte();
    const lotter = [];
    let invKost = 0, invMottatt = 0, invMarkert = 0, harTx = false;
    alleBeholdning.forEach(a => {
      const kb = beregnKostbasis(a.ticker, txMap);
      if (kb.antall > 0) {
        invKost    += kb.totalKost;
        lotter.push(...kb.lotter);
        // Tilbakebetalt kapital legges ikke til her: den er alt trukket fra
        // totalKost, så den ville blitt telt to ganger.
        // Bare utbytte på aksjene som fortsatt eies. Kostprisen til de solgte er
        // ute av totalKost, så utbyttet på dem gjorde avkastningen for høy.
        invMottatt += kb.utbytteEide;
        invMarkert += kb.antall * (a.pris || 0);
        harTx = true;
      }
    });

    let pfPctTotal = null, totalReturnKr = null;
    if (harTx && invKost > 0) {
      totalReturnKr = invMarkert + invMottatt - invKost;
      pfPctTotal    = totalReturnKr / invKost * 100;
      if (faktiskEl) {
        faktiskEl.textContent = (pfPctTotal >= 0 ? '+' : '') + fmtPst(pfPctTotal, 1);
        faktiskEl.className   = 'stat-value text-base ' + (pfPctTotal >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-500');
        if (faktiskTekst) faktiskTekst.textContent = (totalReturnKr >= 0 ? '+' : '') + fmtKr(totalReturnKr) + ' på aksjene du eier';
      }
    } else if (faktiskEl) {
      faktiskEl.textContent = '—';
      faktiskEl.className   = 'stat-value text-base';
      if (faktiskTekst) faktiskTekst.textContent = 'trenger transaksjoner';
    }

    // OSEBX: bruk tidligste kjøpsdato som startpunkt (eller 12 mnd), med støtte for periodebytte
    const alleTxDatoer = Object.values(txMap)
      .flatMap(liste => liste.filter(t => t.type === 'kjøp').map(t => t.dato))
      .sort();
    const forsteTxDato   = alleTxDatoer[0] || null;
    // Behold aktiv periode ved re-render, ellers velg 'kjop' (eller 'ytd' om ingen kjøp)
    const aktivPeriode   = (_pfOsebxState && _pfOsebxState.aktivPeriode) || (forsteTxDato ? 'kjop' : 'ytd');

    // Lagre tilstand for periodebytte uten full re-render. Kortet og
    // sammenligningen tegnes ett sted, så de ikke kan si hver sin ting.
    _pfOsebxState = { alleBeholdning, pfPct: pfPctTotal, invKost, totalReturnKr, forsteTxDato, lotter, aktivPeriode };
    const forsteDaglig = Object.keys(osebxHistorikk).sort()[0];
    if (forsteTxDato && forsteDaglig && forsteTxDato < forsteDaglig) _lastOsebxUkentlig();
    _oppdaterOsebxPeriode(aktivPeriode);

    // ── IRR (annualisert intern avkastningsrate) ──────────────────────────────
    const irrEl      = document.getElementById('pf-stat-irr');
    const irrTekst   = document.getElementById('pf-stat-irr-tekst');
    const irrLabelEl = document.getElementById('pf-stat-irr-label');
    if (irrEl) {
      const irr = beregnIRR();
      if (irr.harNokData) {
        // Under ett år vises faktisk periodeavkastning, ikke annualisert —
        // en annualisert +15 % over 31 dager blir +418 %, teknisk korrekt
        // men villedende for brukeren.
        const pct = irr.annualisert ? irr.irr_ar : irr.periodeAvkastning;
        irrEl.textContent  = (pct >= 0 ? '+' : '') + fmtPst(pct, 1);
        irrEl.className    = 'stat-value text-base ' + (pct >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-500');
        const mnd = Math.round(irr.periodeAr * 12);
        const aar = irr.periodeAr < 1
          ? (mnd < 1 ? '< 1 mnd' : mnd + ' mnd')
          : irr.periodeAr.toFixed(1).replace('.', ',') + ' år';
        if (irrTekst) irrTekst.textContent = 'over ' + aar;
        if (irrLabelEl) irrLabelEl.textContent = irr.annualisert ? 'IRR (per år)' : 'Avkastning (periode)';
      } else {
        irrEl.textContent  = '—';
        irrEl.className    = 'stat-value text-base';
        if (irrLabelEl) irrLabelEl.textContent = 'IRR (per år)';
        // Presis melding per årsak — «trenger transaksjoner» var tidligere
        // vist selv når brukeren hadde mange registrerte transaksjoner, men
        // beregningen feilet av en annen grunn (solgt alt, for kort periode,
        // eller numerisk ikke-konvergens).
        const IRR_ARSAK_TEKST = {
          ingen_transaksjoner: 'trenger transaksjoner',
          ingen_beholdning:    'ingen beholdning med kjent pris',
          for_kort_periode:    'trenger 30 dager',
          ingen_konvergens:    'kunne ikke beregne',
        };
        if (irrTekst) irrTekst.textContent = IRR_ARSAK_TEKST[irr.arsak] || 'trenger transaksjoner';
      }
    }

    // ── SKATTEBEREGNING (aksjonærmodellen) ────────────────────────────────────
    const nettoEl    = document.getElementById('pf-stat-netto-skatt');
    const skattTekst = document.getElementById('pf-stat-skatt-tekst');
    if (nettoEl) {
      // Per posisjon: skjerming per aksje, og tilbakebetaling av innbetalt
      // kapital holdt utenfor — se beregnUtbytteskatt().
      const sk = beregnUtbytteskatt(_skatteposter(alleBeholdning), SKATTESATS, SKJERMINGSRENTE);
      nettoEl.textContent = fmtKr(sk.netto);
      if (skattTekst) {
        skattTekst.textContent = sk.kapital > 0
          ? `skatt: ${fmtKr(sk.skatt)} · ${fmtKr(sk.kapital)} uten skatt nå`
          : `skatt: ${fmtKr(sk.skatt)}`;
        skattTekst.title = sk.kapital > 0
          ? 'Tilbakebetaling av innbetalt kapital skattlegges ikke ved utbetaling, men reduserer inngangsverdien og gir høyere gevinstskatt ved salg.'
          : '';
      }
    }
  }

  // ── HISTORISK SNAPSHOT + KURVE ────────────────────────────────────────────
  lagrePortefoljeSnapshot(totalVerdi);
  visHistorikkKurve();


  // ── BEHOLDNINGSTABELL MED INLINE DETAIL-RADER ────────────────────────────
  const tbody = document.getElementById('pf-tabell-body');
  tbody.innerHTML = beholdning.map(a => {
    const kb      = beregnKostbasis(a.ticker);
    const harKb   = kb.antall > 0 && kb.totalKost > 0;
    const marked  = a.antall * (a.pris || 0);
    const gevinst = harKb ? marked - kb.totalKost : null;
    const gevPct  = harKb && kb.totalKost > 0 ? (gevinst / kb.totalKost * 100) : null;
    const gevFarge = gevinst !== null ? (gevinst >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400') : 'text-gray-500 dark:text-gray-400';
    const kostTd = harKb
      ? `<span class="text-xs">${fmtKr(kb.totalKost)}</span><br><span class="text-xs text-gray-500 dark:text-gray-400">${kb.vwap.toLocaleString('nb-NO',{maximumFractionDigits:1})} kr/stk</span>`
      : '—';
    const gevTd = gevinst !== null
      ? `<span class="font-semibold ${gevFarge}">${gevinst >= 0 ? '+' : ''}${fmtKr(gevinst)}</span><br><span class="text-xs ${gevFarge}">${gevPct >= 0 ? '+' : ''}${fmtPst(gevPct, 1)}</span>`
      : '—';
    const isOpen = _aapneDetailRader.has(a.ticker);
    return `
    <tr class="table-row" data-ticker="${escHtml(a.ticker)}">
      <td class="px-4 py-3 font-semibold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</td>
      <td class="px-4 py-3 hidden sm:table-cell text-gray-600 dark:text-gray-400 text-sm">${escHtml(a.navn)}</td>
      <td class="px-4 py-3 text-right">
        <input type="number" min="1" value="${a.antall}"
          class="w-20 text-right text-sm border border-gray-200 dark:border-gray-700 rounded px-2 py-1 bg-transparent focus:outline-none focus:ring-1 focus:ring-brand-500"
          data-ticker="${escHtml(a.ticker)}" />
      </td>
      <td class="px-4 py-3 text-right"><span class="yield-badge ${yieldKlasse(a.utbytte_yield)}">${fmtPst(a.utbytte_yield, 2)}</span></td>
      <td class="px-4 py-3 text-right font-semibold">${fmtKr(a.forv_ar)}</td>
      <td class="px-4 py-3 text-right hidden lg:table-cell text-sm">${kostTd}</td>
      <td class="px-4 py-3 text-right hidden lg:table-cell text-sm">${gevTd}</td>
      <td class="px-4 py-3 text-center hidden sm:table-cell text-gray-600 dark:text-gray-400 text-sm whitespace-nowrap tabular-nums">${a.ex_dato ? datoKort(a.ex_dato) : '—'}</td>
      <td class="px-4 py-3 text-center hidden sm:table-cell"><span class="frekvens-badge">${escHtml(a.frekvens)}</span></td>
      <td class="px-4 py-3 text-center">
        <div class="flex items-center justify-center gap-1">
          <button class="pf-detail-toggle p-1 text-gray-500 dark:text-gray-400 hover:text-brand-500 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Vis transaksjoner" aria-expanded="${isOpen}">
            <svg class="w-4 h-4 pointer-events-none transition-transform${isOpen ? ' rotate-180' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
          </button>
          <button class="pf-slett p-1 text-gray-500 dark:text-gray-400 hover:text-red-500 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Fjern">
            <svg class="w-4 h-4 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
      </td>
    </tr>
    <tr class="pf-detail-rad${isOpen ? '' : ' hidden'}" data-for="${escHtml(a.ticker)}">
      <td colspan="10" class="px-4 pb-4 bg-gray-50 dark:bg-gray-900/30 border-b border-gray-100 dark:border-gray-800 border-l-[3px] border-l-gray-300 dark:border-l-gray-700">
        ${byggDetailHtml(a.ticker, kb, marked)}
      </td>
    </tr>`;
  }).join('');

  // Dummy-rader nederst i tabellen
  if (dummyBeholdning.length) {
    tbody.innerHTML += `<tr><td colspan="10" class="px-4 pt-4 pb-1 text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wide">Plassholdere (ikke tilgjengelig i appen ennå)</td></tr>` +
      dummyBeholdning.map(a => {
        const kb = beregnKostbasis(a.ticker);
        const harKb = kb.antall > 0 && kb.totalKost > 0;
        const kostTd = harKb ? `<span class="text-xs">${fmtKr(kb.totalKost)}</span><br><span class="text-xs text-gray-500 dark:text-gray-400">${kb.vwap.toLocaleString('nb-NO',{maximumFractionDigits:1})} kr/stk</span>` : '—';
        const isOpen = _aapneDetailRader.has(a.ticker);
        return `
    <tr class="table-row opacity-50" data-ticker="${escHtml(a.ticker)}">
      <td class="px-4 py-3 font-mono text-xs text-gray-500 dark:text-gray-400">—</td>
      <td class="px-4 py-3 hidden sm:table-cell text-gray-500 dark:text-gray-400 text-sm italic">${escHtml(a.navn)}</td>
      <td class="px-4 py-3 text-right text-sm text-gray-500 dark:text-gray-400">${a.antall}</td>
      <td class="px-4 py-3 text-right text-gray-500 dark:text-gray-400 text-xs">—</td>
      <td class="px-4 py-3 text-right text-gray-500 dark:text-gray-400 text-xs">—</td>
      <td class="px-4 py-3 text-right hidden lg:table-cell text-sm">${kostTd}</td>
      <td class="px-4 py-3 text-right hidden lg:table-cell text-sm text-gray-500 dark:text-gray-400">—</td>
      <td class="px-4 py-3 text-center hidden sm:table-cell text-gray-500 dark:text-gray-400 text-xs">—</td>
      <td class="px-4 py-3 text-center hidden sm:table-cell"><span class="text-xs text-amber-500 dark:text-amber-400">plassholder</span></td>
      <td class="px-4 py-3 text-center">
        <div class="flex items-center justify-center gap-1">
          <button class="pf-detail-toggle p-1 text-gray-500 dark:text-gray-400 hover:text-brand-500 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Vis transaksjoner" aria-expanded="${isOpen}">
            <svg class="w-4 h-4 pointer-events-none transition-transform${isOpen ? ' rotate-180' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
          </button>
          <button class="pf-slett p-1 text-gray-500 dark:text-gray-400 hover:text-red-500 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Fjern">
            <svg class="w-4 h-4 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
      </td>
    </tr>
    <tr class="pf-detail-rad${isOpen ? '' : ' hidden'}" data-for="${escHtml(a.ticker)}">
      <td colspan="10" class="px-4 pb-4 bg-gray-50 dark:bg-gray-900/30 border-b border-gray-100 dark:border-gray-800" style="border-left:3px solid #9c7029">
        ${byggDetailHtml(a.ticker, kb, 0)}
      </td>
    </tr>`;
      }).join('');
  }

  // Sum-rad i footer
  document.getElementById('pf-tabell-footer').innerHTML = `
    <tr>
      <td colspan="2" class="px-4 py-3 text-sm text-gray-500 dark:text-gray-400">Totalt (${alleBeholdning.length} selskaper)</td>
      <td class="px-4 py-3 text-right text-sm text-gray-500 dark:text-gray-400">${alleBeholdning.reduce((s,a)=>s+a.antall,0)} aksjer</td>
      <td></td>
      <td class="px-4 py-3 text-right font-semibold text-gray-900 dark:text-gray-100 tabular-nums">${fmtKr(totalAr)}</td>
      <td colspan="5"></td>
    </tr>`;

  // Mobilkort med utvidbare detalj-paneler
  const kortBody = document.getElementById('pf-kort-body');
  if (kortBody) {
    kortBody.innerHTML = beholdning.map(a => {
      const kb     = beregnKostbasis(a.ticker);
      const harKb  = kb.antall > 0 && kb.totalKost > 0;
      const marked = a.antall * (a.pris || 0);
      const gevinst = harKb ? marked - kb.totalKost : null;
      const gevFarge = gevinst !== null ? (gevinst >= 0 ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400') : '';
      const isOpen   = _aapneDetailRader.has(a.ticker);
      return `<div class="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden">
        <div class="p-3 flex items-start justify-between gap-2 cursor-pointer select-none pf-kort-header" data-ticker="${escHtml(a.ticker)}">
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2 mb-0.5">
              <span class="font-semibold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
              <span class="yield-badge ${yieldKlasse(a.utbytte_yield)}">${fmtPst(a.utbytte_yield, 2)}</span><span class="text-[11px] text-gray-500 dark:text-gray-400 -ml-1">yield</span>
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400 truncate">${escHtml(a.navn)}</div>
            <div class="flex items-center gap-3 mt-1.5 text-xs">
              <span class="text-gray-500 dark:text-gray-400">${aksjerTekst(a.antall)}${a.pris ? ' · ' + a.pris.toLocaleString('nb-NO', {maximumFractionDigits: 2}) + ' kr' : ''}</span>
              <span class="font-semibold text-gray-900 dark:text-gray-100 ml-auto tabular-nums">${fmtKr(a.forv_ar)}/år</span>
            </div>
            ${gevinst !== null ? `<div class="mt-1 text-xs font-medium tabular-nums ${gevFarge}">${gevinst >= 0 ? '+' : ''}${fmtKr(gevinst)} (${fmtPst((gevinst / kb.totalKost * 100), 1)})</div>` : ''}
          </div>
          <svg class="w-4 h-4 text-gray-400 shrink-0 mt-0.5 transition-transform${isOpen ? ' rotate-180' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
        </div>
        <div class="pf-kort-detalj pf-detail-rad${isOpen ? '' : ' hidden'} border-t border-gray-100 dark:border-gray-800 border-l-[3px] border-l-gray-300 dark:border-l-gray-700 px-3 pb-3" data-for="${escHtml(a.ticker)}">
          ${byggDetailHtml(a.ticker, kb, marked)}
        </div>
      </div>`;
    }).join('');

    // Dummy-kort mobilvisning
    if (dummyBeholdning.length) {
      kortBody.innerHTML += `<div class="text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wide px-1 pt-2">Plassholdere</div>` +
        dummyBeholdning.map(a => {
          const kb    = beregnKostbasis(a.ticker);
          const isOpen = _aapneDetailRader.has(a.ticker);
          return `<div class="bg-white dark:bg-gray-900 rounded-xl border border-amber-200 dark:border-amber-900/40 shadow-sm overflow-hidden opacity-60">
        <div class="p-3 flex items-start justify-between gap-2 cursor-pointer select-none pf-kort-header" data-ticker="${escHtml(a.ticker)}">
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2 mb-0.5">
              <span class="text-xs text-amber-600 dark:text-amber-400 font-medium">Plassholder</span>
            </div>
            <div class="text-sm text-gray-600 dark:text-gray-400 italic">${escHtml(a.navn)}</div>
            <div class="text-xs text-gray-500 dark:text-gray-400 mt-1">${aksjerTekst(a.antall)} · data mangler</div>
          </div>
          <svg class="w-4 h-4 text-gray-400 shrink-0 mt-0.5 transition-transform${isOpen ? ' rotate-180' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
        </div>
        <div class="pf-kort-detalj pf-detail-rad${isOpen ? '' : ' hidden'} border-t border-amber-100 dark:border-amber-900/30 px-3 pb-3" style="border-left:3px solid #9c7029" data-for="${escHtml(a.ticker)}">
          ${byggDetailHtml(a.ticker, kb, 0)}
        </div>
      </div>`;
        }).join('');
    }

    kortBody.onclick = e => {
      // Klikk inne i detalj-panel — håndter knapper
      if (e.target.closest('.pf-kort-detalj')) {
        const leggTilBtn = e.target.closest('.pf-detail-legg-til');
        if (leggTilBtn) {
          _registrerTransaksjonFraRad(leggTilBtn, leggTilBtn.closest('.pf-detail-rad'));
          return;
        }
        const txSlett = e.target.closest('.pf-tx-slett');
        if (txSlett) {
          const { ticker, id } = txSlett.dataset;
          const txData = hentTransaksjoner();
          if (txData[ticker]) {
            txData[ticker] = txData[ticker].filter(t => String(t.id) !== String(id));
            if (!txData[ticker].length) delete txData[ticker];
          }
          lagreTransaksjoner(txData);
          _aapneDetailRader.add(ticker);
          visPortefolje();
          return;
        }
        return;
      }
      // Klikk på korthodet → toggle detalj
      const header = e.target.closest('.pf-kort-header');
      if (!header) return;
      const ticker = header.dataset.ticker;
      const isOpen = _aapneDetailRader.has(ticker);
      if (isOpen) _aapneDetailRader.delete(ticker); else _aapneDetailRader.add(ticker);
      const panel  = kortBody.querySelector(`.pf-kort-detalj[data-for="${ticker}"]`);
      const chevron = header.querySelector('svg');
      if (panel)  panel.classList.toggle('hidden', isOpen);
      if (chevron) chevron.style.transform = isOpen ? '' : 'rotate(180deg)';
    };
  }

  // Sektorfordeling
  visMiniSektorChart(alleBeholdning);

  // Event delegation for hele tbody
  tbody.onclick = e => {
    // Expand/kollaps detail-rad
    const toggleBtn = e.target.closest('.pf-detail-toggle');
    if (toggleBtn) {
      const ticker = toggleBtn.dataset.ticker;
      const isOpen = _aapneDetailRader.has(ticker);
      if (isOpen) _aapneDetailRader.delete(ticker); else _aapneDetailRader.add(ticker);
      const rad     = tbody.querySelector(`.pf-detail-rad[data-for="${ticker}"]`);
      const chevron = toggleBtn.querySelector('svg');
      if (rad)     rad.classList.toggle('hidden', isOpen);
      if (chevron) chevron.style.transform = isOpen ? '' : 'rotate(180deg)';
      toggleBtn.setAttribute('aria-expanded', !isOpen);
      return;
    }
    // Legg til transaksjon fra detail-rad
    const leggTilBtn = e.target.closest('.pf-detail-legg-til');
    if (leggTilBtn) {
      _registrerTransaksjonFraRad(leggTilBtn, leggTilBtn.closest('.pf-detail-rad'));
      return;
    }
    // Slett transaksjon fra detail-rad
    const txSlett = e.target.closest('.pf-tx-slett');
    if (txSlett) {
      const { ticker, id } = txSlett.dataset;
      const txData = hentTransaksjoner();
      if (txData[ticker]) {
        txData[ticker] = txData[ticker].filter(t => String(t.id) !== String(id));
        if (!txData[ticker].length) delete txData[ticker];
      }
      lagreTransaksjoner(txData);
      _aapneDetailRader.add(ticker);
      visPortefolje();
      return;
    }
    // Fjern aksje fra portefølje
    const slett = e.target.closest('.pf-slett');
    if (slett) {
      const ticker2 = slett.dataset.ticker;
      const pf2 = hentPF();
      delete pf2[ticker2];
      lagrePF(pf2);
      if (ticker2.startsWith('_')) {
        const meta2 = hentDummyMeta();
        delete meta2[ticker2];
        lagreDummyMeta(meta2);
      }
      visPortefolje();
      return;
    }
    // Rad-klikk → vis modal (ikke på input/knapp)
    const tr = e.target.closest('tr[data-ticker].table-row');
    if (tr && !e.target.closest('input, button')) {
      const aksje = alleAksjer.find(a => a.ticker === tr.dataset.ticker);
      if (aksje) visModal(aksje);
    }
  };

  tbody.addEventListener('change', e => {
    if (!e.target.matches('input[data-ticker]')) return;
    const v = parseInt(e.target.value, 10);
    if (!v || v < 1) { e.target.value = hentPF()[e.target.dataset.ticker]; return; }
    const pf2 = hentPF();
    pf2[e.target.dataset.ticker] = v;
    lagrePF(pf2);
    visPortefolje();
  });

  // ── KVARTALSVIS TIDSLINJE ─────────────────────────────────────────────────
  // Hele porteføljen, som månedsgrafen: søket i beholdningen skal ikke endre
  // statistikken.
  const kvartaler = ['K1 (jan–mar)', 'K2 (apr–jun)', 'K3 (jul–sep)', 'K4 (okt–des)'];
  const kvartalSummer = _kvartalSummer(alleBeholdning);

  const maksKvartal = Math.max(...kvartalSummer);
  document.getElementById('pf-tidslinje').innerHTML = kvartaler.map((label, i) => {
    const v = kvartalSummer[i];
    const pct = maksKvartal > 0 ? (v / maksKvartal * 100).toFixed(1) : 0;
    return `
      <div class="flex items-center gap-3">
        <span class="text-xs text-gray-500 dark:text-gray-400 w-28 shrink-0">${label}</span>
        <div class="flex-1 h-5 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full bg-gray-400 dark:bg-gray-500 rounded-full transition-all" style="width:${pct}%"></div>
        </div>
        <span class="text-xs font-semibold w-24 text-right tabular-nums">${fmtKr(v)}</span>
      </div>`;
  }).join('');

  // Lagre for lazy chart-tegning ved tab-bytte
  window._pfSisteData = { beholdning: alleBeholdning, totalAr };
  // Tegn chart for aktiv stats-tab
  if (aktivStatsTab === 'oversikt')      visYieldChart(alleBeholdning);
  if (aktivStatsTab === 'inntekt')       { visUtbyttePrognose(alleBeholdning); visMaanedChart(alleBeholdning); visTommeMaaneder(alleBeholdning); }
  if (aktivStatsTab === 'beholdning')    { visVerdiChart(alleBeholdning); visCharts(alleBeholdning, totalAr); }
  if (aktivStatsTab === 'sektorer')      { visHHI(alleBeholdning); visSektorYieldChart(alleBeholdning); visCharts(alleBeholdning, totalAr); }
  if (aktivStatsTab === 'skatt')         visSkatteaar();
  if (!['beholdning','sektorer'].includes(aktivStatsTab)) {
    const cw = document.getElementById('pf-charts-wrapper');
    if (cw) cw.style.display = 'none';
  }
}


// ── HJELPERE FOR MÅNEDLIG DISTRIBUSJON ────────────────────────────────────
function _frekvensAntall(f) {
  return { 'Månedlig': 12, 'Kvartalsvis': 4, 'Halvårlig': 2, 'Årlig': 1 }[f] || 1;
}

/**
 * Beløpet per aksje for den neste utbetalingen: { belop, annonsert } eller null.
 *
 * Det annonserte beløpet når selskapet har oppgitt det for nettopp denne
 * ex-datoen, ellers årsraten delt på antall utbetalinger. Tre steder regnet
 * dette hver for seg, og for Telenor sto tre tall på samme skjerm:
 * «Neste utbetaling 1 000 kr» (antall × siste utbetaling, 5,00 i mai),
 * «960 kr» (årsraten / 2) — og det riktige, 4,70 × antall, ingen steder
 * (2026-10-06). `siste_utbytte` er det som *er* betalt, ikke det som kommer.
 */
function nesteUtbyttePerAksje(a) {
  if (!a) return null;
  if (a.annonsert_utbytte > 0 && a.annonsert_ex && a.annonsert_ex === a.ex_dato) {
    return { belop: a.annonsert_utbytte, annonsert: true };
  }
  if (a.utbytte_per_aksje > 0) {
    return { belop: a.utbytte_per_aksje / _frekvensAntall(a.frekvens), annonsert: false };
  }
  return null;
}

/**
 * Månedene en aksje faktisk pleier å betale utbytte i (0-indeksert).
 *
 * `utbetalingsmaaneder` er utledet av flere års reelle utbetalinger og er det
 * mest pålitelige mønsteret vi har — den krever at måneden går igjen i minst
 * to år, og hopper over inneværende år fordi det er ufullstendig.
 *
 * Den ble beregnet for 142 av 155 aksjer og **brukt null steder i frontend**
 * fram til 15.09.2026, mens denne funksjonen falt tilbake på en hardkodet
 * gjetning. Målt mot datasettet bommet gjetningen på *samtlige* faktiske
 * utbetalingsmåneder for 121 av de 136 aksjene den gjaldt: årlige betalere ble
 * plassert i desember, mens de i praksis betaler i mars–mai. Bare 6 aksjer har
 * en `betaling_dato` å forankre i, så fallbacken traff nesten hele katalogen.
 *
 * Tabellen nederst beholdes for de 13 aksjene uten mønsterdata — en gjetning
 * er bedre enn ingenting når vi ikke har noe, men den skal aldri brukes når vi
 * har noe.
 */
function _betalingsMaaneder(a) {
  const ekte = Array.isArray(a.utbetalingsmaaneder) ? a.utbetalingsmaaneder : [];
  if (ekte.length) {
    const mnder = [...new Set(ekte.map(m => Number(m) - 1))]
      .filter(m => Number.isInteger(m) && m >= 0 && m <= 11)
      .sort((x, y) => x - y);
    if (mnder.length) return mnder;
  }
  const ant = _frekvensAntall(a.frekvens);
  if (a.betaling_dato) {
    const base = new Date(a.betaling_dato).getMonth();
    const intervall = 12 / ant;
    return Array.from({ length: ant }, (_, i) => Math.round((base + i * intervall) % 12));
  }
  return ({
    'Månedlig':    [0,1,2,3,4,5,6,7,8,9,10,11],
    'Kvartalsvis': [2,5,8,11],
    'Halvårlig':   [5,11],
    'Årlig':       [11],
  })[a.frekvens] || [11];
}

// ── YIELD-FORDELING (Oversikt) ────────────────────────────────────────────
function visYieldChart(beholdning) {
  const el = document.getElementById('pf-yield-chart');
  if (!el || !beholdning.length) return;
  const fmtKr = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';
  const buckets = [
    // Grå skala: mørkere søyle for høyere yield. Turkis betydde ingenting.
    { label: '< 3\u00a0%',  min: 0, max: 3,   color: '#cbd5e1', items: [] },
    { label: '3–6\u00a0%',  min: 3, max: 6,   color: '#94a3b8', items: [] },
    { label: '6–9\u00a0%',  min: 6, max: 9,   color: '#64748b', items: [] },
    { label: '≥ 9\u00a0%',  min: 9, max: 999, color: '#475569', items: [] },
  ];
  beholdning.forEach(a => {
    const y = a.utbytte_yield || 0;
    const b = buckets.find(b => y >= b.min && y < b.max);
    if (b) b.items.push(a);
  });
  const maks = Math.max(...buckets.map(b => b.items.length), 1);
  el.innerHTML = buckets.map(b => {
    const pct = (b.items.length / maks * 100).toFixed(1);
    const forv = b.items.reduce((s, a) => s + a.forv_ar, 0);
    return `
      <div>
        <div class="flex items-center justify-between mb-1">
          <span class="text-xs font-semibold text-gray-700 dark:text-gray-300">${b.label}</span>
          <span class="text-xs text-gray-500 dark:text-gray-400">${aksjerTekst(b.items.length)}${forv > 0 ? ' · ' + fmtKr(forv) + '/år' : ''}</span>
        </div>
        <div class="h-4 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full rounded-full transition-all duration-500" style="width:${pct}%;background:${b.color}"></div>
        </div>
        <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5 truncate">${b.items.map(a => escHtml(a.ticker)).join(', ') || '—'}</p>
      </div>`;
  }).join('');
}

// ── MÅNEDLIG INNTEKT (Inntekt) ────────────────────────────────────────────
// Forventet utbytte per måned (0–11). Delt av grafen og kortet «Måneder uten
// ex-dato», så de to aldri kan være uenige om hvilke måneder som er tomme.
function _maanedSummer(beholdning) {
  const mnd = Array(12).fill(0);
  beholdning.forEach(a => {
    const mnder = _betalingsMaaneder(a);
    if (!mnder.length) return;
    // Del på antall måneder vi faktisk plasserer i, ikke på frekvensetiketten.
    // utbetalingsmaaneder kan ha et annet antall enn etiketten tilsier — en
    // halvårlig betaler kan ha tre måneder fordi datoene glir mellom år — og da
    // ville årssummen i grafen blitt for høy. Se CLAUDE.md om frekvensetikett
    // ved siden av en månedsliste som ikke stemmer med den.
    const perBetaling = (a.forv_ar || 0) / mnder.length;
    mnder.forEach(m => { mnd[m] += perBetaling; });
  });
  return mnd;
}

// Forventet utbytte per kvartal, summert fra månedene over. Da kan
// kvartalsgrafen og månedsgrafen aldri være uenige. Før hadde kvartalene en
// egen regel, og en årlig betaler uten kjent dato havnet i K1: DNB, med
// ex-dato i april, sto i K1 mens månedsgrafen rett under viste april.
function _kvartalSummer(beholdning) {
  const mnd = _maanedSummer(beholdning);
  return [0, 1, 2, 3].map(k => mnd[3 * k] + mnd[3 * k + 1] + mnd[3 * k + 2]);
}

function visMaanedChart(beholdning) {
  const el = document.getElementById('pf-maaned-chart');
  if (!el || !beholdning.length) return;
  const mnd = _maanedSummer(beholdning);
  const maks = Math.max(...mnd, 1);
  const fmtKr = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';
  const navn = ['Jan','Feb','Mar','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Des'];
  const iMnd = new Date().getMonth();
  el.innerHTML = `
    <div class="flex items-end gap-0.5">
      ${mnd.map((v, i) => {
        // Pikselhøyde, ikke prosent: %-høyde kollapser mot auto-høyde-forelder i items-end-flex
        const hPx = v > 0 ? Math.max(4, Math.round(v / maks * 96)) : 0;
        const er = i === iMnd;
        const farge = er ? 'bg-gray-700 dark:bg-gray-300' : 'bg-gray-300 dark:bg-gray-600';
        const op = v > 0 ? '1' : '0.15';
        return `<div class="flex-1 flex flex-col items-center justify-end gap-0.5 group relative" title="${navn[i]}: ${fmtKr(v)}">
          <div class="w-full rounded-t-sm transition-all duration-500 ${farge}" style="height:${hPx}px;opacity:${op}"></div>
          <span class="text-[9px] ${er ? 'font-bold text-gray-900 dark:text-gray-100' : 'text-gray-500 dark:text-gray-400'}">${navn[i][0]}</span>
        </div>`;
      }).join('')}
    </div>
    <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-2">
      <span>Lavest: <strong>${fmtKr(mnd.some(v=>v>0) ? Math.min(...mnd.filter(v=>v>0)) : 0)}</strong></span>
      <span>Høyest: <strong>${fmtKr(Math.max(...mnd))}</strong></span>
    </div>
    ${_jevnhetTekst(mnd, navn)}`;
}

/**
 * Hvor ujevnt utbyttet ditt kommer gjennom året, og hvilke måneder som er tomme.
 *
 * Norsk utbytte er stuet sammen om våren — 47 % av alle utbetalingsmåneder i
 * katalogen ligger i mars–mai — så en portefølje satt sammen uten tanke på tid
 * gir nesten alltid noen tomme måneder. Dette sier bare hva som er observert.
 * Hvilke aksjer som har gått ex i de tomme månedene, står i et eget kort
 * (visTommeMaaneder()) — som et filter på historikken, ikke en anbefaling.
 */
function _jevnhetTekst(mnd, navn) {
  const sum = mnd.reduce((s, v) => s + v, 0);
  if (sum <= 0) return '';
  const topp3 = [...mnd].sort((a, b) => b - a).slice(0, 3).reduce((s, v) => s + v, 0);
  const andel = Math.round(topp3 / sum * 100);
  // Månedsnavn er små bokstaver i løpende norsk tekst, selv når de står med
  // stor forbokstav som akseetiketter i grafen over.
  const tomme = mnd.map((v, i) => (v > 0 ? null : navn[i].toLowerCase())).filter(Boolean);

  // Uten tomme måneder ville «fordelt over hele året» stått ved siden av en
  // konsentrasjonsandel på 80 % og lest som en selvmotsigelse. Derfor to ulike
  // setninger, ikke én med et påheng.
  const tommeTekst = tomme.length
    ? `Ingen utbetalinger i ${tomme.length === 12 ? 'noen måned' :
        tomme.slice(0, -1).join(', ') + (tomme.length > 1 ? ' og ' : '') + tomme[tomme.length - 1]}.`
    : 'Du har utbetalinger i alle tolv måneder.';

  return `<p class="text-xs text-gray-500 dark:text-gray-400 mt-2 leading-relaxed">
      De tre største månedene står for <strong>${fmtPst(andel, 0)}</strong> av årsinntekten.
      ${tommeTekst}
      Månedene er ex-datoer; utbetalingen kommer som regel én til to uker senere.
    </p>`;
}

// ── MÅNEDER UTEN EX-DATO (Inntekt) ────────────────────────────────────────
const MND_KORT = ['Jan','Feb','Mar','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Des'];
const MND_LANG = ['januar','februar','mars','april','mai','juni',
                  'juli','august','september','oktober','november','desember'];
const TOMME_MND_VIS = 6;
let _valgtTomMnd = null;   // 0–11, overlever re-render
let _visAlleTomMnd = false;

/**
 * Månedene der ingen av aksjene i porteføljen pleier å gå ex-utbytte, og
 * aksjene i katalogen som har gjort det. Utvalget gjøres av
 * aksjerMedExIMaaned() i ui.js; her bygges bare kortet.
 *
 * Standardvalget er den første tomme måneden fra og med inneværende — det er
 * den som er nærmest å merke i kontoen.
 */
function visTommeMaaneder(beholdning) {
  const el = document.getElementById('pf-tomme-mnd');
  if (!el) return;
  const mnd = _maanedSummer(beholdning);
  if (!mnd.some(v => v > 0)) { el.innerHTML = ''; el.parentElement?.classList.add('hidden'); return; }
  el.parentElement?.classList.remove('hidden');

  const tomme = mnd.map((v, i) => (v > 0 ? null : i)).filter(i => i !== null);
  if (!tomme.length) {
    el.innerHTML = '<p class="text-xs text-gray-500 dark:text-gray-400">Aksjene dine har ex-dato i alle tolv måneder.</p>';
    return;
  }
  const iMnd = new Date().getMonth();
  if (!tomme.includes(_valgtTomMnd)) {
    _valgtTomMnd = tomme.find(i => i >= iMnd) ?? tomme[0];
    _visAlleTomMnd = false;
  }
  const valgt = _valgtTomMnd;

  const eide = new Set(beholdning.map(a => a.ticker));
  const liste = aksjerMedExIMaaned(window.alleAksjer || [], valgt + 1, eide);
  const synlige = _visAlleTomMnd ? liste : liste.slice(0, TOMME_MND_VIS);

  const tommeNavn = tomme.map(i => MND_LANG[i]);
  const tommeTekst = tommeNavn.length === 1 ? tommeNavn[0]
    : tommeNavn.slice(0, -1).join(', ') + ' og ' + tommeNavn[tommeNavn.length - 1];

  const piller = tomme.map(i => `<button type="button" data-tom-mnd="${i}"
      class="toppliste-pill${i === valgt ? ' active' : ''}" aria-pressed="${i === valgt}">${MND_KORT[i]}</button>`).join('');

  const rader = synlige.map(k => `
      <button type="button" data-ticker="${escHtml(k.ticker)}"
        class="w-full flex items-center justify-between gap-3 py-2 border-b border-gray-100 dark:border-gray-800 last:border-0 text-left hover:bg-gray-50 dark:hover:bg-gray-800/50 rounded">
        <span class="min-w-0">
          <span class="font-semibold text-sm text-gray-900 dark:text-gray-100">${escHtml(k.ticker)}</span>
          <span class="block text-xs text-gray-500 dark:text-gray-400 truncate">${escHtml(k.navn)}${k.maaneder ? ' · ex i ' + escHtml(k.maaneder) : ''}</span>
        </span>
        <span class="text-right shrink-0">
          <span class="block text-sm font-semibold text-gray-800 dark:text-gray-200 tabular-nums">${fmtPst(k.betaltYield, 1)}</span>
          <span class="block text-[11px] text-gray-500 dark:text-gray-400">${k.rekke ? k.rekke + ' år på rad' : 'betalt 12 mnd'}</span>
        </span>
      </button>`).join('');

  const flere = liste.length > TOMME_MND_VIS
    ? `<button type="button" data-tom-alle class="mt-2 text-xs font-medium text-green-700 dark:text-green-400 hover:underline">${
        _visAlleTomMnd ? 'Vis færre' : `Vis alle ${liste.length}`}</button>`
    : '';

  el.innerHTML = `
    <p class="text-xs text-gray-500 dark:text-gray-400 leading-relaxed mb-3">
      Ingen av aksjene dine har pleid å gå ex-utbytte i <strong>${tommeTekst}</strong>.
      Velg en måned for å se hvilke aksjer i katalogen som har gjort det i minst to av de siste årene.
    </p>
    <div class="flex flex-wrap gap-2 mb-3">${piller}</div>
    ${liste.length
      ? `<p class="text-xs text-gray-500 dark:text-gray-400 mb-1">${liste.length} ${liste.length === 1 ? 'aksje' : 'aksjer'} med ex-dato i ${MND_LANG[valgt]}, sortert etter hvor lenge utbytterekken har holdt. Yield er det som faktisk er betalt siste 12 måneder.</p>
         <div>${rader}</div>${flere}`
      : `<p class="text-xs text-gray-500 dark:text-gray-400">Ingen aksjer i katalogen har gått ex i ${MND_LANG[valgt]} i minst to av de siste årene og betalt utbytte det siste året.</p>`}
    <button type="button" data-bygg-aar class="inline-flex items-center min-h-11 mt-1 text-xs text-left font-medium text-brand-600 dark:text-brand-400 hover:underline">Prøv nye aksjer i Utbytteåret og se hva de fyller</button>
    <p class="text-[11px] text-gray-500 dark:text-gray-400 mt-1">Et filter på historiske ex-datoer, ikke en anbefaling. Selskaper kan flytte, kutte eller stoppe utbyttet, og pengene kommer som regel én til to uker etter ex-datoen.</p>`;

  if (!el.dataset.koblet) {
    el.dataset.koblet = '1';
    el.addEventListener('click', e => {
      const pille = e.target.closest('[data-tom-mnd]');
      if (pille) {
        _valgtTomMnd = Number(pille.dataset.tomMnd);
        _visAlleTomMnd = false;
        visTommeMaaneder((window._pfSisteData || {}).beholdning || []);
        return;
      }
      if (e.target.closest('[data-bygg-aar]')) { aapneKalkulator('aar'); return; }
      if (e.target.closest('[data-tom-alle]')) {
        _visAlleTomMnd = !_visAlleTomMnd;
        visTommeMaaneder((window._pfSisteData || {}).beholdning || []);
        return;
      }
      const rad = e.target.closest('[data-ticker]');
      if (rad) {
        const a = (window.alleAksjer || []).find(x => x.ticker === rad.dataset.ticker);
        if (a) visModal(a);
      }
    });
  }
}

// ── SKATTEÅRET (Statistikk → Skatt) ───────────────────────────────────────
let _valgtSkatteaar = null;

/**
 * Årsoversikt til kontroll av skattemeldingen, bygget av beregnSkatteaar().
 *
 * Skattemeldingen er forhåndsutfylt fra VPS og forvalter, så dette er et
 * kontrollgrunnlag — ikke en erstatning. Kortet sier det, sammen med det vi
 * ikke vet: framført skjerming fra tidligere år, og hvilke aksjer som ligger på
 * aksjesparekonto.
 *
 * Standardåret er fjoråret fram til og med mai (skattemeldingen leveres om
 * våren), deretter inneværende år som et løpende anslag.
 */
/**
 * Aksjer der selskapet har betalt tilbake kapital, og der appen har regnet
 * eldre utbetalinger i året som utbytte. Selskapets nyeste melding sier bare
 * noe om utbetalingene etter den, så de før kan ha vært tilbakebetaling også.
 */
function _kapitalUsikker(txMap, aar) {
  const andelFn = typeof kapitalAndel === 'function' ? kapitalAndel : () => 0;
  const tickere = Object.entries(txMap || {}).filter(([ticker, liste]) => {
    const aksje = (window.alleAksjer || []).find(a => a.ticker === ticker);
    return aksje && andelFn(aksje) > 0
      && liste.some(t => t.beregnet && t.type === 'utbytte' && skatteaarFor(ticker, t.dato || '') === aar
        && !_kapitalAndelFor(aksje, t.dato));
  }).map(([t]) => t);
  if (!tickere.length) return '';
  return `<p class="text-xs text-gray-600 dark:text-gray-400 mt-3 leading-relaxed">${tickere.map(escHtml).join(', ').replace(/, ([^,]*)$/, ' og $1')} har ifølge selskapets siste melding betalt tilbake innbetalt kapital. Appen vet bare hva utbetalingene etter den meldingen var, og har regnet de tidligere som utbytte. Sjekk årsoppgaven fra megleren, og registrer utbetalingen som «Tilbakebetalt kapital» der det stemmer.</p>`;
}

/** Utbytter som står i et annet år enn ex-datoen, og de som ikke er med ennå. */
function _skatteaarNote(flyttet, kommende, aar) {
  const p = t => `<p class="text-xs text-gray-600 dark:text-gray-400 mt-3 leading-relaxed">${t}</p>`;
  const navn = x => `${escHtml(x.ticker)} med ex-dato ${formaterDato(x.dato)}${x.delt ? ' (aksjene du eide ved nyttår)' : ''}`;
  const liste = l => l.map(navn).join(', ').replace(/, ([^,]*)$/, ' og $1');
  const inn = flyttet.filter(x => x.aar === aar), bort = flyttet.filter(x => x.aar !== aar);
  let ut = '';
  if (flyttet.length) {
    ut += p('Utbytte skattlegges i året det er vedtatt.'
      + (inn.length ? ` Med her er derfor utbyttet fra ${liste(inn)}.` : '')
      + (bort.length ? ` Utbyttet fra ${liste(bort)} hører til ${aar - 1}.` : ''));
  }
  if (kommende.length) {
    ut += p(`Utbyttet fra ${liste(kommende)} hører til ${aar} hvis det er vedtatt før nyttår. Det kommer med her når ex-datoen er passert.`);
  }
  return ut;
}

// ── UTBYTTESKATT (Verktøy → Kalkulator) ───────────────────────────────────

/**
 * Kjøpene til skattekalkulatoren: { TICKER: [{ antall, kurs, dato }] }, det som
 * er igjen av hvert kjøp etter salg, eldste først. Registrert utbytte og kapital
 * holdes utenfor: kalkulatoren trekker selv kapitalen fra inngangsverdien.
 * Aksjer uten registrert kjøp får bare antallet.
 */
function kjopTilSkatt(txMap, beholdning) {
  const ut = {};
  Object.entries(txMap || {}).forEach(([ticker, liste]) => {
    const handler = (liste || []).filter(t => t.type === 'kjøp' || t.type === 'salg');
    const lotter = beregnKostbasis(ticker, { [ticker]: handler }).lotter
      .filter(l => l.antall > 0 && l.dato).map(l => ({ antall: l.antall, kurs: l.kurs, dato: l.dato }));
    if (lotter.length) ut[ticker] = lotter;
  });
  Object.entries(beholdning || {}).forEach(([ticker, antall]) => {
    if (!ut[ticker] && Number(antall) > 0) ut[ticker] = [{ antall: Number(antall) }];
  });
  return ut;
}

let _utbytteskatt = null;

/** Åpner skattekalkulatoren med aksjene i porteføljen øverst. */
function visUtbytteskatt(ticker) {
  if (typeof usStart !== 'function' || !document.getElementById('us-aksje')) return;
  const eier = kjopTilSkatt(hentTransaksjoner(), hentPF());
  if (_utbytteskatt) { _utbytteskatt.oppdater(eier, ticker); return; }
  const rader = usRader(window.alleAksjer || [], _kapitalAndelFor);
  if (!rader.length) return;   // dataene er ikke lastet ennå
  _utbytteskatt = usStart({ rader, eier, ticker });
  document.getElementById('us-til-skatteaar')?.addEventListener('click', () => {
    ['[data-tab="portfolio"]', '[data-pf-tab="statistikk"]', '[data-stats-tab="skatt"]'].forEach(v => document.querySelector(v)?.click());
    window.scrollTo({ top: 0 });
  });
}

/** Åpner et av verktøyene under Verktøy → Kalkulator. */
function aapneKalkulator(fane) {
  ['[data-tab="verktoy"]', '[data-verktoy-subtab="kalkulator"]', `[data-kalk-tab="${fane}"]`].forEach(v => document.querySelector(v)?.click());
  window.scrollTo({ top: 0 });
}

/** Fra Skatt-fanen til kalkulatoren, med aksjen valgt. */
function aapneUtbytteskatt(ticker) {
  aapneKalkulator('skatt');
  visUtbytteskatt(ticker);
}

// ── UTBYTTEÅRET (Verktøy → Kalkulator) ────────────────────────────────────

/**
 * Aksjene verktøyet starter med: { mine, utenfor }. Den aktive porteføljen, og
 * favorittene når den er tom. `utenfor` er aksjer i porteføljen uten løpende
 * utbytte; de har ingen måneder å vise, og det må brukeren få vite.
 */
function aksjerTilUtbytteaaret(beholdning, favoritter, rader) {
  const kjente = new Set(rader.map(r => r[0]));
  const eide = Object.keys(beholdning || {}).filter(t => Number(beholdning[t]) > 0).sort();
  const alle = eide.length ? eide : [...(favoritter || [])];
  return { mine: alle.filter(t => kjente.has(t)), utenfor: eide.filter(t => !kjente.has(t)) };
}

let _byggUtbytteaar = null, _byggRader = null;

function visUtbytteaaret() {
  if (typeof byStart !== 'function' || !document.getElementById('by-felt')) return;
  const aksjer = window.alleAksjer || [];
  if (!_byggRader || !_byggRader.length) _byggRader = byRader(aksjer, iRangering, utbytteRekke);
  if (!_byggRader.length) return;   // dataene er ikke lastet ennå
  const { mine, utenfor } = aksjerTilUtbytteaaret(hentPF(), hentFav(), _byggRader);
  if (_byggUtbytteaar) { _byggUtbytteaar.oppdater(mine, utenfor); return; }
  _byggUtbytteaar = byStart({
    rader: _byggRader, mine, utenfor, rot: document.getElementById('kalk-tab-aar'),
    aapne: ticker => { const a = aksjer.find(x => x.ticker === ticker); if (a) visModal(a); },
  });
}

function visSkatteaar() {
  const el = document.getElementById('pf-skatteaar');
  if (!el) return;
  const txMap = hentTransaksjonerMedUtbytte();
  const datoer = Object.values(txMap).flat().map(t => t.dato).filter(Boolean).sort();
  const naa = new Date();
  const iAar = naa.getFullYear();
  if (!datoer.length) {
    el.innerHTML = '<p class="text-sm text-gray-500 dark:text-gray-400">Oversikten bygger på transaksjonene du har registrert — kjøp, salg, utbytte og tilbakebetalt kapital. Åpne en aksje under Beholdning og legg dem inn der.</p>';
    return;
  }
  const forste = skatteaarListe(txMap)[0];
  const aarListe = [];
  for (let y = iAar; y >= forste; y--) aarListe.push(y);
  if (!aarListe.includes(_valgtSkatteaar)) {
    const standard = naa.getMonth() <= 4 ? iAar - 1 : iAar;
    _valgtSkatteaar = aarListe.includes(standard) ? standard : aarListe[0];
  }
  const aar = _valgtSkatteaar;
  const rente = skjermingsrenteFor(aar);
  const r = beregnSkatteaar(txMap, aar, rente.sats, SKATTESATS);
  const kommende = kommendeUtbytteIAaret(txMap, window.alleAksjer || [], aar, _idagIso());
  const kr = v => Math.round(v).toLocaleString('nb-NO') + ' kr';
  const pstSats = v => (v * 100).toLocaleString('nb-NO', { maximumFractionDigits: 2 }) + '\u00a0%';
  const pagaar = aar === iAar;

  // Kalkulatoren har aksjene som har betalt utbytte siden 2023.
  const kanRegnes = new Set((window.alleAksjer || []).filter(a => (a.utbetalinger || []).some(p => p[0] >= '2023')).map(a => a.ticker));
  const rader = r.rader.map(x => `
      <tr class="border-b border-gray-100 dark:border-gray-800 last:border-0">
        <td class="font-semibold">${kanRegnes.has(x.ticker)
          ? `<button type="button" data-us-ticker="${escHtml(x.ticker)}" class="inline-flex items-center min-h-11 min-w-[4.5rem] text-brand-600 dark:text-brand-400 hover:underline">${escHtml(x.ticker)}</button>`
          : `<span class="inline-flex items-center min-h-11 text-gray-900 dark:text-gray-100">${escHtml(x.ticker)}</span>`}</td>
        <td class="py-1.5 text-right tabular-nums">${x.utbytte ? kr(x.utbytte) : '—'}</td>
        <td class="py-1.5 text-right tabular-nums">${x.kapital ? kr(x.kapital) : '—'}</td>
        <td class="py-1.5 text-right tabular-nums">${x.bruktSkjerming ? '−' + kr(x.bruktSkjerming) : '—'}</td>
        <td class="py-1.5 text-right tabular-nums ${x.gevinst < 0 ? 'text-red-600 dark:text-red-400' : ''}">${x.salg.length ? (x.gevinst < 0 ? '−' : '') + kr(Math.abs(x.gevinst)) : '—'}</td>
      </tr>`).join('');

  const linje = (tekst, verdi, ekstra = '') => `<div class="flex justify-between gap-3 ${ekstra}"><span class="text-gray-600 dark:text-gray-400">${tekst}</span><span class="font-semibold tabular-nums whitespace-nowrap shrink-0">${verdi}</span></div>`;
  const ikkeTomt = r.rader.length > 0;

  el.innerHTML = `
    <div class="flex items-center justify-between gap-3 mb-3">
      <label class="text-xs text-gray-500 dark:text-gray-400">Inntektsår
        <select id="pf-skatteaar-valg" class="filter-input ml-1 py-1 text-sm">${aarListe.map(y => `<option value="${y}"${y === aar ? ' selected' : ''}>${y}</option>`).join('')}</select>
      </label>
      ${pagaar ? '<span class="text-[11px] uppercase tracking-wide text-amber-600 dark:text-amber-400">Løpende anslag</span>' : ''}
    </div>
    ${ikkeTomt ? `
    <div class="space-y-1.5 text-sm">
      ${linje('Mottatt utbytte', kr(r.utbytte))}
      ${r.kapital ? linje('Tilbakebetalt kapital <span class="text-xs">(ikke skattepliktig nå, trekkes fra inngangsverdien)</span>', kr(r.kapital)) : ''}
      ${linje(`Skjermingsfradrag brukt <span class="text-xs">(${pstSats(rente.sats)}${rente.fastsatt ? '' : `, satsen for ${rente.aar}, siden den for ${aar} ikke er fastsatt`})</span>`, '−' + kr(r.bruktSkjerming))}
      ${linje('Skattepliktig utbytte', kr(r.skattbartUtbytte))}
      ${linje(r.gevinst >= 0 ? 'Realisert gevinst' : 'Realisert tap', (r.gevinst < 0 ? '−' : '') + kr(Math.abs(r.gevinst)))}
      ${linje(r.skatt >= 0 ? `Beregnet skatt (${pstSats(SKATTESATS)})` : `Skattefradrag (${pstSats(SKATTESATS)})`, kr(Math.abs(r.skatt)), 'pt-2 mt-1 border-t border-gray-100 dark:border-gray-800')}
    </div>
    <details class="mt-3">
      <summary class="cursor-pointer text-xs font-medium text-brand-600 dark:text-brand-400">Per aksje</summary>
      <div class="overflow-x-auto mt-2">
        <table class="w-full text-xs">
          <thead><tr class="text-gray-500 dark:text-gray-400"><th class="text-left font-normal">Aksje</th><th class="text-right font-normal">Utbytte</th><th class="text-right font-normal">Kapital</th><th class="text-right font-normal">Skjerming</th><th class="text-right font-normal">Gevinst/tap</th></tr></thead>
          <tbody>${rader}</tbody>
        </table>
      </div>
    </details>
    ${r.rader.some(x => kanRegnes.has(x.ticker)) ? `<button type="button" data-us-ticker="${escHtml(r.rader.find(x => kanRegnes.has(x.ticker)).ticker)}" class="inline-flex items-center min-h-11 text-xs text-left font-medium text-brand-600 dark:text-brand-400 hover:underline">Regn ut én aksje, med ubrukt skjerming fra tidligere år</button>` : ''}
    ${_skatteaarNote(r.flyttet, kommende, aar)}
    ${_kapitalUsikker(txMap, aar)}
    ${r.ubruktSkjerming > 0.5 ? `<p class="text-xs text-gray-500 dark:text-gray-400 mt-3">${kr(r.ubruktSkjerming)} skjermingsfradrag ble ikke brukt fordi utbyttet på de aksjene var mindre. Ubrukt skjerming framføres på samme aksje og kan trekkes fra senere utbytte eller gevinst ved salg.</p>` : ''}`
    : `<p class="text-sm text-gray-500 dark:text-gray-400">Ingen utbytte, tilbakebetaling eller salg registrert i ${aar}, og ingen aksjer med kjøp registrert ved utgangen av året.</p>`}
    <p class="text-[11px] text-gray-500 dark:text-gray-400 leading-relaxed mt-3">
      Bygger på kjøp og salg du har registrert her. Utbyttet regnes ut fra dem og selskapenes utbetalinger, med mindre du har registrert det selv. Det er et kontrollgrunnlag: skattemeldingen er forhåndsutfylt fra VPS og forvalter, og det er den som gjelder.
      Skjerming gis for aksjer du eier 31.12, regnet av inngangsverdien da; ubrukt skjerming fra tidligere år er ikke med.
      Aksjer på aksjesparekonto (ASK) skattlegges først ved uttak og skal ikke regnes med her. Skjermingsrenten fastsettes av Skatteetaten i januar året etter.
    </p>`;

  el.onclick = e => {
    const knapp = e.target.closest('[data-us-ticker]');
    if (knapp) aapneUtbytteskatt(knapp.dataset.usTicker);
  };
  document.getElementById('pf-skatteaar-valg')?.addEventListener('change', e => {
    _valgtSkatteaar = Number(e.target.value);
    visSkatteaar();
  });
}

// ── MIN UTBYTTELØNN: 12-måneders kontantstrømprognose ─────────────────────

// Ren dato-strengaritmetikk (ingen Date-objekter) for å unngå tidssonefeil.
// Dag klemmes til 28 så månedsstegene aldri flyter over til neste måned.
function _leggTilMnd(isoDato, antMnd) {
  let ar  = parseInt(isoDato.slice(0, 4), 10);
  let mnd = parseInt(isoDato.slice(5, 7), 10) - 1 + antMnd;
  const dag = Math.min(parseInt(isoDato.slice(8, 10), 10), 28);
  ar += Math.floor(mnd / 12);
  mnd = ((mnd % 12) + 12) % 12;
  return `${ar}-${String(mnd + 1).padStart(2, '0')}-${String(dag).padStart(2, '0')}`;
}

function _leggTilDager(isoDato, dager) {
  const d = new Date(isoDato + 'T12:00:00');
  d.setDate(d.getDate() + dager);
  return d.toISOString().slice(0, 10);
}

// Finn første forventede betalingsdato for en beholdningspost.
// Prioritet: annonsert betaling_dato > ex_dato + 14 dager > typiske
// betalingsmåneder for frekvensen (estimat, 15. i måneden).
function _prognoseAnker(a, idag) {
  if (a.betaling_dato) return { dato: a.betaling_dato, annonsert: a.betaling_dato >= idag };
  if (a.ex_dato) {
    const dato = _leggTilDager(a.ex_dato, 14);
    return { dato, annonsert: dato >= idag };
  }
  if (a.frekvens && a.frekvens !== 'Uregelmessig') {
    const mnder = _betalingsMaaneder(a);
    const iAr  = parseInt(idag.slice(0, 4), 10);
    const iMnd = parseInt(idag.slice(5, 7), 10) - 1;
    let m  = mnder.find(x => x > iMnd || (x === iMnd && parseInt(idag.slice(8, 10), 10) <= 15));
    let ar = iAr;
    if (m === undefined) { m = mnder[0]; ar = iAr + 1; }
    return { dato: `${ar}-${String(m + 1).padStart(2, '0')}-15`, annonsert: false };
  }
  return null; // Uregelmessig uten kjente datoer — kan ikke tidfestes
}

// Bygger prognosen: alle forventede utbetalinger de neste 12 månedene.
// Ren funksjon (ingen DOM/localStorage) — testbar. idagIso kan overstyres i test.
function beregnUtbyttePrognose(beholdning, idagIso) {
  const idag  = idagIso || _idagIso();
  const slutt = _leggTilMnd(idag, 12);
  const utbetalinger = [];
  const utenDato = [];

  beholdning.forEach(a => {
    if (!a.forv_ar || a.forv_ar <= 0) return;

    // Har aksjen et registrert betalingsmønster, plasseres utbetalingene i de
    // månedene den faktisk pleier å betale i — ikke i jevne intervaller fra et
    // anker. Den gamle veien rullet 12/frekvens måneder om gangen fra en
    // hardkodet startmåned, og traff dermed feil for nesten hele katalogen.
    const ekteMnder = Array.isArray(a.utbetalingsmaaneder) && a.utbetalingsmaaneder.length
      ? _betalingsMaaneder(a) : null;

    if (ekteMnder && ekteMnder.length) {
      const perBetaling = a.forv_ar / ekteMnder.length;
      // En annonsert betalingsdato er et faktum og overstyrer mønsteret for
      // nettopp den utbetalingen — men bare den. Resten er mønsterestimat.
      const annonsertMnd = a.betaling_dato && a.betaling_dato >= idag && a.betaling_dato < slutt
        ? a.betaling_dato.slice(0, 7) : null;
      for (let k = 0; k <= 12; k++) {
        const key = _leggTilMnd(idag.slice(0, 7) + '-01', k).slice(0, 7);
        if (!ekteMnder.includes(parseInt(key.slice(5, 7), 10) - 1)) continue;
        const erAnnonsert = key === annonsertMnd;
        const dato = erAnnonsert ? a.betaling_dato : `${key}-15`;
        if (dato < idag || dato >= slutt) continue;
        // «Annonsert» betydde bare datoen — beløpet var fortsatt anslaget.
        const neste = erAnnonsert ? nesteUtbyttePerAksje(a) : null;
        const belop = neste && neste.annonsert && a.antall > 0 ? a.antall * neste.belop : perBetaling;
        utbetalinger.push({ dato, ticker: a.ticker, navn: a.navn,
                            belop, annonsert: erAnnonsert });
      }
      return;
    }

    const perAr       = _frekvensAntall(a.frekvens);
    const intervall   = 12 / perAr;
    const perBetaling = a.forv_ar / perAr;

    const anker = _prognoseAnker(a, idag);
    if (!anker) {
      utenDato.push({ ticker: a.ticker, navn: a.navn, belop: a.forv_ar });
      return;
    }
    // Rull en passert dato frem til første fremtidige betaling.
    // Bare en dato som kom direkte fra annonsert kilde beholder «annonsert».
    let dato = anker.dato;
    let annonsert = anker.annonsert;
    while (dato < idag) { dato = _leggTilMnd(dato, intervall); annonsert = false; }

    while (dato < slutt) {
      const neste = annonsert ? nesteUtbyttePerAksje(a) : null;
      const belop = neste && neste.annonsert && a.antall > 0 ? a.antall * neste.belop : perBetaling;
      utbetalinger.push({ dato, ticker: a.ticker, navn: a.navn, belop, annonsert });
      dato = _leggTilMnd(dato, intervall);
      annonsert = false; // kun første betaling kan være annonsert
    }
  });

  utbetalinger.sort((a, b) => a.dato.localeCompare(b.dato));

  // Rullerende 12-månederssummer fra og med inneværende måned
  const mndNavn = ['Jan','Feb','Mar','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Des'];
  const startMnd = idag.slice(0, 7);
  const mndSum = Array.from({ length: 12 }, (_, k) => {
    const key = _leggTilMnd(startMnd + '-01', k).slice(0, 7);
    return { key, navn: mndNavn[parseInt(key.slice(5, 7), 10) - 1], belop: 0 };
  });
  utbetalinger.forEach(u => {
    const t = mndSum.find(m => m.key === u.dato.slice(0, 7));
    if (t) t.belop += u.belop;
  });

  const bruttoAr = utbetalinger.reduce((s, u) => s + u.belop, 0);
  return { utbetalinger, mndSum, bruttoAr, utenDato };
}

function visUtbyttePrognose(beholdning) {
  const el   = document.getElementById('pf-prognose');
  const kort = document.getElementById('pf-prognose-card');
  if (!el) return;
  if (!beholdning.length) { if (kort) kort.classList.add('hidden'); return; }
  if (kort) kort.classList.remove('hidden');

  const p = beregnUtbyttePrognose(beholdning);
  const fmtKr = v => Math.round(v).toLocaleString('nb-NO') + ' kr';

  if (p.bruttoAr <= 0) {
    el.innerHTML = '<p class="text-xs text-gray-500 dark:text-gray-400">Ingen forventede utbytter for aksjene i porteføljen.</p>';
    return;
  }

  // Netto etter skjermingsfradrag og utbytteskatt (samme modell som stats-kortet),
  // men på beløpene som faktisk faller i de neste tolv månedene.
  const perTicker = {};
  p.utbetalinger.concat(p.utenDato).forEach(u => {
    perTicker[u.ticker] = (perTicker[u.ticker] || 0) + u.belop;
  });
  const poster = _skatteposter(beholdning, perTicker);
  const sk = beregnUtbytteskatt(poster, SKATTESATS, SKJERMINGSRENTE);
  const netto = sk.netto;
  const kapitalTickere = poster.filter(x => x.kapitalAndel > 0 && x.brutto > 0).map(x => x.ticker);
  const kapitalHtml = sk.kapital > 0
    ? `<p class="text-xs text-gray-500 dark:text-gray-400 mt-2">${fmtKr(sk.kapital)} av dette er tilbakebetaling av innbetalt kapital
        (${kapitalTickere.map(t => escHtml(t)).join(', ')}). Den skattlegges ikke når den utbetales, men trekkes fra
        inngangsverdien — skatten kommer som høyere gevinst når du selger.</p>`
    : '';

  const maks = Math.max(...p.mndSum.map(m => m.belop), 1);
  const iKey = _idagIso().slice(0, 7);
  const fmtDato = iso => `${parseInt(iso.slice(8, 10), 10)}. ${['jan','feb','mar','apr','mai','jun','jul','aug','sep','okt','nov','des'][parseInt(iso.slice(5, 7), 10) - 1]}`;

  const listeHtml = p.utbetalinger.map(u => `
    <div class="flex items-center justify-between py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0 text-sm">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-xs text-gray-500 dark:text-gray-400 w-14 shrink-0">${fmtDato(u.dato)}</span>
        <span class="font-semibold text-gray-900 dark:text-gray-100">${escHtml(u.ticker)}</span>
        ${u.annonsert
          ? '<span class="text-[10px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded-full bg-gray-200 text-gray-800 dark:bg-gray-700 dark:text-gray-100 shrink-0">annonsert</span>'
          : '<span class="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-500 dark:bg-gray-800 dark:text-gray-400 shrink-0">estimat</span>'}
      </div>
      <span class="font-semibold text-gray-700 dark:text-gray-300 shrink-0">${fmtKr(u.belop)}</span>
    </div>`).join('');

  const utenDatoHtml = p.utenDato.length
    ? `<p class="text-xs text-gray-500 dark:text-gray-400 mt-2">I tillegg: ~${fmtKr(p.utenDato.reduce((s, u) => s + u.belop, 0))}/år fra ${p.utenDato.map(u => escHtml(u.ticker)).join(', ')} (uregelmessig — ingen kjent dato).</p>`
    : '';

  el.innerHTML = `
    <div class="grid grid-cols-3 gap-3 mb-4">
      <div>
        <p class="text-[11px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Brutto 12 mnd</p>
        <p class="font-bold text-lg text-gray-900 dark:text-gray-100">${fmtKr(p.bruttoAr)}</p>
      </div>
      <div>
        <p class="text-[11px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Netto etter skatt</p>
        <p class="font-bold text-lg text-gray-900 dark:text-gray-100">${fmtKr(netto)}</p>
      </div>
      <div>
        <p class="text-[11px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Netto per måned</p>
        <p class="font-bold text-lg text-gray-900 dark:text-gray-100">${fmtKr(netto / 12)}</p>
      </div>
    </div>
    <div class="flex items-end gap-0.5 mb-1">
      ${p.mndSum.map(m => {
        const hPx = m.belop > 0 ? Math.max(4, Math.round(m.belop / maks * 80)) : 0;
        const er = m.key === iKey;
        return `<div class="flex-1 flex flex-col items-center justify-end gap-0.5" title="${m.navn}: ${fmtKr(m.belop)}">
          <div class="w-full rounded-t-sm ${er ? 'bg-gray-700 dark:bg-gray-300' : 'bg-gray-300 dark:bg-gray-600'}" style="height:${hPx}px;opacity:${m.belop > 0 ? '1' : '0.15'}"></div>
          <span class="text-[9px] ${er ? 'font-bold text-gray-900 dark:text-gray-100' : 'text-gray-500 dark:text-gray-400'}">${m.navn[0]}</span>
        </div>`;
      }).join('')}
    </div>
    <div class="max-h-56 overflow-y-auto mt-3" id="pf-prognose-liste">${listeHtml}</div>
    ${utenDatoHtml}${kapitalHtml}
    <p class="text-[11px] text-gray-500 dark:text-gray-400 mt-2">Månedene er <strong>ex-datoer</strong>. Pengene kommer som regel én til to uker senere, så en ex-dato sent i måneden utbetales i den neste. Estimater bygger på sist kjente utbytte og betalingsmønster; fremtidige utbytter er ikke garantert. Netto forutsetter skjermingsfradrag på årets kostbasis.</p>`;
}

// ── VERDIKONSENTRASJON (Beholdning) ───────────────────────────────────────
function visVerdiChart(beholdning) {
  const el = document.getElementById('pf-verdi-chart');
  if (!el || !beholdning.length) return;
  const fmtKr = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';
  const totalVerdi = beholdning.reduce((s, a) => s + a.antall * (a.pris || 0), 0);
  if (!totalVerdi) { el.innerHTML = '<p class="text-xs text-gray-500 dark:text-gray-400">Mangler kursinformasjon.</p>'; return; }
  let data = [...beholdning]
    .map(a => ({ label: a.ticker, value: a.antall * (a.pris || 0) }))
    .filter(d => d.value > 0)
    .sort((a, b) => b.value - a.value)
    .map((d, i) => ({ ...d, color: CHART_FARGER[i % CHART_FARGER.length] }));
  const andreVerdi = data.slice(7).reduce((s, d) => s + d.value, 0);
  data = data.slice(0, 7).map((d, i) => ({ ...d, color: CHART_FARGER[i % CHART_FARGER.length] }));
  if (andreVerdi > 0) data.push({ label: 'Andre', value: andreVerdi, color: '#475569' });
  const size = 180, cx = 90, cy = 90, or = 76, ir = 48;
  let angle = -Math.PI / 2, paths = '';
  data.forEach(({ value, color }) => {
    // Én beholdning er hele sirkelen, og en bue fra et punkt tilbake til samme
    // punkt tegner ingenting. En bitteliten åpning gjør at den vises.
    const sweep = Math.min((value / totalVerdi) * 2 * Math.PI, 2 * Math.PI - 0.0001);
    const end = angle + sweep;
    const lg = sweep > Math.PI ? 1 : 0;
    const [x1,y1] = [cx+or*Math.cos(angle), cy+or*Math.sin(angle)];
    const [x2,y2] = [cx+or*Math.cos(end),   cy+or*Math.sin(end)];
    const [x3,y3] = [cx+ir*Math.cos(end),   cy+ir*Math.sin(end)];
    const [x4,y4] = [cx+ir*Math.cos(angle), cy+ir*Math.sin(angle)];
    paths += `<path d="M${x1},${y1} A${or},${or} 0 ${lg} 1 ${x2},${y2} L${x3},${y3} A${ir},${ir} 0 ${lg} 0 ${x4},${y4}Z" fill="${color}" stroke="white" stroke-width="1.5" class="dark:stroke-gray-900"/>`;
    angle = end;
  });
  const legend = data.map(({ label, value, color }) => `
    <div class="flex items-center gap-2 text-xs">
      <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background:${color}"></span>
      <span class="font-semibold text-gray-900 dark:text-gray-100 shrink-0 w-14 truncate">${escHtml(label)}</span>
      <span class="text-gray-500 dark:text-gray-400">${fmtPst((value/totalVerdi*100), 1)}</span>
      <span class="ml-auto font-semibold tabular-nums">${fmtKr(value)}</span>
    </div>`).join('');
  el.innerHTML = `
    <div class="flex flex-col sm:flex-row items-center gap-4">
      <svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" class="shrink-0">${paths}</svg>
      <div class="space-y-1.5 flex-1 min-w-0">${legend}</div>
    </div>`;
}

// ── HHI-KONSENTRASJONSINDEKS ──────────────────────────────────────────────
function visHHI(beholdning) {
  if (!document.getElementById('hhi-aksje-score')) return;

  const totalVerdi = beholdning.reduce((s, a) => s + a.antall * (a.pris || 0), 0);
  if (totalVerdi <= 0) return;

  // HHI per aksje (basert på markedsverdi)
  const hhiAksje = beholdning.reduce((s, a) => {
    const andel = (a.antall * (a.pris || 0)) / totalVerdi * 100;
    return s + andel * andel;
  }, 0);

  // HHI per sektor
  const sektorMap = {};
  beholdning.forEach(a => {
    sektorMap[a.sektor || 'Ukjent'] = (sektorMap[a.sektor || 'Ukjent'] || 0) + a.antall * (a.pris || 0);
  });
  const hhiSektor = Object.values(sektorMap).reduce((s, v) => {
    const andel = v / totalVerdi * 100;
    return s + andel * andel;
  }, 0);

  function hhiInfo(hhi) {
    if (hhi < 1000)  return { farge: '#2f7352', tekst: 'Godt diversifisert' };
    if (hhi < 2500)  return { farge: '#9c7029', tekst: 'Moderat konsentrasjon' };
    return               { farge: '#a8433b', tekst: 'Høy konsentrasjon' };
  }

  const ia = hhiInfo(hhiAksje), is_ = hhiInfo(hhiSektor);

  document.getElementById('hhi-aksje-score').textContent = Math.round(hhiAksje).toLocaleString('nb');
  document.getElementById('hhi-aksje-score').style.color = ia.farge;
  document.getElementById('hhi-aksje-label').textContent = ia.tekst;
  document.getElementById('hhi-aksje-label').style.color = ia.farge;

  document.getElementById('hhi-sektor-score').textContent = Math.round(hhiSektor).toLocaleString('nb');
  document.getElementById('hhi-sektor-score').style.color = is_.farge;
  document.getElementById('hhi-sektor-label').textContent = is_.tekst;
  document.getElementById('hhi-sektor-label').style.color = is_.farge;

  // Finn dominerende aksje og sektor
  const toppAksje = [...beholdning].sort((a, b) =>
    (b.antall * (b.pris || 0)) - (a.antall * (a.pris || 0)))[0];
  const toppSektor = Object.entries(sektorMap).sort((a, b) => b[1] - a[1])[0];

  const toppAksjeAndel = fmtPst(toppAksje ? toppAksje.antall * (toppAksje.pris || 0) / totalVerdi * 100 : 0, 1);
  const toppSektorAndel = fmtPst(toppSektor ? toppSektor[1] / totalVerdi * 100 : 0, 1);

  document.getElementById('hhi-detaljer').innerHTML =
    `<p>📌 Største aksjeposisjon: <strong>${toppAksje?.ticker || '—'}</strong> (${toppAksjeAndel} av porteføljen)</p>` +
    `<p>📌 Største sektor: <strong>${toppSektor?.[0] || '—'}</strong> (${toppSektorAndel} av porteføljen)</p>` +
    `<p class="mt-1 text-gray-500 dark:text-gray-400">HHI &lt; 1 000 = diversifisert · 1 000–2 500 = moderat · &gt; 2 500 = konsentrert</p>`;
}

// ── YIELD PER SEKTOR (Sektorer) ───────────────────────────────────────────
function visSektorYieldChart(beholdning) {
  const el = document.getElementById('pf-sektor-yield-chart');
  if (!el || !beholdning.length) return;
  const smap = {};
  beholdning.forEach(a => {
    if (!smap[a.sektor]) smap[a.sektor] = { sum: 0, n: 0 };
    smap[a.sektor].sum += a.utbytte_yield || 0;
    smap[a.sektor].n++;
  });
  const sektorer = Object.entries(smap)
    .map(([s, d]) => ({ sektor: s, avg: d.sum / d.n, color: SEKTOR_FARGE[s] || FARGE_FALLBACK }))
    .filter(s => s.avg > 0)
    .sort((a, b) => b.avg - a.avg);
  const maks = sektorer[0]?.avg || 1;
  el.innerHTML = sektorer.map(({ sektor, avg, color }) => `
    <div>
      <div class="flex items-center justify-between mb-1">
        <span class="text-xs font-medium text-gray-700 dark:text-gray-300">${escHtml(sektor)}</span>
        <span class="text-xs font-semibold tabular-nums" style="color:${color}">${fmtPst(avg, 1)}</span>
      </div>
      <div class="h-3 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
        <div class="h-full rounded-full transition-all duration-500" style="width:${(avg/maks*100).toFixed(1)}%;background:${color}"></div>
      </div>
    </div>`).join('');
}

function visCharts(beholdning, totalAr) {
  const wrapper = document.getElementById('pf-charts-wrapper');
  if (!beholdning.length || !totalAr) { if (wrapper) wrapper.style.display = 'none'; return; }
  if (wrapper) wrapper.style.display = 'grid';
  const visBeholdning = aktivStatsTab === 'beholdning';
  const visSektorer   = aktivStatsTab === 'sektorer';

  // ── 1. SEKTOR-DONUT (kun på Sektorer-tab) ─────────────────────────────
  if (!visSektorer && !visBeholdning) return;
  const sektorMap = {};
  beholdning.forEach(a => {
    sektorMap[a.sektor] = (sektorMap[a.sektor] || 0) + a.forv_ar;
  });
  const sektorData = Object.entries(sektorMap)
    .filter(([, v]) => v > 0)
    .map(([s, v]) => ({ label: s, value: v, color: SEKTOR_FARGE[s] || FARGE_FALLBACK }))
    .sort((a, b) => b.value - a.value);

  const size = 180, cx = size / 2, cy = size / 2, or = 76, ir = 48;
  let angle = -Math.PI / 2, paths = '';
  sektorData.forEach(({ value, color }) => {
    // Én beholdning er hele sirkelen, og en bue fra et punkt tilbake til samme
    // punkt tegner ingenting. En bitteliten åpning gjør at den vises.
    const sweep = Math.min((value / totalAr) * 2 * Math.PI, 2 * Math.PI - 0.0001);
    const end = angle + sweep;
    const lg = sweep > Math.PI ? 1 : 0;
    const x1 = cx + or * Math.cos(angle),  y1 = cy + or * Math.sin(angle);
    const x2 = cx + or * Math.cos(end),    y2 = cy + or * Math.sin(end);
    const x3 = cx + ir * Math.cos(end),    y3 = cy + ir * Math.sin(end);
    const x4 = cx + ir * Math.cos(angle),  y4 = cy + ir * Math.sin(angle);
    paths += `<path d="M${x1},${y1} A${or},${or} 0 ${lg} 1 ${x2},${y2} L${x3},${y3} A${ir},${ir} 0 ${lg} 0 ${x4},${y4}Z" fill="${color}" stroke="white" stroke-width="1.5" class="dark:stroke-gray-900"/>`;
    angle = end;
  });

  const legend = sektorData.map(({ label, value, color }) => {
    return `<div class="flex items-center gap-2 text-xs">
      <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background:${color}"></span>
      <span class="text-gray-600 dark:text-gray-400 truncate flex-1">${escHtml(label)}</span>
      <span class="font-semibold tabular-nums">${fmtPst(value / totalAr * 100, 1)}</span>
    </div>`;
  }).join('');

  if (visSektorer) {
    document.getElementById('pf-sektor-chart').innerHTML = `
      <div class="flex flex-col sm:flex-row items-center gap-4">
        <svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" class="shrink-0">${paths}</svg>
        <div class="space-y-1.5 flex-1 min-w-0">${legend}</div>
      </div>`;
  }
  if (!visBeholdning) return;

  // ── 2. TOPP BIDRAGSYTERE ───────────────────────────────────────────────
  const topp = [...beholdning].sort((a, b) => b.forv_ar - a.forv_ar).slice(0, 8);
  const maks = topp[0]?.forv_ar || 1;
  const fmtKr = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';

  document.getElementById('pf-topp-chart').innerHTML = topp.map((a, i) => {
    const pct = (a.forv_ar / maks * 100).toFixed(1);
    const andel = fmtPst(a.forv_ar / totalAr * 100, 1);
    return `
      <div>
        <div class="flex items-center justify-between mb-1">
          <div class="flex items-center gap-1.5">
            <span class="text-xs font-semibold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
            <span class="text-xs text-gray-500 dark:text-gray-400">${andel}</span>
          </div>
          <span class="text-xs font-semibold tabular-nums">${fmtKr(a.forv_ar)}</span>
        </div>
        <div class="h-3 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div class="h-full rounded-full bg-gray-400 dark:bg-gray-500" style="width:${pct}%"></div>
        </div>
      </div>`;
  }).join('');

  // ── 3. FREKVENSFORDELING ───────────────────────────────────────────────
  const frekvensMap = {};
  beholdning.forEach(a => {
    frekvensMap[a.frekvens] = (frekvensMap[a.frekvens] || 0) + a.forv_ar;
  });
  const frekvensOrder = ['Månedlig','Kvartalsvis','Halvårlig','Årlig','Uregelmessig'];

  document.getElementById('pf-frekvens-chart').innerHTML = frekvensOrder
    .filter(f => frekvensMap[f])
    .map(f => {
      const v = frekvensMap[f];
      const pct = (v / totalAr * 100).toFixed(1);   // CSS-bredde: punktum
      const antall = beholdning.filter(a => a.frekvens === f).length;
      return `
        <div class="flex-1 min-w-36 rounded-xl p-3 border border-gray-100 dark:border-gray-800 bg-gray-50 dark:bg-gray-800/50">
          <div class="text-xs font-semibold mb-2">${escHtml(f)}</div>
          <div class="text-lg font-bold tabular-nums">${fmtPst(v / totalAr * 100, 1)}</div>
          <div class="text-xs text-gray-500 dark:text-gray-400">${fmtKr(v)} / år · ${aksjerTekst(antall)}</div>
          <div class="mt-2 h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
            <div class="h-full rounded-full bg-gray-500 dark:bg-gray-400" style="width:${pct}%"></div>
          </div>
        </div>`;
    }).join('');
}


function oppdaterPortefoljeVelger() {
  const pfl = hentPortefoljer();
  const aktivId = hentAktivPFId();
  const sel = document.getElementById('pf-portefolje-velg');
  if (!sel) return;
  sel.innerHTML = Object.values(pfl).map(p =>
    `<option value="${escHtml(p.id)}" ${p.id === aktivId ? 'selected' : ''}>${escHtml(p.navn)}</option>`
  ).join('');
  // Deaktiver slett-knapp hvis bare én portefølje
  const slettBtn = document.getElementById('pf-portefolje-slett');
  if (slettBtn) slettBtn.disabled = Object.keys(pfl).length <= 1;
}

function initPortefoljeVelger() {
  oppdaterPortefoljeVelger();

  document.getElementById('pf-portefolje-velg').addEventListener('change', e => {
    settAktivPFId(e.target.value);
    visPortefolje();
    oppdaterSammendrag();
  });
}


function visWatchlister() {
  const lister   = hentWatchlister();
  const harLister = lister.length > 0;

  document.getElementById('wl-tom').classList.toggle('hidden', harLister);
  document.getElementById('wl-velg-wrapper').classList.toggle('hidden', !harLister);
  document.getElementById('wl-legg-til-wrapper').classList.toggle('hidden', !harLister);

  // Fyll aksje-dropdown (her er alleAksjer alltid lastet)
  const wlAksjeSel = document.getElementById('wl-velg-aksje');
  const valgtAksje = wlAksjeSel.value;
  wlAksjeSel.innerHTML = '<option value="">Velg aksje…</option>';
  [...alleAksjer].sort((a, b) => a.ticker.localeCompare(b.ticker, 'nb')).forEach(a => {
    const o = document.createElement('option');
    o.value = a.ticker; o.textContent = `${a.ticker} – ${a.navn}`;
    wlAksjeSel.appendChild(o);
  });
  if (valgtAksje) wlAksjeSel.value = valgtAksje;

  const sel = document.getElementById('wl-velg');
  const valgt = sel.value || (lister[0]?.id);
  sel.innerHTML = lister.map(w =>
    `<option value="${escHtml(w.id)}" ${w.id === valgt ? 'selected' : ''}>${escHtml(w.navn)} (${w.tickers.length})</option>`
  ).join('');

  const aktivListe = lister.find(w => w.id === valgt) || lister[0];
  const innholdEl  = document.getElementById('wl-innhold');

  if (!aktivListe || aktivListe.tickers.length === 0) {
    innholdEl.innerHTML = '<p class="text-xs text-gray-500 dark:text-gray-400 text-center py-4">Ingen aksjer i denne watchlisten ennå.</p>';
    return;
  }

  const fmtKr = v => v.toLocaleString('nb-NO', { minimumFractionDigits: 0, maximumFractionDigits: 0 }) + ' kr';

  innholdEl.innerHTML = `
    <div class="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-x-auto">
      <table class="w-full text-sm tabular-nums">
        <thead>
          <tr class="bg-gray-50 dark:bg-gray-900 text-xs uppercase tracking-wide text-gray-500 dark:text-gray-400 whitespace-nowrap">
            <th class="px-3 py-2.5 text-left">Ticker</th>
            <th class="px-3 py-2.5 text-left hidden sm:table-cell">Selskap</th>
            <th class="px-3 py-2.5 text-right">Kurs</th>
            <th class="px-3 py-2.5 text-right">Yield</th>
            <th class="px-3 py-2.5 text-center hidden sm:table-cell">Ex-dato</th>
            <th class="px-2 py-2.5 text-center"><span class="sr-only">Legg til i porteføljen</span></th>
            <th class="px-2 py-2.5 text-center"><span class="sr-only">Fjern</span></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
          ${aktivListe.tickers.map(ticker => {
            const a = alleAksjer.find(x => x.ticker === ticker);
            if (!a) return '';
            return `<tr class="table-row cursor-pointer" data-ticker="${escHtml(ticker)}">
              <td class="px-3 py-2.5 font-semibold text-gray-900 dark:text-gray-100">${escHtml(ticker)}</td>
              <td class="px-3 py-2.5 hidden sm:table-cell text-gray-600 dark:text-gray-400 text-sm">${escHtml(a.navn)}</td>
              <td class="px-3 py-2.5 text-right whitespace-nowrap">${a.pris ? fmtKr(a.pris) : '—'}</td>
              <td class="px-3 py-2.5 text-right whitespace-nowrap font-medium">${fmtPst(a.utbytte_yield, 2)}</td>
              <td class="px-3 py-2.5 text-center hidden sm:table-cell text-gray-500 dark:text-gray-400 text-sm whitespace-nowrap">${a.ex_dato ? formaterDato(a.ex_dato) : '—'}</td>
              <td class="px-2 py-2.5 text-center">
                <button class="wl-legg-til-pf text-gray-500 dark:text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 transition-colors p-1" title="Legg til i portefølje" aria-label="Legg til i portefølje"
                        data-ticker="${escHtml(ticker)}">
                  <svg class="w-4 h-4 pointer-events-none" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                </button>
              </td>
              <td class="px-2 py-2.5 text-center">
                <button class="wl-fjern-ticker text-gray-500 dark:text-gray-400 hover:text-red-500 transition-colors p-1"
                        data-liste-id="${escHtml(aktivListe.id)}" data-ticker="${escHtml(ticker)}" aria-label="Fjern fra watchliste">
                  <svg class="w-4 h-4 pointer-events-none" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
              </td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;

  // Klikk på rad → modal / legg til portefølje / fjern
  innholdEl.querySelector('tbody').onclick = e => {
    const fjernBtn = e.target.closest('.wl-fjern-ticker');
    if (fjernBtn) {
      const { listeId, ticker } = fjernBtn.dataset;
      const listerNy = hentWatchlister();
      const liste    = listerNy.find(w => w.id === listeId);
      if (liste) { liste.tickers = liste.tickers.filter(t => t !== ticker); lagreWatchlister(listerNy); visWatchlister(); }
      return;
    }
    const pfBtn = e.target.closest('.wl-legg-til-pf');
    if (pfBtn) {
      const { ticker } = pfBtn.dataset;
      // Bytt til Beholdning-fanen, forhåndsvelg aksjen i legg-til-skjemaet
      document.querySelector('[data-pf-tab="beholdning"]').click();
      const sel = document.getElementById('pf-velg-aksje');
      if (sel) sel.value = ticker;
      document.getElementById('pf-antall')?.focus();
      return;
    }
    const rad = e.target.closest('[data-ticker]');
    if (rad) { const a = alleAksjer.find(x => x.ticker === rad.dataset.ticker); if (a) visModal(a); }
  };
}

function initWatchlister() {
  document.getElementById('wl-opprett').addEventListener('click', () => {
    const navnEl = document.getElementById('wl-ny-navn');
    const navn   = navnEl.value.trim();
    if (!navn) return;
    const lister = hentWatchlister();
    lister.push({ id: 'wl_' + Date.now(), navn, tickers: [] });
    lagreWatchlister(lister);
    navnEl.value = '';
    visWatchlister();
  });

  document.getElementById('wl-velg').addEventListener('change', visWatchlister);

  document.getElementById('wl-legg-til').addEventListener('click', () => {
    const ticker  = document.getElementById('wl-velg-aksje').value;
    const listeId = document.getElementById('wl-velg').value;
    if (!ticker || !listeId) return;
    const lister = hentWatchlister();
    const liste  = lister.find(w => w.id === listeId);
    if (liste && !liste.tickers.includes(ticker)) {
      liste.tickers.push(ticker);
      lagreWatchlister(lister);
      visWatchlister();
    }
  });

  document.getElementById('wl-slett-liste').addEventListener('click', () => {
    const listeId = document.getElementById('wl-velg').value;
    if (!listeId) return;
    const lister  = hentWatchlister();
    const navn    = lister.find(w => w.id === listeId)?.navn || '';
    if (!confirm(`Slett watchlisten "${navn}"?`)) return;
    lagreWatchlister(lister.filter(w => w.id !== listeId));
    visWatchlister();
  });
}


// ── REBALANSERING ─────────────────────────────────────────────────────────────
function hentRebalanseringsmaal() {
  try { return JSON.parse(localStorage.getItem('pf_rebalansering') || '{}'); } catch { return {}; }
}
function lagreRebalanseringsmaal(maal) { localStorage.setItem('pf_rebalansering', JSON.stringify(maal)); }

function _rebalSlug(sektor) {
  return sektor.toLowerCase()
    .replace(/æ/g, 'ae').replace(/ø/g, 'o').replace(/å/g, 'a')
    .replace(/\s+/g, '-');
}

function visRebalansering(alleBeholdning) {
  const el     = document.getElementById('rebal-rader');
  const hdrEl  = document.getElementById('rebal-header-info');
  if (!el) return;

  const fmtKr = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';

  const totalVerdi = alleBeholdning.reduce((s, a) => s + a.antall * (a.pris || 0), 0);
  if (totalVerdi <= 0) {
    el.innerHTML = '<p class="text-xs text-gray-500 dark:text-gray-400 text-center py-6">Legg til aksjer med kurs for å se rebalansering.</p>';
    if (hdrEl) hdrEl.innerHTML = '';
    return;
  }

  // Grupper etter sektor (portefølje)
  const sektorMap = {};
  alleBeholdning.forEach(a => {
    const v = a.antall * (a.pris || 0);
    if (a.sektor) sektorMap[a.sektor] = (sektorMap[a.sektor] || 0) + v;
  });

  // Tell aksjer og legg til sektorer uten holdings
  const sektorAntall = {};
  const sektorIPortefolje = {};
  (window.alleAksjer || []).forEach(a => {
    if (!a.sektor) return;
    sektorAntall[a.sektor] = (sektorAntall[a.sektor] || 0) + 1;
    if (!(a.sektor in sektorMap)) sektorMap[a.sektor] = 0;
  });
  alleBeholdning.forEach(a => {
    if (a.sektor) sektorIPortefolje[a.sektor] = (sektorIPortefolje[a.sektor] || 0) + 1;
  });

  const sektorer = Object.entries(sektorMap).sort((a, b) => b[1] - a[1]);
  const maal = hentRebalanseringsmaal();

  // Beregn mål-sum
  const totalMaal = sektorer.reduce((s, [sek]) => {
    return s + (maal[sek] !== undefined ? maal[sek] : Math.round(sektorMap[sek] / totalVerdi * 100));
  }, 0);
  const maalOk = Math.abs(totalMaal - 100) <= 1;

  // Vis bare sektorer med aktivitet (skjul-toggle)
  const skjulTomme = localStorage.getItem('rebal-skjul-tomme') !== 'false';

  // Header-info
  if (hdrEl) {
    const maalFarge = maalOk ? 'text-gray-900 dark:text-gray-100' : 'text-amber-700 dark:text-amber-400';
    hdrEl.innerHTML = `
      <div class="flex items-center gap-1.5">
        <span class="text-xs text-gray-500 dark:text-gray-400">Total mål:</span>
        <span class="text-xs font-semibold ${maalFarge}">${fmtPst(totalMaal, 0)}</span>
        ${maalOk
          ? '<span class="text-[10px] bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 rounded-full px-1.5 py-0.5">OK</span>'
          : '<span class="text-[10px] bg-amber-50 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400 rounded-full px-1.5 py-0.5">bør være 100 %</span>'
        }
      </div>
      <label class="flex items-center gap-1.5 cursor-pointer select-none">
        <input type="checkbox" id="rebal-skjul-cb" ${skjulTomme ? 'checked' : ''} class="w-3.5 h-3.5 accent-brand-600">
        <span class="text-xs text-gray-500 dark:text-gray-400">Skjul tomme</span>
      </label>`;
    hdrEl.querySelector('#rebal-skjul-cb')?.addEventListener('change', e => {
      localStorage.setItem('rebal-skjul-tomme', e.target.checked ? 'true' : 'false');
      visRebalansering(alleBeholdning);
    });
  }

  // Render rader
  el.innerHTML = sektorer.map(([sektor, verdi]) => {
    const naaværendePct = verdi / totalVerdi * 100;
    const maalPct = maal[sektor] !== undefined ? maal[sektor] : Math.round(naaværendePct);

    // Skjul tomme sektorer hvis toggle er på
    if (skjulTomme && naaværendePct === 0 && maalPct === 0) return '';

    const diff = naaværendePct - maalPct;
    const totalt = sektorAntall[sektor] || 0;
    const eid    = sektorIPortefolje[sektor] || 0;
    const slug   = _rebalSlug(sektor);

    let statusKlasse, statusTekst, barFarge, kjopLenke = '';
    if (maalPct === 0 && naaværendePct === 0) {
      statusKlasse = 'text-gray-500 dark:text-gray-400'; statusTekst = '—'; barFarge = 'bg-gray-300 dark:bg-gray-700';
    } else if (maalPct > 0 && naaværendePct === 0) {
      const kr = maalPct / 100 * totalVerdi;
      statusKlasse = 'text-amber-700 dark:text-amber-400'; statusTekst = `Kjøp +${fmtPst(maalPct, 0)} · ${fmtKr(kr)}`; barFarge = 'bg-amber-400';
      kjopLenke = `<a href="/aksjer/sektor/${escHtml(slug)}/" class="text-[11px] text-green-700 dark:text-green-400 font-medium hover:underline shrink-0">Utforsk aksjer →</a>`;
    } else if (Math.abs(diff) <= 5) {
      statusKlasse = 'text-gray-500 dark:text-gray-400'; statusTekst = 'OK'; barFarge = 'bg-gray-500 dark:bg-gray-400';
    } else if (diff < -5) {
      const kr = Math.abs(diff) / 100 * totalVerdi;
      statusKlasse = 'text-amber-700 dark:text-amber-400'; statusTekst = `Kjøp +${fmtPst(Math.abs(diff), 0)} · ${fmtKr(kr)}`; barFarge = 'bg-amber-400';
      kjopLenke = `<a href="/aksjer/sektor/${escHtml(slug)}/" class="text-[11px] text-green-700 dark:text-green-400 font-medium hover:underline shrink-0">Finn aksjer →</a>`;
    } else {
      const kr = Math.abs(diff) / 100 * totalVerdi;
      statusKlasse = 'text-amber-700 dark:text-amber-400'; statusTekst = `Reduser −${fmtPst(diff, 0)} · ${fmtKr(kr)}`; barFarge = 'bg-amber-400';
    }

    const chipTekst = totalt > 0
      ? (eid > 0 ? `${eid} av ${aksjerTekst(totalt)}` : `${totalt} tilgjengelig`)
      : '';

    const barBredde  = Math.min(100, naaværendePct).toFixed(1);
    const maalBredde = Math.min(100, maalPct).toFixed(1);

    return `
      <div class="py-3" data-sektor="${escHtml(sektor)}">
        <div class="flex items-center justify-between gap-2 mb-1">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5 flex-wrap">
              <a href="/aksjer/sektor/${escHtml(slug)}/"
                 class="text-sm font-semibold text-gray-900 dark:text-gray-100 hover:text-brand-600 dark:hover:text-brand-400 hover:underline">${escHtml(sektor)}</a>
              ${chipTekst ? `<span class="text-xs ${eid > 0 ? 'text-gray-600 dark:text-gray-300' : 'text-gray-500 dark:text-gray-400'} shrink-0">${chipTekst}</span>` : ''}
            </div>
            <div class="flex items-center gap-2 mt-0.5 flex-wrap">
              <p class="text-xs ${statusKlasse}">${statusTekst}</p>
              ${kjopLenke}
            </div>
          </div>
          <div class="flex items-center gap-1 shrink-0">
            <span class="text-xs text-gray-500 dark:text-gray-400">${fmtPst(naaværendePct, 1)} →</span>
            <input type="number" min="0" max="100" step="1" value="${maalPct}"
              class="w-12 text-xs text-center border border-gray-200 dark:border-gray-700 rounded-md px-1 py-1 bg-white dark:bg-gray-800 focus:outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-400/30"
              data-rebal-sektor="${escHtml(sektor)}" />
            <span class="text-xs text-gray-500 dark:text-gray-400">%</span>
          </div>
        </div>
        <div class="relative h-1.5 bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden mt-1.5">
          <div class="absolute inset-y-0 left-0 bg-gray-300 dark:bg-gray-700 rounded-full" style="width:${maalBredde}%"></div>
          <div class="absolute inset-y-0 left-0 ${barFarge} rounded-full transition-all duration-300" style="width:${barBredde}%"></div>
        </div>
      </div>`;
  }).join('');

  // Lagre ved input
  el.querySelectorAll('input[data-rebal-sektor]').forEach(inp => {
    inp.addEventListener('change', () => {
      const m = hentRebalanseringsmaal();
      m[inp.dataset.rebalSektor] = Math.max(0, Math.min(100, parseInt(inp.value) || 0));
      lagreRebalanseringsmaal(m);
      visRebalansering(alleBeholdning);
    });
  });
}

function visAnalyse() {
  const el = document.getElementById('pf-sub-analyse');
  if (!el) return;

  const pf = hentPF();
  const beholdning = Object.entries(pf)
    .map(([ticker, antall]) => {
      const a = (window.alleAksjer || []).find(x => x.ticker === ticker);
      if (!a || !antall) return null;
      const verdi = antall * (a.pris || 0);
      return { ...a, antall, verdi, forv_ar: antall * (a.utbytte_per_aksje || 0) };
    })
    .filter(Boolean);

  if (beholdning.length === 0) {
    el.innerHTML = `<div class="text-center py-10 text-gray-500 dark:text-gray-400">
      <svg class="w-12 h-12 mx-auto mb-3 opacity-40" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/></svg>
      <p class="text-sm font-medium">Ingen beholdning</p>
      <p class="text-xs mt-1">Legg til aksjer i Beholdning for å se porteføljeanalysen.</p>
    </div>`;
    return;
  }

  const totalVerdi = beholdning.reduce((s, a) => s + a.verdi, 0);
  const isDark = document.documentElement.classList.contains('dark');

  // ── DIMENSJON 1: Diversifisering ─────────────────────────────────────
  const antallAksjer = beholdning.length;
  const sektorSett = new Set(beholdning.map(a => a.sektor).filter(Boolean));
  const antallSektorer = sektorSett.size;
  const d1Aksjer = antallAksjer >= 15 ? 10 : antallAksjer >= 10 ? 9 : antallAksjer >= 6 ? 6 : antallAksjer >= 3 ? 3 : 1;
  const d1Sekt  = antallSektorer >= 6 ? 10 : antallSektorer >= 5 ? 9 : antallSektorer >= 4 ? 7 : antallSektorer >= 3 ? 5 : antallSektorer >= 2 ? 3 : 0;
  const d1 = Math.min(20, d1Aksjer + d1Sekt);

  const d1Tekst = antallAksjer < 6
    ? `Du har kun ${antallAksjer} aksje${antallAksjer === 1 ? '' : 'r'} i ${antallSektorer} sektor${antallSektorer === 1 ? '' : 'er'}. Anbefalt: 12–18 aksjer i minst 5 sektorer.`
    : antallAksjer > 25
    ? `${antallAksjer} aksjer er mye — risikoen for «dyr indeks» øker. Vurder å konsentrere om de beste 15–20.`
    : antallSektorer < 4
    ? `${antallAksjer} aksjer, men bare ${antallSektorer} sektorer. God spredning innad, men sektorkonsentrasjonen er høy.`
    : `${antallAksjer} aksjer fordelt på ${antallSektorer} sektorer — god diversifisering.`;

  // ── DIMENSJON 2: Konsentrasjonsrisiko ────────────────────────────────
  const posisjoner = beholdning
    .map(a => ({ ticker: a.ticker, navn: a.navn, pct: totalVerdi > 0 ? a.verdi / totalVerdi * 100 : 0 }))
    .sort((a, b) => b.pct - a.pct);
  const storstePos = posisjoner[0];

  const sektorVerdier = {};
  beholdning.forEach(a => {
    const s = a.sektor || 'Ukjent';
    sektorVerdier[s] = (sektorVerdier[s] || 0) + a.verdi;
  });
  const sektorArr = Object.entries(sektorVerdier)
    .map(([s, v]) => ({ sektor: s, pct: totalVerdi > 0 ? v / totalVerdi * 100 : 0 }))
    .sort((a, b) => b.pct - a.pct);
  const storsteSektor = sektorArr[0] || { sektor: '—', pct: 0 };

  const posScore  = storstePos.pct < 10 ? 10 : storstePos.pct < 15 ? 8 : storstePos.pct < 20 ? 5 : storstePos.pct < 30 ? 2 : 0;
  const sektScore = storsteSektor.pct < 25 ? 10 : storsteSektor.pct < 35 ? 7 : storsteSektor.pct < 45 ? 4 : storsteSektor.pct < 60 ? 2 : 0;
  const d2 = Math.min(20, posScore + sektScore);

  const d2Tekst = storsteSektor.pct > 35
    ? `${storsteSektor.sektor} utgjør ${fmtPst(storsteSektor.pct, 0)} av porteføljen — over anbefalt maks på 30%. Største enkeltposisjon er ${escHtml(storstePos.navn)} med ${fmtPst(storstePos.pct, 1)}.`
    : storstePos.pct > 15
    ? `${escHtml(storstePos.navn)} (${storstePos.ticker}) er din største posisjon med ${fmtPst(storstePos.pct, 1)} — vurder å spre litt mer. Største sektor er ${storsteSektor.sektor} med ${fmtPst(storsteSektor.pct, 0)}.`
    : `Lav konsentrasjonsrisiko. Største posisjon er ${escHtml(storstePos.navn)} med ${fmtPst(storstePos.pct, 1)}, største sektor ${storsteSektor.sektor} med ${fmtPst(storsteSektor.pct, 0)}.`;

  // ── DIMENSJON 3: Risikoprofil ─────────────────────────────────────────
  const SYKLISKE = new Set(['Energi', 'Shipping', 'Havbruk', 'Energitjenester']);
  const sykliskVerdi = beholdning.filter(a => SYKLISKE.has(a.sektor)).reduce((s, a) => s + a.verdi, 0);
  const sykliskPct   = totalVerdi > 0 ? sykliskVerdi / totalVerdi * 100 : 0;
  const d3 = sykliskPct < 20 ? 20 : sykliskPct < 30 ? 17 : sykliskPct < 40 ? 13 : sykliskPct < 50 ? 9 : sykliskPct < 60 ? 5 : 2;

  const d3Tekst = sykliskPct < 20
    ? `Lav eksponering mot sykliske sektorer (${fmtPst(sykliskPct, 0)}). Porteføljen er godt forankret i stabile inntektskilder.`
    : sykliskPct < 40
    ? `${fmtPst(sykliskPct, 0)} i sykliske sektorer (energi, shipping, havbruk) — akseptabelt nivå. Vær forberedt på utbyttesvingninger ved markedsfall.`
    : `${fmtPst(sykliskPct, 0)} er i sykliske sektorer. Disse kan kutte utbyttet kraftig ved lav oljepris eller svake fraktrater — vurder å øke stabileandelen.`;

  // ── DIMENSJON 4: Yield-bærekraft ──────────────────────────────────────
  const medPayout = beholdning.filter(a => (a.payout_ratio || 0) > 0 && (a.payout_ratio || 0) < 400);
  const snittPayout = medPayout.length > 0
    ? medPayout.reduce((s, a) => s + a.payout_ratio, 0) / medPayout.length
    : null;
  const hoeyYieldAksjer = beholdning.filter(a => (a.utbytte_yield || 0) > 15);
  const hoeyYieldPct    = totalVerdi > 0
    ? hoeyYieldAksjer.reduce((s, a) => s + a.verdi, 0) / totalVerdi * 100
    : 0;

  const payoutScore    = snittPayout === null ? 10 : snittPayout < 40 ? 15 : snittPayout < 60 ? 12 : snittPayout < 75 ? 8 : snittPayout < 90 ? 4 : 0;
  const hoeyYieldScore = hoeyYieldPct < 5 ? 5 : hoeyYieldPct < 15 ? 2 : 0;
  const d4 = Math.min(20, payoutScore + hoeyYieldScore);

  const d4PayoutTekst = snittPayout === null
    ? 'Payout ratio-data mangler for dine aksjer.'
    : snittPayout > 80
    ? `Snitt payout ratio er ${fmtPst(snittPayout, 0)} — høyt. Mange selskaper har lite buffer mot inntjeningsfall.`
    : snittPayout > 60
    ? `Snitt payout ratio er ${fmtPst(snittPayout, 0)} — akseptabelt, men følg med på inntjeningen.`
    : `Snitt payout ratio er ${fmtPst(snittPayout, 0)} — godt nivå med buffer til å opprettholde utbyttet.`;
  const d4Tekst = hoeyYieldAksjer.length > 0
    ? `${d4PayoutTekst} ${aksjerTekst(hoeyYieldAksjer.length)} (${hoeyYieldAksjer.map(a => escHtml(a.ticker)).join(', ')}) har yield over 15 %. Vurder om utbyttet kan holdes.`
    : d4PayoutTekst;

  // ── DIMENSJON 5: Inntektsstabilitet ──────────────────────────────────
  const medAr = beholdning.filter(a => (a.ar_med_utbytte || 0) > 0);
  const snittAr = medAr.length > 0
    ? medAr.reduce((s, a) => s + a.ar_med_utbytte, 0) / medAr.length
    : 0;
  const d5 = snittAr >= 20 ? 20 : snittAr >= 15 ? 17 : snittAr >= 10 ? 13 : snittAr >= 5 ? 8 : 3;

  const d5Tekst = snittAr >= 15
    ? `Selskapene dine har i snitt betalt utbytte i ${snittAr.toFixed(0)} av årene vi har tall for. Det sier noe om vilje til å betale, men ikke om nivået holder seg.`
    : snittAr >= 10
    ? `${snittAr.toFixed(0).replace('.', ',')} år i snitt er bra, men det er rom for flere stabile langsiktige utbyttebetalere (mål: 15+ år).`
    : snittAr >= 5
    ? `Snitt ${snittAr.toFixed(0).replace('.', ',')} år med utbytte. Porteføljen mangler erfarne utbyttebetalere — legg til selskaper med 15+ år.`
    : `Kort utbyttehistorikk (snitt ${snittAr.toFixed(0).replace('.', ',')} år). Prioriter etablerte utbyttebetalere for mer stabil inntekt.`;

  // ── Totalscore og helseetikett ────────────────────────────────────────
  const total = d1 + d2 + d3 + d4 + d5;
  const helseLabel = total >= 80 ? 'Utmerket' : total >= 65 ? 'God' : total >= 50 ? 'Middels' : 'Svak';
  const ringFarge  = total >= 75 ? '#2f7352' : total >= 50 ? '#9ca3af' : '#9c7029';
  const trackFarge = isDark ? '#1f2937' : '#e5e7eb';
  const innerBg    = isDark ? '#111827' : '#ffffff';
  const conicDeg   = (total / 100 * 360).toFixed(1); // CSS: punktum, aldri komma

  // ── Forbedringspunkter ────────────────────────────────────────────────
  const tips = [];
  if (d1 < 12) tips.push('Legg til aksjer i nye sektorer — se oversikt under <strong>Sektorer</strong>.');
  if (d2 < 12 && storsteSektor.pct > 35) tips.push(`Spre litt ut av <strong>${escHtml(storsteSektor.sektor)}</strong> — bruk <strong>Rebalansering</strong>-fanen for å beregne kjøpsbehov.`);
  if (d2 < 12 && storstePos.pct > 20) tips.push(`Vurder å redusere <strong>${escHtml(storstePos.ticker)}</strong> til under 15 % av porteføljen.`);
  if (d3 < 12) tips.push('Øk andelen i stabile sektorer som sparebanker, IT-konsulenter eller forsyning.');
  if (d4 < 12) tips.push('Se etter aksjer med payout ratio under 70 % og yield mellom 4 og 10 %.');
  if (d5 < 12) tips.push('Prioriter selskaper med 15+ år med sammenhengende utbytte — f.eks. etablerte sparebanker.');

  // ── Hjelpefunksjoner for HTML ─────────────────────────────────────────
  function dimFarge(score, max) {
    const r = score / max;
    return r >= 0.75 ? '#275f45' : r >= 0.5 ? '#6b7280' : '#805a22';
  }
  function dimBar(score, max) {
    const pct = (score / max * 100).toFixed(0);
    const farge = dimFarge(score, max);
    return `<div style="height:6px;background:${trackFarge};border-radius:99px;overflow:hidden;flex:1;">
      <div style="height:100%;width:${pct}%;background:${farge};border-radius:99px;transition:width .3s;"></div>
    </div>`;
  }
  function dimKort(id, tittel, score, max, tekst, detaljHtml) {
    const farge = dimFarge(score, max);
    return `<div class="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden">
      <div class="p-4 cursor-pointer select-none" data-analyse-dim="${id}">
        <div class="flex items-center justify-between gap-2 mb-2">
          <span class="text-sm font-semibold text-gray-900 dark:text-gray-100">${tittel}</span>
          <div class="flex items-center gap-2.5 shrink-0">
            <span class="text-sm font-bold tabular-nums" style="color:${farge};">${score}<span class="text-xs font-normal text-gray-500 dark:text-gray-400">&#8202;/&#8202;20</span></span>
            <svg data-analyse-chevron="${id}" style="width:16px;height:16px;color:#9ca3af;transition:transform .2s;flex-shrink:0;" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd"/></svg>
          </div>
        </div>
        <div class="flex items-center gap-2 mb-2.5">${dimBar(score, max)}</div>
        <p class="text-xs text-gray-600 dark:text-gray-400 leading-relaxed">${tekst}</p>
      </div>
      <div class="hidden" data-analyse-panel="${id}">
        <div class="border-t border-gray-100 dark:border-gray-800 px-4 py-3">
          ${detaljHtml}
        </div>
      </div>
    </div>`;
  }

  // ── Detaljpanel D1: Diversifisering ──────────────────────────────────
  const detaljD1 = '<p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-2">Sektorfordeling</p>'
    + sektorArr.map(function(s) {
        const aksjer = beholdning.filter(function(a) { return (a.sektor || 'Ukjent') === s.sektor; });
        const sf = s.pct > 25 ? 'text-amber-700 dark:text-amber-400' : 'text-gray-700 dark:text-gray-300';
        return '<div class="flex items-start gap-2 py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">'
          + '<div class="flex-1 min-w-0">'
          + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200">' + escHtml(s.sektor) + '</span>'
          + '<div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">' + aksjer.map(function(a) { return escHtml(a.ticker); }).join(' · ') + '</div>'
          + '</div>'
          + '<span class="text-xs tabular-nums font-medium shrink-0 ' + sf + '">' + fmtPst(s.pct, 0) + '</span>'
          + '</div>';
      }).join('');

  // ── Detaljpanel D2: Konsentrasjonsrisiko ─────────────────────────────
  const detaljD2 = '<p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-2">Posisjoner etter størrelse</p>'
    + posisjoner.map(function(p) {
        const pf = p.pct > 15 ? 'text-amber-700 dark:text-amber-400' : 'text-gray-700 dark:text-gray-300';
        const adv = p.pct > 20 ? ' <span class="text-[0.65rem]">· høy</span>' : '';
        return '<div class="flex items-center gap-2 py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">'
          + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200 w-14 shrink-0">' + escHtml(p.ticker) + '</span>'
          + '<span class="text-xs text-gray-500 dark:text-gray-400 flex-1 truncate">' + escHtml(p.navn) + '</span>'
          + '<span class="text-xs tabular-nums font-medium shrink-0 ' + pf + '">' + fmtPst(p.pct, 1) + adv + '</span>'
          + '</div>';
      }).join('');

  // ── Detaljpanel D3: Risikoprofil ─────────────────────────────────────
  const sykliskeAksjer = beholdning.filter(function(a) { return SYKLISKE.has(a.sektor); }).sort(function(a, b) { return b.verdi - a.verdi; });
  const stabileAksjer  = beholdning.filter(function(a) { return !SYKLISKE.has(a.sektor); }).sort(function(a, b) { return b.verdi - a.verdi; });
  const detaljD3 = (sykliskeAksjer.length > 0
      ? '<p class="text-xs font-semibold uppercase tracking-widest mb-1.5 text-gray-500 dark:text-gray-400">Sykliske · ' + fmtPst(sykliskPct, 0) + '</p>'
        + sykliskeAksjer.map(function(a) {
            const pct = fmtPst(totalVerdi > 0 ? a.verdi / totalVerdi * 100 : 0, 1);
            return '<div class="flex items-center gap-2 py-1 border-b border-gray-100 dark:border-gray-800 last:border-0">'
              + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200 w-14 shrink-0">' + escHtml(a.ticker) + '</span>'
              + '<span class="text-xs text-gray-500 dark:text-gray-400 flex-1">' + escHtml(a.sektor || '') + '</span>'
              + '<span class="text-xs tabular-nums text-gray-700 dark:text-gray-300">' + pct + '</span>'
              + '</div>';
          }).join('')
        + '<div class="mb-3"></div>'
      : '')
    + (stabileAksjer.length > 0
      ? '<p class="text-xs font-semibold uppercase tracking-widest mb-1.5 text-gray-500 dark:text-gray-400">Stabile · ' + fmtPst(100 - sykliskPct, 0) + '</p>'
        + stabileAksjer.map(function(a) {
            const pct = fmtPst(totalVerdi > 0 ? a.verdi / totalVerdi * 100 : 0, 1);
            return '<div class="flex items-center gap-2 py-1 border-b border-gray-100 dark:border-gray-800 last:border-0">'
              + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200 w-14 shrink-0">' + escHtml(a.ticker) + '</span>'
              + '<span class="text-xs text-gray-500 dark:text-gray-400 flex-1">' + escHtml(a.sektor || '') + '</span>'
              + '<span class="text-xs tabular-nums text-gray-700 dark:text-gray-300">' + pct + '</span>'
              + '</div>';
          }).join('')
      : '');

  // ── Detaljpanel D4: Yield-bærekraft ──────────────────────────────────
  const d4Rader = beholdning.slice().sort(function(a, b) {
    const ar = ((a.utbytte_yield || 0) > 15 ? 2 : 0) + ((a.payout_ratio || 0) > 80 && (a.payout_ratio || 0) < 400 ? 1 : 0);
    const br = ((b.utbytte_yield || 0) > 15 ? 2 : 0) + ((b.payout_ratio || 0) > 80 && (b.payout_ratio || 0) < 400 ? 1 : 0);
    return br - ar || ((b.payout_ratio || 0) - (a.payout_ratio || 0));
  });
  const detaljD4 = '<p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-2">Yield og payout ratio per aksje</p>'
    + d4Rader.map(function(a) {
        const y   = a.utbytte_yield ? fmtPst(a.utbytte_yield, 1) : '—';
        const p   = (a.payout_ratio > 0 && a.payout_ratio < 400) ? fmtPst(a.payout_ratio, 0) : '—';
        const hiY = (a.utbytte_yield || 0) > 15;
        const hiP = (a.payout_ratio || 0) > 80 && (a.payout_ratio || 0) < 400;
        const yF  = hiY ? 'text-amber-700 dark:text-amber-400 font-semibold' : (a.utbytte_yield || 0) > 10 ? 'text-amber-700 dark:text-amber-400' : 'text-gray-700 dark:text-gray-300';
        const pF  = hiP ? 'text-amber-700 dark:text-amber-400 font-semibold' : 'text-gray-700 dark:text-gray-300';
        const adv = hiY ? '<span class="text-[0.65rem] text-amber-700 dark:text-amber-400"> · høy yield</span>' : hiP ? '<span class="text-[0.65rem] text-amber-700 dark:text-amber-400"> · høy payout</span>' : '';
        return '<div class="flex items-center gap-2 py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">'
          + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200 w-14 shrink-0">' + escHtml(a.ticker) + '</span>'
          + '<span class="text-xs tabular-nums shrink-0 ' + yF + '">Y: ' + y + '</span>'
          + '<span class="text-xs text-gray-300 dark:text-gray-700 shrink-0">·</span>'
          + '<span class="text-xs tabular-nums flex-1 ' + pF + '">P: ' + p + adv + '</span>'
          + '</div>';
      }).join('')
    + '<p class="text-xs text-gray-500 dark:text-gray-400 mt-2 pt-2 border-t border-gray-100 dark:border-gray-800">Y = utbytteyield &nbsp;·&nbsp; P = payout ratio</p>';

  // ── Detaljpanel D5: Inntektsstabilitet ───────────────────────────────
  const d5Rader = beholdning.slice().sort(function(a, b) { return (a.ar_med_utbytte || 0) - (b.ar_med_utbytte || 0); });
  const detaljD5 = '<p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-2">År med utbytte per aksje</p>'
    + d5Rader.map(function(a) {
        const ar   = a.ar_med_utbytte || 0;
        const af   = ar >= 5 ? 'text-gray-700 dark:text-gray-300' : 'text-amber-700 dark:text-amber-400';
        return '<div class="flex items-center gap-2 py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">'
          + '<span class="text-xs font-medium text-gray-800 dark:text-gray-200 w-14 shrink-0">' + escHtml(a.ticker) + '</span>'
          + '<span class="text-xs text-gray-500 dark:text-gray-400 flex-1 truncate">' + escHtml(a.navn || '') + '</span>'
          + '<span class="text-xs tabular-nums font-medium shrink-0 ' + af + '">' + (ar > 0 ? ar + ' år' : '—') + '</span>'
          + '</div>';
      }).join('');

  const tipsHtml = tips.length > 0
    ? `<div class="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl p-4 shadow-sm" style="border-left:3px solid #9c7029;">
        <p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-2.5">Forbedringspunkter</p>
        <ul class="space-y-2">${tips.map(t =>
          `<li class="flex gap-2 text-xs text-gray-600 dark:text-gray-400 leading-relaxed"><span class="text-gray-500 dark:text-gray-400 shrink-0 mt-0.5">→</span><span>${t}</span></li>`
        ).join('')}</ul>
      </div>`
    : '';

  el.innerHTML = `
    <div class="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-5 shadow-sm">
      <div class="flex items-center gap-6">
        <div style="position:relative;width:88px;height:88px;flex-shrink:0;">
          <div style="width:88px;height:88px;border-radius:50%;background:conic-gradient(${ringFarge} 0deg ${conicDeg}deg, ${trackFarge} ${conicDeg}deg 360deg);"></div>
          <div style="position:absolute;inset:10px;border-radius:50%;background:${innerBg};display:flex;flex-direction:column;align-items:center;justify-content:center;">
            <span class="text-2xl font-bold text-gray-900 dark:text-gray-100">${total}</span>
            <span class="text-xs text-gray-500 dark:text-gray-400">/100</span>
          </div>
        </div>
        <div class="flex-1 min-w-0" style="padding-left:4px;">
          <p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 mb-0.5">Porteføljehelse</p>
          <p class="text-xl font-bold text-gray-900 dark:text-gray-100">${helseLabel}</p>
          <p class="text-xs text-gray-500 dark:text-gray-400 mt-1 leading-relaxed">${aksjerTekst(beholdning.length)} · ${antallSektorer} ${antallSektorer === 1 ? 'sektor' : 'sektorer'}</p>
        </div>
      </div>
    </div>
    ${tipsHtml}
    <p class="text-xs font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400 px-1 pt-1">Dimensjoner</p>
    ${dimKort(1, '1. Diversifisering', d1, 20, d1Tekst, detaljD1)}
    ${dimKort(2, '2. Konsentrasjonsrisiko', d2, 20, d2Tekst, detaljD2)}
    ${dimKort(3, '3. Risikoprofil', d3, 20, d3Tekst, detaljD3)}
    ${dimKort(4, '4. Yield-bærekraft', d4, 20, d4Tekst, detaljD4)}
    ${dimKort(5, '5. Inntektsstabilitet', d5, 20, d5Tekst, detaljD5)}
  `;

  if (!el._analyseKlikkBound) {
    el._analyseKlikkBound = true;
    el.addEventListener('click', function(e) {
      const header = e.target.closest('[data-analyse-dim]');
      if (!header) return;
      const id = header.dataset.analyseDim;
      const panel = el.querySelector('[data-analyse-panel="' + id + '"]');
      const chevron = el.querySelector('[data-analyse-chevron="' + id + '"]');
      if (!panel) return;
      const apner = panel.classList.contains('hidden');
      panel.classList.toggle('hidden', !apner);
      if (chevron) chevron.style.transform = apner ? 'rotate(180deg)' : '';
    });
  }
}

// Node.js test export
if (typeof module !== 'undefined') module.exports = { skatteaarFor, kjopTilSkatt, aksjerTilUtbytteaaret, _kapitalAndelFor, skatteaarListe, kommendeUtbytteIAaret, beregnedeUtbytter, medBeregnetUtbytte, _kvartalSummer, beregnKostbasis, osebxForSammeKjop, beregnIRR, beregnTWRSerie, beregnUtbyttePrognose, _leggTilMnd, beregnUtbytteskatt, beregnSkatteaar, nesteUtbyttePerAksje };
