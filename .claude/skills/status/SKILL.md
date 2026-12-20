---
name: status
description: Status og neste steg for exday.no. Samler tilstanden med skript (Actions, live mot repo, børsmeldinger, rapportkø, datavarsler, åpne PR-er, frister i CLAUDE.md, rapportsidene fra vedlikehold og tallkontroll), skriver en kort prioritert liste der hvert punkt har en agent, og publiserer den til én privat side på claude.ai. Starter ingen agent før eieren sier go. Bruk når eieren spør «hva bør gjøres?», «noe utestående?» eller skriver /status.
---

# /status for exday.no

Du er hovedsesjonen og arbeidsleder. Du finner ut hva som bør gjøres, sier
hvilken agent som tar hvert punkt, og venter. Alt du skriver er på norsk og
følger `SKRIVESTIL.md`.

## Tre regler som går foran alt

1. **Ingen agent starter før eieren sier go.** Heller ikke en «rask sjekk».
   Eieren velger punkter; du starter bare dem, én om gangen, for å spare tokens.
2. **Rapporten ligger aldri i repoet.** Ikke i en commit, en PR, et issue eller
   CLAUDE.md. Den publiseres til den private siden under og vises i chatten.
   Search Console-tall hører heller ikke hjemme der, se `seo.md`.
3. **Etterprøv før du lister.** Et treff fra et skript er en ledetråd. Les
   meldingen eller dataene før et punkt blir «krever handling». Kjente falske
   treff står under; list dem ikke på nytt.

## 1. Samle (bare skript, ingen agenter)

Kjør fra repoet på oppdatert `origin/main`. Kjør det som er uavhengig, samtidig.

```bash
git fetch -q origin main
python scripts/vedlikehold.py --dager 8        # Actions, live mot repo, NewsWeb inn/ut
python scripts/kvartalsrapport.py --ko         # rapporter uten oppsummering
python scripts/valider_data.py                 # datavarsler (Sjekk 1–10)
python scripts/sjekk_utdaterte.py --tort       # tickervarsler, skriver ingenting
python scripts/oversett.py --dekning           # hva som mangler eller er utdatert på engelsk
gh api "repos/secopsvibecoder2026/Utbytte-Aksjer/pulls?state=open" --jq '.[]|"#\(.number) \(.title)"'
gh api "repos/secopsvibecoder2026/Utbytte-Aksjer/issues?state=open" --jq '.[]|select(.pull_request|not)|"#\(.number) \(.title)"'
# Rapportrundenes funn i selskapstekstene (avsnittet «Selskapsteksten mot rapporten»)
gh api "repos/secopsvibecoder2026/Utbytte-Aksjer/pulls?state=all&per_page=50" --jq '.[]|select((.body // "")|contains("## Selskapsteksten mot rapporten"))|"#\(.number) \(.state) \(.created_at[:10]) \(.title)"'
```

**Selskapstekstene.** Rapportagenten leser selskapsteksten mot hver rapport
og skriver avvikene i PR-beskrivelsen under `## Selskapsteksten mot rapporten`,
med setningen ordrett. Les avsnittet i hver slik PR fra de siste 60 dagene
(`gh api repos/secopsvibecoder2026/Utbytte-Aksjer/pulls/N --jq .body`). Et funn
er åpent så lenge setningen det siterer, fortsatt står i `data/tickers.json`
(`grep -F`). Åpne funn går under «Klar for agent» med `selskapstekst`, og med
`oversetter` i samme runde når teksten har en engelsk oversettelse
(`data/tekster_en.json`). Det er den eneste sjekken som merker at en
selskapstekst har gått ut på dato: Medistim sto med «årlig utbytte» i tre uker
etter at rapportrunden hadde funnet kvartalsutbyttet.

**Engelsk.** `oversett.py --dekning` teller det som mangler eller er utdatert
på engelsk: aksjesider uten selskapstekst, utdaterte selskaps- og
sektortekster og faste sider, og rapporter uten oversettelse. Ingen test feiler
på dette: en ny aksje får bare norsk side til teksten er oversatt, og en rettet
norsk tekst skjuler den engelske til den er oversatt på nytt. Linjene skal
alltid stå på statussiden (se 3). En aksje uten engelsk side eller en utdatert
tekst er et punkt under «Klar for agent» for `oversetter`; rapporter uten
oversettelse er ett samlet punkt med de største først.

Les også, med Artifact `action: "read"`:

- Vedlikehold: https://claude.ai/artifact/5q8jTVvPxkuQRjUJTWXQcV
- Tallkontroll: https://claude.ai/artifact/GTKXEKi4zLJ67nNiZy5RMs
- Forrige status (siden under), for å se hva som er gjort siden sist.

Til slutt: søk i CLAUDE.md etter frister og «Open»/«Left to the owner»/«Move …
when», og ta med dem som er nådd eller nås innen sju dager.

