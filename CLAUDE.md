# CLAUDE.md — AI Assistant Guide for Utbytte-Aksjer (exday.no)

## Project Overview

This is a Progressive Web App (PWA) for tracking Norwegian dividend-paying stocks listed on Oslo Børs (Oslo Stock Exchange). It is hosted on GitHub Pages at **exday.no** and has no server-side runtime — all logic runs in the browser or in scheduled GitHub Actions.

---

## Pause on visible changes while Google updates (from 2027-01-01)

Google's January 2027 core update is rolling out, and December had many changes. The
owner: «Vi må ikke ødelegge for oss selv med å endre for mye på kort tid om det er
noe Google reagerer på». **Until one week after the update is finished** (check
https://status.search.google.com/products/rGHU1u87FJnkP6W2GwMi/history):

- no new page types, no change of titles, descriptions, H1 or URLs, and no change of
  the template that moves many pages at once;
- allowed: data, error fixes, new report summaries, events and delistings, and the
  yearly edition «Beste utbytteaksjer 2027».

Remove this section when the pause is over.

## Project Color Palette

**IMPORTANT: This project uses green as its primary brand color — NOT the Arctic organization colors.**

> ### ⛔ Arctic branding is strictly off-limits in this project
>
> exday.no is a **standalone, private project** — it is NOT an Arctic deliverable and has no
> connection to the Arctic brand, templates or visual identity. The Arctic colours mentioned in
> the organization context (Navy `#132A50`, Teal `#2E7B7B`, LightBlue `#91C4D8`, DarkTeal
> `#1E5C5C`, RedAccent `#8B2020`) and any Arctic document/page templates must **NEVER** be used
> anywhere in this repository. This applies to **every surface**:
>
> - Hand-written HTML pages (`index.html`, `om/`, `faq/`, `artikler/`, `verktoy/`, …)
> - **Generated page templates in `scripts/fetch_stocks.py`** (stock/sector/overview/toppliste
>   templates) — colours placed here propagate to 180+ pages on the next regeneration
> - Promo images (`promo/`), logos, CSS (`assets/`), inline styles and SVG
>
> **Incident log:** Arctic colours leaked into the SEO templates in `fetch_stocks.py` and
> `om/index.html`; removed 2026-07-05. Before committing design changes, verify with:
>
> ```bash
> grep -rn -i -E "132A50|1E5C5C|2E7B7B|91C4D8|8B2020|rgba?\((19, ?42, ?80|30, ?92, ?92|46, ?123, ?123|145, ?196, ?216|139, ?32, ?32)\b" --include="*.html" --include="*.css" --include="*.js" --include="*.py" .
> ```
>
> This must return zero hits (documentation files excepted). The `rgba()` half
> was added on 2026-10-14: the «Alle sektorer» card on the front page carried
> the Arctic teal as `rgba(46,123,123,0.07)`, which the hex-only grep never saw.

**Muted palette (2026-11-08).** Tailwind's own green, amber and red were
bright consumer colours and made the site look generated. `@theme` in
`assets/tw-input.css` now redefines `green-*`, `amber-*` and `red-*`, so every
existing class (`bg-green-700`, `text-amber-800`, `text-red-600` …) takes the
muted value without touching the markup. `brand-*` is the same scale as
`green-*`. Hand-written CSS, inline styles and the templates in
`fetch_stocks.py` use the same hex values.

| Step | green / brand | amber (warns) | red (down) |
|---|---|---|---|
| 50 | `#f3f7f5` | `#fbf8f0` | `#fbf4f3` |
| 100 | `#e3eee8` | `#f5edd8` | `#f6e4e2` |
| 200 | `#c6dccf` | `#ead9b0` | `#ebc7c3` |
| 300 | `#9cc2ad` | `#dcc183` | `#dca19b` |
| 400 | `#6fa98a` | `#cfa65a` | `#cf7a72` |
| 500 | `#3f8a63` | `#b98a3a` | `#bd534a` |
| 600 | `#2f7352` | `#9c7029` | `#a8433b` |
| 700 | `#275f45` | `#805a22` | `#8e3831` |
| 800 | `#214d39` | `#69491e` | `#74302b` |
| 900 | `#1b3f2f` | `#573d1b` | `#602a26` |
| 950 | `#0f251b` | `#30210f` | `#351513` |

The green is a forest green at a hue of about 150°, well away from teal.

| Role | Light mode | Dark mode | Tailwind class |
|------|-----------|-----------|----------------|
| Primary action / CTA | `#2f7352` (green-600) | `#2f7352` | `bg-green-600` |
| Primary hover | `#275f45` (green-700) | `#275f45` | `bg-green-700` |
| Link text | `#275f45` / `#2f7352` | `#6fa98a` (green-400) | `text-green-700 dark:text-green-400` |
| Background tint | `#f3f7f5` (green-50) | `rgba(27,63,47,0.2)` | `bg-green-50` |
| Border accent | `#c6dccf` (green-200) | `#214d39` (green-800) | `border-green-200` |
| Hero (`/aksjer/`, `/aksjer/sektor/`) | flat `#1c2631`, border `#2a3542`; no gradient | — | — |
| Icon tiles | `#f1f5f9` on `#475569`, one colour for all | `#273241` / `#cbd5e1` | `bg-slate-100 text-slate-600` |
| PWA theme-color | `#2f7352` | — | — |

**No decorative colours.** Blue, sky, indigo, violet, purple, fuchsia, pink,
teal and cyan classes were converted to `slate-*`, orange and yellow to
`amber-*`, rose to `red-*`, emerald to `green-*`. Do not bring them back for
decoration; a new colour has to mean something.

**Chart categories** keep distinct, muted colours: `SEKTOR_FARGE` and
`CHART_FARGER` in `assets/ui.js`, `farger` in `visMiniSektorChart()` in
`assets/portefolje.js`.

**The logo keeps its own colours**, in the SVG files in `logo/` and the favicon.
They are not part of the palette above; do not «fix» them.

Gray scale (UI chrome, text, borders) uses standard Tailwind gray: `gray-50`→`gray-950`.

**Visual roles (`STYLE.md`, 2026-10-11).** Numbers are neutral (`gray-900` /
`gray-100`). Green and red mean direction only, as in the price chart. Links and
buttons use `green-700`. Boxes are coloured only when the colour means something:
amber warns, grey explains. Tickers are semibold `gray-900` / `gray-100`, not
green monospace. Only the score keeps a pill. The stock page template and the
app (`/app/`, since 2026-10-20) follow these rules, and since 2026-11-08 the
overview, sector and toplist templates and the calendar do too. Chart series that need telling
apart (sector donut, OSEBX line) keep their palette.

**Font: Inter, self-hosted** in `assets/fonts/` (variable, latin subset, SIL
OFL). It is set as `--font-sans` in `tw-input.css`. Never load it from Google
Fonts: that request sends the visitor's IP address to Google before consent.
`table` gets `tabular-nums` globally. Percentages read `3,48 %`, with a
non-breaking space; `_pst()` in `fetch_stocks.py` writes them that way. Never
use it for SVG or CSS values. `@font-face` also sits at the top of
`assets/style.css`, since the overview and toplists load only that sheet, and
no page may set another font on `body` (`TestInterOveralt`).

**Core capabilities:**
- Real-time and historical dividend data for 163 Norwegian stocks
- Personal portfolio tracking with cost basis (FIFO), IRR, TWR, and tax calculations
- Dividend calendar, sector filters, dividend score rankings, sector rebalancing tool
- Offline-capable via Service Worker; installable as PWA

---

## Repository Structure

```
Utbytte-Aksjer/
├── .github/workflows/         # GitHub Actions CI/CD
│   ├── update-og-deploy.yml   # Data fetch 4× daily + GitHub Pages deploy
│   ├── oppdater-priser.yml    # Price updates every 15 min on weekdays
│   ├── deploy-only.yml        # Lightweight Pages deploy (workflow_dispatch)
│   ├── kodeendring.yml        # Starts the data job when the code behind the numbers changes
│   ├── klokke.yml             # Chain of runs, Sunday evening to Friday: starts the price and data jobs itself
│   ├── vekk-klokka.yml        # Starts the clock on a push to main when none is running
│   └── tester.yml             # Runs the JS + Python test suites on push/PR
├── en/stocks/                 # English stock pages, generated (see «English pages»)
├── assets/                    # All frontend JS and CSS
│   ├── app.js                 # Bootstrap, data loading, cache management, escHtml()
│   ├── storage.js             # localStorage abstraction layer
│   ├── ui.js                  # All UI rendering and DOM manipulation
│   ├── portefolje.js          # Portfolio math (FIFO, IRR, TWR, tax) + rebalancing
│   ├── consent.js             # Reopens Google's consent message; the banner is gone (2026-11-15)
│   ├── qrcode.min.js          # QR code library (vendored, no CDN dependency)
│   ├── style.css              # Custom CSS layered on Tailwind
│   ├── tailwind.css           # Generated/minified Tailwind v4 output
│   └── tw-input.css           # Tailwind config with brand colors
├── data/                      # JSON data files
│   ├── aksjer.json            # Auto-generated daily: full stock dataset (uten kurs_historikk)
│   ├── kurs/{TICKER}.json     # Auto-generated: kurshistorikk, lastes on-demand (+ OSEBX.json, ukentlig indeks)
│   ├── tickers.json           # Manually maintained: 163 stock definitions
│   ├── priser.json            # Real-time prices, updated every 15 min
│   ├── fallback_data.json     # Fallback when API fetch fails
│   ├── hentelogg.json         # Auto-generated: per-ticker fetch diagnostics
│   ├── ticker_status.json     # Auto-generated: stale-ticker state across runs
│   └── ticker_varsler.json    # Auto-generated: current stale-ticker alerts
├── scripts/                   # Python data pipeline
│   ├── fetch_stocks.py        # Main pipeline: Yahoo Finance → aksjer.json + SEO pages
│   ├── fetch_priser.py        # Lightweight price updater → priser.json
│   ├── regenerer_sider.py     # Regenerates /aksjer/{TICKER}/index.html without full fetch
│   ├── utvid_beskrivelser.py  # Enriches stock descriptions in tickers.json
│   ├── valider_data.py        # Data quality validation script
│   ├── sjekk_utdaterte.py     # Detects delisted/renamed/duplicate tickers
│   ├── oppdater_hendelser.py  # Event calendar from Newsweb → hendelser.json
│   ├── hent_beskrivelser.py   # One-off: factual descriptions from Yahoo (see HENT_BESKRIVELSER_SETUP.md)
│   ├── sjekk_tema.py          # Verifies dark mode init on every page
│   ├── sjekk_klasser.py       # Verifies every Tailwind class is compiled
│   ├── sjekk_antall.py        # Finds hard-coded stock counts that should be markers
│   ├── sjekk_titler.py        # Lists stock-page titles over 60 chars or without an amount
│   ├── kvartalsrapport.py     # Report summaries: source text, the gate, the queue
│   ├── seo.py                 # Search Console export (uploaded by the owner) and page checks
│   ├── vedlikehold.py         # Daily maintenance: Actions runs, live site, stocks in/out from NewsWeb
│   ├── nettstedfiler.py       # Copies the site without internal files for the Pages deploy
│   ├── sjekk_sprak.py         # Counts dashes and AI phrasing in published text (SKRIVESTIL.md)
│   ├── valider_innledning.py  # Gate for the company texts: --ko, --skriv, --ticker
│   ├── test_sjekk_utdaterte.py # Tests for sjekk_utdaterte.py (stdlib unittest)
│   ├── test_sjekk_tema.py     # Tests for sjekk_tema.py
│   ├── test_sjekk_klasser.py  # Tests for sjekk_klasser.py
│   ├── test_sjekk_antall.py   # Tests for sjekk_antall.py
│   ├── test_vedlikehold.py    # Tests for vedlikehold.py
│   └── requirements.txt       # Python deps: yfinance>=0.2.36
├── tests/                     # Node.js unit tests
│   ├── app.test.js            # Tests: data freshness indicator, escHtml
│   ├── portefolje.test.js     # Tests: FIFO, IRR, TWR
│   ├── storage.test.js        # Tests: favorites, watchlists
│   └── ui.test.js             # Tests: formatting, scoring, classification
├── aksjer/                    # Auto-generated SEO pages (one per stock ticker, 163 pages)
├── aksjer/sektor/             # Sector overview pages (15 sectors, auto-generated)
├── bevegelser/                # Stock movement history pages
├── faq/                       # FAQ pages
├── innstillinger/             # Settings page (/innstillinger/)
├── kalkulator/                # Calculator pages
├── personvern/                # Privacy policy (v3)
├── promo/                     # Promotional assets
├── uke/                       # Weekly data pages
├── utbyttekalender/           # Dividend calendar pages
├── utbyttekalkulator/         # Dividend calculator pages
├── index.html                 # Main SPA, all modal templates
├── manifest.json              # PWA manifest
├── sw.js                      # Service Worker (cache-first/network-first strategy)
├── sitemap.xml                # SEO sitemap (~200 URLs, generated)
├── robots.txt                 # Search engine directives
├── CNAME                      # Custom domain: exday.no
├── _config.yml                # What Pages must NOT publish (*.md, scripts/, tests/, promo/ …)
├── SECURITY_ROADMAP.md        # Security review findings and fix status
├── package.json               # npm scripts: test, build:css, watch:css
├── README.md                  # Project overview and setup instructions
├── ROADMAP.md                 # Planned features
├── ROADMAP_COMPLETED.md       # Completed features log
└── ROADMAP_NYE_IDEER.md       # Backlog of new ideas
```

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5 + Vanilla JavaScript (no frameworks) + Tailwind CSS v4 |
| PWA | Service Worker + Web App Manifest |
| Analytics | Google Analytics with Consent Mode v2 |
| Monetization | Google AdSense |
| Data Pipeline | Python 3.12 + `yfinance` + DNB Markets scraping + Euronext CSV |
| CI/CD | GitHub Actions |
| Hosting | GitHub Pages |
| Testing | Node.js built-in `node:test` module |

**No build step for JavaScript** — files are served as-is. CSS is built with Tailwind CLI.

---

## Development Workflow

### Running Tests

```bash
npm test                                # 63 JS tests (node:test)
python scripts/test_sjekk_utdaterte.py  # 59 Python tests (stdlib unittest)
python scripts/test_fetch_stocks.py     # 52 Python tests (pipeline + maler)
python scripts/test_fetch_priser.py     # 6 Python tests (kurs skrives aldri bakover)
python scripts/test_sjekk_sprak.py      # 9 Python tests (skrivestil)
python scripts/test_valider_innledning.py  # 11 Python tests (selskapstekster)
python scripts/test_oppdater_hendelser.py  # 7 Python tests (hendelseskalender)
python scripts/test_sjekk_tema.py       # 10 Python tests (mørk modus på hver side)
python scripts/test_sjekk_klasser.py    # 10 Python tests (CSS-klasser finnes)
python scripts/test_sjekk_antall.py     # 11 Python tests (aksjetellinger bruker markør)
python scripts/test_vedlikehold.py      # 32 Python tests (inn/ut fra NewsWeb, ferskhet)
python scripts/test_nettstedfiler.py    # 11 Python tests (interne filer holdes utenfor nettstedet)
python scripts/test_seo.py              # 14 Python tests (Search Console-eksport og sidesjekk)
# npm test dekker også tests/app.test.js — ferskhetsindikator + escHtml
```

Both suites run automatically in CI (`.github/workflows/tester.yml`) on push and PR
touching `assets/`, `scripts/`, `tests/`, `package.json` or a hand-written `.html`
page (`aksjer/**` excluded — generated). Neither needs network access or npm
packages — the JS tests `require()` `assets/*.js` directly.

### Building CSS

```bash
npm run build:css    # One-time build
npm run watch:css    # Watch mode during development
```

Tailwind input: `assets/tw-input.css` → output: `assets/tailwind.css`

### Python Data Scripts

```bash
pip install -r scripts/requirements.txt
python scripts/fetch_stocks.py        # Full fetch: aksjer.json + all SEO pages (~45 min)
python scripts/regenerer_sider.py     # Regenerate HTML pages only (fast, no Yahoo Finance)
python scripts/utvid_beskrivelser.py  # Expand descriptions in tickers.json
python scripts/fetch_priser.py        # Update priser.json
python scripts/valider_data.py        # Run data quality checks on aksjer.json
python scripts/sjekk_utdaterte.py     # Detect delisted/renamed/duplicate tickers
python scripts/test_sjekk_utdaterte.py  # Tests for the stale-ticker checks
```

### Local Development

```bash
python -m http.server 8000
```

Note: The Service Worker requires HTTPS or `localhost` to function.

---

## Automated CI/CD (GitHub Actions)

### Daily Data Pipeline (`update-og-deploy.yml`)

- **Trigger:** Weekdays 07:41, 10:41, 13:41 and 16:41 UTC + manual `workflow_dispatch`
- **Steps:**
  1. `oppdater-data`: Runs `fetch_stocks.py`, commits updated `data/aksjer.json` and stock SEO pages to `main`
  2. `deploy-pages`: Bumps Service Worker cache version (`CACHE = 'exday-v{SHA}'`), deploys to GitHub Pages

### Data run on code change (`kodeendring.yml`, 2026-10-18)

A push to `main` that changes `fetch_stocks.py`, the modules it imports
(`utvid_beskrivelser.py`, `sektortekster.py`), `oppdater_hendelser.py` or
`data/tickers.json` starts `update-og-deploy.yml` through `workflow_dispatch`.
Before this, a fix merged on a Friday evening reached the pages on Monday
afternoon. The data job's own commits touch none of these files, and the job
is skipped for `github-actions[bot]` in any case. A run on a weekend is fine:
`kursdag()` in `app.js` dates it to Friday.

**Two data runs can race (2026-11-23).** The 16:41 UTC run, still on the old
code, pushed its commit at 16:50:46. Four seconds earlier PR #169 had merged
and `kodeendring.yml` had started a new run, which cancelled the old one
(`cancel-in-progress`) but not its push. The new run fetched for ten minutes
and then failed on `git pull --rebase` with conflicts in 326 generated files,
so the new page top stayed off every generated page until the next slot.
The commit step now uses `git pull --rebase -X theirs`: the run's own files
win, since everything the data job commits is generated and the last run has
the newest code and numbers. `kodeendring.yml` also watches
`update-og-deploy.yml`, so a fix to the data job itself is run at once.

**`deploy-pages` can miss its own artifact (2026-11-24).** 6 of the 14 Actions
deploys between 23 November 16:08 and 24 November 03:14 UTC failed with
`Fetching artifact metadata failed … No artifacts named "github-pages" were
found for this workflow run`. In the four logs that were read, the artifact
had been uploaded and had an ID; `deploy-pages` asked for the run's artifact
list 0,3 to 0,6 seconds later and got an empty answer. The runs that went
through took about 0,4 seconds on the same step, so this is a lag in GitHub's
artifact list, not a fault in our files. It fails before a deployment is
created, so a second attempt is safe.

- Both `update-og-deploy.yml` and `deploy-only.yml` now try `deploy-pages`
  three times, with 20 and 60 seconds of waiting before the second and third.
  The first two attempts use `continue-on-error`, the third does not, and the
  environment URL comes from the attempt that succeeded.
  `TestDeploySteg.test_deploy_pages_har_tre_forsok` fails if that goes.
- **What readers see does not depend on this job.** While Pages is set to
  «Deploy from a branch», the live `sw.js` still read `exday-v10` on 24
  November, also after an Actions deploy had gone green, so the site comes from
  GitHub's own branch build. The failed deploys cost red runs and notices, not
  stale pages. The SW cache name is only bumped when Settings → Pages → Source
  is «GitHub Actions», which is the owner's to set (see «Internal files were
  public»).
- **The retry path has not run in production yet.** A session cannot start the
  workflow (403), so the first test is the data run that merging this change
  starts through `kodeendring.yml`.

### The trading-day clock (`klokke.yml` + `scripts/klokke.py`, 2026-10-18)

GitHub's scheduler kept failing even after the minutes were moved off the hour:
in October 2026 the price job ran about three of 37 times a day and the data job
started three to five hours late. `klokke.yml` therefore runs as a chain of
runs and starts the work itself with `workflow_dispatch`, which GitHub runs at
once:

- **The plan is in Oslo time** (`plan()`): prices at :07/:22/:37/:52 from 09:07
  to 16:52 plus 17:07 and 17:37, data at 08:41, 11:41, 14:41 and 17:41. Unlike
  the UTC crons it does not shift an hour with daylight saving.
- **Before each start it asks GitHub when the job last started** (`skal_startes()`).
  If that was after the planned time, because the cron did fire or a previous
  clock just started it, it does nothing. Several missed slots give one start,
  not one per slot. An unknown answer starts the job: an extra run costs little.
- **A run lasts at most six hours.** When it has lived for 5½ hours (`GRENSE`)
  it starts a new clock and exits.
- Holidays are not in the plan. A price run on a closed exchange commits nothing.

The old crons in `oppdater-priser.yml` and `update-og-deploy.yml` stay as a
fallback; `vedlikehold.py` still reads them.

#### The chain runs through the night (2026-11-09)

The first version stopped after the last slot and waited for its own cron to
start it the next morning. Two faults came out of that:

- **The cron came five to ten hours late, every day.** From 19 October to
  9 November the first clock of the day started between 13:01 and 17:04 Oslo
  time, so the site had no price updates for the first half of every trading
  day. On 9 November it started after the close, and the whole day went
  without one. The data job's own cron shows the same delay (four slots, each
  five to eight hours late).
- **A clock that started after midnight looped.** On 3 November a delayed cron
  run started at 00:12. The next slot (08:41) was more than `GRENSE` away, and
  the rule was «hand over now» to a new run, which saw the same thing. About
  1 000 runs in three hours, one every ten seconds, until 03:11.

`neste_steg()` now decides, and it is pure and tested:

- **VENT:** the next slot is reached before this run's deadline. Sleep until it.
- **OVERLEVER:** it is not. Sleep until the deadline, then start a new clock.
  The run waits first, so it has always lived `GRENSE` before it hands over.
  `MIN_LEVETID` (30 minutes) refuses a hand-over from a younger run, in case
  the rule above is broken by a later change.
- **FERDIG:** the next slot is more than `MAKS_VENT` (20 hours) away. That is
  the weekend: the chain ends on Friday evening.

`neste_i_planen()` looks past midnight, so on a weekday evening the next slot
is tomorrow's 08:41 and the chain carries on through the night. The cron is
now only the restart: it tries every half hour around the clock on weekdays
and from Sunday afternoon, and any run that starts before Monday 08:41 holds
the chain until then. A failed hand-over makes the run red.

- **Cost:** one runner sleeps from Sunday evening to Friday evening. The
  repository is public, so the minutes are free, but it is a machine held for
  waiting. Two ways to avoid it, both for the owner: an external scheduler
  that sends one `workflow_dispatch` to `klokke.yml` each weekday morning
  (needs a token stored outside GitHub), or a job that waits in an
  environment with a wait timer, which uses no runner (needs the environment
  created under Settings → Environments).
- **A «cancelled» clock run is normal.** A cron run that is queued behind the
  running clock is replaced when the clock starts its own successor.
- Durations are measured with `sekunder()`. Two datetimes in the same zone
  subtract as wall-clock time in Python, which is an hour off on the night
  the clocks change.

**A push to main wakes the clock** (`vekk-klokka.yml`, `klokke.py --vekk`).
A broken chain otherwise waits for GitHub's cron, hours late. The job starts
a clock only when none is running or queued (`klokke_gaar()`); an unknown
answer starts one, since a second clock just queues behind the first. The
bot's own commits start no workflows, so this runs only when a person or a
pull request changes `main`. A session cannot start `klokke.yml` itself:
`workflow_dispatch` through the GitHub integration answers 403.

Tests: `scripts/test_klokke.py` (28). `TestKjede` runs the real loop with a
fake clock for a whole week: every slot starts once, and no run hands over
before it has lived `GRENSE`.

### Real-Time Price Updates (`oppdater-priser.yml`)

- **Trigger:** Every 15 min, Mon–Fri 08:07–16:52 UTC + extra run at 17:07 UTC
- **Why not on the hour:** GitHub delays and drops scheduled runs most at the start of each hour. On
  `0,15,30,45` the price job ran three times per trading day instead of 37 from 27.08.2026, the first
  after the market had closed, and the data job never started before 13 UTC. Moved 2026-10-11.
  `scripts/vedlikehold.py` reads the times from the workflow files, so keep them as plain cron lists.
- **Job:** Runs `fetch_priser.py`, commits `data/priser.json` if prices changed
- **Concurrency:** Cancels previous in-progress run to avoid queue buildup

**Important:** Many commits in git history are automated bot commits (`auto: oppdater kurspriser ...`). This is expected and normal.

---

## Key Coding Conventions

### Language

All variable names, function names, UI strings, and comments are in **Norwegian**. New code must follow this convention.

### JavaScript Style

- **`'use strict';`** at the top of every JS file — mandatory
- **camelCase** for all functions and variables
- **SCREAMING_SNAKE_CASE** for constants
- **No frameworks** — pure vanilla JS only
- **`escHtml(s)`** — always use this helper (defined in `app.js`) when interpolating string data into `innerHTML` template literals. Never interpolate untrusted strings directly.
- **Event delegation** — never use inline `onclick="..."` with interpolated data. Use `data-*` attributes and delegated listeners.
- **Module exports for tests**: guarded by `if (typeof module !== 'undefined')`

### HTML Conventions

- Semantic HTML with ARIA attributes
- HTML element IDs use prefixes: `pf-` (portfolio), `modal-`, `tab-`
- `data-*` attributes for semantic markers: `data-tab`, `data-ticker`
- JSON-LD structured data for SEO

### Data File Conventions

**`data/tickers.json`** — manually maintained, add new stocks here first:
```json
{
  "ticker_yf": "EQNR.OL",
  "ticker": "EQNR",
  "navn": "Equinor ASA",
  "sektor": "Energi",
  "bors": "Oslo Børs",
  "beskrivelse": "..."
}
```

**`data/aksjer.json`** — auto-generated by `fetch_stocks.py`, never edit manually.

---

## Architecture: Data Flow

```
tickers.json (manual, 163 stocks)
       ↓
fetch_stocks.py (daily GitHub Action)
       ↓
data/aksjer.json + /aksjer/{TICKER}/index.html (auto-generated, 163 pages)

fetch_priser.py (every 15 min)
       ↓
data/priser.json

Browser loads index.html
       ↓
app.js: fetch aksjer.json + priser.json → merge prices → window.alleAksjer
       ↓
ui.js: render tabs, filters, cards, modals, pagination (25/50/75/100/Alle)
       ↓
storage.js: read/write localStorage
       ↓
portefolje.js: FIFO, IRR, TWR, tax, sector rebalancing
```

---

## Artikler (`/artikler/`)

Artikler ligger i `artikler/{slug}/index.html`. Indekssiden er `artikler/index.html`.

### Mal og krav

- **1 500–3 000 ord** med ekte, nyttig innhold — ingen fluffy fyll
- **Norsk** — all tekst, overskrifter og kodekommentarer
- **Dark mode** via `localStorage.getItem('tema')` (ikke `theme`) — samme nøkkel som hoved-appen
- **Tailwind CSS** via `/assets/tailwind.css` + `/assets/style.css`
- **Google AdSense og Analytics** — kopier head-blokken fra `faq/index.html` nøyaktig
- **JSON-LD** — bruk `@type: "Article"` med `datePublished`, `dateModified`, `author`, `publisher`
- **Breadcrumb** — `exday.no › Artikler › Artikkeltittel`
- **Innholdsfortegnelse** — lenker til `id`-ankere for artikler over 5 seksjoner

### Standard bunntekst — bruk alltid denne eksakt

```html
<footer class="mt-8 sm:mt-12 border-t border-gray-200 dark:border-gray-800 py-6 text-center text-xs text-gray-500 dark:text-gray-400 space-y-1 px-4">
  <p>Kurs og utbyttedata hentes fra Yahoo Finance og Euronext. Oppdateres daglig på børsdager.</p>
  <p class="max-w-xl mx-auto leading-relaxed">
    exday.no er ikke et verdipapirforetak og tilbyr ikke finansiell rådgivning.
    Data kan inneholde feil eller forsinkelser — verifiser alltid mot Oslo Børs eller selskapets egne rapporter.
    Historisk utbytte er ingen garanti for fremtidig utbytte.
    Gjør alltid din egen analyse før du tar investeringsbeslutninger.
  </p>
  <p class="mt-2">
    <a href="/om/" class="underline hover:text-gray-700 dark:hover:text-gray-200 transition-colors">Om exday.no</a>
    <span class="mx-2">·</span>
    <a href="/metode/" class="underline hover:text-gray-700 dark:hover:text-gray-200 transition-colors">Metode og datakilder</a>
    <span class="mx-2">·</span>
    <a href="/personvern/" class="underline hover:text-gray-700 dark:hover:text-gray-200 transition-colors">Personvern og informasjonskapsler</a>
    <span class="mx-2">·</span>
    <a href="/vilkaar/" class="underline hover:text-gray-700 dark:hover:text-gray-200 transition-colors">Vilkår for bruk</a>
    <span class="mx-2">·</span>
    <a href="/faq/" class="underline hover:text-gray-700 dark:hover:text-gray-200 transition-colors">Vanlige spørsmål (FAQ)</a>
  </p>
  <p class="mt-3">
    <a href="https://www.facebook.com/share/17rMp8o9yF/?mibextid=wwXIfr" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1.5 min-h-11 text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 transition-colors">
      <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M22 12c0-5.523-4.477-10-10-10S2 6.477 2 12c0 4.991 3.657 9.128 8.438 9.878v-6.987h-2.54V12h2.54V9.797c0-2.506 1.492-3.89 3.777-3.89 1.094 0 2.238.195 2.238.195v2.46h-1.26c-1.243 0-1.63.771-1.63 1.562V12h2.773l-.443 2.89h-2.33v6.988C18.343 21.128 22 16.991 22 12z"/></svg>
      Følg exday.no på Facebook
    </a>
  </p>
</footer>
```

### Tabeller på mobil

Tabeller må alltid ha `display: block; overflow-x: auto; -webkit-overflow-scrolling: touch;` for å scrolle horisontalt på mobil.

### "Les også"-lenker

Bruk `.les-ogsa-lenke` (`display: flex; align-items: center; gap: 0.5rem`) på
`<a>`-en, med et strek-SVG og teksten i et `<span>`. Ikke legg
beskrivelsestekst inline etter lenken — det bryter dårlig på mobil.

```html
<a href="/artikler/…/" class="les-ogsa-lenke text-green-600 dark:text-green-400 hover:underline">
  <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="…"/></svg>
  <span>Tittelen på artikkelen</span>
</a>
```

`shrink-0` er ikke valgfritt — uten den klemmes ikonet flatt når tittelen
brytes over to linjer på mobil. `currentColor` gjør at ikonet arver
lenkefargen i begge temaer, så det trenger ingen egen `dark:`-regel.

### Oppdater indekssiden

Etter at en ny artikkel er ferdig: legg til et klikkbart kort under «Publisert» i `artikler/index.html` med tittel, ingress og dato. Flytt det tilhørende «Kommer snart»-kortet ut.

### Gjør artikkelen synlig i appen

Appen (`/app/`) har ingen automatisk kobling til `/artikler/` — den leser en egen
liste. Legg derfor artikkelen inn i **`ARTIKLER`-konstanten øverst i `assets/ui.js`**
(nyeste først). Det er én kilde til sannhet som driver to steder:

1. **«Lær»-undertaben** under Verktøy — viser hele listen
2. **Aksjemodalen** — viser artikkelen nederst i Oversikt-panelet for aksjer i
   sektorene du oppgir

```js
{
  slug: '/artikler/min-nye-artikkel/',
  tittel: '…', ingress: '…', meta: '9. august 2026 · 11 min',
  tags: ['Sektor', 'Guide'],
  sektorer: ['Havbruk'],   // tomt array = ingen kontekstuell lenke i modalen
}
```

`sektorer` må matche `sektor`-verdien i `data/aksjer.json` eksakt (f.eks. `Finans`,
`Shipping`, `Havbruk`, `Energitjenester`). Feil verdi feiler stille — artikkelen dukker
bare aldri opp i modalen.

### Sitemap: legg URL-en i generatoren, ikke i filen

Artikkel-URL-ene er **hardkodet i `generer_sitemap()` i `scripts/fetch_stocks.py`**.
`sitemap.xml` er autogenerert, så redigerer du bare filen, forsvinner artikkelen
neste gang `fetch_stocks.py` eller `regenerer_sider.py` kjører. Legg URL-en inn i
listen i generatoren.

---

## Portfolio Math (portefolje.js)

- **Cost basis:** FIFO — `beregnKostbasis()`
- **IRR:** Newton-Raphson numerical method
- **TWR:** Chain-links sub-period returns
- **Tax rate:** 37.84% effective rate above shield allowance — per-year rates in `SKJERMINGSRENTER` (`storage.js`), looked up with `skjermingsrenteFor(aar)`
- **Tax year:** `beregnSkatteaar()` — Statistikk → Skatt
- **Sector rebalancing:** `visRebalansering()` — compares actual vs. target sector weights, shows kr-amount to buy/sell

---

## Security Notes (see SECURITY_ROADMAP.md)

- **`escHtml(s)`** is defined globally in `app.js` — use it for all string data in `innerHTML`
- **No inline `onclick` with interpolated data** — use `data-ticker` + event delegation
- **`urllib.parse.quote()`** used for all URL parameters in Python scripts
- **Ticker validation** — `_valider_ticker()` in `fetch_stocks.py` enforces `^[A-Z0-9]{1,10}$`
- **QRCode library is vendored** in `assets/qrcode.min.js` — no CDN dependency
- **CSP** is not yet implemented (GitHub Pages limitation — use `<meta>` tag when ready)

---

## localStorage Schema

| Key | Content |
|-----|---------|
| `fav_aksjer` | Starred tickers |
| `pf_portefoljer` | Portfolio names and holdings |
| `pf_transaksjoner` | Buy/sell transaction history |
| `pf_historikk` | Portfolio value time series |
| `pf_watchlister` | Custom watchlists |
| `pf_rebalansering` | Sector target weights (%) |
| `profil_navn` / `profil_sparemaal` / `profil_mal_mnd` | User profile / goals |
| `notif_aksjer` | Tickers with ex-date push notifications enabled |
| `bygg_utbytteaar` | Tickers picked on `/verktoy/utbytteaar/`, comma-separated |
| `sist_sett` | Snapshot «Nytt siden sist» compares against: `{tid, aksjer: {TICKER: {r, ex, su, h}}}` |
| `kort_plass` | Heights of the cards at the top of the app: `{bredde, h: {id: px}}` |
| `sortering` | Sort preference |
| `paginering-per-side` | Stocks per page (25/50/75/100/0=all) |
| `tema` | Dark/light theme |
| `cookie_consent` | Removed 2026-11-15; `consent.js` deletes it. Consent lives in Google's `FCCDCF` cookie |

---

## Service Worker (sw.js)

- Cache name: `exday-v{GIT_SHA}` — auto-bumped on each deploy
- **Network-first** for JSON data (`aksjer.json`, `priser.json`)
- **Cache-first** for static assets

**Do not manually change the cache version string** — the deploy workflow updates it.

---

## SEO Pages

`/aksjer/{TICKER}/index.html`, `/aksjer/sektor/{slug}/index.html`, and `/aksjer/index.html` are **auto-generated**. Do not edit manually — changes are overwritten on the next daily run.

To modify the template, edit `scripts/fetch_stocks.py` or run `python scripts/regenerer_sider.py` after updating `tickers.json`.

### SEO Page Templates (in `scripts/fetch_stocks.py`)

There are **3 HTML templates** in `fetch_stocks.py`:

| Template | Function | Output | Dark mode |
|----------|----------|--------|-----------|
| Stock page | `_aksje_side_html()` | `/aksjer/{TICKER}/index.html` (163 pages) | ✓ Tailwind `dark:` classes |
| Sector page | `generer_sektorsider()` | `/aksjer/sektor/{slug}/index.html` (15 pages) | ✓ Tailwind `dark:` classes |
| Overview page | inline in `generer_aksjesider()` | `/aksjer/index.html` | ✓ Inline CSS `.dark` selectors |

**Key conventions for all 3 templates:**
- Dark mode init script reads `localStorage.getItem('tema')` (Norwegian key — matches main app)
- Dark mode toggle saves `localStorage.setItem('tema', 'dark'|'light')`
- Favicon block: `/favicon.png` (512), `/logo/apple_touch_icon_180.png`, SVG icon
- Footer: `STANDARD_FOOTER` constant (defined after `generer_aksjesider()`) — uses inline styles with `.dark .std-footer` override.
  It is a **plain string**, inserted into the templates as a value, so its CSS takes single braces. It was written
  with `{{ }}` as if it were an f-string, and the dark-mode rule reached 176 pages with doubled braces, which the
  browser discards (fixed 2026-10-11, `TestIngenDobleParenteser`).
- After changing any template: run `python scripts/regenerer_sider.py` to rebuild all pages

### Content conventions on the stock pages

A content review on 2026-08-26 found the same mistake repeated across many
pages, because every one of them lives in a template. Keep these rules:

**Numbers use Norwegian formatting.** `_nf(verdi, desimaler)` renders a comma
decimal separator. Use it for anything a reader sees — percentages, NOK
amounts, P/E, market cap, axis labels. The pages previously mixed `5.78%` from
f-strings with `37,84 %` from hard-coded text in the same sentence.

> ⚠️ **Never run `_nf()` on SVG coordinates.** `x`, `y`, `cx`, `cy`, `d`,
> `points` and `width` must keep the period — a comma makes the attribute
> invalid and the graph silently disappears. The safe rule when bulk-editing:
> only convert numbers followed by `%`, a currency, `mrd` or `år`, since a
> coordinate is never followed by any of those.

**Headings must match their content.** The `Utbyttedatoer` section only
contains dates when the company has announced them — that was true for just 18
of 163 pages, while the other 120 showed a yield comparison under a heading
promising dates. The heading is now picked from the content.

**Label figures that measure different things.** `Utbytte/aksje` is an
*annualised* rate for quarterly, semi-annual and monthly payers, while the
current-year row in the history table is what has been *paid so far*. ATEA
showed `7,50 NOK` above a `2026 — 3,75 NOK` row and read as a contradiction.
The card is marked «annualisert» and the row «hittil i år».

**Norwegian usage that has bitten us:** «halveres» (not «halves»), «har **en**
viss konjunktureksponering», «5-års**s**nitt» (år + snitt gives a double s),
«patentutløp» in one word. Sector names take a capital letter when they stand
alone (`sektorsnittet for Finans`) but stay lowercase in compounds
(`norske finans-aksjer`).

**`beskrivelse_fakta` must be Norwegian.** All 154 descriptions were translated
on 2026-08-26; 153 of them had been sitting in English straight from Yahoo.
`scripts/hent_beskrivelser.py` refetches from Yahoo and will reintroduce
English unless `ANTHROPIC_API_KEY` is set so it translates — check the output
before committing a run of it.

### Stock counts in hand-written pages use markers — never type the number

The catalog size appeared hard-coded in 28 places across `index.html`, `/om/`,
`/utforsk/`, the tool pages, `/app/`, the article index and two articles. Every
delisting meant editing all of them by hand, and it was missed every time: the
pages said **191 while the catalog was 163**, then **161 while it was 160** —
three rounds of manual correction in one week (163 → 161 → 160).

Counts now sit between markers that `oppdater_antall_i_sider()` fills on every
run, from both `fetch_stocks.py` and `regenerer_sider.py`:

```html
Oslo Børs · <!--N:aksjer-->160<!--/N--> aksjer · oppdateres daglig
```

Available keys: `aksjer` (catalog size), `utbytte` (yield > 0), `historikk`
(`ar_med_utbytte` > 0), `exdato` (has an announced ex-date), `sektorer`,
`arlig` / `halvarlig` / `kvartalsvis` / `manedlig` (count per `frekvens`) and
`rapportdato` (has an announced report date).

**Write a marker, not a number.** A bare digit will drift again and nothing
will catch it.

> **It drifted again anyway — `/om/` showed 191 (2026-09-13).** That is the
> very number this function was written to eliminate, and the docstring names
> it. The rest of `/om/` was converted to markers; the **hero stat at the top
> of the page**, the largest and most visible number on it, was not.
> `promo/facebook-post.html` sat at 124 the same way, and that figure is
> rendered into an image that gets published.
>
> The mechanism was never broken. The failure is writing a bare digit instead
> of a marker: it looks right the day it is written and goes stale in silence.
> The catalog has gone 191 → 163 → 161 → 160 → 155 while those pages stood
> still.
>
> `scripts/sjekk_antall.py` now measures it, for the same reason
> `sjekk_tema.py` exists — a rule nobody measures does not hold. An unknown key is left untouched and reported, so a typo shows
up in the run log rather than blanking the text.

`sjekk_antall.py` also flags a bare sector count («16 sektorer totalt» stood
on the front page for a month after Shipping and Skipsfart were merged into
15), with its own pattern because the number is too small for the stock-count
range. A span such as «4–7 sektorer» is advice and is left alone.

The marker is an HTML comment, not a template token — if the generator never
runs, the previous number stays as ordinary text and the reader never sees
something like `{{ANTALL}}`.

**Attributes cannot hold comments.** `<meta>` descriptions, `og:description`,
`<title>` and JSON-LD use a rounded figure instead — «over 150 norske
utbytteaksjer» — which stays true as stocks come and go. Same for article
ingresses that are duplicated in `assets/ui.js` and the article index: round
them, and keep the exact, date-stamped figure in the article body only.

### A year in a `<title>` is the same trap — `oppdater_aarstall_i_sider()`

Rounding does not work for a year: «Utbyttekalender 2026» is the single
strongest query the site has (the three calendar searches carry 2 340
impressions in Search Console), so the year has to be exact and it has to be
in the `<title>`, where a marker cannot go. Left alone it would advertise last
year's calendar from 1 January.

`oppdater_aarstall_i_sider()` therefore syncs on a **text anchor** instead of a
marker: the digits immediately following the word «utbyttekalender», anywhere
in the file. Both `fetch_stocks.py` and `regenerer_sider.py` call it.

Two rules when writing such a page:

- **Opt in with `<!--AAR-SYNK-->`.** Files without it are never touched, so an
  article that deliberately names a past year (`beste-utbytteaksjer-2026`)
  cannot be rewritten by accident.
- **Put the year straight after the anchor word.** «Utbyttekalender 2026 for
  Oslo Børs» is synced; «for Oslo Børs 2026» is not. The meta description was
  rephrased for exactly this reason.

Anything else — a price year, a footnote date — stays untouched even in an
opted-in file, because the anchor is required.

The visible heading has a second, independent guard: `<span id="aar">` is set
from `new Date().getFullYear()` on load, so the page is right in the browser
even if the generator has not run. That span sat there unused until
05.09.2026, with a hard-coded 2026 and nothing filling it.

Generated pages (`/aksjer/**`) compute their own numbers and are skipped.

#### Next year from November (2026-10-19), from December since 2026-11-16

(Since 2026-12-22 the two years stand until the end of May, see «Last year
stays in the calendar until May».)

The year used to switch only on 1 January, so the page advertised the
current year through the weeks when people start searching for next year's
calendar. DNB already shows next year by then. `kalenderaar_tekst()` now
gives «2026 og 2027» from 1 November (`KALENDER_NESTE_AAR_FRA_MND`):

- **Title and meta.** The pattern also consumes an existing «og 2027», so the
  sync stays idempotent and returns to one year on 1 January.
- **Heading.** `<span id="aar">` is synced in the HTML, and the page script
  applies the same rule in the browser.
- **The data job carries it.** The switch lands with the first data run after
  1 November; the script handles readers in between.

**A static month overview** sits under the calendar, between
`<!--EXMND:START-->` and `<!--EXMND:SLUTT-->`, filled by
`oppdater_kalender_maaneder()` in both `fetch_stocks.py` and
`regenerer_sider.py`. The JS calendar holds only announced dates, a handful
most of the year, so this is what Google and most readers see.

- **What it lists.** `ex_maaneder()` places every paying stock under the months
  in `utbetalingsmaaneder` (ex-months, see below). It leaves out stocks with a
  `hendelse` of type oppkjøp, fusjon or avvikling, since they may be gone by
  next year.
- **Layout.** Eight per month, largest first, then «Vis alle N» in a
  `<details>` that is still crawlable.
- **Heading.** It names next year from November and the current year until
  June. From July it reads «Når i året …».
- **Busiest months.** They are named in calendar order
  (`_travleste_maaneder()`).

It is labelled as an estimate from history, never as dates. That keeps the
rule above about not mixing estimated and confirmed dates.

Tests: `TestAarstallISider` (+2), `TestKalenderMaaneder` (6).

### `utbetalingsmaaneder` — when a stock actually pays, not when it announced

Only **11 of 160** stocks have an announced `ex_dato` at any given moment, and
`historiske_utbytter` stored year and amount but no date — the dates sat in the
Yahoo series and were discarded. So «when in the year do I get paid?» was
unanswerable for 93 % of the catalog, and any calendar built on announcements
stands empty eleven months of the year.

Two fields now carry the pattern:

| Field | Where | What |
|---|---|---|
| `historiske_utbytter[].maaneder` | per year | `[5, 11]` — months with a payment that year |
| `utbetalingsmaaneder` | per stock | `[5, 11]` — the months that recur |

`_typiske_utbetalingsmaaneder()` derives the second from the first. A month
counts as typical only when it appears in **at least two years** — a single
extraordinary payment in August does not make August a payment month.

Both `fetch_stocks.py` and `regenerer_sider.py` rebuild `utbetalingsmaaneder`
on every run — it is derived, so it must never be written once and stored.
`maaneder` itself comes only from a full fetch, since it needs the Yahoo series.

`_maaneder_tekst()` renders them for prose: «mai og november».

#### They are **ex-dates**, and the site said «betales» for months (2026-09-17)

A user was paid their WAWI dividend on 16 September and asked whether the site
could show it. It could not — and three separate defects came out of looking.

The Yahoo dividend series is **indexed by ex-date**. The money lands one to
two weeks later. The field name says «utbetaling» and every sentence built on
it said «betales», so the site asserted a payment date it had never measured.
The wording is now «Ex-dato i mars og august», the calendar heading is «Når går
Oslo Børs ex-utbytte?», and both the stock page and the forecast footnote state
the lag. The data model is unchanged; only the claim is.

> **The lag itself was a guess until 2026-10-20.** The site said «1½–3 uker»
> in three places, «2 til 4 uker» in the FAQ and an article, and «under to
> uker» on the calendar. Measured from the newest «Key information» notices
> of 74 companies (157 payments): median 10 days per company, 84 % between 7
> and 14 days. Every place now says «én til to uker». The longest are ITERA,
> JIN, TOM, STST and AQUA at three to four weeks.

#### The window: three years, and the current year may corroborate

The original rule looked at the whole history and **always excluded the current
year**. A company that changed its rhythm three years ago therefore kept the old
one forever — WAWI moved from april/november to mars/august and the site never
noticed.

It now reads the **three most recent years with data**. The current year is
included but can only *corroborate* a month, never establish one alone, because
the year is incomplete — that was the point of the original exclusion and it
still holds. If nothing survives, it falls back to the most recent year with
data rather than saying nothing. 57 stocks changed on the first run.

#### Never derive the number of payments from the length of this list

`_lag_utbetalingsaar()` wrote «{navn} betaler ut N ganger i året» with N =
`len(utbetalingsmaaneder)`, and divided the annual amount by that same N.

**For 17 of 155 stocks the list is shorter than the frequency.** DOF is
quarterly with two recognised months — a quarterly payer needs two full years
before all four months repeat — so the page said «2 ganger i året» directly
below a nøkkeltall table saying Kvartalsvis, and quoted an amount per payment
twice the real one.

The list is evidence about *which* months, never about *how many* payments.
When `len(mnd) != UTBETALINGER_PR_AAR[frekvens]` the text now states only the
observed months: «Ex-datoene til Aker BP ASA har de siste årene ligget i
februar, mai og juli.» Same rule as the frequency-label trap documented under
«Breaking the template» — only pair the two when the count matches.

Tests: `TestUtbetalingsaar` in `scripts/test_fetch_stocks.py` (4), covering both
branches, since a rule that only fires on the happy path is not measured.

### Never freeze live numbers into stored prose

This is the single mistake this codebase keeps repeating. Three separate fields
have now been bitten by it, each in the same way: a number is rendered into a
sentence, the sentence is stored, and the number moves on without it.

| Field | What went wrong | Fixed |
|---|---|---|
| `beskrivelse` | Yield/payout/year-count frozen in `tickers.json`; SNTIA showed 14,0 % against an actual 6,9 % | 2026-08-18 |
| `ai_oppsummering` | Frozen at 2026-07-03; 42 of 139 had the wrong yield, 88 the wrong P/E | 2026-08-26 |
| `utbytte_per_aksje` vs history table | Annualised rate shown next to year-to-date without labels | 2026-08-26 |

**The rule: generate the sentence at build time from the current numbers.**
`lag_beskrivelse()` and `_lag_utbyttehistorikk_tekst()` both do this, and both
`fetch_stocks.py` and `regenerer_sider.py` call them on every run. If you add a
field containing a number inside prose, it must be built the same way — never
written once and stored.

### `utbyttehistorikk_tekst` — what it is and why it replaced the AI summary

`_lag_utbyttehistorikk_tekst()` in `fetch_stocks.py` renders the section
«Utbyttehistorikken kort fortalt» on the stock page and in the app's modal. It
interprets the stock's **own** dividend history — the shape of the trajectory,
how much the payout swings, and today's yield against the stock's own 5-year
average. That angle is deliberate: «Vurdering som utbytteaksje» already
compares against the *sector*, so this section would otherwise just repeat it.

Three things it must keep doing:

- **Skip the current year.** That row is year-to-date, so including it makes
  almost every stock look like it just cut its dividend.
- **Require at least 3 complete years.** 101 of 163 stocks qualify; the rest
  get no section rather than a claim built on two data points.
- **Keep the sentences from contradicting each other.** A wide gap between the
  highest and lowest year means *growth* when there were no cuts and
  *unpredictability* when there were — WAWI got «uten et eneste kutt» and «lite
  forutsigbar» in the same paragraph before this was split. Likewise, a yield
  above the stock's own average is explained by a fallen share price only when
  the dividend has not been raised; ORK had tripled its payout and was still
  told the opposite.

The old `ai_oppsummering` field, `scripts/ai_oppsummering.py` and the weekly
`ai-oppsummering.yml` workflow were removed on 2026-08-26. The workflow had
failed **all 20 runs since 13 April** with `ANTHROPIC_API_KEY er ikke satt` —
the secret was never added — so the text had never once been refreshed
automatically.

### tickers.json is the source of truth for `navn` and `sektor`

`regenerer_sider.py` syncs `navn`, `sektor`, `beskrivelse`, `beskrivelse_fakta`,
`ask_egnet` and `inkorporeringsland` from `tickers.json` into `aksjer.json`.

**Incident (fixed 2026-08-26).** `AFG` was registered as «Arendals
Fossekompani ASA» in sector «Fornybar energi» with a matching hand-written
description — but `AFG.OL` is **AF Gruppen ASA**, a contractor in Industri.
The whole page described the wrong company. `AFK` is Arendals Fossekompani.
`sjekk_utdaterte.py` had flagged it as critical `navneendring` 15 days
earlier and it sat unactioned in the open issue; the alerting worked, the
follow-up did not. `ALNG` was renamed from «Awilco LNG ASA» in the same pass.

Note that `navn` and `sektor` were *not* synced before this fix, so correcting
a ticker only took effect on the next full `fetch_stocks.py` run. The
`navneendring` alert itself clears one run later still, because it compares
against `vart_navn` in `hentelogg.json` — a snapshot written during fetch.

---

## `/rapportkalender/` — generated, and deliberately not from `hendelser.json`

`generer_rapportkalender()` writes `/rapportkalender/index.html` from
`rapport_dato` in `aksjer.json`. Unlike `/utbyttekalender/`, which is filled by
JavaScript and therefore needed a static prose section bolted on so crawlers
see something other than «Laster kalender…», this page is written complete by
the generator — the rows are real HTML from the first byte.

It exists because the report date is the **leading indicator**: dividends are
announced in the quarterly report, so 140 companies have a known report date
while only 11 have a confirmed ex-date. The dividend calendar stands nearly
empty eleven months a year; this one does not.

**Do not source the upcoming dates from `data/hendelser.json`.**
`oppdater_hendelser.py` accumulates `(ticker, dato)` pairs and never deletes,
so every time a company moves its report date the old one stays behind as a
*future* event. Measured on 2026-09-05: 12 tickers carried between 8 and 12
"upcoming" dates each — Entra was listed with twelve reports in three months —
and they accounted for **96 of 236 events, 41 %**. `rapport_dato` in
`aksjer.json` is rewritten every run and holds exactly one current date per
company, so it cannot drift the same way.

A «Nylig framlagt» section with NewsWeb links was built and then removed: the
URLs attach to the accumulated dates, so the twenty newest rows consisted of
ten tickers from exactly that polluted group. It can come back now that the
accumulator prunes, once enough clean history has built up.

### Both causes are fixed — keep them fixed (2026-09-07)

**Root cause, `_parse_rapport_dato()` in `fetch_stocks.py`.** It ended with
`return kommende[0]` — the nearest upcoming entry of *any* kind — whenever no
entry matched a report keyword. General meetings, capital markets days and
quiet-period starts were therefore stored as "next quarterly report", and since
the only other condition was `d > today`, the value moved every time one of
them passed. Entra collected 38 different report dates between April and
September 2026 this way.

It now returns `None` instead. The call site has two Yahoo sources after it
(`earnings_dates`, then `calendar["Earnings Date"]`), and a missing date beats
a date that is actually a general meeting.

**Second cause, `rydd_framtidige()` in `oppdater_hendelser.py`.** A future entry
is kept only when it equals the company's current `rapport_dato`. Past entries
are never touched — they are history, they carry the NewsWeb URLs, and no
calendar displays them (`assets/ui.js` filters on `dato >= i dag`; `/uke/` reads
`aksjer.json` directly and never touched this file). One-off cleanup on
2026-09-07 took the file from 836 to 740 entries; all 457 URLs survived.

A ticker whose fetch failed has no `rapport_dato`, so its future entry is
dropped too. That is deliberate and self-healing: the next successful run
re-adds it, and until then no date is more truthful than an old guess.

Tests: `scripts/test_oppdater_hendelser.py` (7, in CI) and
`TestParseRapportDato` in `scripts/test_fetch_stocks.py`.

The analysis paragraphs are built by `_rapportkalender_analyse()` from the
current run's numbers — never stored — and name the busiest months in
**calendar order**, not by count: «november og oktober» reads as an error even
when the figures behind it are right.

## AdSense: timeline and target date

| Date | What |
|---|---|
| ~2026-06 | First rejection, «Low value content» |
| ~2026-09-09 | Second rejection, same reason |
| **2026-09-12** | **Fase 1–3 live on exday.no** (PR #28) — template broken, sector pages written, seven empty pages deindexed |
| 2026-09-26 | Checkpoint: verify in Search Console that the changed pages have been re-crawled |
| **2026-10-06** | **Target date for the third application** |
| **2026-11-14** | **Third application sent.** Checked the same day: internal files answer 404, the AdSense script is on every page type, `ads.txt` is in place |
| **2026-11-15** | **Approved.** Auto ads and Auto optimise are on. Identity verification is in progress; a PIN letter follows at about USD 10 |

**Do not apply before the checkpoint passes.** A reviewer sees what Google has
indexed, not what is on disk. Applying while the old version is still cached
wastes the round, and a third rejection on unchanged-looking content makes the
next one harder.

The checkpoint is concrete: open Search Console → Inspect URL for three or four
stock pages that changed most (DNB, HAUTO and one of the deindexed seven), and
confirm «Last crawled» is after 2026-09-12. Submitting `sitemap.xml` again after
the deploy speeds this up; the seven `noindex` pages dropping out of the index
is the clearest confirmation that Google has been back.

If the checkpoint has not passed by 2026-10-06, move the date rather than the
standard — there is no cost to waiting except delayed revenue.

### Pre-application review (2026-09-25)

Measured before the third application: 155 of 155 intros written, 11 articles
at a median of 1 865 words, no broken links, no «kommer snart», roughly a
third of each stock page shared with at least half of the others. The
remaining risk is structural — 149 of ~200 indexed URLs come from one
template — and more prose does not change that. Two faults were fixed:

- **«Shipping» and «Skipsfart» were two sector pages for one industry**, in
  two languages. The split was arbitrary (Frontline in one, Western Bulk in
  the other) and the Skipsfart driver text claimed its members were
  contract-based while two of them are spot dry bulk. Merged into
  `Shipping`; Solstad Maritime went to `Energitjenester` beside Solstad
  Offshore, and `WWI` joined `WWIB` in `Industri` — the A and B shares of
  one company sat in different sectors. `/aksjer/sektor/skipsfart/` is now a
  hand-written redirect; the generator no longer produces it. The sector
  list on `/verktoy/sektorrebalansering/` named companies not in the catalog
  (Golden Ocean, Aker Horizons, Hafslund Eco, Telia Norway, Nordic
  Semiconductor under Helsevern) and was rewritten from `tickers.json`.
- **The AdSense script was on 25 of 200 sitemap URLs.** None of the generated
  templates except the report calendar carried it, so after approval ads
  would have shown nowhere on the stock pages. `ADSENSE_HEAD` in
  `fetch_stocks.py` now goes into every template; `/uke/` and `/bevegelser/`
  got it by hand. `/personvern/` and `/vilkaar/` are left without on purpose.

**After approval (done 2026-11-15).** Google requires a certified CMP for ads
in the EEA. The GDPR message under «Privacy & messaging» was published for
exday.no on 29 March 2026 and loads with the AdSense script, so visitors would
have seen two consent banners. `consent.js` no longer shows its own:

- **Google's CMP is the only banner.** It sends the choice to Consent Mode v2,
  and the `default: denied` block in every `<head>` stays as it is.
- **`consent.js` is kept**, because every page and template loads it. It
  deletes the old `cookie_consent` key and opens Google's message again from
  any element with `data-samtykke-endre` (`googlefc.showRevocationMessage()`).
- **`/personvern/` carries no AdSense script by design**, so it loads Google's
  consent tag alone (`fundingchoicesmessages.google.com/i/pub-…`) for the
  «Endre samtykke» button in section 6. The old buttons there wrote `all` /
  `necessary`, values `consent.js` never read, so they had never changed
  anything.
- An existing visitor who accepted our banner is asked once more, by Google.

**Queued behind approval:** automatic publishing to Facebook and Instagram — see
«Automatisk publisering til Facebook og Instagram» in `ROADMAP.md`. Two checks there
can be run *before* approval and decide whether the job is an afternoon or a month;
one of them may require converting the Instagram account, which has lead time. Note
also that `/promo/` was blocked in `robots.txt` on 2026-09-12, and Instagram's
publishing flow fetches images from a public URL — that block may sit in the way.

## The promo agent (`.claude/agents/promo.md`, added 2026-09-28)

Writes the text and images for a promo post, and optionally a short video, and
adds the result to `promo/publiseringsplan.json` — never publishes itself.
`promo/finn_kandidater.py` does the mechanical part (which articles in the
`ARTIKLER` constant have never been promoted, how many days since the last
`publiser_fra`); the agent does the judgment part (tip vs. announcement,
whether a number or a stock name would drift or embarrass — see «What was
actually paid» for why GOD, KID, BOR, REACH and MGN specifically must not be
named in a promo that isn't about that).

**Video is genuinely optional, not a stub.** `promo_felles.py` builds a Ken
Burns zoom from a finished promo image: `kenburns_rammer()` generates the
frame sequence in pure PIL (so it's testable without ffmpeg — see
`promo/test_promo_felles.py`), and `kod_video()` is one plain
image-sequence-to-h264 ffmpeg call, not the `zoompan` filter, which has
known footguns with a single looped still image. `ffmpeg_tilgjengelig()`
must be checked first; when it's `False` the agent skips video and still
delivers a complete text-plus-images post.

> ⚠️ **The ffmpeg encoding path has never actually run.** The development
> session that built it had no working ffmpeg (`apt-get install ffmpeg`
> failed on missing packages in the mirror). PR #66's own CI run was checked
> for this — GitHub's `ubuntu-latest` runner does **not** have ffmpeg on
> `PATH` either: `TestKodVideo.test_koder_en_gyldig_mp4` (the one requiring
> ffmpeg) was skipped there too, same as locally. So as of 2026-09-28,
> `kod_video()`/`lag_kenburns_video()` have zero real executions anywhere —
> only the pure-PIL frame math (`kenburns_rammer()`) is verified. Do not
> report a video as delivered until `ffmpeg_tilgjengelig()` returns `True`
> *and* the resulting file has actually been checked (size, and ideally
> played back) in whatever environment the agent runs in next.
>
> **First real run, 2026-11-17.** `ffmpeg_tilgjengelig()` returned `True` in
> the session that made `vedtas-2026-11`, and `kod_video()` produced a valid
> h264 file (1200×628, 120 frames, 5,0 s, 581 kB). `test_koder_en_gyldig_mp4`
> ran and passed. The first and last frames were checked by eye. The video
> was left out of the plan: a five-second zoom on a link card adds little on
> Facebook and replaces the link image.

`promo/publiseringsprompt.md` already understands an optional `"video"` field
per channel in the plan — the posting AI uploads it instead of the image when
present. The «ordrett» rule applies the same way: no trimming, no re-encoding.

**Also queued: donations.** See «Monetisering — donasjoner» in `ROADMAP.md`
(researched 2026-09-13). AdSense does not prohibit a donate button, so this is
not blocked by the application — it is deferred because the arithmetic does not
carry yet. Two things there are worth knowing before anyone revisits it:

- **Vipps requires an organisation number**, and the duty to register in
  Enhetsregisteret applies to entities that *carry on business*. You cannot
  register an ENK for a hobby and keep hobby status, so adopting the one payment
  method this audience expects means declaring the project a business.
- **There is no kroner threshold** where hobby becomes business. Skatteetaten
  applies four criteria — duration, scope, *suited to yield a surplus* over time,
  and own account and risk — assessed objectively. Hosting is free and the domain
  costs little, so almost any revenue is surplus; donations *plus* AdSense on a
  site regenerated 4× daily is exactly the shape that test is looking for.

## Breaking the template — why the pages must differ in *shape* (2026-09-12)

AdSense rejected the site twice for «Low value content». The rule actually
being applied is almost certainly **scaled content abuse**: 85 % of URLs are
generated, and the 159 stock pages had the same fourteen sections in the same
order, differing only in numbers.

**The measurement that matters.** `mal_analyse.py`-style shingling — 8-word
sequences with numbers and company names masked, counted against how many
other pages carry them — approximates how a page set is judged. On this
measure the site went 41,2 % → 35,5 % template, and section *sets* went from
one shared by all 159 pages to 92 distinct ones.

**The lesson that cost a round to learn.** Varying the *data* inside fixed
sentences barely moves the number. «Payout ratio på TALL % er et nivå som
pleier å kunne holdes» is the same shingle on every page that renders it, no
matter which company it describes. The first pass rewrote two sections to read
from each row's own numbers, took variant counts from 16 to 144 — and moved
the template share only 41,2 % → 38,3 %.

What moved it was **conditional sections**: pages that have different sections,
not the same sections with different values.

> ⚠️ **Do not rotate synonyms to move this number.** Generating three phrasings
> of the same sentence and picking one per page would drop the template share
> quickly. That is text spinning, it is itself a spam signal, and it makes the
> prose worse. The honest levers are conditional sections and hand-written text.

### The three conditional sections

| Section | Shown when | What it computes |
|---|---|---|
| `_lag_utbytterekken()` | `ar_med_utbytte >= 12` | Which crises the streak survived, and whether the level was actually steady — length and stability are not the same thing |
| `_lag_nedtur_test()` | `payout_ratio > 70` | How far earnings can fall before the dividend exceeds them: 85 % payout tolerates 15 % |
| `_lag_utbetalingsaar()` | two or more payments a year | A twelve-month strip plus amount per payment. Says nothing for an annual payer, so it is not shown there |

Adding a fourth follows the same rule: **it must be absent on some pages.** A
section that renders everywhere adds words without changing shape, which is
what got us here.

### Two contradiction traps these hit

Both are the same class as the WAWI «uten et eneste kutt» / «lite forutsigbar»
bug, and both were caught only by reading the generated output:

- **A five-year growth figure on a stock with two years of dividends.** SATS
  got «2 år med utbytte» and «vokst 120,6 % de siste fem årene» in one
  paragraph — the growth number is an artifact of a short series. Guard any
  five-year claim with `ar_med_utbytte >= 5`.
- **A frequency label beside a month list that disagrees with it.** Payment
  dates drift between years, so `utbetalingsmaaneder` can legitimately hold
  three months for a semi-annual payer. «Halvårlig, typisk i april, mai og
  november» reads as an error even though both halves are right. Only pair the
  two when the count matches the frequency; otherwise state one or the other.

### `scripts/sektortekster.py` — the only hand-written text on a generated page

`SEKTOR_REDAKSJONELL` holds ~6 150 words, one section per sector, on why
dividends in that sector behave as they do on Oslo Børs. Sector pages were
233–608 words of pure generated prose; they are now 570–1 066.

Keys must match `sektor` in `aksjer.json` exactly — a mismatch fails silently,
the section just never appears.

**No numbers that can drift.** No yield, payout, or company count: those are
built by the generator and already on the page. Fixed historical facts are
fine, and there are exactly three — the 2014 oil price fall, the 2023
grunnrenteskatt on aquaculture, the rate rise from 2022. Same rule as
`beskrivelse`; see «Never freeze live numbers into stored prose».

Write what is specific to Norway where there is something to say:
egenkapitalbevis and the grunnfond split for savings banks, grunnrenteskatt for
aquaculture and hydropower, særskatt on the shelf, USD earnings against NOK
dividends in shipping.

> **A directory-based word count measures this wrong.** Sector pages live under
> `aksjer/`, so splitting «generated vs written» by folder files those 6 150
> hand-written words as generated — and the ratio appears to get *worse* when
> you add editorial content. Count prose by who wrote it. On that basis original
> prose is ~30 % of all words on the site (hand-written pages + sector editorial
> + the 155 stock intros).

### `uten_utbyttebevis()` — which pages stay out of the index

Six pages carry no yield, no history and no year count: ACR, AFISH, BWE,
CDLR (Cadeler, CADLR until 5.11.2026), ISLAX, KMAR. They get `noindex,follow` and drop out of the sitemap.
(It was seven until the `ticker_yf` fix below; DOF returned on the first
successful fetch — 134,40 kr, 10,31 % yield — and is indexed again.)
Not deleted — they remain for direct visits and the app, and `follow` keeps the
links working.

**The rule is evidence-based on purpose.** «Yield is zero today» would also
catch about eighteen stocks that have real dividend history and simply stopped
paying — Scatec, Norske Skog, OKEA. Those pages do their job: someone searching
«Scatec utbytte» is well served by learning it paid until 2023 and then
stopped. Absence of *everything* is required.

A ticker whose fetch is failing can land here (DOF did). That is fine and
deliberate: the page is empty whatever the cause, and it returns by itself on
the next successful fetch. Self-healing beats a manual exception list.

> ⛔ **It did not self-heal — it hid a wrong ticker for months (2026-09-16).**
> DOF sat here with yield 0, `ar_med_utbytte` 0 and an empty history, and the
> rule dutifully took it out of the index. The rule worked exactly as written.
> The premise was false: `ticker_yf` was `DOF.OL`, which Yahoo answers with «No
> data found, symbol may be delisted». Oslo Børs trades the company as
> **`DOFG`** (ISIN NO0012851874), and `DOFG.OL` returns DOF Group ASA at 135,10
> NOK with **six quarterly dividends since May 2025** — roughly **10 %** yield.
>
> So the site told Google not to index a page about a 10 % yielder, on the
> grounds that it paid nothing. The evidence was in our own repo the whole
> time: `EURONEXT_SYMBOL_MAP` carries `DOFG → DOF`, which only exists because
> Euronext calls it DOFG. Nothing cross-checked that against `ticker_yf`.
>
> **The lesson is about the word «self-healing».** It is true for a *transient*
> fetch failure and false for a *wrong ticker* — and the two are
> indistinguishable from inside `uten_utbyttebevis()`, because both produce an
> empty row. An empty row is not evidence that a company pays no dividend; it
> is evidence that we have no data, and those are different claims. Same shape
> as «a failed fetch is evidence of nothing in either direction» further down.
>
> `vedvarende_hentefeil` had been reporting DOF correctly for twelve days —
> «Kontroller ticker_yf mot Yahoo» is the first thing its `forslag` says. The
> alerting worked; the follow-up did not, exactly as with AFG/Arendals
> Fossekompani. **A ticker that fails while Euronext confirms the listing is a
> wrong `ticker_yf` until proven otherwise** — that is what JAEDR→JAREN was too.

The same function drives both the template and `generer_sitemap()`, so the two
cannot drift apart — asking Google to fetch a URL you also tell it not to index
is a contradictory signal. Tests: `TestUtenUtbyttebevis` in
`scripts/test_fetch_stocks.py` (6), covering exactly the seven-versus-eighteen
boundary, because a rule that is too wide fails silently.

---

## Data Quality Checks

`scripts/valider_data.py` is a reusable validation script that reads `data/aksjer.json` and verifies data integrity after each data fetch.

### What it checks

- **Yield consistency:** `utbytte_yield` must equal `utbytte_per_aksje / pris * 100` within 0.5% tolerance (flags); avvik > 2% is a **critical error** (exits with code 1)
- **Implausibly high yields:** `utbytte_yield` > 60% is flagged as suspicious
- **5-year average yield:** `snitt_yield_5ar` > 200% is flagged as suspicious
- **Historical yields:** any entry in `historiske_utbytter` with yield > 200% is flagged
- **Forward vs. trailing mismatch:** `utbytte_per_aksje` > 5x the most recent year in `historiske_utbytter` is flagged (may indicate Yahoo is returning a forward estimate)
- **An annual rate below a single payment:** for a stock paying more than once a year, `utbytte_per_aksje` cannot be smaller than one payment — the figure is a part-year and the displayed yield is too low. Nine stocks break this (KOG shows 0,70 % against roughly 2,6 %; Entra 1,04 % against 2,08 % on two identical 1,10 kr payments). The check **warns only** — see the note below on why it does not correct the number.
- **A single payment larger than the whole share price:** `siste_utbytte` is validated nowhere else, because every other check goes through `utbytte_per_aksje` — and that can be 0 while `siste_utbytte` is nonsense. KMC Properties sat at `6958,03` on a 24,80 kr share with an empty dividend history and passed all eight checks. The field is not decorative: `assets/ui.js` renders it as «Siste utbytte» and uses it to compute expected portfolio payouts.
- **Shown yield above what was actually paid (Sjekk 10):** shown `utbytte_yield` ≥ 1 pp and ≥ 30 % above `utbytte_12m / pris`. The only check that compares our number with reality rather than with our other fields — see «What was actually paid» below.
- **Figures that cannot share a share base:** a historical dividend > 2x the current price, or `52u_hoy` > 3x the current price, is flagged. Every check above compares yield, `utbytte_per_aksje` and price — three numbers that move together — so a corporate action that breaks the *rest* of the page passed unnoticed. 2020 Bulkers showed «2026: 133,57 NOK per aksje» and «52-ukers kurs 2,56 – 152,00» on a 4,35 kr share and the report still said «Datakvalitet OK». The thresholds sit above genuine shipping peaks (GSF 1,2x, WEST 1,3x), so a real bumper year is not flagged.

### Running manually

```bash
python scripts/valider_data.py
```

Exit code 0 = OK, exit code 1 = critical errors found.

### Automatic execution

The script runs automatically in the daily GitHub Actions workflow (`update-og-deploy.yml`) after `fetch_stocks.py` completes, before committing updated data. See the `Valider datakvalitet` step in the workflow.

---

## A failed ticker is invisible on the site — guard the fetch accordingly

**Incident (fixed 2026-08-29).** Nine tickers — RANA, SRBNK, GOGL, FLNG, SBVG,
WILS, DOF, KMCP, OTEC — had failed on *every* run since 11 August and were
served with 16-day-old numbers. Nothing on the page says so.

The cause was a single unhandled type. `yfinance` sometimes returns a non-empty
dividend series carrying a `RangeIndex` instead of a `DatetimeIndex`. Six places
in `fetch_stocks.py` then read `dividends.index.tz` or compare the index against
a date, and all raise `'RangeIndex' object has no attribute 'tz'`. The exception
escapes `hent_aksje()`, the whole ticker fails, and the pipeline falls back to
the previous run's data.

`_datoindeksert()` now normalises the dividend series at the source, and
`hist_prices` gets the same treatment. **Any new code that touches
`dividends.index` or `hist_prices.index` must not assume a datetime index** —
guard it or route it through the helper. `scripts/test_fetch_stocks.py` covers
the regression.

Three consequences worth remembering:

- **A crash disables the other checks too.** `navneendring` compares our name
  against Yahoo's, and Yahoo's was `""` because the fetch died — so SpareBank 1
  SR-Bank's merger into **SpareBank 1 Sør-Norge** went unseen for the same
  16 days. A silent fetch failure is not one bug, it is a blind spot.
- **`aldri_hentet` never escalated.** Its severity was pinned to `advarsel`
  regardless of duration, while `mulig_avnotering` escalates after 7 days. The
  GitHub issue only tracks critical alerts, so nine broken tickers demanded
  nothing. It now escalates off `feil_siden`.
- **RANA was genuinely gone.** Rana Gruber was delisted from Euronext Oslo Børs
  on **27 April 2026** (last trading day 24 April) after Drakkar
  BidCo's compulsory acquisition. Removed from `tickers.json`, `aksjer.json`,
  the sitemap, `aksjer/RANA/` and `data/kurs/`.

### Price history is dividend-adjusted — do not infer corporate actions from it

`stk.history()` returns adjusted closes, so an ex-date price drop is already
removed. Measured across 543 payments, the median price fall is **−0.10× the
dividend**, i.e. no drop at all. A large payment that is *not* followed by a
price fall therefore proves nothing, and reasoning of that kind produced a wrong
conclusion about GSF once. Verify large distributions against company
announcements instead. Both of these turned out to be real:

| Stock | Payment | What it was |
|---|---|---|
| 2020 Bulkers | NOK 129,45 (USD 13,8) | Special dividend after selling every vessel, ex 29 Apr 2026 |
| GSF | ~NOK 35 | Proceeds from the NOK 10,2 bn Cermaq sale of the Canadian/Finnmark operations |

2020 Bulkers is the one case where the raw drop survives adjustment (117,02 →
3,01), because the adjustment factor would be negative.

### The chart used that adjusted series — and called it «Kursgraf» (fixed 2026-09-26)

The same adjustment reached the reader. `kurs_historikk` was built from
`stk.history()`, so the graph showed DNB at 141 kr in October 2021 when it
traded at 206, and the header computed «+120 %» over five years against an
actual +51 %. For a 12 % yielder even the one-year figure was inflated by
roughly the yield. Found by `scripts/tallkontroll.py` on 131 of 155 pages.

`hent_aksje()` now fetches with `auto_adjust=False`, takes the raw `Close` for
the graph, and puts `Adj Close` back into `hist_prices["Close"]` so no other
figure moves. Points carry the date of the week's last trading day — the old
`resample("W")` labelled them with the Sunday, so the graph ended on a date
that had not happened yet.

## «År på rad» is the streak, not the count — `utbytterekke()` (2026-09-26)

`ar_med_utbytte` is the number of calendar years with a dividend *ever*, and
it was written as «N år på rad», «sammenhengende» and «gjennom både
finanskrisen og pandemien» on 76 of 155 pages. DNB got «21 år på rad … gjennom
både finanskrisen og pandemien» and paid nothing in 2009 or 2020 — exactly the
two crises. Scatec «9 år på rad», last paid 2023.

- `utbytteaar` (list of years) is stored by `hent_aksje()`; the streak is
  computed at render time by `utbytterekke()` in `utvid_beskrivelser.py` —
  imported by `fetch_stocks.py` — and `utbytteRekke()` in `ui.js`.
- **Strict calendar years.** A year without an ex-date breaks the streak even
  when the neighbouring year has two: DNB 2021 had two *because* 2020 was
  skipped. The streak can be too short, never too long.
- It counts back from this year if paid, otherwise from last year — an annual
  November payment is not missing in September.
- **No `utbytteaar`, no «på rad» claim at all.** Before the first full fetch
  the field is absent, and falling back to the count would restore the bug.
- `ar_med_utbytte` keeps its meaning. It still drives `uten_utbyttebevis()`
  and every label that says «År med utbytte», which is a count.
- Broken histories now say so: «har betalt utbytte i 22 av årene vi har tall
  for, men rekken er brutt — den nåværende går tilbake til 2021».

Tests: `TestUtbytterekke` (10) and the same cases in `ui.test.js` (4).

## Return of paid-in capital is not a dividend for tax — `kapital_tilbake` (2026-10-03)

Some companies pay out *tilbakebetaling av innbetalt kapital* rather than a
dividend. For a Norwegian personal shareholder that is not taxed when paid: it
reduces the cost basis, and the tax arrives as a larger gain on sale. The
portfolio took 37,84 % of everything, and the stock page FAQ said «beskattes
med 37,84 %» about companies whose own notices say the opposite.

Measured against NewsWeb: **nine issuers** used the wording in the last year
(ATEA, AQUA, BOR, ENH, HUNT, MORLD, PEN, SATS, STST), eight of them in their
newest notice. Found first for STST — it was far from alone, which is why the
roadmap said «measure first».

- `hent_kapitaltilbake()` reads the **newest** «Key information» dividend /
  distribution notice and `_parse_kapitaltilbake()` returns the share, 0–1.
  The *payment* is classified, not the company: BOR paid ordinary dividends in
  2025 and capital in 2026; HUNT split one payment 0,50 capital + 0,08 ordinary,
  then paid an extraordinary *dividend* in September — so HUNT is unmarked now.
- **The title filter is `_KAPITAL_TITTEL`.** Pexip never sent a «Key
  information» notice: its 2025 dividend, all paid-in capital, came in
  «Information relating to the proposed dividend for 2025» (665466), and the
  page taxed it as a dividend until 2026-11-21. A dry run over the catalog
  moved only PEXIP.
- **A network failure returns `UKJENT`, not `None`**, and the previous run's
  value is kept from `fallback`. A failed fetch is evidence of nothing.
- A partial classification without a parseable total gives no answer rather
  than 1.0, and a negated phrase («will not constitute») does not count.
- `_newsweb_tekst()` caches message bodies per run; the ex-date step reads the
  same newest notice, so this costs no extra requests.
- Rendered by `lag_kapital_note()` (conditional box — absent on other pages)
  and the tax FAQ; `kapitalAndel()` / `modalKapitalNote()` /
  `kapitalSkattTekst()` mirror it in `ui.js`.
- `beregnUtbytteskatt()` in `portefolje.js` now also applies the
  **skjermingsfradrag per share**, as the law does. The old code pooled it, so a
  position with a large cost basis and little dividend lowered the tax on the
  rest of the portfolio.

**Done the same day:** a transaction type `kapital` («Tilbakebetalt kapital»)
reduces the cost basis — see «The tax year» below. Tests: `TestKapitalTilbake` (12), `ui.test.js` (3),
`portefolje.test.js` (4).

## Five-year growth from a trough is not growth — `vekst_fra_topp()` (2026-10-11)

`utbytte_vekst_5ar` is measured from the first to the last complete year and
cannot see what happened in between. EQNR showed +40,1 % a year because 2021
(4,97 kr) was a trough. The dividend had in fact fallen from 35,64 kr in 2023
to 19,16 kr in 2025. The page still gave it the «Utbyttevekst» badge, called it
«attraktivt for langsiktige reinvesteringsstrategier» and said «dobles
utbyttet på ca. 2 år». The number was measured correctly; every reading of it
was wrong.

`vekst_fra_topp()` in `fetch_stocks.py` and `vekstFraTopp()` in `ui.js` fire
when the last complete year in `utbytte_per_ar` is below 90 % of the highest
year after the first. The first year is the starting point, and for the banks
in 2021 it is the deferred dividend that `beregn_utbytte_vekst()` skips. When
the rule fires:

- there is no «Utbyttevekst» badge or goal, so the stock also drops out of the
  app's goal filter;
- the assessment states the peak and the last year in kroner;
- the driver sentence adds «men det høyeste året i perioden var …».

The figure itself, the toplist and the score are unchanged. 17 of the 60 stocks
above 3 % growth are affected, among them EQNR, OET, NHY, BWLPG, KCC and WWI.

The doubling time is a projection. It is now phrased as a condition («Holder
veksten på … seg, dobles utbyttet på ca. N år»).

Tests: `TestVekstFraTopp` (7) and `ui.test.js` (3).

## Template text from the tallkontroll of 2026-10-12

The weekly check read ten pages in full and found six sentence patterns that
the data did not support. All six are fixed at the template level.

**The average is built from whole years.** `snitt_yield_5ar` came from
`hent_historiske_utbytter()`. That function counted the current year, which is
only paid so far, and skipped years without a dividend. SNTIA showed «5-årssnitt
6,88 %» from 2026 alone. SOFF showed 1,99 % in the key figures and 0,14 % in
«Faktisk betalt utbytte» on the same page. `sett_snitt_felter()` now sets the
field from the longest average in `utbytte_perioder()`, so it is the same
number the table shows:

- whole years only, up to five;
- a year without a dividend counts as 0;
- a year before the first dividend does not count;
- with fewer than `SNITT_MIN_AR` (3) years the field is set to 0 and renders as «—».

`snitt_yield_ar` holds the number of years. `snitt_navn()` / `snittNavn()`
turn it into «3-årssnitt» or «4-årssnitt». The function is derived like
`utbetalingsmaaneder` and is called in `hent_aksje()`, in fetch
post-processing and in `regenerer_sider.py`. The old value is still used
*inside* `hent_aksje()` by the sanity checks, before it is replaced.

On the first run the average changed for 140 of 154 stocks. 39 now show «—»,
up from 12.

**Both yields are measured against today's price.** Historical yields use the
current price by design (see «Historical yields design decision»). A gap
between today's yield and the stock's own average is therefore always about
the dividend and never about the price. Three sentences said the opposite:

- «ofte fordi kursen har falt, ikke fordi utbyttet er hevet» (OET, with the
  price near its 52-week high);
- the risk point «det kommer som regel av at kursen har falt»;
- the FAQ's «kan indikere en attraktiv inngangskurs».

The FAQ now says the annual rate is above or below what the company has paid
on average.

**The other four:**

- **Payout above 80 %.** The FAQ said «over 110 %» about a stock with 110 %.
  It now says «over 80 %», which is the actual threshold.
- **«På linje med».** It is now a relative band of ±20 % of the average. A
  fixed 1,5 percentage points called 0,70 % «på linje med» 1,99 %.
- **Streak words.** They describe the streak (`utbytterekke()`), not the count
  of years with a dividend, and a break is always mentioned. SOGN had 17 years
  with a dividend but only 8 in a row, and was told «Lang utbyttehistorikk
  (17 år) — vist evne til stabil utbetaling». «Konsistent», «hel
  konjunktursyklus» and «blant de mest stabile» were claims about the level of
  the dividend that a streak does not show. They are now plain facts: «har
  betalt utbytte N år på rad».
- **Gaps and unsupported claims.**
  - A year without a recorded dividend between two paid years now gives «for
    2023 har vi ikke registrert noe utbytte», not «uten et eneste kutt». It
    may be a hole in Yahoo's series, so the text claims nothing about the
    company.
  - «Kompenserer typisk med høyere stabilitet …» is removed. It stood on 50
    pages, and nothing in the data supported it.

Tests: `TestTallkontroll1210` (10) and `ui.test.js` (3).

## «Måneder uten ex-dato» — a filter, not a recommendation (2026-10-03)

The portfolio's Inntekt tab already said «Ingen utbetalinger i juli og
desember» under the monthly chart, and `_jevnhetTekst()` deliberately named
no stocks: a suggestion is a recommendation, not a number. The card
`visTommeMaaneder()` adds the next step while keeping that line — it lists
**which stocks have gone ex in that month**, as a fact about history.

- `aksjerMedExIMaaned()` in `ui.js` does the selection, pure and tested. A
  month must be in `utbetalingsmaaneder` (so it recurred in at least two
  years), the company must have paid in the last 12 months (REACH and MGN keep
  old patterns), and a payment above 2× the price is excluded — otherwise
  2020 Bulkers, a monthly payer, would top all twelve months at ~2 000 %.
- **Sorted by streak, then paid yield** — the question is «who reliably goes
  ex in this month», not «who pays most». The yield shown is what was *paid*,
  never the estimate (see «What was actually paid»).
- Empty months come from `_maanedSummer()`, shared with the chart, so the card
  and the sentence under the chart cannot disagree.
- In-app only, by choice: no new public page while the AdSense application is
  pending. Tests: `ui.test.js` (2).

## «Hva om jeg hadde kjøpt?» — and OSEBX had been empty (2026-10-03)

Verktøy → Kalkulator → «Hva om jeg hadde kjøpt?»: one stock, an amount and a
start year give today's value — price change plus dividends received — against
the same amount in OSEBX. `beregnHvisKjopt()` / `hvisStartAar()` in `ui.js`.

**Building it found a silent outage.** Yahoo stopped answering `^OSEAX`
(«symbol may be delisted»), so `osebx_historikk` in `aksjer.json` was `{}` and
the portfolio's «Din portefølje vs. OSEBX» had nothing to draw. `OSEBX.OL`
returns the full series. `hent_osebx_historikk()` now fetches 5 years once and
returns daily (2 years, into `aksjer.json` as before) and weekly (5 years,
written to `data/kurs/OSEBX.json` in the stock format, loaded on demand).
OSEBX is a total-return index — dividends reinvested — which is the right
yardstick, and the tool says so because our stock side is *not* reinvested.

What the calculation refuses rather than guesses:

- **Raw prices only** — the dividend-adjusted series would count the dividend
  twice. Yahoo's raw `Close` is still split-adjusted, so a split is not a break.
- **A week-on-week move beyond 3× either way is a break** (capital
  distribution, ISIN change) → no answer. 2020 Bulkers is refused at 30 April.
- **A yearly dividend above 2× the price** → no answer (Sjekk 9's limit).
- **A missing year** → no answer, except years before `utbytte_forste_ar`,
  which are genuinely zero.
- **The series must cover the start of the year**; history begins Oct 2021, so
  the first start year is 2022. Seven recently listed stocks (DELIA, CMBTO,
  SOMA, SNTIA, SWON, CAPT, KMAR) have no full year yet — the year selector is
  then disabled and the card says when the first year becomes available. Before
  that fix (2026-10-05) the empty selector gave `Number('') = 0` and the card
  read «begynnelsen av 0».
- Whole shares; dividends by ex-date year; before tax and brokerage.
- **Stocks with no recorded payment are left out of the list.** BINT carries
  zeros in every year since the ISIN change — «0 kr mottatt» would be a claim
  about the company, not about our data.

Tests: `ui.test.js` (4).

## The tax year — Statistikk → Skatt (2026-10-03)

`beregnSkatteaar(txMap, aar, rente, skattesats)` in `portefolje.js` builds the
year from the user's registered transactions: dividends received, paid-in
capital returned, shield deduction per share, realised gain/loss (FIFO) and the
tax — or deduction, when losses outweigh. It is a **check against the pre-filled
tax return**, and the card says so.

**The shield rate was wrong for every year.** `storage.js` held one constant,
3,1 %, labelled «inntektsåret 2024». Skatteetaten's figures: 2022 1,7 %,
2023 3,2 %, **2024 3,9 %**, 2025 3,6 % — no year was 3,1 %. Now
`SKJERMINGSRENTER` per year and `skjermingsrenteFor(aar)`, which falls back to
the latest set rate and says so (`fastsatt: false`). Add the new rate each
January. The forward estimates elsewhere use the latest rate (3,6 %).

- **`beregnKostbasis(ticker, txMap, tilDato)`** gained a cut-off date (holdings
  at 31.12), `realisert` per sale, and type **`kapital`**: the amount per share
  is subtracted from the oldest lots (a lot partly covered is split). The
  basis **may go negative**, and the excess is taxed only as a larger gain on
  sale; `skjermingsgrunnlag` counts a negative lot as 0.

  > ⛔ **Corrected 2026-10-10.** Until then the excess over the cost basis was
  > returned as `kapitalOverskudd` and taxed as a dividend, and the stock pages,
  > the FAQ and the app modal said so. That is not the law: sktl. § 10-35 and
  > Skatte-ABC A-6-7.1 reduce the basis «selv om aksjenes inngangsverdi er eller
  > blir negativ». Taxing the excess as a dividend is what the Finance Ministry's
  > consultation of 15 October 2025 *proposed* from 2027, not adopted. Found by
  > the article agent while rewriting «Utbytte og skatt», which was told the
  > wrong rule in its brief and checked it against Skatteetaten instead. Tests:
  > `portefolje.test.js` (2), `TestKapitalTilbake` (2).
  >
  > The tax FAQ on the stock pages was fixed in the same pass: it said
  > «beskattes med 37,84 %» without «av det som overstiger
  > skjermingsfradraget», and said nothing about withholding tax for companies
  > registered abroad. It now does, except for Bermuda, Singapore and Cyprus,
  > which levy none on dividends to non-residents.
- **The user picks the type per payment.** The stock's newest notice only
  classifies the newest payment, so the detail row shows a hint when
  `kapitalAndel()` > 0 but never reclassifies history.
- **Shield is per share and only for shares held 31.12**, usable only against
  that share's dividend; the unused part is shown, not carried forward (yet).
- «Faktisk avkastning» does *not* add returned capital to cash received — it
  is already out of `totalKost`, and adding it would count it twice. IRR does
  count it as a cash flow.
- ASK holdings are not identified; the card says to leave them out.

Tests: `portefolje.test.js` (5), `storage.test.js` (1).

## «ASK eller vanlig konto?» (2026-10-04)

Verktøy → Kalkulator. `beregnAskMotVanlig()` in `ui.js` runs the same savings
on both accounts with dividends reinvested and everything taken out at the end.
Rules checked against Skatteetaten: both taxed at 37,84 % over the shield; on a
regular account the dividend is taxed each year and the shield base is the
cost basis plus unused shield; on ASK the base is the **lowest deposit balance
in the year plus unused shield**, nothing is taxed until withdrawal, and
deposits come out first, tax-free. Unused shield is carried forward and added
to the base on both.

The difference the tool shows is **deferral, not rate** — it says so, and a
one-year run returns identical results (a test pins that). The count of stocks
that cannot sit on ASK is computed from `ask_egnet` at render time, never typed.
Tests: `ui.test.js` (4).

## ASK needs an EEA company *and* a regulated market (2026-10-09)

All 14 stocks on Euronext Growth said «kan holdes i ASK». Growth is a
multilateral trading facility, not a regulated market, so none of them can be.
The FAQ promised deferred tax on ASK on every page, Bermuda companies included.

- `ask_egnet` in `tickers.json` now answers only the domicile question: `true`,
  `false`, or `null` when the company is registered outside the EEA but managed
  from inside it, so its tax residence is not settled (OET and CAPT, Marshall
  Islands and Greece). Nordnet's API has no ASK flag to check against.
- `ask_status()` combines it with `bors`: `ja`, `utenfor_eos`, `growth` or
  `uavklart`. `sett_ask_felter()` writes `ask_status` for every row in both
  `fetch_stocks.py` and `regenerer_sider.py`, fallback rows included.
  `askStatus()`/`askTekst()` in `ui.js` read it and fall back to the same rule.
- **ASK opens to Growth from 1 January 2027**, see «ASK opens to Euronext
  Growth» at the end of this file.
- `uavklart` gets an amber «?» row, not a cross. It does not add a risk point.

Domicile was checked against the ISIN country in Euronext's own CSV for all 154:
HAFNI and BWLPG moved to Singapore in 2024 (were Bermuda), ENH is Cyprus (was
Storbritannia, `ask_egnet` false), PUBLI is Swedish since May 2026, PLSV is
Bermuda (was Norge and «kan holdes i ASK»), CAPT and OET are Marshall Islands.
Legal forms were checked against Brønnøysund and Yahoo: Norconsult, Smartoptics,
Sentia, Stainless Tankers and MPC Container Ships are ASA, Måsøval is AS, and
CAPT, PLSV and PUBLI got their current names. The old name stays in `navn_dnb`
where none was set, because the DNB lookup matches the name exactly.

Tests: `TestAskStatus` (8), `ui.test.js` (3).

## Full audit 2026-10-06: bugs nothing measured

These were found by opening all 155 modals and every tab in the app with
Playwright, reading the generated pages, and checking against Yahoo and
NewsWeb. None of them made any test or check fail.

| Fault | Effect | Fix |
|---|---|---|
| `.replace('.', ',')` on SVG coordinates in the DRIP calculator | The calculator graph drew garbage — the exact trap documented under «Numbers use Norwegian formatting» | Coordinates keep the period; only `fmtY` labels get a comma |
| `fetch_priser.py` overwrote newer prices with older ones | Yahoo drops Monday's daily bar in the evening. On **28.09** and **05.10** the 17:00 run (delayed by GitHub to 22–23) wrote Friday's closes for 140 of 155 stocks | Each entry carries `dato`/`forrige_dato`, and `slaa_sammen()` never writes an older trading day over a newer one. «Previous close» comes from the file when the series lacks the day |
| «Utbyttevekst 5 år» compared *partial* years | Telenor −14,4 % a year (it raises every year), and «best utbyttevekst» was led by CMB.TECH at **+1 600 %** | `beregn_utbytte_vekst()` uses whole calendar years. When the first year has more payments than usual — 2021, when the banks paid deferred dividends — it starts a year later. DNB is 19,8 %, not −0,9 % |
| Next payment = `siste_utbytte` | Telenor showed 1 000 / 960 / 960 kr for one payment; the right figure, 940, appeared nowhere | The amount is read per block in the NewsWeb notice → `annonsert_utbytte` (NOK only). `nesteUtbyttePerAksje()` is the single source for the stat card, Statistikk, Inntekt and the calendar |
| «Om selskapet» without `beskrivelse_fakta` | KMAR, DOF, JAREN and BINT showed the intro twice | The full `beskrivelse` is used only when there is no intro |
| OSEBX «siden kjøp» | A purchase in 2022 was measured against OSEBX from 2024, with the label «1. okt. – 2. okt.» (no year). YTD and «1 år» compared the portfolio *since purchase* against OSEBX *for the period* | The weekly 5-year series is loaded when needed and the label carries the year. YTD and «1 år» show OSEBX alone |
| «Siste utbytte» without a date | OTEC 21,00 (2022) and BINT 6 958 (2016, adjusted for a reverse split) read as recent | The year is shown when nothing was paid in the last 12 months, with up to four decimals (DNO 0,375, not 0,38) |
| Risk badge | BINT got «Moderat utbyttehistorikk (5 år)» with no dividend since 2016, and six stocks read «(0 år)» | «med brudd — ingen utbytte siden 2016», and «Ingen registrert utbyttehistorikk» |

**Found but not fixed then, fixed 2026-10-07** — see the next section. STST
(17,44 % shown against 12,6 % paid, a 44 % cut under both the 50 % guard and
the 30 % threshold in Sjekk 10) stayed open until 2026-10-18; see «STST: 30 %
of what?».

## Paid in the last 12 months as the annual rate (2026-10-07)

Every guard in `hent_aksje()` could only choose between Yahoo's rate and last
year's calendar total, and for a company that had **raised** its dividend both
were too low. Yara paid an *ordinary* NOK 22 (notice 11.02.2026) and the page
showed 5,00 and 1,21 %; Frontline 1,73 % against 11,5 % paid, Okeanis 2,4 %
against 10,7 %.

A new step runs **after** the DNB override and the NewsWeb ex-date step — last
of everything that sets the rate, so nothing writes back over it — and uses
`utbytte_12m` as the rate when:

1. **the window holds exactly as many payments as the frequency** — more means
   an extra payment or a changing schedule (HUNT 5 of 4), fewer a half year;
2. **no dividend notice in the last 15 months calls a payment extraordinary,
   special, additional or tillegg** (`ekstraordinaer_i_vindu()`; a negated
   phrase and «Extraordinary General Meeting» do not count). A failed lookup or
   no notices at all is `UKJENT`, and nothing changes;
3. **the current figure deviates at least 30 %** (`BETALT_MIN_AVVIK`);
4. it is **not above the share price**, and **not above 3× the best complete
   year** when there are at least two complete years. GSF's Cermaq proceeds were
   labelled plain «dividend», and the second guard is what stops them (7,9×).
   Since 2026-10-20 the 3× guard applies only when one payment is more than
   half the sum (`ENGANGS_ANDEL`): a raise spread over many payments is not a
   one-off (HSHP, see «From the maintenance report of 2026-10-20»);
5. no approved, announced dividend is still to come — that is fresher.

It works both ways. `arsrate_kilde: "betalt_12m"` marks the row, and the card
then says «siste 12 mnd» instead of «annualisert», in the template, the FAQ
answer and the app.

Dry run on 2026-10-07 against real notices: **18 change** (YAR 1,22 → 5,36,
FRO, OET, HAFNI, BWLPG, KCC, HSHP, BNOR, PUBLI, ENTR, SATS, KIT, PARB, PEXIP,
AFK, PROT, MORLD, GYL). Kept by the notice text: KOG, WWI, WWIB, AFG, GJF,
AKSO, SRHA, AKAST, BOR. Kept by the history guard: GSF. SUBC now has
`frekvens: Årlig` in `tickers.json`; the 2026 dividend was paid in one go in
May (notice 26.02.2026), and as «Halvårlig» the window double-counted.
PARB's 15,75 % is real: NOK 8,00, called the annual dividend.

Takes effect on the next full fetch. Tests: `TestBetaltSomArsrate` (10),
`TestEkstraordinaerIVindu` (6).

### A one-off with a known amount is subtracted, not a reason to give up (2026-10-09)

Frontline showed 10,88 % «siste 12 mnd», and 0,80 dollar of it was a «special
one-time dividend» after selling two VLCCs. The regex missed «special
one-time dividend» (an adjective between «special» and «dividend»). Fixing
only the regex would have made it *worse*: the rule would have stood down and
FRO fallen back to last year's 8,90 kr, 1,6 %.

`ekstraordinaere_i_vindu()` now returns the flagged payments with amounts, and
`ekstra_i_kroner()` turns them into kroner using the payment's share of the
Yahoo series (`utbytte_12m_liste`, new per-payment field): 0,80 of 3,41 dollar
of 32,57 kr. The rule then runs on the sum without it, and the card says
«siste 12 mnd, uten engangsutbytte» (`arsrate_ekstra_trukket`).

- **Any payment without a readable amount stops the rule, as before.** AKSO,
  GJF, KOG, WWI, AFG, SRHA, BOUV, AKAST and BOR all have at least one, and
  none of them moved in the dry run. A guessed deduction is worse than none.
- **The press release and the «Key information» notice come the same day.**
  The press release is prose without «Dividend amount», so an unquantified
  flag published on the same day as a quantified one is the same payment.
- **WAWI showed why the regex had to grow again.** Its February notice says
  «an extraordinary *portion* of USD 0.47», which matched nothing, so only the
  August 0,24 would have been subtracted, and the label would have claimed
  more than was true. `portion|element|component|part` now count.
- **High yields are asked even when the sum alone fails the 30 % test.** WAWI's
  shown rate already *was* the 12-month sum including both extraordinary
  parts, so the deviation test never let it in. Yield ≥ `HOY_YIELD_FOR_SPLITT`
  now also asks NewsWeb. Dry run: FRO 10,88 → 9,48 %, WAWI 8,97 → ~5,0 %;
  nothing else changed.
- `lag_ekstraordinaer_note()` and `modalEkstraordinaerNote()` no longer say
  the yield «inneholder» the one-off when it has been taken out.

Parser fixes found on the way: «Dividend amount: $0.80» (dollar sign) and
«0.64 USD … Announced currency: USD» (CMB.TECH) gave no amount; the payment
date now prefers the Oslo label like the ex-date does (CMB.TECH: 27 October
for Oslo, not 22 October for Brussels and NYSE).

### A company's first year of dividends is not a reference year

The 50 % guard compared Yahoo's rate with last year's calendar total. For
CMB.TECH, listed in Oslo in August 2025, that total was one payment, 0,48 kr,
and the page showed **0,24 %** against 4,1 % paid in twelve months. SOMA's
first year had three of four quarters. When `utbytte_forste_ar` is last year,
the guard now treats last year as unknown and uses trailing 12 months.

### NewsWeb answers an unknown issuer with *everyone's* news

`?issuer=XYZFOO` returns the latest ~54 messages from the whole exchange, not an
empty list. None of our tickers hit it on 09.10.2026 (all 154 checked), but a
corrected ticker or a stale `EURONEXT_SYMBOL_MAP` entry would have given a stock
another company's ex-date and report date with no warning.
`_newsweb_meldinger()` now keeps only messages whose `issuerSign` matches.
`2020` still returns nothing under any name tried.

### 2020 Bulkers: history from a business it no longer has

The company sold every ship in April 2026 and bought anchor handling vessels
in September. The page showed 11,62 % yield, an artefact of the old monthly
payments and the sale proceeds, «8 år på rad … konsistent» and «god buffer».
`lopende_utbytte_fra` in `tickers.json` (here `2026-05-01`) sets the annual
rate to 0 until a payment with an ex-date on or after that date appears, then
stops acting by itself (`bruk_lopende_utbytte_fra()`). The history stays, the
FAQ says the payments came from the business that was sold. Sector moved to
`Energitjenester`, frequency to `Uregelmessig`. The 5-year average, P/E and
growth figures on that page are still artefacts of the old business.

HUNT's identical 26,52 kr in 2021 and 2022 is real: 17,68 + 8,84 in 2021 and
one 26,52 payment in 2022, all adjusted for the 2023 reverse split.

Tests: `TestEngangsutbytteTrukketFra` (6), `TestCmbTechMelding` (2),
`TestLopendeUtbytteFra` (4), `TestNewswebUtsteder` (2), `ui.test.js` (1).

## Payments Yahoo is missing are filled from NewsWeb (2026-10-13)

Solstad Offshore went ex on 10 March 2026 with 0,48320 kr per share (NewsWeb
message 667879), and Yahoo's series jumped straight from November to May. A
quarterly payer had three payments in the window, so «betalt siste 12 mnd» read
2,89 kr against 3,37, the 5-year average and the month pattern were built on a
gap, and the paid-as-annual-rate rule could not fire because it needs four. The
page showed 0,71 % and an amber «delår» warning; with the payment it is 4,66 %
«siste 12 mnd» and no warning.

**Measured before building.** For all 154: 363 ex-dates from NewsWeb in the
last 12 months, 358 with a Yahoo payment within ten days. The rest is three
payments: SOFF 10.03.2026 and Wilh. Wilhelmsen's additional NOK 8,00 on
12.11.2025 (WWI and WWIB). Rare, but it moves every number built on the series.

`suppler_utbytteserie()` runs first in `hent_aksje()`, so every figure after it
uses the same series. The source is the **«ex dividend today» notice**, not
«Key information»: it is published on the ex-date, so it confirms the payment
happened, and `_parse_ex_melding()` takes the amount only in kroner («Dividend
amount in NOK: 0.48320», «ex dividend NOK 8.00»). A dollar amount is never
converted.

Parsed against Yahoo where both have the payment: 165 of 170 amounts agree
within 2 %. The five that do not are the reason for the guards:

- **A hole is filled, a series is never created.** Yahoo must have a payment in
  the last year. An empty series can be a wrong ticker (DOF), and that is
  `vedvarende_hentefeil`'s to report.
- **No split after the ex-date, and within 1/5–5× the median.** Yahoo adjusts
  backwards for a split; the notice does not. Dellia announced 4,60 kr and Yahoo
  holds 0,575 after a 1:8 split.
- **A correction within 30 days voids the notice.** Grong Sparebank wrote «NOK
  10,5» and corrected it to 11 kr the next day in a new message titled «Ex
  utbytte, korrigert». NewsWeb's `correctedByMessageId` is 0 on both, so the
  title is the only signal. Yahoo had 11 all along.
- **One unambiguous kroner amount**, and an ex-date within three days of
  publication. BWLPG, WAWI and PLSV differ by 2–7 %: dollar conversions on
  different days, not holes.

Only notices without a Yahoo payment within ten days are opened, so the cost is
about five messages a run; the list itself is already fetched for the report
date. If NewsWeb fails, Yahoo's series is used as before.

`utbytte_supplert` stores what was added, and `supplert_fotnote()` /
`supplertFotnote()` say so in the «Faktisk betalt» box on those pages only.

**WWI and WWIB turn «Halvårlig».** With the November payment there are two in
the window, and the label is derived from the count. Wilhelmsen paid in May
and November in both 2024 and 2025, so the label describes the last two years;
the company calls the November one «additional». Set `frekvens` in
`tickers.json` if it should read «Årlig», as for NORBT, SB68 and SOAG.

Tests: `TestParseExMelding` (10), `TestSupplerUtbytteserie` (8),
`TestNewswebExMeldinger` (3), `TestSupplertFotnote` (3) and `ui.test.js` (2).

## From the bot logs, 2026-10-16

Every job had been green for days, and the data job log still carried the
findings. Read `valider_data.py` and `sjekk_utdaterte.py` output in the log,
not only the conclusion line.

**GOD showed 26,32 % against 16,45 % paid.** Goodtech paid 0,50 kr ordinary
and announced 2,00 kr as a «supplemental dividend». Two rules failed together:

- **The DNB step multiplied the announced amount by the frequency.** The
  one-off payment had made the derived frequency «Halvårlig», so 2,00 became
  4,00. `annonsert_er_ekstraordinaer()` now stops the multiplication when a
  NewsWeb notice calls the payment with that ex-date extraordinary.
- **The paid-12m rule stood down.** The Q2 report and the board's press release
  mention the same one-off without a per-share amount. Any unquantified flag
  stopped the rule. `ekstraordinaere_i_vindu()` now treats an unquantified
  flag within `EKSTRA_SAMME_SAK_DAGER` (90) of a quantified one as the same
  case, unless it carries a different ex-date. Aker Solutions (ex-day notice)
  and Gjensidige (approval notice) have the same shape; their rate was
  already the ordinary one, so they do not move.

Two smaller rules came with it:

- A payment that is wholly one-off also leaves the count (`hele_engangsutbetalinger()`).
- An announced payment already in `utbytte_12m_liste` is no longer «coming»
  (`_i_vinduet()`).

GOD has `frekvens: Årlig` in `tickers.json`. Dry run: GOD 26,32 → 3,29 %
«siste 12 mnd, uten engangsutbytte», and nothing else changed.

**A dividend that stopped kept its rate.** REACH (6,99 %), MGN (3,6 %), ELK
and ZAL last paid in May or July 2025. The guard against Yahoo's rate uses last
year's total, and that total stayed after the payments ended.
`utbytte_stoppet()` sets the rate to 0 (`arsrate_kilde: "stoppet"`) when the
last payment (`siste_utbytte_dato`, new field) is more than `STOPPET_DAGER`
(456) days old and no ex-date is announced. It is 15 months, not 12, because
an annual payer can go ex a few weeks later than the year before. Without the
date the rule says nothing.

**GSF showed 35,64 %, top of the app's «Høyeste yield» card.** The 35,64 kr
in April 2026 was the Cermaq sale proceeds on a share now trading at 23 kr.
The notice calls it plain «dividend», and the 2025 ordinary dividend was 0.
`lopende_utbytte_fra: 2026-04-21`, the same mechanism as 2020 Bulkers. The FAQ
text for it no longer says the earlier payments came «from the business that
was sold». Grieg kept Rogaland, so it now reads «hele eller deler av
virksomheten».

**The app showed 0,00 % for every stock when the data job wrote after
midnight.** 13.10 at 01:21 Oslo, `aksjer.json` held Monday's closes and was
dated Tuesday, so `slaaSammenKurs()` measured Monday's close against Monday's
close. `kursdag()` in `app.js` counts a fetch before 09:00 Oslo as the
previous trading day. `visDataFerskhet()` counts age in trading days with the
same function (`borsdagerMellom()`), so Friday's closes are no longer «Tall
2 dager gamle» on Monday morning. The tests take a fixed «now»; with
`Date.now()` their outcome depended on the weekday they ran.

**Market cap went missing for FRO, GJF, HEX, JIN and SNI.** Yahoo's `info`
leaves `marketCap` and `sharesOutstanding` empty for some stocks, and which
ones changes between runs. `sjekk_utdaterte.py` reported
`markedsverdi_borte` for them every few days. `markedsverdi_fra_fast_info()`
falls back to `fast_info`, which computes it from the share count; it costs
one call, and only when `info` lacks the value.

**`oppdater_hendelser.py` spent 106 seconds a run on 136 lookups that never
hit.** The report-title keywords missed «Second quarter 2026 results»,
«Delårsregnskap 1. kvartal», «… in 1Q». Each event also fetched the issuer's
list again. The list is now cached per issuer and filtered on `issuerSign`.
Keywords include «quarter», «kvartal», «delårs» and «results», and dividend,
general meeting and invitation titles are excluded. An event gets
`MAKS_URL_FORSOK` (3) tries; a failed fetch is not a try. Dry run: 84 of the
136 found.

**The app's Verktøy sub-menu** wrapped «Annonsert utbytte» onto two lines at
390 px and was wider than smaller screens. Sub-tabs no longer wrap and the
menus scroll. The rank column in «Høyest annonsert yield» was 16 px for «10.».

**Left for the owner:**

- **WEST** showed «Halvårlig» while the company decides quarter by quarter.
  Settled 2026-10-18, see «WEST and IWS».
- **The DNB page-data endpoint** answers 404, and the HTML fallback finds
  7 companies.

Tests: `TestGoodtechTillegg` (6), `TestUtbytteStoppet` (5),
`TestMarkedsverdiFastInfo` (2), `TestLopendeUtbytteFra` (+1),
`TestVelgRapportMelding` (4) and `app.test.js` (+4).

## STST: 30 % of what? (2026-10-18)

STST showed 17,40 % against 12,58 % paid in the last 12 months: four quarterly
payments, 5,17 kr, all of them repayment of paid-in capital and none called
extraordinary. Neither the paid-12m rule nor Sjekk 10 caught it, because both
divided the gap by the *shown* figure: (7,15 − 5,17) / 7,15 = 27,7 %, under
30 %. Measured against what was paid it is 38 %, and this file has always
defined Sjekk 10 as «≥ 30 % above utbytte_12m / pris». The code did not do
what the definition said.

- `betalt_kan_bli_arsrate()` now divides by the smaller of the two figures, so
  30 % means the same in both directions. Raises fire exactly as before; only
  cuts of 23–30 % of the shown figure are new.
- `vist_over_betalt()` divides by the paid figure, in all three copies
  (`fetch_stocks.py`, `valider_data.py`, `vistOverBetalt()` in `ui.js`).
- Simulated against all 154 rows: STST is the only stock that moves, in both
  rules. NewsWeb has no one-off for STST in the window, so the next full fetch
  sets it to 12,58 % «siste 12 mnd».

Where Yahoo's 7,15 comes from is not established. It is neither the last 12
months, last year's 12,74 nor four times the last payment.

**BOR is not fixed by this, and is not a parser bug.** Borgestad's window is one
payment, 0,50 kr in March 2026, which its notice calls an «additional dividend».
Taken out as a one-off, nothing is left, and the rule stands down; Yahoo's 1,00
(5,92 %) stays. Whether 0,50 is the annual rate or an extra is a reading of the
company's policy, and Sjekk 10 keeps reporting it. The maintenance report of
18.10 said Monday's run might fix BOR; it cannot.

Tests: `TestBetaltSomArsrate` (+2), `TestVistOverBetalt` (+1) and `ui.test.js`.

## WEST and IWS (2026-10-18)

**WEST is «Uregelmessig», and an irregular payer's rate is what it paid.**
Western Bulk paid four times in 2022, once in February 2023, nothing in 2024
or 2025, then in February and October 2026. Two payments in the window made
the derived label «Halvårlig», which claims a rhythm the company does not have.
`frekvens: Uregelmessig` is set in `tickers.json`. Until now the paid-12m rule
skipped irregular payers, since there was no count to check, and the page would
have fallen back to Yahoo's 1,39 (5,79 %) against 2,60 paid (10,83 %).
`betalt_kan_bli_arsrate()` now accepts «Uregelmessig» with at least one payment
in the window; every other guard applies as before. Of the 28 irregular payers
only 2020 Bulkers has payments in the window, and `lopende_utbytte_fra` holds
it. NewsWeb has no one-off for WEST.

**Integrated Wind Solutions (IWS) joined the catalog.** Oslo Børs, Norwegian
(ISIN NO0013461350), in `Energitjenester` beside Eidesvik and Solstad, which
also run service vessels for offshore wind. Quarterly dividends since March
2026, all three classified as repayment of paid-in capital, which
`hent_kapitaltilbake()` picks up by itself. The March payment of 3,00 kr was
1,00 ordinary and 2,00 extraordinary (Q4 report, message 666653), but only the
report says so and it carries no ex-date, so the one-off is not quantified and
the shown rate includes it until March 2027 (8,09 % in a dry run, against
roughly 6,5 % ordinary). The company text was written for this commit and
passed `valider_innledning.py --skriv`.

**Open: policy text reads as a one-off.** IWS's ex-day notices repeat the
dividend policy, «Extraordinary dividends will be assessed and paid annually in
Q1», and `_EKSTRA_RE` flags that as an extraordinary payment. Harmless today,
since the window holds three payments and the rule needs four. It will matter
once the window holds four ordinary payments, and any issuer that quotes its
policy in a notice can hit it.

Tests: `TestBetaltSomArsrate` (2 replace the old «Uregelmessig gives no rule»).

## From the tallkontroll of 2026-10-19

The weekly page reading found six sentence patterns that contradicted each
other on the same page. All are fixed at the template level, in `ui.js` where
the app has a copy, and each has a test that failed before the fix.

| Finding | Pages | Fix |
|---|---|---|
| «Har satt ned utbyttet før» from this year's partial row (TGS next to «uten et eneste kutt») | 13 | `utbyttekutt()` compares whole years only. It is shared by the risk list, the downturn test, «Stabil inntekt» and the risk score |
| «Moderat utbyttehistorikk (3 år)» next to «Kort utbyttehistorikk (3 år)» and «begrenset» | 14 | «Kort» is under 3 years everywhere; the assessment no longer says «begrenset» |
| «Historikken er begrenset» about STB (17 years) and SPOG (25) | 30 | A broken streak states how many years the company has paid in |
| «Stabil inntekt … uten store overraskelser» and «Lav risiko» beside «kuttet før» | 6 / 18 | No «stabil» goal after a cut. A cut lifts the risk to at least «Moderat» (`utbytteKutt()` in `ui.js`) |
| «Nær aksjens eget snitt» at 40 % above it | 8 | The same relative ±20 % band as the FAQ |
| «Nesten hele inntjeningen» at a payout of 130 % | 27 | Over 100 % reads «deler ut mer enn det tjener» |

**No doubling time above 25 % a year** (`VEKST_FRAMSKRIV_MAKS`). SUBC got
«dobles på ca. 1 år» from +59,7 %. That rate says more about a low starting
point than about the pace ahead.

**`bransje` in `tickers.json`.** All 37 companies in Finans got bank text about
interest margins, and TGS got «dag-rater for rigger og fartøy». Ten tickers now
carry a `bransje`, and `_BRANSJE_DRIVER_UTDYPET` / `BRANSJE_RISIKOER` take
precedence over the sector text:

- `forsikring`: GJF, PROT, STB
- `inkasso`: B2I, ACR
- `meglerhus`: ABG
- `seismikk`: TGS
- `prosjekt`: AKSO, AQUA
- `investeringsselskap`: AKAST

`TestBransje` requires every value to have both texts.

### Selskapshendelser: `hendelse` in `tickers.json`

STST said «utbyttet kommer fire ganger i året» and «jevn kontantstrøm» after its
board decided on 5 August 2026 to sell the whole fleet within 18 months (Q2
report, NewsWeb 679057). Seven other pages said nothing about a pending
buyout, merger or market move. A hand-written field now does:

```json
"hendelse": {"type": "oppkjop", "dato": "2026-10-02", "melding": "683486", "tekst": "…"}
```

- **Types:** `oppkjop`, `fusjon`, `mulig_fusjon`, `avvikling`, `bytte_av_marked`,
  `bytte_av_hjemland` (added 2026-10-26 for Cadeler) and `fusjon_overtar` (the
  surviving side of a merger, TRSB).
  The first three drop the «Passer for deg» goals on the page and in the app,
  since the history no longer says anything about the dividend ahead.
- **Display:** `lag_hendelse_boks()` and `modalHendelse()` render an amber box at
  the top with a link to the notice. `sett_hendelse()` copies the field into
  `aksjer.json` in both `fetch_stocks.py` and `regenerer_sider.py`.
- **Entries as of 19.10, each checked against the notice:**
  - STST: avvikling
  - SUBC: fusjon with Saipem
  - ELMRA: Fortum 95,8 %, compulsory acquisition and delisting to follow
  - AKVA: Yanmar offer, 161 kr
  - MULTI: fusjon with Rejlers, approved 19 October
  - ROMER and SKUE: letter of intent
  - AQUA: move to Growth
- **Remove the field by hand** when the matter is settled. If the ticker
  leaves, the field leaves with it. The maintenance agent reports a missing or
  stale entry.

The dark rule for `.delaar-seksjon` set `border-color` on all four sides and
removed the amber left edge, so in dark mode the warning box looked like any
other box. That is fixed too.

### Gap years are looked up in the NewsWeb archive

Yahoo is missing Sparebanken Øst's 3,80 kr from 24.03.2023 (NewsWeb 586067), so
the 5-year average counted 2023 as 0. The per-issuer list reaches back about 16
months, but a query with `fromDate`/`toDate` reaches further.

- **What is looked up:** `hullaar()` finds whole years in the last five with no
  payment but with payments both before and after. `newsweb_ex_meldinger()`
  looks up only those years, which costs one list call per gap. The guards in
  `suppler_utbytteserie()` are unchanged.
- **Title and amount parsing:** titles now match «eks utbytte», and amounts
  match «kr 10,50».
- **Dry run over the 13 gap years:**
  - Filled: SPOG 2023, SKUE 2023, VVL 2023, SNOR 2023 and SB68 2022.
  - Real pauses, with no ex notice in that year, so nothing is added: ENTR,
    AKVA, HUNT, VISTIN, ZAL, ELK, GYL and JIN.

**Other fixes in the same pass:**

- `tallkontroll.py` now counts `utbytte_supplert` (`med_supplert()`). SOFF, WWI
  and WWIB were reported as deviations every week.
- `_kort_selskapsnavn()` strips AG and SA. The title read «SoftwareOne AG», a
  name the company does not have.

Tests: `TestTallkontroll1910` (8), `TestBransje` (2), `TestHendelse` (5),
`TestHullaar` (4), `TestSupplert` (4) in `test_tallkontroll.py`, and
`ui.test.js` (4).

**Open:**

- **VISTIN:** the board may pay up to 0,50 kr in November. «Årlig» and 1,00 kr
  are right until it does.
- **BOR:** an interpretation for the owner, see «STST: 30 % of what?».

## From the maintenance report of 2026-10-20

**The gap-year lookup took another company's dividend.** Solstad Offshore
published «Solstad Maritime Holding AS: Ex dividend today» (NewsWeb 632333,
November 2024) about its subsidiary's dividend. The lookup added in the
previous section read it as SOFF's own and put 0,50 kr into 2024. That gave
SOFF two complete years with a dividend, and the 3× guard in the paid-12m
rule stopped the rate: the page went from 4,66 % «siste 12 mnd» to 0,71 %.
Sjekk 7 in `valider_data.py` reported it the same night. Two fixes:

- `melding_gjelder_annet_selskap()` skips an ex notice whose title prefix or
  «Issuer:» line names another company. A name that is a prefix of ours counts
  as ours («Wilh. Wilhelmsen Holding ASA» for WWIB), and so does the ticker
  («SNOR:»). Of the 14 stored `utbytte_supplert` entries, only 632333 is
  dropped.
- The 3× guard needs one payment above half the paid sum (`ENGANGS_ANDEL`).
  GSF (100 %) and 2020 Bulkers (94 %) are still stopped. HSHP, twelve monthly
  payments rising from 0,66 to 2,64 kr, showed 3,53 % against 11,3 % paid and
  now passes, as does SOFF.

The lesson is the one from DOF and KMCP in another form: a new data source
needs the same guards as the old one. The per-issuer list only holds the
issuer's own messages; a date-range query returns what the issuer
*published*, and an issuer can publish for a subsidiary.

**The four findings in the report:**

- **The calculator table in the app** was clipped on a 390 px phone
  (`overflow-hidden`). It scrolls now, like the privacy table at 320 px.
- **ZAL has a `hendelse`.** Oslo Børs decided on 11 September to delist
  Zalaris; the last trading day is 10 November 2026 (NewsWeb 682158 and
  682188). Move it to `/avnoteringer/` after that day.
- **`/faq/` said «dagen FØR ex-dato»** in three places, and gave 14 May as the
  last buy date for an ex-date on 15 May. 14 May 2026 is Ascension Day. It now
  says «børsdagen før», with a Monday example instead of a date. The answer on
  ex-date versus payment date said the ex-date was the last day to own the
  share, and that the general meeting approves the dividend between ex-date and
  payment; both are wrong and gone.
- **«Siste artikler» on the front page** showed four cards from April and May.
  `oppdater_forside_artikler()` fills `<!--ARTIKLER:START-->` from `ARTIKLER`
  in `assets/ui.js` with the `FORSIDE_ARTIKLER` (4) newest, skipping any slug
  without a page on disk. Both `fetch_stocks.py` and `regenerer_sider.py`
  call it. A new article therefore needs only the `ARTIKLER` entry to reach
  the front page; the article index is still hand-written.

**The payout lag** said 1½–3, 2–4 and «under two» weeks on different pages.
It is measured now (one to two weeks, see «They are **ex-dates**») and the
same everywhere.

**Smaller text fixes:** `/utforsk/` named IT among the lowest-yield sectors
(it is in the middle) and said several sectors have «one or two» companies
(two have one, none has two). `/om/` described only Yahoo's annualisation and
now says when the paid figure replaces it.

Tests: `TestAnnetSelskap` (5), `TestBetaltSomArsrate` (+2),
`TestForsideArtikler` (5).

## Yahoo's provisional NOK amounts — `korriger_med_nok_omregning()` (2026-10-22)

Equinor declares its dividend in dollars and fixes the NOK amount after the
record date, from Norges Bank's average rate over seven trading days. The NOK
figure comes in its own notice about a week after the ex-date («Announcement
of (cash) dividend per share in NOK»). Yahoo enters a provisional amount on
the ex-date and does not always update it:

| Ex-date | Yahoo | Equinor's notice |
|---|---|---|
| 11.11.2021 | 1,6843 | 1,5572 (547180) |
| 11.02.2022 | 1,6843 | 1,5944 (554247) |
| 09.01.2023 | 8,4217 | 9,0159 (580174) |
| 11.05.2023 | 8,4217 | 9,5753 (591103) |
| 14.08.2023 | 8,4217 | 9,4091 (597337) |

So 2023 read 35,13 kr against 37,85, and the error ran into the 5-year
average, the growth figure, `vekst_fra_topp()` and the history table of the
most widely held stock in Norway. The article agent found it while checking
amounts against the notices for «Hva er direkteavkastning?».

**Why the tallkontroll did not find it.** `tallkontroll.py` compares our
numbers with Yahoo's raw series, which is the same source, so an error in
Yahoo's series passes untouched. It reads NewsWeb only for the ex-date. Its
agent file now says to read the NOK notice for dollar and euro payers.

**The fix.** `nok_omregninger()` looks for such notices only when the
issuer's recent list holds one, so other tickers cost nothing. It then looks
up the last five years. `parse_nok_omregning()` requires an exchange-rate
mention and one amount («is consequently NOK 9.0159 per share», before 2022
without «per share»). `korriger_med_nok_omregning()` swaps Yahoo's amount for
the company's when:

- exactly one Yahoo payment falls in the 30 days before the notice;
- the gap is at least 0,5 % and at most 25 %.

`utbytte_korrigert` stores each swap, and `supplert_fotnote()` /
`supplertFotnote()` say so in the «Faktisk betalt» box. `tallkontroll.py`
applies the same swaps (`med_supplert()`).

**Measured 22.10.2026, 2021–2026, whole catalog.** Only Equinor and Elopak
publish NOK amounts this way. Elopak's agree with Yahoo. Höegh Autoliners
did it once (2024, no readable amount) and Bakkafrost once (2021). Payers
that announce only in dollars (Frontline, Hafnia, BW LPG) give no NOK figure
to check against. Yahoo's conversion stands there, as before.

**If NewsWeb fails,** Yahoo's series is used for that run, the same as for
`suppler_utbytteserie()`.

Tests: `TestNokOmregning` (5), `TestKorrigert` in `test_tallkontroll.py` (2),
`ui.test.js` (1).

## Text and number pass of 2026-10-22

The EQNR fix showed one more sentence that could not be true: the stock-page
FAQ named this year's partial row as the «lowest» year. Every page was then
scanned for the same kinds of fault. Fixed:

- **The history FAQ uses whole years.** `_hele_utbytteaar()` reads
  `utbytte_per_ar` (years before `utbytte_forste_ar` left out) and needs three
  of them. The current year gets its own sentence, «Hittil i 2026 …».
- **One number format in the template.** Every `{_nf(x)}%` is `_pst()` now,
  market cap has a thousands space (`_nf_tusen()`), and counts below eleven are
  words (`_ganger()`: «to ganger i året», «satt ned tre ganger»). The dead
  `_lag_historikk_prosa()` is gone; nothing rendered it.
- **`/utbyttekalender/` showed the previous payment** (`siste_utbytte`) as the
  amount for the coming ex-date: PROT 3,00 against an announced 5,00. It now
  shows `annonsert_utbytte` when `annonsert_ex` is the ex-date, or nothing. The
  unit was `a.valuta`, the reporting currency, so a dollar reporter read «USD»
  beside a kroner amount. Dates are parsed as local midnight: with `new
  Date(str)` and `Math.ceil` an ex-date today read «I morgen». The «~est.»
  mark on ex-dates more than 90 days out is gone; no date there is estimated,
  and the page says so. Unapproved dividends read «foreslått, ikke vedtatt».
- **`/bevegelser/` mixed trading days.** A ticker Yahoo had not updated kept
  yesterday's change in `priser.json` and stood among «Dagens vinnere» (11 of
  155 on the evening of 22.10). Only rows from the newest `dato` are shown, and
  the headings name the day when it is not today.
- **`/uke/`'s week number** used `Math.ceil` over a 25-hour day, which gives
  one week too many after the clocks go back in a year where 1 January is a
  Friday (2027).
- Hand-written pages and calculators write `3,5 %` with a comma and a hard
  space. `/verktoy/sektorrebalansering/` named Rema, which is not listed, and
  called Gjensidige a bank.

`skann.py`-style checks that found these: `\d%`, `None|nan|undefined`, a digit
before «ganger», and a period decimal before «%» in the rendered text of every
page. Tests: `TestFaqHistorikk` (3), `TestTallformat` (1).

## From the maintenance report of 2026-10-26

The daily report listed four findings that needed action, each confirmed
against the source before it was fixed:

- **ELMRA's event text was out of date.** Fortum completed settlement on 23
  October (NewsWeb 684676) and holds 96,1 % excluding treasury shares
  (91,9 % of all shares). Compulsory acquisition and delisting follow, with no
  date yet. **Settled 2026-11-08:** Oslo Børs struck the shares from 9
  November, last trading day 6 November (685721). ELMRA is out of the catalog
  and on `/avnoteringer/`. It was the only stock in Forsyning, so
  `/aksjer/sektor/forsyning/` is now a hand-written redirect to
  `/aksjer/sektor/`, and the card on `/utforsk/` and the sector in
  `/verktoy/sektorrebalansering/` are gone.
- **Cadeler had no event.** Cadeler plc offers one new share per share to move
  the parent company from Denmark to the United Kingdom; 89,5 % had been
  tendered on 21 October against a condition of at least 90 %, the deadline is 28 October
  and trading is expected around 5 November (684551, 684395). A new type,
  `bytte_av_hjemland`, keeps the goals, since the history still applies. The
  company says existing ASK holders may keep the new shares on the account,
  but new purchases must be made on an ordinary account (683905). The
  company text no longer says «fra slutten av oktober». **Done 2026-11-08:**
  Cadeler plc has traded as `CDLR` (ISIN GB00BN49H029) since 5 November
  (685658). The row is now `CDLR`/`CDLR.OL`, «Cadeler plc», Storbritannia,
  `ask_egnet: false`, without the event. `/aksjer/CADLR/` is a hand-written
  redirect to `/aksjer/CDLR/`, and the change is on `/avnoteringer/`.
- **The subtitle said «Oslo Børs» on all 155 stock pages**, also for the 14 on
  Euronext Growth. It now reads `bors`. The app's «Aksjer sporet» says
  «Oslo Børs og Euronext Growth» when the catalog holds both
  (`markedsplassTekst()`).
- **The payout lag on `/utbyttekalender/`** still said «under to uker» and
  «noen dager til flere uker» in four places, and `/uke/` claimed foreign
  companies take longer, which the measurement does not show. Both now say
  one to two weeks, three to four for some. Two articles said «dagen før»
  for the last buy day; it is «børsdagen før».

Three open findings from earlier reports were settled the same day:

- **`lastmod` in `sitemap.xml` was today for every URL.** Google uses lastmod
  only when it is accurate, so a date that is always today is ignored for the
  whole site. `sitemap_lastmod()` stores a content hash per page in
  `data/sitemap_lastmod.json` and moves the date only when the page changes.
  Stock pages change on every data run and still get today; the 28
  hand-written pages keep the date of their last change (seeded from the
  commit history). `generer_sitemap()` now runs last in both scripts, after
  the markers are filled, or the hash would lag one run. The data job commits
  the file.
- **The sector table in «Slik bygger du en utbytteportefølje»** gave yields
  «per mai 2026» under a sentence saying «nåværende data», listed aquaculture
  as semi-annual or quarterly (four of six pay annually) and energy services
  as semi-annual or annual (ten of fourteen pay quarterly), and the text said
  the banks yield less than the cyclical sectors. Savings banks are at 6,2 %,
  energy 6,5 % and aquaculture 2,6 % (medians, 23 October). The table now
  carries those medians with the date and links to the sector pages.
- **Long titles (14 pages)** are left as they are: none is wrong, and changing
  titles during the AdSense review risks rankings. One did carry a year that
  would have gone stale on 1 January (huslån-kalkulatoren, «Kalkulator 2026»);
  that year is gone.

Tests: `TestHendelse` (+3), `TestSitemapLastmod` (5) and `ui.test.js` (+2).

## From the tallkontroll of 2026-10-26

Six findings were confirmed against the notices, and five systematic ones
came from reading pages. All are fixed in the template and, where the app has
a copy, in `ui.js`.

**Events.** Three new `hendelse` entries:

- **BNOR** (`fusjon`, 680568): merges into Vår Energi for 9,7153 VAR shares
  and 76,83 kr per share, and has said it declares no more dividends.
- **ENH** (`mulig_fusjon`, 682083): letter of intent with Ventura Offshore;
  ENH stays the listed parent.
- **TRSB** (`fusjon_overtar`, 679762): takes over Ørland Sparebank and carries
  on. The new type keeps the goals and the calendar months, since the
  history still applies to the bank that continues.

Related-stock lists leave out stocks with an event in `HENDELSE_UTEN_MAL`:
BNOR stood at 28,5 % under «Andre energi-aksjer» on Vår Energi's page.

**Special dividends: `saerutbytte` in `tickers.json`.** VEND paid 87,66 kr in
2024, of which 85,66 was special (620125, 626907), and 2,22 of 2025's 4,47
(648900). The page called 2024 → 2025 a cut, gave a 5-year average of 9,0 %
and +22,3 % growth, and said «lite forutsigbar»; the ordinary dividend went
2,00 → 2,25 → 2,50. POL's 2025 had 20,40 extraordinary (638519).

- `ordinaer_per_ar()` / `ordinaer_historikk()` (and `ordinaerPerAr()` /
  `ordinaerHistorikk()` in `ui.js`) subtract the listed amounts. They drive
  cuts, the history text, the streak section, the peak test and
  `snitt_yield_5ar`.
- `sett_saerutbytte()` recomputes `utbytte_vekst_5ar` from the ordinary
  series. VEND's average is now 0,94 % and its growth 3,0 %.
- «Faktisk betalt» still shows everything that was paid, with a footnote
  saying the key-figure average excludes the specials
  (`saerutbytte_fotnote()`).
- Add an entry only from the company's own notice. MGN's 2024 distribution
  of 4,187 kr is not labelled special, so it is not listed.

**This year's payment counts for annual payers.** TINDE paid 9,00 kr in 2025
and 4,90 kr in 2026 (665685). The page said «ikke kuttet» and «Utbyttevekst
+29 %». `aarets_arsutbytte()` takes this year's amount once an annual payer
has paid and no further ex-date is announced. Several places now use it:

- `vekst_fra_topp()`: the badge and the goal go;
- the «stabil» goal;
- the history text and the downturn test: «For 2026 er det betalt 4,90
  kroner per aksje, mot 9,00 kroner for 2025».

The wording is deliberately not «kutt»: 21 stocks match, and some of their
2025 amounts may hold special dividends we have not registered.

**One threshold for «satt ned».** The downturn test now says «ikke kuttet»
only when all of these hold:

- no whole year fell more than 5 %, the same threshold the history text uses;
- no year in the five-year window lacks a dividend;
- this year's annual payment is not lower.

The sentence also names the years («i 2022–2025»), since «med brudd» can lie
further back. The streak section counts decreases at the same 5 % threshold.

**Smaller fixes.**

- The cut risk point names the years without a dividend that followed (WEST
  2024 and 2025).
- The history FAQ lists every year without a dividend, and notes the special
  dividend in the highest year.

**Ex-months from this year when the year is complete.** VAR went ex in
February, June and August 2026 and announced 17 November. The page said
«februar, april og august», because the pattern needs a month in two of three
years.

- `aarets_maaneder()` uses this year's paid months plus an announced ex-date
  when their count matches the frequency.
- `sett_utbetalingsmaaneder()` replaces the direct call in both scripts.
  Fourteen stocks moved, VISTIN among them (May, not June).
- `maaneder_kilde()` makes the text say where the months come from: this
  year, one year, or a recurring pattern. A list shorter than the frequency
  reads «blant annet».

**Industry texts.** `bransje` `roro` for WAWI and HAUTO: both sell much of
their capacity on multi-year contracts, so «fraktrater bestemmer nesten
alene» did not fit. `markedsplass` for VEND: classifieds, not subscriptions.
VISTIN's healthcare text and WEST's shipping text were left as they are.

Tests: `TestTallkontroll2610` (13) and `ui.test.js` (+1).

## Internal files were public on exday.no (fixed 2026-10-30)

Checked before the third AdSense application: `exday.no/CLAUDE.html` answered
200 with this file rendered as a page, titled «AI Assistant Guide», and so did
ROADMAP, SECURITY_ROADMAP, STYLE, KODE_REVIEW and PROSJEKT_REVIEW.
`scripts/`, `tests/`, `promo/` and `package.json` were served as well.

**Two builds publish the site, and both leaked.**

- **The branch build.** Pages is set to «Deploy from a branch», so GitHub runs
  its own Jekyll build («pages build and deployment») on every push to `main`.
  Jekyll turns every `.md` into an `.html` page. This is the build that is
  live: the live `sw.js` reads `exday-v10`, the value in the repo, not the
  `exday-v{SHA}` the Actions deploy writes.
- **The Actions deploy** (`update-og-deploy.yml`, `deploy-only.yml`) uploaded
  the whole repo with `path: "."`.

**The fix covers both, from one list.** `exclude` in `_config.yml` keeps the
files out of the Jekyll build. `scripts/nettstedfiler.py` reads the same list,
copies the tracked files that remain to `$RUNNER_TEMP/nettsted`, and the
deploy uploads that. A Jekyll 3.10 build with the GitHub Pages plugins was run
before and after: only the leaked files disappear, and the Actions copy is
identical to the Jekyll output.

- **New internal file or folder:** add it to `exclude`.
  `TestMotRepoet` fails if a `.md` file or a file in `scripts/`, `tests/`,
  `promo/`, `.claude/` or `.github/` reaches the site.
- **Pages that must stay public:** every page in `sitemap.xml`, the files in
  the service worker's `PRECACHE` and `MAA_MED` are checked against the
  selection. The script stops the deploy if `MAA_MED` is incomplete.
- `promo/` is not needed on the site. The posting AI reads the plan and the
  images from raw.githubusercontent.com.

**For the owner:** set Settings → Pages → Source to «GitHub Actions». Then only
the workflow deploys, the SW cache name is bumped as intended, and the two
builds stop racing each other. Until then `_config.yml` keeps the branch build
clean.

Tests: `scripts/test_nettstedfiler.py` (11).

## The frequency table in «Slik leser du utbyttekalenderen» (2026-10-30)

The table and the sentences around it were written by hand in August. By
October the table summed to 160 stocks in a catalog of 155, and the text
under it said 32 quarterly payers against 31 in the table and 73 annual
payers against 74. HSHP was quoted at 3,5 % yield against 10,9 %. «Median år
på rad» had been computed from the count of years with a dividend, not from
the streak.

`oppdater_frekvensartikkel()` now fills everything with a number in that part
of the article, between `<!--FREKV:navn-->` and `<!--/FREKV-->`. Both scripts
call it. `frekvensfordeling()` computes the groups and `lag_frekvens_blokker()`
writes the text.

- **The streak comes from `utbytterekke()`.** Median yield is taken over every
  stock in the group, including those that pay nothing now.
- **A conclusion is written only when the numbers carry it.**
  - «kortest historikk» needs the quarterly median streak to be the shortest.
  - «mellomsjikt» needs the half-yearly payers to be less cyclical than the
    quarterly ones.
  - «de fleste av dem sparebanker» needs more than half of the annual Finans
    payers to be savings banks.
  - «Bare én av dem …» uses the actual count.
- **`og:description` carries no figure.**
- **The count of annual payers** in the paragraph above the table is an
  `<!--N:arlig-->` marker.

The `/rapportkalender/` meta description said «over {n // 10 * 10} norske
aksjer» from the number of known report dates. That number falls towards zero
before each reporting season. It now carries no count. Pages that describe the
whole catalog say «Oslo Børs og Euronext Growth» (`markedsplass_tekst()`,
mirroring `markedsplassTekst()` in `ui.js`), since 14 of 155 stocks are on
Growth.

Tests: `TestFrekvensartikkel` (9), `TestMarkedsplassOgRapportmeta` (2).

## Equinor showed the February ex-date, not November (2026-10-30)

Found while taking screenshots for a promo reel. Equinor announces its
dividend two quarters ahead. On 28 October it published the third-quarter
notice (ex 15 February 2027), while the second-quarter dividend from the
notice of 22 July (ex 13 November 2026) had not yet gone ex.
`hent_newsweb_ex_dato()` returned the first upcoming date in the *newest*
notice, so the site and the app said 15 February. Someone buying on 13
November or later, expecting the dividend, would not have got it.

The function now reads every notice in the window and keeps the nearest
upcoming ex-date. It still stops at the first notice where every date has
passed, because older notices are about older dividends. A dry run over the
whole catalog moved only EQNR (15.02.2027 → 13.11.2026).
Test: `TestHentNewswebExDato` (+1).

**`/aksjer/` said «8 sektorer».** The hero counted the eight sector cards
shown below it, not the sectors in the catalog (15). It now counts them all.

## Code audit of 2026-10-31

The audit covered:

- all 60 hand-written and sample generated pages, opened with Playwright at
  390 and 1280 px in both themes;
- every tab in the app, plus 18 modals;
- a search of the JS and Python for known bug patterns.

No page threw an error. Fixed:

- **Rankings included stocks that are leaving.** BlueNord says it declares
  no more dividends before the merger with Vår Energi. It still topped:
  - the app's «Høyeste yield» card;
  - the toplists;
  - the Energi sector page, at 28,53 %.

  STST (wind-down) was in the same position. `i_rangering()` in
  `fetch_stocks.py` and `iRangering()` in `ui.js` now leave out any stock
  whose `hendelse` is in `HENDELSE_UTEN_MAL`. That applies to:
  - the toplist pages;
  - the top lists on `/aksjer/`;
  - the sector page's «Høyeste yield» figure and the yield spread in
    `_sektor_analyse()`;
  - the app's card and toplists (`hoyestYield()`).

  Full lists keep these stocks. The sector table now marks them in amber
  (`HENDELSE_KORT`). Energi went from 28,5 % to 9,3 %.

  **Follow-up, 1 November.** The sector index and the app's sector cards had
  been missed. They still showed BlueNord and Stainless Tankers as «Topp» and
  «Høyest». The average also had two definitions:
  - the sector page averaged over every stock, giving Energi 6,8 %;
  - the index averaged over the payers only, giving 9,8 %.

  `sektor_snitt_yield()` / `sektorSnittYield()` and `sektor_topp()` now drive
  all three places. They count the payers only and skip stocks that are
  leaving. Energi reads 6,6 % on both pages. The index also got a short
  section on how the sectors pay, «1 aksje» in the singular, and «appen»
  instead of «app-en». Tests: `TestSektorSnitt` (3) and `ui.test.js` (+1).
- **XSS in the import preview on `/innstillinger/`.** The profile name was
  read from the backup file and written with `innerHTML`, so a file with
  `<img onerror=…>` in the name ran a script. The preview now uses
  `textContent`.
- **UTC dates in the app.** These dates came from `toISOString()`, which
  gives yesterday between midnight and 01/02:
  - backup file names;
  - the Nordnet import date;
  - the export date on `/innstillinger/`.

  They now use `lokalIsoDato()`. A test fails if `toISOString().slice(0, 10)`
  or `.split('T')[0]` comes back in `ui.js` or `/innstillinger/`.
- **An ordinary space before «%».** With an ordinary space, «3,48» and «%»
  could fall on separate lines.
  - The first round changed 44 places in `fetch_stocks.py` and seven in
    `utvid_beskrivelser.py`, which wrote `{_nf(x)} %`, to `_pst()`. The test
    looked for that one pattern only, and the live check the next morning
    still found «14,55 kr · 3,25 %» on every stock page.
  - The second round fixed 24 places in `fetch_stocks.py`: boxes that take
    the formatter in as the parameter `nf`, and fixed text such as
    «beskattes med 37,84 %». It also fixed eleven texts in `ui.js` and one in
    `portefolje.js`. Two `ARTIKLER` strings got a literal NBSP, because
    `les_artikler()` strips backslash escapes. 277 places in hand-written
    pages, mostly articles, got the same NBSP outside `<script>` and
    `<style>`.
  - `TestProsentformat` now reads every string in the code through `ast`,
    skipping docstrings and `print()`. `ui.test.js` checks the three JS
    files. After regeneration no page has `\d %` left.
- **The FIRE calculator was 20 px too wide at 390 px.** The cause was a
  formula in `<pre>`. `.prose pre` now wraps.
- **The calendar export (.ics) gave the wrong amount.** It divided the
  annual rate by the frequency and ignored an announced amount. It now uses
  `nesteUtbyttePerAksje()`, the same source as the stat card.

**Open:**

- ~~The data job uses `date.today()` about thirty times, and that is the UTC
  date on the runner.~~ Fixed 2026-11-09: the data job runs with
  `TZ: Europe/Oslo`, so `date.today()` is the Oslo date. Timestamps written
  with `Z` use `utcnow()` and are unchanged.
- Sjekk 10 reports AKRBP: three of four payments fall in the window. This is
  the window edge, not a fault, and it clears at the ex-date on 3 November.

Tests: `TestRangering` (2), `TestProsentformat` (2) and `ui.test.js` (+4).

## From the tallkontroll of 2026-11-02

Four sentence patterns that contradicted the page they stood on, all fixed in
the template with a test that failed before (`TestTallkontroll0211`, 6):

- **S1. «Attraktivt for langsiktige reinvesteringsstrategier» above
  `VEKST_FRAMSKRIV_MAKS`** (10 stocks). WWI had +60,7 % a year, and «Passer
  for» on the same page said the rate cannot be projected. Above 25 % the
  assessment now says the growth is measured from a low starting point.
- **S2. «Et utbytte så langt over det selskapet pleier å betale, er ikke
  sikkert å holde» after a raise that was paid** (WWI, WWIB, BWO, NORBT,
  SBNOR). `utbytte_hevet_og_betalt()` stops the risk point when the last whole
  year is above the first with no cut, the last 12 months paid at least 80 %
  of the rate, and payout is known and at most 80 %. SUBC, PARB, MEDI, PROT
  and SOGN keep it.
- **S3. Industry text about order intake on holding companies.** `bransje`
  `holding` for WWI, WWIB and AKER: the dividend follows what the largest
  holdings pay. `investeringsselskap` (AKAST) is for companies whose
  dividend comes from sales.
- **S4. «Utbyttet er lavere nå» and «har falt med 50 % per år» on YAR, which
  paid 22,00 kr in 2026 against 5,00 for 2025** (also AFK, GYL).
  `aarets_oppgang()` mirrors `aarets_nedgang()`. The history text says «gikk
  ned fra … i 2022 til … i 2025» and adds «For 2026 er det betalt …», and the
  assessment names this year's payment. 37 annual payers now get that
  sentence when this year is more than 5 % above last year. The key figure
  «Utbyttevekst 5 år» is unchanged, since it is defined on whole years.

Also: the app's «Gj.snitt yield» and the hero on `/aksjer/` use
`sektorSnittYield()` / `sektor_snitt_yield()`, so stocks that are leaving no
longer count (BlueNord). «Med andre ord» is gone from the frequency article.

**Settled 2026-11-21:** see «An additional dividend that is policy».

## The payment round — the 12-month window when ex-dates move (2026-11-09)

A window of exactly 365 days counts wrong in the days around the anniversary
of a payment, because an ex-date rarely falls on the same date two years
running. On 9 November 2026 that gave three faults on one day:

| Stock | What the window held | Shown | Should be |
|---|---|---|---|
| SOFF | Five quarterly payments (ex 25.11.2025 and 06.11.2026) | 0,75 % | 8,31 % |
| STST | Three (ex 07.11.2025, this year's Q3 dividend not yet announced) | 30,33 % | 12,31 % |
| ARCH | Three, same cause | 10,94 % | 14,59 % |
| BOUV | Three for a May and November payer | «Kvartalsvis» | «Halvårlig» |

Every rule that counts payments read the strict window. The paid-12m rule
needs exactly as many payments as the frequency, so with five or three it
stood down, and the page fell back to last year's calendar total. Bouvet is
the SATS trap again: `frekvens_label()` turns three payments into
«Kvartalsvis», and that label is written in six places on the page.

`utbetalingsrunde()` gives the payments that make up the last year when one
may come up to `RUNDE_SLINGRING_DAGER` (45) before or after its anniversary:

- **Early this year:** the oldest and newest payment in the window lie almost
  a year apart. They are the same payment two years running, and the oldest
  leaves.
- **Late this year:** the payment that has just left the window has no
  successor yet. It stays until the successor arrives or the slack is used
  up. After that it is a missed payment, not a late one.
- **The slack is at most 40 % of the usual gap between payments.** For a
  monthly payer 45 days is a payment and a half.
- HUNT keeps five: its oldest and newest lie 302 days apart, so the extra
  payment is an extra payment.

What uses the round, and what does not:

- **The round:** the frequency label, `velg_arsrate()` and the paid-12m rule
  (`med_runde()` gives the rule a view of the row with the round in place of
  the window).
- **The strict window:** `utbytte_12m`, `utbytte_12m_antall` and
  `utbytte_12m_liste`. They are shown as «betalt siste 12 mnd» and must be
  exactly that. `utbytte_runde` is stored only when it differs.
- **The label follows the number.** When the rate is the round and the round
  is not the window, `arsrate_kilde` is `siste_utbetalinger` and the card
  reads «siste fire utbetalinger» (`arsrate_merke()` / `arsrateMerke()`).
  «Siste 12 mnd» beside a table saying something else was the contradiction
  to avoid. `merk_rate_lik_runden()` sets the same label when the guard has
  already chosen the round's sum (STST), without changing the number.
- **The «Faktisk betalt» box explains the gap** on those pages only: the rate
  builds on the last four payments, and the oldest has its ex-date just
  before the twelve-month window.

**A cut with one payment missing** (`KUTT_MED_EN_MANGLENDE`). When the slack
is used up and the round holds one payment fewer than the frequency,
`velg_arsrate()` used to return last year's total. STST would have gone back
to 30 % in December and stayed there until `utbytte_stoppet()` fires fifteen
months after the last payment. It now takes what was paid when that is below
90 % of last year even after scaling up for the missing payment. A stable
payer is not touched: one of two half-year payments scaled up equals last
year.

Simulated against the real series for the thirteen stocks whose window count
differs from the frequency, with their NewsWeb notices: STST, SOFF and ARCH
move as in the table, BOUV changes label, and DNO, SOMA, MORLD, AKAST, IWS,
HUNT, NORBT, SOAG and GOD keep their numbers. AKAST is held by its notice
text, as it was before its October payment left the window.

Found in the same pass:

- **A notification opened the front page.** `sw.js` now opens `/app/`, and
  focuses an open app window before any other.
- **OKEA shows 4,44 % with nothing paid in 12 months.** That is the approved
  NOK 2,00 with ex-date 2 December (NewsWeb 685403), so Sjekk 10 is right to
  report it and the number is right to stand.
- **BOR** shows last year's 0,80 kr beside a «delår» warning. Both payments
  in the window are one-offs: 0,50 «additional» in March and 1,50
  «extraordinary» in November (685169). The «Key information» notice does not
  use the word, so the split is not picked up. Settled 2026-11-22: see «From
  the report summaries of 2026-11-22, third batch».

Tests: `TestUtbetalingsrunde` (15), `TestKuttMedEnManglende` (4) and
`ui.test.js` (+2).

## «Nytt siden sist» and dividends the app works out itself (2026-11-10)

Two things the app knew and did not use. On 9 November Solstad Offshore
quadrupled its dividend and Stainless Tankers' rate was halved, and nothing
told the person who owned them. And every payment had to be typed in by hand
(date, shares, amount per share) before the Skatt tab was right, although
the data already holds all three.

### «Nytt siden sist» (`ui.js`)

A card at the top of the app for the stocks the user owns, has starred or has
in a list (`mineTickere()`, all portfolios). `finnEndringer()` is pure and
tested, and reports four things:

- **a payment that has gone ex** since last time, with the amount;
- **a new ex-date**, with the announced amount when `annonsert_ex` matches,
  and «foreslått, ikke vedtatt» when `exForbeholdGjelder()`;
- **the annual rate moved** at least 5 % (`NYTT_MIN_RATEENDRING`), or went to
  or from zero;
- **a corporate event** that was not there before.

It compares against a snapshot in the browser (`sist_sett`,
`oyeblikksbilde()`), and three rules decide what that snapshot is:

- **It holds the whole catalog**, not only the user's stocks, so a stock
  bought next week has something to be measured against. A stock that joins
  the catalog later is added as it stands.
- **It is replaced only when the user presses «Merk som sett».** Until then
  the card shows the net change since the snapshot, so nothing is lost by
  not opening the app for a month.
- **The first visit looks back** (`forsteBilde()`, changed the day after
  release). The first version took a snapshot and showed nothing, so the
  owner opened the app, saw no card and reported the feature missing. The
  first snapshot now has no ex-dates or payments and is dated
  `NYTT_FORSTE_DAGER` (14) back: the card shows payments from the last two
  weeks and every coming ex-date, but no rate changes, since we do not know
  what the rate was. Snapshots without `v: 2` are replaced the same way.
- **No stocks to follow shows nothing and saves nothing.** A stock with no
  row in the snapshot gives no line.

The rate line says «årsrate» and gives both numbers. It does not say the
company raised or cut: the number can also move because a rule in the data
job changed, as it did for three stocks on 9 November.

Several lines about one stock share a row. Tapping a row opens the modal.

### Dividends worked out by the app (`portefolje.js`)

The first version showed a card, «Utbytte du kan registrere», with a
«Registrer» button per payment. The owner asked what the point was, and the
honest answer was little: the broker reports dividends to Skatteetaten, and
asking the user to confirm what the app already knows is the wrong way round.
The card was removed the same day.

The app now works out what each holding received and uses it everywhere a
registered dividend was used: cost basis, «Utbytte mottatt», IRR, «Faktisk
avkastning» and the tax year. `beregnedeUtbytter()` is pure and tested.

- **The data.** `utbetalinger` in `aksjer.json` holds every payment for the
  last `UTBETALINGER_AR` (6) years as `[ex-date, amount]` pairs
  (`utbetalinger_med_dato()` in `fetch_stocks.py`), from the same series as
  the rest of the row, after the NewsWeb fill-ins and NOK corrections. About
  1 200 payments, 30–70 kB on a 1 MB file. Before the first data run with the
  field, `utbytte_12m_liste` is used.
- **Only stocks with a registered buy or sale.** Shares are the holding on the
  day before the ex-date. Without a buy date we do not know what the user
  owned, and nothing is worked out.
- **A registration of the user's own wins.** A dividend or capital
  transaction dated from five days before the ex-date to 45 days after
  covers the payment, never past the next one. That is how an amount after
  withholding tax is corrected.
- **Capital** is set on every payment the company's newest notice covers, from
  ten days before it (since 2026-12-24; before that only the last payment).
  Older payments count as dividend, and the tax card names the stocks where
  that may be wrong (`_kapitalUsikker()`).
- **Never stored.** `medBeregnetUtbytte()` / `hentTransaksjonerMedUtbytte()`
  add the rows at read time, marked `beregnet: true`. `beregnKostbasis()`
  without a `txMap` adds them for its ticker. Everything that writes still
  reads `hentTransaksjoner()`, so the rows cannot reach `pf_portefoljer`.
- **In the history** the rows read «beregnet», have no delete button, and a
  line under the list says how to correct one.

Checked in a browser at 390 px in both themes: a buy of 200 Solstad shares in
2024 and 100 more in June 2026 gives six payments with the right share count
for each, the tax year for 2026 includes them, and nothing reaches storage.

Tests: `portefolje.test.js` (+8), `ui.test.js` (+5) and
`TestUtbetalingerMedDato` (3).

## Catalog changes of 2026-11-14

From a 35-day scan by the maintenance agent, each item read in the notice:

- **ZAL out.** Last trading day 10 November, struck from 11 November
  (NewsWeb 682158). Yahoo still answered with a price of 100,0 on 12
  November, so the fetch would not have failed by itself, and the page would
  have stayed up. Kona BidCo held about 88 %, under the 90 % needed for
  compulsory acquisition, and none is announced. `/avnoteringer/` says that
  holders who did not sell still own unlisted shares.
- **NISB** gets `fusjon_overtar` (686188): Nidaros takes over Stadsbygd
  Sparebank, plan to be approved 15 December, completion planned 2 August
  2027. Today's holders end up with about 22 % of the ownership capital,
  because the grunnfond is converted into ECCs for a new foundation.
- **AKVA:** 92 % acceptance, minimum acceptance met, offer ends 20 November
  (685959). **SUBC:** Brazil's CADE approved (685620), and the sale of the
  heavy transport business triggers a EUR 105 million special dividend
  (685736). Register it in `saerutbytte` when it is paid.
- **NORAM in** (NorAm Drilling AS, Euronext Growth, Norway, monthly since
  2022) and **OTL in** (Odfjell Technology Ltd, Oslo Børs, Bermuda,
  `ask_egnet: false`). OTL has `frekvens: Kvartalsvis`: it skipped Q1 and Q2
  2026 to fund an acquisition and resumed with 1,52 kr for Q3 (685416), so
  the 12-month window holds two payments until March 2027 and the derived
  label would read «Halvårlig». NORAM's payments come from contributed surplus;
  `hent_kapitaltilbake()` decides from the notice whether that is paid-in
  capital.

Pages for NORAM and OTL appear with the next data run.

## DNB's currency is not trusted without the notice (2026-11-15)

A reader wrote on Facebook that DOF's dividend with ex-date 20 November is
USD 0,40, not the «0,40 kr» on `/utbyttekalender/`. Correct, and the error
reached further than the calendar:

- **DNB's calendar labels DOF's 0,40 as NOK**, and ENH's 0,03 as NOK too. The
  notices to Oslo Børs say USD 0,40 (686267) and USD 0,0342, about NOK 0,32
  (685738). The DNB step took the amounts as kroner and multiplied by the
  frequency. DOF showed 1,26 % against 10,9 % paid in the last 12 months,
  ENH 1,8 % against 17,9 %, from the data run of 12 November.
- **The NewsWeb step read USD correctly and changed nothing.** It overwrote
  the announced amount only when the notice gave kroner, so DNB's figure
  stood. A stated currency other than NOK never overruled it.
- **The paid-12m rule stood down** because an announced dividend was still to
  come (rule 5), so the rate stayed at DNB's figure.
- **`valider_data.py` reported both** from the first run (Sjekk 7: the annual
  rate is below one payment). It is a warning, and no one read the log. Same
  lesson as AFG and DOF's ticker: the alert worked, the follow-up did not.

`bruk_newsweb_belop()` now decides. A NOK amount in the notice is used. A
notice for the same ex-date without a NOK amount means DNB's amount is
unconfirmed: it is removed with the rate the DNB step set, and the paid-12m
rule can run. `_BLOKK_BELOP_RE` also reads «Dividend amount (per share):
NOK 0.50» (Vistin), which it missed, so Vistin keeps its correct figure.

Checked against DNB's 17 rows the same day: DOF and ENH lose DNB's amount;
KID, VAR, ATEA, OKEA and VISTIN are confirmed in kroner; ITERA has no notice
and keeps DNB's figure. DNB rows for STST, NORBT, NORAM, HSHP, BEWI and PUBLI
match no ticker in `DNB_NAVN` and are unused.

Tests: `TestNewswebBelopOverDnb` (5).

## `/utbyttekalender/` is a finished HTML table (2026-11-16)

Search Console, three months: «utbyttekalender 2026», «utbytte kalender 2026»
and «utbyttekalender» had about 3 050 impressions and 21 clicks. The page was
drawn by JavaScript from `aksjer.json`, so the HTML Google read said «Laster
kalender…» above an empty `<div>`.

**The data job writes the whole calendar.** `oppdater_utbyttekalender()`
fills two marker pairs in both `fetch_stocks.py` and `regenerer_sider.py`:

- `<!--KAL-HODE:START-->` in `<head>`: title, meta description, og/twitter
  and JSON-LD (WebPage and BreadcrumbList). The FAQPage block beside it is
  hand-written and must match the visible FAQ word for word.
- `<!--KAL:START-->` in `<main>`: the H1, one sentence on the ex-date, the
  ex-dates of the next seven days, and the table.

The page no longer carries `<!--AAR-SYNK-->`; the generator owns the year.

**What the table holds** (`kalender_rader()`, pure and tested):

- every payment in `utbetalinger` with an ex-date in the current year, and
  every coming `ex_dato`;
- upcoming rows first, earliest first, then passed rows, newest first. That
  is the order without JavaScript;
- the amount in the currency the company announced. A non-NOK amount is
  shown as it is («0,40 USD») from `annonsert_utland`, which
  `bruk_newsweb_belop()` now stores. It is never converted;
- status: «foreslått» while `ex_forbehold_gjelder()`, «betalt» once the
  payment date has passed, or when the ex-date is more than
  `KAL_BETALT_ETTER_DAGER` (31) days old with no payment date; otherwise
  «vedtatt»;
- every value as a `data-*` attribute on the row, for the script that sorts
  and filters.

**Title, meta and year.** `kalender_tittel()` is «Utbyttekalender 2026: ex-datoer,
beløp og siste kjøpsdag» (changed 2026-11-24, see «Search Console, 3 months»).
`kalender_meta()` carries no number that moves, only the year, and stays within
155 characters. `KALENDER_NESTE_AAR_FRA_MND` is now 12: «Utbyttekalender 2026 og 2027» from
1 December. The month overview keeps November (`EXMND_NESTE_AAR_FRA_MND`).

**Links.** Every stock page ends its dates section with «utbyttekalender
{år}», and the front page links with the same text. `index.html` carries
`<!--AAR-SYNK-->` so the year in that link follows.

Measured on 16.11.2026: 262 ex-dates in the data, 262 `<tr>` in the HTML,
all visible with JavaScript off at 390 and 1280 px.

Tests: `TestUtbyttekalenderTabell` (7) and `TestAarstallISider` (15 Nov,
5 Dec and 2 Jan).

### Search, sort and filters on top of the table (2026-11-16)

`assets/utbyttekalender.js` adds the controls to the table that is already
in the HTML. **It never builds, fetches or hides rows for Google.** With
JavaScript off, every row stays visible in the server order.

- **Controls.** The script fills `<div id="kal-kontroller" hidden>`, which
  the generator writes. It adds:
  - search that tolerates a missing æøå and small typos: «var energi»
    finds Vår Energi, «equnor» finds Equinor;
  - sorting from the column headers, with `aria-sort`;
  - period, upcoming or passed, sector, minimum yield, frequency and status;
  - «Bare mine aksjer», which reads `fav_aksjer`, the same key as the app;
  - the count «Viser X av Y».
- **Default view.** It shows upcoming ex-dates, earliest first. Rows with
  the same date keep the server order, which is largest market cap first.
- **Shareable filters.** They are written to the URL with `replaceState`,
  and the canonical stays the same.
- **Export.** Each row gets a .ics button. There is also .ics and CSV for
  the filtered view, with semicolons and a decimal comma.
- **Month view** is a grid built from the visible rows.
- **Phones.** Under 640 px the rows become cards in CSS, labelled through
  `td:nth-child(n)::before`, and the filter panel starts closed.
- **`/utbyttekalender/exday.ics`** is a calendar people can subscribe to.
  `lag_kalender_ics()` writes it in the same run as the table.
  - The UID is the ticker plus the ex-date, so a calendar updates the
    event when it changes.
  - A reminder fires at 09:00 the day before the last day to buy.
  - Lines are folded at 75 bytes.
  - The data job commits the file.
  - The JS copy (`kalIcs()`) and the feed must keep the same form.
- An amount in another currency stays in that currency in every export.
  A dividend that has not been approved says so.

Tests: `tests/utbyttekalender.test.js` (8) and
`TestUtbyttekalenderTabell.test_ics`.

### Last year stays in the calendar until May (2026-12-22)

On 1 January the table would have gone from 277 rows to 2 in both languages,
and the title would have lost 2026 while most searches still ask for it.

- `kalenderaar()` gives both years from December through May
  (`KALENDER_NESTE_AAR_FRA_MND`, `KALENDER_FJORAAR_TIL_MND`), so title, meta,
  H1 and link texts read «2026 og 2027» across the new year and change once,
  in June.
- The main table holds this year and every coming date, as before.
  `kalender_fjorrader()` gives last year's rows, and `lag_kalender_fjoraar()`
  writes them between `<!--KAL-FJOR:START-->` and `<!--KAL-FJOR:SLUTT-->` under
  the month overview, in a `<details>` that is still in the HTML. They carry no
  `data-*` attributes: `assets/utbyttekalender.js` reads only the main table.
- Shortcuts to the years stand under the lead only while last year is there.
- One URL for every year, by the owner's choice. No page per year.

Tests: `TestKalenderOverNyttaar` (3) and `TestKalenderEn` (+1).

### The year in a stock title follows the money (2026-12-22)

On 1 January about 230 titles in both languages would have said «utbytte 2027:
18,00 kr» about a dividend paid in 2026. `aar_i_tittel()` decides the year in
title and H1, also for `tittel_og_h1()` in `engelsk.py`:

- a coming ex-date gives its year (EQNR and HUNT read 2027 from 22 December);
- otherwise last year, while the rate rests on a payment from then and the
  company has not gone ex this year;
- a stock without a running dividend gets the current year; its title carries
  no amount.

Simulated on 2 January: 121 keep 2026, 34 say 2027 (two with an announced
ex-date, 32 without a rate). The titles then change one at a time as
companies announce. **For the title measurement in January:** EQNR and HUNT
changed on 22 December. Tests: `TestAarITittel` (4).

## Trust and consistency: one count, /metode/, /om/ and freshness (2026-11-18)

Google treats finance pages as YMYL. Search Console had indexed different
stock counts on different pages (155 on the front page, 162 on /aksjer/, 191
on /utforsk/ and /om/), /om/ called the site an «AI-drevet hobbyprosjekt»,
and nothing explained the method. Six changes:

- **One count.** `antall_i_katalog()` is the only source. The markers
  (`<!--N:aksjer-->`) and the /aksjer/ template read it. Where a marker cannot
  go (`<title>`, `<meta>`, JSON-LD), `oppdater_rundet_antall_i_sider()` sets
  «over N» / «mer enn N» to `rundet_antall()` (155 → 150, 150 → 140), in both
  scripts. `artikler/**` and `aksjer/**` are skipped. The old
  `oppdater_index_html_meta()` wrote an exact count into the same phrase on
  the front page and is gone. `sjekk_antall.py --streng` now also reads
  meta content, JSON-LD and the string constants in the Python templates,
  and runs in `tester.yml`, so a hand-typed count fails the build.
- **`/metode/`.** How the yield is chosen (the five rules in `hent_aksje()`
  and the label each one gives), what each source is used for, update times,
  the checks after each run and every week, how texts are made, known limits
  and the advice disclaimer. Keep it in step when a rule changes.
- **`/om/`** says the site is made by one private person. The owner chose
  not to publish a name or an e-mail address yet. Contact goes through
  Facebook only: the links to the GitHub repository were removed from `/om/`,
  `/en/about/`, `/avnoteringer/` and `robots.txt` on 2026-12-12, at the owner's
  request. Do not add the repository address to a published page. To add a name later, put it in «Hvem står bak» and add
  a `Person` as `founder` of the `Organization` in the page's JSON-LD.
  `sjekk_plassholdere.py --streng` runs in CI and fails while any
  `[STORE-BOKSTAVER]` placeholder remains in a published page. AI is
  described as a tool, with the checks, and the page links to /metode/.
- **Structured data.** `Organization` with `@id https://exday.no/#organisasjon`
  on the front page and /om/. `publishingPrinciples` points at /metode/.
- **Articles** carry a line at the bottom of `<header>`: «Fakta sist
  kontrollert {dato}» for the six rewritten under the facts-first brief, «Sist
  oppdatert {dato}» for the rest. The date is `dateModified`, and
  `TestArtikkelKontrollert` fails when they differ.
- **Freshness.**
  - Stock pages carry a hidden `#kurs-varsel` with the trading day of the
    price (`lag_kursvarsel()`, from `hentet`) and the exchange holidays.
    `assets/kursferskhet.js` shows it when the price is more than one
    trading day behind the reader's clock.
  - The price header «Kurs {dato}» now uses the same trading day. It showed
    the run date also for a reused row.
  - `scripts/sjekk_kursferskhet.py` runs as its own job (`kursferskhet`) in
    `update-og-deploy.yml`. It fails, red and with an `::error::`
    annotation, when `data/priser.json` is behind the current trading day.
    The one exception is the same day before 10.30. Holidays come from
    `borsfridager()`. Publishing does not wait for it.
- **Footer.** Om, Metode og datakilder, Personvern, Vilkår and FAQ on every
  page: the standard footer above, `STANDARD_FOOTER`, and 32 hand-written
  pages. `TestBunntekst` requires the first four.

Tests: `TestBunntekst` (3), `TestArtikkelKontrollert` (1), `TestKursvarsel`
(3), `test_sjekk_antall.py` (+5), `test_sjekk_kursferskhet.py` (8) and
`tests/kursferskhet.test.js` (4).

## Amount per share in the title, meta and H1 (2026-11-18)

Search Console: searches with a concrete amount click far better («paratus
energy utbytte» 12 %, «vår energi utbytte per aksje» 10 %) than «frontline
utbytte» at 1,1 % against «Frontline utbytte 2026 – yield 11,6 %».
`lag_aksje_tittel()`, `lag_aksje_meta()`, `lag_aksje_h1()` and
`lag_aksje_ingress()` in `fetch_stocks.py` now lead with the amount.
`utbytte_i_tittel()` decides which amount:

- **Ex-date known:** the amount announced for exactly that ex-date, from
  `annonsert_utbytte` (NOK) or `annonsert_utland` in the company's currency
  («0,40 USD per aksje», DOF). Title: «OKEA utbytte 2026: 2,00 kr per aksje –
  ex-dato 2. des».
- **No ex-date:** the annual rate, the figure the yield is built from, so the
  two cannot disagree. Never `siste_utbytte` (FRO: 33,13 against 52,27).
  «i året» is added for quarterly, half-yearly and monthly payers
  (`_flere_i_aaret()`), or «5,47 kr per aksje» reads as one payment.
- **None, so the old title:** an ex-date without an announced amount, a
  `hendelse` in `HENDELSE_UTEN_MAL`, a part-year annual rate, or no rate.
  37 of 155 on the first run.
- **Proposed dividends say «foreslått»** in the title, meta and lead.

**Length.** «| exday.no» goes first. A yield tail goes at 60 characters
(`TITTEL_MAKS`), an ex-date only at 70 (`TITTEL_TAK`), since Google cuts
from the end and the ticker is the least useful part. The amount is never
dropped, so long company names stay over 60: 29 of 155.
`python scripts/sjekk_titler.py` lists those and every stock without an
amount, with the reason.

The H1 was «{ticker} – {navn}». It is now the title's claim, and the full
name and ticker moved into the line under it. The lead paragraph states the
last day to buy (`forrige_borsdag()`), the payment date, the currency and,
for a payer more often than yearly, the annual rate beside the per-payment
amount. URLs and canonical are unchanged.

Tests: `TestBelopITittel` (11).

## An additional dividend that is policy — `tillegg_er_ordinaert` (2026-11-21)

WWI and WWIB showed 12,00 kr (1,3 %) against 28,50 paid in the last 12
months, and AFG 6,50 against 11,00. Their dividend policy splits the year's
dividend into a spring payment and an «additional dividend»
(«tilleggsutbytte») in the autumn, decided by the board under an AGM
authorisation. `_EKSTRA_RE` read the word as a one-off without an amount, so
the paid-12m rule stood down and the page fell back to last year's total.

- `tillegg_er_ordinaert: true` in `tickers.json` (WWI, WWIB, AFG, AKER).
  `_uten_tillegg()` strips «additional / supplemental / tillegg(s) dividend»
  before `ekstraordinaere_i_vindu()` looks. «Special» and «extraordinary»
  still count. Set it only when the company's own policy describes two
  payments; KOG is the opposite case.
- **Simulated:** WWI and WWIB 28,50 kr (3,1 %), AFG 11,00 kr (5,6 %), all
  «siste 12 mnd». AKER is unchanged at 58,00.

**A filled payment could fall out again.** Yahoo lacks Wilhelmsen's 8,00 kr
from 12.11.2025 (NewsWeb 659390). It was filled for a year, then lost: the
issuer list is capped by count, not time, and for WWI reached back to
28.11.2025. 2025 read 12 kr against 20, and the 5-year average fell with it.

- `FORRIGE_SUPPLERT`: `main()` loads `utbytte_supplert` from the previous
  `aksjer.json`, and `hent_aksje()` offers those payments again with the same
  guards. If Yahoo gains the payment, the date tolerance drops it.
- `utbetalinger_fra_melding` in `tickers.json` registers a payment that was
  already lost, with ex-date, NOK amount and the notice id. WWI and WWIB carry
  659390. Add one only from the ex-day notice.
- Looking up every year with fewer payments than the frequency was measured
  (29 period queries for 14 stocks, 62 without a frequency) and not built.

Tests: `TestTilleggErOrdinaert` (5).

## Quarterly report summaries (2026-11-21)

Readers want four things from a quarterly report: is it going well, what is
the dividend, when does it come, and what is the dividend plan. The rapport
agent (`.claude/agents/rapport.md`) writes that summary from the company's
own notice on NewsWeb, and the data job turns it into pages.

**Files and pages.**

- `data/rapporter/{TICKER}.json` holds the summaries, newest first. Written
  only through the gate, never by hand. B-shares have none; they show the
  A-share's (`rapporter_for()`).
- `/aksjer/{TICKER}/rapporter/` (`generer_rapportsider()`) has every summary
  for the company. **One page per company, not per report**: hundreds of
  thin pages is the pattern under «Breaking the template». Each report has an
  anchor (`#2026-q3`) for sharing.
- The stock page gets a «Siste kvartalsrapport» box (`lag_rapport_boks()`)
  only when a summary exists, and `/rapportkalender/` lists the newest under
  «Nylig framlagt» (`lag_nylig_framlagt()`). That section was removed in
  September because its links came from the polluted `hendelser.json`; these
  come from summaries of reports that were actually published.
- **«Rapporter» is a tab in the stock page menu** (`lag_aksje_faner()`),
  shown only when a summary exists. The report page carries the same menu,
  with the other tabs linking back to `/aksjer/{TICKER}/#…`. Five tabs fit
  from 360 px because `.ak-tabnav a` is tighter under 30rem.
- The tiles at the top of the report page show only figures that change
  rarely: next ex-date, announced amount, annual rate. Yield and price are left
  out so the sitemap lastmod moves when something happens.
- A summary is fixed text about a dated report. It never carries yield or
  price, and always names its period and date. That is how it stays within
  «Never freeze live numbers into stored prose».

**The gate, `scripts/kvartalsrapport.py`.**

- `--kilde TICKER` writes the notice and the first 15 pages of the PDF report
  (`pdftotext -layout`) to one text file. The header names the message ids.
- `--skriv TICKER fil.json kilde.txt` saves only when every number in the
  text and the table is in that file. Years, dates and «3. kvartal» are
  exempt. Rounding is accepted; millions written as billions only with «mrd.»
  after the number, and the reverse with «mill.».
- **A percentage must be on a line about percent.** Otherwise «6,50 %» found
  DNB's earnings per share.
- **Both numbers in a table row must be in the same row of the source**,
  either on one line or directly above each other in the same column (Vår
  Energi's key-figure tiles). This catches a value taken from the wrong row.
- **Three digits after a separator is a thousands separator** («9,844»,
  «1.125 millioner»), except after a leading 0 or on a per-share line.
  Reading it both ways made every thousand in an English table a small
  decimal too, and «10,7» without a unit matched «10,684».
- Language: SKRIVESTIL.md with no dash at all; advice words stop the save;
  evaluative words («sterk», «svak», «rekord») give a warning to attribute.

**The dividend per share comes first.** Vår Energi's Q3 2026 report gave
only «USD 400 million», and the first summary said «øker utbyttet til 400
millioner dollar». Per share it was 1,368 kr against 1,355: the total rose
because it also covers the shares going to BlueNord's owners. `--kilde` now
adds the «Key information» dividend notice from the report day and the one
before it (`utbyttemeldinger()`), and the agent leads with the amount per
share. Where the report and the notice differ (the report said payment «in
December», the notice 25 November), the notice wins.

`utbyttemeldinger()` was widened after the batch of 21.11.2026, where three
notices had to be added by hand. It now takes every dividend notice in the
window, not one per day, so Gjensidige's special dividend on the same day as
the ordinary one comes along, and it drops a Norwegian copy only when the day
has an English one (Equinor). It reads Mowi's «Quarterly dividend». And when
the previous notice was a one-off, it also takes the ordinary one before it
(Frontline's Q2 dividend behind the special after the VLCC sale). The lessons
from that batch are written into the agents: the rapport agent compares
frequency, policy wording and amount per share with the stock page; the
fikser knows the KOG traps; the company-text agent keeps the company's own
qualifier («minst», «rundt», «approximately»).

**What the gate does not catch.** It checks that a number is in the source,
not that it is the right number. Measured on the three Q3 sources: a random
one-decimal number is found somewhere in 11–24 % of tries, and a copy error
one step off (9,9 for 9,8) in 30–50 %. Two-decimal numbers and table pairs
are much safer. So the agent reads every number against the source once more,
and the PR is not merged by the agent.

**The queue.** `kvartalsrapport.py --ko` asks NewsWeb per issuer.
`vedlikehold.py` lists reports from the week's exchange-wide messages
without a summary («Kvartalsrapporter uten oppsummering»), and the weekly
report puts them under «Krever handling». The owner says «go» in a session.
A report title is recognised by a period word and a result word
(`er_rapporttittel()`), with notices of upcoming reports, trading updates and
invitations excluded. DNB («Solid results across operations in the Nordics»)
and Vår Energi have no period in the title, so the report-date links in
`hendelser.json` are used as well.

**Those links can point at the wrong message from the same day** (queue of
21.11.2026): Mowi's and TGS' «Quarterly dividend», a reminder, an invitation,
Grameenphone's report under Telenor and Fremtind's under MING and NONG.
`aldri_rapport()` applies to them as well, and `annet_selskaps_rapport()`
drops a title whose prefix names another company (a prefix with a digit, a
period word or «PRESS RELEASE» is never read as a name). The queue went from
121 to 113, and only the eight wrong rows left. A company whose report title
has neither period nor result word (Telenor, Mowi) then drops out of the
queue: run `--kilde TICKER --melding ID` for it.

`kodeendring.yml` starts the data job when `data/rapporter/` changes, so a
merged summary is live within the hour. `tester.yml` runs
`kvartalsrapport.py --sjekk --streng` (form and language, no network).

Tests: `scripts/test_kvartalsrapport.py`.

## From the report summaries of 2026-11-22

The rapport agents reported six findings on stock pages while summarising
the third quarter. Each was checked against the notices first. Five were
faults; HSHP was not.

**MEDI went from annual to quarterly.** An EGM on 5 October authorised
quarterly dividends, and NOK 2,50 went ex on 27 October (684699). The page
said «Halvårlig» and 10,50 kr «siste 12 mnd», last year's annual 8,00 plus the
first quarter. `frekvens: Kvartalsvis` alone gave 6,00 kr (1,88 %): the 50 %
guard picks last year's total, and the paid-12m rule needs four payments.
`frekvens_fra` in `tickers.json` (`{"dato", "melding"}`, from the company's
notice) makes `bruk_frekvens_fra()` take the payments since that date,
scaled to a year, while the window still holds older ones. It stops by
itself after that. MEDI: 10,00 kr (3,13 %) «annualisert».

**OKEA resumes quarterly dividends:** NOK 2,00 ex 2 December, and «at least
NOK 1.00 per share» each quarter through 2027 (685403, 685404). As
«Kvartalsvis» the DNB step would have shown 2,00 × 4 = 8,00 kr, 17,4 %. The
DNB step no longer multiplies when the stock has paid nothing in the last
12 months, since there is no rhythm to multiply by. The rate stays 2,00 kr
(4,34 %), labelled «kunngjort utbetaling» (`merk_kunngjort_rate()`,
`arsrateMerke()`), and «siste 12 mnd» after the ex-date
(`merk_rate_lik_betalt()`: a sub-annual rate equal to a part-year window).
That second label also corrects IWS, whose 5,00 kr is three payments, not
an annualised figure. The company text no longer says no dividend was
proposed for 2026.

**AKAST.** Three faults on one page:

- **The rate.** It showed 0,75 kr (2025) against 4,90 paid. Akastor
  returns capital as it sells holdings (Q3 report 686167), so `frekvens` is
  «Uregelmessig», and an irregular payer's rate is what it paid.
- **The February payment.** «Extraordinary cash dividend: 0.4 per share»
  (665497) has no «amount» label, so `_BLOKK_BELOP_RE` missed it. The rule
  then stood down on an unquantified one-off. The regex now reads that
  label too. `fyll_total_fra_serie()` treats a NOK one-off equal to Yahoo's
  payment on that ex-date as the whole payment. A dollar amount, or a part
  of a payment, still gets no total.
- **Paid-in capital.** «Declaration of cash dividend» matched no title in
  `_KAPITAL_TITTEL`, so the notices saying «repayment of paid-in capital»
  were never read.

AKAST now shows 4,50 kr, 48,86 %, «siste 12 mnd, uten engangsutbytte», and
`kapital_tilbake` 1.0.

**SOFF's special dividend was only in the presentation.** Of USD 0,30 ex
6 November, 0,12 was extraordinary after the sale of Normand Tonjer (slides 6
and 9 attached to 685540). The dividend notice (685547) does not say so.
`saerutbytte` in `tickers.json` now counts as a quantified one-off in the
paid-12m step (`saerutbytte_i_vindu()`, `med_saerutbytte()`), and it replaces
any NewsWeb finding for the same ex-date. The SOFF entry is 1,1073 kr: 0,12
of 0,30 times the company's own NOK amount, 2,76834 (685858). The step also
asks NewsWeb when such an entry is in the window. SOFF went from 5,63 kr
(8,66 %) to 4,52 kr (6,95 %).

**HUNT's 5-year average was 115,86 %.** 2021–2023 hold 26,52, 26,52 and
40,85 kr after the 1:20 reverse split in 2023, against a price of 16,26.
Hunter sold its VLCCs in 2021 and 2022 and paid out capital in those years.

- **Why `saerutbytte` does not fit.** The notices call them share premium
  reductions (2021), excess capital from the vessel sales (2022, 569215) and
  paid-in capital. Only one is an «extraordinary dividend» (2023), and that
  word is the legal form for a dividend approved at an EGM. The same 1,80
  was first published as «ordinary» (580369, amended in 580428).
  Registering it alone would make the other years look ordinary.
- **The fix.** `utbytte_perioder()` / `utbyttePerioder()` give no yield for
  an average when one of its years is above 2× today's price, the share-base
  limit of Sjekk 6. HUNT and 2020 Bulkers now show «—».
- **Left open.** HUNT's rate, 0,30 kr against 4,03 paid, is the owner's
  call. Its 2026 dividends are «extraordinary» in the same legal sense, from
  quarterly free cash flow and approved by an EGM. The Q4 2025 dividend was
  paid in two parts, so the window holds five payments. Settled the same day,
  see «From the report summaries of 2026-11-22, third batch».

**HSHP is unchanged.** The September notice (683670) pays «from the
Company's Contributed Surplus account», a Bermuda accounting term. It does
not say repayment of paid-in capital.

Dry runs:

- The paid-12m step over all rows moves MEDI, OKEA (label), AKAST and IWS
  (label).
- The full pipeline for the six moves MEDI, AKAST and SOFF as above.
- The title change moves only AKAST's `kapital_tilbake`.
- The amount regex reads one more of 849 dividend notices since August 2025
  (AKAST 665497) and moves no ex-date or announced amount.
- The DNB change touches only OKEA. It is the only stock DNB's calendar
  matched on 22.11 with no payment in the last 12 months.
- The average rule moves only HUNT and 2020 Bulkers.

Tests: `TestRapportbunken2211` (18) and `ui.test.js` (+2).

## From the report summaries of 2026-11-22, second batch

Three more findings from the rapport agents, checked against the notices
first. All three were faults.

**ARCH showed 2,48 kr a year (14,85 %) after the company paused its
distributions.** Archer's Q3 report of 21 October says it «will temporarily
pause its shareholder distributions» and that the board revisits the program
early 2027 (684465). The page still read «Kvartalsvis», 2,48 kr «siste fire
utbetalinger» and a «Passer for» goal about four payments a year. The rate
came from the payment round, which keeps a payment for 45 days after its
anniversary (Nov 2025 stayed until 21 December), and `utbytte_stoppet()` waits
456 days. A rule built on dates cannot see a pause that is announced.

- **A new `hendelse` type, `utbytte_pause`**, in `tickers.json` for ARCH
  (684465, 21.10.2026). `bruk_utbytte_pause()` sets the rate to 0
  (`arsrate_kilde: "pause"`, card label «utdelinger på pause») while no
  payment has an ex-date after the notice and no future ex-date is announced
  (`pause_opphevet()`). The type is in `HENDELSE_UTEN_MAL`: no goals, out of the
  rankings. `sett_hendelse()` drops the entry by itself once the pause is over,
  so a company that resumes is not left with a box saying otherwise. «Betalt
  siste 12 mnd» and the history table stay as they are, because they are facts.
- **The tax box was missing too.** The three notices are titled «distribution
  of shareholder return» and say «in the form of return of capital … from the
  Contributed Surplus account which consists of previously paid in share
  premium». Neither `_KAPITAL_TITTEL` nor `_KAPITAL_RE` matched, so the FAQ
  taxed it as a dividend. Both are widened (`return of capital` alone counts;
  `Contributed Surplus` alone still does not, see HSHP). Dry run over all 155
  issuers against NewsWeb: only ARCH moves (11 → 12 with `kapital_tilbake`).
  While paused the note says «var den siste utbetalingen», not «betaler ut».
- The FAQ answer on frequency says the payments are paused. The company text
  was written for the pause and no longer says «utdelingene kommer hvert
  kvartal». **When the pause ends, remove the `hendelse` and update the
  text.** The rate rule releases by itself on the first new ex-date.

**VISTIN showed 0,50 kr and 2,63 % when 1,00 kr was paid and 1,50 kr is the
year.** The February notice (665600) planned «up to NOK 1.50» for 2025, «partly
with NOK 1 in May and up to NOK 0.50 in November», and the October notice
(685078) announces the 0,50 as an «additional ordinary cash dividend», ex 24
November. The DNB step multiplies the announced amount by the frequency, one for
an annual payer, so the second part of the year became the whole rate.
`delt_arsutbytte()` (called from `dnb_arsrate()`) now adds what was paid
less than 320 days before the announced ex-date (`365 - RUNDE_SLINGRING_DAGER`,
the same slack as the payment round) to the announced amount: 1,00 + 0,50 =
1,50 kr (7,89 %), labelled «betalt og kunngjort» (`merk_betalt_og_kunngjort()`,
`arsrateMerke()`). It is exactly what the twelve-month window will hold on the
ex-date, after which the paid-12m rule takes over.

- **Narrow on purpose.** Only a derived «Årlig»; a `frekvens` set by hand
  (KOG, NORBT, SB68, SOAG, whose autumn payment is a supplement) is left alone,
  and an announcement the company calls extraordinary is still not used.
  Across the 6 rows with an announced dividend today only VISTIN moves.
- **«Additional ordinary» is not a one-off.** `_EKSTRA_RE` does not match it
  (a word sits between «additional» and «dividend»), so VISTIN needs no
  `tillegg_er_ordinaert`, and `ekstraordinaere_i_vindu()` returns nothing on the
  live notices. After 24 November the window holds two payments, the derived
  label turns «Halvårlig» and the paid-12m rule gives 1,50 kr.
- **Left to the owner:** `frekvens`. The history is three payments in 2024, one
  in 2025 and two in 2026, so neither «Årlig» (the page says «én gang i året»
  while two are paid) nor «Halvårlig» is more right than the other.

**TINDE's company text said «minst sju tideler».** The Q3 report (686398) says
the bank targets a cash dividend «mellom 70-100 prosent av
egenkapitalbeviseiernes andel av nettoresultatet» and that the board reviews
the policy against capital targets, risk profile and growth ambition. The
sentence was replaced and the rest of the text kept. `valider_innledning.py`
rejects «100 prosent» as a drifting number, so the range is written «mellom sju
tideler og hele».

Tests: `TestRapportbunken2211Del2` (17), `ui.test.js` (+3). The tests for
`_KAPITAL_TITTEL` and the DNB step in `TestRapportbunken2211` read
`dnb_arsrate()` now, since the multiplication moved out of `main()`.

## From the report summaries of 2026-11-22, third batch

Five findings, each checked against the notices first. The paid-12m step
was simulated against all rows with the same NewsWeb messages, old rule
against new. Four stocks moved: BOR, HUNT, HSPG and AKAST (ranking only).

**BOR showed 0,80 kr (5,32 %) as its running rate.** That was the ordinary
dividend for 2024, paid in May 2025. The window holds 0,50 kr in March 2026,
an «additional dividend» for 2024 (666876), and 1,50 kr in November 2026,
which the Q3 report calls an «extraordinary dividend» (685169). The general
meeting voted no ordinary dividend for 2025.

- **Amounts in prose.** `_ekstra_belop_i_prosa()` reads «an extraordinary
  dividend of NOK 1.50 per share». A notice with one amount block now counts
  as wholly one-off when its text names that amount. A report or press
  release without an ex-date takes the ex-date of a «Key information» notice
  within `EKSTRA_PROSA_DAGER` (7) that has the same amount. Duplicates are
  counted once.
- **Nothing but one-offs.** When every payment in the round is a quantified
  one-off and no other payment is announced, `bare_engangsutbytte()` sets the
  rate to 0. `arsrate_kilde` is `kun_engangs` and the card reads «bare
  engangsutbytte siste 12 mnd» (`arsrateMerke()` in `ui.js`). The FAQ says
  the company paid no ordinary dividend, and the payout answer is left out.
- The other reading is that 1,50 kr is the dividend for 2025, paid late.
  The company's own word is «extraordinary», so the site follows it.

**BEWI's 0 is right, and was about to go wrong.** The 1,15 kr with ex-date
2 December is a *proposed extraordinary* dividend, subject to an EGM on
1 December (685533, 685546). Until then the restore step for unapproved
dividends holds the rate. After approval, the DNB step would have shown
1,15 kr (6,4 %) as the annual rate: the only notice that says
«extraordinary» is the press release, and it has no ex-date. With the
prose rule it does, so `annonsert_er_ekstraordinaer()` stops the DNB step.
After the ex-date the rate is 0 with the label above. The paid-12m step now
asks NewsWeb for every irregular payer with payments in the window (one more
stock today, HUNT). The page already showed «foreslått 1,15 kr per aksje» in
the title, H1, lead and dates.

**HUNT showed 0,30 kr (1,85 %) against 4,03 kr paid.** The 2026 dividends
are «extraordinary» in the legal sense: each is proposed after a quarterly
report and approved by an EGM (674687, 680928). The board says all excess
cash goes back to shareholders (666896), so these are the running
distribution.

- `ekstraordinaert_er_ordinaert: true` in `tickers.json`, the same idea as
  `tillegg_er_ordinaert`. `_uten_tillegg()` strips «extraordinary dividend»
  for those tickers, and «special» still counts.
- `frekvens: Uregelmessig`. The board decides each payment on its own, the
  Q4 2025 dividend came in two parts, and nothing was paid in 2024. An
  irregular payer's rate is what it paid, so the five payments in the window
  need no new counting rule.
- `bor_hente_utbyttesplitt()` skips these tickers, so the page carries no box
  saying the yield holds a one-off.
- New rate: 4,03 kr, 24,78 %, «siste 12 mnd». HUNT now tops Shipping.

**AKAST topped the rankings at 48,86 %.** Akastor pays out as it sells
holdings (Q3 report 686167: «supported by cash proceeds … from NES Fircroft
and the sale of Skandi Peregrino»). `utenfor_rangering` in `tickers.json`
(`{"grunn": "salgsproveny", "melding": "686167"}`) takes a stock out of
`i_rangering()` / `iRangering()`. That covers the toplists, «Høyeste yield»,
the sector average and `sektor_topp()`. The page and the full lists keep the
number, and the sector table marks it «utdeling fra salg»
(`rangering_merke()`). `sett_utenfor_rangering()` runs in both scripts.
Energitjenester's highest yield goes from 48,9 % to 17,8 %.

**HSPG showed 5,00 kr (4,0 %).** The Q3 report (685441, 3 November) says
«Det forventes et svakt resultat for året som helhet, og ingen utbetaling av
utbytte», as the Q2 report did. A `hendelse` of type `utbytte_pause` sets the
rate to 0. The company text already said the bank did not expect a dividend
for 2026, so it is unchanged.

**NORBT's funn changed and its rate did not.** Its «additional cash dividend
of NOK 2.00» (686282) now has an amount, but the stock is a hand-set
«Årlig» with two payments, so the step's gate does not open. It stays at
5,00 kr.

Tests: `TestFikser2211` (13) and `ui.test.js` (+1).

## From the BWLPG report of 2026-11-24

BW LPG announced its third-quarter dividend on 24 November (NewsWeb 687253):
US$1.30 per share, NOK 12,7189 for shares registered with Euronext VPS, ex-date
3 December. The page had the right ex-date and payment date but no announced
amount, so the title, lead and `/utbyttekalender/` lacked it.

- **Cause.** The notice has no «Dividend amount:» line. It says «The Board has
  approved a dividend of US$1.30 per share» and «dividend per share is
  NOK12.7189», and `_parse_utbetalinger()` gave the dates with `belop: None`.
  All five BW LPG notices since December 2025 (661022, 667317, 675125, 681100,
  687253) have that shape.
- **The parser.** `_prosa_belop()` reads two forms and nothing else:
  «approved|declared [a|an] [cash|quarterly|interim|ordinary] dividend of CUR N
  per share» and «dividend per share is|will be CUR N». The currency may be
  glued to the number («NOK12.7189») or written «US$». The number is never cut
  («1,300.50» is refused, not read as 1,30), a trailing comma is punctuation,
  and a size suffix (`USD 100m`) is the total, not per share. It returns None
  when the notice is ambiguous: two different amounts in one currency, two
  foreign currencies, a negated phrase, a notice with more than one payment
  block, one that has a «Dividend amount:» line (that line wins), or one that
  itself mentions an extraordinary, special or one-off dividend. The last
  guard is for Frontline 682180, whose special dividend of $0.80 sits beside
  «the previously declared dividend of $2.61 per share». A proposal («proposes»,
  «recommend») is not read.
- **Two amounts.** The kroner amount is the main one, since VPS is Oslo Børs.
  The other currency goes in `belop_utland` / `valuta_utland`, and
  `bruk_newsweb_belop()` stores it as `annonsert_utland` beside
  `annonsert_utbytte`. Dollars are never converted. `utbytte_i_tittel()` and
  `kalender_rader()` already take kroner first, so the title and H1 read «BW LPG
  utbytte 2026: 12,72 kr per aksje» (the title adds the ex-date and the
  ticker) and the calendar «12,7189 NOK». The dollar amount is in the data
  and shown nowhere.
- **Rule 5 would have moved the rate.** Once `annonsert_utbytte` was set,
  `betalt_kan_bli_arsrate()` stood down («an announced, approved dividend is
  fresher than the window») and BW LPG fell back to Yahoo's estimate: in an
  emulation of the step, 12,00 kr (5,48 %) instead of 24,99 kr (11,42 %,
  «siste 12 mnd»). The rule assumes the DNB step has turned the announcement
  into a rate, and it does that only for an amount declared in NOK. It now
  stands down only when `annonsert_utland` does not carry the same ex-date as
  `annonsert_ex`. No row had both before, so no other stock is covered by the
  exception. It also corrects a DNB row that labelled USD 1,30 as kroner: the
  notice's kroner amount replaces it, and the paid sum replaces the rate.
- **Simulated 24.11.2026** with old and new code on 850 dividend and
  distribution notices from all 155 issuers since 1 August 2025. Five notices
  change, all BW LPG (the NOK/USD ratios are 9,25 to 10,12). Per stock on the
  day and weekly back to September 2025, only BWLPG moves, in the days before
  each of its five ex-dates. `ekstraordinaere_i_vindu()`,
  `annonsert_er_ekstraordinaer()` and rule 5 give the same answer for all 155
  rows. In a regenerated copy only the BWLPG pages, the report page, the
  calendar and the `.ics` feed differ.
- **Not read, on purpose.** «Dividend amount: US$0.20 per share» (HSHP, the
  `US$` form of the labelled line), «Dividend amount per share: NOK 5.00»
  (AKSO), the amount in proposals («proposes a dividend of NOK 2.15 per
  share»: DNB, VEI, GENT, TOM) and TGS's «NOK equivalent of USD 0.155».

Tests: `TestBwlpgProsabelop` (22).

## MPCC writes the year with two digits (2026-11-24)

Found the evening before MPC Container Ships' third-quarter report, when
checking that its dividend notice would be read. The notices say
«Ex-date: 21.09.26», «Last day including right: 18.09.26» and «Payment date:
28.09.26 (on or about)». `_DATO_NUM` accepted only four digits for the year, so
`_parse_ex_dato()` and `_parse_utbetalinger()` returned nothing for all MPCC
notices: no ex-date, no last day to buy, no payment date and no announced amount
from NewsWeb. The page, the calendar and «Denne uka» would have lacked all four
on the day the dividend was declared.

- `_DATO_NUM` now takes `\d{4}` first, then `\d{2}`, and `(?!\d)` stops «21.09.202»
  from being read as 2020. `_dato_fra_treff()` makes «26» into 2026. The same
  pattern serves the ex-date, payment date, date of approval and the
  «ex dividend today» notice.
- **Simulated against the whole catalog:** 155 issuers, 702 dividend and
  distribution notices, old code against new. Two notices change, both MPCC
  (680785 and 674531, ex 21.09 and 19.06). No other stock moves.
- MPCC declares in dollars and pays in kroner, so the notice carries no NOK
  amount. `bruk_newsweb_belop()` handles that as it does for DOF and ENH: the
  dollar amount goes to `annonsert_utland` and is never converted.

The lesson is the same as for «Parser traps» under the ex-dates section: a notice
format nobody has seen gives an empty answer, not an error. A stock whose
`ex_dato` stays empty beside notices in the list is worth a look.

Tests: `TestToSifferAar` (6, three of them fail on the old code).

## Three findings from the report batches (2026-11-24)

The rapport agents flagged these while summarising the third quarter. Each was
checked against the notice first, and each rule change was simulated against the
whole catalog.

- **BlueNord kept a 35,62 % rate.** The Q3 report (684964) says «BlueNord may not
  declare and distribute any further dividends prior to the Effective Date», and
  the page still showed 180,58 kr a year from the last four payments. A stock has
  one `hendelse`, and a separate pause event would have removed the merger box.
  `bruk_utbytte_pause()` therefore also takes a hendelse of another type with
  `"ingen_utbytte": true` in `tickers.json` (BNOR, type `fusjon`, dated 24.08).
  The rate is 0 with `arsrate_kilde: "pause"` until a payment or an announced
  ex-date after that date lifts it, as for ARCH and HSPG. The FAQ says the
  company «har sagt at selskapet ikke vedtar flere utbytter før fusjonen er
  gjennomført», not «satt på pause (24. aug)», since the date is the merger
  vote. Simulated over all rows: only BNOR moves (180,58 → 0).
- **AKVA's event text was out of date.** It said 92 % and that the acceptance
  period ran to 20 November. Notice 687133 (23.11) says about 98,82 %, the period
  expired 20 November, Norwegian clearance came 13 November, and only the British
  foreign investment clearance is outstanding. Settlement follows within ten
  business days of the settlement notice. The text, date and notice id were
  replaced; the type stays `oppkjop`.
- **NorAm's monthly notice was never read.** The distribution is announced in
  «Monthly rig update and key information for November 2026» (686141), with
  amount, ex-date and payment date in a «Key information» block eight days before
  the ex-date. The title has neither «dividend» nor «distribution», so only the
  ex-day notice («Ex cash distribution USD 0.045 today», no NOK amount) was read,
  and the page had no announced ex-date until the day itself. `_UTBYTTE_TITTEL_RE`
  and the report queue's `_UTBYTTEMELDING` now take that title shape. Over 10 785
  titles from all 155 issuers, only three are new hits, all NorAm's.
  `kapital_tilbake` stays null: «previously paid in share premium» from the
  Contributed Surplus account is not «repayment of paid-in capital» in the
  notice's own words (the HSPG rule). Whether it is that for tax is the owner's
  call.

Open from the same batch, not changed: CMB.TECH's 0,44 of 0,65 USD from the
share premium account and its «Kvartalsvis» label (ex-dates 97, 98, 49, 135 and
54 days apart), STST's NOK amount (1,30896 in notice 687176 against Yahoo's
1,3216), and BEWI's «uregelmessig» breaking mid-word at 390 px on the report
page.

Tests: `TestRapportbunken2211Del2` (+5), `TestNoramMaanedsmelding` (4) and
`TestAkvaHendelse` (1).

## BW Offshore's «Dividend information» was never read (2026-11-25)

Found the day after the MPCC fix, when BW Offshore's third-quarter notice
(687343, 25.11) did not reach the page. `hent_newsweb_ex_dato()` opened only
notices with «key information» in the title, and BW Offshore calls its notice
«BW Offshore: Dividend information». `_parse_utbetalinger()` reads the notice
fine (ex 30 November, payment about 9 December, USD 0,0625), so the parser was
never the fault: the title filter kept the notice from reaching it. The page
showed the annual rate in its title and no announced ex-date.

- `_EX_DATO_MELDING_RE` (`key information|dividend information`) replaces the
  literal test. «Ex dividend today» and other titles are still skipped here,
  since they carry no «Ex-date:» block.
- **Simulated** over all 155 issuers, old lookup against new, with today's date
  fixed: only BWO moves (no date → 30.11.2026).
- Not widened: `_KAPITAL_TITTEL` and the report queue's `_UTBYTTEMELDING` still
  need «key information». BW Offshore pays an ordinary dividend, so no
  paid-in-capital note is lost. A shape that stays unread is found by the same
  signal as MPCC: a stock with notices in the list and an empty `ex_dato`.

Tests: `TestHentNewswebExDato` (+2).

## Search Console, 3 months, and the SERP (2026-11-24)

The owner exported Search Console (24 August to 22 November) and sent
screenshots of the mobile results for «utbyttekalender 2026» and «telenor
utbytte». The first reading, from the eight biggest queries alone, was wrong
(0,5 % click rate, «page 2»). The whole picture:

- **Totals:** 1 363 clicks, 88 380 impressions, 1,54 % click rate, average
  position 9,6 (Norway, 1 291 of the clicks). Last 28 days against the 28
  before: clicks +23 %, impressions +44 %, click rate 1,63 → 1,39 %. Weekly
  impressions went from 4 862 (week of 7 September) to 12 124 (16 November).
- **Stock pages carry the site:** 161 pages, 1 030 of 1 365 clicks (75 %), average
  position 7,5. The export lists 1 000 queries covering 398 clicks; the rest is
  a tail of queries too rare to show.
- **Weak spots:** the calendar (85 clicks, 5 897 impressions, position 12,6), the
  front page (111 clicks, 9 278 impressions, position 13,0), the toplist
  `/aksjer/hoyest-utbytte/` (position 49), `/aksjer/` (35,7), articles (29 URLs,
  41 clicks, position 22,5) and the report pages (3 impressions; 93 are in the
  sitemap, Google has hardly seen them).
- **Do not move «norske utbytteaksjer» to `/aksjer/`.** The front page ranks
  13,0 on those queries and `/aksjer/` 35,7. A swap puts the weaker page first.

**What the mobile results show.** On «utbyttekalender 2026» exday.no is the sixth
or seventh organic result, below DNB (twice), utbyttekalender.no, Nordnet, a
block of sponsored searches and Finrange. On «telenor utbytte» it is about the
tenth item: an AI overview, Telenor's own page, «Mer å spørre om», DNB, a finance
widget, E24, «Andre har søkt etter», Nordnet, NewsWeb and TradeDesk come first.
Google's «position 7» is the item count, and on a phone that is several screens
down, which explains a click rate near 1 %.

**Two findings, one acted on.**

- **The calendar snippet had a date that had passed.** The description read
  «9 ex-datoer de neste 30 dagene – neste: Höegh Autoliners 23. nov.» on
  24 November. Google refreshes snippets slowly, so a moving fact is wrong for
  days. The description is now stable, and `test_meta_har_ingen_tall_som_flytter_seg`
  fails if a number other than the year comes back. Same rule as the
  `/rapportkalender/` meta. Measure on that one URL: Search Console, Pages,
  `/utbyttekalender/`, 28 days against the 28 before.
- **Held until 16 December: the stock title shows the annual rate where
  searchers see the last payment.** Telenor's title says «9,70 kr per aksje i
  året» (paid in the last 12 months), while NewsWeb, DNB, TradeDesk and the AI
  overview all say 4,70 (the last payment, ex 15 October). Adding «siste
  4,70 kr» when no ex-date is announced is a template change on 155 pages, and
  it would confound the measurement of the 18 November title change. Decide
  after the Pages export of 16 December.

Tests: `TestUtbyttekalenderTabell` (+1, one rewritten).

## From the report round of 2026-11-30

The rapport agents flagged four findings while summarising the third quarter.
Each was checked against the notices first.

**CAPT moved to Oslo Børs on 25 November.** Capital Tankers' own notice
(687346, «successful transfer of the Company's common shares to Euronext Oslo
Børs», ticker unchanged) follows the admission decision of Euronext Oslo Børs
(686913). `tickers.json` still said «Euronext Growth Oslo», and the company text
said the company «vil vurdere å flytte» to the main list.

- **`bors` is now «Oslo Børs».** `finn_feil_bors()` in `sjekk_utdaterte.py`
  treats every market without «growth» as Oslo Børs, so Euronext's wording for
  the main list needs no new case. `ask_status()` gave «growth» only because of
  `bors`, and CAPT is registered in the Marshall Islands and run from Greece
  (`ask_egnet: null`), so the answer is now «uavklart», the same as for OET. The
  FAQ no longer says ASK is closed because of Growth.
- **The company text** says the shares moved on 25 November 2026 and trade
  under the same ticker. It also said the company would consider a US listing.
  Nothing in the notices read this round repeats that, so the sentence was taken
  out rather than kept as a claim we cannot date. It passed
  `valider_innledning.py --skriv`.
- **The English text.** CAPT is not in `EN_TICKERE`, so `data/tekster_en.json`
  has no translation of it and nothing became stale.
- Simulated over all 155 rows: only CAPT moves (`bors`, `ask_status` and the
  text). The change reaches the generated pages with the data run that
  `kodeendring.yml` starts.
- `artikler/norske-shippingaksjer/` called CAPT a Growth stock in two
  sentences. Fixed 2026-12-04: one sentence names the move with its date, the
  other drops CAPT from the Growth examples. The «Fakta sist kontrollert» date
  and `dateModified` stay at 9 October, since the rest of the article was not
  rechecked; the corrected sentence carries its own date instead.

Tests: `TestRapportrunden3011` (4, three fail on the old data; the Euronext test
pads the list to `MIN_NOTERINGER`, since a shorter list gives no alert at all).

**ENH defers its distributions for the second half of 2026.** The third-quarter
report (687604) says they are deferred until the combination with Ventura
Offshore is completed, because the transaction agreements do not permit
distributions before closing, and that this is not a change of policy. The Q2
distribution stands (ex 7 December, USD 0,0342 per share, about NOK 0,32, notice
685738). The company text described the aim of a distribution every quarter and
said nothing about the deferral. One sentence was added, and the unconnected
sentence on the lag between proposal and ex-date was removed to stay within the
280 words of `valider_innledning.py`.

- **The text was not contradicted**, since the report keeps «quarterly
  distributions» in its boilerplate. It was incomplete, and the sentence states
  only what the report says.
- **The event stays `mulig_fusjon`.** The report still says «letter of intent» and
  «subject to execution of a definitive combination agreement».
- **The rate was left for the owner** (settled 2026-12-02, see «Owner's decisions
  of 2026-11-30»). `ingen_utbytte` (the BNOR route) would not work as it stood: `pause_opphevet()` counts an ex-date
  after the event date as the end of the pause, and ENH's announced 7 December
  falls after both 11 September and the report. After 7 December the paid-12m
  rule holds four payments (February, May, August, December) and gives about
  NOK 1,19, 18 %, falling back when February leaves the window.

**Left to the owner this round:** CAPT's `frekvens` (derived «Kvartalsvis» comes
by itself on 9 December), ENH's annual rate, and a type for PLSV's strategic
review of Seagems (no existing type fits; `mulig_fusjon` would promise a merger).
Noted but not fixed then (both fixed 2026-12-02, see «Owner's decisions of
2026-11-30»): CAPT's `kapital_tilbake` is null although notice 687730 says
«by way of return of paid-in capital» (the title «declares dividend» is not in
`_KAPITAL_TITTEL`), and PLSV's company text still says Petrobras had accepted the
bid on the vessel Seagems has access to «men kontrakten var ikke signert», which
the report of 27 November overtakes (Safira awarded 17 November).

Tests: `TestRapportrunden3011` (+2, one fails on the old text).

## Owner's decisions of 2026-11-30 (fixed 2026-12-02)

**ENH: annual rate 0 until the combination.** The owner chose to treat the
deferral (report 687604) as a pause. SED Energy Holdings showed 0,61 kr (9,3 %)
«annualisert», and after 7 December the paid-12m rule would have given about
1,19 kr (18 %) from four payments, while the company has said nothing more comes
before closing.

- **Why `ingen_utbytte` alone did nothing.** `pause_opphevet()` counted any
  ex-date or payment after the event date as the end of the pause. The event is
  the letter of intent (11 September), and the Q2 distribution that stands (ex
  7 December, 685738) falls after it, so the pause was lifted before it began.
- **`pause_etter` in the event** moves that limit: only an ex-date or payment
  after that date ends the pause. ENH carries `"ingen_utbytte": true,
  "pause_etter": "2026-12-07"` on its `mulig_fusjon` event, which stays. Without
  `pause_etter` the event date applies as before. The rule has no copy in
  `ui.js`; the app reads `arsrate_kilde`.
- **The page does not say the Q2 distribution is stopped.** The frequency FAQ
  for a `mulig_fusjon` with a pause says the company has deferred its
  distributions until the combination is completed, and while `ex_dato` is
  ahead: «Utdelingen som alt er kunngjort, med ex-dato 7. des 2026, står fast».
  The event text names the deferral and says the Q2 distribution stands. The
  ex-date, the last day to buy and the payment date still show, which agrees
  with that. The card reads «0,00 NOK, utdelinger på pause».
- **Simulated** over all 155 rows on 2 and 10 December, old rule and old
  `tickers.json` against new: only ENH moves (0,61 → 0). BNOR, ARCH and HSPG
  stay at 0.
- **The paused pages are fixed the same day**, see «Paused pages say nothing
  about a running dividend» below.

Tests: `TestEnhUtsatteUtdelinger` (6), `TestRapportbunken2211Del2` (1 changed).

### Paused pages say nothing about a running dividend (2026-12-02)

On ARCH, BNOR, HSPG and ENH (`arsrate_kilde: "pause"`) the payment-year section
said «betaler ut fire ganger i året» with an amount per payment, the downturn
test and the payout FAQ read the payout ratio as if the dividend ran, HSPG's two
risk lists said «deler ut mer enn det tjener» (104 %), and ENH, whose
`mulig_fusjon` is not in `HENDELSE_UTEN_MAL`, kept «Passer for … utbyttet kommer
fire ganger i året». The owner chose to remove these parts, not to write them
in the past tense.

- `utdelinger_paa_pause()` in `fetch_stocks.py` and `utdelingerPaaPause()` in
  `ui.js` read `arsrate_kilde`. On a paused page `_lag_utbetalingsaar()` and
  `_lag_nedtur_test()` return nothing, the FAQ has no payout answer,
  `_beregn_mal_py()` / `beregnMal()` give no goals, and the payout points in
  `_selskapsrisikoer()`, `_lag_investor_badges()` and `forklarRisiko()` are
  left out. The risk score is unchanged.
- **The subtitle** reads «utdelinger på pause» instead of «Kvartalsvis
  utbytte», as the card does, and the key figure reads «Kvartalsvis før
  pausen». The frequency FAQ already said what the rhythm was.
- **What stays:** «Faktisk betalt», the history table and chart, «Utbyttehistorikken
  kort fortalt», the payout ratio as a number in the key figures, and on ENH the
  announced ex-date, which the event text says stands. None of the removed
  sections had an anchor or a tab.
- **Simulated** by rendering all 155 stock pages with old and new code: ARCH,
  BNOR, HSPG and ENH change, nothing else. In the app only ENH (goals) and HSPG
  (payout point) change.

Tests: `TestPauseSider` (7, six fail on the old code) and `ui.test.js` (+1).

### ENH's amount per share was in a parenthesis (2026-12-02)

ENH's lead said «beløpet er ikke kunngjort ennå» for the distribution with
ex-date 7 December, and `annonsert_utland` was empty. The notice (685738, and
685635 and 681651 before it) reads «Distribution amount: USD 25.0 million (USD
0.0342 / NOK 0.32 per share)». `_BLOKK_BELOP_RE` rejects «25.0 million» as the
total, which is right, and nothing read the parenthesis. Neither the title
filter, the currency nor the pause was the cause.

- `_parentes_belop()` reads the amounts in a parenthesis that ends «per share»
  on the amount line, and only when that line gave no amount. One amount per
  currency and at most one foreign currency, or nothing.
- **The kroner figure is an estimate.** The notice says «The NOK amount per
  share will be announced on 7 December … currently estimated to NOK 0.32».
  `_NOK_ANSLAG_RE` drops a NOK amount the notice calls an estimate, so ENH
  gets USD 0,0342 in `annonsert_utland` and no `annonsert_utbytte`. Without
  that wording the kroner amount is the main one, as for BW LPG.
- **The page:** title «SED Energy utbytte 2026: 0,0342 USD per aksje – ex-dato
  7. des», the lead says the amount is declared in USD and converted at
  payment, and `/utbyttekalender/` shows «0,0342 USD». The annual rate stays 0
  (pause); `annonsert_utland` does not feed rule 5 because ENH has no
  `annonsert_utbytte`.
- **Simulated** against NewsWeb for all 155 issuers, old parser against new:
  888 dividend and distribution notices since 1 August 2025, three change, all
  ENH. `hent_newsweb_ex_dato()` moves only ENH (amount added), and
  `ekstraordinaere_i_vindu()` and `annonsert_er_ekstraordinaer()` give the same
  answer for every issuer.

Tests: `TestEnhParentesBelop` (5, three fail on the old code).

**CAPT's dividend is paid-in capital.** The Q3 dividend (NOK 3,50, ex
9 December) is «by way of return of paid-in capital» in the board's notice
(687730), and the page taxed it as a dividend. Two things stood in the way,
and widening the title filter alone would not have been enough:

- `_KAPITAL_TITTEL` did not read «Board of Directors declares dividend of …».
  It now takes `declares dividend` and nothing wider.
- **The newest matching notice decided alone.** «Key information» (687733)
  came a minute after the board's notice and says nothing about the
  classification, so `hent_kapitaltilbake()` returned None. A notice without
  an answer now leaves the question to the other matching notices from the same
  day. A notice from another day is about another payment and still ends the
  search with None.
- **Simulated** against NewsWeb for all 155 issuers, old code against new: only
  CAPT moves (None → 1.0, 687730). The new title form matches three CAPT
  notices and nothing else. Text lookups per run go from 95 to 100.

Tests: `TestCaptKapitalTilbake` (4, two fail on the old code).

**PLSV's company text was overtaken by the tender.** It said Petrobras had
accepted the bid on the vessel Seagems has access to, «men kontrakten var ikke
signert i september 2026». Seagems was awarded a four-year contract for Safira on
17 November (686686, report 687610), and Petrobras has accepted the bid for Jade
(686006). The sentence now says so, and one more names the strategic review the
two owners started on 18 November, with no decision to transact (686756). Two
claims from the same sources went with it: the co-owner is Vantris Energy in the
notices (the text said Sapura), and «vurderer fortsatt om pengene fra salget skal
gå til nye investeringer eller til å betale ned gjeld» is gone, since the report
says the cash at closing went to a partial bond redemption. No `hendelse`, by the
owner's choice. Passed `valider_innledning.py --skriv` (274 words). PLSV is not
in `EN_TICKERE`, so no English translation goes stale.

Tests: `TestPlsvTekst` (3, all fail on the old text).

## From the status check of 2026-12-03

**HAFNI showed 3,93 kr (4,44 %) against 10,96 kr paid.** The window holds four
ordinary quarterly dividends (1,45, 1,7381, 2,8379 and 4,935 kr, ex 8 December
2025 to 7 September 2026), and `valider_data.py` Sjekk 7 reported a rate below
one payment. On 18 November Hafnia announced the intention to pay a «Special
Dividend» for the third quarter, preferably as its TORM shares, and on 25
November moved the decision and record date to no later than 9 December
(686775, 687340). Neither notice has an amount or an ex-date, so
`ekstraordinaere_i_vindu()` returned two unquantified findings, the paid-12m
rule stood down, and the guard in `velg_arsrate()` left last year's calendar
total (the rule there only ever lowers).

- `uten_kommende_engangsfunn()` drops a finding with neither amount nor
  ex-date from a notice published after the newest payment in the window: what
  was paid went ex before the notice, so the notice cannot be about it. A
  finding with an amount or an ex-date, or from a notice on or before the newest
  payment, stands as before. It runs in the paid-12m step after
  `med_saerutbytte()`.
- **Simulated** over all 155 rows with the same NewsWeb findings, old step
  against new: only HAFNI moves, 3,93 → 10,96 kr (12,39 %), «siste 12 mnd»
  («last 12 months» on the English page, which reads the same fields).
- **It holds until Hafnia's next ex-date.** Once a payment after 25 November is
  in the window, the two notices are no longer «after the newest payment» and
  stop the rule again, unless the December notice quantifies the special
  dividend. If it is paid in TORM shares, there is no NOK amount to subtract.
  Both cases are the owner's to read after 9 December.

Tests: `TestHafniKommendeSaerutbytte` (4, three fail on the old code).

**OKEA showed 8,00 kr (17,09 %) on its ex-date.** The data run of 2 December
16:42 UTC, the ex-date of the 2,00 kr dividend (685403), still had DNB listing
it as coming, while Yahoo already had the payment. The rule «do not multiply
when nothing was paid in the last 12 months» (see «From the report summaries of
2026-11-22») read `utbytte_12m_antall`, which was 1, so `dnb_arsrate()`
multiplied by four. The next run gave 2,00 kr «siste 12 mnd».

- `_utbetalinger_for_kunngjort()` counts the payments in `utbytte_12m_liste`
  that are not the announced one: an ex-date within three days of DNB's (the
  tolerance of `_i_vinduet()`) does not count. Without a list it uses
  `utbytte_12m_antall` as before. On the ex-day OKEA now gets 2,00 kr and the
  label «siste 12 mnd», the same as the day after.
- **Simulated** with the same DNB amounts: no row moves today (EQNR, MPCC,
  BWLPG, FRO, ENH, PUBLI, CMBTO and CAPT have announced dates and keep their
  numbers). Rebuilding the window for each of 530 ex-dates since December 2024
  from `utbetalinger`, as if DNB listed the payment on its ex-day, 20 give
  another number, all of them the first payment after at least a year without
  one (new or resumed payers, among them OKEA, IWS, SATS, BNOR and CMBTO). The
  old rule multiplied the single amount on each of those days.

Tests: `TestOkeaPaaExDagen` (3, two fail on the old code).

## Årets kutt hos årlige betalere (tallkontrollen 2026-12-21)

`utbyttekutt()` and `rekke_nedganger()` read only whole years, so a cut an
annual payer had already paid this year was seen by the history text
(`aarets_nedgang()`) and the risk rating, but not by the risk points or the
streak text. JIN read «satt ned før, sist i 2023» beside «For 2026 er det
betalt 0,18 kroner, mot 0,30 for 2025»; SKUE and ORK got «aldri gått ned».

- `_hele_og_aarets()` gives the whole years plus this year's amount when
  `aarets_arsutbytte()` knows it (annual payer, paid, no ex-date left this
  year). Both functions use it, and `utbytteKutt()` in `ui.js` mirrors it.
- The downturn test checks `aarets_nedgang()` before `utbyttekutt()`, so it
  keeps the sentence with both amounts.
- `_driver_selskapsledd()` drops «så det er rom for å øke» after a cut or
  this year's decline, the same rule as the assessment.
- **ORK and SOAG were not cuts.** Orkla's ordinary dividend was 3, 3, 4 and
  4 kr; on top came 3,00 (613504), 6,00 (641569) and 2,00 kr (668729), «in
  addition to the company's ordinary dividend». SOAG's 10,00 kr in December
  2025 was a «tilleggsutbytte for regnskapsåret 2024» (658667, 661116). Both
  are in `saerutbytte`. ORK's growth goes from 38,1 % to 9,8 %, and the next
  full fetch likely moves its annual rate from 6,00 to 4,00 kr «uten
  engangsutbytte».

Simulated by regenerating every page with old and new code: the 11 stocks in
the report change, plus HELG (two cuts, 10,77 → 8,43 → 7,67), HSPG (paid
5,00 kr in 2026 against 9,00) and eight pages that lose «rom for å øke»
because of an older cut. Tests: `TestTallkontroll2112` (5) and `ui.test.js` (+1).

## ITERA is «Årlig» (tallkontrollen 2026-12-21)

Itera pays an ordinary dividend in spring (0,20 kr for 2025, 671589) and, in
2026, an «Additional dividend» of 0,10 kr in November under an AGM
authorisation (685988). The derived label was «Halvårlig», with «0,20 NOK
annualisert», «0,10 kroner per aksje hver gang» and «to ganger i året». By the
owner's rule from CAMBI and BOUV the autumn payment is extra, so
`frekvens: Årlig` is set in `tickers.json`. Regenerated: only ITERA's pages
and the lists that show its frequency change. The rate stays 0,20 kr; the next
full fetch should label it «siste 12 mnd, uten engangsutbytte».
Test: `TestIteraArlig` (1).

## A negative five-year rate is a total change, with the years (tallkontrollen 2026-12-21)

The driver text said «Utbyttet er samlet sett 3,8 % lavere i året enn for fem
år siden» (ITERA). 3,8 % is the yearly rate; from 0,35 kr in 2021 to 0,30 kr in
2025 the dividend fell 14,3 %. HUNT read «77,6 %», and its assessment «har
falt med 77,6 % per år de siste fem årene», although `beregn_utbytte_vekst()`
had moved the start to 2022 (2021 had more payments than usual).

- `vekst_periode()` finds the window again: it computes the rate for both
  possible start years from `ordinaer_per_ar()` and keeps the one that gives
  the stored `utbytte_vekst_5ar`. No match gives None, and no period is named.
- The driver text now reads «Utbyttet for 2025 var 14,3 % lavere enn for 2021»
  (`_samlet_endring()`), and the assessment «Fra 2022 til 2025 falt utbyttet
  med 77,6 % per år, til sammen 98,9 %». Without a period it reads «Målt fra
  første til siste hele år …», with no «fem år».
- No copy in `ui.js` or `engelsk.py`.

Simulated by regenerating every page with old and new code: exactly the 11
pages in the report change (ABG, AFG, AFK, ENTR, GYL, HUNT, ITERA, KID, NONG,
SBO, YAR), and the window was found for all 11. Not changed: the positive
sentences still say «de siste fem årene» when the window is four years.
Tests: `TestSamletEndring2112` (3, all error on the old code).

## Five years without a dividend in the history FAQ (tallkontrollen 2026-12-21)

The FAQ answer on the history read «I de hele årene 2021–2025 betalte … til
sammen 0,00 kroner … Hvert av årene ga 0,00 kroner» on BINT, GOD, HEX, KOA,
NKR, NOD and NRC. When every whole year in the window is 0,
`_lag_faq_seksjon()` now says the company paid no dividend in those years,
names the last earlier year with one from `utbytteaar` («Det siste utbyttet
før det har vi registrert i 2014»), and keeps the sentence on this year's
payment (GOD 2,50 kr). Without an earlier year no year is named.
Simulated by regenerating every page with old and new code: only those seven
stock pages change. Tests: `TestFaqUtenUtbytte2112` (3, two fail on the old
code).

## Design review of 2026-12-21

The design agent measured 14 pages at 320 to 1280 px in both themes. The owner
chose points 2, 3, 5 and 6, built one per PR.

- **One page top on four more pages.** `/utbyttekalender/`, `/uke/`,
  `/bevegelser/` and `/innstillinger/` had the menu and an old sticky
  `<header>` (69 px) with «/» as separator and a second theme button. On the
  calendar the path stood three times before the H1. The old header and its
  `dark-toggle` script are gone. `/uke/`, `/bevegelser/` and `/innstillinger/`
  had their only H1 in that header (13 px) or an H2 as title; they now have
  `nav.brodsmule` and one `h1.side-h1`, and `/uke/` and `/bevegelser/` a
  `BreadcrumbList`. Title, meta and the text inside `EN-KILDE` are unchanged.
  Measured at 320, 390 and 1280 px in both themes: no overflow, no script
  errors, the menu's theme button works. Test: `TestIngenDobbelTopplinje`.
- **The calculator no longer jumps.** `assets/kalkulator.js` was loaded with
  `defer`, so the results and the ten-row table appeared after the first paint
  and pushed «Hva er DRIP?» down. It now stands without `defer` right after
  `#k-resultat`, on `/verktoy/kalkulator/` and in `_DATABLOKKER` for
  `/en/tools/dividend-calculator/`, and the back-to-top button is wired on
  `DOMContentLoaded`. CLS at 390 px: 0,162 → 0 (Norwegian), 0,095 → 0,004
  (English). Test: `TestKalkulatorEn.test_skriptet_tegner_resultatet_for_siden_vises`.
- **Small contrast faults.** The date line in 13 articles was
  `text-gray-400 dark:text-gray-600` (2,49:1) and is now
  `text-gray-500 dark:text-gray-400`, as the footer got in round 1. The four
  translated articles carry the same class inside `EN-KILDE`, so their English
  texts were saved again with the new class. On the stock page the month cells
  in «Utbyttet gjennom året» went from 2,32:1 to 6,90:1 (light) and 3,07:1 to
  5,76:1 (dark), the change in the price chart header («▲ +64,3 %») uses
  green-600 / red-600 in light and green-400 / red-400 in dark (5,44:1 and
  7,40:1; the chart line keeps its colour), and `.konto-ok` is green-400 in
  dark mode (5,93:1). Test: `TestKontrast2112`.
- **Tap targets.** The «Andre topplister» pills on the four toplists were
  37 px high and are now 44 px (`.relatert li a`, `min-height: 2.75rem`).
  «Next two weeks» and «Lists and calendars» on `/en/` were 20 px and now
  carry `inline-flex items-center min-h-11`, as the Norwegian front page does.
  Measured at 320, 390 and 1280 px in both themes: no link under 44 px in
  those sections, no overflow. Test: `TestTrykkflater2112`.

- **The date box on the stock page** read «Neste ex-dato er 15. feb 2027 —
  kjøp innen 12. feb …», against SKRIVESTIL.md. It is two sentences now
  (`_lag_analyse_tekst()`). «Historiske utbytter» stood right under the link to
  the calendar; `.kalender-lenke` has `margin-bottom: 1.5rem` (24 px gap at 390
  and 1280 px). Test: `TestDatoboks2112`.

- **The English calendar and history look like the Norwegian ones** (point 7,
  «Følg norsk stil»).
  - `kalender_side_en()` builds the page `lag_kalender_kropp()` builds: the same
    top, a card with the next seven days (`kal-uke-rad`) and «See also this week
    on Oslo Børs», headings in `text-lg font-bold`, and the same summary and
    note classes, inside `<main class="max-w-6xl … kal-side">` (`ramme=False`).
    `_KALENDER_STIL` neutralises the unlayered `h2`, `p` and `a` rules in
    `CSS_BASIS`/`CSS`, which otherwise beat the Tailwind classes. The article,
    `.ics` and report-calendar links stand last. The search, filters and export
    are still Norwegian only.
  - `historikk()` in `engelsk.py` reads `historiske_utbytter`, like the
    Norwegian table. It shows the bar chart (`_generer_hist_chart(…, "en")`,
    with English labels and number format) and the columns Year, Dividend and
    Yield. The current year is marked «so far this year» (`hist-paagaar`). The
    Norwegian chart is byte-identical for all 155 rows.
  - `section > h2` moved to `CSS_BASIS`, so the English stock page uses the
    `h2` rule in `AKSJE_SIDE_CSS` (16 px, as in Norwegian; it was 18,4 px).
  - Measured at 320, 390 and 1280 px in both themes: headings 18/700 on both
    calendars and 16/700 on both stock pages, no overflow.
    Test: `TestLikNorsk2112` (3).

Not built from the same review: the app's grey text (the app waits) and the
ranking marker inside the fixed stock cell (point 4).

## App review of 2026-10-20

Every tab, sub-tab and fourteen stock modals were opened with Playwright at
390 and 1280 px in both themes (226 views), with a test portfolio. The bugs
below made no test fail.

| Bug | Effect | Fix |
|---|---|---|
| Shared portfolio link read `utbytte_pr_aksje` | Every shared link showed 0 kr and 0 % | `delLenkeData()`, pure and tested |
| Quarterly chart had its own placement rule | An annual payer without a known date went to Q1. DNB (ex in April) stood in Q1 under a monthly chart showing April | `_kvartalSummer()` sums `_maanedSummer()` |
| Milestones reported the lowest one first | A portfolio with 12 000 kr a year got «1 000 kr» today, «5 000 kr» on the next visit | `nyMilepel()` reports the highest and marks the lower ones |
| `Math.ceil` on day counts | «om 21 dager» for 20 days after the clocks went back | `dagerTil()` rounds local midnights |
| `toISOString()` as today in the portfolio | Between midnight and 01/02 a transaction got yesterday's date | `_idagIso()` in `portefolje.js` |
| `.filter-input` padding was unlayered | It beat `pl-10`, and the search icon sat on the text | Padding moved to `@layer components` |
| Donut with one holding | An arc back to its own start point draws nothing | Sweep capped just under 360° |
| Corporate events only under «Utbytte» | The modal opens on «Oversikt», so STST's wind-down and ZAL's delisting were hidden | `modalHendelse()` above the tabs, `hendelseMerke()` in rows and cards |
| `conic-gradient` with a decimal comma | The health ring did not render | `toFixed(1)`, never locale |
| Popups stacked | Backup toast and start-page prompt covered each other | `data-forslag`, one at a time |

**Formatting is shared now.** `fmtPst()` (`3,48 %` with a non-breaking space
and a real minus), `fmtTall()`, `datoKort()` («9. nov.», year only when it
differs), `dagerTilTekst()`, `aksjerTekst()` and `pentAkse()` (round axis
values) live in `ui.js`. About 90 places that wrote `toFixed() + '%'` use
them. CSS widths and SVG coordinates still use `toFixed()` with a period.

**Visual changes (STYLE.md 2, 3, 4 and 6):** neutral tickers and numbers, a
price header in the modal, no welcome window (a dismissible banner instead),
a tighter table that hides columns by width (`col-lg`, `col-xl`, `col-bred`),
filters behind «Filter» on phones, round chart axes and a hatched
«hittil» bar for the current year.

Tests: `ui.test.js` (+13) and `portefolje.test.js` (+1).

## «Les mer» in the app modal (2026-10-07)

With the 180–280-word company texts plus Yahoo's paragraph, «Om selskapet»
measured 1 177 px on a 390 px phone, more than a screen before account types
and risk. `modalOmSelskapet()` now shows the first paragraph clamped to four
lines and puts the rest, and the fact paragraph, behind «Les mer om
selskapet» (one delegated listener, `vekslOmSelskapet()`, `aria-expanded`).
The fact paragraph is no longer shown when a company text exists — see the
next section.
Measured: 176 px closed, 1 212 px open. From 640 px everything is open and
the button is hidden. The stock pages keep the full text — that is what
Google reads. Tests: `ui.test.js` (3).

## Yahoo's fact paragraph is shown only without a company text (2026-10-08)

`beskrivelse_fakta` (Yahoo's business summary, translated) stood under the
company text on 150 stock pages and in the app. Now that all 154 have a
checked 180–280-word text, it renders only when `beskrivelse_intro` is empty,
in `_aksje_side_html()` and `modalOmSelskapet()` alike. The JSON-LD
`description` uses our own text first for the same reason.

**Why: correctness, not originality.** The company-text agents found about 40
of the 150 outdated or wrong — Gjensidige still operating in the Baltics,
Europris as a subsidiary of a former owner, Hexagon «founded 1985» — directly
under a text that said the right thing.

**What it did to the template measure.** Median words per stock page 1 178 →
1 133; unique share 32,8 % → 30,0 %; template share 23,3 % → 24,1 % (6 October,
before the company texts: 21,4 % unique, 27,7 % template). The paragraph was
different on every page, so a page-against-page measure counted it as
unique; that measure cannot see that it was translated from Yahoo. The case
for removing it was argued on 2026-10-07 as «more original» — that is not
what the numbers show, and the correctness argument is the one that holds.

The field stays in the data: it is still a fallback for a newly added stock
and a pointer for the company-text agent, which is told not to trust it.
Tests: `TestOmSelskapet` (3 new), `ui.test.js` (1 new).

## Articles are rewritten one at a time — facts before language (2026-10-08)

The eleven articles all broke the dash rule (18–48 each) and carried
30–60 figures apiece. They are rewritten with the article agent, one per PR,
and the brief is facts first: every calculation re-run, tax rules against
Skatteetaten, company figures against `aksjer.json` or the company's notice,
unsourced claims removed. `reinvestering-av-utbytte` was first: 48 → 0
dashes, and twelve worked examples were wrong (year 10/20 were actually year
11/21, monthly saving off by up to 28 000 kr, «years to 9 million» off by 3–4).

**It found a bug in both DRIP calculators.** `/verktoy/kalkulator/` added the
dividend to the portfolio even with DRIP off (`else v += u`), so both choices
gave the same end value and «DRIP-gevinst» read 0 kr. And both that page and
the app measured the gain as portfolio *with* minus portfolio *without* —
counting dividends paid out in cash as lost. For 100 000 kr at 5 % over 20
years that said 165 330 kr; the compound effect is 65 330 kr, because 100 000
kr was paid out. `dripGevinst()` in `ui.js` and the page now compare against
the portfolio without DRIP *plus* the net dividends received. Tests:
`ui.test.js` (2).

## Writing style: `SKRIVESTIL.md` and `sjekk_sprak.py` (2026-10-06)

The articles read as machine-written, mostly because of em dashes: between 18
and 49 per article, around two per hundred words. The promo posts had up to
four in 180 words. Nobody asked for them, and nobody counted them. The agent
prompts were themselves full of dashes, so the agents copied the style they
were given.

- **`SKRIVESTIL.md`** is the house style for everything published: at most one
  dash per 200 words and never two in one paragraph, a list of phrases to avoid
  («La oss», «Kort sagt», «Nøkkelen er», «ikke bare … men også» …), and how to
  rewrite each case.
- **`scripts/sjekk_sprak.py`** counts what can be counted. It reads the
  `<article>` of an HTML page (not the nav or footer) or a post in
  `promo/publiseringsplan.json` (`--plan [id]`). Number ranges like
  «2021–2025» are not counted as dashes.
- **The promo and article agents** (`.claude/agents/promo.md`,
  `.claude/agents/artikkel.md`) read the guide first and run the check with
  `--streng` before committing. Both prompts were rewritten without dashes,
  for the same reason.
- **It does not run in CI against existing pages.** The eleven old articles
  would all fail. They are rewritten one at a time with the article agent
  (section 5 in its prompt), not blocked.

## Catalog metadata is checked every run, and pages are read every week (2026-10-10)

The ASK, domicile and name errors fixed on 2026-10-09 were found by accident,
by the article agent. Nothing measured them: `navneendring` strips legal forms
before comparing, and no check looked at `inkorporeringsland`, `bors` or
`ask_egnet` at all. Three changes, each where it fits:

- **`sjekk_utdaterte.py` checks the fields mechanically** on every data run:
  the four rows at the bottom of the table above. `hent_euronext_instrumenter()`
  reads ISIN and market from the same Euronext CSV, so it costs no extra
  download. Run against the catalog as it was before the fix,
  `feil_selskapsform` finds all eight name errors. `ask_mot_hjemsted` finds
  none, correctly: the old rows were internally consistent and simply had the
  wrong country, which is what `feil_hjemsted` is for. Tests:
  `TestHjemstedOgBors` (8).
- **The tallkontroll agent reads ten whole pages a week** («Sidelesing» in
  `.claude/agents/tallkontroll.md`). `tallkontroll.py --sideutvalg` gives the
  week's tickers, alphabetical and rotating by ISO week so the catalog is read
  in about 16 weeks; `--sidetekst TICKER` gives the page as the reader sees it,
  title and meta description first. The agent looks for sections that
  contradict each other and claims the data does not carry, and names the
  template function behind each. The first test read found one:
  the meta description said «siste utbytte var 91,22 NOK» about OET's sum of
  four quarters (`_lag_meta_beskrivelse()`, every page with no announced
  ex-date). Tests: `TestSidelesing` (4).
- **The company-text agent reports metadata it can see in its sources**
  (`navn`, `inkorporeringsland`, `ask_egnet`, `bors`, `sektor`), but does not
  fix it in the same round. It reads the company's own pages anyway; Paratus'
  own text said Bermuda while `tickers.json` said Norge.

## Where the weekly tallkontroll report goes (2026-09-30)

The routine «Ukentlig tallkontroll» (Mondays 17:24 UTC) starts a fresh
session with **no repository attached**, so it has no GitHub tools and cannot
write the `tallkontroll` issue its prompt describes. Its first run
(2026-09-28) therefore left the report inside that session, where nobody
found it. A routine's repository is chosen in the routine settings on
claude.ai; it cannot be attached from a session.

The report now goes to one private Artifact page that is replaced every week:
https://claude.ai/artifact/GTKXEKi4zLJ67nNiZy5RMs.
`scripts/tallkontroll_side.py` renders the agent's markdown into that page, so
it looks the same whichever session writes it; the routine reads the artifact
first (a publish to an artifact the session has not read is refused), then
publishes to the same `url`. Markdown support is deliberately small and
everything is escaped before formatting, since the report quotes stock-exchange
notices. Tests: `scripts/test_tallkontroll_side.py` (13).

## The weekly maintenance agent (2026-10-10, weekly since 2026-11-08)

`.claude/agents/vedlikehold.md` runs every Tuesday from the routine «Ukentlig
vedlikehold» (06:47 Europe/Oslo) and publishes to one private page that is
replaced each week: https://claude.ai/artifact/5q8jTVvPxkuQRjUJTWXQcV. Same
setup as the weekly tallkontroll: the routine clones the public repo, has no
GitHub write access, and **only reports**. To let it open pull requests, the
repository must be attached in the routine's settings on claude.ai; a session
cannot do that.

It exists for three gaps that kept recurring: bugs that only show when someone
looks (the 06.10 audit found eight, none caught by a test), stocks that leave
without warning (`sjekk_utdaterte.py` sees a delisting only after the fact),
and findings nobody acts on (AFG, 15 days). The report therefore leads with
what needs action and carries open findings forward with their age.

`scripts/vedlikehold.py` is the mechanical part:

- **NewsWeb for the whole exchange.** `/v1/newsreader/list?fromDate=…&toDate=…`
  without an issuer returns every message in the range, **capped at about 600
  per call without saying so** (30 days gave 601, reaching back only 10 days).
  The script asks in 3-day windows and splits a window into single days when
  it comes back near the cap.
- **Titles are sorted, not judged:** decided exit, possible exit (offer,
  merger plan), change of market (Growth ↔ Oslo Børs, which flips ASK), name
  change and trading halt for our issuers; new listings and dividend notices
  for issuers outside the catalog. Bonds and interest adjustments are dropped.
  The agent reads each message (`--melding ID`) before it says anything.
- **The acquirer is not leaving.** «Aker ASA: Conditions for completion of
  merger with Aker BioMarine satisfied» first matched as a decided exit for
  Aker. Patterns are tested against real titles in both directions.
- **Live site against the repo.** A failed Pages deploy is invisible in the
  repo; the data is right there and old for the reader. Five deploys failed
  between 30.09 and 09.10.2026.
- Every source answers `None` when it does not respond, and the text says
  «kunne ikke hentes», never «ingenting å melde».

First run, on ten days of messages: ELMRA is leaving (Fortum holds 95,8 %,
compulsory acquisition and delisting announced), AKVA has a recommended cash
offer from Yanmar (2 October), and Aqualis applied to move to Euronext Growth
(9 October; existing ASK holders may keep their shares). Integrated Wind
Solutions (IWS, Oslo Børs, Norway) pays quarterly and is a catalog candidate.
Pioneer Property Group's dividend notices are for its **preference shares**,
which are not on Euronext's equity list, so a dividend title from an issuer
outside the catalog is a lead, never a candidate until the message is read.

**Weekly, not daily (2026-11-08).** The owner is not in every day, and seven
reports a week went unread. The routine runs on Tuesday so it can pick up the
tallkontroll from Monday evening, and its «Åpne funn» carries the findings of
both: one page to look at. Every run covers:

- NewsWeb for the last eight days (`--dager 8` is now the default);
- the week's code changes;
- every open finding from the last report and the tallkontroll.

A date that falls before the next run (a last trading day, an offer deadline,
a new ticker) goes under «Krever handling», since the next report is a week
away. The deep dive rotates by ISO week modulo 5: the app in a browser, the
hand-written pages, one article, SEO and AdSense, and a broad in/out scan
(`--dager 35`) with one roadmap item. The tallkontroll keeps the numbers; this
agent does not redo that work. Tests: `scripts/test_vedlikehold.py` (32).

**Mergers (2026-10-14).** Multiconsult announced a cross-border merger into
Rejlers on 7 September («… through a merger of equals»), and Skue and Romerike
Sparebank a «intensjonsavtale om sammenslåing» on 24 September. Neither title
matched anything, and MULTI went five weeks without a line in the report.
`UT_MULIG` now also catches «merger of equals», «cross-border merger»,
«proposed merger», «combined company» and «sammenslåing», and `KONSERNINTERN`
keeps intragroup mergers out (AKVA «Completion of intragroup merger»). On
NewsWeb 1.9–14.10 the new patterns hit MULTI (3), SKUE, ROMER and NISB, and
nothing else. Who survives is in the message, not the title: Skue takes over
Romerike, Nidaros takes over Stadsbygd (not in the catalog), Rejlers takes over
Multiconsult.

**The data job did not commit what the generator wrote outside its list
(fixed 2026-10-14).** `git add` named `aksjer/`, `index.html`, `app/` and the
data files. `/rapportkalender/` and every hand-written page where
`oppdater_antall_i_sider()` fills in a count were written each run and then
stashed away before the rebase, so the report calendar read «hentet 7. oktober»
for a week. `git add -u -- '*.html'` now takes every tracked page the run
changed, and never a new file.

**A change of domicile is its own group (2026-10-11).** Cadeler's «initiates its
redomiciliation from Denmark to the United Kingdom, to be implemented through a share
exchange offer» (21.09) matched nothing, and was seen only through a side hit four days
later. Domicile decides ASK, and a new ISIN or reverse split has broken Yahoo's history
before (KMCP/BINT), so `HJEMLAND` now catches redomiciliation, share exchange offers,
new ISINs and reverse splits for our issuers. On 25 days of messages it matched exactly
that one.

## The design agent (`.claude/agents/design.md`, 2026-11-22)

`STYLE.md` was one review on 11 October. Nobody owned the question after it,
so the site was left to drift between the generated templates, the app and
the hand-written pages. `design` measures the site, compares it with modern
finance sites and keeps the profile in one piece.

- **Analysis is the default.** It opens the key pages in Playwright at 320,
  360, 390, 768 and 1280 px in both themes and measures horizontal overflow,
  tap targets under 44 px, inputs under 16 px (iPhone zoom), contrast,
  layout shift and line length. It then looks at three to five reference sites
  per question (not per brand) and writes a report: short verdict, what was
  measured, what the references do, up to eight prioritised proposals with
  file, effort and risk, and where the profile differs between templates.
- **Build starts only on approval**, except for plain mobile faults:
  overflow, clipped text, small tap targets, fixed elements under a notch.
  Colour, font, hierarchy and what stands first are proposals. At most five
  per round, one pull request, before and after screenshots, never merged by
  the agent.
- **What it must not do:** use Arctic colours, load fonts from Google, give
  colour a decorative job, edit generated files, cut or hide text (the AdSense
  rejections were about thin content, and JS-only content is invisible to
  Google), touch ads, consent or the logo, or copy another site.
- Run it in a session with «kjør design-agenten».

## Design round 1 (2026-11-22)

The design agent's first report measured 15 pages at 320 to 1280 px in both
themes. The owner chose the six plain mobile faults and proposals 1 to 3.

- **Tap targets.** 308 controls under 44 px on the measured pages at 390 px,
  546 in the app's views. The rules sit at the end of `assets/style.css`
  («TRYKKFLATER»). Where a button has a visible pill or ring, the extra
  height is a transparent border with `background-clip: padding-box` and an
  inset shadow as the new edge, so it looks as before. The list star keeps its
  place with a negative margin. A checkbox is hit through its label
  (`label:has(> input[type=checkbox])`). The logo link (28 px) is left alone.
- **Overflow.** The app was 343 px wide at 320 and 933 at 768 (sort row,
  filter row, «Bruk min portefølje»). Now none.
- **iPhone zoom.** `.kal-felt` was 14 px on `/utbyttekalender/`. Now 1rem.
- **Layout shift.** Making the welcome banner taller pushed the app's CLS from
  0,19 to 0,23. The banner is now in the HTML from the start and hidden in
  `<head>` (`velk-lukket`) for returning visitors, stat-card skeletons have
  the height of the figures, and the calendar holds the space for its
  controls (`kal-js`). App 0,19 → 0, calendar at 768 px 0,16 → 0.
- **Inter everywhere** (proposal 1): 44 pages set `system-ui` or
  `-apple-system` on `body`. Tests: `TestInterOveralt`.
- **Readable source, date and disclaimer** (proposal 2): the footer, `.updated`
  and «Ikke kjent» were 2,4:1 to 2,7:1. They are gray-500 in light and gray-400
  in dark mode, in the standard footer above, `STANDARD_FOOTER` and 33
  hand-written pages. The front page had its own `.dark .text-gray-500` and
  `.dark footer` that kept grey text at 3,7:1. Test: `TestBunntekst.test_lesbar_farge`.
- **Today's change in the price header** (proposal 3). On the stock page,
  `dagsendring()` takes it from `data/priser.json` with the rule from
  `slaaSammenKurs()`: the same trading day, or the day before. The page
  shows «−5,90 (−1,52 %) Kurs 20. nov 2026». In the app modal it comes from
  `modalEndring()`, with the trading day from `kursDato`. There is no change
  without a date. Tests: `TestDagsendring` and `app.test.js`/`ui.test.js`.
- `sjekk_klasser.py` and `sjekk_tema.py` skip `.claude/`, where other
  sessions keep worktrees.

Measured on a regenerated copy (light, 390 px, 15 pages): tap targets under
44 px 308 → 30, of which 14 are the logo link and 16 checkboxes inside 44 px
labels; contrast faults 95 → 48 light and 71 → 28 dark.

## Design round 2: one page top (2026-11-23)

The owner approved proposal 5, «Én sidetopp». Measured on 21 pages at 390 px
in the light theme: eight different H1 combinations (22,4 px/700, 23,2 and
24,8 px/800, 24 px/700, 25,6 px/400, 28 px/700, 30 px/700 and 800), four page
backgrounds (white, slate-50, gray-50, and slate-900 in dark mode on `/aksjer/`
and `/aksjer/sektor/`), «/» and «›» as breadcrumb separators, «Utforsk» above
the stock pages but «Aksjer › Sektorer» above the sector pages, no breadcrumb
on eight pages, and a visible path that differed from `BreadcrumbList` on the
stock pages and the sector pages (JSON-LD said «Hjem › Utforsk › EQNR»). After:
one H1 (22,4 px/700), one background (gray-50, gray-950 in dark), one separator,
and every visible path equal to its JSON-LD. The shared rules sit at the end of
`assets/style.css` («SIDETOPP»), outside `@layer`, so they beat `text-3xl` and
the templates' own `h1` rules.

- **H1.** `.side-h1`: 1,4 rem, 1,75 rem from 481 px, weight 700, line-height 1,3
  (the stock page used 1,6). Every template and every hand-written page with a
  title uses it, and no template `h1` rule sets size or weight. The flat heroes
  on `/aksjer/` and `/aksjer/sektor/` keep `#1c2631` / `#2a3542`; only size and
  weight changed. `/app/`, `/uke/`, `/bevegelser/` and `/innstillinger/` have a
  small app-bar title and are left alone.
- **Background.** gray-50 and gray-950 everywhere except the heroes. The
  overview and sector index templates swapped their slate surfaces and borders
  for the gray equivalents (cards `#111827`, borders `#1f2937` in dark). On the
  articles, callouts, formula boxes, the table of contents and zebra rows
  became white, since gray-50 on gray-50 vanishes.
- **Breadcrumb.** `brodsmule(sti)` in `fetch_stocks.py` returns the visible
  `<nav class="brodsmule">` and the `BreadcrumbList` from one list, so the two
  cannot differ. The rule: `exday.no › the menu item the page belongs under › …
  › the page itself`, where the path of a page is the path of the page above
  plus one step: `sti_aksje()` gives `Aksjer › Sektorer › Energi › EQNR`. The
  last step has no link (`aria-current`) and a short name, never a year the
  generator updates. The separator is «›» (`BRODSMULE_SKILLETEGN`), «exday.no»
  is the first step in JSON-LD too (it was «Hjem»), and links are root-relative.
  Added to `/aksjer/`, `/faq/`, `/artikler/`, `/utforsk/`, `/personvern/` and
  `/utbyttekalender/`; BreadcrumbList added to the pages that lacked it.
  Unchanged: URLs, canonicals, titles and meta. `/utbyttekalender/` and
  `/rapportkalender/` have no «Kalender» step, because the menu item points at
  the dividend calendar itself.
- **Number tiles.** `tallruter_html()` and `.tallruter`: label above the number,
  and the column count follows the tile count (`tallruter-n2` to `n6`): 1 gives
  one column, 2 and 4 two on a phone (four from 640 px), 3 and 6 three, anything
  else one, so no tile stands alone in the last row. `tekst=True` is for tiles
  with text instead of numbers (the report page): three tiles then take one
  column under 640 px. Used on `/aksjer/`, the sector, toplist and report
  calendar pages, the report page and `/om/`. The stock page's `.kh-tall` was
  already the reference and is unchanged. The numbers on `/om/` lost their green:
  numbers are neutral.
- **Measured after** (390 px, 21 pages, light and dark): H1 combinations 8 → 1,
  backgrounds 4 → 1, pages without a breadcrumb 8 → 0, visible path ≠ JSON-LD
  2 → 0. No horizontal scroll or overflow at 320, 390, 768 or 1280 px, tap
  targets under 44 px unchanged (96 at 390 px, none of them new). CLS 0 as
  before, except 0,025 on `/aksjer/hoyest-utbytte/` at 320 px (and 0,010 on
  `/aksjer/utbyttevekst/` at 360 px in a second run): the H1 is now one line in Inter and two in
  the fallback font, so it moves when the font arrives. Preloading Inter or a
  size-adjusted fallback would fix it for every page; it is not done.
- **Test.** `TestSidetopp` (13) renders the templates and reads the hand-written
  pages (without the generated calendar blocks). It fails on the old code
  (23 failures, 5 errors) for: missing `side-h1`, slate or white backgrounds,
  a visible path unlike JSON-LD, «/» as separator, a missing breadcrumb, a path
  that is not the path of the page above plus one, tile count against class,
  and the label standing under the number.

## Design round 3: reading width (2026-11-23)

The owner approved proposal 6, «Kortere linjer på desktop». Median characters
per line in running text, measured at 1280 px (light theme): stock page 82,
front page 86, sector page 103, `/utbyttekalender/` 103, `/rapportkalender/` 105,
`/verktoy/` 109; at 768 px 82 to 103. The articles, `/om/` and `/metode/` were
already at 70 to 72, because their container is 624 px. At 390 px it is 38 to
52, and that was left alone.

- **`68ch` is not 68 characters.** `ch` is the width of the digit 0, which in
  Inter is 10,09 px at 16 px, about 20 % wider than the average letter. A cap of
  68ch is 686 px, exactly what the stock page paragraphs already had, and still
  gives 82 characters. Nine pages were measured with the cap at 52 to 58ch:
  54ch gives 63 to 71 in median on all nine, 56ch gives 76 on `/verktoy/`.
  `--lese-bredde` is 54ch. `ch` follows the font size of the paragraph, so
  14 px text gets as many characters per line as 16 px text.
- **One class.** `.les` and `--lese-bredde` sit at the end of `assets/style.css`
  («LESEBREDDE», outside `@layer`, so it beats Tailwind's `max-w-*`). The rule is
  `.les p, .les li, p.les, li.les { max-width: var(--lese-bredde); }`: it
  selects only `p` and `li`, never a table, tile, graph, card, hero or calendar
  control. Put `.les` on a wrapper that holds headings, paragraphs and lists, on
  a box (the box keeps its width, only its paragraphs get narrower), or on one
  paragraph. The FAQ answer is a `div` with a border over it that must run the
  full width, so `.faq-svar.les` narrows the text with `padding-right` instead
  (the percentage is the width of the `details` it sits in). Nothing needs a
  media query: under 54ch the rule does nothing.
- **Where it is set.** Stock page: the ingress, `#oversikt`, `#utbytte`, FAQ
  answers. Sector and toplist pages: `.sektor-analyse`, `.liste-analyse`.
  `/aksjer/sektor/`: `.sektor-om`. Report calendar: the lede, `.liste-analyse`,
  the FAQ section. Report page: the lede, each `article.rapport` (the card keeps
  its width and the table inside it too) and «Slik lager vi oppsummeringene».
  Calendar (generated blocks in `fetch_stocks.py`): the lede, the summary line,
  the note under the table, and the intro and note of the month overview, not
  the twelve month cards. Hand-written: `index.html` (lede, text block, FAQ),
  `utbyttekalender/index.html` (explanation box, the two text sections, FAQ),
  `/verktoy/` and the four tool pages (lede and `article.prose`). The old
  `max-width: 46rem` on `.ingress` and `.sektor-om p` is gone, so the width is
  set in one place. On `.sektor-om p` it had the same specificity as `.les p`
  and came later in the page, so it would have won.
- **Measured after** (1280 px, light, median per line, `.les` at 54ch): stock
  page 68, front page 68, sector page 66, `/utbyttekalender/` 67,
  `/rapportkalender/` 63, `/verktoy/` 71. The report page went 90 to 68, the
  toplist 94 to 70, `/verktoy/fire-kalkulator/` 83 to 64. Every non-footer text
  block on those pages is at 76 or lower, except four blocks inside cards and
  bars left alone on purpose (see below). 768 px: 63 to 71 on the nine pages that
  changed (`/aksjer/` stays at 82, which is its footer). 390 px: 18 of 20 screenshots are pixel
  identical, the other two differ by a chart animation and one nav pixel.
- **Nothing else moved.** 80 page loads (10 pages, 320, 390, 768, 1280, both
  themes): horizontal overflow 0 before and after, tap targets under 44 px
  unchanged, inputs under 16 px unchanged, contrast faults unchanged, no
  script errors, and CLS identical in every load (0 on the stock page at
  320 px, 0,0245 on `/aksjer/hoyest-utbytte/` at 320 px, as after round 2). A diff of left edge and width
  for every element on 15 pages at 1280, 768 and 390 px found no table, tile,
  graph or card that changed width. The only non-text block that narrows is the
  inner `div` of a `.konto-rad` on the stock page, which shrinks to its paragraph.
  The ingress is one line longer at 768 and up, so the key figures sit 25 px
  lower (bottom edge 479 to 504 px at 1280 px, still above the fold at 800 px).
- **Left at full width, and why.** `/aksjer/`: the hero paragraph already has
  `max-width: 36rem`, so nothing was set there. The tip bar on `/aksjer/sektor/`
  (`info-bar`), the three explanation boxes on `/verktoy/kalkulator/`, the CTA and
  footnote cards on two tool pages and the twelve month cards in the calendar
  are cards, not text columns. The footer is unchanged by order. No template
  looks better at full width. On the sector, toplist and report calendar pages
  (wrap of 864 to 900 px) the text column leaves 230 to 350 px empty to the
  right of the text, next to tiles and tables that run the full width. It reads
  as a text column, and narrowing `.wrap` would be a bigger change.
- **Not in this round.** `/faq/` (84), `/utforsk/` (95), `/avnoteringer/` (98),
  `/vilkaar/` (84), `/uke/` (84), `/bevegelser/` (96) and `/innstillinger/` (96)
  are over 75 and take the same class. `/app/` is not a reading page.
- **Test.** `TestLinjelengde` (9) renders the templates (small fixtures plus EQNR
  and ISLAX from `data/aksjer.json`) and reads the hand-written pages without
  the generated blocks. It fails on the old code (22 failures in 7 of 9 tests)
  for: a cap that is not 50 to 58ch (68ch gives 82 characters), `ch` used
  anywhere else, a rule that reaches beyond `p` and `li`, a long paragraph or
  FAQ answer without `.les` (cards, footers and the hero are exempt), a
  leftover `max-width` on the ingress, and `.les` on or around a table, tile,
  graph, calendar control or `ul.nylig` (its `li` carry the borders). A new long
  paragraph outside `.les` now fails the build.

## Design round 4: the table first and a sticky ticker (2026-11-24)

The owner approved proposal 7, «Tabellen tidligere på sektorsiden, og fast
tickerkolonne». Measured on a regenerated copy of origin/main (Chromium 153,
390 px, light theme): the first table row stood at y 3 438 of 5 604 on
`/aksjer/sektor/finans/`, 3 281 of 4 685 on Energitjenester and 3 119 on
Eiendom (three stocks), because the sector text stood above the table. The
tables are wider than a phone (sector tables 488 to 730 px, the overview 726 px,
against a frame of 288 to 358 px at 320 to 390 px), and scrolled to the end the
ticker was out of view on every sector page, on `/aksjer/` and on the toplists:
the row was numbers with no name.

- **Order on the sector page.** Number tiles, a link, the whole table, then the
  text. `generer_sektorsider()` writes it; `_sektor_analyse()` is unchanged
  except that the block carries `id="sektoranalyse"` (`SEKTOR_ANALYSE_ID`) and the
  heading «Slik bruker du tabellen under» is «Slik bruker du tabellen». Nothing
  is cut, hidden or copied: no `<details>`, no script, one table with every row.
  The text was moved, so Google reads the same words.
- **The link.** `sektor_hopp_lenke()` gives «Les om hva som driver utbyttet i
  {sektor}» with a stroke chevron, 44 px high, between the tiles and the table.
  It is empty when the page has no text to jump to, so it never points at a
  missing anchor. `#sektoranalyse` has `scroll-margin-top` for the sticky menu
  (measured: the heading lands 80 px from the top, the menu ends at 55 to 64 px).
- **Sticky ticker.** `.tabell-fast` on `<table>` in `assets/style.css`
  («TABELL FØRST OG FAST TICKER», outside `@layer`). It is used by the sector
  tables and the overview table on `/aksjer/`. Colours are variables
  (`--fast-bg`, `--fast-bg-hode`, `--fast-bg-hover`, dark values under
  `.dark .tabell-fast`); the overview overrides only the header colour, which is
  gray-50 there and gray-100 on the sector pages. Under 48rem the cell has a 1 px
  edge and a soft shadow; from 768 px both tables fit and the column stands still
  without an edge.
- **Three traps, all found by measuring.**
  1. `overflow: hidden` on `<table>` makes the table the scrollport sticky
     attaches to. The sector template had it, and the cell stood 371 px left of
     the frame at full scroll. The templates set no overflow on a table now
     (`TestTabellForst.test_ingen_overflow_paa_selve_tabellen`).
  2. With `border-collapse: collapse` the sticky cell did not cover its first two
     pixels, and the next column's text showed in that strip. `.tabell-fast` uses
     `border-collapse: separate; border-spacing: 0` and `border-radius: 0`.
     The row lines are the cells' own borders, so they move with the cell. The
     radius never applied with `collapse`, but would with `separate`.
  3. The templates' `tr:hover td` has lower specificity than the cell's own
     background would, so a hovered row would have a stripe in the first cell.
     `.tabell-fast tbody tr:hover td:first-child` is more specific. Computed
     backgrounds of cell 1 and 2 are equal at rest and on hover in both themes, in
     both templates.
- **Measured after** (same method, regenerated working tree).
  - First table row at 390 px: Finans 3 438 to 437, Energitjenester 3 281 to 466,
    Eiendom 3 119 to 437. At 320 px: 440, 515, 469. At 1280 px: 418.
  - Ticker visible and hittable at full and half sideways scroll, light and dark,
    at 320, 360 and 390 px, for the header, first, middle and last row: 0 of 4
    before, 4 of 4 after on every sector page measured (Finans, Energitjenester,
    Eiendom, Telekommunikasjon) and on `/aksjer/`.
  - No horizontal overflow of the page at 320, 360, 390, 768 and 1280 px. No
    script errors in 60 loads (six pages, five widths, two themes). Tap targets
    under 44 px are the same on every page (the logo link; the new link is 291 by
    44 px). CLS at 320 px, four runs per page and theme: sector pages 0 before and
    after, `/aksjer/` 0, `/aksjer/hoyest-utbytte/` 0,0295 before and after (round 3
    reported 0,0245 for that page; this round does not touch it).
  - Words in `.wrap`: Finans 1 187 to 1 194, and the same shift on the other sector
    pages. The multiset differs by one «under» and the eight words of the link.
    `/aksjer/` and the toplist are identical.
  - The table at rest looks the same: `/aksjer/` at 768 and 1280 px differs in 17
    to 20 anti-aliased pixels at the card corner, at 390 px only in the edge of
    the ticker column. The sector table is 1 px taller (Eiendom 175 to 176 px); the
    likely cause is that the frame is now two borders instead of one shared.
- **How far the text moved down** (390 px, viewport 844 px). The text started at
  y 366 to 395 on every sector page. After: Finans y 2 125 (1 759 px down, 0,4 to
  2,5 screens), Industri 1 542 (1 176 px), Energitjenester 1 392 (997 px, 0,5 to
  1,6 screens), Shipping 1 318, Havbruk 914, Eiendom 600 (234 px). At 1280 px the
  same distances. For the owner's choice: with only the five largest rows above
  the text, the text would start at about y 712 (0,8 screens) on Finans and 741 on
  Energitjenester. That is an estimate from header and row heights, not a built
  page, and it would need a second element for «resten» that is not in the HTML
  now. The default (the whole table first) is what was built.
- **Left out.** The toplist pages (`/aksjer/hoyest-utbytte/` and the three others)
  have a rank column in front of the ticker, so they need two sticky columns with
  an offset, and their table has `overflow: hidden` too. They need their own
  logic and still lose the ticker at 390 px (0 of 4). `/app/`, the sector index
  and the redirect pages are untouched.

Tests: `TestTabellForst` (17) in `scripts/test_fetch_stocks.py`. On the old code
it gives 36 failures and 4 errors: table after text, no anchor, a heading that
points «under», `overflow` on the table, no sticky rule, no matching colours. It
reads all 14 sector pages from `data/aksjer.json` and requires the table before
the text, every row present and an anchor that exists.

## Design round 5: reports over time (2026-11-24)

The owner asked for «siste rapport og en sammenligning av tall fra sist
rapport» on the report page, so that value builds up over time. The page
(`/aksjer/{TICKER}/rapporter/`) showed every report on its own, with «samme
periode i fjor» as the only comparison. Measured 24.11.2026: 94 summaries for
93 companies, and only BWLPG has two (2026-Q3 and 2026-Q2). So **only BWLPG
shows the new parts today**, and that is right: they fill in as more quarters
are saved. No new URL (hundreds of thin pages is the pattern under «Breaking
the template»), so the sitemap and `sitemap_lastmod()` need no change.

- **«Forrige rapport» and «Endring» in the newest report's table.** `kr.forrige_rapport()`
  gives the report for the period **right before** (`foregaaende_periode()`:
  Q3 → Q2, Q1 → last year's Q4, H2 → H1, AR → last year), not «the oldest we
  have». With a quarter missing between two saved reports there is no previous
  report, and the page says nothing about it. A column exists only when at
  least one row has a name **identical** to a row in that report (trim and
  casefold, nothing fuzzy). «Samme periode i fjor» stays and gets a label
  (`Nå`, `Forrige rapport`, `Samme periode i fjor`, each over its period, like
  «2. kv. 2026»). `_rapport_tall_tabell(r, forrige=…)` does it, and the stock
  page box (`maks_rader=3`) is unchanged.
- **«Utvikling over tid»** (`#utvikling`, `_rapport_serie_html()`, `kr.serie()`):
  rows are key figures whose name is identical in at least two of the six
  newest reports, columns are those reports (newest left), «—» where a number is
  missing. A name counts among the **displayed** columns, so a row never shows a
  single number. The section sits right after the newest report, has a pill in
  `.hopp`, and is **absent** when no row qualifies. The rows are real HTML.
- **The change is computed at build time and never stored** (`kr.endring()`),
  and only when both values read as the same unit and the base is positive.
  `kr.tolk_verdi()` reads «358,9 mill. USD», «1 204 mill. kr» (space, hard or
  narrow space as thousands separator), «5,6 mrd. kr» (equal to «5 600 mill.
  kr»), «12,5 %», «2,05 USD», minus signs and «underskudd». Everything else
  (`ca. 12 mrd.`, `12 til 14 %`, an empty cell) has no value. kr, kroner and NOK
  are one unit, as are USD and dollar. Percent gives **percentage points**
  («−1,3 pp»), anything else percent change («+160,3 %»), rounded half up with
  `Decimal`. No change from a zero or negative base, to a negative number, between
  USD and NOK, or between «5 mill. kr» and «5 kr» (a result against an amount
  per share). In the series a change stands under a number only against the
  cell to its right and only when that is the period right before, so a gap is
  not jumped over.
- **Colour.** Numbers and changes are neutral: text colour, gray for what we
  computed, no green or red (higher costs are not «good»), `TestRapportUtvikling`
  allows only grays in the new CSS. Contrast 7,56:1 (change) and 4,83:1 (period
  label) in light mode, 6,99:1 in dark.
- **Phones.** The series table is `.tabell-fast` in a `.tabell-ramme` and scrolls
  sideways with the key-figure name fixed; the first cell stays at the frame's
  left edge and is the touch target at 0, 50 and 100 % scroll at 320 to 1280 px
  in both themes. The table with «Forrige rapport» stacks under 30rem as before
  (rows of label, period and number, two per line) and is a `.tabell-fast` table
  from there up. Its fixed-column shadow is switched off in the stacked view.
  Two traps, both found by measuring: `table.rapport-tall` has
  `border-collapse: collapse`, which beats `.tabell-fast` (lower specificity), so
  the new tables set `separate`; and a `.sr-only` span (position: absolute) in a
  cell with no positioned parent stands at the first positioned ancestor
  outside the frame, so a six-column table made the **whole page** 795 px wide
  at 390 px. The change span is `position: relative`, and the series table
  carries its label as `aria-label`, not as a `.sr-only` caption.
- **A page with nothing to compare is as before, byte for byte, also the
  stylesheet.** The new CSS (`RAPPORT_SAMMENLIGNING_CSS`) and the explanation
  line (`RAPPORT_FORKLARING`, no numbers, no yield, no price) are added only when
  the page uses «Forrige rapport» or «Utvikling over tid». Checked by generating
  all 93 report pages and all 93 stock pages with the old and the new code:
  of 186 files one differs, `BWLPG/rapporter/index.html`, so the lastmod hash of
  the other pages does not move.
- **The rapport agent and the gate.** `.claude/agents/rapport.md` says to read the
  company's previous summary first and use the same `navn` and unit (mill. or
  mrd., currency) for numbers that exist in both; new rows are fine.
  `kr.serie_varsler()` makes `--skriv` **warn, not stop**, when a row has the
  same name as one in the previous saved report but another unit (currency, or
  mill. against mrd.), and when a name differs by one word from a previous one
  without being identical (`Utbytte per aksje` / `Utbytte pr. aksje`) while both
  lack an identical partner (two different rows with fixed names, like «Resultat
  før skatt» and «Resultat etter skatt», give no warning). No file in
  `data/rapporter/` was touched.
- **Measured** (BWLPG, 320, 360, 390, 768, 1280 px, both themes, and a made-up
  company with six reports): horizontal overflow 0, tap targets under 44 px
  unchanged (the logo link at 320 to 768 px, nav links at 1280 px; the new pill
  is 44 px), CLS 0 before and after. BWLPG's page text goes from 864 to 1 074
  words, none removed; the other pages have the same text and markup.

Tests: `TestRapportUtvikling` (27) in `scripts/test_fetch_stocks.py`, and
`TestTolkVerdi`, `TestEndring`, `TestSerie`, `TestSerievarsel` (+37 tests in all)
in `scripts/test_kvartalsrapport.py`. On the old code all 37 new report tests error
out and 21 of the 27 page tests fail or error (the other six guard what must not
change).

## Design round 6: the report page (2026-11-26)

The design agent read `/aksjer/MPCC/rapporter/` (two reports) on 25 November and
found six faults. The owner said «fiks», so all six are built. Measured on a
regenerated copy at 320 to 1280 px in both themes (MPCC, CMBTO, BWLPG): no
horizontal overflow, CLS 0, tap targets as before.

- **Anchor jump.** `.rapport` has `scroll-margin-top: 7rem`. A jump to `#2026-q2`
  put the heading at y 19 under a menu that ends at y 92; it now lands at y 130.
  It sits in the page's main CSS, so all report pages get it.
- **«Forrige rapport» table on a phone.** It was stacked under 30rem: six rows
  were 982 px at 390 px, and «Endring» stood beside «Samme periode i fjor» though
  it is computed against «Forrige rapport». It is now an ordinary table in a
  `.tabell-ramme` with a fixed first column, like «Utvikling over tid». At 390 px
  it is 384 px high, and the column headings say what each column is. `data-p`
  stays in the cells but its `::before` is hidden.
- **«Utvikling over tid» needs three reports** (`SERIE_MIN_RAPPORTER`). With two
  it repeated the «Forrige rapport» column, and the Q2 figures stood three
  times. Pages with two reports lose the section and its jump pill. The data is
  unchanged.
- **The explanation stands right above the table** (`.tabell-forklaring`, in the
  newest report only, and only when the table has «Forrige rapport»), not under
  the intro. The tiles moved up 120 px: 390 px on MPCC, the same as CMBTO.
  `RAPPORT_FORKLARING` also says the change ignores one-offs such as ship sales
  (read the text above, look for adjusted profit) and that a dash in a cell means
  the figure is not in that report's summary.
- **Tiles.** «Utbetales» shows the payment date («17. des 2026», note «rundt,
  kvartalsvis») when `betaling_dato` and the ex-date are both ahead, otherwise
  the frequency as before. «per aksje» moved from the value to the note, so
  «0,04 USD» does not break over two lines.
- **Source.** The NewsWeb link is its own line («Kilde: børsmeldingen på
  NewsWeb», 44 px high), and a line under the tiles (`RAPPORT_RUTE_KILDE`) names
  the sources and links to `/metode/` and the stock page. It carries no number and
  no date: a date would move `lastmod` on every report page at each data run.
- **The rapport agent** (`.claude/agents/rapport.md`) keeps the same rows from
  quarter to quarter and writes an adjusted figure straight after the unadjusted
  one when the company gives it. MPCC's «Resultat» fell 34,9 % because Q2
  included 30,4 million dollars from ship sales, while «Justert resultat» fell
  7,4 %. The existing summaries are untouched (the gate is the only writer).

Not done from the report: the 15 to 17 px inline links in running text (the
breadcrumb, «Les mer om metoden») and the menu links at 1280 px (36 px, the same
on every page).

**Follow-up the same day, after the owner saw it on a phone.** Three of the
changes read worse than intended:

- **Hyphenation.** The fixed name column was 104 px with `hyphens: auto`, so
  «Justert re-sultat» and «Driftsinn-tekter» were split. Both report tables now
  use `hyphens: manual` and break only at spaces.
- **The explanation was 254 px of grey text before the first number.** It is
  now two sentences (37 words) as a footnote straight under the table.
- **«Endring» was off screen.** The column order is Nå, Endring, Forrige
  rapport, Samme periode i fjor, the header text wraps on a phone and cells have
  less padding. At 390 px the name, «Nå» and «Endring» are all visible; at 320 px
  «Endring» needs a scroll.

**Ads inside the report card are Google's.** Auto ads put a full-width unit
between «3. kvartal 2026» and «Lagt fram», and between «Utbyttet» and its
text, and the creative was a misleading «Last ned» download ad. That cannot be
steered from the page; it is reported and blocked in AdSense (Ad review
center), and fixed slots between the report cards need slot IDs from the owner.

Tests: `TestRapportsideDesign2511` (+2, one rewritten).

Tests: `TestRapportsideDesign2511` (9) and updates in `TestRapportUtvikling`.

## The SEO agent (`.claude/agents/seo.md`, 2026-11-26)

SEO had no owner. The maintenance agent looks at it every fifth week and only
reports, and the Search Console reading of 24 November was done by hand. `seo`
reads the data, proposes changes with a target and a way to measure them, and
follows up the next time.

- **Two sources.** A Search Console export the owner uploads in a session
  (Resultater, Eksporter, CSV), and the HTML in the repo, every time. Without an
  export the report says so at the top and gives no clicks, impressions or
  positions. An API feed was considered and left out: the repo is public, a
  scheduled job would put queries and positions where anyone can read them, and
  a session cannot hold a Google service-account key.
- **`scripts/seo.py --eksport FIL.zip [--mot FORRIGE.zip]`** reads the zip or a
  folder (English or Norwegian headers) and prints totals, figures per page type
  (`sidegruppe()`), rows with a low click rate for their position measured
  against the site's own median in the same position band (`lav_ctr()`), rows
  on positions 8 to 20 (`nesten_forsteside()`), and per-page change against an
  earlier export. It writes no file.
- **`scripts/seo.py --sider [--streng]`** reads every `index.html` the site
  publishes and reports titles over 60 characters, descriptions under 70 or over
  155, duplicate titles and descriptions, a missing or foreign canonical,
  noindex or redirect pages in the sitemap, sitemap entries with no page,
  indexable pages missing from the sitemap, JSON-LD that does not parse, pages
  without exactly one h1, and pages no other page links to. First run on
  26.11.2026: 60 titles over 60 characters (most of them stock pages, already
  known from `sjekk_titler.py`), five short descriptions, `/app/` with a
  canonical to the front page and outside the sitemap, and every report page
  with at least one link in.
- **Search Console data never goes into the repo.** Not in a commit, a PR
  description or this file beyond the aggregates already here. The report goes
  to the owner in the chat or a private Artifact page.
- **Analysis by default, building only on approval**, at most five changes per
  round, thought of as template changes in `fetch_stocks.py`. The stock-page
  titles stay as they are until the measurement of 16 December.
- Run it with «kjør SEO-agenten», and upload the export in the same message
  when there is one.

Tests: `scripts/test_seo.py` (14), in CI.

**Bing Webmaster Tools (2026-12-22).** `BingSiteAuth.xml` in the root proves
that the owner controls the site. Bing checks it again from time to time, so it
must stay; `MAA_MED` in `nettstedfiler.py` stops the deploy if it goes.

## SEO round 1 (2026-11-26)

From the SEO agent's first analysis (proposals 3 and 5, and the clean faults).
Search Console detail stays out of the repo; the report is a private page.

- **«Hva er ex-dato?»** `<title>` is «Ex-dato (ex-dag): siste kjøpsdag, kursfall
  og T+2 | exday.no» and the description says the last day to buy. H1, headline,
  og:title, `ARTIKLER` and the «Les også» links read «Hva er ex-dato? Siste
  kjøpsdag, kursfall og T+2». The URL is unchanged. The article still breaks
  the dash rule (18); that is the article agent's job. Measure this URL on its
  own, 28 days against 28, from late December.
- **`/rapportkalender/` links to every report page.** `lag_nylig_framlagt()`
  keeps the eight newest visible and adds a `<details>` «Alle N selskaper med
  oppsummert rapport» with one link per company to its newest period. Report
  pages had one internal link in, from the stock page.
- **FAQPage on the front page and `/faq/`** now carries the visible text word
  for word (six answers and one question differed). The front-page yield answer
  no longer carries a count marker, since JSON-LD cannot hold one.
  `TestSeoRunde2611.test_faqpage_staar_ordrett_paa_siden` checks every
  hand-written page.
- «Andre topplistor» is «Andre topplister»; the description of
  `/artikler/slik-vedtas-utbytte/` is under 155 characters.

Tests: `TestSeoRunde2611` (5).

**The front page lists 20 dividend stocks** (proposal 1, same day). The front
page ranks around 13 for «utbytteaksjer» and had no list of stocks.
`oppdater_forside_liste()` fills `<!--LISTE:START-->` / `<!--LISTE:SLUTT-->`
in `index.html`, above «Denne uka», from both `fetch_stocks.py` and
`regenerer_sider.py`.

- **The selection follows rules, not visits.** The repo is public, so there
  are no visit figures in it. `forside_utvalg()` takes the ten largest dividend
  payers by market cap, then the ten with the highest yield among the rest.
  Only stocks that pass `i_rangering()`, have dividend evidence and an annual
  rate that can be shown (`_arsrate_til_liste()`, the title's guards). A
  B-share is left out when the A-share is in. Sorted by yield.
- **It does not rotate on purpose.** A front-page link that comes and goes is a
  weaker signal than a fixed one; «Denne uka» is the part that changes.
- Columns: the stock (ticker and short name, one link), the annual rate with
  the frequency, yield, and the next ex-date or the usual ex-months
  («vanligvis mai», «hver måned»). The table is `.tabell-fast` and scrolls
  under 48rem with the stock fixed; from 768 px name and notes are inline.
  CSS at the end of `assets/style.css` («UTBYTTEAKSJENE PÅ FORSIDEN»).
- Measured in a regenerated copy: no page overflow at 320 to 1280 px, no tap
  target under 44 px, the section is 1 486 px tall at 390 px and 1 060 px from
  768 px. Measure the front page for «utbytteaksjer» 28 days against 28 from
  late December, separately from the ex-date title.

Tests: `TestForsideListe` (5).

## Design round 7: the front page (2026-11-27)

The owner found the front page messy after the list of 20 went in. The design
agent measured eight sections, five card surfaces, three left edges at 1280 px
and a list 1 486 px tall at 390 px with its last column cut on every row. All
eight proposals were built, one commit each:

- **Fixes:** a space before the frequency note («154,17 kr kvartalsvis»),
  44 px stock links from 768 px, and the article date in gray-500.
- **The list** is two groups from `forside_grupper()`: «Største selskaper» and
  «Høyest yield blant resten», `FORSIDE_LISTE_SYNLIG` (5) rows visible and the
  rest in a `<details>` («Vis fem til»), so all 20 links stay in the HTML. Side
  by side from 64rem. Under 48rem each row is a card with labels from CSS
  (`::before`), and the table head is kept for screen readers. The column is
  «Ex-dato», since most rows show the usual months. A line under the lists says
  when the numbers were fetched (`_hentet_oslo()`) and links to `/metode/`.
  Height at 390 px: 1 486 → 1 470 px, with every value visible; 572 px at 1280.
- **One width** (`max-w-5xl`) and `py-8 sm:py-10` on every section, the
  generated ones included. **One card** (`sektor-kort` classes) for sectors,
  tools and FAQ items; the white bands, the green «Alle sektorer» card and the
  green tag pills are gone, and so is the second link to `/aksjer/sektor/`.
- **Order:** hero, list, Denne uka, sectors, tools, articles, then the
  explanatory text and FAQ. The text was moved, not changed.
- **Dark theme by default on every page** (see «Dark mode» above).

Tests: `TestForsideListe` (+5 assertions).

## English pages, limited launch (`/en/stocks/`, 2026-11-28)

Google Trends showed little English search for Norwegian dividend stocks, so
the English version starts small and is measured before it grows: 30 stock
pages and an overview, indexed, with hreflang both ways. Decide after six to
eight weeks of Search Console data whether to extend to the whole catalogue
and the sector pages.

- **Which stocks:** since 2026-12-12 a rule, not a list (see «The English
  version for the whole catalog» below). The launch list of 30 is kept as
  `LANSERT` in `test_engelsk.py`, and none of them may lose its page.
- **How they are built:** `scripts/engelsk.py` reuses the Norwegian rule
  functions (`utbytte_i_tittel()`, `utbytte_perioder()`, `forrige_borsdag()`,
  `arsrate_merke()` in English as `arsrate_merke_en()`). Only words are new,
  and every translated value (sector, country, frequency, event type) is in a
  dictionary at the top, so a missing one fails a test instead of putting
  Norwegian on an English page. `generer_engelske_sider()` runs in both
  `fetch_stocks.py` and `regenerer_sider.py` before the sitemap, and removes
  pages for tickers that left the list. The data job commits `en/`.
- **Same look as the Norwegian page (2026-11-28).** The CSS, the page script
  (theme button, tab highlighting, back to top) and the price chart were moved
  out of `_aksje_side_html()` into `AKSJE_SIDE_CSS`, `AKSJE_SIDE_SKRIPT` and
  `kursgraf_html(ticker, kurs_hist, valuta, sprak)` (labels in
  `KURSGRAF_TEKST`). The Norwegian pages were checked byte for byte before and
  after. The English page uses them, plus `kurshode_en()`, `korttall_en()` and
  `faner_en()`, which mirror `_lag_kurshode()`, `_lag_korttall()` and
  `lag_aksje_faner()` with the same classes and section ids. Change the
  Norwegian header or tiles and the English copy must follow;
  `TestSammeUtseende` checks the parts are there.
- **Norwegian pages** carry hreflang and an «In English» line under the
  subtitle when the ticker is on the list. `/aksjer/` and `/en/stocks/` point
  at each other.
- **Tax for investors abroad** was checked on 2026-11-28 against
  Skatteetaten's pages on withholding tax and PwC for Bermuda, Cyprus and
  Singapore. No treaty rate is named, since Skatteetaten does not give a
  typical one.

### Translations: `scripts/oversett.py` and the `oversetter` agent

Only hand-written text is translated: the sector texts and the company texts.
Everything with a number is built in English from the data.

- `data/tekster_en.json` stores each translation with a checksum of the
  Norwegian source. When the Norwegian text changes, the English one is
  treated as stale and is not shown until it has been translated again
  (`oversett.py --ko` puts stale texts first).
- `--skriv` saves only when: the length is 0,85–1,6 times the source, there is
  no number or year that is not in the source, the HTML tags match (sector
  texts), the glossary (`data/ordliste_en.json`) is followed, and there are no
  words from `unngaa`, no Norwegian function words and no dashes.
- **Norwegian proper names** («Det norske oljeselskap», «Møre og Romsdal») go
  in `egennavn` in the glossary. The first batch removed a former company name
  to get past the gate. A name is a fact, so it must never be dropped.
- `oversett.py --sjekk --streng` runs in CI.
- Translating found real faults in the Norwegian texts. The Finans sector text
  said the reverse of how savings banks work (fixed in #198). Read the
  agent's report on the sources, not only its list of saved texts.

Tests: `scripts/test_engelsk.py` (16).

## The fixer agent (`.claude/agents/fikser.md`, 2026-10-18)

The maintenance and tallkontroll agents only report, and their findings waited
until someone set aside a session: STST sat for six days after the maintenance
agent had found the cause. `fikser` closes that gap. It reads both report pages,
sorts each finding (already fixed, fixable, the owner's, waiting for a date,
wrong, unverifiable), and fixes at most five per round in one pull request.

What it must do before changing anything, because the reporting agents are
sometimes wrong (BOR on 18.10, SalMar and Bakkafrost in September):

- reproduce the finding from `aksjer.json`, the NewsWeb notice or the page;
- simulate a rule change against all rows and list every stock that moves;
- write a test that fails before the fix, and keep the two or three copies of a
  rule in step;
- leave generated files alone, never choose between two defensible readings
  (WEST), and never merge its own PR.

Run it in a session with «kjør fikser-agenten». As a routine it needs the
repository attached with write access in the routine's settings on claude.ai,
like the other two would to open pull requests.

## Ex-dates come from Oslo Børs — Yahoo and DNB do not tell the exchanges apart (2026-09-24)

**EQNR showed the New York ex-date.** Equinor's own notice to Oslo Børs reads
«Ex-date Oslo Børs: 13 November 2026» and «Ex-date New York Stock Exchange:
16 November 2026». We showed 16 November — and from 11 to 23 September we
showed **25 November, the payment date**. Anyone buying on Oslo Børs on 13–15
November expecting the dividend would not have received it. EQNR is the most
widely held stock in Norway.

Two causes, and the second would have survived fixing the first:

- **Neither Yahoo nor DNB Markets distinguishes between exchanges.** For a
  dual-listed company either may return the foreign date.
- **The Yahoo/DNB merge let the *later* date win** (`dnb_ex > aksje["ex_dato"]`).
  With dual listings, the later date is exactly the foreign one.

`hent_newsweb_ex_dato()` reads the «Key information relating to the cash
dividend» notice and runs **after** the DNB merge, so the exchange's own
statement has the last word. `_parse_ex_dato()` discards a label naming another
exchange and prefers one naming Oslo — order in the notice does not decide.
The payment date is taken from the same notice.

First dry run over all 155: EQNR corrected 16 → 13 November, and **HUNT and
ELO got ex-dates we had never shown** — HUNT's was five days away.

Scope, measured 2026-09-20: 49 % of the catalog has such a notice with an
ex-date, but NewsWeb's archive only reaches back ~16 months. So this gives the
*next* ex-date, never the multi-year history — `utbetalingsmaaneder` and
`frekvens` still come from Yahoo's series.

**Parser traps, each found by reading real notices:** «Ex date» without a
hyphen; «August 26, 2026» (month first, WAWI) next to «13 November 2026»;
«Ex-date Oslo Børs:» with text before the colon; «Payment date: o/a …» and
«from …»; abbreviated months («Apr», «Sept.»). Month names match as a
**prefix** — truncating to three letters turned «Aprilis» into April.

**Found the day after it went live** (2026-09-24): numeric dates
(«Ex-date: 23.06.2026», SalMar), «Payment date: on or about …» (STST),
«expected on …» (CMBTO), and a label naming *both* Oslo and another exchange
(«Ex-date on Euronext Belgium and Euronext Oslo Børs», CMBTO) — which the
first version discarded because it named a foreign exchange. A label is now
dropped only if it names another exchange **and not Oslo**. ATEA, SALM and
SATS parse since; AFK writes «Ex-date: 13 May» with no year and is left
alone on purpose — guessing the year is worse than showing nothing.

**Cost is bounded.** `_newsweb_meldinger()` caches the message list per run —
rapport_dato, the dividend split and the ex-date read the same list, which was
fetched up to three times per ticker. Only notices from the last 270 days are
opened, and the walk stops at the first ex-date already passed. ~99 message
fetches per run. Tests: `TestParseExDato`, `TestHentNewswebExDato` (16).

### One notice, several payments — and dividends not yet approved (2026-09-26)

Found by the `tallkontroll` agent on its first run:

- **Only the first payment in a notice was read.** Telenor announced NOK 5,00
  (May) and 4,70 (ex 15 October) in one notice; Public Property Invest four
  quarterly tranches. When the first ex-date had passed, `hent_newsweb_ex_dato()`
  returned nothing — PUBLI showed «—» three days before its next ex-date.
  `_parse_utbetalinger()` splits on «Dividend amount:» / «Tranche N:» and
  `neste_utbetaling()` returns the first ex-date today or later.
- **A proposal read as a fact.** GOD and HUNT said «kjøp innen … for å motta
  utbytte» about dividends the general meeting had not voted on. The notice's
  «Date of approval» plus wording like «subject to approval» sets
  `ex_forbehold` (the meeting date). `ex_forbehold_gjelder()` / `exForbeholdGjelder()`
  re-check it against today at render time, so it lapses by itself after the
  meeting. A passed approval date means approved — Telenor's notice says
  «proposed» and was approved 19 May.
- **The DNB override wrote the announced amount into `siste_utbytte`.** The app
  labels that field «Siste utbytte»; GOD showed 2,00 when the last payment was
  0,50. The announced amount now goes to `annonsert_utbytte` (+ `annonsert_ex`,
  shown only when it matches the displayed ex-date). While the dividend is
  unapproved, `utbytte_per_aksje`/`utbytte_yield` are restored to their
  pre-override values — GOD's 14 % came from a proposed one-off × frequency.
  After approval the old behaviour returns; that remaining case is Sjekk 10's.
- «Expected on or about» (HUNT) is now a valid date prefix, and «distribution»
  titles are read (ENH: ex 9 November, never shown before).
- Frequency overrides in `tickers.json`: NORBT, SB68 and SOAG are annual payers
  whose one extra dividend in autumn 2025 made them «Halvårlig»; AKVA is
  semi-annual, not quarterly.
- **KOG is «Årlig» (2026-11-21).** The dividend for 2023 was paid in two
  halves (May and October 2024). The autumn 2025 payment of 2,40 kr was an
  «additional dividend» (652620), and the dividend for 2025 came in one go in
  April 2026: 2,20 kr ordinary plus 3,50 kr special (665028). As «Halvårlig»
  the page showed last year's 4,40 kr. With «Årlig» the paid-12m rule takes
  the special out and gives the ordinary 2,20. The specials were left out
  of `saerutbytte` then, on the wrong reading that the 2024 notices do not split
  the amount. They do; see «Special dividends for KOG, GJF, AKSO and SRHA
  (2027-01-01)». The first data run still showed 4,40, for two reasons. The payment round
  kept October 2025 for its 45 days of slack (until 23 November), so an
  annual payer had two payments. And the 5,70 paid was 29,5 % above 4,40,
  under the 30 % that decides whether NewsWeb is asked at all: the special
  hid the cut. `stor_enkeltutbetaling()` now also asks when one payment is at
  least `ENKELT_STOR` (1,25) times an ordinary one. Simulated on 21.11: seven
  more stocks asked (about 40 s), none moved; asking all 80 without the
  deviation test cost 170 s a run.

Tests: `TestUtbetalingerIMelding` (7) and `ui.test.js`.

## Detecting Outdated Tickers (delisted / renamed / acquired)

`scripts/sjekk_utdaterte.py` catches tickers that have gone stale because the company was
delisted, renamed, acquired or merged. Without it these failures are **silent**:

- `fetch_stocks.py` uses the name from `tickers.json` and never compares it against the name
  Yahoo Finance actually returns → renames are invisible.
- When a fetch fails, the pipeline falls back to the previous run's data indefinitely →
  delistings are invisible.

Historic incidents this covers: STRO/SNI and VENDA/VEND duplicates, the phantom ODLD ticker,
COOL's delisting in Jan 2026, and ABL Group → Aqualis (AQUA) in Jun 2026.

### How it works

`fetch_stocks.py` writes per-ticker diagnostics to `data/hentelogg.json` on every run
(Yahoo's own company name, market cap, last trade date, success/failure). `sjekk_utdaterte.py`
reads that log, compares it against state from earlier runs in `data/ticker_status.json`, and
writes alerts to `data/ticker_varsler.json`.

**State is measured in days, not runs**, so thresholds mean the same thing regardless of how
often the workflow fires.

### Checks

| Check | Trigger | Severity | Needs history |
|---|---|---|---|
| `duplikat_ticker_yf` | Two entries share a `ticker_yf` | kritisk | No |
| `duplikat_navn` | Two entries share a company name | kritisk | No |
| `ingen_data` | In `tickers.json` but no row in `aksjer.json` | kritisk | No |
| `identiske_data` | Two tickers with identical price/dividend/52w | kritisk | No |
| `navneendring` | Yahoo's name differs from ours (<60 % similar) | advarsel → kritisk after 2 days | Yes |
| `mulig_avnotering` | No successful fetch for 7 days | kritisk | Yes |
| `hentefeil` | No successful fetch for 3 days | advarsel | Yes |
| `fastfrosset_kurs` | Last trade ≥ 5 trading days ago | advarsel | No |
| `markedsverdi_borte` | Market cap disappeared since last run | advarsel | Yes |
| `ikke_pa_bors` | Ticker missing from Euronext's own instrument list | kritisk | No |
| `ubrukt_symbolkart` | `EURONEXT_SYMBOL_MAP` entry points at a ticker we no longer carry | advarsel | No |
| `vedvarende_hentefeil` | No successful fetch for 7 days **but Euronext confirms the listing** | advarsel | Yes |
| `feil_borssuffiks` | `ticker_yf` does not end in `.OL` — another exchange, another currency | kritisk | No |
| `feil_hjemsted` | `inkorporeringsland` differs from the ISIN country in Euronext's list | kritisk if it flips EØS, else advarsel | No |
| `feil_bors` | `bors` differs from Euronext's market (Growth vs Oslo Børs/Expand) | kritisk | No |
| `ask_mot_hjemsted` | `ask_egnet` true outside EØS (kritisk), or false/null inside it (advarsel) | see left | No |
| `feil_selskapsform` | Legal form in our `navn` differs from Yahoo's (AS vs ASA, Ltd …) | advarsel | No |

The six checks that need no history work from the existing data files, so the script is useful
on the very first run — before any `hentelogg.json` exists. `ikke_pa_bors` additionally needs
the Euronext download to succeed; without it the check returns nothing at all (see below).

### Name comparison

`normaliser_navn()` strips legal forms (ASA, Ltd, PLC, Holding …) before comparing, so
"Equinor ASA" vs "Equinor" is a match. Share-class markers are **preserved** — "Wilh. Wilhelmsen
Holding" and "… Holding B" must not collapse to the same string. A prefix match counts as
identical, since Yahoo is often more or less verbose than our catalog.

### `ikke_pa_bors` — ask the exchange, not Yahoo (added 2026-09-11)

Every check above infers a delisting from **absence of data**: no successful fetch for N days,
a market cap that vanished, a price that stopped moving. That inference is unreliable in both
directions, and the KMCP episode showed why — a six-day fetch failure looked damning, but six
unquestionably live tickers failed identically the same day, and a control query to Yahoo for a
ticker known to be trading also answered «No data found, symbol may be delisted».

Euronext publishes the list itself. `hent_euronext_noteringer()` in `fetch_stocks.py` reads the
same CSV that `hent_euronext_priser()` already downloads (`EURONEXT_CSV_URL`, MICs
`XOSL,MERK,XOAS` — roughly 294 instruments) and returns `{our_ticker: name}`. A ticker that is
in `tickers.json` but not in that list is not failing to fetch; it is **not listed**. That is a
fact, not an inference, so the alert is `kritisk` on the first run.

Three guardrails, all load-bearing:

- **`None` means "we don't know", not "nothing is listed".** `_les_euronext_csv()` returns
  `None` on any network or parse failure, and `finn_ikke_pa_bors()` returns `[]` for a falsy
  list. Without this, one failed download would report the entire catalog as delisted.
- **`MIN_NOTERINGER = 100`.** A truncated or reshaped response that still parses is treated the
  same way as a failure. 294 instruments against a floor of 100 leaves ample headroom.
- **The check is one-directional on purpose.** 59 companies on Euronext's list are absent from
  our catalog, and they are growth companies that pay no dividend — flagging them would be pure
  noise. We only ask about tickers we already carry.

`EURONEXT_SYMBOL_MAP` translates the six symbols where Euronext and our catalog disagree
(`ENTRA→ENTR`, `DOFG→DOF`, `VISTN→VISTIN`, `MORG→SBMO`, `RING→SRHA`, `STRO→STRONG`). A stale
entry there would silently suppress an `ikke_pa_bors` alert for the ticker it names, so
`ubrukt_symbolkart` flags any entry whose target is no longer in `tickers.json`. That map had
five stale entries when it was audited — the price fallback had been quietly broken for NORBT,
JAREN and SNI.

**First run found five genuine delistings**, each verified against Euronext or company
announcements before removal (160 → 155 tickers):

| Ticker | Fate |
|---|---|
| FLNG | Delisted from Oslo Børs 16 Sep 2025, trades on NYSE only |
| GOGL | Merged into CMB.TECH, delisted Aug 2025 — `CMBTO` covers it |
| TIETO | Delisted from Oslo Børs 29 Jun 2026 |
| WILS | Delisted March 2023 — over three years of stale data served |
| SBVG | SpareBank 1 Sørøst-Norge merged into SpareBank 1 SR-Bank 1 Oct 2024 → **SpareBank 1 Sør-Norge**, which we carry as `SB1NO` |

WILS is the one to remember: every existing check had been looking at it for three years and
none of them said anything, because the fallback data kept the page looking alive.

> **Correction (2026-09-12).** This table first said «SBVG — SpareBank 1 BV merged into
> SpareBank 1 Sørøst-Norge». That is the wrong merger. SpareBank 1 BV *was* the acquiring
> bank when it combined with Sparebanken Telemark in June 2021, and the resulting bank —
> SpareBank 1 Sørøst-Norge — kept trading under `SBVG`. The ticker died in the *next*
> merger, into SpareBank 1 SR-Bank on 1 October 2024, forming SpareBank 1 Sør-Norge.
> That also explains the `SRBNK` removal on 2026-08-30 «as a duplicate of SB1NO»: both
> legacy tickers resolve into the same merged bank. Written from memory the first time and
> checked against sources only when it was going on a public page — which is the argument
> for checking first.

### The list must also be able to *clear* a ticker

Adding the check exposed the mirror-image bug. DOF had failed to fetch for seven days and was
reported as `mulig_avnotering` — «Sjekk om selskapet er avnotert … Fjern oppføringen» — while
sitting in the very Euronext list the new check had just downloaded. Acting on that advice would
have deleted a company that demonstrably trades. It is the same faulty inference that nearly
removed KMCP, now with the disproof already in memory and unused.

`vurder_ticker(..., pa_bors=...)` takes the confirmation. It is **three-valued**: `True` means
Euronext lists it, `None` means we have no list (`--uten-nett`, a failed download, or a response
under `MIN_NOTERINGER`). `False` never reaches it — that case is `ikke_pa_bors`. When the listing
is confirmed:

- `mulig_avnotering` (kritisk) becomes `vedvarende_hentefeil` (advarsel), whose `forslag` opens
  with «Ikke fjern tickeren» and points at `ticker_yf` and at whether several tickers failed
  together — which is what a Yahoo outage looks like.
- `aldri_hentet` stops escalating to kritisk. A ticker that trades but has never fetched is a
  wrong `ticker_yf`, which is exactly what JAEDR→JAREN turned out to be.

With `None` both keep the old critical wording, so an offline run is no less cautious than
before. After this change a full run over 155 tickers reports **no critical alerts at all**:
the five real delistings are gone from the catalog and the one remaining failure is correctly
described as a fetch problem.

### Running manually

```bash
python scripts/sjekk_utdaterte.py            # normal run, always exits 0
python scripts/sjekk_utdaterte.py --streng   # exit 1 on critical alerts
python scripts/sjekk_utdaterte.py --tort     # analyse without writing state files
python scripts/sjekk_utdaterte.py --uten-nett    # skip the Euronext download
python scripts/sjekk_utdaterte.py --issue-tekst  # markdown body for the GitHub issue
```

### Automatic execution and alerting

Runs in `update-og-deploy.yml` after `valider_data.py`. It **deliberately does not block the
deploy** — a renamed company must not stop price updates. Instead:

1. Alerts go to the GitHub Actions job summary as a markdown table.
2. The `Varsle om utdaterte aksjer` step keeps a single issue (label `utdaterte-aksjer`)
   up to date, and **closes it automatically** once all critical alerts are gone.

Tests live in `scripts/test_sjekk_utdaterte.py` (stdlib `unittest`, no network, no pytest):

```bash
python scripts/test_sjekk_utdaterte.py
```

---

## Known Yahoo Finance Data Quality Issues

This section documents recurring patterns where Yahoo Finance returns incorrect or misleading dividend data. These root causes are important to understand when investigating yield discrepancies (e.g. "our app shows 16% but Nordnet shows 10%").

### 1. Mixed-period payment stacking (WAWI-type)

**Symptom:** `utbytte_per_aksje` is inflated — roughly equal to the sum of the most recent two payment events from different periods.

**Root cause:** Yahoo's `dividendRate` sums recent payment events across calendar year boundaries. For stocks that pay semi-annually (one NOK payment in autumn + one USD payment in spring), Yahoo sums e.g. H2-2025 (NOK) + Q1-2026 (USD→NOK) and presents this as the "annual rate". Since `trailing_annual` (our cross-validation reference) computes the same sum, the 50%-deviation check doesn't catch it.

**How to detect:** `utbytte_per_aksje` ≈ `siste_utbytte` + previous period's `historiske_utbytter` entry. Nordnet shows a significantly lower current yield.

**Script mitigation:** Cross-validation now uses the last complete calendar year total as primary reference (not trailing 12 months). Also: `utbytte_per_aksje` is rounded to 2 decimal places on storage.

**Affected stocks:** WAWI (canonical example), potentially other mixed NOK/USD payers.

### 2. Dollar dividends are shown at today's rate (corrected 2027-01-01)

**Root cause.** For many companies that declare in dollars, Yahoo multiplies the
whole dividend history by *today's* USD/NOK rate. This file said the opposite
until 1 January 2027. Fixed by `regn_om_dollarutbytte()`, see «Dollar dividends at
the rate of the ex-date (2027-01-01)» at the end.

### 2b. Frequency derived from a disturbed dividend series

**Symptom:** `frekvens` is wrong — the stock pays monthly but is listed as quarterly, or similar.

**Root cause:** `frekvens` is not fetched; it is *derived* by `frekvens_label(div_count)`
counting how many payments Yahoo returns in the trailing 12 months (3–9 → Kvartalsvis).
A corporate action that breaks the series, or payments Yahoo simply has not recorded,
silently changes the count and therefore the label.

**Why it matters more than it looks.** The value is not shown once — it drives the
subtitle, the nøkkeltall table, the investor-profile badge and its cash-flow blurb, the
FAQ answer, the `FAQPage` JSON-LD, and the frequency sentence inside `beskrivelse` that
`lag_beskrivelse()` builds. One wrong label is six wrong statements per page plus the app.

**Fix:** set `"frekvens"` on the entry in `tickers.json`. `FREKVENS_OVERSTYRT` in
`fetch_stocks.py` and `frekvens_map` in `regenerer_sider.py` both read it, so the
override survives the next full fetch. Use it only when you have confirmed the real
schedule from the company or Oslo Børs — it silences the derivation entirely.

**Verify with intervals, not counts.** When auditing this field, measure the median
number of days between payments — counting payments in a 12-month window is the very
thing that fails. A full audit of all 163 on 2026-08-27 (155 reachable before Yahoo
rate-limited at HTTP 429) found exactly one further error this way, and correctly left
AFK, VEND and MGN alone — all three changed dividend policy, so today's label is right.

**Incident (fixed 2026-08-27).** `SATS` pays **semi-annually** — 1 Sep 2025, 4 Mar 2026,
24 Aug 2026, roughly 180 days apart — but the 12-month window caught three of them and
the `>= 3 → Kvartalsvis` threshold made it quarterly. The frozen description in
`tickers.json` still read «utbetales halvårlig», so the label had drifted away from a
value that was once right. Any semi-annual payer can hit this whenever the window edge
catches a third payment.

**Incident (fixed 2026-08-27).** `2020` (2020 Bulkers) pays **monthly** but showed
«Kvartalsvis». Its dividend series is disturbed by a large capital distribution in
May 2026 — the price fell from 117,02 to 3,01 in one week. The same event leaves the
other figures on that page unreliable (`133,57 NOK` for 2026, `52-ukers høy 152,00`,
`5-årssnitt yield 16,91 %`, `P/E 0,1`, `+55,9 %` growth); these are now flagged by
Sjekk 6 in `valider_data.py` rather than passing silently.

### 3. Annualization inflation of single payment

**Symptom:** `utbytte_per_aksje` = `siste_utbytte` × payment_frequency_multiplier (2 for halvårlig, 4 for kvartalsvis), and this annualized value is much higher than the previous full year's total.

**Root cause:** Yahoo annualizes the most recent individual payment by multiplying by the assumed payment frequency. If a company recently raised its dividend significantly (e.g. KOG from ~1.1 NOK/quarter to 5.7 NOK/quarter), the annualized Yahoo figure (22.8) will be much higher than the previous year's total (4.4). This can be correct (genuine raise) or inflated (one-time special payment).

**How to detect:** `frekvens == "Kvartalsvis"` or `"Halvårlig"` and `utbytte_per_aksje` ≈ `siste_utbytte × freq_multiplier`. Compare against `historiske_utbytter` last full year.

**Affected stocks:** OET (quarterly tanker dividends), KOG (quarterly defense growth), SUBC (semi-annual offshore), others.

**Script mitigation:** Cross-validation now compares against last complete calendar year (not just trailing 12m), which will flag cases where the annualized rate is >50% higher than the prior full year.

### 4. Missing historical data (snitt_yield_5ar = None)

**Symptom:** `snitt_yield_5ar = None` or 0, and `historiske_utbytter = []`.

**Root cause:** `hent_historiske_utbytter()` requires both `dividends` and `hist_prices` to be non-empty. If `hist_prices` fails to fetch (network error, API limit), the function returns `[], 0.0`. Without `snitt_yield_5ar`, the sanity check (yield > 3× snitt) is bypassed, allowing inflated yields to pass through.

**Script mitigation:** The sanity check now falls back to `trailing_annual / pris × 100` as effective snitt when `snitt_yield_5ar = 0`.

**Affected stocks:** GOGL, FLNG, COOL (USD-reporting companies with potential hist_prices fetch issues).

### 5. payout_ratio artifacts

**Symptom:** `payout_ratio` shows values like 1197%, 1333%, 687%.

**Root cause:** When EPS is near zero or negative, Yahoo's payout_ratio = dividend/EPS produces huge values. These are mathematically correct but meaningless for users.

**Fix:** Values ≥ 500% are zeroed out in the data pipeline. (The bound is inclusive: with `> 500`, exactly 500.0% slipped through and rendered, while 500.1% became "—" — the more extreme the value, the less the user was told.)

**Since 2026-12-22** Yahoo's `payoutRatio` is not read at all, see «Payout is our own rate over earnings» at the end of this file.

**⚠️ `payout_ratio == 0` means UNKNOWN, not LOW.** It is the value for both "Yahoo gave us nothing" and "the number was implausible and we zeroed it". Any branch that treats low payout as a positive signal **must** guard with `payout > 0`. This bit us once: the "høy yield"-investor blurb read `payout > 80 ? warn : 'payout ratio indikerer at utbyttet er håndterbart'`, so six stocks with unknown payout were told their dividend was manageable — an unfounded reassurance built from missing data. Fixed in both `assets/ui.js` and the SEO template in `scripts/fetch_stocks.py`; the same pattern is easy to reintroduce.

### 6. «P/E» was Yahoo's forward P/E for loss-making companies (fixed 2026-12-21)

`hent_aksje()` read `trailingPE or forwardPE`. Yahoo gives no `trailingPE`
when the last twelve months' result is negative, so 21 pages showed an
analyst estimate under the label «P/E»: HSPG «P/E 45,2» beside its own
report's minus 4,10 kr per certificate, HEX 24,4 beside a loss, VEND 23,5
with `trailingEps` −15,85. `pe_fra_info()` now takes `trailingPE` only and
gives 0, shown as «—» on the page and in the app. The payout correction
(`payout_fra_pe`) then has no P/E to work from on those stocks, which is
right: a forward EPS says nothing about the payout of the last year.
Values already in `aksjer.json` change on the next successful fetch; a row
reused from a failed fetch keeps the old figure until then.
Tests: `TestPeUtenAnslag` (4).

### Historical yields design decision

**`historiske_utbytter.yield` is computed at the CURRENT stock price**, not the historical year-end price. This is a deliberate design choice for display consistency: a user comparing "2023 yield" to "current yield" is comparing at the same price base. This means:
- Historical yields will look different from what a 2023 investor actually earned
- For stocks with large price changes (HUNT: collapsed, KOG: tripled), historical yields may appear extreme
- `snitt_yield_5ar` is the average of these current-price-adjusted historical yields

### Duplicate tickers in tickers.json

**Each `ticker_yf` must be unique** — if two entries share the same `ticker_yf`, both will receive identical data from Yahoo Finance. Known incidents:
- **STRO** (removed 2026-04-15): duplicate of SNI (Stolt-Nielsen)
- **VENDA** (removed 2026-04-15): duplicate of VEND (Vend Marketplaces)
- **ODLD** (removed 2026-07-03): phantom `ODLD.OL` entry — Odfjell Drilling's real Oslo Børs ticker is **ODL**. The old **ODL** entry was mislabelled as "Odfjell SE"; corrected to **Odfjell Drilling Ltd** (sektor Energitjenester). Odfjell SE remains as **ODF** (A-aksje) + **ODFB** (B-aksje, added 2026-07-03).

### Ticker corrections / delistings (2026-07-03)

- **COOL** (removed): Cool Company delisted from Oslo Børs 20 Jan 2026 (merged into EPS Ventures, cash $9.65/share).
- **ABL → AQUA**: ABL Group ASA renamed to **Aqualis ASA** (new ticker `AQUA`, effective 17 Jun 2026). `ticker_yf` updated to `AQUA.OL`.

### Ticker corrections / delistings (2026-08-09)

Found by the first run of `scripts/sjekk_utdaterte.py` — all six had been failing
silently, some for over three years, while the fallback logic kept serving old data.

- **JAEDR → JAREN** (corrected, not removed): Jæren Sparebank is still listed and trading.
  The ticker was simply wrong — Oslo Børs uses `JAREN` (ISIN NO0010359433), and `JAEDR.OL`
  resolves to nothing. This *restores* a stock that had been missing from the site.
- **FKRAFT** (removed): Fjordkraft Holding ASA renamed to **Elmera Group ASA** on
  26 Apr 2022. `ELMRA` was already in the catalog, so this was a stale duplicate.
- **HDLG** (removed): Höegh LNG Holdings delisted from Oslo Børs in May 2021, taken
  private by Larus Holding (Leif Höegh & Co / Morgan Stanley Infrastructure Partners).
  Not to be confused with **HAUTO** (Höegh Autoliners), which is a separate live company.
- **NOFI** (removed): Norway Royal Salmon merged into SalMar, delisted 8 Nov 2022.
  `SALM` covers it.
- **TOTG** (removed): phantom entry — listed as "Tidewater Inc.", a NYSE company (`TDW`).
  `TOTG.OL` has never existed on Oslo Børs. Same class of error as the old ODLD entry.
- **WALWIL** (removed): duplicate of **WAWI** (Wallenius Wilhelmsen ASA) with an identical
  company name but a dead `ticker_yf`.

All six were also listed in `sitemap.xml` while having no page on disk, so the live sitemap
advertised six 404s. `generer_sitemap()` now requires the page to exist on disk before
including a ticker — a transient fetch failure still keeps yesterday's page in the sitemap,
but a permanently dead ticker drops out.

When adding new tickers, always verify `ticker_yf` is unique in `tickers.json`, and confirm the ticker/name matches the current Oslo Børs / Euronext listing (companies get renamed, merged and delisted).

### KMCP → BINT (corrected 2026-09-10, name fixed 2026-09-11)

`KMC Properties ASA` (KMCP) merged with BEWI Invest AS. KMCP was the surviving
legal entity, but the combined company was renamed and admitted to trading under
the ticker **BINT** on 27 April 2026 — a Norwegian industrial owner with a
portfolio in industrials, real estate and seafood, headquartered in Trondheim.
Same class of correction as JAEDR→JAREN and ABL→AQUA: a rename, not a delisting.

The stored row was worth deleting rather than carrying over. A reverse share
split and ISIN change in February 2026 had left Yahoo's history unusable:
`siste_utbytte` sat at 6958,03 on a 24,80 kr share (the figure Sjekk 8 in
`valider_data.py` had been flagging), market cap was 0, and
`historiske_utbytter` was empty. `beskrivelse_fakta` still described the old,
emptied-out property company.

**The company is `Bevest ASA`, not `BEWI Invest ASA`.** It was entered under the
latter on the day of the correction, from the merger announcement. The name was
changed later: the general meeting of June 2026 adopted «Bevest», registered on
8 June (NewsWeb 675615). (This file said until 2026-12-12 that the name changed
at listing; the company text had it right.) The first successful fetch settled it: Yahoo returns
«Bevest ASA» and Euronext lists it as «BEVEST», and two independent sources
agreeing beats an inference from the merger documents. Fixed in `tickers.json`
the next day.

Note the shape of that: the ticker was right, the row was clean, every check
passed — and the name was still wrong for a day, because it had been *derived*
rather than read off the exchange. `navneendring` is what caught it, one run
later, exactly as designed.

`BEWI ASA` (the packaging company) stays in the catalog as a separate listing —
Bevest is its owner. That is **not** a `duplikat_navn`: that check keys on the
exact normalised name, so «bewi» and «bevest» are different entries. The prefix
rule that would have collapsed «bewi» and «bewi invest» belongs to
`navneendring`, which compares our name against Yahoo's — another reason the
corrected name is the safer one to carry.

> ⚠️ **A failed fetch is evidence of nothing in either direction.** KMCP's fetch
> had been returning «Yahoo returnerte verken selskapsnavn eller kurs» for six
> days, which looks damning — but **six other tickers failed the same way on the
> same day**: DOF, FLNG, GOGL, SBVG, TIETO and WILS. Querying Yahoo directly
> proves nothing either: a control query for a ticker known to be trading came
> back «No data found, symbol may be delisted» too.
>
> The sequel is the real lesson. Of those six, **DOF is alive and the other five
> were genuinely delisted** — FLNG, GOGL, SBVG, TIETO and WILS were all removed
> the next day once `ikke_pa_bors` asked Euronext instead of inferring from the
> failure. So the same silent signal covered one false alarm and five real
> delistings, and nothing in the failure itself separates them. Verify against
> Euronext's instrument list or the company's own announcements before removing
> anything — every removal listed above was checked that way.

---

## `/avnoteringer/` — where removed tickers go to stay useful

When a ticker is removed from `tickers.json` its page is deleted, and everything
we learned verifying the removal disappears with it. Someone searching «hva
skjedde med Rana Gruber» then gets nothing from us, even though we checked the
answer against the company's own announcements.

`avnoteringer/index.html` is a hand-written page holding that knowledge: what
happened to each removed company, and what a holder should do about it. Two
tables — renamed (still trading, new ticker) and gone from Oslo Børs — plus a
section on the four outcomes a holder can face (cash buyout, share merger,
voluntary delisting with the shares still trading abroad, and dissolution).

**Add to it in the same commit that removes a ticker.** That is the moment the
facts are verified and fresh; a week later they have to be looked up again.

> ⚠️ **One page, never one per ticker.** A page per delisted company would rank
> better individually and would be exactly the scaled-content pattern that got
> the site rejected twice. Twenty thin pages about dead companies is the
> temptation to refuse.

**No numbers that drift** — the page carries only fixed historical facts
(delisting dates, exchange ratios, cash-per-share). Nothing derived from the
current dataset, so it never goes stale.

The URL is registered in `generer_sitemap()` and linked from `/utforsk/`. An
orphan page in the sitemap is a weak signal, so any future page needs both.

**Verify before publishing, not after.** Writing this page surfaced an error in
CLAUDE.md's own delisting table: SBVG was recorded as «SpareBank 1 BV merged
into SpareBank 1 Sørøst-Norge», which is the wrong merger entirely — see the
correction note in the `ikke_pa_bors` section. It had been written from memory
and only checked against sources when it was about to become public. The
sources are one search away; use them the first time.

---

## Dark mode: two failure modes, both silent (fixed 2026-09-13)

Reported as «/verktoy/ loses dark mode». It turned out to be two separate
bugs, and the reported page had the *milder* of the two.

**1. The wrong key.** `uke/`, `personvern/` and `bevegelser/` read
`localStorage.getItem('theme')` — the English word. Everything else on the
site writes `'tema'`. Those three pages therefore kept a private theme state
that nothing else ever wrote, so dark mode set anywhere else simply did not
apply. `utbyttekalender/` read *both* keys as a fallback, which hid the same
mistake behind a working page.

This is already the documented rule («Dark mode via
`localStorage.getItem('tema')` (ikke `theme`)»), and it was still wrong in
four places. Grep for `'theme'` before adding a page.

**2. The script after `</head>`.** Six pages — the four under `verktoy/`,
plus `utbyttekalender/` and `innstillinger/` — ran the theme init *inside
`<body>`*, wired together with the burger menu and the toggle. The class was
applied, so it looked correct in a static check; but the body had already
painted in light mode, so the reader saw a white flash on every load.

**Every page that uses `dark:` classes needs this exact line in `<head>`,
before any stylesheet:**

```html
<script>(function(){if(localStorage.getItem('tema')!=='light')document.documentElement.classList.add('dark');})()</script>
```

**Dark is the default (2026-11-27).** A visitor who has not chosen a theme
gets dark mode on every page, as the front page already did. Only a saved
`tema = 'light'` gives light. The app (`ui.js`) uses the same default.

Keep the rest of the theme code where it is — the toggle and burger menu need
the DOM. Only the class-setting has to be early, and running it twice is
harmless.

**How to check it, since neither bug shows up in a grep for correctness.**
Measure `getComputedStyle(document.body).backgroundColor` at `waitUntil:
'commit'` with `tema=dark` preset, and compare against the settled value. A
page that paints light first returns `rgba(0, 0, 0, 0)` or a light colour at
that point. All pages with `dark:` classes now return the dark value on the
first frame; `app/index.html` is included, even though `ui.js` handles the
theme correctly afterwards.

### `scripts/sjekk_tema.py` — because the rule already existed and still broke

The «use `'tema'`, not `'theme'`» rule was written in this file *before* the
bug, and was violated in four places anyway. A rule nobody measures does not
hold, so it is now a check rather than a paragraph:

```bash
python scripts/sjekk_tema.py            # report, always exits 0
python scripts/sjekk_tema.py --streng   # exit 1 on any fault
```

It flags three things per page, and only for pages that actually use `dark:`
classes — a page with no dark mode has none to lose:

| Fault | What it means |
|---|---|
| `leser 'theme'` | The English key. Flagged even when `'tema'` is read beside it, since the dual-key fallback is exactly what hid this last time |
| `temaskript ligger etter </head>` | The class is set, but after the body has painted |
| `ingen temainitialisering` | Nothing reads the key at all |

It matches on the *key and the `classList.add`*, not on the exact one-line
spelling, because `personvern/` writes the same init across several lines and
additionally honours `prefers-color-scheme`. A check that locked the
formatting would have reported that correct page as broken — it did, on the
first attempt, and the page was fine.

`setItem` alone does not count as initialisation. The toggle writes the key on
click; that is not the same as reading it before first paint.

Runs in `update-og-deploy.yml` next to `sjekk_lenker.py`, and deliberately
does not block the deploy — a theme flash must not stop price updates.

**The path filter in `tester.yml` was the other half of the gap.** It listed
`assets/`, `scripts/`, `tests/` and `package.json`, so a PR touching only HTML
ran no tests at all — which is precisely how this bug arrived. Hand-written
`**.html` is now in the filter, with `!aksjer/**` excluded because those pages
are generated from the templates in `scripts/`, already covered.

Tests: `scripts/test_sjekk_tema.py` (10). They reproduce both real bugs from
the pre-fix markup verbatim — a checker that does not catch the failure it was
written for is worse than none, because it reads as coverage.

---

## Adding a New Stock

1. Add entry to `data/tickers.json`
2. Run `python scripts/utvid_beskrivelser.py` to generate description
3. Run `python scripts/regenerer_sider.py` to generate HTML pages
4. Commit — the next daily GitHub Action fetches fresh financial data

---

## Stock descriptions: how they are built (and how they went stale)

`beskrivelse` has three paragraphs, and only the **first** is hand-written:

1. **Intro** — the manually authored sentences in `tickers.json`, extracted by
   `_manuell_del()`, which stops at the first sentence matching `_AUTO_TEGN`.
2. **Dividend profile** — frequency, years in a row, yield vs. 5-year average,
   payout ratio, growth. Rebuilt from live numbers on every run.
3. **Sector driver** — from `SEKTOR_DRIVER`, plus a high/low history sentence.

`utvid_beskrivelser.py` writes the *whole* rendered text back into `tickers.json`,
so the file contains a frozen snapshot of paragraphs 2–3. Both `fetch_stocks.py`
and `regenerer_sider.py` therefore call `lag_beskrivelse()` to regenerate them
instead of copying the stored text.

**Incident (fixed 2026-08-18).** `regenerer_sider.py` copied the raw text straight
from `tickers.json`, so it reverted the year count on 89 stocks (DNB 21 → 20 years)
and served yield figures frozen from an earlier run — SNTIA showed 14,0 % against
an actual 6,9 %. Four follow-on bugs surfaced while fixing it:

- `_manuell_del()` compared case-sensitively against lowercase tags, so an
  auto-generated sentence starting a paragraph («Direkteavkastningen er …») was
  never recognised as generated and survived as if hand-written.
- `FREQ_MAP` had no `"Uregelmessig"` entry — 30 of 163 stocks silently lost the
  entire frequency sentence.
- A frozen sector-driver or growth sentence sitting in `tickers.json` without a
  paragraph break was not recognised as generated, so it appeared twice (JAREN,
  OKEA, ALNG, MAS).
- `ar_med_utbytte == 0` produced «de siste 0 år».

If you touch this code, verify across all 163 stocks that no description has a
duplicated sentence, a stale percentage, or a null year count — and that a second
run changes nothing (it must be idempotent).

### The text was invisible on 153 of 160 pages (fixed 2026-09-09)

Every incident above was about the description being *wrong*. This one is worse:
for most of the catalog it was never rendered at all.

«Om selskapet» was built as

```python
besk = a.get("beskrivelse_fakta") or a.get("beskrivelse") or ""
```

and 153 of 160 stocks carry a Yahoo business summary in `beskrivelse_fakta`, so
the `or` always fell the same way. The whole of `beskrivelse` — hand-written
intro, dividend profile, sector driver — appeared on **seven** stock pages.
`assets/ui.js` had the identical expression, so it was missing from the app's
modal too. EQNR had 261 unused words behind a 35-word Yahoo paragraph.

So everything `lag_beskrivelse()` does, and every fix listed above, was
maintaining text almost nobody saw.

**What renders now.** `beskrivelse_intro` — a new field holding *only* the
hand-written intro, built by `_redaksjonell_intro()` in `fetch_stocks.py` and
synced by `regenerer_sider.py` — is shown first, with `beskrivelse_fakta` under
it as a lighter factual note. `modalOmSelskapet()` in `ui.js` does the same.

**Only the intro, deliberately.** Paragraph 2 (dividend profile) would repeat
«Vurdering som utbytteaksje», and paragraph 3 (sector driver) would repeat «Hva
driver utbyttet i …?» — both already sit further down the same page. Render the
whole `beskrivelse` and every stock page says the same thing twice.

**Why it matters beyond tidiness.** AdSense rejected the site twice for «Low
value content». Measured with numbers and company names masked, 46 % of a stock
page was word-for-word identical to at least half of the other 163, and 9 % was
unique — roughly 7 % of ~900 words was company-specific. 85 % of the sitemap is
generated pages, so that is the whole site's character. Rewriting an intro from
18 to ~130 words moves one page to 41 % / 19 % and about 1 050 words.

**When adding a field that holds prose, check that something renders it.** Grep
the SEO template *and* `assets/ui.js` before assuming a field is live — and be
suspicious of any `a or b` fallback where `a` is nearly always set.

### Writing the hand-written intros

The intro is the only editorial text on a stock page, and it is stored in
`tickers.json` as the whole of `beskrivelse` (the generated paragraphs are
rebuilt on every run, so nothing else belongs in the field).

Two hard constraints, both easy to break silently:

- **No phrase from `_AUTO_TEGN`.** `_manuell_del()` truncates at the first
  match, so an intro containing «noe som gjør» loses everything after it with
  no warning. The list includes ordinary Norwegian constructions — «noe som
  gjør», «noe som gir selskapet», «er notert på» — so this is not hypothetical.
- **No number that can drift.** No yield, payout, market cap or year count.
  Fixed historical facts (a founding year, a rename year) are fine. DNB's intro
  promised «ofte over 7% yield» while the sentence below it showed 5,6 %.

Median intro length was **18 words** (124 of 160 under 25) before this work.
Target was 120–150 words, raised to 180–280 on 2026-10-06 (see the agent
below): what the company does, where the revenue comes from,
and what is structurally specific to it — not the sector-generic drivers, which
paragraph 3 and «Hva driver utbyttet i …?» already cover.

**Check the facts against `beskrivelse_fakta`, not memory.** ENH was described
as an «internasjonalt olje- og gasselskap»; it collects marine seismic data
*for* the oil and gas industry. Same class of error as AFG/Arendals
Fossekompani, and on the page with the highest CTR on the whole site.

`scripts/valider_innledning.py` enforces both constraints and reports progress:

```bash
python scripts/valider_innledning.py            # errors + how many are written
python scripts/valider_innledning.py --korte    # which stocks still need one
python scripts/valider_innledning.py --streng   # exit 1 on any error
```

It validates the **extracted** intro (`_manuell_del()` output), not the raw
field — for a stock not yet rewritten the field still holds the frozen
generated paragraphs, and flagging those would be noise. Run it before
committing new intros; it caught DNB and NORBT, both of which had frozen
figures sitting in hand-written text.

### The company-text agent (`.claude/agents/selskapstekst.md`, 2026-10-06)

The intros written in September averaged 106 words in one paragraph, and 32
of 155 broke the dash rule in `SKRIVESTIL.md`. The agent rewrites them a
batch at a time (at most ten), checks every claim against the company's own
site and NewsWeb, and saves only through the gate:

```bash
python scripts/valider_innledning.py --ko 10              # next in the queue
python scripts/valider_innledning.py --skriv DNB tekst.txt  # saves only if every check passes
python scripts/valider_innledning.py --streng --ticker DNB KOG
```

- **Length is now 180–280 words in two or three paragraphs** (was 120–150).
  The intro is the only prose on a stock page written for that company alone,
  which is what the AdSense «Low value content» rejections were about. Above
  ~280 it becomes a wall in the app modal on a phone.
- **Paragraphs survive.** `_manuell_del()` keeps blank-line breaks, and the
  stock template and `modalOmSelskapet()` render one `<p>` per paragraph.
  Output was verified identical for all 310 existing texts before the change.
- **`--skriv` checks more than the old validator**: drifting numbers,
  `_AUTO_TEGN`, dashes and phrases (via `sjekk_sprak.py`), length, and any
  six-word phrase shared with three or more other intros, company name
  masked. That last one is the template-share measure from «Breaking the
  template», applied per text so a batch of ten banks cannot all start the
  same way.
- **The queue** puts style breaches first, then texts under the length
  target, largest market cap first within each group.
- **Only `data/tickers.json` is committed.** The data job regenerates the
  pages four times a day; committing `aksjer.json` from a session collides
  with the bot.
- `--streng` without `--ticker` fails on the 31 old texts that still break
  the style. It does not run in CI.

Tests: `scripts/test_valider_innledning.py` (11), `TestManuellDelAvsnitt` (3)
and `ui.test.js` (1). DNB was written as the pilot.

---

## The stylesheet only saw `assets/` — 147 classes never compiled (2026-09-13)

Reported as «the text in that box is invisible in light mode» on `/verktoy/`.
The markup was correct: `bg-green-600 … text-white`. The **background never
existed**, so the button was white-on-near-white in light mode and only
legible in dark by luck.

**Root cause is the build, not the page.** Tailwind v4 roots its automatic
source scan at the directory holding the CSS entry file. That file is
`assets/tw-input.css`, so it scanned `assets/` and nothing else — every class
that appears *only* in an HTML page was silently dropped from the stylesheet.
`bg-green-500` survived because it happens to also appear in `assets/ui.js`;
`bg-green-600` did not.

Measured across the site: **147 classes, 4 428 occurrences** missing.

The fix is `@source` in `tw-input.css`, and it must stay explicit:

```css
@source "../**/*.html";
@source "../assets/*.js";
```

> ⚠️ **Do not write `@source "../"`.** Tailwind scans *every* file type,
> including `.py` and `.md`, and harvests class-shaped strings from prose. A
> test file that merely mentioned `dark:bg-brand-950/30` added rules no page
> uses and made the build output depend on the wording of a comment. With the
> globs above the build is idempotent; verify with two runs and a `diff`.

### Three separate faults hid behind the same symptom

| Fault | Effect |
|---|---|
| Scan root (above) | 147 utilities absent, incl. `bg-green-600` on 6 pages |
| `brand-*` gaps in `@theme` | Only 50/100/500/600/700/900 were defined. `brand-200/300/400/800/950` were used **71 times** — `text-brand-600 dark:text-brand-400` gave a green link in light mode and inherited grey in dark |
| Classes from an uninstalled plugin | `prose-sm`, `dark:prose-invert`, `prose-a:*`, `scrollbar-hide` are `@tailwindcss/typography` / scrollbar-plugin syntax. Never installed, so always inert |

`.prose` itself is **hand-rolled, not the plugin**. Thirteen articles each
define it in their own `<style>`; `index.html` and the four `verktoy/`
calculators used the class without defining it, so `<h2>` and `<h3>` rendered
at body size with no hierarchy and lists lost their bullets. A base `.prose`
now lives in `assets/style.css`; per-page blocks come later in the document
and still win, so the thirteen articles are untouched.

The dead plugin modifiers were **removed rather than made to work**:
installing typography would restyle twenty pages that nobody asked to change,
and would collide with the thirteen hand-rolled definitions.

### `scripts/sjekk_klasser.py`

```bash
python scripts/sjekk_klasser.py            # report, always exits 0
python scripts/sjekk_klasser.py --streng   # exit 1 on any undefined class
```

**It checks Tailwind utilities only.** Custom names and JS hooks — `faq-q`,
`sb-rad`, `sun-icon`, `mnd-ja`, `green` — are styled by a page's own
`<style>` or picked up by an inline `<script>`, and a check that guesses at
them is pure noise: the first draft reported 37 classes of which **none** was
a real fault. That is worse than no check, because it reads as coverage.

Two parser details it must keep, both caught by its own tests:

- **`\\.` first in the alternation.** Otherwise the character class eats the
  backslash and the match stops at the colon in `.dark\:text-gray-400`.
- **An unescaped `.` ends a class name.** `.val.green` is two classes; an
  escaped one belongs to the name, as in `.mx-1\.5`. Getting this wrong
  reported `green` (310 uses) as undefined.

**This check is also the staleness guard.** The stylesheet now depends on the
HTML, and CI does not rebuild CSS — so a class added to a page without
running `npm run build:css` is missing at deploy time. That is exactly what
the check reports, and `test_sjekk_klasser.py` fails CI on it.

Tests: `scripts/test_sjekk_klasser.py` (10).

**Two more of the same class of bug, found by looking rather than grepping:**
`/uke/` and `/bevegelser/` still carried an older logo markup whose
`site-logo-mark` class exists nowhere, so the header rendered a bare letter
«e» next to the wordmark, and both lacked the green **x**. Aligned with the
markup every other page uses.

## Data freshness: the page must say how old the numbers are (2026-09-14)

A page that shows a dividend yield without saying when the figure is from
implies it is from today. This site has served numbers that were **16 days
old** with nothing saying so, and WILS for over three years. The fix is not
better fetching — it is telling the reader.

### The visible date was the *build* date, not the data date

`<p class="updated">Sist oppdatert: {today}</p>` sat at the foot of every
generated page and rendered the date the **pages were built**. Those are not
the same thing: the data job runs on a schedule, the deploy runs on every
push, so a deploy rebuilds all 155 pages from whatever data is on disk.

When this was found the page said **14 September above a yield fetched on the
11th**. It now reads «Tallene er hentet 11. september 2026», from
`DATA_SIST_OPPDATERT`.

- `sist_oppdatert_html()` in `fetch_stocks.py` renders the line.
- `DATA_SIST_OPPDATERT` is set once per run — by `fetch_stocks` itself, and by
  `regenerer_sider.py`, which must set it **on the module**
  (`fetch_stocks.DATA_SIST_OPPDATERT = …`), not in its own namespace.
- **No date means no line.** A guessed date is worse than none, so an empty or
  unparseable value renders an empty string rather than falling back to today.

### `antall_ok` / `antall_feil` in `aksjer.json`

Duplicated from `hentelogg.json` on purpose. The log is 31 kB of per-ticker
detail the browser does not need; the app loads `aksjer.json` anyway, so two
integers in its header cost no extra request. Without them **nothing in the
browser can say a fetch failed**.

> ⚠️ **The reader was never the right audience for `antall_feil` (2026-09-17).**
> The header rendered «1 feilet» beside the date. That is a number about *our
> fetch job*, not about the stocks in front of the reader: it never named which
> ticker, it could not say whether that ticker was one they hold, and the other
> 154 rows were exactly as fresh as before. It was developer telemetry in the
> user's face, and it has been removed from both the visible line and the
> `title`.
>
> **The field stays in `aksjer.json`.** It is the right place for it, and
> `sjekk_utdaterte.py` already alerts the person who can act on it.
>
> **What would be worth showing is a per-stock signal**, on the stock whose
> numbers are stale — but the aggregate cannot carry that. It needs a field per
> ticker, and until that exists a count is worse than silence, because it
> alarms without telling the reader what to do. Same shape as the
> `uten_utbyttebevis()` lesson: an aggregate that says «something is wrong
> somewhere» is not evidence about the row you are looking at.

### Per stock: `hentet` (2026-10-31)

That per-stock signal now exists. When Yahoo does not answer for a ticker,
the data job reuses the previous run's row, and until now that row looked as
fresh as the rest.

- **The field.** `hent_aksje()` rows get `hentet`, a UTC timestamp, in
  `main()`. A reused row keeps its own value. A row older than the field
  takes the last good day from `sist_ok` in `data/ticker_status.json`
  (`hentet_fra_status()`), read as 12:00 UTC.
- **The rule.** The numbers count as old when `hentet` lies at least
  `UTDATERT_BORSDAGER` (2) trading days behind the dataset's `sist_oppdatert`.
  Both sides are counted from their trading day, where before 09:00 in Oslo
  means the previous day. Weekends and holidays are skipped (holidays since
  2026-12-26). One failed run, or a whole weekend, is not
  enough. It is written twice, kept in step by the same test cases:
  - `tall_utdatert()` in `fetch_stocks.py`;
  - `tallUtdatert()` in `app.js`.
- **Without `hentet` nothing is shown.** No date is better than a guessed
  one.
- **On the stock page,** `lag_utdatert_boks()` puts an amber box at the top.
  `sist_oppdatert_html(a)` gives the row's own date: «Tallene for denne aksjen
  er hentet 27. oktober 2026». Before this, the page claimed the run date.
- **In the app,** `utdatertMerke()` shows «gamle tall» in the list. It takes
  the place of «begrenset data». `modalUtdatert()` puts a box above the tabs,
  and the box says the price may be newer, since the price job fetches it
  separately.
- **Nothing shows today.** All 155 fetched on 31 October. The box was checked
  by setting EQNR's `hentet` to 27 October in a local copy, in both themes at
  390 px.

Tests: `TestTallUtdatert` (5), `app.test.js` (+3) and `ui.test.js` (+1).

`visDataFerskhet()` in `app.js` reads `sist_oppdatert` and renders the age.
Guard for absence: the fields only appear after the next full fetch, and a
missing value must render nothing — not «Invalid Date».

### Three layout traps, each found by looking rather than by testing

The machinery for this already existed in `app.js` and wrote into
`#sist-oppdatert`. It was invisible anyway:

1. **`hidden sm:block`** on the element — the «kan være utdatert» warning
   never appeared on mobile, where most readers are.
2. **`truncate` in the logo row.** With the element next to the logo, the
   settings gear and the theme toggle, «Oppdatert 11. sep., 19:00 · 2 dager
   gammel» was cut to «Oppdatert 1…» — the warning was the part that got
   trimmed. It now sits in the header's *second* row, and when the data is
   stale the **age replaces the date** rather than being appended to it.
3. **Same-specificity colour classes.** `text-gray-500` and `text-amber-600`
   both applied means stylesheet order decides, and the warning rendered grey.
   Toggle the grey *off* when the amber goes on.

The rule behind all three: **measure the rendered result, not the class list.**
A `classList` assertion passes in every one of these cases.

Tests: `tests/app.test.js` (14) — it also covers `escHtml`, which had no tests
despite being the XSS guard the whole site relies on. `app.js` gained the
`if (typeof module !== 'undefined')` export guard the other modules already had.

> ⚠️ `global.navigator = {}` throws «Cannot set property navigator» in current
> Node. `app.js` does not touch it at import time, so the test file simply
> omits it.

## «Denne uka på Oslo Børs» on the front page (2026-10-19)

The front page had no fresh numbers, so nothing on it changed from one day to
the next. A block under the hero now lists the next seven days: ex-dates with
the last day to buy, payments and quarterly reports. Item 2 of «Vekst» in
`ROADMAP.md`.

- **Static HTML, written by the data job.** `oppdater_forside_uka()` in
  `fetch_stocks.py` fills the space between `<!--UKA:START-->` and
  `<!--UKA:SLUTT-->` in `index.html`; `regenerer_sider.py` calls it too. Google
  sees the rows without JavaScript. Do not edit the block by hand.
- `uka_hendelser()` picks the rows and `lag_uka_blokk()` renders them; both are
  pure and tested. An ex-date counts only when it is after today, since buying
  on the ex-date is too late. The amount is shown only when `annonsert_ex`
  equals `ex_dato`. A dividend not yet approved says «foreslått, ikke vedtatt»
  (`ex_forbehold_gjelder()`).
- **Dates are absolute** («tor. 12. nov»), never «i dag» or «i morgen»: the page
  is built on weekdays and read at weekends. The line under the heading says
  when the numbers were fetched, in Oslo time.
- Each card shows six rows and «Se alle N». An empty card names the next
  ex-date or report after the window.

### «Kjøp senest» is the previous trading day

Building the block found that every «kjøp innen» on the stock pages was the
calendar day before the ex-date. A Monday ex-date gave Sunday. IWS's own notice
says «Last day including right: 4 September 2026» for the ex-date Monday
7 September. `forrige_borsdag()` skips weekends and the holidays in
`borsfridager()` (Easter from `_paaskedag()`; checked against Euronext's 2026
calendar). The analysis text, the FAQ and the block all use it.

The ex-day text also said «du må eie aksjen ved børsslutt for å motta
utbytte», which tells the reader that buying that day is enough. It now says
the right was locked at the close of the previous trading day, and the app's
and service worker's day-of notification says the same. «Senest dagen før
ex-dato» on nine hand-written pages is now «børsdagen før», and `/uke/` no
longer calls the ex-date «siste dag for å kjøpe».

Tests: `TestBorsdager` (7), `TestUkaBlokk` (12).

## The menu is copied into every page — `TestSidemeny` (2026-10-17)

The owner could not find `/avnoteringer/` in the menu. It was never there, and
looking for it turned up four faults:

- **Submenus did not exist on phones.** `.nav-dropdown` opened on `:hover`,
  and tapping «Kalender» opened the dividend calendar. Rapportkalender and the
  four calculators were unreachable from the menu below 861 px. In the
  hamburger menu the submenus are now always open and indented, and the list
  scrolls (`flex-wrap: nowrap`; with wrap, «Om» moved into a second column).
- **«Åpne app» went to the front page on 203 pages**, as did «Åpne full app»
  on the sector pages, «appen» on `/verktoy/` and every row on `/bevegelser/`
  (`/?aksje=` does nothing there). The app is `/app/`. The front page only
  redirects when the visitor has chosen the app as start page.
- **`/avnoteringer/` had no menu script**, so the hamburger and the theme
  button did nothing. Its button had the wrong id, and its menu marked FAQ as
  active, because the page was copied from `/faq/`.
- **Nothing compared the copies.** `_site_nav_html()` in `fetch_stocks.py` is
  the template for the generated pages, and the ~29 hand-written pages each
  carry their own copy.

`TestSidemeny` in `scripts/test_fetch_stocks.py` now requires every
hand-written page with a `.site-nav` to have the template's menu links in the
template's order, `/app/` on the app button, a script that toggles `open`, and
a script that reads the theme button's id. **Changing the menu therefore means
changing the template and all hand-written pages in the same commit.**
«Avnoterte aksjer» sits under «Aksjer». Generated pages get the new menu on
the next data run, since the deploy job does not regenerate pages.

## Icons: stroke SVG, and look at every one you add

Emoji were replaced across the site over #34, #35 and #38. They are drawn by
the operating system, not by us, so they render differently on every device
and never form a set — nine of the sixteen sector cards shared one fallback
glyph and it read as a design choice rather than the bug it was.

**The convention:** heroicons-style stroke SVG, `fill="none"`,
`stroke="currentColor"`, `viewBox="0 0 24 24"`, `stroke-width="2"`,
`stroke-linecap`/`stroke-linejoin` `round`, and `aria-hidden="true"`. Inline
icons get `class="w-4 h-4 shrink-0"`. Inheriting `currentColor` means one
definition works in both themes.

**Where emoji are still correct.** Eighteen remain, all *inside sentences*:
«🎉 Porteføljen din dekker allerede målet ditt!», «📌 Uke 37 (Oslo Børs): …».
That is a different register from an icon, and swapping them for SVG makes
the messages worse. `▲`/`▼` on `/bevegelser/` also stay — geometric
characters that carry meaning, not colour emoji.

**When an emoji stands alone, remove it rather than convert it.** `app/`
had 💰 on «Min utbyttelønn» while the five sibling cards in the same panel
had no icon at all; `innstillinger/` showed 💾 in only one of a button's two
states. Converting those would have meant adding icons to six cards to
justify one — widening the change instead of fixing it.

### Valid SVG is not a correct icon — render it and look

This has now happened three times in four PRs, and every automated check
passed each time:

| PR | Icon | What it actually looked like |
|---|---|---|
| #34 | Shipping | Hull upside-down — read as a bucket |
| #34 | Helsevern | Plus-in-circle — read as an «add» button |
| #35 | Vektskål | One pan instead of two — read as an upside-down umbrella |
| #38 | Seddelbunke | Too much detail; a blob at 16 px |

**Render at both 72 px and the real size before committing.** The 16 px pass
is the one that catches density — the banknote was perfectly legible large.
A screenshot through Playwright against a local `http.server` is enough;
Chromium cannot reach the live site from this environment, so measure locally
and verify the deployed HTML with `curl` afterwards.

Note also that the icon should match what the label *says*. The FIRE
calculator carried heroicons' «users» — a group of people — on a tool that
computes capital and years to independence (#36), and the banknote became an
arrow into a tray because the heading reads «pengene settes inn på kontoen
din».

> Unlike the dark-mode rule, this one is **not** enforced by a script, and
> that is deliberate: a wrong icon is visible to anyone who opens the page,
> while a theme that fails to apply is silent. Documentation is proportionate
> where the failure announces itself; see `scripts/sjekk_tema.py` for the
> case where it was not.

## Common Pitfalls

1. **Do not edit auto-generated files** — `data/aksjer.json`, `/aksjer/*/index.html`, `sitemap.xml`, `data/sitemap_lastmod.json` and the aksjeliste inside the `<noscript>` block in `app/index.html` (between the `AKSJELISTE:START`/`AKSJELISTE:SLUTT` markers) are all overwritten by `fetch_stocks.py` / `regenerer_sider.py`
2. **CSS changes require rebuild** — run `npm run build:css` after changing `tw-input.css`
3. **No JS bundler** — frontend files share global scope via `<script>` tags
4. **Norwegian naming is mandatory** — all variables, functions, and UI text must be in Norwegian
5. **`'use strict';` is required** — every JS file must have this at the top
6. **Use `escHtml()` in innerHTML** — never interpolate raw stock data strings into HTML
7. **Price data is separate, and the newer file wins** — `aksjer.json` carries the price from the data job, `priser.json` the one from the price job, and `slaaSammenKurs()` in `app.js` picks per stock by trading date (`dato` in `priser.json` against the Oslo date of `sist_oppdatert`). Until 2026-10-11 `priser.json` always won, so for about an hour every trading day the app showed the previous day's close for most of the catalog (up to 5,4 % off) while the stock pages showed today's. A change that cannot be computed for the price shown is left `undefined`, so the card shows none. «Dagens bevegelser» carries the date when the prices are not from today (`bevegelserOverskrift()`).
8. **Kurshistorikk er separat** — ligger i `data/kurs/{TICKER}.json`, ikke i `aksjer.json`. Frontend henter den on-demand via `hentKursHistorikk()` når en aksjemodal åpnes. Python-kode som genererer sider må laste den tilbake med `_last_kurshistorikk_fra_disk()` — ellers regenereres alle SEO-sider uten kursgraf
9. **`window.alleAksjer`** is set in `lastInnData()` in `app.js` for cross-file access
10. **Beskrivelser bygges på nytt hver kjøring — ikke kopier råteksten** — `beskrivelse` i `aksjer.json` er ikke teksten fra `tickers.json`. Både `fetch_stocks.py` og `regenerer_sider.py` kaller `utvid_beskrivelser.lag_beskrivelse()`, som henter *kun* det manuelt forfattede innledningsavsnittet (via `_manuell_del()`) og bygger utbytteprofil- og driver-avsnittene på nytt fra denne kjøringens tall. Kopierer du råteksten fra `tickers.json` rett inn, fryser du yield, payout, vekst og årstelling til det som tilfeldigvis sto i malen. Se «Utdaterte nøkkeltall» under.
11. **`toISOString().slice(0, 10)` is the UTC date, not today** — after `setHours(0,0,0,0)` local midnight is 22:00/23:00 UTC the day *before* in Norway, so the dividend calendar's «fra og med i dag» was yesterday, all day, every day (fixed 2026-09-24). Use `lokalIsoDato(d)` in `ui.js`. CI runs the JS tests with `TZ: Europe/Oslo` because in UTC this bug passes every test.
12. **CSV export uses semicolons** — numbers carry a decimal comma, and a comma-separated file turned «406,20» into two columns (header 9, rows 13). `parseCSV()` still reads older comma files, quote-aware. Profile values in the `#exday-profil` line are URI-encoded; a name with a comma was truncated.

### Why the yield is not auto-corrected when the annual rate is a part-year

`utbytte_per_aksje` comes from Yahoo's `dividendRate`, but `hent_aksje()` replaces it
with the **last complete calendar year's total** whenever the two differ by more than
50 %. That guard exists to catch WAWI-style mixed-period stacking, and for a stable
payer it works. For a company that *started* or *raised* its dividend during that year,
the total is a part-year — and the guard actively makes the number worse. Nine stocks
are affected; the stored value equals the 2025 calendar total exactly for SATS, SOFF,
CMBTO, HUNT and FRO.

Three replacement rules were simulated against real payment dates for all 155 reachable
stocks, and **every one produced an obviously wrong figure somewhere**:

| Rule | Fixes | Breaks |
|---|---|---|
| Trailing 12-month sum | SATS, SOFF, PUBLI | GSF → 116 % yield, HUNT → 23,9 %, AKAST → 21,3 % |
| Median payment × frequency | SATS, EIOF, ENTR | HUNT → 18,5 %, BNOR → 29,3 % |
| Uniform series matching frequency | ENTR, EIOF, MORLD, MPCC | halves SalMar and Bakkafrost *(→ that was correct, see «blind to dividend cuts» below)*, GSF → 116 % |

The trailing sum includes special and capital distributions; Yahoo's rate excludes
payments the company has just started making. Telling the two apart is a design task —
classifying ordinary vs. extraordinary dividends — not a threshold. Until that exists,
Sjekk 7 makes the affected stocks visible on every run rather than silently guessing.

### A paid data feed does not fix this — assessed 2026-09-14

The obvious reaction to the section above is «buy better data». It was
assessed properly and the answer is no; the full record is «Betalt datakilde
for kurser og utbytte» in `ROADMAP.md`. Three things worth knowing before
anyone re-opens it:

- **Prices are not the problem.** Nothing in this file's incident log is a
  wrong price. What is broken is dividend *classification* and *frequency*,
  and a price feed sells neither.
- **EODHD — the main general option — does not carry dividend type or
  frequency**, and its commercial licence starts at 399 $/month. **Börsdata,
  the best Nordic fit, forbids the use outright**: its API terms bar
  commercial use, bar redistribution, and bar building home pages that display
  the data. All three describe exactly this site.
- **The ceiling of the free path is measured, not guessed.** Across a random
  35-ticker sample, 71 % have the Oslo Børs «Key information» message, 69 %
  yield an amount — and **11 % label the dividend type**. Low, but it is 11 %
  more than any vendor offers, and it is the primary source a vendor would
  resell.

Separately: Euronext's delayed data is free *for internal use*, and
redistribution requires a market data agreement. That question applies to what
the site does today, not only to a purchase — and a retail subscription would
not grant the right either, so it is not an argument for buying.

### The reader is now told (2026-09-14)

Making it visible in the run log was never the point — the *reader* saw an
unqualified number. Ten stock pages and the app's modal now carry a warning
box stating what is observed, why it happens, and which way the error runs.

**It deliberately does not offer a corrected figure.** We cannot derive one,
and a guessed number would be the same mistake again. It points at the
dividend history instead, which is what the company actually paid.

### …and then told the one number we do know (2026-09-14)

Pointing at the table below was still weaker than it needed to be. The
warning named an estimate it distrusted and left the reader to go and find
the measurement themselves. `utbetalt_hittil()` now lifts that row into the
box: «8,96 NOK per aksje hittil i 2026, fordelt på 3 utbetalinger. Målt mot
dagens kurs er det 10,10 %.» A fact about the past, explicitly not a claim
about the year — the paragraph says so in the same breath, because an
unlabelled year-to-date sum is the *original* bug wearing new clothes.

Nine of the ten pages carry it. Three guards decide that, and each has a real
counter-example in the dataset:

- **No row for the current year → nothing.** In January most companies have
  not paid yet, and last year's total must never be labelled «hittil i 2026».
- **An amount above 2× the share price is discarded.** Same threshold as
  Sjekk 9 in `valider_data.py`. 2020 Bulkers shows 132,66 NOK on a 4,06-krone
  share after the May capital distribution; printing that as a fact would be
  precisely the error the box exists to prevent. It falls back to the old
  closing paragraph, so the warning still appears.
- **A year-to-date yield *below* the one just called too low is dropped.**
  The paragraph above says «sannsynligvis høyere enn X %»; a smaller figure
  under it reads as an error even when both halves are right. Same class as
  the WAWI «uten et eneste kutt» / «lite forutsigbar» contradiction.

### The exchange knows the split — and it refuted the warning (2026-09-14)

Everything above treats «ordinary vs extraordinary» as underivable. Oslo Børs
publishes it. The regulated message «Key information relating to the cash
dividend» carries it in two shapes, and issuers use both:

| Shape | Example |
|---|---|
| Typed sections, each with its own amount | KOG: `Ordinary dividend / Dividend amount: 2.20` then `Special dividend / Dividend amount: 3.50` |
| One amount plus a classification line | HUNT: `Dividend classification: NOK 1.50 as extraordinary dividend` |

**Measured before building: 18 of 20 issuers carry the message, 17 yielded an
amount to a five-line regex, but only 4 label the type.** So this is a
supplement for a few, never a new primary source — `hent_utbyttesplitt()` is
called only for the handful where `yield_er_delaar()` fires.

**The sum picks the message, not the ordering.** An issuer has several such
messages and the newest may describe a dividend not yet paid: HUNT announced
1,50 with a future ex-date while `siste_utbytte` was still 1,25. Taking the
newest would have pinned the wrong figures to the wrong payment. Messages are
therefore walked until ordinary + extraordinary matches `siste_utbytte` within
1 %. That guard also makes a currency check unnecessary — a dividend declared
in USD cannot sum to a NOK figure.

**Match the currency against a known list, not «three letters».** DNB writes
«Declared currency: Norwegian kroner», and a loose pattern returned `Nor`.

#### The finding that changed the feature: the split *refutes* the warning

`yield_er_delaar()` infers «the annual rate is below one payment, so it is a
part-year». **That inference assumes the payment was ordinary.** When part of
it was not, the inference collapses — a one-off distribution can exceed a full
year of ordinary dividends without the annual rate being wrong at all.

Both stocks we have a split for land there:

- **KOG** — 5,70 is 2,20 ordinary + 3,50 extraordinary, and after the boundary
  fix the rate is 4,40, nearly two ordinary payments. The yield is roughly
  right, so «direkteavkastningen kan være for lav» would have been *untrue*.
- **HUNT** — the whole 1,25 was extraordinary, so the comparison proves nothing.

`delaar_motbevist()` decides this, and the box is then replaced by a **neutral
explanation** (grey left border, not amber) of something the reader can see for
themselves. The «usikker» card label drops at the same time — leaving it beside
a box saying the figure is fine is the same contradiction split across two
elements.

**`yield_er_delaar()` itself is untouched.** It exists in three copies that
`test_samsvar_med_valider_data` keeps in sync, and Sjekk 7 should still report
in the run log. Only the *reader* is spared a warning we have disproved.

**Do not claim where `utbytte_per_aksje` comes from.** A draft said the yield
«bygger på den ordinære raten». We have not verified that: KOG's 4,40 is last
year's calendar total, which may itself contain special dividends. The text now
says only that the large single payment is not in itself evidence the yield is
too low.

Tests: `TestParseUtbyttesplitt`, `TestUtbyttesplittStemmer`,
`TestDelaarMotbevist` (19) and `ui.test.js` (10).
`test_samsvar_med_datasettet` requires every stored split to pass the guard — a
stored split rejected at render time is dead weight, and a sign the fetch
pinned the wrong message to the stock.

#### The gate was tied to the wrong question (2026-09-17)

`bor_hente_utbyttesplitt()` asked NewsWeb only when `yield_er_delaar()` fired —
ten stocks. But the split is useful wherever a yield looks too *good*, not only
where the annual rate looks too low. WAWI sat at 13,46 % with 39 % of its last
payment extraordinary, and we had never asked. The gate now also fires on
`utbytte_yield >= HOY_YIELD_FOR_SPLITT` (8 %): **29 stocks**.

`lag_ekstraordinaer_note()` renders the result as a **neutral** box — grey
border, not amber. It explains; it does not warn. It returns empty when
`yield_er_delaar(a)` already owns a box, so no stock gets two.

**Widening the gate alone returned 0 of 14.** Four layers had to give:

- `_SPLITT_PROSA` — the parser only knew the typed-section form, not «ordinary
  dividend of USD 0.24 per share».
- **Currency.** A USD message can never sum to a NOK `siste_utbytte`.
  `utbyttesplitt_stemmer()` grew a currency-independent *ratio* path and
  returns `kun_andel` so consumers know which kind they hold. `delaar_motbevist()`
  rejects a ratio-only split — a share cannot refute a claim about a rate.
- **A duplicate sum check inside the fetcher** rejected what the validator
  accepted. One validator, two call sites now.
- `_melding_passer_utbetaling()` — the message's publication month must appear
  in that year's `maaneder`, or a newer announcement pins itself to an older
  payment.

> ⚠️ **Three false positives, all found by reading the generated output, none
> by a passing test.** «USD 100m» parsed as `100.0` — a hundred *million* in
> total, not per share — and would have rendered «om lag 100 % ekstraordinært».
> The magnitude lookahead added to stop it then let the regex backtrack `100m`
> to `10`. And the punctuation guard written to stop *that* discarded the
> trailing comma in «USD 0.24,», losing the extraordinary part entirely. Each
> now has its own regression test. A per-share parser must reject a magnitude
> suffix **and** must not treat ordinary sentence punctuation as part of the
> number.

`utbetaltHittil()` in `assets/ui.js` mirrors it for the modal. Tests:
`TestUtbetaltHittil` + `TestLagDelaarVarsel` (11) and `ui.test.js` (6).

While there: `historiskChart()` in `ui.js` called `h.yield.toFixed(1)`
unguarded, and 2020 Bulkers' 2026 row has `yield: null` — so opening that
stock's modal threw. The SEO template had always written «—» in that case;
the app now does the same.

`yield_er_delaar(a)` in `fetch_stocks.py` is the rule; `lag_delaar_varsel()`
builds the box. **It is computed at render time from fields already in
`aksjer.json`** — not stored — so it cannot go stale and `regenerer_sider.py`
gets it for free.

The rule exists in **three** places of necessity: here (templates),
`valider_data.py` Sjekk 7 (which must run without yfinance), and
`yieldErDelaar()` in `assets/ui.js` (the app). `TestYieldErDelaar.test_samsvar_med_valider_data`
compares two of them against the real dataset on every run, and `ui.test.js`
covers the third with the same cases, so they cannot drift apart unnoticed.

**«annualisert» is replaced, not joined.** The card label already carried that
note for sub-annual payers. When the rate is a part-year the claim is false,
so the flag replaces it — «annualisert usikker» asserted two things that
cannot both hold.

### The guard's boundary was exclusive, and KOG sat exactly on it

`avvik > 0.5` means a deviation of *precisely* 50 % leaves Yahoo's own figure
untouched. KOG had `ref` 4,40 against a rate of 2,20 — exactly 0,5 — so the
page showed 2,20 and a yield of 0,73 %. **The same trap is documented for
`payout_ratio`**, where `> 500` let exactly 500,0 % through. It is now `>= 0.5`.

That does not make KOG *right* — 4,40 is still last year's total — but it is a
figure the company actually paid rather than a Yahoo artefact, and it makes all
ten fail the same way, so one rule marks them all.

> ⚠️ **2020 Bulkers reaches the same place by a different route.** Its
> deviation is 96,5 %, so the guard fires correctly and sets 13,56. The *next*
> heuristic — «is this number really a yield-percent?», triggered when
> amount/price > 100 % — then converts it to ~0,47, because the capital
> distribution left the price at a few kroner. Two individually reasonable
> rules compose into a figure ~29× too low. Fixing the boundary does not touch
> this one.

### …and it was blind to dividend *cuts* (fixed 2026-09-24)

Everything above analyses the guard for companies that **raised** or
**started** paying. A **cut** is the mirror image, and the guard made it worse:
Yahoo's rate falls, the deviation from last year's total passes 50 %, and the
guard swapped the correct lower rate for last year's higher one. The bigger
the cut, the more certainly the stale number won.

Measured against raw Yahoo series for all 155 on 2026-09-24, and **every cut
confirmed against the company's own notice to Oslo Børs**:

| Stock | Shown | Actually paid, last 12 months | Now | Source |
|---|---|---|---|---|
| STST | 31,9 % | USD 0,135 per quarter | 12,9 % | notice 05.08.2026 |
| HAUTO | 12,5 % | USD 0,52 → 0,49 → 0,08 per quarter | 6,4 % | notices Mar/May/Aug |
| WAWI | 13,6 % | 9,59 + 5,79 NOK | 8,5 % | series |
| ORK | 10,7 % | NOK 6,00 (10,00 in 2025) | 6,4 % | series |
| POL | 10,2 % | NOK 3,30 (22,40 in 2025) | 5,4 % | series |
| MULTI | 6,7 % | NOK 5,00 (10,00 in 2025) | 3,5 % | notice 10.02.2026 |
| VISTIN | 6,9 % | NOK 1,00 (1,25 in 2025) | 5,5 % | series |
| SALM | 3,9 % | NOK 10 (22 in 2025) | 1,8 % | notice 26.03.2026 |
| BAKKA | 3,0 % | DKK 3,45 | 1,1 % | notice 09.02.2026 |

> ⚠️ **Correction.** The table further up lists «halves SalMar and Bakkafrost»
> as a way the uniform-series rule *breaks*, and on 2026-09-24 this file
> repeated that claim to dismiss them as false positives. It was wrong both
> times: SalMar paid NOK 22 in 2025 and **NOK 10** in 2026, Bakkafrost DKK
> 3,45 against a prior NOK 13,37. Halving them was *right*. The judgement was
> made from the numbers without reading the notices — which is the documented
> lesson from GSF, repeated.

**POL was three rules deep.** The guard picked last year's 22,40 — a one-off
— giving 36,7 %. The sanity check saw more than 3× the 5-year average and
swapped in the average, 10,23 %. But that average itself contains the 22,40.
The company paid 3,30 this year: 5,41 %. Same shape as 2020 Bulkers: each
rule reasonable, the composition wrong.

**VISTIN is the case the guard was built for.** Yahoo stacked 1,25 + 1,00 =
2,25 (12,3 %). The guard caught it and chose 1,25; the fix chooses 1,00, which
is what the last twelve months actually paid.

`velg_arsrate()` uses trailing 12 months **instead of** last year's total only
when all three hold:

1. **the guard has already fired** — no stock the guard leaves alone is touched;
2. **trailing is lower** — the rule can only lower a number, never raise it. GSF,
   HUNT and AKAST, where trailing contains extraordinary distributions and
   would give 116 %, 23,9 % and 21,3 %, are untouched because trailing is higher
   there;
3. **the window is full** — at least as many payments as the frequency implies.
   A semi-annual payer whose September payment falls a day outside the window
   has half a year in it, not a cut. Same window trap that made SATS quarterly.

Simulated on all 155: exactly nine change, all nine above. The real
`hent_aksje()` was run for the nine and for a control group (GSF, HUNT, AKAST,
SATS, KOG, EQNR, DNB) — the nine move as simulated, the controls do not.
Tests: `TestVelgArsrate` (10).

**Still wrong, different class:** GSF shows ~35,6 % — the sanity check's
5-year average, which contains the Cermaq sale proceeds. Trailing is *higher*
there, so this rule correctly leaves it alone; it needs the ordinary/
extraordinary split, not a threshold.

**STST's distributions are not dividends for tax.** Every 2026 notice says
«The distribution will constitute a repayment of the Company's paid-in
capital». In Norway that is tax-free and reduces the cost basis. Fixed
2026-10-03 for eight issuers — see «Return of paid-in capital is not a dividend
for tax».

### What was actually paid — shown beside the estimate, and measured (2026-09-24)

**The headline yield is an estimate** — Yahoo's rate plus a chain of guards.
Every fix above closed one shape of wrong number, and the day the cut fix
landed, measuring all 155 against what each company had *actually paid*
found five more, each by a new route:

| Stock | Shown | Paid, last 12 months | Route |
|---|---|---|---|
| GOD | 14,1 % | 3,5 % | Announced one-off NOK 2,00 («supplemental», excess capital) × frequency, via the DNB override |
| KID | 8,4 % | 4,2 % | Yahoo's rate ~2× too high, but within the guard's 50 % band |
| BOR | 5,7 % | 2,9 % | Same |
| REACH | 6,4 % | 0 % | No payment in 16 months — a stopped dividend still shown |
| MGN | 3,4 % | 0 % | No payment in 14 months |

Another threshold would close one more shape. So instead, the site now shows
**what was paid** next to the estimate, and **measures the gap on every run**.

**Stored as amounts, from the Yahoo series** — `betalt_fra_serie()` in
`hent_aksje()` writes `utbytte_12m`, `utbytte_12m_antall`, `utbytte_per_ar`
(last five *complete* calendar years, 0 for a year without payment) and
`utbytte_forste_ar`. Yield is computed at render time against today's price.

> ⚠️ **Not from `historiske_utbytter`.** That list only covers 2022–2026 — at
> most four complete years — so «5 år» cannot be computed from it. Extending it
> would silently change `snitt_yield_5ar` and every «5-årssnitt» claim on the
> pages. The new fields are separate on purpose.

**`utbytte_perioder()`** (Python) / **`utbyttePerioder()`** (`ui.js`) give the
last 12 months and the average per year over the last 1–5 complete years:

- **A year before the first dividend is not a zero.** A company that started
  paying in 2024 gets «snitt 2 år» with `ar_brukt < ar_onsket`, not an average
  dragged down by three years it did not exist as a payer.
- **Over 2× the share price → no yield**, amount only. Same limit as Sjekk 9
  and `utbetalt_hittil()`: 2020 Bulkers paid ~30× its current price in twelve
  months, and «2 116 %» is true and useless.
- **By ex-date, and labelled so** — the Yahoo series is indexed by ex-date,
  the WAWI lesson from 17 September.
- **Includes extraordinary payments**, and says so. That is the honest cost of
  a number that cannot be invented: after a one-off, «paid» is true but not
  representative.

**Where it shows.** Stock page: `lag_betalt_boks()` — a table under the key
figures. App: `modalBetaltBoks()` in the Utbytte tab, with a 12 mnd / 1–5 år
selector wired by one delegated listener (`kobleBetaltBoks()`). The sentence
explaining the gap appears **only** where `vist_over_betalt()` fires — on
every other page the box is just the table, so it does not raise the template
share (see «Breaking the template»).

**Sjekk 10 in `valider_data.py`** flags every stock whose shown yield is ≥ 1
pp *and* ≥ 30 % above what was paid in the last 12 months, with a hint:
«ingen utbetaling siste 12 mnd» (stopped?), «kommende ex-dato» (one-off
counted as annual?), «2 av 4 utbetalinger i vinduet» (new or raised payer —
may be right). One direction only: *below* paid is usually a one-off in the
window, and not showing it as recurring is correct. Warns, does not block.
Dry-run against real series found exactly the five above and nothing else.
`vist_over_betalt()` exists in `fetch_stocks.py` and `valider_data.py`;
`TestVistOverBetalt.test_samsvar_med_valider_data` keeps them equal on the
real dataset.

**Two defects found only by rendering it**, both invisible to the tests:

- **`fmt(0)` returns «—».** REACH showed «— kr per aksje · 0,00 %» — a dash
  beside a zero. Here zero is the fact, so the box formats its own amounts.
- **The yield column fell off the screen on a 390 px phone.** The page's
  generic `th`/`td` padding plus labels like «Snitt 5 år (2021–2025)» made the
  table wider than the viewport, and `overflow-x: auto` hid the most important
  column in the scroll area. Labels are now «Snitt 2021–25» with the year
  range held together by `.nowrap`. Measured: table 314 px of 314 available.

Tests: `TestBetaltFraSerie`, `TestUtbyttePerioder`, `TestVistOverBetalt` (13)
and the same cases in `ui.test.js` (6), so template and app cannot drift.

## AKVA's settlement and a test that needed a flagged stock (2026-12-03)

Yanmar's offer for AKVA was settled on 2 December (NewsWeb 687980, 687988):
the offeror holds about 98,83 %, and compulsory acquisition and delisting
follow with no date. The event text still said settlement would come within ten
business days of the buyer's notice. It now says the offer is completed.
**Move AKVA to `/avnoteringer/` when Oslo Børs strikes the shares.**

`TestYieldErDelaar.test_samsvar_med_valider_data` asserted that at least one
stock is flagged by Sjekk 7. After the HAFNI and OKEA fixes none is, so the
test failed on main after the 19:35 data run (the previous CI run was earlier).
Zero flagged stocks is a good outcome; the guard now only requires a non-empty
dataset. The two implementations are still compared on every run.

The queue of `kvartalsrapport.py --ko` held two false hits: NORAM (the Q3
presentation, 687417, is the same period as the saved 687324) and OTEC (a
Bemobi report, 686525).

Tests: `TestAkvaHendelse` (1 rewritten).

**AQUA's move to Growth was decided on 26 November** (NewsWeb 687473). The
event text said the company «har søkt». It now names the decision and the last
possible first trading day, 19 February 2027. `bors` stays «Oslo Børs» until
the first trading day on Growth; change it then. Test: `TestAquaHendelse` (1).

## Three misreadings in the maintenance report (2026-12-04)

Point 7 on the status page. Each was reproduced on 45 days of exchange-wide
messages and the per-issuer lists of all 155, old code against new.

- **A results presentation is not the report.** «NorAm Drilling AS - Third
  Quarter 2026 Results Presentation» (687417) came the day after the report
  (687324) and stood in the queue as if Q3 had no summary. «results
  presentation» and «to be held» (Hafnia's «… FINANCIAL RESULTS PRESENTATION
  TO BE HELD ON …») are in `_IKKE_RAPPORT` and `_ALDRI_RAPPORT`. «Financial
  report and presentation» (Atea, Medistim) is still the report.
- **The report-date links skipped the filters in `vedlikehold.py`.**
  `rapporter_uten_oppsummering()` now runs `aldri_rapport()` and
  `annet_selskaps_rapport()` on both sources, as `kvartalsrapport.py` already
  did, with names from `tickers.json`. That drops SPOL's reminder (685280) and
  GSF's trading update (686255). A message whose title is unknown still passes.
- **Another company's report without a separator.** «Bemobi 3Q 26 Reporting»
  under OTEC (686525) has no «:» or « - » after the name, so neither script saw
  it. `annet_selskaps_rapport()` also reads the words before «3Q» / «Q3», but
  only when the title itself says report: Telenor's «Steady Q1 performance»
  (671580) comes in through the report date, and «Steady» is not a company.
  With Bemobi gone, `--ko` shows Otello's own first-half report (680445),
  which has no summary. That is a real entry.
- **Euronext's own admission notices were not a market change.** «Euronext
  Oslo Børs - Vedtak om opptak til handel - Aqualis ASA» (687473) and «Decision
  on admission to trading - Capital Tankers Corp.» (686913) are filed under the
  company's own issuer sign, so the catalog match works; the title matched
  nothing. `EURONEXT_OPPTAK` takes a title that starts with «Euronext Oslo
  Børs», «Euronext Growth Oslo» or «Euronext Expand Oslo» and names admission
  to trading. For a company already in the catalog that means a new market or
  a new security (Cadeler plc, PPI as a Swedish AB), so the group heading now
  says so. Bonds stay out through `IKKE_AKSJE`, and a company outside the
  catalog is still a new listing.

**Before and after.** On 45 days of messages: «marked» gains AQUA 687472/687473
and CAPT 686913/686914; «Kvartalsrapporter uten oppsummering» loses SPOL, GSF,
OTEC and NORAM and is empty; `--ko` loses OTEC 686525 and NORAM 687417 and
gains OTEC 680445. Over all 10 877 titles in the per-issuer lists (about 16
months) the report filter drops only the four NorAm presentations, the four
Hafnia notices, the three Bemobi reports and ATEA's «Change in Q2 2026
reporting date»; DNB, Vår Energi and Telenor keep every report. «marked»
gains only Euronext admission notices for BORR, CAPT, KMAR, PUBLI, CDLR and
AQUA, and loses nothing.

Tests: `TestRapportmeldinger` (+2) in `test_kvartalsrapport.py`,
`TestMarkedOgStans` (+2) and `TestRapporterUtenOppsummering` (3) in
`test_vedlikehold.py`.

## `/status`: what should be done next (2026-12-04)

The owner asked for one place to ask «hva bør gjøres?» that can also start the
other agents. An agent cannot start agents, so it is a skill the main session
runs: `.claude/skills/status/SKILL.md` (`.gitignore` lets `.claude/skills/`
into the repo, as it does `.claude/agents/`).

- **Gather with scripts only:** `vedlikehold.py --dager 8`,
  `kvartalsrapport.py --ko`, `valider_data.py`, `sjekk_utdaterte.py --tort`,
  open PRs and issues, the two report pages, and dates in this file.
- **Sort and assign:** krever handling, klar for agent, eierens valg, venter på
  dato, rolig. Each numbered point names the agent that takes it.
- **The report is never in the repo.** It goes to one private page that is
  replaced each run, https://claude.ai/artifact/WAx9smnVT1CJmmDGN7tTDJ, built by
  `tallkontroll_side.py --type status`. Numbered lists keep their number across
  sections (`<ol start>`), so «go 5» means point 5.
- **Nothing starts before «go».** Then one agent at a time, PR, CI, merge, check
  on exday.no, and the page is updated.

The first run found BEWI at 6,24 % from a one-off that has gone ex (the rate
should be 0, «bare engangsutbytte»), and CAPT at 1,9 % as «Halvårlig» while it
pays every quarter. Both are on the page for the fikser.

Tests: `test_tallkontroll_side.py` (+2).

## Fixes from /status of 2026-12-04

The owner said «go 1–4» on the status page. Each finding was checked against
`aksjer.json` and the notice first. Each rule change was simulated against all
155 issuers with the same NewsWeb messages, old code against new. None of the
four rules has a copy in `ui.js` or `valider_data.py`: the app reads the fields.

**BEWI showed 1,15 kr (6,24 %) from a one-off that had gone ex.** The 1,15 kr
with ex-date 2 December was an extraordinary dividend, approved by an EGM on
1 December (685533, 685546). The rule from «third batch» was right, but NewsWeb
was never asked. Before the ex-date the window was empty, so the derived
frequency was «Uregelmessig», and that opened the gate. With the payment in the
window the label became «Årlig», paid equalled shown (0 % gap), the yield was
under 8 %, and no other condition held.

- `gjenopptatt_etter_pause()`: last year is recorded as 0 and the company paid
  before that. Such a payment may be a one-off as easily as a new rhythm, so
  NewsWeb is asked.
- The gate is now one pure function, `sporre_om_engangsutbytte()`, with every
  condition in its docstring.
- A first-time payer (`utbytte_forste_ar` this year) is left out. ENDUR, SNTIA,
  SWON and DELIA would have been asked for nothing.
- **Simulated:** the gate opens for BEWI only, and the paid-12m step moves only
  BEWI, 1,15 kr → 0, `kun_engangs` («bare engangsutbytte siste 12 mnd»).

Tests: `TestBewiEngangsEtterPause` (4).

**CAPT is «Kvartalsvis».** Capital Tankers pays for each quarter: 0,50 kr for
Q1 (674384, ex 4 June), 3,00 for Q2 (681350, ex 10 September) and 3,50 for Q3
(687730, ex 9 December). Two payments in the window made the derived label
«Halvårlig», with 3,50 kr «annualisert».

- `frekvens: Kvartalsvis` in `tickers.json`. No `frekvens_fra`: no payment in
  the window is from before the rhythm, so `bruk_frekvens_fra()` would do
  nothing.
- **Until 9 December:** 3,50 kr (1,90 %), labelled «siste 12 mnd» by
  `merk_rate_lik_betalt()`, two of four payments.
- **From 9 December:** the window holds 7,00 kr, three of four. The paid-12m
  rule needs four, so nothing is multiplied up. The rate is the window, 7,00 kr
  (about 3,8 %) «siste 12 mnd», unless Yahoo's own rate is within 50 % of it,
  in which case the guard in `hent_aksje()` keeps Yahoo's. The rule takes over
  when the window holds four, in March 2027.
- **Not changed:** if DNB's calendar lists CAPT's next amount in NOK,
  `dnb_arsrate()` multiplies it by four, as for every quarterly payer. DNB did
  not list CAPT on 4 December.

Tests: `TestCaptKvartalsvis` (3).

**CMBTO's share-premium part is paid-in capital.** CMB.TECH's June and October
distributions were USD 0,20 / 0,21 interim dividend plus USD 0,44 / 0,43 «as a
distribution out of (the available) share premium» (675127, 684113). Share
premium (overkurs) is paid-in capital, and the page taxed all of it as a
dividend.

- **Two causes.** `_KAPITAL_RE` did not read «out of … share premium». And the
  split stands only in the ex-day notice, «CMB.TECH - Ex-Distribution Date»,
  which `_KAPITAL_TITTEL` did not read.
- `_KAPITAL_RE` takes `out of (the) (available) share premium`. «Contributed
  Surplus» alone still does not count (HSHP, NORAM).
- `_OVERKURS_DEL_RE` reads the part with its amount and `_TOTAL_UTDELING_RE`
  the total («The total distribution of USD 0.64 per share»), so the share is
  the part: 0,6719 in October, 0,6875 in June. Without a total there is no
  answer.
- `_KAPITAL_TITTEL` takes `ex-distribution date`.
- **Nothing moves today.** The newest matching notice is «Key information»
  (687248, 24 November) for the payment with ex-date 8 December, and it says
  nothing about the split, so the newest notice still decides. The Q3 report
  (687247) has it, 0,21 interim dividend and 0,44 from the available share
  premium, but results releases are not read: their titles are not dividend
  titles, and a report can say «return of capital» about something else. If the
  ex-day notice on 8 December has the shape of the last two, CMBTO gets about
  0,677 that day.
- **Simulated:** of 852 dividend notices only 684113 and 675127 parse
  differently, `hent_kapitaltilbake()` moves no issuer today, and the new title
  matches CMBTO's two notices and nothing else.

Tests: `TestCmbtoOverkurs` (4).

**SNI's ex-date was never shown.** Stolt-Nielsen announces its dividend in a
board press release, «Board Declares Interim Dividend of $1.00 per Common Share»
(687021) or «Board Recommends Final Dividend» (667000). The dates are prose:
«The shares will trade ex-dividend on and after November 24, 2026» and «payable
on December 3, 2026». There is no «Ex-date:» line and no «Key information»
notice, and the ex-day notice (687246) comes on the day itself. Both the title
filter and the parser stood in the way.

- `_EX_DATO_MELDING_RE` also takes «Board … declares|recommends … dividend».
  That matches SNI's two titles and Capital Tankers' «Board of Directors
  declares dividend», which gives the same dates as the «Key information»
  beside it.
- `_parse_prosa_utbetaling()` reads exactly one «trade ex-dividend on and
  after|from|as from DATE», the payment date after «payable on», and the general
  meeting date for a recommended dividend. The amount is read only after
  «approved|declared … dividend [payment] of CUR N per [common] share», so a
  proposal gives none. Only `hent_newsweb_ex_dato()` uses it, and only for a
  notice without an «Ex-date:» line.
- The amount is in dollars and goes to `annonsert_utland`, never converted.
- **Simulated** day by day from 5 January to 4 December 2026, with only the
  notices published by each day: only SNI moves, on 61 days (26 February to
  21 April, «foreslått» until the AGM on 16 April, and 19 to 24 November with
  1,00 USD). CAPT keeps its dates.
- **Nothing shows today:** the November ex-date has passed. The next is the
  final dividend for 2026, which last year was announced in late February.

Tests: `TestSniProsaExDato` (4).

## Template faults from the tallkontroll of 2026-11-30 (fixed 2026-12-04)

The owner said «go 5» on the status page: four sentence patterns from the
tallkontroll (S3 to S6). Each was checked against `aksjer.json` and the code
first, and every stock page was rendered with old and new code from the same
data, on 4 December and on each announced ex-date and the day before.

**S3. «Uregelmessig» on stocks that have never paid.** KMAR, BWE, CDLR, ISLAX,
AFISH and ACR have no payment in the series, and «Uregelmessig» is just the
label a series with no payments gets. The subtitle said «Uregelmessig
utbytte», the key figures «Frekvens: Uregelmessig», and the risk list
«Utbetalingene har ikke fulgt et fast mønster …» right under «Ingen
registrert utbyttehistorikk».

- `uten_utbyttebevis()`, the rule that keeps these pages out of the index,
  now also decides this. The subtitle reads «ingen registrert utbytte», the
  key figure «—», and the risk point is left out. The other 22 irregular
  payers keep all three.
- **The app** had the label, not the sentences: the frequency badge in the
  list, the cards, the modal and the comparison. `utenUtbyttebevis()`,
  `frekvensTekst()` and `frekvensBadge()` in `ui.js` mirror the rule, and the
  frequency filter reads `frekvensTekst()`, so «Uregelmessig» no longer lists
  the six.
- English pages are not affected: none of the six is in `EN_TICKERE`.

**S4. «Statlig eierstyring kan påvirke utbyttepolitikk» on the whole Energi
sector.** It came from `SEKTOR_RISIKOER["Energi"]` and stood on BNOR, BWE, ENH
and OKEA. Of the energy companies only Equinor has the state as owner, and its
own risk points already fill the list, so the point was cut there. The point
is gone from the sector list. `EIER_RISIKOER` holds it for EQNR only, after the
sector points, so it shows when the list has room. No other sector list had
the point.

**S5. Oil and gas text on the offshore wind companies.** Cadeler (CDLR) got
«Aktivitetsnivå i olje- og gassektoren styrer etterspørselen» and Integrated
Wind Solutions (IWS) the same point plus the Energitjenester driver text about
the shelf, the oil price and rig rates. Cadeler calls itself «a global leader
in offshore wind turbine transport and installation» (Q3 release 687131), and
IWS «offers a fleet of state-of-the-art service vessels to the offshore wind
industry» (687336). Both now have `bransje: "havvind"` in `tickers.json`, with
a driver text and three risk points in `_BRANSJE_DRIVER_UTDYPET` and
`BRANSJE_RISIKOER`. Eidesvik and Solstad Maritime serve both oil and gas and
wind, so they keep the sector text. CDLR has no driver section (no dividend),
so only its risk list changes.

**S6. «Meldt, men ikke passert ennå» on the ex-day itself.** BWO's page of
30 November said November was announced but not passed, while «Utbyttedatoer»
on the same page said the share trades without the dividend from today.
`maaneder_kilde()` used `ex >= i_dag`; it is now `ex > i_dag`.
`aarets_maaneder()` keeps `>=` on purpose: on the ex-day the month belongs to
this year's ex-dates whether or not Yahoo has the payment yet.
`aarets_arsutbytte()` also keeps `>=`, since on the ex-day the payment may not
be in this year's row yet. `ui.js` has no copy of either. Simulated on each
announced ex-date: MPCC (10 December) and FRO (8 December) lose the clause on
the day, and nothing changes the day before.

**Moved in the simulation (4 December):** ACR, AFISH, BWE, CDLR, ISLAX, KMAR
(S3), BNOR, BWE, ENH, OKEA (S4), CDLR, IWS (S5). Nothing else.

Tests: `TestTallkontroll3011` (5, four fail on the old code) and `ui.test.js`
(+1). `TestBransje` covers the new `havvind` texts.

## No yield in the title of a stock that is leaving (2026-12-04)

Point 6 on the status page. Five stock pages with an event in
`HENDELSE_UTEN_MAL` carried a yield in `<title>`, og:title and twitter:title,
and the meta description opened «har 11,9 % direkteavkastning. Årlig utbytte
er …»: AKVA (oppkjøp), STST (avvikling), SUBC, MULTI and ROMER (fusjon).
`utbytte_i_tittel()` gives no amount for these stocks, so `lag_aksje_tittel()`
fell back to `_lag_sidetittel()`, whose tail is the yield. The yield promises a
return the company will not go on paying, which is why `i_rangering()` already
leaves them out.

- **Title.** `hendelse_i_tittel()` gives a short label from `TITTEL_HENDELSE`
  («oppkjøp», «fusjon», «avvikling», «på pause»), and `_lag_sidetittel()`
  takes it in place of the yield (`merke`). An ex-date within
  `DAGER_EX_DATO_I_TITTEL` still comes first, since it is a fact. The label has
  no number and no counterparty, so it cannot go stale before the event is
  removed. The usual 60-character fallbacks apply.
- **Meta.** `_lag_hendelse_meta()` says what is happening («skal slås sammen
  med et annet selskap»), the next ex-date when one is announced, and points
  to the history. No yield, no annual rate, no 5-year average.
- **H1 and lead were already right:** «Subsea 7 utbytte 2026», no lead.
- **English pages:** none of these is in `EN_TICKERE` (the launch test keeps
  them out), and the English title without an amount carries no figure.
- **Not touched:** AKAST (`utenfor_rangering`, title with its amount), ENH
  (`mulig_fusjon`, announced amount), BEWI and BOR (`kun_engangs`, no tail
  already), and every stock without such an event.

Simulated by regenerating every page in two scratch copies, old code against
new: eight stock pages change (title, meta, og and twitter), nothing else, and
no H1 moves.

| Page | Before | After |
|---|---|---|
| AKVA | AKVA utbytte 2026 – yield 1,2 % \| exday.no | AKVA utbytte 2026 – oppkjøp \| exday.no |
| STST | Stainless Tankers utbytte 2026 – yield 11,9 % \| STST | Stainless Tankers utbytte 2026 – avvikling \| STST \| exday.no |
| SUBC | Subsea 7 utbytte 2026 – yield 3,5 % \| SUBC \| exday.no | Subsea 7 utbytte 2026 – fusjon \| SUBC \| exday.no |
| MULTI | Multiconsult utbytte 2026 – yield 3,8 % \| MULTI \| exday.no | Multiconsult utbytte 2026 – fusjon \| MULTI \| exday.no |
| ROMER | Romerike Sparebank utbytte 2026 – yield 6,8 % \| ROMER | Romerike Sparebank utbytte 2026 – fusjon \| ROMER \| exday.no |
| BNOR | BlueNord utbytte 2026 \| BNOR \| exday.no | BlueNord utbytte 2026 – fusjon \| BNOR \| exday.no |
| ARCH | Archer utbytte 2026 \| ARCH \| exday.no | Archer utbytte 2026 – på pause \| ARCH \| exday.no |
| HSPG | Høland og Setskog Sparebank utbytte 2026 \| HSPG \| exday.no | Høland og Setskog Sparebank utbytte 2026 – på pause \| HSPG |

BNOR, ARCH and HSPG had no yield (rate 0), but the same rule gives them the
label. `seo.py --sider` reports two fewer short descriptions (BNOR, ARCH).

**Keep these eight pages out of the title measurement of 16 December.** The
title change of 18 November is measured on the other pages; these changed
again on 4 December.

Tests: `TestHendelseITittel` (7, four fail on the old code).

## No yield in the title of a stock paying out sale proceeds (2026-12-05)

Point 15 on the status page. Akastor (AKAST) has stood outside the rankings
since 22 November (`utenfor_rangering`, grunn `salgsproveny`, notice 686167),
but its page still led with «Akastor utbytte 2026: 4,50 kr per aksje» and the
meta description said «Yield 45,1 %». The payments come from the sale of
holdings, so an annual rate or a yield in the title promises a return that does
not repeat. Same reason and same fix as the event pages above.

- **Only AKAST has the field** (checked in `data/aksjer.json`). It is not in
  `EN_TICKERE`, and `TestLansering` already keeps stocks outside `i_rangering()`
  off the English list.
- **Rule.** `utenfor_rangering_grunn()` gives the reason when a stock has a
  known one and no event in `HENDELSE_UTEN_MAL` (the event rule goes first).
  `utbytte_i_tittel()` then gives no annual rate, so title, H1, lead and meta
  have no amount unless an ex-date with an announced amount is ahead. That is a
  fact and still comes first, as on the event pages.
- **Title.** `tittel_merke()` takes `hendelse_i_tittel()` or
  `TITTEL_UTENFOR_RANGERING`, in place of the yield: «Akastor utbytte 2026 –
  utdeling fra salg | AKAST | exday.no» (59 characters). The label is the word
  `RANGERING_KORT` uses in the sector table, with no number.
- **Meta.** `_lag_utenfor_meta()`: «Utdelingene fra Akastor (AKAST) er
  salgsproveny, ikke løpende utbytte. Se hva selskapet har betalt de siste
  årene.», with the next ex-date when one is announced. No yield, annual rate or
  5-year average. With an announced amount the usual sentence stands, minus the
  yield and with `UTENFOR_FORKLARING` added.
- **H1 and lead.** The H1 has no amount without an announced one. The lead was
  «Akastor betaler 4,50 kr per aksje i året …, en direkteavkastning på 45,09 %»
  and is now empty, as for the event pages; with an ex-date ahead it keeps the
  date and the last day to buy, drops «Årlig utbytte er …» and adds the
  explanation.
- **Unchanged.** The page keeps its key figures, «Faktisk betalt» and the
  history table, and so do the full lists and the app.
- **Simulated** by rendering all 155 stock pages with the code on `main` and the
  new code in a scratch copy, on 5 and 9 December: only `AKAST` changes (title,
  og:title, twitter:title, meta, og:description, H1 and lead). The eight pages
  from 4 December (AKVA, STST, SUBC, MULTI, ROMER, BNOR, ARCH, HSPG) are
  byte for byte the same.

| Page | Before | After |
|---|---|---|
| AKAST title | Akastor utbytte 2026: 4,50 kr per aksje \| AKAST | Akastor utbytte 2026 – utdeling fra salg \| AKAST \| exday.no |
| AKAST H1 | Akastor utbytte 2026: 4,50 kr per aksje | Akastor utbytte 2026 |

**Keep AKAST out of the title measurement of 16 December**, together with the
eight pages from 4 December.

Tests: `TestUtenforRangeringITittel` (9, seven fail on the old code; the other
two guard that other stocks and the event rule are unchanged).

## Front page top: search and three numbers (2026-12-05)

The owner chose proposal A from the design prototype
(https://claude.ai/artifact/HXPQNZcjWcJxubHxpCzJup): a search field in the
middle of the front page, three numbers under it and one line with OSEBX. The
rest of the prototype is in `ROADMAP.md` under «Design: resten av prototypen».

- **Unchanged for SEO:** `<title>`, meta description and the H1 («Norske
  utbytteaksjer — yield, ex-dato og historikk»), and every section below the
  top. The H1 keeps `.side-h1` and is only centred (`.forside-topp`): the front
  page is the one exception to the left-aligned page top of design round 2.
  The eyebrow line with the stock count is gone, since the first tile says it.
- **Generated:** `oppdater_forside_topp()` fills `<!--TOPP:START-->` /
  `<!--TOPP:SLUTT-->` in `index.html` from both `fetch_stocks.py` and
  `regenerer_sider.py`. `forside_tall()` gives the catalog size, the median
  yield among payers in `i_rangering()`, and the announced ex-dates after today
  and within `FORSIDE_EX_DAGER` (30). `_osebx_linje()` reads the last two
  points of `osebx_historikk`. The block also holds the search data as JSON
  (`[ticker, short name, sector, yield]`, largest first, about 9 kB), with
  `</` escaped so a name cannot end the script block.
- **Search:** `assets/forside-sok.js`. `sokTreff()` ranks tickers that start
  with the query, then names that start with it or have a word that does,
  then names that contain it. `sokNorm()` makes «var energi» find Vår Energi.
  Enter opens the selected or first hit at `/aksjer/{TICKER}/`. Without
  JavaScript the form goes to `/aksjer/`.
- **Measured** at 320, 390 and 1280 px in both themes: no horizontal scroll,
  CLS 0, input font 16 px on phones (no iPhone zoom). The top is 470 px high
  at 390 px.

Tests: `TestForsideTopp` (7) and `tests/forside-sok.test.js` (4).

## The menu in the prototype's style (2026-12-05)

The owner liked the menu in the design prototype. Only its look was taken
over, and only in `assets/style.css`, so every page gets it at once, the
generated ones included, and the markup `TestSidemeny` guards is unchanged.

- **Look:** a 52 px bar in the page's own background (white, and gray-950
  instead of the old slate `#0f172a` in dark mode), no shadow, grey links
  without a background, and the current page in full text colour with a green
  line under it. In the hamburger menu the line stands to the left.
  «Åpne app» has a border instead of the green fill.
- **Kept on purpose:** the submenus, the hamburger menu on phones (a sideways
  scrolling row would hide the submenus, the fault fixed on 17 October) and the
  logo with its own colours.
- **Measured** at 390 and 1280 px in both themes on four pages: no horizontal
  scroll. At 1280 px links under 44 px went from 9 to 2 (the logo and «Åpne
  app»), since the links now fill the bar. On phones «Åpne app» keeps its
  44 px tap area with the border drawn inside it.
- **The tabs on the stock pages follow (same day).** `.ak-tabnav` marks the
  current section the way the menu does: full text colour and a green 2 px line
  (`box-shadow: inset`), no longer green text. The bar's own line is 1 px, as
  under the menu, and the active tab is not bold, so the tabs keep their width
  when the marking moves on scroll. The stock pages, the English pages and the
  report pages share the class. The app modal's tabs (`.modal-tab`) are not
  changed.

## The front-page list as a dense table (2026-12-05)

The owner chose the tables from the design prototype for the 20 stocks on the
front page. The selection, the two groups, «Vis fem til», the links and the
source line are unchanged.

- **One row per stock, 44 px, thin lines, no cards on phones.** Columns:
  Aksje, Yield, I dag, Kurs, 1 år, Årsrate, Ex-dato. Under 48rem the table
  scrolls in `.tabell-ramme` with the stock fixed (`.tabell-fast`). From 64rem
  `table-layout: fixed` keeps the two tables column over column. The groups
  now stand under each other, not side by side.
- **Kurs and I dag** come from the data job: `tett_rad()` uses
  `dagsendring()` with `data/priser.json`, the rule of the stock page header.
  An unknown change is a dash.
- **`assets/kurstabell.js`** reads `/data/priser.json` and replaces price,
  change and yield (annual rate `data-r` over the new price) when the trading
  day is newer than `data-kd`, or the same day with another price. An older day
  never overwrites a newer one. It writes «Kursene er oppdatert …» into
  every `[data-kurstid]` when it changed a row. Without JavaScript the data job's
  numbers stand.
- **1 år** is `kurslinje_svg()`: the last 53 weekly points of
  `data/kurs/{TICKER}.json`, green up and red down over the year, an
  `aria-label` with the change. Coordinates keep the period. No line when the
  series has fewer than eight points or ends more than 21 days before today.
- Measured at 320, 390, 768 and 1280 px in both themes: no page overflow, rows
  44 px, the stock link 44 px. Section height 1 137 px at 320 (was 1 470 at
  390) and 1 034 px at 1280 (was 572, since the groups no longer sit side by
  side).

Tests: `TestForsideListe` (+3) and `tests/kurstabell.test.js` (3).

### The same table on `/aksjer/` (2026-12-06)

The table «Alle N aksjer» on `/aksjer/` uses the same rows. One code path
serves both pages, so the two cannot drift apart.

- **Shared code.** `tett_rad()`, `tett_tabell()`, `tett_kursdata()`,
  `tett_ex_celle()`, `tett_endring_celle()` and `kurslinje_svg()` in
  `fetch_stocks.py`. The CSS classes are `tett-*`. The script is now
  `assets/kurstabell.js`; it updates every `table.tett-tabell` on a page.
- **Extra on `/aksjer/`:** a Sektor column that links to the sector page, and
  `rangering_merke()` («fusjon», «avvikles», «utdeling fra salg», «utdeling på
  pause») in amber where the frequency would stand. Every stock in the catalog
  is listed, sorted by yield. A stock without an annual rate that can be shown
  (`_arsrate_til_liste()`) gets a dash in Yield and Årsrate.
- **Fixed column widths from 64rem** on every dense table. «1 år» is 6,5rem
  because the line is 84 px wide. At 1280 px only two cells are cut: 2020
  Bulkers' yield and BORR's ex-date.
- **Size.** 245 kB against 67 kB before, 42 kB gzipped against 12 kB. Most of
  the growth is the 155 price lines.
- Measured on a regenerated copy at 320, 390, 768 and 1280 px in both themes:
  no page overflow, rows 44 px, links 44 px, the ticker fixed at full sideways
  scroll, no script errors.

Tests: `TestTabellForst` (+2, two rewritten).

### The same table on the sector pages (2026-12-06)

The 14 sector pages use `tett_tabell()` too, without the Sektor column, with
`rangering_merke()` in the Årsrate cell. The template's own `table`, `th`, `td`
and `tr:hover` rules are gone, so `style.css` alone styles the table, and
`TestTabellForst` fails if a template brings such a rule back.

- **Names under the ticker** (`.tett-stablet`). The sector page is 900 px
  wide, and with the fixed column widths the name on one line was cut to
  «Pareto…». On this table the name stands under the ticker in every width,
  as on phones.
- A source line under the table carries `data-kurstid`, and the page loads
  `assets/kurstabell.js`.
- Measured on a regenerated copy (Finans, Eiendom, Energi, Shipping, Industri)
  at 320, 390, 768 and 1280 px in both themes: no page overflow, rows 44 px,
  the ticker fixed at full sideways scroll, no cell cut at 1280 px, no script
  errors.

Tests: `TestTabellForst` (+1, two rewritten).

### The same table on the toplists (2026-12-06)

The four toplists (`/aksjer/hoyest-utbytte/`, `utbyttevekst/`,
`konsistente-utbytteaksjer/`, `lavest-payout/`) use `tett_tabell()` as well.

- **Rank inside the stock cell.** `tett_rad(rang=n)` puts the place in front of
  the ticker and the stacked name, in the same link, so there is still one
  fixed column. Design round 4 left the toplists out because a separate rank
  column would have needed two sticky columns.
- **The list's own metric** stands right after the stock: `maal` in the list
  config («Vekst 5 år», «År på rad», «Payout»; none on «høyest utbytte», where
  yield is the metric). It is the bold column, and yield is normal weight there
  (`.tett-med-maal`). The old Payout column on «høyest utbytte» is gone.
- **Column widths are classes** (`k-yield`, `k-maal`, `k-ex` …), not
  `nth-child`, so an extra column does not shift the others.
- **The toplist wrap is 1100 px**, as on `/aksjer/`, since the table has one
  column more than on the sector pages. The text keeps its reading width
  through `.les`.
- Measured on a regenerated copy at 320, 390, 768 and 1280 px in both themes:
  no page overflow, rows 44 px, the ticker fixed at full sideways scroll, no
  script errors. At 1280 px only 2020 Bulkers has a cut cell (on «lavest
  payout»), as on `/aksjer/`.

Tests: `TestTabellForst` (+2, one replaced).

### The same table on `/utbyttekalender/` (2026-12-06)

The calendar table is a dense table too: `kal-tabell tett-tabell tabell-fast
tett-stablet` in a `kal-ramme tabell-ramme tett-ramme`. The rows are still
written by `_kal_rad_html()`, not `tett_rad()`, since the columns are the
calendar's own, and every `data-*` attribute the script reads is unchanged.

- **One stock cell.** «Selskap» and «Ticker» are one column, «Aksje», with
  the ticker and the name under it, fixed to the left (`data-kol="selskap"`
  still sorts by name). Numbers are `td.tall`.
- **No cards on phones.** The `td:nth-child` card layout under 640 px is gone;
  the table scrolls sideways like the others. Rows are 44 px.
- **The star and .ics buttons** sit in a last column that the script adds
  (`td.kal-handling`, header with an `aria-label`), so the fixed column stays
  narrow and the page without JavaScript has no empty column. The script finds
  the status cell by `.kal-status`, never by index.
- `.kal-tabell.tett-tabell` keeps `table-layout: auto` from 64rem: the
  calendar has nine columns and none of the `k-*` widths.
- Measured at 320, 390, 768 and 1280 px in both themes: no page overflow, rows
  44 px, the ticker fixed and hittable at full sideways scroll, buttons 44 px,
  search and sort work, no script errors.

Tests: `TestUtbyttekalenderTabell` (+1).

### The same look for every data table (2026-12-06)

Tables that are not stock lists now share the dense tables' look:
`.data-tabell` in a `.tett-ramme`. The rules for headers, lines, 44 px rows,
numbers and dark mode are written once in `assets/style.css` with the selector
pair `.tett-tabell …, .data-tabell …`, so the two cannot drift apart.
`.tall-kolonner` right-aligns every column after the first.

- **Stock pages:** «Nøkkeltall», «Historiske utbytter», «Faktisk betalt» and
  the report box. The template's element rules for `table`, `th` and `td`,
  and the `betalt-tabell` rules, are gone from `AKSJE_SIDE_CSS`. The three
  tables sit in `.les` sections, so they use `tett-ramme` alone, which scrolls
  by itself (`TestLinjelengde` keeps `.tabell-ramme` out of `.les`).
- **Report tables** (`rapport-tall`, `rapport-flere`, `rapport-serie`) are all
  `data-tabell tall-kolonner tabell-fast`. None stacks into cards on a phone any
  more: all scroll sideways with the key figure fixed. The first column's width
  limits sit in style.css. `RAPPORT_SAMMENLIGNING_CSS` holds only the column
  labels, the change line and the footnote.
- **English stock pages:** the three `en-tabell` tables get `data-tabell`. The
  old `en-tabell` rules now apply only to the overview on `/en/stocks/`
  (`.en-oversikt`).
- Measured on EQNR, BWLPG and two report pages and `/en/stocks/EQNR/` at 320,
  390, 768 and 1280 px in both themes: no page overflow, rows 44 px (56 px where
  a key-figure name wraps), the fixed column hittable at full sideways scroll.
  At 320 px «Faktisk betalt» and the history table scroll 9 to 18 px.

Tests: `TestRapportUtvikling` (two rewritten, one replaced by
`test_smal_skjerm_stabler_ingen_rapporttabell`).

### The same table on `/rapportkalender/` and `/en/stocks/` (2026-12-06)

- **`/rapportkalender/`**: each month is a `tett-tabell tabell-fast
  tett-stablet` with the stock fixed (ticker and short name), then report
  date, yield, ex-date and sector. Sector stands last so that the stock, the
  date and the yield show at 390 px without scrolling; the old page hid sector
  and ex-date under 34rem for the same reason. The page's own `table`, `th`,
  `td`, `.ticker`, `.metric` and `.skjul-smal` rules are gone. `k-dato`
  (6.5rem) is a new width class.
- **`/en/stocks/`**: the overview is a dense table with the ticker and name
  fixed. The phone cards (`.en-oversikt tr { display: grid }`) and every
  `en-tabell`/`en-oversikt` rule in `engelsk.CSS` are gone.
- Measured at 320, 390, 768 and 1280 px in both themes: no page overflow, rows
  44 px, the stock fixed and hittable at full sideways scroll.

Tests: `TestRapportkalender` (+1, one rewritten for the short names),
`TestSammeUtseende` (+1).

### The same tables on `/avnoteringer/`, `/bevegelser/` and `/uke/` (2026-12-06)

The last hand-written pages with their own table or list styles.

- **`/avnoteringer/`**: both tables are `.data-tabell` in a `tett-ramme`. The
  page's own `avn-tabell` header and border rules, the monospace tickers and
  the coloured left edges (`avn-lever`, `avn-borte`) are gone. The text column
  wraps and takes the remaining width, with no fixed column, so the tables fit
  at 390 px and the explanation never has to be read sideways. At 320 px they
  scroll a little.
- **`/bevegelser/`** and **`/uke/`**: the rows the scripts build are `<tr>` in
  a `tett-tabell tabell-fast tett-stablet`, not `<a>` rows in a `<div>`. The
  stock cell links to `/aksjer/{TICKER}/` (the movements page linked to the
  app). Columns: Aksje, I dag, Kurs, Yield on `/bevegelser/`; Aksje, Dato,
  Yield on `/uke/`. The yield pills, the green monospace tickers and the
  `uke-rad`/`uke-badge` rules are gone.
- **`.tett-auto`** in style.css gives a dense table automatic column widths from
  64rem. `/bevegelser/` uses it: a fixed 5.25rem «I dag» cut «−27,31 %».

Tests: `TestTabellerHaandskrevneSider` (2).

### From the design review of the tables (2026-12-06)

The design agent measured 32 tables on 13 pages after #224–#231. The pages now
share one look; three findings were built, the rest are proposals.

- **The calendar shows what the reader needs first.** At 390 px only «Aksje»
  and «Sektor» showed without scrolling, and «Ex-dato» was the fifth column.
  `_KAL_KOLONNER` is now Aksje, Ex-dato, Kjøp senest, Utbytte per aksje,
  Yield, Betaling, Status, Frekvens, Sektor. The number headers carry `tall`
  (`_KAL_TALLKOLONNER`) and the yield cell `tett-yield`, as in the other
  lists. `/en/stocks/` has Sector last too. The script sorts on `data-kol` and
  finds the status by class, so the order is free.
- **Phones.** `.data-tabell th` wraps, and so does every cell of a data table
  without `tall-kolonner` (Nøkkeltall), so nothing scrolls at 320 px. The
  sector links in the dense tables are at least 44 px wide.
- Measured on a regenerated copy at 320, 390, 768 and 1280 px in both themes:
  no page overflow, no table without a fixed column that scrolls, no sector
  link under 44 px, the calendar shows Aksje, Ex-dato and Kjøp senest at
  390 px.

Not built (proposals from the same report): one dash for an empty cell, one
date and currency format in every table, fixed widths and an edge only when
scrolling on `/uke/` and `/bevegelser/`, the text row on `/avnoteringer/`,
the nearly empty Ex-dato column on `/rapportkalender/`, and layout shift on
`/bevegelser/` and `/uke/` (CLS 0,15–0,67, as before the tables).

Tests: `TestUtbyttekalenderTabell` (assertions added) and
`TestTabellerHaandskrevneSider` (+1).

## From the tallkontroll of 2026-12-07 (fixed the same day)

The week's check found no wrong figure against Yahoo or NewsWeb, only text that
contradicted the page's own data. Six findings, each reproduced in
`data/aksjer.json` first and simulated over all 155 rows with the old rule
against the new. Every rule has a copy in `ui.js`. Tests:
`TestTallkontroll0712` (10, six fail on the old code) and `ui.test.js` (+4).

- **A cut is between two years that follow each other** (`utbyttekutt()`,
  `utbytteKutt()`). ENTR, ELK, HUNT, GYL and JIN had 0 in 2024, so the old rule
  compared 2023 with 2025 and put the cut on 2025, the year the dividend came
  back. A year without a recorded dividend may be a hole in Yahoo's series,
  so a comparison across it says nothing about the company. The pause is still
  named by `_pauser_etter()` and the downturn test («for 2024 har vi ikke
  registrert noe utbytte»). Moved: ENTR 2 → 1 cuts, HUNT 1 → 0, ELK 1 → 0, GYL and JIN
  2 → 1.
- **Payout of 100 % or more says «deler ut mer enn det tjener»** in
  `_lag_investor_vurdering()`, as the risk point and the downturn test
  already did. 24 pages had «de fleste av overskuddskronene deles ut».
- **«Andre aksjer i sektoren» uses `i_rangering()`** through
  `velg_relaterte()`. Akastor stood first with 45,1 % on 19 pages.
- **A stock with `utenfor_rangering` gets no «Høy yield» goal, badge or
  «Svært høy yield» risk point** (`_beregn_mal_py()`, `_lag_investor_badges()`,
  `_selskapsrisikoer()`; `beregnMal()` and `forklarRisiko()` in `ui.js`).
  Title and meta already said the payments are sale proceeds.
- **`vekst_fra_topp()` also looks at the last whole year.** Until now the
  year's payment (EPR 3,75 kr) replaced it and rescued the rule, although the
  last whole year (3,50) was 12,5 % under the top (4,00) and the page said
  «satt ned». Moved: EPR, BRG, SBMO and KIT lose the «Utbyttevekst» goal;
  BEWI, GSF and POL now get the peak sentence.
- **A decline this year counts for the risk rating.** `_beregn_risiko_py()` /
  `beregnRisiko()` give at least «moderat» when `aarets_nedgang()` fires, and
  «rom for utbytteøkninger fremover» is left out of the payout sentence after a
  cut or decline. EIOF, HGSB, SOAG and ORK go from «lav» to «moderat».

**Left to the owner:** ENH's sector (Energi against Energitjenester), ELO's
`bransje`, ENTR's frequency («Årlig» against the company's «semi-annual»), and
ELK's «Utbyttevekst 5 år» beside «stoppet».

## The report queue also reads the report date (2026-12-07)

`kvartalsrapport.py --ko` said «1 rapport venter» when 11 third-quarter reports
had no summary (ENTR, KIT, KOA, DNO, EPR, SBNOR, SRHA, CAMBI, BOUV, SPOL, SNOR).
The queue recognised a report by a period word and a result word in the title,
or by a link from `hendelser.json`, and these 11 had neither: «Kitron: Sterk og
bred vekst», «SNOR: God vekst i SpareBank 1 Nordmøre», and Entra's title, which
carries «share buy-back» and was dropped by `_IKKE_RAPPORT`. The link in
`hendelser.json` is missing for most companies.

- `hendelse_datoer()` gives a company's report dates, with or without a link.
  `rapportmeldinger(..., datoer=…)` accepts a message published on such a date
  even when the title says nothing about a report.
- **What is kept out on that day** (`_IKKE_RAPPORT_DAG`): insider and mandatory
  notices, interest and bond notices, buy-back programmes for employees,
  dividend notices, trading updates, invitations, reminders, presentations,
  board changes. Entra's own buy-back notice on the report day is grouped with
  the report, which does no harm: the group is one date.
- **Measured 7.12.2026:** the queue goes from 1 to 12 (the 11, and WEST's Q2
  report of 14 August, which also had no summary). Same-day noise such as Grieg
  Seafood's «Director resignation» is filtered out.
- `vedlikehold.py` has its own list and is not changed here.

Tests: `TestRapportdagen` (5, all fail on the old code).

## ENH is an energy service company (2026-12-08)

SED Energy Holdings (ENH) stood in `Energi`, so its page said «Syklisk sektor
(Energi)» and «Olje- og gasspris påvirker inntjeningen direkte». The company
sells marine seismic and tender-assisted drilling rigs to oil and gas
companies, as TGS and Subsea 7 do, and is now in `Energitjenester`.

- **Simulated** by regenerating every page from the old and the new
  `tickers.json`: ENH's page and report page, the Energi and Energitjenester
  sector pages, the sector index, `/aksjer/`, the front page, the calendar,
  the report calendar and the frequency article (11 and 7 instead of 10 and 8).
  No other stock page moves.
- No `bransje` is set: the Energitjenester texts name seismic and drilling,
  and the `seismikk` text is only about seismic.

Tests: `TestEnhSektor` (1, fails on the old data).

## Elopak gets packaging text, not order intake (2026-12-08)

ELO's page said «Ordreinngangen gir 6–18 måneders forutsikt», «book-to-bill»
and «Konjunkturfølsomhet påvirker ordrevolum», the Industri texts. Elopak sells
cartons that dairies and juice makers buy every day, which its own company text
says. `bransje: "emballasje"` in `tickers.json`, with a driver text and three
risk points (board, plastic and energy prices; new factories; currency).

- **Simulated** by regenerating every page from the old and the new code: only
  `/aksjer/ELO/` changes (driver text and risk list).
- BEWI was left alone: much of its business is insulation for buildings, which
  follows construction, not food and drink.

Tests: `TestEloEmballasje` (1, fails on the old code); `TestBransje` covers the
new texts.

## KOA's new dividend policy (2026-12-08)

Kongsberg Automotive's Q3 release (NewsWeb 684565) says the board approved a
new dividend policy on 21 October 2026, «aimed at providing shareholders with
competitive and sustainable returns over time», and that the policy is on the
company's website. The company text said only that the last dividend came in
2007. One sentence now states the decision and that the notice does not give
the content.

- **The policy itself was not found.** It is not in the release or the report
  PDF, and the investor pages on kongsbergautomotive.com did not show it on
  8 December. When it can be read, the text can say what it is.
- No claim that no dividend is proposed: that would go stale the day one is.
- Passed `valider_innledning.py --skriv` (275 words). KOA is not in
  `EN_TICKERE`, so no English translation goes stale.

Tests: `TestKoaTekst` (1, fails on the old text).

## Frequency follows what the company says (owner, 2026-12-08)

The owner's rule: if the company calls its dividend semi-annual, it is
«Halvårlig»; anything paid on top is extra. Checked against the notices:

- **ENTR is «Halvårlig».** Entra's notice reads «semi-annual dividend for H2
  2025» (665342), and the policy is semi-annual distributions, as cash or as
  buy-backs (the first half of 2026 was a buy-back worth about 1,10 kr a share).
  The rate stays 1,10 kr and is labelled «siste 12 mnd».
- **CAMBI and BOUV are «Årlig».** Each pays an ordinary dividend in spring and
  an «additional» / «supplementary» dividend in autumn for the same financial
  year, under an AGM authorisation (685509, 685523). Neither calls it
  semi-annual, so the autumn payment is extra. Not `tillegg_er_ordinaert`:
  that is for Wilhelmsen-type policies that describe two payments.
- **The gate had to change too.** As «Årlig» the round holds two payments,
  `betalt_kan_bli_arsrate()` needs one, and `sporre_om_engangsutbytte()`
  stopped before NewsWeb was asked. `flere_enn_frekvensen()` now opens it when
  the round has more payments than the frequency.
- **Simulated** with live NewsWeb over all 155 rows: the gate opens for six
  more stocks (SUBC, BOUV, NORBT, GOD, SOAG, CAMBI), one NewsWeb lookup each.
  Only CAMBI moves: 0,75 → 0,30 kr «siste 12 mnd, uten engangsutbytte» (the
  0,45 kr additional dividend is taken out). BOUV stays at 3,00 kr, which is
  already the ordinary dividend. Regenerating the pages changes the three
  stock pages (frequency label, title, meta), the sector pages for Eiendom,
  Industri and Informasjonsteknologi, `/aksjer/`, the payout toplist, the
  calendar and the counts in two articles.
- **Keep ENTR, CAMBI and BOUV out of the title measurement of 16 December.**
- Not changed: `_lag_utbetalingsaar()` divides the rate by the number of
  months. ENTR has only April as a recurring month today, so the section is
  not shown; if October comes back while the window holds one payment, the
  per-payment figure would be half the real one.

Tests: `TestFrekvensEtterSelskapet` (3, all fail on the old code).

## No five-year growth without a running dividend (owner, 2026-12-09)

ELK showed «Utbyttevekst 5 år +18,9 % p.a.» beside a 0,00 kr annual rate (last
paid 2 May 2025), and REACH got the «Utbyttevekst» goal and place 13 on
`/aksjer/utbyttevekst/` with 29,5 %. The figure is measured correctly from
the first to the last whole year, but reads as a dividend that is growing.

- `vekst_5ar_vist()` in `fetch_stocks.py` and `vekst5arVist()` /
  `vekstTekst()` in `ui.js` give no growth when `arsrate_kilde` is `stoppet`,
  `pause` or `kun_engangs` (`UTEN_LOPENDE_UTBYTTE`). The paused and one-off
  stocks already had 0; only ELK and REACH carried a figure.
- **Stock page:** no «Utbyttevekst 5 år» row in the key figures (the row is
  left out when there is no figure, as on the paused pages), no «Utbyttevekst»
  badge or goal, no growth sentence in the driver text, and no place on the
  growth toplist.
- **App:** «—» in the list column, the card, the modal, the key-figure table
  and the comparison; no goal, and out of «Best utbyttevekst».
- `utbytte_vekst_5ar` in `aksjer.json` is unchanged, so the figure returns by
  itself when the company pays again.
- **Not changed:** the score (`beregnScore()`, `scoreForklaring()`) and the
  sustainability rating (`beregnBaerekraft()`) still count the growth. They
  are their own rules and were not part of the owner's choice.
- **Simulated** by regenerating every page with old and new code: ELK, REACH
  and the growth toplist change (REACH out, «Snitt vekst» 44,0 → 43,7 %), and
  nothing else.
- Keep ELK and REACH out of the title measurement of 16 December; their titles
  did not change, but the pages did.

Tests: `TestVekstNaarUtbyttetErStoppet` (4, three fail and one errors on the
old code) and `ui.test.js` (+1).

## 2020 Bulkers is AHTS Group, ticker AHTS (2026-12-11)

A special general meeting on 8 December renamed 2020 Bulkers Ltd to AHTS
Group Ltd, and the shares have traded as `AHTS` since 10 December (NewsWeb
688427, 688442). The ISIN is unchanged (BMG9156K1018). `sjekk_utdaterte.py`
raised `ikke_pa_bors` for `2020` the same day (issue #243), and the page stood
at 8,07 kr while Euronext had 16,33 on 11 December.

- **Yahoo split the history.** `AHTS.OL` has the right price but only data from
  29 November and no dividends; the history since 2021 stays under `2020.OL`,
  whose price stopped at 8,07. With only the new symbol the page would lose the
  chart and the history and fall under `uten_utbyttebevis()` (noindex).
- **`ticker_yf_historikk`** in `tickers.json` names the old symbol.
  `skjot_yahoo_serie()` in `fetch_stocks.py` takes the old series up to the first
  date of the new one, then the new, for both the dividends and the price
  history. AHTS carries `"ticker_yf_historikk": "2020.OL"`. When Yahoo has moved
  the history to `AHTS.OL`, the field can go; until then the new series wins
  from its first date in any case.
- **Pages.** `/aksjer/2020/` is a hand-written redirect to `/aksjer/AHTS/`, as
  `/aksjer/CADLR/` is. `data/kurs/2020.json` is now `data/kurs/AHTS.json`. The
  change is on `/avnoteringer/`, and the shipping article links to AHTS.
- **NewsWeb answers under AHTS.** The issuer sign was never `2020`, so the
  ex-date, report and paid-in-capital lookups now reach the company's notices.
  `lopende_utbytte_fra` (2026-05-01) still holds the rate at 0 until a new
  payment.
- **Until the data job has run**, `aksjer.json` holds a `2020` row and no
  `AHTS` row. `regenerer_sider.py` would then write a full page over the
  redirect; no workflow runs it, and `kodeendring.yml` starts the data job on
  merge. If the first `AHTS` fetch fails, there is no fallback row for one run.
- **Simulated** with the row renamed: `/aksjer/AHTS/` renders with chart and
  history, is in the sitemap, and `/aksjer/2020/` stays a redirect.

Tests: `TestAhtsTickerbytte` (3; the splice test needs pandas and runs in CI),
`TestLopendeUtbytteFra` and the frequency test now read `AHTS`.

## AKVA is struck from Oslo Børs on 15 December (2026-12-11)

Yanmar's bidder carried out the compulsory acquisition after close on
7 December (NewsWeb 688318, payment of NOK 161 per share no later than
24 February 2027), and Oslo Børs decided on 11 December to strike the shares
from 15 December, with 14 December as the last listing day (688790). The event
text said the dates were not announced; it now gives them, with notice 688790.
**On 15 December remove AKVA from `tickers.json` and add it to
`/avnoteringer/`**, with a redirect or a removed page as for ZAL.

Tests: `TestAkvaHendelse` (rewritten, fails on the old text).

## Skue and Romerike approved the merger (2026-12-11)

The general meeting and the board of trustees in both banks approved the
merger on 8 December (NewsWeb 688423, 688424). Completion is planned for
1 September 2027, subject to the Financial Supervisory Authority and the
Competition Authority. The two event texts said the plan «skal behandles»
that day; they now state the decision, with date 8 December and the new
notice ids. Types are unchanged (`fusjon_overtar` for SKUE, `fusjon` for
ROMER).

Tests: `TestSkueRomerVedtatt` (1, fails on the old text).

## The app's «Høyest yield» list in Verktøy → Annonsert (2026-12-11)

`_annBygTopp()` sorted every stock with a yield and ignored the ranking rule,
so AKAST (sale proceeds, 45,1 %) and STST (wind-down) stood as number 1 and 9
while the «Høyeste yield» card on the same screen showed OET. Found by the
maintenance agent on 8 December. `annonsertTopp()` in `ui.js` now filters with
`iRangering()`, as the toplists and the card do. The list sorts on the annual
rate, not on an announced amount, so the heading is «Høyest yield», not
«Høyest annonsert yield». No Python copy.

Tests: `ui.test.js` (+1, fails on the old code).

## The year under «Siste utbytte» in the app modal (2026-12-11)

The card showed «0,2991 NOK (2025)» in one line with `truncate`, and at 390 px
the year was cut to «(20…» for ELK, ALNG, NRC, BINT, BORR, HEX and KOA. The
year is what tells the reader the payment is old. `modalKort()` takes an
optional third argument that stands on its own line and is never cut, and
`sisteUtbytteKort()` puts «sist betalt i 2025» there under the same rule as
`sisteUtbytteTekst()` (nothing paid in the last 12 months). The compare table
and the calendar description keep the one-line text.

Tests: `ui.test.js` (+1, fails on the old code).

## Hafnia pays its dividend in TORM shares (owner, 2026-12-11)

Hafnia's board decided on 8 December to pay the third-quarter 2026 dividend
as TORM shares, about 0,0380 TORM shares per Hafnia share (NewsWeb 688436, ex
17 December, delivery around 5 January 2027). The company says this covers the
regular dividend for both the third and fourth quarter. The notice calls it a
«Special Dividend» with an ex-date and no kroner amount. That stopped the
paid-12m rule, and the page fell back to last year's 3,98 kr (4,36 %), less
than one ordinary payment. Sjekk 7 warned about it.

The owner chose to show the cash paid in the last 12 months, with a box about
the share distribution, rather than a pause. A pause would have taken HAFNI out
of the rankings and off the English list.

- **A new event type, `utdeling_i_aksjer`**, with `aksjeutdeling_ex` (the
  ex-date of the share distribution). It is not in `HENDELSE_UTEN_MAL`, so the
  goals, the rankings and the English page stay. It is mirrored in
  `HENDELSE_TITTEL` / `HENDELSE_KORT` in `ui.js` and `HENDELSE_EN` in
  `engelsk.py`.
- **`bruk_aksjeutdeling()`** sets the annual rate to the strict 12-month window
  (`utbytte_12m_liste`), and the card reads «siste 12 mnd». A payment on the
  share distribution's own ex-date is left out, in case Yahoo records the TORM
  shares as a dividend. The rule runs after the pause step.
- **It ends by itself.** `aksjeutdeling_over()` uses `pause_opphevet()` with
  `aksjeutdeling_ex` as the limit: a payment or an announced ex-date after
  17 December removes the event and the rule, and the normal rules take over.
  Until then the figure falls as old payments leave the window. It goes from
  9,62 kr to about 7,86 kr when March 2026 leaves it.
- **Simulated** over all rows: only HAFNI moves (3,98 → 9,62 kr, 10,53 %). The
  regenerated pages change for HAFNI (box, rate) and wherever HAFNI's yield
  counts: the Shipping average on the other shipping pages (9,8 → 10,1 %), the
  market median on the sector pages, the toplists and `/aksjer/`. The title is
  unchanged («ex-dato 17. des 2026», no amount). Keep HAFNI out of the title
  measurement of 16 December anyway, since the page changed.

Tests: `TestHafniAksjeutdeling` (6, all fail or error on the old code).

## The English version for the whole catalog (owner, 2026-12-12)

The owner decided to extend the English pages from the 30 of the launch to the
whole catalog. The pages are built from the data, so the work is translating
the company texts: 109 were left on 12 December.

- **A rule replaces `EN_TICKERE`.** `kan_faa_engelsk_side()` in
  `fetch_stocks.py` says no to B-shares (the tickers in
  `_NEWSWEB_UTSTEDER_EKSTRA`, WWIB and ODFB), to pages without dividend
  evidence (`uten_utbyttebevis()`, noindex in Norwegian too) and to companies
  leaving the exchange (`hendelse_uten_mal()`). `har_engelsk_side()` also
  needs a company text in `data/tekster_en.json`. No English page goes out
  with numbers and template text only, which is the pattern AdSense rejected.
- **One rule for both languages.** The Norwegian template (hreflang and «In
  English») and `engelsk.generer_engelske_sider()` both call
  `har_engelsk_side()`, so one never points at a page the other has not built.
- **A stale translation keeps the page.** When a Norwegian company text is
  corrected, the page stays and only «About the company» drops out until the
  text is translated again (`oversett.gjeldende()`). Without that, a page
  would vanish every time a company text was fixed.
- **The translation queue** (`oversett.py --ko`) skips companies that can
  never get a page, so no tokens go on them. 140 of 156 can get one.
- **Stocks without a running dividend get a page too**, as in Norwegian:
  ELK, REACH, BEWI, ENH, AHTS and NOD read «… dividend and yield», with no
  amount and no yield in the title. NOD was left out of the launch for that
  reason and comes in now, since its text was already translated.
- **The overview** says «Dividend figures for N companies on Oslo Børs (and
  Euronext Growth)», counted at build time, instead of «some of the largest».
- **How it rolls out:** the `oversetter` agent takes 20 to 25 texts a round,
  largest market cap first, one PR per round. `kodeendring.yml` watches
  `data/tekster_en.json`, `data/ordliste_en.json`, `scripts/engelsk.py` and
  `scripts/oversett.py`, so a merged round starts the data job and its pages
  go live within the hour. A PR that only touches `data/` runs no tests in
  `tester.yml`; run `oversett.py --sjekk --streng` and `test_engelsk.py`
  locally before merging. Round 1 (25 texts, #251) gave 56 pages.
- **Simulated** by regenerating every page with the old and the new code:
  only NOD gets a new English page, and the overview, the sitemap and NOD's
  Norwegian page change with it.

Tests: `TestLansering` in `test_engelsk.py` (5, rewritten; they error on the
old code).

## Five company texts the translator flagged (2026-12-12)

Translating round 1 found five places where the Norwegian company text was out
of date or could be misread. Each was fixed in Norwegian through
`valider_innledning.py --skriv` and in English through `oversett.py --skriv` in
the same commit, so no English page lost «About the company» for more than one
data run.

- **CAPT:** the Q3 dividend is paid-in capital too (687730), so the text now
  says the dividends for the second and third quarters of 2026 were.
- **BAKKA:** «et nytt anlegg i Skálavík og Applecross i Skottland» read as if
  Skálavík were in Scotland. It is in the Faroe Islands, and the text says so.
- **BONHR:** «delt i fire» was followed by five names. Bonheur reports four
  segments, Renewable Energy, Wind Service, Cruise and Other Investments
  (Q3 report 685187), and Fred. Olsen Seawind sits in Renewable Energy. The
  text now groups Renewables and Seawind as renewable energy.
- **ELK:** the list of years skipped 2024. The dividend for 2024 (ex 2 May
  2025) was small, and the text now says so without an amount.
- **AKSO:** «verkstedet Aker etablerte» could be read as «the workshop that
  Aker founded». It now names Akers mekaniske Verksted.

Not changed: «femdeler» against «femtedeler» across texts; both are correct.

## Six company texts from translation round 2 (2026-12-12)

The translator flagged six texts. Each was checked against the notices, fixed
in Norwegian through `valider_innledning.py --skriv` and in English through
`oversett.py --skriv` in the same commit.

- **MEDI:** said the policy «er et årlig utbytte» and that the board «ba» for a
  quarterly authorisation. The EGM gave it in October 2026, and the first
  quarterly dividend went ex the same month (684699).
- **MORLD:** the sentence on shareholders with documented lower paid-in capital
  is now attributed to the company's notice (685676), in its own terms.
- **HSHP:** «skulle bli majoritetseier fra april 2026» is now a fact: Himalaya
  has held the majority in 2020 Bulkers Management since 1 April 2026 (Q1
  report 674084).
- **PLSV:** «Selskapet har sagt at det har tro på å holde dagens utbyttenivå»
  had no source in any report. It now says the Q3 2026 distribution was at the
  same level as the quarters before (687610).
- **SNTIA:** «datasentre: datasentre for Nscale» reworded.
- **MAS:** the sentence about approval is dated (November 2026, SalMar's Q3
  report 685406), and MAS has a `hendelse` of type `oppkjop` (677853): Heimstø
  has agreed to sell about 70 % to SalMar at 39,50 kr, and minority holders
  are to be offered the same price after completion. The maintenance agent
  never flagged it, since the July notices fell before its first window. The
  event takes MAS out of the rankings and off the English list
  (`kan_faa_engelsk_side()`), so `/en/stocks/MAS/` is removed by the next data
  run. **When SalMar completes, update the event; when Oslo Børs strikes the
  shares, move MAS to `/avnoteringer/`.**

Simulated by regenerating every page from old and new data: the six stock
pages, `/aksjer/`, the Havbruk sector page, five English pages and the English
overview change (81 → 80 companies), and nothing else.

Tests: `TestMasHendelse` (2).

## The maintenance agent sees the sale of a stake (2026-12-12)

Måsøval went five months without an event. Heimstø agreed on 8 July to sell
about 70 % to SalMar (677856, 677853), and `UT_MULIG` in `vedlikehold.py` knows
only offers and mergers, so no title matched. The notices also fell before the
agent's first run, and nothing had looked further back. A scan of every catalog
issuer's notices (16 months) found MAS the only company on its way out without
an event.

- `aksjepost_i()` finds a title that names a trade and «aksjene i», «shares in»
  or «stake in» followed by the name of a company in the catalog. The longest
  name wins (Aker BP before Aker). `klassifiser()` takes `navn` ({ticker:
  name}) and puts the notice under «Mulig ut» with the tickers of the company
  the shares are in, also when the notice sits under the buyer (SalMar) or an
  issuer outside the catalog. B-shares follow the issuer.
- `AKSJEPOST_STOY` keeps out placements, block sales, flagging, insider trades,
  buy-backs and employee programmes. Each of them hit the first draft.
- **Measured** on all 13 826 exchange-wide notices from 1 June to 12 December
  and 10 971 titles in the catalog issuers' lists: the new hits are the four
  Måsøval notices and Cadeler A/S' statement on Cadeler plc's share exchange
  offer (683075). Every other group is unchanged.

Tests: `TestAksjepost` (7, six fail on the old code).

## The rapport agent reads the company text against the report (2026-12-12)

Translation round 2 found company texts that the notices had overtaken weeks
earlier (MEDI, HSHP, PLSV, CAPT, ELK). No check reads a company text again
after it is written: the gate in `valider_innledning.py` checks form, and the
company-text agent checks facts once. The rapport round of 22 November found
that Medistim's dividend had become quarterly and the rate was fixed, but the
text kept saying «årlig utbytte» for three more weeks.

- **`.claude/agents/rapport.md`** has a new step 2b: print the company text
  and hold it against the source file. Point 5 of the agent's report,
  «Selskapsteksten mot rapporten», is required for every company, also when
  nothing is wrong. A finding is a claim the report or notices have
  overtaken, future tense about a date that has passed, a plan or belief no
  notice states, the qualifiers in the dividend policy, or a takeover, merger,
  wind-down or pause the text does not mention. Each finding quotes the
  sentence word for word, with the source, the notice id and a proposed
  sentence. The agent does not edit the text.
- **The PR description carries it** under `## Selskapsteksten mot rapporten`
  and `## Funn underveis`, also when the main session collects several agents'
  batches into one PR.
- **`/status` keeps the finding open** while the quoted sentence still stands
  in `data/tickers.json`, and lists it under «Klar for agent» for
  `selskapstekst`, with `oversetter` when the text has an English translation.

## Nine company texts from translation round 3 (2026-12-12)

Checked against the notices, fixed in Norwegian through
`valider_innledning.py --skriv` and in English through `oversett.py --skriv` in
the same commit.

- **BEWI, BINT:** both said BEWI has paid nothing since 2022. BEWI paid an
  extraordinary dividend with ex-date 2 December 2026, approved by an EGM on
  1 December (685533, 685546). The texts now say so and speak of a way back to
  an *ordinary* dividend.
- **SKUE:** the owner bodies of both banks approved the merger with Romerike on
  8 December (688423); completion is planned for 1 September 2027, subject to
  the authorities. A sentence that mixed a main clause with an at-clause was
  split.
- **PEN:** the fourth distribution of 2026 (ex 1 December, 686765) is also
  paid-in capital, so the text says «alle fire i 2026».
- **AKAST:** the text said the May 2026 payment was «et eget utbytte» from the
  HMH listing and that money from NES Fircroft was expected. The May notice
  (673290) bases it on the 2025 accounts and classifies it as paid-in capital,
  and NES Fircroft paid its distribution in October (683754). «Hvert kvartal»
  now says the amounts followed the sales.
- **REACH:** «Da denne teksten ble skrevet i oktober 2026» is now «Per desember
  2026»; no payment has been announced since.
- **GSF, HUNT, CAMBI:** word order, a missing «det», and «frem» → «fram».
- **BINT's name** was right in the company text and wrong in this file (see
  «KMCP → BINT»).

## Eleven company texts from translation rounds 4 and 5 (2026-12-12)

The translator flagged sentences the notices had overtaken. Each was checked
against NewsWeb, fixed in Norwegian through `valider_innledning.py --skriv`
and re-saved in English in the same commit.

- **VISTIN:** the 2025 dividend was higher than 2024's, not lower, paid in May
  and November 2026 (665600, 685078).
- **EIOF:** two dividends in 2026, not one a year (671233, 688334); Viking
  Reach was sold and delivered in October 2026 (684796).
- **WEST:** the dividend came back for the third quarter, ex 15 October 2026
  (684030).
- **AQUA:** the move to Euronext Growth was decided on 26 November (687473),
  and existing ASK holders may keep their shares (683894).
- **NISB:** a merger plan, to be voted on 15 December, completion planned
  2 August 2027 (686188, 687851). Not written as approved.
- **BOR:** the extraordinary dividend of November 2026 (685169).
- **GOD:** the additional dividend was approved on 15 October (684130).
- **AHTS:** the acquisition was largely completed on 1 October 2026; the
  sellers became large owners (683400, 683401). «Styreleder» is gone, since the
  EGM of 8 December elected a new board (688427).
- **TRSB:** nine-month result instead of the first quarter (686428), and
  completion around 4 May 2027 after clearance (685232).
- **BMA:** the liquidity reserve is dated to 30 September 2026 (685857).
- **AASB:** Selbu and Hegra approved their merger in August 2026 and are to
  join Eika (679541, 671752).

The gate rejects any figure followed by «kr», so no amounts per share were
added. Six texts with unclear wording (MGN, SPOG, NRC, SB68, MELG, FFSB) follow
below.

**Six more, the same day.** Wording that could be misread, and NRC's text,
which the agent found out of date while fixing it:

- **MGN:** the three 2025 payments are named by ex-month (March, April, July;
  640297, 644647, 651599).
- **SPOG:** says Egers Sparebank became Eiker Sparebank (annual report 669508),
  and that the gifts come from the primary capital's share of the profit.
- **NRC:** the cap is half of last year's group result (a bond term, Q3 report
  685675). NRC is suing Bane NOR over its final claim (688144). The November
  capital markets update states an intention to distribute all available cash,
  an ambition of a dividend from financial year 2027, and refinancing of the
  bond with bank debt by the end of Q1 2027 (685675).
- **SB68:** three foundations, one each for Harstad, Ofoten and Lofoten
  (686439); the number of banks in the alliance is gone, since it drifts.
- **MELG:** two offices in Melhus municipality, two in Trondheim (Heimdal and
  Bassengbakken).
- **FFSB:** outside Eika and SpareBank 1, a member of De Samarbeidende
  Sparebanker, which joined LOKALBANK in 2024 (642689).

## The whole site in English, step by step (owner, 2026-12-12)

The owner wants the whole site in English, one part at a time, each part
live and checked before the next starts. The planned order is cheapest and
most useful first:

1. **Sector pages** (done, below). The 14 sector texts were already translated.
2. **About, method, privacy, terms and FAQ.** Trust pages; the English footer
   links to the Norwegian ones today.
3. **The dividend calendar** (`/en/dividend-calendar/`): generated table, the
   script's labels and the `.ics` feed.
4. **Toplists and the report calendar.**
5. **Report summaries** (150): needs an English gate like the Norwegian one.
6. **Articles** (14, about 30 600 words): one per PR; some are about Norwegian
   tax and may be better rewritten for readers abroad than translated.
7. **Front page, tools and the app.** The app's strings live in `ui.js`, so
   this is the largest piece and comes last, if at all.

### Step 1: sector pages under `/en/stocks/sectors/`

- **One page per sector with a translated sector text**
  (`fs.engelsk_sektorside()`, the same rule as the stock pages: a stale
  translation keeps the page and hides only the text). URL slugs come from
  `SEKTOR_EN` (`energy`, `energy-services` …). `/en/stocks/sectors/` lists them
  as cards with count, average yield and the three highest yields.
- **Same numbers as the Norwegian page:** `fs.sektor_snitt_yield()`,
  `fs.sektor_topp()` and `fs.i_rangering()`. The table holds every stock in
  the sector; a stock without an English page links to the Norwegian one and
  says so. Markers for stocks that are leaving are in `HENDELSE_KORT_EN` /
  `RANGERING_KORT_EN`. The generated Norwegian analysis text is not translated.
- **Links both ways.** The English menu has «Sectors», stock-page breadcrumbs
  read Stocks › Sectors › Energy › EQNR, and the Sector column on
  `/en/stocks/` links to the sector page. The Norwegian sector pages and
  `/aksjer/sektor/` carry hreflang and «In English».
- **The sitemap walks `en/`** for every `index.html`, so a new English page
  type needs no change there.
- **Below 24rem** the English menu hides the word mark beside the logo; with
  «Sectors» it was 63 px too wide at 320 px.
- Measured on a regenerated copy at 320, 390 and 1280 px in both themes: no
  overflow, no tap target under 44 px except the logo link, no script errors.
  Titles over 60 characters drop «on Oslo Børs».

Tests: `TestSektorsiderEn` (4) in `test_engelsk.py`.

### Step 2: about, method, privacy, terms and FAQ under `/en/`

- **Five fixed pages** (`FASTE_SIDER` in `engelsk.py`): `/en/about/`,
  `/en/method/`, `/en/privacy/`, `/en/terms/` and `/en/faq/`, written by
  `generer_faste_sider_en()`. A page exists only when its translation is in
  `data/tekster_en.json`; otherwise it is removed and the footer links to the
  Norwegian page with «(Norwegian)» (`_footer()`, `har_fast_side_en()`).
- **The gate has a third kind, `side`.** `oversett.py --kilde side SLUG` gives
  the Norwegian page as `norsk_side_kilde()` reads it: the body up to the
  footer, without scripts, styles, menu, breadcrumb and the «In English» line,
  with the count markers emptied. The checksum is taken of that, so adding the
  link did not make the translations stale. Pages allow a length ratio of
  0,6 to 1,6 (`SIDE_FORHOLD`), since tax answers are adapted for readers
  abroad.
- **A Norwegian edit does not hide the page.** A stale page translation stays
  up, and `--ko` lists it first. Translate it again when the Norwegian page
  changes; `TestFasteSiderEn` does not fail on staleness, or every edit to
  `/faq/` would break CI.
- **Markers.** The English pages fill `<!--N:…-->` themselves from
  `antall_verdier()` in `fetch_stocks.py`, the same values
  `oppdater_antall_i_sider()` writes.
- **Privacy carries no AdSense script**, like `/personvern/`, and loads
  Google's consent tag for the «Change consent» button. `/en/faq/` has a
  FAQPage built from its own `<details>`.
- The Norwegian pages carry hreflang and «In English» under the H1.
- Measured at 320, 390 and 1280 px in both themes: no overflow.
- **Fixed from the translation (2026-12-12):** `skatt()` now says «shielding
  deduction», as the glossary does (`TestOrdlisteISkatt`). The Norwegian pages
  were corrected and the English ones re-saved in the same commit:
  - `/faq/`: the 5-year average is whole years, up to five, without registered
    special dividends, as on `/metode/`; ASK needs an EEA company on a
    regulated market; the front page shows a selection; «markedssykluser»;
    no dashes.
  - `/vilkaar/`: NewsWeb as a source, and Euronext Growth.
  - `/personvern/`: Euronext Growth, and no dashes.
  - `/metode/`: the rule for a dividend paid in another company's shares
    (Hafnia).

Tests: `TestFasteSiderEn` (6) in `test_engelsk.py`.

### Step 3: the dividend calendar under `/en/dividend-calendar/`

- **The same rows as `/utbyttekalender/`** (`fs.kalender_rader()`), written as a
  finished table by `kalender_side_en()` in `engelsk.py`: Stock, Ex-dividend
  date, Last day to buy, Dividend per share, Yield, Payment, Status
  (Proposed, Approved, Paid), Frequency, Sector. Nothing is translated, so the
  page always exists. It is rebuilt with the other English pages on every run.
- **No script.** The search, filters and sorting in `assets/utbyttekalender.js`
  are Norwegian and are not loaded. The table has the classes of the Norwegian
  one (`kal-tabell tett-tabell tabell-fast tett-stablet`), so it looks the same.
- **Links.** A stock with an English page links there, others to the Norwegian
  page with «(Norwegian page)». The sector links to the English sector page.
- **Year and meta** follow the Norwegian rules: «2026 and 2027» from
  `KALENDER_NESTE_AAR_FRA_MND`, and no number in the meta except the years.
- **`/en/dividend-calendar/exday.ics`** (`kalender_ics_en()`) is the English
  feed, with UIDs ending `-en@exday.no` so it does not collide with the
  Norwegian one.
- **The Norwegian calendar** has hreflang in the hand-written head, outside the
  `KAL-HODE` markers, and «In English» under the H1 from `lag_kalender_kropp()`.
- **Menu.** «Calendar» is in the English menu. With four links it was 79 px too
  wide at 390 px, so under 30rem the logo stands without the word mark and
  «Sectors» is left out (reached from `/en/stocks/` and the breadcrumbs).
- Measured at 320, 390 and 1280 px in both themes: no overflow.

Tests: `TestKalenderEn` (6) in `test_engelsk.py`.

### Step 4, first part: the top lists under `/en/stocks/`

- **Four pages:** `/en/stocks/highest-yield/`, `dividend-growth/`,
  `consistent-dividends/` and `lowest-payout/` (`TOPPLISTER_EN` in
  `engelsk.py`, written by `generer_topplister_en()`). The slugs are
  lower-case, so they cannot collide with a ticker, and the clean-up in
  `generer_engelske_sider()` keeps them.
- **One selection for both languages.** `toppliste_utvalg()` and
  `TOPPLISTE_REGLER` in `fetch_stocks.py` hold the filter and the sort order,
  and the Norwegian `generer_topplistesider()` uses them too. The two can no
  longer list different stocks. Regenerated in a copy, the four Norwegian
  pages differed only by hreflang and «In English».
- **The analysis text is built in English** from this run's numbers
  (`_toppliste_tekst_en()`), the same points as `_toppliste_analyse()` but
  without dashes. It is not a translation and has no entry in
  `data/tekster_en.json`, so it needs no gate.
- **The table** is `_rad_en()` with a rank and the list's own figure. A stock
  without an English page links to the Norwegian page and says so. No price
  column, as on `/en/stocks/`.
- `/en/stocks/` links to the four lists.
- Measured at 320, 390 and 1280 px in both themes: no overflow.

Tests: `TestTopplisterEn` (4) in `test_engelsk.py`.

### Step 4, second part: the report calendar under `/en/report-calendar/`

- **The same dates as `/rapportkalender/`.** `rapport_kommende()` in
  `fetch_stocks.py` gives the upcoming report dates and the months, and both
  languages use it. Regenerated in a copy, the Norwegian page differed only
  by hreflang and «In English».
- **Written by `rapportkalender_side_en()`** as finished HTML: tiles, month
  jumps, the analysis (`_rapport_tekst_en()`, built from this run's numbers),
  one table per month (Stock, Report, Yield, Ex-dividend, Sector) and a FAQ
  whose FAQPage matches the visible text word for word (`rapport_faq_en()`).
  The page is removed when there are no upcoming dates.
- **No «Recently published».** The report summaries are Norwegian (step 5),
  so the page links to the Norwegian report calendar for them.
- Linked from `/en/stocks/` and `/en/dividend-calendar/`, not the menu (the
  menu is full at 390 px).
- Measured at 320, 390 and 1280 px in both themes: no overflow.

Tests: `TestRapportkalenderEn` (3) in `test_engelsk.py`.

### Step 7 in three parts, and 7a: the front page under `/en/`

Step 7 is split (owner, 2026-12-12): **7a** the front page (and later
`/utforsk/`, `/uke/`, `/bevegelser/`), **7b** the tools and calculators (the
mortgage and FIRE calculators assume Norwegian tax; decide first whether to
rewrite or leave them out), **7c** the app, only if Search Console in January
shows English traffic.

- **`/en/`** (`forside_side_en()`, `generer_forside_en()`): the three numbers
  from `fs.forside_tall()`, links to every English page, and the two lists
  from `fs.forside_grupper()`, so the selection is the Norwegian one. The text
  is written in English in `engelsk.py` and holds no stored number. No search
  and no «This week» yet.
- The English logo links to `/en/`. `index.html` carries hreflang (outside the
  generated blocks) and «In English» under the intro.
- Measured at 320, 390 and 1280 px in both themes: no overflow.

Tests: `TestForsideEn` (2) in `test_engelsk.py`.

### «EN» in the Norwegian menu (2026-12-13)

- **Every Norwegian page** has «EN» beside «Åpne app» (`site-sprak-btn`): the
  template in `_site_nav_html()` and the 32 hand-written pages with a menu.
- **Where it goes.** The link points at `/en/`. A small inline script right
  after it reads the page's `link[rel="alternate"][hreflang="en"]` and points
  the link at the English version of the same page when there is one, so no
  page needs a hand-kept URL. A stock without an English page, an article or a
  tool goes to the English front page. Without JavaScript it goes to `/en/`.
- **New page with an English version:** add the hreflang links in `<head>`;
  the button follows by itself.
- **Narrow screens.** With «EN» the menu was 18 px too wide at 320 px, so under
  23rem the logo stands without the word mark, as on the English pages.
- Measured at 320 to 1280 px in both themes on eight page types: no overflow,
  the button 44 × 44 px, and the right target on each.

Tests: `TestSprakknapp` (2) in `test_fetch_stocks.py`.

### One frame for both languages (owner, 2026-12-13)

The owner found the English pages a different experience from the Norwegian
ones. The frame is now shared, so the two can only differ in language:

- **One menu.** `MENY` in `fetch_stocks.py` holds every item with its Norwegian
  and English name and URL, and `_site_nav_html(active, sprak)` builds both.
  The English pages call it from `_dokument()` (`_aktiv_meny()` picks the
  active item from the path). An item without an English page links to the
  Norwegian one with `hreflang="nb"`, and in a submenu «(Norwegian)» follows
  the name. **Change the menu in `MENY`, and the hand-written Norwegian pages
  in the same commit** (`TestSidemeny`).
- **The language button stands in the same place:** «EN» on Norwegian pages,
  «NO» on English ones, each pointing at the same page in the other language
  through its hreflang link. The English menu has no app button (owner: the
  app waits).
- **«In English» under the H1 is gone** from the templates and the seven
  hand-written pages; the button replaces it.
- **Footer and breadcrumb:** the English footer has the Norwegian layout
  including the Facebook link, and the English breadcrumb starts at `/en/`.
- Next steps, each on the owner's «go»: the front page, the stock page
  section by section, then sector, toplist and calendar pages.

Tests: `TestFellesRamme` (3) in `test_engelsk.py`.

### The English front page has the Norwegian layout (2026-12-13)

Step 2 of the shared look. `/en/` (`forside_side_en()`) now has the sections
of `index.html` in the same order and with the same classes: the top with
search, three figures and OSEBX, the two dense lists with price, change and
the one-year line, «This week on Oslo Børs», and sector cards. Tools and
articles exist only in Norwegian and are left out.

- **Styles are read from `index.html`** (`_forside_stil()`, its first
  `<style>`), so the two front pages cannot drift apart.
- `_dokument(..., ramme=False)` gives full-width sections like the Norwegian
  front page; other English pages keep `.wrap`.
- **Search:** `assets/forside-sok.js` takes the link from the fifth field of
  each row in `#sok-data` (the English page links to the English stock page,
  or the Norwegian one when there is none), and on `<html lang="en">` writes
  «4.2%» and «No stock by that name».
- `kurslinje_svg(..., sprak="en")` gives the line an English label.
- English figures keep English formatting (period decimal, «NOK 15.53»).
- `assets/kurstabell.js` is not loaded on `/en/`: it writes Norwegian numbers.
  The prices are the data job's, as on the other English pages.

`test_engelsk.py` had `unittest.main()` above `TestFellesRamme`, so those
tests never ran; it now stands at the end. Tests: `TestForsideSomNorsk` (1).

### The English stock page gets dates, FAQ, related stocks and the report box (2026-12-13)

Step 3, group A of the shared look. The English stock page now has the parts
of the Norwegian one that are built from the data alone:

- **Dividend dates** (`datoer_en()`): the next ex-date, the last day to buy and
  the payment date, or «Yield against the sector» (above, below or in line
  with the average, the same ±20 % band) when no date is announced. A line
  links to the English dividend calendar.
- **FAQ** (`faq_par_en()`, `faq_en()`): next ex-date, the annual rate, how often
  and the streak, in English from this run's numbers, with a FAQPage in the
  page's JSON-LD. A paused stock is told so. The tabs now read Overview,
  Dividends, Key figures, FAQ, as in Norwegian.
- **Other … stocks with a dividend** (`relaterte_en()`): `fs.velg_relaterte()`,
  the same selection as the Norwegian page.
- **Latest quarterly report** (`rapport_boks_en()`): the summaries are
  Norwegian, so the box names the period and date and links to the Norwegian
  report page, and a «Reports» tab does the same.

Groups B (streak and year strip) and C (assessment, drivers, risk, yield
against the sector in prose) are left until Search Console shows English
readers. The ASK section stays Norwegian only.

`_kropp()` used `pb-8`, which the stylesheet does not have (`sjekk_klasser.py`
caught it on `en/index.html`); it is `py-8` now.

Tests: `TestAksjesideDelerEn` (4) in `test_engelsk.py`.

### The English stock page gets the streak and the year strip (2026-12-13)

Group B of the stock page. `utbytterekke_en()` and `utbetalingsaar_en()` in
`engelsk.py` give «{TICKER}'s dividend streak» (12 years or more in a row) and
«The dividend through the year» (the twelve-month strip, for stocks that pay
more than once a year), in `#utbytte` after the history, as on the Norwegian
page. The classes and CSS are the Norwegian ones.

- **One rule for both languages.** The crisis list and the count of cuts
  moved out of `_lag_utbytterekken()` into `REKKE_KRISER`, `rekke_kriser()`
  and `rekke_nedganger()` in `fetch_stocks.py`. The strip reads
  `maaneder_kilde()` and `UTBETALINGER_PR_AAR`, as the Norwegian one does.
  The Norwegian output is byte for byte the same for all 156 rows.
- On 13 December the streak shows on 40 pages and the strip on 60, in both
  languages. Group C (assessment, drivers, risk) still waits for January.

Tests: `TestRekkeOgAarEn` (4) in `test_engelsk.py`.

## AKVA is off the exchange (2026-12-15)

Oslo Børs struck AKVA Group from 15 December, last listing day 14 December
(NewsWeb 688790), after Yanmar completed its offer of 161 kr per share and
compulsorily acquired the rest on 7 December (688318). `sjekk_utdaterte.py`
raised `ikke_pa_bors` the same day. AKVA is out of `tickers.json`, and
`aksjer/AKVA/` (with the report page), `data/kurs/AKVA.json` and
`data/rapporter/AKVA.json` are deleted, as for ZAL. `/avnoteringer/` has the
row. The sector page, `/aksjer/`, the front page, the calendar and the English
pages lose AKVA on the data run that the change to `tickers.json` starts.

Tests: `TestAkvaAvnotert` (1) replaces `TestAkvaHendelse`.

## The delisting skill (`.claude/skills/avnotering/`, 2026-12-16)

ZAL, ELMRA and AKVA were taken out by hand with the same steps, and AKVA's PR
failed CI once because `sitemap.xml` still listed its pages. The skill writes
the steps down: check the notice, choose the variant (gone from the exchange,
or a new ticker with a redirect as for CADLR and AHTS), edit `tickers.json`,
delete or move the files, clean the sitemap, add the row on `/avnoteringer/`,
replace the stock's own test, run the tests and open one PR. It changes
nothing before the owner says go, never runs `regenerer_sider.py` in the repo,
and stops if the last listing day has not passed. Run it with «avnoter X» or
when `sjekk_utdaterte.py` reports `ikke_pa_bors`.

## Aqualis is on Euronext Growth (2026-12-18)

Aqualis' shares moved from Oslo Børs to Euronext Growth Oslo on 18 December,
with 17 December as the last trading day on the main list (NewsWeb 689357).
`sjekk_utdaterte.py` raised `feil_bors` the same day. `bors` in `tickers.json`
is now «Euronext Growth Oslo», so `ask_status()` gives «growth» and the page no
longer says new purchases can go on ASK. The `bytte_av_marked` event is gone,
since the move is done. The company text says the shares moved on 18 December
and keeps the company's statement that existing holders may keep them on ASK;
the English translation was saved again in the same commit. When
`ASK_MHF_FRA` is reached, AQUA flips with the other Growth stocks.

Tests: `TestAquaPaaGrowth` (1) replaces `TestAquaHendelse`.

### Step 7a, the rest: explore, this week and movers (2026-12-19)

`/en/explore/`, `/en/this-week/` and `/en/movers/` are three new entries in
`FASTE_SIDER` with a `data` key. Only the hand-written text is translated; the
rest is built in English from the data by `_DATABLOKKER` in `engelsk.py`.

- **The text to translate is marked.** `/utforsk/`, `/uke/` and `/bevegelser/`
  carry `<!--EN-KILDE:START-->` / `<!--EN-KILDE:SLUTT-->` around their prose,
  and `norsk_side_kilde()` reads only what stands between them. Edit inside the
  markers and the translation goes stale, as for the other fixed pages.
- **This week:** `fs.uka_hendelser()` over 14 days, as `/uke/`: ex-dates with
  the last day to buy, payments and reports, as static tables.
- **Movers:** the newest trading day in `data/priser.json`, the ten biggest
  gainers and losers and every stock. The page is static and rebuilt with the
  data job, so it says a stock page can show a newer price.
- **Explore:** the title and the count, the translated text, the English sector
  cards (`_sektorkort_en(lenke=False)`) and links to the lists and calendars.
- **Links in:** the English front page links to `/en/this-week/` and
  `/en/explore/`; the three Norwegian pages carry hreflang, so the «EN» button
  finds them. They are not in the menu or the footer.

Tests: `TestUtforskUkeBevegelserEn` (4) in `test_engelsk.py`.

### Step 7b, first tool: sector rebalancing (2026-12-19)

`/en/tools/sector-rebalancing/` is the English version of
`/verktoy/sektorrebalansering/`. The owner chose one tool per PR: sector
rebalancing first, then the dividend calculator with a tax-rate field, the
explainer `/utbyttekalkulator/` and the tools overview. The FIRE calculator waits
for the January measurement, and the mortgage calculator stays Norwegian only
(Norwegian interest deduction and shareholder model).

- **One script for both languages.** The calculator moved out of the page into
  `assets/sektorrebalansering.js`, which reads `<html lang>`: English sector
  names, «NOK 50,000» and «10.0%» on the English page, «50 000 kr» and
  «10,0 %» on the Norwegian one. Rows carry the Norwegian sector name in
  `data-sektor`, so both pages calculate the same. `sbBeregn()` is pure and
  tested.
- **The English page** is a `FASTE_SIDER` entry with `data: "rebalansering"`
  (`_rebalansering_blokk()` writes the calculator in English with the same ids)
  and `skript` (loaded through `_dokument(ekstra_skript=…)`). Only the article
  text is translated, between the `EN-KILDE` markers.
- **The menu** item «Sector rebalancing» in `MENY` points at the English page.
- **Trap met again:** a `.sr-only` span in a table header made the whole page
  155 px too wide at 390 px. The header uses `aria-label` instead.
- Measured at 320, 390 and 1280 px in both themes, both languages: no overflow,
  no script errors, and the same result for the example portfolio.

Tests: `TestSektorrebalanseringEn` (3) in `test_engelsk.py` and
`tests/sektorrebalansering.test.js` (3).

### Step 7b, second tool: the dividend calculator (2026-12-19)

`/en/tools/dividend-calculator/` is the English version of `/verktoy/kalkulator/`,
built the same way as sector rebalancing.

- **One script for both languages.** The calculator moved out of the page into
  `assets/kalkulator.js` (`kSim()`, `kDripGevinst()`, `kKr()`, pure and tested).
  It reads `<html lang>`: «NOK 265,330» on the English page, «265 330 kr» on the
  Norwegian one. Both pages give the same result for the same input.
- **The tax rate is a field the reader fills in.** It was already a field on the
  Norwegian page (37,84 %). The English page starts at 25 %, the withholding tax
  Norwegian companies deduct for shareholders abroad (the same rule as `skatt()`),
  and says a tax treaty may lower it and the reader's own country may tax too.
- **The «Etter skatt» column is gone.** It showed the portfolio value again, since
  the tax is already deducted from the dividend. The net dividend column stays.
- **What is translated:** only the article under the calculator, between the
  `EN-KILDE` markers. Its tax section was adapted for readers abroad without a
  rate the source does not hold. The three info boxes above it repeat the
  article and are not on the English page.
- `MENY` points «Kalkulator» at the English page.
- Measured at 320, 390 and 1280 px in both themes: no overflow, no script errors,
  and 100 000 kr at 5 % for 20 years gives 265 330 and a DRIP gain of 65 330 on both.

Tests: `TestKalkulatorEn` (3) in `test_engelsk.py` and `tests/kalkulator.test.js` (3).

### Step 7b, third: the explainer `/en/how-to-calculate-dividends/` (2026-12-19)

The English version of `/utbyttekalkulator/`, the page that works through the
formulas by hand. A `FASTE_SIDER` entry without `data`: the whole page between
the `EN-KILDE` markers is translated, and the page's own styles (calculation
boxes, tool link, scrolling table) come in through `head` (`_REGNE_STIL`).

- **Tax for readers abroad.** The Norwegian page got one paragraph: the
  shareholder model applies to residents of Norway, and Norwegian companies
  deduct 25 % withholding tax for shareholders abroad, less under a tax treaty.
  The English page has the same paragraph and points to the tax section on
  each company page.
- **Links.** The tool link points to `/en/tools/dividend-calculator/`, the
  closing links to `/en/stocks/` and the highest-yield list. The English
  calculator links back to the explainer.
- **The gate split numbers wrongly in tables.** `_tall()` in `oversett.py`
  replaced tags with a space, so `<td>5</td><td>129 000 kr</td>` became the
  number 5129000. A tag now breaks a number. Every saved translation still
  passes `--sjekk --streng`.

Tests: `TestForklaringEn` (3) in `test_engelsk.py`.

### Step 7b, last: the tools overview `/en/tools/` (2026-12-19)

- **Written in English in code, not translated** (`verktoy_side_en()`,
  `generer_verktoy_en()` in `engelsk.py`), like the toplist analysis. The
  Norwegian `/verktoy/` walks through all four tools; the English page lists the
  three that exist in English (dividend calculator, sector rebalancing, the
  explainer) and names the FIRE and mortgage calculators as Norwegian only, with
  `hreflang="nb"` links. No stored number, so it needs no gate.
- **Breadcrumbs.** `FASTE_SIDER` takes `forelder`, so the three tool pages read
  exday.no › Tools › … as the Norwegian ones read Verktøy › ….
- **Menu.** «Tools» in `MENY` points at `/en/tools/`, and `_aktiv_meny()` marks
  it on the tool pages. `/verktoy/` carries hreflang, so «EN» goes there.
- **The page CSS has an unlayered `h2` rule** that beats Tailwind's classes, and
  the cards are links. `_VERKTOY_STIL` scopes the card heading back to the size
  and colour of `/verktoy/`.
- Measured at 320, 390 and 1280 px in both themes: no overflow, no script errors.

Tests: `TestVerktoyEn` (3) in `test_engelsk.py`.

### Step 5: report summaries under `/en/stocks/{TICKER}/reports/` (2026-12-20)

The owner chose to build the English report pages and start with the ten
largest companies (EQNR, DNB, KOG, AKRBP, TEL, GJF, VAR, MOWI, ORK, FRO,
third quarter 2026).

- **A fourth kind in the gate, `rapport`.** The key is `TICKER/PERIODE`
  (`EQNR/2026-Q3`). `oversett.py --kilde rapport EQNR/2026-Q3` prints the
  fields the reader sees (`rapport_felt()`: resultat, nokkeltall, utbytte,
  plan, ellers) as JSON, and the translation is JSON of the same shape.
  `valider_rapport()` requires, cell by cell in the table, the same numbers,
  the same sign and the same unit (`RAPPORT_ENHET`: mill. → million, mrd. →
  billion, tusen → thousand, kr → NOK, tonn → tonnes, foe → boe; currency
  codes kept). Every prose field must keep its numbers; «3. kvartal» may be
  written «third quarter». The prose then goes through the usual checks
  (length, glossary, no Norwegian words, no dashes). The checksum is taken of
  the Norwegian fields, so a corrected summary hides the English one until it
  is translated again.
- **The page** (`rapport_side_en()`, `rapporter_en()` in `engelsk.py`) shows
  only the ticker's own reports with a current translation, newest first:
  period in English («Third quarter 2026»), «Presented», the NewsWeb link,
  Results, the table (Key figure, this period, the same period last year),
  Dividend, Dividend plan, Also in the report. No «Forrige rapport» column or
  «Utvikling over tid» yet: no translated company has two reports. The page
  is removed when no translation is current.
- **Links.** The stock page's report box shows the English result and links
  to the English page; the «Reports» tab follows. Without a translation both
  still link to the Norwegian page with `hreflang="nb"`. The Norwegian report
  page carries hreflang to the English one when it exists, so the language
  button finds it.
- **More companies:** translate with `--kilde` / `--skriv`, one batch per PR;
  `kodeendring.yml` starts the data job on `data/tekster_en.json`.

Tests: `TestRapporterEn` (5) in `test_engelsk.py`.

**What is missing in English is counted for `/status` (owner, 2026-12-20).**
Nothing fails when a new stock has only a Norwegian page, when a corrected
Norwegian text hides the English one, or when a report has no translation.
`oversett.py --dekning` (`dekning()`, `dekning_tekst()`) counts all three, and
also sector texts and fixed pages, only for what can get an English page, the
largest companies first. The `/status` skill runs it and always ends the
internal status page with an «Engelsk» section; work goes to `oversetter` as a
numbered point. The owner chose the internal page over a public one. On
20 December: 139 of 139 stock pages, 10 of 142 reports, nothing stale.
Tests: `TestDekning` (2) in `test_engelsk.py`.

### Step 6, first article: «Hva er ex-dato?» (2026-12-20)

`/en/articles/what-is-the-ex-dividend-date/` is the first translated article.
It is a `FASTE_SIDER` entry with `artikkel` (the headline): `fast_side_en()`
then takes the Norwegian article's own `<style>` and builds an Article JSON-LD
whose `datePublished`/`dateModified` are read from the Norwegian page
(`_artikkel_deler()`), so the dates follow when the Norwegian one is updated.

- **What is translated** stands between `EN-KILDE` markers in the Norwegian
  article: header, contents, the eight sections and the FAQ. «Les også» and the
  related pages are not on the English page. The FAQ link points at
  `/en/dividend-calendar/`, and the calendar links back (`EX_ARTIKKEL`).
- **Facts fixed in the Norwegian article first:** ASK has a shielding deduction
  (on the lowest deposit balance in the year), the non-existent row «Aksjesparekonto
  via fond» is gone, a Friday purchase for a Monday ex-date settles on Tuesday
  (the record date), and a paragraph says Norwegian companies deduct 25 %
  withholding tax for shareholders abroad. Both pages carry hreflang.
- **Unsourced claims removed the same day:** the T+1 paragraph now states the
  EU switch on 11 October 2027 (ESMA, Euronext's T+1 programme, Finanstilsynet),
  the «85–95 %» price drop is replaced by the reasoning without a figure, the DNB
  example is an imagined company, and the article has no em dashes left
  (`sjekk_sprak.py` OK).
- **Next articles:** one per PR, the same way: markers in the Norwegian article,
  an entry with `artikkel`, and `oversett.py --kilde/--skriv side articles/…`.
  There is no English article index yet, and «Articles» in `MENY` points at the
  Norwegian `/artikler/`.

Tests: `TestArtikkelEn` (3) in `test_engelsk.py`.

### Step 6, second article: «Hva er direkteavkastning?» (2026-12-20)

`/en/articles/what-is-dividend-yield/`, the same way as the first. The Norwegian
article got two sentences before it was translated: the withholding tax for
shareholders abroad, and a pointer to `/metode/` for the notes added after
October («siste fire utbetalinger», «utdelinger på pause», «bare engangsutbytte
siste 12 mnd»). «Fakta sist kontrollert» stays 21 October, since the rest was
not rechecked. «Les også» was moved out of `<article>` into its own `.prose`
div, so the `EN-KILDE` block closes the article tag it opens. The English text
uses the English page labels («last 12 months», «Dividends paid», «proposed»)
and links to the Norwegian articles with `hreflang="nb"` and «(in Norwegian)».
`/en/stocks/highest-yield/` links to it (`YIELD_ARTIKKEL`). Quarter labels
are written in words: the gate reads «Q1 2026» as the number 12026.

**An English article for US readers** is noted in `ROADMAP.md`, to be written
after the Norwegian articles are translated.

Tests: `TestArtikkelEnYield` (2) in `test_engelsk.py`.

### Step 6, third article: «Slik vedtas utbytte» (2026-12-20)

`/en/articles/how-dividends-are-approved/`, the same way as the first two. The
BEWI paragraph in the Norwegian article was in the present tense about a
dividend that has since been approved and paid; it now says the general
meeting approved it on 1 December (685533, 685546). «Fakta sist kontrollert»
stays 17 November, since the rest was not rechecked. The English text names
the Norwegian laws in English (Public Limited Liability Companies Act,
Financial Institutions Act, Register of Business Enterprises), says Ascension
Day is a Norwegian public holiday, and tells the reader that the filters and
«Nytt siden sist» exist only in the Norwegian calendar and app. The English
dividend calendar links to it (`VEDTAK_ARTIKKEL`).

Tests: `TestArtikkelEnVedtak` (2) in `test_engelsk.py`.

### Step 6, fourth article: «Sparebanker på Oslo Børs» (2026-12-20)

`/en/articles/savings-banks-oslo-bors/`, the same way as the first three. The
merger box in the Norwegian article said the Skue/Romerike and
Nidaros/Stadsbygd plans «skal behandles» on 8 and 15 December; both were
approved (688423, 689070), and the text now says so. «Fakta sist kontrollert»
stays 4 December. The English text links banks with an English page to it
(ROMER to the Norwegian page, since it has none), says who can open an ASK
(corrected 2026-12-22: residents of the EEA, not only of Norway), and gives «grunnfondsbevis» as the old
Norwegian name. «Høland og Setskog Sparebank» is in `egennavn`. The English
Financials sector page links to it (`SPAREBANK_ARTIKKEL`).

Tests: `TestArtikkelEnSparebank` (2) in `test_engelsk.py`.

### Step 6, fifth article: «Norske shippingaksjer» (2026-12-22)

`/en/articles/norwegian-shipping-stocks/`, the same way as the first four. The
Norwegian article was corrected first, and the date «Fakta sist kontrollert»
stays 9 October, since the rest was not rechecked:

- **ASK and Euronext Growth is law, not a proposal.** The Storting adopted it on
  14 December 2026 (Lovvedtak 20 (2026-2027), skatteloven § 10-21 second
  paragraph), with effect from the 2027 income year.
- 2020 Bulkers is AHTS Group in the two lists. «Over 2 000 prosent» of the
  share price came from Yahoo's frozen price and is gone.
- The quarterly table is dated (third quarter 2025 to second quarter 2026), and
  a paragraph gives the third quarter of 2026 from the report summaries.
- One paragraph on the 25 % withholding tax for shareholders abroad.

The English Shipping sector page links to it (`SHIPPING_ARTIKKEL`). `_tall()` in
`oversett.py` now resolves entities, so «5&nbsp;000» is 5000 and not 5 and 000.

Tests: `TestArtikkelEnShipping` (3) in `test_engelsk.py`.

## Nidaros and Stadsbygd approved the merger (2026-12-20)

The board of trustees in Nidaros and the general meeting in Stadsbygd approved
the merger on 15 December (NewsWeb 689070); completion is planned around
2 August 2027, subject to the Financial Supervisory Authority. NISB's event
text and company text both said the plan «skal behandles» that day. Both now
state the decision; the event carries date 15 December and notice 689070, type
unchanged (`fusjon_overtar`). The English company text was saved again in the
same commit.

Tests: `TestNidarosVedtatt` (2).

## ASK opens to Euronext Growth on 1 January 2027 (2026-12-21)

The Storting adopted the change on 14 December 2026 (Lovvedtak 20 (2026-2027),
skatteloven § 10-21 second paragraph): shares must be listed on an exchange or
admitted to trading on a multilateral trading facility, with effect from the
2027 income year. The company must still be resident in the EEA, and there is no
transition rule, so moving shares in from an ordinary account counts as a sale.

- `ASK_MHF_FRA = "2027-01-01"` in `fetch_stocks.py` and `ui.js`;
  `TestAskStatus.test_samme_dato_i_appen` keeps them equal.
  `ASK_MHF_FORSLAG_TIL` is gone. The 16 Growth stocks flip on the first data run
  of the new year. The app also recalculates a stored `growth` status after the
  date, so an old row does not say no.
- **The sentence for a stock that can be held** said «notert på Oslo Børs» for
  every stock. It now says «handles på Euronext Growth» for those that are.
- The hand-written texts are phrased to be true both before and after the date:
  `/faq/`, the articles on ASK, tax and savings banks, and the English FAQ and
  savings bank article. «Fakta sist kontrollert» is unchanged, since only this
  rule was rechecked. `/metode/` said nothing about Growth and ASK.

Tests: `TestAskStatus` (3 new, 1 replaced) and `ui.test.js`.

### The article on it: `/artikler/euronext-growth-ask/` (2026-12-22)

Written from the statute, Skatte-ABC A-10, the Securities Trading Act and
Euronext's rule books (Growth part II of 1 September 2026, Oslo Rule Book II).

- **The table of the 16 Growth stocks is static and dated** (paid per share in
  the 12 months to 21 December 2026). It does not follow the data job; a
  sentence points to the stock pages. Remove a row when a stock leaves.
- **Brokers.** On 22 December neither Nordnet nor DNB had published a date for
  Growth shares on ASK, and Nordnet's help page still said no. The article says
  so with the date. Update that paragraph when they announce something.
- Skatteetaten's page and Skatte-ABC still described the old rule that day. The
  paragraph saying so can go when they are updated.

**In English the same day:** `/en/articles/euronext-growth-share-savings-account/`
(`GROWTH_ARTIKKEL`), built the usual way. In the table, stocks without an
English page link to the Norwegian one, marked (NO). The English FAQ and the
articles on savings banks and shipping link to it. Two of the English articles
said ASK is open only to taxpayers resident in Norway. Taxation Act § 10-21
first paragraph says private individuals resident in the EEA, and for holders
abroad a withdrawal beyond the deposits counts as a dividend (fourth
paragraph). Both are corrected, and the Norwegian Growth article says so.
Tests: `TestArtikkelEnGrowth` (2).

## SEO round for the English pages (2026-12-22)

From the SEO review of the same day (figures stay out of the repo):

- **Stock descriptions answer the question.** `meta_beskrivelse()` read
  «Equinor (EQNR) dividend per share, yield, ex-dividend months and payment
  history.» on every page without a coming ex-date. It now gives the amount,
  the yield and the usual ex-months, from the same rule as the title
  (`fs.utbytte_i_tittel()`), as whole sentences within 155 characters
  (`_meta_av()`). A proposed dividend says «has proposed».
- **`/en/report-calendar/` links to every English report page**
  (`nylig_framlagt_en()`), as the Norwegian one does. They had one link in.
- **Stock pages link to the articles** (`les_mer_en()`, «Read more»): the
  ex-date article on every page; payout above 100 %, savings banks, shipping and
  Euronext Growth only where they apply. The tax section links to the tax
  article for Norwegian companies.
- **`x-default` stays Norwegian.** Pointing it at the English page was proposed
  and dropped: it is not established that Google counts Norwegian searchers as
  `nb`, and if not they would be sent to the English page. English searchers
  already match `en`.

Tests: `TestSeoEn2212` (5).

## Six more articles in English and `/en/articles/` (2026-12-22)

The owner said to translate the rest of the articles. Six went out together:
the share savings account (`share-savings-account-ask`), dividends and tax
(`dividends-and-tax-norway`), reinvesting, the calendar guide, the mortgage
comparison and sector weights. Two were
held back because their figures were from August and partly wrong (years with a
dividend described as unbroken streaks, counts that disagreed with each other).

- **`hva-er-payout-ratio` was rewritten the same day** with figures dated
  22 December 2026 and translated (`what-is-payout-ratio`). Streaks come from
  `utbytterekke()`. The August claim that a long record goes with a payout under
  50 % did not hold: the eleven stocks with 27 years in a row span 21 to 111 %.
- **Payout was not always right on the site** (found while checking that
  article). Fixed the same day, see «Payout is our own rate over earnings».
- **`beste-utbytteaksjer-2026` stayed Norwegian only** (owner). It got a 2027
  edition in January with fresh figures, and that one is translated
  (`ROADMAP.md`).
- **`/en/articles/`** (`artikler_side_en()`) lists the English articles from
  `FASTE_SIDER`, newest first. A new entry with `artikkel` appears by itself.
  «Articles» in the menu points there, and the articles have it in the
  breadcrumb.
- **The calendar guide's number blocks** (`<!--FREKV:…-->`) are built in English
  by `frekvens_blokker_en()`, with the rules of `lag_frekvens_blokker()`. The
  blocks are emptied in `norsk_side_kilde()`, or every data run would have made
  the translation stale. Change a rule in one and the other must follow.
- **Links in older English texts** now go to the English article when there is
  one. `TestArtiklerEn2212` fails if a new translation leaves such a link behind.
- **Norwegian corrections on the way:** the ASK article said payment comes one
  to three weeks after the ex-date (one to two); the tax article now names the
  25 % withholding tax for shareholders abroad; the mortgage article told the
  reader to move shares into ASK without saying that it counts as a sale.

## Payout is our own rate over earnings (2026-12-22)

Yahoo's `payoutRatio` was shown as it came. Checked against the third-quarter
reports, it was off by more than 15 % on about 40 of 126 stocks:

- **An old or partial dividend.** AFG 54 % from the May payment alone (92 %),
  SBMO 36 % (72 %), AURG 31 % (94 %), EIOF 23 % (78 %), FRO 57 % (83 %).
- **A payout for companies with a loss.** BWO showed «Sunn payout ratio (44 %)
  — god buffer» on earnings of −1,67 kr. Also ENTR, PEN, GENT, AFK and VEND.

`sett_payout()` now sets `payout_ratio` to the annual rate on the page divided
by `eps_12m` (new field). It runs in `fetch_stocks.main()` after everything
that sets the rate, and in `regenerer_sider.py`. `payout_av()` gives 0 (unknown)
for a loss, no running dividend, and from 500 %. So the paused stocks and
AKAST have no payout any more. A row without `eps_12m` keeps its old figure.

**Earnings per share.** `trailingEps` agrees with the reports and with Yahoo's
own quarters for every stock that could be checked, except three savings banks:
SBNOR 21,19 (15,84), HGSB 32,60 (about 9,8) and ROMER 66,54 (about 10).
`eps_fra_info()` catches them without an extra request: a savings bank earns
*less* per certificate than profit divided by certificates, since the primary
capital owns the rest, so more than 1,25 times that (`EPS_MAKS_MOT_RESULTAT`)
cannot be right, and profit per share is used. Opposite signs mean unknown
(ROMER). JAREN, TRSB and ELK are at 1,14 to 1,17 and correct. Only companies that report
in NOK are compared. `pe_fra_info()` uses the same figure, so SBNOR's P/E went
from 9,6 to 12,8 and HGSB's from 4,8 to 16,8.

**Not caught:** JIN. Yahoo gives 0,62 kr some days, while four quarters are
0,287 dollars, about 2,80 kr. Its payout then reads 27 % instead of 6 %.

The payout article, `/metode/` and both English translations carry the new
figures. The toplist text no longer says «mangler vi inntjeningstall» about
companies with a loss.

Tests: `TestPayoutAvArsraten` (9).

## The app's OSEBX comparison uses the same purchases (2026-12-23)

«Siden kjøp» measured OSEBX from the very first purchase, also for money put
in years later. A test portfolio with purchases from 2023 to 2025 read +45 %
against +78 %. For the same amounts on the same dates OSEBX gave +58 %.

- `osebxForSammeKjop()` in `portefolje.js` measures each lot still held from its
  own purchase date and weights by the cost basis, the figure the portfolio
  percentage is built on. `beregnKostbasis()` returns the lots, with `dato`.
- A sold lot leaves both sides. A purchase before the series starts is measured
  from its first day, and the card says so. The nearest date is used, since the
  series has one point a week before the last two years.
- YTD and «1 år» still show OSEBX alone.
- **Dividends on shares since sold are out too** (same day). Their cost is not in
  the figure, so counting the dividend made the return too high. Each lot carries
  the dividend it has received, and `beregnKostbasis()` returns the sum for the
  shares still held as `utbytteEide`. «Faktisk avkastning» says «på aksjene du
  eier». `mottattUtbytte` is still everything received, for the tax year and the
  detail row; IRR covers sold shares as well.

Tests: `portefolje.test.js` (+6).

## Text fields in a flex row need `min-w-0` (2026-12-23)

An `<input class="flex-1">` does not shrink below the browser's own minimum
width. On `/innstillinger/` that pushed «+ Opprett» out of the card: all of
it at 320 px, and 26 px of it at 390 px. Five fields now carry `min-w-0`: new
portfolio, rename, the CSV import, the stock selector and the amount in the
stock modal.

Test: `TestSkjemafeltKrymper`.

## The app no longer reloads on the first visit (2026-12-23)

`sw.js` takes over open pages at once (`skipWaiting()`, `clients.claim()`), and
`initVarsler()` reloads the app when that happens, so an open app gets the new
files after a deploy. On the first visit there was no Service Worker before, so
the reload only gave a jump and a second download of `aksjer.json`. It now
skips the first takeover when the page had no controller. A new version still
reloads the app once, also in the same session as the first visit.

Tests: `ui.test.js` (2).

## «Sluttkurs» only after the close (2026-12-23)

The OSEBX line on both front pages said «Sluttkurs» («Close») about any last
point, also from the data runs at 08:41, 11:41 and 14:41, when the exchange is
open. `osebx_hentet_underveis()` now decides for both languages: a point from
the same day as the fetch, fetched before 16:45 in Oslo (`SLUTTKURS_FRA`), reads
«Hentet ons. 23. des kl. 11.50». The auction ends at 16:25 and Yahoo runs about a
quarter of an hour late.

**`engelsk.py` had its own copy of `fetch_stocks` in the data job.** The job runs
`fetch_stocks.py` as `__main__`, and `import fetch_stocks` in `engelsk.py` then
loads a second module, where `DATA_SIST_OPPDATERT` is empty. `/en/` has therefore
lacked «Figures fetched …» since it was built, and no test saw it, since the
tests and `regenerer_sider.py` import the module by name. The main block now
registers itself as `fetch_stocks`.

Tests: `TestForsideTopp` (+2), `TestOsebxLinjeEn` (1).

## A shared stock link shows one price (2026-12-23)

`/app/?aksje=EQNR` opens the modal before `mergPriser()` has read
`priser.json`. `oppdaterModalEndring()` then replaced only the change, so the
header read 380,10 kr with the change that belongs to 381,90. When the price
differs from the one the modal was drawn with (`data-pris`), the modal is now
drawn again, since yield, the paid table and the calculator are built on it too.
The open tab is kept. It happens once, right after the page has loaded.

Test: `ui.test.js` (1).

## «1 av 3 aksjer» in the app's list headings (2026-12-23)

The headings «Annonsert / vedtatt» and «Forventet / estimert» counted the rows
on the current page, so the list said «1 aksje» with an ex-date when three
had one. `gruppeTelling()` now counts the whole filtered list and says «1 av 3
aksjer» when the rest are on another page. Test: `ui.test.js` (1).

## Ex-date notifications on Android (2026-12-23)

`sjekkExDatoerDirekte()`, the check that runs when the app opens, used
`new Notification()`. Chrome on Android throws `TypeError: Illegal constructor`
on that, so no notification came and the rest of the list was skipped.
`visVarsel()` goes through the Service Worker first, and a notification that
could not be shown is tried again next time. Checked in Chromium and with a
constructor that throws, not on a phone. Test: `ui.test.js` (1).

## The keyboard reaches the stock window in the app (2026-12-23)

With a stock open, 60 of 60 Tab presses landed on the page behind it.

- The window takes focus when it opens (`flyttFokusInn()`), Tab stays in it
  (`holdFokusIVindu()`, also for the shared portfolio and the QR code), and
  closing gives focus back to the row it was opened from, also when the list
  has been drawn again.
- Rows and cards in the list have `tabindex="0"` and open with Enter. Before
  this only a mouse or a finger could open a stock.

Test: `ui.test.js` (1), and measured in Chromium.

## The theme icon follows the theme on every page (2026-12-23)

The 30 hand-written pages showed the moon in both themes; only the templates
and the front page had the script that swaps the icon. `assets/style.css` now
decides from `.dark` («TEMAIKON»): the sun in dark mode, the moon in light. The
class names are swapped in the markup: `.sun-icon` holds the moon. Test:
`TestTemaikon`.

## `snitt_fra_aar`: no average across a business that was sold (2026-12-23)

Hunter's 5-year average came back as 61 %, with «48,3 prosentpoeng under
5-årssnittet» on the page. 2021 to 2023 hold the proceeds from the VLCC sales,
26,52, 26,52 and 40,85 kr. The rule from 22 November hid them only while the
price was under half of them, and the price went from 16 to 31 kr in a month.
A limit against the price cannot answer a question about the business.

`snitt_fra_aar` in `tickers.json` (HUNT 2024, AHTS 2026) is the first year an
average may hold. An average with an older year gets no yield, in
`utbytte_perioder()` and `utbyttePerioder()`; the amounts still show, since they
are facts. `sett_snitt_fra_aar()` runs in both scripts. Set it only when the
company has sold the business that paid.

Tests: `TestSnittFraAar` (2) and `ui.test.js` (1).

## `404.html` says that the page does not exist (2026-12-23)

It sent every reader to the front page without a word, so an old link to a
delisted stock looked like a fault. It now says the page is missing, names the
ticker when the address is a stock page, and links to the stocks, the calendar
and `/avnoteringer/`. Addresses under `/en/` get it in English. GitHub Pages
serves the file on every missing address, so every link in it starts at the
root. Test: `TestSide404`.

## AHTS fell 75 % when the new shares were listed (2026-12-23)

The price went from 13,31 to 3,30 kr on 23 December, and Euronext shows the same.
The acquisition shares, 1 207 519 195 of 1 230 450 101, had traded on Euronext
NOTC and joined the 22 930 906 shares on Oslo Børs that day (NewsWeb 689694). It
is not a split and not a data fault, so nothing is adjusted. The company text
says so in both languages. Up to 40 million more consideration shares follow
(689757).

## «Ditt utbytteår» (2026-12-23)

`assets/utbytteaar.js` sums up the user's year in four or five cards, with an
image to share on the last. It shows from 20 December to 31 January
(`utbytteaarNaa()`), as a card at the top of the app and a row under
Portefølje → Statistikk → Inntekt. The card can be closed for the year; the row
stays.

- **Same numbers as the rest of the portfolio:** `medBeregnetUtbytte()`, by
  ex-date, before tax, for the active portfolio.
- **Amounts are hidden** until the reader shows them, on the image as well.
- **The Nordnet import sets the buy date to the import date,** so a portfolio
  imported in November had almost no dividends for the year.
  `manglendeUtbetalinger()` finds the payments before the first registered buy,
  and the first card asks whether the reader owned the shares then. Nothing is
  added without a yes, and it can be undone. The answer applies to this summary
  only.
- **Percent against last year** only when the first buy is older than last year
  and nothing is assumed. Otherwise the card counts the companies that paid more
  per share than last year.
- The choices are stored in `localStorage` under `utbytteaar` (`{aar, lukket,
  hele}`). The image is drawn in the browser and sent nowhere; phones get the
  share sheet, computers a file.
- The window is the same dark green in both themes, like the image.

Tests: `tests/utbytteaar.test.js` (8).

## The year band and dividends on the price chart (2026-12-23)

Two things that show what a stock page is about, on the Norwegian and the
English page (`lag_aarsband()`, `kursgraf_html(..., utbetalinger=)`):

- **The year band** sits at the bottom of the price header: twelve months, green
  where the stock went ex in the last 12 months, and the next announced ex-date
  in the text colour (white in dark mode). It is built from what was paid
  (`utbytte_12m_liste`), not from `utbetalingsmaaneder`, which is shorter than
  the frequency for many stocks. On the ex-date itself the date is not «next»,
  since it is too late to buy. A proposed dividend says «Foreslått». Without
  dates there is no band (ACR and the others that have never paid).
- **The strip in «Utbyttet gjennom året» is gone.** The band replaces it, and two
  strips from two sources could have disagreed on one page. The text stays.
- **The chart** marks every ex-date in the period with a circle on the line. The
  amounts stand under it only when all of them fit; otherwise the note under the
  chart says just that the circles are ex-dates. The heading is «Kurs og
  utbytte» when there is a payment in the series.
- The app's chart is not changed.
- At 320 px the label and the ex-date ran out of the three tiles in the price
  header. Fixed in the same pass.

Tests: `TestAarsband` (6) and `TestRekkeOgAarEn`.

## The top of the app (2026-12-23)

The gear stood in the middle of the bar: logo, gear and theme button were three
loose items with `justify-between`. `.app-topp` now has the flat bar of the
website menu (page background, one line, no shadow), and the two buttons stand
together to the right in `.site-nav-actions`. The bar is 69 px, down from 83.
The theme icon follows `.dark` in `style.css`, as on every other page, so
`initDarkMode()` no longer swaps it.

**The app keeps its own logo** (`exday_logo_*.svg`); the owner prefers it to the
one the website had. Test: `TestToppenAvAppen`.

## The app's logo on the whole website (owner, 2026-12-24)

The menu carried the icon beside «exday.no» written in Inter. Every page in both
languages now shows the app's logo, from `_site_nav_html()` and the hand-written
pages.

- **`logo/exday_logo_meny_*.svg`** is the app's logo with the empty field to the
  right cropped away, 98 × 25 px. Under 21.5rem (320 px phones) the image is
  cropped to the icon, since the menu has no room for the word. 360 px has.
- **The old menu logo is kept** (owner: «ta vare på den andre logoen») as
  `logo/exday_menylogo_2026_*.svg`, with the letters as outlines. No page uses
  it. Do not delete it as unused.
- The generated pages were changed in the same commit with the string the
  template writes, so the old markup never met the new stylesheet.

Test: `TestMenylogo`.

## The dividend tax calculator, `/verktoy/utbytteskatt/` (2026-12-24)

The reader picks a stock, the number of shares, the purchase date and what they
paid, and gets the shield deduction and the tax for every year since 2023, in the
order and with the post numbers of Skatteetaten's «aksjeoppgave». Norwegian only.

- **Calculation:** `usBeregn()` in `assets/utbytteskatt.js`, pure. The tests
  redo Skatteetaten's own examples for 2025 and the one in the tax article. It
  starts in 2023, the first year with the factor 1,72; an earlier purchase takes
  the unused shield from post 311.
- **Data:** `oppdater_utbytteskatt()` writes the payments since 2023 into the
  page (`<!--SKATTEDATA:START-->`, about 25 kB) from both `fetch_stocks.py` and
  `regenerer_sider.py`. The price for the purchase week comes from
  `data/kurs/{TICKER}.json` and the reader corrects it.
- **A dividend is taxed in the year it is decided** (Skatte-ABC T-4-4.6.1), not
  the year it is paid. `usSkatteaar()` moves Equinor's February ex-dates (decided
  in October) and any ex-date before 10 January to the year before. Every
  January and February payment has a year selector. The app follows the
  same rule, see «The app's tax year agrees with the calculator».
- **Paid-in capital** is ticked for the payments the newest notice covers
  (`kapital_per_utbetaling()`): every payment from ten days before the notice.
  Atea's notice of 31 March covers both May and November. The app does
  the same.
- **Stock pages link with the ticker as anchor** (`#EQNR`), which gives no new
  URL for Google.
- **In January:** add the new rate in `SKJERMINGSRENTER` (`storage.js`),
  `US_RENTER` and the rate table on the page and in the tax article. Tests fail
  until the first three agree.

Tests: `tests/utbytteskatt.test.js` (11) and `TestUtbytteskatt` (7).

## «Bygg utbytteåret», `/verktoy/utbytteaar/` (2026-12-24)

The reader adds stocks and sees which of the twelve months have an ex-date, in
the look of the year band. The empty months are buttons that list who went ex
then, longest streak first, as a fact about history.

- **Data and table:** `oppdater_bygg_utbytteaar()` fills `<!--BYGGDATA:START-->`
  (118 stocks, 6 kB) and `<!--BYGGMND:START-->` (companies per month) from both
  scripts. The months are `utbytte_12m_liste`, as in the year band. A stock
  without a running annual rate is left out (`i_rangering()` and
  `utbytte_per_aksje` > 0), so AHTS and GSF are not there.
- **`assets/bygg-utbytteaar.js`**, pure functions tested. The search is
  `sokTreff()` from `forside-sok.js`. The selection is in the anchor
  (`#DNB,EQNR`) and in `localStorage` (`bygg_utbytteaar`); «Hent aksjene mine»
  reads the app's portfolio, or the favourites.
- **No layout shift:** on both new tools the script is loaded in `<head>`, and
  the page calls `byStart()` / `usStart()` right after the data. With the script
  after the content the page moved 0,1 on a slow network.
- `.prose` had no link colour, so links in the text on the tool pages looked
  like plain text. `style.css` sets it with `:where()`, so a page's own rule wins.

Tests: `tests/bygg-utbytteaar.test.js` (5) and `TestByggUtbytteaar` (5).

## The app's tax year agrees with the calculator (2026-12-24)

Statistikk → Skatt had two faults that the new calculator showed:

- **Paid-in capital was set on the last payment only, within 60 days of the
  notice.** Atea's November payment and Pexip's (67 days after the notice) were
  taxed as dividends. `_kapitalAndelFor()` in `portefolje.js` now uses the rule
  of `kapital_per_utbetaling()`, and `KAPITAL_ETTER_EX_DAGER` stands in both
  files with a test that compares them. A partial share (CMB.TECH, 68 %) gives
  two rows, one dividend and one capital. «Ditt utbytteår» counts them as one
  payment.
- **The tax year went by ex-date.** `skatteaarFor()` is the rule of
  `usSkatteaar()` (a test compares them), so Equinor's February dividend belongs
  to the year before. Only the shares held at 31 December count there; shares
  bought in January are taxed in the ex-year. The card says which dividends
  have moved, and names an announced one that belongs to the year but has not
  gone ex (`kommendeUtbytteIAaret()`).
- Paid-in capital is still shown in its ex-year. It is not taxed when paid, and
  no payment known today falls in early January.
- **Checked in Chromium** with ATEA, EQNR, PEXIP, CMBTO and DNB for 2025 and
  2026: dividend and capital are the same as in the calculator. The shield
  differs where unused shield is carried forward, which the app does not do and
  says so.

Tests: `portefolje.test.js` (+6, one replaced) and `utbytteaar.test.js` (+1).

## Utbytteskatt in the app (2026-12-24)

The owner asked why the two new tools were not in the app like the others. They
go in one per PR, and **the app runs the website's own script**, so a rule
exists once. This is the tax calculator: Verktøy → Kalkulator → Utbytteskatt.

- **Same HTML and script.** The block between `<!--US-KALK:START-->` and
  `<!--US-KALK:SLUTT-->` is copied into `app/index.html`, and a test fails when
  the two differ. Change both in the same commit. `usStart(app)` takes the data
  as an argument in the app and reads `#us-data` on the page.
- **Data.** `usRader()` builds the rows from `window.alleAksjer`, the form
  `skattedata()` writes on the page. A test compares the two on the real files.
- **From the portfolio.** `kjopTilSkatt()` gives what is left of each purchase
  after sales, before any deduction for paid-in capital, since the calculator
  deducts it. Own stocks stand first in the list. With several purchases there
  is a button for each, since the shield belongs to the share. A holding without
  a purchase date gets the number of shares, and the note asks for the date.
- **`skatteaarFor` in `portefolje.js` is now `usSkatteaar` itself.**
  `utbytteskatt.js` must be loaded before `portefolje.js`.
- **Shortcuts:** the tickers and a link in the Skatt tab open the calculator with
  the stock chosen, and the calculator links back.
- **Not taken over:** dividends the user has registered or corrected. The
  calculator uses the company's payments, with a tick box for paid-in capital.

Tests: `utbytteskatt.test.js` (+2) and `portefolje.test.js` (+1, one rewritten).

## Utbytteåret in the app (2026-12-24)

The second of the two: Verktøy → Kalkulator → Utbytteåret, built like Utbytteskatt.

- **Same HTML and script.** The block between `<!--BY-VERKTOY:START-->` and
  `<!--BY-VERKTOY:SLUTT-->` stands in both files, and `byStart(app)` takes the
  data as an argument. `byRader()` is the app's copy of `bygg_aar_data()`. Tests
  compare the block and the data. The search needs `forside-sok.js`, so the app
  loads it too.
- **It starts with the active portfolio** (the favourites when it is empty), and
  names the stocks that are not in the data, such as those leaving the exchange.
  `byStartutvalg()` keeps the saved selection when it holds every own stock, so
  the stocks the reader tried are still there next time. **The portfolio is never
  changed from here.**
- **In the app** a stock opens its window instead of the stock page, the address
  is left alone, and the share link points at `/verktoy/utbytteaar/`.
- **Shortcut** from «Måneder uten ex-dato». That card reads the pattern over
  three years (`utbetalingsmaaneder`), the tool the last twelve months, so the two
  can name different empty months. Each says what it measures.

Tests: `bygg-utbytteaar.test.js` (+3) and `portefolje.test.js` (+1).

## «Høyeste yield» for the reader's own stocks (owner, 2026-12-24)

With a portfolio, the third card at the top of the app shows the highest yield
among the reader's own stocks. It sorted them by itself, so STST (being wound
up) stood on top with 11,46 %, while the general card and the toplists leave
such stocks out. `hoyestYieldKort()` in `ui.js` now uses `hoyestYield()`, the
same rule as everywhere else. When the portfolio holds only such stocks, the
card shows a dash and says why («STST: avvikles»), and a portfolio without a
dividend no longer reads «Legg til aksjer».

**«Beste yield» in Porteføljeprofil** (Portefølje → Statistikk) had the same
fault and uses the same rule through `besteYieldTekst()`, so the two places
name the same stock. «Laveste yield» beside it still covers every stock the
reader owns.

Tests: `ui.test.js` (+2).

## Menu review (owner, 2026-12-24)

The owner asked for a review of the menu and said to fix all eight findings.
One PR each:

- **The submenu lost the mouse.** `.nav-dropdown` stood 4 px below its parent, and
  a slow mouse left the `<li>` in that gap and closed the menu. `top` is `100%`
  now. Never put air between a hover menu and its parent
  (`TestSidemeny.test_undermenyen_ligger_inntil_forelderen`).
- **One script and one source for the menu.** `assets/meny.js` runs the
  hamburger, the submenus and the theme button on every page except the app. It
  replaced a copy on 35 hand-written pages and eight in the templates. The copy
  on `/vilkaar/` set `open` on the wrong element, so its hamburger never opened.
  The hand-written pages get their menu from `scripts/synk_meny.py`, and
  `TestSidemeny` requires them to equal the template. **To change the menu: edit
  `MENY` or `_site_nav_html()`, run `synk_meny.py`, commit both.**
- **The hamburger closes** on Escape, on a tap outside, when focus leaves it and
  when the window gets wide. The page behind is dimmed and does not scroll.
  The lock is `overflow: hidden` on `<html>` only. The first version put it on
  `<body>` too, which took `sticky` from the menu, so it opened above the screen
  when the reader was down the page (live for a few minutes, #349). Test an open
  menu from a scrolled page, not only from the top.
  Opened from the keyboard, focus goes to the first link. `.hopp-lenke` is the
  first stop on every page. On a wide touch screen the first tap on a parent
  opens its submenu, the second follows the link.
- **Where the reader is** comes from the address: `_site_nav_html(sti, sprak)`
  marks the section (`meny_nokkel()`, both languages) and gives the page itself
  `aria-current="page"`. `/utbyttekalkulator/` marked «Kalkulator», another
  page, and `/rapportkalender/` marked only its parent.
- **The phone menu fits one screen.** Links were 36 and 43 px and the list was
  longer than the screen. It is two columns now, 44 px per link, with the group
  heading strongest: 565 px for 20 links, against 607 px of room at 390 x 664.
  At 320 x 568 the last row needs a scroll. The rules stand after the base rules
  for `.site-nav-menu` in `style.css`, or the base rules win.
- **New in the menu:** Topplister (the highest-yield list, which links to the
  other three), Kursbevegelser and Denne uka. Sektorer stands after the three
  groups, so the order is the same in the HTML and on the phone. A small arrow
  marks the groups on wide screens.
- `norsk_side_kilde()` drops `#etter-menyen`. The anchor had marked five
  translations as stale.
- **Search in the menu.** Every page has a magnifier in the bar, and «/» opens it
  too. `meny.js` builds the field on first use and fetches `data/sok.json` or
  `data/sok-en.json` (2,5 kB compressed), written by `oppdater_sokefiler()` in
  both scripts with the rows of the front page search. The search itself is
  `kobleSok()` in `forside-sok.js`, shared with the front pages. Without
  JavaScript the button is a link to the list of stocks. On phones up to 400 px
  «Åpne app» reads «App», so five buttons and the logo fit from 360 px.
- **The app's tabs are in the address** (`assets/faner.js`):
  `/app/#portefolje/statistikk/skatt`. A reload keeps the tab, a link can point
  at one, and the back button goes to the previous tab instead of leaving the
  app. Main tab and sub-tab are steps, the third level is not. The module only
  notes which button was pressed; the listeners in `ui.js` and `portefolje.js`
  still switch. **A new tab level goes in `FANENIVAA`.**
- **Back closes the stock window.** `visModal()` pushes `?aksje=` as its own step
  (`vinduIAdressen()`), and `lukkModal()` steps back out of it. A shared link
  has no step to go back to, so the parameter is removed instead.
- **Swiping between tabs** followed a hand-written order with Kalender before
  Portefølje, and a sideways scroll in a table could switch tab. The order is
  read from the screen, and a swipe that starts in something that scrolls
  sideways, a field, a chart or a window does nothing.
- **The app's tabs stand first and look the same at each level.** The main tabs
  (`.app-faner`) come right under the header and stick there. They stood below
  four number cards, 309 px down. Main tabs and sub-tabs (`.underfaner` with
  `.sub-tab-btn`) have a line under the chosen one, and the third level is pills
  (`.toppliste-pill`). The green filled buttons in Kalender, Portefølje and
  Statistikk are gone. The cards, the welcome banner and «Nytt siden sist» sit in
  `#oversikt-topp`, shown only on Oversikt → Aksjer. Short names on phones
  («Huslån», «Hva om?») keep the full name in `aria-label`. On a 390 px phone the
  content under Verktøy starts at 294 px instead of 580.

## An ad inside the top bar (2026-12-25)

The owner saw a 300 x 250 ad beside the logo in the app on 24 December. Google's
Auto ads choose the place, and the row could not wrap, so the gear and the theme
button stood outside the screen and the page was 198 px too wide. The menu on
the website breaks the same way when a box is put there. Whether the new top bar
from 23 December made Google choose the spot is not known.

- **The place is excluded in AdSense, by the owner:** Ads → Edit beside the site →
  Ad settings → Excluded areas, pick the area in the preview, Apply to site. It
  follows the CSS selectors, so **renaming `.app-topp` or `.site-nav` brings the
  ads back.** A whole path can be left out under Page exclusions.
- **The guard in `style.css`** («ANNONSE I TOPPLINJA») gives such an ad its own row
  under the buttons, and the menu stops being sticky while it holds one. It does
  not hide the ad. Checked with a dummy box, not with a real ad.
- **The app's tabs were behind the header** when the page was scrolled, since #355:
  both were sticky at `top: 0`. The check measured the position of the tabs, not
  whether they could be pressed. Only the tabs are sticky now. **Test a sticky
  element with `elementFromPoint()`.**

Tests: `TestAnnonseITopplinja` (2).

## The cards at the top of the app no longer push the page down (2026-12-25)

With a portfolio, everything under the top cards jumped 100 to 280 px on every
visit. «Nytt siden sist» and «Ditt utbytteår» can only be drawn when
`aksjer.json` has been read, and the stat cards grow when their labels change
to the portfolio's.

- **The app remembers the heights.** `huskKortplass()` in `ui.js` stores the
  height of each element in `KORT_PLASS` with the window width (`kort_plass`).
  A script in `<head>` of `app/index.html` holds that space from the first
  paint, and `slippKortplass()` releases it when the cards are drawn.
- **Not measured** on another tab (the top is hidden, heights are 0) or with
  «Vis N til» open.
- **A new kind of card in `#oversikt-topp`** goes in `KORT_PLASS`.
- The first visit, a new width and the first time a new card appears still
  jump once: the app cannot know the height before it has drawn the card.
- Measured with a portfolio at 390 px: layout shift 0,25 → 0,001.

- **«Til toppen» is hidden from the start** (same day). The button had no
  `hidden` in the HTML and was visible until the first scroll check, up to a
  second after every opening of the app.

Tests: `tests/kortplass.test.js` (4).

## A tap in the phone menu opened the wrong page (2026-12-26)

The owner tapped «Denne uka» and got the dividend calendar. On phones the
submenus are always open in two columns (since #351), but the rule that shows a
submenu on hover (`.has-dropdown:hover .nav-dropdown { display: flex }`) had no
width limit. The finger counts as hover, so the group went to one column between
touch and tap, and another link lay under the finger. All five submenu links that
were tried opened another page.

- The hover, focus and `.lukket` rules stand inside `@media (min-width: 861px)`.
- **Checking where a link is, is not enough.** The earlier checks measured
  positions and called `click()` on the element. Test a menu with real touch
  (`Input.dispatchTouchEvent`), and look at which link the click landed on.

Test: `TestSidemeny.test_hover_endrer_ikke_mobilmenyen`.

## «I dag» read 0,00 % on a holiday (2026-12-26)

On 25 December 153 of 155 stocks showed 0,00 % and «Kurs 25. des 2026» on
`/aksjer/`, the front page, the toplists and the stock pages, in both languages.
The data job runs on every weekday. That day it fetched the closing prices of 23
December, and `_kursdag()` stepped back over weekends only, so it called them the
prices of the 25th and measured them against the same closes in `priser.json`.
The app had the same gap, but showed no change at all.

- `_kursdag()` uses `er_borsdag()`, and `borsdag()` in `app.js` uses the new
  `borsfridager()`, a copy of the Python one (compared for 2020 to 2060).
- The count of trading days (`_borsdager_mellom()`, `borsdagerMellom()`) skips
  holidays too. From 23 to 28 December is one trading day. Counted by weekday it
  is three, and the figures would have been marked as old on the 28th.
- `kursferskhet.js` and `sjekk_kursferskhet.py` already knew the holidays.
- **A new rule about a trading day** goes through `er_borsdag()` / `borsdag()`,
  never through the weekday alone.

Tests: `TestKursdagPaaFridag` (4) and `app.test.js` (+3).

## An ad slot without an ad is hidden (2026-12-26)

Found in the full audit of 26 December, the first time a session could load the
live site with real ads (Playwright through the proxy, certificate check on).
Auto ads reserve the height before Google knows whether there is an ad. The
slot stayed empty: 280 px inside `.kurshode` on EQNR and DNB at 1280 px, about
470 px between the price and the tiles on EQNR on a phone, and above the H1 on
the front page. Lighthouse mobile on the live site gave a layout shift of 0,389
on the front page and 0,125 on EQNR; the limit is 0,1. It does not happen on
every load.

- `style.css` hides `ins.adsbygoogle[data-ad-status="unfilled"]`, Google's own
  rule. It never touches a filled ad, and no other rule may hide one.
- Tried on the live front page, DNB and TEL before it was built: no holes and a
  layout shift of 0,000, one load each.
- **It does not stop the jump on phones.** Google reserves the slot above the H1
  for one to two seconds before it is marked as unfilled and collapses, so
  Lighthouse still gave 0,389 on the front page and 0,115 on EQNR after this was
  live (26 December, two runs each). On PC the shift is 0. Only excluding the
  place in AdSense fixes it. Hiding a slot before Google has marked it would
  hide real ads.
- **A filled ad can still land in the price header.** That place is excluded in
  AdSense by the owner (Ads → Edit → Ad settings → Excluded areas), like the
  top bar. Renaming `.kurshode` or `.forside-topp` brings the ads back.
- The browser here sits in the US, so ads and the consent box differ from what a
  Norwegian visitor sees. `?fc=alwaysshow&fctype=gdpr` forces Google's consent
  box. Load live pages sparingly and never click an ad.

Tests: `TestTomAnnonseplass` (2).

## A shared portfolio never reaches Google (2026-12-26)

«Del portefølje» put the portfolio's name, total value and five largest
holdings in `/app/?del=…`, and Analytics reads the page address: the whole link
went to google-analytics.com, also without consent. The QR code (`?pf=`) was
removed from the address in time, but only by luck of the order.

- An inline script (`#delelenke`) stands before every other script in
  `app/index.html`. It moves `del` and `pf` from the address to
  `window.fraLenken`, which `app.js` and `ui.js` read. **Keep it first.**
- New links use `#del=` and `#pf=`, so the content is never sent to a server
  either. Links already shared with `?del=` still work.
- **Anything personal in an address must be taken out the same way**, before the
  Google scripts. Checked by loading the page with every request to Google
  stopped and read: none contained the portfolio.

Tests: `tests/delelenke.test.js` (5).
- **The QR import had never worked** (found while testing this): the preview was
  called with two lists and read the length of a third, so the app stopped with
  «Feil ved lasting av data» in the console and nothing on screen.

## The FIRE calculator and its text agree (2026-12-26)

The text under the calculator said 38 to 39 years where the calculator said 42,
30 where it said 34, and advised a *higher* yield to allow for inflation, which
shortens the time instead of lengthening it. ASK and an ordinary account gave
the same answer.

- **`assets/fire.js` (`fireBeregn()`)** is the only calculation, used by the page
  and by the app. On ASK the whole dividend is reinvested; on an ordinary account
  the tax of 37,84 % is taken every year. The example is 42 years on ASK and 53
  on an ordinary account.
- **Every figure in the text sits in `<span data-fire="month,yield,portfolio,
  saving,account" data-felt="aar">`**, and a test recalculates all of them.
  Write a new example the same way.
- Claims without a source are gone: the average wage, the historic yield of the
  index, dividend reinvestment programmes on Oslo Børs, REITs, and «22 %
  selskapsskatt» (it is the rate on ordinary income).

Tests: `tests/fire.test.js` (5).

## The mortgage calculator finds its own limit (2026-12-26)

The page said investing gave 120 000 to 130 000 kroner more with the standard
figures; the calculator above it said 45 347. The stated break-even rate, 6,38 %,
was a rule of thumb (return × 0,6216 / 0,78) that does not see that the tax on
shares is paid at the end. At 6,4 % the calculator said investing won.

- **`assets/huslan.js`** (`huslanBeregn()`, `huslanGrense()`) is used by the page
  and the app. The limit is found by running the same calculation until the two
  are equal: 6,79 % over ten years at 8 %.
- Figures in the text sit in `<span data-hl="rate,return,years" data-felt="…">`
  and are recalculated by a test, as on the FIRE page.
- **Known limit, now stated on the page:** when the loan is repaid before the
  period ends, the money that is freed is not counted, so repayment is better
  than the figure shows.

Tests: `tests/huslan.test.js` (5).

## /uke/ and /bevegelser/ are finished HTML (2026-12-26)

Both drew their lists with JavaScript from `/data/`, and `robots.txt` disallows
`/data/`. Google uses the longest matching rule, so it saw «Laster data…» above
empty tables. (Python's `urllib.robotparser` uses the first match and says the
opposite. Do not check robots.txt with it.)

- The data job fills `<!--UKE-LISTE:START-->` (`oppdater_uke_side()`) and
  `<!--BEV-LISTE:START-->` (`oppdater_bevegelser()`), called from both
  `fetch_stocks.py` and `regenerer_sider.py`, with the selection the English pages
  use: 14 days from `uka_hendelser()`, and the newest trading day in
  `priser.json`. `/uke/` has no script any more.
- **`assets/bevegelser.js`** redraws the three lists only when `priser.json` is
  newer than the page. The row is written in two places; the same expected row
  stands in both tests. Names and annual rates come from `#bev-data`, so
  `aksjer.json` is no longer fetched.
- Layout shift at 1280 px went from 0,40 (`/bevegelser/`) and 0,065 (`/uke/`)
  to 0.

Tests: `TestUkeOgBevegelser` (4), `TestTabellerHaandskrevneSider` (one replaced),
`tests/bevegelser.test.js` (3).

## Analytics is loaded after the page (2026-12-26)

With real ads, Lighthouse mobile gave a blocking time of 1 020 ms on the front
page and 1 160 ms on EQNR. Google's tag was about 200 ms of it. No page or
template loads `gtag/js` in `<head>` any more: `lastMaalekode()` in
`assets/consent.js` does it two seconds after `load`. The `gtag('consent',
'default', …)` block stays inline in every `<head>`, **before** the AdSense
script can read it, and what is queued in `dataLayer` is sent when the tag comes.

- Measured on a local copy, three runs each: blocking time from the tag 180–270 ms
  → 0, score 89–91 → 91–94.
- **Visits shorter than about two seconds after loading are no longer counted.**
  Compare visitor numbers across 26 December 2026 with that in mind.
- Live with ads, two runs each: blocking time 1 020 → 556–690 ms on the front
  page and 1 160 → 779–895 on EQNR; score 59 → 63–67 and 72 → 75–76.
- The rest of the blocking time is AdSense and the consent box. The ad script is
  left as Google delivers it.

Tests: `TestMaalekode` (2).

## The privacy page says what is stored (2026-12-26)

It claimed to comply with the GDPR without naming who is responsible, named a
cookie Analytics 4 does not use (`_gid`), left out AdSense's own (`__gads`,
`__gpi`, `__eoi`, `IDE`) and 17 storage keys, and did not mention the shared
portfolio link.

- **`TestPersvernside` reads every `localStorage` key out of the code** and
  requires it on `/personvern/` and `/en/privacy/`. A new key means a new row on
  both. `aksje_data` is the reader's own notes and target prices.
- The text says that Analytics sends a message without cookies before the
  reader has answered or after a no (seen as `gcs=G100`).
- **Still open, the owner's choice:** a name and an e-mail address for the person
  responsible (GDPR article 13). The page says one private individual, reached
  through Facebook.

## OSEBX has trading days only (2026-12-26)

Yahoo returned a point for Christmas Eve, when the exchange was closed, so both
front pages read «OSEBX 2 154,97 −0,00 %, Sluttkurs tor. 24. des» in red.
`hent_osebx_historikk()` drops days that are not trading days, which also
cleans the series the app compares with. `osebx_siste()` gives both languages
the last two trading days and rounds before the sign is chosen.

Tests: `TestForsideTopp` (+2).

## The website no longer sends readers to the app (2026-12-26)

With «Åpne appen direkte» on, the front page moved the reader to `/app/` every
time, also from the logo on a stock page, and the logo in the app was not a link.

- `<script id="startside">` in `index.html` moves only a reader who comes from
  another site or types the address (`document.referrer`).
- The logo in the app links to the front page.
- Buttons that belong to the app («Start guiden på nytt», restoring a backup,
  «Opprett din egen portefølje») go to `/app/`, not `/`.

Tests: `tests/startside.test.js` (3).

## The list comes first on `/aksjer/` (2026-12-26)

The first row stood 3 999 px down at 390 px, under toplists, cards and sectors.
It is at 670 px now (2 123 → 541 at 1280 px).

- Hero, then `.snarveier` (the four toplists and «Sektorer»), then the whole
  table, then the cards in the same order as before. Nothing was removed.
- The shortcuts stand above the list because it is 7 000 px high.

Test: `TestTabellForst.test_listen_staar_foerst_paa_aksjer`.

## The calendar feed has a button (2026-12-26)

`/utbyttekalender/exday.ics` was linked from two articles and the English
calendar, but not from the Norwegian one. `kalender_abonnement(adresse, sprak)`
writes the box at the top of both calendars: `webcal://` for Apple, a
`render?cid=` link for Google, and the address to paste for the rest.

- Google does not document its link, and it was not tested with an account.
- Google often drops the reminder in the file when it is added by address, so
  the box tells the reader to set one there.
- Stock pages with an ex-date ahead (`_har_kommende_ex()`) link to
  `/utbyttekalender/#abonner`, which opens the box (Chromium opens a closed
  `<details>` for an anchor inside it).

Tests: `TestKalenderabonnement` (3).

## Keyboard and screen reader (2026-12-26)

- **Focus and anchors never land behind the menu.** One rule in `style.css`:
  `html { scroll-padding-top: 4.75rem }`, 7.5rem on pages with the tab menu.
  Going backwards from the footer, 69 of 351 stops on `/aksjer/` and 28 of 167 in
  the calendar were hidden before, 0 after. Do not add `scroll-margin-top` to a
  section: it comes on top of the padding, and a test stops it.
- **Every page has one `<main>`** that ends before the footer. Hand-written pages
  use `<main id="innhold">` … `</main><!--/innhold-->`, which
  `norsk_side_kilde()` removes, so no translation goes stale.
- **Tables wider than the screen** get focus and a name from `meny.js`
  (`gjorTabellerRullbare()`), only when they scroll and hold no link.
- `aria-label` on a button with visible text starts with that text («EN, English
  version»).
- axe on 22 pages at 390 px: what is left is links in running text that only
  differ by colour, and two empty table headers.

Tests: `TestTastaturOgSkjermleser` (5) and `tests/meny.test.js` (2).

## Grey text is readable everywhere (2026-12-26)

axe on 44 views in both themes found over 800 small texts at 2,3 to 4,2:1. The
limit is 4,5:1. Now there are none.

- **Grey text is `text-gray-500 dark:text-gray-400`.** On a tinted box
  (`green-50`, `gray-100`) it is `text-gray-600`. `text-gray-400` alone is for
  icons.
- The class pairs were swapped by script in the pages, the JS and the English
  translations, whose checksums were set again in the same run.

Test: `TestGraaTekst`.

## One share image per stock (2026-12-26)

682 pages had the same `og:image`. The data job now draws `deling.png` beside
each stock page in both languages (`scripts/delingsbilder.py`), and the report
page uses the same one. Other pages keep `assets/og-bilde.png`.

- **No price and no yield.** Facebook keeps the image for a long time. It holds
  the name, the next ex-date with the announced amount and the last day to buy,
  or the usual ex-months, and the year band. Without a running dividend it says
  «Se hva selskapet har betalt».
- **Drawn only when the content is new.** `innhold()` is pure, its checksum is
  stored in the PNG and in the address (`?v=`). First run 294 files, 5,3 MB, about
  half a minute; after that only what has changed. Raise `MAL` when the drawing
  changes.
- Needs Pillow (`requirements.txt`). Without it, or on an error, the job goes on
  and the page uses the shared image.
- `scripts/deling/Inter-latin.ttf` is our own woff2 unpacked, since Pillow cannot
  read woff2.

Tests: `scripts/test_delingsbilder.py` (7).

## Small technical fixes (2026-12-26)

- `<html lang="nb">` on every Norwegian page (41 had `no`), the same code as
  `hreflang`.
- `favicon.ico` in the root, made from `favicon.png`.
- **Only the data the browser fetches is public:** aksjer, priser, hendelser,
  `kurs/` and `sok*.json`. The rest of `data/` is in `exclude` in `_config.yml`,
  and `TestMotRepoet.test_bare_data_nettleseren_henter_er_med` compares the two.
  A new file the pages fetch must therefore be used from `assets/*.js`.
- The English price header writes «NOK 15.49», like the rest of the page.
- **The tool pages and two old articles follow SKRIVESTIL.md** (105 lines
  rewritten, no change of content). `beste-utbytteaksjer-2026` still breaks it and
  is replaced in January. One example was wrong: 15 % of a portfolio that rises
  40 % is 20 % of it, not 22 %.
- **Left as they are:** the canonical of `/app/` points at the front page, so the
  menu button on every page counts for the front page; titles over 60 characters
  are long company names (see «Amount per share in the title»).

## Four page widths (2026-12-26)

Content started at eight different places from the left on a wide screen. Now
there are four, and `TestBredder` stops a fifth:

- `.side-bred` (1100 px, in line with the logo): front page, `/aksjer/`, sector
  index, toplists and the calendars in both languages
- 56rem: sector pages, report calendar, `/verktoy/`, the English `.wrap`
- 48rem: stock and report pages, FIRE, mortgage, price movers, delisted stocks
- 42rem (`max-w-2xl px-4 sm:px-6`): pages to read, and the smaller tools

## The English pages are a translation of the Norwegian ones (owner, 2026-12-26)

The owner's rule: «de engelske og norske sidene skal matche. Kun være en
oversettelse.» Same sections in the same order, same columns, same rows, same
scripts. Only the words, the number format and the tax advice for readers
abroad may differ. **A change on a Norwegian page is not done until the English
page has it.** Build new parts as one function with the words as an argument,
never as an English copy: the copies are what drifted.

- **Lists (2026-12-26).** `tett_rad()` and `tett_tabell()` build both
  languages. The words, links and number formats are in `TETT_NB` and
  `engelsk.TETT_EN`, which must have the same keys. The English lists had no
  price, change, price line or fresh prices, and `/en/stocks/` listed only the
  137 stocks with an English page. It holds the whole catalog now; a stock
  without an English page links to the Norwegian one and says so.
  `assets/kurstabell.js` writes English numbers when `<html lang="en">`.
- **`/en/stocks/` and `/en/stocks/sectors/` (2026-12-26)** are built by the
  functions that build `/aksjer/` and `/aksjer/sektor/`: `oversikt_innhold()` and
  `sektoroversikt_innhold()`, with `OVERSIKT_NB` / `OVERSIKT_EN` and
  `SEKTOROVERSIKT_NB` / `SEKTOROVERSIKT_EN`. The CSS is `OVERSIKT_CSS` and
  `SEKTOROVERSIKT_CSS`, passed to `_dokument(stil=…)`.
- **Sector pages (2026-12-26)** are built by `sektorside_innhold()` with
  `SEKTORSIDE_NB` / `SEKTORSIDE_EN`. The numbers in the analysis come from
  `sektor_fakta()`, and each language writes its own sentences
  (`_sektor_analyse()`, `sektor_analyse_en()`), since the grammar differs.
  `SEKTOR_DRIVER_EN` is `_SEKTOR_DRIVER_UTDYPET` in English. The Norwegian text
  said «resten utbetaler én gang årlig» about stocks that have never paid; fixed
  in both. The button to the app stands only on the Norwegian page.
- **Report pages (2026-12-26)** are built by `rapportside_innhold()` with
  `RAPPORT_NB` / `RAPPORT_EN`. Everything is computed from the Norwegian summary;
  the translation is attached as `r["vis"]` and only that text is shown, so
  «Change» and «Previous report» need nothing in the translation. The box on the
  English stock page has the table with three key figures too.
- **The front page (2026-12-26).** Everything below «This week» on `/en/` is the
  HTML of `index.html` between the `EN-KILDE` markers, translated through
  `oversett.py` as `side forside` (`DELTEKSTER`). A change there makes the
  translation stale, and `--ko` lists it. The article cards are the newest
  English articles and the year follows the calendar. Four of the six tools link
  to the Norwegian page and say so.
- **The dividend calendar (2026-12-26)** is built by `lag_kalender_kropp()`,
  `lag_exmnd_blokk()` and `lag_kalender_fjoraar()` with `KALENDER_NB` / `KALENDER_EN`
  and `EXMND_NB` / `EXMND_EN`. `assets/utbyttekalender.js` has every word in
  `KAL_ORD.nb` and `KAL_ORD.en` and picks by `<html lang>`; sector and frequency
  are read from the rows in the page's language. The explanation, the planning
  text and the FAQ are the Norwegian page's own HTML, translated as `side
  kalender` (`DELTEKSTER`). English CSV uses commas and decimal points.
- **The stock pages (2026-12-26)** are built by `aksjeside_innhold(…, o)`. `o` is a
  `Sprak`: `fs.NB` for Norwegian, `engelsk.EN` for English. A sentence is written
  `o("Yielden på {yield_} er …", yield_=o.pst(yield_, 1))`; the Norwegian sentence is
  the key, and the English one stands in `scripts/aksjetekster_en.py`. The rules for
  when a sentence shows therefore exist once. **Change or add a sentence, and change
  the English one in the same commit**: `TestAksjetekster` fails on a missing, unused
  or mismatched one. Numbers, dates and names go through the methods on `o`, never
  `_pst()` or `_nf()` directly. Only «Tax for investors outside Norway» exists on the
  English page alone. The event texts in `tickers.json` are translated as
  `oversett.py --skriv hendelse TICKER`; an untranslated one points to the notice.
- **Every hand-written page (2026-12-26)**: tools, articles, the article index,
  `/avnoteringer/`, `/utforsk/`, `/uke/`, `/bevegelser/`, FAQ, about, method, privacy and
  terms. Everything inside the Norwegian `<main>` is the source, forms and table heads
  included, and the English page takes the same `<main>` classes, `<style>` and script
  files (`FASTE_SIDER`, `_hel_deler()`, `fast_side_en()`). In the translation the
  breadcrumb stands as `<!--SMULE-->`, a block the data job fills as `<!--BLOKK:NAME-->`
  (built by `HEL_BLOKKER`) and a script as `<!--SKRIPT-->`. A new Norwegian page needs an
  entry in `FASTE_SIDER`, a translation and hreflang links.
- **The toplists and the report calendar (2026-12-26)** are built by `toppliste_innhold()`
  and `rapportkalender_innhold()` with `o`, as the stock page. «Nylig framlagt» lists every
  company in both languages; one without an English report page links to the Norwegian one.
- **A page's own style stands after `style.css`** (`stil` in `_dokument()`). It stood before
  it on the hand-written pages until 26 December, so tables in eight English articles were
  larger on a phone than the Norwegian ones. English text uses “ ”, never « » (the gate
  stops it).
- **Compared in a browser on 26 December 2026:** the computed style of every element in
  `<main>` on 55 page pairs at 390 px, dark. What differs is on purpose: the tax section
  for investors abroad, «NOK» before the number, a few extra links in English articles, the
  article cards on the front page (the newest in each language), and the button to the app
  on the Norwegian sector pages.
- **After an edit on such a page run `python scripts/oversett_side.py SLUG`.** It lists the
  sentences that are new, with the rest taken from the translation already there, and
  `--skriv FILE` («norsk ==> engelsk» per line) saves it through the gate. CI fails until it
  is done (`test_en_endring_paa_norsk_er_ogsaa_gjort_paa_engelsk`). Several English articles
  have a few links the Norwegian ones lack; those are kept.
- **The lists on `/uke/` and `/bevegelser/`** are written by `lag_uke_liste()` and
  `lag_bevegelser()` with `o`, as the stock page; `assets/bevegelser.js` has `BEV_ORD`.
- A script shared by both
  languages keeps its words in one object with `nb` and `en` (`US_ORD`, `BY_ORD`,
  `FIRE_ORD`, `HL_ORD`), picked by `<html lang>`; a script typed into a page may only be a
  call. The tax, FIRE and mortgage tools calculate with Norwegian rules in English too, and
  say so. The only value that differs is the tax rate in the dividend calculator (25 %
  against 37,84 %).
- «Les mer» with links to the articles stands on both, and `kursferskhet.js` warns
  about an old price in both languages.
- `TestListeneMatcherNorsk` compares columns, tickers and scripts of the two
  versions of every list, and the section structure of the two overviews.
- **Case 8 of the audit** (name and e-mail on `/personvern/`) stays as it is by
  the owner's choice.

## The payment date is the one for Oslo Børs (2026-12-27)

PPI's page said the dividend with ex-date 29 December is paid on 7 January. That
is the date for shares in Stockholm; shares on Oslo Børs, held in Euronext VPS,
are paid around 12 January (675334). The parser took the first date after
«Payment date:». Frontline, Himalaya Shipping and Okeanis had the same fault,
with the VPS date in a sentence further down.

`_parse_ex_dato()` now also reads `_VPS_BETALING_RE`: «DATE for shares in Euronext
VPS» and «distributed to Euronext VPS shareholders on or about DATE». It is used
only when the notice names one such date, no more than 21 days after the main one.
Simulated on 227 dividend notices since July from every issuer: only FRO, HSHP and OET
move, 2 to 6 days later. Tests: `TestBetalingsdatoVps` (6).

## Multiconsult: the merger is cleared (2026-12-27)

All clearances for the merger with Rejlers are in (689366, 18 December). The last
trading day is expected on 4 January 2027, the class B shares of Multiconsult
Rejlers trade on Oslo Børs as MUREJ from 5 January, and they are delivered to
the VPS accounts on 7 January. The company text still said the plan had to be
approved. **On 5 January take MULTI out with the avnotering skill.** MUREJ is a new
row, not a renamed one: Rejlers is the surviving company, so its dividend history
is not Multiconsult's. Test: `TestMultiFusjonenErKlar` (1).

## Hunter owns Jacktel (2026-12-27)

Hunter bought more than 90 % of Jacktel in November and acquired the rest
compulsorily on 10 December (687438, 688684). Jacktel owns the accommodation rig
Haven, on a contract with Aker BP to the end of February 2028 (677438), and was
struck from Euronext Growth from 21 December (689223). The company text said
nothing about it, nor about the redelivery notice for DHT Puma, which Hunter
disputes (689179, 689432). Both are in now, in both languages. Sector stays
Shipping. **To follow up:** the result of the arbitration, what comes after DHT
Puma, and the move from Euronext Expand to Oslo Børs in the first quarter
(688532; `bors` already says Oslo Børs). Test: `TestHunterJacktel` (1).

## The streak text names its years (2027-01-01)

«I de årene vi har tall for har utbyttet aldri gått ned» stood on 22 stock pages
right after «Rekken strekker seg minst tilbake til 2003». The years come from
`utbytteaar`, but the amounts only from `historiske_utbytter`, four to five years.
Lerøy's dividend fell from 2019 to 2020 (477835, 506673). The
sentence now says «Fra 2023 til 2026 gikk utbyttet ikke ned …», and so do the
other three forms, in both languages.

`over_hele_overskuddet()` decides «deler ut mer enn det tjener»: the rounded payout
must be above 100. At exactly 100 % (Cambi) the downturn test says «omtrent hele
overskuddet». Tests: `TestRekkenSierHvilkeAar` (2).

## The annual rate jumped for 24 stocks on New Year's Day (2027-01-01)

The first data run after midnight moved 24 rates: Kongsberg 2,20 → 5,70 kr with the
special dividend inside, BEWI 0 → 1,15 (a one-off), Frontline 75,97 → 95,41.

**Root cause.** Every check of the rate starts by comparing it with «the last
whole year», `today.year - 1`. Until 31 December that was 2025. From 1 January
it was 2026, which is the very payments the check is meant to control. They
were measured against themselves, the difference was zero, and NewsWeb was never
asked about one-offs. The two job logs show it: «avviker 50% fra ref=4.40 (2025-total)»
before midnight, «ref=5.70 (2026-total)» after.

- **`referanseaar()`** gives the year before the newest payments: two years back
  while the newest payment lies in last year, otherwise last year. Each stock
  moves on when it pays for the first time in the new year. Used by the guard in
  `hent_aksje()` and by `gjenopptatt_etter_pause()`.
- **`rate_uten_yahoo()`**: when Yahoo gives no rate, a full window of payments is used
  before the reference year. Without it DNB would have shown 2025's 16,75 kr
  whenever Yahoo did not answer.
- **An announced dividend does not stop the paid rule for an irregular payer.**
  Hunter's 1,50 kr was approved on 31 December with ex-date 5 January, and the
  rate would have been 0,30 for four days.
- **Checked** by running the whole data job in a copy and comparing with 31 December.
- **A rule with a year in it is tested on 31 December and on 1 January.** A test in
  `ui.test.js` also failed only in January («en måned siden» was last year).

Tests: `TestArsratenOverNyttaar` (5).

## Dollar dividends at the rate of the ex-date (2027-01-01)

Every Frontline payment since 2001 stood in Yahoo's series as the dollar amount
times 10,0373, the rate on 1 January 2027, and moved with the currency every day.
BW LPG's 0,67 dollars from June 2026 read 6,73 kr; the company paid 6,20.

- **`utbyttevaluta` in `tickers.json`** names the currency the company itself
  declares in, read from its notices (28 in USD, and ELO, BAKKA, PUBLI, SWON).
  Set it on a new stock that does not declare in kroner.
- **`regn_om_dollarutbytte()`** runs first in `hent_aksje()`, for USD only.
  `yahoo_dollarkurs()` reads Yahoo's rate out of the series: the one that turns the
  amounts into round dollar amounts. Each is then multiplied by Norges Bank's rate on
  the ex-date (`hent_norges_bank_usd()`, one request per run, no key). If Norges
  Bank does not answer, Yahoo's amounts stand for that run.
- **The pattern alone is not proof.** Kroner amounts adjusted for a rights issue
  (DNB, Melhus) fit some rate by chance, and so do three old Equinor payments.
  Hence the field, and at least half of the last six years must fit.
- **`belop_fra_melding`** holds amounts read by hand from the notice: `belop` in
  kroner (BWLPG, WAWI, PLSV, AHTS, and Bouvet's 0,50 kr from November 2022, which is
  0,01 at Yahoo), or `usd` where only one payment of many is at today's rate (KCC,
  ODL, MPCC, STST).
- The kroner amount the holder received can differ by a couple of percent, since
  companies convert on their own day. The «Faktisk betalt» box and `/metode/` say so.
- `tallkontroll.py` converts the same way (`med_dollarkurs()`).

Simulated on all 155: 18 stocks move, 2026 by 3 to 7 percent down. Tests:
`TestDollarutbytte` (10).

## Special dividends for KOG, GJF, AKSO and SRHA (2027-01-01)

Once 2026 became the last whole year, its special dividends counted as growth:
Gjensidige read +17,1 % a year, and ordinary it is 6,8 %. Every special since 2021 is
now in `saerutbytte`, read from the notices.

- **KOG** has paid one every year: 1,00 (524398), 2,40 (553406), 1,68 (581959), 1,40
  (610324: 7,00 ordinary and 7,00 special for 2023, before the 5:1 split), 2,40
  (652620) and 3,50 (665028). Ordinary per year: 0,66, 0,72, 1,40, 2,00 and 2,20. The
  older claim in this file, that the dividend for 2023 was ordinary and paid in two
  halves, was wrong. Its five-year growth goes *up*, 16,8 to 35,1 %, since the
  ordinary dividend rose faster than the total.
- **AKSO** paid 21,00 kr in November 2024 (633044), which Yahoo lacks altogether.
  `utbetalinger_fra_melding` adds it, and `saerutbytte` keeps it out of the averages.
- The annual rates do not move. Test: `TestSaerutbytteNyttaar` (2).

## Small faults from the list of 2027-01-01

- **The currency risk point had never been shown.** It read `valuta`, the trading
  currency, which is always NOK. It now reads `utbyttevaluta` (`sett_utbyttevaluta()`,
  both scripts) and stands on 32 pages. The app has no such point.
- **`antall_aksjer` in `tickers.json`** gives the market cap where Yahoo has neither
  cap nor share count (KMAR 671211, AHTS 689694). Update it after a share issue.
- «Dividend amount: US$0.20» is read (Himalaya Shipping). On 230 dividend notices
  since August only its five change.
- `/en/terms/` has no AdSense script, like `/vilkaar/`. `/aksjer/sektor/` has og tags.
- `UT_MULIG` catches «the merger between …» (689366). One hit in 10 952 titles.

Tests: `TestSmaating0101` (4) and `test_vedlikehold.py` (+1).

## The sitemap date follows the content, not the menu (2027-01-01)

`sitemap_lastmod()` hashed the whole file, so each menu change in December gave all
680 pages a new date, and a date that always moves tells Google nothing.
`sitemap_innhold()` now gives the hash the title, the description and the text in
`<main>`. A stored hash of the whole file is still accepted, so the switch itself
moved no dates. Tests: `TestSitemapLastmod` (+2).

## «Beste utbytteaksjer 2027» (2027-01-01)

`/artikler/beste-utbytteaksjer-2027/` and `/en/articles/best-norwegian-dividend-stocks-2027/`
replace the 2026 edition, whose address redirects. Every figure is from
`data/aksjer.json` on 1 January 2027, and the callout at the top says so: they are not
updated. Selection: `i_rangering()` with a running rate; streaks from
`utbytterekke()`; growth from `ordinaer_per_ar()`. In January 2028: a new address and
a redirect from this one.

Article tables put the sector last, so yield and payout show at 390 px.
