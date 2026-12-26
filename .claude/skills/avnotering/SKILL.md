---
name: avnotering
description: Tar en aksje ut av katalogen på exday.no når den er strøket fra Oslo Børs, eller flytter den når den har byttet ticker. Etterprøver mot børsmeldingen, fjerner aksjen fra tickers.json, sletter eller videresender sidene, fører den opp på /avnoteringer/, rydder sitemap, tester og CLAUDE.md, og lager én PR. Bruk når sjekk_utdaterte.py melder ikke_pa_bors, når en hendelse i CLAUDE.md sier «flytt X til /avnoteringer/», når en dato for siste noteringsdag er passert, eller når eieren sier at en aksje er avnotert, kjøpt opp, fusjonert bort eller har fått ny ticker, også om ordet «avnotering» ikke brukes.
---

# Avnotering og tickerbytte på exday.no

Du tar en aksje ut av katalogen eller flytter den til ny ticker. Det er gjort
for ZAL, ELMRA og AKVA (avnotert) og for CADLR → CDLR og 2020 → AHTS (ny
ticker). Gjør det likt hver gang, så ingen side, lenke eller test blir hengende.
Alt du skriver er på norsk og følger `SKRIVESTIL.md`.

## Tre regler som går foran alt

1. **Ingenting endres før eieren har sagt go.** Rapporter funnet først hvis
   eieren ikke alt har bedt om fjerningen.
2. **Etterprøv mot kilden før du fjerner noe.** En feilet henting fra Yahoo er
   ikke bevis for avnotering (se «A failed fetch is evidence of nothing» i
   CLAUDE.md). Det som teller, er Euronexts noteringsliste og Oslo Børs' egen
   melding om strykning.
3. **Ikke kjør `regenerer_sider.py` i repoet**, og ikke rør `data/aksjer.json`.
   Endringen i `data/tickers.json` starter datajobben (`kodeendring.yml`), som
   bygger resten av sidene på nytt innen en time.

## 1. Etterprøv

```bash
git fetch -q origin main && git checkout -q -B <gren> origin/main
python3 scripts/sjekk_utdaterte.py --tort | grep -A2 TICKER
python3 scripts/vedlikehold.py --melding <id>     # les meldingen selv
```

Finn og noter, med meldings-id for hvert punkt:

- **Hva skjedde:** kjøpt opp mot kontanter, fusjon med aksjebytte, frivillig
  avnotering, avvikling, eller nytt navn / ny ticker.
- **Datoene:** siste noteringsdag, og dagen aksjen strykes fra.
- **For holderne:** pris eller bytteforhold, tvangsinnløsning og frist for
  oppgjør, om ikke-solgte aksjer fortsatt eies i et unotert selskap.
- **Ved ny ticker:** ny ticker, nytt navn, om ISIN er den samme, og om Yahoo
  har flyttet historikken til det nye symbolet.

`hendelse.tekst` i `data/tickers.json` har ofte alt dette, alt kontrollert. Bruk
den som utgangspunkt, men les den siste meldingen før du skriver av.

**Er siste noteringsdag ikke passert, stopp.** Siden skal stå til aksjen faktisk
er strøket. Oppdater heller hendelsesteksten og sett fristen i CLAUDE.md.

## 2. Velg variant

| Variant | Eksempel | Side under `/aksjer/{TICKER}/` |
|---|---|---|
| Borte fra børsen | ZAL, ELMRA, AKVA | Slettes |
| Ny ticker, samme selskap | CADLR → CDLR, 2020 → AHTS | Blir en håndskrevet videresending |

## 3. Endringene

### Begge variantene

- **`data/tickers.json`:** fjern oppføringen (ny ticker: bytt `ticker`,
  `ticker_yf`, `navn` og eventuelt land og `ask_egnet`, og fjern `hendelse`).
  Rediger med `json.load` og skriv tilbake med `indent=2, ensure_ascii=False`,
  og sjekk at `git diff --stat` bare viser den ene oppføringen.
- **Filer:** `git rm` på `data/kurs/{TICKER}.json` og
  `data/rapporter/{TICKER}.json` hvis de finnes. Ved ny ticker: `git mv` til det
  nye navnet i stedet, så kursgrafen og rapportene følger med.