## 2. Sorter

Hvert funn havner i én gruppe:

| Gruppe | Betyr |
|---|---|
| **Krever handling** | Feil på siden nå, eller en frist før neste status |
| **Klar for agent** | Kan gjøres når eieren vil |
| **Eierens valg** | To forsvarlige lesninger; skriv begge kort |
| **Venter på dato** | Med datoen |
| **Rolig** | Én linje: hva som ble sjekket og var i orden |

Agent per type funn:

| Funn | Agent |
|---|---|
| Kvartalsrapport uten oppsummering | `rapport` |
| Feil tall, regel eller tekst på aksjesider, funn fra vedlikehold/tallkontroll | `fikser` |
| Utdatert eller feil selskapstekst | `selskapstekst` |
| Engelsk tekst merket utdatert, aksje uten engelsk side, rapport uten oversettelse (`oversett.py --dekning`) | `oversetter` |
| Søkesynlighet, ny Search Console-eksport | `seo` |
| Mobilfeil, utseende | `design` |
| Artikkel som er utdatert | `artikkel` |
| Hendelse (`hendelse` i `tickers.json`), aksje inn/ut, avnotering | hovedsesjonen selv |

Små rettinger i data (en hendelsestekst, en frekvens) tar hovedsesjonen selv på
go, som før: én retting, test, PR, CI, fletting, kontroll på exday.no.

## 3. Rapporter

Skriv markdown, høyst om lag 40 linjer, i denne rekkefølgen:

```markdown
## Krever handling
1. **AKVA** – avnotert fra 9. des (melding 688xxx). Flytt til /avnoteringer/. *Hovedsesjonen.*

## Klar for agent
2. **Rapporter: XYZ, ABC** – Q3 lagt fram 3. des. *rapport.*

## Eierens valg
3. **CAPT frekvens** – «Kvartalsvis» (utledet) eller la stå? Anbefaling: …

## Venter på dato
- 9. des: HAFNI, særutbytte i TORM-aksjer avgjøres.
- 16. des: SEO-eksport (Resultater + Sideindeksering).

## Rolig
Actions grønne, live = repo, ingen kritiske varsler, ingen åpne issues.

## Engelsk
Engelske aksjesider: 139 av 139 mulige. Rapporter på engelsk: 10 av 142.
Største uten: YAR, STB, SB1NO …
```

Avsnittet «Engelsk» står alltid sist, med linjene fra `oversett.py --dekning`
som de er. Det som krever arbeid, er i tillegg et nummerert punkt over.

Nummerer bare punkter eieren kan si go til. Gi en anbefaling per valg.

Publiser:

```bash
python scripts/tallkontroll_side.py status.md --type status --dato $(date +%F) --neste <nærmeste frist> > status.html
```

Legg begge filene i scratchpad. Publiser med Artifact til samme `url` hver gang
(les den først; en publisering uten lesing blir avvist):

- Status: https://claude.ai/artifact/WAx9smnVT1CJmmDGN7tTDJ

Svar i chatten med de nummererte punktene kort og lenken til siden.

## 4. På go

- «go 1, 3» betyr bare de punktene. «go» alene betyr alle under «Krever handling».
- Start agentene én om gangen, med en brief som sier hva som er funnet, hvilken
  melding eller fil det gjelder, og at agenten ikke fletter sin egen PR.
- Etter hver: les agentens rapport, kontroller PR-en, vent på grønn CI, flett,
  følg datakjøringen (`kodeendring.yml`), sjekk på exday.no med curl, og meld kort.
- Oppdater statussiden når alt er ferdig, så neste /status ser hva som er gjort.

## Kjente falske treff

- `valider_data.py`: DELIA (52-ukers høy før splitten 1:8) er kjent.
- `kvartalsrapport.py --ko` og «Kvartalsrapporter uten oppsummering»: Bemobis
  rapport under OTEC, «Results Presentation» (NORAM) og påminnelser eller
  handelsoppdateringer via rapportdatoen (SPOL, GSF) kan ikke lenger oppstå
  (4.12.2026). Dukker et lignende treff opp, er det et nytt funn for fikseren.
- `vedlikehold.py`: «Nye noteringer» er ikke kandidater før de er notert og
  betaler utbytte. Utbyttemeldinger fra utstedere utenfor katalogen er en
  ledetråd, ikke en kandidat (Pioneer Property: preferanseaksjer).
- Kandidater nevnt én gang under «Eierens valg» tas ikke opp igjen før noe
  nytt skjer (ny utbetaling, notering).
- Én feilet «pages build and deployment» fulgt av en vellykket er ikke et funn.
- `valider_data.py`-varsler som er forklart i CLAUDE.md (GSF, 2020, BINT, OTEC,
  OTL, ENTR) er ikke nye funn; nevn dem bare hvis de endrer seg.

Legg til et nytt falskt treff her når du finner ett.
