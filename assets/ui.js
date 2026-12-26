'use strict';

// ── KURSHISTORIKK ─────────────────────────────────────────────────────────────
// kurs_historikk utgjorde 1,18 MB av aksjer.json, men brukes kun når brukeren
// åpner modalen for én aksje. Den ligger derfor i data/kurs/{TICKER}.json og
// lastes etterspørselsdrevet herfra.
const _kursCache = new Map();

async function hentKursHistorikk(aksje) {
  // Eldre aksjer.json har feltet inline. Da brukes det direkte, slik at
  // frontend fungerer mot begge dataformater (trygg utrulling og tilbakerulling).
  if (Array.isArray(aksje.kurs_historikk) && aksje.kurs_historikk.length) {
    return aksje.kurs_historikk;
  }
  const ticker = aksje.ticker;
  if (_kursCache.has(ticker)) return _kursCache.get(ticker);

  const løfte = fetch(`/data/kurs/${encodeURIComponent(ticker)}.json`)
    .then(r => (r.ok ? r.json() : []))
    .then(data => (Array.isArray(data) ? data : []))
    .catch(() => []);
  _kursCache.set(ticker, løfte);   // cache løftet, ikke resultatet — unngår
  return løfte;                     // dobbelthenting ved raske gjentatte åpninger
}

// ── KURSGRAF CANVAS ───────────────────────────────────────────────────────────
function _filtrerKursData(alleData, periode) {
  const nå = new Date();
  let cutoff;
  if (periode === 'ytd') {
    cutoff = `${nå.getFullYear()}-01-01`;
  } else {
    const år = { '1ar': 1, '2ar': 2, '3ar': 3, '5ar': 5 }[periode] || 1;
    const d = new Date(nå); d.setFullYear(d.getFullYear() - år);
    cutoff = d.toISOString().slice(0, 10);
  }
  const filtrert = alleData.filter(p => p.d >= cutoff);
  return filtrert.length >= 4 ? filtrert : alleData;
}

// Runde akseverdier (STYLE.md, tiltak 6): 250 / 300 / 350 / 400 i stedet for
// 232 / 326 / 419. Steget er 1, 2, 2,5 eller 5 ganger en tierpotens, og
// aksen går fra nærmeste steg under minimum til nærmeste over maksimum.
function pentAkse(min, maks, maksTikk = 6) {
  if (!Number.isFinite(min) || !Number.isFinite(maks)) return null;
  if (maks <= min) { const d = Math.abs(min) * 0.05 || 1; min -= d; maks += d; }
  const span = maks - min;
  const tier0 = Math.pow(10, Math.floor(Math.log10(span)) - 1);
  let best = null;
  // Prøv steg 1–2–2,5–5 over to tierpotenser og velg den tetteste aksen
  // med 3 til maksTikk verdier, så kurven fyller mest mulig av høyden.
  for (const t of [tier0, tier0 * 10]) {
    for (const f of [1, 2, 2.5, 5]) {
      const steg = f * t;
      const fra = Math.floor(min / steg + 1e-9) * steg;
      const til = Math.ceil(maks / steg - 1e-9) * steg;
      const antall = Math.round((til - fra) / steg) + 1;
      if (antall < 3 || antall > maksTikk) continue;
      if (!best || til - fra < best.til - best.fra - 1e-12) best = { fra, til, steg, f };
    }
  }
  if (!best) best = { fra: min, til: maks, steg: span / 4, f: 1 };
  const desimaler = Math.max(0, -Math.floor(Math.log10(best.steg) + 1e-9) + (best.f === 2.5 ? 1 : 0));
  const verdier = [];
  for (let v = best.fra; v <= best.til + best.steg / 2; v += best.steg) verdier.push(+v.toFixed(desimaler));
  return { fra: +best.fra.toFixed(desimaler), til: +best.til.toFixed(desimaler), steg: best.steg, verdier, desimaler };
}

const _KURS_PERIODE_TEKST = { ytd: 'Hittil i år', '1ar': 'Siste år', '2ar': 'Siste 2 år', '3ar': 'Siste 3 år', '5ar': 'Siste 5 år' };

function _tegnModalKursGraf(body, a, periode, kursData) {
  const canvas = body.querySelector('#kurs-modal-canvas');
  const header = body.querySelector('#kurs-modal-header');
  if (!canvas || !header) return;

  const kilde = kursData || a.kurs_historikk;
  if (!Array.isArray(kilde) || kilde.length < 4) return;
  const data = _filtrerKursData(kilde, periode);
  const priser = data.map(p => p.k);
  const datoer = data.map(p => p.d);
  const n = priser.length;
  if (n < 4) return;

  const erOpp = priser[n - 1] >= priser[0];
  const farge = erOpp ? '#2f7352' : '#a8433b';
  const endring = fmtPst(Math.abs((priser[n - 1] - priser[0]) / priser[0] * 100), 1);

  // Kursen står i kurshodet øverst. Her stod siste ukeskurs (432,60) like
  // over kortet med dagens kurs (435,00), og to ulike kurser leste som feil.
  header.innerHTML = `<span class="text-xs text-gray-500 dark:text-gray-400">${_KURS_PERIODE_TEKST[periode] || ''}</span><span class="text-xs font-semibold" style="color:${farge}">${erOpp ? '▲ +' : '▼ −'}${endring}</span>`;

  const akse = pentAkse(Math.min(...priser), Math.max(...priser));
  const minP = akse.fra, maxP = akse.til;
  const range = maxP - minP || 1;

  const DPR = Math.min(window.devicePixelRatio || 1, 2);
  const CW = canvas.parentElement.offsetWidth || 340;
  const CH = 170;
  const padL = 44, padR = 12, padT = 10, padB = 24;

  canvas.width = CW * DPR; canvas.height = CH * DPR;
  canvas.style.height = CH + 'px';
  const ctx = canvas.getContext('2d');
  ctx.scale(DPR, DPR);

  const isDark = document.documentElement.classList.contains('dark');
  ctx.fillStyle = isDark ? '#111827' : '#ffffff';
  ctx.fillRect(0, 0, CW, CH);

  const sx = i => padL + (i / (n - 1)) * (CW - padL - padR);
  const sy = p => padT + (1 - (p - minP) / range) * (CH - padT - padB);

  // Rutenett og y-etiketter på runde verdier
  const desimaler = akse.desimaler;
  ctx.font = '10px Inter, sans-serif'; ctx.textAlign = 'right';
  akse.verdier.forEach(v => {
    const y = sy(v);
    ctx.strokeStyle = isDark ? '#1f2937' : '#eef0f3';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(CW - padR, y); ctx.stroke();
    ctx.fillStyle = isDark ? '#6b7280' : '#9ca3af';
    ctx.fillText(v.toLocaleString('nb-NO', { minimumFractionDigits: desimaler, maximumFractionDigits: desimaler }), padL - 6, y + 3);
  });

  // Svakt fyll og tynnere linje: grafen var det sterkeste fargeinntrykket
  // i vinduet.
  const grad = ctx.createLinearGradient(0, padT, 0, CH - padB);
  grad.addColorStop(0, erOpp ? 'rgba(47,115,82,0.14)' : 'rgba(168,67,59,0.12)');
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.beginPath();
  ctx.moveTo(sx(0), CH - padB);
  priser.forEach((p, i) => ctx.lineTo(sx(i), sy(p)));
  ctx.lineTo(sx(n - 1), CH - padB);
  ctx.closePath(); ctx.fillStyle = grad; ctx.fill();

  ctx.beginPath(); ctx.lineWidth = 1.75; ctx.strokeStyle = farge; ctx.lineJoin = 'round';
  priser.forEach((p, i) => i === 0 ? ctx.moveTo(sx(i), sy(p)) : ctx.lineTo(sx(i), sy(p)));
  ctx.stroke();

  ctx.beginPath(); ctx.arc(sx(n - 1), sy(priser[n - 1]), 3.5, 0, Math.PI * 2);
  ctx.fillStyle = farge; ctx.fill();
  ctx.strokeStyle = isDark ? '#111827' : '#fff'; ctx.lineWidth = 2; ctx.stroke();

  // X-etiketter: dag.måned for korte perioder, måned og år for lange,
  // der «24.10» ikke sa hvilket år det gjaldt.
  const MND = ['jan','feb','mar','apr','mai','jun','jul','aug','sep','okt','nov','des'];
  const lang = (new Date(datoer[n - 1]) - new Date(datoer[0])) > 400 * 86400000;
  ctx.fillStyle = isDark ? '#6b7280' : '#9ca3af';
  [0, Math.floor(n / 3), Math.floor(2 * n / 3), n - 1].forEach((i, nr) => {
    const [y, m, d] = datoer[i].split('-');
    const tekst = lang ? `${MND[+m - 1]} ${y.slice(2)}` : `${+d}.${+m}`;
    ctx.textAlign = nr === 0 ? 'left' : nr === 3 ? 'right' : 'center';
    ctx.fillText(tekst, nr === 0 ? padL : nr === 3 ? CW - padR : sx(i), CH - 7);
  });
}

// ── KALENDER-BADGE KONFIGURASJONER ─────────────────────────────────────────
const KAL_TYPER = {
  ex:      { label: 'Ex-dag',    bg: 'bg-amber-100 dark:bg-amber-900/40',   text: 'text-amber-800 dark:text-amber-300',   dag: 'text-amber-700 dark:text-amber-400'   },
  utbytte: { label: 'Utbytte',   bg: 'bg-green-100 dark:bg-green-900/40',  text: 'text-green-700 dark:text-green-300',   dag: 'text-green-600 dark:text-green-400'   },
  rapport: { label: 'Rapport',   bg: 'bg-gray-100 dark:bg-gray-800',       text: 'text-gray-700 dark:text-gray-300',     dag: 'text-gray-700 dark:text-gray-300'     },
};


// Dempet kategoripalett (08.11.2026): sektorene må kunne skilles i
// smultringen, men uten de mettede blå- og turkistonene fra før.
const SEKTOR_FARGE = {
  'Energi':                  '#56708c',
  'Finans':                  '#3f8a63',
  'Shipping':                '#4b5d73',
  'Havbruk':                 '#5e7f6b',
  'Industri':                '#9a8478',
  'Materialer':              '#b0705a',
  'Fornybar energi':         '#7d8f4e',
  'Telekommunikasjon':       '#7b6a9b',
  'Forbruksvarer':           '#c2a878',
  'Energitjenester':         '#64748b',
  'Konsulent':               '#8a6a8f',
  'Informasjonsteknologi':   '#334155',
  'Helsevern':               '#b98a3a',
  'Kommunikasjonstjenester': '#94a3b8',
};
const FARGE_FALLBACK = '#94a3b8';
// Palett for enkeltaksjer i smultring- og søylediagrammer
const CHART_FARGER = [
  '#3f8a63',
  '#56708c',
  '#b98a3a',
  '#8a6a8f',
  '#64748b',
  '#b0705a',
  '#7d8f4e',
  '#94a3b8',
];


function visVelkomstModal() {
  if (localStorage.getItem('velkommen_vist')) return;
  const banner = document.getElementById('velkommen-banner');
  if (!banner) return;
  banner.classList.remove('hidden');

  function lukkOgMerk() {
    banner.classList.add('hidden');
    localStorage.setItem('velkommen_vist', '1');
  }

  document.getElementById('velk-lukk')?.addEventListener('click', lukkOgMerk);
  document.getElementById('velk-nordnet')?.addEventListener('click', () => {
    lukkOgMerk();
    document.querySelector('[data-tab="portfolio"]')?.click();
    setTimeout(() => document.getElementById('pf-importer-fil')?.click(), 150);
  });
  document.getElementById('velk-importer')?.addEventListener('click', () => {
    lukkOgMerk();
    document.querySelector('[data-tab="portfolio"]')?.click();
    setTimeout(() => document.getElementById('json-importer-fil')?.click(), 150);
  });
}


function initViewToggle() {
  ['view-toggle-desktop', 'view-toggle-mobil'].forEach(id => {
    const btn = document.getElementById(id);
    if (btn) btn.addEventListener('click', () => {
      kompaktModus = !kompaktModus;
      oppdaterViewToggle();
      visOversikt();
    });
  });
}

function oppdaterViewToggle() {
  const oversikt = document.getElementById('tab-oversikt');
  oversikt.classList.toggle('vis-kompakt', kompaktModus);

  const label = kompaktModus ? 'Normal' : 'Kompakt';
  ['view-label-desktop', 'view-label-mobil'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.textContent = label;
  });
}


function initDarkMode() {
  const root = document.documentElement;
  const btn = document.getElementById('dark-toggle');

  const pref = localStorage.getItem('tema') || 'dark';
  settTema(pref);

  btn.addEventListener('click', () => {
    settTema(root.classList.contains('dark') ? 'light' : 'dark');
  });

  function settTema(t) {
    root.classList.toggle('dark', t === 'dark');
    localStorage.setItem('tema', t);
  }
}


// ── TILBAKE TIL TOPPEN ────────────────────────────────────────────────────────
function initTilbakeTopp() {
  const btn = document.getElementById('tilbake-topp');
  if (!btn) return;
  const TERSKEL = 200;
  function sjekkScroll() {
    const scrolled = window.pageYOffset
      || window.scrollY
      || document.documentElement.scrollTop
      || document.body.scrollTop
      || 0;
    if (scrolled >= TERSKEL) {
      btn.classList.remove('hidden');
    } else {
      btn.classList.add('hidden');
    }
  }
  window.addEventListener('scroll', sjekkScroll, { passive: true });
  document.addEventListener('scroll', sjekkScroll, { passive: true });
  // Fallback: poll kvert sekund i tilfelle scroll-events ikke fyrer
  setInterval(sjekkScroll, 1000);
  btn.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
}

// ── SWIPE-NAVIGASJON ─────────────────────────────────────────────────────────
function initSwipe() {
  let startX = 0, startY = 0, kanBytte = false;

  function byttTab(retning) {
    // Rekkefølgen leses av fanene på skjermen. Den sto som en egen liste her, og
    // et sveip fra Oversikt gikk til Kalender, forbi Portefølje.
    const faner = [...document.querySelectorAll('#tab-nav .tab-btn')].map(b => b.dataset.tab);
    const ny = naboFane(faner, aktivTab, retning);
    if (!ny) return;
    document.querySelector(`.tab-btn[data-tab="${ny}"]`)?.click();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  document.addEventListener('touchstart', e => {
    startX = e.touches[0].clientX;
    startY = e.touches[0].clientY;
    kanBytte = e.touches.length === 1 && sveipKanBytteFane(e.target);
  }, { passive: true });

  document.addEventListener('touchend', e => {
    if (!kanBytte) return;
    const dx = e.changedTouches[0].clientX - startX;
    const dy = e.changedTouches[0].clientY - startY;
    // Kun horisontal swipe: dx > 50px og klart mer horisontal enn vertikal
    if (Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
    byttTab(dx < 0 ? 1 : -1);
  }, { passive: true });
}

function initTabs() {
  document.getElementById('tab-nav').addEventListener('click', e => {
    const btn = e.target.closest('.tab-btn');
    if (!btn) return;
    aktivTab = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
    document.getElementById('tab-oversikt').classList.toggle('hidden', aktivTab !== 'oversikt');
    document.getElementById('tab-kalender').classList.toggle('hidden', aktivTab !== 'kalender');
    document.getElementById('tab-portfolio').classList.toggle('hidden', aktivTab !== 'portfolio');
    document.getElementById('tab-verktoy').classList.toggle('hidden', aktivTab !== 'verktoy');
    document.getElementById('oversikt-sub-nav').classList.toggle('hidden', aktivTab !== 'oversikt');
    document.getElementById('verktoy-sub-nav').classList.toggle('hidden', aktivTab !== 'verktoy');
    const erAksjerSubtab = aktivTab === 'oversikt' && aktivOversiktSubTab === 'aksjer';
    document.getElementById('filter-bar').classList.toggle('hidden', aktivTab === 'verktoy' || !erAksjerSubtab);
    document.getElementById('filter-ekstra').classList.toggle('hidden', !erAksjerSubtab);
    document.getElementById('oversikt-topp').classList.toggle('hidden', !erAksjerSubtab);
    // Er leseren et stykke nede, begynner den nye fanen rett under fanelinja.
    const linje = document.querySelector('.app-topp').offsetHeight;
    if (window.scrollY > linje) window.scrollTo({ top: linje });
    if (aktivTab === 'portfolio') visPortefolje();
    if (aktivTab === 'kalender') visKalender();
    if (aktivTab === 'oversikt') visOversikt();
    if (aktivTab === 'verktoy' && !window._pfSisteData) visPortefolje();
  });
}


function initOversiktSubTabs() {
  const nav = document.getElementById('oversikt-sub-nav');
  if (!nav) return;
  initTopplistor();
  nav.addEventListener('click', e => {
    const btn = e.target.closest('.sub-tab-btn');
    if (!btn) return;
    aktivOversiktSubTab = btn.dataset.subtab;
    nav.querySelectorAll('.sub-tab-btn').forEach(b => b.classList.toggle('active', b === btn));
    document.getElementById('subtab-aksjer').classList.toggle('hidden', aktivOversiktSubTab !== 'aksjer');
    document.getElementById('subtab-bevegelser').classList.toggle('hidden', aktivOversiktSubTab !== 'bevegelser');
    document.getElementById('subtab-sektor').classList.toggle('hidden', aktivOversiktSubTab !== 'sektor');
    document.getElementById('subtab-topplistor').classList.toggle('hidden', aktivOversiktSubTab !== 'topplistor');
    const erAksjer = aktivOversiktSubTab === 'aksjer';
    document.getElementById('filter-bar').classList.toggle('hidden', !erAksjer);
    document.getElementById('filter-ekstra').classList.toggle('hidden', !erAksjer);
    document.getElementById('oversikt-topp').classList.toggle('hidden', !erAksjer);
    if (aktivOversiktSubTab === 'sektor') visSektorer();
    if (aktivOversiktSubTab === 'bevegelser') visDagensBevegelser();
    if (aktivOversiktSubTab === 'topplistor') visTopplistor();
  });
}

// ── FIRE-KALKULATOR ──────────────────────────────────────────────────────────
function brukPortefoljeDataFire() {
  const pf = hentPF();
  const tickers = Object.keys(pf);
  const info = document.getElementById('fire-pf-info');

  if (!tickers.length || !alleAksjer.length) {
    info.textContent = 'Ingen porteføljedata — legg til aksjer i Portefølje-fanen først.';
    info.classList.remove('hidden');
    return;
  }

  let totalVerdi = 0, totalAr = 0, antallAksjer = 0;
  tickers.forEach(ticker => {
    const a = alleAksjer.find(x => x.ticker === ticker);
    const antall = pf[ticker];
    if (!a || antall < 1) return;
    const verdi = antall * (a.pris || 0);
    totalVerdi += verdi;
    totalAr    += antall * (a.utbytte_per_aksje || 0);
    antallAksjer++;
  });

  if (totalVerdi <= 0) {
    info.textContent = 'Mangler kursinformasjon for porteføljen. Prøv igjen om litt.';
    info.classList.remove('hidden');
    return;
  }

  const vektetYield = (totalAr / totalVerdi * 100);
  document.getElementById('fire-portefolje').value = Math.round(totalVerdi);
  document.getElementById('fire-yield').value = vektetYield.toFixed(2);

  info.textContent = `Hentet fra portefølje: ${antallAksjer} selskaper · ${Math.round(totalVerdi).toLocaleString('nb-NO')} kr · vektet yield ${fmtPst(vektetYield, 2)}`;
  info.classList.remove('hidden');
  beregnFire();
}

// ── ASK ELLER VANLIG KONTO? ──────────────────────────────────────────────────
/**
 * Samme sparing på aksjesparekonto og på vanlig konto, med utbyttet
 * reinvestert, og alt tatt ut/solgt til slutt.
 *
 * Reglene er Skatteetatens, og de to kontoene skiller seg på tidspunkt, ikke
 * sats — begge skattlegges med 37,84 % over skjermingsfradraget:
 *
 * - **Vanlig konto:** utbyttet skattlegges hvert år. Skjermingsgrunnlaget er
 *   inngangsverdien (det som er investert, også reinvestert utbytte etter
 *   skatt) pluss ubrukt skjerming fra tidligere år. Ubrukt skjerming framføres
 *   og kan trekkes fra gevinsten ved salg.
 * - **ASK:** ingen skatt før uttak. Grunnlaget er laveste innskudd i året pluss
 *   ubrukt skjerming; skjermingen samles opp og trekkes fra gevinsten når den
 *   tas ut. Innskuddet tas alltid ut først og er skattefritt.
 *
 * Forenklinger, og kortet sier dem: innskudd i begynnelsen av året, utbytte
 * og kursvekst som jevne prosenter, samme skjermingsrente alle år, ingen
 * kurtasje. Et tap gir fradrag (negativ skatt) på begge.
 */
function beregnAskMotVanlig({ start, arlig, yieldPst, vekstPst, aar, rente, skattesats }) {
  const y = (Number(yieldPst) || 0) / 100;
  const g = (Number(vekstPst) || 0) / 100;
  const r = Number(rente) || 0;
  const t = Number(skattesats) || 0;
  const n = Math.max(0, Math.min(60, Math.round(Number(aar) || 0)));
  const v = { verdi: 0, kost: 0, ubrukt: 0, skattUnderveis: 0 };
  const a = { verdi: 0, innskudd: 0, ubrukt: 0 };
  const rader = [];
  for (let i = 1; i <= n; i++) {
    const inn = (i === 1 ? Number(start) || 0 : 0) + (Number(arlig) || 0);
    // Vanlig konto
    v.verdi += inn; v.kost += inn;
    const utbV = v.verdi * y;
    v.verdi *= 1 + g;
    const skjermV = (v.kost + v.ubrukt) * r + v.ubrukt;
    const bruktV = Math.min(skjermV, utbV);
    v.ubrukt = skjermV - bruktV;
    const skattV = (utbV - bruktV) * t;
    v.skattUnderveis += skattV;
    v.verdi += utbV - skattV;
    v.kost += utbV - skattV;          // reinvestert = nytt kjøp
    // ASK
    a.verdi += inn; a.innskudd += inn;
    const utbA = a.verdi * y;
    a.verdi = a.verdi * (1 + g) + utbA;
    a.ubrukt += (a.innskudd + a.ubrukt) * r;
    rader.push({ ar: i, vanlig: v.verdi, ask: a.verdi, skattAar: skattV });
  }
  const gevinstV = v.verdi - v.kost;
  const skattSalg = (gevinstV > 0 ? Math.max(0, gevinstV - v.ubrukt) : gevinstV) * t;
  const gevinstA = a.verdi - a.innskudd;
  const skattUttak = (gevinstA > 0 ? Math.max(0, gevinstA - a.ubrukt) : gevinstA) * t;
  const vanlig = { verdi: v.verdi, skattUnderveis: v.skattUnderveis, skattSalg, netto: v.verdi - skattSalg };
  const ask = { verdi: a.verdi, skattUttak, netto: a.verdi - skattUttak, innskudd: a.innskudd };
  return { rader, vanlig, ask, forskjell: ask.netto - vanlig.netto, innskutt: a.innskudd };
}

function visAskMotVanlig() {
  const ut = document.getElementById('ask-resultat');
  if (!ut) return;
  const tall = id => parseFloat(document.getElementById(id)?.value);
  const renteInn = tall('ask-rente');
  const r = beregnAskMotVanlig({
    start: tall('ask-start') || 0, arlig: tall('ask-arlig') || 0,
    yieldPst: tall('ask-yield') || 0, vekstPst: tall('ask-vekst') || 0,
    aar: tall('ask-aar') || 0,
    rente: Number.isFinite(renteInn) ? renteInn / 100 : SKJERMINGSRENTE,
    skattesats: SKATTESATS,
  });
  if (!r.rader.length || r.innskutt <= 0) {
    ut.innerHTML = '<p class="text-sm text-gray-500 dark:text-gray-400">Fyll inn et beløp og antall år.</p>';
    return;
  }
  const kr = v => Math.round(v).toLocaleString('nb-NO') + ' kr';
  const vinner = r.forskjell >= 0 ? 'ASK' : 'vanlig konto';
  // Hvor mange aksjer i katalogen som ikke kan ligge på ASK — regnes fra
  // dataene, så tallet aldri står fast i teksten.
  const ikkeAsk = (window.alleAksjer || []).filter(x => ['utenfor_eos', 'growth'].includes(askStatus(x))).length;
  const milepeler = r.rader.filter(x => x.ar % 5 === 0 || x.ar === r.rader.length);
  ut.innerHTML = `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 shadow-sm space-y-4 text-sm">
      <div class="grid grid-cols-2 gap-3">
        <div>
          <p class="text-[11px] uppercase tracking-wide text-gray-400">ASK</p>
          <p class="font-bold text-lg tabular-nums whitespace-nowrap">${kr(r.ask.netto)}</p>
          <p class="text-xs text-gray-500 dark:text-gray-400">etter uttak · skatt <span class="whitespace-nowrap">${kr(Math.max(0, r.ask.skattUttak))}</span></p>
        </div>
        <div>
          <p class="text-[11px] uppercase tracking-wide text-gray-400">Vanlig konto</p>
          <p class="font-bold text-lg tabular-nums whitespace-nowrap">${kr(r.vanlig.netto)}</p>
          <p class="text-xs text-gray-500 dark:text-gray-400">etter salg · skatt <span class="whitespace-nowrap">${kr(r.vanlig.skattUnderveis)}</span> underveis + <span class="whitespace-nowrap">${kr(Math.max(0, r.vanlig.skattSalg))}</span> ved salg</p>
        </div>
      </div>
      <p class="text-sm">${Math.abs(r.forskjell) < 1
        ? `Begge gir det samme etter skatt, med ${kr(r.innskutt)} satt inn totalt. Satsen er lik, og over så kort tid rekker ikke den utsatte skatten på ASK å gi noe ekstra.`
        : `<strong>${escHtml(vinner)}</strong> gir <strong class="text-green-600 dark:text-green-400">${kr(Math.abs(r.forskjell))}</strong> mer etter skatt, med ${kr(r.innskutt)} satt inn totalt.
        Satsen er den samme — forskjellen kommer av at skatten på ASK betales til slutt, så utbyttet som ellers ville gått til skatt hvert år, får vokse videre i mellomtiden.`}</p>
      <div class="overflow-x-auto">
        <table class="w-full text-xs">
          <thead><tr class="text-gray-400"><th class="text-left font-normal">År</th><th class="text-right font-normal">ASK (før uttak)</th><th class="text-right font-normal">Vanlig konto</th></tr></thead>
          <tbody>${milepeler.map(x => `<tr class="border-b border-gray-100 dark:border-gray-800 last:border-0"><td class="py-1.5">${x.ar}</td><td class="py-1.5 text-right tabular-nums">${kr(x.ask)}</td><td class="py-1.5 text-right tabular-nums">${kr(x.vanlig)}</td></tr>`).join('')}</tbody>
        </table>
      </div>
      <p class="text-[11px] text-gray-400 dark:text-gray-600 leading-relaxed">
        Begge skattlegges med ${(SKATTESATS * 100).toLocaleString('nb-NO')}\u00a0% over skjermingsfradraget. Forenklet: innskudd i begynnelsen av året, jevn yield og kursvekst, samme skjermingsrente alle år, utbyttet reinvestert og ingen kurtasje.
        Tar du ut utbyttet underveis, er uttak opp til innskuddet skattefritt på ASK.
        Bare aksjer i selskaper hjemmehørende i EØS kan ligge på ASK. De må være børsnotert eller, fra 2027, handles på en markedsplass som Euronext Growth.${ikkeAsk ? ` ${ikkeAsk} av aksjene her kan ikke ligge på ASK i dag, blant annet de som er registrert på Bermuda.` : ''}
      </p>
    </div>`;
}

let _askKoblet = false;
function initAskMotVanlig() {
  if (!_askKoblet) {
    _askKoblet = true;
    const r = document.getElementById('ask-rente');
    if (r && !r.value) r.value = (SKJERMINGSRENTE * 100).toLocaleString('en-US', { maximumFractionDigits: 2 });
    ['ask-start', 'ask-arlig', 'ask-yield', 'ask-vekst', 'ask-aar', 'ask-rente']
      .forEach(id => document.getElementById(id)?.addEventListener('input', visAskMotVanlig));
  }
  visAskMotVanlig();
}

function beregnFire() {
  const maaned   = parseFloat(document.getElementById('fire-maaned')?.value) || 0;
  const yieldPct = parseFloat(document.getElementById('fire-yield')?.value)  || 5;
  const pf       = parseFloat(document.getElementById('fire-portefolje')?.value) || 0;
  const sparing  = parseFloat(document.getElementById('fire-sparing')?.value) || 0;
  const konto    = document.querySelector('input[name="fire-konto"]:checked')?.value || 'ask';

  // Aksjeutbytte beskattes 37,84 % (aksjonærmodellen) på BÅDE ASK og vanlig
  // konto — forskjellen er tidspunkt (ASK: ved uttak) og skjermingsfradrag,
  // ikke satsen. 22 % gjelder kun renteinntekter, aldri aksjeutbytte.
  const SKATT = konto === 'ingen' ? 0 : SKATTESATS;
  const yieldR = yieldPct / 100;

  // Brutto utbytte nødvendig per år = netto / (1 - skatt)
  const bruttoAar = (maaned * 12) / (1 - SKATT);
  const kapital   = SKATT === 0 ? (maaned * 12) / yieldR : bruttoAar / yieldR;

  // Antall år til FIRE med compound growth (yield reinvestert + sparing)
  // FV = PV*(1+r)^n + PMT*((1+r)^n - 1)/r >= kapital
  const PMT = sparing * 12;
  let ar = null;
  if (pf >= kapital) {
    ar = 0;
  } else if (PMT === 0 && pf === 0) {
    ar = null;
  } else {
    for (let n = 1; n <= 100; n++) {
      const fv = pf * Math.pow(1 + yieldR, n) + (PMT > 0 ? PMT * (Math.pow(1 + yieldR, n) - 1) / yieldR : 0);
      if (fv >= kapital) { ar = n; break; }
    }
  }

  const prosent = kapital > 0 ? Math.min(100, (pf / kapital) * 100) : 0;
  const fireAar = ar !== null ? new Date().getFullYear() + ar : null;

  // Oppdater DOM
  const fmt = v => v >= 1e6
    ? (v / 1e6).toLocaleString('nb', { maximumFractionDigits: 2 }) + ' mill. kr'
    : Math.round(v).toLocaleString('nb') + ' kr';

  document.getElementById('fire-ut-kapital').textContent = fmt(kapital);
  document.getElementById('fire-ut-brutto').textContent  = fmt(bruttoAar);
  document.getElementById('fire-ut-ar').textContent      = ar === null ? '> 100 år' : ar === 0 ? 'Allerede FIRE! 🎉' : ar + ' år';
  document.getElementById('fire-ut-prosent').textContent = fmtPst(prosent, 1);
  document.getElementById('fire-ut-bar').style.width     = prosent + '%';

  const tl = document.getElementById('fire-ut-tidslinje');
  if (ar !== null && ar > 0) {
    const halvveis = pf > 0 || PMT > 0
      ? (() => {
          for (let n = 1; n <= 100; n++) {
            const fv = pf * Math.pow(1 + yieldR, n) + (PMT > 0 ? PMT * (Math.pow(1 + yieldR, n) - 1) / yieldR : 0);
            if (fv >= kapital / 2) return n;
          }
          return null;
        })()
      : null;
    tl.innerHTML =
      (halvveis ? `<p>📍 Halvveis om ${halvveis} år (${new Date().getFullYear() + halvveis})</p>` : '') +
      `<p>🏁 FIRE-dato: ${fireAar}</p>` +
      `<p>💡 Netto månedlig utbytte ved FIRE: ${Math.round(maaned).toLocaleString('nb')} kr</p>`;
  } else if (ar === 0) {
    tl.innerHTML = '<p>🎉 Porteføljen din dekker allerede målet ditt!</p>';
  } else {
    tl.innerHTML = '<p>Fyll inn månedlig sparing eller nåværende portefølje for å beregne tid til FIRE.</p>';
  }
}

function initFire() {
  ['fire-maaned','fire-yield','fire-portefolje','fire-sparing'].forEach(id => {
    document.getElementById(id)?.addEventListener('input', beregnFire);
  });
  document.querySelectorAll('input[name="fire-konto"]').forEach(r => {
    r.addEventListener('change', beregnFire);
  });
  document.getElementById('fire-bruk-pf')?.addEventListener('click', brukPortefoljeDataFire);
  beregnFire();
}

// ── ARTIKLER ────────────────────────────────────────────────────────────────
// Én kilde til sannhet for artikkelmetadata. Driver både «Lær»-fanen under
// Verktøy og de sektorkontekstuelle lenkene nederst i aksjemodalen.
// Legger du til en ny artikkel: legg den øverst her (nyeste først), og sett
// `sektorer` hvis den er sektorspesifikk — da dukker den automatisk opp i
// modalen for alle aksjer i de sektorene.
const ARTIKLER = [
  {
    slug: '/artikler/euronext-growth-ask/',
    tittel: 'Euronext Growth på ASK fra 2027: dette endrer seg',
    ingress: 'Fra 2027 kan aksjer og egenkapitalbevis på Euronext Growth stå på aksjesparekonto. Det du allerede eier på vanlig konto, må selges og kjøpes på nytt. Her er kravene, aksjene det gjelder, og hva byttet koster.',
    meta: '22. desember 2026 · 6 min',
    tags: ['Skatt', 'ASK'],
    sektorer: [],
  },
  {
    slug: '/artikler/slik-vedtas-utbytte/',
    tittel: 'Utbytte i 2027: når selskapene foreslår, vedtar og betaler',
    ingress: 'I desember står neste års utbyttekalender nesten tom. Datoene kommer i bølger fra februar, når styrene legger fram forslagene sammen med årsrapportene. Her er veien fra forslag til vedtak og penger på konto, og hva «foreslått» betyr i kalenderen.',
    meta: '17. november 2026 · 10 min',
    tags: ['Guide', 'Kalender'],
    sektorer: [],
  },
  {
    slug: '/artikler/hva-er-direkteavkastning/',
    tittel: 'Hva er direkteavkastning? Slik regnes tallet, og hvorfor sidene viser ulike svar',
    ingress: 'Samme aksje kan ha tre ulike direkteavkastninger samme dag, avhengig av om tallet bygger på siste utbetaling, siste tolv måneder eller fjoråret. Slik regnes de, og slik ser du hvilket du ser på.',
    meta: '21. oktober 2026 · 11 min',
    tags: ['Guide', 'Nøkkeltall'],
    sektorer: ['Shipping', 'Energi'],
  },
  {
    slug: '/artikler/nedbetale-boliglan-eller-investere/',
    tittel: 'Nedbetale boliglånet eller investere? Slik regner du riktig',
    ingress: 'Etter rentefradrag og aksjeskatt er marginen typisk under ett prosentpoeng — og utbytteaksjer utenfor ASK kommer dårligst ut.',
    meta: '12. september 2026 · 12 min',
    tags: ['Guide', 'Skatt'],
    sektorer: [],
  },
  {
    slug: '/artikler/beste-utbytteaksjer-2026/',
    tittel: 'Beste utbytteaksjer 2026 — en gjennomgang av Oslo Børs',
    ingress: 'Fire av de ti høyeste direkteavkastningene deler ut mer enn de tjener, og bare to har betalt utbytte i over ti år.',
    meta: '30. august 2026 · 13 min',
    tags: ['Guide', 'Oslo Børs'],
    sektorer: [],
  },
  {
    slug: '/artikler/slik-leser-du-utbyttekalenderen/',
    tittel: 'Slik leser du utbyttekalenderen — planlegg kontantstrømmen din',
    ingress: 'De fleste som betaler utbytte hvert kvartal på Oslo Børs, er sykliske selskaper. Slik planlegger du etter kalenderen, og hva jevn kontantstrøm koster.',
    meta: '21. august 2026 · 9 min',
    tags: ['Guide', 'Kalender'],
    sektorer: ['Shipping', 'Energi', 'Energitjenester'],
  },
  {
    slug: '/artikler/hva-er-payout-ratio/',
    tittel: 'Hva er payout ratio, og hva forteller den deg om utbyttets bærekraft?',
    ingress: 'Rundt hver femte utbytteaksje deler ut mer enn selskapet tjener. Hva tallet måler, når det ikke sier noe, og hvorfor blankt ikke betyr lavt.',
    meta: '15. august 2026 · 8 min',
    tags: ['Guide', 'Nøkkeltall'],
    sektorer: [],
  },
  {
    slug: '/artikler/sparebanker-oslo-bors/',
    tittel: 'Sparebanker på Oslo Børs — hvorfor de gir stabile utbytter år etter år',
    ingress: 'Hva du eier når du kjøper en sparebank, hvorfor utbyttet holder seg år etter år, og hvorfor P/B-tallet ofte er feil.',
    meta: '8. august 2026 · 14 min',
    tags: ['Sektor', 'Guide'],
    sektorer: ['Finans'],
  },
  {
    slug: '/artikler/norske-shippingaksjer/',
    tittel: 'Norske shippingaksjer og utbytte — høy yield, syklisitet og risiko',
    ingress: 'Hva som driver den høye yielden, hvorfor den svinger, og hva du bør analysere før du investerer.',
    meta: '6. juni 2026 · 13 min',
    tags: ['Sektor'],
    sektorer: ['Shipping'],
  },
  {
    slug: '/artikler/reinvestering-av-utbytte/',
    tittel: 'Reinvestering av utbytte — rentes-rente-effekten over 20 år',
    ingress: 'Hva skjer med porteføljen når du reinvesterer i stedet for å ta ut? Tabeller over 5, 10, 15 og 20 år.',
    meta: '24. mai 2026 · 10 min',
    tags: ['Strategi'],
    sektorer: [],
  },
  {
    slug: '/artikler/utbytteportefolje-sektorvekting/',
    tittel: 'Slik bygger du en utbytteportefølje — sektorvekting og rebalansering',
    ingress: 'Hvilke sektorer passer i en utbytteportefølje, hvordan setter du målvekter og rebalanserer disiplinert.',
    meta: '8. mai 2026 · 11 min',
    tags: ['Strategi', 'Guide'],
    sektorer: [],
  },
  {
    slug: '/artikler/aksjesparekonto-ask/',
    tittel: 'Aksjesparekonto (ASK) for utbytteinvestorer — komplett guide',
    ingress: 'Hva skjer med utbyttet i ASK, hvilke aksjer er tillatt, og når lønner ASK seg fremfor vanlig VPS-konto.',
    meta: '3. mai 2026 · 13 min',
    tags: ['Skatt', 'Guide'],
    sektorer: [],
  },
  {
    slug: '/artikler/utbytte-og-skatt/',
    tittel: 'Utbytte og skatt i Norge — 37,84 %, skjermingsfradrag og ASK',
    ingress: 'Effektiv skattesats, skjermingsfradraget, ASK vs. VPS og kildeskatt på utenlandske aksjer.',
    meta: '23. april 2026 · 13 min',
    tags: ['Skatt', 'Guide'],
    sektorer: [],
  },
  {
    slug: '/artikler/hva-er-ex-dato/',
    tittel: 'Hva er ex-dato? Siste kjøpsdag, kursfall og T+2',
    ingress: 'Hva ex-dato betyr, T+2 oppgjør på Oslo Børs, kursfallet på ex-dag, skatteregler og vanlige feil.',
    meta: '19. april 2026 · 8 min',
    tags: ['Guide', 'Grunnleggende'],
    sektorer: [],
  },
];

// Finner artikler som er relevante for en gitt sektor (brukt i aksjemodalen).
function artiklerForSektor(sektor) {
  if (!sektor) return [];
  return ARTIKLER.filter(a => a.sektorer.includes(sektor));
}

function visLaerListe() {
  const el = document.getElementById('laer-liste');
  if (!el || el.dataset.rendret === '1') return;   // statisk liste — rendres én gang
  el.innerHTML = ARTIKLER.map(a => `
    <a href="${escHtml(a.slug)}" target="_blank" rel="noopener"
       class="block bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4 shadow-sm hover:border-brand-400 dark:hover:border-brand-600 transition-colors group">
      <div class="flex items-start justify-between gap-3">
        <div class="flex-1 min-w-0">
          <div class="flex flex-wrap gap-1.5 mb-1.5">
            ${a.tags.map(t => `<span class="text-[10px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400">${escHtml(t)}</span>`).join('')}
          </div>
          <h3 class="font-semibold text-sm leading-snug group-hover:text-brand-600 dark:group-hover:text-brand-400 transition-colors">${escHtml(a.tittel)}</h3>
          <p class="text-xs text-gray-500 dark:text-gray-400 leading-relaxed mt-1">${escHtml(a.ingress)}</p>
          <p class="text-[11px] text-gray-400 dark:text-gray-600 mt-1.5">${escHtml(a.meta)}</p>
        </div>
        <svg class="w-4 h-4 text-gray-300 dark:text-gray-700 group-hover:text-brand-500 transition-colors shrink-0 mt-1" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
      </div>
    </a>`).join('');
  el.dataset.rendret = '1';
}

function initVerktoySubTabs() {
  const nav = document.getElementById('verktoy-sub-nav');
  if (!nav) return;

  initFire();

  // Nullstill rebalanserings-mål
  document.getElementById('rebal-nullstill')?.addEventListener('click', () => {
    if (typeof lagreRebalanseringsmaal === 'function') lagreRebalanseringsmaal({});
    const beholdning = window._pfSisteData?.beholdning || [];
    if (typeof visRebalansering === 'function') visRebalansering(beholdning);
  });

  nav.addEventListener('click', e => {
    const btn = e.target.closest('[data-verktoy-subtab]');
    if (!btn) return;
    nav.querySelectorAll('[data-verktoy-subtab]').forEach(b => b.classList.toggle('active', b === btn));
    const subtab = btn.dataset.verktoySubtab;
    document.getElementById('verktoy-subtab-kalkulator').classList.toggle('hidden', subtab !== 'kalkulator');
    document.getElementById('verktoy-subtab-annonsert').classList.toggle('hidden', subtab !== 'annonsert');
    document.getElementById('verktoy-subtab-rebalansering').classList.toggle('hidden', subtab !== 'rebalansering');
    document.getElementById('verktoy-subtab-laer').classList.toggle('hidden', subtab !== 'laer');
    if (subtab === 'rebalansering' && typeof visRebalansering === 'function') {
      visRebalansering(window._pfSisteData?.beholdning || []);
    }
    if (subtab === 'annonsert') initAnnonsertKalkulator();
    if (subtab === 'laer') visLaerListe();
  });

  // KALKULATOR-UNDERMENY: Utbyttekalkulator, Huslån og FIRE deler én fane
  // (se app/index.html) i stedet for hver sin egen verktoy-subtab.
  // Annonsert utbytte har egen sub-tab, se listeneren over.
  const kalkNav = document.getElementById('kalk-sub-nav');
  kalkNav?.addEventListener('click', e => {
    const btn = e.target.closest('[data-kalk-tab]');
    if (!btn) return;
    kalkNav.querySelectorAll('[data-kalk-tab]').forEach(b => b.classList.toggle('active', b === btn));
    const kalkTab = btn.dataset.kalkTab;
    kalkNav.querySelectorAll('[data-kalk-tab]').forEach(b => {
      document.getElementById('kalk-tab-' + b.dataset.kalkTab)?.classList.toggle('hidden', b !== btn);
    });
    if (kalkTab === 'skatt' && typeof visUtbytteskatt === 'function') visUtbytteskatt();
    if (kalkTab === 'aar' && typeof visUtbytteaaret === 'function') visUtbytteaaret();
    if (kalkTab === 'ask') initAskMotVanlig();
    if (kalkTab === 'fire') beregnFire();
    if (kalkTab === 'hvis') initHvisKjopt();
  });
}

function oppdaterInvestorChips() {
  document.querySelectorAll('[data-mal-filter]').forEach(btn => {
    const aktiv = btn.dataset.malFilter === aktivMalFilter;
    btn.classList.toggle('chip-aktiv', aktiv);
  });
  document.querySelectorAll('[data-risiko-filter]').forEach(btn => {
    const aktiv = btn.dataset.risikoFilter === aktivRisikoFilter;
    btn.classList.toggle('chip-aktiv', aktiv);
  });
}

function _debounce(fn, ms) {
  var t;
  return function() { clearTimeout(t); t = setTimeout(fn, ms); };
}

function initFilter() {
  document.getElementById('sok').addEventListener('input', _debounce(function() {
    if (aktivTab === 'kalender') visKalender();
    else if (aktivTab === 'portfolio') visPortefolje();
    else visOversikt();
  }, 250));
  ['filter-sektor', 'filter-frekvens', 'filter-yield'].forEach(id => {
    document.getElementById(id).addEventListener('input', visOversikt);
  });
  document.getElementById('reset-filter').addEventListener('click', () => {
    document.getElementById('sok').value = '';
    document.getElementById('filter-sektor').value = '';
    document.getElementById('filter-frekvens').value = '';
    document.getElementById('filter-yield').value = '';
    document.getElementById('filter-liste').value = '';
    visKunFavoritter = false;
    aktivListeFilter = '';
    aktivMalFilter = '';
    aktivRisikoFilter = '';
    oppdaterFavBtn();
    oppdaterInvestorChips();
    visOversikt();
  });

  document.getElementById('filter-veksle')?.addEventListener('click', e => {
    const bar = document.getElementById('filter-bar');
    const apen = bar.classList.toggle('filtre-apne');
    e.currentTarget.setAttribute('aria-expanded', apen ? 'true' : 'false');
  });

  document.getElementById('filter-fav').addEventListener('click', () => {
    visKunFavoritter = !visKunFavoritter;
    oppdaterFavBtn();
    visOversikt();
  });

  document.getElementById('filter-liste').addEventListener('change', e => {
    aktivListeFilter = e.target.value;
    visOversikt();
  });

  document.getElementById('filter-bar')?.addEventListener('click', e => {
    const malBtn = e.target.closest('[data-mal-filter]');
    if (malBtn) {
      const val = malBtn.dataset.malFilter;
      aktivMalFilter = aktivMalFilter === val ? '' : val;
      oppdaterInvestorChips();
      visOversikt();
      return;
    }
    const risikoBtn = e.target.closest('[data-risiko-filter]');
    if (risikoBtn) {
      const val = risikoBtn.dataset.risikoFilter;
      aktivRisikoFilter = aktivRisikoFilter === val ? '' : val;
      oppdaterInvestorChips();
      visOversikt();
    }
  });

  // Kolonnesortering (desktop)
  document.querySelectorAll('th.sortable').forEach(th => {
    th.addEventListener('click', () => {
      const kol = th.dataset.col;
      sortering.retning = sortering.kol === kol && sortering.retning === 'desc' ? 'asc' : 'desc';
      sortering.kol = kol;
      localStorage.setItem('sortering', JSON.stringify(sortering));
      visOversikt();
    });
  });

  // Mobilsortering
  document.getElementById('mobil-sort').addEventListener('change', e => {
    const val = e.target.value;
    const lastUs = val.lastIndexOf('_');
    sortering.kol = val.slice(0, lastUs);
    sortering.retning = val.slice(lastUs + 1);
    localStorage.setItem('sortering', JSON.stringify(sortering));
    visOversikt();
  });

  // Paginering
  document.getElementById('paginering-kontroller')?.addEventListener('click', e => {
    const perBtn = e.target.closest('[data-per-side]');
    if (perBtn) {
      paginering.perSide = parseInt(perBtn.dataset.perSide, 10);
      paginering.side = 1;
      localStorage.setItem('paginering-per-side', paginering.perSide);
      visOversikt(true);
      return;
    }
    const sideBtn = e.target.closest('[data-side]');
    if (sideBtn && !sideBtn.disabled) {
      paginering.side = parseInt(sideBtn.dataset.side, 10);
      visOversikt(true);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  });
}


function oppdaterFavBtn() {
  const btn = document.getElementById('filter-fav');
  if (!btn) return;
  const antall = hentFav().size;
  // Samme strek-SVG som stjernene i listen, ikke ☆ og ★ fra skrifttypen.
  const ikon = fylt => `<svg class="w-4 h-4 shrink-0 ${fylt ? 'text-amber-500' : ''}" aria-hidden="true" fill="${fylt ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"/></svg>`;
  btn.setAttribute('aria-pressed', visKunFavoritter ? 'true' : 'false');
  if (visKunFavoritter) {
    btn.className = 'filter-input text-sm font-medium inline-flex items-center justify-center gap-1.5 bg-amber-50 dark:bg-amber-900/30 text-gray-900 dark:text-gray-100 border-amber-300 dark:border-amber-700';
    btn.innerHTML = `${ikon(true)}<span>Favoritter (${antall})</span>`;
  } else {
    btn.className = 'filter-input text-sm inline-flex items-center justify-center gap-1.5 text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors';
    btn.innerHTML = `${ikon(false)}<span>${antall > 0 ? `Favoritter (${antall})` : 'Favoritter'}</span>`;
  }
}


function byggListeFilter() {
  const sel = document.getElementById('filter-liste');
  if (!sel) return;
  const pfAntall = Object.keys(hentPF()).length;
  const lister = hentWatchlister();
  sel.innerHTML = '<option value="">Alle lister</option>';
  if (pfAntall > 0) {
    const o = document.createElement('option');
    o.value = 'pf'; o.textContent = `Portefølje (${pfAntall})`;
    sel.appendChild(o);
  }
  lister.forEach(w => {
    const o = document.createElement('option');
    o.value = `wl:${w.id}`; o.textContent = `${w.navn} (${(w.tickers||[]).length})`;
    sel.appendChild(o);
  });
  sel.value = aktivListeFilter;
}

const _DEFENSIVE_SEKTORER = new Set(['Finans', 'Eiendom', 'Helse', 'Forsyning', 'Telekommunikasjon', 'Dagligvarer']);
const _SYKLISKE_SEKTORER  = new Set(['Energi', 'Shipping', 'Sjømat', 'Materialer', 'Industri']);

// Den sammenhengende rekken av år med utbytte — speiler utbytterekke() i
// scripts/utvid_beskrivelser.py. `ar_med_utbytte` er et *antall* år med
// utbytte noensinne; DNB fikk «21 år på rad» uten utbytte i 2009 og 2020.
// null når utbytteaar mangler — da skal ingen «på rad»-påstand skrives.
function utbytteRekke(a, iDag) {
  if (!a || !Array.isArray(a.utbytteaar)) return null;
  const sett = new Set(a.utbytteaar.map(Number));
  const iAar = (iDag || new Date()).getFullYear();
  let y = sett.has(iAar) ? iAar : iAar - 1;
  let rad = 0;
  while (sett.has(y)) { rad++; y--; }
  return {
    rad,
    fra: rad ? y + 1 : null,
    siste: sett.size ? Math.max(...sett) : null,
    totalt: sett.size,
    brutt: sett.size > rad,
  };
}

// Generalforsamlingsdatoen når utbyttet ennå ikke er vedtatt — speiler
// ex_forbehold_gjelder() i fetch_stocks.py. Sjekkes mot dagens dato, så et
// gammelt felt aldri henger igjen etter generalforsamlingen.
function exForbeholdGjelder(a, iDag) {
  const g = a && a.ex_forbehold;
  if (!g || !a.ex_dato) return null;
  const idag = lokalIsoDato(iDag || new Date());
  if (a.ex_dato < idag) return null;
  if (g !== 'ukjent' && g < idag) return null;
  return g;
}

// For merker og poeng: rekken når vi kjenner den, ellers antallet.
function stabileAr(a) {
  const r = utbytteRekke(a);
  return r ? r.rad : (a.ar_med_utbytte || 0);
}

// Speiler utbyttekutt() i fetch_stocks.py: et helt år under 85 % av året
// før. Inneværende år er hittil i år og tas aldri med (tallkontrollen
// 2026-10-19: «Stabil inntekt» og «Lav risiko» sto ved «kuttet før»).
const KUTT_ANDEL = 0.85;

// Særutbytte kontrollert mot børsmeldingen (saerutbytte i aksjer.json, fra
// tickers.json). Speiler saerutbytte_per_ar(), ordinaer_per_ar() og
// ordinaer_historikk() i fetch_stocks.py (tallkontrollen 2026-10-26: VEND).
function saerutbyttePerAr(a) {
  const ut = {};
  for (const s of (a && a.saerutbytte) || []) {
    const ar = Number(String(s.ex_dato || '').slice(0, 4));
    if (ar && s.belop > 0) ut[ar] = (ut[ar] || 0) + s.belop;
  }
  return ut;
}
function ordinaerPerAr(a) {
  const saer = saerutbyttePerAr(a);
  const ut = {};
  for (const [k, v] of Object.entries((a && a.utbytte_per_ar) || {})) {
    ut[k] = Math.max((Number(v) || 0) - (saer[Number(k)] || 0), 0);
  }
  return ut;
}
function ordinaerHistorikk(a) {
  const saer = saerutbyttePerAr(a);
  return ((a && a.historiske_utbytter) || []).map(h => (saer[h.ar] && h.utbytte
    ? { ...h, utbytte: Math.max(h.utbytte - saer[h.ar], 0) } : h));
}
// (år, kroner) for en årlig betaler som har betalt årets utbytte. Speiler
// aarets_arsutbytte() (TINDE 9,00 → 4,90 i 2026).
function aaretsArsutbytte(a, iDag) {
  if (!a || a.frekvens !== 'Årlig') return null;
  const dag = iDag || new Date();
  const iaar = dag.getFullYear();
  const ex = String(a.ex_dato || '');
  if (ex.slice(0, 4) === String(iaar) && ex >= lokalIsoDato(dag)) return null;
  const rad = ordinaerHistorikk(a).find(h => h.ar === iaar);
  return rad && rad.utbytte > 0 ? [iaar, rad.utbytte] : null;
}
function aaretsNedgang(a, iDag, grense = 0.95) {
  const aarets = aaretsArsutbytte(a, iDag);
  if (!aarets) return null;
  const fjor = Number(ordinaerPerAr(a)[String(aarets[0] - 1)]) || 0;
  return fjor > 0 && aarets[1] < grense * fjor ? [aarets[0], aarets[1], aarets[0] - 1, fjor] : null;
}

function utbytteKutt(a, iDag) {
  const iaar = (iDag || new Date()).getFullYear();
  const hele = ordinaerHistorikk(a)
    .filter(h => h.ar && h.ar < iaar && h.utbytte)
    .sort((x, y) => x.ar - y.ar);
  // Årets utbytte hos en årlig betaler som har betalt, er ikke «hittil»
  // (JIN, SKUE, tallkontrollen 2026-12-21). Speiler _hele_og_aarets().
  const aarets = aaretsArsutbytte(a, iDag);
  if (aarets) hele.push({ ar: aarets[0], utbytte: aarets[1] });
  const kutt = [];
  for (let i = 1; i < hele.length; i++) {
    // Bare år rett etter hverandre; et hull kan være Yahoos (ENTR, ELK, tallkontrollen 2026-12-07).
    if (hele[i].ar - hele[i - 1].ar === 1 && hele[i].utbytte < hele[i - 1].utbytte * KUTT_ANDEL) kutt.push([hele[i - 1], hele[i]]);
  }
  return kutt;
}

function beregnRisiko(a) {
  let poeng = 0;
  if (_SYKLISKE_SEKTORER.has(a.sektor)) poeng += 2;
  else if (!_DEFENSIVE_SEKTORER.has(a.sektor)) poeng += 1;
  const ar = stabileAr(a);
  if (ar < 3) poeng += 2;
  else if (ar < 7) poeng += 1;
  const payout = a.payout_ratio || 0;
  if (payout > 90) poeng += 2;
  else if (payout > 75) poeng += 1;
  else if (payout > 0 && payout < 50) poeng -= 1;
  if (a.ask_egnet === false) poeng += 1;   // null er «uavklart», ikke «nei»
  const mv = a.markedsverdi || 0;
  if (mv > 0 && mv < 1e9) poeng += 1;
  else if (mv > 10e9) poeng -= 1;
  if ((a.utbytte_yield || 0) > 12) poeng += 1;
  // Et kutt mellom to hele år løfter aksjen til minst moderat (2026-10-19).
  if (poeng <= 1 && !utbytteKutt(a).length && !aaretsNedgang(a, null, KUTT_ANDEL)) return 'lav';
  if (poeng <= 3) return 'moderat';
  return 'hoy';
}

// Speiler vekst_fra_topp() i fetch_stocks.py. Femårsveksten måler fra første
// til siste hele år; EQNR fikk «Utbyttevekst» og «dobles på ca. 2 år» fra et
// bunnår i 2021 mens utbyttet hadde falt fra 35,64 kr (2023) til 19,16 kr
// (2025). Første år regnes ikke som topp: det er startpunktet.
const VEKST_TOPP_ANDEL = 0.9;
// Over denne årlige veksten skrives ingen doblingstid (VEKST_FRAMSKRIV_MAKS i fetch_stocks.py).
const VEKST_FRAMSKRIV_MAKS = 25;

function vekstFraTopp(a, iDag) {
  const ar = Object.entries(ordinaerPerAr(a))
    .map(([k, v]) => [Number(k), Number(v) || 0])
    .filter(([k]) => Number.isFinite(k))
    .sort((x, y) => x[0] - y[0]);
  const hele = ar.slice();
  const aarets = aaretsArsutbytte(a, iDag);
  if (aarets && ar.length && aarets[0] > ar[ar.length - 1][0]) ar.push(aarets);
  if (ar.length < 3) return null;
  const [sisteAr, siste] = ar[ar.length - 1];
  const [toppAr, topp] = ar.slice(1).reduce((m, x) => (x[1] > m[1] ? x : m));
  if (topp <= 0) return null;
  // Siste hele år teller også: EPR (tallkontrollen 2026-12-07).
  if (hele.length >= 3) {
    const [hToppAr, hTopp] = hele.slice(1).reduce((m, x) => (x[1] > m[1] ? x : m));
    const [hSisteAr, hSiste] = hele[hele.length - 1];
    if (hSiste < VEKST_TOPP_ANDEL * hTopp) return { toppAr: hToppAr, topp: hTopp, sisteAr: hSisteAr, siste: hSiste };
  }
  if (siste >= VEKST_TOPP_ANDEL * topp) return null;
  return { toppAr, topp, sisteAr, siste };
}

// Speiler HENDELSE_TITTEL / HENDELSE_UTEN_MAL i fetch_stocks.py. Teksten
// skrives for hånd i tickers.json fra børsmeldingen (tallkontrollen 2026-10-19:
// STST lovet «jevn kontantstrøm» etter at styret hadde vedtatt å selge flåten).
const HENDELSE_TITTEL = {
  oppkjop: 'Selskapet er i ferd med å bli kjøpt opp',
  fusjon: 'Selskapet skal slås sammen med et annet',
  mulig_fusjon: 'Mulig sammenslåing',
  avvikling: 'Virksomheten skal avvikles',
  bytte_av_marked: 'Aksjen skal flytte til Euronext Growth',
  bytte_av_hjemland: 'Selskapet flytter til et annet land',
  fusjon_overtar: 'Selskapet skal overta et annet ved fusjon',
  utbytte_pause: 'Selskapet har satt utdelingene på pause',
  utdeling_i_aksjer: 'Utbyttet betales i aksjer i et annet selskap',
};
const HENDELSE_UTEN_MAL = new Set(['oppkjop', 'fusjon', 'avvikling', 'utbytte_pause']);

function gyldigHendelse(h) {
  return !!(h && typeof h === 'object' && HENDELSE_TITTEL[h.type]
    && typeof h.tekst === 'string' && h.tekst.trim());
}

function hendelseUtenMal(a) {
  return !!(a && gyldigHendelse(a.hendelse) && HENDELSE_UTEN_MAL.has(a.hendelse.type));
}

// Speiler utdelinger_paa_pause() i fetch_stocks.py (eierens valg 30.11.2026):
// på pause er det ingen «Passer for» og ingen tolkning av payout, siden ingen
// av dem har et løpende utbytte å handle om. ENH (mulig_fusjon) beholdt ellers
// «utbyttet kommer fire ganger i året».
function utdelingerPaaPause(a) {
  return !!(a && a.arsrate_kilde === 'pause');
}

// Speiler vekst_5ar_vist() i fetch_stocks.py (eierens valg 08.12.2026): når
// utbyttet er stoppet, på pause eller bare var engangsutbytte, vises ikke
// femårsveksten, og den gir ikke målet «Utbyttevekst» eller plass i
// topplisten. ELK viste +18,9 % og REACH +29,5 % med 0,00 kr i årsrate.
const UTEN_LOPENDE_UTBYTTE = ['stoppet', 'pause', 'kun_engangs'];
function vekst5arVist(a) {
  if (!a || UTEN_LOPENDE_UTBYTTE.includes(a.arsrate_kilde)) return 0;
  return a.utbytte_vekst_5ar || 0;
}

// «+18,9 %» eller «—». Null eller manglende vekst gir også «—».
function vekstTekst(a, etter) {
  const v = vekst5arVist(a);
  return v ? (v > 0 ? '+' : '') + fmtPst(v, 1) + (etter || '') : '—';
}

// Speiler uten_utbyttebevis() i fetch_stocks.py: ingen historikk, ingen år med
// utbytte, ingen yield og ingen årsrate. «Uregelmessig» er bare
// standardverdien når utbytteserien er tom, og sto som etikett på seks aksjer
// som aldri har betalt (KMAR, BWE, CDLR, ISLAX, AFISH, ACR; tallkontrollen
// 30.11.2026). Da vises ingen frekvens.
function utenUtbyttebevis(a) {
  return !a || !((a.historiske_utbytter || []).length || a.ar_med_utbytte
    || a.utbytte_yield || a.utbytte_per_aksje);
}

function frekvensTekst(a) {
  return utenUtbyttebevis(a) ? '—' : (a.frekvens || '—');
}

function frekvensBadge(a) {
  return utenUtbyttebevis(a) || !a.frekvens ? '' : `<span class="frekvens-badge">${escHtml(a.frekvens)}</span>`;
}

// Speiler i_rangering() i fetch_stocks.py. BlueNord toppet «Høyeste yield»
// med 28,53 % etter å ha sagt at det ikke vedtar flere utbytter før fusjonen
// (30.10.2026). Aksjen står fortsatt i den fullstendige lista, med merke.
// Også en aksje med `utenfor_rangering`: utdelingene er salgsproveny (Akastor,
// 48,86 %, 22.11.2026). Tallet står på aksjesiden, men ikke i en toppliste.
function iRangering(a) {
  return !hendelseUtenMal(a) && !(a && a.utenfor_rangering);
}

// Speiler sektor_snitt_yield() i fetch_stocks.py: snittet blant aksjene som
// betaler utbytte, uten aksjer på vei ut. Sektorsiden og appen viste ulike tall.
function sektorSnittYield(aksjer) {
  const y = (aksjer || []).filter(a => a.utbytte_yield > 0 && iRangering(a)).map(a => a.utbytte_yield);
  return y.length ? y.reduce((s, v) => s + v, 0) / y.length : 0;
}

function hoyestYield(aksjer) {
  return (aksjer || []).filter(a => a.utbytte_yield > 0 && iRangering(a))
    .sort((a, b) => b.utbytte_yield - a.utbytte_yield)[0] || null;
}

// Kort merke i lista og tabellen. Uten det så leseren STST med 12,5 % yield
// uten å vite at flåten skal selges, og ZAL uten å vite at aksjen avnoteres.
const HENDELSE_KORT = {
  oppkjop: 'oppkjøp',
  fusjon: 'fusjon',
  mulig_fusjon: 'mulig fusjon',
  avvikling: 'avvikles',
  bytte_av_marked: 'flytter til Growth',
  bytte_av_hjemland: 'bytter hjemland',
  fusjon_overtar: 'overtar ved fusjon',
  utbytte_pause: 'utdeling på pause',
  utdeling_i_aksjer: 'utbytte i aksjer',
};
function hendelseMerke(a) {
  const h = a && a.hendelse;
  if (!gyldigHendelse(h)) return '';
  return `<span class="text-amber-700 dark:text-amber-400 font-medium whitespace-nowrap" title="${escHtml(HENDELSE_TITTEL[h.type])}">${HENDELSE_KORT[h.type]}</span>`;
}

// Kortet «Høyeste yield» for egne aksjer. Samme regel som ellers i appen
// (hoyestYield): en aksje på vei ut topper ikke, STST sto der med 11,46 %
// mens flåten selges (24.12.2026). Er det bare slike aksjer i porteføljen,
// sier teksten hvorfor det ikke står noe tall.
function hoyestYieldKort(mine) {
  const a = hoyestYield(mine);
  if (a) return { verdi: fmtPst(a.utbytte_yield, 2), tekst: `${a.ticker} · ${a.navn}` };
  const utenfor = mine.filter(x => x.utbytte_yield > 0)
    .map(x => `${x.ticker}: ${hendelseUtenMal(x) ? HENDELSE_KORT[x.hendelse.type] : 'utdeling fra salg'}`);
  return { verdi: '—', tekst: utenfor.join(', ') || (mine.length ? 'Ingen med utbytte nå' : 'Legg til aksjer') };
}

// «Beste yield» i Porteføljeprofil. Samme aksje som kortet over, så de to
// stedene ikke viser hver sin (24.12.2026).
function besteYieldTekst(mine) {
  const a = hoyestYield(mine);
  return a ? `${a.ticker} — ${fmtPst(a.utbytte_yield, 2)}` : hoyestYieldKort(mine).tekst;
}

// Gamle tall for én aksje (tallUtdatert() i app.js). Merket i lista og
// boksen i modalen sier fra; uten dem så en rad datajobben ikke fikk hentet
// like fersk ut som resten.
function _utdatertDato(a) {
  if (typeof tallUtdatert !== 'function') return '';
  const ref = typeof aksjerSistOppdatert !== 'undefined' ? aksjerSistOppdatert : '';
  return tallUtdatert(a, ref);
}

function utdatertMerke(a) {
  const d = _utdatertDato(a);
  if (!d) return '';
  return `<span class="text-xs text-amber-700 dark:text-amber-400 font-medium whitespace-nowrap" title="Tallene er sist hentet ${escHtml(formaterDato(d))}">gamle tall</span>`;
}

function modalUtdatert(a) {
  const d = _utdatertDato(a);
  if (!d) return '';
  return `<div class="rounded-lg border-l-4 border-amber-500 bg-amber-50 dark:bg-amber-950/30 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">Tallene for denne aksjen er ikke oppdatert</p>
      <p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">Vi har ikke fått hentet nye tall for ${escHtml(a.navn || a.ticker)} siden ${escHtml(formaterDato(d)).replace(/ /g, '\u00a0')}. Utbytte, direkteavkastning og nøkkeltall er fra den dagen og kan være utdatert. Kursen kan være nyere, fordi den hentes for seg.</p>
    </div>`;
}

function modalHendelse(a) {
  const h = a && a.hendelse;
  if (!gyldigHendelse(h)) return '';
  const kilde = [];
  if (/^\d{4}-\d{2}-\d{2}$/.test(String(h.dato || ''))) kilde.push(`meldt ${formaterDato(h.dato)}`);
  if (/^\d+$/.test(String(h.melding || ''))) {
    kilde.push(`<a href="https://newsweb.oslobors.no/message/${h.melding}" target="_blank" rel="noopener" class="underline">børsmeldingen</a>`);
  }
  return `<div class="rounded-lg border-l-4 border-amber-500 bg-amber-50 dark:bg-amber-950/30 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">${HENDELSE_TITTEL[h.type]}</p>
      <p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">${escHtml(h.tekst.trim())}</p>
      ${kilde.length ? `<p class="text-xs text-gray-500 dark:text-gray-400 mt-1">Kilde: ${kilde.join(', ')}.</p>` : ''}
    </div>`;
}

function beregnMal(a) {
  const mål = [];
  if (hendelseUtenMal(a) || utdelingerPaaPause(a)) return mål;
  if (_DEFENSIVE_SEKTORER.has(a.sektor) && stabileAr(a) >= 7 && (a.payout_ratio || 0) < 80 && (a.payout_ratio || 0) > 0
      && !utbytteKutt(a).length && !aaretsNedgang(a, null, KUTT_ANDEL)) {
    mål.push('stabil');
  }
  if (vekst5arVist(a) > 3 && !vekstFraTopp(a)) mål.push('vekst');
  if ((a.utbytte_yield || 0) >= 6 && !a.utenfor_rangering) mål.push('hoy_yield');
  if (a.frekvens === 'Kvartalsvis' || a.frekvens === 'Månedlig') mål.push('kvartalsvis');
  return mål;
}

// «5-årssnitt», eller «3-årssnitt» når snittet bygger på færre hele år.
// Speiler snitt_navn() i fetch_stocks.py; snitt_yield_ar settes av
// sett_snitt_felter() (tallkontrollen 2026-10-12).
function snittNavn(a) {
  const ar = a && a.snitt_yield_ar;
  return ar && ar >= 3 && ar < 5 ? `${ar}-årssnitt` : '5-årssnitt';
}

function forklarRisiko(a) {
  const punkter = [];
  const sektor = a.sektor || '';
  const ar     = a.ar_med_utbytte || 0;
  const payout = a.payout_ratio   || 0;
  const mv     = a.markedsverdi   || 0;
  const yield_ = a.utbytte_yield  || 0;

  if (_SYKLISKE_SEKTORER.has(sektor))
    punkter.push(`Syklisk sektor (${sektor}) — utbytte svinger med konjunkturer`);
  else if (!_DEFENSIVE_SEKTORER.has(sektor))
    punkter.push(`Sektor (${sektor}) har en viss konjunktureksponering`);
  else
    punkter.push(`Defensiv sektor (${sektor}) — relativt stabile inntekter`);

  // Samme regel som aksjesiden: et brudd nevnes uansett hvor lang den
  // nåværende rekken er, og lengden bygger på rekken, ikke antallet år. SOGN
  // fikk «Lang utbyttehistorikk (17 år)» med 8 år på rad (2026-10-12).
  const rekke = utbytteRekke(a);
  const lengde = rekke ? rekke.rad : ar;
  if (rekke && rekke.brutt) {
    punkter.push(`Utbytte i ${rekke.totalt} år, men med brudd — ` + (rekke.rad === 0
      ? `ingen utbytte siden ${rekke.siste}` : `sammenhengende siden ${rekke.fra}`));
  }
  else if (lengde === 0) punkter.push('Ingen registrert utbyttehistorikk');
  else if (lengde < 3)  punkter.push(`Kort utbyttehistorikk (${lengde} år) — begrenset dokumentasjon`);
  else if (lengde < 7)  punkter.push(`Moderat utbyttehistorikk (${lengde} år)`);
  else                  punkter.push(`Lang utbyttehistorikk (${lengde} år på rad)`);

  const kutt = utbytteKutt(a);
  if (kutt.length) {
    // WEST: «satt ned før, sist i 2023» over 0,00 kr for 2024 og 2025.
    const sistKutt = kutt[kutt.length - 1][1].ar;
    const iaar = new Date().getFullYear();
    const pauser = Object.entries(a.utbytte_per_ar || {})
      .map(([k, v]) => [Number(k), Number(v) || 0])
      .filter(([y, v]) => y > sistKutt && y < iaar && v <= 0).map(([y]) => y).sort();
    const liste = pauser.length > 1 ? pauser.slice(0, -1).join(', ') + ' og ' + pauser[pauser.length - 1] : String(pauser[0] || '');
    punkter.push(`Utbyttet er satt ned før, sist i ${sistKutt}` + (pauser.length ? `, og for ${liste} har vi ikke registrert noe utbytte` : ''));
  }

  if (utdelingerPaaPause(a)) { /* HSPG: ingen buffer å tolke uten utbytte */ }
  else if (payout > 90)  punkter.push(`Svært høy payout ratio (${fmtPst(payout, 0)}) — lite buffer ved inntjeningsfall`);
  else if (payout > 75)  punkter.push(`Høy payout ratio (${fmtPst(payout, 0)}) — begrenset reinvesteringsevne`);
  else if (payout > 0 && payout < 50) punkter.push(`Sunn payout ratio (${fmtPst(payout, 0)}) — god buffer`);

  if (mv > 0 && mv < 1e9)  punkter.push(`Lav markedsverdi (${(mv/1e9).toFixed(1).replace('.', ',')} mrd NOK) — økt kursvolatilitet`);
  else if (mv > 10e9)       punkter.push(`Stor markedsverdi (${(mv/1e9).toFixed(0).replace('.', ',')} mrd NOK) — likvid og stabil`);

  if (yield_ > 12 && !a.utenfor_rangering) punkter.push(`Svært høy yield (${fmtPst(yield_, 1)}) — kan indikere markedsskepsis til bærekraft`);

  const askSt = askStatus(a);
  if (askSt === 'utenfor_eos') punkter.push(`Registrert utenfor EØS (${escHtml(a.inkorporeringsland || '')}) — kan ikke holdes i ASK`);
  else if (askSt === 'growth') punkter.push('Handles på Euronext Growth og kan først holdes i ASK fra 1. januar 2027');

  return punkter;
}

function forklarMal(a) {
  const forklaringer = [];
  const ar     = a.ar_med_utbytte || 0;
  const payout = a.payout_ratio   || 0;
  const vekst  = vekst5arVist(a);
  const yield_ = a.utbytte_yield  || 0;
  const mal    = beregnMal(a);

  if (mal.includes('stabil'))
    forklaringer.push({ mal: 'Stabil inntekt',
      tekst: `Passer investorer som vil ha forutsigbar utbytteinntekt uten store overraskelser. `
           + (utbytteRekke(a)
               ? `${utbytteRekke(a).rad} år med sammenhengende utbetaling i defensiv sektor gir god synlighet fremover.`
               : 'Lang utbyttehistorikk i defensiv sektor gir god synlighet fremover.') });

  if (mal.includes('vekst')) {
    // Doblingstiden er en framskriving og står derfor som en betingelse. Over
    // VEKST_FRAMSKRIV_MAKS regnes den ikke ut (SUBC «dobles på ca. 1 år»).
    const doblingsar = vekst > 0 && vekst <= VEKST_FRAMSKRIV_MAKS ? Math.round(70 / vekst) : null;
    const v = vekst.toFixed(1).replace('.', ',');
    forklaringer.push({ mal: 'Utbyttevekst',
      tekst: `Passer investorer med lang horisont som vil at utbyttet skal vokse raskere enn inflasjonen. `
           + (doblingsar
               ? `Holder veksten på +${v} % per år seg, dobles utbyttet på ca. ${doblingsar} år.`
               : vekst > VEKST_FRAMSKRIV_MAKS
                 ? `Historisk vekst +${v} % per år. En så høy takt sier mest om hvor lavt utbyttet startet, så vi regner den ikke fram.`
                 : `Historisk vekst +${v} % per år.`) });
  }

  if (mal.includes('hoy_yield'))
    forklaringer.push({ mal: 'Høy yield',
      tekst: `Passer investorer som prioriterer løpende inntekt fremfor kursvekst. `
           + `${fmtPst(yield_, 1)} direkteavkastning er vesentlig over markedssnittet — `
           // payout === 0 betyr «ukjent», ikke «lav». Uten dette skillet påsto
           // vi at utbyttet var håndterbart for aksjer vi mangler payout for.
           + (payout > 80
                ? 'vurder om utbyttet er bærekraftig på sikt.'
                : payout > 0
                  ? 'payout ratio indikerer at utbyttet er håndterbart.'
                  : 'vi mangler payout ratio for denne aksjen, så utbyttets dekning er ikke vurdert.') });

  if (mal.includes('kvartalsvis')) {
    const erManedlig = a.frekvens === 'Månedlig';
    const frekvensLabel = erManedlig ? 'Månedlig utbytte' : 'Kvartalsvis utbytte';
    // «... trenger jevn kontantstrøm — ... gir jevn kontantstrøm ...» gjentok
    // samme uttrykk i én setning. Samme retting som i fetch_stocks.py.
    const frekvensDetalj = erManedlig
      ? 'utbyttet kommer tolv ganger i året, den jevneste profilen som finnes på Oslo Børs'
      : 'utbyttet kommer fire ganger i året';
    forklaringer.push({ mal: frekvensLabel,
      tekst: `Passer investorer som trenger jevn kontantstrøm — ${frekvensDetalj}.` });
  }

  return forklaringer;
}

function modalInvestorProfil(a) {
  const risiko  = beregnRisiko(a);
  const risikoTekst  = { lav: 'Lav risiko', moderat: 'Moderat risiko', hoy: 'Høy risiko' };

  const risikoHtml = `
    <div class="rounded-lg border px-4 py-3 mb-2 risiko-boks-${risiko}">
      <div class="font-semibold text-sm mb-2">${risikoTekst[risiko]}</div>
      <ul class="space-y-1">
        ${forklarRisiko(a).map(p => `<li class="text-xs opacity-80 flex gap-1.5"><span class="shrink-0 mt-0.5">·</span><span>${p}</span></li>`).join('')}
      </ul>
    </div>`;

  const malForklaringer = forklarMal(a);
  if (malForklaringer.length === 0) return risikoHtml;

  const malHtml = malForklaringer.map(({ mal, tekst }) => `
    <div class="flex items-start gap-2 py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">
      <span class="mal-badge shrink-0">${mal}</span>
      <span class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">${tekst}</span>
    </div>`).join('');

  return risikoHtml + `
    <div class="rounded-lg border border-gray-200 dark:border-gray-700 px-4 py-2 mt-1">
      <div class="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-1">Passer for</div>
      ${malHtml}
    </div>`;
}

function byggSektorFilter() {
  const sektorer = [...new Set(alleAksjer.map(a => a.sektor))].sort();
  const sel = document.getElementById('filter-sektor');
  sektorer.forEach(s => {
    const opt = document.createElement('option');
    opt.value = s; opt.textContent = s;
    sel.appendChild(opt);
  });
}


function filtrerteAksjer() {
  const sok = document.getElementById('sok').value.toLowerCase().trim();
  const sektor = document.getElementById('filter-sektor').value;
  const frekvens = document.getElementById('filter-frekvens').value;
  const minYield = parseFloat(document.getElementById('filter-yield').value) || 0;
  const fav = hentFav();

  let listeTickers = null;
  if (aktivListeFilter === 'pf') {
    listeTickers = new Set(Object.keys(hentPF()));
  } else if (aktivListeFilter.startsWith('wl:')) {
    const id = aktivListeFilter.slice(3);
    const liste = hentWatchlister().find(w => w.id === id);
    listeTickers = new Set(liste?.tickers || []);
  }

  return alleAksjer.filter(a => {
    if (visKunFavoritter && !fav.has(a.ticker)) return false;
    if (listeTickers && !listeTickers.has(a.ticker)) return false;
    if (sok && !a.ticker.toLowerCase().includes(sok) && !a.navn.toLowerCase().includes(sok)) return false;
    if (sektor && a.sektor !== sektor) return false;
    if (frekvens && frekvensTekst(a) !== frekvens) return false;
    if (a.utbytte_yield < minYield) return false;
    if (aktivRisikoFilter && beregnRisiko(a) !== aktivRisikoFilter) return false;
    if (aktivMalFilter && !beregnMal(a).includes(aktivMalFilter)) return false;
    return true;
  });
}




const MILEPEL_GRENSER = [1000, 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000];

// Milepælen som skal meldes nå: den høyeste som er nådd og ikke meldt før.
// Alle lavere regnes som meldt samtidig. Før meldte den den laveste, så en
// importert portefølje med 12 000 kr i året fikk «1 000 kr» som ny milepæl,
// så «5 000 kr» neste besøk og «10 000 kr» besøket etter.
function nyMilepel(totalAr, oppnaadde) {
  const naadd = MILEPEL_GRENSER.filter(g => totalAr >= g);
  const nye = naadd.filter(g => !oppnaadde.includes(g));
  return {
    vis: nye.length ? nye[nye.length - 1] : null,
    oppnaadde: [...new Set([...oppnaadde, ...naadd])],
  };
}

function sjekkMilepeler(totalAr) {
  let oppnaadde;
  try { oppnaadde = JSON.parse(localStorage.getItem('milepeler_oppnaad') || '[]'); } catch { oppnaadde = []; }
  if (!Array.isArray(oppnaadde)) oppnaadde = [];
  const r = nyMilepel(totalAr, oppnaadde);
  if (r.vis == null) return;
  localStorage.setItem('milepeler_oppnaad', JSON.stringify(r.oppnaadde));
  visMilepelToast(r.vis);
}

function visMilepelToast(belop) {
  const toast = document.getElementById('milestone-toast');
  const text  = document.getElementById('milestone-toast-text');
  if (!toast || !text) return;
  const fmt = v => v.toLocaleString('nb-NO') + ' kr';
  text.textContent = `🏆 Ny milepæl: ${fmt(belop)} i estimert årlig utbytte!`;
  toast.classList.remove('hidden');
  setTimeout(() => toast.classList.add('hidden'), 6000);
}


function visGreeting() {
  const { navn } = hentProfil();
  const el = document.getElementById('profil-hilsen');
  if (!el) return;
  if (!navn) { el.classList.add('hidden'); return; }
  const t = new Date().getHours();
  const hilsen = t < 10 ? 'God morgen' : t < 17 ? 'God dag' : 'God kveld';
  el.textContent = `${hilsen}, ${navn}`;
  el.classList.remove('hidden');
}

function initInnstillinger() {
  visGreeting();
}

function initProfil() { initInnstillinger(); }


function oppdaterSammendrag() {
  const pf = hentPF();
  const fav = hentFav();
  const harPersonligData = Object.keys(pf).length > 0 || fav.size > 0;
  if (harPersonligData) {
    oppdaterPersonligSammendrag(pf, fav);
  } else {
    oppdaterGeneriskSammendrag();
  }
  oppdaterSpareMaalBar(pf);
}

function oppdaterSpareMaalBar(pf) {
  const { spareMaal } = hentProfil();
  const wrapper = document.getElementById('sparemaal-bar-wrapper');
  if (!wrapper) return;
  if (!spareMaal || spareMaal <= 0) { wrapper.classList.add('hidden'); return; }

  const totalVerdi = Object.entries(pf).reduce((s, [ticker, antall]) => {
    const a = alleAksjer.find(x => x.ticker === ticker);
    return s + (a ? antall * (a.pris || 0) : 0);
  }, 0);

  const pct = Math.min(100, totalVerdi / spareMaal * 100);
  document.getElementById('sparemaal-bar').style.width = pct.toFixed(1) + '%';
  document.getElementById('sparemaal-bar-tekst').textContent =
    totalVerdi.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr'
    + ' av ' + spareMaal.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr'
    + ' (' + fmtPst(pct, 1) + ')';
  wrapper.classList.remove('hidden');
}

// «Aksjer sporet 155 / Oslo Børs» stemte ikke for de 14 på Euronext Growth
// (vedlikehold 2026-10-26). Teksten følger feltet bors i dataene.
function markedsplassTekst(aksjer) {
  const growth = (aksjer || []).some(a => /growth/i.test(String(a && a.bors || '')));
  return growth ? 'Oslo Børs og Euronext Growth' : 'Oslo Børs';
}

function oppdaterGeneriskSammendrag() {
  document.getElementById('stat-card1-label').textContent = 'Aksjer sporet';
  document.getElementById('stat-card2-label').textContent = 'Høyeste yield';
  document.getElementById('stat-card3-label').textContent = 'Gj.snitt yield';
  document.getElementById('stat-card4-label').textContent = 'Neste ex-dato';

  document.getElementById('stat-antall').textContent = alleAksjer.length;
  document.getElementById('stat-antall-sub').textContent = markedsplassTekst(alleAksjer);
  document.getElementById('stat-snitt-sub').textContent = 'Aksjer med utbytte';

  const medYield = alleAksjer.filter(a => a.utbytte_yield > 0);
  if (medYield.length) {
    // Samme regel som sektorsidene og /aksjer/: aksjer på vei ut telles ikke.
    // BlueNords 33 % trakk ellers snittet opp (vedlikeholdsrapporten 05.11).
    const snitt = sektorSnittYield(alleAksjer);
    document.getElementById('stat-snitt-yield').textContent = fmtPst(snitt, 2);
    const hoyest = hoyestYield(medYield);
    if (hoyest) {
      document.getElementById('stat-hoyest-yield').textContent = fmtPst(hoyest.utbytte_yield, 2);
      document.getElementById('stat-hoyest-navn').textContent = hoyest.ticker + ' · ' + hoyest.navn;
    }
  }

  const idag = new Date(); idag.setHours(0,0,0,0);
  const fremtidige = alleAksjer
    .filter(a => a.ex_dato && new Date(a.ex_dato) >= idag)
    .sort((a, b) => new Date(a.ex_dato) - new Date(b.ex_dato));
  if (fremtidige.length) {
    const neste = fremtidige[0];
    document.getElementById('stat-neste-ex').textContent = datoKort(neste.ex_dato);
    document.getElementById('stat-neste-ex-navn').textContent = neste.ticker + ' · ' + dagerTilTekst(dagerTil(neste.ex_dato));
  }
}

function oppdaterPersonligSammendrag(pf, fav) {
  const idag = new Date(); idag.setHours(0,0,0,0);
  const om7 = new Date(idag); om7.setDate(om7.getDate() + 7);
  const om3 = new Date(idag); om3.setDate(om3.getDate() + 3);
  const alleTickere = new Set([...Object.keys(pf), ...fav]);

  // Kort 1: Ex-datoer denne måneden (fra portefølje + favoritter).
  // Undertittelen ble skrevet til kort 2 sitt felt og overskrevet der, så
  // kortet sto med en tankestrek og ingen forklaring (20.10.2026).
  const nå = new Date();
  const mineKommende = alleAksjer.filter(a =>
    alleTickere.has(a.ticker) && a.ex_dato && new Date(a.ex_dato + 'T00:00:00') >= idag
  ).sort((a, b) => a.ex_dato.localeCompare(b.ex_dato));
  const denneMåneden = mineKommende.filter(a => {
    const d = new Date(a.ex_dato + 'T00:00:00');
    return d.getMonth() === nå.getMonth() && d.getFullYear() === nå.getFullYear();
  });
  const månedNavn = nå.toLocaleString('nb-NO', { month: 'long' });
  document.getElementById('stat-card1-label').textContent = 'Dine ex-datoer, ' + månedNavn;
  document.getElementById('stat-antall').textContent = String(denneMåneden.length);
  document.getElementById('stat-antall-sub').textContent = denneMåneden.length
    ? denneMåneden.slice(0,3).map(a => a.ticker).join(', ') + (denneMåneden.length > 3 ? ` +${denneMåneden.length - 3}` : '')
    : mineKommende.length
    ? `Neste: ${mineKommende[0].ticker} ${datoKort(mineKommende[0].ex_dato)}`
    : 'Ingen kjente ex-datoer';

  // Kort 2: Neste utbetaling fra portefølje
  const nesteBetaling = alleAksjer
    .filter(a => pf[a.ticker] && a.betaling_dato && new Date(a.betaling_dato) >= idag)
    .sort((a, b) => new Date(a.betaling_dato) - new Date(b.betaling_dato))[0];
  document.getElementById('stat-card2-label').textContent = 'Neste utbetaling';
  if (nesteBetaling) {
    // Samme beløp som Statistikk og Inntekt — se nesteUtbyttePerAksje().
    const neste = nesteUtbyttePerAksje(nesteBetaling);
    const belop = neste ? pf[nesteBetaling.ticker] * neste.belop : 0;
    document.getElementById('stat-hoyest-yield').textContent =
      belop > 0 ? belop.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr' : datoKort(nesteBetaling.betaling_dato);
    document.getElementById('stat-hoyest-navn').textContent = nesteBetaling.ticker + ' · ' + datoKort(nesteBetaling.betaling_dato);
  } else {
    document.getElementById('stat-hoyest-yield').textContent = '—';
    document.getElementById('stat-hoyest-navn').textContent = 'Ingen planlagt';
  }

  // Kort 3: Høyeste yield i portefølje
  const hoyest = hoyestYieldKort(alleAksjer.filter(a => pf[a.ticker]));
  document.getElementById('stat-card3-label').textContent = 'Høyeste yield';
  document.getElementById('stat-snitt-yield').textContent = hoyest.verdi;
  document.getElementById('stat-snitt-sub').textContent = hoyest.tekst;

  // Kort 4: Neste ex-dato (generisk, uendret)
  document.getElementById('stat-card4-label').textContent = 'Neste ex-dato, børsen';
  const fremtidige = alleAksjer
    .filter(a => a.ex_dato && new Date(a.ex_dato) >= idag)
    .sort((a, b) => new Date(a.ex_dato) - new Date(b.ex_dato));
  if (fremtidige.length) {
    document.getElementById('stat-neste-ex').textContent = datoKort(fremtidige[0].ex_dato);
    document.getElementById('stat-neste-ex-navn').textContent = fremtidige[0].ticker + ' · ' + dagerTilTekst(dagerTil(fremtidige[0].ex_dato));
  }
}



// Antall aktive filtre i «Filter»-knappen på telefon, så et skjult filter
// ikke tømmer listen uten at noe sier hvorfor.
function antallAktiveFiltre() {
  const verdi = id => (document.getElementById(id) || {}).value;
  return [verdi('filter-sektor'), verdi('filter-frekvens'), verdi('filter-yield'), verdi('filter-liste'),
    visKunFavoritter, aktivMalFilter, aktivRisikoFilter].filter(Boolean).length;
}

function oppdaterFilterTeller() {
  const el = document.getElementById('filter-antall');
  if (!el) return;
  const n = antallAktiveFiltre();
  el.textContent = n ? String(n) : '';
  el.classList.toggle('hidden', !n);
}

// «1 av 3 aksjer» når resten av gruppen står på en annen side i listen.
function gruppeTelling(paaSiden, totalt) {
  return paaSiden < totalt ? `${paaSiden} av ${aksjerTekst(totalt)}` : aksjerTekst(totalt);
}

function visOversikt(bevarSide = false) {
  if (!bevarSide) paginering.side = 1;
  oppdaterFilterTeller();
  visDagensBevegelser();
  const alleData = sorterAksjer(filtrerteAksjer());
  const tbody = document.getElementById('tabell-body');
  const kortBody = document.getElementById('kort-body');
  const ingenEl = document.getElementById('ingen-resultater');
  const ingenMobilEl = document.getElementById('ingen-resultater-mobil');
  const antallEl = document.getElementById('antall-vist');

  // ── PAGINERING ────────────────────────────────────────────────────────────
  const totalAntall = alleData.length;
  const perSide = paginering.perSide;
  const sidetall = perSide === 0 ? 1 : Math.max(1, Math.ceil(totalAntall / perSide));
  if (paginering.side > sidetall) paginering.side = sidetall;
  if (paginering.side < 1) paginering.side = 1;
  const sideFra = perSide === 0 ? 0 : (paginering.side - 1) * perSide;
  const sideTil = perSide === 0 ? totalAntall : Math.min(sideFra + perSide, totalAntall);
  const data = alleData.slice(sideFra, sideTil);

  // Oppdater sorteringsikoner og aria-sort
  document.querySelectorAll('th.sortable').forEach(th => {
    th.classList.remove('sort-asc', 'sort-desc');
    if (th.dataset.col === sortering.kol) {
      th.classList.add('sort-' + sortering.retning);
      th.setAttribute('aria-sort', sortering.retning === 'asc' ? 'ascending' : 'descending');
    } else {
      th.setAttribute('aria-sort', 'none');
    }
  });

  // Sync mobilsort-dropdown med faktisk sorteringstilstand
  const mobilSortEl = document.getElementById('mobil-sort');
  if (mobilSortEl) {
    const val = sortering.kol + '_' + sortering.retning;
    if (mobilSortEl.value !== val) mobilSortEl.value = val;
  }

  if (data.length === 0) {
    tbody.innerHTML = '';
    kortBody.innerHTML = '';
    ingenEl.classList.remove('hidden');
    ingenMobilEl.classList.remove('hidden');
    antallEl.textContent = '';
    return;
  }
  ingenEl.classList.add('hidden');
  ingenMobilEl.classList.add('hidden');
  if (perSide === 0 || totalAntall <= perSide) {
    antallEl.textContent = `Viser ${totalAntall} av ${alleAksjer.length} aksjer`;
  } else {
    antallEl.textContent = `Viser ${sideFra + 1}–${sideTil} av ${totalAntall} aksjer`;
  }

  const idag = new Date(); idag.setHours(0,0,0,0);
  const om30 = new Date(idag); om30.setDate(om30.getDate() + 30);
  const _ad = hentAlleAksjeData();

  const bekreftet = data.filter(a => a.ex_dato);
  const estimert  = data.filter(a => !a.ex_dato);
  const visSeksjon = bekreftet.length > 0 && estimert.length > 0;
  const bekreftetTekst = gruppeTelling(bekreftet.length, alleData.filter(a => a.ex_dato).length);
  const estimertTekst  = gruppeTelling(estimert.length, alleData.filter(a => !a.ex_dato).length);

  const tabellSeksjonHeader = (label, sublabel) => `
    <tr class="bg-gray-100 dark:bg-gray-800">
      <td colspan="16" class="px-4 py-2">
        <span class="text-xs font-semibold text-gray-700 dark:text-gray-200 uppercase tracking-wide">${label}</span>
        <span class="text-xs text-gray-400 dark:text-gray-500 ml-2">${sublabel}</span>
      </td>
    </tr>`;

  const kortSeksjonHeader = (label, sublabel) => `
    <div class="px-1 pt-4 pb-1 border-b border-gray-200 dark:border-gray-700 mb-2">
      <span class="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">${label}</span>
      <span class="text-xs text-gray-400 dark:text-gray-500 ml-2">${sublabel}</span>
    </div>`;

  const byggTabellRad = a => {
    const exDato = a.ex_dato ? new Date(a.ex_dato + 'T00:00:00') : null; // lokal midnatt
    const snartEx = exDato && exDato >= idag && exDato <= om30;
    const rapportDato = a.rapport_dato ? new Date(a.rapport_dato + 'T00:00:00') : null;
    const snartRapport = rapportDato && rapportDato >= idag && rapportDato <= om30;
    const rowClass = snartEx ? 'row-highlight' : '';
    const _d = _ad[a.ticker] || {};
    const _harNotat  = !!_d.notat;
    const _underMal  = _d.malPris > 0 && a.pris > 0 && a.pris <= _d.malPris;
    return `
    <tr class="table-row ${rowClass}" data-ticker="${escHtml(a.ticker)}" tabindex="0">
      <td class="px-2 py-3 w-8">${stjerne(a.ticker)}</td>
      <td class="px-4 py-3 font-semibold text-gray-900 dark:text-gray-100 whitespace-nowrap">${escHtml(a.ticker)}</td>
      <td class="px-4 py-3 max-w-[9rem] lg:max-w-[12rem]">
        <div class="font-medium leading-tight truncate" title="${escHtml(a.navn)}">${escHtml(a.navn)} ${utdatertMerke(a) || (a.data_kilde && a.data_kilde !== 'yahoo' ? '<span class="text-xs text-amber-600 dark:text-amber-400" title="Data kan være utdatert">begrenset data</span>' : '')}</div>
        <div class="text-xs text-gray-400 dark:text-gray-500 flex items-center gap-1.5">
          ${escHtml(a.sektor)}
          ${hendelseMerke(a) ? '<span>· ' + hendelseMerke(a) + '</span>' : ''}
          ${_harNotat ? '<span>· notat</span>' : ''}
          ${_underMal ? '<span class="text-gray-600 dark:text-gray-300">· under målpris</span>' : ''}
        </div>
      </td>
      <td class="px-4 py-3 text-right font-medium whitespace-nowrap">
        ${fmt(a.pris)}
        ${a.endring_pct !== undefined && a.endring_pct !== 0
          ? `<span class="block text-xs font-normal ${a.endring_pct > 0 ? 'text-green-500 dark:text-green-400' : 'text-red-500 dark:text-red-400'}">${a.endring_pct > 0 ? '+' : ''}${fmtPst(a.endring_pct, 2)}</span>`
          : `<span class="text-xs text-gray-400">${a.valuta}</span>`}
      </td>
      <td class="col-detalj col-bred px-4 py-3 w-36">
        ${rangebar(a.pris, a['52u_lav'], a['52u_hoy'])}
      </td>
      <td class="px-4 py-3 text-right">
        <span class="yield-badge ${yieldKlasse(a.utbytte_yield)}">${fmtPst(a.utbytte_yield, 2)}</span>
      </td>
      <td class="px-4 py-3 text-center">${scoreBadge(beregnScore(a))}</td>
      <td class="col-detalj col-xl px-4 py-3 text-right">
        ${a.snitt_yield_5ar > 0 ? `<span class="text-gray-600 dark:text-gray-400 whitespace-nowrap">${fmtPst(a.snitt_yield_5ar, 1)}</span>` : '<span class="text-gray-400">—</span>'}
      </td>
      <td class="col-detalj col-xl px-4 py-3 text-right">${fmt(a.utbytte_per_aksje)}</td>
      <td class="px-4 py-3 text-right whitespace-nowrap">
        <span class="${payoutKlasse(a.payout_ratio)}">${a.payout_ratio > 0 ? fmtPst(a.payout_ratio, 0) : '—'}</span>
      </td>
      <td class="col-lg px-4 py-3 text-right whitespace-nowrap ${vekstKlasse(vekst5arVist(a))}">
        ${vekstTekst(a)}
      </td>
      <td class="col-detalj col-xl px-4 py-3 text-right text-gray-600 dark:text-gray-400">${a.ar_med_utbytte > 0 ? a.ar_med_utbytte : '—'}</td>
      <td class="col-detalj col-bred px-4 py-3 text-right text-gray-600 dark:text-gray-400">${a.pe_ratio > 0 ? a.pe_ratio.toFixed(1).replace('.', ',') : '—'}</td>
      <td class="px-4 py-3 text-center whitespace-nowrap ${snartEx ? 'font-semibold text-amber-700 dark:text-amber-400' : 'text-gray-700 dark:text-gray-300'}">
        ${a.ex_dato ? datoKort(a.ex_dato) : '—'}
        ${snartEx ? `<span class="block text-xs font-normal">${dagerTilTekst(dagerTil(a.ex_dato))}</span>` : ''}
        ${a.rapport_dato ? `<span class="block text-xs font-normal ${snartRapport ? 'text-gray-600 dark:text-gray-300' : 'text-gray-400 dark:text-gray-500'}">Rapport ${datoKort(a.rapport_dato)}</span>` : ''}
      </td>
      <td class="col-lg px-4 py-3 text-left text-xs text-gray-600 dark:text-gray-400 whitespace-nowrap">${escHtml(frekvensTekst(a))}</td>
      <td class="px-2 py-3 text-center">
        <button class="sammenlign-btn p-1.5 rounded-lg border border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:border-brand-500 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-brand-50 dark:hover:bg-brand-900/20 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Legg til i sammenligning" title="Sammenlign">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M5 8l-2 8M21 8l-2 8M3 16h4M17 16h4M5 8h4m6 0h4"/><circle cx="12" cy="3" r="1"/></svg>
        </button>
      </td>
    </tr>`;
  };

  let tabellHtml = '';
  if (visSeksjon) tabellHtml += tabellSeksjonHeader('Annonsert / vedtatt', `ex-dato kjent · ${bekreftetTekst}`);
  tabellHtml += bekreftet.map(byggTabellRad).join('');
  if (visSeksjon) tabellHtml += tabellSeksjonHeader('Forventet / estimert', `basert på siste 12 mnd · ${estimertTekst}`);
  tabellHtml += estimert.map(byggTabellRad).join('');
  tbody.innerHTML = tabellHtml;

  // Klikk via event delegation (tabell) – ingen minnelekasje
  tbody.onclick = e => {
    const favBtn = e.target.closest('.fav-btn');
    if (favBtn) {
      e.stopPropagation();
      toggleFav(favBtn.dataset.ticker);
      oppdaterFavBtn();
      visOversikt();
      return;
    }
    const samBtn = e.target.closest('.sammenlign-btn');
    if (samBtn) {
      e.stopPropagation();
      toggleSammenlign(samBtn.dataset.ticker);
      return;
    }
    const tr = e.target.closest('tr[data-ticker]');
    if (!tr) return;
    const aksje = alleAksjer.find(a => a.ticker === tr.dataset.ticker);
    if (aksje) visModal(aksje);
  };

  // ── MOBIL KORTVISNING ──────────────────────────────────────────────────
  // Bytt mellom space-y-3 (normal) og tett listestil (kompakt)
  kortBody.className = kompaktModus
    ? 'rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden shadow-sm divide-y divide-gray-100 dark:divide-gray-800'
    : 'space-y-3';

  const byggKort = a => {
    const exDato = a.ex_dato ? new Date(a.ex_dato + 'T00:00:00') : null; // lokal midnatt
    const idag2 = new Date(); idag2.setHours(0,0,0,0);
    const om30b = new Date(idag2); om30b.setDate(om30b.getDate() + 30);
    const snartEx = exDato && exDato >= idag2 && exDato <= om30b;
    const dager = exDato ? dagerTil(exDato, idag2) : null;
    const rapportDatoKort = a.rapport_dato ? new Date(a.rapport_dato + 'T00:00:00') : null;
    const snartRapportKort = rapportDatoKort && rapportDatoKort >= idag2 && rapportDatoKort <= om30b;

    // ── KOMPAKT MOBILKORT (liste-rad) ──────────────────────────────────
    const kompaktKort = `
    <div class="aksje-kort-kompakt ${snartEx ? 'snart-ex' : ''}" data-ticker="${escHtml(a.ticker)}" tabindex="0">
      <div class="flex-1 min-w-0">
        <div class="flex items-center gap-2">
          ${stjerne(a.ticker, 'shrink-0')}
          <span class="font-semibold text-gray-900 dark:text-gray-100 text-sm">${escHtml(a.ticker)}</span>
          ${frekvensBadge(a)}
          ${snartEx ? `<span class="text-xs text-amber-700 dark:text-amber-400 font-medium whitespace-nowrap">Ex ${dagerTilTekst(dager)}</span>` : ''}
        </div>
        <div class="text-xs text-gray-500 dark:text-gray-400 truncate">${hendelseMerke(a) ? hendelseMerke(a) + ' · ' : ''}${escHtml(a.navn)}</div>
      </div>
      <button class="sammenlign-btn shrink-0 p-1.5 rounded-lg border border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:border-brand-500 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-brand-50 dark:hover:bg-brand-900/20 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Legg til i sammenligning" title="Sammenlign">
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M5 8l-2 8M21 8l-2 8M3 16h4M17 16h4M5 8h4m6 0h4"/><circle cx="12" cy="3" r="1"/></svg>
      </button>
      <div class="text-right shrink-0 space-y-0.5 tabular-nums">
        <span class="yield-badge ${yieldKlasse(a.utbytte_yield)}">${fmtPst(a.utbytte_yield, 2)}</span>
        <div class="text-xs ${payoutKlasse(a.payout_ratio)}">Payout ${a.payout_ratio > 0 ? fmtPst(a.payout_ratio, 0) : '—'}</div>
      </div>
    </div>`;

    // ── NORMALT MOBILKORT (full detalj) ────────────────────────────────
    const kildeStr = utdatertMerke(a) || (a.data_kilde && a.data_kilde !== 'yahoo'
      ? `<span class="text-xs text-amber-500 dark:text-amber-400" title="Data kan være utdatert">⚠ begrenset data</span>`
      : '');
    // Kortet på telefon (STYLE.md): ticker og tall i nøytral farge, yielden
    // som største tall øverst til høyre, og nøkkeltallene uten grå bokser.
    // Seks bokser, fargede piller og fem aksentfarger gjorde hvert kort til
    // det sterkeste fargeinntrykket på siden.
    const nokkel = (label, verdi, klasse = '') => `
        <div class="min-w-0">
          <div class="text-[11px] text-gray-400 dark:text-gray-500 leading-tight">${label}</div>
          <div class="font-semibold text-sm mt-0.5 truncate ${klasse}">${verdi}</div>
        </div>`;
    const endring = a.endring_pct !== undefined && a.endring_pct !== 0
      ? ` <span class="text-xs font-medium ${a.endring_pct > 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}">${a.endring_pct > 0 ? '+' : ''}${fmtPst(a.endring_pct, 2)}</span>`
      : '';
    const normalKort = `
    <div class="aksje-kort ${snartEx ? 'snart-ex' : ''}" data-ticker="${escHtml(a.ticker)}" tabindex="0">
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-start gap-2 min-w-0">
          ${stjerne(a.ticker, 'mt-0.5 shrink-0')}
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <span class="font-semibold text-base text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
              ${frekvensBadge(a)}
            </div>
            <div class="text-sm text-gray-600 dark:text-gray-400 leading-tight truncate">${escHtml(a.navn)}</div>
            ${kildeStr}
            <div class="text-xs text-gray-400 dark:text-gray-500">${escHtml(a.sektor)}${hendelseMerke(a) ? ' · ' + hendelseMerke(a) : ''}</div>
          </div>
        </div>
        <div class="flex flex-col items-end gap-1 shrink-0 tabular-nums">
          <div class="text-lg font-bold leading-none text-gray-900 dark:text-gray-100">${fmtPst(a.utbytte_yield, 2)}</div>
          <div class="text-[11px] text-gray-400 dark:text-gray-500 leading-none">yield</div>
          ${scoreBadge(beregnScore(a))}
        </div>
      </div>
      <div class="grid grid-cols-3 gap-x-3 gap-y-2 mt-3 pt-3 border-t border-gray-100 dark:border-gray-800 tabular-nums">
        ${nokkel('Kurs', fmt(a.pris) + endring)}
        ${nokkel('Utbytte/aksje', a.utbytte_per_aksje > 0 ? fmt(a.utbytte_per_aksje) + ' <span class="text-xs font-normal text-gray-400">' + escHtml(a.valuta) + '</span>' : '—')}
        ${nokkel('Payout', a.payout_ratio > 0 ? fmtPst(a.payout_ratio, 0) : '—', payoutKlasse(a.payout_ratio))}
        ${nokkel('Vekst 5 år', vekstTekst(a), vekstKlasse(vekst5arVist(a)))}
        ${nokkel('P/E', a.pe_ratio > 0 ? a.pe_ratio.toFixed(1).replace('.', ',') : '—')}
        ${nokkel('År m/utbytte', a.ar_med_utbytte > 0 ? a.ar_med_utbytte : '—')}
      </div>
      ${a['52u_lav'] > 0 && a['52u_hoy'] > 0 ? `<div class="mt-3"><div class="text-[11px] text-gray-400 dark:text-gray-500 mb-1">52 uker</div>${rangebar(a.pris, a['52u_lav'], a['52u_hoy'])}</div>` : ''}
      <div class="flex items-center justify-between gap-2 mt-3 pt-3 border-t border-gray-100 dark:border-gray-800 text-sm">
        <div class="flex flex-col gap-0.5 min-w-0">
          <div class="truncate">
            <span class="text-xs text-gray-400">Ex-dato </span>
            <span class="${snartEx ? 'text-amber-700 dark:text-amber-400 font-semibold' : a.ex_dato ? 'text-gray-700 dark:text-gray-300' : 'text-gray-400 dark:text-gray-500'}">${a.ex_dato ? datoKort(a.ex_dato) : 'ikke kjent'}</span>
            ${snartEx && dager !== null ? `<span class="text-xs text-amber-700 dark:text-amber-400">(${dagerTilTekst(dager)})</span>` : ''}
          </div>
          ${a.rapport_dato ? `<div class="truncate"><span class="text-xs text-gray-400">Rapport </span><span class="text-xs ${snartRapportKort ? 'text-gray-700 dark:text-gray-300 font-semibold' : 'text-gray-500 dark:text-gray-400'}">${datoKort(a.rapport_dato)}</span></div>` : ''}
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button class="sammenlign-btn flex items-center gap-1 text-xs px-2 py-1 rounded-lg border border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:border-brand-500 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-brand-50 dark:hover:bg-brand-900/20 transition-colors" data-ticker="${escHtml(a.ticker)}" aria-label="Legg til i sammenligning">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M5 8l-2 8M21 8l-2 8M3 16h4M17 16h4M5 8h4m6 0h4"/><circle cx="12" cy="3" r="1"/></svg>
            <span>Sammenlign</span>
          </button>
          <svg class="w-4 h-4 text-gray-300 dark:text-gray-600" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
        </div>
      </div>
    </div>`;

    return kompaktModus ? kompaktKort : normalKort;
  };

  let kortHtml = '';
  if (visSeksjon) kortHtml += kortSeksjonHeader('Annonsert / vedtatt', `ex-dato kjent · ${bekreftetTekst}`);
  kortHtml += bekreftet.map(byggKort).join('');
  if (visSeksjon) kortHtml += kortSeksjonHeader('Forventet / estimert', `basert på siste 12 mnd · ${estimertTekst}`);
  kortHtml += estimert.map(byggKort).join('');
  kortBody.innerHTML = kortHtml;

  // Klikk via event delegation (kort) – ingen minnelekasje
  kortBody.onclick = e => {
    const sammenlignBtn = e.target.closest('.sammenlign-btn');
    if (sammenlignBtn) {
      e.stopPropagation();
      toggleSammenlign(sammenlignBtn.dataset.ticker);
      return;
    }
    const favBtn = e.target.closest('.fav-btn');
    if (favBtn) {
      e.stopPropagation();
      toggleFav(favBtn.dataset.ticker);
      oppdaterFavBtn();
      visOversikt(true);
      return;
    }
    const kort = e.target.closest('[data-ticker]');
    if (!kort) return;
    const aksje = alleAksjer.find(a => a.ticker === kort.dataset.ticker);
    if (aksje) visModal(aksje);
  };

  renderPaginering(totalAntall, sidetall);
}

function renderPaginering(totalAntall, sidetall) {
  const el = document.getElementById('paginering-kontroller');
  if (!el) return;
  const { side, perSide } = paginering;

  const perSideAlternativer = [
    { val: 25, label: '25' },
    { val: 50, label: '50' },
    { val: 75, label: '75' },
    { val: 100, label: '100' },
    { val: 0, label: 'Alle' },
  ];

  const perSideHtml = perSideAlternativer.map(({ val, label }) => {
    const aktiv = val === perSide;
    return `<button data-per-side="${val}" class="px-2.5 py-1 rounded text-xs font-medium transition-colors ${
      aktiv
        ? 'bg-brand-600 text-white dark:bg-brand-500'
        : 'text-gray-500 dark:text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-gray-100 dark:hover:bg-gray-800'
    }">${label}</button>`;
  }).join('');

  const visNav = perSide !== 0 && sidetall > 1;
  const navHtml = visNav ? `
    <div class="flex items-center gap-1">
      <button data-side="${side - 1}" ${side <= 1 ? 'disabled' : ''} class="px-2.5 py-1 rounded text-xs font-medium text-gray-500 dark:text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30 disabled:cursor-default transition-colors">‹ Forrige</button>
      <span class="text-xs text-gray-400 dark:text-gray-500 px-1">Side ${side} av ${sidetall}</span>
      <button data-side="${side + 1}" ${side >= sidetall ? 'disabled' : ''} class="px-2.5 py-1 rounded text-xs font-medium text-gray-500 dark:text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30 disabled:cursor-default transition-colors">Neste ›</button>
    </div>` : '';

  el.innerHTML = `
    <div class="flex items-center gap-1">
      <span class="text-xs text-gray-400 dark:text-gray-500 mr-1">Vis:</span>
      ${perSideHtml}
    </div>
    ${navHtml}`;
}

function sorterAksjer(data) {
  const { kol, retning } = sortering;
  const hentVerdi = (a) => kol === 'utbytte_score' ? beregnScore(a) : a[kol];
  return [...data].sort((a, b) => {
    let va = hentVerdi(a), vb = hentVerdi(b);
    if (va == null) va = retning === 'asc' ? Infinity : -Infinity;
    if (vb == null) vb = retning === 'asc' ? Infinity : -Infinity;
    if (typeof va === 'string') return retning === 'asc' ? va.localeCompare(vb, 'nb') : vb.localeCompare(va, 'nb');
    return retning === 'asc' ? va - vb : vb - va;
  });
}


function initTopplistor() {
  const pillBar = document.getElementById('toppliste-pill-bar');
  const container = document.getElementById('toppliste-innhold');
  if (!pillBar || pillBar.dataset.init) return;
  pillBar.dataset.init = '1';
  pillBar.addEventListener('click', e => {
    const pill = e.target.closest('.toppliste-pill');
    if (!pill) return;
    pillBar.querySelectorAll('.toppliste-pill').forEach(b => b.classList.toggle('active', b === pill));
    visTopplistor(pill.dataset.liste);
  });
  container.addEventListener('click', e => {
    const rad = e.target.closest('.toppliste-rad');
    if (!rad) return;
    const aksje = alleAksjer.find(x => x.ticker === rad.dataset.ticker);
    if (aksje) visModal(aksje);
  });
}

function visTopplistor(liste = 'yield') {
  const container = document.getElementById('toppliste-innhold');
  if (!container || !alleAksjer.length) return;

  const LISTER = {
    yield:      { felt: 'utbytte_yield',    retning: 'desc',
                  filter: a => a.utbytte_yield > 0,
                  label:  a => fmtPst(a.utbytte_yield, 2) + ' yield' },
    vekst:      { felt: 'utbytte_vekst_5ar', retning: 'desc',
                  filter: a => vekst5arVist(a) > 0,
                  label:  a => '+' + fmtPst(a.utbytte_vekst_5ar, 1) + ' vekst/år' },
    konsistent: { felt: 'ar_med_utbytte',   retning: 'desc',
                  filter: a => a.ar_med_utbytte > 0,
                  label:  a => a.ar_med_utbytte + ' år m/utbytte' },
    payout:     { felt: 'payout_ratio',     retning: 'asc',
                  filter: a => a.payout_ratio > 0 && a.payout_ratio < 100,
                  label:  a => fmtPst(a.payout_ratio, 0) + ' payout' },
  };

  const cfg = LISTER[liste];
  if (!cfg) return;

  const topp = alleAksjer
    .filter(a => cfg.filter(a) && iRangering(a))
    .sort((a, b) => cfg.retning === 'desc' ? b[cfg.felt] - a[cfg.felt] : a[cfg.felt] - b[cfg.felt])
    .slice(0, 10);

  if (!topp.length) {
    container.innerHTML = '<p class="text-gray-400 dark:text-gray-600 py-8 text-center text-sm">Ingen data tilgjengelig.</p>';
    return;
  }

  // Yielden står under målet bare når listen ikke er sortert på yield;
  // før sto den samme tallet to ganger i yield-listen (20.10.2026).
  container.innerHTML = topp.map((a, i) => `
    <div class="toppliste-rad" data-ticker="${escHtml(a.ticker)}">
      <span class="toppliste-rang">${i + 1}</span>
      <div class="toppliste-info">
        <span class="font-semibold text-sm text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
        <span class="toppliste-navn">${escHtml(a.navn)}</span>
        <span class="toppliste-sektor">${escHtml(a.sektor || '')}</span>
      </div>
      <div class="toppliste-høyre tabular-nums">
        <span class="toppliste-metric">${cfg.label(a)}</span>
        ${liste !== 'yield' ? `<span class="text-xs text-gray-500 dark:text-gray-400">yield ${fmtPst(a.utbytte_yield, 2)}</span>` : ''}
      </div>
    </div>`).join('');
}

function visSektorer() {
  const grid = document.getElementById('sektor-grid');
  if (!grid) return;

  // Group stocks by sector
  const sektorMap = {};
  alleAksjer.forEach(a => {
    const s = a.sektor || 'Ukjent';
    if (!sektorMap[s]) sektorMap[s] = [];
    sektorMap[s].push(a);
  });

  const kort = Object.entries(sektorMap)
    .sort((a, b) => a[0].localeCompare(b[0], 'no'))
    .map(([navn, aksjer]) => {
      // Samme regel som sektorsidene: aksjer på vei ut teller ikke (31.10.2026)
      const snittYield = sektorSnittYield(aksjer);
      const bestAksje = hoyestYield(aksjer);
      const bestYield = bestAksje ? bestAksje.utbytte_yield : 0;
      const slug = navn.toLowerCase().replace(/\s+/g, '-').replace(/[æ]/g, 'ae').replace(/[ø]/g, 'o').replace(/[å]/g, 'a');

      // Strammere kort med nøytrale tall: hvert sektorkort var rundt 170 px
      // med to grønne prosenttall, og «Beste» om aksjen med høyest yield
      // leste som en anbefaling.
      return `<a href="/aksjer/sektor/${slug}/" class="block rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 px-4 py-3 shadow-sm hover:border-gray-300 dark:hover:border-gray-700 transition-colors group">
        <div class="flex items-baseline justify-between gap-2">
          <h3 class="font-semibold text-gray-900 dark:text-gray-100 group-hover:underline truncate">${escHtml(navn)}</h3>
          <span class="text-xs text-gray-500 dark:text-gray-400 whitespace-nowrap">${aksjerTekst(aksjer.length)}</span>
        </div>
        <div class="flex items-baseline gap-4 mt-1.5 text-sm tabular-nums">
          <div><span class="text-xs text-gray-500 dark:text-gray-400">Snitt</span> <span class="font-semibold text-gray-900 dark:text-gray-100">${snittYield > 0 ? fmtPst(snittYield, 1) : '—'}</span></div>
          <div><span class="text-xs text-gray-500 dark:text-gray-400">Høyest</span> <span class="font-semibold text-gray-900 dark:text-gray-100">${bestYield > 0 ? fmtPst(bestYield, 1) : '—'}</span></div>
        </div>
        ${bestAksje ? `<div class="mt-1 text-xs text-gray-500 dark:text-gray-400 truncate">Høyest yield: <span class="font-medium text-gray-700 dark:text-gray-300">${escHtml(bestAksje.ticker)}</span> ${escHtml(bestAksje.navn)}</div>` : ''}
      </a>`;
    });

  grid.innerHTML = kort.join('');
}

/**
 * Utbyttesesongen: hvor mange av aksjene som typisk går ex-utbytte hver måned.
 *
 * Bygget på `utbetalingsmaaneder`, som finnes for de aller fleste — mot de 11
 * aksjene som til enhver tid har en annonsert ex-dato. En kalender bygget på
 * annonseringer står tom elleve måneder i året; denne gjør ikke det.
 *
 * Svarer på «når på året betaler Oslo Børs utbytte», som ingenting annet på
 * siden svarer på. Tallene regnes ut ved rendring — aldri lagret.
 */
function visUtbyttesesong() {
  const container = document.getElementById('kalender-innhold');
  if (!container) return;
  const MND = ['Januar','Februar','Mars','April','Mai','Juni',
               'Juli','August','September','Oktober','November','Desember'];
  const tell = Array(12).fill(0);
  let medMonster = 0;
  (alleAksjer || []).forEach(a => {
    const m = Array.isArray(a.utbetalingsmaaneder) ? a.utbetalingsmaaneder : [];
    if (!m.length) return;
    medMonster++;
    m.forEach(x => { const i = Number(x) - 1; if (i >= 0 && i <= 11) tell[i]++; });
  });

  if (!medMonster) {
    container.innerHTML = '<p class="text-gray-400 py-8 text-center">Ingen betalingsmønstre i datasettet ennå.</p>';
    return;
  }

  const maks = Math.max(...tell, 1);
  const sum = tell.reduce((s, v) => s + v, 0);
  const vaar = tell[2] + tell[3] + tell[4];
  const vaarAndel = Math.round(vaar / sum * 100);
  const iMnd = new Date().getMonth();
  const travlest = tell.indexOf(maks);

  const rader = tell.map((v, i) => {
    const pct = Math.round(v / maks * 100);
    const naa = i === iMnd;
    const vaarMnd = i >= 2 && i <= 4;
    const farge = vaarMnd ? 'bg-green-500' : 'bg-gray-300 dark:bg-gray-600';
    return `<div class="flex items-center gap-2">
        <span class="w-20 shrink-0 text-xs ${naa ? 'font-bold text-green-700 dark:text-green-400' : 'text-gray-500 dark:text-gray-400'}">${escHtml(MND[i])}</span>
        <div class="flex-1 h-4 bg-gray-100 dark:bg-gray-800 rounded-sm overflow-hidden">
          <div class="h-full ${farge} rounded-sm transition-all duration-500" style="width:${pct}%"></div>
        </div>
        <span class="w-8 shrink-0 text-right text-xs tabular-nums text-gray-600 dark:text-gray-300">${v}</span>
      </div>`;
  }).join('');

  container.innerHTML = `
    <div class="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4 shadow-sm space-y-3">
      <div>
        <h3 class="font-semibold text-sm">Når går Oslo Børs ex-utbytte?</h3>
        <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
          Antall av ${medMonster} aksjer med ex-dato i hver måned, utledet av flere års utbetalinger.
          Pengene kommer som regel én til to uker etter ex-datoen.
        </p>
      </div>
      <div class="space-y-1.5">${rader}</div>
      <p class="text-xs text-gray-500 dark:text-gray-400 leading-relaxed pt-1 border-t border-gray-100 dark:border-gray-800">
        <strong>${vaarAndel}\u00a0%</strong> av utbetalingene skjer i mars, april og mai.
        ${escHtml(MND[travlest])} er travlest med ${aksjerTekst(maks)}.
        Norsk utbytte betales stort sett etter generalforsamlingen om våren, så
        en portefølje satt sammen uten tanke på tid får lett tomme måneder om høsten.
      </p>
    </div>`;
}

function visKalender() {
  if (_kalAktivTab === 'mine')    { visMineUtbetalinger(); return; }
  if (_kalAktivTab === 'sesong')  { visUtbyttesesong();    return; }
  const container = document.getElementById('kalender-innhold');
  const idag = new Date(); idag.setHours(0,0,0,0);
  const sok = (document.getElementById('sok')?.value || '').toLowerCase().trim();

  // Bygg flat liste av alle hendelser (ex, utbytte, rapport)
  const hendelser = [];
  const sett = new Set(); // unngå duplikater mellom aksjer.rapport_dato og hendelser.json

  // Bygg URL-oppslag fra hendelser.json for rask tilgang
  const hendelseUrl = {};
  (alleHendelser || []).forEach(h => { if (h.url) hendelseUrl[`${h.ticker}|${h.dato}`] = h.url; });

  alleAksjer.forEach(a => {
    if (sok && !a.ticker.toLowerCase().includes(sok) && !a.navn.toLowerCase().includes(sok)) return;
    if (a.ex_dato)       hendelser.push({ dato: a.ex_dato,       type: 'ex',      aksje: a });
    if (a.betaling_dato) hendelser.push({ dato: a.betaling_dato, type: 'utbytte', aksje: a });
    if (a.rapport_dato) {
      const nøkkel = `${a.ticker}|${a.rapport_dato}`;
      sett.add(nøkkel);
      hendelser.push({ dato: a.rapport_dato, type: 'rapport', aksje: a, url: hendelseUrl[nøkkel] || null });
    }
  });

  // Legg til akkumulerte rapport-hendelser fra hendelser.json (inkl. dagens dato)
  (alleHendelser || []).forEach(h => {
    const nøkkel = `${h.ticker}|${h.dato}`;
    if (sett.has(nøkkel)) return;
    const a = alleAksjer.find(x => x.ticker === h.ticker);
    if (!a) return;
    if (sok && !a.ticker.toLowerCase().includes(sok) && !a.navn.toLowerCase().includes(sok)) return;
    sett.add(nøkkel);
    hendelser.push({ dato: h.dato, type: h.type || 'rapport', aksje: a, url: h.url || null });
  });

  hendelser.sort((x, y) => new Date(x.dato) - new Date(y.dato));

  // Vis kun hendelser fra og med i dag
  const idagStr = lokalIsoDato(idag);
  const synligeHendelser = hendelser.filter(h => h.dato >= idagStr);

  // Grupper per måned (kun synlige hendelser fra i dag)
  const manedsMap = {};
  synligeHendelser.forEach(h => {
    const d = new Date(h.dato);
    const key = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;
    if (!manedsMap[key]) manedsMap[key] = [];
    manedsMap[key].push(h);
  });

  if (Object.keys(manedsMap).length === 0) {
    container.innerHTML = '<p class="text-gray-400 py-8 text-center">Ingen hendelser matcher søket.</p>';
    return;
  }

  const MANED = ['jan','feb','mar','apr','mai','jun','jul','aug','sep','okt','nov','des'];

  container.innerHTML = Object.entries(manedsMap).map(([key, hendelseListe]) => {
    const [year, month] = key.split('-');
    const manedNavn = new Date(parseInt(year), parseInt(month)-1, 1)
      .toLocaleDateString('nb-NO', { month: 'long', year: 'numeric' });

    const rader = hendelseListe.map(({ dato, type, aksje: a, url }) => {
      const d = new Date(dato + 'T00:00:00'); // lokal midnatt, ikke UTC
      const erPassert = d < idag;
      const dager = dagerTil(d, idag);
      const cfg = KAL_TYPER[type];

      let detalj = '';
      // Kommende hendelser viser det annonserte beløpet når vi har det.
      // «Utbetaling: 5,00» for Telenors oktoberutbetaling var mai-beløpet.
      const neste = !erPassert ? nesteUtbyttePerAksje(a) : null;
      if (type === 'ex') {
        detalj = neste && neste.annonsert
          ? `Annonsert utbytte: <strong>${fmtUtbytte(neste.belop)} NOK</strong>`
          : `Siste utbytte: <strong>${fmtUtbytte(a.siste_utbytte)} ${escHtml(a.valuta)}</strong>`;
      } else if (type === 'utbytte') {
        detalj = neste && neste.annonsert
          ? `Utbetaling: <strong>${fmtUtbytte(neste.belop)} NOK</strong> per aksje`
          : `Siste utbytte: <strong>${fmtUtbytte(a.siste_utbytte)} ${escHtml(a.valuta)}</strong> per aksje`;
      } else if (type === 'rapport') {
        detalj = url
          ? `Kvartalsrapport &nbsp;<a href="${escHtml(url)}" target="_blank" rel="noopener noreferrer" class="kal-lenke pointer-events-auto inline-flex items-center gap-0.5 text-green-700 dark:text-green-400 hover:underline font-medium">Børsmelding <svg class="w-3 h-3 inline" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"/></svg></a>`
          : `Kvartalsrapport`;
      }

      return `
      <div class="kal-rad cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors ${erPassert ? 'opacity-40' : ''}" data-ticker="${escHtml(a.ticker)}">
        <div class="flex items-center gap-3 flex-1 min-w-0 pointer-events-none">
          <div class="text-center w-10 shrink-0 tabular-nums">
            <div class="text-xs text-gray-400">${MANED[d.getMonth()]}</div>
            <div class="text-lg font-bold leading-none ${erPassert ? 'text-gray-400' : 'text-gray-900 dark:text-gray-100'}">${d.getDate()}</div>
          </div>
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 min-w-0">
              <span class="text-xs font-semibold px-1.5 py-0.5 rounded shrink-0 ${cfg.bg} ${cfg.text}">${cfg.label}</span>
              <span class="font-semibold text-gray-900 dark:text-gray-100 shrink-0">${escHtml(a.ticker)}</span>
              <span class="text-gray-500 dark:text-gray-400 text-sm truncate min-w-0">${escHtml(a.navn)}</span>
            </div>
            <div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5 truncate">${detalj}</div>
          </div>
        </div>
        <div class="flex items-center gap-1 shrink-0">
          <div class="text-right pointer-events-none tabular-nums">
            ${type !== 'rapport' ? `<div class="text-sm font-semibold text-gray-900 dark:text-gray-100">${fmtPst(a.utbytte_yield, 2)}</div>` : ''}
            ${!erPassert ? `<div class="text-xs text-gray-400 whitespace-nowrap">${dagerTilTekst(dager)}</div>` : '<div class="text-xs text-gray-400">Passert</div>'}
          </div>
          <button class="kal-ics-btn p-1.5 rounded-lg text-gray-400 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/20 transition-colors"
                  data-ticker="${escHtml(a.ticker)}" data-type="${type}" data-dato="${escHtml(dato)}"
                  title="Legg til i kalender (.ics)" aria-label="Legg til i kalender (.ics)">
            <svg class="w-4 h-4 pointer-events-none" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/>
            </svg>
          </button>
        </div>
      </div>`;
    }).join('');

    const antEx      = hendelseListe.filter(h => h.type === 'ex').length;
    const antUtbytte = hendelseListe.filter(h => h.type === 'utbytte').length;
    const antRapport = hendelseListe.filter(h => h.type === 'rapport').length;
    // «52 Rapport» sto i overskriften: capitalize gjaldt hele linjen, og
    // tallet sto i entall.
    const antallTekst = (n, en, flere) => `${n} ${n === 1 ? en : flere}`;
    const oppsummer = [
      antEx      ? antallTekst(antEx, 'ex-dato', 'ex-datoer')            : '',
      antUtbytte ? antallTekst(antUtbytte, 'utbetaling', 'utbetalinger') : '',
      antRapport ? antallTekst(antRapport, 'rapport', 'rapporter')       : '',
    ].filter(Boolean).join(' · ');

    return `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden shadow-sm">
      <div class="px-4 py-3 bg-gray-100 dark:bg-gray-900 font-semibold flex items-center justify-between">
        <span class="capitalize">${manedNavn}</span>
        <span class="text-xs font-normal text-gray-400">${oppsummer}</span>
      </div>
      <div class="divide-y divide-gray-100 dark:divide-gray-800" data-kal-gruppe>${rader}</div>
    </div>`;
  }).join('');

  // Klikk → ICS-knapp eller modal
  container.onclick = e => {
    if (e.target.closest('.kal-lenke')) return; // børsmeldingen åpnes i ny fane
    const icsBtn = e.target.closest('.kal-ics-btn');
    if (icsBtn) {
      e.stopPropagation();
      const aksje = alleAksjer.find(a => a.ticker === icsBtn.dataset.ticker);
      if (aksje) eksporterEnkeltICS(aksje, icsBtn.dataset.type, icsBtn.dataset.dato);
      return;
    }
    const rad = e.target.closest('[data-ticker]');
    if (!rad) return;
    const aksje = alleAksjer.find(a => a.ticker === rad.dataset.ticker);
    if (aksje) visModal(aksje);
  };
}


let _kalAktivTab = 'alle';

function initKalSubTabs() {
  function byttKalTab(tab) {
    _kalAktivTab = tab;
    document.querySelectorAll('.kal-sub-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.kalTab === tab);
    });
    visKalender();
  }

  document.getElementById('tab-kalender').addEventListener('click', e => {
    const btn = e.target.closest('.kal-sub-btn');
    if (btn) byttKalTab(btn.dataset.kalTab);
  });
}

function visMineUtbetalinger() {
  const container = document.getElementById('kalender-innhold');
  const pf = hentPF();
  const idag = new Date(); idag.setHours(0, 0, 0, 0);
  const MANED = ['jan','feb','mar','apr','mai','jun','jul','aug','sep','okt','nov','des'];

  if (Object.keys(pf).length === 0) {
    container.innerHTML = '<p class="text-gray-400 py-8 text-center">Ingen aksjer i portefølje. Legg til aksjer i Portefølje-fanen for å se betalingsoversikten.</p>';
    return;
  }

  const medDato = [], utenDato = [];
  Object.entries(pf).forEach(([ticker, antall]) => {
    if (!antall || antall < 1) return;
    const a = alleAksjer.find(x => x.ticker === ticker);
    if (!a) return;
    const dato = a.betaling_dato || a.ex_dato;
    // Passert: det som ble betalt. Kommende: det annonserte, ellers
    // årsraten per utbetaling — ikke forrige utbetaling, og aldri hele
    // årsraten, som `|| utbytte_per_aksje` ga for en kvartalsbetaler.
    const passert = dato && new Date(dato + 'T00:00:00') < idag;
    const neste = nesteUtbyttePerAksje(a);
    const belopPerAksje = passert ? (a.siste_utbytte || 0) : (neste ? neste.belop : 0);
    if (dato) {
      const type = a.betaling_dato ? 'utbytte' : 'ex';
      medDato.push({ a, antall, dato, type, belopPerAksje, totalBelop: antall * belopPerAksje });
    } else {
      utenDato.push({ a, antall, belopPerAksje, totalBelop: antall * belopPerAksje });
    }
  });
  medDato.sort((x, y) => new Date(x.dato) - new Date(y.dato));

  function lagRad({ a, antall, dato, type, belopPerAksje, totalBelop }) {
    const d = new Date(dato + 'T00:00:00');
    const erPassert = d < idag;
    const dager = dagerTil(d, idag);
    const cfg = KAL_TYPER[type];
    return `
    <div class="kal-rad cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors ${erPassert ? 'opacity-40' : ''}" data-ticker="${escHtml(a.ticker)}">
      <div class="flex items-center gap-3 flex-1 min-w-0 pointer-events-none">
        <div class="text-center w-10 shrink-0 tabular-nums">
          <div class="text-xs text-gray-400">${MANED[d.getMonth()]}</div>
          <div class="text-lg font-bold leading-none ${erPassert ? 'text-gray-400' : 'text-gray-900 dark:text-gray-100'}">${d.getDate()}</div>
        </div>
        <div class="flex-1 min-w-0">
          <div class="flex items-center gap-2 min-w-0">
            <span class="text-xs font-semibold px-1.5 py-0.5 rounded shrink-0 ${cfg.bg} ${cfg.text}">${cfg.label}</span>
            <span class="font-semibold text-gray-900 dark:text-gray-100 shrink-0">${escHtml(a.ticker)}</span>
            <span class="text-gray-500 dark:text-gray-400 text-sm truncate min-w-0">${escHtml(a.navn)}</span>
          </div>
          <div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5 tabular-nums">${aksjerTekst(antall)} × ${fmt(belopPerAksje)} ${escHtml(a.valuta)}</div>
        </div>
      </div>
      <div class="flex items-center gap-3 shrink-0 pointer-events-none">
        <div class="text-right tabular-nums">
          <div class="font-semibold text-gray-900 dark:text-gray-100 whitespace-nowrap">${fmt(totalBelop)} ${escHtml(a.valuta)}</div>
          <div class="text-xs text-gray-400">${erPassert ? 'Passert' : dagerTilTekst(dager)}</div>
        </div>
      </div>
    </div>`;
  }

  const manedsMap = {};
  medDato.forEach(i => {
    const d = new Date(i.dato);
    const key = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;
    if (!manedsMap[key]) manedsMap[key] = [];
    manedsMap[key].push(i);
  });

  const medDatoHTML = Object.entries(manedsMap).map(([key, items]) => {
    const [year, month] = key.split('-');
    const manedNavn = new Date(parseInt(year), parseInt(month)-1, 1)
      .toLocaleDateString('nb-NO', { month: 'long', year: 'numeric' });
    const totalManed = items.reduce((s, i) => s + i.totalBelop, 0);
    return `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden shadow-sm">
      <div class="px-4 py-3 bg-gray-100 dark:bg-gray-900 font-semibold flex items-center justify-between">
        <span class="capitalize">${manedNavn}</span>
        <span class="text-sm font-semibold text-gray-900 dark:text-gray-100 tabular-nums">≈ ${fmt(totalManed)} NOK</span>
      </div>
      <div class="divide-y divide-gray-100 dark:divide-gray-800">${items.map(lagRad).join('')}</div>
    </div>`;
  }).join('');

  const utenDatoHTML = utenDato.length ? `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden shadow-sm">
      <div class="px-4 py-3 bg-gray-100 dark:bg-gray-900 font-semibold flex items-center justify-between">
        <span>Dato ikke kunngjort ennå</span>
        <span class="text-xs font-normal text-gray-400">${aksjerTekst(utenDato.length)}</span>
      </div>
      <div class="divide-y divide-gray-100 dark:divide-gray-800">
        ${utenDato.map(({ a, antall, belopPerAksje, totalBelop }) => `
        <div class="kal-rad cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors opacity-60" data-ticker="${escHtml(a.ticker)}">
          <div class="flex items-center gap-3 flex-1 pointer-events-none">
            <div class="text-center w-12 shrink-0 text-gray-300 dark:text-gray-600">
              <div class="text-xs">—</div>
              <div class="text-xl font-bold leading-none">?</div>
            </div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="font-semibold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
                <span class="text-gray-600 dark:text-gray-400 text-sm truncate">${escHtml(a.navn)}</span>
              </div>
              <div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">${aksjerTekst(antall)} × ${fmt(belopPerAksje)} ${escHtml(a.valuta)} (siste kjente)</div>
            </div>
          </div>
          <div class="shrink-0 pointer-events-none text-right">
            <div class="text-sm text-gray-400">≈ ${fmt(totalBelop)} ${escHtml(a.valuta)}</div>
            <div class="text-xs text-gray-400">Ikke kunngjort</div>
          </div>
        </div>`).join('')}
      </div>
    </div>` : '';

  container.innerHTML = medDatoHTML + utenDatoHTML;

  container.onclick = e => {
    const rad = e.target.closest('[data-ticker]');
    if (!rad) return;
    const aksje = alleAksjer.find(a => a.ticker === rad.dataset.ticker);
    if (aksje) visModal(aksje);
  };
}

function stjerne(ticker, ekstraKlasse = '') {
  const er = erFavoritt(ticker);
  return `<button class="fav-btn ${ekstraKlasse} transition-colors" data-ticker="${escHtml(ticker)}" title="${er ? 'Fjern favoritt' : 'Legg til favoritt'}" aria-label="${er ? 'Fjern fra favoritter' : 'Legg til i favoritter'}">
    <svg class="w-4 h-4 pointer-events-none ${er ? 'text-amber-400' : 'text-gray-300 dark:text-gray-600'}" aria-hidden="true" fill="${er ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"/></svg>
  </button>`;
}


// Tallene i delelenken. Ren funksjon, så den kan testes: feltet het
// «utbytte_pr_aksje» her, som ikke finnes, og lenken viste 0 kr og 0 % for
// alle porteføljer (rettet 20.10.2026).
function delLenkeData(navn, beholdning, aksjer, idag = new Date()) {
  let totalVerdi = 0, totalAr = 0;
  const posisjoner = [];

  Object.entries(beholdning).forEach(([ticker, antall]) => {
    const aksje = aksjer.find(a => a.ticker === ticker);
    if (!aksje || !antall) return;
    const verdi = antall * (aksje.pris || 0);
    const ar    = antall * (aksje.utbytte_per_aksje || 0);
    totalVerdi += verdi;
    totalAr    += ar;
    posisjoner.push([ticker, verdi, aksje.utbytte_yield || 0]);
  });

  const yieldPct = totalVerdi > 0 ? totalAr / totalVerdi * 100 : 0;
  const topp5 = posisjoner
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([t, v, y]) => [t, Math.round(totalVerdi > 0 ? v / totalVerdi * 1000 : 0) / 10, Math.round(y * 10) / 10]);

  return {
    n:  navn,
    v:  Math.round(totalVerdi),
    y:  Math.round(totalAr),
    yp: Math.round(yieldPct * 10) / 10,
    t:  topp5,
    d:  lokalIsoDato(idag)
  };
}

function genererDelLink() {
  const pf   = hentAktivPF();
  const data = delLenkeData(pf.navn || 'Min portefølje', hentPF(), alleAksjer);

  const encoded = btoa(encodeURIComponent(JSON.stringify(data)));
  // «#», ikke «?»: det som står etter # sendes aldri til en server.
  const url = `${location.origin}${location.pathname}#del=${encodeURIComponent(encoded)}`;

  navigator.clipboard.writeText(url).then(() => {
    const btn = document.getElementById('pf-del-btn');
    if (btn) { const o = btn.textContent; btn.textContent = '✓ Lenke kopiert!'; setTimeout(() => { btn.textContent = o; }, 2500); }
  }).catch(() => { prompt('Kopier lenken:', url); });
}

function visDeltPortefolje(data) {
  const modal = document.getElementById('del-modal');
  if (!modal) return;
  const fmtK = v => Math.round(v || 0).toLocaleString('nb-NO') + ' kr';
  document.getElementById('del-modal-navn').textContent    = data.n || 'Delt portefølje';
  document.getElementById('del-modal-dato').textContent    = 'Delt ' + (data.d || '');
  document.getElementById('del-modal-verdi').textContent   = fmtK(data.v);
  document.getElementById('del-modal-utbytte').textContent = fmtK(data.y);
  document.getElementById('del-modal-yield').textContent   = fmtPst((data.yp || 0), 1);

  const topp = document.getElementById('del-modal-topp');
  if (topp && data.t && data.t.length > 0) {
    topp.innerHTML = `<p class="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">Topp posisjoner</p>` +
      data.t.map(([ticker, vekt, y]) => `
        <div class="flex items-center justify-between py-1.5 border-b border-gray-100 dark:border-gray-800 last:border-0">
          <span class="font-semibold text-gray-900 dark:text-gray-100 text-sm">${escHtml(ticker)}</span>
          <div class="text-right text-sm tabular-nums">
            <span class="text-gray-500 dark:text-gray-400">${fmtPst(Number(vekt), 1)} av porteføljen</span>
            <span class="ml-3 font-semibold text-gray-900 dark:text-gray-100">${fmtPst(Number(y), 1)} yield</span>
          </div>
        </div>`).join('');
  }

  modal.classList.remove('hidden');
  const lukk = () => modal.classList.add('hidden');
  document.getElementById('del-modal-lukk').onclick = lukk;
  document.getElementById('del-modal-lukk').focus({ preventScroll: true });
  modal.onclick = e => { if (e.target === modal) lukk(); };
}


/**
 * «ÅÅÅÅ-MM-DD» i *lokal* tid.
 *
 * `d.toISOString().slice(0, 10)` gir UTC-datoen. Etter `setHours(0,0,0,0)`
 * er lokal midnatt 22:00 eller 23:00 UTC dagen *før* i Norge — så kalenderens
 * «fra og med i dag» var i går, hele døgnet, hver dag.
 */
function lokalIsoDato(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

// Semikolon, ikke komma. Tallene har norsk desimalkomma, og i en
// kommaseparert fil ble kursen «406,20» to kolonner — headeren hadde 9
// kolonner og hver rad 13, så alt til høyre for «Antall» havnet feil i Excel.
// Norsk Excel bruker dessuten semikolon som listeskille og åpner da fila
// riktig direkte.
const CSV_SKILLE = ';';

/** Ett CSV-felt, sitert bare når det må: skilletegn, anførselstegn eller linjeskift. */
function csvFelt(v) {
  const s = String(v ?? '');
  return /[;"\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

function eksporterCSV() {
  const pf = hentPF();
  const { navn, malMnd, spareMaal } = hentProfil();
  // Verdiene URI-kodes: et navn som «Ola Nordmann, Bergen» ble ellers kuttet
  // ved komma når fila ble lest inn igjen.
  const profilLinje = ['#exday-profil',
    'navn=' + encodeURIComponent(navn),
    'sparemaal=' + encodeURIComponent(spareMaal),
    'mal_mnd=' + encodeURIComponent(malMnd)].join(CSV_SKILLE);
  const nok = v => (Number(v) || 0).toFixed(2).replace('.', ',');
  const rader = [['Ticker','Selskap','Antall','Kurs','Utbytte/aksje','Forv. utbytte/år','Yield %','Ex-dato','Frekvens']];
  Object.entries(pf).forEach(([ticker, antall]) => {
    const a = alleAksjer.find(x => x.ticker === ticker);
    if (!a) return;
    rader.push([
      a.ticker, a.navn, antall,
      nok(a.pris), nok(a.utbytte_per_aksje),
      nok(antall * (a.utbytte_per_aksje || 0)),
      nok(a.utbytte_yield),
      a.ex_dato || '', a.frekvens || ''
    ]);
  });
  const csv = profilLinje + '\n' + rader.map(r => r.map(csvFelt).join(CSV_SKILLE)).join('\n');
  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 'portef\u00F8lje-exday.csv'; a.click();
  URL.revokeObjectURL(url);
}

/**
 * Deler én CSV-linje, med respekt for anførselstegn.
 *
 * `linje.split(',')` delte «"Wilh. Wilhelmsen Holding, B"» i to og flyttet
 * antallet én kolonne til høyre. Tar både semikolon (nye filer) og komma
 * (filer eksportert før 24.09.2026).
 */
function delCSVLinje(linje, skille) {
  const ut = [];
  let felt = '', sitert = false;
  for (let i = 0; i < linje.length; i++) {
    const c = linje[i];
    if (sitert) {
      if (c === '"' && linje[i + 1] === '"') { felt += '"'; i++; }
      else if (c === '"') sitert = false;
      else felt += c;
    } else if (c === '"') sitert = true;
    else if (c === skille) { ut.push(felt); felt = ''; }
    else felt += c;
  }
  ut.push(felt);
  return ut;
}

/** Profilverdi fra fil: URI-kodet i nye filer, rå i gamle. */
function _profilVerdi(v) {
  try { return decodeURIComponent(v); } catch { return v; }
}

function parseCSV(tekst) {
  // Fjern BOM
  if (tekst.charCodeAt(0) === 0xFEFF) tekst = tekst.slice(1);
  let linjer = tekst.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
  if (!linjer.length) return { gyldig: [], ukjent: [], profil: null };

  // Les profil-metadata fra første linje hvis den starter med #exday-profil
  let profil = null;
  const profilSkille = linjer[0].startsWith('#exday-profil;') ? ';'
                     : linjer[0].startsWith('#exday-profil,') ? ',' : null;
  if (profilSkille) {
    const deler = linjer[0].slice('#exday-profil'.length + 1).split(profilSkille);
    profil = {};
    deler.forEach(del => {
      const eq = del.indexOf('=');
      if (eq > -1) profil[del.slice(0, eq)] = _profilVerdi(del.slice(eq + 1));
    });
    linjer = linjer.slice(1);
  }

  // Semikolon i nye filer, komma i gamle. Headeren avgjør.
  const skille = (linjer[0] || '').includes(';') ? ';' : ',';

  let tickerIdx = 0, antallIdx = 2;

  // Header-deteksjon: finn kolonne-indekser dynamisk
  const forste = linjer[0] ? linjer[0].toLowerCase() : '';
  if (forste.includes('ticker') || forste.includes('antall') || forste.includes('selskap')) {
    const cols = delCSVLinje(linjer[0], skille).map(c => c.trim().toLowerCase());
    const ti = cols.findIndex(c => c === 'ticker');
    const ai = cols.findIndex(c => c === 'antall');
    if (ti !== -1) tickerIdx = ti;
    if (ai !== -1) antallIdx = ai;
    linjer.shift(); // fjern header
  }

  const kjenteTickers = new Set(alleAksjer.map(a => a.ticker));
  const gyldig = [], ukjent = [];

  for (const linje of linjer) {
    const deler = delCSVLinje(linje, skille);
    const ticker = (deler[tickerIdx] || '').trim().toUpperCase();
    const antall = parseInt((deler[antallIdx] || '').trim(), 10);
    if (!ticker) continue;
    if (kjenteTickers.has(ticker) && antall > 0) {
      gyldig.push({ ticker, antall });
    } else {
      ukjent.push(ticker);
    }
  }

  return { gyldig, ukjent, profil };
}

function lagDummyTicker(nordnetNavn) {
  return '_' + nordnetNavn
    .replace(/\b(asa|as)\b\.?/gi, '')
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

function parseNordnetCSV(tekst) {
  const linjer = tekst.split(/\r?\n/).filter(l => l.trim());
  if (!linjer.length) return { gyldig: [], dummy: [], ukjent: [], profil: null };

  const header = linjer[0].split('\t').map(h => h.trim().toLowerCase());
  const navnIdx   = header.findIndex(h => h === 'navn');
  const antallIdx = header.findIndex(h => h === 'antall');
  const gavIdx    = header.findIndex(h => h === 'gav');
  if (navnIdx === -1 || antallIdx === -1) return { gyldig: [], dummy: [], ukjent: [], profil: null };

  // Bygg navn→ticker-kart med normalisering (fjern ASA/AS-suffiks)
  function norm(n) { return n.toLowerCase().replace(/\b(asa|as)\b\.?/g, '').replace(/\s+/g, ' ').trim(); }
  const navnMap = {};
  (window.alleAksjer || []).forEach(a => { navnMap[norm(a.navn)] = a.ticker; });

  function finnTicker(nordnetNavn) {
    const n = norm(nordnetNavn);
    if (navnMap[n]) return navnMap[n];
    // Delvis treff: søk etter lengste felles prefiks
    return (window.alleAksjer || []).reduce((best, a) => {
      const an = norm(a.navn);
      if ((an.startsWith(n) || n.startsWith(an)) && (!best || an.length > norm(best.navn).length)) return a;
      return best;
    }, null)?.ticker || null;
  }

  const gyldig = [], dummy = [], ukjent = [];
  for (let i = 1; i < linjer.length; i++) {
    const deler = linjer[i].split('\t');
    const navn = (deler[navnIdx] || '').trim();
    if (!navn) continue;
    const antall = parseInt((deler[antallIdx] || '').replace(/\s/g, ''), 10);
    const gav = gavIdx !== -1 ? parseFloat((deler[gavIdx] || '').replace(/\s/g, '').replace(',', '.')) || 0 : 0;
    const ticker = finnTicker(navn);
    if (ticker && antall > 0) {
      gyldig.push({ ticker, antall, gav, nordnetNavn: navn });
    } else if (antall > 0) {
      dummy.push({ dummyTicker: lagDummyTicker(navn), nordnetNavn: navn, antall, gav });
    } else {
      ukjent.push(navn + ' (antall=0)');
    }
  }
  return { gyldig, dummy, ukjent, profil: null };
}

// `ukjent` har standardverdi: QR-lenken sender bare de to første, og uten den
// stoppet hele importen med en feil (funnet 26.12.2026).
function visImportPreview(gyldig, dummy = [], ukjent = []) {
  window._importData = { gyldig, dummy: dummy || [] };
  const previewEl = document.getElementById('pf-importer-preview');
  const innholdEl = document.getElementById('pf-importer-innhold');
  const harGAV = gyldig.some(r => r.gav > 0);
  const harNoe = gyldig.length > 0 || (dummy && dummy.length > 0);

  // Oppdater knapp-labels med aktiv porteføljenavn
  const aktivPF = hentPortefoljer()[hentAktivPFId()];
  const aktivNavn = aktivPF ? escHtml(aktivPF.navn) : 'aktiv portefølje';
  const leggTilBtn = document.getElementById('pf-importer-bekreft-legg-til');
  const erstattBtn = document.getElementById('pf-importer-bekreft-erstatt');
  if (leggTilBtn) leggTilBtn.textContent = `Legg til i «${aktivNavn}»`;
  if (erstattBtn) erstattBtn.textContent = `Erstatt «${aktivNavn}»`;
  const nyNavnInput = document.getElementById('pf-importer-ny-navn');
  if (nyNavnInput) nyNavnInput.value = '';

  let html = '';
  if (!harNoe && !ukjent.length) {
    html = '<p class="text-sm text-red-500">Filen ser tom ut eller har uventet format.</p>';
    document.getElementById('pf-importer-bekreft-legg-til').classList.add('hidden');
    document.getElementById('pf-importer-bekreft-erstatt').classList.add('hidden');
  } else if (!harNoe) {
    html = `<p class="text-sm text-red-500">Ingen kjente aksjer funnet. Ukjente: ${ukjent.map(escHtml).join(', ')}</p>`;
    document.getElementById('pf-importer-bekreft-legg-til').classList.add('hidden');
    document.getElementById('pf-importer-bekreft-erstatt').classList.add('hidden');
  } else {
    if (gyldig.length) {
      html += `<p class="text-sm text-green-600 dark:text-green-400 mb-2">✓ ${gyldig.length} aksje${gyldig.length !== 1 ? 'r' : ''} klar til import${harGAV ? ' med GAV (kjøpskurs)' : ''}:</p>`;
      html += '<div class="space-y-1 mb-2">' + gyldig.map(({ ticker, antall, gav, nordnetNavn }) => {
        const gavTekst = gav > 0 ? ` <span class="text-gray-400">@ ${gav.toLocaleString('nb-NO', { maximumFractionDigits: 2 })} kr</span>` : '';
        const navnTekst = nordnetNavn ? ` <span class="text-gray-400 text-xs">(${escHtml(nordnetNavn)})</span>` : '';
        return `<div class="flex items-center gap-1.5 text-xs"><span class="font-medium text-gray-800 dark:text-gray-200 w-16">${escHtml(ticker)}</span><span class="text-gray-600 dark:text-gray-400">${antall} aksjer${gavTekst}</span>${navnTekst}</div>`;
      }).join('') + '</div>';
    }
    if (dummy && dummy.length) {
      html += `<p class="text-xs text-amber-600 dark:text-amber-400 mb-1">Ikke funnet i app — legges inn som plassholder (aktiveres automatisk når de legges til):</p>`;
      html += '<div class="space-y-1 mb-2">' + dummy.map(({ dummyTicker, nordnetNavn, antall, gav }) => {
        const gavTekst = gav > 0 ? ` <span class="text-gray-400">@ ${gav.toLocaleString('nb-NO', { maximumFractionDigits: 2 })} kr</span>` : '';
        return `<div class="flex items-center gap-1.5 text-xs opacity-60"><span class="font-medium text-amber-700 dark:text-amber-400 w-32 truncate">${escHtml(nordnetNavn)}</span><span class="text-gray-600 dark:text-gray-400">${antall} aksjer${gavTekst}</span></div>`;
      }).join('') + '</div>';
    }
    if (ukjent.length) {
      html += `<p class="text-xs text-gray-400">Hoppes over (antall=0): ${ukjent.map(escHtml).join(', ')}</p>`;
    }
    document.getElementById('pf-importer-bekreft-legg-til').classList.remove('hidden');
    document.getElementById('pf-importer-bekreft-erstatt').classList.remove('hidden');
  }

  innholdEl.innerHTML = html;
  previewEl.classList.remove('hidden');
  previewEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function bekreftImport(data, erstatt, nyPortefoljeNavn) {
  if (!data) return;
  // Støtt både gammelt format (array) og nytt format ({gyldig, dummy})
  const gyldig = Array.isArray(data) ? data : (data.gyldig || []);
  const dummy  = Array.isArray(data) ? [] : (data.dummy || []);
  if (!gyldig.length && !dummy.length) return;

  // Opprett og aktiver ny portefølje om ønsket
  if (nyPortefoljeNavn) {
    const nyId = 'pf_' + Date.now();
    const pfl = hentPortefoljer();
    pfl[nyId] = { id: nyId, navn: nyPortefoljeNavn, beholdning: {}, transaksjoner: {} };
    lagrePortefoljer(pfl);
    settAktivPFId(nyId);
    oppdaterPortefoljeVelger();
    erstatt = false;
  }

  const idag = lokalIsoDato(new Date());
  const pf = erstatt ? {} : hentPF();
  const tx = erstatt ? {} : hentTransaksjoner();

  gyldig.forEach(({ ticker, antall, gav }) => {
    pf[ticker] = antall;
    // Opprett kjøpstransaksjon med GAV når tilgjengelig (gir korrekt FIFO-grunnlag)
    if (gav > 0) {
      if (erstatt || !tx[ticker] || !tx[ticker].length) {
        tx[ticker] = [{ id: Date.now() + Math.random(), type: 'kjøp', dato: idag, antall, kurs: gav }];
      } else {
        tx[ticker] = tx[ticker].concat([{ id: Date.now() + Math.random(), type: 'kjøp', dato: idag, antall, kurs: gav }]);
      }
    }
  });

  // Dummy-aksjer: lagre med spesialticker og oppdater dummy-meta
  if (dummy.length) {
    const meta = erstatt ? {} : hentDummyMeta();
    dummy.forEach(({ dummyTicker, nordnetNavn, antall, gav }) => {
      pf[dummyTicker] = antall;
      meta[dummyTicker] = { nordnetNavn, importDato: idag };
      if (gav > 0) {
        if (erstatt || !tx[dummyTicker] || !tx[dummyTicker].length) {
          tx[dummyTicker] = [{ id: Date.now() + Math.random(), type: 'kjøp', dato: idag, antall, kurs: gav }];
        } else {
          tx[dummyTicker] = tx[dummyTicker].concat([{ id: Date.now() + Math.random(), type: 'kjøp', dato: idag, antall, kurs: gav }]);
        }
      }
    });
    lagreDummyMeta(meta);
  }

  lagrePF(pf);
  lagreTransaksjoner(tx);
  if (erstatt && window._importProfil) {
    const p = window._importProfil;
    lagreProfil(p.navn || '', parseFloat(p.mal_mnd) || 0, parseFloat(p.sparemaal) || 0);
    visGreeting();
  }
  document.getElementById('pf-importer-preview').classList.add('hidden');
  window._importData   = null;
  window._importProfil = null;
  visPortefolje();
}

// ── JSON BACKUP ───────────────────────────────────────────────────────────
function eksporterJSON() {
  const backup = {
    versjon: 5,
    eksportert: new Date().toISOString(),
    profil: {
      navn:      localStorage.getItem('profil_navn') || '',
      mal_mnd:   localStorage.getItem('profil_mal_mnd') || '0',
      sparemaal: localStorage.getItem('profil_sparemaal') || '0'
    },
    portefoljer:      hentPortefoljer(),
    aktiv_pf:         hentAktivPFId(),
    watchlister:      hentWatchlister(),
    favoritter:       JSON.parse(localStorage.getItem('fav_aksjer') || '[]'),
    aksje_data:       JSON.parse(localStorage.getItem('aksje_data') || '{}'),
    notif_aksjer:     JSON.parse(localStorage.getItem('notif_aksjer') || '[]'),
    historikk:        JSON.parse(localStorage.getItem('pf_historikk') || '{}'),
    rebalansering:    JSON.parse(localStorage.getItem('pf_rebalansering') || '{}'),
    tema:             localStorage.getItem('tema') || '',
    sortering:        localStorage.getItem('sortering') || '',
    paginering:       localStorage.getItem('paginering-per-side') || '25',
    rebal_skjul_tomme: localStorage.getItem('rebal-skjul-tomme') || 'true',
    streak: {
      teller:      localStorage.getItem('streak_teller') || '1',
      sist_besok:  localStorage.getItem('streak_sist_besok') || ''
    },
    milepeler: JSON.parse(localStorage.getItem('milepeler_oppnaad') || '[]')
  };
  const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  const dato = lokalIsoDato(new Date());
  a.href = url; a.download = `exday-backup-${dato}.json`; a.click();
  URL.revokeObjectURL(url);
}

// Sjekker at strukturen matcher det nedstrøms kode (visJSONPreview,
// bekreftJSONImport) forventer, slik at Object.entries/.map/.reduce ikke
// kaster på skadet eller ondsinnet input. Går ikke i detalj på hvert felt —
// escHtml() ved rendring er hovedforsvaret mot XSS — men fanger opp feil
// grunnform (array der det skal være objekt, e.l.) før dataene lagres.
function _erGyldigBackupStruktur(b) {
  const erObjekt = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  if (!erObjekt(b)) return false;
  if (typeof b.versjon !== 'number' || b.versjon < 1 || b.versjon > 5) return false;

  if (b.profil !== undefined && !erObjekt(b.profil)) return false;
  if (b.profil?.navn !== undefined && typeof b.profil.navn !== 'string') return false;

  if (b.portefoljer !== undefined) {
    if (!erObjekt(b.portefoljer)) return false;
    for (const pf of Object.values(b.portefoljer)) {
      if (!erObjekt(pf)) return false;
      if (pf.navn !== undefined && typeof pf.navn !== 'string') return false;
      if (pf.beholdning !== undefined && !erObjekt(pf.beholdning)) return false;
      if (pf.transaksjoner !== undefined && !erObjekt(pf.transaksjoner)) return false;
    }
  }

  if (b.watchlister !== undefined) {
    if (!Array.isArray(b.watchlister)) return false;
    for (const w of b.watchlister) {
      if (!erObjekt(w)) return false;
      if (w.navn !== undefined && typeof w.navn !== 'string') return false;
      if (w.tickers !== undefined && !Array.isArray(w.tickers)) return false;
    }
  }

  if (b.favoritter !== undefined && !Array.isArray(b.favoritter)) return false;
  if (b.notif_aksjer !== undefined && !Array.isArray(b.notif_aksjer)) return false;
  if (b.rebalansering !== undefined && !erObjekt(b.rebalansering)) return false;

  return true;
}

function parseJSONBackup(tekst) {
  try {
    const b = JSON.parse(tekst);
    if (!_erGyldigBackupStruktur(b)) return null;
    return b;
  } catch { return null; }
}

function visJSONPreview(backup) {
  const el  = document.getElementById('json-importer-innhold');
  const p   = backup.profil || {};
  const pfl = backup.portefoljer || (backup['portefølje'] ? { default: { beholdning: backup['portefølje'] } } : {});
  const antallPF  = Object.keys(pfl).length;
  const antallPos = Object.values(pfl).reduce((s, pf) => s + Object.keys(pf.beholdning || {}).length, 0);
  const antallTx  = Object.values(pfl).reduce((s, pf) => s + Object.values(pf.transaksjoner || {}).reduce((t, l) => t + l.length, 0), 0);
  const wl  = backup.watchlister || [];
  const fav = backup.favoritter  || [];
  const na  = backup.notif_aksjer || [];
  const antallRebal = Object.keys(backup.rebalansering || {}).length;
  const linjer = [
    p.navn ? `Profil: ${escHtml(p.navn)}` : 'Profil: (ikke satt)',
    `${antallPF} portefølje${antallPF !== 1 ? 'r' : ''} · ${antallPos} posisjoner · ${antallTx} transaksjoner`,
    `Favoritter: ${fav.length} · Watchlister: ${wl.length} · Varsler: ${na.length} aksjer`
      + (antallRebal ? ` · Rebalansering: ${antallRebal} sektormål` : ''),
    `Eksportert: ${backup.eksportert ? new Date(backup.eksportert).toLocaleDateString('nb-NO') : 'ukjent'} (format v${backup.versjon})`
  ];
  el.innerHTML = linjer.map(l => `<p>• ${l}</p>`).join('');
  document.getElementById('json-importer-preview').classList.remove('hidden');
}

function bekreftJSONImport(backup) {
  const fav = backup.favoritter || [];
  const p   = backup.profil || {};

  // v3+: portefoljer-struktur. v1/v2: migrer gammel enkelt-portefølje.
  if (backup.portefoljer) {
    lagrePortefoljer(backup.portefoljer);
    if (backup.aktiv_pf) settAktivPFId(backup.aktiv_pf);
  } else {
    const gammelPF = backup['portefølje'] || backup.portefolje || {};
    const gammelTx = backup.transaksjoner || {};
    lagrePortefoljer({ default: { id: 'default', navn: 'Min portefølje', beholdning: gammelPF, transaksjoner: gammelTx } });
    settAktivPFId('default');
  }
  if (backup.watchlister)  lagreWatchlister(backup.watchlister);
  localStorage.setItem('fav_aksjer', JSON.stringify(fav));
  if (backup.aksje_data)        localStorage.setItem('aksje_data',           JSON.stringify(backup.aksje_data));
  if (backup.notif_aksjer)      localStorage.setItem('notif_aksjer',         JSON.stringify(backup.notif_aksjer));
  if (backup.historikk)         localStorage.setItem('pf_historikk',         JSON.stringify(backup.historikk));
  if (backup.rebalansering && Object.keys(backup.rebalansering).length)
                                localStorage.setItem('pf_rebalansering',     JSON.stringify(backup.rebalansering));
  if (backup.tema)              localStorage.setItem('tema',                  backup.tema);
  if (backup.sortering)         localStorage.setItem('sortering',             backup.sortering);
  if (backup.paginering)        localStorage.setItem('paginering-per-side',   backup.paginering);
  if (backup.rebal_skjul_tomme !== undefined)
                                localStorage.setItem('rebal-skjul-tomme',     backup.rebal_skjul_tomme);
  if (backup.streak) {
    localStorage.setItem('streak_teller',     backup.streak.teller);
    localStorage.setItem('streak_sist_besok', backup.streak.sist_besok);
  }
  if (backup.milepeler)         localStorage.setItem('milepeler_oppnaad',    JSON.stringify(backup.milepeler));
  lagreProfil(p.navn || '', parseFloat(p.mal_mnd) || 0, parseFloat(p.sparemaal) || 0);
  oppdaterPortefoljeVelger();

  document.getElementById('json-importer-preview').classList.add('hidden');
  visGreeting();
  oppdaterSpareMaalBar(pf);
  oppdaterSammendrag();
  if (aktivTab === 'portfolio') visPortefolje();
}


function initJSONBackup() {
  document.getElementById('pf-eksport-json')?.addEventListener('click', eksporterJSON);

  const filInput = document.getElementById('json-importer-fil');
  document.getElementById('pf-importer-json')?.addEventListener('click', () => filInput?.click());
  filInput.addEventListener('change', () => {
    const fil = filInput.files[0];
    if (!fil) return;
    const reader = new FileReader();
    reader.onload = e => {
      const backup = parseJSONBackup(e.target.result);
      if (!backup) {
        alert('Ugyldig backup-fil. Kontroller at du har valgt riktig .json-fil fra exday.no.');
        return;
      }
      window._pendingJSONBackup = backup;
      visJSONPreview(backup);
    };
    reader.readAsText(fil, 'UTF-8');
    filInput.value = '';
  });

  document.getElementById('json-importer-bekreft').addEventListener('click', () => {
    if (window._pendingJSONBackup) bekreftJSONImport(window._pendingJSONBackup);
    window._pendingJSONBackup = null;
  });
  document.getElementById('json-importer-avbryt').addEventListener('click', () => {
    document.getElementById('json-importer-preview').classList.add('hidden');
    window._pendingJSONBackup = null;
  });
}


// ── AUTO-BACKUP ────────────────────────────────────────────────────────────
// Chrome/Edge: File System Access API → skriver stille til en fast fil på disk
// Firefox/Safari/andre: automatisk nedlasting én gang per uke

const _BACKUP_DB       = 'exday-autobackup';
const _BACKUP_STORE    = 'filehandle';
const _BACKUP_KEY      = 'handle';
const _SIST_BACKUP_KEY = 'autobackup_sist';
const _BACKUP_SNOOZE   = 'autobackup_snooze';
const _BACKUP_AV_KEY   = 'autobackup_av';
const _DAGER_MELLOM    = 7;

function _erChromiumMedFilAPI() {
  return (
    typeof window.showSaveFilePicker === 'function' &&
    /Chrome|Edg/.test(navigator.userAgent) &&
    !/Firefox/.test(navigator.userAgent)
  );
}

function _aapneBackupDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(_BACKUP_DB, 2);
    req.onupgradeneeded = e => {
      const db = e.target.result;
      if (!db.objectStoreNames.contains(_BACKUP_STORE)) db.createObjectStore(_BACKUP_STORE);
      if (!db.objectStoreNames.contains('autokopi')) db.createObjectStore('autokopi');
    };
    req.onsuccess  = e => resolve(e.target.result);
    req.onerror    = e => reject(e.target.error);
  });
}

// Lagrer backup stille til IndexedDB ved hvert sidelast (fungerer på alle nettlesere inkl. iOS)
async function autoLagreIDB() {
  try {
    if (!_harData()) return;
    const blob = _lagBackupBlob();
    const tekst = await blob.text();
    const db = await _aapneBackupDB();
    await new Promise((resolve, reject) => {
      const tx  = db.transaction('autokopi', 'readwrite');
      tx.objectStore('autokopi').put({ dato: new Date().toISOString(), json: tekst }, 'siste');
      tx.oncomplete = resolve;
      tx.onerror    = e => reject(e.target.error);
    });
  } catch (e) { console.warn('autoLagreIDB feil:', e); }
}

async function hentAutoKopiIDB() {
  try {
    const db = await _aapneBackupDB();
    return await new Promise((resolve, reject) => {
      const tx  = db.transaction('autokopi', 'readonly');
      const req = tx.objectStore('autokopi').get('siste');
      req.onsuccess = e => resolve(e.target.result || null);
      req.onerror   = e => reject(e.target.error);
    });
  } catch { return null; }
}

async function _hentFilhandle() {
  try {
    const db = await _aapneBackupDB();
    return new Promise((resolve, reject) => {
      const tx  = db.transaction(_BACKUP_STORE, 'readonly');
      const req = tx.objectStore(_BACKUP_STORE).get(_BACKUP_KEY);
      req.onsuccess = e => resolve(e.target.result || null);
      req.onerror   = e => reject(e.target.error);
    });
  } catch { return null; }
}

async function _lagreFilhandle(handle) {
  try {
    const db = await _aapneBackupDB();
    return new Promise((resolve, reject) => {
      const tx  = db.transaction(_BACKUP_STORE, 'readwrite');
      const req = tx.objectStore(_BACKUP_STORE).put(handle, _BACKUP_KEY);
      req.onsuccess = () => resolve();
      req.onerror   = e => reject(e.target.error);
    });
  } catch { /* stille feil */ }
}

function _lagBackupBlob() {
  const backup = {
    versjon: 5,
    eksportert: new Date().toISOString(),
    profil: {
      navn:      localStorage.getItem('profil_navn') || '',
      mal_mnd:   localStorage.getItem('profil_mal_mnd') || '0',
      sparemaal: localStorage.getItem('profil_sparemaal') || '0'
    },
    portefoljer:       hentPortefoljer(),
    aktiv_pf:          hentAktivPFId(),
    watchlister:       hentWatchlister(),
    favoritter:        JSON.parse(localStorage.getItem('fav_aksjer') || '[]'),
    aksje_data:        JSON.parse(localStorage.getItem('aksje_data') || '{}'),
    notif_aksjer:      JSON.parse(localStorage.getItem('notif_aksjer') || '[]'),
    historikk:         JSON.parse(localStorage.getItem('pf_historikk') || '{}'),
    rebalansering:     JSON.parse(localStorage.getItem('pf_rebalansering') || '{}'),
    tema:              localStorage.getItem('tema') || '',
    sortering:         localStorage.getItem('sortering') || '',
    paginering:        localStorage.getItem('paginering-per-side') || '25',
    rebal_skjul_tomme: localStorage.getItem('rebal-skjul-tomme') || 'true',
    streak: {
      teller:     localStorage.getItem('streak_teller') || '1',
      sist_besok: localStorage.getItem('streak_sist_besok') || ''
    },
    milepeler: JSON.parse(localStorage.getItem('milepeler_oppnaad') || '[]')
  };
  return new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
}

async function _skrivTilFil(handle, blob) {
  try {
    const perm = await handle.queryPermission({ mode: 'readwrite' });
    if (perm !== 'granted') {
      const req = await handle.requestPermission({ mode: 'readwrite' });
      if (req !== 'granted') return false;
    }
    const writable = await handle.createWritable();
    await writable.write(blob);
    await writable.close();
    return true;
  } catch { return false; }
}

async function _velgOgLagreFil(blob) {
  try {
    const dato   = lokalIsoDato(new Date());
    const handle = await window.showSaveFilePicker({
      suggestedName: `exday-backup-${dato}.json`,
      types: [{ description: 'JSON backup', accept: { 'application/json': ['.json'] } }]
    });
    await _lagreFilhandle(handle);
    await _skrivTilFil(handle, blob);
    return true;
  } catch { return false; }
}

async function _autoNedlasting(blob) {
  const dato = lokalIsoDato(new Date());
  const filnavn = `exday-backup-${dato}.json`;
  // Web Share API med filer: iOS 15+ åpner del-ark → "Lagre i Filer" / AirDrop / etc.
  try {
    const fil = new File([blob], filnavn, { type: 'application/json' });
    if (navigator.canShare && navigator.canShare({ files: [fil] })) {
      await navigator.share({ files: [fil], title: 'exday backup' });
      return;
    }
  } catch (e) { if (e.name !== 'AbortError') console.warn('share feil:', e); }
  // Fallback: vanlig nedlasting
  const url = URL.createObjectURL(blob);
  const a   = document.createElement('a');
  a.href = url; a.download = filnavn; a.click();
  URL.revokeObjectURL(url);
}

function _harData() {
  const fav = JSON.parse(localStorage.getItem('fav_aksjer') || '[]');
  if (fav.length > 0) return true;
  const pf  = hentPortefoljer();
  const harPF = Object.values(pf).some(p => Object.keys(p.beholdning || {}).length > 0);
  if (harPF) return true;
  const wl = hentWatchlister();
  if (wl.length > 0) return true;
  if (localStorage.getItem('profil_navn')) return true;
  const trx = JSON.parse(localStorage.getItem('pf_transaksjoner') || '{}');
  return Object.values(trx).some(t => Array.isArray(t) && t.length > 0);
}

function _lagBackupToast(tittel, tekst, knappTekst, onKlikk) {
  const el = document.createElement('div');
  // Fast bredde fra høyre kant gikk ut over venstre kant på telefon (w-full
  // + right-4 = 16 px utenfor). På mobil står den mellom kantene.
  el.id = 'backup-toast';
  el.dataset.forslag = 'backup';
  el.className = 'fixed bottom-4 left-4 right-4 sm:left-auto sm:w-96 z-50 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl shadow-xl p-4 flex flex-col gap-2';
  el.innerHTML =
    `<div class="flex items-start justify-between gap-2">
      <div>
        <p class="text-sm font-semibold text-gray-800 dark:text-gray-100">${tittel}</p>
        <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">${tekst}</p>
      </div>
      <button class="bt-lukk text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 text-xl leading-none shrink-0">×</button>
    </div>
    <div class="flex gap-2">
      <button class="bt-ok flex-1 px-3 py-1.5 bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold rounded-lg transition-colors">${knappTekst}</button>
      <button class="bt-senere text-xs text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 px-2 transition-colors">Senere</button>
    </div>`;
  const lukk = (snooze = false) => {
    if (snooze) localStorage.setItem(_BACKUP_SNOOZE, Date.now().toString());
    el.remove();
  };
  el.querySelector('.bt-lukk').addEventListener('click', () => lukk(true));
  el.querySelector('.bt-senere').addEventListener('click', () => lukk(true));
  el.querySelector('.bt-ok').addEventListener('click', async () => { await onKlikk(); lukk(false); });
  setTimeout(() => lukk(false), 30_000);
  return el;
}

async function initAutoBackup() {
  try {
    if (!_harData()) return;

    // Sjekk om backup er slått av av bruker (satt til 'nei' fra innstillinger)
    if (localStorage.getItem(_BACKUP_AV_KEY) === 'nei') return;

    // Sjekk snooze (snoozet = toast ble lukket uten handling)
    const snooze = parseInt(localStorage.getItem(_BACKUP_SNOOZE) || '0', 10);
    const dagSidenSnooze = snooze ? Math.floor((Date.now() - snooze) / 86_400_000) : 99;
    if (dagSidenSnooze < _DAGER_MELLOM) return;

    const blob = _lagBackupBlob();

    if (_erChromiumMedFilAPI()) {
      // ── Chrome/Edge ──────────────────────────────────────────────────────
      const handle = await _hentFilhandle();
      if (handle) {
        const ok = await _skrivTilFil(handle, blob);
        if (ok) { localStorage.setItem(_SIST_BACKUP_KEY, new Date().toISOString()); return; }
        // Tillatelse tapt — fall gjennom til nytt filvalg
      }
      const toast = _lagBackupToast(
        'Automatisk backup',
        'Velg en fil på datamaskinen — appen oppdaterer den automatisk neste gang du åpner exday.',
        'Velg fil',
        async () => {
          const ok = await _velgOgLagreFil(blob);
          if (ok) localStorage.setItem(_SIST_BACKUP_KEY, new Date().toISOString());
        }
      );
      if (!document.querySelector('[data-forslag]')) document.body.appendChild(toast);

    } else {
      // ── Firefox / Safari / andre ─────────────────────────────────────────
      const sist     = localStorage.getItem(_SIST_BACKUP_KEY);
      const dagSiden = sist
        ? Math.floor((Date.now() - new Date(sist).getTime()) / 86_400_000)
        : _DAGER_MELLOM + 1;
      if (dagSiden < _DAGER_MELLOM) return;

      const toast = _lagBackupToast(
        'Ukentlig backup',
        sist
          ? `Det er ${dagSiden} dager siden sist backup av portefølje og favoritter.`
          : 'Du har ikke tatt backup av porteføljen og favorittene ennå. Alt ligger bare i denne nettleseren.',
        'Last ned nå',
        () => { _autoNedlasting(blob); localStorage.setItem(_SIST_BACKUP_KEY, new Date().toISOString()); }
      );
      if (!document.querySelector('[data-forslag]')) document.body.appendChild(toast);
    }
  } catch (e) {
    console.warn('initAutoBackup feil:', e);
  }
}


function eksporterEnkeltICS(a, type, dato) {
  const pf = hentPF();
  const datoStr = d => d.replace(/-/g, '');
  const ds = datoStr(dato);
  const neste = new Date(dato); neste.setDate(neste.getDate() + 1);
  const dsNeste = neste.toISOString().slice(0,10).replace(/-/g,'');

  let summary, description;
  if (type === 'ex') {
    summary     = `${a.ticker} Ex-dato`;
    description = `Ex-dato for ${a.navn}. Yield: ${fmtPst(a.utbytte_yield, 2)}. Siste utbytte: ${sisteUtbytteTekst(a)}.`;
  } else if (type === 'utbytte') {
    // Samme kilde som stat-kortet, Inntekt og kalenderen: det annonserte
    // beløpet når det gjelder denne ex-datoen, ellers årsraten delt på frekvensen.
    const neste = pf[a.ticker] && typeof nesteUtbyttePerAksje === 'function' ? nesteUtbyttePerAksje(a) : null;
    const belop = neste
      ? `${neste.annonsert ? 'Annonsert' : 'Estimert'} utbetaling: ${(pf[a.ticker] * neste.belop).toLocaleString('nb-NO', { maximumFractionDigits: 0 })} kr. `
      : '';
    summary     = `${a.ticker} Utbetaling`;
    description = `${belop}Utbyttebetaling fra ${a.navn}.`;
  } else {
    summary     = `${a.ticker} Kvartalsrapport`;
    description = `Kvartalsrapport for ${a.navn}.`;
  }

  const ics = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//exday.no//Utbyttekalender//NO',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    'BEGIN:VEVENT',
    `DTSTART;VALUE=DATE:${ds}`,
    `DTEND;VALUE=DATE:${dsNeste}`,
    `SUMMARY:${summary}`,
    `DESCRIPTION:${description}`,
    `UID:exday-${type}-${a.ticker}-${dato}@exday.no`,
    'END:VEVENT',
    'END:VCALENDAR'
  ].join('\r\n');

  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
  const url  = URL.createObjectURL(blob);
  const el   = document.createElement('a');
  el.href = url;
  el.download = `${a.ticker}-${type}-${dato}.ics`;
  el.click();
  URL.revokeObjectURL(url);
}


// «Om selskapet» viste tidligere `beskrivelse_fakta || beskrivelse`. 153 av
// 160 aksjer har et faktasammendrag fra Yahoo, så den redaksjonelle teksten
// tapte alltid — og var usynlig både her og på aksjesiden. Nå vises den
// skrevne teksten, og Yahoos avsnitt bare når selskapet mangler en.
//
// Minimert på mobil (2026-10-07). Selskapstekstene ble 180–280 ord i tre
// avsnitt, og med faktaavsnittet tok boksen 1 177 px på en 390 px skjerm,
// før kontotyper og risiko. Første avsnitt vises (fire linjer), resten bak
// «Les mer». Aksjesiden har hele teksten åpen; det er den Google leser.
function modalOmSelskapet(a) {
  const intro = (a.beskrivelse_intro || '').trim();
  const fakta = (a.beskrivelse_fakta || '').trim();
  const avsnitt = intro.split(/\n\s*\n/).map(d => d.trim()).filter(Boolean)
    .map(d => ({ tekst: d, klasse: 'om-selskap-tekst' }));
  // Yahoos faktaavsnitt bare når selskapet mangler en egen tekst — samme regel
  // som aksjesiden (2026-10-07). Det var oversatt Yahoo-tekst, og rundt 40 av
  // dem var utdaterte eller feil rett under en tekst som sa det riktige.
  if (!avsnitt.length && fakta) avsnitt.push({ tekst: fakta, klasse: 'om-selskap-tekst om-selskap-fakta' });
  if (!avsnitt.length) return '';
  const p = x => '<p class="' + x.klasse + '">' + escHtml(x.tekst) + '</p>';
  const [forste, ...resten] = avsnitt;
  const mer = resten.length
    ? '<div class="om-selskap-mer" id="om-selskap-mer">' + resten.map(p).join('') + '</div>'
      + '<button type="button" class="om-selskap-vis-mer" aria-expanded="false" aria-controls="om-selskap-mer">Les mer om selskapet</button>'
    : '';
  return '<div class="om-selskap-boks' + (resten.length ? ' om-selskap-lukket' : '') + '">'
    + '<p class="om-selskap-label">Om selskapet</p>' + p(forste) + mer + '</div>';
}

// Én delegert lytter for «Les mer» — modalen bygges på nytt for hver aksje.
function vekslOmSelskapet(knapp) {
  const boks = knapp.closest('.om-selskap-boks');
  if (!boks) return;
  const apen = boks.classList.toggle('om-selskap-lukket') === false;
  knapp.setAttribute('aria-expanded', String(apen));
  knapp.textContent = apen ? 'Vis mindre' : 'Les mer om selskapet';
}
if (typeof document !== 'undefined' && document.addEventListener) {
  document.addEventListener('click', e => {
    const knapp = e.target && e.target.closest && e.target.closest('.om-selskap-vis-mer');
    if (knapp) vekslOmSelskapet(knapp);
  });
}


// ── ASK ─────────────────────────────────────────────────────────────────────
// Samme regel og ordlyd som ask_status()/ask_tekst() i fetch_stocks.py, som
// også skriver `ask_status` inn i aksjer.json. En rad som er regnet ut før
// ASK åpnet for Growth (Lovvedtak 20 (2026-2027)), regnes på nytt etter datoen.
// `ask_egnet` gjelder hjemstedet: true, false eller null (uavklart).
const ASK_MHF_FRA = '2027-01-01';
const _LAND_MED_PAA = new Set(['Bermuda', 'Marshalløyene', 'Kypros', 'Færøyene', 'Caymanøyene',
  'Jersey', 'Guernsey', 'Isle of Man', 'Island', 'Malta', 'Jomfruøyene']);

function registrertI(land) {
  return `${_LAND_MED_PAA.has(land) ? 'på' : 'i'} ${land}`;
}

function askStatus(a, iDag) {
  if (a.ask_status && a.ask_status !== 'growth') return a.ask_status;
  if (a.ask_egnet === false) return 'utenfor_eos';
  const growth = a.ask_status === 'growth' || /growth/i.test(a.bors || '');
  if (growth && lokalIsoDato(iDag || new Date()) < ASK_MHF_FRA) return 'growth';
  if (a.ask_egnet === null) return 'uavklart';
  return 'ja';
}

function askTekst(a, iDag) {
  const land = a.inkorporeringsland || 'Norge';
  const status = askStatus(a, iDag);
  if (status === 'utenfor_eos') {
    return { status, tekst: `Selskapet er registrert ${registrertI(land)}, utenfor EØS, og aksjen kan ikke holdes i ASK.` };
  }
  if (status === 'growth') {
    return { status, tekst: 'Aksjen handles på Euronext Growth og kan ikke holdes i ASK i 2026. Fra 1. januar 2027 åpnes ASK for slike aksjer. Det vedtok Stortinget 14. desember 2026.' };
  }
  if (status === 'uavklart') {
    return { status, tekst: `Selskapet er registrert ${registrertI(land)}, utenfor EØS, men ledes fra et EØS-land. ASK krever at selskapet er skattemessig hjemmehørende i EØS, og det har vi ikke fått bekreftet. Spør banken eller megleren din før du kjøper aksjen på ASK.` };
  }
  const marked = /growth/i.test(a.bors || '') ? 'handles på Euronext Growth' : 'er notert på Oslo Børs';
  return { status, tekst: `Selskapet er registrert ${registrertI(land)} og aksjen ${marked}, så den kan holdes i ASK.` };
}

function modalKontoer(a) {
  const { status, tekst } = askTekst(a);

  const afRad = `<div class="modal-konto-rad">
    <span class="modal-konto-ikon">✓</span>
    <div><strong>Aksje- og fondskonto</strong><p>Kan handles hos alle norske meglere.</p></div>
  </div>`;

  const zeroRad = `<div class="modal-konto-rad">
    <span class="modal-konto-ikon">✓</span>
    <div><strong>Zero-konto</strong><p>Kan handles — Zero er ikke begrenset til EØS-aksjer.</p></div>
  </div>`;

  const askRad = status === 'ja'
    ? `<div class="modal-konto-rad">
        <span class="modal-konto-ikon">✓</span>
        <div><strong>Aksjesparekonto (ASK)</strong><p>${escHtml(tekst)}</p></div>
      </div>`
    : status === 'uavklart'
    ? `<div class="modal-konto-rad uavklart">
        <span class="modal-konto-ikon">?</span>
        <div><strong>Aksjesparekonto (ASK)</strong><p>${escHtml(tekst)}</p></div>
      </div>`
    : `<div class="modal-konto-rad ikke">
        <span class="modal-konto-ikon">✗</span>
        <div><strong>Aksjesparekonto (ASK)</strong><p>${escHtml(tekst)}</p></div>
      </div>`;

  return `<div>
    <p class="modal-kontoer-header">Kan handles på</p>
    ${afRad}${askRad}${zeroRad}
  </div>`;
}


// Sektorkontekstuell artikkellenke nederst i modalens Oversikt-panel.
// Returnerer tom streng når sektoren ikke har en tilhørende artikkel, slik at
// modalen ser uendret ut for de aksjene.
function modalSektorArtikler(a) {
  const treff = artiklerForSektor(a.sektor);
  if (!treff.length) return '';
  return `
      <div class="mt-4 pt-3 border-t border-gray-100 dark:border-gray-800">
        <p class="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-2">Les mer om ${escHtml(a.sektor)}</p>
        ${treff.map(art => `
          <a href="${escHtml(art.slug)}" target="_blank" rel="noopener"
             class="flex items-center gap-2 py-1.5 text-sm text-brand-600 dark:text-brand-400 hover:underline">
            <svg class="w-4 h-4 shrink-0" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg>
            <span>${escHtml(art.tittel)}</span>
          </a>`).join('')}
      </div>`;
}


// Dagens endring i modalens kurshode: «−5,90 (−1,52 %) 20. nov.». Grønt og
// rødt bare for retning, og børsdagen står alltid ved siden av. Uten dato
// eller endring vises ingenting, fordi en endring uten dag ikke sier hvilken
// dag den gjelder (designrunden 22.11.2026).
function modalEndring(a) {
  if (!a || !a.kurs_dato) return '';
  const krs = Number(a.endring_krs), pct = Number(a.endring_pct);
  if (a.endring_krs == null || a.endring_pct == null || !Number.isFinite(krs) || !Number.isFinite(pct)) return '';
  const r = Math.round(krs * 100) / 100;
  const tegn = r > 0 ? '+' : r < 0 ? '\u2212' : '';
  const farge = r > 0 ? 'text-green-700 dark:text-green-400'
    : r < 0 ? 'text-red-700 dark:text-red-400' : 'text-gray-600 dark:text-gray-300';
  const tall = tegn + fmtTall(Math.abs(r), 2) + ' (' + tegn + fmtPst(Math.abs(pct), 2) + ')';
  return `<span class="text-sm font-semibold whitespace-nowrap ${farge}">${tall}</span>` +
    `<span class="text-xs text-gray-500 dark:text-gray-400 whitespace-nowrap">${escHtml(datoKort(a.kurs_dato))}</span>`;
}

// Kalles fra mergPriser() i app.js når prisene kommer etter at modalen åpnet.
function oppdaterModalEndring() {
  if (typeof document === 'undefined' || !document.getElementById) return;
  const el = document.getElementById('modal-endring');
  if (!el || !Array.isArray(window.alleAksjer)) return;
  const a = window.alleAksjer.find(x => x.ticker === el.dataset.ticker);
  if (!a) return;
  if (el.dataset.pris === String(a.pris)) { el.innerHTML = modalEndring(a); return; }
  // Kursen er ny. Yield, utbyttetabell, kalkulator og nøkkeltall regnes alle av
  // den, så vinduet tegnes på nytt. Til 2026-12-23 ble bare endringen byttet, og
  // en delt lenke viste 380,10 kr med endringen til 381,90.
  const fane = document.querySelector('#modal-body .modal-tab.aktiv')?.dataset.panel;
  visModal(a);
  if (fane && fane !== 'oversikt') document.querySelector(`#modal-body .modal-tab[data-panel="${fane}"]`)?.click();
}


function visModal(a) {
  const overlay = document.getElementById('modal-overlay');
  const body = document.getElementById('modal-body');
  const idag = new Date(); idag.setHours(0,0,0,0);
  const exDato = a.ex_dato ? new Date(a.ex_dato + 'T00:00:00') : null; // lokal midnatt
  const dagerTilEx = exDato ? dagerTil(exDato, idag) : null;

  const _exDatoTekst = dagerTilEx !== null && dagerTilEx >= 0 ? dagerTilTekst(dagerTilEx) : null;
  const _exKlasse = dagerTilEx !== null && dagerTilEx >= 0 && dagerTilEx <= 30
    ? 'text-amber-700 dark:text-amber-400' : '';

  // Kurshode (STYLE.md, tiltak 3): kurs, dagens endring, yield og neste
  // ex-dato på én linje øverst, over alle fanene. Før måtte leseren gå til
  // «Utbytte» for å se yielden, og kursen sto bare i et kort under grafen.
  const _endring = `<span id="modal-endring" data-ticker="${escHtml(a.ticker)}" data-pris="${Number(a.pris)}" class="inline-flex flex-wrap items-baseline gap-x-1.5">${modalEndring(a)}</span>`;
  const _kurshode = `
    <div class="flex flex-wrap items-baseline gap-x-5 gap-y-1 mb-3 tabular-nums">
      <div class="flex flex-wrap items-baseline gap-x-1.5">
        <span class="text-2xl font-bold text-gray-900 dark:text-gray-100">${fmt(a.pris)}</span>
        <span class="text-sm text-gray-500 dark:text-gray-400">${escHtml(a.valuta || 'NOK')}</span>
        ${_endring}
      </div>
      <div class="text-sm whitespace-nowrap"><span class="text-gray-500 dark:text-gray-400">Yield</span> <span class="font-semibold text-gray-900 dark:text-gray-100">${fmtPst(a.utbytte_yield, 2)}</span></div>
      <div class="text-sm whitespace-nowrap"><span class="text-gray-500 dark:text-gray-400">Ex-dato</span> <span class="font-semibold ${_exKlasse || 'text-gray-900 dark:text-gray-100'}">${a.ex_dato ? escHtml(datoKort(a.ex_dato)) : 'ikke kjent'}</span>${_exDatoTekst ? ` <span class="text-xs ${_exKlasse || 'text-gray-500'}">(${_exDatoTekst})</span>` : ''}</div>
    </div>`;

  body.innerHTML = `
    <div class="flex items-start justify-between mb-3">
      <div>
        <h2 id="modal-aksje-tittel" class="text-xl font-bold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</h2>
        <p class="text-gray-600 dark:text-gray-400">${escHtml(a.navn)}</p>
        <p class="text-xs text-gray-400 mt-0.5">${escHtml(a.sektor)} · ${escHtml(a.bors)}</p>
      </div>
      <div class="flex items-center shrink-0">
        ${stjerne(a.ticker, 'ikon-knapp hover:scale-110')}
        <a href="/aksjer/${escHtml(a.ticker)}/" target="_blank" rel="noopener" class="ikon-knapp text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 transition-colors" aria-label="Åpne full aksjesiden" title="Se full aksjesiden">
          <svg class="w-5 h-5" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"/></svg>
        </a>
        <button id="modal-del" class="ikon-knapp text-gray-400 hover:text-brand-600 dark:hover:text-brand-400 transition-colors" aria-label="Del lenke" title="Kopier lenke">
          <svg class="w-5 h-5" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z"/></svg>
        </button>
        <button id="modal-close" class="ikon-knapp text-gray-400 hover:text-gray-700 dark:hover:text-gray-200" aria-label="Lukk">
          <svg class="w-6 h-6" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
        </button>
      </div>
    </div>

    ${_kurshode}
    ${modalUtdatert(a)}
    ${modalHendelse(a)}

    <div class="modal-tabs">
      <button class="modal-tab aktiv" data-panel="oversikt">Oversikt</button>
      <button class="modal-tab" data-panel="utbytte">Utbytte</button>
      <button class="modal-tab" data-panel="nokkeltall">Nøkkeltall</button>
      <button class="modal-tab" data-panel="kalkulator">Kalkulator</button>
    </div>

    <!-- ── OVERSIKT ── -->
    <div class="modal-panel" id="mp-oversikt">
      <div id="kurs-graf-modal" class="mb-3"></div>
      <div class="mb-3">
        ${rangebar(a.pris, a['52u_lav'], a['52u_hoy'], true)}
      </div>
      <div class="grid grid-cols-3 gap-2 mb-4">
        ${modalKort('P/E', a.pe_ratio > 0 ? a.pe_ratio.toFixed(1).replace('.', ',') : '—')}
        ${modalKort('P/B', a.pb_ratio > 0 ? a.pb_ratio.toFixed(1).replace('.', ',') : '—')}
        ${modalKort('Markedsverdi', a.markedsverdi_mrd > 0 ? fmtTall(a.markedsverdi_mrd, a.markedsverdi_mrd >= 100 ? 0 : 1) + ' mrd' : '—')}
      </div>
      ${modalOmSelskapet(a)}
      ${a.utbyttehistorikk_tekst
        ? '<div class="ai-opp-boks"><p class="ai-opp-label">Utbyttehistorikken kort fortalt</p><p class="ai-opp-tekst">' + escHtml(a.utbyttehistorikk_tekst) + '</p></div>'
        : ''}
      ${modalKontoer(a)}
      <div class="mt-3">
        <p class="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-2">Risiko og investorprofil</p>
        ${modalInvestorProfil(a)}
      </div>
      ${modalSektorArtikler(a)}
    </div>

    <!-- ── UTBYTTE ── -->
    <div class="modal-panel skjult" id="mp-utbytte">
      <div class="grid grid-cols-2 gap-3 mb-4">
        ${modalKort('Utbytteyield' + ((yieldErDelaar(a) && !delaarMotbevist(a)) ? ' <span class="font-normal normal-case opacity-70">usikker</span>' : ''), '<span class="' + yieldKlasse(a.utbytte_yield) + '">' + fmtPst(a.utbytte_yield, 2) + '</span>')}
        ${modalKort(a.snitt_yield_5ar > 0 ? snittNavn(a) : 'Snitt yield', a.snitt_yield_5ar > 0 ? '<span class="' + yieldKlasse(a.snitt_yield_5ar) + '">' + fmtPst(a.snitt_yield_5ar, 2) + '</span>' : '—')}
        ${modalKort('Utbytte/aksje' + (arsrateMerke(a)
            ? ' <span class="font-normal normal-case opacity-70">' + arsrateMerke(a) + '</span>'
            : (yieldErDelaar(a) && !delaarMotbevist(a))
            ? ' <span class="font-normal normal-case opacity-70">usikker</span>'
            : ['Kvartalsvis','Halvårlig','Månedlig'].includes(a.frekvens)
            ? ' <span class="font-normal normal-case opacity-70">annualisert</span>' : ''),
          a.utbytte_per_aksje > 0 ? fmt(a.utbytte_per_aksje) + ' ' + escHtml(a.valuta) : '—')}
        ${sisteUtbytteKort(a)}
        ${modalKort('Payout ratio', '<span class="' + payoutKlasse(a.payout_ratio) + '">' + (a.payout_ratio > 0 ? fmtPst(a.payout_ratio, 0) : '—') + '</span>')}
        ${modalKort('Utbyttevekst 5 år', '<span class="' + vekstKlasse(vekst5arVist(a)) + '">' + vekstTekst(a) + '</span>')}
        ${modalKort('År m/utbytte', a.ar_med_utbytte > 0 ? a.ar_med_utbytte + ' år' : '—')}
      </div>
      ${modalDelaarVarsel(a)}${modalEkstraordinaerNote(a)}
      ${modalBetaltBoks(a)}${modalKapitalNote(a)}
      <div class="rounded-lg border border-gray-200 dark:border-gray-700 overflow-hidden mb-4">
        <div class="bg-gray-50 dark:bg-gray-800/60 px-4 py-3">
          <h3 class="font-semibold text-sm text-gray-900 dark:text-gray-100">Viktige datoer</h3>
        </div>
        <div class="p-4 space-y-2 text-sm">
          <div class="flex justify-between">
            <span class="text-gray-500">Ex-dato</span>
            <span class="font-medium ${_exKlasse}">
              ${a.ex_dato ? formaterDato(a.ex_dato) : '—'}
              ${_exDatoTekst ? '<span class="text-xs">(' + _exDatoTekst + ')</span>' : ''}
            </span>
          </div>
          ${exForbeholdGjelder(a) ? `<p class="text-xs text-amber-700 dark:text-amber-400">Utbyttet er foreslått, ikke vedtatt — det utbetales forutsatt at generalforsamlingen${exForbeholdGjelder(a) !== 'ukjent' ? ' ' + escHtml(formaterDato(exForbeholdGjelder(a))) : ''} godkjenner det.</p>` : ''}
          <div class="flex justify-between">
            <span class="text-gray-500">Betalingsdato</span>
            <span class="font-medium">${a.betaling_dato ? formaterDato(a.betaling_dato) : '—'}</span>
          </div>
          ${a.rapport_dato ? `
          <div class="flex justify-between pt-1 border-t border-gray-100 dark:border-gray-800">
            <span class="text-gray-500">Neste kvartalsrapport</span>
            <span class="font-medium text-gray-900 dark:text-gray-100">${formaterDato(a.rapport_dato)}</span>
          </div>` : ''}
          <div class="flex justify-between">
            <span class="text-gray-500">Frekvens</span>
            ${frekvensBadge(a) || '<span class="font-medium">—</span>'}
          </div>
        </div>
      </div>
      ${historiskChart(a)}
      ${scoreForklaring(a)}
    </div>

    <!-- ── NØKKELTALL ── -->
    <div class="modal-panel skjult" id="mp-nokkeltall">
      <div class="rounded-lg border border-gray-200 dark:border-gray-700 overflow-hidden text-sm">
        ${[
          ['Kurs',             fmt(a.pris) + ' ' + a.valuta],
          ['Markedsverdi',     a.markedsverdi_mrd > 0 ? fmtTall(a.markedsverdi_mrd, 1) + ' mrd NOK' : '—'],
          ['P/E',              a.pe_ratio > 0 ? a.pe_ratio.toFixed(1).replace('.', ',') : '—'],
          ['P/B',              a.pb_ratio > 0 ? a.pb_ratio.toFixed(1).replace('.', ',') : '—'],
          ['52 ukers høy',     a['52u_hoy'] > 0 ? fmt(a['52u_hoy']) + ' ' + a.valuta : '—'],
          ['52 ukers lav',     a['52u_lav'] > 0 ? fmt(a['52u_lav']) + ' ' + a.valuta : '—'],
          ['Direkteavkastning',a.utbytte_yield > 0 ? fmtPst(a.utbytte_yield, 2) : '—'],
          [`${snittNavn(a)} yield`, a.snitt_yield_5ar > 0 ? fmtPst(a.snitt_yield_5ar, 2) : '—'],
          ['Utbytte/aksje',    a.utbytte_per_aksje > 0 ? fmt(a.utbytte_per_aksje) + ' ' + a.valuta : '—'],
          ['Siste utbytte',    sisteUtbytteTekst(a)],   // escapes under, ikke to ganger
          ['Payout ratio',     a.payout_ratio > 0 ? fmtPst(a.payout_ratio, 0) : '—'],
          ['Utbyttevekst 5 år', vekstTekst(a, ' p.a.')],
          ['År m/utbytte',     a.ar_med_utbytte > 0 ? a.ar_med_utbytte + ' år' : '—'],
          ['Frekvens',             frekvensTekst(a)],
          ['Neste kvartalsrapport', a.rapport_dato ? formaterDato(a.rapport_dato) : '—'],
          ['Sektor',               a.sektor],
          ['Børs',                 a.bors],
        ].map(([k,v], i) =>
          '<div class="flex justify-between items-center px-4 py-2.5' + (i % 2 === 0 ? ' bg-gray-50 dark:bg-gray-800/50' : '') + '">' +
          '<span class="text-gray-500 dark:text-gray-400">' + escHtml(k) + '</span>' +
          '<span class="font-medium text-gray-900 dark:text-gray-100">' + escHtml(String(v)) + '</span>' +
          '</div>'
        ).join('')}
      </div>
    </div>

    <!-- ── KALKULATOR ── -->
    <div class="modal-panel skjult" id="mp-kalkulator">
      ${modalKalkulator(a)}
      ${notatSeksjon(a)}
    </div>
  `;

  const varApen = vinduApent(overlay);
  overlay.classList.remove('hidden');
  overlay.classList.add('flex');
  flyttFokusInn(overlay, varApen);

  kobleBetaltBoks(body, a);

  // Tab-system
  let _gjeldendePeriode = '1ar';
  body.querySelectorAll('.modal-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      body.querySelectorAll('.modal-tab').forEach(t => t.classList.remove('aktiv'));
      body.querySelectorAll('.modal-panel').forEach(p => p.classList.add('skjult'));
      tab.classList.add('aktiv');
      const panel = body.querySelector('#mp-' + tab.dataset.panel);
      if (panel) panel.classList.remove('skjult');
      // Re-tegn kursgraf når oversikt-fanen aktiveres igjen
      if (tab.dataset.panel === 'oversikt') {
        requestAnimationFrame(() => _tegnModalKursGraf(body, a, _gjeldendePeriode, _kursData));
      }
    });
  });

  // Kursgraf (Canvas) – tegnes ETTER modal vises så offsetWidth er korrekt.
  // Kursdata hentes etterspørselsdrevet fra data/kurs/{TICKER}.json, så
  // oppsettet skjer asynkront når dataene faktisk foreligger.
  const grafEl = body.querySelector('#kurs-graf-modal');
  let _kursData = null;
  if (grafEl) {
    hentKursHistorikk(a).then(kursData => {
      // Brukeren kan ha lukket modalen eller åpnet en annen aksje imens.
      if (!body.isConnected || !grafEl.isConnected) return;
      if (!Array.isArray(kursData) || kursData.length < 4) return;
      _kursData = kursData;

      // Samme navn og rekkefølge som periodeknappene på aksjesiden (TestEnGrafstil).
      const perioder = [['1 år','1ar'],['YTD','ytd'],['2 år','2ar'],['3 år','3ar'],['5 år','5ar']];
      grafEl.innerHTML =
        '<div class="flex gap-1 mb-2">' +
        perioder.map(([l,p]) => '<button data-kgp="' + p + '" class="kurs-periode-knapp' + (p==='1ar' ? ' aktiv' : '') + '">' + l + '</button>').join('') +
        '</div>' +
        '<div id="kurs-modal-header" class="flex justify-between items-baseline mb-1 text-sm"></div>' +
        '<canvas id="kurs-modal-canvas" style="display:block;border-radius:10px;width:100%;"></canvas>';

      requestAnimationFrame(() => _tegnModalKursGraf(body, a, _gjeldendePeriode, _kursData));
      grafEl.querySelectorAll('.kurs-periode-knapp').forEach(btn => {
        btn.addEventListener('click', () => {
          grafEl.querySelectorAll('.kurs-periode-knapp').forEach(b => b.classList.remove('aktiv'));
          btn.classList.add('aktiv');
          _gjeldendePeriode = btn.dataset.kgp;
          _tegnModalKursGraf(body, a, _gjeldendePeriode, _kursData);
        });
      });
    });
  }

  // Sett ?aksje= i URL slik at siden kan deles
  vinduIAdressen(a.ticker);

  // Notat + målpris: live-lagring
  const _malIn  = document.getElementById('modal-malpris');
  const _notIn  = document.getElementById('modal-notat');
  if (_malIn) {
    _malIn.addEventListener('change', () => {
      lagreAksjeData(a.ticker, { malPris: parseFloat(_malIn.value) || 0 });
      visOversikt();
    });
  }
  if (_notIn) {
    _notIn.addEventListener('input', () => {
      lagreAksjeData(a.ticker, { notat: _notIn.value });
    });
  }

  // Utbytte-kalkulator: live-oppdatering
  const _kalIn = document.getElementById('modal-kal-belop');
  if (_kalIn) {
    _kalIn.addEventListener('input', () => _oppdaterModalKalkulator(a));
    _oppdaterModalKalkulator(a);
  }
}

function modalKalkulator(a) {
  const harData = (a.pris > 0) && (a.utbytte_per_aksje > 0 || a.utbytte_yield > 0);
  if (!harData) return '';
  const fmtKr = v => new Intl.NumberFormat('nb-NO', { style: 'currency', currency: 'NOK', maximumFractionDigits: 0 }).format(v);
  const startBelop = 10000;
  const kurs = a.pris;
  const upa  = a.utbytte_per_aksje || 0;
  const antall = kurs > 0 ? Math.floor(startBelop / kurs) : 0;
  const utbAar = upa > 0 ? antall * upa : (a.utbytte_yield / 100) * (antall * kurs);
  return `
    <div class="mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
      <h3 class="text-sm font-semibold text-gray-800 dark:text-gray-200 mb-3">Beregn utbytte</h3>
      <div class="rounded-lg bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 p-4 space-y-3">
        <div class="flex items-center gap-3">
          <label class="text-xs text-gray-500 dark:text-gray-400 whitespace-nowrap">Invester (kr)</label>
          <input id="modal-kal-belop" type="number" min="1" step="1000" value="${startBelop}"
            class="filter-input flex-1 min-w-0 text-right font-semibold" />
        </div>
        <div class="grid grid-cols-3 gap-2 text-center text-xs">
          <div class="rounded-lg bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 p-2.5">
            <p class="text-gray-400 mb-0.5">Antall aksjer</p>
            <p id="modal-kal-antall" class="font-bold text-gray-900 dark:text-gray-100 text-base tabular-nums">${antall}</p>
            <p id="modal-kal-kurs" class="text-gray-400 mt-0.5">à ${fmt(kurs)} ${escHtml(a.valuta)}</p>
          </div>
          <div class="rounded-lg bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 p-2.5">
            <p class="text-gray-400 mb-0.5">Utbytte / år</p>
            <p id="modal-kal-aar" class="font-bold text-gray-900 dark:text-gray-100 text-base tabular-nums">${fmtKr(utbAar)}</p>
            <p id="modal-kal-mnd" class="text-gray-400 mt-0.5">${maanederTekst(a) ? 'Ex-dato i ' + escHtml(maanederTekst(a)) : fmtKr(utbAar / 12) + ' / mnd i snitt'}</p>
          </div>
          <div class="rounded-lg bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 p-2.5">
            <p class="text-gray-400 mb-0.5">Etter skatt</p>
            <p id="modal-kal-netto" class="font-bold text-gray-900 dark:text-gray-100 text-base tabular-nums">${fmtKr(utbAar * (1 - SKATTESATS * (1 - kapitalAndel(a))))}</p>
            <p class="text-gray-400 mt-0.5">${kapitalSkattTekst(a)}</p>
          </div>
        </div>
      </div>
    </div>`;
}

function _oppdaterModalKalkulator(a) {
  const input   = document.getElementById('modal-kal-belop');
  const antallEl = document.getElementById('modal-kal-antall');
  const aarEl   = document.getElementById('modal-kal-aar');
  const mndEl   = document.getElementById('modal-kal-mnd');
  const nettoEl = document.getElementById('modal-kal-netto');
  if (!input || !antallEl) return;

  const fmtKr = v => new Intl.NumberFormat('nb-NO', { style: 'currency', currency: 'NOK', maximumFractionDigits: 0 }).format(v);
  const belop  = parseFloat(input.value) || 0;
  const kurs   = a.pris || 0;
  const upa    = a.utbytte_per_aksje || 0;
  const antall = kurs > 0 ? Math.floor(belop / kurs) : 0;
  const utbAar = upa > 0 ? antall * upa : (a.utbytte_yield / 100) * (antall * kurs);

  antallEl.textContent = new Intl.NumberFormat('nb-NO').format(antall);
  aarEl.textContent    = fmtKr(utbAar);
  // Flatt årlig/12 antyder jevn månedsinntekt. 47 % av norske utbetalinger
  // ligger i mars–mai, så for de aller fleste er det usant. Har vi mønsteret,
  // si når pengene faktisk kommer; ellers merk snittet som et snitt.
  const mndTekst = maanederTekst(a);
  mndEl.textContent    = mndTekst ? 'Ex-dato i ' + mndTekst : fmtKr(utbAar / 12) + ' / mnd i snitt';
  nettoEl.textContent  = fmtKr(utbAar * (1 - SKATTESATS * (1 - kapitalAndel(a))));
}

// Etiketten under «Etter skatt». Tilbakebetaling av innbetalt kapital
// skattlegges ved salg, ikke ved utbetaling — «37,84 % skatt» ville vært feil.
function kapitalSkattTekst(a) {
  const andel = kapitalAndel(a);
  if (andel >= 0.999) return 'skatt utsatt til salg';
  if (andel > 0) return `37,84 % på ${Math.round((1 - andel) * 100)} % av beløpet`;
  return '37,84 % skatt';
}

function historiskChart(a) {
  const hist = a.historiske_utbytter;
  if (!hist || hist.length === 0) return '';

  const maxDiv = Math.max(...hist.map(h => h.utbytte));
  const iAar = new Date().getFullYear();

  const bars = hist.map(h => {
    const heightPct = maxDiv > 0 ? (h.utbytte / maxDiv * 100).toFixed(1) : 0;
    // yield kan være null når kurshistorikken mangler for året — 2020 Bulkers
    // har det for 2026. Uten vakten her kaster `.toFixed` og hele modalen
    // blir tom. SEO-malen skriver «—» i samme tilfelle.
    const yld = h.yield == null ? null : Number(h.yield);
    // Én farge for hele år, lysere for inneværende år, som bare er betalt
    // hittil (STYLE.md, tiltak 6). Grønt og blått etter yieldnivå leste som
    // kursutvikling, og 2026 så ut som et helt år.
    const erIAar = Number(h.ar) === iAar;
    const barColor = erIAar
      ? 'stolpe-hittil'
      : 'bg-gray-500 dark:bg-gray-400';
    return `
      <div class="flex flex-col items-center gap-0.5 flex-1 min-w-0 tabular-nums">
        <span class="text-xs text-gray-500 dark:text-gray-400">${yld == null ? '—' : fmtPst(yld, 1)}</span>
        <div class="w-full flex items-end rounded-t overflow-hidden" style="height:52px">
          <div class="w-full ${barColor} rounded-t transition-all" style="height:${heightPct}%"></div>
        </div>
        <span class="text-xs font-medium text-gray-700 dark:text-gray-300">${h.utbytte.toFixed(2).replace('.', ',')}</span>
        <span class="text-xs text-gray-400">${h.ar}${erIAar ? '<span class="block text-[10px] leading-tight">hittil</span>' : ''}</span>
      </div>`;
  }).join('');

  const snittHtml = a.snitt_yield_5ar > 0
    ? `<span class="text-xs text-gray-500 dark:text-gray-400">Snitt yield: <span class="font-semibold text-gray-700 dark:text-gray-300">${fmtPst(a.snitt_yield_5ar, 1)}</span></span>`
    : '';

  return `
    <div class="mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
      <div class="flex justify-between items-center mb-3">
        <span class="text-sm font-semibold text-gray-800 dark:text-gray-200">Historiske utbytter</span>
        ${snittHtml}
      </div>
      <div class="flex items-end gap-1.5">${bars}</div>
    </div>`;
}

// ── Fokus i vinduene ────────────────────────────────────────────────────────
// Et åpent vindu skal ha tastaturfokus, og Tab skal bli i det (aria-modal).
// Når det lukkes, går fokus tilbake til raden eller knappen som åpnet det.
const VINDU_IDER = ['modal-overlay', 'del-modal', 'qr-modal', 'utbytteaar-vindu'];
const FOKUSERBART = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';
let _fokusFoerVindu = null;

function vinduApent(el) { return !!el && !el.classList.contains('hidden'); }

function flyttFokusInn(overlay, varApen) {
  if (!varApen) {
    const el = document.activeElement;
    _fokusFoerVindu = { el, ticker: el?.closest?.('[data-ticker]')?.dataset.ticker || null };
  } else if (overlay.contains(document.activeElement)) {
    return;
  }
  // Selve vinduet, ikke lukkeknappen: da leser skjermleseren overskriften.
  (overlay.querySelector('#modal-content, [data-vindu-fokus]') || overlay.querySelector(FOKUSERBART))?.focus({ preventScroll: true });
}

function flyttFokusTilbake() {
  const { el, ticker } = _fokusFoerVindu || {};
  _fokusFoerVindu = null;
  // Listen kan være tegnet på nytt imens, og da finnes raden bare med ticker.
  const maal = el && el.isConnected && el !== document.body ? el
    : ticker ? [...document.querySelectorAll(`[data-ticker="${CSS.escape(ticker)}"][tabindex="0"]`)].find(x => x.offsetParent !== null) : null;
  maal?.focus({ preventScroll: true });
}

/** Neste element ved Tab i et vindu, eller null når nettleseren kan ta det selv. */
function nesteFokus(liste, aktiv, bakover) {
  if (!liste.length) return null;
  const i = liste.indexOf(aktiv);
  if (i < 0) return bakover ? liste[liste.length - 1] : liste[0];
  if (!bakover && i === liste.length - 1) return liste[0];
  if (bakover && i === 0) return liste[liste.length - 1];
  return null;
}

function holdFokusIVindu(e) {
  const vindu = VINDU_IDER.map(id => document.getElementById(id)).find(vinduApent);
  if (!vindu) return;
  const liste = [...vindu.querySelectorAll(FOKUSERBART)].filter(x => x.offsetParent !== null);
  const maal = nesteFokus(liste, document.activeElement, e.shiftKey);
  if (maal) { e.preventDefault(); maal.focus(); }
}

function skjulModal() {
  const overlay = document.getElementById('modal-overlay');
  overlay.classList.add('hidden');
  overlay.classList.remove('flex');
  flyttFokusTilbake();
}

function lukkModal() {
  skjulModal();
  vinduUtAvAdressen();   // fjerner ?aksje= uten å laste siden på nytt (faner.js)
}

// ── MODAL INIT (én gang) ───────────────────────────────────────────────────
function initModal() {
  const overlay = document.getElementById('modal-overlay');
  // Klikk på overlay-bakgrunn lukker modal
  overlay.addEventListener('click', e => { if (e.target === overlay) lukkModal(); });
  overlay.addEventListener('click', e => { if (e.target.closest('#modal-close')) lukkModal(); });
  // Del-knapp: kopier ?aksje= URL til clipboard
  overlay.addEventListener('click', e => {
    if (!e.target.closest('#modal-del')) return;
    const url = location.origin + location.pathname + location.search;
    navigator.clipboard.writeText(url).then(() => {
      const btn = e.target.closest('#modal-del');
      const orig = btn.innerHTML;
      btn.innerHTML = '<span class="text-xs font-semibold text-brand-600 dark:text-brand-400 px-1">Kopiert!</span>';
      setTimeout(() => { btn.innerHTML = orig; }, 2000);
    });
  });
  // Favoritt-toggle i modal
  overlay.addEventListener('click', e => {
    const btn = e.target.closest('.fav-btn');
    if (!btn) return;
    toggleFav(btn.dataset.ticker);
    oppdaterFavBtn();
    // Re-render stjernen inne i modal uten å lukke
    visModal(alleAksjer.find(x => x.ticker === btn.dataset.ticker));
    overlay.querySelector('.fav-btn')?.focus({ preventScroll: true });
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Tab') { holdFokusIVindu(e); return; }
    // Radene og kortene i listen åpnes med Enter, som med et klikk.
    if (e.key === 'Enter' && e.target.matches?.('[data-ticker][tabindex="0"]')) { e.preventDefault(); e.target.click(); return; }
    // ESC lukker alle modaler
    if (e.key !== 'Escape') return;
    // Aksje-modal
    const aksjeModal = document.getElementById('modal-overlay');
    if (aksjeModal && !aksjeModal.classList.contains('hidden')) { lukkModal(); return; }
    if (vinduApent(document.getElementById('utbytteaar-vindu'))) { lukkUtbytteaar(); return; }
    // Del-modal
    const delModal = document.getElementById('del-modal');
    if (delModal && !delModal.classList.contains('hidden')) { delModal.classList.add('hidden'); delModal.classList.remove('flex'); return; }
    // QR-modal
    const qrModal = document.getElementById('qr-modal');
    if (qrModal && qrModal.classList.contains('flex')) { qrModal.classList.remove('flex'); qrModal.classList.add('hidden'); }
  });
}

// `note` står på egen linje under tallet og kuttes ikke. Årstallet i «Siste
// utbytte» sto i parentes bak beløpet, og på 390 px kuttet `truncate` det til
// «0,2991 NOK (20…» for ELK, ALNG, NRC, BINT, BORR, HEX og KOA. Det er nettopp
// året som viser at utbetalingen er gammel (vedlikeholdet 2026-12-08).
function modalKort(label, value, note) {
  return `<div class="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 min-w-0">
    <p class="text-xs text-gray-500 dark:text-gray-400 mb-1">${label}</p>
    <p class="font-semibold text-gray-900 dark:text-gray-100 tabular-nums truncate">${value}</p>${note
      ? `\n    <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">${note}</p>` : ''}
  </div>`;
}

// Kortet «Siste utbytte» i aksjemodalen: beløpet, og året på egen linje når
// det ikke er betalt noe siste 12 måneder (samme regel som sisteUtbytteTekst).
function sisteUtbytteKort(a) {
  if (!a || !(a.siste_utbytte > 0)) return modalKort('Siste utbytte', '—');
  const tekst = fmtUtbytte(a.siste_utbytte) + ' ' + (a.valuta || 'NOK');
  const aar = Array.isArray(a.utbytteaar) && a.utbytteaar.length ? Math.max(...a.utbytteaar) : null;
  return modalKort('Siste utbytte', escHtml(tekst),
    aar && a.utbytte_12m === 0 ? 'sist betalt i ' + aar : '');
}


function fmt(v) {
  if (v == null || v === 0) return '—';
  return Number(v).toLocaleString('nb-NO', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

// Tall med norsk tusenskille og fast antall desimaler: «1 030,3». Til
// markedsverdi, der «1030,3 mrd» manglet tusenskillet.
function fmtTall(v, desimaler = 1) {
  const n = Number(v);
  if (v == null || !Number.isFinite(n)) return '—';
  return n.toLocaleString('nb-NO', { minimumFractionDigits: desimaler, maximumFractionDigits: desimaler });
}

// «1 aksje», «2 aksjer». Seksjonene i oversikten og sektorkortene sa
// «1 aksjer» (20.10.2026).
function aksjerTekst(n) {
  return `${n} aksje${n === 1 ? '' : 'r'}`;
}

// Prosent til synlig tekst: «3,48 %», med desimalkomma og hardt mellomrom
// (STYLE.md). Appen skrev både «3,48%» og «61.3%» før 20.10.2026, ofte på
// samme kort. Fortegnet står foran som før (`+` legges til av kallstedet),
// negative tall får minustegn. Aldri til CSS eller SVG: der gjør kommaet
// verdien ugyldig.
function fmtPst(v, desimaler = 2) {
  const n = Number(v);
  if (v == null || !Number.isFinite(n)) return '—';
  const tall = Math.abs(n).toLocaleString('nb-NO', {
    minimumFractionDigits: desimaler, maximumFractionDigits: desimaler,
  });
  return (n < 0 && tall.replace(/[0,\s]/g, '') !== '' ? '\u2212' : '') + tall + '\u00a0%';
}

// «Siste utbytte» med året når det ikke er betalt noe de siste 12 månedene.
// Uten året leste OTECs 21,00 kr fra 2022 og BINTs 6 958 kr fra 2016 —
// justert for en spleis — som ferske tall (2026-10-06).
function sisteUtbytteTekst(a) {
  if (!a || !(a.siste_utbytte > 0)) return '—';
  const tekst = fmtUtbytte(a.siste_utbytte) + ' ' + (a.valuta || 'NOK');
  const aar = Array.isArray(a.utbytteaar) && a.utbytteaar.length ? Math.max(...a.utbytteaar) : null;
  return aar && a.utbytte_12m === 0 ? `${tekst} (${aar})` : tekst;
}

// Utbytte per aksje med inntil fire desimaler. DNO betalte 0,375 og fmt()
// viste 0,38 — et beløp selskapet aldri har betalt.
function fmtUtbytte(v) {
  if (v == null || v === 0) return '—';
  return Number(v).toLocaleString('nb-NO', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

// Hele døgn fra i dag til datoen, regnet i lokal tid. Math.ceil på
// millisekunder ga én dag for mye etter at sommertiden sluttet: 9. november
// sett fra 20. oktober er 20 døgn og én time, og ENH sto «om 21 d»
// (20.10.2026). Avrunding tar bort timen begge veier.
function dagerTil(dato, idag = new Date()) {
  if (!dato) return null;
  const d = dato instanceof Date ? new Date(dato) : new Date(String(dato).slice(0, 10) + 'T00:00:00');
  if (isNaN(d)) return null;
  const fra = new Date(idag);
  fra.setHours(0, 0, 0, 0);
  d.setHours(0, 0, 0, 0);
  return Math.round((d - fra) / 86400000);
}

// «9. nov.» i inneværende år, ellers «9. nov. 2027». Til tabellen, der
// årstallet tok plass i hver rad uten å si noe.
function datoKort(str, idag = new Date()) {
  if (!str) return '—';
  const d = new Date(String(str).slice(0, 10) + 'T00:00:00');
  if (isNaN(d)) return '—';
  const opt = d.getFullYear() === idag.getFullYear()
    ? { day: 'numeric', month: 'short' }
    : { day: 'numeric', month: 'short', year: 'numeric' };
  return d.toLocaleDateString('nb-NO', opt);
}

// «i dag», «i morgen» eller «om 5 dager».
function dagerTilTekst(n) {
  if (n == null || n < 0) return '';
  return n === 0 ? 'i dag' : n === 1 ? 'i morgen' : `om ${n} dager`;
}

function formaterDato(str) {
  if (!str) return '—';
  const d = new Date(str);
  return d.toLocaleDateString('nb-NO', { day: 'numeric', month: 'short', year: 'numeric' });
}

// Utbetalinger per år. «Årlig» og «Uregelmessig» står med vilje ikke her:
// for dem er én utbetaling lik et helt år, så regelen under kan ikke si noe.
const UTBETALINGER_PR_AAR = { 'Månedlig': 12, 'Kvartalsvis': 4, 'Halvårlig': 2 };

/**
 * Er den viste årsraten i virkeligheten en delsum av et år?
 *
 * utbytte_per_aksje skal dekke et helt år, så for en aksje som betaler flere
 * ganger i året kan den ikke være mindre enn én enkelt utbetaling. Er den
 * det, er yielden på kortet for lav.
 *
 * Speiler `yield_er_delaar()` i scripts/fetch_stocks.py — samme regel, to
 * språk. Endres den ene må den andre følge etter; tests/ui.test.js sjekker
 * dem mot de samme tilfellene.
 */
function yieldErDelaar(a) {
  if (!a || !(a.frekvens in UTBETALINGER_PR_AAR)) return false;
  const upa = Number(a.utbytte_per_aksje) || 0;
  const siste = Number(a.siste_utbytte) || 0;
  return upa > 0 && upa < siste;
}

/**
 * Børsens oppdeling av siste utbetaling — men bare når den beviselig gjelder
 * den utbetalingen. Speiler `utbyttesplitt_stemmer()` i fetch_stocks.py.
 *
 * Summen er vakten: stemmer ordinært + ekstraordinært med siste_utbytte,
 * beskriver meldingen den utbetalingen. Ellers kan den være fra et annet år
 * eller i en annen valuta, og da viser vi ingenting.
 */
function utbyttesplittStemmer(a) {
  if (!a || !a.utbyttesplitt || typeof a.utbyttesplitt !== 'object') return null;
  const ordi = Number(a.utbyttesplitt.ordinaert) || 0;
  const ekstra = Number(a.utbyttesplitt.ekstraordinaert) || 0;
  const siste = Number(a.siste_utbytte) || 0;
  // ordi === 0 er gyldig: hele utbetalingen er da klassifisert som ekstraordinær.
  if (ordi < 0 || ekstra <= 0 || siste <= 0) return null;
  if (Math.abs((ordi + ekstra) - siste) / siste <= 0.01) {
    return { ordinaert: ordi, ekstraordinaert: ekstra,
             valuta: a.utbyttesplitt.valuta || a.valuta || 'NOK', kunAndel: false };
  }
  // Summen stemmer ikke — men utbyttet kan være erklært i en annen valuta enn
  // vi lagrer. WAWI erklærer USD 0,37 + 0,24 mens vi har 5,75 NOK. Vi regner
  // ikke om; forholdet mellom delene er valutauavhengig og er det vi kan si.
  // Da trengs en annen kobling til riktig utbetaling: meldingen må være
  // publisert i en måned aksjen faktisk gikk ex-utbytte i.
  if (!_meldingPasserUtbetaling(a, a.utbyttesplitt.melding_dato)) return null;
  return { ordinaert: ordi, ekstraordinaert: ekstra,
           valuta: a.utbyttesplitt.valuta || '', kunAndel: true };
}

/** Ble børsmeldingen publisert i en måned aksjen faktisk gikk ex-utbytte i? */
function _meldingPasserUtbetaling(a, meldingDato) {
  if (!meldingDato || String(meldingDato).length < 7) return false;
  const aar = parseInt(String(meldingDato).slice(0, 4), 10);
  const mnd = parseInt(String(meldingDato).slice(5, 7), 10);
  if (!aar || !mnd) return false;
  const rad = (a.historiske_utbytter || []).find(h => h && Number(h.ar) === aar);
  if (!rad || !Array.isArray(rad.maaneder)) return false;
  return rad.maaneder.map(Number).includes(mnd);
}

/**
 * Hva selskapet faktisk har betalt så langt i inneværende år, eller null.
 *
 * Speiler `utbetalt_hittil()` i scripts/fetch_stocks.py. To vakter må følge
 * med: ingen rad for i år gir null (i januar har de fleste ikke betalt ennå,
 * og fjorårets total må ikke merkes «hittil i år»), og et beløp over det
 * dobbelte av kursen forkastes — 2020 Bulkers står med 132,66 kr på en aksje
 * som koster 4,06 etter kapitalutdelingen, og den summen er ikke et
 * utbyttetotal.
 */
/**
 * «mai og november» — månedene aksjen typisk betaler i, som prosa.
 *
 * Speiler `_maaneder_tekst()` i scripts/fetch_stocks.py. Tom streng når vi ikke
 * har et mønster, slik at kalleren kan falle tilbake på noe annet i stedet for
 * å skrive en halv setning.
 */
function maanederTekst(a) {
  const MND = ['januar','februar','mars','april','mai','juni',
               'juli','august','september','oktober','november','desember'];
  const m = Array.isArray(a && a.utbetalingsmaaneder) ? a.utbetalingsmaaneder : [];
  const navn = [...new Set(m.map(x => Number(x) - 1))]
    .filter(i => Number.isInteger(i) && i >= 0 && i <= 11)
    .sort((x, y) => x - y)
    .map(i => MND[i]);
  if (!navn.length) return '';
  if (navn.length === 1) return navn[0];
  if (navn.length > 4) return `${navn.length} måneder i året`;
  return navn.slice(0, -1).join(', ') + ' og ' + navn[navn.length - 1];
}

/**
 * Aksjer som pleier å gå ex-utbytte i måned `mnd` (1–12) — for kortet «Måneder
 * uten ex-dato» i porteføljen.
 *
 * Dette er et filter på observerte fakta, ikke en anbefaling, og kriteriene er
 * valgt så det ikke kan påstå mer enn dataene bærer:
 *
 * - **Måneden må stå i `utbetalingsmaaneder`**, som krever at den går igjen i
 *   minst to år. Et engangsutbytte i juli gjør ikke juli til en ex-måned.
 * - **Selskapet må ha betalt siste 12 måneder.** Et stoppet utbytte (REACH,
 *   MGN) har fortsatt et gammelt mønster, men ingen grunn til å stå her.
 * - **Betalt beløp over 2× kursen utelukkes**, samme grense som Sjekk 9 og
 *   utbyttePerioder(). 2020 Bulkers betaler månedlig og ville ellers stått
 *   øverst i alle tolv måneder med en «yield» på over 2 000 %.
 *
 * Sortert etter hvor lenge rekken har holdt, så etter betalt yield: spørsmålet
 * kortet svarer på er «hvem går pålitelig ex i denne måneden», ikke «hvem
 * betaler mest». Viser betalt yield, ikke anslaget — se vistOverBetalt().
 */
function aksjerMedExIMaaned(aksjer, mnd, ekskluder) {
  const ut = [];
  (aksjer || []).forEach(a => {
    if (!a || (ekskluder && ekskluder.has(a.ticker))) return;
    const m = Array.isArray(a.utbetalingsmaaneder) ? a.utbetalingsmaaneder.map(Number) : [];
    if (!m.includes(mnd)) return;
    const pris = Number(a.pris) || 0;
    const betalt = Number(a.utbytte_12m) || 0;
    if (pris <= 0 || betalt <= 0 || betalt > 2 * pris) return;
    const r = utbytteRekke(a);
    ut.push({
      ticker: a.ticker,
      navn: a.navn || a.ticker,
      rekke: r ? r.rad : null,
      betaltYield: Math.round(betalt / pris * 10000) / 100,
      maaneder: maanederTekst(a),
    });
  });
  return ut.sort((x, y) => (y.rekke || 0) - (x.rekke || 0)
    || y.betaltYield - x.betaltYield
    || x.ticker.localeCompare(y.ticker));
}

function utbetaltHittil(a) {
  if (!a) return null;
  const pris = Number(a.pris) || 0;
  if (pris <= 0) return null;
  const aar = new Date().getFullYear();
  const h = (a.historiske_utbytter || []).find(x => x && Number(x.ar) === aar);
  if (!h) return null;
  const belop = Number(h.utbytte) || 0;
  const yld = h.yield == null ? null : Number(h.yield);
  if (belop <= 0 || yld === null || !isFinite(yld) || belop > 2 * pris) return null;
  const mnd = Array.isArray(h.maaneder) ? h.maaneder.length : 0;
  return { ar: aar, belop, antall: mnd, yield: yld };
}

/**
 * Forbeholdet under nøkkeltallene i modalen. Tom streng når det ikke gjelder.
 *
 * Sier hva som er observert, hvorfor, og hvilken vei feilen går — men oppgir
 * bevisst ikke et korrigert årstall. Vi vet ikke hva det er, og et gjettet
 * tall ville vært samme feil om igjen. Til slutt det vi faktisk vet: summen
 * som allerede er utbetalt i år. Samme tekst som på aksjesiden.
 */
/**
 * Motbeviser børsmeldingen at årsraten er et delår?
 *
 * Speiler `delaar_motbevist()` i fetch_stocks.py. yieldErDelaar() slutter fra
 * «årsraten er mindre enn én utbetaling» at raten dekker et delår — men den
 * slutningen forutsetter at utbetalingen var ordinær. Var en del av den
 * ekstraordinær, faller den: en engangsutdeling kan godt overstige et helt års
 * ordinære utbytte uten at årsraten er feil.
 */
function delaarMotbevist(a) {
  const splitt = utbyttesplittStemmer(a);
  // Med bare et forholdstall står beløpene i ulik valuta, og subtraksjonen
  // under er meningsløs. Da har vi ikke grunnlag for å motbevise noe.
  if (!splitt || splitt.kunAndel) return false;
  const upa = Number(a.utbytte_per_aksje) || 0;
  const siste = Number(a.siste_utbytte) || 0;
  return upa >= (siste - splitt.ekstraordinaert);
}

/**
 * Forbeholdet under nøkkeltallene i modalen. Tom streng når det ikke gjelder.
 *
 * Sier hva som er observert, hvorfor, og hvilken vei feilen går — men oppgir
 * bevisst ikke et korrigert årstall. Til slutt det vi faktisk vet: summen som
 * allerede er utbetalt i år. Samme tekst som på aksjesiden.
 *
 * Har børsmeldingen motbevist premisset, byttes hele boksen ut med en nøytral
 * forklaring — da er yielden ikke for lav, og en advarsel ville vært usann.
 */
/**
 * Sier fra når en høy direkteavkastning inneholder et ekstraordinært utbytte.
 * Speiler `lag_ekstraordinaer_note()` i scripts/fetch_stocks.py. Tom streng når
 * delårsvarselet alt gjelder — to bokser om samme utbetaling ville vært støy.
 */
// ── Faktisk betalt utbytte ──────────────────────────────────────────────────
// Speiler utbytte_perioder() og vist_over_betalt() i scripts/fetch_stocks.py.
// Hovedtallet er et anslag; dette er summen av utbetalingene, og kan derfor
// ikke finne opp et utbytte. Samme testtilfeller i ui.test.js og
// test_fetch_stocks.py holder de to kopiene like.
const BETALT_ANTALL_AR = 5;
const VIST_OVER_BETALT_PP = 1.0;
const VIST_OVER_BETALT_ANDEL = 0.3;

/** Snitt per år betalt: siste 12 mnd og siste 1–5 hele kalenderår. */
function utbyttePerioder(a) {
  if (!a || a.utbytte_12m == null || !a.utbytte_per_ar) return [];
  const perAr = a.utbytte_per_ar;
  if (!Object.keys(perAr).length) return [];
  const pris = Number(a.pris) || 0;
  const forste = a.utbytte_forste_ar;
  const rad = (periode, belop, vindu, onsket) => ({
    periode,
    belop: Math.round(belop * 100) / 100,
    // Over 2× kursen er nesten alltid en engangsutdeling — samme grense som
    // utbetaltHittil() og Sjekk 9.
    // Ett år i snittet over 2× kursen gir også null: HUNTs 5-årssnitt ble
    // 115,86 % av utdelinger fra før spleisen i 2023 (22.11.2026). Samme regel
    // som utbytte_perioder() i fetch_stocks.py.
    yield: pris > 0 && belop <= 2 * pris
      && !(vindu || []).some(y => (Number(perAr[String(y)]) || 0) > 2 * pris)
      // Årene før `snitt_fra_aar` er fra en virksomhet selskapet har solgt.
      && !(vindu && Math.min(...vindu) < (a.snitt_fra_aar || 0))
      ? Math.round(belop / pris * 10000) / 100 : null,
    fra: vindu ? Math.min(...vindu) : null,
    til: vindu ? Math.max(...vindu) : null,
    arBrukt: vindu ? vindu.length : null,
    arOnsket: onsket ?? null,
  });
  const ut = [rad('12m', Number(a.utbytte_12m) || 0)];
  const ar = Object.keys(perAr).map(Number).sort((x, y) => y - x);
  for (let n = 1; n <= BETALT_ANTALL_AR; n++) {
    const vindu = ar.slice(0, n).filter(y => forste == null || y >= forste);
    if (!vindu.length) break;
    const snitt = vindu.reduce((s, y) => s + (Number(perAr[String(y)]) || 0), 0) / vindu.length;
    ut.push(rad(String(n), snitt, vindu, n));
  }
  return ut;
}

// ── HVA OM JEG HADDE KJØPT? ─────────────────────────────────────────────────
// En ukes kursendring større enn dette (opp eller ned) er et brudd i serien —
// en splitt, en spleis eller en kapitalutdeling — ikke en kursbevegelse.
// BINT spleiset aksjen i februar 2026; 2020 Bulkers falt fra 117 til 3 i én uke
// etter at alle skipene var solgt og pengene delt ut.
const HVIS_BRUDD_FAKTOR = 3;

/**
 * Hva et kjøp i begynnelsen av `startAar` ville vært verdt i dag: kursendring
 * pluss utbytte mottatt, mot samme beløp i OSEBX.
 *
 * Bare tall vi har målt, og ellers et ærlig nei:
 * - **Ujustert kurs** fra data/kurs/{TICKER}.json. En utbyttejustert kurs ville
 *   talt utbyttet to ganger — det var grafen som viste DNB +120 % mot faktisk
 *   +51 % før 26.09.2026.
 * - **Utbytte per kalenderår etter ex-dato** fra `utbytte_per_ar`, og hittil i
 *   år fra `historiske_utbytter`. Ingen gjetning om datoer innenfor året.
 * - **Hele aksjer.** Det som ikke rekker til én aksje til, blir liggende.
 * - **Ikke reinvestert, før skatt.** OSEBX er en totalavkastningsindeks der
 *   utbyttet er reinvestert, så sammenligningen favoriserer indeksen litt når
 *   utbyttet er høyt. Det står i teksten.
 * - **Brudd i serien gir intet svar** (se HVIS_BRUDD_FAKTOR), og det samme gjør
 *   et utbytte over 2× kursen — samme grense som Sjekk 9.
 *
 * Returnerer et resultatobjekt, eller `{ feil }` med en forklaring som kan vises.
 */
function beregnHvisKjopt(a, kurs, osebx, belop, startAar, iDag) {
  const idag = iDag || new Date();
  const iAar = idag.getFullYear();
  if (!a || !Array.isArray(kurs) || !kurs.length) return { feil: 'Vi har ingen kurshistorikk for denne aksjen.' };
  if (!(belop > 0)) return { feil: 'Skriv inn et beløp.' };
  if (!Number.isInteger(startAar) || startAar < 1900) return { feil: 'Velg et år.' };
  const fra = `${startAar}-01-01`;
  const i0 = kurs.findIndex(p => p.d >= fra);
  // Serien må dekke begynnelsen av året — ellers ville «kjøpt i 2021» vært
  // kjøpt i oktober 2021, og utbyttet fra våren regnet med likevel.
  if (i0 < 0 || i0 === 0 && kurs[0].d > `${startAar}-01-14`) {
    return { feil: `Kurshistorikken vår går ikke tilbake til begynnelsen av ${startAar}.` };
  }
  const periode = kurs.slice(i0);
  for (let i = 1; i < periode.length; i++) {
    const r = periode[i].k / periode[i - 1].k;
    if (!(r > 0) || r > HVIS_BRUDD_FAKTOR || r < 1 / HVIS_BRUDD_FAKTOR) {
      return { feil: `Kursserien har et brudd rundt ${formaterDato(periode[i].d)} — trolig en aksjesplitt, spleis eller kapitalutdeling. Da blir en sammenligning over perioden misvisende, så vi viser den ikke.` };
    }
  }
  const startKurs = periode[0].k;
  const sluttKurs = Number(a.pris) > 0 ? Number(a.pris) : periode[periode.length - 1].k;
  const antall = Math.floor(belop / startKurs);
  if (antall < 1) return { feil: `Beløpet rekker ikke til én aksje — kursen var ${fmt(startKurs)} kr i begynnelsen av ${startAar}.` };

  const perAr = a.utbytte_per_ar || {};
  const utbytte = [];
  for (let y = startAar; y <= iAar; y++) {
    let per;
    if (y < iAar) {
      if (perAr[String(y)] == null) {
        // Et år før selskapets første utbytte er null, ikke ukjent.
        if (a.utbytte_forste_ar != null && y < a.utbytte_forste_ar) per = 0;
        else return { feil: `Vi mangler utbyttetall for ${y} for denne aksjen.` };
      } else per = Number(perAr[String(y)]) || 0;
    } else {
      const h = (a.historiske_utbytter || []).find(x => x && Number(x.ar) === y);
      per = h ? Number(h.utbytte) || 0 : 0;
    }
    if (per > 2 * startKurs || per > 2 * sluttKurs) {
      return { feil: `Utbyttet i ${y} var større enn kursen — trolig en kapitalutdeling som gjør sammenligningen misvisende.` };
    }
    utbytte.push({ ar: y, perAksje: per, sum: per * antall, hittil: y === iAar });
  }

  const investert = antall * startKurs;
  const kursverdi = antall * sluttKurs;
  const utbytteSum = utbytte.reduce((s, u) => s + u.sum, 0);
  const total = kursverdi + utbytteSum;
  const startDato = periode[0].d;
  const aar = (idag - new Date(startDato + 'T00:00:00')) / (365.25 * 864e5);
  const pst = (total / investert - 1) * 100;
  let osebxRes = null;
  if (Array.isArray(osebx) && osebx.length) {
    const j0 = osebx.findIndex(p => p.d >= fra);
    if (j0 >= 0 && !(j0 === 0 && osebx[0].d > `${startAar}-01-14`)) {
      const faktor = osebx[osebx.length - 1].k / osebx[j0].k;
      osebxRes = { verdi: investert * faktor, pst: (faktor - 1) * 100, sluttDato: osebx[osebx.length - 1].d };
    }
  }
  return {
    startDato, startKurs, sluttKurs, antall, investert, kursverdi,
    kursPst: (sluttKurs / startKurs - 1) * 100,
    utbytte, utbytteSum, total, pst,
    aar,
    arligPst: aar >= 1 && total > 0 ? (Math.pow(total / investert, 1 / aar) - 1) * 100 : null,
    rest: belop - investert,
    osebx: osebxRes,
  };
}

// Kobles første gang fanen åpnes — da finnes aksjelisten.
let _hvisKoblet = false;

function initHvisKjopt() {
  const sel = document.getElementById('hvis-aksje');
  if (!sel) return;
  if (!_hvisKoblet) {
    _hvisKoblet = true;
    sel.innerHTML = [...(window.alleAksjer || [])]
      // Bare aksjer med minst én registrert utbetaling. BINT står med null i
      // alle år etter ISIN-byttet i februar 2026 — «0 kr mottatt» ville vært en
      // påstand om selskapet, ikke om dataene våre.
      .filter(a => a.utbytte_per_ar && (Object.values(a.utbytte_per_ar).some(v => v > 0) || a.utbytte_12m > 0))
      .sort((x, y) => x.ticker.localeCompare(y.ticker, 'nb'))
      .map(a => `<option value="${escHtml(a.ticker)}">${escHtml(a.ticker)} – ${escHtml(a.navn || '')}</option>`)
      .join('');
    if ([...sel.options].some(o => o.value === 'EQNR')) sel.value = 'EQNR';
    sel.addEventListener('change', () => visHvisKjopt(true));
    document.getElementById('hvis-aar')?.addEventListener('change', () => visHvisKjopt(false));
    document.getElementById('hvis-belop')?.addEventListener('input', () => visHvisKjopt(false));
    visHvisKjopt(true);
  }
}

async function visHvisKjopt(nyAksje) {
  const ut = document.getElementById('hvis-resultat');
  const ticker = document.getElementById('hvis-aksje')?.value;
  const a = (window.alleAksjer || []).find(x => x.ticker === ticker);
  if (!ut || !a) return;
  const aarSel = document.getElementById('hvis-aar');
  const [kurs, osebx] = await Promise.all([hentKursHistorikk(a), hentKursHistorikk({ ticker: 'OSEBX' })]);
  // Brukeren kan ha valgt en annen aksje mens vi ventet.
  if (document.getElementById('hvis-aksje')?.value !== ticker) return;

  const aar = hvisStartAar(kurs);
  if (nyAksje) {
    const valgt = Number(aarSel.value);
    aarSel.innerHTML = aar.length
      ? aar.map(y => `<option value="${y}">${y}</option>`).join('')
      : '<option value="">—</option>';
    aarSel.disabled = !aar.length;
    if (aar.length) aarSel.value = aar.includes(valgt) ? valgt : aar[0];
  }
  // Nylig noterte aksjer (DELIA, CMBTO, SOMA m.fl.) har ingen kurs fra starten
  // av et helt år. Da var årsvalget tomt, og Number('') ga «begynnelsen av 0».
  if (!aar.length) {
    const forste = Array.isArray(kurs) && kurs.length ? kurs[0].d : null;
    // Første år serien dekker fra starten av — og verktøyet krever ett helt år.
    const forsteAar = forste ? Number(forste.slice(0, 4)) + (forste > `${forste.slice(0, 4)}-01-14` ? 1 : 0) : null;
    ut.innerHTML = `<div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 text-sm text-gray-600 dark:text-gray-400">${forste
      ? `Kurshistorikken vår for ${escHtml(a.navn || a.ticker)} starter ${escHtml(formaterDato(forste))}. Verktøyet regner fra starten av et kalenderår og trenger minst ett helt år, så første mulige kjøpsår er ${forsteAar} — det kan velges fra januar ${forsteAar + 1}.`
      : `Vi har ingen kurshistorikk for ${escHtml(a.navn || a.ticker)}.`}</div>`;
    return;
  }
  const belop = parseFloat(document.getElementById('hvis-belop')?.value) || 0;
  const r = beregnHvisKjopt(a, kurs, osebx, belop, Number(aarSel.value));
  ut.innerHTML = r.feil
    ? `<div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 text-sm text-gray-600 dark:text-gray-400">${escHtml(r.feil)}</div>`
    : _hvisHtml(a, r);
}

function _hvisHtml(a, r) {
  const kr = v => Math.round(v).toLocaleString('nb-NO') + ' kr';
  const pst = v => (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('nb-NO', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '\u00a0%';
  const farge = v => (v >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400');
  const navn = escHtml(a.navn || a.ticker);
  const rader = r.utbytte.map(u => `
      <tr class="border-b border-gray-100 dark:border-gray-800 last:border-0">
        <td class="py-1.5">${u.ar}${u.hittil ? ' <span class="text-gray-400">(hittil)</span>' : ''}</td>
        <td class="py-1.5 text-right tabular-nums">${u.perAksje ? fmt(u.perAksje) + ' kr' : '0 kr'}</td>
        <td class="py-1.5 text-right tabular-nums font-medium">${kr(u.sum)}</td>
      </tr>`).join('');
  const osebx = r.osebx
    ? `<div class="flex items-center justify-between gap-3">
         <span class="text-gray-600 dark:text-gray-400">Samme beløp i OSEBX</span>
         <span class="text-right whitespace-nowrap shrink-0"><span class="font-semibold tabular-nums">${kr(r.osebx.verdi)}</span>
           <span class="block text-xs ${farge(r.osebx.pst)}">${pst(r.osebx.pst)}</span></span>
       </div>
       <p class="text-xs text-gray-500 dark:text-gray-400">${r.total >= r.osebx.verdi
          ? `${navn} har gitt <strong>${kr(r.total - r.osebx.verdi)}</strong> mer enn indeksen i perioden.`
          : `Indeksen har gitt <strong>${kr(r.osebx.verdi - r.total)}</strong> mer enn ${navn} i perioden.`}</p>`
    : '<p class="text-xs text-gray-500 dark:text-gray-400">Vi har ikke OSEBX-tall for perioden.</p>';

  return `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 shadow-sm space-y-4 text-sm">
      <div class="grid grid-cols-2 gap-3">
        <div>
          <p class="text-[11px] uppercase tracking-wide text-gray-400">Investert ${formaterDato(r.startDato)}</p>
          <p class="font-bold text-lg tabular-nums">${kr(r.investert)}</p>
          <p class="text-xs text-gray-500 dark:text-gray-400">${r.antall.toLocaleString('nb-NO')} aksjer à ${fmt(r.startKurs)} kr</p>
        </div>
        <div>
          <p class="text-[11px] uppercase tracking-wide text-gray-400">Verdt i dag</p>
          <p class="font-bold text-lg tabular-nums ${farge(r.pst)}">${kr(r.total)}</p>
          <p class="text-xs ${farge(r.pst)}">${pst(r.pst)}${r.arligPst != null ? ` · <span class="whitespace-nowrap">${pst(r.arligPst)} per år</span>` : ''}</p>
        </div>
      </div>
      <div class="space-y-1.5">
        <div class="flex justify-between gap-3"><span class="text-gray-600 dark:text-gray-400">Aksjene <span class="whitespace-nowrap">(kurs ${fmt(r.sluttKurs)} kr, ${pst(r.kursPst)})</span></span><span class="font-semibold tabular-nums whitespace-nowrap shrink-0">${kr(r.kursverdi)}</span></div>
        <div class="flex justify-between gap-3"><span class="text-gray-600 dark:text-gray-400">Utbytte mottatt</span><span class="font-semibold tabular-nums whitespace-nowrap shrink-0">${kr(r.utbytteSum)}</span></div>
      </div>
      <div class="pt-3 border-t border-gray-100 dark:border-gray-800 space-y-2">${osebx}</div>
      <details class="pt-1">
        <summary class="cursor-pointer text-xs font-medium text-brand-600 dark:text-brand-400">Utbytte år for år</summary>
        <table class="w-full text-xs mt-2">
          <thead><tr class="text-gray-400"><th class="text-left font-normal">År (ex-dato)</th><th class="text-right font-normal">Per aksje</th><th class="text-right font-normal">For ${r.antall.toLocaleString('nb-NO')} aksjer</th></tr></thead>
          <tbody>${rader}</tbody>
        </table>
      </details>
      <p class="text-[11px] text-gray-400 dark:text-gray-600 leading-relaxed">
        Kjøpt første handelsuke i ${r.startDato.slice(0, 4)} til ujustert kurs, hele aksjer${r.rest >= 1 ? ` (${kr(r.rest)} ble ikke brukt)` : ''}.
        Utbyttet er ikke reinvestert og regnet før skatt og kurtasje, etter året for ex-dato.
        OSEBX er en totalavkastningsindeks med utbyttet reinvestert. Historisk avkastning er ingen garanti for framtidig avkastning.
      </p>
    </div>`;
}

/** Startårene vi kan regne fra: serien må dekke begynnelsen av året, og minst ett helt år. */
function hvisStartAar(kurs, iDag) {
  if (!Array.isArray(kurs) || !kurs.length) return [];
  const iAar = (iDag || new Date()).getFullYear();
  const forste = Number(kurs[0].d.slice(0, 4));
  const ut = [];
  for (let y = forste; y < iAar; y++) {
    if (y === forste && kurs[0].d > `${y}-01-14`) continue;
    ut.push(y);
  }
  return ut;
}

// ── NYTT SIDEN SIST ─────────────────────────────────────────────────────────
// Et kort øverst i appen som sier hva som har endret seg for aksjene
// brukeren eier eller følger siden sist: en utbetaling som har gått ex, en ny
// ex-dato, en årsrate som er hevet eller satt ned, eller en selskapshendelse.
// 9. november 2026 firedoblet Solstad Offshore utbyttet og Stainless Tankers
// halverte det, og ingenting i appen sa fra til den som eide dem.
//
// Sammenligningen går mot et øyeblikksbilde i nettleseren (sist_sett). Det
// holder alle aksjene i katalogen, ikke bare brukerens, så en aksje som
// kjøpes senere, har noe å bli målt mot. Bildet byttes når brukeren trykker
// «Merk som sett»; til da viser kortet nettoendringen siden bildet ble tatt.

// Årsraten må flytte seg minst så mye før det er verdt en linje.
const NYTT_MIN_RATEENDRING = 0.05;
const NYTT_VIS_ANTALL = 6;
// Første gang appen åpnes, finnes det ikke noe bilde å måle mot. Kortet
// viser da utbetalinger fra så mange dager tilbake, og alle kommende
// ex-datoer. Før (frem til 10.11.2026) viste det ingenting, og brukeren
// kunne ikke se at funksjonen fantes før noe endret seg.
const NYTT_FORSTE_DAGER = 14;
// Bilder fra før denne versjonen ble tatt uten tilbakeblikk, og byttes.
const NYTT_BILDE_VERSJON = 2;

/** {TICKER: {r, ex, su, h}}: årsrate, ex-dato, siste utbetaling og hendelse. */
function oyeblikksbilde(aksjer) {
  const ut = {};
  (aksjer || []).forEach(a => {
    if (!a || !a.ticker) return;
    ut[a.ticker] = {
      r: Number(a.utbytte_per_aksje) || 0,
      ex: a.ex_dato || '',
      su: a.siste_utbytte_dato || '',
      h: gyldigHendelse(a.hendelse) ? a.hendelse.type : '',
    };
  });
  return ut;
}

/**
 * Bildet første gang: årsrate og hendelse som nå, men uten ex-dato og siste
 * utbetaling, og datert NYTT_FORSTE_DAGER tilbake. finnEndringer() melder da
 * utbetalinger i den perioden og alle kommende ex-datoer, men ingen
 * årsrateendring, siden vi ikke vet hva raten var.
 */
function forsteBilde(aksjer, idagIso) {
  const aksjerBilde = oyeblikksbilde(aksjer);
  Object.values(aksjerBilde).forEach(b => { b.ex = ''; b.su = ''; });
  const d = new Date(idagIso + 'T12:00:00');
  d.setDate(d.getDate() - NYTT_FORSTE_DAGER);
  return { v: NYTT_BILDE_VERSJON, tid: lokalIsoDato(d), aksjer: aksjerBilde };
}

/** Tickerne brukeren eier (alle porteføljer), har som favoritt eller i en liste. */
function mineTickere() {
  const mine = new Set();
  try {
    Object.values(hentPortefoljer()).forEach(pf => {
      Object.entries((pf && pf.beholdning) || {}).forEach(([t, n]) => {
        if (!t.startsWith('_') && Number(n) > 0) mine.add(t);
      });
    });
    hentFav().forEach(t => mine.add(t));
    (hentWatchlister() || []).forEach(w => (w && Array.isArray(w.tickers) ? w.tickers : []).forEach(t => mine.add(t)));
  } catch { /* uleselig lagring: ingen aksjer er «mine» */ }
  return mine;
}

/**
 * Endringene siden øyeblikksbildet, for tickerne i `mine`.
 *
 * `forrige` er {TICKER: {r, ex, su, h}} fra oyeblikksbilde(), `idagIso` og
 * `sidenIso` er lokale datoer. Returnerer [{ticker, navn, type, tekst}],
 * hendelser først. En aksje uten rad i `forrige` gir ingenting: det finnes
 * ikke noe å måle mot.
 */
function finnEndringer(forrige, aksjer, mine, idagIso, sidenIso) {
  const ut = [];
  const idag = new Date(idagIso + 'T00:00:00');
  (aksjer || []).forEach(a => {
    if (!a || !mine.has(a.ticker)) return;
    const f = (forrige || {})[a.ticker];
    if (!f) return;
    const n = oyeblikksbilde([a])[a.ticker];
    const legg = (type, tekst) => ut.push({ ticker: a.ticker, navn: a.navn || a.ticker, type, tekst });

    if (n.h && n.h !== (f.h || '')) legg('hendelse', HENDELSE_TITTEL[n.h]);

    // Har gått ex siden sist. Uten en tidligere dato å måle mot teller bare
    // utbetalinger etter at bildet ble tatt.
    const nyUtbetaling = n.su && n.su <= idagIso
      && (f.su ? n.su > f.su : !!sidenIso && n.su >= sidenIso);
    if (nyUtbetaling) {
      const belop = Number(a.siste_utbytte) > 0 ? ` med ${fmtUtbytte(a.siste_utbytte)} kr per aksje` : '';
      legg('utbetalt', `Gikk ex-utbytte ${datoKort(n.su, idag)}${belop}`);
    }

    if (n.ex && n.ex >= idagIso && n.ex !== (f.ex || '')) {
      const belop = Number(a.annonsert_utbytte) > 0 && a.annonsert_ex === a.ex_dato
        ? `: ${fmtUtbytte(a.annonsert_utbytte)} kr per aksje` : '';
      const forbehold = exForbeholdGjelder(a, idag) ? ' (foreslått, ikke vedtatt)' : '';
      legg('exdato', `Ny ex-dato ${datoKort(n.ex, idag)}${belop}${forbehold}`);
    }

    const gml = Number(f.r) || 0;
    if (gml > 0 && n.r > 0) {
      if (Math.abs(n.r - gml) / gml >= NYTT_MIN_RATEENDRING) {
        legg('rate', `Utbytte per aksje (årsrate) ${n.r > gml ? 'opp' : 'ned'} fra ${fmtUtbytte(gml)} til ${fmtUtbytte(n.r)} kr`);
      }
    } else if (gml > 0) {
      legg('rate', `Ingen årsrate lenger. Den var ${fmtUtbytte(gml)} kr per aksje`);
    } else if (n.r > 0) {
      legg('rate', `Årsrate ${fmtUtbytte(n.r)} kr per aksje. Før viste vi ingen`);
    }
  });
  const orden = { hendelse: 0, utbetalt: 1, exdato: 2, rate: 3 };
  return ut.sort((x, y) => orden[x.type] - orden[y.type] || x.ticker.localeCompare(y.ticker, 'nb'));
}

function nyttSidenSistHtml(endringer, sidenIso, idag = new Date()) {
  // Én rad per aksje: Solstad gikk ex og fikk ny årsrate samme uke, og to
  // rader med samme ticker leste som to aksjer.
  const grupper = [];
  endringer.forEach(e => {
    const g = grupper.find(x => x.ticker === e.ticker);
    if (g) g.linjer.push(e); else grupper.push({ ticker: e.ticker, navn: e.navn, linjer: [e] });
  });
  const rad = g => `<li><button type="button" data-ticker="${escHtml(g.ticker)}" title="${escHtml(g.navn)}"
      class="w-full text-left py-2 flex items-baseline gap-3 hover:bg-gray-50 dark:hover:bg-gray-800/50 rounded transition-colors">
      <span class="w-14 shrink-0 text-sm font-semibold text-gray-900 dark:text-gray-100">${escHtml(g.ticker)}</span>
      <span class="min-w-0 space-y-0.5">${g.linjer.map(e =>
        `<span class="block text-sm ${e.type === 'hendelse' ? 'text-amber-700 dark:text-amber-400' : 'text-gray-700 dark:text-gray-300'}">${escHtml(e.tekst)}</span>`).join('')}</span>
    </button></li>`;
  const forst = grupper.slice(0, NYTT_VIS_ANTALL);
  const resten = grupper.slice(NYTT_VIS_ANTALL);
  return `<div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 px-4 py-3 shadow-sm">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">Nytt siden sist</p>
        <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">For aksjene du eier eller følger, siden ${escHtml(datoKort(sidenIso, idag))}</p>
      </div>
      <button type="button" id="nss-sett" class="shrink-0 text-sm font-medium text-green-700 dark:text-green-400 hover:underline whitespace-nowrap">Merk som sett</button>
    </div>
    <ul class="mt-2 divide-y divide-gray-100 dark:divide-gray-800">${forst.map(rad).join('')}</ul>
    ${resten.length ? `<details class="border-t border-gray-100 dark:border-gray-800">
      <summary class="py-2 text-sm text-green-700 dark:text-green-400 cursor-pointer">Vis ${resten.length} til</summary>
      <ul class="divide-y divide-gray-100 dark:divide-gray-800">${resten.map(rad).join('')}</ul>
    </details>` : ''}
  </div>`;
}

function visNyttSidenSist() {
  const el = document.getElementById('nytt-siden-sist');
  if (!el || typeof hentSistSett !== 'function') return;
  const naa = oyeblikksbilde(alleAksjer);
  if (!Object.keys(naa).length) return;
  const idagIso = lokalIsoDato(new Date());
  const mine = mineTickere();
  const skjul = () => { el.classList.add('hidden'); el.innerHTML = ''; };
  // Ingen aksjer å følge: ingenting å vise, og ingen grunn til å ta et bilde.
  // Kommer det aksjer senere, får de tilbakeblikket som et første besøk.
  if (!mine.size) return skjul();
  let lagret = hentSistSett();
  if (!lagret || lagret.v !== NYTT_BILDE_VERSJON) {
    lagret = forsteBilde(alleAksjer, idagIso);
    lagreSistSett(lagret);
  }
  // Aksjer som er kommet til i katalogen siden bildet, legges inn som de står nå.
  let utvidet = false;
  Object.keys(naa).forEach(t => { if (!lagret.aksjer[t]) { lagret.aksjer[t] = naa[t]; utvidet = true; } });
  if (utvidet) lagreSistSett(lagret);

  const endringer = finnEndringer(lagret.aksjer, alleAksjer, mine, idagIso, lagret.tid);
  if (!endringer.length) return skjul();
  el.innerHTML = nyttSidenSistHtml(endringer, lagret.tid || idagIso);
  el.classList.remove('hidden');
  el.onclick = e => {
    if (e.target.closest('#nss-sett')) {
      lagreSistSett({ v: NYTT_BILDE_VERSJON, tid: idagIso, aksjer: oyeblikksbilde(alleAksjer) });
      return skjul();
    }
    const rad = e.target.closest('[data-ticker]');
    const aksje = rad && alleAksjer.find(a => a.ticker === rad.dataset.ticker);
    if (aksje) visModal(aksje);
  };
}

// ── PLASSEN TIL KORTENE ØVERST ─────────────────────────────────────────────
// «Nytt siden sist» og «Ditt utbytteår» kan først tegnes når dataene er lest,
// og tallkortene blir høyere med en portefølje. Alt under hoppet ned på hvert
// besøk. Appen husker derfor høydene, og skriptet i <head> på app/index.html
// holder av plassen fra første bilde.
const KORT_PLASS = ['nytt-siden-sist', 'utbytteaar-kort', 'tallkort', 'sparemaal-bar-wrapper'];
let _kortplassVakt = null;

function huskKortplass() {
  // På en annen fane er toppen skjult og alle høyder 0, og med «Vis N til» åpen
  // er kortet høyere enn det er neste gang. Ingen av delene er et mål.
  const topp = document.getElementById('oversikt-topp');
  if (!topp?.offsetHeight || topp.querySelector('details[open]')) return;
  const h = {};
  KORT_PLASS.forEach(id => { h[id] = document.getElementById(id)?.offsetHeight || 0; });
  try { localStorage.setItem('kort_plass', JSON.stringify({ bredde: innerWidth, h })); } catch { /* privat vindu */ }
}

/** Kortene er tegnet: slipp plassen, og følg med på høydene til neste besøk. */
function slippKortplass(tegnet) {
  document.getElementById('kort-plass')?.remove();
  if (!tegnet || _kortplassVakt || typeof ResizeObserver !== 'function') return;
  _kortplassVakt = new ResizeObserver(huskKortplass);
  KORT_PLASS.forEach(id => { const el = document.getElementById(id); if (el) _kortplassVakt.observe(el); });
}

const ANTALL_ORD = { 1: 'én', 2: 'to', 3: 'tre', 4: 'fire', 5: 'fem', 6: 'seks', 7: 'sju', 8: 'åtte', 9: 'ni', 10: 'ti' };

/**
 * Merkelappen ved «Utbytte/aksje» når årsraten er det selskapet har betalt.
 * «siste 12 mnd» når runden er lik 12-månedersvinduet, «siste fire
 * utbetalinger» når den ikke er det (SOFF hadde fem utbetalinger i vinduet og
 * fire i runden, 09.11.2026). Tom streng ellers. Samme regel som
 * arsrate_merke() i fetch_stocks.py.
 */
function arsrateMerke(a) {
  if (!a) return '';
  let merke;
  if (a.arsrate_kilde === 'betalt_12m') {
    merke = 'siste 12 mnd';
  } else if (a.arsrate_kilde === 'siste_utbetalinger') {
    const n = Number(a.arsrate_antall) || 0;
    merke = n > 1 ? `siste ${ANTALL_ORD[n] || n} utbetalinger` : 'siste utbetaling';
  } else if (a.arsrate_kilde === 'kunngjort') {
    // Én kunngjort utbetaling, ikke ganget opp (OKEA, 22.11.2026).
    return 'kunngjort utbetaling';
  } else if (a.arsrate_kilde === 'betalt_og_kunngjort') {
    // Betalt siden og kunngjort, for en delt årsutbetaling (Vistin, 22.11.2026).
    return 'betalt og kunngjort';
  } else if (a.arsrate_kilde === 'pause') {
    // Uten merket sto «annualisert» ved siden av 0 for en kvartalsvis betaler (Archer).
    return 'utdelinger på pause';
  } else if (a.arsrate_kilde === 'kun_engangs') {
    // Alt betalt siste 12 mnd var engangsutbytte (Borgestad, 22.11.2026).
    return 'bare engangsutbytte siste 12 mnd';
  } else {
    return '';
  }
  return merke + (a.arsrate_ekstra_trukket ? ', uten engangsutbytte' : '');
}

/** [vist, betalt] når vist yield ligger vesentlig over det som er betalt. */
function vistOverBetalt(a) {
  if (!a || a.utbytte_12m == null) return null;
  const pris = Number(a.pris) || 0;
  const vist = Number(a.utbytte_yield) || 0;
  if (pris <= 0 || vist <= 0) return null;
  const betalt = Number(a.utbytte_12m) / pris * 100;
  // 30 % over det betalte, ikke 30 % av det viste (STST, 18.10.2026).
  if (vist - betalt >= VIST_OVER_BETALT_PP
      && (betalt <= 0 || (vist - betalt) / betalt >= VIST_OVER_BETALT_ANDEL)) {
    return [Math.round(vist * 100) / 100, Math.round(betalt * 100) / 100];
  }
  return null;
}

function _betaltVisning(r) {
  const periode = r.periode === '12m' ? 'Siste 12 måneder'
    : r.periode === '1' ? `${r.til}`
    : `Snitt per år ${r.fra}–${r.til}`;
  const merknad = r.arBrukt != null && r.arBrukt < r.arOnsket
    ? `Utbytte i historikken bare fra ${r.fra}, så snittet dekker ${r.arBrukt} år.`
    : r.yield == null ? 'Beløpet, eller ett av årene i snittet, er over to ganger dagens kurs. Det er som regel en engangsutdeling eller et beløp fra før en spleis, og vises ikke som yield.' : '';
  return {
    periode,
    // Ikke fmt(): den skriver «—» for 0, og her er 0 et faktum — REACH har
    // betalt null de siste 12 månedene, og det skal stå, ikke en strek.
    belop: r.belop.toFixed(2).replace('.', ',') + ' kr',
    yield: r.yield == null ? '—' : fmtPst(r.yield, 2),
    merknad,
  };
}

function modalBetaltBoks(a) {
  const rader = utbyttePerioder(a);
  if (!rader.length) return '';
  if (!a.utbytte_12m && !Object.values(a.utbytte_per_ar || {}).some(v => v > 0)) return '';
  const ovb = vistOverBetalt(a);
  const forklaring = !ovb ? ''
    : !a.utbytte_12m
      ? `Direkteavkastningen over er ${fmt(ovb[0])}\u00a0%, men selskapet har ikke hatt noe utbytte med ex-dato de siste 12 månedene.`
      : a.arsrate_kilde === 'betalt_og_kunngjort'
      ? `Direkteavkastningen over er ${fmt(ovb[0])}\u00a0%. Den teller med utbetalingen som er kunngjort, men ennå ikke har gått ex. Det som er betalt de siste 12 månedene, tilsvarer ${fmt(ovb[1])}\u00a0% av dagens kurs.`
      : a.arsrate_kilde === 'siste_utbetalinger'
      ? `Direkteavkastningen over er ${fmt(ovb[0])}\u00a0% og bygger på ${(Number(a.arsrate_antall) || 0) > 1 ? `de ${ANTALL_ORD[a.arsrate_antall] || a.arsrate_antall} siste utbetalingene` : 'den siste utbetalingen'}. Den eldste av dem har ex-dato rett før tolvmånedersvinduet, så det som er betalt de siste 12 månedene, er lavere: ${fmt(ovb[1])}\u00a0% av dagens kurs.`
      : `Direkteavkastningen over er ${fmt(ovb[0])}\u00a0%. Det som faktisk er betalt de siste 12 månedene, tilsvarer ${fmt(ovb[1])}\u00a0% av dagens kurs.`;
  const v = _betaltVisning(rader[0]);
  const knapper = rader.map((r, i) =>
    `<button type="button" data-betalt-periode="${r.periode}" aria-pressed="${i === 0}"
       class="betalt-knapp px-2 py-1 text-xs rounded-md border ${i === 0
         ? 'bg-green-600 text-white border-green-600'
         : 'bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-300 border-gray-200 dark:border-gray-700'}">${r.periode === '12m' ? '12 mnd' : r.periode + ' år'}</button>`).join('');
  return `<div class="betalt-boks rounded-lg border border-gray-200 dark:border-gray-700 p-4 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">Faktisk betalt utbytte</p>
      ${forklaring ? `<p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed mb-2">${forklaring}</p>` : ''}
      <div class="betalt-velger flex flex-wrap gap-1 mb-3" role="group" aria-label="Velg periode">${knapper}</div>
      <p class="text-xs text-gray-500 dark:text-gray-400 betalt-periode">${v.periode}</p>
      <div class="flex items-baseline gap-3">
        <span class="text-lg font-semibold betalt-belop">${v.belop}</span>
        <span class="text-sm text-gray-500 dark:text-gray-400">per aksje per år ·</span>
        <span class="text-lg font-semibold betalt-yield">${v.yield}</span>
      </div>
      <p class="text-xs text-gray-500 dark:text-gray-400 mt-1 betalt-merknad">${v.merknad}</p>
      <p class="text-xs text-gray-400 dark:text-gray-500 mt-2">Summert etter ex-dato, inkludert eventuelle ekstraordinære utbytter. Yield mot dagens kurs.${supplertFotnote(a) ? ' ' + escHtml(supplertFotnote(a)) : ''}${saerutbytteFotnote(a) ? ' ' + escHtml(saerutbytteFotnote(a)) : ''}</p>
    </div>`;
}

// Utbetalinger Yahoo mangler og fetch_stocks.py har hentet fra børsmeldingen
// (suppler_utbytteserie()). Samme setning som supplert_fotnote() på aksjesiden.
// Speiler saerutbytte_fotnote() i fetch_stocks.py.
function saerutbytteFotnote(a, iDag) {
  const iaar = (iDag || new Date()).getFullYear();
  const saer = Object.entries(saerutbyttePerAr(a)).map(([y, v]) => [Number(y), v])
    .filter(([y]) => y >= iaar - 5 && y < iaar).sort((x, y) => x[0] - y[0]);
  if (!saer.length) return '';
  const ledd = saer.map(([y, v]) => `${fmtTall(v, 2)} kr i ${y}`);
  const liste = ledd.length === 1 ? ledd[0] : ledd.slice(0, -1).join(', ') + ' og ' + ledd[ledd.length - 1];
  const navn = snittNavn(a);
  return `Snittene her inkluderer særutbytte på ${liste}. ${navn.charAt(0).toUpperCase() + navn.slice(1)} i nøkkeltallene er regnet uten.`;
}

function supplertFotnote(a) {
  const liste = rader => {
    const datoer = rader.filter(s => s && s.ex_dato)
      .sort((x, y) => x.ex_dato.localeCompare(y.ex_dato))
      .map(s => formaterDato(s.ex_dato));
    if (!datoer.length) return null;
    return {
      tekst: datoer.length === 1 ? datoer[0]
        : datoer.slice(0, -1).join(', ') + ' og ' + datoer[datoer.length - 1],
      endelse: datoer.length > 1 ? 'ene' : 'en',
    };
  };
  const setninger = [];
  const lagt = liste(a.utbytte_supplert || []);
  if (lagt) setninger.push(`Utbetaling${lagt.endelse} med ex-dato ${lagt.tekst} mangler i Yahoos utbytteserie og er hentet fra selskapets melding til Oslo Børs.`);
  // Kronebeløpet selskapet selv fastsatte, der Yahoo hadde et foreløpig beløp
  // (korriger_med_nok_omregning() i fetch_stocks.py, Equinor 2021–2023).
  const rettet = liste(a.utbytte_korrigert || []);
  if (rettet) setninger.push(`For utbetaling${rettet.endelse} med ex-dato ${rettet.tekst} brukes kronebeløpet selskapet meldte til Oslo Børs. Yahoo hadde et foreløpig beløp.`);
  return setninger.join(' ');
}

/** Kobler velgeren i en rendret boks. Én lytter på beholderen — ingen inline onclick. */
function kobleBetaltBoks(rot, a) {
  const boks = rot.querySelector('.betalt-boks');
  if (!boks) return;
  const rader = utbyttePerioder(a);
  boks.querySelector('.betalt-velger').addEventListener('click', e => {
    const knapp = e.target.closest('[data-betalt-periode]');
    if (!knapp) return;
    const r = rader.find(x => x.periode === knapp.dataset.betaltPeriode);
    if (!r) return;
    const v = _betaltVisning(r);
    boks.querySelector('.betalt-periode').textContent = v.periode;
    boks.querySelector('.betalt-belop').textContent = v.belop;
    boks.querySelector('.betalt-yield').textContent = v.yield;
    boks.querySelector('.betalt-merknad').textContent = v.merknad;
    boks.querySelectorAll('.betalt-knapp').forEach(k => {
      const aktiv = k === knapp;
      k.setAttribute('aria-pressed', String(aktiv));
      ['bg-green-600', 'text-white', 'border-green-600'].forEach(c => k.classList.toggle(c, aktiv));
      ['bg-white', 'dark:bg-gray-800', 'text-gray-600', 'dark:text-gray-300', 'border-gray-200', 'dark:border-gray-700']
        .forEach(c => k.classList.toggle(c, !aktiv));
    });
  });
}

/**
 * Andelen av aksjens utbetalinger som er tilbakebetaling av innbetalt kapital,
 * 0–1. Speiler `kapital_andel()` i fetch_stocks.py; feltet `kapital_tilbake`
 * leses fra selskapets siste utbyttemelding hver kjøring. 0 betyr «ordinært
 * utbytte, eller vi vet ikke» — begge gir full skatt, som før.
 */
function kapitalAndel(a) {
  const k = a && a.kapital_tilbake;
  if (!k || typeof k !== 'object') return 0;
  const andel = Number(k.andel) || 0;
  return andel > 0 && andel <= 1 ? andel : 0;
}

function modalKapitalNote(a) {
  const andel = kapitalAndel(a);
  if (!andel) return '';
  // Er utdelingene satt på pause, er «betaler ut» feil tid (Archer, 22.11.2026).
  const hva = andel >= 0.999 && a.arsrate_kilde === 'pause'
    ? 'var den siste utbetalingen <strong>tilbakebetaling av innbetalt kapital</strong>, ikke utbytte i skattemessig forstand'
    : andel >= 0.999
    ? 'betaler selskapet ut <strong>tilbakebetaling av innbetalt kapital</strong>, ikke utbytte i skattemessig forstand'
    : `var <strong>om lag ${Math.round(andel * 100)}\u00a0% av siste utbetaling tilbakebetaling av innbetalt kapital</strong>, og resten ordinært utbytte`;
  // Bare en ISO-dato slipper gjennom, og formaterDato() gir da sifre og
  // månedsnavn — ingenting å escape, og aldri «Invalid Date».
  const md = String(a.kapital_tilbake.melding_dato || '');
  const dato = /^\d{4}-\d{2}-\d{2}$/.test(md) ? ` (${formaterDato(md)})` : '';
  return `<div class="rounded-lg border-l-4 border-gray-400 dark:border-gray-600 bg-gray-50 dark:bg-gray-800/50 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">Utbetalingen er tilbakebetaling av kapital</p>
      <p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">
        Ifølge selskapets siste utbyttemelding${dato} ${hva}. For en personlig aksjonær er den ikke
        skattepliktig når den utbetales — den trekkes fra inngangsverdien, og skatten kommer som høyere
        gevinst når du selger. Det gjelder også om den overstiger inngangsverdien, som da blir negativ.
      </p>
    </div>`;
}

function modalEkstraordinaerNote(a) {
  if (yieldErDelaar(a)) return '';
  const splitt = utbyttesplittStemmer(a);
  if (!splitt) return '';
  const sum = splitt.ordinaert + splitt.ekstraordinaert;
  if (sum <= 0) return '';
  const y = Number(a.utbytte_yield) || 0;
  const hva = splitt.kunAndel
    ? `<strong>om lag ${Math.round(splitt.ekstraordinaert / sum * 100)}\u00a0% av siste utbetaling var ekstraordinært utbytte</strong>`
    : `<strong>${fmt(splitt.ekstraordinaert)} ${escHtml(splitt.valuta)} av siste utbetaling var ekstraordinært utbytte</strong>,
       og ${fmt(splitt.ordinaert)} ${escHtml(splitt.valuta)} ordinært`;
  return `<div class="rounded-lg border-l-4 border-gray-400 dark:border-gray-600 bg-gray-50 dark:bg-gray-800/50 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">Deler av utbyttet var ekstraordinært</p>
      <p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">
        Ifølge selskapets børsmelding ${hva}. Et ekstraordinært utbytte er en engangsutdeling og
        gjentas ikke nødvendigvis. ${a.arsrate_ekstra_trukket
          ? `Direkteavkastningen på ${fmt(y)}\u00a0% bygger på det ordinære utbyttet de siste 12 månedene, med engangsutbyttet holdt utenfor.`
          : `Direkteavkastningen på ${fmt(y)}\u00a0% bygger på en periode som inneholder den.`}
      </p>
    </div>`;
}

function modalDelaarVarsel(a) {
  if (!yieldErDelaar(a)) return '';
  const valuta = escHtml(a.valuta || 'NOK');
  const frek = escHtml((a.frekvens || '').toLowerCase());
  const y = Number(a.utbytte_yield) || 0;
  const splitt = utbyttesplittStemmer(a);

  if (splitt && delaarMotbevist(a)) {
    const hva = splitt.ordinaert > 0
      ? `<strong>${fmt(splitt.ekstraordinaert)} ${escHtml(splitt.valuta)} av den var ekstraordinært
         utbytte</strong>, og ${fmt(splitt.ordinaert)} ${escHtml(splitt.valuta)} ordinært`
      : '<strong>hele beløpet var et ekstraordinært utbytte</strong>';
    return `<div class="rounded-lg border-l-4 border-gray-400 dark:border-gray-600 bg-gray-50 dark:bg-gray-800/50 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-1">Siste utbetaling var større enn årsraten</p>
      <p class="text-xs text-gray-700 dark:text-gray-300 leading-relaxed">
        Siste enkeltutbetaling på ${fmt(a.siste_utbytte)} ${valuta} er større enn årsraten vi viser
        (${fmt(a.utbytte_per_aksje)} ${valuta}). Forklaringen står i selskapets børsmelding: ${hva}.
        Et ekstraordinært utbytte er en engangsutdeling og kan godt overstige et helt års ordinære
        utbytte. Den store enkeltutbetalingen er derfor ikke i seg selv et tegn på at
        direkteavkastningen på ${fmt(y)}\u00a0% er for lav.
      </p>
    </div>`;
  }

  const fakta = utbetaltHittil(a);
  let slutt = 'Se utbyttehistorikken under for hva som faktisk er betalt.';
  if (fakta && fakta.yield > y) {
    const fordelt = fakta.antall === 1 ? ', i én utbetaling'
      : fakta.antall > 1 ? `, fordelt på ${fakta.antall} utbetalinger` : '';
    slutt = `Det vi vet sikkert, er hva selskapet allerede har betalt:
        <strong>${fmt(fakta.belop)} ${valuta} per aksje hittil i ${fakta.ar}</strong>${fordelt}.
        Målt mot dagens kurs er det ${fmt(fakta.yield)}\u00a0%.`;
  }
  return `<div class="rounded-lg border-l-4 border-amber-500 bg-amber-50 dark:bg-amber-950/30 px-4 py-3 mb-4">
      <p class="text-sm font-semibold text-amber-900 dark:text-amber-200 mb-1">Direkteavkastningen kan være for lav</p>
      <p class="text-xs text-amber-800 dark:text-amber-300 leading-relaxed">
        Siste enkeltutbetaling var ${fmt(a.siste_utbytte)} ${valuta} — mer enn hele
        årsraten vi viser (${fmt(a.utbytte_per_aksje)} ${valuta}). For en ${frek}
        betaler er det ikke mulig, så tallet er trolig en delsum av et år. Det skjer
        når et selskap nylig har startet eller trappet opp utbyttet. ${slutt}
      </p>
    </div>`;
}

function yieldKlasse(y) {
  if (y >= 10) return 'yield-hoy';
  if (y >= 6)  return 'yield-god';
  if (y >= 3)  return 'yield-middels';
  return 'yield-lav';
}

// ── UTBYTTE-SCORE (1–10) ───────────────────────────────────────────────────
// Poengsum for utbyttekvalitet basert på 5 kriterier (maks 10 poeng):
//   1. Yield-nivå          0–3 p
//   2. Payout-bærekraft    0–2 p
//   3. Utbyttevekst 5 år   0–2 p
//   4. År med utbytte      0–2 p
//   5. Yield-stabilitet    0–1 p  (snitt yield 5å vs. dagens yield)

function beregnScore(a) {
  let p = 0;

  // 1. Yield-nivå (0–3)
  const y = a.utbytte_yield || 0;
  if      (y >= 10) p += 3;
  else if (y >= 6)  p += 2;
  else if (y >= 3)  p += 1;

  // 2. Payout-bærekraft (0–2): lavt payout = bærekraftig
  const po = a.payout_ratio || 0;
  if      (po > 0 && po <= 50)  p += 2;
  else if (po > 0 && po <= 75)  p += 1;
  // payout > 75% eller 0 (ukjent) = 0 poeng

  // 3. Utbyttevekst 5 år CAGR (0–2)
  const vekst = a.utbytte_vekst_5ar || 0;
  if      (vekst > 10) p += 2;
  else if (vekst > 0)  p += 1;

  // 4. År med utbytte = konsistens (0–2)
  const ar = a.ar_med_utbytte || 0;
  if      (ar >= 10) p += 2;
  else if (ar >= 5)  p += 1;

  // 5. Yield-stabilitet: snitt yield 5å nær dagens yield (0–1)
  const snitt = a.snitt_yield_5ar || 0;
  if (snitt > 0 && y > 0) {
    const avvik = Math.abs(y - snitt) / snitt;
    if (avvik <= 0.3) p += 1;  // innenfor 30% = stabilt
  }

  return Math.min(10, Math.max(1, p));
}

function beregnBaerekraft(a) {
  let poeng = 0, maks = 0;

  // Payout ratio (0-4p): hjertet av bærekraft
  if (a.payout_ratio > 0) {
    maks += 4;
    if      (a.payout_ratio <= 40) poeng += 4;
    else if (a.payout_ratio <= 60) poeng += 3;
    else if (a.payout_ratio <= 75) poeng += 2;
    else if (a.payout_ratio <= 90) poeng += 1;
  }

  // Utbyttevekst 5 år (0-3p)
  if (a.utbytte_vekst_5ar != null) {
    maks += 3;
    const v = a.utbytte_vekst_5ar;
    if      (v > 8)  poeng += 3;
    else if (v > 0)  poeng += 2;
    else if (v > -5) poeng += 1;
  }

  // År med utbytte (0-2p)
  maks += 2;
  const ar = a.ar_med_utbytte || 0;
  if      (ar >= 10) poeng += 2;
  else if (ar >= 5)  poeng += 1;

  // Yield-konsistens vs 5-år snitt (0-1p)
  if (a.snitt_yield_5ar > 0 && a.utbytte_yield > 0) {
    maks += 1;
    if (Math.abs(a.utbytte_yield - a.snitt_yield_5ar) / a.snitt_yield_5ar <= 0.35) poeng += 1;
  }

  if (maks === 0) return null;
  const pct = poeng / maks;
  if (pct >= 0.70) return { grad: 'Trygg',    farge: 'text-green-700 dark:text-green-400', bg: 'bg-green-50 dark:bg-green-900/20', poeng, maks };
  if (pct >= 0.45) return { grad: 'Moderat',  farge: 'text-gray-700 dark:text-gray-300',   bg: 'bg-gray-100 dark:bg-gray-800',     poeng, maks };
  return             { grad: 'Svak',     farge: 'text-amber-700 dark:text-amber-400', bg: 'bg-amber-50 dark:bg-amber-900/20', poeng, maks };
}

function baerekraftVisning(a) {
  const b = beregnBaerekraft(a);
  if (!b) return '';
  const po = a.payout_ratio;
  const v  = a.utbytte_vekst_5ar;
  const ar = a.ar_med_utbytte || 0;
  const snitt = a.snitt_yield_5ar || 0;

  const linje = (label, verdi, ok) =>
    `<div class="flex justify-between items-center py-1 border-b border-gray-100 dark:border-gray-800 last:border-0">
       <span class="text-xs text-gray-500 dark:text-gray-400">${label}</span>
       <span class="text-xs font-medium ${ok ? 'text-gray-900 dark:text-gray-100' : 'text-amber-700 dark:text-amber-400'}">${verdi}</span>
     </div>`;

  return `
    <div class="mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
      <div class="flex justify-between items-center mb-2">
        <span class="text-sm font-semibold">Bærekraft-analyse</span>
        <span class="text-xs font-semibold px-2 py-0.5 rounded-full ${b.bg} ${b.farge}">${b.grad}</span>
      </div>
      <div class="bg-gray-50 dark:bg-gray-800/50 rounded-lg p-3 space-y-0">
        ${linje('Payout ratio',      po > 0 ? fmtPst(po, 0) : '—',   po > 0 && po <= 75)}
        ${linje('Utbyttevekst 5 år', v != null ? (v>=0?'+':'')+fmtPst(v, 1) : '—', v != null && v > 0)}
        ${linje('År med utbytte',    ar > 0 ? ar+' år' : '—',            ar >= 5)}
        ${linje('Yield-konsistens',  snitt > 0 ? 'snitt '+fmtPst(snitt, 1) : '—', snitt > 0 && Math.abs((a.utbytte_yield||0) - snitt) / snitt <= 0.35)}
      </div>
    </div>`;
}

function scoreBadge(score) {
  let cls;
  if      (score >= 8) cls = 'score-høy';
  else if (score >= 5) cls = 'score-middels';
  else                 cls = 'score-lav';
  return `<span class="score-badge ${cls}">${score}<span class="score-av10">/10</span></span>`;
}

function scoreForklaring(a) {
  const y = a.utbytte_yield || 0;
  const po = a.payout_ratio || 0;
  const vekst = a.utbytte_vekst_5ar || 0;
  const ar = a.ar_med_utbytte || 0;
  const snitt = a.snitt_yield_5ar || 0;

  const p1 = y >= 10 ? 3 : y >= 6 ? 2 : y >= 3 ? 1 : 0;
  const p2 = (po > 0 && po <= 50) ? 2 : (po > 0 && po <= 75) ? 1 : 0;
  const p3 = vekst > 10 ? 2 : vekst > 0 ? 1 : 0;
  const p4 = ar >= 10 ? 2 : ar >= 5 ? 1 : 0;
  const p5 = (snitt > 0 && y > 0 && Math.abs(y - snitt) / snitt <= 0.3) ? 1 : 0;

  const rad = (label, poeng, maks, tekst) =>
    `<div class="flex justify-between items-center py-1 border-b border-gray-100 dark:border-gray-800 last:border-0">
      <span class="text-xs text-gray-500 dark:text-gray-400">${label}</span>
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-400">${tekst}</span>
        <span class="text-xs font-semibold ${poeng > 0 ? 'text-green-600 dark:text-green-400' : 'text-gray-400'}">${poeng}/${maks}</span>
      </div>
    </div>`;

  return `
    <div class="mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
      <div class="flex justify-between items-center mb-2">
        <span class="text-sm font-semibold">Utbytte-score</span>
        ${scoreBadge(beregnScore(a))}
      </div>
      <div class="bg-gray-50 dark:bg-gray-800/50 rounded-lg p-3 space-y-0">
        ${rad('Yield-nivå', p1, 3, y > 0 ? fmtPst(y, 1) : '—')}
        ${rad('Payout-bærekraft', p2, 2, po > 0 ? fmtPst(po, 0) : '—')}
        ${rad('Vekst 5 år', p3, 2, vekst !== 0 ? (vekst>0?'+':'')+fmtPst(vekst, 1) : '—')}
        ${rad('År med utbytte', p4, 2, ar > 0 ? ar+' år' : '—')}
        ${rad('Yield-stabilitet', p5, 1, snitt > 0 ? 'snitt '+fmtPst(snitt, 1) : '—')}
      </div>
    </div>
    ${baerekraftVisning(a)}`;
}

function visScoreInfoModal() {
  const overlay = document.getElementById('modal-overlay');
  const body    = document.getElementById('modal-body');
  body.innerHTML = `
    <div class="flex items-start justify-between mb-4">
      <h2 class="text-lg font-bold">Utbytte-score — slik beregnes den</h2>
      <button id="modal-close" class="ikon-knapp text-gray-400 hover:text-gray-700 dark:hover:text-gray-200" aria-label="Lukk">
        <svg class="w-6 h-6" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
      </button>
    </div>
    <p class="text-sm text-gray-600 dark:text-gray-400 mb-4">Scoren (1–10) måler utbyttekvalitet basert på fem kriterier. Høy score betyr ikke nødvendigvis lav risiko — gjør alltid egen analyse.</p>
    <div class="space-y-3">
      ${[
        ['Yield-nivå',       '0–3 p', '≥10%→3p · ≥6%→2p · ≥3%→1p'],
        ['Payout-bærekraft', '0–2 p', '≤50%→2p · ≤75%→1p · >75%→0p'],
        ['Utbyttevekst 5 år', '0–2 p', 'CAGR >10%→2p · >0%→1p'],
        ['År med utbytte',   '0–2 p', '≥10 år→2p · ≥5 år→1p'],
        ['Yield-stabilitet', '0–1 p', 'Snitt yield (inntil 5 hele år) avviker ≤30% fra dagens yield'],
      ].map(([k, p, t]) => `
        <div class="rounded-lg bg-gray-50 dark:bg-gray-800 p-3 flex items-start justify-between gap-4">
          <div>
            <p class="text-sm font-semibold">${k}</p>
            <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">${t}</p>
          </div>
          <span class="text-xs font-bold text-brand-600 dark:text-brand-400 shrink-0">${p}</span>
        </div>`).join('')}
    </div>`;
  const varApen = vinduApent(overlay);
  overlay.classList.remove('hidden');
  overlay.classList.add('flex');
  flyttFokusInn(overlay, varApen);
}

function notatSeksjon(a) {
  const d = hentAksjeData(a.ticker);
  const underMal = d.malPris > 0 && a.pris > 0 && a.pris <= d.malPris;
  return `
    <div class="mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
      <h3 class="text-sm font-semibold mb-3">Mine notater</h3>
      <div class="space-y-3">
        <div>
          <label class="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">Målpris (${a.valuta})</label>
          <div class="flex items-center gap-3">
            <input id="modal-malpris" type="number" min="0" step="1" placeholder="—"
              value="${d.malPris || ''}"
              class="filter-input w-28 text-sm text-right" />
            <span class="text-xs text-gray-400">Nå: ${a.pris ? a.pris.toFixed(0).replace('.', ',') : '—'} ${a.valuta}${underMal ? ' · <span class="text-gray-900 dark:text-gray-100 font-semibold">under målprisen</span>' : ''}</span>
          </div>
        </div>
        <div>
          <label class="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">Notat</label>
          <textarea id="modal-notat" rows="2" placeholder="Skriv en kort notis…"
            class="filter-input w-full text-sm resize-none">${escHtml(d.notat || '')}</textarea>
        </div>
      </div>
    </div>`;
}

// Fargeroller (STYLE.md): tall er nøytrale, amber advarer, grønt og rødt
// betyr retning. Payout over 80 % er grensen sidene ellers bruker; over
// 100 % deler selskapet ut mer enn det tjener. Rødt sto før på alt over 75 %.
function payoutKlasse(p) {
  if (p <= 0)   return 'text-gray-400';
  if (p <= 80)  return 'text-gray-900 dark:text-gray-100';
  if (p <= 100) return 'text-amber-700 dark:text-amber-400';
  return 'text-amber-700 dark:text-amber-400 font-semibold';
}

// Utbyttevekst er en endring, så den får retningsfarge.
function vekstKlasse(v) {
  if (v > 0) return 'text-green-700 dark:text-green-400';
  if (v < 0) return 'text-red-600 dark:text-red-400';
  return 'text-gray-400';
}

function rangebar(pris, lav, hoy, stor = false) {
  if (!lav || !hoy || lav >= hoy) return '';
  const pct = Math.min(100, Math.max(0, ((pris - lav) / (hoy - lav)) * 100));
  // «98 % fra lavpunkt» var plassen i spennet, men leste som 98 % over
  // laveste kurs. Avstanden fra toppen er tallet meglerne viser.
  const plass = pris >= hoy ? 'på 52-ukers høy'
    : pris <= lav ? 'på 52-ukers lav'
    : `${fmtPst((hoy - pris) / hoy * 100, 1)} under høyeste`;

  // Nøytrale farger: hvor i 52-ukersspennet kursen står, er ingen retning.
  // Rød, blå og grønn etter posisjon leste som fall og oppgang (STYLE.md).
  const spor  = 'bg-gray-200 dark:bg-gray-700';
  const fyll  = 'bg-gray-400 dark:bg-gray-500';
  const punkt = 'bg-gray-800 dark:bg-gray-200';

  if (stor) {
    return `
    <div class="py-1">
      <div class="flex justify-between items-center mb-2">
        <span class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">52-ukers kursspenn</span>
        <span class="text-xs text-gray-500 dark:text-gray-400 tabular-nums">${plass}</span>
      </div>
      <div class="w-full ${spor} rounded-full h-2 relative">
        <div class="${fyll} rounded-full h-2" style="width:${pct}%"></div>
        <div class="absolute top-1/2 -translate-y-1/2 w-3 h-3 rounded-full ${punkt} border-2 border-white dark:border-gray-900 shadow" style="left:calc(${pct}% - 6px)"></div>
      </div>
      <div class="flex justify-between text-xs text-gray-500 dark:text-gray-400 mt-1.5 tabular-nums">
        <span>Lav <span class="font-medium text-gray-700 dark:text-gray-300">${fmt(lav)}</span></span>
        <span>Nå <span class="font-semibold text-gray-900 dark:text-gray-100">${fmt(pris)}</span></span>
        <span>Høy <span class="font-medium text-gray-700 dark:text-gray-300">${fmt(hoy)}</span></span>
      </div>
    </div>`;
  }

  // Liten versjon i tabell og kort. Tre tall i 112 px gikk i hverandre for
  // kurser over 100 kr («305,5082%966,00», OET); prosenten står nå i title.
  return `
  <div title="52 uker: ${fmt(lav)}–${fmt(hoy)}, ${plass}">
    <div class="w-full ${spor} rounded-full h-1.5 relative">
      <div class="${fyll} rounded-full h-1.5" style="width:${pct}%"></div>
      <div class="absolute top-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full ${punkt} border-2 border-white dark:border-gray-900" style="left:calc(${pct}% - 5px)"></div>
    </div>
    <div class="flex justify-between gap-2 text-[11px] text-gray-400 dark:text-gray-500 mt-1 tabular-nums whitespace-nowrap"><span>${fmt(lav)}</span><span>${fmt(hoy)}</span></div>
  </div>`;
}


function initKalkulator() {
  document.getElementById('kal-beregn').addEventListener('click', beregnKalkulator);

  // Avansert-toggle
  document.getElementById('kal-avansert-toggle').addEventListener('click', () => {
    const panel = document.getElementById('kal-avansert');
    const ikon  = document.getElementById('kal-avansert-ikon');
    const aapen = panel.classList.toggle('hidden');
    ikon.style.transform = aapen ? '' : 'rotate(90deg)';
  });

  // Portefølje-knapp
  document.getElementById('kal-bruk-pf').addEventListener('click', brukPortefoljeData);

  // Beregn automatisk ved endring
  ['kal-startbelop','kal-yield','kal-ar','kal-vekst','kal-sparing','kal-reinvester',
   'kal-skatt-aktiv','kal-skattesats','kal-inflasjon-aktiv','kal-inflasjon']
    .forEach(id => document.getElementById(id).addEventListener('input', beregnKalkulator));
  beregnKalkulator();

  // Huslån vs. investering
  document.getElementById('hl-beregn').addEventListener('click', beregnHuslaan);
  ['hl-restgjeld','hl-rente','hl-lopetid','hl-ekstra','hl-avkastning','hl-ar']
    .forEach(id => document.getElementById(id).addEventListener('input', beregnHuslaan));

  // Synkroniser rente-slider ↔ tallfeltet
  const renteInput  = document.getElementById('hl-rente');
  const renteSlider = document.getElementById('hl-rente-slider');
  renteSlider.addEventListener('input', () => { renteInput.value = renteSlider.value; beregnHuslaan(); });
  renteInput.addEventListener('input', () => { renteSlider.value = renteInput.value; });

  // Presets for rente
  document.querySelectorAll('.hl-rente-preset').forEach(btn => {
    btn.addEventListener('click', () => {
      const v = btn.dataset.hlRente;
      renteInput.value  = v;
      renteSlider.value = v;
      beregnHuslaan();
    });
  });

  // Synkroniser avkastning-slider ↔ tallfeltet
  const avkInput  = document.getElementById('hl-avkastning');
  const avkSlider = document.getElementById('hl-avkastning-slider');
  avkSlider.addEventListener('input', () => { avkInput.value = avkSlider.value; beregnHuslaan(); });
  avkInput.addEventListener('input', () => { avkSlider.value = avkInput.value; });
}

function beregnHuslaan() {
  const restgjeld = parseFloat(document.getElementById('hl-restgjeld').value) || 3000000;
  const rentePct  = parseFloat(document.getElementById('hl-rente').value)     || 5.5;
  const lopetid   = parseInt(document.getElementById('hl-lopetid').value)     || 25;
  const ekstra    = parseFloat(document.getElementById('hl-ekstra').value)    || 5000;
  const avkPct    = parseFloat(document.getElementById('hl-avkastning').value)|| 8;
  const berAr     = parseInt(document.getElementById('hl-ar').value)          || 10;

  const rM     = rentePct / 100 / 12;
  const nMnd   = lopetid * 12;
  const berMnd = Math.min(berAr * 12, nMnd);

  // Annuitetsbeløp (månedlig terminbeløp uten ekstra)
  const stdBetaling = rM > 0
    ? restgjeld * rM / (1 - Math.pow(1 + rM, -nMnd))
    : restgjeld / nMnd;

  // Option A: simuler amortisering med og uten ekstra innbetaling
  let balBase = restgjeld, balExtra = restgjeld;
  let renteBase = 0, renteExtra = 0;
  let maanederSpart = 0;
  for (let m = 0; m < berMnd; m++) {
    if (balBase > 0.01) {
      const ri = balBase * rM;
      renteBase += ri;
      balBase = Math.max(0, balBase - (stdBetaling - ri));
    }
    if (balExtra > 0.01) {
      const ri = balExtra * rM;
      renteExtra += ri;
      balExtra = Math.max(0, balExtra - (stdBetaling + ekstra - ri));
      if (balExtra === 0 && maanederSpart === 0) maanederSpart = berMnd - m;
    }
  }
  const sparRenteGross = renteBase - renteExtra;
  const sparRenteNetto = sparRenteGross * (1 - KAPITALSKATT);
  const balReduksjon   = balBase - balExtra;
  const totalA         = sparRenteNetto;

  // Option B: månedlig investering med renters rente
  const avkM = avkPct / 100 / 12;
  let pf = 0;
  for (let m = 0; m < berMnd; m++) {
    pf = (pf + ekstra) * (1 + avkM);
  }
  const totInnbetalt  = ekstra * berMnd;
  const gevinst       = pf - totInnbetalt;
  const gevinstNetto  = gevinst * (1 - SKATTESATS);
  const pfNetto       = totInnbetalt + gevinstNetto;
  const totalB        = gevinstNetto;

  // Effektive rater
  const effA = rentePct * (1 - KAPITALSKATT);
  const effB = avkPct   * (1 - SKATTESATS);

  const fmtKr = v => Math.round(v).toLocaleString('nb-NO') + ' kr';

  document.getElementById('hl-A-rente').textContent  = fmtKr(sparRenteNetto);
  document.getElementById('hl-A-gjeld').textContent  = fmtKr(balReduksjon);
  document.getElementById('hl-A-total').textContent  = fmtKr(totalA);
  document.getElementById('hl-A-eff').textContent    = `Effektiv rente etter rentefradrag: ${fmtPst(effA, 2)} p.a.`;

  document.getElementById('hl-B-verdi').textContent   = fmtKr(pfNetto);
  document.getElementById('hl-B-gevinst').textContent = fmtKr(gevinstNetto);
  document.getElementById('hl-B-total').textContent   = fmtKr(totalB);
  document.getElementById('hl-B-eff').textContent     = `Forventet netto avkastning etter skatt: ${fmtPst(effB, 2)} p.a.`;

  // Breakeven og verdikt
  const breakeven = (avkPct * (1 - SKATTESATS) / (1 - KAPITALSKATT)).toFixed(2).replace('.', ',');
  const vEl  = document.getElementById('hl-verdict');
  const diff = Math.abs(totalA - totalB);
  if (totalA >= totalB) {
    vEl.className = 'rounded-xl p-4 text-center space-y-1 border hl-verdict-laan';
    vEl.innerHTML = `<p class="text-sm font-bold text-slate-700 dark:text-slate-400">Nedbetaling av lån lønner seg best</p>
      <p class="text-xs text-gray-500 dark:text-gray-400">Du er <strong>${fmtKr(diff)}</strong> bedre stilt enn ved investering over ${berAr} år</p>`;
  } else {
    vEl.className = 'rounded-xl p-4 text-center space-y-1 border hl-verdict-invest';
    vEl.innerHTML = `<p class="text-sm font-bold text-green-700 dark:text-green-400">Investering lønner seg best</p>
      <p class="text-xs text-gray-500 dark:text-gray-400">Du er <strong>${fmtKr(diff)}</strong> bedre stilt enn ved nedbetaling over ${berAr} år</p>`;
  }

  // Detaljer
  const tidligFerdigTekst = maanederSpart > 0
    ? ` · Lånet nedbetalt <strong>${Math.round(maanederSpart/12 * 10)/10} år</strong> tidligere`
    : '';
  document.getElementById('hl-detaljer').innerHTML =
    `<p><strong>Forutsetninger:</strong> Rentefradrag 22&nbsp;%, investeringsskatt 37,84&nbsp;% (skjermingsfradrag ikke inkludert — faktisk skatt kan bli noe lavere)</p>` +
    `<p>Beregnet terminbeløp: ${fmtKr(stdBetaling)}/mnd &nbsp;·&nbsp; Ekstra innbetalt totalt: ${fmtKr(totInnbetalt)}${tidligFerdigTekst}</p>` +
    `<p>Restgjeld etter ${berAr} år — uten ekstra: ${fmtKr(balBase)} &nbsp;·&nbsp; med ekstra: ${fmtKr(balExtra)}</p>` +
    `<p>Portefølje bruttoverdi: ${fmtKr(pf)} &nbsp;·&nbsp; Netto etter skatt: ${fmtKr(pfNetto)}</p>` +
    `<p>Break-even lånerente: <strong>${breakeven}&nbsp;%</strong>. Over den lønner nedbetaling seg fremfor ${String(avkPct).replace('.', ',')}&nbsp;% avkastning på investeringen.</p>`;

  document.getElementById('hl-resultat').classList.remove('hidden');
}

function brukPortefoljeData() {
  const pf = hentPF();
  const tickers = Object.keys(pf);
  if (!tickers.length || !alleAksjer.length) {
    document.getElementById('kal-pf-info').textContent = 'Ingen porteføljedata — legg til aksjer i Portefølje-fanen først.';
    document.getElementById('kal-pf-info').classList.remove('hidden');
    return;
  }

  let totalVerdi = 0, totalAr = 0, antallAksjer = 0;
  tickers.forEach(ticker => {
    const a = alleAksjer.find(x => x.ticker === ticker);
    const antall = pf[ticker];
    if (!a || antall < 1) return;
    const verdi = antall * (a.pris || 0);
    totalVerdi += verdi;
    totalAr    += antall * (a.utbytte_per_aksje || 0);
    antallAksjer++;
  });

  if (totalVerdi <= 0) {
    document.getElementById('kal-pf-info').textContent = 'Mangler kursinformasjon for porteføljen. Prøv igjen om litt.';
    document.getElementById('kal-pf-info').classList.remove('hidden');
    return;
  }

  const vektetYield = (totalAr / totalVerdi * 100);

  document.getElementById('kal-startbelop').value = Math.round(totalVerdi);
  document.getElementById('kal-yield').value = vektetYield.toFixed(2);

  const info = document.getElementById('kal-pf-info');
  info.textContent = `Hentet fra portefølje: ${antallAksjer} selskaper · markedsverdi ${Math.round(totalVerdi).toLocaleString('nb-NO')} kr · vektet yield ${fmtPst(vektetYield, 2)}`;
  info.classList.remove('hidden');

  beregnKalkulator();
}

function _simulerKalkulator(startbelop, yieldFaktor, vekstFaktor, sparingAr, antallAr, medDRIP, skattFaktor, inflasjonFaktor) {
  let verdi = startbelop;
  let totUtbytte = 0, totUtbytteNetto = 0, totSkatt = 0, totInnbetalt = startbelop;
  const rader = [];
  for (let ar = 1; ar <= antallAr; ar++) {
    const baseForUtbytte = verdi + sparingAr * 0.5;
    const utbytteIAr     = baseForUtbytte * yieldFaktor;
    const skattIAr       = utbytteIAr * skattFaktor;
    const utbytteNetto   = utbytteIAr - skattIAr;
    verdi += sparingAr;
    if (medDRIP) verdi += utbytteNetto;   // reinvester kun etter skatt
    verdi = verdi * (1 + vekstFaktor);
    totUtbytte      += utbytteIAr;
    totUtbytteNetto += utbytteNetto;
    totSkatt        += skattIAr;
    totInnbetalt    += sparingAr;
    // Realverdi: deflatér med kumulert inflasjon
    const realFaktor = Math.pow(1 + inflasjonFaktor, ar);
    rader.push({ ar, verdi, verdiReal: verdi / realFaktor, utbytteIAr, utbytteNetto, totUtbytte });
  }
  return { rader, totUtbytte, totUtbytteNetto, totSkatt, totInnbetalt, verdi };
}

// Hva reinvesteringen faktisk ga. Porteføljeverdi med DRIP minus
// porteføljeverdi uten var feil mål: uten DRIP er utbyttet tatt ut, ikke
// borte, og det ble regnet som tapt. 100 000 kr i 20 år med 5 % ga
// «DRIP-gevinst» 165 330 kr; 100 000 av dem er utbyttet som ble utbetalt.
// Rentes rente-effekten er 65 330 kr (2026-10-08). Utbetalt utbytte telles
// etter skatt og uten avkastning, slik det ligger på kontoen.
function dripGevinst(med, uten) {
  return med.verdi - (uten.verdi + uten.totUtbytteNetto);
}

function tegneKalkulatorGraf(raderMed, raderUten) {
  const el = document.getElementById('kal-graf');
  if (!el) return;
  const W = 560, H = 180;
  const PAD = { top: 12, right: 16, bottom: 28, left: 58 };
  const iW = W - PAD.left - PAD.right;
  const iH = H - PAD.top - PAD.bottom;
  const n  = raderMed.length;
  const maxVal = Math.max(...raderMed.map(r => r.verdi));

  const xS = i  => PAD.left + (n > 1 ? (i / (n - 1)) : 0.5) * iW;
  const yS = v  => PAD.top + iH - (v / maxVal) * iH;
  // Koordinater beholder punktum. Med komma ble «58,0,168,0» fire tall i
  // points, og y="152,0" et ugyldig attributt — grafen tegnet bare søppel
  // (2026-10-06). Bare teksten leseren ser, fmtY, får norsk komma.
  const pts = r => r.map((p, i) => `${xS(i).toFixed(1)},${yS(p.verdi).toFixed(1)}`).join(' ');

  const fmtY = v => v >= 1e6 ? (v/1e6).toFixed(1).replace('.', ',')+'M' : v >= 1e3 ? Math.round(v/1e3)+'k' : v.toFixed(0).replace('.', ',');

  const gridLines = [0, 0.25, 0.5, 0.75, 1].map(f => {
    const v = maxVal * f, y = yS(v).toFixed(1);
    return `<line x1="${PAD.left}" y1="${y}" x2="${W - PAD.right}" y2="${y}" stroke="currentColor" stroke-opacity="0.08" stroke-width="1"/>
            <text x="${PAD.left - 5}" y="${y}" text-anchor="end" dominant-baseline="middle" font-size="9" fill="currentColor" opacity="0.45">${fmtY(v)}</text>`;
  }).join('');

  const step = Math.max(1, Math.floor(n / 5));
  const xLabels = raderMed
    .filter((_, i) => i === 0 || (i + 1) % step === 0 || i === n - 1)
    .map(r => `<text x="${xS(r.ar - 1).toFixed(1)}" y="${H - PAD.bottom + 13}" text-anchor="middle" font-size="9" fill="currentColor" opacity="0.45">År ${r.ar}</text>`)
    .join('');

  el.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" class="w-full" style="max-height:190px">
      ${gridLines}
      <polyline points="${pts(raderUten)}" fill="none" stroke="#94a3b8" stroke-width="2" stroke-dasharray="6,3"/>
      <polyline points="${pts(raderMed)}"  fill="none" stroke="#2f7352" stroke-width="2.5"/>
      ${xLabels}
      <line x1="${PAD.left}" y1="${H-6}" x2="${PAD.left+18}" y2="${H-6}" stroke="#2f7352" stroke-width="2.5"/>
      <text x="${PAD.left+22}" y="${H-3}" font-size="9" fill="currentColor" opacity="0.65">Med DRIP</text>
      <line x1="${PAD.left+80}" y1="${H-6}" x2="${PAD.left+98}" y2="${H-6}" stroke="#94a3b8" stroke-width="2" stroke-dasharray="6,3"/>
      <text x="${PAD.left+102}" y="${H-3}" font-size="9" fill="currentColor" opacity="0.65">Uten DRIP</text>
    </svg>`;
}

function beregnKalkulator() {
  const startbelop   = Math.max(0, parseFloat(document.getElementById('kal-startbelop').value) || 0);
  const yieldPct     = Math.max(0, Math.min(50, parseFloat(document.getElementById('kal-yield').value) || 0));
  const antallAr     = Math.max(1, Math.min(40, parseInt(document.getElementById('kal-ar').value) || 1));
  const vekstPct     = Math.max(0, Math.min(30, parseFloat(document.getElementById('kal-vekst').value) || 0));
  const sparingMnd   = Math.max(0, parseFloat(document.getElementById('kal-sparing').value) || 0);
  const reinvester   = document.getElementById('kal-reinvester').checked;
  const skattAktiv   = document.getElementById('kal-skatt-aktiv').checked;
  const skattPct     = Math.max(0, Math.min(60, parseFloat(document.getElementById('kal-skattesats').value) || 37.84));
  const inflAktiv    = document.getElementById('kal-inflasjon-aktiv').checked;
  const inflPct      = Math.max(0, Math.min(20, parseFloat(document.getElementById('kal-inflasjon').value) || 2.5));

  if (startbelop <= 0 && sparingMnd <= 0) return;

  const fmtKr        = v => v.toLocaleString('nb-NO', { maximumFractionDigits: 0 }) + ' kr';
  const yieldFaktor  = yieldPct / 100;
  const vekstFaktor  = vekstPct / 100;
  const sparingAr    = sparingMnd * 12;
  const skattFaktor  = skattAktiv ? skattPct / 100 : 0;
  const inflFaktor   = inflAktiv  ? inflPct  / 100 : 0;

  const med   = _simulerKalkulator(startbelop, yieldFaktor, vekstFaktor, sparingAr, antallAr, true,  skattFaktor, inflFaktor);
  const uten  = _simulerKalkulator(startbelop, yieldFaktor, vekstFaktor, sparingAr, antallAr, false, skattFaktor, inflFaktor);
  const aktiv = reinvester ? med : uten;
  const sisteRad = aktiv.rader[aktiv.rader.length - 1];

  document.getElementById('kal-res-ar').textContent        = antallAr;
  document.getElementById('kal-res-ar2').textContent       = antallAr;
  document.getElementById('kal-res-verdi').textContent     = fmtKr(aktiv.verdi);
  document.getElementById('kal-res-utbytte').textContent   = fmtKr(aktiv.totUtbytte);
  document.getElementById('kal-res-innbetalt').textContent = fmtKr(aktiv.totInnbetalt);
  document.getElementById('kal-res-mnd').textContent       = fmtKr(sisteRad.utbytteIAr / 12);
  document.getElementById('kal-res-drip').textContent      = fmtKr(dripGevinst(med, uten));

  // Inflasjonsjustert verdi
  const verdiRealEl = document.getElementById('kal-res-verdi-real');
  if (inflAktiv && inflFaktor > 0) {
    verdiRealEl.textContent = `≈ ${fmtKr(sisteRad.verdiReal)} i dagens kroneverdi`;
    verdiRealEl.classList.remove('hidden');
  } else {
    verdiRealEl.classList.add('hidden');
  }

  // Etter-skatt utbytte
  const utbytteNettoEl = document.getElementById('kal-res-utbytte-netto');
  const mndNettoEl     = document.getElementById('kal-res-mnd-netto');
  if (skattAktiv) {
    utbytteNettoEl.textContent = `${fmtKr(aktiv.totUtbytteNetto)} etter skatt`;
    utbytteNettoEl.classList.remove('hidden');
    mndNettoEl.textContent = `${fmtKr(sisteRad.utbytteNetto / 12)} etter skatt`;
    mndNettoEl.classList.remove('hidden');
  } else {
    utbytteNettoEl.classList.add('hidden');
    mndNettoEl.classList.add('hidden');
  }

  // Skatt-kort
  const skattKort = document.getElementById('kal-res-skatt-kort');
  if (skattAktiv) {
    document.getElementById('kal-res-skatt').textContent = fmtKr(aktiv.totSkatt);
    skattKort.classList.remove('hidden');
  } else {
    skattKort.classList.add('hidden');
  }

  // Etter-skatt kolonne i tabell
  const thNetto = document.getElementById('kal-th-netto');
  if (skattAktiv) thNetto.classList.remove('hidden'); else thNetto.classList.add('hidden');

  tegneKalkulatorGraf(med.rader, uten.rader);

  document.getElementById('kal-tabell').innerHTML = aktiv.rader.map(r => `
    <tr class="hover:bg-gray-50 dark:hover:bg-gray-800/50">
      <td class="px-4 py-2 text-gray-500 dark:text-gray-400">${r.ar}</td>
      <td class="px-4 py-2 text-right font-medium">${fmtKr(r.verdi)}${inflAktiv ? `<span class="block text-xs text-gray-400">${fmtKr(r.verdiReal)}</span>` : ''}</td>
      <td class="px-4 py-2 text-right text-green-600 dark:text-green-400">${fmtKr(r.utbytteIAr)}</td>
      ${skattAktiv ? `<td class="px-4 py-2 text-right text-amber-600 dark:text-amber-400">${fmtKr(r.utbytteNetto)}</td>` : ''}
      <td class="px-4 py-2 text-right text-gray-500 dark:text-gray-400">${fmtKr(r.totUtbytte)}</td>
    </tr>`).join('');

  document.getElementById('kal-resultat').classList.remove('hidden');
}


function beregnYtdInntekt(alleBeholdning) {
  const idag = new Date();
  const currentYear = idag.getFullYear();
  const currentMonth = idag.getMonth(); // 0=jan
  const frekvensPerAr = { 'Månedlig': 12, 'Kvartalsvis': 4, 'Halvårlig': 2, 'Årlig': 1, 'Uregelmessig': 1 };
  let total = 0;

  alleBeholdning.forEach(a => {
    // 1. betaling_dato som allerede har passert i år
    if (a.betaling_dato) {
      const bd = new Date(a.betaling_dato);
      if (bd.getFullYear() === currentYear && bd < idag) {
        total += a.antall * (a.siste_utbytte || 0);
        return;
      }
    }
    // 2. historiske_utbytter for inneværende år
    const histIAr = (a.historiske_utbytter || []).find(h => h.ar === currentYear);
    if (histIAr) {
      total += a.antall * histIAr.utbytte;
      return;
    }
    // 3. Frekvensbasert estimat — andel av året som er gått
    const perAr = frekvensPerAr[a.frekvens] || 1;
    const estimertBetalinger = Math.floor((currentMonth / 12) * perAr);
    if (estimertBetalinger > 0) {
      total += a.antall * (a.utbytte_per_aksje || 0) * (estimertBetalinger / perAr);
    }
  });
  return total;
}


let _priserCache = null;
let _priserCacheTs = 0;
let _priserHenting = null;

// Oversikten tegnes flere ganger mens siden laster, og hver gang ble
// priser.json hentet på nytt; nettleseren avbrøt de overflødige kallene.
// Ett kall om gangen, og resultatet deles.
function hentPriser() {
  const now = Date.now();
  if (_priserCache && now - _priserCacheTs < 5 * 60 * 1000) return Promise.resolve(_priserCache);
  if (_priserHenting) return _priserHenting;
  _priserHenting = (async () => {
    try {
      const r = await fetch('/data/priser.json');
      if (!r.ok) return null;
      _priserCache = await r.json();
      _priserCacheTs = Date.now();
      return _priserCache;
    } catch { return null; }
    finally { _priserHenting = null; }
  })();
  return _priserHenting;
}

// «Dagens bevegelser» bare når prisene faktisk er fra i dag. Prisjobben kom
// i oktober 2026 først etter børsslutt, så fram til da var vinnerne og
// taperne forrige børsdags, uten at noe sa det. Da står datoen i stedet.
function bevegelserOverskrift(dato, iDag) {
  if (!dato || dato === iDag) return 'Dagens bevegelser';
  const d = new Date(dato + 'T12:00:00Z');
  if (isNaN(d)) return 'Dagens bevegelser';
  return 'Bevegelser ' + d.toLocaleDateString('nb-NO', {
    weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC',
  });
}

async function visDagensBevegelser() {
  const el = document.getElementById('dagens-bevegelser');
  const tomEl = document.getElementById('bevegelser-tom');
  if (!el || !alleAksjer.length) return;

  const data = await hentPriser();
  if (!data || !data.aksjer) {
    el.innerHTML = '';
    if (tomEl) tomEl.classList.remove('hidden');
    return;
  }
  if (tomEl) tomEl.classList.add('hidden');

  const aksjerMap = Object.fromEntries(alleAksjer.map(a => [a.ticker, a]));

  // Den nyeste børsdagen i fila. En aksje uten handel i dag beholder
  // gårsdagens rad, og den endringen hører ikke hjemme blant dagens.
  const sisteDato = Object.values(data.aksjer).map(p => p.dato || '').sort().pop() || '';
  const bevegelser = Object.entries(data.aksjer)
    .map(([ticker, p]) => ({ ticker, ...p, aksje: aksjerMap[ticker] }))
    .filter(b => b.aksje && (b.endring_pct !== 0 || b.endring_krs !== 0))
    .filter(b => !sisteDato || !b.dato || b.dato === sisteDato);

  if (!bevegelser.length) { el.classList.add('hidden'); return; }

  const sorted = [...bevegelser].sort((a, b) => b.endring_pct - a.endring_pct);
  const gainers = sorted.slice(0, 5).filter(b => b.endring_pct > 0);
  const losers = sorted.slice(-5).reverse().filter(b => b.endring_pct < 0);

  if (!gainers.length && !losers.length) {
    el.innerHTML = '';
    if (tomEl) tomEl.classList.remove('hidden');
    return;
  }

  const radHtml = (b, pos) => {
    const pctTxt = (pos ? '+' : '') + fmtPst(b.endring_pct, 2);
    const pctCls = pos ? 'text-green-600 dark:text-green-400' : 'text-red-500 dark:text-red-400';
    const ikon = pos ? '▲' : '▼';
    // Pilen og tallet brøt over to linjer i en kolonne på 64 px; tickeren
    // er nøytral, fargen står bare på endringen (STYLE.md).
    return `<div class="bevegelse-rad flex items-center gap-2 py-1.5 px-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 cursor-pointer transition-colors tabular-nums" data-ticker="${escHtml(b.ticker)}">
      <span class="font-semibold text-sm w-14 shrink-0 text-gray-900 dark:text-gray-100">${escHtml(b.ticker)}</span>
      <span class="text-xs text-gray-500 dark:text-gray-400 flex-1 min-w-0 truncate">${escHtml(b.aksje.navn)}</span>
      <span class="text-xs text-gray-500 dark:text-gray-400 shrink-0">${b.pris.toLocaleString('nb-NO', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
      <span class="text-xs font-semibold text-right shrink-0 whitespace-nowrap ${pctCls}">${ikon} ${pctTxt}</span>
    </div>`;
  };

  const ts = data.oppdatert
    ? new Date(data.oppdatert).toLocaleTimeString('nb-NO', { hour: '2-digit', minute: '2-digit' })
    : '';

  el.innerHTML = `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-3 shadow-sm">
      <div class="flex items-center justify-between mb-2">
        <p class="text-xs font-semibold uppercase tracking-wide text-gray-400 dark:text-gray-500">${escHtml(bevegelserOverskrift(sisteDato, osloDato(Date.now())))}</p>
        ${ts ? `<span class="text-xs text-gray-400 dark:text-gray-600">Oppdatert ${ts}</span>` : ''}
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-4">
        ${gainers.length ? `
          <div>
            <p class="text-xs font-medium text-green-600 dark:text-green-400 mb-0.5 px-2">Vinnere</p>
            ${gainers.map(b => radHtml(b, true)).join('')}
          </div>` : ''}
        ${losers.length ? `
          <div class="${gainers.length ? 'mt-2 sm:mt-0' : ''}">
            <p class="text-xs font-medium text-red-500 dark:text-red-400 mb-0.5 px-2">Tapere</p>
            ${losers.map(b => radHtml(b, false)).join('')}
          </div>` : ''}
      </div>
    </div>`;

  el.querySelectorAll('[data-ticker]').forEach(kort => {
    kort.addEventListener('click', () => {
      const aksje = alleAksjer.find(a => a.ticker === kort.dataset.ticker);
      if (aksje) visModal(aksje);
    });
  });
}



function sjekkQRParam() {
  const raw = window.fraLenken && window.fraLenken.pf;   // tatt ut av adressen i <head>
  if (!raw) return;
  try {
    const payload = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw), c => c.charCodeAt(0))));
    if (!payload.ts || !payload.pf) return;
    if (Date.now() - payload.ts > 5 * 60 * 1000) {
      alert('QR-koden er utløpt (eldre enn 5 minutter). Generer en ny fra avsender-enheten.');
      return;
    }
    window._pendingQRImport = payload.pf;
  } catch { /* ugyldig data, ignorer */ }
}

function visQRModal() {
  const pf = hentPF();
  if (!Object.keys(pf).length) return;

  if (typeof QRCode === 'undefined') {
    alert('QR-biblioteket er ikke tilgjengelig. Sjekk internettforbindelsen og prøv igjen.');
    return;
  }

  const payload = { ts: Date.now(), pf };
  const encoded = btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(payload))));
  const url = `${location.origin}${location.pathname}#pf=${encodeURIComponent(encoded)}`;

  const wrapper = document.getElementById('qr-canvas-wrapper');
  wrapper.innerHTML = '';
  new QRCode(wrapper, {
    text: url, width: 200, height: 200,
    colorDark: document.documentElement.classList.contains('dark') ? '#f3f4f6' : '#111827',
    colorLight: document.documentElement.classList.contains('dark') ? '#111827' : '#ffffff',
    correctLevel: QRCode.CorrectLevel.M
  });

  const modal = document.getElementById('qr-modal');
  modal.classList.remove('hidden');
  modal.classList.add('flex');
  document.getElementById('qr-lukk')?.focus({ preventScroll: true });
  document.getElementById('qr-utlopt').classList.add('hidden');

  const expiresAt = payload.ts + 5 * 60 * 1000;
  clearInterval(modal._timer);
  modal._timer = setInterval(() => {
    const remaining = expiresAt - Date.now();
    if (remaining <= 0) {
      clearInterval(modal._timer);
      document.getElementById('qr-countdown').textContent = '0:00';
      document.getElementById('qr-utlopt').classList.remove('hidden');
      return;
    }
    const m = Math.floor(remaining / 60000);
    const s = Math.floor((remaining % 60000) / 1000);
    document.getElementById('qr-countdown').textContent = `${m}:${s.toString().padStart(2, '0')}`;
  }, 1000);
}


async function initVarsler() {
  if (!('serviceWorker' in navigator)) return;
  try {
    // Ved første besøk tar den nye Service Workeren over en side som ikke hadde
    // noen (clients.claim() i sw.js). Filene er da nettopp hentet, så en
    // omlasting gir bare et hopp og dobbel nedlasting.
    let haddeKontroller = !!navigator.serviceWorker.controller;

    // Auto-reload når ny Service Worker tar over – unngår at brukere
    // sitter med gamle JS/CSS-filer i minnet etter et deploy
    let _swOppdaterer = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (!haddeKontroller) { haddeKontroller = true; return; }
      if (_swOppdaterer) return;
      _swOppdaterer = true;
      window.location.reload();
    });
    await navigator.serviceWorker.register('/sw.js');
  } catch (e) {
    console.warn('Service Worker registrering feilet:', e);
  }
}

async function registrerPeriodicSync() {
  if (!('serviceWorker' in navigator)) return;
  try {
    const reg = await navigator.serviceWorker.ready;
    if ('periodicSync' in reg) {
      const status = await navigator.permissions.query({ name: 'periodic-background-sync' });
      if (status.state === 'granted') {
        await reg.periodicSync.register('sjekk-ex-datoer', { minInterval: 24 * 60 * 60 * 1000 });
      }
    }
  } catch (e) {
    console.warn('Periodic sync ikke tilgjengelig:', e);
  }
}

/**
 * Viser et varsel gjennom Service Workeren, og bare uten den med
 * `new Notification()`. Chrome på Android kaster TypeError på det siste, så
 * varselet kom aldri fram der, og feilen stoppet resten av listen.
 * Gir false når ingen av dem virket, så varselet prøves igjen neste gang.
 */
async function visVarsel(tittel, valg) {
  try {
    const reg = await navigator.serviceWorker?.getRegistration();
    if (reg && reg.active) { await reg.showNotification(tittel, valg); return true; }
  } catch { /* prøv uten */ }
  try { new Notification(tittel, valg); return true; } catch { return false; }
}

// Fallback: sjekk direkte i nettleseren når appen åpnes (fungerer uten periodic sync)
async function sjekkExDatoerDirekte() {
  if (!('Notification' in window) || Notification.permission !== 'granted') return;
  const prefs = hentNotifPrefs();
  if (!prefs.size) return;

  const idag = new Date(); idag.setHours(0, 0, 0, 0);
  const PREFIKS = 'notif_vist_';

  for (const a of alleAksjer) {
    if (!prefs.has(a.ticker) || !a.ex_dato) continue;
    const exDato = new Date(a.ex_dato); exDato.setHours(0, 0, 0, 0);
    const dager = Math.round((exDato - idag) / (1000 * 60 * 60 * 24));
    if (dager < 0 || dager > 7) continue;

    const key = PREFIKS + a.ticker + '_' + a.ex_dato;
    if (localStorage.getItem(key)) continue;

    const tittel = dager === 0
      ? `${a.ticker} ex-dato er i dag!`
      : `${a.ticker} ex-dato om ${dager} dag${dager === 1 ? '' : 'er'}`;
    const kropp = dager === 0
      // På ex-dagen er det for sent å kjøpe: retten ble låst ved forrige
      // børsdags slutt. Teksten sa «du må eie aksjen i dag» til 19.10.2026.
      ? `${a.navn} handles uten utbytte fra i dag. Utbyttet går til dem som eide aksjen ved forrige børsdags slutt.`
      : `${a.navn} – ex-dato ${new Date(a.ex_dato).toLocaleDateString('nb-NO', { day: 'numeric', month: 'long' })}`;

    const vist = await visVarsel(tittel, {
      body: kropp, icon: '/assets/icon.svg', badge: '/assets/icon.svg', tag: key, data: { url: '/app/' },
    });
    if (vist) localStorage.setItem(key, '1');
  }
}

function visVarslerTab() {
  const container = document.getElementById('varsler-innhold');
  if (!container) return;
  const harNotif = 'Notification' in window && 'serviceWorker' in navigator;
  const tillatelse = harNotif ? Notification.permission : 'unsupported';
  const prefs = hentNotifPrefs();

  // Status-kort
  let statusHtml;
  if (!harNotif) {
    statusHtml = `
      <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-800/50 p-4">
        <p class="font-semibold text-sm mb-1">Varsler støttes ikke</p>
        <p class="text-sm text-gray-500">Nettleseren din støtter ikke push-varsler. Prøv Chrome, Edge eller Safari på iOS 16.4+.</p>
      </div>`;
  } else if (tillatelse === 'denied') {
    statusHtml = `
      <div class="rounded-xl border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 p-4">
        <p class="font-semibold text-sm text-red-800 dark:text-red-300 mb-1">Varsler er blokkert</p>
        <p class="text-sm text-red-700 dark:text-red-400">Gå til nettleserinnstillinger → Nettstedsinnstillinger → Varslinger, og tillat exday.no.</p>
      </div>`;
  } else if (tillatelse === 'granted') {
    statusHtml = `
      <div class="rounded-xl border border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-900/20 p-4 flex items-start gap-3">
        <svg class="w-5 h-5 text-green-600 dark:text-green-400 shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/></svg>
        <div>
          <p class="font-semibold text-sm text-green-800 dark:text-green-300">Varsler er aktivert</p>
          <p class="text-sm text-green-700 dark:text-green-400 mt-0.5">Du får beskjed når valgte aksjer nærmer seg ex-dato (varsler opp til 7 dager i forveien).</p>
        </div>
      </div>`;
  } else {
    statusHtml = `
      <div class="rounded-xl border border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-900/20 p-4 flex items-center justify-between gap-4">
        <div>
          <p class="font-semibold text-sm text-brand-900 dark:text-brand-200">Aktiver ex-dato-varsler</p>
          <p class="text-sm text-brand-700 dark:text-brand-400 mt-0.5">Få varsler når aksjer du følger nærmer seg ex-dato.</p>
        </div>
        <button id="aktiver-varsler-btn" class="shrink-0 px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium rounded-lg transition-colors">
          Aktiver
        </button>
      </div>`;
  }

  // Installeringsinfo (kun om ikke allerede installert som PWA)
  const erPWA = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;
  const installHtml = erPWA ? '' : `
    <div class="rounded-xl border border-gray-200 dark:border-gray-800 p-4 flex items-start gap-3">
      <svg class="w-5 h-5 text-gray-400 shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 18h.01M8 21h8a2 2 0 002-2V5a2 2 0 00-2-2H8a2 2 0 00-2 2v14a2 2 0 002 2z"/></svg>
      <div>
        <p class="font-semibold text-sm">Installer som app</p>
        <p class="text-sm text-gray-500 mt-0.5">I Chrome/Edge: trykk menyknappen og velg "Installer app". På iOS Safari: trykk Del-knappen og "Legg til på hjem-skjerm".</p>
      </div>
    </div>`;

  // Aksjeliste
  const listeHtml = alleAksjer.length === 0
    ? `<div class="text-sm text-gray-400 py-4 text-center">Laster aksjedata…</div>`
    : `<div class="flex items-center justify-between mb-3">
        <h3 class="font-semibold text-sm">Aksjer å varsle for</h3>
        <div class="flex gap-3">
          <button id="varsler-velg-alle" class="text-xs text-brand-600 dark:text-brand-400 hover:underline">Velg alle</button>
          <button id="varsler-fjern-alle" class="text-xs text-gray-400 hover:underline">Fjern alle</button>
        </div>
      </div>
      <div class="rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden divide-y divide-gray-100 dark:divide-gray-800">
        ${[...alleAksjer].sort((a, b) => a.ticker.localeCompare(b.ticker, 'nb')).map(a => {
          const aktiv = prefs.has(a.ticker);
          const exInfo = a.ex_dato ? formaterDato(a.ex_dato) : '—';
          return `<label class="flex items-center gap-3 px-4 py-3 hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer transition-colors">
            <input type="checkbox" class="notif-toggle w-4 h-4 rounded cursor-pointer accent-brand-600"
              data-ticker="${escHtml(a.ticker)}" ${aktiv ? 'checked' : ''} />
            <div class="flex-1 min-w-0">
              <span class="font-semibold text-sm text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</span>
              <span class="text-sm text-gray-600 dark:text-gray-400 ml-2 truncate">${escHtml(a.navn)}</span>
            </div>
            <span class="text-xs text-gray-400 shrink-0">Ex: ${exInfo}</span>
          </label>`;
        }).join('')}
      </div>`;

  container.innerHTML = statusHtml + installHtml + `<div>${listeHtml}</div>`;

  // Bind events
  document.getElementById('aktiver-varsler-btn')?.addEventListener('click', async () => {
    const perm = await Notification.requestPermission();
    if (perm === 'granted') {
      await registrerPeriodicSync();
      visVarslerTab();
    }
  });

  container.addEventListener('change', e => {
    const cb = e.target.closest('.notif-toggle');
    if (!cb) return;
    const p = hentNotifPrefs();
    if (cb.checked) p.add(cb.dataset.ticker); else p.delete(cb.dataset.ticker);
    lagreNotifPrefs(p);
  });

  document.getElementById('varsler-velg-alle')?.addEventListener('click', () => {
    const p = new Set(alleAksjer.map(a => a.ticker));
    lagreNotifPrefs(p);
    container.querySelectorAll('.notif-toggle').forEach(cb => { cb.checked = true; });
  });

  document.getElementById('varsler-fjern-alle')?.addEventListener('click', () => {
    lagreNotifPrefs(new Set());
    container.querySelectorAll('.notif-toggle').forEach(cb => { cb.checked = false; });
  });
}


// ── SAMMENLIGNINGSVERKTØY ─────────────────────────────────────────────────────
let sammenlignBasket = [];

function toggleSammenlign(ticker) {
  const idx = sammenlignBasket.indexOf(ticker);
  if (idx >= 0) {
    sammenlignBasket.splice(idx, 1);
  } else {
    if (sammenlignBasket.length >= 3) sammenlignBasket.shift();
    sammenlignBasket.push(ticker);
  }
  oppdaterSammenlignSkuff();
  document.querySelectorAll(`.sammenlign-btn[data-ticker="${ticker}"]`).forEach(btn => {
    const aktiv = sammenlignBasket.includes(ticker);
    btn.classList.toggle('text-brand-600',       aktiv);
    btn.classList.toggle('dark:text-brand-400',  aktiv);
    btn.classList.toggle('border-brand-500',     aktiv);
    btn.classList.toggle('bg-brand-50',          aktiv);
    btn.classList.toggle('dark:bg-brand-900/20', aktiv);
    btn.title     = aktiv ? 'Fjern fra sammenligning' : 'Sammenlign';
    btn.setAttribute('aria-label', aktiv ? 'Fjern fra sammenligning' : 'Legg til i sammenligning');
  });
}

function oppdaterSammenlignSkuff() {
  const skuff = document.getElementById('sammenlign-skuff');
  if (!skuff) return;
  if (sammenlignBasket.length === 0) { skuff.classList.add('hidden'); return; }
  skuff.classList.remove('hidden');
  const valgteEl = document.getElementById('sammenlign-valgte');
  valgteEl.innerHTML = sammenlignBasket.map(t => `
    <span class="flex items-center gap-1 bg-gray-100 dark:bg-gray-800 pl-2.5 pr-1.5 py-1 rounded-full text-sm font-semibold text-gray-900 dark:text-gray-100">
      ${escHtml(t)}
      <button class="sammenlign-fjern-btn text-gray-400 hover:text-red-500 leading-none text-base ml-0.5" data-ticker="${escHtml(t)}" aria-label="Fjern ${escHtml(t)}">×</button>
    </span>`).join('');
  valgteEl.onclick = e => {
    const btn = e.target.closest('.sammenlign-fjern-btn');
    if (btn) { e.stopPropagation(); toggleSammenlign(btn.dataset.ticker); }
  };
  document.getElementById('sammenlign-vis').disabled = sammenlignBasket.length < 2;
}

function visKomparasjonsModal() {
  const aksjer = sammenlignBasket.map(t => alleAksjer.find(a => a.ticker === t)).filter(Boolean);
  if (aksjer.length < 2) return;

  const RADER = [
    { label: 'Kurs',            fn: a => fmt(a.pris) + ' ' + a.valuta },
    { label: 'Yield',           fn: a => `<span class="${yieldKlasse(a.utbytte_yield)}">${fmtPst(a.utbytte_yield, 2)}</span>` },
    { label: 'Utbytte/aksje',   fn: a => a.utbytte_per_aksje > 0 ? fmt(a.utbytte_per_aksje) + ' ' + escHtml(a.valuta) : '—' },
    { label: 'Payout ratio',    fn: a => a.payout_ratio > 0 ? `<span class="${payoutKlasse(a.payout_ratio)}">${fmtPst(a.payout_ratio, 0)}</span>` : '—' },
    { label: 'Vekst 5 år',       fn: a => vekst5arVist(a) ? `<span class="${vekstKlasse(vekst5arVist(a))}">${vekstTekst(a)}</span>` : '—' },
    { label: 'Snitt yield', fn: a => a.snitt_yield_5ar > 0 ? `<span class="${yieldKlasse(a.snitt_yield_5ar)}">${fmtPst(a.snitt_yield_5ar, 1)}</span>` : '—' },
    { label: 'P/E',             fn: a => a.pe_ratio > 0 ? a.pe_ratio.toFixed(1).replace('.', ',') : '—' },
    { label: 'P/B',             fn: a => a.pb_ratio > 0 ? a.pb_ratio.toFixed(1).replace('.', ',') : '—' },
    { label: 'Score',           fn: a => scoreBadge(beregnScore(a)) },
    { label: 'År m/utbytte',    fn: a => a.ar_med_utbytte > 0 ? a.ar_med_utbytte + ' år' : '—' },
    { label: 'Markedsverdi',    fn: a => a.markedsverdi_mrd > 0 ? fmtTall(a.markedsverdi_mrd, 1) + ' mrd kr' : '—' },
    { label: 'Sektor',          fn: a => a.sektor },
    { label: 'Frekvens',        fn: a => frekvensBadge(a) || '—' },
    { label: 'Ex-dato',         fn: a => a.ex_dato ? formaterDato(a.ex_dato) : '—' },
    { label: 'Betalingsdato',   fn: a => a.betaling_dato ? formaterDato(a.betaling_dato) : '—' },
  ];

  document.getElementById('sammenlign-modal-body').innerHTML = `
    <table class="w-full text-sm min-w-[360px]">
      <thead>
        <tr class="border-b border-gray-100 dark:border-gray-800">
          <th class="text-left py-2 pr-4 text-xs font-semibold uppercase tracking-wide text-gray-400 w-28 sm:w-36"></th>
          ${aksjer.map(a => `
            <th class="py-2 px-2 text-center">
              <div class="font-semibold text-gray-900 dark:text-gray-100">${escHtml(a.ticker)}</div>
              <div class="text-xs text-gray-400 font-normal mt-0.5 hidden sm:block truncate max-w-[110px] mx-auto">${escHtml(a.navn)}</div>
            </th>`).join('')}
        </tr>
      </thead>
      <tbody class="divide-y divide-gray-50 dark:divide-gray-800/50">
        ${RADER.map(r => `
          <tr class="hover:bg-gray-50 dark:hover:bg-gray-800/30">
            <td class="py-2 pr-4 text-xs text-gray-500 dark:text-gray-400 font-medium">${r.label}</td>
            ${aksjer.map(a => `<td class="py-2 px-2 text-center">${r.fn(a)}</td>`).join('')}
          </tr>`).join('')}
      </tbody>
    </table>
    <p class="text-xs text-gray-400 mt-4 text-center">Del: <a href="?sammenlign=${sammenlignBasket.join(',')}" class="text-brand-600 hover:underline">${location.origin}?sammenlign=${sammenlignBasket.join(',')}</a></p>`;

  const modal = document.getElementById('sammenlign-modal');
  modal.classList.remove('hidden');
  modal.classList.add('flex');
  document.body.style.overflow = 'hidden';
}

function initSammenligning() {
  // Hint-knapp i mobil-sort-rad: åpner skuffen og viser en toast om funksjonen
  document.getElementById('mobil-sammenlign-hint')?.addEventListener('click', () => {
    const skuff = document.getElementById('sammenlign-skuff');
    if (sammenlignBasket.length >= 2) {
      visKomparasjonsModal();
    } else {
      // Finn første tilgjengelige sammenlign-knapp og animér den
      const forsteBtn = document.querySelector('.sammenlign-btn[data-ticker]');
      if (forsteBtn) {
        forsteBtn.classList.add('ring-2', 'ring-brand-500', 'ring-offset-1');
        forsteBtn.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setTimeout(() => forsteBtn.classList.remove('ring-2', 'ring-brand-500', 'ring-offset-1'), 1800);
      }
      // Vis kort melding
      let toast = document.getElementById('sammenlign-toast');
      if (!toast) {
        toast = document.createElement('div');
        toast.id = 'sammenlign-toast';
        toast.className = 'fixed bottom-20 left-1/2 -translate-x-1/2 z-50 bg-gray-900 dark:bg-gray-700 text-white text-sm px-4 py-2 rounded-full shadow-lg pointer-events-none transition-opacity';
        document.body.appendChild(toast);
      }
      toast.textContent = 'Trykk ⚖ på en aksje for å sammenligne';
      toast.style.opacity = '1';
      setTimeout(() => { toast.style.opacity = '0'; }, 2500);
    }
  });

  document.getElementById('sammenlign-vis')?.addEventListener('click', visKomparasjonsModal);
  document.getElementById('sammenlign-tom')?.addEventListener('click', () => {
    sammenlignBasket = [];
    oppdaterSammenlignSkuff();
    visOversikt();
  });
  const lukkModal = () => {
    document.getElementById('sammenlign-modal').classList.add('hidden');
    document.getElementById('sammenlign-modal').classList.remove('flex');
    document.body.style.overflow = '';
  };
  document.getElementById('sammenlign-modal-lukk')?.addEventListener('click', lukkModal);
  document.getElementById('sammenlign-modal')?.addEventListener('click', e => {
    if (e.target === e.currentTarget) lukkModal();
  });

  // URL-param: ?sammenlign=EQNR,DNB,ORK
  const param = new URLSearchParams(location.search).get('sammenlign');
  if (param) {
    param.split(',').slice(0, 3).forEach(t => {
      const upper = t.trim().toUpperCase();
      if (upper && !sammenlignBasket.includes(upper)) sammenlignBasket.push(upper);
    });
    if (sammenlignBasket.length >= 2) window._pendingKomparasjon = true;
  }
}

// --- ANNONSERT UTBYTTE-KALKULATOR ---

let _annValgtAksje = null;
let _annInitiert = false;

function initAnnonsertKalkulator() {
  if (_annInitiert) { _annOppdaterResultat(); return; }
  _annInitiert = true;

  const sokEl     = document.getElementById('ann-sok');
  const forslagEl = document.getElementById('ann-forslag');
  const nullstillEl = document.getElementById('ann-nullstill');
  const belopEl   = document.getElementById('ann-belop');

  function lukkForslag() { forslagEl.classList.add('hidden'); }

  function visForslag(tekst) {
    const t = tekst.trim().toLowerCase();
    const alle = window.alleAksjer || [];
    const treff = alle
      .filter(a => a.ticker.toLowerCase().includes(t) || (a.navn || '').toLowerCase().includes(t))
      .slice(0, 12);

    if (!treff.length) { lukkForslag(); return; }

    forslagEl.innerHTML = treff.map(a => {
      const yield_ = a.utbytte_yield || 0;
      const yieldStr = yield_ > 0 ? `<span class="text-green-600 dark:text-green-400 font-medium">${fmtPst(yield_, 1)}</span>` : '<span class="text-gray-400">—</span>';
      return `<li class="flex items-center justify-between px-3 py-2 hover:bg-gray-50 dark:hover:bg-gray-800 cursor-pointer"
                  data-ticker="${escHtml(a.ticker)}">
        <span><span class="font-semibold">${escHtml(a.ticker)}</span> <span class="text-gray-500 dark:text-gray-400 text-xs">${escHtml(a.navn || '')}</span></span>
        ${yieldStr}
      </li>`;
    }).join('');
    forslagEl.classList.remove('hidden');
  }

  function velgAksje(ticker) {
    const alle = window.alleAksjer || [];
    _annValgtAksje = alle.find(a => a.ticker === ticker) || null;
    if (_annValgtAksje) {
      sokEl.value = `${_annValgtAksje.ticker} — ${_annValgtAksje.navn || ''}`;
      nullstillEl.classList.remove('hidden');
    }
    lukkForslag();
    _annOppdaterResultat();
    _annBygTopp();
  }

  sokEl.addEventListener('input', () => {
    _annValgtAksje = null;
    nullstillEl.classList.add('hidden');
    document.getElementById('ann-resultat').classList.add('hidden');
    document.getElementById('ann-ingen').classList.add('hidden');
    visForslag(sokEl.value);
  });

  sokEl.addEventListener('keydown', e => {
    if (e.key === 'Escape') lukkForslag();
  });

  forslagEl.addEventListener('click', e => {
    const li = e.target.closest('li[data-ticker]');
    if (li) velgAksje(li.dataset.ticker);
  });

  nullstillEl.addEventListener('click', () => {
    _annValgtAksje = null;
    sokEl.value = '';
    nullstillEl.classList.add('hidden');
    document.getElementById('ann-resultat').classList.add('hidden');
    document.getElementById('ann-ingen').classList.add('hidden');
    sokEl.focus();
  });

  belopEl.addEventListener('input', _annOppdaterResultat);

  document.addEventListener('click', e => {
    if (!sokEl.contains(e.target) && !forslagEl.contains(e.target)) lukkForslag();
  });

  _annBygTopp();
}

function _annOppdaterResultat() {
  const a = _annValgtAksje;
  const resultatEl = document.getElementById('ann-resultat');
  const ingenEl    = document.getElementById('ann-ingen');
  if (!a) { resultatEl.classList.add('hidden'); ingenEl.classList.add('hidden'); return; }

  const belop  = parseFloat(document.getElementById('ann-belop').value) || 0;
  const kurs   = a.pris || a.kurs || 0;
  const upa    = a.utbytte_per_aksje || 0;
  const yield_ = a.utbytte_yield || 0;
  const snitt5 = a.snitt_yield_5ar || 0;
  const ex     = a.ex_dato || a.neste_ex_dato || '';
  const valuta = a.valuta || 'NOK';

  if (kurs <= 0 && upa <= 0) {
    resultatEl.classList.add('hidden');
    ingenEl.classList.remove('hidden');
    return;
  }

  const antall       = kurs > 0 ? Math.floor(belop / kurs) : 0;
  const faktiskBelop = antall * kurs;
  const utbytteAar   = upa > 0 ? antall * upa : (yield_ / 100) * faktiskBelop;
  const utbytteMnd   = utbytteAar / 12;
  const netto        = utbytteAar * (1 - SKATTESATS);
  const effYield     = faktiskBelop > 0 ? (utbytteAar / faktiskBelop) * 100 : yield_;

  const fmtKr = v => new Intl.NumberFormat('nb-NO', { style: 'currency', currency: 'NOK', maximumFractionDigits: 0 }).format(v);
  const fmtTall = v => new Intl.NumberFormat('nb-NO', { maximumFractionDigits: 2 }).format(v);

  document.getElementById('ann-res-antall').textContent = fmtTall(antall);
  document.getElementById('ann-res-kurs').textContent   = kurs > 0 ? `@ ${fmtTall(kurs)} ${valuta}` : '—';
  document.getElementById('ann-res-utbytte').textContent = fmtKr(utbytteAar);
  document.getElementById('ann-res-upa').textContent    = upa > 0 ? `${fmtTall(upa)} ${valuta} per aksje` : 'Basert på yield';
  document.getElementById('ann-res-yield').textContent  = effYield > 0 ? `${fmtPst(effYield, 2)}` : '—';
  document.getElementById('ann-res-mnd').textContent    = fmtKr(utbytteMnd);
  document.getElementById('ann-res-netto').textContent  = fmtKr(netto);

  const snitt5El = document.getElementById('ann-res-snitt5');
  if (snitt5 > 0) {
    snitt5El.textContent = `${snittNavn(a)}: ${fmtPst(snitt5, 1)}`;
    snitt5El.classList.remove('hidden');
  } else {
    snitt5El.classList.add('hidden');
  }

  const exKort = document.getElementById('ann-res-ex-kort');
  if (ex) {
    document.getElementById('ann-res-ex').textContent = formaterDato(ex);
    exKort.classList.remove('hidden');
  } else {
    exKort.classList.add('hidden');
  }

  const infoEl = document.getElementById('ann-aksje-info');
  const infoDeler = [];
  if (a.navn)    infoDeler.push(`<span class="font-medium">${escHtml(a.navn)}</span>`);
  if (a.sektor)  infoDeler.push(`Sektor: ${escHtml(a.sektor)}`);
  if (a.frekvens && !utenUtbyttebevis(a)) infoDeler.push(`Utbyttefrekvens: ${escHtml(a.frekvens)}`);
  if (belop > 0 && faktiskBelop < belop) {
    const rest = belop - faktiskBelop;
    infoDeler.push(`Ubrukt beløp: ${fmtKr(rest)} (${antall} hele aksjer)`);
  }
  infoEl.innerHTML = infoDeler.map(d => `<div>${d}</div>`).join('');

  ingenEl.classList.add('hidden');
  resultatEl.classList.remove('hidden');
}

// Topp ti etter yield i Verktøy → Annonsert. Samme rangeringsregel som
// topplistene og «Høyeste yield» (iRangering): AKAST (salgsproveny) og STST
// (avvikling) sto som nr. 1 og 9 her mens kortet rett over viste OET
// (vedlikeholdet 2026-12-08). Listen sorterer på årsraten, ikke på et
// annonsert beløp, så overskriften er «Høyest yield».
function annonsertTopp(alle) {
  return (alle || [])
    .filter(a => (a.utbytte_yield || 0) > 0 && iRangering(a))
    .sort((a, b) => (b.utbytte_yield || 0) - (a.utbytte_yield || 0))
    .slice(0, 10);
}

function _annBygTopp() {
  const liste = document.getElementById('ann-topp-liste');
  if (!liste) return;
  const topp = annonsertTopp(window.alleAksjer || []);

  if (!topp.length) { liste.innerHTML = '<p class="text-xs text-gray-400">Ingen data tilgjengelig.</p>'; return; }

  liste.innerHTML = topp.map((a, i) => {
    const yield_ = fmtPst(a.utbytte_yield || 0, 1);
    return `<button class="ann-topp-btn w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors text-left"
                data-ticker="${escHtml(a.ticker)}">
      <span class="flex items-center gap-2">
        <span class="text-xs tabular-nums text-gray-400 w-6 text-right shrink-0">${i + 1}.</span>
        <span class="font-semibold">${escHtml(a.ticker)}</span>
        <span class="text-gray-500 dark:text-gray-400 text-xs hidden sm:inline">${escHtml(a.navn || '')}</span>
      </span>
      <span class="font-semibold text-green-600 dark:text-green-400">${yield_}</span>
    </button>`;
  }).join('');

  liste.addEventListener('click', e => {
    const btn = e.target.closest('.ann-topp-btn[data-ticker]');
    if (!btn) return;
    const ticker = btn.dataset.ticker;
    const alle2  = window.alleAksjer || [];
    _annValgtAksje = alle2.find(a => a.ticker === ticker) || null;
    if (_annValgtAksje) {
      const sokEl = document.getElementById('ann-sok');
      sokEl.value = `${_annValgtAksje.ticker} — ${_annValgtAksje.navn || ''}`;
      document.getElementById('ann-nullstill').classList.remove('hidden');
      _annOppdaterResultat();
    }
  });
}

// Node.js test export
if (typeof module !== 'undefined') module.exports = { visImportPreview, KORT_PLASS, hoyestYieldKort, besteYieldTekst, nesteFokus, visVarsel, gruppeTelling, oppdaterModalEndring, initVarsler, sisteUtbytteKort, annonsertTopp, utdelingerPaaPause, vekst5arVist, vekstTekst, utenUtbyttebevis, frekvensTekst, frekvensBadge, modalEndring, sektorSnittYield, utdatertMerke, modalUtdatert, hendelseUtenMal, iRangering, hoyestYield, saerutbytteFotnote, aaretsArsutbytte, aaretsNedgang, ordinaerPerAr, ordinaerHistorikk, markedsplassTekst, hendelseMerke, nyMilepel, delLenkeData, pentAkse, fmtPst, fmtTall, dagerTil, dagerTilTekst, datoKort, aksjerTekst, snittNavn, utbytteKutt, modalHendelse, beregnRisiko, forklarRisiko, vekstFraTopp, beregnMal, forklarMal, bevegelserOverskrift, utbytteRekke, stabileAr, exForbeholdGjelder, utbyttePerioder, vistOverBetalt, arsrateMerke, oyeblikksbilde, forsteBilde, finnEndringer, nyttSidenSistHtml, modalBetaltBoks, supplertFotnote, csvFelt, delCSVLinje, parseCSV, lokalIsoDato, fmt, formaterDato, yieldKlasse, payoutKlasse, vekstKlasse, beregnScore, beregnBaerekraft, beregnYtdInntekt, yieldErDelaar, utbetaltHittil, utbyttesplittStemmer, delaarMotbevist, maanederTekst, modalEkstraordinaerNote, kapitalAndel, modalKapitalNote, kapitalSkattTekst, aksjerMedExIMaaned, beregnHvisKjopt, hvisStartAar, beregnAskMotVanlig, fmtUtbytte, sisteUtbytteTekst, modalOmSelskapet, vekslOmSelskapet, dripGevinst, _simulerKalkulator, askStatus, askTekst, modalKontoer };