- **`sitemap.xml`:** fjern `<url>`-blokkene for `/aksjer/{TICKER}/` og
  `/aksjer/{TICKER}/rapporter/`. Filen er generert, men `TestMotRepoet` i
  `test_nettstedfiler.py` feiler så lenge den peker på sider som ikke finnes
  (det skjedde med AKVA). Datajobben skriver den på nytt uansett.
- **`/avnoteringer/`:** én rad øverst i riktig tabell, med samme klasser som
  radene under. Bare faste historiske fakta: datoer, pris, bytteforhold,
  ISIN. Ingen tall som kan endre seg. Begynn forklaringen med en fet
  setning som «Kjøpt opp mot kontanter.» eller «Fusjonert med …». Sett
  `dateModified` i JSON-LD til dagens dato.
- **`/en/delisted-stocks/`:** samme rad på engelsk i samme PR. Kjør
  `python scripts/oversett_side.py delisted-stocks`, fyll ut det engelske og lagre med
  `--skriv`. CI feiler til det er gjort.
- **Tester:** søk etter tickeren i `scripts/test_*.py` og `tests/`. En test som
  leser `fs.HENDELSE["{TICKER}"]` eller oppføringen i `tickers.json`, feiler nå.
  Erstatt den med `Test{Ticker}Avnotert`, som sjekker at tickeren er ute av
  `tickers.json`, at `aksjer/{TICKER}/` er borte (eller er en videresending)
  og at raden med nøkkeldatoene står på `/avnoteringer/`. Tester som bare
  bruker tickeren som eksempeldata, for eksempel `KATALOG` i
  `test_vedlikehold.py`, lar du stå.
- **Andre steder:** `grep -rn "TICKER"` i håndskrevne sider (`artikler/`,
  `verktoy/`, `utforsk/`), `assets/ui.js` og `scripts/`. Rett lenker og tekst
  som omtaler selskapet som notert. Genererte sider (`aksjer/**`, `en/**`,
  forsiden, kalenderen) rører du ikke; datajobben fjerner aksjen der.

### Bare «borte fra børsen»

- `git rm -r aksjer/{TICKER}/`.
- **Var det den eneste aksjen i sektoren** (som ELMRA i Forsyning), må
  `/aksjer/sektor/{slug}/` bli en håndskrevet videresending til
  `/aksjer/sektor/`, og kortet på `/utforsk/` og sektoren i
  `/verktoy/sektorrebalansering/` fjernes.

### Bare «ny ticker»

- Erstatt `aksjer/{GAMMEL}/index.html` med en videresending etter mønsteret i
  `aksjer/CADLR/index.html`: `meta refresh`, kanonisk til den nye siden,
  `noindex,follow`, en kommentar om hva som skjedde og en lenke. Slett
  `aksjer/{GAMMEL}/rapporter/`.
- **Har Yahoo ikke flyttet historikken**, sett `"ticker_yf_historikk":
  "{GAMMEL}.OL"` på den nye oppføringen (som for AHTS), så kursgraf og
  utbyttehistorikk blir skjøtt.
- Sjekk `EURONEXT_SYMBOL_MAP` i `fetch_stocks.py`: en oppføring som peker på
  den gamle tickeren, gir `ubrukt_symbolkart`.

## 4. Kontroller

```bash
python3 scripts/test_nettstedfiler.py
python3 scripts/test_engelsk.py
python3 scripts/test_fetch_stocks.py        # 7 feil lokalt uten pandas er kjent
python3 scripts/test_sjekk_utdaterte.py
python3 scripts/test_vedlikehold.py
python3 scripts/sjekk_sprak.py avnoteringer/index.html   # sammenlign med origin/main
```

`sjekk_sprak.py` teller tankestreker i hele siden. Den nye raden skal ikke
øke tallet: sammenlign med `git show origin/main:avnoteringer/index.html`.

## 5. CLAUDE.md og PR

- Legg til en kort seksjon nederst i CLAUDE.md: hva som skjedde, med
  meldings-id, hva som er fjernet eller flyttet, og hvilken test som erstatter
  hvilken. Står det en frist som «flytt X til /avnoteringer/», skal den ikke stå
  åpen lenger.
- Én commit, én PR, vent på CI (`Python-tester (unittest)` og
  `JS-tester (node --test)`) og slå sammen først når den er grønn.
- Fortell eieren hva som er gjort, at resten av nettstedet oppdateres ved neste
  datakjøring, og hva holderne ble tilbudt.
