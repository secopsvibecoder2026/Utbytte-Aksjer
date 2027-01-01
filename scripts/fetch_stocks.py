#!/usr/bin/env python3
"""
Henter utbyttedata for norske aksjer fra Yahoo Finance og lagrer til data/aksjer.json.
Kjøres daglig via GitHub Actions.
"""

import bisect
import json
import math
import os
import re
import sys
import datetime
import urllib.request
import urllib.parse
import html.parser

# yfinance er kun nødvendig ved full datahenting, ikke ved side-regenerering
try:
    import yfinance as yf
except (ImportError, Exception):
    yf = None

# utvid_beskrivelser.lag_beskrivelse() bygger utbytteprofil- og
# driver-avsnittene friskt fra levende tall hver gang — se bruken i
# hent_aksje() lenger ned for hvorfor det er nødvendig.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utvid_beskrivelser import lag_beskrivelse, _manuell_del, SEKTOR_DRIVER, utbytterekke
from sektortekster import SEKTOR_REDAKSJONELL


def _redaksjonell_intro(ticker: str, sektor: str) -> str:
    """Den håndskrevne innledningen fra tickers.json, uten de genererte avsnittene.

    «Om selskapet» viste `beskrivelse_fakta or beskrivelse` — og siden 153 av
    160 aksjer har et faktasammendrag fra Yahoo, vant det alltid. Hele den
    redaksjonelle teksten var dermed usynlig på alle sider unntatt sju, både
    på aksjesiden og i appens modal.

    Bare innledningen hentes ut. Avsnitt 2 (utbytteprofil) og 3 (sektordriver)
    fra lag_beskrivelse() ville duplisert «Vurdering som utbytteaksje» og
    «Hva driver utbyttet i …?», som allerede står lenger nede på siden.
    """
    return _manuell_del(BESKRIVELSER.get(ticker, ""), SEKTOR_DRIVER.get(sektor, ""))

_TICKER_RE = re.compile(r'^[A-Z0-9]{1,10}$')

def _valider_ticker(ticker: str) -> str:
    """Kaster ValueError hvis ticker ikke matcher forventet format."""
    if not _TICKER_RE.match(ticker):
        raise ValueError(f"Ugyldig ticker-format: {ticker!r}")
    return ticker

# ── NEWSWEB (Oslo Børs) INTEGRASJON ───────────────────────────────────────────

def _newsweb_api_base():
    """Henter Newsweb API-baseurl dynamisk fra urls.json."""
    try:
        req = urllib.request.Request(
            "https://newsweb.oslobors.no/urls.json",
            headers={"Accept": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read())
            return data.get("api_large", "https://api3.oslo.oslobors.no")
    except Exception:
        return "https://api3.oslo.oslobors.no"


def _newsweb_post(url, data=None, timeout=10):
    """Hjelpefunksjon for POST til Newsweb API."""
    body = json.dumps(data).encode() if data else b""
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _newsweb_get(url, timeout=10):
    """Hjelpefunksjon for GET til Newsweb API."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _parse_rapport_dato(body: str) -> str | None:
    """
    Parser kvartalsrapport-dato fra finansiell kalender body-tekst.
    Godtar bare hendelser som faktisk er en rapport.

    Funksjonen returnerte tidligere `kommende[0]` — den nærmeste hendelsen av
    *hvilken som helst* type — når ingen av dem matchet et rapport-nøkkelord.
    Da ble generalforsamlinger, kapitalmarkedsdager og stillefaser lagret som
    «neste kvartalsrapport», og siden datoen bare måtte ligge i framtiden,
    flyttet den seg hver gang en av dem passerte. Entra fikk på den måten
    38 forskjellige rapportdatoer mellom april og september 2026, og
    oppdater_hendelser.py bevarte hver eneste en.

    Uten et rapport-treff er riktig svar ingenting: kallstedet har to
    Yahoo-kilder etter denne, og en manglende dato er langt bedre enn en
    dato som er noe helt annet.
    """
    today = datetime.date.today()
    dato_pattern = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})\s*[-–]\s*(.+)")
    kommende = []
    for m in dato_pattern.finditer(body):
        dag, mnd, ar, event = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        try:
            d = datetime.date(int(ar), int(mnd), int(dag))
        except ValueError:
            continue
        if d > today:
            kommende.append((d, event))

    if not kommende:
        return None
    kommende.sort(key=lambda x: x[0])

    # Bare rapport-hendelser — ikke kapitalmarkedsdag, generalforsamling e.l.
    rapport_kw = ["quarterly", "kvartals", "annual report", "årsrapport",
                  "half-yearly", "halvår", "q1", "q2", "q3", "q4"]
    for d, event in kommende:
        if any(kw in event.lower() for kw in rapport_kw):
            return d.strftime("%Y-%m-%d")

    return None


_NEWSWEB_API = None   # Lazy-init én gang per kjøring

# Tickere der NewsWeb arkiverer under et annet navn enn vårt.
#
# **Åtte av 155 fikk ingen NewsWeb-data i det hele tatt fram til 17.09.2026**,
# fordi vi spurte under vår egen ticker. Målt mot hele katalogen: vår ticker ga
# 0 meldinger, børsens symbol ga 17–144. Samme rotårsak som DOF-feilen mot
# Yahoo — vi spør under vårt eget navn i stedet for børsens.
#
# To grunner til at navnene spriker, og begge må dekkes:
#
# * **Euronext bruker et annet symbol** — de seks i `EURONEXT_SYMBOL_MAP`.
#   Oversettelsen har ligget der hele tiden; den ble bare aldri brukt her.
# * **Aksjeklasser.** ODFB og WWIB er B-aksjer, og selskapet melder under
#   A-aksjens utsteder. Meldingene gjelder begge klassene, så oppslaget er
#   riktig — og for `hent_utbyttesplitt()` beskytter sumvakten mot at et
#   A-aksjeutbytte festes til B-aksjen dersom beløpene skulle avvike.
#
# `2020` (2020 Bulkers) gir 0 meldinger under alle navn vi har prøvd, så den
# står uløst — NewsWeb bruker trolig en helt annen utsteder-ID for den.
_NEWSWEB_UTSTEDER_EKSTRA = {
    "ODFB": "ODF",   # Odfjell SE B-aksje → melder under A-aksjen
    "WWIB": "WWI",   # Wilh. Wilhelmsen Holding B → samme
}


def _newsweb_utsteder(ticker: str) -> str:
    """Navnet NewsWeb arkiverer denne tickeren under.

    Bygger den inverse av `EURONEXT_SYMBOL_MAP` ved kall, slik at kartet blir
    én kilde til sannhet — retter noen kartet, følger dette oppslaget etter.
    """
    for eu_symbol, vår_ticker in EURONEXT_SYMBOL_MAP.items():
        if vår_ticker == ticker:
            return eu_symbol
    return _NEWSWEB_UTSTEDER_EKSTRA.get(ticker, ticker)


_NEWSWEB_LISTE = {}   # utsteder → meldingsliste, fylt én gang per kjøring


def _newsweb_meldinger(ticker: str) -> list:
    """Meldingslista for en ticker, hentet én gang per kjøring.

    Tre funksjoner leser den samme lista — rapportdato, utbyttesplitt og
    ex-dato. Uten mellomlager ble den hentet opptil tre ganger per ticker,
    fire ganger om dagen.

    Kaster videre ved nettverksfeil, slik kallstedene alltid har forventet;
    en feilet henting lagres ikke, så neste kall prøver på nytt.
    """
    global _NEWSWEB_API
    if _NEWSWEB_API is None:
        _NEWSWEB_API = _newsweb_api_base()
    utsteder = _newsweb_utsteder(ticker)
    if utsteder not in _NEWSWEB_LISTE:
        resp = _newsweb_post(
            f"{_NEWSWEB_API}/v1/newsreader/list"
            f"?issuer={urllib.parse.quote(utsteder, safe='')}&limit=500"
        )
        meldinger = resp.get("data", {}).get("messages", []) or []
        # En utsteder NewsWeb ikke kjenner, gir ikke en tom liste, men de
        # nyeste meldingene fra hele børsen (målt 09.10.2026: «XYZFOO» ga 54
        # meldinger fra OTEC, AQUA, GSF …). Ingen av våre tickere traff det da,
        # men en rettet ticker eller et feil symbolkart ville gitt aksjen et
        # annet selskaps ex-dato og rapportdato uten et eneste varsel.
        _NEWSWEB_LISTE[utsteder] = [
            m for m in meldinger
            if (m.get("issuerSign") or utsteder).upper() == utsteder.upper()]
    return _NEWSWEB_LISTE[utsteder]


def hent_newsweb_rapport_dato(ticker: str) -> str | None:
    """
    Henter neste kvartalsrapport-dato for en aksje fra Newsweb Oslo Børs.
    Søker etter 'Financial calendar' / 'Finansiell kalender' meldinger.
    """
    global _NEWSWEB_API
    if _NEWSWEB_API is None:
        _NEWSWEB_API = _newsweb_api_base()
        print(f"  Newsweb API: {_NEWSWEB_API}")

    try:
        for msg in _newsweb_meldinger(ticker):
            title = msg.get("title", "").lower()
            if "financial calendar" in title or "finansiell kalender" in title:
                msg_id = msg.get("messageId")
                full = _newsweb_get(
                    f"{_NEWSWEB_API}/v1/newsreader/message?messageId={urllib.parse.quote(str(msg_id), safe='')}"
                )
                body = full.get("data", {}).get("message", {}).get("body", "")
                if body:
                    dato = _parse_rapport_dato(body)
                    if dato:
                        return dato
    except Exception as e:
        print(f"    Advarsel Newsweb [{ticker}]: {e}")
    return None

# ── TICKER-KONFIGURASJON ─────────────────────────────────────────────────────
# Aksjer og beskrivelser leses fra data/tickers.json — legg til nye aksjer der.
_tickers_path = os.path.join(os.path.dirname(__file__), "..", "data", "tickers.json")
with open(_tickers_path, "r", encoding="utf-8") as _f:
    _ticker_data = json.load(_f)

AKSJER = [{"ticker_yf": t["ticker_yf"], "ticker": _valider_ticker(t["ticker"]),
            "navn": t["navn"], "sektor": t["sektor"], "bors": t["bors"],
            "ticker_yf_historikk": t.get("ticker_yf_historikk")}
          for t in _ticker_data]

BESKRIVELSER         = {t["ticker"]: t.get("beskrivelse", "") for t in _ticker_data}
TICKER_NAVN          = {t["ticker"]: t["navn"] for t in _ticker_data}
BESKRIVELSE_FAKTA    = {t["ticker"]: t.get("beskrivelse_fakta", "") for t in _ticker_data}
DNB_NAVN             = {t["ticker"]: t.get("navn_dnb", t["navn"]) for t in _ticker_data}
TICKER_YF            = {t["ticker"]: t.get("ticker_yf", t["ticker"] + ".OL") for t in _ticker_data}
ASK_EGNET            = {t["ticker"]: t.get("ask_egnet", True) for t in _ticker_data}
INKORPORERINGSLAND   = {t["ticker"]: t.get("inkorporeringsland", "Norge") for t in _ticker_data}
# Frekvensen utledes normalt av antall utbetalinger siste 12 mnd. Den kan
# overstyres i tickers.json for aksjer der Yahoos utbytteserie er mangelfull
# eller forstyrret av en selskapshendelse — 2020 Bulkers betaler månedlig,
# men ble talt til kvartalsvis etter kapitalutdelingen i mai 2026.
FREKVENS_OVERSTYRT   = {t["ticker"]: t["frekvens"] for t in _ticker_data if t.get("frekvens")}
# Når selskapet har gått over til en ny frekvens: ex-datoen for den første
# utbetalingen med den nye, og meldingen som sier det. Se bruk_frekvens_fra().
FREKVENS_FRA         = {t["ticker"]: t["frekvens_fra"] for t in _ticker_data
                        if t.get("frekvens_fra") and t.get("frekvens")}
# Selskaper der politikken selv deler årsutbyttet i to, og den andre delen
# kalles «additional» eller «tilleggsutbytte» og vedtas etter fullmakt.
# Ordet gjør det ikke til et engangsutbytte. Wilh. Wilhelmsen viste 12,00 kr
# (1,3 %) mot 28,50 betalt siste 12 mnd, AF Gruppen 6,50 mot 11,00: meldingene
# om tillegget fikk betalt-12m-regelen til å stå over. Se ekstraordinaere_i_vindu().
TILLEGG_ER_ORDINAERT = {t["ticker"] for t in _ticker_data if t.get("tillegg_er_ordinaert")}
# Selskaper der «extraordinary dividend» er den løpende utdelingen, ikke en
# engangsutbetaling. Ordet er juridisk: utbyttet vedtas av en ekstraordinær
# generalforsamling etter hver kvartalsrapport. Hunter Group sier at all
# overskuddslikviditet skal tilbake til aksjonærene (666896) og foreslår et
# utbytte etter hver rapport (674687, 680928). Siden viste 0,30 kr (1,85 %)
# mot 4,03 kr betalt siste 12 mnd (22.11.2026). Se ekstraordinaere_i_vindu().
EKSTRAORDINAERT_ER_ORDINAERT = {t["ticker"] for t in _ticker_data
                                if t.get("ekstraordinaert_er_ordinaert")}
# Aksjer som står i de fullstendige listene, men ikke i rangeringene, fordi
# utdelingene er salgsproveny og ikke et utbytte driften bærer. Akastor betaler
# ut etter hvert som eierposter selges (686167) og toppet «Høyest utbytte» med
# 48,86 % (22.11.2026). `{"grunn": "salgsproveny", "melding": "…"}`. Se i_rangering().
UTENFOR_RANGERING = {t["ticker"]: t["utenfor_rangering"] for t in _ticker_data
                     if isinstance(t.get("utenfor_rangering"), dict)}
# Første år som kan stå i et snitt av direkteavkastningen. Årene før hører til en
# virksomhet selskapet har solgt: Hunter solgte supertankerne i 2021 og 2022 og
# delte ut salgssummen til og med 2023. Grensen på 2x kursen i
# utbytte_perioder() skjulte det til kursen doblet seg i desember 2026, og siden
# viste et 5-årssnitt på 61 %.
SNITT_FRA_AAR = {t["ticker"]: int(t["snitt_fra_aar"]) for t in _ticker_data
                 if t.get("snitt_fra_aar")}
# Utbetalinger Yahoo mangler og NewsWeb-lista ikke lenger når, lest av for hånd
# fra selskapets ex-melding. Se kommentaren over SUPPLER_DAGER.
UTBETALINGER_FRA_MELDING = {t["ticker"]: t["utbetalinger_fra_melding"]
                            for t in _ticker_data if t.get("utbetalinger_fra_melding")}
# Antall aksjer fra selskapets melding, for aksjer der Yahoo verken har
# markedsverdi eller antall (Kongsberg Maritime, AHTS). Brukes bare da.
ANTALL_AKSJER = {t["ticker"]: t["antall_aksjer"]["antall"]
                 for t in _ticker_data if t.get("antall_aksjer")}
# Valutaen selskapet selv oppgir utbyttet i, når det ikke er kroner.
UTBYTTEVALUTA = {t["ticker"]: t["utbyttevaluta"] for t in _ticker_data if t.get("utbyttevaluta")}
# Beløp lest av for hånd fra selskapets melding, der Yahoo har et annet: «belop»
# i kroner, eller «usd» når meldingen bare oppgir dollar.
# BW LPG oppgir utbyttet i dollar og kroner i samme melding; Bouvets utbytte i
# november 2022 (0,50 kr) står med 0,01 hos Yahoo.
BELOP_FRA_MELDING = {t["ticker"]: t["belop_fra_melding"]
                     for t in _ticker_data if t.get("belop_fra_melding")}
# Når selskapet bak tickeren har skiftet virksomhet, hører utbyttehistorikken
# til et annet selskap. 2020 Bulkers solgte alle skipene i april 2026, betalte
# ut salgssummen og kjøpte offshorefartøy i september. Historikken står, men
# som løpende rate teller bare utbetalinger fra og med denne datoen — se
# bruk_lopende_utbytte_fra().
LOPENDE_UTBYTTE_FRA  = {t["ticker"]: t["lopende_utbytte_fra"] for t in _ticker_data
                        if t.get("lopende_utbytte_fra")}
# Særutbytte kontrollert mot børsmeldingen, per ticker. Vend Marketplaces
# betalte 87,66 kr i 2024, hvorav 85,66 i særutbytte, og siden kalte det et
# kutt da 2025 ga 4,47, regnet et 5-årssnitt på 9,0 % og sa «lite
# forutsigbar», mens det ordinære utbyttet gikk 2,00 → 2,25 → 2,50
# (tallkontrollen 2026-10-26). Se ordinaer_per_ar().
SAERUTBYTTE          = {t["ticker"]: t["saerutbytte"] for t in _ticker_data
                        if t.get("saerutbytte")}
# Bransje innenfor sektoren, for selskaper som sektorteksten ikke passer på.
# Alle 37 i Finans fikk banktekst om rentenetto og utlån, også forsikrings-
# selskapene, og TGS fikk «dag-rater for rigger og fartøy» (tallkontrollen
# 2026-10-19). Se _BRANSJE_DRIVER_UTDYPET og BRANSJE_RISIKOER.
BRANSJE              = {t["ticker"]: t["bransje"] for t in _ticker_data if t.get("bransje")}
# Oppkjøp, fusjon eller avvikling som er meldt, men ikke gjennomført. Se
# lag_hendelse_boks(). Feltet fjernes for hånd når saken er avgjort; går
# aksjen av børs, forsvinner det med tickeren.
HENDELSE             = {t["ticker"]: t["hendelse"] for t in _ticker_data if t.get("hendelse")}

_fallback_path = os.path.join(os.path.dirname(__file__), "..", "data", "fallback_data.json")
FALLBACK_DATA = {}
if os.path.exists(_fallback_path):
    with open(_fallback_path, "r", encoding="utf-8") as _ff:
        _fb_list = json.load(_ff)
        FALLBACK_DATA = {a["ticker"]: a for a in _fb_list}

# Diagnostikk per ticker for hver kjøring, skrevet til data/hentelogg.json.
# scripts/sjekk_utdaterte.py leser denne for å oppdage avnoteringer,
# navneendringer og oppkjøp — signaler som ellers forsvinner i fallback-logikken.
HENTEDIAGNOSTIKK = {}

# ── DNB MARKETS INTEGRASJON ─────────────────────────────────────────────────

class _DNBParser(html.parser.HTMLParser):
    """HTML-parser for DNB Markets utbytteside (server-rendered Gatsby)."""

    def __init__(self):
        super().__init__()
        self._in_tbody = False
        self._in_tr    = False
        self._in_td    = False
        self._cells    = []
        self._current  = ""
        self.rader     = []   # list of dicts med 6 felt
        _H = ["selskap", "utbytte", "valuta", "frekvens", "eks_dato", "betaling"]
        self._headers  = _H

    def handle_starttag(self, tag, attrs):
        if tag == "tbody":
            self._in_tbody = True
        elif tag == "tr" and self._in_tbody:
            self._in_tr  = True
            self._cells  = []
        elif tag == "td" and self._in_tr:
            self._in_td  = True
            self._current = ""

    def handle_endtag(self, tag):
        if tag == "tbody":
            self._in_tbody = False
        elif tag == "tr" and self._in_tbody:
            self._in_tr = False
            if len(self._cells) >= 6:
                self.rader.append(dict(zip(self._headers, self._cells[:6])))
        elif tag == "td" and self._in_td:
            self._in_td = False
            self._cells.append(self._current.strip())

    def handle_data(self, data):
        if self._in_td:
            self._current += data


def _parse_dnb_full_dato(s: str) -> str | None:
    """Parse '3-Feb-2026' → '2026-02-03'."""
    s = s.strip()
    if not s or s == "-":
        return None
    for fmt in ("%d-%b-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _parse_dnb_betaling_dato(s: str, ex_dt: datetime.date) -> str | None:
    """
    Parse betalingsdato uten år ('12-Feb').
    Infererer år: hvis betaling-måned >= ex-måned → samme år, ellers neste år.
    """
    s = s.strip()
    if not s or s == "-":
        return None
    try:
        d = datetime.datetime.strptime(f"{s}-{ex_dt.year}", "%d-%b-%Y")
        if d.month < ex_dt.month:
            d = d.replace(year=ex_dt.year + 1)
        return d.strftime("%Y-%m-%d")
    except ValueError:
        return None


def _finn_dnb_tabell(obj, depth: int = 0):
    """Rekursivt søk etter utbyttetabell i Gatsby page-data.json."""
    if depth > 12:
        return None
    if isinstance(obj, list) and len(obj) > 10 and isinstance(obj[0], dict):
        keys = set(obj[0].keys())
        har_dato  = any(k for k in keys if "dato" in k.lower() or "date" in k.lower() or "eks" in k.lower())
        har_navn  = any(k for k in keys if "selskap" in k.lower() or "name" in k.lower() or "company" in k.lower())
        if har_dato and har_navn:
            return obj
    if isinstance(obj, dict):
        for v in obj.values():
            r = _finn_dnb_tabell(v, depth + 1)
            if r:
                return r
    if isinstance(obj, list):
        for item in obj:
            r = _finn_dnb_tabell(item, depth + 1)
            if r:
                return r
    return None


def _normaliser_dnb_navn(s: str) -> str:
    """Normaliser selskapsnavn: strip parentes, erstatt non-breaking spaces, kollaps whitespace."""
    s = re.sub(r'\s*\(.*?\)', '', s)   # fjern parentetisk suffix
    s = s.replace('\xa0', ' ')          # non-breaking space → vanlig mellomrom
    s = re.sub(r'\s+', ' ', s)          # kollaps flere mellomrom
    return s.strip()


def _processer_dnb_rader(rader: list) -> dict:
    """Konverter liste av DNB-rader til {navn: {ex_dato, betaling_dato, utbytte, valuta}}-dict."""
    today = datetime.date.today()
    result: dict = {}

    for rad in rader:
        # Normaliser navn: strip parentes, \xa0, doble mellomrom
        navn = _normaliser_dnb_navn(rad.get("selskap", ""))
        if not navn:
            continue
        ex_dato = _parse_dnb_full_dato(rad.get("eks_dato", ""))
        if not ex_dato:
            continue
        ex_dt = datetime.date.fromisoformat(ex_dato)
        if ex_dt < today:
            continue   # Kun fremtidige ex-datoer
        betaling = _parse_dnb_betaling_dato(rad.get("betaling", ""), ex_dt)
        raw_utbytte = str(rad.get("utbytte", "")).replace(",", ".").replace("\xa0", "").strip()
        utbytte_belop = safe_float(raw_utbytte) if raw_utbytte else 0.0
        # Behold tidligste fremtidige ex-dato per selskap
        if navn not in result or ex_dato < result[navn]["ex_dato"]:
            result[navn] = {
                "ex_dato": ex_dato,
                "betaling_dato": betaling,
                "utbytte": utbytte_belop,
                "valuta": str(rad.get("valuta", "")).strip(),
            }

    return result


def hent_dnb_datoer() -> dict:
    """
    Henter ex-dato og betalingsdato fra DNB Markets utbyttekalender.
    Returnerer {selskapsnavn: {"ex_dato": "YYYY-MM-DD", "betaling_dato": "YYYY-MM-DD"}}.
    Prøver Gatsby page-data.json først, faller tilbake på HTML-scraping.
    """
    import html as _html_module
    import html.parser

    PAGE_DATA = "https://www.dnb.no/web/page-data/markets/aksjer/utbytteaksjer/page-data.json"
    HTML_URL  = "https://www.dnb.no/markets/aksjer/utbytteaksjer"
    HEADERS   = {
        "User-Agent": "Mozilla/5.0 (compatible; exday.no/1.0)",
        "Accept": "*/*",
    }

    # ── Forsøk 1: page-data.json ─────────────────────────────────────────────
    try:
        req = urllib.request.Request(PAGE_DATA, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        tabell = _finn_dnb_tabell(data)
        if tabell:
            rader = []
            for item in tabell:
                # Prøv å normalisere feltnavnene
                rad = {
                    "selskap":  item.get("selskap") or item.get("company") or item.get("name", ""),
                    "utbytte":  item.get("utbytte") or item.get("dividend", ""),
                    "valuta":   item.get("valuta")  or item.get("currency", ""),
                    "frekvens": item.get("frekvens") or item.get("frequency", ""),
                    "eks_dato": item.get("eks_dato") or item.get("exDate") or item.get("ex_date", ""),
                    "betaling": item.get("betaling") or item.get("payDate") or item.get("payment_date", ""),
                }
                rader.append(rad)
            resultat = _processer_dnb_rader(rader)
            if resultat:
                print(f"  DNB: {len(resultat)} selskaper fra page-data.json")
                return resultat
    except Exception as e:
        print(f"  DNB page-data.json: {e}")

    # ── Forsøk 2: HTML-scraping ───────────────────────────────────────────────
    try:
        req = urllib.request.Request(HTML_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as r:
            tekst = r.read().decode("utf-8", errors="replace")
        parser = _DNBParser()
        parser.feed(tekst)
        if parser.rader:
            resultat = _processer_dnb_rader(parser.rader)
            print(f"  DNB: {len(resultat)} selskaper fra HTML ({len(parser.rader)} rader funnet)")
            return resultat
    except Exception as e:
        print(f"  DNB HTML: {e}")

    print("  DNB: Kunne ikke hente datodata – hopper over")
    return {}


EURONEXT_CSV_URL = "https://live.euronext.com/pd_es/data/stocks/download?mics=XOSL%2CMERK%2CXOAS"

# Noen selskaper har et annet symbol på Euronext enn tickeren vi bruker.
# Nøkkelen er Euronext-symbolet, verdien er vår ticker.
#
# ⚠️ Kartet råtner når vi retter en ticker i tickers.json. Fem av elleve
# oppføringer pekte på tickere som ikke lenger fantes da dette ble oppdaget
# 10.09.2026 — JAREN→JAEDR, SNI→STRO og NORBT→NORBIT var stale etter at vi
# rettet våre egne tickere, mens OTL→OLT og PNOR→PNORD pekte på selskaper vi
# aldri har hatt. Effekten er stille: prisfallbacken slår opp på feil nøkkel og
# finner ingenting, så aksjen står med kurs 0 hvis Yahoo også feiler.
#
# sjekk_utdaterte.py validerer kartet mot den faktiske Euronext-listen ved hver
# kjøring og rapporterer oppføringer som peker i tomme luften.
EURONEXT_SYMBOL_MAP = {
    "ENTRA": "ENTR",   # Entra
    "DOFG":  "DOF",    # DOF Group
    "VISTN": "VISTIN", # Vistin Pharma
    "MORG":  "SBMO",   # Sparebanken Møre
    "RING":  "SRHA",   # SpareBank 1 Ringerike Hadeland
    "STRO":  "STRONG", # Strongpoint (Euronext STRO → vår STRONG)
}


def _les_euronext_csv(timeout: int = 30):
    """Laster ned Euronext-CSV-en og returnerer radene, eller None ved feil.

    None betyr «vi vet ikke», ikke «tom liste». Skillet er avgjørende: en
    nedlasting som feiler må aldri kunne tolkes som at alle aksjene er
    avnotert.
    """
    import csv, io
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; exday.no/1.0)",
        "Accept": "text/csv,text/plain,*/*",
    }
    try:
        req = urllib.request.Request(EURONEXT_CSV_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  Euronext CSV: {e}")
        return None

    lines = raw.splitlines()
    skip = 0
    for i, line in enumerate(lines):
        if line.lstrip("﻿").startswith(("Name", '"Name')):
            skip = i + 1
            break
    if not skip:
        print("  Euronext CSV: fant ingen headerlinje")
        return None
    return list(csv.reader(io.StringIO("\n".join(lines[skip:])), delimiter=";"))


def hent_euronext_instrumenter(timeout: int = 30):
    """{vår_ticker: {"navn", "isin", "marked"}} for alt som er notert på Euronext Oslo.

    Samme nedlasting som noteringslisten, med to kolonner til. ISIN-koden
    begynner med landet selskapet er registrert i, og markedet skiller Oslo
    Børs og Euronext Expand (regulerte markeder) fra Euronext Growth. Begge
    avgjør om aksjen kan stå på ASK, og begge sto feil for flere aksjer før
    de ble sjekket mot denne listen 09.10.2026. Returnerer None ved feil.
    """
    rader = _les_euronext_csv(timeout)
    if rader is None:
        return None
    instrumenter = {}
    for row in rader:
        if len(row) < 4:
            continue
        sym = row[2].strip().strip('"')
        if not sym:
            continue
        instrumenter[EURONEXT_SYMBOL_MAP.get(sym, sym)] = {
            "navn": row[0].strip().strip('"'),
            "isin": row[1].strip().strip('"').upper(),
            "marked": row[3].strip().strip('"'),
        }
    return instrumenter


def hent_euronext_noteringer(timeout: int = 30):
    """Returnerer {vår_ticker: selskapsnavn} for alt som er notert på Euronext Oslo.

    Dette er den autoritative listen over hva som faktisk handles — børsen
    selv, ikke Yahoo. Returnerer None hvis nedlastingen feilet.
    """
    instrumenter = hent_euronext_instrumenter(timeout)
    if instrumenter is None:
        return None
    return {t: d["navn"] for t, d in instrumenter.items()}


def hent_euronext_priser() -> dict:
    """
    Henter live-priser for alle Oslo Børs-aksjer fra Euronext CSV-nedlasting.
    Returnerer {ticker: pris} for bruk som prisfallback.
    CSV-format (semikolonseparert, 4 headerlinjer):
      Name;ISIN;Symbol;Market;Currency;"Open Price";"High Price";"low Price";"last Price";...
    Kolonneindekser: Symbol=[2], Last price=[8]
    """
    import csv, io
    _EURONEXT_MAP = EURONEXT_SYMBOL_MAP
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; exday.no/1.0)",
        "Accept": "text/csv,text/plain,*/*",
    }
    priser = {}
    try:
        url = "https://live.euronext.com/pd_es/data/stocks/download?mics=XOSL%2CMERK%2CXOAS"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", errors="replace")

        # Hopp over 4 headerlinjer
        lines = raw.splitlines()
        skip = 0
        for i, line in enumerate(lines):
            if line.startswith("Name") or line.startswith('"Name'):
                skip = i + 1
                break
        data_lines = lines[skip:]

        reader = csv.reader(io.StringIO("\n".join(data_lines)), delimiter=";")
        for row in reader:
            if len(row) < 9:
                continue
            raw_ticker = row[2].strip().strip('"')
            if not raw_ticker:
                continue
            ticker = _EURONEXT_MAP.get(raw_ticker, raw_ticker)
            pris_str = row[8].strip().strip('"').replace('\xa0', '').replace(' ', '').replace(',', '.')
            if not pris_str or pris_str in ('-', ''):
                continue
            try:
                p = float(pris_str)
                if p > 0 and ticker not in priser:
                    priser[ticker] = p
            except (ValueError, TypeError):
                pass
    except Exception as e:
        print(f"  Euronext CSV: {e}")
    print(f"  Euronext: {len(priser)} priser hentet (CSV-nedlasting)")
    return priser


def safe_float(value, default=0.0):
    try:
        v = float(value)
        return round(v, 2) if math.isfinite(v) else default  # NaN/inf-sjekk
    except (TypeError, ValueError):
        return default


# Resultat per aksje kan ikke være vesentlig høyere enn hele resultatet delt på
# aksjene. Grensen skiller de tre bankene Yahoo har feil for (1,34 og oppover)
# fra JAREN, TRSB og ELK (inntil 1,17), der tallet stemmer med kvartalene.
EPS_MAKS_MOT_RESULTAT = 1.25


def eps_fra_info(info):
    """Resultat per aksje siste tolv måneder. Negativt ved underskudd, None når ukjent.

    Yahoos ``trailingEps`` stemmer med kvartalsrapportene for alle vi kunne
    etterprøve 22.12.2026, unntatt tre sparebanker:

    - SBNOR 21,19, mens kvartalene summerer til 15,84 og resultatet gir 15,86;
    - HGSB 32,60, mens banken selv har 10,58 for årets ni første måneder;
    - ROMER 66,54, mens banken selv har 7,73 for ni måneder.

    Sparebanker har lavere resultat per bevis enn resultatet delt på bevisene,
    siden grunnfondet eier resten. Det motsatte kan ikke stemme. Da brukes
    resultatet delt på aksjene, og er fortegnene ulike, er tallet ukjent.
    Beløpet sammenlignes bare når selskapet rapporterer i kroner, siden
    ``trailingEps`` er i kroner og ``netIncomeToCommon`` i rapportvalutaen.
    """
    info = info or {}
    if info.get("trailingEps") is None:
        return None
    eps = safe_float(info.get("trailingEps"))
    resultat = safe_float(info.get("netIncomeToCommon"))
    aksjer = safe_float(info.get("sharesOutstanding"))
    if not eps:
        return None
    if eps > 0 > resultat:
        return None
    if info.get("financialCurrency") == "NOK" and resultat > 0 and aksjer > 0:
        per_aksje = resultat / aksjer
        if eps > per_aksje * EPS_MAKS_MOT_RESULTAT:
            return round(per_aksje, 2)
    return round(eps, 4)


def pe_fra_info(info):
    """P/E fra de siste tolv månedenes resultat, eller 0 når det ikke finnes.

    Yahoo gir ingen ``trailingPE`` når resultatet er negativt. Før 2026-12-21 falt
    vi da tilbake på ``forwardPE``, et analytikeranslag, og viste det under
    samme merkelapp: HSPG fikk «P/E 45,2» med et resultat på minus 4,10 kroner
    per bevis. Et selskap med underskudd har ingen P/E, så siden viser «—».

    Er Yahoos resultat per aksje forkastet i eps_fra_info(), må P/E regnes av
    det samme tallet som payout, ellers motsier de hverandre på siden.
    """
    info = info or {}
    pe = safe_float(info.get("trailingPE"))
    if pe <= 0:
        return 0.0
    raa = safe_float(info.get("trailingEps"))
    if raa:
        eps = eps_fra_info(info)
        if eps is None or eps <= 0:
            return 0.0
        if abs(eps - raa) > 0.01 * abs(raa):
            return round(pe * raa / eps, 2)
    return pe


def payout_av(rate, eps):
    """Årsraten delt på resultatet per aksje, i prosent. 0 betyr ukjent.

    0 ved underskudd (andelen av et underskudd finnes ikke), uten løpende
    utbytte, og fra 500 %, der resultatet er så nær null at tallet ikke sier
    noe. Grensen er inklusiv.
    """
    if not rate or not eps or rate <= 0 or eps <= 0:
        return 0
    payout = round(rate / eps * 100, 1)
    return payout if payout < 500 else 0


def sett_payout(a):
    """Sett `payout_ratio` fra årsraten siden viser og `eps_12m`.

    Yahoos ``payoutRatio`` bygger ofte på et eldre eller ufullstendig utbytte:
    AFG viste 54 % av 6,50 kroner, mens selskapet betalte 11,00 (92 %), SBMO
    36 % mot 72 %. Yahoo gir også en payout til selskaper med underskudd:
    BWO sto med «44 %, god buffer» og et resultat på minus 1,67 kroner. Målt
    22.12.2026 avvek 40 av 126 aksjer. Avledet, og må kjøres etter alt som
    setter årsraten. En rad fra før feltet fantes, beholder tallet sitt.
    """
    if "eps_12m" in a:
        a["payout_ratio"] = payout_av(a.get("utbytte_per_aksje"), a["eps_12m"])


def markedsverdi_fra_fast_info(stk):
    """Markedsverdien fra Yahoos fast_info, eller 0.

    `info` lar marketCap og sharesOutstanding stå tomme for noen aksjer, og
    hvilke skifter fra kjøring til kjøring. FRO, GJF, HEX, JIN og SNI viste
    «—» for markedsverdi 5.10, hadde den 7.10 og mistet den igjen 12.10, og
    sjekk_utdaterte.py meldte markedsverdi_borte hver gang. fast_info regner
    den ut fra antall aksjer og siste kurs (Frontline 16.10.2026: 222,6 mill.
    aksjer × 499 kr = 111 mrd.). Koster ett kall, og bare når info mangler.
    """
    try:
        return safe_float(stk.fast_info.get("marketCap"))
    except Exception:
        return 0.0


def safe_int(value, default=0):
    try:
        v = int(value)
        return v
    except (TypeError, ValueError):
        return default


def format_dato(ts):
    """Konverter Unix timestamp til YYYY-MM-DD streng."""
    if not ts:
        return None
    try:
        return datetime.datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d")
    except Exception:
        return None


# Utbetalinger per år per frekvensetikett. «Årlig» og «Uregelmessig» står
# med vilje ikke her: for dem er én utbetaling lik et helt år, så regelen
# under kan ikke si noe.
UTBETALINGER_PR_AAR = {"Månedlig": 12, "Kvartalsvis": 4, "Halvårlig": 2}


def yield_er_delaar(a):
    """Er den viste årsraten i virkeligheten en delsum av et år?

    `utbytte_per_aksje` skal dekke et helt år. For en aksje som betaler
    flere ganger i året kan den derfor ikke være mindre enn én enkelt
    utbetaling — er den det, er tallet et delår og yielden på siden for lav.

    Årsaken er kryssvalideringen i `hent_aksje()`: den bytter ut Yahoos rate
    med totalen for siste hele kalenderår. Vakten er bygget mot WAWI-type
    periodestabling, der Yahoos tall er for *høyt*, men den slår symmetrisk —
    og for et selskap som startet eller trappet opp utbyttet i løpet av det
    året er fjorårstotalen et delår. Åtte av ti berørte aksjer viser
    2025-totalen helt nøyaktig.

    Regelen er den samme som Sjekk 7 i `valider_data.py`. Den er *ikke*
    importert derfra: valider_data kjører frittstående på aksjer.json og skal
    slippe å dra inn yfinance. `TestYieldErDelaar` i test_fetch_stocks.py
    sammenligner de to mot hele datasettet, så de ikke kan gli fra hverandre.

    Dette retter ikke tallet — se «Why the yield is not auto-corrected» i
    CLAUDE.md for hvorfor alle tre erstatningsreglene ble forkastet. Den
    gjør det bare mulig å si fra på siden i stedet for bare i loggen.
    """
    if not isinstance(a, dict):
        return False
    if a.get("frekvens") not in UTBETALINGER_PR_AAR:
        return False
    try:
        upa = float(a.get("utbytte_per_aksje") or 0)
        siste = float(a.get("siste_utbytte") or 0)
    except (TypeError, ValueError):
        return False
    return 0 < upa < siste


# ── UTBYTTESPLITT FRA OSLO BØRS ──────────────────────────────────────────────
# Børsens egen melding «Key information relating to the cash dividend» skiller
# ordinært fra ekstraordinært utbytte i klartekst. Det er nøyaktig skillet vi
# ellers ikke kan utlede — se «Why the yield is not auto-corrected» i CLAUDE.md,
# der alle tre foreslåtte erstatningsreglene falt på nettopp dette.
#
# Målt over 20 utstedere: 18 har meldingen, 17 ga beløp med en enkel regex, men
# bare 4 merker typen eksplisitt. Malen er altså et tillegg for noen få, ikke en
# ny hovedkilde — og den brukes her kun til å *forklare* et tall vi allerede
# viser, aldri til å erstatte det.

_SPLITT_TYPER = (
    ("ordinaert", re.compile(r"\bordinary\s+dividend\b", re.I)),
    ("ekstraordinaert", re.compile(r"\b(?:special|extraordinary)\s+dividend\b", re.I)),
)
_SPLITT_BELOP = re.compile(
    r"dividend\s+amount\s*[:\-–]?\s*(?:of\s+)?(?:[A-Z]{3}\s*)?([0-9]+(?:[.,][0-9]+)?)", re.I)
# Valutaen må matches mot en kjent liste, ikke «tre bokstaver». DNBs melding
# skriver «Declared currency: Norwegian kroner», og et løst mønster plukket
# «Nor» som valutakode.
_SPLITT_VALUTA = re.compile(
    # CMB.TECH skriver «Announced currency: USD» og beløpet som «0.64 USD».
    r"(?:declared|announced)\s+currency\s*[:\-–]?\s*\b(NOK|USD|EUR|SEK|DKK|GBP|CHF)\b", re.I)
# HUNT bruker en annen felttype enn KOG: «Dividend classification: NOK 1.50 as
# extraordinary dividend» — hele utbetalingen er ekstraordinær, det finnes ingen
# ordinær del å dele mot. Den sier mer enn en splitt, ikke mindre.
# Prosaformen: «an ordinary dividend of USD 0.37 … an extraordinary portion of
# USD 0.24». WAWI skriver den slik, og «portion» er ikke «dividend» — parseren
# fant derfor ingenting på landets tydeligste utbyttesplitt.
_SPLITT_PROSA = re.compile(
    r"\b(ordinary|extraordinary|special)\s+(?:cash\s+)?(?:dividend|portion|part)\s+"
    r"of\s+(?:([A-Z]{3})\s*)?([0-9]+(?:[.,][0-9]+)?)"
    # Hindrer at tallet trunkeres: uten denne backtracket «100m» til «10», og
    # da så størrelsesvakten under «0m» i stedet for «m» og slapp den gjennom.
    r"(?![0-9])(?![.,][0-9])"
    # Et beløp etterfulgt av en størrelsesmarkør er totalen, ikke per aksje:
    # WAWI skriver «an extraordinary dividend of USD 100m» om hundre millioner
    # i samme melding som «an extraordinary portion of USD 0.24» per aksje.
    # Uten denne tok parseren 100 og rendret «om lag 100 % ekstraordinært».
    r"(?!\s*(?:m\b|mn\b|bn\b|mrd\b|mill|billion|milliard))", re.I)

# «totalling USD 0.61 per share» / «Dividend amount: USD 0.61» — delene må
# summere til totalen meldingen selv oppgir.
_SPLITT_TOTAL = re.compile(
    r"total(?:ling|ing|t)?\s+(?:[A-Z]{3}\s*)?([0-9]+(?:[.,][0-9]+)?)\s*per\s+share", re.I)

_SPLITT_KLASSIFISERING = re.compile(
    r"dividend\s+classification\s*[:\-–]?\s*(?:[A-Z]{3}\s*)?([0-9]+(?:[.,][0-9]+)?)"
    r"\s*(?:[A-Z]{3}\s*)?as\s+(?:an?\s+)?(ordinary|special|extraordinary)\s+dividend", re.I)

# Hvor mange meldingskropper vi henter per ticker før vi gir opp. Sumvakten
# avgjør hvilken melding som gjelder, så vi må kunne se forbi den nyeste — men
# ikke i det uendelige.
MAKS_SPLITT_MELDINGER = 8


def _parse_utbyttesplitt(body):
    """Leser utbyttetypen ut av en børsmeldingskropp.

    Returnerer ``{"ordinaert", "ekstraordinaert", "valuta"}`` eller ``None``.
    ``ordinaert == 0`` betyr at *hele* utbetalingen er klassifisert som
    ekstraordinær — det er HUNT-formen, og den er like gyldig som en splitt.

    To former støttes, fordi utstederne bruker begge:

    * **KOG:** overskriftene «Ordinary dividend» og «Special dividend», hver
      med sin egen «Dividend amount». Overskriftene deler teksten i seksjoner
      og beløpet hentes innenfor sin egen — uten den inndelingen ville den
      første «Dividend amount» i meldingen blitt brukt for begge.
    * **HUNT:** ett beløp pluss «Dividend classification: NOK 1.50 as
      extraordinary dividend».

    En melding som bare sier «Ordinary dividend» gir ``None``: at et ordinært
    utbytte er ordinært forteller ingenting vi ikke visste.
    """
    if not isinstance(body, str) or not body:
        return None
    v = _SPLITT_VALUTA.search(body)
    valuta = v.group(1).upper() if v else None

    # Form 2 først — den er entydig og krever ingen seksjonsinndeling.
    k = _SPLITT_KLASSIFISERING.search(body)
    if k:
        try:
            belop = round(float(k.group(1).replace(",", ".")), 4)
        except ValueError:
            return None
        if belop <= 0:
            return None
        if k.group(2).lower() in ("special", "extraordinary"):
            return {"ordinaert": 0.0, "ekstraordinaert": belop, "valuta": valuta}
        return None

    # Form 3 — prosa. Prøves før seksjonsformen, fordi en melding kan
    # inneholde begge og prosaen er den mest eksplisitte.
    prosa = {}
    prosa_valuta = None
    for m in _SPLITT_PROSA.finditer(body):
        type_ = "ordinaert" if m.group(1).lower() == "ordinary" else "ekstraordinaert"
        if type_ in prosa:
            continue
        try:
            prosa[type_] = round(float(m.group(3).replace(",", ".")), 4)
        except ValueError:
            return None
        if m.group(2):
            prosa_valuta = m.group(2).upper()
    if prosa.get("ordinaert", 0) > 0 and prosa.get("ekstraordinaert", 0) > 0:
        # Oppgir meldingen en total per aksje, må delene summere til den.
        # Det er den eneste vakten som fanger at vi har plukket feil tall ut
        # av en melding som nevner flere beløp.
        t = _SPLITT_TOTAL.search(body)
        if t:
            try:
                total = float(t.group(1).replace(",", "."))
            except ValueError:
                return None
            if total > 0 and abs(prosa["ordinaert"] + prosa["ekstraordinaert"] - total) / total > 0.02:
                return None
        return {"ordinaert": prosa["ordinaert"],
                "ekstraordinaert": prosa["ekstraordinaert"],
                "valuta": prosa_valuta or valuta}

    treff = []
    for navn, mønster in _SPLITT_TYPER:
        for m in mønster.finditer(body):
            treff.append((m.start(), navn))
    treff.sort()
    if len({navn for _, navn in treff}) < 2:
        return None

    belop = {}
    for i, (start, navn) in enumerate(treff):
        slutt = treff[i + 1][0] if i + 1 < len(treff) else len(body)
        if navn in belop:
            continue
        m = _SPLITT_BELOP.search(body, start, slutt)
        if m:
            try:
                belop[navn] = round(float(m.group(1).replace(",", ".")), 4)
            except ValueError:
                return None
    if belop.get("ordinaert", 0) <= 0 or belop.get("ekstraordinaert", 0) <= 0:
        return None
    return {"ordinaert": belop["ordinaert"],
            "ekstraordinaert": belop["ekstraordinaert"], "valuta": valuta}


def hent_utbyttesplitt(ticker, aksje=None):
    """Finner børsmeldingen som beskriver *den* utbetalingen vi viser.

    Kalles bare for de få aksjene der `yield_er_delaar()` slår til, så dette
    koster en håndfull ekstra forespørsler per full kjøring, ikke 155.

    **Sumvakten velger meldingen, ikke rekkefølgen.** En utsteder har typisk
    flere slike meldinger, og den nyeste kan gjelde et utbytte som ennå ikke er
    utbetalt — HUNT annonserte 1,50 med ex-dato fram i tid mens `siste_utbytte`
    fortsatt var 1,25. Å ta den nyeste ville festet feil tall til feil
    utbetaling. Derfor gås meldingene gjennom til én stemmer med beløpet vi
    faktisk viser.

    Feil svelges med vilje: en aksje må aldri feile fordi børsmeldingen ikke
    lot seg hente — se «A failed ticker is invisible on the site» i CLAUDE.md.
    """
    global _NEWSWEB_API
    if _NEWSWEB_API is None:
        _NEWSWEB_API = _newsweb_api_base()
    rad = aksje if isinstance(aksje, dict) else {}
    try:
        sett = 0
        for msg in _newsweb_meldinger(ticker):
            tittel = (msg.get("title") or "").lower()
            if "dividend" not in tittel or "key information" not in tittel:
                continue
            if sett >= MAKS_SPLITT_MELDINGER:
                break
            sett += 1
            full = _newsweb_get(
                f"{_NEWSWEB_API}/v1/newsreader/message"
                f"?messageId={urllib.parse.quote(str(msg.get('messageId')), safe='')}"
            )
            body = full.get("data", {}).get("message", {}).get("body", "")
            if not body:
                continue
            splitt = _parse_utbyttesplitt(html.unescape(re.sub(r"<[^>]+>", "\n", body)))
            if not splitt:
                continue
            splitt["melding_dato"] = (msg.get("publishedTime") or "")[:10]
            # Samme validator som ved rendring. Den hadde to eksemplarer et
            # øyeblikk — hentingen krevde eksakt sum mens rendringen godtok et
            # forholdstall, så WAWIs splitt ble hentet og kastet i samme kall.
            if utbyttesplitt_stemmer(dict(rad, utbyttesplitt=splitt)):
                return splitt
    except Exception as e:
        print(f"    Advarsel utbyttesplitt [{ticker}]: {e}")
    return None


# ── EX-DATO FRA OSLO BØRS ─────────────────────────────────────────────────────
#
# Yahoo og DNB Markets ga EQNR ex-dato 25. november fra 11. september — samme
# dag som utbetalingen — og så 16. november fra 23. september. Equinors egen
# melding til Oslo Børs sier «Ex-date Oslo Børs: 13 November 2026» og
# «Ex-date New York Stock Exchange: 16 November 2026». Vi viste New York-
# datoen. Den som kjøpte på Oslo Børs 13.–15. november i tro på at utbyttet
# fulgte med, ville ikke fått det.
#
# Sammenslåingen av Yahoo og DNB lot dessuten den *seneste* datoen vinne. Ved
# dobbeltnotering er den seneste nettopp den utenlandske.
#
# Meldingen «Key information relating to the cash dividend» er primærkilden,
# og den skiller mellom børsene. Målt 20.09.2026: 49 % av katalogen har en
# slik melding med ex-dato, men arkivet går bare ~16 måneder tilbake — så dette
# brukes for den *neste* ex-datoen, ikke for historikken.

_MND_NAVN = ("january", "february", "march", "april", "may", "june",
             "july", "august", "september", "october", "november", "december")

# To datoformater forekommer side om side: «13 November 2026» (KOG, DNB,
# EQNR) og «August 26, 2026» (WAWI).
_DATO_DM = r"(?P<d1>\d{1,2})\.?\s+(?P<m1>[A-Za-z]+)\.?,?\s+(?P<a1>\d{4})"
_DATO_MD = r"(?P<m2>[A-Za-z]+)\.?\s+(?P<d2>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<a2>\d{4})"
# Og numerisk: «Ex-date: 23.06.2026» (SalMar). Uten dette ga SalMars melding
# ingen dato i det hele tatt — funnet dagen etter at parseren gikk i drift.
# MPC Container Ships skriver året med to sifre: «Ex-date: 21.09.26». Det ble
# aldri lest, så ex-dato, siste kjøpsdag, betalingsdato og beløp manglet fra
# børsmeldingen (funnet 24.11.2026, dagen før kvartalsrapporten). Fire sifre
# prøves først, og `(?!\d)` hindrer at «21.09.202» leses som 2020.
_DATO_NUM = r"(?P<d3>\d{1,2})[./](?P<m3>\d{1,2})[./](?P<a3>\d{4}|\d{2})(?!\d)"
_DATO_ENTEN = f"(?:{_DATO_NUM}|{_DATO_DM}|{_DATO_MD})"

# «o/a», «from», «on or about», «about» foran datoen. STST skriver «Payment
# date: on or about 1 September 2026», og uten prefikset matchet ingenting.
# HUNT skriver «Payment date: Expected on or about 7 October 2026» — «expected»
# og «on or about» sammen, som den første versjonen ikke tok (2026-09-26).
_DATO_PREFIKS = (r"(?:expected\s+)?"
                 r"(?:(?:on\s+or\s+)?about\s+|o/a\s+|from\s+|on\s+)?")

# Etiketten kan bære tekst før kolonet — «Ex-date Oslo Børs:», «Ex date (OSE):».
# Begrenset til 40 tegn uten linjeskift, ellers sluker den halve meldingen.
_EX_DATO_RE = re.compile(
    r"ex[\s-]?date(?P<merkelapp>[^:\n]{0,60})?:\s*" + _DATO_PREFIKS + _DATO_ENTEN, re.I)
_BETALINGSDATO_RE = re.compile(
    r"payment\s+date(?P<merkelapp>[^:\n]{0,40})?:\s*" + _DATO_PREFIKS + _DATO_ENTEN, re.I)

# Aksjer på Oslo Børs ligger i Euronext VPS, og flere utenlandske selskaper betaler
# dem noen dager senere enn hoveddatoen. Datoen står da utenfor etiketten: «… 7
# January 2027 for shares in Euroclear (Nasdaq Stockholm) and on or about 12 January
# 2027 for shares in Euronext VPS» (PPI 675334), eller «… is expected to be
# distributed to Euronext VPS shareholders on or about December 4, 2026» (Okeanis,
# Frontline, Himalaya Shipping). Siden viste hoveddatoen fram til 27.12.2026.
_VPS_BETALING_RE = (
    re.compile(_DATO_ENTEN + r"\s+for\s+(?:the\s+)?(?:common\s+)?shares\s+(?:registered\s+)?"
               r"(?:in|with)\s+(?:the\s+)?(?:Euronext\s+)?VPS\b", re.I),
    re.compile(r"\b(?:distributed|paid)\s+(?:out\s+)?to\s+(?:the\s+)?(?:Euronext\s+)?VPS\s+"
               r"shareholders\s+" + _DATO_PREFIKS + _DATO_ENTEN, re.I),
)
# En VPS-dato lenger unna hoveddatoen enn dette hører til noe annet i meldingen.
_VPS_MAKS_DAGER = 21

_GODKJENNING_RE = re.compile(
    r"date\s+of\s+approval(?:[^:\n]{0,40})?:\s*" + _DATO_PREFIKS + _DATO_ENTEN, re.I)
# Ordlyd som sier at utbyttet ennå ikke er vedtatt.
_FORBEHOLD_RE = re.compile(
    r"subject\s+to\s+(?:\w+\s+){0,3}approval|will\s+propose|proposed\s+(?:\w+\s+){0,3}dividend",
    re.I)
# Grense mellom utbetalinger i én melding: «Dividend amount:» eller «Tranche N».
_UTBETALING_GRENSE = re.compile(r"(?=\bdividend\s+amount\s*:|\btranche\s+\d+\s*:)", re.I)

_ANDRE_BORSER = ("new york", "nyse", "nasdaq", "london", "stockholm", "copenhagen", "frankfurt",
                 "belgium", "brussels")

# Beløpet per aksje i én utbetalingsblokk. Lookaheaden avviser en
# størrelsesmarkør etter tallet — ENH skriver «Distribution amount: USD 25.0
# million», som er totalen, ikke per aksje. `[\d.,]*` foran gjør at regexen
# ikke kan backtracke til «25» eller «2» og slippe gjennom likevel.
_BLOKK_BELOP_RE = re.compile(
    # «Dividend amount (per share): NOK 0.50» (Vistin) har en parentes foran kolon.
    # «Extraordinary cash dividend: 0.4 per share» (Akastor 665497) har ikke
    # ordet «amount», og beløpet ble aldri lest (22.11.2026).
    r"(?:(?:dividend|distribution)\s+amount\s*(?:\(per\s+share\)\s*)?"
    r"|(?:extra[\s-]?ordinary|special)\s+(?:cash\s+)?dividend\s*)"
    # «US$0.20 per share» (Himalaya Shipping 688539) ble ikke lest før 2027.
    r":\s*(?:(NOK|USD|EUR|SEK|DKK|US\$|\$)\s*)?"
    r"(\d+(?:[.,]\d+)?)(?![\d.,]*\s*(?:m\b|mn\b|mill|bn\b|billion|mrd))", re.I)

# Beløpet i løpende tekst, for meldinger uten linjen «Dividend amount:». BW LPG
# skriver «The Board has approved a dividend of US$1.30 per share on 23 November
# 2026. For shares registered with Euronext VPS, dividend per share is
# NOK12.7189.» (687253), og parseren ga ex-dato og betalingsdato, men aldri et
# beløp. Aksjesiden manglet derfor beløpet i tittel, ingress og kalender.
#
# Bare to former, begge forankret i ordlyd som sier at det er vedtatt og hva det
# er per aksje:
#   * «approved|declared [a|an] [cash|quarterly|interim|ordinary] dividend of
#     CUR N per share». «Extraordinary», «special», «additional», «total»,
#     «final» og «proposed» står ikke i listen, så et engangsutbytte eller et
#     delbeløp leses aldri som utbetalingens beløp. «per share» rett etter
#     tallet avviser «USD 100m».
#   * «dividend per share is|will be CUR N».
# Valutaen kan stå uten mellomrom («NOK12.7189») og som «US$». Tallet kan ikke
# trunkeres: lookaheadene hindrer at «1,300.50» blir «1,30» og at «USD 0.24,»
# tar med kommaet.
_PROSA_VALUTA = r"(NOK|USD|EUR|SEK|DKK|US\$|\$)"
_PROSA_TALL = r"(\d+(?:[.,]\d+)?)(?!\d)(?![.,]\d)"
_PROSA_VEDTATT_RE = re.compile(
    r"\b(?:approved|declared)\s+(?:an?\s+)?(?:(?:cash|quarterly|interim|ordinary)\s+)*"
    r"dividend\s+of\s+" + _PROSA_VALUTA + r"\s*" + _PROSA_TALL + r"\s+per\s+share\b", re.I)
_PROSA_PER_AKSJE_RE = re.compile(
    r"\bdividend\s+per\s+share\s+(?:is|will\s+be)\s+" + _PROSA_VALUTA + r"\s*" + _PROSA_TALL
    + r"(?!\s*(?:m\b|mn\b|mill|bn\b|billion|mrd))", re.I)


# Beløpet per aksje i parentes etter totalen. ENH skriver «Distribution amount:
# USD 25.0 million (USD 0.0342 / NOK 0.32 per share)» (685738). `_BLOKK_BELOP_RE`
# avviser totalen, og parentesen ble aldri lest: `annonsert_utland` var tom, og
# ingressen sa at beløpet ikke var kunngjort (eierens gjennomgang 30.11.2026).
# Parentesen må ende på «per share» og stå på samme linje som beløpsetiketten.
_PARENTES_PER_AKSJE_RE = re.compile(
    r"(?:dividend|distribution)\s+amount\s*:[^\n(]*\(([^()\n]{1,80}?)\s*per\s+share\s*\)", re.I)
_PARENTES_BELOP_RE = re.compile(_PROSA_VALUTA + r"\s*" + _PROSA_TALL, re.I)
# Et kronebeløp meldingen selv kaller et anslag. ENH: «The NOK amount per share
# will be announced on 7 December … and is currently estimated to NOK 0.32».
_NOK_ANSLAG_RE = re.compile(
    r"\b(?:estimated|approximately|approx\.|indicative(?:ly)?)\s+(?:to\s+|at\s+)?NOK\b"
    r"|\bNOK\s+amount\b[^.\n]{0,60}\bwill\s+be\s+(?:announced|published|set|fixed)", re.I)


def _parentes_belop(tekst, kroner_anslag=None):
    """Beløpet per aksje fra parentesen etter totalen, eller None.

    Samme form som `_prosa_belop()`: kroner er hovedbeløpet og selskapets
    valuta står som `belop_utland`. Et kronebeløp meldingen kaller et anslag,
    tas ikke med; da er dollarbeløpet hovedbeløpet. None når parentesen er
    tvetydig: samme valuta to ganger, to fremmede valutaer, eller intet
    beløp med valuta. Dollar regnes aldri om. `kroner_anslag` gis av
    kallstedet når anslaget står et annet sted i meldingen enn blokken.
    """
    m = _PARENTES_PER_AKSJE_RE.search(tekst or "")
    if not m:
        return None
    per_valuta = {}
    for b in _PARENTES_BELOP_RE.finditer(m.group(1)):
        kode = b.group(1).upper()
        valuta = "USD" if kode in ("US$", "$") else kode
        belop = round(_tall(b.group(2)), 6)
        if belop <= 0 or valuta in per_valuta:
            return None
        per_valuta[valuta] = belop
    if kroner_anslag is None:
        kroner_anslag = bool(_NOK_ANSLAG_RE.search(tekst))
    if "NOK" in per_valuta and kroner_anslag:
        per_valuta.pop("NOK")
    utenlandske = [v for v in per_valuta if v != "NOK"]
    if not per_valuta or len(utenlandske) > 1:
        return None
    if "NOK" in per_valuta:
        return {"belop": per_valuta["NOK"], "valuta": "NOK",
                "belop_utland": per_valuta[utenlandske[0]] if utenlandske else None,
                "valuta_utland": utenlandske[0] if utenlandske else None}
    return {"belop": per_valuta[utenlandske[0]], "valuta": utenlandske[0],
            "belop_utland": None, "valuta_utland": None}


def _prosa_belop(tekst):
    """Beløpet per aksje når en melding oppgir det i løpende tekst, ellers None.

    Gir ``{"belop", "valuta", "belop_utland", "valuta_utland"}``. Oppgir
    meldingen et kronebeløp, er det hovedbeløpet (det som gjelder for aksjene i
    Euronext VPS, altså Oslo Børs), og beløpet i en annen valuta står som
    ``belop_utland``. Oppgir den bare ett fremmed beløp, er det hovedbeløpet,
    som for linjen «Dividend amount: USD 0.40». Dollar regnes aldri om.

    None når meldingen er tvetydig, så et beløp aldri hentes fra en annen
    utbetaling enn den ex-datoen hører til:
    * to ulike beløp i samme valuta (to utbetalinger, eller et tidligere utbytte
      nevnt ved siden av det nye),
    * to ulike fremmede valutaer,
    * en nektende formulering rett foran («has not approved a dividend of …»),
    * en melding som selv nevner et ekstraordinært, særskilt eller
      engangsutbytte. Den kan handle om flere utbetalinger, og et beløp kan
      tilhøre en annen enn den ex-datoen står for. Frontlines melding om et
      «special one-time dividend of $0.80» nevner «the previously declared
      dividend of $2.61 per share» (682180). Engangsutbytter har egne regler.
    """
    if not tekst or _har_ekstraordinaer(tekst):
        return None
    per_valuta = {}
    for rx in (_PROSA_VEDTATT_RE, _PROSA_PER_AKSJE_RE):
        for m in rx.finditer(tekst):
            if _NEKTET_RE.search(tekst[max(0, m.start() - 60):m.start()]):
                continue
            kode = m.group(1).upper()
            valuta = "USD" if kode in ("US$", "$") else kode
            belop = round(_tall(m.group(2)), 6)
            if belop > 0:
                per_valuta.setdefault(valuta, set()).add(belop)
    if not per_valuta or any(len(b) > 1 for b in per_valuta.values()):
        return None
    utenlandske = [v for v in per_valuta if v != "NOK"]
    if len(utenlandske) > 1:
        return None
    nok = next(iter(per_valuta["NOK"])) if "NOK" in per_valuta else None
    ut = next(iter(per_valuta[utenlandske[0]])) if utenlandske else None
    if nok is not None:
        return {"belop": nok, "valuta": "NOK",
                "belop_utland": ut, "valuta_utland": utenlandske[0] if utenlandske else None}
    return {"belop": ut, "valuta": utenlandske[0], "belop_utland": None, "valuta_utland": None}


# Hvor langt tilbake en melding kan ligge og fortsatt gjelde et kommende
# utbytte. EQNRs melding kom 22. juli for en ex-dato 13. november.
NEWSWEB_EX_DAGER = 270
MAKS_EX_MELDINGER = 3


def _dato_fra_treff(m):
    """ISO-dato fra et datotreff, eller None om måneden ikke er en måned.

    Navnet må være et *prefiks* av et månedsnavn: det tar «Apr» og «Sept.»,
    men avviser «Aprilis». Avkorting til tre bokstaver gjorde det ikke.
    """
    if m.group("d3"):
        dag, nr, ar = m.group("d3"), int(m.group("m3")), m.group("a3")
        if len(ar) == 2:
            ar = "20" + ar
    else:
        dag = m.group("d1") or m.group("d2")
        mnd = (m.group("m1") or m.group("m2") or "").lower().rstrip(".")
        ar = m.group("a1") or m.group("a2")
        nr = next((i for i, navn in enumerate(_MND_NAVN, 1)
                   if len(mnd) >= 3 and navn.startswith(mnd)), None)
    if not nr:
        return None
    try:
        return datetime.date(int(ar), nr, int(dag)).isoformat()
    except ValueError:
        return None


def _parse_ex_dato(tekst):
    """(ex_dato, betaling_dato) for Oslo Børs fra en utbyttemelding.

    En merkelapp som nevner en annen børs forkastes; en som nevner Oslo
    foretrekkes foran en umerket. Rekkefølgen i meldingen avgjør ikke —
    Equinor kunne like gjerne ha listet New York først.
    """
    kandidater = []
    for m in _EX_DATO_RE.finditer(tekst):
        d = _dato_fra_treff(m)
        if not d:
            continue
        merke = (m.group("merkelapp") or "").lower()
        oslo = "oslo" in merke or "ose" in merke
        # En felles dato for flere børser gjelder også Oslo — CMBTO skriver
        # «Ex-date on Euronext Belgium and Euronext Oslo Børs». Bare en
        # merkelapp som nevner en annen børs *og ikke Oslo* forkastes.
        if not oslo and any(b in merke for b in _ANDRE_BORSER):
            continue
        kandidater.append((0 if oslo else 1, d))
    if not kandidater:
        return None, None
    ex = sorted(kandidater)[0][1]
    # Samme regel for betalingsdatoen. CMB.TECH oppgir 22. oktober for
    # Belgia og NYSE og 27. oktober for Oslo, i den rekkefølgen, og vi
    # viste den første.
    betalinger = []
    for m in _BETALINGSDATO_RE.finditer(tekst):
        d = _dato_fra_treff(m)
        # En betalingsdato før ex-datoen hører til noe annet i meldingen.
        if not d or d < ex:
            continue
        merke = (m.group("merkelapp") or "").lower()
        oslo = "oslo" in merke or "ose" in merke
        if not oslo and any(b in merke for b in _ANDRE_BORSER):
            continue
        betalinger.append((0 if oslo else 1, d))
    bet = sorted(betalinger)[0][1] if betalinger else None
    vps = {_dato_fra_treff(m) for r in _VPS_BETALING_RE for m in r.finditer(tekst)} - {None}
    if len(vps) == 1:
        d = vps.pop()
        fra = datetime.date.fromisoformat(bet or ex)
        if 0 <= (datetime.date.fromisoformat(d) - fra).days <= _VPS_MAKS_DAGER:
            bet = d
    return ex, bet


def _parse_utbetalinger(tekst):
    """Alle utbetalingene i en utbyttemelding, én dict per ex-dato.

    En melding kan dekke flere utbetalinger. Telenor meldte 5,00 i mai og
    4,70 med ex-dato 15. oktober i samme melding; Public Property Invest fire
    kvartalsvise. `_parse_ex_dato()` leste bare den første, og da den var
    passert ga hentingen ingen ex-dato i det hele tatt — PUBLI viste «—» tre
    dager før neste ex-dato (tallkontrollen 26.09.2026).

    Hver blokk får også generalforsamlingsdatoen («Date of approval») og om
    meldingen tar forbehold om godkjenning. Om forbeholdet fortsatt gjelder,
    avgjør kallstedet — det avhenger av dagens dato.
    """
    blokker = [b for b in _UTBETALING_GRENSE.split(tekst) if b.strip()]
    if len(blokker) < 2:
        blokker = [tekst]
    forbehold_i_teksten = bool(_FORBEHOLD_RE.search(tekst))
    v = _SPLITT_VALUTA.search(tekst)
    valuta_i_teksten = v.group(1).upper() if v else None
    # Beløp i løpende tekst gjelder bare en melding med én utbetaling: da hører
    # det til den ene ex-datoen. Med flere blokker kan det ikke knyttes til noen.
    prosa = _prosa_belop(tekst) if len(blokker) == 1 else None
    ut = []
    sett = set()
    for blokk in blokker:
        ex, bet = _parse_ex_dato(blokk)
        if not ex or ex in sett:
            continue
        sett.add(ex)
        g = _GODKJENNING_RE.search(blokk) or (
            _GODKJENNING_RE.search(tekst) if len(blokker) == 1 else None)
        # Beløpet hører til blokken, valutaen kan stå én gang for hele
        # meldingen. Uten oppgitt valuta vet vi ikke hva tallet er i.
        b = _BLOKK_BELOP_RE.search(blokk)
        belop = _tall(b.group(2)) if b else None
        # «Dividend amount: $0.80 per share» — Frontline skriver dollartegnet.
        kode = (b.group(1) or "").upper() if b else ""
        valuta = (("USD" if kode in ("$", "US$") else kode) or valuta_i_teksten) if b else None
        belop_utland = valuta_utland = None
        # Står bare totalen på linjen, kan beløpet per aksje stå i parentes etter
        # den (ENH 685738). Kronebeløpet brukes ikke når meldingen kaller det et
        # anslag; det gjelder hele meldingen, ikke bare blokken.
        par = None if b else _parentes_belop(blokk, kroner_anslag=bool(_NOK_ANSLAG_RE.search(tekst)))
        if par:
            belop, valuta = par["belop"], par["valuta"]
            belop_utland, valuta_utland = par["belop_utland"], par["valuta_utland"]
        # Finnes ingen «Dividend amount»-linje, leses beløpet i teksten (BW LPG).
        # En linje uten valuta (DNB) går ikke den veien: den har et beløp vi ikke
        # kan sette en valuta på, og teksten kan gjelde noe annet.
        if not b and prosa:
            belop, valuta = prosa["belop"], prosa["valuta"]
            belop_utland, valuta_utland = prosa["belop_utland"], prosa["valuta_utland"]
        ut.append({
            "ex_dato": ex,
            "betaling_dato": bet,
            "godkjenning_dato": _dato_fra_treff(g) if g else None,
            "forbehold": forbehold_i_teksten,
            "belop": belop if belop and belop > 0 and valuta else None,
            "valuta": valuta if belop else None,
            # Det andre beløpet i en melding som oppgir både kroner og selskapets
            # valuta (BW LPG: USD 1,30 og NOK 12,7189 for aksjer i VPS).
            "belop_utland": belop_utland,
            "valuta_utland": valuta_utland,
        })
    return sorted(ut, key=lambda u: u["ex_dato"])


# En pressemelding som kunngjør utbyttet uten etiketter. Stolt-Nielsen skriver
# «approved an interim dividend payment of $1.00 per Common Share, payable on
# December 3, 2026 … The shares will trade ex-dividend on and after November
# 24, 2026» (687021), og ingen melding med «Ex-date:» kommer før ex-dagen.
_PROSA_EX_RE = re.compile(
    r"\btrade\s+ex[\s-]dividend\s+(?:on\s+and\s+after|as\s+from|from|on)\s+" + _DATO_ENTEN, re.I)
_PROSA_BETALING_RE = re.compile(r"\bpayable\s+(?:on\s+)?" + _DATO_ENTEN, re.I)
# «… will be voted on at the Company's Annual General Meeting of Shareholders
# scheduled for April 16, 2026» (667000).
_PROSA_GODKJENNING_RE = re.compile(
    r"\bgeneral\s+meeting\b[^.]{0,60}?\b(?:scheduled\s+for|to\s+be\s+held\s+on|on)\s+" + _DATO_ENTEN,
    re.I)
# Bare et vedtatt utbytte gir beløp, som i _prosa_belop(). «Recommended» er et
# forslag og leses ikke.
_PROSA_SNI_BELOP_RE = re.compile(
    r"\b(?:approved|declared)\s+(?:an?\s+)?(?:(?:cash|quarterly|interim|final|ordinary)\s+)*"
    r"dividend(?:\s+payment)?\s+of\s+" + _PROSA_VALUTA + r"\s*" + _PROSA_TALL
    + r"\s+per\s+(?:common\s+)?share\b", re.I)


def _parse_prosa_utbetaling(tekst):
    """Én utbetaling fra en pressemelding uten etiketter, som liste, eller [].

    Samme form som _parse_utbetalinger(). Brukes bare når meldingen ikke har
    en «Ex-date:»-linje, og bare når teksten har nøyaktig én ex-dato i
    løpende tekst. En melding som nevner et ekstraordinært utbytte gir intet
    beløp (se _prosa_belop()). Dollar regnes aldri om.
    """
    if not tekst:
        return []
    ex_treff = {_dato_fra_treff(m) for m in _PROSA_EX_RE.finditer(tekst)} - {None}
    if len(ex_treff) != 1:
        return []
    ex = next(iter(ex_treff))
    bet = next((d for d in (_dato_fra_treff(m) for m in _PROSA_BETALING_RE.finditer(tekst))
                if d and d >= ex), None)
    g = _PROSA_GODKJENNING_RE.search(tekst)
    belop = valuta = None
    if not _har_ekstraordinaer(tekst):
        b = {(("USD" if m.group(1).upper() in ("US$", "$") else m.group(1).upper()),
              round(_tall(m.group(2)), 6))
             for m in _PROSA_SNI_BELOP_RE.finditer(tekst)
             if not _NEKTET_RE.search(tekst[max(0, m.start() - 60):m.start()])}
        if len(b) == 1:
            valuta, belop = next(iter(b))
    return [{
        "ex_dato": ex,
        "betaling_dato": bet,
        "godkjenning_dato": _dato_fra_treff(g) if g else None,
        "forbehold": bool(_FORBEHOLD_RE.search(tekst)),
        "belop": belop if belop and belop > 0 else None,
        "valuta": valuta if belop and belop > 0 else None,
        "belop_utland": None,
        "valuta_utland": None,
    }]


def neste_utbetaling(tekst, i_dag, utbetalinger=None):
    """Første utbetaling med ex-dato i dag eller senere, eller None.

    `ex_forbehold` er generalforsamlingsdatoen når utbyttet ennå ikke er
    vedtatt: meldingen tar forbehold og godkjenningen er ikke passert. En
    godkjenningsdato som er passert, betyr vedtatt — Telenors andre del ble
    godkjent 19. mai selv om meldingen het «proposed».

    `utbetalinger` er meldingens utbetalinger når kallstedet alt har lest dem
    (hent_newsweb_ex_dato() med en pressemelding uten etiketter).
    """
    i_dag_iso = i_dag.isoformat()
    if utbetalinger is None:
        utbetalinger = _parse_utbetalinger(tekst)
    for u in utbetalinger:
        if u["ex_dato"] < i_dag_iso:
            continue
        g = u["godkjenning_dato"]
        uvedtatt = u["forbehold"] and (g is None or g >= i_dag_iso)
        return {"ex_dato": u["ex_dato"], "betaling_dato": u["betaling_dato"],
                "ex_forbehold": (g or "ukjent") if uvedtatt else None,
                "belop": u.get("belop"), "valuta": u.get("valuta"),
                "belop_utland": u.get("belop_utland"), "valuta_utland": u.get("valuta_utland")}
    return None


def bruk_newsweb_belop(aksje, nw):
    """Lar selskapets egen melding avgjøre beløpet for neste utbetaling.

    DNB-kalenderen skiller ikke alltid valutaene. 15.11.2026 sto DOF der med
    «0,40 NOK» og ENH med «0,03 NOK», mens meldingene til Oslo Børs sier
    USD 0,40 og USD 0,0342 (NOK 0,32). DNB-steget tok beløpet som kroner,
    ganget det med frekvensen og ga DOF 1,26 % yield mot rundt 11 % betalt,
    og kalenderen viste «0,40 kr». NewsWeb-steget leste USD riktig, men
    overskrev bare når meldingen oppga kroner, så DNB-tallet ble stående.

    Regelen: oppgir meldingen beløpet i kroner, brukes det. Finnes det en
    melding for samme ex-dato uten kronebeløp, er DNBs beløp ikke bekreftet,
    og det fjernes sammen med årsraten DNB-steget satte. Gir True når
    DNB-beløpet ble tatt bort.
    """
    if not nw:
        return False
    # Utbyttekalenderen viser et beløp i en annen valuta som det er, «0,40 USD»,
    # aldri omregnet. Det lagres for seg, så ingen kroneregning kan bruke det.
    # Oppgir meldingen både kroner og selskapets valuta (BW LPG: USD 1,30 og
    # NOK 12,7189 for aksjer i VPS), står kronebeløpet som `annonsert_utbytte`
    # under, og selskapets beløp her.
    if nw.get("belop") and nw.get("valuta") and nw.get("valuta") != "NOK":
        aksje["annonsert_utland"] = {"belop": nw["belop"], "valuta": nw["valuta"], "ex": nw["ex_dato"]}
    elif nw.get("belop_utland") and nw.get("valuta_utland"):
        aksje["annonsert_utland"] = {"belop": nw["belop_utland"], "valuta": nw["valuta_utland"],
                                     "ex": nw["ex_dato"]}
    else:
        aksje.pop("annonsert_utland", None)
    if nw.get("belop") and nw.get("valuta") == "NOK":
        aksje["annonsert_utbytte"] = nw["belop"]
        aksje["annonsert_ex"] = nw["ex_dato"]
        return False
    if aksje.get("annonsert_utbytte") and aksje.get("annonsert_ex") == nw.get("ex_dato"):
        aksje.pop("annonsert_utbytte", None)
        aksje.pop("annonsert_ex", None)
        for_dnb = aksje.get("_for_dnb")
        if for_dnb:
            aksje["utbytte_per_aksje"] = for_dnb["utbytte_per_aksje"]
            aksje["utbytte_yield"] = for_dnb["utbytte_yield"]
            # Står forslaget under også, skal ikke DNB-tallene legges tilbake to ganger.
            aksje.pop("_for_dnb", None)
        return True
    return False


# Meldingen som kunngjør utbyttet og dens datoer. De fleste kaller den «Key
# information relating to the cash dividend». BW Offshore kaller sin «Dividend
# information» (687343, 25.11.2026), og den ble aldri lest: aksjesiden hadde
# verken ex-dato 30. november eller beløpet, selv om parseren leser meldingen.
#
# Stolt-Nielsen kunngjør i en pressemelding fra styret, «Stolt-Nielsen Limited
# Board Declares Interim Dividend of $1.00 per Common Share» (687021) og «Board
# Recommends Final Dividend for 2025» (667000), med ex-datoen i løpende tekst.
# Ex-dagsmeldingen kom først på selve dagen, og siden viste aldri ex-datoen
# (/status 04.12.2026). Capital Tankers' «Board of Directors declares dividend»
# har samme form i tittelen.
_EX_DATO_MELDING_RE = re.compile(
    r"key information|dividend information"
    r"|\bboard\b[^:]{0,40}\b(?:declares|recommends)\b[^:]{0,30}\bdividend", re.I)


def hent_newsweb_ex_dato(ticker, i_dag=None):
    """Neste ex-dato (og betalingsdato) for Oslo Børs, eller None.

    Går gjennom de nyeste utbyttemeldingene og stopper ved den første der alle
    ex-datoene er passert. Meldingene er nyest først, så alt eldre gjelder
    eldre utbytter. Feil svelges: en aksje skal aldri feile på dette.

    Den nærmeste kommende ex-datoen vinner, ikke den nyeste meldingen.
    Equinor melder utbyttet to kvartaler fram: 28.10.2026 kom meldingen om
    tredje kvartal (ex 15. februar 2027), mens andre kvartal fra 22. juli
    (ex 13. november 2026) ennå ikke var gått ex. Siden viste februar, og den
    som kjøpte etter 12. november i tro om at utbyttet fulgte med, ville
    ikke fått det.
    """
    i_dag = i_dag or datetime.date.today()
    grense = (i_dag - datetime.timedelta(days=NEWSWEB_EX_DAGER)).isoformat()
    beste = None
    try:
        sett = 0
        for msg in _newsweb_meldinger(ticker):
            tittel = (msg.get("title") or "").lower()
            # «distribution»: ENH erklærer utdelingene sine som tilbakebetaling
            # av innbetalt kapital, og titlene sier aldri «dividend».
            if not ("dividend" in tittel or "distribution" in tittel) or not _EX_DATO_MELDING_RE.search(tittel):
                continue
            if (msg.get("publishedTime") or "")[:10] < grense or sett >= MAKS_EX_MELDINGER:
                break
            sett += 1
            # Delt mellomlager med hent_kapitaltilbake(), som leser den samme
            # nyeste meldingen.
            tekst = _newsweb_tekst(msg.get("messageId"))
            # Uten «Ex-date:»-linje leses datoen i løpende tekst (Stolt-Nielsen).
            utbetalinger = _parse_utbetalinger(tekst) or _parse_prosa_utbetaling(tekst)
            if not utbetalinger:
                continue
            # Meldingen har datoer. Er alle passert, gjelder eldre meldinger
            # eldre utbytter, og vi stopper.
            neste = neste_utbetaling(tekst, i_dag, utbetalinger)
            if neste is None:
                break
            if beste is None or neste["ex_dato"] < beste["ex_dato"]:
                beste = neste
    except Exception as e:
        print(f"    Advarsel NewsWeb ex-dato [{ticker}]: {e}")
        return None
    return beste


# ── UTBETALINGER YAHOO MANGLER ────────────────────────────────────────────────
#
# Yahoos utbytteserie mangler av og til en utbetaling selskapet har meldt til
# Oslo Børs. Solstad Offshore gikk ex 10. mars 2026 med 0,48320 kr per aksje
# (melding 667879), og serien hoppet rett fra november til mai. Kvartalsbetaleren
# fikk tre utbetalinger i vinduet, «betalt siste 12 mnd» ble 2,89 kr mot 3,37,
# og regelen om betalt som årsrate kunne ikke slå inn, for den krever fire.
#
# Målt 13.10.2026 mot alle 154: 363 ex-datoer fra NewsWeb siste 12 måneder,
# 358 av dem med en utbetaling hos Yahoo innen ti dager. Resten er tre
# utbetalinger: SOFF 10.03.2026 og Wilh. Wilhelmsens tilleggsutbytte på 8,00 kr
# 12.11.2025 (WWI og WWIB). Hullet er sjeldent, men det flytter alle tallene
# som bygger på serien: betalt, snitt, historikk, måneder og frekvens.
#
# **Kilden er meldingen som sier at aksjen går ex i dag**, ikke «Key
# information». Den kommer på selve ex-dagen, så den er bekreftelsen på at
# utbetalingen skjedde, og publiseringsdatoen er ex-datoen. Beløpet brukes bare
# når det står i kroner («Dividend amount in NOK: 0.48320», «ex dividend NOK
# 8.00»). Et dollarbeløp regnes ikke om: Yahoo har kronene, og en gjettet kurs
# ville gitt et tall som ser målt ut uten å være det.
#
# Fire vakter gjør at dette ikke kan finne opp et utbytte:
#   * Serien må ha en utbetaling det siste året. Et hull fylles, en serie
#     skapes ikke — en tom serie kan være feil ticker (DOF), og det skal
#     vedvarende_hentefeil si fra om, ikke vi skjule.
#   * Beløpet må ligge innenfor en femdel og fem ganger medianen av Yahoos
#     utbetalinger de siste to årene, og under to ganger kursen.
#   * Meldingen må være entydig: ett kronebeløp, og en ex-dato som er
#     publiseringsdagen (± tre dager). Kommer en utbyttemelding med «correct»,
#     «korrig» eller «clarification» i tittelen innen 30 dager, brukes ingen av
#     dem (Grong 2026: 10,50 i meldingen, 11 i rettelsen dagen etter).
#   * Ingen aksjesplitt etter ex-datoen. Yahoo justerer bakover, meldingen
#     ikke: Dellia meldte 4,60 kr, Yahoo har 0,575 etter splitten 1:8.
#
# Bare meldinger uten en Yahoo-utbetaling innen ti dager åpnes, så dette koster
# rundt fem meldinger per kjøring. Lista hentes uansett for rapportdatoen.
# Feiler NewsWeb, brukes Yahoos serie som den er.

# Det som er lagt til før, følger med til neste kjøring (FORRIGE_SUPPLERT).
# Lista per utsteder er begrenset i antall meldinger, ikke i tid: for Wilh.
# Wilhelmsen nådde den 28.11.2025 tilbake, så tillegget 12.11.2025 forsvant fra
# serien i en kjøring etter at det hadde stått der i et år, og 2025 viste 12 kr
# mot 20. En utbetaling som er tapt slik, registreres for hånd i tickers.json
# (`utbetalinger_fra_melding`) og går gjennom de samme vaktene.
SUPPLER_DAGER = 365
SUPPLER_TOLERANSE_DAGER = 10
SUPPLER_MAKS_FAKTOR = 5

# «eks utbytte» og «Eks. utbytte» er norsk skrivemåte (Skue og Voss Veksel- og
# Landmandsbank 2023); uten den ble hullene deres aldri fylt.
_EX_I_DAG_TITTEL = re.compile(
    r"\be(?:x|ks)[\s.-]*(?:dividend|distribution|utbytte)\b|\bquoted\s+ex[\s-]*dividend\b", re.I)
_I_DAG_RE = re.compile(r"\btoday\b|\bi\s+dag\b", re.I)
_RETTELSE_RE = re.compile(r"correct|korrig|rettelse|clarification", re.I)
# NorAm Drilling kunngjør den månedlige utdelingen i «Monthly rig update and key
# information for November 2026» (686141): beløp, ex-dato og betalingsdato står i
# en blokk «Key information», åtte dager før ex-dagen. Tittelen har verken
# «dividend» eller «distribution», så bare ex-dagsmeldingen («Ex cash
# distribution USD 0.045 today») ble lest, og siden hadde ingen kunngjort ex-dato
# for NorAm før dagen selv (24.11.2026). De eldre månedsmeldingene hadde
# «relating to the cash distribution» i tittelen og ble lest.
_UTBYTTE_TITTEL_RE = re.compile(
    r"dividend|distribution|utbytte|utdeling"
    r"|monthly\s+rig\s+update\s+and\s+key\s+information", re.I)
# «Ex. Date: 10 March 2026» — punktumet gjør at _EX_DATO_RE ikke treffer.
# Kolonet må følge rett etter, så «Ex-date New York Stock Exchange:» aldri gjør det.
_EX_PUNKT_DATO_RE = re.compile(
    r"\bex\.?[\s-]?date\s*:\s*" + _DATO_PREFIKS + _DATO_ENTEN, re.I)
_NOK_I_NOK_RE = re.compile(
    r"amount\s+in\s+NOK\s*:\s*(?:NOK\s*)?(\d+(?:[.,]\d+)?)", re.I)
# Samme vakt mot størrelsesmarkør som _BLOKK_BELOP_RE: «NOK 10.2 billion» er
# ikke et beløp per aksje. «Kr 10,50» er Voss Veksel- og Landmandsbank sin
# skrivemåte (2023).
_NOK_BELOP_RE = re.compile(
    r"\b(?:NOK|kr\.?)\s*(\d+(?:[.,]\d+)?)(?![\d.,]*\s*(?:m\b|mn\b|mill|bn\b|billion|mrd))", re.I)


def _oslo_dato(publisert):
    """Datoen i Oslo for et NewsWeb-tidsstempel («2026-03-10T06:00:13.806Z»)."""
    if not publisert:
        return None
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.fromisoformat(publisert.replace("Z", "+00:00"))
        return t.astimezone(ZoneInfo("Europe/Oslo")).date()
    except Exception:
        try:
            return datetime.date.fromisoformat(publisert[:10])
        except ValueError:
            return None


def _parse_ex_melding(tittel, tekst, publisert):
    """{"ex_dato", "belop"} fra en melding om at aksjen går ex i dag, eller None.

    `belop` er i kroner. Meldinger uten et entydig kronebeløp gir None.
    """
    if not _EX_I_DAG_TITTEL.search(tittel or ""):
        return None
    pub = _oslo_dato(publisert)
    if not pub:
        return None
    hele = f"{tittel}\n{tekst or ''}"
    m = _EX_PUNKT_DATO_RE.search(hele)
    d = _dato_fra_treff(m) if m else None
    if d:
        ex = datetime.date.fromisoformat(d)
    elif _I_DAG_RE.search(hele):
        ex = pub
    else:
        return None
    if abs((ex - pub).days) > 3:
        return None
    n = _NOK_I_NOK_RE.search(hele)
    if n:
        belop = _tall(n.group(1))
    else:
        verdier = {_tall(v) for v in _NOK_BELOP_RE.findall(hele)}
        if len(verdier) != 1:
            return None
        belop = verdier.pop()
    if not belop or belop <= 0:
        return None
    return {"ex_dato": ex.isoformat(), "belop": belop}


# Hele år uten utbetaling mellom to år med utbetaling (2026-10-19). Yahoo
# mangler Sparebanken Østs 3,80 kr fra 24.03.2023 (NewsWeb 586067), og
# 5-årssnittet regnet 2023 som 0. Lista per utsteder rekker bare om lag 16
# måneder tilbake, men et oppslag med fromDate/toDate når lenger. Bare disse
# årene slås opp, så det koster ett listekall per hull.
HULL_AR_BAKOVER = 5


def hullaar(kjente_datoer, i_dag, ar_bakover=HULL_AR_BAKOVER):
    """Hele år de siste `ar_bakover` årene uten utbetaling, med utbetaling før og etter."""
    ar_med = {d.year for d in kjente_datoer}
    if not ar_med:
        return []
    return [y for y in range(i_dag.year - ar_bakover, i_dag.year)
            if y not in ar_med and min(ar_med) < y < max(ar_med)]


FORRIGE_SUPPLERT = {}   # ticker → utbytte_supplert fra forrige kjøring, settes i main()

_NEWSWEB_PERIODE = {}   # (utsteder, fra, til) → meldinger, én gang per kjøring


def _newsweb_meldinger_periode(ticker, fra, til):
    """Meldingene til én utsteder mellom to datoer, også eldre enn lista når."""
    global _NEWSWEB_API
    if _NEWSWEB_API is None:
        _NEWSWEB_API = _newsweb_api_base()
    utsteder = _newsweb_utsteder(ticker)
    nokkel = (utsteder, fra.isoformat(), til.isoformat())
    if nokkel not in _NEWSWEB_PERIODE:
        resp = _newsweb_post(
            f"{_NEWSWEB_API}/v1/newsreader/list"
            f"?issuer={urllib.parse.quote(utsteder, safe='')}"
            f"&fromDate={fra.isoformat()}&toDate={til.isoformat()}"
        )
        meldinger = resp.get("data", {}).get("messages", []) or []
        _NEWSWEB_PERIODE[nokkel] = [
            m for m in meldinger
            if (m.get("issuerSign") or utsteder).upper() == utsteder.upper()]
    return _NEWSWEB_PERIODE[nokkel]


def melding_gjelder_annet_selskap(tittel, tekst, ticker, navn):
    """Navngir meldingen et annet selskap enn vårt, i tittelen eller «Issuer:»?

    Solstad Offshore publiserte 15.11.2024 «Solstad Maritime Holding AS: Ex
    dividend today» om datterselskapets utbytte (NewsWeb 632333).
    Hullårsoppslaget leste det som SOFFs eget, la 0,50 kr inn i serien og ga
    selskapet to hele år med utbytte, og da stoppet tregangervakten SOFFs
    årsrate: 4,66 % ble 0,71 % (20.10.2026). Et navn som er prefiks av det
    andre teller som samme selskap, så «Wilh. Wilhelmsen Holding ASA» passer
    for både WWI og WWIB, og tickeren alene («SNOR:») teller også.
    """
    kandidater = []
    m = re.match(r"\s*([^:]{2,80}?)\s*(?::|\s[-–]\s)", tittel or "")
    if m and not _EX_I_DAG_TITTEL.search(m.group(1)):
        kandidater.append(m.group(1))
    m = re.search(r"\bIssuer\s*:\s*(.+?)\s+(?:Ex\b|ISIN|Dividend|Date|Declared|Announced)",
                  tekst or "", re.I)
    if m:
        kandidater.append(m.group(1))
    vaar = _kort_selskapsnavn(navn or "").strip().lower()
    for k in kandidater:
        k = k.strip()
        if not vaar or k.upper() == (ticker or "").upper():
            continue
        kn = _kort_selskapsnavn(k).strip().lower()
        if kn and not (kn.startswith(vaar) or vaar.startswith(kn)):
            return True
    return False


def _ex_funn_i(meldinger, i_dag, grense, kjente_datoer, ticker="", navn=""):
    """Ex-meldingene i `meldinger` som ikke har en kjent utbetaling i nærheten."""
    ut = []
    # Grong Sparebank meldte «ex utbytte NOK 10,5» 9. april 2026 og rettet
    # det til 11 kroner dagen etter, i en ny melding. NewsWebs eget felt
    # for rettelser er 0 på begge, så tittelen er det eneste som sier ifra.
    rettelser = [_oslo_dato(m.get("publishedTime")) for m in meldinger
                 if _RETTELSE_RE.search(m.get("title") or "")
                 and _UTBYTTE_TITTEL_RE.search(m.get("title") or "")]
    for msg in meldinger:
        tittel = msg.get("title") or ""
        if not _EX_I_DAG_TITTEL.search(tittel) or _RETTELSE_RE.search(tittel):
            continue
        pub = _oslo_dato(msg.get("publishedTime"))
        if not pub or pub > i_dag:
            continue
        if pub < grense:
            break
        if any(abs((pub - d).days) <= SUPPLER_TOLERANSE_DAGER for d in kjente_datoer):
            continue
        if any(r and 0 <= (r - pub).days <= 30 for r in rettelser):
            continue
        tekst = _newsweb_tekst(msg.get("messageId"))
        if melding_gjelder_annet_selskap(tittel, tekst, ticker, navn):
            continue
        funn = _parse_ex_melding(tittel, tekst, msg.get("publishedTime"))
        if funn:
            funn["melding_id"] = str(msg.get("messageId"))
            ut.append(funn)
    return ut


def newsweb_ex_meldinger(ticker, i_dag, kjente_datoer):
    """Ex-meldinger siste SUPPLER_DAGER, og i hullår, uten en kjent utbetaling i nærheten.

    `kjente_datoer` er ex-datoene i Yahoos serie. En melding publisert innen
    SUPPLER_TOLERANSE_DAGER fra en av dem åpnes ikke. Liste av
    {"ex_dato", "belop", "melding_id"}; tom ved nettverksfeil.
    """
    grense = i_dag - datetime.timedelta(days=SUPPLER_DAGER)
    navn = TICKER_NAVN.get(ticker, "")
    try:
        ut = _ex_funn_i(_newsweb_meldinger(ticker), i_dag, grense, kjente_datoer, ticker, navn)
        for y in hullaar(kjente_datoer, i_dag):
            fra, til = datetime.date(y, 1, 1), datetime.date(y, 12, 31)
            ut += _ex_funn_i(_newsweb_meldinger_periode(ticker, fra, til),
                             i_dag, fra, kjente_datoer, ticker, navn)
    except Exception as e:
        print(f"    Advarsel NewsWeb ex-meldinger [{ticker}]: {e}")
        return []
    return ut


def suppler_utbytteserie(dividends, funn, pris, i_dag, splitter=()):
    """(serie, lagt_til): Yahoos serie med utbetalingene fra `funn` som mangler.

    Vaktene står i kommentaren over SUPPLER_DAGER. `lagt_til` er listen som
    lagres i `utbytte_supplert`, så det synes i dataene hvor et tall kom fra.

    `splitter` er datoene for aksjesplitter. Yahoo justerer utbyttene bakover
    for en splitt, meldingen oppgir beløpet slik det var. Dellia meldte 4,60
    kr i mars 2026, og Yahoo har 0,575 etter splitten 1:8. En utbetaling før
    en splitt legges derfor aldri til; medianvakten alene tar bare de store.
    """
    import statistics
    import pandas as pd
    if dividends is None or dividends.empty or not funn:
        return dividends, []
    kjente = [(d.date() if hasattr(d, "date") else d, float(v))
              for d, v in zip(dividends.index, dividends.values)]
    siste_ar = [d for d, v in kjente if v > 0 and (i_dag - d).days <= 365]
    to_ar = [v for d, v in kjente if v > 0 and (i_dag - d).days <= 730]
    if not siste_ar or not to_ar:
        return dividends, []
    median = statistics.median(to_ar)
    nye = []
    for f in sorted(funn, key=lambda x: x["ex_dato"]):
        ex = datetime.date.fromisoformat(f["ex_dato"])
        if ex > i_dag or any(s >= ex for s in splitter):
            continue
        datoer = [d for d, _ in kjente] + [datetime.date.fromisoformat(n["ex_dato"]) for n in nye]
        if any(abs((ex - d).days) <= SUPPLER_TOLERANSE_DAGER for d in datoer):
            continue
        b = f["belop"]
        if not (median / SUPPLER_MAKS_FAKTOR <= b <= median * SUPPLER_MAKS_FAKTOR):
            continue
        if pris > 0 and b > 2 * pris:
            continue
        nye.append({"ex_dato": f["ex_dato"], "belop": round(b, 4),
                    "melding_id": f.get("melding_id")})
    if not nye:
        return dividends, []
    tz = dividends.index.tz
    indeks = pd.DatetimeIndex([pd.Timestamp(n["ex_dato"]) for n in nye])
    if tz is not None:
        indeks = indeks.tz_localize(tz)
    tillegg = pd.Series([n["belop"] for n in nye], index=indeks, dtype="float64")
    return pd.concat([dividends, tillegg]).sort_index(), nye


# ── KRONEBELØPET SELSKAPET SELV FASTSETTER (2026-10-22) ──────────────────────
#
# Equinor vedtar utbyttet i dollar og fastsetter kronebeløpet etter
# registreringsdatoen, fra snittet av Norges Banks dollarkurs i sju børsdager.
# Kronebeløpet kommer i en egen melding om lag en uke etter ex-dato. Yahoo
# legger inn et foreløpig beløp på ex-dagen og oppdaterer det ikke alltid:
# tre av fire utbetalinger i 2023 sto med 8,42 kr, mens selskapet meldte 9,02,
# 9,58 og 9,41 kr. Året ble 35,13 kr mot 37,85, og 2021 og 2022 hadde to
# utbetalinger med samme feil. Det gikk inn i 5-årssnittet, veksten og
# historikktabellen på Norges mest eide aksje. Artikkelagenten fant det da den
# kontrollerte beløpene mot meldingene. Tallkontrollen kunne ikke finne det,
# for den sammenligner med Yahoos egen serie.
#
# Målt 22.10.2026 over 2021–2026 for hele katalogen: Equinor og Elopak melder
# kronebeløpet slik. Høegh Autoliners gjorde det én gang i 2024 uten et beløp
# som lar seg lese, og Bakkafrost én gang i 2021.
#
# Vaktene:
#   * Utstederen må ha en slik melding i den ferske lista. Da slås de fem siste
#     årene opp, ellers koster det ingenting.
#   * Meldingen må nevne valutakursen og ha ett entydig beløp per aksje.
#   * Den må komme innen NOK_OMREGNING_DAGER etter ex-datoen, og bare én
#     Yahoo-utbetaling kan ligge i det vinduet.
#   * Avviket må være under NOK_OMREGNING_MAKS_AVVIK. Et større avvik er
#     heller en annen utbetaling enn et foreløpig beløp.

NOK_OMREGNING_AR_BAKOVER = 5
NOK_OMREGNING_DAGER = 30
NOK_OMREGNING_MIN_AVVIK = 0.005
NOK_OMREGNING_MAKS_AVVIK = 0.25

_NOK_OMREGNING_TITTEL = re.compile(
    r"\b(?:announcement|annonsering|information\s+about|payment)\b.*"
    r"\b(?:dividend|utbytte|kontantutbytte)\b.*\bNOK\b", re.I)
_VALUTAKURS_RE = re.compile(
    r"fixing\s+rate|exchange\s+rate|currency\s+rate|valutakurs|"
    r"\b(?:USD|EUR|DKK|SEK|GBP)\s*/?\s*NOK\b|\bNOK\s*/\s*(?:USD|EUR|DKK|SEK|GBP)\b", re.I)
# «… is consequently NOK 9.0159 per share», og før 2022 uten «per share»
# («Second quarter 2021 dividend per share is consequently NOK 1.5572.»).
_NOK_FASTSATT_RE = re.compile(
    r"\b(?:accordingly|consequently|will\s+be|følgelig|dermed)\s+"
    r"(?:NOK\s*(\d+[.,]\d+)|(\d+[.,]\d+)\s*NOK)(?![\d.,]*\s*(?:m\b|mn\b|mill|bn\b|billion|mrd))", re.I)


def parse_nok_omregning(tekst):
    """Kronebeløpet per aksje i en melding om omregnet utbytte, eller None.

    Meldingen må nevne valutakursen, og beløpet må stå entydig
    («… is consequently NOK 9.0159 per share»).
    """
    if not tekst or not _VALUTAKURS_RE.search(tekst):
        return None
    belop = {_tall(a or b) for a, b in _NOK_FASTSATT_RE.findall(tekst)}
    if len(belop) != 1:
        return None
    b = belop.pop()
    return b if b > 0 else None


def nok_omregninger(ticker, i_dag, ar_bakover=NOK_OMREGNING_AR_BAKOVER):
    """Kronebeløpene utstederen selv har meldt de siste årene.

    Liste av {"publisert", "belop", "melding_id"}. Tom når utstederen ikke
    melder kronebeløpet slik, eller når NewsWeb ikke svarer.
    """
    try:
        if not any(_NOK_OMREGNING_TITTEL.search(m.get("title") or "")
                   for m in _newsweb_meldinger(ticker)):
            return []
        ut, sett = [], set()
        for y in range(i_dag.year - ar_bakover, i_dag.year + 1):
            meldinger = _newsweb_meldinger_periode(
                ticker, datetime.date(y, 1, 1), datetime.date(y, 12, 31))
            for msg in meldinger:
                tittel = msg.get("title") or ""
                if not _NOK_OMREGNING_TITTEL.search(tittel) or _RETTELSE_RE.search(tittel):
                    continue
                pub = _oslo_dato(msg.get("publishedTime"))
                # Samme melding på norsk og engelsk samme dag: én er nok.
                if not pub or pub > i_dag or pub in sett:
                    continue
                belop = parse_nok_omregning(_newsweb_tekst(msg.get("messageId")))
                if belop:
                    sett.add(pub)
                    ut.append({"publisert": pub.isoformat(), "belop": belop,
                               "melding_id": str(msg.get("messageId"))})
        return sorted(ut, key=lambda x: x["publisert"])
    except Exception as e:
        print(f"    Advarsel NewsWeb kronebeløp [{ticker}]: {e}")
        return []


def korriger_med_nok_omregning(dividends, omregninger):
    """(serie, korrigert): Yahoos beløp byttet ut med kronebeløpet selskapet meldte.

    Hver melding knyttes til Yahoo-utbetalingen med ex-dato inntil
    NOK_OMREGNING_DAGER før publiseringen. Ligger det mer enn én der, er det
    uklart hvilken meldingen gjelder, og ingenting endres. `korrigert` lagres i
    `utbytte_korrigert`, så det synes i dataene hvor et tall kom fra.
    """
    if dividends is None or dividends.empty or not omregninger:
        return dividends, []
    serie = dividends.copy()
    datoer = [d.date() if hasattr(d, "date") else d for d in serie.index]
    korrigert = []
    for o in omregninger:
        pub = datetime.date.fromisoformat(o["publisert"])
        i_vindu = [i for i, d in enumerate(datoer)
                   if 0 <= (pub - d).days <= NOK_OMREGNING_DAGER]
        if len(i_vindu) != 1:
            continue
        i = i_vindu[0]
        yahoo = float(serie.iloc[i])
        if yahoo <= 0:
            continue
        avvik = abs(yahoo / o["belop"] - 1)
        if avvik < NOK_OMREGNING_MIN_AVVIK or avvik > NOK_OMREGNING_MAKS_AVVIK:
            continue
        serie.iloc[i] = o["belop"]
        korrigert.append({"ex_dato": datoer[i].isoformat(), "yahoo": round(yahoo, 4),
                          "belop": round(o["belop"], 4), "melding_id": o.get("melding_id")})
    return serie, korrigert


# ── DOLLARUTBYTTE, REGNET OM MED KURSEN DA DET VAR EX ─────────────────────────
#
# Mange rederier oppgir utbyttet i dollar. Yahoo viser da hele historikken
# regnet om med *dagens* kurs: 01.01.2027 var hver eneste utbetaling fra
# Frontline siden 2001 nøyaktig dollarbeløpet × 10,0373, og beløpene flyttet
# seg fra dag til dag med valutakursen. Den som fikk 0,67 dollar fra BW LPG i
# juni 2026, fikk 6,20 kr; siden sa 6,73.
#
# Kursen Yahoo bruker, står ikke noe sted, men den lar seg lese ut av serien:
# delt på den blir alle beløpene runde dollarbeløp. yahoo_dollarkurs() krever
# minst tre ulike beløp som går opp. Det er ikke nok alene: kroneutbytte som er
# justert for en emisjon, kan gå opp i en tilfeldig kurs (DNB, Melhus). Derfor
# gjelder regelen bare selskaper med "utbyttevaluta": "USD" i tickers.json, lest
# av fra selskapets egne meldinger. Beløp Yahoo alt har i kroner fra da (Aker BP, Höegh
# Autoliners), går ikke opp og står urørt.
NORGES_BANK_USD_URL = ("https://data.norges-bank.no/api/data/EXR/B.USD.NOK.SP"
                       "?startPeriod=2000-01-01&format=csv&locale=no")
NORGES_BANK_USD = None      # {"2026-12-03": 9.8615, …}, hentes én gang per kjøring
DOLLARKURS_SPENN = 0.04     # så langt fra Norges Banks siste kurs letes det
DOLLARKURS_PRESISJON = 3e-7  # Yahoo lagrer beløpene med sju gjeldende sifre
DOLLARKURS_MIN_BELOP = 3
DOLLARKURS_DAGER = 6 * 366   # eldre beløp er ofte justert for splitt og emisjon


def _parse_norges_bank(tekst):
    """{dato: kurs} fra Norges Banks CSV (semikolon, desimalkomma)."""
    linjer = tekst.lstrip("\ufeff").splitlines()
    if not linjer:
        return {}
    hode = [h.strip().strip('"') for h in linjer[0].split(";")]
    if "TIME_PERIOD" not in hode or "OBS_VALUE" not in hode:
        return {}
    d, v = hode.index("TIME_PERIOD"), hode.index("OBS_VALUE")
    ut = {}
    for l in linjer[1:]:
        felt = [f.strip().strip('"') for f in l.split(";")]
        try:
            ut[felt[d]] = float(felt[v].replace(",", "."))
        except (IndexError, ValueError):
            continue
    return ut


def hent_norges_bank_usd():
    """Norges Banks dollarkurser, hentet én gang. Tom når tjenesten ikke svarer."""
    global NORGES_BANK_USD
    if NORGES_BANK_USD is None:
        NORGES_BANK_USD = {}
        for forsok in range(3):
            try:
                req = urllib.request.Request(NORGES_BANK_USD_URL,
                                             headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    NORGES_BANK_USD = _parse_norges_bank(r.read().decode("utf-8"))
                if NORGES_BANK_USD:
                    break
            except Exception as e:
                print(f"  Advarsel Norges Bank (forsøk {forsok + 1}): {e}")
        if not NORGES_BANK_USD:
            print("  Norges Bank svarte ikke: dollarutbytte står med Yahoos omregning")
    return NORGES_BANK_USD


def _dollarbelop(belop, kurs):
    """Dollarbeløpet når `belop` er et rundt dollarbeløp (fire desimaler) × `kurs`."""
    usd = round(belop / kurs, 4)
    return usd if usd > 0 and abs(usd * kurs / belop - 1) < DOLLARKURS_PRESISJON else None


def yahoo_dollarkurs(belop, omtrent):
    """Kursen Yahoo har ganget dollarbeløpene med, eller None.

    Et beløp med høyst fire desimaler kan være oppgitt i kroner. Det teller
    ikke som bevis, ellers ville 1,00, 2,00 og 3,00 kr «gått opp» i kurs 10.
    """
    bevis = sorted({b for b in belop if b > 0 and abs(round(b, 4) / b - 1) > DOLLARKURS_PRESISJON})
    if len(bevis) < DOLLARKURS_MIN_BELOP or not omtrent:
        return None
    best, poeng = None, (0, 0)
    for anker in bevis[:DOLLARKURS_MIN_BELOP]:
        fra = int(anker / (omtrent * (1 + DOLLARKURS_SPENN)) * 1e4)
        til = int(anker / (omtrent * (1 - DOLLARKURS_SPENN)) * 1e4) + 1
        for n in range(max(fra, 1), til + 1):
            kurs = anker / (n / 1e4)
            usd = [u for u in (_dollarbelop(b, kurs) for b in bevis) if u]
            # Flere kurser kan gå opp i fire desimaler. Selskapene oppgir runde
            # beløp («USD 1.25»), så den riktige er den som gir færrest desimaler.
            p = (len(usd), -sum(len(f"{u:.4f}".rstrip("0").split(".")[1]) for u in usd))
            if p > poeng:
                best, poeng = kurs, p
    # Minst halvparten må gå opp: hos Equinor og Aker BP er bare et par gamle
    # beløp regnet om, og da treffer også en tilfeldig kurs tre av dem.
    return best if poeng[0] >= max(DOLLARKURS_MIN_BELOP, len(bevis) / 2) else None


def regn_om_dollarutbytte(dividends, kurser, utbyttevaluta="USD", lest=None):
    """(serie, antall): dollarutbytte med Norges Banks kurs på ex-datoen.

    `lest` er dollarbeløp lest av for hånd ({"ex_dato", "usd"}), for selskaper der
    Yahoo har kronebeløpet fra da på de fleste utbetalingene og dagens kurs på én.
    Uten kurser er serien urørt.
    """
    if utbyttevaluta != "USD" or dividends is None or dividends.empty or not kurser:
        return dividends, 0
    datoer = sorted(kurser)
    nye = dividends[dividends.index >= dividends.index[-1] - datetime.timedelta(days=DOLLARKURS_DAGER)]
    kurs = yahoo_dollarkurs([float(b) for b in nye], kurser[datoer[-1]])
    kjent = {b["ex_dato"]: b["usd"] for b in lest or [] if b.get("usd")}
    serie, antall = dividends.astype(float).copy(), 0
    for i, d in enumerate(serie.index):
        dato = (d.date() if hasattr(d, "date") else d).isoformat()
        usd = kjent.get(dato) or (kurs and _dollarbelop(float(serie.iloc[i]), kurs))
        # Norges Bank har ingen kurs i helger og på helligdager: bruk den forrige.
        plass = bisect.bisect_right(datoer, dato)
        if usd and plass:
            serie.iloc[i] = usd * kurser[datoer[plass - 1]]
            antall += 1
    return (serie, antall) if antall else (dividends, 0)


def bruk_belop_fra_melding(dividends, belop):
    """(serie, korrigert): beløp lest av for hånd fra meldingen (tickers.json)."""
    if dividends is None or dividends.empty or not belop:
        return dividends, []
    serie, korrigert = dividends.astype(float).copy(), []
    datoer = [(d.date() if hasattr(d, "date") else d).isoformat() for d in serie.index]
    for b in belop:
        if not b.get("belop") or b["ex_dato"] not in datoer:
            continue
        i = datoer.index(b["ex_dato"])
        yahoo = float(serie.iloc[i])
        if abs(yahoo / b["belop"] - 1) < NOK_OMREGNING_MIN_AVVIK:
            continue
        serie.iloc[i] = b["belop"]
        korrigert.append({"ex_dato": b["ex_dato"], "yahoo": round(yahoo, 4),
                          "belop": b["belop"], "melding_id": b.get("melding_id")})
    return serie, korrigert


# ── TILBAKEBETALING AV INNBETALT KAPITAL ──────────────────────────────────────
#
# Noen selskaper betaler ikke utbytte i skattemessig forstand, men tilbake
# innbetalt kapital. For en personlig aksjonær i Norge er det skattefritt når
# det utbetales — det reduserer inngangsverdien i stedet, og skattlegges først
# som høyere gevinst ved salg. Porteføljen trakk 37,84 % av alt, og aksjesidens
# FAQ sa «beskattes med 37,84 %» om selskaper som selv skriver det motsatte.
#
# Målt mot børsmeldingene 03.10.2026: ni utstedere har brukt formuleringen
# det siste året — ATEA, AQUA, BOR, ENH, HUNT, MORLD, PEN, SATS og STST — og
# åtte av dem i sin *nyeste* melding (HUNTs siste er et ekstraordinært
# utbytte). Funnet først for STST (24.09.2026), men den var langt fra alene.
#
# **Det er utbetalingen som klassifiseres, ikke selskapet.** BOR betalte
# ordinært utbytte i 2025 og tilbakebetaling i mars 2026; HUNT delte én
# utbetaling i 0,50 tilbakebetaling og 0,08 ordinært. Derfor leses bare den
# *nyeste* meldingen, og feltet skrives på nytt hver kjøring.

# Archer sier «in the form of return of capital … from the Company's
# Contributed Surplus account which consists of previously paid in share
# premium» (679579). «Paid-in» står ikke ved siden av «return of capital», så
# det eldre mønsteret fant den aldri (rapportbunken 22.11.2026).
_KAPITAL_RE = re.compile(
    r"(?:repayment|return)\s+of\s+(?:the\s+)?(?:company'?s\s+)?"
    r"(?:other\s+)?paid[\s-]?in\s+(?:capital|equity)"
    r"|\breturn\s+of\s+capital\b"
    r"|tilbakebetaling\s+av\s+innbetalt\s+(?:kapital|egenkapital)"
    # CMB.TECH (04.12.2026): «USD 0.43 per share as a distribution out of the
    # available share premium» (684113), «out of share premium» (675127).
    # Overkurs er innbetalt kapital. «Contributed Surplus» alene teller
    # fortsatt ikke (HSHP, NORAM): den kontoen kan ha andre kilder.
    r"|\bout\s+of\s+(?:the\s+)?(?:available\s+)?share\s+premium\b",
    re.I)
# Delen fra overkursfondet, med beløp: «USD 0.43 per share as a distribution
# out of the available share premium» (CMB.TECH 684113), «a payment of USD 0.44
# per share out of the available share premium» (Q3-rapporten 687247).
_OVERKURS_DEL_RE = re.compile(
    r"(?:NOK|USD|EUR|SEK|DKK)\s*(?P<belop>\d+(?:[.,]\d+)?)\s+per\s+(?:common\s+)?share\s+"
    r"(?:as\s+(?:a\s+)?distribution\s+)?out\s+of\s+(?:the\s+)?(?:available\s+)?share\s+premium\b",
    re.I)
# Hele utdelingen når meldingen deler den i løpende tekst: «The total
# distribution of USD 0.64 per share consists of …» (684113, 675127).
_TOTAL_UTDELING_RE = re.compile(
    r"\btotal\s+distribution\s+of\s+(?:NOK|USD|EUR|SEK|DKK)\s*(?P<belop>\d+(?:[.,]\d+)?)\s+per\s+"
    r"(?:common\s+)?share\b", re.I)
# «NOK 0.50 as repayment of paid-in capital and NOK 0.08 as ordinary dividend»
_KAPITAL_DEL_RE = re.compile(
    r"(?:NOK|USD|EUR|SEK|DKK)\s*(?P<belop>\d+(?:[.,]\d+)?)\s+(?:is\s+|will\s+be\s+)?as\s+(?:a\s+)?"
    r"(?:repayment|return)\s+of\s+(?:the\s+)?(?:company'?s\s+)?paid[\s-]?in", re.I)
_UTBYTTEBELOP_RE = re.compile(
    r"(?:dividend|distribution)\s+amount\s*:\s*(?:NOK|USD|EUR|SEK|DKK)?\s*(?P<belop>\d+(?:[.,]\d+)?)",
    re.I)
_NEKTET_RE = re.compile(r"\b(?:not|no)\b[^.\n]{0,40}$", re.I)

# Hvor gammel den nyeste utbyttemeldingen kan være og fortsatt beskrive neste
# utbetaling. Et årlig utbytte meldes én gang i året, så kortere enn det går
# ikke; lengre gjør at et selskap som har sluttet å betale beholder merket.
KAPITAL_MAKS_DAGER = 400


def _tall(s):
    return float(s.replace(",", "."))


def _parse_kapitaltilbake(tekst):
    """Andelen av utbetalingen som er tilbakebetaling av innbetalt kapital.

    Returnerer et tall i (0, 1], eller None når meldingen ikke sier det.

    * Sier meldingen det om hele utbetalingen («The distribution will
      constitute a repayment of the Company's paid-in capital»), er andelen 1.
    * Deler den utbetalingen med beløp (HUNT: «NOK 0.50 as repayment of
      paid-in capital and NOK 0.08 as ordinary dividend»), regnes andelen ut
      mot «Dividend amount». Finnes ikke totalen, gis intet svar heller enn et
      gjettet — en delt utbetaling er ikke det samme som en hel.
    * Delen fra overkursfondet teller på samme måte (CMB.TECH: «USD 0.43 per
      share as a distribution out of the available share premium», mot «The
      total distribution of USD 0.64 per share»).
    * En nektende formulering («will not constitute a repayment …») teller
      ikke. Ingen melding vi har sett gjør det, men ordet står for nær til å
      ignoreres.
    """
    if not tekst:
        return None
    treff = [m for m in _KAPITAL_RE.finditer(tekst)
             if not _NEKTET_RE.search(tekst[max(0, m.start() - 60):m.start()])]
    if not treff:
        return None
    deler = list(_KAPITAL_DEL_RE.finditer(tekst)) + list(_OVERKURS_DEL_RE.finditer(tekst))
    if deler:
        tot = _UTBYTTEBELOP_RE.search(tekst) or _TOTAL_UTDELING_RE.search(tekst)
        if not tot:
            return None
        try:
            total = _tall(tot.group("belop"))
            kapital = sum(_tall(d.group("belop")) for d in deler)
        except ValueError:
            return None
        if total <= 0 or kapital <= 0 or kapital > total * 1.001:
            return None
        return round(min(1.0, kapital / total), 4)
    return 1.0


_NEWSWEB_TEKST = {}   # messageId → ren tekst, fylt én gang per kjøring


def _newsweb_tekst(msg_id):
    """Teksten i én NewsWeb-melding, uten HTML. Hentet én gang per kjøring."""
    global _NEWSWEB_API
    if _NEWSWEB_API is None:
        _NEWSWEB_API = _newsweb_api_base()
    nokkel = str(msg_id)
    if nokkel not in _NEWSWEB_TEKST:
        full = _newsweb_get(
            f"{_NEWSWEB_API}/v1/newsreader/message"
            f"?messageId={urllib.parse.quote(nokkel, safe='')}"
        )
        body = full.get("data", {}).get("message", {}).get("body", "")
        _NEWSWEB_TEKST[nokkel] = html.unescape(re.sub(r"<[^>]+>", "\n", body)) if body else ""
    return _NEWSWEB_TEKST[nokkel]


UKJENT = object()   # Hentingen feilet — behold det vi hadde fra forrige kjøring


# «Key information relating to the cash dividend» er den vanlige tittelen.
# Pexip sendte aldri en slik: utbyttet for 2025 kom i «Information relating to
# the proposed dividend for 2025» (665466), «structured as a repayment of
# paid-in capital», og siden regnet det som skattepliktig utbytte (2026-11-21).
#
# Akastor kaller sine «Declaration of cash dividend» (686159, 680434), og hver av
# dem sier «The distribution will be classified as a repayment of paid-in
# capital». Ingen ble lest, og AKAST sto uten merket (rapportbunken 22.11.2026).
_KAPITAL_TITTEL = re.compile(
    r"key information\b.*\b(?:dividend|distribution)"
    r"|\binformation relating to the (?:proposed |cash )?(?:dividend|distribution)"
    r"|\bdeclaration of (?:(?:extraordinary|special|interim)\s+)?(?:cash\s+)?"
    r"(?:dividend|distribution)"
    r"|\bdistribution of shareholder return\b"
    # Capital Tankers (687730, 30.11.2026): «Board of Directors declares
    # dividend of NOK 3.50 per share … by way of return of paid-in capital».
    r"|\bdeclares dividend\b"
    # CMB.TECH (04.12.2026): fordelingen mellom utbytte og overkurs står bare i
    # ex-dagsmeldingen, «CMB.TECH - Ex-Distribution Date» (684113, 675127).
    # «Key information» (687248) sier ingenting om den.
    r"|\bex[\s-]distribution\s+date\b",
    re.I)


def hent_kapitaltilbake(ticker, i_dag=None):
    """Klassifiseringen i aksjens nyeste utbyttemelding.

    Returnerer ``{"andel", "melding_dato", "melding_id"}`` når meldingen sier
    at utbetalingen (helt eller delvis) er tilbakebetaling av innbetalt
    kapital, None når den ikke gjør det, og ``UKJENT`` ved nettverksfeil.

    Skillet mellom None og UKJENT er hele poenget: en feilet henting er ikke
    bevis for at utbetalingen er vanlig utbytte, og skal ikke slette et merke
    vi hadde. Samme lærdom som «a failed fetch is evidence of nothing».

    Sier den nyeste meldingen ingenting om kapital, leses de andre
    utbyttemeldingene fra samme dag før svaret blir None. Capital Tankers sendte
    «Key information» (687733) uten klassifisering og styremeldingen (687730)
    med «by way of return of paid-in capital» samme morgen. En melding fra en
    annen dag gjelder en annen utbetaling og avgjør ikke.
    """
    i_dag = i_dag or datetime.date.today()
    grense = (i_dag - datetime.timedelta(days=KAPITAL_MAKS_DAGER)).isoformat()
    uten_svar_dag = None
    try:
        for msg in _newsweb_meldinger(ticker):
            if not _KAPITAL_TITTEL.search(msg.get("title") or ""):
                continue
            dato = (msg.get("publishedTime") or "")[:10]
            if dato < grense or (uten_svar_dag and dato != uten_svar_dag):
                return None
            tekst = _newsweb_tekst(msg.get("messageId"))
            if not tekst.strip():
                continue
            andel = _parse_kapitaltilbake(tekst)
            if andel is None:
                uten_svar_dag = dato
                continue
            return {"andel": andel, "melding_dato": dato,
                    "melding_id": msg.get("messageId")}
    except Exception as e:
        print(f"    Advarsel NewsWeb kapitaltilbakebetaling [{ticker}]: {e}")
        return UKJENT
    return None


def kapital_andel(a):
    """Andelen av aksjens utbetalinger som er tilbakebetaling av kapital, 0–1.

    0 betyr «ordinært utbytte, eller vi vet ikke» — begge gir full skatt i
    beregningene, slik de alltid har gjort.
    """
    k = a.get("kapital_tilbake") if isinstance(a, dict) else None
    if not isinstance(k, dict):
        return 0.0
    try:
        andel = float(k.get("andel") or 0)
    except (TypeError, ValueError):
        return 0.0
    return andel if 0 < andel <= 1 else 0.0


# ── Selskapshendelser (tallkontrollen 2026-10-19) ───────────────────────────
# STST-siden lovet «utbyttet kommer fire ganger i året» og «jevn kontantstrøm»,
# mens styret 5. august hadde vedtatt å selge hele flåten innen 18 måneder.
# SUBC skal fusjonere med Saipem, Elmera og AKVA er kjøpt opp eller har et
# anbefalt bud, og Multiconsult går inn i Rejlers. Ingen av sidene sa noe om
# det. Teksten skrives for hånd i tickers.json fra børsmeldingen; den kan
# ikke utledes av tallene.

HENDELSE_TITTEL = {
    "oppkjop": "Selskapet er i ferd med å bli kjøpt opp",
    "fusjon": "Selskapet skal slås sammen med et annet",
    "mulig_fusjon": "Mulig sammenslåing",
    "avvikling": "Virksomheten skal avvikles",
    "bytte_av_marked": "Aksjen skal flytte til Euronext Growth",
    # Cadeler (2026-10-21): morselskapet flyttes fra Danmark til Storbritannia
    # gjennom et aksjebytte. Hjemlandet avgjør ASK, så leseren må få vite det.
    "bytte_av_hjemland": "Selskapet flytter til et annet land",
    # Trøndelag Sparebank (2026-10-26) overtar Ørland Sparebank og fortsetter
    # under eget navn. «fusjon» ville tatt bort målene og månedsoversikten,
    # som fortsatt gjelder for den som overtar.
    "fusjon_overtar": "Selskapet skal overta et annet ved fusjon",
    # Archer (21.10.2026): utdelingene settes midlertidig på pause. Typen setter
    # også årsraten til 0 til en ny utdeling er kunngjort, se bruk_utbytte_pause().
    "utbytte_pause": "Selskapet har satt utdelingene på pause",
    # Hafnia (9.12.2026): utbyttet for tredje og fjerde kvartal betales som
    # TORM-aksjer. Årsraten er da kontantene betalt siste 12 mnd, se
    # bruk_aksjeutdeling().
    "utdeling_i_aksjer": "Utbyttet betales i aksjer i et annet selskap",
}
# Ved disse sier ikke historikken noe om utbyttet framover, så sidene gir
# ingen «Passer for deg»-mål.
HENDELSE_UTEN_MAL = {"oppkjop", "fusjon", "avvikling", "utbytte_pause"}
# Kort merke i tabeller. Speiler HENDELSE_KORT i assets/ui.js.
HENDELSE_KORT = {
    "oppkjop": "oppkjøp",
    "fusjon": "fusjon",
    "mulig_fusjon": "mulig fusjon",
    "avvikling": "avvikles",
    "bytte_av_marked": "flytter til Growth",
    "bytte_av_hjemland": "bytter hjemland",
    "fusjon_overtar": "overtar ved fusjon",
    "utbytte_pause": "utdeling på pause",
    "utdeling_i_aksjer": "utbytte i aksjer",
}


def gyldig_hendelse(h):
    return (isinstance(h, dict) and h.get("type") in HENDELSE_TITTEL
            and isinstance(h.get("tekst"), str) and h["tekst"].strip() != "")


def sett_hendelse(a, h, i_dag=None):
    """Kopierer hendelsen fra tickers.json inn i raden, eller fjerner den.

    En pause i utdelingene faller bort av seg selv når selskapet har gått ex
    etter meldingen eller kunngjort en ny ex-dato (se pause_opphevet()). Ellers
    ville siden sagt «på pause» om et selskap som har tatt opp igjen.
    """
    if gyldig_hendelse(h) and not (h.get("type") == "utbytte_pause"
                                   and pause_opphevet(a, h, i_dag)) \
            and not aksjeutdeling_over(a, h, i_dag):
        a["hendelse"] = {k: h[k] for k in ("type", "dato", "melding", "tekst") if h.get(k)}
    else:
        a.pop("hendelse", None)


def pause_opphevet(a, h, i_dag=None):
    """Har selskapet betalt eller kunngjort en utdeling etter at pausen ble meldt?

    Pausen gjelder fra meldingens dato (`h["dato"]`). En utbetaling med ex-dato
    etter den, i serien vi har, eller en kunngjort ex-dato som ikke er passert
    (`ex_dato` kan være siste, passerte dato) betyr at utdelingene er tatt opp
    igjen. Uten dato i hendelsen kan vi ikke si det, og pausen står.

    `pause_etter` i hendelsen flytter grensen når en utdeling som alt er
    vedtatt, skal betales før pausen begynner. SED Energy Holdings (ENH)
    utsatte utdelingene for andre halvår 2026 til etter sammenslåingen med
    Ventura Offshore (rapporten 687604), men utdelingen for andre kvartal, ex
    7. desember 2026 (685738), står fast. Med hendelsens dato (11.09) som grense
    opphevet den kunngjorte ex-datoen pausen før den begynte. Med `pause_etter:
    "2026-12-07"` er det bare en ex-dato eller betaling etter 7. desember som
    gjør det.
    """
    i_dag = i_dag or datetime.date.today()
    fra = (h or {}).get("pause_etter") or (h or {}).get("dato") or ""
    if not fra:
        return False
    ex = a.get("ex_dato") or ""
    if ex and ex > fra and ex >= i_dag.isoformat():
        return True
    if any((b.get("ex_dato") or "") > fra for b in a.get("utbytte_12m_liste") or []):
        return True
    return any((u[0] or "") > fra for u in a.get("utbetalinger") or []
               if isinstance(u, (list, tuple)) and u)


def aksjeutdeling_over(a, h, i_dag=None):
    """Er utdelingen i aksjer avløst av et nytt kontantutbytte?

    Gjelder bare hendelsestypen `utdeling_i_aksjer`. `aksjeutdeling_ex` er
    ex-datoen for aksjeutdelingen, og en utbetaling eller kunngjort ex-dato
    etter den betyr at selskapet betaler igjen på vanlig måte. Da faller boksen
    og regelen i bruk_aksjeutdeling() bort av seg selv.
    """
    if not isinstance(h, dict) or h.get("type") != "utdeling_i_aksjer":
        return False
    return pause_opphevet(a, {"pause_etter": h.get("aksjeutdeling_ex") or h.get("dato")}, i_dag)


def bruk_aksjeutdeling(a, h, i_dag=None):
    """Årsraten er kontantene betalt siste 12 mnd mens utbyttet kommer i aksjer.

    Hafnia betaler utbyttet for tredje kvartal 2026 som TORM-aksjer (688436,
    ex 17. desember), og selskapet sier at det dekker det vanlige utbyttet for
    både tredje og fjerde kvartal. Meldingen kaller det et «Special Dividend»
    uten beløp i kroner, så regelen om betalt siste 12 mnd sto ned, og siden
    viste fjorårets 3,98 kr, mindre enn én vanlig utbetaling. Eierens valg
    11.12.2026: vis kontantene som er betalt de siste 12 månedene, med en boks
    om aksjeutdelingen. Tallet synker av seg selv etter hvert som de gamle
    utbetalingene faller ut av vinduet.

    En utbetaling med samme ex-dato som aksjeutdelingen telles ikke, i tilfelle
    Yahoo fører aksjene som utbytte i serien. Returnerer True når raten ble satt.
    """
    if not isinstance(h, dict) or h.get("type") != "utdeling_i_aksjer":
        return False
    if aksjeutdeling_over(a, h, i_dag) or not a.get("pris"):
        return False
    aksjer_ex = h.get("aksjeutdeling_ex") or ""
    belop = sum(float(b.get("belop") or 0) for b in a.get("utbytte_12m_liste") or []
                if (b.get("ex_dato") or "") != aksjer_ex)
    a["utbytte_per_aksje"] = round(belop, 2)
    a["utbytte_yield"] = round(belop / a["pris"] * 100, 2)
    a["arsrate_kilde"] = "betalt_12m"
    a.pop("arsrate_antall", None)
    a.pop("arsrate_ekstra_trukket", None)
    return True


def bruk_utbytte_pause(a, h, i_dag=None):
    """Nuller årsraten mens en meldt pause i utdelingene varer. Muterer `a`.

    Archer meldte 21. oktober 2026 (684465) at utdelingene settes på pause, og
    at styret tar saken opp igjen tidlig i 2027. Siden viste likevel 2,48 kr i
    året og 14,85 %: betalingsrunden holder en utbetaling i 45 dager etter
    årsdagen, så Archers fire siste utbetalinger sto igjen som årsrate, og
    `utbytte_stoppet()` venter 456 dager. Det som er sagt er at det ikke kommer
    flere nå, så årsraten er 0 til en ny utdeling er kunngjort. Historikken og
    «betalt siste 12 mnd» står som de er. Returnerer True når raten ble nullet.

    En hendelse av en annen type kan bære samme beskjed med `ingen_utbytte:
    true`, når selskapet har sagt at det ikke vedtar flere utbytter og hendelsen
    ellers er noe annet. BlueNord er fusjonen med Vår Energi: rapporten for tredje
    kvartal (684964) sier «may not declare and distribute any further dividends
    prior to the Effective Date», og siden viste 180,58 kr i året (35,62 %) fra
    de fire siste utbetalingene. Én aksje har bare én hendelse, så en egen
    pausehendelse hadde tatt fusjonsboksen bort. Pausen oppheves på samme måte,
    av en utbetaling eller en kunngjort ex-dato etter hendelsens dato.
    """
    if not isinstance(h, dict) or not (h.get("type") == "utbytte_pause"
                                       or h.get("ingen_utbytte") is True):
        return False
    if pause_opphevet(a, h, i_dag):
        return False
    a["utbytte_per_aksje"] = 0.0
    a["utbytte_yield"] = 0.0
    a["arsrate_kilde"] = "pause"
    a.pop("arsrate_ekstra_trukket", None)
    a.pop("arsrate_antall", None)
    return True


def utdelinger_paa_pause(a):
    """Om siden står med utdelinger på pause (`arsrate_kilde: "pause"`).

    Eierens valg 30.11.2026 (rettet 02.12): på disse sidene tas delene som
    regner som om utbyttet går, bort, i stedet for å skrives i fortid.
    Utbetalingsåret («betaler ut fire ganger i året», beløp per utbetaling),
    nedturtesten, payout-svaret i FAQ, payout-punktene i risikolistene og
    «Passer for». Historikken og «Faktisk betalt» står, for de er fakta.
    Speiles av `utdelingerPaaPause()` i ui.js.
    """
    return (a or {}).get("arsrate_kilde") == "pause"


# Årsratekilder der selskapet ikke har et løpende utbytte nå: stoppet
# (siste utbetaling over 15 måneder gammel), pause og bare engangsutbytte.
UTEN_LOPENDE_UTBYTTE = ("stoppet", "pause", "kun_engangs")


def vekst_5ar_vist(a):
    """Femårsveksten slik siden skal vise den, eller None.

    Eierens valg 08.12.2026: ELK viste «Utbyttevekst 5 år +18,9 % p.a.» og
    REACH fikk målet «Utbyttevekst» med 29,5 %, mens begge sto med utbyttet
    stoppet og 0,00 kr i årsrate. Tallet er regnet riktig fra første til
    siste hele år, men leses som at utbyttet vokser. Når årsraten er
    `stoppet`, `pause` eller `kun_engangs`, vises det ikke, og det gir ingen
    mål, merke eller plass i topplisten. Feltet i aksjer.json står, så tallet
    kommer tilbake av seg selv når selskapet betaler igjen.
    Speiles av `vekst5arVist()` i ui.js.
    """
    a = a or {}
    if a.get("arsrate_kilde") in UTEN_LOPENDE_UTBYTTE:
        return None
    return a.get("utbytte_vekst_5ar")


def i_rangering(a):
    """Om aksjen kan stå i en rangering (topplister, «Høyeste yield»).

    BlueNord toppet «Høyest utbytte» med 28,53 % etter å ha sagt at det ikke
    vedtar flere utbytter før fusjonen med Vår Energi, og Stainless Tankers sto
    på listen under avvikling (30.10.2026). Utbyttet bak tallet kommer ikke
    igjen, så en rangering skal ikke løfte det fram. Aksjene står fortsatt i de
    fullstendige listene, med hendelsen merket.

    Det samme gjelder en aksje med `utenfor_rangering` (Akastor, 22.11.2026):
    utdelingene er salgsproveny, så tallet er riktig på aksjesiden, men sier
    ikke hva aksjen gir i året. iRangering() i assets/ui.js er kopien.
    """
    return not hendelse_uten_mal(a) and not (isinstance(a, dict) and a.get("utenfor_rangering"))


# Kort merke i sektortabellen for aksjer utenfor rangeringene. Speiler
# RANGERING_KORT i assets/ui.js.
RANGERING_KORT = {"salgsproveny": "utdeling fra salg"}


def sett_utbyttevaluta(a, valuta):
    """Valutaen selskapet oppgir utbyttet i, når det ikke er kroner."""
    a.pop("utbyttevaluta", None)
    if valuta:
        a["utbyttevaluta"] = valuta


def sett_utenfor_rangering(a, verdi):
    """Kopierer grunnen fra tickers.json inn i raden, eller fjerner feltet."""
    grunn = verdi.get("grunn") if isinstance(verdi, dict) else None
    if grunn in RANGERING_KORT:
        a["utenfor_rangering"] = grunn
    else:
        a.pop("utenfor_rangering", None)


def sett_snitt_fra_aar(a, aar):
    """Kopierer `snitt_fra_aar` fra tickers.json inn i raden, eller fjerner feltet."""
    if aar:
        a["snitt_fra_aar"] = int(aar)
    else:
        a.pop("snitt_fra_aar", None)


def rangering_merke(a):
    """Teksten i sektortabellen som forklarer hvorfor aksjen ikke rangeres, eller «»."""
    if hendelse_uten_mal(a):
        return HENDELSE_KORT[a["hendelse"]["type"]]
    return RANGERING_KORT.get(a.get("utenfor_rangering") or "", "")


def _betaler_og_rangeres(a):
    return (a.get("utbytte_yield") or 0) > 0 and i_rangering(a)


def sektor_snitt_yield(aksjer):
    """Snittyielden i en sektor: aksjene som betaler utbytte, uten dem på vei ut.

    Sektorsiden regnet snittet over alle aksjene (også dem uten utbytte), og
    sektoroversikten bare over dem som betaler. Energi sto derfor med 6,8 % på
    sin egen side og 9,8 % i oversikten, og begge tok med BlueNords 28,53 %
    (31.10.2026). Én definisjon nå, den samme som «Gj.snitt yield, aksjer med
    utbytte» i appen. sektorSnittYield() i assets/ui.js er kopien.
    """
    y = [a.get("utbytte_yield") or 0 for a in aksjer if _betaler_og_rangeres(a)]
    return sum(y) / len(y) if y else 0.0


def sektorsnitt_per_sektor(sektor_map):
    """{sektor: snittyield} for aksjesidene, med samme regel som sektorsidene.

    Aksjesidene hadde sin egen utregning, som tok med aksjer på vei ut. EQNR
    sto derfor med «under snittet for Energi-sektoren (10,4 %)» mens
    sektorsiden viste 6,6 %: BlueNords 33 % trakk snittet opp (08.11.2026).
    Sektorer uten noen som betaler og rangeres, er utelatt.
    """
    ut = {}
    for s, liste in sektor_map.items():
        y = sektor_snitt_yield(liste)
        if y > 0:
            ut[s] = y
    return ut


def sektor_topp(aksjer, n=3):
    """De `n` med høyest yield i sektoren, uten aksjer på vei ut."""
    return sorted((a for a in aksjer if _betaler_og_rangeres(a)),
                  key=lambda a: a.get("utbytte_yield") or 0, reverse=True)[:n]


def hendelse_uten_mal(a):
    h = a.get("hendelse") if isinstance(a, dict) else None
    return gyldig_hendelse(h) and h["type"] in HENDELSE_UTEN_MAL


def lag_hendelse_boks(a, o=None):
    """Gul boks øverst på aksjesiden når en selskapshendelse er meldt."""
    o = o or NB
    h = a.get("hendelse") if isinstance(a, dict) else None
    if not gyldig_hendelse(h):
        return ""
    import html as _html
    kilde = []
    if h.get("dato"):
        kilde.append(o("meldt {dato}", dato=o.dato(h['dato'])))
    melding = str(h.get("melding") or "")
    if melding.isdigit():
        kilde.append(o('<a href="https://newsweb.oslobors.no/message/{melding}" target="_blank" '
                       'rel="noopener">børsmeldingen</a>', melding=melding))
    kilde_html = o('<p class="hendelse-kilde">Kilde: {x}.</p>', x=", ".join(kilde)) if kilde else ""
    return (
        '<div class="delaar-seksjon hendelse-seksjon">'
        f'<h2>{o(HENDELSE_TITTEL[h["type"]])}</h2>'
        f'<p>{_html.escape(o.hendelse(a))}</p>'
        f'{kilde_html}'
        '</div>'
    )


def lag_kapital_note(a, nf, o=None):
    """Sier fra når utbetalingene ikke er utbytte i skattemessig forstand.

    Vises bare for aksjer der siste børsmelding sier det — åtte i dag — så
    seksjonen er fraværende på resten av sidene, slik «Breaking the template»
    krever.
    """
    o = o or NB
    andel = kapital_andel(a)
    if not andel:
        return ""
    k = a["kapital_tilbake"]
    dato = o.dato(k.get("melding_dato")) if k.get("melding_dato") else ""
    kilde = f" ({dato})" if dato else ""
    if andel >= 0.999 and a.get("arsrate_kilde") == "pause":
        # Utdelingene er satt på pause, så «betaler ut» sier at det pågår.
        hva = (o("var den siste utbetalingen <strong>tilbakebetaling av innbetalt "
                 "kapital</strong>, ikke utbytte i skattemessig forstand"))
    elif andel >= 0.999:
        hva = (o("betaler selskapet ut <strong>tilbakebetaling av innbetalt kapital</strong>, "
                 "ikke utbytte i skattemessig forstand"))
    else:
        hva = (o("var <strong>om lag {andel}\u00a0% av siste utbetaling tilbakebetaling av innbetalt "
                 "kapital</strong>, og resten ordinært utbytte", andel=o.nf(andel * 100, 0)))
    return (
        o('<div class="delaar-seksjon delaar-noytral"><h2>Utbetalingen er tilbakebetaling av '
          'kapital</h2><p>Ifølge selskapets siste utbyttemelding til Oslo Børs{kilde} '
          '{hva}.</p><p>For en personlig aksjonær i Norge er en slik tilbakebetaling ikke '
          'skattepliktig når den utbetales. Den trekkes i stedet fra inngangsverdien din, slik '
          'at gevinsten blir tilsvarende større — og skatten kommer når du selger. Det gjelder '
          'også når tilbakebetalingen overstiger det du betalte for aksjen: inngangsverdien blir '
          'da negativ, og alt kommer med i gevinsten ved salg.</p><p>Klassifiseringen gjelder '
          'hver utbetaling for seg, og et selskap kan veksle mellom utbytte og tilbakebetaling. '
          'Den står i hver utbyttemelding.</p></div>', kilde=kilde, hva=hva)
    )


def utbyttesplitt_stemmer(a):
    """Beskriver splitten den utbetalingen vi faktisk viser? Ellers None.

    Dette er den bærende vakten. En børsmelding vi fant er ikke nødvendigvis
    den som hører til `siste_utbytte` — den kan være fra et tidligere år, eller
    oppgitt i en annen valuta enn beløpene våre. Summen avgjør: stemmer
    ordinært + ekstraordinært med `siste_utbytte`, beskriver meldingen den
    utbetalingen, og da er det et verifisert faktum. Ellers viser vi ingenting.

    Vakten gjør en egen valutasjekk unødvendig: er utbyttet erklært i USD mens
    `siste_utbytte` står i NOK, går ikke summen opp, og meldingen forkastes.
    """
    if not isinstance(a, dict):
        return None
    s = a.get("utbyttesplitt")
    if not isinstance(s, dict):
        return None
    try:
        ordi = float(s.get("ordinaert") or 0)
        ekstra = float(s.get("ekstraordinaert") or 0)
        siste = float(a.get("siste_utbytte") or 0)
    except (TypeError, ValueError):
        return None
    # ordi == 0 er gyldig: hele utbetalingen er da klassifisert som
    # ekstraordinær. Det er den ekstraordinære delen som må finnes.
    if ordi < 0 or ekstra <= 0 or siste <= 0:
        return None
    if abs((ordi + ekstra) - siste) / siste <= 0.01:
        return {"ordinaert": ordi, "ekstraordinaert": ekstra,
                "valuta": s.get("valuta") or a.get("valuta") or "NOK",
                "kun_andel": False}

    # Summen stemmer ikke — men det kan være fordi utbyttet er *erklært* i en
    # annen valuta enn vi lagrer. WAWI erklærer USD 0,37 + 0,24 mens vi har
    # 5,75 NOK; beløpene svarer til hverandre, tallene gjør det ikke.
    #
    # Vi regner ikke om. En vekslingskurs vi gjetter oss til ville vært
    # nøyaktig den slags oppdiktede tall dette prosjektet har blitt bitt av før.
    # **Forholdet mellom delene er derimot valutauavhengig**, så det kan vi
    # oppgi: «omtrent 61 % var ordinært utbytte».
    #
    # Uten sumvakten trengs en annen kobling til riktig utbetaling. Meldingens
    # publiseringsmåned må derfor være en av månedene aksjen faktisk gikk ex i
    # inneværende år. WAWIs melding er fra 11. august, og ex-månedene er mars
    # og august — den beskriver altså den utbetalingen vi viser.
    if not _melding_passer_utbetaling(a, s.get("melding_dato")):
        return None
    return {"ordinaert": ordi, "ekstraordinaert": ekstra,
            "valuta": s.get("valuta") or "", "kun_andel": True}


def _melding_passer_utbetaling(a, melding_dato):
    """Ble meldingen publisert i en måned aksjen faktisk gikk ex-utbytte i?

    Svakere enn sumvakten, og brukes bare når den ikke kan gjelde fordi
    valutaene spriker. Krever at vi har ex-måneder for inneværende år — uten
    dem er det ingen kobling, og da er svaret nei.
    """
    if not melding_dato or len(str(melding_dato)) < 7:
        return False
    try:
        mnd = int(str(melding_dato)[5:7])
        aar = int(str(melding_dato)[:4])
    except ValueError:
        return False
    for h in a.get("historiske_utbytter") or []:
        if not isinstance(h, dict) or int(h.get("ar") or 0) != aar:
            continue
        maaneder = h.get("maaneder") or []
        return isinstance(maaneder, list) and mnd in [int(m) for m in maaneder]
    return False


def delaar_motbevist(a):
    """Motbeviser børsmeldingen at årsraten er et delår?

    `yield_er_delaar()` slutter fra «årsraten er mindre enn én utbetaling» at
    raten dekker et delår. Den slutningen forutsetter at utbetalingen var
    ordinær. Er en del av den ekstraordinær, faller den: en engangsutdeling
    kan godt være større enn et helt års ordinære utbytte uten at årsraten er
    feil i det hele tatt.

    Regelen er at raten minst dekker den **ordinære** delen av utbetalingen
    (``siste - ekstraordinaert``). Begge aksjene vi har splitt for havner der:

    * **KOG** — 5,70 er 2,20 ordinært + 3,50 ekstraordinært, og årsraten på
      4,40 er nesten to ordinære utbetalinger. Yielden er omtrent riktig.
    * **HUNT** — hele utbetalingen på 1,25 var ekstraordinær, så den sier
      ingenting om den ordinære raten.

    `yield_er_delaar()` selv røres ikke: den finnes i tre eksemplarer som
    `test_samsvar_med_valider_data` holder i sync, og Sjekk 7 i valider_data.py
    skal fortsatt melde fra i loggen. Dette gjelder bare hva *leseren* får se.
    """
    splitt = utbyttesplitt_stemmer(a)
    if not splitt or splitt.get("kun_andel"):
        # Med bare et forholdstall kan vi ikke trekke den ekstraordinære delen
        # fra siste_utbytte — beløpene står i ulike valutaer. Da har vi ikke
        # grunnlag for å motbevise noe, og lar varselet stå.
        return False
    try:
        upa = float(a.get("utbytte_per_aksje") or 0)
        siste = float(a.get("siste_utbytte") or 0)
    except (TypeError, ValueError):
        return False
    ordinaer_del = siste - splitt["ekstraordinaert"]
    return upa >= ordinaer_del


def utbetalt_hittil(a, i_aar=None):
    """Hva selskapet faktisk har betalt så langt i inneværende år.

    Returnerer ``{"ar", "belop", "antall", "yield"}`` eller ``None``.

    Dette er det eneste tallet vi *vet* når årsraten er et delår: en måling
    av fortida, ikke et anslag om framtida. Raden finnes allerede i
    utbyttehistorikk-tabellen, merket «hittil i år» — her hentes tallet opp i
    varselet, der leseren står med spørsmålet.

    To vakter, begge nødvendige:

    * **Ingen rad for i år gir None.** I januar har de fleste ikke betalt
      ennå, og fjorårets total må ikke merkes «hittil i 2026».
    * **Et beløp over det dobbelte av kursen forkastes.** Samme grense som
      Sjekk 9 i `valider_data.py`. 2020 Bulkers står med 132,66 NOK på en
      aksje som koster 4,06 etter kapitalutdelingen i mai — den summen er
      ikke et utbyttetotal, og å presentere den som et faktum ville vært
      akkurat feilen dette varselet finnes for å unngå.
    """
    if not isinstance(a, dict):
        return None
    aar = i_aar or datetime.date.today().year
    try:
        pris = float(a.get("pris") or 0)
    except (TypeError, ValueError):
        return None
    if pris <= 0:
        return None
    for h in a.get("historiske_utbytter") or []:
        if not isinstance(h, dict) or int(h.get("ar") or 0) != aar:
            continue
        try:
            belop = float(h.get("utbytte") or 0)
            yld = float(h.get("yield")) if h.get("yield") is not None else None
        except (TypeError, ValueError):
            return None
        if belop <= 0 or yld is None or belop > 2 * pris:
            return None
        mnd = h.get("maaneder") or []
        return {
            "ar": aar,
            "belop": belop,
            "antall": len(mnd) if isinstance(mnd, list) else 0,
            "yield": yld,
        }
    return None


# Yield fra og med dette nivået er høy nok til at et ekstraordinært innslag
# endrer hvordan tallet skal leses. 20 av 155 aksjer ligger her.
HOY_YIELD_FOR_SPLITT = 8.0


def bor_hente_utbyttesplitt(a):
    """Skal vi spørre børsen om ordinært/ekstraordinært for denne aksjen?

    Opprinnelig gate var bare `yield_er_delaar()` — aksjer der årsraten er
    *mindre* enn én utbetaling. **WAWI viste at den var for smal (2026-09-17).**

    Wallenius Wilhelmsen står med 13,46 % direkteavkastning, og børsmeldingen
    fra 11. august deler H1-utbyttet i «an ordinary dividend of USD 0.37 …
    and an extraordinary portion of USD 0.24». Splitten ligger der, og vi
    spurte aldri — fordi WAWIs årsrate på 24,26 er større enn siste utbetaling
    på 5,75, så `yield_er_delaar()` slår ikke ut.

    Gaten fanget altså aksjer der yielden er for *lav*, ikke aksjer der
    yielden inneholder noe ekstraordinært. Det er to forskjellige spørsmål, og
    det siste er det som villeder en leser: et tosifret tall ser ut som en
    løpende rate.

    Høy yield er en indikasjon, ikke et bevis — vi kan ikke vite om utbyttet
    er sammensatt før vi spør. Derfor spør vi de høyeste, og sumvakten i
    `utbyttesplitt_stemmer()` forkaster svaret om det ikke passer utbetalingen
    vi faktisk viser.

    Ikke for EKSTRAORDINAERT_ER_ORDINAERT: der er «extraordinary» den løpende
    utdelingen, og boksen ville sagt at yielden inneholder et engangsutbytte
    (Hunter Group, 22.11.2026).
    """
    if a.get("ticker") in EKSTRAORDINAERT_ER_ORDINAERT:
        return False
    if yield_er_delaar(a):
        return True
    try:
        return float(a.get("utbytte_yield") or 0) >= HOY_YIELD_FOR_SPLITT
    except (TypeError, ValueError):
        return False


def saerutbytte_fotnote(a, i_dag_ar=None, o=None):
    """Sier at tabellens år inneholder særutbytte, og at snittet i
    nøkkeltallene er regnet uten. Tom når ingen av årene har særutbytte."""
    o = o or NB
    iaar = i_dag_ar or datetime.date.today().year
    saer = {y: v for y, v in saerutbytte_per_ar(a).items() if iaar - 5 <= y < iaar}
    if not saer:
        return ""
    ledd = [o("{v} kr i {y}", v=o.nf(v, 2), y=y) for y, v in sorted(saer.items())]
    liste = ledd[0] if len(ledd) == 1 else ", ".join(ledd[:-1]) + o(" og {ledd}", ledd=ledd[-1])
    return (o("Snittene her inkluderer særutbytte på {liste}. {a} i nøkkeltallene er regnet uten.",
              liste=liste, a=o.snitt(a).capitalize()))


FOTNOTE_MAKS_DATOER = 5


def supplert_fotnote(a, o=None):
    """Sier hvilke utbetalinger som er hentet fra børsmeldingen, ikke fra Yahoo.

    Står bare på sidene der suppler_utbytteserie() har lagt noe til, eller der
    korriger_med_nok_omregning() har byttet ut Yahoos beløp.
    """
    o = o or NB
    def liste(rader):
        datoer = [o.dato(s["ex_dato"]) for s in sorted(rader, key=lambda s: s["ex_dato"])]
        return (datoer[0] if len(datoer) == 1 else ", ".join(datoer[:-1]) + o(" og ") + datoer[-1]), len(datoer) > 1

    setninger = []
    lagt = [s for s in a.get("utbytte_supplert") or [] if s.get("ex_dato")]
    if lagt:
        datoer, flere = liste(lagt)
        setninger.append(
            o("Utbetalingene med ex-dato {datoer} mangler i Yahoos utbytteserie og er hentet fra "
              "selskapets melding til Oslo Børs.", datoer=datoer) if flere else
            o("Utbetalingen med ex-dato {datoer} mangler i Yahoos utbytteserie og er hentet fra "
              "selskapets melding til Oslo Børs.", datoer=datoer))
    rettet = [s for s in a.get("utbytte_korrigert") or [] if s.get("ex_dato")]
    if len(rettet) > FOTNOTE_MAKS_DATOER:
        setninger.append(o("For {antall} av utbetalingene brukes kronebeløpet selskapet meldte til "
                           "Oslo Børs.", antall=len(rettet)))
    elif rettet:
        datoer, flere = liste(rettet)
        setninger.append(
            o("For utbetalingene med ex-dato {datoer} brukes kronebeløpet selskapet meldte til Oslo "
              "Børs. Yahoo har et annet beløp.", datoer=datoer) if flere else
            o("For utbetalingen med ex-dato {datoer} brukes kronebeløpet selskapet meldte til Oslo "
              "Børs. Yahoo har et annet beløp.", datoer=datoer))
    if a.get("utbytte_omregnet"):
        setninger.append(o("Utbytte selskapet har oppgitt i dollar, er regnet om til kroner med "
                           "Norges Banks kurs på ex-datoen."))
    return " ".join(setninger)


def lag_betalt_boks(a, nf, o=None):
    """«Faktisk betalt» — det selskapet har betalt, ved siden av hovedtallet.

    Tabellen står på alle sider med utbyttehistorikk. Setningen under den står
    bare der det viste tallet ligger vesentlig *over* det som er betalt — det
    er der leseren trenger den, og en setning som står overalt ville bare økt
    malandelen (se «Breaking the template» i CLAUDE.md).

    Snitt for flere år enn selskapet har betalt i vises ikke som egne rader;
    de ville gjentatt samme tall. En fotnote sier i stedet fra hvilket år.
    """
    o = o or NB
    rader = utbytte_perioder(a)
    if not rader:
        return ""
    if not (a.get("utbytte_12m") or any((a.get("utbytte_per_ar") or {}).values())):
        return ""

    def periode_tekst(r):
        if r["periode"] == "12m":
            return o("Siste 12 mnd")
        if r["periode"] == "1":
            return f"{r['til']}"
        # Kort med vilje: med «Snitt 5 år (2021–2025)» ble tabellen for bred
        # for 390 px, og yield-kolonnen — den viktigste — havnet utenfor skjermen.
        # Årsspennet holdes samlet: uten det brøt «2024–25» etter tankestreken.
        return o('Snitt <span class="nowrap">{fra}–{til}</span>', fra=r["fra"], til=str(r["til"])[2:])

    html_rader, avkortet, over_kurs, solgt = [], None, False, False
    for r in rader:
        if r["ar_brukt"] is not None and r["ar_brukt"] < r["ar_onsket"]:
            avkortet = r["fra"]
            continue
        if r["yield"] is None:
            if r["fra"] and r["fra"] < (a.get("snitt_fra_aar") or 0):
                solgt = True
            else:
                over_kurs = True
        y = o.pst(r['yield'], 2) if r["yield"] is not None else "—"
        html_rader.append(
            o("<tr><td>{periode_tekst}</td><td>{belop} kr</td><td>{y}</td></tr>",
              periode_tekst=periode_tekst(r), belop=o.nf(r['belop'], 2), y=y))

    fotnoter = []
    if avkortet:
        fotnoter.append(o("Utbytte i vår historikk fra {avkortet}.", avkortet=avkortet))
    supplert = supplert_fotnote(a, o)
    if supplert:
        fotnoter.append(supplert)
    saer = saerutbytte_fotnote(a, o=o)
    if saer:
        fotnoter.append(saer)
    if solgt:
        fotnoter.append(o("Årene før {snitt_fra_aar} er fra en virksomhet selskapet har solgt, "
                          "så snitt med dem vises ikke som yield.", snitt_fra_aar=a['snitt_fra_aar']))
    if over_kurs:
        fotnoter.append(o("— betyr at beløpet, eller ett av årene i snittet, er over to ganger "
                          "dagens kurs. Det er som regel en engangsutdeling eller et beløp fra "
                          "før en spleis, og vises ikke som yield."))

    forklaring = ""
    ovb = vist_over_betalt(a)
    if ovb:
        vist, betalt = ovb
        if not a.get("utbytte_12m"):
            forklaring = (o("<p>Direkteavkastningen over er {vist}\u00a0%, men selskapet har ikke "
                            "hatt noe utbytte med ex-dato de siste 12 månedene.</p>",
                            vist=o.nf(vist, 2)))
        elif a.get("arsrate_kilde") == "betalt_og_kunngjort":
            # Raten er det som er betalt siden pluss den kunngjorte utbetalingen
            # som ennå ikke har gått ex (Vistin, se delt_arsutbytte()).
            forklaring = (o("<p>Direkteavkastningen over er {vist}\u00a0%. Den teller med "
                            "utbetalingen som er kunngjort, men ennå ikke har gått ex. Det som "
                            "er betalt de siste 12 månedene, tilsvarer {betalt}\u00a0% av dagens "
                            "kurs.</p>", vist=o.nf(vist, 2), betalt=o.nf(betalt, 2)))
        elif a.get("arsrate_kilde") == "siste_utbetalinger":
            # Raten er de siste utbetalingene, og den eldste ligger like utenfor
            # vinduet. Uten forklaringen ser de to tallene ut til å motsi hverandre.
            forklaring = (o("<p>Direkteavkastningen over er {vist}\u00a0% og bygger på {a}. Den "
                            "eldste av dem har ex-dato rett før tolvmånedersvinduet, så det som "
                            "er betalt de siste 12 månedene, er lavere: {betalt}\u00a0% av dagens "
                            "kurs.</p>",
                            vist=o.nf(vist, 2), a=o.siste_utbetalinger(a), betalt=o.nf(betalt, 2)))
        else:
            forklaring = (o("<p>Direkteavkastningen over er {vist}\u00a0%. Det som faktisk er betalt "
                            "de siste 12 månedene, tilsvarer {betalt}\u00a0% av dagens kurs.</p>",
                            vist=o.nf(vist, 2), betalt=o.nf(betalt, 2)))

    return (
        o('<div class="betalt-seksjon"><h2>Faktisk betalt utbytte</h2>{forklaring}<div '
          'class="tett-ramme"><table class="betalt-tabell data-tabell '
          'tall-kolonner"><thead><tr><th>Periode</th><th>Per '
          'aksje/år</th><th>Yield</th></tr></thead><tbody>{x}</tbody></table></div><p '
          'class="betalt-fotnote">Summert etter ex-dato, inkludert eventuelle ekstraordinære '
          'utbytter. Yield regnet mot dagens kurs. ', forklaring=forklaring, x="".join(html_rader)) + " ".join(fotnoter) + '</p>'
        '</div>'
    )


def lag_ekstraordinaer_note(a, nf, o=None):
    """Sier fra når en høy direkteavkastning inneholder et ekstraordinært utbytte.

    `lag_delaar_varsel()` dekker aksjer der årsraten er for *lav*. Dette dekker
    det motsatte: en yield som ser høy og løpende ut, men der børsen har
    opplyst at siste utbetaling delvis var en engangsutdeling.

    **WAWI er tilfellet som avdekket hullet.** 13,46 % direkteavkastning, og
    børsmeldingen deler H1-utbyttet i «an ordinary dividend of USD 0.37 … and
    an extraordinary portion of USD 0.24». Uten denne noten leser et tosifret
    tall som en løpende rate.

    Returnerer tom streng når aksjen alt har delårsvarselet — to bokser om
    samme utbetaling på samme side ville vært støy.
    """
    o = o or NB
    if yield_er_delaar(a):
        return ""
    splitt = utbyttesplitt_stemmer(a)
    if not splitt:
        return ""
    y = float(a.get("utbytte_yield") or 0)
    ordi, ekstra = splitt["ordinaert"], splitt["ekstraordinaert"]
    sum_ = ordi + ekstra
    if sum_ <= 0:
        return ""

    if splitt.get("kun_andel"):
        # Utbyttet er erklært i en annen valuta enn vi lagrer. Vi regner ikke
        # om — forholdet mellom delene er valutauavhengig, og er det vi kan si.
        andel = round(ekstra / sum_ * 100)
        hva = (o("<strong>om lag {andel}\u00a0% av siste utbetaling var ekstraordinært "
                 "utbytte</strong>", andel=o.nf(andel, 0)))
    else:
        valuta = splitt.get("valuta") or a.get("valuta") or "NOK"
        hva = (o("<strong>{ekstra} {valuta} av siste utbetaling var ekstraordinært "
                 "utbytte</strong>, og {ordi} {valuta} ordinært",
                 ekstra=o.nf(ekstra, 2), valuta=valuta, ordi=o.nf(ordi, 2)))

    if a.get("arsrate_ekstra_trukket"):
        # Engangsutbyttet er alt trukket ut av årsraten (ekstra_i_kroner()).
        # Den gamle setningen ville sagt det motsatte om samme tall.
        om_yield = (o("Direkteavkastningen på {y}\u00a0% bygger på det ordinære utbyttet de siste 12 "
                      "månedene, med engangsutbyttet holdt utenfor.", y=o.nf(y, 2)))
    else:
        om_yield = (o("Direkteavkastningen på {y}\u00a0% bygger på en periode som inneholder den, så "
                      "den sier mindre om hva selskapet betaler til vanlig enn tallet alene "
                      "antyder.", y=o.nf(y, 2)))
    return (
        o('<div class="delaar-seksjon delaar-noytral"><h2>Deler av utbyttet var '
          'ekstraordinært</h2><p>Ifølge selskapets børsmelding {hva}.</p><p>Et ekstraordinært '
          'utbytte er en engangsutdeling og gjentas ikke nødvendigvis. {om_yield}</p></div>',
          hva=hva, om_yield=om_yield)
    )


def lag_delaar_varsel(a, nf, o=None):
    """Synlig forbehold når årsraten er et delår. Tom streng ellers.

    Sier tre ting, i den rekkefølgen: hva som er observert (siste utbetaling
    er større enn hele årsraten), hvorfor det skjer, og hvilken vei feilen
    går. Den oppgir bevisst **ikke** et korrigert årstall — vi vet ikke hva
    det er, og et gjettet tall ville vært samme feil en gang til.

    Til slutt det vi faktisk vet: summen som allerede er utbetalt i år.
    Avsnittet utelates når `utbetalt_hittil()` ikke kan svare, eller når den
    summen gir en lavere yield enn den vi nettopp kalte for lav — da ville
    tallet motsi setningen over det.

    **Har børsmeldingen motbevist premisset, byttes hele boksen ut.** Da er
    yielden ikke for lav, og en advarsel om at den er det ville vært usann;
    se `delaar_motbevist()`. Leseren får i stedet en nøytral forklaring på
    hvorfor én utbetaling er større enn årsraten.
    """
    o = o or NB
    if not yield_er_delaar(a):
        return ""
    upa = float(a.get("utbytte_per_aksje") or 0)
    siste = float(a.get("siste_utbytte") or 0)
    y = float(a.get("utbytte_yield") or 0)
    valuta = a.get("valuta") or "NOK"
    frek = o.frekvens_adj((a.get("frekvens") or "").lower())

    # Børsmeldingen kan motbevise premisset helt. Da er ikke yielden for lav,
    # og en advarsel om at den er det ville vært usann. Boksen byttes ut med en
    # nøytral forklaring på det leseren faktisk kan se i tallene.
    splitt = utbyttesplitt_stemmer(a)
    if splitt and delaar_motbevist(a):
        if splitt["ordinaert"] > 0:
            hva = (
                o("<strong>{ekstraordinaert} {valuta} av den var ekstraordinært "
                  "utbytte</strong>, og {ordinaert} {valuta} ordinært",
                  ekstraordinaert=o.nf(splitt["ekstraordinaert"], 2), valuta=splitt["valuta"], ordinaert=o.nf(splitt["ordinaert"], 2))
            )
        else:
            hva = o("<strong>hele beløpet var et ekstraordinært utbytte</strong>")
        return (
            o('<div class="delaar-seksjon delaar-noytral"><h2>Siste utbetaling var større enn '
              'årsraten</h2><p>Siste enkeltutbetaling på {siste} {valuta} er større enn årsraten '
              'vi viser ({upa} {valuta}). Forklaringen står i selskapets børsmelding: '
              '{hva}.</p><p>Et ekstraordinært utbytte er en engangsutdeling og sier lite om hva '
              'selskapet betaler til vanlig, så den kan godt overstige et helt års ordinære '
              'utbytte. Den store enkeltutbetalingen er derfor ikke i seg selv et tegn på at '
              'direkteavkastningen på {y}\u00a0% er for lav.</p></div>',
              siste=o.nf(siste, 2), valuta=valuta, upa=o.nf(upa, 2), hva=hva, y=o.nf(y, 2))
        )

    fakta = utbetalt_hittil(a)
    if fakta and fakta["yield"] > y:
        if fakta["antall"] == 1:
            fordelt = o(", i én utbetaling")
        elif fakta["antall"] > 1:
            fordelt = o(", fordelt på {antall} utbetalinger", antall=fakta["antall"])
        else:
            fordelt = ""
        sluttavsnitt = (
            o("<p>Det vi vet sikkert, er hva selskapet allerede har betalt: <strong>{belop} "
              "{valuta} per aksje hittil i {ar}</strong>{fordelt}. Målt mot dagens kurs er det "
              "{yld}\u00a0%. Det er en måling av året så langt, ikke et anslag for hele året — vi "
              "viser ikke et korrigert årstall, fordi et delår ikke sier noe om hva resten av "
              "året bringer.</p>",
              belop=o.nf(fakta["belop"], 2), valuta=valuta, ar=fakta["ar"], fordelt=fordelt, yld=o.nf(fakta["yield"], 2))
        )
    else:
        sluttavsnitt = (
            o("<p>Vi viser ikke et korrigert tall, fordi vi ikke kan utlede det pålitelig — se "
              "utbyttehistorikken under for hva selskapet faktisk har betalt.</p>")
        )

    return (
        o('<div class="delaar-seksjon"><h2>Direkteavkastningen kan være for lav</h2><p>Siste '
          'enkeltutbetaling var <strong>{siste} {valuta}</strong> — mer enn hele årsraten vi '
          'viser ({upa} {valuta}). For en {frek} betaler er det ikke mulig, så tallet er trolig '
          'en delsum av et år.</p><p>Det skjer når et selskap nylig har startet eller trappet '
          'opp utbyttet: datakilden oppgir da fjorårets total, og for et år som ikke var fullt '
          'blir den for lav. Den reelle direkteavkastningen er derfor sannsynligvis høyere enn '
          '{y}\u00a0%.</p>',
          siste=o.nf(siste, 2), valuta=valuta, upa=o.nf(upa, 2), frek=frek, y=o.nf(y, 2))
        + sluttavsnitt +
        '</div>'
    )


# ── DET SOM FAKTISK ER BETALT ──────────────────────────────────────────────────
#
# Hovedtallet «direkteavkastning» er et *anslag*: Yahoos rate pluss en kjede
# av regler som skal rette den. Hver regel har vært riktig for én form og gal
# for en annen — målt 24.09.2026 viste fem aksjer mer enn de har betalt:
# GOD (et varslet engangsutbytte regnet som årlig), KID og BOR (Yahoos rate
# dobbelt så høy, men under vaktens 50 %-grense), REACH og MGN (ingen
# utbetaling på 14–16 måneder, likevel vist med yield).
#
# Tallene under er ikke anslag. De er summen av utbetalingene i Yahoos serie,
# og kan derfor ikke finne opp et utbytte. De lagres som *beløp*; yielden
# regnes ved visning mot dagens kurs, så den følger kursoppdateringene.
#
# Serien er indeksert på **ex-dato**, ikke utbetalingsdato — samme felle som
# WAWI-saken 17.09.2026. Etikettene sier «etter ex-dato».

BETALT_ANTALL_AR = 5


def betalt_fra_serie(dividends, i_dag):
    """(sum 12 mnd, antall 12 mnd, {år: sum} for siste hele år, første år).

    `utbytte_per_ar` holder de siste BETALT_ANTALL_AR *hele* kalenderårene,
    med 0 for år uten utbetaling. Hvorvidt en 0 betyr «betalte ikke» eller
    «fantes ikke ennå» avgjøres av `utbytte_forste_ar` ved visning.
    """
    if dividends is None or dividends.empty:
        return 0.0, 0, {}, None
    idx = dividends.index
    datoer = [d.date() if hasattr(d, "date") else d for d in idx]
    grense = i_dag - datetime.timedelta(days=365)
    siste = [float(v) for d, v in zip(datoer, dividends.values) if d > grense]
    sist_hele = i_dag.year - 1
    per_ar = {str(ar): 0.0 for ar in range(sist_hele - BETALT_ANTALL_AR + 1, sist_hele + 1)}
    for d, v in zip(datoer, dividends.values):
        if str(d.year) in per_ar:
            per_ar[str(d.year)] += float(v)
    per_ar = {k: round(v, 4) for k, v in per_ar.items()}
    return round(sum(siste), 4), len(siste), per_ar, min(d.year for d in datoer)


# Så langt tilbake appen får utbetalingene med dato. Den regner mottatt
# utbytte selv ut fra brukerens kjøp (beregnedeUtbytter() i portefolje.js), og
# et kjøp i 2021 trenger alt som er betalt siden.
UTBETALINGER_AR = 6


def utbetalinger_med_dato(dividends, i_dag, ar=UTBETALINGER_AR):
    """[[ex-dato, beløp]] for de siste `ar` årene, eldste først.

    Par, ikke objekter: 155 aksjer med opptil 72 utbetalinger hver, og feltet
    lastes med aksjer.json på hver sidevisning i appen. Beløpene er i kroner
    per aksje, fra samme serie som resten av raden, altså etter supplering fra
    NewsWeb og retting av foreløpige kronebeløp.
    """
    if dividends is None or dividends.empty:
        return []
    grense = i_dag - datetime.timedelta(days=365 * ar)
    ut = []
    for d, v in zip(dividends.index, dividends.values):
        dato = d.date() if hasattr(d, "date") else d
        belop = float(v)
        if dato > grense and dato <= i_dag and math.isfinite(belop) and belop > 0:
            ut.append([dato.isoformat(), round(belop, 4)])
    return sorted(ut)


def betalinger_siste_12m(dividends, i_dag):
    """[{"ex_dato", "belop"}] for utbetalingene i 12-månedersvinduet, i kroner.

    Samme vindu som betalt_fra_serie(). Trengs for å trekke et engangsutbytte
    ut av summen: meldingen oppgir beløpet i dollar, serien har kronene, og
    forholdet mellom dem gjelder bare innenfor én utbetaling.
    """
    if dividends is None or dividends.empty:
        return []
    grense = i_dag - datetime.timedelta(days=365)
    ut = []
    for d, v in zip(dividends.index, dividends.values):
        dato = d.date() if hasattr(d, "date") else d
        if dato > grense:
            ut.append({"ex_dato": dato.isoformat(), "belop": round(float(v), 4)})
    return ut


# ── Utbetalingsrunden: 12-månedersvinduet når ex-datoene flytter seg ─────────
# Et vindu på nøyaktig 365 dager teller feil i dagene rundt årsdagen for en
# utbetaling, fordi ex-datoen sjelden faller på samme dato to år på rad.
# 9. november 2026 ga det tre feil samme dag:
#
#   SOFF  gikk ex 25.11.2025 og 06.11.2026. Vinduet hadde fem kvartals-
#         utbetalinger, regelen for «betalt siste 12 mnd» krever nøyaktig
#         fire, og siden falt tilbake til fjorårets sum: 0,75 % mot 8,3 %.
#   STST  gikk ex 07.11.2025, og årets tredjekvartalsutbytte var ikke
#         kunngjort ennå. Vinduet hadde tre, og siden viste fjorårets sum:
#         30,33 % mot 12,3 % for de fire siste utbetalingene.
#   BOUV  betaler i mai og november. Med november 2025 og november 2026 i
#         samme vindu ble frekvensen «Kvartalsvis» (samme felle som SATS).
#
# Runden er de utbetalingene som utgjør det siste året når en utbetaling
# får komme inntil RUNDE_SLINGRING_DAGER før eller etter årsdagen:
#
#   - For tidlig i år: eldste og nyeste i vinduet ligger nesten et år fra
#     hverandre. De er samme utbetaling to år på rad, og den eldste går ut.
#   - For sent i år: utbetalingen som nettopp gikk ut av vinduet, har ikke
#     fått sin etterfølger. Den blir med til etterfølgeren kommer, eller til
#     slingringen er brukt opp. Da er det en uteblitt utbetaling, ikke en sen.
#
# `utbytte_12m`, `utbytte_12m_antall` og `utbytte_12m_liste` er fortsatt det
# strenge vinduet. De vises som «betalt siste 12 mnd» og skal være nøyaktig det.
RUNDE_SLINGRING_DAGER = 45


def utbetalingsrunde(betalinger, i_dag, slingring=RUNDE_SLINGRING_DAGER):
    """Utbetalingene i siste runde: [(dato, beløp)], eldste først.

    `betalinger` er hele serien som (dato, beløp), eldste først. Slingringen
    er høyst 40 % av den vanlige avstanden mellom to utbetalinger: for en
    månedlig betaler er 45 dager halvannen utbetaling.
    """
    betalinger = sorted(betalinger)
    grense = i_dag - datetime.timedelta(days=365)
    strengt = [b for b in betalinger if b[0] > grense]
    foer = [b for b in betalinger if b[0] <= grense]
    siste = betalinger[-9:]
    avstander = sorted((b[0] - a[0]).days for a, b in zip(siste, siste[1:]))
    if avstander:
        slingring = min(slingring, int(avstander[len(avstander) // 2] * 0.4))
    if len(strengt) >= 2 and (strengt[-1][0] - strengt[0][0]).days >= 365 - slingring:
        return strengt[1:]
    if foer:
        f = foer[-1]
        ute_dager = (grense - f[0]).days
        etterfolger = f[0] + datetime.timedelta(days=365 - slingring)
        if ute_dager < slingring and not any(b[0] >= etterfolger for b in strengt):
            return [f] + strengt
    return strengt


def runde_fra_serie(dividends, i_dag):
    """utbetalingsrunde() for en Yahoo-serie, som [{"ex_dato", "belop"}]."""
    if dividends is None or dividends.empty:
        return []
    betalinger = [((d.date() if hasattr(d, "date") else d), float(v))
                  for d, v in zip(dividends.index, dividends.values)]
    return [{"ex_dato": d.isoformat(), "belop": round(v, 4)}
            for d, v in utbetalingsrunde(betalinger, i_dag)]


def med_runde(a):
    """Raden slik regelen for betalt årsrate skal se den.

    Har raden `utbytte_runde`, er det den som teller: sum, antall og liste
    byttes ut. Ellers er runden lik det strenge vinduet, og raden returneres
    som den er.
    """
    runde = a.get("utbytte_runde")
    if not runde:
        return a
    return dict(a, utbytte_12m=round(sum(b["belop"] for b in runde), 4),
                utbytte_12m_antall=len(runde), utbytte_12m_liste=runde)


def saerutbytter(a):
    """Gyldige særutbytter for aksjen: [{"ex_dato", "belop", "melding"}].

    Fra raden når den har feltet (sett_saerutbytte()), ellers fra
    tickers.json, slik at rekkefølgen kallene gjøres i ikke spiller noen rolle.
    """
    liste = (a.get("saerutbytte") if isinstance(a, dict) else None) \
        or SAERUTBYTTE.get((a or {}).get("ticker"), [])
    ut = []
    for s_ in liste or []:
        try:
            dato = datetime.date.fromisoformat(str(s_.get("ex_dato")))
            belop = float(s_.get("belop"))
        except (TypeError, ValueError, AttributeError):
            continue
        if belop > 0:
            ut.append({"ex_dato": dato.isoformat(), "belop": belop,
                       "melding": str(s_.get("melding") or "")})
    return sorted(ut, key=lambda x: x["ex_dato"])


def saerutbytte_per_ar(a):
    """{år: kroner i særutbytte} etter ex-dato."""
    ut = {}
    for s_ in saerutbytter(a):
        ar = int(s_["ex_dato"][:4])
        ut[ar] = round(ut.get(ar, 0) + s_["belop"], 4)
    return ut


def ordinaer_per_ar(a):
    """`utbytte_per_ar` uten særutbytte. Nøklene beholdes som i feltet."""
    per_ar = a.get("utbytte_per_ar") or {}
    saer = saerutbytte_per_ar(a)
    if not saer:
        return per_ar
    ut = {}
    for k, v in per_ar.items():
        try:
            ut[k] = max(round(float(v or 0) - saer.get(int(k), 0), 4), 0.0)
        except (TypeError, ValueError):
            ut[k] = v
    return ut


def ordinaer_historikk(a):
    """`historiske_utbytter` uten særutbytte, med yield skalert likt."""
    hist = a.get("historiske_utbytter") or []
    saer = saerutbytte_per_ar(a)
    if not saer:
        return hist
    ut = []
    for h in hist:
        trekk = saer.get(h.get("ar"), 0)
        if not trekk or not h.get("utbytte"):
            ut.append(h)
            continue
        ny = dict(h)
        ny["utbytte"] = max(round(h["utbytte"] - trekk, 4), 0.0)
        if h.get("yield") is not None and h["utbytte"]:
            ny["yield"] = round(h["yield"] * ny["utbytte"] / h["utbytte"], 2)
        ut.append(ny)
    return ut


def sett_saerutbytte(a, liste=None, i_dag=None):
    """Kopierer særutbyttene inn i raden og regner veksten på det ordinære.

    `utbytte_vekst_5ar` regnes av beregn_utbytte_vekst() fra Yahoos serie,
    som tar med særutbyttet. For VEND ga det +22,3 % per år fra 2,00 til
    4,47; ordinært var det 2,00 til 2,25. Avledet, så både fetch_stocks og
    regenerer_sider kaller den på hver kjøring.
    """
    if liste is None:
        liste = SAERUTBYTTE.get(a.get("ticker"))
    a.pop("saerutbytte", None)
    gyldige = saerutbytter({"saerutbytte": liste}) if liste else []
    if not gyldige:
        return
    a["saerutbytte"] = gyldige
    iaar = (i_dag or datetime.date.today()).year
    siste, forste = iaar - 1, iaar - 5
    if not any(forste <= int(s_["ex_dato"][:4]) <= siste for s_ in gyldige):
        return
    per = ordinaer_per_ar(a)
    start = float(per.get(str(forste)) or 0)
    slutt = float(per.get(str(siste)) or 0)
    a["utbytte_vekst_5ar"] = (round(((slutt / start) ** (1 / (siste - forste)) - 1) * 100, 1)
                              if start > 0 and slutt > 0 else 0.0)


def utbytte_perioder(a, ordinaer=False):
    """Snitt per år betalt, for siste 12 mnd og siste 1–5 hele kalenderår.

    Med `ordinaer` regnes årene uten særutbytte (ordinaer_per_ar()); det
    brukes til 5-årssnittet i nøkkeltallene. Tabellen «Faktisk betalt»
    viser alt som ble betalt.

    Liste av dicter: {"periode", "belop", "yield", "fra", "til", "ar_brukt",
    "ar_onsket"}. `periode` er "12m" eller "1"–"5". `yield` er None når beløpet overstiger 2× kursen — samme
    grense som Sjekk 9 og utbetalt_hittil(): 2020 Bulkers har betalt ~30×
    kursen på 12 måneder, og «2 116 %» som et faktum hjelper ingen.

    Et år før selskapets første utbytte telles ikke som 0 — en ny betaler med
    to års historikk får «snitt 2 år», og `ar_brukt` < `ar_onsket` sier ifra.
    Returnerer [] når feltene mangler (før første fulle henting).
    """
    if a.get("utbytte_12m") is None or not a.get("utbytte_per_ar"):
        return []
    pris = a.get("pris") or 0

    def rad(periode, belop, vindu=None, onsket=None):
        y = round(belop / pris * 100, 2) if pris > 0 and belop <= 2 * pris else None
        # Ett år over 2× kursen gjør snittet til et tall på en annen aksjebase,
        # selv når snittet selv er under grensen. HUNT hadde 26,52, 26,52 og
        # 40,85 kr for 2021–2023 (utdelinger etter skipssalg, justert for
        # spleisen i 2023) mot en kurs på 16,26, og 5-årssnittet ble 115,86 %
        # (rapportbunken 22.11.2026). Samme grense som Sjekk 6 i valider_data.py.
        if y is not None and vindu and any(
                float(per_ar.get(str(v)) or 0) > 2 * pris for v in vindu):
            y = None
        # Årene før `snitt_fra_aar` er fra en virksomhet som er solgt.
        if vindu and min(vindu) < (a.get("snitt_fra_aar") or 0):
            y = None
        return {"periode": periode, "belop": round(belop, 2), "yield": y,
                "fra": min(vindu) if vindu else None, "til": max(vindu) if vindu else None,
                "ar_brukt": len(vindu) if vindu else None, "ar_onsket": onsket}

    per_ar = ordinaer_per_ar(a) if ordinaer else a["utbytte_per_ar"]
    ut = [rad("12m", float(a["utbytte_12m"]))]
    forste = a.get("utbytte_forste_ar")
    ar = sorted((int(k) for k in per_ar), reverse=True)   # nyeste først
    for n in range(1, BETALT_ANTALL_AR + 1):
        vindu = [y for y in ar[:n] if forste is None or y >= forste]
        if not vindu:
            break
        snitt = sum(per_ar[str(y)] for y in vindu) / len(vindu)
        ut.append(rad(str(n), snitt, vindu, n))
    return ut


# Et snitt over færre hele år enn dette er ikke et snitt, bare ett eller to år.
SNITT_MIN_AR = 3


def sett_snitt_felter(a):
    """Bygg `snitt_yield_5ar` fra hele kalenderår og sett `snitt_yield_ar`.

    Det gamle snittet fra hent_historiske_utbytter() tok med inneværende år,
    som bare er betalt så langt, og hoppet over år uten utbytte. SNTIA fikk
    «5-årssnitt 6,88 %» fra 2026 alene, SKUE et snitt der 2023 manglet, og
    SOFF viste 1,99 % i nøkkeltallene og 0,14 % i tabellen «Faktisk betalt
    utbytte» på samme side (tallkontrollen 2026-10-12).

    Nå er det samme tall som tabellens lengste snitt (utbytte_perioder()):
    hele år, inntil fem, år uten utbytte teller som 0, år før første utbytte
    teller ikke. Under SNITT_MIN_AR år settes 0, som betyr ukjent og vises
    som «—». Uten `utbytte_per_ar` (før første fulle henting) beholdes det
    lagrede tallet. Avledet, så både fetch_stocks og regenerer_sider kaller
    den på hver kjøring.
    """
    # Uten særutbytte: VEND fikk «5-årssnittet er 9,0 %» av 85,66 kr i
    # særutbytte i 2024 (tallkontrollen 2026-10-26).
    perioder = utbytte_perioder(a, ordinaer=True)
    if not perioder:
        return
    lengst = perioder[-1]
    ar = lengst["ar_brukt"] or 0
    if lengst["periode"] == "12m" or ar < SNITT_MIN_AR or lengst["yield"] is None:
        a["snitt_yield_5ar"] = 0
        a["snitt_yield_ar"] = ar
        return
    a["snitt_yield_5ar"] = lengst["yield"]
    a["snitt_yield_ar"] = ar


def snitt_navn(a):
    """«5-årssnitt», eller «3-årssnitt» når snittet bygger på færre år."""
    ar = a.get("snitt_yield_ar")
    return f"{ar}-årssnitt" if ar and SNITT_MIN_AR <= ar < 5 else "5-årssnitt"


def snitt_har_nullar(a):
    """True når et år i snittet er uten utbytte (etter selskapets første).

    Da er snittet lavt fordi selskapet sto over, ikke fordi det pleier å
    betale lite. SOFF fikk «langt over det selskapet pleier å betale» for
    et utbytte som nettopp var tatt opp igjen.
    """
    per_ar = a.get("utbytte_per_ar") or {}
    forste = a.get("utbytte_forste_ar")
    ar = a.get("snitt_yield_ar") or 0
    siste = sorted((int(k) for k in per_ar), reverse=True)[:ar]
    return any(not per_ar.get(str(y)) for y in siste if forste is None or y >= forste)


VIST_OVER_BETALT_PP = 1.0
VIST_OVER_BETALT_ANDEL = 0.3


def vist_over_betalt(a):
    """(vist yield, betalt 12 mnd yield) når det viste tallet er vesentlig høyere.

    Bare den retningen: et vist tall *under* det betalte er som regel en
    ekstraordinær utdeling i vinduet, og det er riktig å ikke vise den som
    løpende yield. Et vist tall *over* det betalte er et utbytte vi har funnet
    opp. Grensene — minst 1 prosentpoeng og minst 30 % over det betalte — er
    satt slik at avrunding og små kursbevegelser ikke gir støy.

    30 % måles mot det betalte, ikke mot det viste. Før 18.10.2026 delte
    koden på det viste tallet, og STST (17,40 % vist, 12,58 % betalt, 38 %
    over) slapp under med 27,7 %.

    Eksisterer i tre eksemplarer av nødvendighet: her (malen), Sjekk 10 i
    valider_data.py, som må kjøre uten yfinance, og vistOverBetalt() i
    assets/ui.js. TestVistOverBetalt sammenligner de to første mot det ekte
    datasettet, og ui.test.js har de samme tilfellene.
    """
    if a.get("utbytte_12m") is None:
        return None
    pris = a.get("pris") or 0
    vist = float(a.get("utbytte_yield") or 0)
    if pris <= 0 or vist <= 0:
        return None
    betalt = float(a["utbytte_12m"]) / pris * 100
    if vist - betalt >= VIST_OVER_BETALT_PP and (
            betalt <= 0 or (vist - betalt) / betalt >= VIST_OVER_BETALT_ANDEL):
        return round(vist, 2), round(betalt, 2)
    return None


KUTT_MED_EN_MANGLENDE = 0.9


def referanseaar(siste_ex, i_dag):
    """Året årsraten måles mot: det siste hele året FØR utbetalingene som gjelder nå.

    Vanligvis er det i fjor. I januar har nesten ingen betalt for det nye året,
    og «i fjor» er da selve vinduet tallet skal måles mot. 1. januar 2027 var
    det betalte derfor likt referansen for 23 aksjer, reglene for engangsutbytte
    slo ikke inn, og raten hoppet: Kongsberg 2,20 → 5,70 kr med særutbyttet
    inne, BEWI 0 → 1,15 og Frontline 75,97 → 95,41. Ligger siste utbetaling i
    fjor, måles den mot året før. Aksjene skifter da én og én når de betaler.
    """
    return i_dag.year - (2 if siste_ex and siste_ex.year == i_dag.year - 1 else 1)


def rate_uten_yahoo(ref, runde_sum, antall, frekvens):
    """Årsraten når Yahoo ikke oppgir noen: det betalte ved fullt vindu, ellers `ref`."""
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(frekvens)
    return runde_sum if forventet and antall >= forventet and runde_sum > 0 else ref


def velg_arsrate(fjor_sum, trailing_sum, trailing_antall, frekvens):
    """Årsraten vakten skal bruke når Yahoos rate avviker ≥ 50 % fra fjoråret.

    Vakten ble laget for WAWI-type stabling: Yahoo summerer betalinger fra to
    perioder, og fjorårets kalendersum er da et tryggere tall. Men den ble bare
    analysert for selskaper som *hever*. For et selskap som **kutter** gjør den
    det motsatte av det den skal: jo større kuttet, jo sikrere velges det
    gamle, høye tallet.

    Målt 24.09.2026 mot rå serier for alle 155, og hvert kutt bekreftet mot
    selskapets egen melding til Oslo Børs:

        SALM   22,00 → 10,00   (NOK 10 i 2026)        3,92 % → 1,78 %
        BAKKA  13,37 →  5,06   (DKK 3,45 i 2026)       2,98 % → 1,13 %
        MULTI  10,00 →  5,00   (NOK 5,00 i 2026)       6,69 % → 3,35 %
        STST   12,76 →  5,17   (USD 0,135 per kvartal) 31,9 % → 12,9 %
        HAUTO  22,82 → 11,87   (USD 0,52 → 0,08)       12,5 % →  6,5 %

    Regelen er bevisst enveis: trailing 12 mnd brukes bare når den er *lavere*
    enn fjoråret. Den kan dermed aldri heve et tall, og den rører ingen aksje
    vakten ikke allerede har overstyrt — GSF, HUNT og AKAST, der trailing 12 mnd
    inneholder ekstraordinære utdelinger og ville gitt 116 %, 23,9 % og 21,3 %,
    er uberørt fordi trailing der er *høyere*.

    **Vinduet må være fullt.** En halvårlig betaler med utbetaling 25. september
    har ikke fjorårets septemberbetaling i vinduet 24. september — da er
    trailing en halv årsrate, og å bruke den ville halvert yielden. Samme
    vindusfelle som gjorde SATS kvartalsvis. Derfor kreves minst så mange
    utbetalinger i vinduet som frekvensen tilsier.

    Returnerer fjorårssummen når vilkårene ikke er oppfylt, som før.
    """
    if fjor_sum <= 0:
        return trailing_sum
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(frekvens)
    if forventet and trailing_antall >= forventet and 0 < trailing_sum < fjor_sum:
        return trailing_sum
    # Én utbetaling mangler, og det er ikke vinduskanten: en utbetaling som
    # bare er sen, er med i runden (utbetalingsrunde()). Er det betalte lavere
    # enn fjoråret også når det regnes opp for den som mangler, er det et
    # kutt. STST ville ellers gått tilbake til 30 % når slingringen var brukt
    # opp, og blitt stående der til utbyttet regnes som stoppet etter 15
    # måneder. En stabil betaler rammes ikke: to av to halvårsutbetalinger
    # regnet opp fra én er lik fjoråret, ikke under.
    if (forventet and forventet >= 2 and trailing_antall == forventet - 1
            and 0 < trailing_sum * forventet / (forventet - 1) < KUTT_MED_EN_MANGLENDE * fjor_sum):
        return trailing_sum
    return fjor_sum


# ── Betalt siste 12 mnd som årsrate (2026-10-07) ─────────────────────────────
# Hovedtallet kom fra Yahoos rate og en kjede vakter, og alle vaktene kunne bare
# velge mellom Yahoos tall og fjorårets kalendersum. For et selskap som hadde
# hevet, var begge for lave: Yara betalte et *ordinært* utbytte på NOK 22
# (melding 11.02.2026), og siden viste 5,00 og 1,21 %. Frontline 1,77 % mot
# 11,5 % faktisk betalt, Okeanis 2,4 % mot 10,7 %, og samme mønster for HAFNI,
# BWLPG, KCC, ENTR, SATS, WWI med flere.
#
# Det tallet vi faktisk vet, er hva selskapet betalte de siste tolv månedene.
# Det er brukt som årsrate når tre ting holder:
#
#   1. Vinduet har nøyaktig så mange utbetalinger som frekvensen sier. Flere
#      betyr en ekstra utbetaling eller en frekvens i endring (HUNT 5 av 4,
#      SOAG 2 av 1), færre betyr et halvt år (vindusfella fra SATS).
#   2. Ingen melding til Oslo Børs i perioden kaller en utbetaling
#      ekstraordinær, spesiell eller tillegg. Det er dette som skiller Yara fra
#      GSF, der vinduet inneholder salgsprovenyet fra Cermaq. Finner vi ikke
#      meldingene, gjøres ingenting: et feilet oppslag er ikke bevis for at
#      utbetalingene var ordinære.
#   3. Tallet vi har avviker minst 30 % fra det som er betalt. Mindre avvik er
#      ofte en nylig heving Yahoo har fått med seg og vinduet ikke, og da er
#      Yahoos tall det ferskeste.
#
# Regelen virker begge veier: BOR viste 5,8 % for et selskap som betalte 2,9 %.
BETALT_MIN_AVVIK = 0.3
EKSTRA_VINDU_DAGER = 455   # meldingen kommer før ex-datoen, ofte flere måneder
EKSTRA_SAMME_SAK_DAGER = 90   # rapport → pressemelding → «Key information» → ex-dag

_EKSTRA_RE = re.compile(
    r"\b(?:extra[\s-]?ordinary|special|additional|supplement(?:al|ary)|one[\s-]?off|"
    r"one[\s-]?time|non[\s-]?recurring|ekstraordin\w*|ekstra|tilleggs?)\s+"
    r"(?:(?:cash|one[\s-]?(?:time|off)|non[\s-]?recurring)\s+)*"
    r"(?:dividends?|distributions?|utbytte|utdeling\w*)"
    # WAWI: «an extraordinary portion of USD 0.47» / «extraordinary element of
    # USD 200m». Uten disse ble bare den ene av to ekstraordinære utbetalinger
    # i vinduet funnet, og fradraget ville blitt halvt.
    r"|\bextra[\s-]?ordinary\s+(?:portion|element|component|part)\b"
    r"|\btilleggsutbytte\b"
    r"|\bas\s+(?:an?\s+)?(?:extra[\s-]?ordinary|special)\b",
    re.I)


def _har_ekstraordinaer(tekst):
    """Sier teksten at en utbetaling er ekstraordinær? Nektende form teller ikke."""
    if not tekst:
        return False
    return any(not _NEKTET_RE.search(tekst[max(0, m.start() - 60):m.start()])
               for m in _EKSTRA_RE.finditer(tekst))


_TILLEGG_RE = re.compile(
    r"\b(?:additional|supplement(?:al|ary)|tilleggs?)\s*(?:cash\s+)?"
    r"(?:dividends?|distributions?|utbytte|utdeling\w*)", re.I)


_EKSTRAORDINAERT_ORD_RE = re.compile(
    r"\b(?:extra[\s-]?ordinary|ekstraordin\w*)\s+(?:cash\s+)?(?:dividends?|utbytte)", re.I)


def _uten_tillegg(tekst, ticker):
    """Teksten uten ordene som er selskapets vanlige utdeling, ikke et engangsutbytte.

    Se TILLEGG_ER_ORDINAERT: «additional dividend» tas bort, og «special» og
    «extraordinary» står igjen, så et ekte engangsutbytte fra de samme
    selskapene blir fortsatt funnet. Se EKSTRAORDINAERT_ER_ORDINAERT:
    «extraordinary dividend» tas bort, og «special» står igjen.
    """
    if not tekst:
        return tekst
    if ticker in TILLEGG_ER_ORDINAERT:
        tekst = _TILLEGG_RE.sub(" ", tekst)
    if ticker in EKSTRAORDINAERT_ER_ORDINAERT:
        tekst = _EKSTRAORDINAERT_ORD_RE.sub(" ", tekst)
    return tekst


# Et engangsutbytte med beløpet rett etter, i løpende tekst: «an extraordinary
# dividend of NOK 1.50 per share» (Borgestad 685169), «an additional dividend of
# NOK 0.50 per share» (666876), «an extraordinary cash dividend of NOK 1.15 per
# share» (BEWI 685533). «per share» kreves, så en totalsum aldri leses som et
# beløp per aksje.
_EKSTRA_PROSA_BELOP_RE = re.compile(
    r"\b(?:extra[\s-]?ordinary|special|additional|supplement(?:al|ary)|one[\s-]?off|"
    r"one[\s-]?time|non[\s-]?recurring)\s+(?:cash\s+)?(?:dividends?|distributions?)\s+"
    r"(?:of\s+)?(NOK|USD|EUR|SEK|DKK|\$)\s*(\d+(?:[.,]\d+)?)\s+per\s+share", re.I)


def _ekstra_belop_i_prosa(tekst):
    """{(valuta, beløp)} for engangsutbytte nevnt med beløp per aksje i løpende tekst.

    Nektende form («will not pay an extraordinary dividend of …») teller ikke.
    """
    ut = set()
    for m in _EKSTRA_PROSA_BELOP_RE.finditer(tekst or ""):
        if _NEKTET_RE.search(tekst[max(0, m.start() - 60):m.start()]):
            continue
        kode = m.group(1).upper()
        belop = _tall(m.group(2))
        if belop and belop > 0:
            ut.add(("USD" if kode == "$" else kode, belop))
    return ut


# En pressemelding eller rapport uten ex-dato gjelder samme utbetaling som en
# «Key information»-melding med samme beløp innen så mange dager.
EKSTRA_PROSA_DAGER = 7


def ekstraordinaere_i_vindu(ticker, i_dag=None):
    """Utbetalingene i perioden som en utbyttemelding kaller ekstraordinære.

    Liste av ``{"ex_dato", "ekstra", "total", "valuta"}`` — tom når meldingene
    er lest og ingen sier det, ``UKJENT`` når de ikke kunne leses eller
    utstederen ikke har en eneste utbyttemelding i perioden. Bare titler som
    handler om utbytte eller utdeling åpnes, så «Extraordinary General
    Meeting» alene teller ikke.

    ``ekstra`` og ``total`` er beløpet i meldingens valuta, eller None når
    meldingen ikke lar oss lese det. Tre former gir et beløp:

    * **Hele meldingen gjelder engangsutbyttet** (tittelen sier det, og den
      har ett beløp). Frontline meldte 0,80 dollar i en egen melding, med
      samme ex-dato som kvartalsutbyttet på 2,61.
    * **Meldingen deler selv** i ordinært og ekstraordinært
      (`_parse_utbyttesplitt()`: KOG, HUNT, WAWI).
    * Totalen for en ex-dato er summen av ulike beløp i «Key
      information»-meldinger med den ex-datoen. Like beløp telles én gang,
      for WAWI sendte en «Clarification» med samme 0,61.

    En melding som ikke lar seg tallfeste, står igjen uten beløp, og da holder
    regelen seg unna. Unntaket er en melding fra samme dag som en tallfestet:
    det er pressemeldingen om den samme utbetalingen.
    """
    i_dag = i_dag or datetime.date.today()
    grense = (i_dag - datetime.timedelta(days=EKSTRA_VINDU_DAGER)).isoformat()
    lest = 0
    flagget = []
    belop_per_ex = {}
    # (meldingsdato, ex-dato, beløp, valuta) fra «Key information»-meldingene,
    # til å finne ex-datoen for en pressemelding som ikke har den selv.
    nokkelinfo = []
    try:
        for msg in _newsweb_meldinger(ticker):
            dato = (msg.get("publishedTime") or "")[:10]
            if dato < grense:
                break
            tittel = msg.get("title") or ""
            if not re.search(r"dividend|distribution|utbytte|utdeling|capital", tittel, re.I):
                continue
            lest += 1
            tekst = _newsweb_tekst(msg.get("messageId")) or ""
            utb = [u for u in _parse_utbetalinger(tekst) if u["ex_dato"]]
            if "key information" in tittel.lower():
                for u in utb:
                    if u["belop"]:
                        belop_per_ex.setdefault((u["ex_dato"], u["valuta"]), set()).add(u["belop"])
                        nokkelinfo.append((dato, u["ex_dato"], u["belop"], u["valuta"]))
            i_tittel = _har_ekstraordinaer(_uten_tillegg(tittel, ticker))
            if not (i_tittel or _har_ekstraordinaer(_uten_tillegg(tekst, ticker))):
                continue
            ex = utb[0]["ex_dato"] if len(utb) == 1 else None
            splitt = _parse_utbyttesplitt(tekst)
            prosa = _ekstra_belop_i_prosa(_uten_tillegg(tekst, ticker))
            if ex and splitt and splitt["ekstraordinaert"] > 0:
                flagget.append({"ex_dato": ex, "ekstra": splitt["ekstraordinaert"],
                                "total": splitt["ordinaert"] + splitt["ekstraordinaert"],
                                "valuta": splitt["valuta"], "melding_dato": dato})
            elif (ex and utb[0]["belop"] and len(_BLOKK_BELOP_RE.findall(tekst)) == 1
                  and (i_tittel or (utb[0]["valuta"], utb[0]["belop"]) in prosa)):
                # Hele meldingen gjelder engangsutbyttet: tittelen sier det,
                # eller teksten nevner det med nøyaktig meldingens beløp
                # («an additional dividend of NOK 0.50 per share», Borgestad 666876).
                flagget.append({"ex_dato": ex, "ekstra": utb[0]["belop"], "total": None,
                                "valuta": utb[0]["valuta"], "melding_dato": dato})
            else:
                flagget.append({"ex_dato": ex, "ekstra": None, "total": None, "valuta": None,
                                "melding_dato": dato, "_prosa": prosa if not utb else set()})
    except Exception as e:
        print(f"    Advarsel NewsWeb ekstraordinært utbytte [{ticker}]: {e}")
        return UKJENT
    if not lest:
        return UKJENT
    # En pressemelding eller rapport har ingen ex-dato, men nevner ofte
    # engangsutbyttet med beløp: «an extraordinary dividend of NOK 1.50 per
    # share» (Borgestad 685169), «Proposed extraordinary dividend of NOK 1.15
    # per share» (BEWI 685533). Har én «Key information»-melding fra de samme
    # dagene én ex-dato med nøyaktig det beløpet, gjelder de samme utbetaling.
    # Før 22.11.2026 sto slike funn uten beløp og stoppet regelen, og DNB-steget
    # så ikke at BEWIs kunngjorte 1,15 kr var et engangsutbytte.
    for f in flagget:
        prosa = f.pop("_prosa", set())
        if f["ekstra"] is not None or f["ex_dato"] or len(prosa) != 1:
            continue
        valuta, belop = next(iter(prosa))
        dm = datetime.date.fromisoformat(f["melding_dato"])
        treff = {(ex, v) for d, ex, b, v in nokkelinfo
                 if v == valuta and abs(b - belop) < 1e-6
                 and abs((datetime.date.fromisoformat(d) - dm).days) <= EKSTRA_PROSA_DAGER}
        if len(treff) == 1:
            f["ex_dato"], f["valuta"] = next(iter(treff))
            f["ekstra"] = belop
    for f in flagget:
        if f["ekstra"] is not None and f["total"] is None:
            f["total"] = round(sum(belop_per_ex.get((f["ex_dato"], f["valuta"]), ())), 4) or None
    # Rapporten, pressemeldingen og «Key information» om samme engangsutbytte
    # gir nå samme funn, og skal trekkes fra én gang.
    sett_ = set()
    unike = []
    for f in flagget:
        if f["ekstra"] is not None:
            nokkel = (f["ex_dato"], f["ekstra"], f["valuta"])
            if nokkel in sett_:
                continue
            sett_.add(nokkel)
        unike.append(f)
    flagget = unike
    # Et engangsutbytte omtales i flere meldinger enn den som tallfester det:
    # rapporten som varsler det, styrets pressemelding, godkjenningen og
    # ex-dagsmeldingen. Goodtech (2026): rapport 17.07, pressemelding 17.09,
    # «Key information» 18.09. Aker Solutions: ex-dagsmeldingen 17.04 etter
    # forslaget 18.03. Gjensidige: godkjenningen 10.02 etter meldingen 29.01.
    # Uten beløp kan disse ikke trekkes fra, og før 16.10.2026 stoppet hver av
    # dem regelen. En melding uten beløp innen EKSTRA_SAMME_SAK_DAGER fra en
    # tallfestet regnes nå som samme sak, så lenge den ikke selv har en annen
    # ex-dato — da er det en annen utbetaling, og den stopper regelen som før.
    tallfestet = [f for f in flagget if f["ekstra"] is not None]

    def samme_sak(u):
        du = datetime.date.fromisoformat(u["melding_dato"])
        for q in tallfestet:
            if abs((datetime.date.fromisoformat(q["melding_dato"]) - du).days) > EKSTRA_SAMME_SAK_DAGER:
                continue
            if u["ex_dato"] and q["ex_dato"] and abs(
                    (datetime.date.fromisoformat(u["ex_dato"])
                     - datetime.date.fromisoformat(q["ex_dato"])).days) > 3:
                continue
            return True
        return False

    return [f for f in flagget if f["ekstra"] is not None or not samme_sak(f)]


def annonsert_er_ekstraordinaer(ticker, ex_dato, i_dag=None):
    """Kaller en utbyttemelding utbetalingen med denne ex-datoen ekstraordinær?

    False også når meldingene ikke kunne leses: da gjør DNB-steget det samme
    som før, og regelen om betalt siste 12 mnd tar det senere.
    """
    if not ex_dato:
        return False
    funn = ekstraordinaere_i_vindu(ticker, i_dag)
    if funn is UKJENT:
        return False
    try:
        ex = datetime.date.fromisoformat(ex_dato)
    except ValueError:
        return False
    return any(f.get("ex_dato") and abs((datetime.date.fromisoformat(f["ex_dato"]) - ex).days) <= 3
               for f in funn)


def hele_engangsutbetalinger(funn):
    """Antall utbetalinger i `funn` som i sin helhet er engangsutbytte.

    En hel engangsutbetaling er en egen utbetaling i vinduet og skal ut av
    antallet når beløpet trekkes fra. Goodtech betalte 0,50 ordinært og 2,00
    som tillegg: to utbetalinger, men én i året. Frontlines 0,80 lå i samme
    utbetaling som kvartalsutbyttet, og antallet står.
    """
    return sum(1 for f in funn or []
               if f.get("ekstra") and f.get("total") and f["ekstra"] >= f["total"] * 0.999)


def bare_engangsutbytte(a, funn, ekstra, i_dag=None):
    """Er alt som er betalt i runden engangsutbytte, etter selskapets egne meldinger?

    Borgestad betalte 0,50 kr i mars 2026, et «additional dividend» for 2024
    (666876), og 1,50 kr i november, et «extraordinary dividend» (685169).
    Det ordinære utbyttet for 2024 var 0,80 kr i mai 2025, og for 2025 vedtok
    generalforsamlingen ikke noe. Når begge engangsbeløpene trekkes fra, er
    ingenting igjen, og regelen for betalt årsrate sto over. Siden viste da
    fjorårets 0,80 kr (5,32 %) som løpende rate, et utbytte som ikke er betalt
    på 18 måneder (22.11.2026).

    True bare når hvert beløp er tallfestet (`ekstra` fra ekstra_i_kroner()),
    hver utbetaling i runden er engangsutbytte i sin helhet, og ingen annen
    utbetaling er kunngjort. Ren funksjon.
    """
    i_dag = i_dag or datetime.date.today()
    betalt = a.get("utbytte_12m") or 0
    n = a.get("utbytte_12m_antall") or 0
    if betalt <= 0 or n <= 0 or not ekstra or ekstra < betalt * 0.999:
        return False
    if hele_engangsutbetalinger(funn) < n:
        return False
    ann_ex = a.get("annonsert_ex") or ""
    if a.get("annonsert_utbytte") and ann_ex >= i_dag.isoformat():
        d = datetime.date.fromisoformat(ann_ex)
        if not any(f.get("ex_dato")
                   and abs((datetime.date.fromisoformat(f["ex_dato"]) - d).days) <= 3
                   for f in funn):
            return False
    return True


def bruk_bare_engangsutbytte(a):
    """Årsraten er 0 når alt som er betalt, er engangsutbytte. Muterer `a`.

    «Betalt siste 12 mnd» og historikken står. Merkelappen sier hvorfor
    (arsrate_merke()).
    """
    a["utbytte_per_aksje"] = 0.0
    a["utbytte_yield"] = 0.0
    a["arsrate_kilde"] = "kun_engangs"
    a.pop("arsrate_ekstra_trukket", None)
    a.pop("arsrate_antall", None)


def ekstraordinaer_i_vindu(ticker, i_dag=None):
    """True når en utbyttemelding fra perioden kaller en utbetaling ekstraordinær.

    False når meldingene er lest og ingen gjør det, ``UKJENT`` ellers.
    """
    funn = ekstraordinaere_i_vindu(ticker, i_dag)
    return funn if funn is UKJENT else bool(funn)


def ekstra_i_kroner(a, funn, toleranse_dager=3):
    """Kronebeløpet i 12-månedersvinduet som er engangsutbytte, eller None.

    Hver ekstraordinær utbetaling må ha et beløp, en total og en utbetaling i
    `utbytte_12m_liste` med samme ex-dato (± noen dager, Yahoo og Oslo kan
    skille seg). Kronene fordeles etter meldingens andel: Frontline 0,80 av
    3,41 dollar av 32,57 kroner. Mangler noe, er svaret None, og regelen
    holder seg unna som før — et gjettet fradrag er verre enn intet.
    """
    liste = a.get("utbytte_12m_liste")
    if not liste:
        return None
    trekk = 0.0
    for f in funn:
        if not (f.get("ex_dato") and f.get("ekstra") and f.get("total")):
            return None
        andel = f["ekstra"] / f["total"]
        if not 0 < andel <= 1:
            return None
        ex = datetime.date.fromisoformat(f["ex_dato"])
        treff = [b for b in liste
                 if abs((datetime.date.fromisoformat(b["ex_dato"]) - ex).days) <= toleranse_dager]
        if len(treff) != 1:
            return None
        trekk += treff[0]["belop"] * andel
    return round(trekk, 4)


def saerutbytte_i_vindu(a, toleranse_dager=3):
    """Særutbytte fra tickers.json i vinduet, i samme form som ekstraordinaere_i_vindu().

    Solstad Offshore betalte 0,30 dollar med ex-dato 6. november 2026, og
    0,12 av dem var et ekstraordinært utbytte etter salget av Normand Tonjer.
    Det står i presentasjonen (vedlegg til 685540, side 6 og 9), ikke i
    utbyttemeldingen (685547), så NewsWeb-oppslaget fant det aldri, og
    årsraten tok med hele utbetalingen (rapportbunken 22.11.2026). Et
    særutbytte som er kontrollert for hånd og står i `saerutbytte`, er et
    tallfestet engangsutbytte. `total` er utbetalingen i vinduet med samme
    ex-dato, så andelen blir kronene i særutbyttet delt på kronene i
    utbetalingen.
    """
    liste = a.get("utbytte_12m_liste") or []
    ut = []
    for s_ in saerutbytter(a):
        ex = datetime.date.fromisoformat(s_["ex_dato"])
        treff = [b for b in liste
                 if abs((datetime.date.fromisoformat(b["ex_dato"]) - ex).days) <= toleranse_dager]
        if len(treff) != 1 or s_["belop"] > treff[0]["belop"] * 1.001:
            continue
        ut.append({"ex_dato": s_["ex_dato"], "ekstra": s_["belop"],
                   "total": treff[0]["belop"], "valuta": "NOK",
                   "melding_dato": s_["ex_dato"], "kilde": "saerutbytte"})
    return ut


def med_saerutbytte(funn, saer, toleranse_dager=3):
    """`funn` fra NewsWeb med særutbyttene fra tickers.json i stedet for sine egne.

    Et særutbytte i tickers.json er lest i selskapets kilde og tallfestet for
    hånd. Har NewsWeb et funn for samme ex-dato, byttes det ut, så samme
    utbetaling ikke trekkes fra to ganger og et funn uten beløp ikke stopper
    regelen.
    """
    if not saer:
        return funn

    def naer(f):
        if not f.get("ex_dato"):
            return False
        d = datetime.date.fromisoformat(f["ex_dato"])
        return any(abs((datetime.date.fromisoformat(s_["ex_dato"]) - d).days) <= toleranse_dager
                   for s_ in saer)

    return [f for f in funn if not naer(f)] + list(saer)


def fyll_total_fra_serie(a, funn, toleranse_dager=3):
    """Gir et engangsutbytte uten total den hele utbetalingen, når beløpene er like.

    Akastor meldte 0,40 kr som «Extraordinary cash dividend» (665497) i en
    egen melding uten «Key information» i tittelen, så totalen for ex-datoen
    ble aldri funnet, og regelen sto over (22.11.2026). Er meldingens beløp
    i kroner og lik Yahoos utbetaling med samme ex-dato (innen 1 %), er hele
    utbetalingen engangsutbyttet. Et beløp i en annen valuta, eller et beløp
    som bare er en del av utbetalingen, får ingen total, som før. Muterer
    `funn`.
    """
    liste = a.get("utbytte_12m_liste") or []
    for f in funn or []:
        if f.get("total") or not f.get("ekstra") or f.get("valuta") != "NOK" or not f.get("ex_dato"):
            continue
        ex = datetime.date.fromisoformat(f["ex_dato"])
        treff = [b for b in liste
                 if abs((datetime.date.fromisoformat(b["ex_dato"]) - ex).days) <= toleranse_dager]
        if len(treff) == 1 and abs(treff[0]["belop"] - f["ekstra"]) <= 0.01 * treff[0]["belop"]:
            f["total"] = f["ekstra"]
    return funn


def delt_arsutbytte(a, belop, ex_dato, slingring=RUNDE_SLINGRING_DAGER):
    """Årsraten når en årlig betaler deler utbyttet i to, ellers None.

    Vistin Pharma betalte 1,00 kr i mai 2026 og meldte 0,50 kr, «additional
    ordinary», med ex-dato 24. november (685078). Februarmeldingen (665600)
    planla «up to NOK 1.50» for 2025, «partly with NOK 1 in May and up to NOK
    0.50 in November». DNB-steget ganget det kunngjorte beløpet med
    frekvensen, én for en årlig betaler, så siden viste 0,50 kr og 2,63 %
    mot 1,00 kr betalt og 1,50 kr for året.

    For en årlig betaler er det kunngjorte beløpet hele årsraten bare når
    forrige utbetaling ligger et år bak. Ligger en utbetaling i vinduet
    mindre enn et år minus slingringen (320 dager, som i utbetalingsrunden)
    før den kunngjorte ex-datoen, er det andre del av samme år, og raten er
    summen: det som er betalt siden og det som er kunngjort. Det er det
    tolvmånedersvinduet vil vise på ex-dagen.

    Bare for en årlig betaler med utledet frekvens og minst én slik utbetaling;
    ellers None, og beløpet behandles som før. En `frekvens` satt for hånd i
    tickers.json (KOG, NORBT, SB68, SOAG) er et valg om hva et tillegg er, og
    da regnes tillegget ikke som del av årsraten. `belop` er det kunngjorte
    beløpet i kroner.
    """
    if (a.get("frekvens") != "Årlig" or a.get("ticker") in FREKVENS_OVERSTYRT
            or not belop or belop <= 0 or not ex_dato):
        return None
    try:
        ex = datetime.date.fromisoformat(ex_dato)
    except ValueError:
        return None
    sum_for = 0.0
    antall = 0
    for b in a.get("utbytte_12m_liste") or []:
        try:
            dager = (ex - datetime.date.fromisoformat(b["ex_dato"])).days
        except (KeyError, ValueError, TypeError):
            continue
        if 0 < dager < 365 - slingring and (b.get("belop") or 0) > 0:
            sum_for += b["belop"]
            antall += 1
    return round(sum_for + belop, 4) if antall else None


def uten_kommende_engangsfunn(a, funn):
    """Funnene uten dem som gjelder et engangsutbytte som ikke er betalt ennå.

    Hafnia meldte 18. november 2026 at selskapet vil dele ut et «Special
    Dividend» for tredje kvartal, helst som aksjer i TORM, og 25. november at
    valget og datoene kommer senest 9. desember (686775, 687340). Ingen av
    meldingene har beløp eller ex-dato, så de sto som funn uten beløp, og
    regelen for betalt årsrate sto ned. Siden falt fra 10,96 kr betalt siste
    12 mnd til fjorårets 3,93 kr (4,44 %), lavere enn én enkelt av de fire
    ordinære utbetalingene i vinduet.

    Et funn uten beløp og uten ex-dato fra en melding publisert etter den
    nyeste utbetalingen i `utbytte_12m_liste` kan ikke handle om en
    utbetaling i vinduet: det som er betalt, gikk ex før meldingen kom.
    Det tas bort. Et funn med ex-dato eller beløp, eller fra en melding fra
    før eller samme dag som den nyeste utbetalingen, står som før. Uten
    utbetalinger i vinduet endres ingenting. Ren funksjon.

    Målt 3.12.2026 over alle 155: bare HAFNIs to funn er av dette slaget.
    """
    if not funn:
        return funn
    datoer = [b.get("ex_dato") for b in a.get("utbytte_12m_liste") or [] if b.get("ex_dato")]
    if not datoer:
        return funn
    nyeste = max(datoer)
    return [f for f in funn
            if f.get("ekstra") is not None or f.get("ex_dato")
            or (f.get("melding_dato") or "") <= nyeste]


def _i_vinduet(a, ex_dato, toleranse_dager=3):
    """Har `utbytte_12m_liste` en utbetaling med denne ex-datoen (± noen dager)?"""
    if not ex_dato:
        return False
    try:
        ex = datetime.date.fromisoformat(ex_dato)
    except ValueError:
        return False
    for b in a.get("utbytte_12m_liste") or []:
        try:
            if abs((datetime.date.fromisoformat(b["ex_dato"]) - ex).days) <= toleranse_dager:
                return True
        except (KeyError, ValueError):
            continue
    return False


# Én utbetaling over denne andelen av det betalte siste 12 mnd er en
# engangsutdeling når summen også er over tre ganger beste hele år.
ENGANGS_ANDEL = 0.5


def betalt_kan_bli_arsrate(a, i_dag=None, min_avvik=BETALT_MIN_AVVIK):
    """Vilkår 1 og 3 over, uten nettverk. Avgjør om NewsWeb skal spørres.

    `min_avvik=0` sjekker alt unntatt avviket (se stor_enkeltutbetaling()).
    """
    i_dag = i_dag or datetime.date.today()
    pris = a.get("pris") or 0
    betalt = a.get("utbytte_12m") or 0
    vist = a.get("utbytte_per_aksje") or 0
    frekvens = a.get("frekvens")
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(frekvens)
    if pris <= 0 or betalt <= 0:
        return False
    if frekvens == "Uregelmessig":
        # Uten en rytme er det ingenting å telle utbetalingene mot, og det
        # betalte er det eneste tallet vi vet. WEST betalte i februar og
        # oktober 2026 etter to år uten utbytte, og Yahoos rate (én utbetaling)
        # ga 5,79 % mot 10,83 % betalt (18.10.2026).
        if (a.get("utbytte_12m_antall") or 0) < 1:
            return False
    elif not forventet or a.get("utbytte_12m_antall") != forventet:
        return False
    # Mer enn hele kursen på ett år er ikke en årsrate, uansett hva meldingen
    # kaller det.
    if betalt > pris:
        return False
    # Mer enn tre ganger selskapets beste hele år er en engangsutdeling også
    # når meldingen ikke sier det. GSF kalte salgsprovenyet fra Cermaq bare
    # «dividend», og betalt siste 12 mnd var 7,9 ganger det beste året før.
    # Krever minst to hele år med utbytte, ellers ville en ny betaler (BNOR,
    # PUBLI) blitt målt mot sitt første, halve år.
    per_ar = a.get("utbytte_per_ar") or {}
    tidligere = [v for v in per_ar.values() if v and v > 0] if isinstance(per_ar, dict) else []
    if len(tidligere) >= 2 and betalt > 3 * max(tidligere):
        # Bare når én utbetaling står for mesteparten av summen: GSF 100 % og
        # 2020 Bulkers 94 %. HSHP betalte 17,15 kr over tolv måneder (den
        # største 15 %) og SOFF 3,37 kr over fire (43 %); det er hevinger, og
        # vakten holdt dem på 3,53 og 0,71 % (20.10.2026).
        liste = a.get("utbytte_12m_liste") or []
        storst = max((x.get("belop") or 0 for x in liste), default=0)
        if not liste or storst > ENGANGS_ANDEL * betalt:
            return False
    # Et kunngjort, vedtatt utbytte som kommer, er ferskere enn vinduet. Står
    # det alt i vinduet, er det ikke kommende lenger: på ex-dagen har Yahoo
    # utbetalingen, og GOD ble stående med 26 % til dagen etter (16.10.2026).
    #
    # Unntak: selskapet erklærer utbyttet i en annen valuta, og kronebeløpet er
    # selskapets omregning for aksjene i VPS (BW LPG: USD 1,30, NOK 12,7189).
    # DNB-steget gjør bare et NOK-deklarert beløp om til en rate og lar Yahoos
    # NOK-tall stå for dollarutbytter (se main()), så ingen fersk rate står her
    # til å beskyttes. Sto regelen ned, ble Yahoos anslag værende i stedet for
    # det som er betalt. `annonsert_utland` med samme ex-dato er tegnet på det.
    # Før børsmeldingens prosabeløp ble lest (24.11.2026) fantes aldri begge
    # beløpene for samme ex-dato, så ingen annen aksje berøres.
    utland = a.get("annonsert_utland") or {}
    erklart_utenlands = bool(utland.get("belop")) and utland.get("ex") == a.get("annonsert_ex")
    #
    # En uregelmessig betaler har ingen ny rate å kunngjøre. Raten er det som er
    # betalt, og det kunngjorte kommer med på ex-dagen. Hunters 1,50 kr ble
    # vedtatt 31.12.2026 med ex-dato 5. januar, og raten falt til 0,30.
    if (a.get("annonsert_utbytte") and (a.get("annonsert_ex") or "") >= i_dag.isoformat()
            and frekvens != "Uregelmessig"
            and not a.get("ex_forbehold")
            and not _i_vinduet(a, a.get("annonsert_ex"))
            and not erklart_utenlands):
        return False
    # Avviket måles mot det minste av de to tallene, så 30 % betyr det samme
    # begge veier. Før 18.10.2026 ble det delt på det viste: en heving på 30 %
    # slo inn, men et vist tall 38 % over det betalte (STST, 7,15 mot 5,17)
    # ble 27,7 % og sto.
    return vist <= 0 or max(betalt, vist) / min(betalt, vist) - 1 >= min_avvik


# Én utbetaling som er minst så mye større enn en vanlig (årsraten delt på
# antallet), kan være et engangsutbytte som skjuler et kutt.
ENKELT_STOR = 1.25


def stor_enkeltutbetaling(a):
    """Har vinduet en utbetaling som er klart større enn én vanlig? Ren funksjon.

    Et engangsutbytte i summen kan skjule at det ordinære er lavere enn det
    som vises. Kongsberg betalte 5,70 kr i april 2026, 2,20 ordinært og 3,50
    særutbytte (665028), mot en vist rate på 4,40. Summen avviker 29,5 % og
    slapp aldri forbi 30 %-vilkåret, så NewsWeb ble ikke spurt. Uten
    særutbyttet er det 2,20, halvparten. Målt 21.11.2026 slipper dette sju
    aksjer til i tillegg (40 s), og ingen av dem flytter seg; å spørre for alle
    80 uten avvikskravet kostet 170 s per kjøring.
    """
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(a.get("frekvens")) or 1
    vist = a.get("utbytte_per_aksje") or 0
    storst = max((x.get("belop") or 0 for x in a.get("utbytte_12m_liste") or []), default=0)
    return vist > 0 and storst >= ENKELT_STOR * vist / forventet


def gjenopptatt_etter_pause(a, i_dag=None):
    """Kom utbetalingene i vinduet etter et helt år uten utbytte? Ren funksjon.

    True når fjoråret er registrert med 0 og selskapet har betalt før det.
    En slik utbetaling kan like gjerne være et engangsutbytte som starten på
    en ny rytme. BEWI betalte ikke noe i 2023, 2024 eller 2025, og 1,15 kr
    med ex-dato 2. desember 2026 var et ekstraordinært utbytte (685533,
    685546). Før ex-dagen var vinduet tomt, frekvensen ble utledet til
    «Uregelmessig», og NewsWeb ble spurt. Med utbetalingen i vinduet ble den
    «Årlig», det betalte var lik det viste, og NewsWeb ble aldri spurt, så
    siden viste 6,24 % som løpende rate (/status 04.12.2026).

    Et selskap med sitt første utbytte i år er ikke med: det har ingen pause,
    og de fire som var der 04.12.2026 (ENDUR, SNTIA, SWON, DELIA) hadde ikke
    noe å gjenoppta.
    """
    i_dag = i_dag or datetime.date.today()
    datoer = [x.get("ex_dato") or "" for x in a.get("utbytte_12m_liste") or []]
    siste = max(datoer, default="")
    fjor = referanseaar(datetime.date.fromisoformat(siste) if siste else None, i_dag)
    per_ar = a.get("utbytte_per_ar") or {}
    forste = a.get("utbytte_forste_ar")
    if not isinstance(per_ar, dict) or not forste or forste >= fjor:
        return False
    if str(fjor) not in per_ar or (per_ar.get(str(fjor)) or 0) > 0:
        return False
    return (a.get("utbytte_12m") or 0) > 0


def flere_enn_frekvensen(a):
    """Har runden flere utbetalinger enn frekvensen sier? Ren funksjon.

    Eieren 08.12.2026: frekvensen følger det selskapet selv sier, og det som
    kommer i tillegg, regnes som ekstra. Cambi og Bouvet betaler et ordinært
    utbytte om våren og et tilleggsutbytte om høsten for samme regnskapsår
    (685509, 685523), og ingen av dem kaller det halvårlig. Som «Årlig» har
    runden to utbetalinger, regelen for betalt årsrate krever like mange som
    frekvensen, og NewsWeb ble aldri spurt om tillegget. `a` er raden med
    runden (med_runde()). Uregelmessig har ingen forventet telling.
    """
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(a.get("frekvens"))
    return bool(forventet) and (a.get("utbytte_12m_antall") or 0) > forventet


def sporre_om_engangsutbytte(aksje, kandidat, saer=None, i_dag=None):
    """Skal NewsWeb spørres om engangsutbytte i vinduet? Ren funksjon.

    `kandidat` er raden med runden i stedet for vinduet (med_runde()), `saer`
    særutbyttet fra tickers.json i vinduet (saerutbytte_i_vindu()). Spørsmålet
    koster tid hver kjøring, så det stilles bare når svaret kan flytte tallet:

    * summen alene oppfyller vilkårene (30 % avvik);
    * yielden er så høy at et engangsutbytte kan ligge i den (WAWI);
    * én utbetaling er så stor at den kan skjule et kutt (KOG);
    * et særutbytte fra tickers.json ligger i vinduet (SOFF);
    * en uregelmessig betaler har utbetalinger i vinduet (WEST, HUNT);
    * utbetalingene kom etter et helt år uten utbytte (BEWI,
      gjenopptatt_etter_pause());
    * runden har flere utbetalinger enn frekvensen (CAMBI, BOUV,
      flere_enn_frekvensen()).
    """
    if betalt_kan_bli_arsrate(kandidat, i_dag):
        return True
    if (aksje.get("utbytte_yield") or 0) >= HOY_YIELD_FOR_SPLITT:
        return True
    if flere_enn_frekvensen(kandidat):
        return True
    if not betalt_kan_bli_arsrate(kandidat, i_dag, min_avvik=0):
        return False
    return bool(stor_enkeltutbetaling(kandidat) or saer
                or kandidat.get("frekvens") == "Uregelmessig"
                or gjenopptatt_etter_pause(kandidat, i_dag))


def bruk_betalt_som_arsrate(a, ekstra=0.0):
    """Setter årsraten til det som er betalt siste 12 mnd. Muterer `a`.

    `ekstra` er engangsutbytte i vinduet, i kroner (ekstra_i_kroner()). Det
    trekkes fra, og `arsrate_ekstra_trukket` sier at det er gjort.
    """
    # Avviker runden fra det strenge vinduet, er tallet summen av de siste
    # utbetalingene, ikke «siste 12 mnd», og merkelappen må si det. SOFF hadde
    # fem utbetalinger i vinduet og fire i runden: 5,63 kr ved siden av en
    # tabell som sier 6,14 kr betalt siste 12 måneder.
    r = med_runde(a)
    belop = r["utbytte_12m"] - ekstra
    a["utbytte_per_aksje"] = round(belop, 2)
    a["utbytte_yield"] = round(belop / a["pris"] * 100, 2)
    if r is a:
        a["arsrate_kilde"] = "betalt_12m"
        a.pop("arsrate_antall", None)
    else:
        a["arsrate_kilde"] = "siste_utbetalinger"
        a["arsrate_antall"] = r["utbytte_12m_antall"]
    if ekstra:
        a["arsrate_ekstra_trukket"] = round(ekstra, 2)
    else:
        a.pop("arsrate_ekstra_trukket", None)


def merk_rate_lik_runden(a, toleranse=0.01):
    """Setter merkelappen når den viste raten alt er summen av runden. Muterer `a`.

    Tallet endres ikke. STST viste 5,17 kr, som er de fire siste
    utbetalingene, valgt av vakten i velg_arsrate(). Regelen for betalt
    årsrate slår da ikke inn (avviket er null), og kortet sa «annualisert»
    ved siden av en tabell med 3,78 kr betalt siste 12 måneder.

    Bare når runden avviker fra vinduet; ellers er «annualisert» og «betalt
    siste 12 mnd» samme tall, og merkelappen står som før.
    """
    r = med_runde(a)
    if r is a:
        return False
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(a.get("frekvens"))
    vist, summen = a.get("utbytte_per_aksje") or 0, r["utbytte_12m"]
    if not forventet or r["utbytte_12m_antall"] != forventet or summen <= 0 or vist <= 0:
        return False
    if abs(vist - summen) / summen > toleranse:
        return False
    a["arsrate_kilde"] = "siste_utbetalinger"
    a["arsrate_antall"] = r["utbytte_12m_antall"]
    return True


def arsrate_er_betalt(a):
    """Er årsraten det selskapet har betalt, ikke en annualisert rate?"""
    return a.get("arsrate_kilde") in ("betalt_12m", "siste_utbetalinger")


def _siste_utbetalinger_ledd(a):
    """«de fire siste utbetalingene», eller «den siste utbetalingen»."""
    n = a.get("arsrate_antall") or 0
    return f"de {_antall_ord(n)} siste utbetalingene" if n > 1 else "den siste utbetalingen"


def arsrate_merke(a, o=None):
    """Merkelappen ved «Utbytte/aksje» når raten er det som er betalt. Ellers «».

    «siste 12 mnd» når runden er lik 12-månedersvinduet, «siste fire
    utbetalinger» når den ikke er det. Samme regel som arsrateMerke() i ui.js.
    """
    o = o or NB
    kilde = a.get("arsrate_kilde")
    if kilde == "betalt_12m":
        merke = o("siste 12 mnd")
    elif kilde == "siste_utbetalinger":
        n = a.get("arsrate_antall") or 0
        merke = o("siste {n} utbetalinger", n=o.antall(n)) if n > 1 else o("siste utbetaling")
    elif kilde == "kunngjort":
        return o("kunngjort utbetaling")
    elif kilde == "betalt_og_kunngjort":
        return o("betalt og kunngjort")
    elif kilde == "pause":
        # Uten merket sto «annualisert» ved siden av 0,00 NOK for en kvartalsvis betaler.
        return o("utdelinger på pause")
    elif kilde == "kun_engangs":
        # Borgestad (22.11.2026): alt betalt siste 12 mnd var engangsutbytte.
        return o("bare engangsutbytte siste 12 mnd")
    else:
        return ""
    return merke + (o(", uten engangsutbytte") if a.get("arsrate_ekstra_trukket") else "")


def _faq_arsrate_ledd(a, o=None):
    """«utbytte utbetalt de siste 12 månedene» og variantene, til FAQ-svaret."""
    o = o or NB
    kilde = a.get("arsrate_kilde")
    if kilde == "betalt_12m":
        ledd = o("utbetalt de siste 12 månedene")
    elif kilde == "siste_utbetalinger":
        ledd = o("fra ") + o.siste_utbetalinger(a)
    elif kilde == "kunngjort":
        return o("den kunngjorte utbetalingen")
    elif kilde == "betalt_og_kunngjort":
        return o("utbytte betalt siste 12 måneder pluss den kunngjorte utbetalingen")
    else:
        return o("annualisert utbytte")
    if a.get("arsrate_ekstra_trukket"):
        return o("ordinært utbytte {ledd}, uten engangsutbytte,", ledd=ledd)
    return o("utbytte {ledd}", ledd=ledd)


# Siste utbetaling for mer enn 15 måneder siden: utbyttet har stoppet. Femten,
# ikke tolv, fordi en årlig betaler kan gå ex noen uker senere enn året før.
STOPPET_DAGER = 456


def utbytte_stoppet(a, i_dag=None):
    """Har selskapet sluttet å betale, mens siden fortsatt viser en årsrate?

    REACH viste 6,99 % og MGN 3,6 % i oktober 2026; begge betalte sist i 2025.
    Vakten mot Yahoos rate bruker fjorårets total som fasit, og den sto igjen
    etter at utbyttet var borte. Valideringen meldte dem fra 24.09.2026.

    Krever datoen for siste utbetaling (`siste_utbytte_dato`) og ingen
    kunngjort ex-dato fram i tid. Uten datoen sier regelen ingenting.
    """
    i_dag = i_dag or datetime.date.today()
    if not (a.get("utbytte_per_aksje") or 0) > 0:
        return False
    siste = a.get("siste_utbytte_dato")
    if not siste:
        return False
    try:
        dager = (i_dag - datetime.date.fromisoformat(siste)).days
    except ValueError:
        return False
    if dager <= STOPPET_DAGER:
        return False
    return not (a.get("ex_dato") and a["ex_dato"] >= i_dag.isoformat())


def bruk_lopende_utbytte_fra(a, fra):
    """Nuller årsraten til selskapet har betalt etter `fra`. Muterer `a`.

    2020 Bulkers viste 11,62 % yield i oktober 2026: et regnestykke av
    månedsutbyttene og salgssummen fra skipene som var solgt. Selskapet som
    eier aksjen i dag, har ikke betalt noe. Så snart det betaler, med ex-dato
    fra og med `fra`, slutter dette å virke av seg selv, og de vanlige
    reglene tar over. Returnerer True når raten ble nullet.
    """
    if any((b.get("ex_dato") or "") >= fra for b in a.get("utbytte_12m_liste") or []):
        return False
    a["utbytte_per_aksje"] = 0.0
    a["utbytte_yield"] = 0.0
    a["arsrate_kilde"] = "ingen_lopende"
    a.pop("arsrate_ekstra_trukket", None)
    return True


def bruk_frekvens_fra(a, fra, i_dag=None):
    """Årsraten etter at selskapet har gått over til en ny frekvens. Muterer `a`.

    Medistim betalte årlig til og med mai 2026. En ekstraordinær
    generalforsamling 5. oktober ga styret fullmakt til kvartalsutbytte, og
    2,50 kr gikk ex 27. oktober (684699). Som «Halvårlig» viste siden 10,50 kr
    «siste 12 mnd», det årlige utbyttet for 2025 pluss det første kvartalet.
    Som «Kvartalsvis» valgte vakten i hent_aksje() fjorårets 6,00 kr (1,88 %),
    for vinduet har to utbetalinger og regelen for betalt årsrate krever fire.

    `fra` er ex-datoen for den første utbetalingen med ny frekvens, fra
    selskapets egen melding. Så lenge 12-månedersvinduet har en utbetaling fra
    før den datoen, er årsraten utbetalingene etter den, ganget opp til et år
    (det kortet kaller «annualisert»). Når den siste gamle utbetalingen er ute
    av vinduet, slutter dette å virke av seg selv. Det gjør ingenting før den
    første nye utbetalingen er gjort. Returnerer True når raten ble satt.
    """
    i_dag = i_dag or datetime.date.today()
    forventet = UTBETALINGER_PR_AAR.get(a.get("frekvens"))
    liste = a.get("utbytte_12m_liste") or []
    nye = [b for b in liste if (b.get("ex_dato") or "") >= fra]
    if not forventet or not nye or len(nye) == len(liste) or not a.get("pris"):
        return False
    belop = round(sum(b["belop"] for b in nye) / len(nye) * forventet, 2)
    a["utbytte_per_aksje"] = belop
    a["utbytte_yield"] = round(belop / a["pris"] * 100, 2)
    for k in ("arsrate_kilde", "arsrate_antall", "arsrate_ekstra_trukket"):
        a.pop(k, None)
    return True


def merk_kunngjort_rate(a, i_dag=None):
    """Merker en årsrate som er én kunngjort utbetaling. Muterer `a`.

    OKEA tar opp igjen kvartalsutbyttet med 2,00 kr og ex-dato 2. desember
    2026 (685403), etter ingen utbetaling i 2024 og 2025. Raten er det ene
    kunngjorte beløpet, ikke ganget opp (se DNB-steget i main()), og
    «annualisert» ved siden av ville sagt at 2,00 er et helt år. Tallet
    endres ikke.
    """
    i_dag = i_dag or datetime.date.today()
    if a.get("frekvens") not in UTBETALINGER_PR_AAR or a.get("arsrate_kilde"):
        return False
    if (a.get("utbytte_12m_antall") or 0) != 0:
        return False
    ann, upa = a.get("annonsert_utbytte") or 0, a.get("utbytte_per_aksje") or 0
    if ann <= 0 or abs(upa - ann) > 0.005 or (a.get("annonsert_ex") or "") < i_dag.isoformat():
        return False
    a["arsrate_kilde"] = "kunngjort"
    return True


def _utbetalinger_for_kunngjort(aksje, ex_dato, toleranse_dager=3):
    """Antall utbetalinger i vinduet som ikke er den kunngjorte selv.

    På ex-dagen har Yahoo alt utbetalingen som DNB fortsatt melder som
    kommende. OKEA gikk ex 2. desember 2026 med 2,00 kr, og kjøringen samme
    dag talte den som en tidligere utbetaling: vinduet var ikke tomt, så
    DNB-steget ganget 2,00 med fire og siden viste 8,00 kr og 17,09 % til
    neste kjøring. En utbetaling med ex-dato innen `toleranse_dager` fra den
    kunngjorte (samme toleranse som _i_vinduet()) telles derfor ikke. Uten
    liste brukes `utbytte_12m_antall`, som før.
    """
    liste = aksje.get("utbytte_12m_liste")
    if not liste:
        return aksje.get("utbytte_12m_antall") or 0
    try:
        ex = datetime.date.fromisoformat(ex_dato) if ex_dato else None
    except ValueError:
        ex = None
    n = 0
    for b in liste:
        try:
            if ex and abs((datetime.date.fromisoformat(b["ex_dato"]) - ex).days) <= toleranse_dager:
                continue
        except (KeyError, ValueError, TypeError):
            pass
        n += 1
    return n


def dnb_arsrate(aksje, dnb_belop, dnb_ex):
    """Årsraten av et beløp DNB har kunngjort: beløpet ganget med frekvensen.

    En årlig betaler som deler utbyttet i to får summen av det som er betalt
    siden og det kunngjorte (Vistin, se delt_arsutbytte()).
    """
    frekvens_map = {
        "Månedlig": 12, "Kvartalsvis": 4,
        "Halvårlig": 2, "Årlig": 1, "Uregelmessig": 1,
    }
    per_ar = frekvens_map.get(aksje.get("frekvens", ""), 1)
    # Uten en eneste utbetaling siste 12 mnd finnes ingen rytme
    # å gange opp etter. OKEA tar opp igjen kvartalsutbyttet med
    # 2,00 kr i desember 2026 og sier «minst 1,00 kr per kvartal»
    # for 2027 (685403, 685404). Som «Kvartalsvis» ble det 8,00 kr
    # og 17,4 %. Beløpet står som det er, merket «kunngjort
    # utbetaling» (merk_kunngjort_rate()).
    if not _utbetalinger_for_kunngjort(aksje, dnb_ex):
        per_ar = 1
    return delt_arsutbytte(aksje, dnb_belop, dnb_ex) or round(dnb_belop * per_ar, 4)


def merk_betalt_og_kunngjort(a, i_dag=None):
    """Merker en årsrate som er betalt siden og kunngjort, for en delt årsutbetaling.

    Tallet endres ikke (se delt_arsutbytte()). Uten merkelappen sto Vistins
    1,50 kr uforklart ved siden av «betalt siste 12 mnd» på 1,00 kr. Utleder
    alt fra raden, så en rate som er tilbakeført eller erstattet av et senere
    steg ikke får merket. Muterer `a`.
    """
    i_dag = i_dag or datetime.date.today()
    if a.get("arsrate_kilde") or a.get("ex_forbehold"):
        return False
    ann, ex = a.get("annonsert_utbytte") or 0, a.get("annonsert_ex") or ""
    if ann <= 0 or ex < i_dag.isoformat():
        return False
    delt = delt_arsutbytte(a, ann, ex)
    if not delt or abs((a.get("utbytte_per_aksje") or 0) - delt) > 0.005:
        return False
    a["arsrate_kilde"] = "betalt_og_kunngjort"
    return True


def merk_rate_lik_betalt(a, toleranse=0.01):
    """Merker en årsrate som er lik det som er betalt, når vinduet er et delår.

    Tallet endres ikke. En kvartalsvis betaler med én eller tre utbetalinger i
    vinduet kan ha en årsrate som er nøyaktig summen av dem: OKEA etter
    2. desember 2026, IWS med tre utbetalinger. «Annualisert» sier da at
    tallet er ganget opp til et år, og det er det ikke. «Siste 12 mnd» er det
    som er sant. Muterer `a`.
    """
    forventet = UTBETALINGER_PR_AAR.get(a.get("frekvens"))
    if not forventet or a.get("arsrate_kilde") or a.get("utbytte_runde"):
        return False
    n = a.get("utbytte_12m_antall") or 0
    betalt, upa = a.get("utbytte_12m") or 0, a.get("utbytte_per_aksje") or 0
    if not 0 < n < forventet or betalt <= 0 or abs(upa - betalt) / betalt > toleranse:
        return False
    a["arsrate_kilde"] = "betalt_12m"
    return True


def frekvens_label(dividends_per_year):
    """Estimer utbyttefrekvens basert på antall utbetalinger siste år."""
    if dividends_per_year >= 10:
        return "Månedlig"
    elif dividends_per_year >= 3:
        return "Kvartalsvis"
    elif dividends_per_year >= 2:
        return "Halvårlig"
    elif dividends_per_year >= 1:
        return "Årlig"
    return "Uregelmessig"


# Historisk yield over denne grensen regnes som ikke troverdig og utløser
# fallback til årets faktiske kurs. En reell utbytteaksje betaler ikke ut
# mer enn hele aksjekursen i løpet av ett år.
MAKS_TROVERDIG_HIST_YIELD = 100.0


def hent_historiske_utbytter(dividends, hist_prices, years=5, current_price=0.0):
    """Hent totalt utbytte og yield per kalenderår for siste N år.

    Yields beregnes normalt mot current_price (dagens kurs) for konsistens med
    den viste current yield: en investor som sammenligner «2023-yield» mot
    «yield i dag» sammenligner da mot samme prisbasis. Dette er et bevisst
    designvalg.

    Unntaket er aksjer der kursen har endret seg dramatisk. 2020 Bulkers
    handles til 3,74 kr og betalte 135,52 kr per aksje i 2026 — mot dagens
    kurs gir det en «yield» på 3623 %, som ikke er informativt under noen
    tolkning. Når dagens-kurs-basisen gir over MAKS_TROVERDIG_HIST_YIELD,
    faller vi derfor tilbake til aksjekursen ved utgangen av det året — altså
    den yielden en investor det året faktisk fikk. Da settes `yield_basis`
    til "arsslutt", slik at avviket er synlig i dataene og ikke skjult.

    Finnes ikke årets kurs (tom hist_prices), utelates yielden fra snittet
    heller enn å forurense det med et tall vi vet er feil. Utbyttebeløpet
    beholdes uansett — det er korrekt og brukes av søylediagrammet.
    """
    if dividends.empty:
        return [], 0.0

    current_year = datetime.datetime.today().year
    cutoff_year = current_year - years

    # Summer utbytter per kalenderår
    div_per_year = dividends.groupby(dividends.index.year).sum()
    # Månedene utbetalingene faller i. Historikken lagret bare år og beløp, så
    # spørsmålet «når på året får jeg betalt?» var ubesvarbart — det er 149 av
    # 160 aksjer som ikke har en annonsert dato på et gitt tidspunkt. Månedene
    # finnes i serien vi allerede summerer over; de ble bare kastet.
    mnd_per_ar = {}
    for _ts, _bel in dividends.items():
        if float(_bel) > 0:
            mnd_per_ar.setdefault(int(_ts.year), set()).add(int(_ts.month))
    div_per_year = div_per_year[
        (div_per_year.index > cutoff_year) & (div_per_year.index <= current_year)
    ]

    def _arsslutt_kurs(year):
        """Sluttkurs for det aktuelle året, eller None om vi ikke har den."""
        if hist_prices is None or hist_prices.empty or "Close" not in hist_prices.columns:
            return None
        year_hist = hist_prices[hist_prices.index.year == year]
        if year_hist.empty:
            return None
        kurs = float(year_hist["Close"].iloc[-1])
        return kurs if kurs > 0 else None

    historiske = []
    yields = []

    for year, total_div in div_per_year.items():
        year = int(year)
        total_div = float(total_div)
        if total_div <= 0:
            continue

        basis = "dagens_kurs"
        ref_price = current_price if current_price > 0 else None

        # Ingen dagens-kurs (f.eks. første fetch) → bruk årets kurs direkte
        if ref_price is None:
            ref_price = _arsslutt_kurs(year)
            basis = "arsslutt"

        if not ref_price or ref_price <= 0:
            continue

        year_yield = round((total_div / ref_price) * 100, 2)

        # Urimelig mot dagens kurs → prøv årets faktiske kurs i stedet
        if year_yield > MAKS_TROVERDIG_HIST_YIELD and basis == "dagens_kurs":
            aars_kurs = _arsslutt_kurs(year)
            if aars_kurs:
                year_yield = round((total_div / aars_kurs) * 100, 2)
                basis = "arsslutt"

        if year_yield > MAKS_TROVERDIG_HIST_YIELD:
            # Urimelig mot begge prisbasiser. Da er ikke problemet hvilken kurs
            # vi deler på — selve utbyttetallet fra Yahoo står ikke i forhold
            # til kursen (typisk manglende splittjustering). Å vise «3623 %»
            # er verre enn å vise ingenting, så yield settes til null.
            # Utbyttebeløpet beholdes: det brukes av søylediagrammet og er
            # riktig i seg selv.
            post = {"ar": year, "utbytte": round(total_div, 2), "yield": None}
            if mnd_per_ar.get(year):
                post["maaneder"] = sorted(mnd_per_ar[year])
            historiske.append(post)
            continue

        post = {"ar": year, "utbytte": round(total_div, 2), "yield": year_yield}
        if mnd_per_ar.get(year):
            post["maaneder"] = sorted(mnd_per_ar[year])
        if basis != "dagens_kurs":
            post["yield_basis"] = basis
        historiske.append(post)
        yields.append(year_yield)

    historiske.sort(key=lambda x: x["ar"])
    if yields:
        snitt_yield = round(sum(yields) / len(yields), 2)
    elif historiske:
        # Utbytter finnes, men ingen av yieldene er troverdige. 0.0 ville lest
        # som «betaler ingenting», noe som er direkte feil — None sier ærlig at
        # vi ikke har et tall. (Aksjer helt uten utbytte returnerer 0.0 over.)
        snitt_yield = None
    else:
        snitt_yield = 0.0
    return historiske, snitt_yield


def vekst_periode(a, i_dag=None):
    """(første år, beløp, siste år, beløp) som `utbytte_vekst_5ar` er regnet over.

    beregn_utbytte_vekst() flytter første år ett år fram når det har flere
    utbetalinger enn vanlig, så vinduet er fire eller fem år (HUNT: 2022–2025).
    Vinduet finnes igjen ved å regne raten for begge mulige startår og ta det
    som gir den lagrede verdien. Uten treff gir den None, og teksten nevner
    ingen periode. Brukt der en negativ rate tidligere sto som «samlet sett
    X % lavere i året enn for fem år siden» (ITERA 3,8 % mot faktisk 14,3 %,
    tallkontrollen 2026-12-21).
    """
    vekst = a.get("utbytte_vekst_5ar")
    if not vekst:
        return None
    siste = (i_dag or datetime.date.today()).year - 1
    per = ordinaer_per_ar(a)
    try:
        slutt = float(per.get(str(siste)) or 0)
    except (TypeError, ValueError):
        return None
    if slutt <= 0:
        return None
    for forste in (siste - 4, siste - 3):
        try:
            start = float(per.get(str(forste)) or 0)
        except (TypeError, ValueError):
            continue
        if start <= 0:
            continue
        rate = ((slutt / start) ** (1 / (siste - forste)) - 1) * 100
        if abs(round(rate, 1) - float(vekst)) <= 0.15:
            return forste, start, siste, slutt
    return None


def _samlet_endring(periode):
    """Samlet endring i prosent fra første til siste år i perioden."""
    forste, start, siste, slutt = periode
    return (slutt / start - 1) * 100


def beregn_utbytte_vekst(dividends, years=5, i_dag=None):
    """CAGR for utbyttet mellom første og siste *hele* kalenderår i vinduet.

    Returnerer 0.0 når det ikke lar seg beregne — samme betydning som før,
    og appen viser «—» for 0.

    Den gamle versjonen tok et vindu på 5 × 365 dager bakover og summerte per
    kalenderår, så både første og siste år var *delår*. Siste år var alltid
    inneværende år, betalt så langt. Telenor, som har hevet utbyttet hvert
    år (9,00 → 9,60), fikk −14,4 % per år fordi et fullt 2022 ble målt mot
    et 2026 med bare maiutbetalingen. Toppliste-siden «best utbyttevekst»
    ble ledet av CMB.TECH med +1 600 % per år — én betaling i 2025 mot tre
    hittil i 2026 (2026-10-06).

    Første år flyttes ett år fram når det har flere utbetalinger enn
    selskapet pleier (median per år). Det er etterslepet fra 2021, da
    bankene fikk betale utsatt utbytte: DNB betalte to års utbytte i 2021,
    og et 2021 på 17,40 ga DNB −0,9 % per år mot de faktiske 9,75 → 16,75.
    Siste år flyttes ikke — det er det nyeste vi vet.
    """
    if dividends.empty:
        return 0.0
    i_dag = i_dag or datetime.date.today()
    siste = i_dag.year - 1
    forste = siste - (years - 1)
    per_ar = {}
    for d, v in dividends.items():
        if forste <= d.year <= siste:
            per_ar.setdefault(d.year, []).append(float(v))
    if not per_ar:
        return 0.0
    antall = sorted(len(l) for l in per_ar.values())
    median = antall[(len(antall) - 1) // 2]
    if len(per_ar.get(forste, [])) > median:
        forste += 1
    start_val = sum(per_ar.get(forste, []))
    end_val = sum(per_ar.get(siste, []))
    if start_val <= 0 or end_val <= 0 or siste <= forste:
        return 0.0
    cagr = (end_val / start_val) ** (1 / (siste - forste)) - 1
    return round(cagr * 100, 1)


def _datoindeksert(serie):
    """Returner utbytteserien bare hvis den faktisk er indeksert på dato.

    yfinance gir av og til tilbake en ikke-tom serie med RangeIndex i stedet
    for DatetimeIndex. Seks steder i denne filen gjør da `dividends.index.tz`
    eller sammenligner indeksen med en dato, og alle kaster
    «'RangeIndex' object has no attribute 'tz'». Unntaket bobler ut av
    hent_aksje(), hele tickeren feiler, og pipelinen faller tilbake til
    forrige kjørings data — stille, for siden ser like fersk ut.

    Ni tickere (RANA, SRBNK, GOGL, FLNG, SBVG, WILS, DOF, KMCP, OTEC) hadde
    feilet slik hver eneste kjøring siden 11. august 2026 og ble servert med
    16 dager gamle tall. Uten dato på indeksen kan vi uansett ikke regne ut
    noe tidsbasert, så tom serie er det ærlige svaret.
    """
    import pandas as pd
    # Den tomme serien må selv ha DatetimeIndex. `pd.Series(dtype="float64")`
    # får en RangeIndex, og da kaster `dividends.index.tz` nøyaktig samme feil
    # som helperen skulle fjerne — den ene av de seks bruksstedene som ikke
    # ligger bak en `.empty`-sjekk. Det var grunnen til at første forsøk på
    # denne fiksen ikke hjalp: de samme sju tickerne feilet videre.
    tom = pd.Series(dtype="float64", index=pd.DatetimeIndex([]))
    if serie is None:
        return tom
    if not isinstance(serie.index, pd.DatetimeIndex):
        return tom
    return serie


def skjot_yahoo_serie(gammel, ny):
    """Yahoos serie under den gamle tickeren fram til den nye begynner, så den nye.

    2020 Bulkers ble AHTS Group og fikk tickeren AHTS 10.12.2026 (NewsWeb
    688442, samme ISIN). Yahoo la `AHTS.OL` opp som en ny serie fra 29.11.2026,
    uten ett eneste utbytte, mens historikken fra 2021 ble liggende under
    `2020.OL`, der kursen sto fast på 8,07 etter byttet. Med bare den nye
    tickeren mister siden kursgrafen og utbyttehistorikken og faller inn under
    uten_utbyttebevis(); med bare den gamle står kursen fast.

    `ticker_yf_historikk` i tickers.json sier hvor den eldre historikken ligger.
    Den nye serien vinner fra sin første dato, så kurs og nye utbytter kommer
    fra tickeren som handles. Virker for både Series og DataFrame.
    """
    import pandas as pd
    if gammel is None or len(gammel) == 0:
        return ny
    if ny is None or len(ny) == 0:
        return gammel
    if not (isinstance(gammel.index, pd.DatetimeIndex)
            and isinstance(ny.index, pd.DatetimeIndex)):
        return ny
    eldre = gammel[gammel.index < ny.index.min()]
    if len(eldre) == 0:
        return ny
    return pd.concat([eldre, ny]).sort_index()


def hent_aksje(meta):
    ticker_yf = meta["ticker_yf"]
    ticker = meta["ticker"]
    print(f"  Henter {ticker} ({ticker_yf})...")

    try:
        stk = yf.Ticker(ticker_yf)
        info = stk.info
        dividends = _datoindeksert(stk.dividends)
        # Historikk under en tidligere ticker (se skjot_yahoo_serie()).
        stk_gammel = None
        if meta.get("ticker_yf_historikk"):
            try:
                stk_gammel = yf.Ticker(meta["ticker_yf_historikk"])
                dividends = skjot_yahoo_serie(
                    _datoindeksert(stk_gammel.dividends), dividends)
            except Exception as gml_err:
                stk_gammel = None
                print(f"    Advarsel: fikk ikke historikk fra "
                      f"{meta['ticker_yf_historikk']} for {ticker}: {gml_err}")
        calendar = stk.calendar
        # Ujustert kurs til grafen (fikset 2026-09-26). history() justerer
        # som standard bakover for utbytte, og grafen viste dermed DNB til
        # 141 kr i oktober 2021, da aksjen ble omsatt for 206 — «+120 %» på
        # fem år mot faktiske +51 %. Kursgrafen skal vise kursen folk handlet
        # til. Resten av koden fikk den justerte kursen før, og får den
        # fortsatt, så ingen andre tall flytter seg med denne endringen.
        raa_kurs = None
        try:
            hist_prices = stk.history(period="5y", auto_adjust=False)
            if stk_gammel is not None:
                try:
                    hist_prices = skjot_yahoo_serie(
                        stk_gammel.history(period="5y", auto_adjust=False), hist_prices)
                except Exception as gml_err:
                    print(f"    Advarsel: fikk ikke kurshistorikk fra "
                          f"{meta['ticker_yf_historikk']} for {ticker}: {gml_err}")
            if "Close" in hist_prices.columns and "Adj Close" in hist_prices.columns:
                raa_kurs = hist_prices["Close"].copy()
                hist_prices["Close"] = hist_prices["Adj Close"]
        except Exception as hist_err:
            print(f"    Advarsel: kunne ikke hente historiske kurser for {ticker}: {hist_err}")
            import pandas as pd
            hist_prices = pd.DataFrame()
        # Samme forbehold som for utbytteserien: uten DatetimeIndex feiler
        # både årsgrupperingen i hent_historiske_utbytter() og avlesningen av
        # siste handelsdato.
        import pandas as _pd
        if not isinstance(hist_prices.index, _pd.DatetimeIndex):
            hist_prices = _pd.DataFrame()

        pris = safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
        if pris == 0.0:
            history = stk.history(period="1d")
            if not history.empty:
                pris = round(float(history["Close"].iloc[-1]), 2)

        # Tom respons er ikke en vellykket henting.
        #
        # Da RangeIndex-krasjen ble fikset, sluttet disse tickerne å kaste — men
        # Yahoo ga fortsatt ingenting, og resultatet ble lagret som «ok» med
        # kurs 0, yield 0 og tom historikk. Golden Ocean sto som «Uregelmessig
        # utbytte» uten direkteavkastning, og fordi ok=True var satt, kunne
        # verken mulig_avnotering eller navneendring slå ut. Et krasj er
        # dårlig; et stille nulltall som ser ut som ekte data er verre.
        #
        # Uten både navn og kurs har vi ikke noe å bygge en side av. Da skal
        # tickeren feile, slik at fallbacken beholder forrige kjørings tall og
        # varslingen trapper opp som normalt.
        yahoo_navn_raa = info.get("longName") or info.get("shortName") or ""
        if not yahoo_navn_raa and pris == 0.0:
            raise ValueError(
                "Yahoo returnerte verken selskapsnavn eller kurs — tom respons"
            )

        raw_div_rate = safe_float(info.get("dividendRate") or info.get("trailingAnnualDividendRate"))

        # Cross-valider mot faktiske utbetalinger
        # Bruker SISTE HELE KALENDERÅR som referanse (ikke trailing 12 mnd).
        # Trailing 12 mnd har kjent feil: for aksjer med betalinger i to valutaer
        # eller ved periodeveksling (f.eks. H2 forrige år + Q1 inneværende år)
        # summerer trailing 12 mnd betalinger fra ulike perioder og gir for høy verdi.
        today = datetime.datetime.today()
        last_complete_year = today.year - 1  # settes under, se referanseaar()

        # Dollarutbytte med kursen da aksjen gikk ex, ikke med dagens. Se
        # kommentaren over NORGES_BANK_USD_URL.
        dividends, utbytte_omregnet = regn_om_dollarutbytte(
            dividends, hent_norges_bank_usd(), UTBYTTEVALUTA.get(ticker),
            BELOP_FRA_MELDING.get(ticker))
        if utbytte_omregnet:
            print(f"    {ticker}: {utbytte_omregnet} dollarutbytter regnet om med "
                  f"Norges Banks kurs på ex-datoen")

        # Utbetalinger Oslo Børs har meldt ex-dato for, men som Yahoo mangler.
        # Før resten, så alle tallene under bygger på den samme serien. Se
        # kommentaren over SUPPLER_DAGER.
        utbytte_supplert = []
        if not dividends.empty:
            try:
                splitter = [d.date() for d in _datoindeksert(stk.splits).index]
            except Exception:
                splitter = []
            funn = newsweb_ex_meldinger(
                ticker, today.date(), [d.date() for d in dividends.index])
            # Det som ble lagt til før, prøves igjen med de samme vaktene. Har
            # Yahoo fått utbetalingen siden, faller den bort på datoen.
            for f in FORRIGE_SUPPLERT.get(ticker, []) + UTBETALINGER_FRA_MELDING.get(ticker, []):
                if f["ex_dato"] not in {g["ex_dato"] for g in funn}:
                    funn.append(f)
            dividends, utbytte_supplert = suppler_utbytteserie(
                dividends, funn, pris, today.date(), splitter)
            for s in utbytte_supplert:
                print(f"    {ticker}: la til {s['belop']} kr med ex-dato {s['ex_dato']} "
                      f"fra NewsWeb (mangler hos Yahoo)")

        # Kronebeløpet selskapet selv fastsatte, der Yahoo har et foreløpig
        # beløp. Se kommentaren over NOK_OMREGNING_AR_BAKOVER.
        utbytte_korrigert = []
        if not dividends.empty:
            dividends, utbytte_korrigert = korriger_med_nok_omregning(
                dividends, nok_omregninger(ticker, today.date()))
            dividends, fra_melding = bruk_belop_fra_melding(
                dividends, BELOP_FRA_MELDING.get(ticker))
            utbytte_korrigert += fra_melding
            for k in utbytte_korrigert:
                print(f"    {ticker}: {k['ex_dato']} rettet fra {k['yahoo']} til {k['belop']} kr "
                      f"(selskapets kronebeløp, NewsWeb {k['melding_id']})")

        if not dividends.empty:
            last_complete_year = referanseaar(dividends.index[-1].date(), today.date())
            tz = dividends.index.tz
            y_start = datetime.datetime(last_complete_year, 1, 1, tzinfo=tz) if tz else datetime.datetime(last_complete_year, 1, 1)
            y_end   = datetime.datetime(last_complete_year, 12, 31, tzinfo=tz) if tz else datetime.datetime(last_complete_year, 12, 31)
            last_year_divs = dividends[(dividends.index >= y_start) & (dividends.index <= y_end)]
            last_year_total = float(last_year_divs.sum()) if not last_year_divs.empty else 0.0

            # Trailing 12 mnd som sekundær referanse
            one_year_ago = today - datetime.timedelta(days=365)
            if tz:
                one_year_ago = one_year_ago.astimezone(tz)
            trailing_12m = dividends[dividends.index >= one_year_ago]
            trailing_annual = float(trailing_12m.sum()) if not trailing_12m.empty else 0.0
        else:
            last_year_total = 0.0
            trailing_annual = 0.0

        # Det selskapet faktisk har betalt — vises i egen boks ved siden av
        # hovedtallet, og brukes av valider_data.py til å fange et vist tall
        # som ligger over det som er utbetalt. Se utbytte_perioder().
        utbytte_12m, utbytte_12m_antall, utbytte_per_ar, utbytte_forste_ar = (
            betalt_fra_serie(dividends, today.date()))
        utbytte_12m_liste = betalinger_siste_12m(dividends, today.date())
        utbetalinger = utbetalinger_med_dato(dividends, today.date())
        # Runden er vinduet uten kanteffekten rundt årsdagen for en utbetaling
        # (se utbetalingsrunde()). Den teller for frekvensen og for reglene som
        # velger årsrate; det strenge vinduet over er det som vises som betalt.
        runde = runde_fra_serie(dividends, today.date())
        runde_sum = round(sum(b["belop"] for b in runde), 4)
        utbytte_runde = runde if runde != utbytte_12m_liste else []

        # Var fjoråret selskapets første år med utbytte, er det et delår og
        # ingen fasit. CMB.TECH gikk på Oslo Børs i august 2025 og hadde én
        # utbetaling det året, 0,48 kr — vakten valgte den, og siden viste
        # 0,24 % mot 4,1 % betalt siste 12 mnd. SOMA hadde tre av fire. Med 0
        # her blir referansen trailing 12 mnd (se også velg_arsrate()).
        if utbytte_forste_ar == last_complete_year:
            last_year_total = 0.0

        # Primær: sammenlign mot siste hele år (fanger opp WAWI-type periodestabling)
        ref = last_year_total if last_year_total > 0 else trailing_annual
        if ref > 0 and raw_div_rate > 0:
            avvik = abs(ref - raw_div_rate) / ref
            # Grensen er inklusiv. Med «> 0.5» avsto vakten ved nøyaktig 50 %,
            # og da overlevde Yahoos eget tall urørt: KOG hadde ref=4,40 og
            # rate=2,20 — presis 0,5 — så siden viste 2,20 og en yield på
            # 0,73 %. Samme felle som er dokumentert for payout_ratio, der
            # «> 500» slapp nøyaktig 500,0 % gjennom. Jo nærmere grensen et
            # tall ligger, jo mindre hjelp fikk leseren.
            if avvik >= 0.5:
                # Ved et kutt er fjoråret det gale tallet — se velg_arsrate().
                antall_12m = len(runde)
                frekv_nå = FREKVENS_OVERSTYRT.get(ticker) or frekvens_label(antall_12m)
                valgt = velg_arsrate(last_year_total, runde_sum, antall_12m, frekv_nå)
                kilde = f"{last_complete_year}-total" if valgt == last_year_total else "trailing 12 mnd (kutt)"
                print(f"    Advarsel: Yahoo dividendRate={raw_div_rate:.2f} avviker {avvik*100:.0f}% fra ref={ref:.2f}. Bruker {valgt:.2f} ({kilde}).")
                raw_div_rate = valgt
        elif ref > 0 and raw_div_rate == 0:
            # Yahoo svarer av og til uten rate (DNB, TEL, MOWI og EQNR 1.1.2027).
            # Et fullt vindu er det ferskeste vi vet; ellers referansen.
            raw_div_rate = rate_uten_yahoo(
                ref, runde_sum, len(runde), FREKVENS_OVERSTYRT.get(ticker) or frekvens_label(len(runde)))

        # Yahoo Finance returnerer av og til dividendRate som yield-prosent
        # (f.eks. 13.93) i stedet for absolutt beløp per aksje (f.eks. 7.10 NOK).
        # Deteksjon: hvis raw_div_rate / pris * 100 > 100 er det sannsynligvis
        # allerede en prosentsats → omregn til absolutt beløp.
        if pris > 0 and raw_div_rate > 0:
            tentativ_yield = (raw_div_rate / pris) * 100
            if tentativ_yield > 100:
                # dividendRate er sannsynligvis yield i prosent, ikke absolutt beløp
                utbytte_per_aksje = round(raw_div_rate * pris / 100, 2)
            else:
                utbytte_per_aksje = round(raw_div_rate, 2)  # Avrund alltid til 2 desimaler
        else:
            utbytte_per_aksje = round(raw_div_rate, 2)

        # Beregn yield fra pris og utbytte per aksje
        if pris > 0 and utbytte_per_aksje > 0:
            utbytte_yield = round((utbytte_per_aksje / pris) * 100, 2)
        else:
            raw = safe_float(info.get("dividendYield", 0))
            # dividendYield: desimal (0.069) → ×100, eller allerede prosent (6.9) → bruk direkte
            utbytte_yield = round(raw if raw > 1 else raw * 100, 2)

        # Siste faktiske utbytte
        # Fire desimaler, ikke safe_float()s to: DNO betalte 0,375 og PEN
        # 0,374, og siden viste 0,38 og 0,37 (tallkontrollen 05.10.2026).
        siste_utbytte = 0.0
        siste_utbytte_dato = None
        if not dividends.empty:
            _siste = float(dividends.iloc[-1])
            siste_utbytte = round(_siste, 4) if math.isfinite(_siste) else 0.0
            siste_utbytte_dato = dividends.index[-1].date().isoformat()

        # Antall utbetalinger i siste runde. Det strenge 12-månedersvinduet
        # ga Bouvet tre (november, mai, november) og dermed «Kvartalsvis».
        div_count = len(runde)
        frekvens = FREKVENS_OVERSTYRT.get(ticker) or frekvens_label(div_count)

        # Utbyttevekst 5 år CAGR
        utbytte_vekst_5ar = beregn_utbytte_vekst(dividends, years=5)

        # Historiske utbytter per år + snitt yield (beregnet mot dagens kurs)
        historiske_utbytter, snitt_yield_5ar = hent_historiske_utbytter(dividends, hist_prices, current_price=pris)

        # Ukentlig kurshistorikk siste 52 uker (for kursgraf)
        kurs_historikk = []
        if hist_prices is not None and not hist_prices.empty and "Close" in hist_prices.columns:
            try:
                # Ujustert kurs når vi har den. Mangler den, ingen graf —
                # en justert graf merket «kurs» er feilen vi rettet.
                if raa_kurs is None:
                    raise ValueError("mangler ujustert kurs")
                # Siste handelsdag i hver uke, med sin egen dato. resample("W")
                # merket punktet med ukens søndag, så grafen endte på en dato
                # som ikke hadde vært ennå (27.09 på en fredag 26.09).
                raa_kurs = raa_kurs.dropna()
                iso = raa_kurs.index.isocalendar()
                weekly = raa_kurs.groupby([iso.year.values, iso.week.values]).tail(1)
                kurs_historikk = [
                    {"d": str(idx.date()), "k": round(float(val), 2)}
                    for idx, val in weekly.tail(260).items()  # 5 år
                ]
            except Exception:
                pass

        # Antall år med utbytte (unike kalenderår med faktisk utbyttebetaling).
        # Et *antall*, ikke en rekke — se utbytterekke() for «år på rad».
        if not dividends.empty:
            ar_med_utbytte = int(dividends.index.year.nunique())
            utbytteaar = sorted({int(i.year) for i, v in dividends.items() if v and v > 0})
        else:
            ar_med_utbytte = 0
            utbytteaar = []

        # Ex-dato og betalingsdato
        ex_dato = None
        betaling_dato = None
        if isinstance(calendar, dict):
            ex_dato = format_dato(calendar.get("exDividendDate"))
            betaling_dato = format_dato(calendar.get("dividendDate"))
        # Oslo Børs bruker T+1-oppgjør (siden okt 2024). Yahoo Finance rapporterer
        # ex-datoer korrekt for norske aksjer — ingen +1-korreksjon nødvendig.

        # Neste kvartalsrapport ─ Kilde 1: Newsweb Oslo Børs (offisiell, primær)
        rapport_dato = hent_newsweb_rapport_dato(ticker)
        if rapport_dato:
            print(f"    Newsweb rapport_dato: {rapport_dato}")

        # Kilde 2: yfinance earnings_dates (fallback)
        if not rapport_dato:
            try:
                idag = datetime.datetime.today().date()
                ed = stk.earnings_dates
                if ed is not None and not ed.empty:
                    fremtidige = [
                        d.date() for d in ed.index
                        if hasattr(d, 'date') and d.date() > idag
                    ]
                    if fremtidige:
                        rapport_dato = min(fremtidige).strftime("%Y-%m-%d")
            except Exception:
                pass

        # Kilde 3: calendar["Earnings Date"] fra Yahoo Finance (siste fallback)
        if not rapport_dato and isinstance(calendar, dict):
            earnings = calendar.get("Earnings Date") or calendar.get("earningsDate")
            if isinstance(earnings, list) and earnings:
                rapport_dato = format_dato(earnings[0])
            elif earnings:
                rapport_dato = format_dato(earnings)

        # 52-ukers kurs
        hoy_52u = safe_float(info.get("fiftyTwoWeekHigh"))
        lav_52u = safe_float(info.get("fiftyTwoWeekLow"))

        # Markedsverdi i milliarder NOK
        mkt_cap = safe_float(info.get("marketCap"))
        if not mkt_cap:
            mkt_cap = markedsverdi_fra_fast_info(stk) or pris * ANTALL_AKSJER.get(ticker, 0)
        markedsverdi_mrd = round(mkt_cap / 1e9, 1)

        # Nøkkeltall
        pe_ratio = pe_fra_info(info)
        pb_ratio = safe_float(info.get("priceToBook"))
        # Foreløpig: main() setter den på nytt når årsraten er endelig. Yahoos
        # egen payoutRatio brukes ikke, se sett_payout().
        eps_12m = eps_fra_info(info)
        payout_ratio = payout_av(utbytte_per_aksje, eps_12m)

        valuta = info.get("currency", "NOK")

        # Sanity-sjekk: hvis yield er mer enn 3× historisk snitt-yield, bruk snitt i stedet
        # (beskytter mot Yahoo Finance-feil med trailingAnnualDividendRate)
        # Fallback: hvis snitt_yield_5ar=0 (tom hist_prices), bruk trailing 12 mnd yield.
        #
        # hent_historiske_utbytter() returnerer bevisst None når ingen historisk
        # yield er troverdig — «ukjent» er noe annet enn «null». Her må den
        # skilnaden bort igjen, ellers kaster `effective_snitt > 0` med
        # «'>' not supported between instances of 'NoneType' and 'int'» og tar
        # ned hele tickeren. Det var det som skjedde med OTEC.
        effective_snitt = snitt_yield_5ar or 0
        if effective_snitt == 0 and pris > 0 and trailing_annual > 0:
            effective_snitt = round(trailing_annual / pris * 100, 2)
        if effective_snitt > 0 and utbytte_yield > effective_snitt * 3:
            print(f"    Advarsel [{ticker}]: yield {utbytte_yield:.1f}% >> effektivt snitt {effective_snitt:.1f}% — bruker snitt")
            utbytte_yield = effective_snitt
            utbytte_per_aksje = round(pris * effective_snitt / 100, 2) if pris > 0 else 0

        # Snittet som vises, bygges fra hele år som tabellen «Faktisk betalt»
        # (sett_snitt_felter()). Det gamle fra hent_historiske_utbytter() er
        # brukt i kontrollene over og skal ikke vises (tallkontrollen 2026-10-12).
        _snitt = {"utbytte_12m": utbytte_12m, "utbytte_per_ar": utbytte_per_ar,
                  "utbytte_forste_ar": utbytte_forste_ar, "pris": pris,
                  "snitt_yield_5ar": snitt_yield_5ar}
        sett_snitt_felter(_snitt)
        snitt_yield_5ar = _snitt["snitt_yield_5ar"]
        snitt_yield_ar = _snitt.get("snitt_yield_ar")

        resultat = {
            "ticker": ticker,
            "navn": meta["navn"],
            "sektor": meta["sektor"],
            "bors": meta["bors"],
            "pris": pris,
            "52u_hoy": hoy_52u,
            "52u_lav": lav_52u,
            "markedsverdi_mrd": markedsverdi_mrd,
            "utbytte_per_aksje": utbytte_per_aksje,
            "utbytte_yield": utbytte_yield,
            "utbytte_vekst_5ar": utbytte_vekst_5ar,
            "payout_ratio": payout_ratio,
            "pe_ratio": pe_ratio,
            "pb_ratio": pb_ratio,
            "eps_12m": eps_12m,
            "ex_dato": ex_dato,
            "betaling_dato": betaling_dato,
            "rapport_dato": rapport_dato,
            "frekvens": frekvens,
            "ar_med_utbytte": ar_med_utbytte,
            "utbytteaar": utbytteaar,
            "siste_utbytte": siste_utbytte,
            "siste_utbytte_dato": siste_utbytte_dato,
            "utbytte_12m": utbytte_12m,
            "utbytte_12m_antall": utbytte_12m_antall,
            "utbytte_12m_liste": utbytte_12m_liste,
            "utbetalinger": utbetalinger,
            # Bare når runden avviker fra vinduet; tom liste ellers.
            "utbytte_runde": utbytte_runde,
            "utbytte_supplert": utbytte_supplert,
            "utbytte_korrigert": utbytte_korrigert,
            "utbytte_omregnet": utbytte_omregnet,
            "utbytte_per_ar": utbytte_per_ar,
            "utbytte_forste_ar": utbytte_forste_ar,
            "historiske_utbytter": historiske_utbytter,
            # Månedene aksjen pleier å betale i, utledet av historikken. Gir
            # svar for alle som har betalt før, ikke bare de få med annonsert
            # dato. Utledes hver kjøring, aldri skrevet én gang og lagret.
            "utbetalingsmaaneder": _typiske_utbetalingsmaaneder(historiske_utbytter),
            "snitt_yield_5ar": snitt_yield_5ar,
            "snitt_yield_ar": snitt_yield_ar,
            # lag_beskrivelse() henter kun det manuelt forfattede innledningsavsnittet
            # fra tickers.json (via _manuell_del) og bygger utbytteprofil- og
            # driver-avsnittene på nytt fra DENNE kjøringens tall. Uten dette fryser
            # yield, payout, vekst og historisk høyest/lavest til hva de var da
            # tickers.json sist ble skrevet — se CLAUDE.md om «Utdaterte nøkkeltall».
            "beskrivelse": lag_beskrivelse(
                {"ticker": ticker, "navn": meta["navn"], "sektor": meta["sektor"],
                 "bors": meta["bors"], "beskrivelse": BESKRIVELSER.get(ticker, "")},
                {"utbytte_yield": utbytte_yield, "snitt_yield_5ar": snitt_yield_5ar,
                 "ar_med_utbytte": ar_med_utbytte, "utbytteaar": utbytteaar,
                 "frekvens": frekvens,
                 "payout_ratio": payout_ratio, "markedsverdi_mrd": markedsverdi_mrd,
                 "utbytte_vekst_5ar": utbytte_vekst_5ar, "valuta": valuta,
                 "historiske_utbytter": historiske_utbytter}),
            "beskrivelse_intro": _redaksjonell_intro(ticker, meta["sektor"]),
            "beskrivelse_fakta": BESKRIVELSE_FAKTA.get(ticker, ""),
            "valuta": valuta,
            "kurs_historikk": kurs_historikk,
            "ask_egnet": ASK_EGNET.get(ticker, True),
            "inkorporeringsland": INKORPORERINGSLAND.get(ticker, "Norge"),
            "data_kilde": "yahoo",
        }

        # Lagres i aksjer.json så både SEO-siden og appen viser samme tekst,
        # bygget fra denne kjøringens tall. Erstatter ai_oppsummering, som var
        # frosset prosa med tall støpt inn.
        resultat["utbyttehistorikk_tekst"] = _lag_utbyttehistorikk_tekst(resultat)

        if bor_hente_utbyttesplitt(resultat):
            splitt = hent_utbyttesplitt(ticker, resultat)
            if splitt:
                resultat["utbyttesplitt"] = splitt
                print(f"    Utbyttesplitt: {splitt['ordinaert']} ordinært + "
                      f"{splitt['ekstraordinaert']} ekstraordinært")

        # Diagnostikk for sjekk_utdaterte.py. Yahoos eget selskapsnavn lagres
        # ikke i aksjer.json (der bruker vi navnet fra tickers.json), så uten
        # denne loggen ville en navneendring aldri blitt synlig.
        siste_handelsdato = None
        if hist_prices is not None and not hist_prices.empty:
            try:
                siste_handelsdato = str(hist_prices.index[-1].date())
            except (AttributeError, IndexError):
                pass
        HENTEDIAGNOSTIKK[ticker] = {
            "ok": True,
            "vart_navn": meta["navn"],
            "yahoo_navn": info.get("longName") or info.get("shortName") or "",
            "markedsverdi": mkt_cap or 0,
            "siste_handelsdato": siste_handelsdato,
        }
        return resultat

    except Exception as e:
        print(f"    FEIL for {ticker}: {e}")
        HENTEDIAGNOSTIKK[ticker] = {
            "ok": False,
            "vart_navn": meta["navn"],
            "yahoo_navn": "",
            "feilmelding": str(e)[:200],
        }
        return None


# ── VALIDERING ────────────────────────────────────────────────────────────────

def valider_aksje(a):
    """
    Kjør 5 valideringskontroller på en ferdig hentet aksje.
    Returnerer liste med advarselstrenger (tom = OK).

    Punkt 1: Yield-kryssvalidering
    Punkt 2: Pris-validering
    Punkt 3: Feltplausibilitet
    Punkt 4: Manglende kritiske felt
    (Punkt 5 er den strukturerte rapporten i main())
    """
    advarsler = []
    ticker = a.get("ticker", "?")

    def _tall(felt):
        """None-sikkert oppslag: felt kan finnes med verdi null (f.eks. fallback-data)."""
        v = a.get(felt)
        return v if isinstance(v, (int, float)) else 0

    # ── 1. Yield-kryssvalidering ──────────────────────────────────────────────
    pris = _tall("pris")
    upa  = _tall("utbytte_per_aksje")
    if pris > 0 and upa > 0:
        beregnet = (upa / pris) * 100
        lagret   = _tall("utbytte_yield")
        if lagret > 0:
            avvik_pct = abs(beregnet - lagret) / max(beregnet, 0.01) * 100
            if avvik_pct > 25:
                advarsler.append(
                    f"[1] Yield-avvik {_pst(avvik_pct, 0)}: "
                    f"beregnet {_pst(beregnet, 2)} vs lagret {_pst(lagret, 2)}"
                )

    # ── 2. Pris-validering ────────────────────────────────────────────────────
    if pris <= 0:
        advarsler.append(f"[2] Ugyldig pris: {pris}")
    elif pris > 100_000:
        advarsler.append(f"[2] Mistenkelig høy pris: {pris}")

    # ── 3. Feltplausibilitet ──────────────────────────────────────────────────
    payout = _tall("payout_ratio")
    pe     = _tall("pe_ratio")
    lav52  = _tall("52u_lav")
    hoy52  = _tall("52u_hoy")
    if payout > 300:
        advarsler.append(f"[3] Payout ratio ekstremt høy: {payout}%")
    if pe > 500:
        advarsler.append(f"[3] Mistenkelig høy P/E: {pe}")
    if _tall("utbytte_yield") > 80:
        advarsler.append(f"[3] Ekstremt høy yield: {a.get('utbytte_yield')}% — sjekk manuelt")
    if upa > 0 and pris > 0 and upa > pris:
        advarsler.append(
            f"[3] Utbytte/aksje ({upa}) > kurs ({pris}) — umulig"
        )
    if lav52 > 0 and hoy52 > 0 and lav52 > hoy52:
        advarsler.append(
            f"[3] 52u lav ({lav52}) > 52u høy ({hoy52}) — data-feil"
        )

    # ── 4. Manglende kritiske felt ────────────────────────────────────────────
    mangler = []
    if pris == 0:                       mangler.append("pris")
    if _tall("utbytte_yield") == 0:     mangler.append("utbytte_yield")
    if upa == 0:                        mangler.append("utbytte_per_aksje")
    if not a.get("ex_dato"):            mangler.append("ex_dato")
    if mangler:
        advarsler.append(f"[4] Manglende felt: {', '.join(mangler)}")

    return advarsler


def _generer_kurs_chart_svg(kurs_historikk, valuta="NOK"):
    """Lager et inline SVG linjediagram for kurshistorikk (Nordnet-stil)."""
    if not kurs_historikk or len(kurs_historikk) < 4:
        return ""

    priser = [p["k"] for p in kurs_historikk]
    datoer = [p["d"] for p in kurs_historikk]
    n = len(priser)
    min_p = min(priser)
    max_p = max(priser)
    rekkevidde = max_p - min_p or 1

    W, H = 600, 180
    pad_l, pad_r, pad_t, pad_b = 60, 12, 12, 30

    def sx(i):
        return pad_l + i / (n - 1) * (W - pad_l - pad_r)

    def sy(p):
        return pad_t + (1 - (p - min_p) / rekkevidde) * (H - pad_t - pad_b)

    # Bygg linjepunkter
    punkter = " ".join(f"{sx(i):.1f},{sy(p):.1f}" for i, p in enumerate(priser))

    # Fyll under linja
    fyll_punkter = (
        f"{sx(0):.1f},{H - pad_b} "
        + punkter
        + f" {sx(n-1):.1f},{H - pad_b}"
    )

    er_opp = priser[-1] >= priser[0]
    farge = "#3f8a63" if er_opp else "#bd534a"
    farge_lys = "rgba(63,138,99,0.15)" if er_opp else "rgba(189,83,74,0.12)"

    # Y-akse etiketter
    y_labels = ""
    for val in [min_p, (min_p + max_p) / 2, max_p]:
        y = sy(val)
        y_labels += (
            f'<text x="{pad_l - 5}" y="{y + 4:.1f}" '
            f'text-anchor="end" font-size="10" fill="var(--chart-label,#9ca3af)">'
            f'{format(int(val), ",").replace(",", chr(160))}</text>'
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - pad_r}" y2="{y:.1f}" '
            f'stroke="var(--chart-grid,#1f2937)" stroke-width="1" stroke-dasharray="3,4"/>'
        )

    # X-akse etiketter (6 jevnt fordelte datoer)
    x_labels = ""
    indices = [int(i * (n - 1) / 5) for i in range(6)]
    for i in indices:
        d = datoer[i][5:]  # MM-DD
        d_norsk = d[3:5] + "." + d[:2]  # DD.MM
        x_labels += (
            f'<text x="{sx(i):.1f}" y="{H - 4}" '
            f'text-anchor="middle" font-size="10" fill="var(--chart-label,#9ca3af)">'
            f'{d_norsk}</text>'
        )

    endring = ((priser[-1] - priser[0]) / priser[0] * 100) if priser[0] else 0
    endring_tekst = f"{'▲' if er_opp else '▼'} {_pst(abs(endring), 1)} siste 52 uker"
    endring_farge = farge

    return f"""<div class="kurs-chart-wrap">
  <div class="kurs-chart-header">
    <span class="kurs-chart-naa">{_nf_kurs(priser[-1])} {valuta}</span>
    <span class="kurs-chart-endring" style="color:{endring_farge}">{endring_tekst}</span>
  </div>
  <svg viewBox="0 0 {W} {H}" style="width:100%;height:{H}px;display:block;" role="img"
       aria-label="Kursgraf siste 52 uker">
    <defs>
      <linearGradient id="kg-grad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="{farge}" stop-opacity="0.25"/>
        <stop offset="100%" stop-color="{farge}" stop-opacity="0"/>
      </linearGradient>
    </defs>
    {y_labels}
    <polygon points="{fyll_punkter}" fill="url(#kg-grad)"/>
    <polyline points="{punkter}" fill="none" stroke="{farge}" stroke-width="2"
              stroke-linejoin="round" stroke-linecap="round"/>
    <!-- Siste punkt markert -->
    <circle cx="{sx(n-1):.1f}" cy="{sy(priser[-1]):.1f}" r="4"
            fill="{farge}" stroke="var(--chart-bg,#111827)" stroke-width="2"/>
    {x_labels}
  </svg>
</div>"""


def pent_akse(min_, maks, maks_tikk=6):
    """Runde akseverdier, samme regel som pentAkse() i assets/ui.js.

    Steg 1, 2, 2,5 eller 5 ganger en tierpotens, den tetteste aksen med 3 til
    maks_tikk verdier. Kursgrafen på aksjesiden viste 226 / 340 / 454 og
    søylene 11,88 / 23,76 / 35,64, mens appen viste 200 / 300 / 400 / 500
    (designrunden 22.11.2026). Gir {fra, til, steg, verdier, desimaler}.
    """
    if not (math.isfinite(min_) and math.isfinite(maks)):
        return None
    if maks <= min_:
        d = abs(min_) * 0.05 or 1
        min_, maks = min_ - d, maks + d
    span = maks - min_
    tier0 = 10 ** (math.floor(math.log10(span)) - 1)
    best = None
    for t in (tier0, tier0 * 10):
        for f in (1, 2, 2.5, 5):
            steg = f * t
            fra = math.floor(min_ / steg + 1e-9) * steg
            til = math.ceil(maks / steg - 1e-9) * steg
            antall = round((til - fra) / steg) + 1
            if antall < 3 or antall > maks_tikk:
                continue
            if best is None or til - fra < best[1] - best[0] - 1e-12:
                best = (fra, til, steg, f)
    if best is None:
        best = (min_, maks, span / 4, 1)
    fra, til, steg, f = best
    desimaler = max(0, -math.floor(math.log10(steg) + 1e-9) + (1 if f == 2.5 else 0))
    verdier = []
    v = fra
    while v <= til + steg / 2:
        verdier.append(round(v, desimaler))
        v += steg
    return {"fra": round(fra, desimaler), "til": round(til, desimaler), "steg": steg,
            "verdier": verdier, "desimaler": desimaler}


def _generer_hist_chart(hist, valuta="NOK", sprak="nb"):
    """Lager et inline SVG søylediagram med Y-akse og hover-tooltip for historiske utbytter.

    sprak="en" gir den engelske aksjesiden samme diagram med engelsk tekst og
    tallformat (designreviewet 21.12.2026). Koordinatene er de samme."""
    if not hist or len(hist) < 2:
        return ""
    en = sprak == "en"
    if en:
        tall = lambda x, d: f"{float(x):,.{d}f}"
        prosent = lambda x, d: f"{float(x):.{d}f}%"
    else:
        tall, prosent = _nf, _pst

    sortert = sorted(hist, key=lambda x: x["ar"])
    maks = max(h["utbytte"] for h in sortert) or 1

    W, H = 420, 180
    pad_l, pad_r, pad_t, pad_b = 52, 12, 16, 32
    chart_w = W - pad_l - pad_r
    chart_h = H - pad_t - pad_b
    n = len(sortert)
    bar_w = max(8, min(36, int(chart_w / n) - 4))
    spacing = chart_w / n

    # Runde akseverdier fra 0, som i appen. Søylene skaleres mot aksens topp.
    akse = pent_akse(0, maks, 5)
    ticks = akse["verdier"]
    maks = akse["til"] or maks

    bars = []
    labels = []
    tooltips = []
    for i, h in enumerate(sortert):
        x = pad_l + spacing * i + spacing / 2
        bh = (h["utbytte"] / maks) * chart_h
        by = pad_t + chart_h - bh
        bars.append(
            f'<rect class="hbar" x="{x - bar_w/2:.1f}" y="{by:.1f}" '
            f'width="{bar_w}" height="{bh:.1f}" rx="3" fill="#2f7352" opacity="0.85"/>'
        )
        labels.append(
            f'<text x="{x:.1f}" y="{H - 6}" text-anchor="middle" '
            f'font-size="10" fill="#9ca3af">{h["ar"]}</text>'
        )
        # yield kan være None når tallet ikke er troverdig (se hent_historiske_utbytter)
        _y = h.get("yield")
        tip = f'{tall(h["utbytte"], 2)} {valuta}' + (f' · {prosent(_y, 1)} yield' if _y is not None else '')
        tooltips.append(
            f'<rect class="htip-bg" x="{min(x - 52, W - pad_r - 106):.1f}" y="{max(by - 28, 2):.1f}" '
            f'width="106" height="20" rx="4" fill="#111827" opacity="0" pointer-events="none"/>'
            f'<text class="htip-txt" x="{min(x, W - pad_r - 4):.1f}" y="{max(by - 13, 14):.1f}" '
            f'text-anchor="middle" font-size="10" fill="#f3f4f6" opacity="0" pointer-events="none">{tip}</text>'
            f'<rect class="htrig" x="{x - spacing/2:.1f}" y="{pad_t}" '
            f'width="{spacing:.1f}" height="{chart_h}" fill="transparent" '
            f'onmouseenter="showTip(this)" onmouseleave="hideTip(this)" data-i="{i}"/>'
        )

    y_ticks = []
    for t in ticks:
        y = pad_t + chart_h - (t / maks) * chart_h
        y_ticks.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - pad_r}" y2="{y:.1f}" '
            f'stroke="#e5e7eb" stroke-width="1" class="ytick"/>'
            f'<text x="{pad_l - 4}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="10" fill="#9ca3af">{tall(t, akse["desimaler"])}</text>'
        )

    svg = (
        f'<svg viewBox="0 0 {W} {H}" style="width:100%;max-width:{W}px;height:auto;display:block;margin-bottom:0.5rem;" '
        + (f'aria-label="Dividends per share in {valuta}">' if en
           else f'aria-label="Historiske utbytter per aksje i {valuta}">')
        + "".join(y_ticks)
        + "".join(bars)
        + "".join(labels)
        + "".join(tooltips)
        + f'<text x="{pad_l - 36}" y="{pad_t + chart_h/2:.1f}" text-anchor="middle" '
        f'font-size="10" fill="#9ca3af" transform="rotate(-90,{pad_l - 36},{pad_t + chart_h/2:.1f})">'
        + f'{valuta} {"per share" if en else "per aksje"}</text>'
        + "</svg>"
        + """<script>
function showTip(el){var i=el.dataset.i,s=el.closest('svg'),bg=s.querySelectorAll('.htip-bg')[i],tx=s.querySelectorAll('.htip-txt')[i];bg.setAttribute('opacity','0.92');tx.setAttribute('opacity','1');}
function hideTip(el){var i=el.dataset.i,s=el.closest('svg'),bg=s.querySelectorAll('.htip-bg')[i],tx=s.querySelectorAll('.htip-txt')[i];bg.setAttribute('opacity','0');tx.setAttribute('opacity','0');}
</script>"""
    )
    return svg


def _nf(verdi, desimaler=1):
    """Formaterer et tall med norsk desimalskilletegn (komma).

    Sidene blandet tidligere «5.78%» fra f-strenger med «37,84 %» fra
    hardkodet tekst — punktum og komma om hverandre i samme setning.
    Brukes kun på brukervendte tall; SVG-koordinater skal fortsatt ha
    punktum, ellers blir path-attributtene ugyldige.
    """
    if verdi is None:
        return "—"
    return f"{verdi:.{desimaler}f}".replace(".", ",")


def _nf_tusen(verdi, desimaler=1):
    """Tall med norsk tusenskille: «1 022,7». Markedsverdien sto som «1022,7 mrd»."""
    if verdi is None:
        return "—"
    return f"{verdi:,.{desimaler}f}".replace(",", "\u00a0").replace(".", ",")


def _nf_kurs(verdi):
    """Kurs med norsk tusenskille og to desimaler: 1 434,00.

    Kurskortet brukte `{pris:,.0f}` — engelsk tusenskille og ingen desimaler.
    Aker ble «1,434 NOK», som på norsk leses som én krone og førti øre, og
    ALNG 3,37 ble avrundet til «3 NOK». Hardt mellomrom, så tallet ikke
    brytes over to linjer.
    """
    if verdi is None:
        return "—"
    return f"{verdi:,.2f}".replace(",", "\u00a0").replace(".", ",")


def ex_forbehold_gjelder(a, i_dag=None):
    """Generalforsamlingsdatoen når utbyttet ennå ikke er vedtatt, ellers None.

    Settes av NewsWeb-steget når meldingen tar forbehold om godkjenning og
    godkjenningsdatoen ikke er passert. Sjekkes på nytt ved bygging, så et
    felt fra en tidligere kjøring aldri henger igjen etter generalforsamlingen.
    GOD og HUNT sto med «kjøp innen … for å motta utbytte» uten forbehold om
    et utbytte generalforsamlingen ennå ikke hadde stemt over (2026-09-26).
    """
    g = a.get("ex_forbehold") if isinstance(a, dict) else None
    ex = a.get("ex_dato") if isinstance(a, dict) else None
    if not g or not ex:
        return None
    i_dag_iso = (i_dag or datetime.date.today()).isoformat()
    if ex < i_dag_iso:
        return None
    if g != "ukjent" and g < i_dag_iso:
        return None
    return g


def _forbehold_tekst(a, o=None):
    """«forutsatt at generalforsamlingen 15. okt 2026 godkjenner det», eller ''."""
    o = o or NB
    g = ex_forbehold_gjelder(a)
    if not g:
        return ""
    if g == "ukjent":
        return o("forutsatt at generalforsamlingen godkjenner det")
    return o("forutsatt at generalforsamlingen {g} godkjenner det", g=o.dato(g))


def _fmt_dato(iso):
    """Formaterer ISO-dato til lesbar norsk form, f.eks. 14. mars 2026."""
    if not iso:
        return "—"
    try:
        d = datetime.date.fromisoformat(iso)
        mnd = ["jan","feb","mar","apr","mai","jun","jul","aug","sep","okt","nov","des"]
        return f"{d.day}. {mnd[d.month-1]} {d.year}"
    except Exception:
        return iso


# ── Språket på aksjesiden (26.12.2026) ───────────────────────────────────────
class Sprak:
    """Ordene og tallformatet på aksjesiden. NB er norsk, engelsk.EN er engelsk.

    Funksjonene som skriver aksjesiden, tar `o` og skriver teksten slik:

        o("Yielden på {yield_} er nær sektorsnittet.", yield_=o.pst(yield_, 1))

    Den norske setningen er nøkkelen. På norsk brukes den som den er, og på
    engelsk slås den opp i scripts/aksjetekster_en.py. Reglene for hva siden
    sier, finnes dermed bare ett sted, og de to språkene kan ikke si ulike ting
    (eieren 26.12.2026: den engelske siden er bare en oversettelse).

    TestAksjetekster feiler når en setning her mangler på engelsk. Endrer du en
    norsk setning, må den engelske endres i samme commit.
    """

    kode = "nb"

    def mal(self, norsk):
        return norsk

    def __call__(self, norsk, **verdier):
        t = self.mal(norsk)
        return t.format(**verdier) if verdier else t

    def pst(self, x, d=2):
        return _pst(x, d)

    def nf(self, x, d=2):
        return _nf(x, d)

    def tusen(self, x, d=0):
        return _nf_tusen(x, d)

    def dato(self, iso):
        return _fmt_dato(iso)

    def dato_lang(self, d):
        return _dato_lang(d)

    def kort_dag(self, d):
        """«12. feb»"""
        return _fmt_dato(d.isoformat()).rsplit(" ", 1)[0]

    def lang_dag(self, d):
        """«12. februar»"""
        return f"{d.day}. {MAANEDSNAVN[d.month]}"

    def maaned(self, m):
        return MAANEDSNAVN[m]

    def maaneder(self, liste):
        return _maaneder_tekst(liste)

    def ganger(self, n):
        return _ganger(n)

    def antall(self, n):
        return _antall_ord(n)

    def snitt(self, a):
        return snitt_navn(a)

    def siste_utbetalinger(self, a):
        return _siste_utbetalinger_ledd(a)

    def registrert(self, land):
        return _registrert_i(land)

    def navn(self, a):
        return a.get("navn") or a.get("ticker") or ""

    def sektor(self, s):
        return s

    def frekvens(self, f):
        return f

    def frekvens_adj(self, f):
        return f

    def land(self, land):
        return land

    def hendelse(self, a):
        return a["hendelse"]["tekst"].strip()

    def belop(self, x, valuta="NOK"):
        return f"{_nf(x, 2)} {valuta}"

    def spenn(self, fra, til, valuta):
        return f"{_nf(fra, 2)} – {_nf(til, 2)} {valuta}"

    def kurs(self, pris, valuta):
        return (f'{_nf_kurs(pris) if pris else "—"}'
                f'<span class="kh-valuta">{valuta if pris else ""}</span>')

    def endring(self, e):
        return _endring_html(e)

    def aarsband(self, a, today=None):
        return lag_aarsband(a)

    def kalenderaar(self):
        return kalenderaar_tekst(datetime.date.today())

    def brodsmule(self, a):
        return brodsmule(sti_aksje(a.get("sektor") or "—", a["ticker"]))[0]

    def h1(self, a, today):
        return lag_aksje_h1(a, today)

    def ingress(self, a, today):
        return lag_aksje_ingress(a, today)

    def rapport(self, a, rapporter):
        """(boksen, tickeren rapportsiden ligger under)."""
        if not rapporter:
            return "", None
        return lag_rapport_boks(a, rapporter), _rapport_side_ticker(a["ticker"], rapporter)

    def faner(self, a, rapportside):
        return lag_aksje_faner(a["ticker"], rapportside)

    def om_selskapet(self, a):
        return _om_selskapet_html(a)

    def skatt_utenfor_norge(self, a):
        """Bare på engelsk: skatteråd til lesere i utlandet."""
        return ""

    def lenke(self, a):
        """(adresse, ekstra attributt, navn) for en aksje i «Andre aksjer»."""
        return f'/aksjer/{a["ticker"]}/', "", a["navn"]

    def sektorlenke(self, s):
        """«<a href=…>Energi</a>», eller navnet uten lenke når sektoren ikke har en side."""
        return f'<a href="/aksjer/sektor/{_sektor_slug(s)}/">{html.escape(s)}</a>'

    def markedsplass(self, aksjer):
        return markedsplass_tekst(aksjer)

    def rapport_lenke(self, a, r):
        """Lenken til én rapportoppsummering: «Equinor: 3. kvartal 2026»."""
        import kvartalsrapport as kr
        return (f'<a href="/aksjer/{html.escape(a["ticker"])}/rapporter/#{html.escape(kr.anker(r.get("periode")))}">'
                f'{html.escape(_kort_selskapsnavn(a["navn"]))}: {html.escape(kr.periode_tekst(r.get("periode")))}</a>')

    def liste_lenke(self, a):
        """(adresse, ekstra attributt, kort navn) for en aksje i de små tabellene."""
        return f'/aksjer/{a["ticker"]}/', "", html.escape(_kort_selskapsnavn(a.get("navn") or "") or a["ticker"])

    def ukedag(self, d):
        """«tir. 29. des»"""
        return _kort_dato(d)

    def lang_ukedag(self, d):
        """«onsdag 23. desember»"""
        return f"{_UKEDAG_LANG[d.weekday()]} {d.day}. {_MND_LANG[d.month - 1]}"

    def hentet(self, tid):
        """«tor. 26. nov kl. 20.57», eller "" uten gyldig tidspunkt."""
        return _hentet_oslo(tid)

    def kr(self, x):
        return _belop_tekst(x)

    def dagsendring(self, pct):
        return tett_endring_celle({"pct": pct})

    def artikkel(self, slug):
        """Adressen til en artikkel, eller None når den ikke finnes på språket."""
        return slug

    def mininav(self, a):
        sektor = a.get("sektor") or "—"
        skille = '\n    <span style="color:#9ca3af;">·</span>\n    '
        return skille.join([
            f'<a href="/aksjer/sektor/{_sektor_slug(sektor)}/">← Alle {sektor}-aksjer</a>',
            '<a href="/utbyttekalender/">Utbyttekalender</a>',
            '<a href="/verktoy/kalkulator/">Kalkulator</a>',
            '<a href="/aksjer/hoyest-utbytte/">Høyest yield</a>'])

    def sist_oppdatert(self, a):
        return sist_oppdatert_html(a)


NB = Sprak()


# ── Børsdager på Oslo Børs ───────────────────────────────────────────────────
# «Kjøp innen» ble regnet som dagen før ex-datoen. For en ex-dato på mandag ga
# det søndag, og IWS' egen melding sier «Last day including right: 4 September
# 2026» om ex-datoen mandag 7. september (rettet 19.10.2026). Den siste dagen
# med rett er forrige børsdag, og da må helger og børsens fridager hoppes over.

def _paaskedag(aar):
    """Første påskedag i den gregorianske kalenderen (Meeus/Jones/Butcher)."""
    a, b, c = aar % 19, aar // 100, aar % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mnd = (h + l - 7 * m + 114) // 31
    dag = (h + l - 7 * m + 114) % 31 + 1
    return datetime.date(aar, mnd, dag)


def borsfridager(aar):
    """Hverdager Oslo Børs er stengt.

    Kontrollert mot Euronexts handelskalender for 2026: 1. januar, skjærtorsdag,
    langfredag, 2. påskedag, 1. mai, Kristi himmelfartsdag, 2. pinsedag, 24., 25.
    og 31. desember. 17. mai og 26. desember falt på helg det året, men børsen er
    stengt de dagene når de er hverdager.
    """
    p = _paaskedag(aar)
    fast = {(1, 1), (5, 1), (5, 17), (12, 24), (12, 25), (12, 26), (12, 31)}
    dager = {datetime.date(aar, m, d) for m, d in fast}
    dager |= {p + datetime.timedelta(days=n) for n in (-3, -2, 1, 39, 50)}
    return dager


def er_borsdag(d):
    return d.weekday() < 5 and d not in borsfridager(d.year)


def forrige_borsdag(d):
    """Siste børsdag før `d`: for en ex-dato, siste dag å kjøpe med rett på utbyttet."""
    d = d - datetime.timedelta(days=1)
    while not er_borsdag(d):
        d -= datetime.timedelta(days=1)
    return d


# ── Gamle tall for én aksje ──────────────────────────────────────────────────
# Når Yahoo ikke svarer for en ticker, bruker datajobben forrige kjørings rad,
# og siden så like fersk ut som de andre. Ni tickere sto slik med 16 dager
# gamle tall i august 2026 uten at noe sa fra. `hentet` settes på hver rad
# som hentes, og følger raden når den gjenbrukes, så siden kan si hvor gamle
# tallene er. Regelen finnes også som tallUtdatert() i assets/app.js.
UTDATERT_BORSDAGER = 2


def _oslo_tidspunkt(tid):
    """Tidsstempel («2026-10-31T08:52:58Z») som tidspunkt i Oslo, ellers None."""
    if not tid:
        return None
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.fromisoformat(str(tid).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=datetime.timezone.utc)
        return t.astimezone(ZoneInfo("Europe/Oslo"))
    except (ValueError, TypeError):
        return None


def _kursdag(tid):
    """Børsdagen et tidsstempel gjelder, som kursdag() i app.js.

    Før kl. 09 i Oslo gjelder tallene forrige dag. En helg eller en fridag er
    siste børsdags: 25.12.2026 ble sluttkursene fra 23. desember ellers målt mot
    seg selv, og 153 av 155 aksjer viste 0,00 %.
    """
    t = _oslo_tidspunkt(tid)
    if t is None:
        return None
    d = t.date() - datetime.timedelta(days=1) if t.hour < 9 else t.date()
    return d if er_borsdag(d) else forrige_borsdag(d)


def _borsdager_mellom(fra, til):
    """Børsdager etter `fra`, til og med `til`, som borsdagerMellom() i app.js."""
    n, d = 0, fra
    while d < til:
        d += datetime.timedelta(days=1)
        if er_borsdag(d):
            n += 1
    return n


def tall_utdatert(a, data_tid=None):
    """Datoen (Oslo) tallene for aksjen sist ble hentet, når de er gamle.

    Gamle betyr at hentingen ligger minst UTDATERT_BORSDAGER børsdager bak
    datasettet: én mislykket kjøring, eller en hel dag, sier lite når jobben
    går fire ganger om dagen. Uten `hentet` på raden vet vi ingenting, og da
    sier funksjonen ingenting.
    """
    if not isinstance(a, dict):
        return None
    ref = DATA_SIST_OPPDATERT if data_tid is None else data_tid
    fra, til = _kursdag(a.get("hentet")), _kursdag(ref)
    if fra is None or til is None:
        return None
    if _borsdager_mellom(fra, til) < UTDATERT_BORSDAGER:
        return None
    return _oslo_tidspunkt(a.get("hentet")).date()


def _dato_lang(d):
    return f"{d.day}. {MAANEDSNAVN[d.month]} {d.year}"


def lag_utdatert_boks(a, o=None):
    """Gul boks øverst på aksjesiden når tallene for akkurat denne aksjen er gamle."""
    o = o or NB
    d = tall_utdatert(a)
    if not d:
        return ""
    import html as _html
    navn = _html.escape(o.navn(a) or o("aksjen"))
    return (
        o('<div class="delaar-seksjon utdatert-seksjon"><h2>Tallene for denne aksjen er ikke '
          'oppdatert</h2><p>Vi har ikke fått hentet nye tall for {navn} siden {d}. Kurs, '
          'direkteavkastning og nøkkeltall på denne siden er fra den dagen og kan være utdatert. '
          'Sjekk kursen hos Oslo Børs eller megleren din før du bruker tallene.</p></div>',
          navn=navn, d=o.dato_lang(d))
    )


def lag_kursvarsel(a):
    """Skjult avsnitt som assets/kursferskhet.js viser når sidas kurs er gammel.

    Aksjesidene er statiske. Stopper datajobben, står kursen fra siste
    kjøring, og ingenting på siden sier fra. Generatoren kan ikke vite når
    siden leses, så den skriver børsdagen kursen gjelder og børsens fridager,
    og skriptet sammenligner med klokka hos leseren. Uten dato ingen varsel.
    """
    kursdag = _kursdag((a or {}).get("hentet") or DATA_SIST_OPPDATERT)
    if kursdag is None:
        return ""
    fridager = sorted(d for aar in (kursdag.year, kursdag.year + 1)
                      for d in borsfridager(aar) if d >= kursdag)
    fri = ",".join(d.isoformat() for d in fridager)
    return (f'<p class="kurs-varsel" id="kurs-varsel" data-kursdag="{kursdag.isoformat()}" '
            f'data-fridager="{fri}" role="status" hidden></p>'
            '<script src="/assets/kursferskhet.js" defer></script>')


_GANGER_ORD = {1: "én gang", 2: "to ganger", 3: "tre ganger", 4: "fire ganger",
               5: "fem ganger", 6: "seks ganger", 7: "sju ganger", 8: "åtte ganger",
               9: "ni ganger", 10: "ti ganger"}


def _ganger(n):
    """«én gang», «to ganger» … Tall under elleve skrives med ord."""
    return _GANGER_ORD.get(n, f"{n} ganger")


def _lag_utbyttehistorikk_tekst(a, i_dag_ar=None, o=None):
    """Tolker aksjens EGEN utbyttehistorikk — form, stabilitet og yield mot eget snitt.

    Erstatter den tidligere «AI-oppsummering», som var frosset prosa med tall
    støpt inn: 42 av 139 hadde feil yield etter sju uker, og innholdet gjentok
    stort sett «Vurdering som utbytteaksje». Denne bygges fra tallene ved hver
    kjøring og er vinklet mot det de andre seksjonene ikke dekker — «Vurdering»
    sammenligner mot sektoren, denne mot aksjens egen historie.

    Inneværende år holdes utenfor mønsteranalysen. Raden er hittil-i-år og
    ville fått nesten hver eneste aksje til å se ut som den nettopp kuttet.
    """
    o = o or NB
    hist = sorted(ordinaer_historikk(a), key=lambda h: h["ar"])
    if i_dag_ar is None:
        i_dag_ar = datetime.date.today().year
    ferdige = [h for h in hist if h["ar"] < i_dag_ar and (h.get("utbytte") or 0) > 0]
    if len(ferdige) < 3:
        return ""

    belop  = [h["utbytte"] for h in ferdige]
    forste, siste = ferdige[0], ferdige[-1]
    kutt   = sum(1 for i in range(1, len(belop)) if belop[i] < belop[i - 1] * 0.95)
    okning = sum(1 for i in range(1, len(belop)) if belop[i] > belop[i - 1] * 1.05)
    spenn  = (max(belop) / min(belop)) if min(belop) > 0 else 0
    ar_str = f"{forste['ar']}–{siste['ar']}"
    # Et år uten registrert utbytte mellom to år med utbytte er ikke «uten
    # kutt». SKUE fikk «steget uten et eneste kutt fra 2022–2025» med 2023
    # tomt, fordi år med 0 er filtrert bort over (tallkontrollen 2026-10-12).
    # Det kan være et hull i Yahoos serie og ikke et stoppet utbytte, så
    # teksten sier bare at vi ikke har registrert noe.
    registrert = {h["ar"] for h in ferdige}
    hull = [y for y in range(forste["ar"], siste["ar"] + 1) if y not in registrert]

    deler = []

    # 1) Formen på utviklingen
    if hull:
        hull_tekst = (str(hull[0]) if len(hull) == 1
                      else ", ".join(str(y) for y in hull[:-1]) + o(" og {hull}", hull=hull[-1]))
        fra, til = o.nf(forste["utbytte"], 2), o.nf(siste["utbytte"], 2)
        if siste["utbytte"] > forste["utbytte"] * 1.05:
            forlop = o("Utbyttet er opp fra {fra} til {til} kroner per aksje i {ar_str}", fra=fra, til=til, ar_str=ar_str)
        elif siste["utbytte"] < forste["utbytte"] * 0.95:
            forlop = o("Utbyttet er ned fra {fra} til {til} kroner per aksje i {ar_str}", fra=fra, til=til, ar_str=ar_str)
        else:
            forlop = (o("Utbyttet var {fra} kroner per aksje i {forste_ar} og {til} i {siste_ar}",
                        fra=fra, forste_ar=forste['ar'], til=til, siste_ar=siste['ar']))
        deler.append(o("{forlop}, men for {hull_tekst} har vi ikke registrert noe utbytte.",
                       forlop=forlop, hull_tekst=hull_tekst))
    elif kutt == 0 and okning >= 2:
        deler.append(
            o("Utbyttet har steget uten et eneste kutt i {ar_str}, fra {forste_utbytte} til "
              "{siste_utbytte} kroner per aksje.",
              ar_str=ar_str, forste_utbytte=o.nf(forste['utbytte'], 2), siste_utbytte=o.nf(siste['utbytte'], 2))
        )
    elif kutt == 0:
        deler.append(
            o("Utbyttet har vært stabilt eller stigende gjennom hele {ar_str}, uten kutt.", ar_str=ar_str)
        )
    elif siste["utbytte"] > forste["utbytte"] * 1.05:
        deler.append(
            o("Utbyttet har gått opp fra {forste_utbytte} til {siste_utbytte} kroner per aksje i "
              "{ar_str}, men det er satt ned {kutt} underveis.",
              forste_utbytte=o.nf(forste['utbytte'], 2), siste_utbytte=o.nf(siste['utbytte'], 2), ar_str=ar_str, kutt=o.ganger(kutt))
        )
    elif siste["utbytte"] < forste["utbytte"] * 0.95:
        # Ikke «lavere nå»: for en årlig betaler kan årets utbytte, som står
        # under, være høyere igjen (YAR, tallkontrollen 2026-11-02).
        deler.append(
            o("Utbyttet gikk ned fra {forste_utbytte} kroner per aksje i {forste_ar} til "
              "{siste_utbytte} i {siste_ar}, og det er satt ned {kutt} i perioden.",
              forste_utbytte=o.nf(forste['utbytte'], 2), forste_ar=forste['ar'], siste_utbytte=o.nf(siste['utbytte'], 2), siste_ar=siste['ar'], kutt=o.ganger(kutt))
        )
    else:
        deler.append(
            o("Utbyttet ligger omtrent på samme nivå som i {forste_ar}, men har svingt underveis "
              "og er satt ned {kutt}.", forste_ar=forste['ar'], kutt=o.ganger(kutt))
        )

    # 2) Hva spennet mellom høyeste og laveste år faktisk betyr.
    #    Uten kutt skyldes et stort spenn vekst, ikke uforutsigbarhet — WAWI fikk
    #    ellers både «uten et eneste kutt» og «lite forutsigbar» i samme avsnitt,
    #    og DNB ble kalt «jevn» etter å ha nær doblet utbyttet.
    if kutt == 0 and not hull:
        if spenn >= 3:
            deler.append(
                o("Veksten er kraftig: siste år er {spenn} ganger det første. Så bratte løft "
                  "holder sjelden samme takt over tid.", spenn=o.nf(spenn, 1))
            )
        elif spenn >= 1.5:
            deler.append(o("Samlet er utbetalingen {spenn}-doblet i perioden.", spenn=o.nf(spenn, 1)))
        elif len(ferdige) >= 4:
            deler.append(o("Nivået har holdt seg jevnt fra år til år."))
    elif spenn >= 3:
        deler.append(
            o("Spennet er stort: høyeste år er {spenn} ganger det laveste, så størrelsen på "
              "utbetalingen er lite forutsigbar fra år til år.", spenn=o.nf(spenn, 1))
        )
    elif spenn >= 1.8:
        deler.append(
            o("Høyeste år er {spenn} ganger det laveste — merkbare svingninger, men innenfor et "
              "gjenkjennelig spenn.", spenn=o.nf(spenn, 1))
        )

    # 2b) Årets utbytte for en årlig betaler som har betalt (TINDE 9,00 →
    #     4,90 i 2026). Bare tallene: noen av fjorårets beløp har særutbytte
    #     vi ikke har registrert, og da er det ikke et kutt.
    _dag = (datetime.date(i_dag_ar, 12, 31)
            if i_dag_ar != datetime.date.today().year else None)
    ned = aarets_nedgang(a, _dag) or aarets_oppgang(a, _dag)
    if ned and ned[0] == i_dag_ar:
        deler.append(
            o("For {ned} er det betalt {ned2} kroner per aksje, mot {ned3} kroner for {ned4}.",
              ned=ned[0], ned2=o.nf(ned[1], 2), ned3=o.nf(ned[3], 2), ned4=ned[2])
        )

    # 2c) Tallene over er uten særutbytte; si det, og hvor mye det var.
    saer = {y_: v for y_, v in saerutbytte_per_ar(a).items()
            if forste["ar"] <= y_ < i_dag_ar}
    if saer:
        ledd = [o("{v} kroner i {y}", v=o.nf(v, 2), y=y_) for y_, v in sorted(saer.items())]
        liste = ledd[0] if len(ledd) == 1 else ", ".join(ledd[:-1]) + o(" og {ledd}", ledd=ledd[-1])
        deler.append(o("Tallene er uten særutbytte, som var {liste}.", liste=liste))

    # 3) Dagens yield mot aksjens eget snitt — «Vurdering» måler mot sektoren
    y  = a.get("utbytte_yield") or 0
    s5 = a.get("snitt_yield_5ar") or 0
    if y > 0 and s5 > 0:
        avvik = y - s5
        navn_s = o.snitt(a)
        # Samme relative bånd som FAQ-en. Med et gulv på 1 prosentpoeng het
        # STBs 2,9 % mot 2,0 % «nær» snittet, mens FAQ-en sa «0,8 prosentpoeng
        # over» (tallkontrollen 2026-10-19).
        if avvik > s5 * 0.2:
            # Begge er regnet mot dagens kurs, så forskjellen ligger alltid i
            # utbyttet. «Ofte fordi kursen har falt» kunne derfor aldri stemme,
            # og OET fikk den med kursen nær 52-ukers toppen (2026-10-12).
            # Forklaringen står i FAQ-en på samme side; her bare målingen.
            deler.append(
                o("Dagens yield på {y} ligger over aksjens eget {navn_s} på {s5}.",
                  y=o.pst(y, 1), navn_s=navn_s, s5=o.pst(s5, 1))
            )
        elif avvik < -s5 * 0.2:
            deler.append(
                o("Dagens yield på {y} er lavere enn aksjens eget {navn_s} på {s5}.",
                  y=o.pst(y, 1), navn_s=navn_s, s5=o.pst(s5, 1))
            )
        else:
            deler.append(
                o("Dagens yield på {y} ligger nær aksjens eget {navn_s} på {s5}.",
                  y=o.pst(y, 1), navn_s=navn_s, s5=o.pst(s5, 1))
            )

    return " ".join(deler)


def _lag_analyse_tekst(a, sektor_snitt=None, o=None):
    """Faktabasert utbyttekontekst: datoer og sektorsammenligning.
    Unngår overlapp med AI-oppsummering som dekker yield/payout/vekst narrativt."""
    o = o or NB
    deler = []
    ex     = a.get("ex_dato")
    bet    = a.get("betaling_dato")
    sektor = a.get("sektor") or "Annet"
    yield_ = a.get("utbytte_yield") or 0
    snitt_s = (sektor_snitt or {}).get(sektor, 0)

    # Datokontext
    if ex:
        try:
            ex_d  = datetime.date.fromisoformat(ex)
            today = datetime.date.today()
            dager = (ex_d - today).days
            kjop_d = forrige_borsdag(ex_d)
            kjop_str = o.kort_dag(kjop_d)
            if dager > 0:
                deler.append(
                    o("Neste ex-dato er {ex}. Kjøp innen {kjop_str} for å motta ", ex=o.dato(ex), kjop_str=kjop_str)
                    # Beløpet bare når DNB eller børsmeldingen oppga det for nettopp
                    # denne ex-datoen — ellers kan det høre til en annen utbetaling
                    # (Telenor har to). Bare når det er erklært i NOK.
                    + (o("utbyttet på {annonsert_utbytte} NOK", annonsert_utbytte=o.nf(a['annonsert_utbytte'], 2))
                       if a.get("annonsert_utbytte") and a.get("annonsert_ex") == ex
                       else o("utbytte"))
                    + (f", {_forbehold_tekst(a, o)}." if _forbehold_tekst(a, o) else ".")
                )
            elif dager == 0:
                # Sto før 19.10.2026 som «du må eie aksjen ved børsslutt for å
                # motta utbytte», som sier at et kjøp på ex-dagen holder. Det
                # gjør det ikke: retten ble låst ved forrige børsdags slutt.
                deler.append(
                    o("Ex-datoen er {ex}. Aksjen handles uten utbytte fra den dagen, og utbyttet "
                      "går til dem som eide den ved børsslutt {kjop_str}.",
                      ex=o.dato(ex), kjop_str=kjop_str)
                )
            else:
                deler.append(o("Siste registrerte ex-dato var {ex}.", ex=o.dato(ex)))
        except Exception:
            pass

    if bet:
        deler.append(o("Utbetalingsdato er satt til {bet}.", bet=o.dato(bet)))

    # Sektorsammenligning
    if yield_ > 0 and snitt_s > 0:
        diff = yield_ - snitt_s
        if diff > 1.0:
            deler.append(
                o("Yielden på {yld} er {diff} prosentpoeng over snittet for {sektor}-sektoren "
                  "({snitt_s}).",
                  yld=o.pst(yield_, 1), diff=o.nf(diff, 1), sektor=o.sektor(sektor), snitt_s=o.pst(snitt_s, 1))
            )
        elif diff < -1.0:
            deler.append(
                o("Yielden på {yld} er {diff} prosentpoeng under snittet for {sektor}-sektoren "
                  "({snitt_s}).",
                  yld=o.pst(yield_, 1), diff=o.nf(abs(diff), 1), sektor=o.sektor(sektor), snitt_s=o.pst(snitt_s, 1))
            )
        else:
            deler.append(
                o("Yielden på {yld} er på linje med snittet for {sektor}-sektoren ({snitt_s}).",
                  yld=o.pst(yield_, 1), sektor=o.sektor(sektor), snitt_s=o.pst(snitt_s, 1))
            )

    return " ".join(deler)


SEKTOR_RISIKOER = {
    "Energi": [
        "Olje- og gasspris påvirker inntjeningen direkte og kan svinge kraftig",
        "Energiomstilling og ESG-krav kan presse markedsverdi over tid",
    ],
    "Energitjenester": [
        "Aktivitetsnivå i olje- og gassektoren styrer etterspørselen",
        "Prispress fra internasjonale konkurrenter",
        "Syklisk inntjening gjør utbyttet konjunkturavhengig",
    ],
    "Shipping": [
        "Fraktrater er svært volatile og kan halveres på kort tid",
        "Bunkerspriser (drivstoff) påvirker driftsmarginene direkte",
        "Overkapasitet i markedet kan presse ratene ned i lengre perioder",
    ],
    "Havbruk": [
        "Laksepris varierer med globalt tilbud og etterspørsel",
        "Biologisk risiko (lakselus, sykdom) kan redusere produksjonsvolum",
        "Eksportrestriksjoner og politisk risiko i nøkkelmarkeder",
    ],
    "Finans": [
        "Rentenivå påvirker netto renteinntekter og utlånsmargin",
        "Økte kredittap i nedgangstider kan presse resultater",
        "Regulatoriske kapitalkrav begrenser utbyttekapasitet",
    ],
    "Eiendom": [
        "Renteøkninger øker finansieringskostnader og presser verdivurderinger",
        "Ledighetsgrad og leiepriser varierer med konjunktur",
        "Refinansiering av gjeld kan være utfordrende i et stramt marked",
    ],
    "Fornybar energi": [
        "Strømpris er volatil og avgjørende for inntjening",
        "Regulatorisk risiko knyttet til støtteordninger og konsesjoner",
        "Høye investeringsbehov kan begrense utbyttekapasitet",
    ],
    "Materialer": [
        "Råvareprisene er sykliske og konjunkturfølsomme",
        "Valutaeksponering ved internasjonal omsetning kan påvirke marginer",
        "Miljøregulering kan øke driftskostnader",
    ],
    "Industri": [
        "Konjunkturfølsomhet påvirker ordrevolum og marginer",
        "Råvare- og energikostnader kan variere betydelig",
        "Valuta- og eksportrisiko for internasjonale selskaper",
    ],
    "Telekommunikasjon": [
        "Prispress fra konkurranse kan redusere marginer",
        "Høye investeringer i infrastruktur binder kapital",
        "Regulatorisk usikkerhet rundt frekvenstillatelser",
    ],
    "Forbruksvarer": [
        "Konjunkturnedgang reduserer forbrukernes kjøpekraft",
        "Priskonkurranse fra netthandel og lavprisaktører",
        "Råvarekostnader (emballasje, ingredienser) varierer",
    ],
    "Helsevern": [
        "Regulatorisk godkjenning og patentutløp kan endre inntjeningsbildet",
        "Prispress fra offentlige innkjøpere",
        "Høye FoU-kostnader kan begrense utbyttekapasitet",
    ],
    "Forsyning": [
        "Regulerte tariffer begrenser vekstpotensialet",
        "Høye kapitalinvesteringer i nett og infrastruktur",
        "Politisk risiko knyttet til prissetting og konsesjoner",
    ],
    "Informasjonsteknologi": [
        "Rask teknologiutvikling kan gjøre produkter utdaterte",
        "Høy konkurranse fra internasjonale aktører presser marginer",
        "Høye investeringsbehov i utvikling og salg",
    ],
    "Kommunikasjonstjenester": [
        "Prispress og høy konkurranse i digitale medier",
        "Regulatoriske krav knyttet til personvern og innhold",
        "Annonseinntekter er konjunkturfølsomme",
    ],
}
# Risiko som gjelder ett selskap, ikke sektoren. «Statlig eierstyring kan
# påvirke utbyttepolitikk» sto i SEKTOR_RISIKOER["Energi"] og dermed på BNOR,
# BWE og ENH, der staten ikke er eier (tallkontrollen 2026-11-30). Av
# energiselskapene er det bare Equinor som har staten som største eier.
# Punktet kommer etter sektorpunktene og faller bort når listen er full.
EIER_RISIKOER = {
    "EQNR": "Staten er største eier, og eierstyringen kan påvirke utbyttepolitikken",
}
STANDARD_RISIKOER = [
    "Makroøkonomisk nedgang kan påvirke inntjening og utbyttekapasitet",
    "Valuta- og renteeksponering kan påvirke resultater",
    "Regulatoriske endringer kan påvirke driftsbetingelser",
]


def over_hele_overskuddet(payout):
    """Deler selskapet ut mer enn det tjener? Ved nøyaktig 100 % gjør det ikke det."""
    return round(payout or 0) > 100


def _selskapsrisikoer(a, o=None):
    """Risikopunkter utledet av selskapets egne tall.

    Seksjonen var ren sektortekst: tre punkter hentet fra SEKTOR_RISIKOER, som
    ga 16 varianter fordelt på 155 sider — opptil 37 sider med ordrett samme
    liste. Det er ekte duplikat, og det er også lite nyttig: en aksje med
    payout på 95 % og en med 30 % fikk nøyaktig samme advarsel.

    Punktene her leses ut av raden, så to selskaper i samme sektor bare får lik
    liste når tallene deres faktisk ligner. Alle er formulert fra denne
    kjøringens tall — aldri lagret, jf. regelen om frosne tall i prosa.
    """
    o = o or NB
    ut = []
    hist = a.get("historiske_utbytter") or []
    payout = a.get("payout_ratio") or 0
    yield_ = a.get("utbytte_yield") or 0
    snitt = a.get("snitt_yield_5ar") or 0
    ar = a.get("ar_med_utbytte") or 0
    iaar = datetime.date.today().year

    # Payout: bare når vi faktisk har tallet. 0 betyr ukjent, ikke lav.
    # Over 100 % er ikke «nesten hele»: SPOG fikk det med 130 %, mens samme
    # side sa «deler i dag ut mer enn selskapet tjener» (2026-10-19).
    # På pause deles ingenting ut (HSPG med 104 %, 02.12.2026).
    if utdelinger_paa_pause(a):
        pass
    elif over_hele_overskuddet(payout):
        ut.append(
            o("Payout ratio på {payout} betyr at selskapet deler ut mer enn det tjener. Det kan "
              "ikke vare uten at inntjeningen tar seg opp", payout=o.pst(payout, 0))
        )
    elif payout >= 90:
        ut.append(
            o("Payout ratio på {payout} betyr at nesten hele inntjeningen deles ut — det gir "
              "lite å gå på om resultatet faller", payout=o.pst(payout, 0))
        )
    elif payout > 75:
        ut.append(
            o("Payout ratio på {payout} er i øvre sjikt, så utbyttet tåler mindre svikt i "
              "inntjeningen enn hos en lavere utdeler", payout=o.pst(payout, 0))
        )

    # Kutt i historikken — hopp over inneværende år, som er hittil-i-år.
    kutt = utbyttekutt(a, iaar)
    if kutt:
        forrige, etter = kutt[-1]
        ut.append(
            o("Utbyttet er kuttet før — fra {forrige_utbytte} til {etter_utbytte} kroner i "
              "{etter_ar}",
              forrige_utbytte=o.nf(forrige['utbytte'], 2), etter_utbytte=o.nf(etter['utbytte'], 2), etter_ar=etter['ar'])
        )

    # Kort historikk gir tynt grunnlag. Samme grense som merket «Kort
    # utbyttehistorikk» i _lag_investor_badges(): med <= 3 sto STST med både
    # «Moderat utbyttehistorikk (3 år)» og «Kort utbyttehistorikk (3 år)».
    if 0 < ar < 3:
        ut.append(
            o("Kort utbyttehistorikk ({ar} år) gir lite grunnlag for å vurdere hvor stabilt "
              "utbyttet er over en konjunktursyklus", ar=ar)
        )

    # Yield langt over eget snitt. Begge er regnet mot dagens kurs, så det er
    # årsraten som er høy, ikke kursen som har falt (tallkontrollen 2026-10-12).
    if (yield_ and snitt and yield_ > snitt * 1.8 and not kutt and not snitt_har_nullar(a)
            and not utbytte_hevet_og_betalt(a)):
        ut.append(
            o("Yielden på {yld} er langt over aksjens eget {a} på {snitt}, regnet mot samme "
              "kurs. Et utbytte så langt over det selskapet pleier å betale, er ikke sikkert å "
              "holde", yld=o.pst(yield_, 1), a=o.snitt(a), snitt=o.pst(snitt, 1))
        )

    # Utbytte oppgitt i en annen valuta. Regelen leste `valuta`, som er
    # kursvalutaen og alltid NOK, og punktet sto derfor aldri (01.01.2027).
    valuta = {"USD": o("dollar"), "EUR": o("euro"), "DKK": o("danske kroner"),
              "SEK": o("svenske kroner"), "CHF": o("sveitsiske franc")}.get(a.get("utbyttevaluta"))
    if valuta and not uten_utbyttebevis(a):
        ut.append(
            o("Utbyttet er oppgitt i {valuta}, så beløpet i norske kroner følger valutakursen",
              valuta=valuta)
        )

    # Ikke på en aksje som aldri har betalt (KMAR, BWE, CDLR, ISLAX, AFISH,
    # ACR): «Uregelmessig» er der bare standardverdien når serien er tom, og
    # punktet sto rett under «Ingen registrert utbyttehistorikk»
    # (tallkontrollen 30.11.2026).
    if (a.get("frekvens") or "") == "Uregelmessig" and not uten_utbyttebevis(a):
        ut.append(
            o("Utbetalingene har ikke fulgt et fast mønster, så tidspunkt og størrelse er "
              "vanskelige å planlegge etter")
        )

    # Inngangskurs. Dette er det eneste punktet som lar seg regne ut for
    # praktisk talt alle, og det gir også de sunne utbytteaksjene — ATEA, DNB
    # og andre uten røde flagg — minst ett punkt som handler om dem selv
    # framfor om sektoren. Yield oppgis alltid mot dagens kurs, så spennet
    # over året er reell informasjon en kjøper ikke ser noe annet sted.
    hoy = a.get("52u_hoy") or 0
    lav = a.get("52u_lav") or 0
    upa = a.get("utbytte_per_aksje") or 0
    if hoy and lav and upa and hoy > lav * 1.2:
        y_lav, y_hoy = upa / hoy * 100, upa / lav * 100
        if y_hoy - y_lav >= 0.5:
            ut.append(
                o("Yielden avhenger sterkt av inngangskursen: samme utbytte gir {y_lav} på "
                  "12-månedershøyden ({hoy} kr) og {y_hoy} på bunnen ({lav} kr)",
                  y_lav=o.pst(y_lav, 1), hoy=o.nf(hoy, 2), y_hoy=o.pst(y_hoy, 1), lav=o.nf(lav, 2))
            )

    return ut


def _aar_liste(ar, o=None):
    """«2024», «2024 og 2025», «2021, 2023 og 2025»."""
    o = o or NB
    ar = [str(y) for y in ar]
    return ar[0] if len(ar) == 1 else ", ".join(ar[:-1]) + o(" og {ar}", ar=ar[-1])


def _pauser_etter(a, etter_ar, i_dag_ar=None):
    """Hele år etter `etter_ar` uten registrert utbytte (fra utbytte_per_ar)."""
    iaar = i_dag_ar or datetime.date.today().year
    ut = []
    for k, v in (a.get("utbytte_per_ar") or {}).items():
        try:
            y = int(k)
            if etter_ar < y < iaar and float(v or 0) <= 0:
                ut.append(y)
        except (TypeError, ValueError):
            continue
    return sorted(ut)


def _pauser_etter_tekst(a, etter_ar, o=None):
    """«, og for 2024 og 2025 har vi ikke registrert noe utbytte» eller tomt.

    WEST sto med «satt ned før, sist i 2023» over en tabell med 0,00 kr for
    2024 og 2025 (tallkontrollen 2026-10-26).
    """
    o = o or NB
    p = _pauser_etter(a, etter_ar)
    return o(", og for {aar_liste} har vi ikke registrert noe utbytte", aar_liste=_aar_liste(p, o)) if p else ""


# Et kutt er et helt år under 85 % av året før. Delt av risikopunktene,
# nedtur-testen, «Stabil inntekt» og risikopoengene, så sidene ikke kan si
# «kuttet før» og «uten store overraskelser» om samme aksje.
KUTT_ANDEL = 0.85


def utbyttekutt(a, i_dag_ar=None):
    """[(forrige, etter)] for hvert kutt mellom to hele år i historiske_utbytter.

    Inneværende år er hittil i år og tas aldri med. Nedtur-testen sammenlignet
    hele lista, og 13 sider fikk «har satt ned utbyttet før» fordi 2026 bare
    hadde tre av fire kvartaler. TGS sto med det samtidig som siden sa «uten et
    eneste kutt» (tallkontrollen 2026-10-19). Speiles av utbytteKutt() i ui.js.
    """
    iaar = i_dag_ar or datetime.date.today().year
    # Uten særutbytte: VEND fikk «kuttet før — fra 87,66 til 4,47» (2026-10-26).
    komplette = _hele_og_aarets(a, iaar)
    # Bare to år som står rett etter hverandre kan være et kutt. Et år uten
    # registrert utbytte imellom kan være et hull i Yahoos serie, og da sier
    # sammenligningen over hullet ingenting om selskapet. ENTR, ELK, HUNT, GYL
    # og JIN fikk «satt ned før, sist i 2025» etter 0 i 2024, året utbyttet
    # kom tilbake (tallkontrollen 2026-12-07). Pausen nevnes av _pauser_etter()
    # og nedtur-testen, uten påstand om hvorfor.
    return [
        (komplette[i - 1], komplette[i])
        for i in range(1, len(komplette))
        if komplette[i]["ar"] - komplette[i - 1]["ar"] == 1
        and komplette[i]["utbytte"] < komplette[i - 1]["utbytte"] * KUTT_ANDEL
    ]


def _hele_og_aarets(a, iaar):
    """Hele år med utbytte, eldste først, pluss årets når det er kjent.

    For en årlig betaler som har betalt årets utbytte, er året ikke «hittil»
    (aarets_arsutbytte()). Historikkteksten sa «For 2026 er det betalt 0,18
    kroner, mot 0,30 for 2025», mens risikopunktet på samme side sa «satt ned
    før, sist i 2023» og SKUE og ORK fikk «aldri gått ned» (tallkontrollen
    2026-12-21). Årets rad tas bare med når `iaar` er inneværende år.
    """
    hele = sorted(
        [h for h in ordinaer_historikk(a)
         if h.get("ar") and h["ar"] < iaar and h.get("utbytte")],
        key=lambda h: h["ar"],
    )
    i_dag = datetime.date.today()
    if iaar == i_dag.year:
        aarets = aarets_arsutbytte(a, i_dag)
        if aarets:
            hele.append({"ar": aarets[0], "utbytte": aarets[1]})
    return hele


def _hele_ar_med_utbytte(a, i_dag_ar=None):
    iaar = i_dag_ar or datetime.date.today().year
    return [h for h in ordinaer_historikk(a)
            if h.get("ar") and h["ar"] < iaar and h.get("utbytte")]


def aarets_arsutbytte(a, i_dag=None):
    """(år, kroner) for en årlig betaler som har betalt årets utbytte, ellers None.

    Vurderingene bruker bare hele år, og inneværende år er «hittil». For en
    som betaler én gang i året, er årets utbytte likevel kjent så snart det er
    betalt. TINDE gikk fra 9,00 kr i 2025 til 4,90 kr i 2026, og siden sa
    «ikke kuttet» og «Utbyttevekst +29 %» (tallkontrollen 2026-10-26). Står
    det en ex-dato igjen i år, kan mer komme, og da gir den None.
    """
    if a.get("frekvens") != "Årlig":
        return None
    i_dag = i_dag or datetime.date.today()
    iaar = i_dag.year
    ex = str(a.get("ex_dato") or "")
    if ex[:4] == str(iaar) and ex >= i_dag.isoformat():
        return None
    rad = next((h for h in ordinaer_historikk(a) if h.get("ar") == iaar), None)
    if not rad or not (rad.get("utbytte") or 0) > 0:
        return None
    return iaar, float(rad["utbytte"])


def aarets_nedgang(a, i_dag=None, grense=0.95):
    """(år, i år, fjor_år, fjor) når årets utbytte er under `grense` × fjorårets."""
    aarets = aarets_arsutbytte(a, i_dag)
    if not aarets:
        return None
    iaar, belop = aarets
    per = ordinaer_per_ar(a)
    try:
        fjor = float(per.get(str(iaar - 1)) or 0)
    except (TypeError, ValueError):
        return None
    if fjor > 0 and belop < grense * fjor:
        return iaar, belop, iaar - 1, fjor
    return None


def utbytte_hevet_og_betalt(a, i_dag_ar=None):
    """Er årsraten høy fordi utbyttet faktisk er hevet og betalt?

    Risikopunktet «Et utbytte så langt over det selskapet pleier å betale, er
    ikke sikkert å holde» sto på WWI og WWIB, som hadde gått fra 4,00 til
    20,00 kr uten et eneste kutt og betalt 28,00 kr de siste tolv månedene,
    med payout 22 % (tallkontrollen 2026-11-02). Snittet er da et gammelt,
    lavt utbytte, og raten er ikke et anslag. Krever:

    - siste hele år minst 5 % over det første, uten noe kutt mellom;
    - betalt siste 12 mnd minst 80 % av årsraten;
    - kjent payout som dekkes av inntjeningen (0 < payout <= 80).
    """
    iaar = i_dag_ar or datetime.date.today().year
    hele = [h for h in sorted(ordinaer_historikk(a), key=lambda h: h["ar"])
            if h["ar"] < iaar and (h.get("utbytte") or 0) > 0]
    if len(hele) < 2 or utbyttekutt(a, iaar):
        return False
    if hele[-1]["utbytte"] <= hele[0]["utbytte"] * 1.05:
        return False
    rate = a.get("utbytte_per_aksje") or 0
    betalt = a.get("utbytte_12m") or 0
    payout = a.get("payout_ratio") or 0
    return rate > 0 and betalt >= rate * 0.8 and 0 < payout <= 80


def aarets_oppgang(a, i_dag=None, grense=1.05):
    """(år, i år, fjor_år, fjor) når årets utbytte er over `grense` × fjorårets.

    Speilet av aarets_nedgang(). YAR betalte 5,00 kr for 2024 og 22,00 kr i
    2026, og siden sa «Utbyttet er lavere nå enn i 2022» og «har falt med
    50 % per år» (tallkontrollen 2026-11-02). Gjelder også AFK og GYL.
    """
    aarets = aarets_arsutbytte(a, i_dag)
    if not aarets:
        return None
    iaar, belop = aarets
    per = ordinaer_per_ar(a)
    try:
        fjor = float(per.get(str(iaar - 1)) or 0)
    except (TypeError, ValueError):
        return None
    if fjor > 0 and belop > grense * fjor:
        return iaar, belop, iaar - 1, fjor
    return None


def _stabile_ar(a):
    """År som teller for «stabil»-merker og poeng: rekken når vi kjenner den,
    ellers antallet. Bare for vurderinger — aldri for tekst som sier «på rad»."""
    r = utbytterekke(a)
    return r["rad"] if r else (a.get("ar_med_utbytte") or 0)


def uten_utbyttebevis(a):
    """Er dette en utbytteside uten spor av utbytte?

    Brukes til å holde tomme skall utenfor søkeindeksen. Nettstedet heter
    «Norske Utbytteaksjer», og en side som lover utbyttedata og ikke har noen
    er ikke til å forsvare i en innholdsvurdering.

    Regelen er bevisbasert med vilje. «Yield er null i dag» ville også fanget
    de rundt atten aksjene som har ekte utbyttehistorikk men har sluttet å
    betale — Scatec, Norske Skog, OKEA og flere. De sidene gjør jobben sin:
    den som søker «Scatec utbytte» er godt tjent med å få vite at selskapet
    betalte fram til 2023 og så stoppet. Her kreves fravær av *alt*.

    Vurderingen tas på dataene slik de er nå, ikke på hvorfor de mangler. En
    ticker med feilende henting kan havne her, og det er greit: siden er tom
    uansett årsak, og den kommer tilbake av seg selv ved neste vellykkede
    henting. Selvhelbredende slår en manuell liste.
    """
    return not (
        (a.get("historiske_utbytter") or [])
        or (a.get("ar_med_utbytte") or 0)
        or (a.get("utbytte_yield") or 0)
        or (a.get("utbytte_per_aksje") or 0)
    )


# Kriser en utbytterekke kan ha stått gjennom, i rekkefølge. En krise telles
# bare når rekken startet før eller i krisens år. Engelsk i engelsk.py.
REKKE_KRISER = {
    2008: "finanskrisen i 2008",
    2014: "oljeprisfallet i 2014",
    2020: "pandemien i 2020",
    2022: "renteoppgangen fra 2022",
}


def rekke_kriser(start):
    """Krisene (nøklene i REKKE_KRISER) rekken fra `start` har stått gjennom."""
    return [k for k in REKKE_KRISER if start <= k]


def rekke_nedganger(a, iaar=None):
    """(nedganger over 5 %, noen nedgang i det hele tatt) over hele år, eller
    None med færre enn fire år. Felles for norsk og engelsk utbytterekke."""
    iaar = iaar or datetime.date.today().year
    hist = _hele_og_aarets(a, iaar)
    if len(hist) < 4:
        return None
    belop = [h["utbytte"] for h in hist]
    # Samme terskel som historikkteksten (5 %), ellers sto «satt ned to
    # ganger» her og «én gang» der på samme side (tallkontrollen 2026-10-26).
    nedganger = sum(1 for i in range(1, len(belop)) if belop[i] < belop[i - 1] * 0.95)
    noen_ned = any(belop[i] < belop[i - 1] for i in range(1, len(belop)))
    return nedganger, noen_ned


def _lag_utbytterekken(a, o=None):
    """«Utbytterekken» — bare for aksjer med lang, sammenhengende historikk.

    Betinget seksjon. Poenget med disse er at sidene skal ha ulik *form*, ikke
    bare ulike tall: en aksje med 20 år bak seg fortjener et avsnitt en toårig
    ikke får. Variasjon i data alene flytter ikke inntrykket av at alle sidene
    er samme mal.
    """
    o = o or NB
    rekke = utbytterekke(a)
    if not rekke or rekke["rad"] < 12:
        return ""
    ar = rekke["rad"]

    navn = o.navn(a)
    iaar = datetime.date.today().year
    # Første år i rekken. En krise telles bare som «overlevd» når rekken
    # startet før den — da dekker den også året etter, når kuttene kom.
    start = rekke["fra"]

    hendelser = [o(REKKE_KRISER[k]) for k in rekke_kriser(start)]

    if len(hendelser) >= 2:
        liste = ", ".join(hendelser[:-1]) + o(" og ") + hendelser[-1]
        gjennom = (
            o("Rekken strekker seg minst tilbake til {start}, og har dermed overlevd {liste}.",
              start=start, liste=liste)
        )
    elif hendelser:
        gjennom = (
            o("Rekken går minst tilbake til {start} og har blant annet stått gjennom {hendelser}.",
              start=start, hendelser=hendelser[0])
        )
    else:
        gjennom = o("Rekken går minst tilbake til {start}.", start=start)

    # Har rekken vært jevn, eller har den svingt?
    jevnhet = ""
    ned = rekke_nedganger(a, iaar)
    if ned:
        nedganger, noen_ned = ned
        # Årene står i setningen. Rekken går gjerne tilbake til 2003, men kronene
        # kjenner vi bare for de siste årene: LSG sto med «minst tilbake til 2003
        # … aldri gått ned», og utbyttet falt fra 2019 til 2020 (28.12.2026).
        aarene = _hele_og_aarets(a, iaar)
        fra, til = aarene[0]["ar"], aarene[-1]["ar"]
        if nedganger == 0 and not noen_ned:
            jevnhet = (
                o(" Fra {fra} til {til} gikk utbyttet ikke ned fra ett år til det neste.",
                  fra=fra, til=til)
            )
        elif nedganger == 0:
            jevnhet = (
                o(" Fra {fra} til {til} gikk utbyttet aldri ned med mer enn 5\u00a0% fra ett år til "
                  "det neste.", fra=fra, til=til)
            )
        elif nedganger == 1:
            jevnhet = (
                o(" Fra {fra} til {til} gikk utbyttet ned ett enkelt år. De andre årene gikk det "
                  "opp eller sto stille.", fra=fra, til=til)
            )
        else:
            jevnhet = (
                o(" Lengden betyr ikke at nivået har vært jevnt: utbyttet er satt ned "
                  "{nedganger} fra {fra} til {til}.", nedganger=o.ganger(nedganger), fra=fra, til=til)
            )

    return (
        o('<div class="rekke-seksjon"><h2>Utbytterekken til {ticker}</h2><p>{navn} har betalt '
          'utbytte {ar} år på rad. {gjennom}{jevnhet}</p><p>En lang rekke er ingen garanti, men '
          'den sier noe en enkelt yield ikke gjør: at utbyttet har vært prioritert også i år da '
          'det kostet noe å opprettholde det.</p></div>',
          ticker=a.get("ticker", ""), navn=navn, ar=ar, gjennom=gjennom, jevnhet=jevnhet)
    )


def _lag_nedtur_test(a, o=None):
    """«Tåler utbyttet en nedtur?» — bare når payout er høy nok til å spørre.

    Betinget seksjon, jf. _lag_utbytterekken. Regner ut hvor mye inntjeningen
    kan falle før utbyttet spiser hele overskuddet — et tall leseren ikke
    finner noe annet sted på siden.
    """
    o = o or NB
    payout = a.get("payout_ratio") or 0
    if not 70 < payout < 500:
        return ""
    # Ikke noe løpende utbytte å teste (ENH, payout 73 %, 02.12.2026).
    if utdelinger_paa_pause(a):
        return ""

    navn = o.navn(a)
    # Hvor mye kan inntjeningen falle før payout treffer 100 %?
    slark = (1 - payout / 100) * 100

    if over_hele_overskuddet(payout):
        dom = (
            o("{navn} deler i dag ut mer enn selskapet tjener ({payout} av inntjeningen). Det "
              "kan finansieres en stund av oppsparte midler eller salg av eiendeler, men det er "
              "ikke et nivå som kan holdes år etter år uten at inntjeningen tar seg opp.",
              navn=navn, payout=o.pst(payout, 0))
        )
    elif round(payout) == 100:
        # CAMBI: 0,30 kr av 0,30 kr er like mye, ikke mer (28.12.2026).
        dom = (
            o("{navn} deler i dag ut omtrent hele overskuddet ({payout}). Faller inntjeningen, må "
              "selskapet enten tære på kassen, låne, eller sette ned utbyttet.",
              navn=navn, payout=o.pst(payout, 0))
        )
    else:
        dom = (
            o("Med en payout ratio på {payout} kan inntjeningen falle rundt {slark} før utbyttet "
              "spiser hele overskuddet. Faller den mer enn det, må selskapet enten tære på "
              "kassen, låne, eller sette ned utbyttet.",
              payout=o.pst(payout, 0), slark=o.pst(slark, 0))
        )

    # Bare hele år: inneværende år er hittil i år og så ut som et kutt.
    # «Ikke kuttet» krever samme terskel som historikkteksten (5 %), ingen år
    # uten utbytte og ingen lavere årsutbetaling i år. TINDE sto med «satt ned
    # én gang» over og «ikke kuttet» her, og WAWI med «ikke kuttet» og «med
    # brudd» (tallkontrollen 2026-10-26).
    kontekst = ""
    hele = _hele_ar_med_utbytte(a)
    if len(hele) >= 3:
        hele.sort(key=lambda h: h["ar"])
        belop = [h["utbytte"] for h in hele]
        smaa = any(belop[i] < belop[i - 1] * 0.95 for i in range(1, len(belop)))
        betalt = {h["ar"] for h in hele}
        pauser = {y for y in range(hele[0]["ar"], hele[-1]["ar"] + 1) if y not in betalt}
        # Også år uten utbytte i femårsvinduet FAQ-en viser. WAWI sto med «ikke
        # kuttet» her og «I 2021 har vi ikke registrert noe utbytte» der.
        forste_ar = a.get("utbytte_forste_ar") or 0
        iaar_ = datetime.date.today().year
        for k, v in ordinaer_per_ar(a).items():
            try:
                if forste_ar <= int(k) < iaar_ and float(v or 0) <= 0:
                    pauser.add(int(k))
            except (TypeError, ValueError):
                continue
        pauser = sorted(pauser)
        ned = aarets_nedgang(a)
        # Årets nedgang først: utbyttekutt() teller også årets utbytte
        # (2026-12-21), og beløpene sier mer enn «satt ned før».
        if ned:
            kontekst = (o(" For {ned} er det betalt {ned2} kroner per aksje, mot {ned3} kroner "
                          "for {ned4}.",
                          ned=ned[0], ned2=o.nf(ned[1], 2), ned3=o.nf(ned[3], 2), ned4=ned[2]))
        elif utbyttekutt(a):
            kontekst = (
                o(" Selskapet har satt ned utbyttet før, så terskelen for å gjøre det igjen er "
                  "neppe høy.")
            )
        elif pauser:
            kontekst = o(" For {aar_liste} har vi ikke registrert noe utbytte.", aar_liste=_aar_liste(pauser, o))
        elif smaa:
            kontekst = (o(" Utbyttet er satt ned før, men aldri med mer enn 15\u00a0% fra ett år til "
                          "det neste."))
        else:
            # Årene står i setningen: SB1NO, DNO og TEL har «med brudd» lenger
            # tilbake, og «i perioden vi har tall for» leste som hele historikken.
            kontekst = (
                o(" Selskapet har ikke kuttet utbyttet i {hele_ar}–{hele_ar2}, noe som taler for "
                  "at nivået er villet og ikke tilfeldig.",
                  hele_ar=hele[0]['ar'], hele_ar2=hele[-1]['ar'])
            )

    return (
        o('<div class="nedtur-seksjon"><h2>Tåler utbyttet en '
          'nedtur?</h2><p>{dom}{kontekst}</p></div>', dom=dom, kontekst=kontekst)
    )


def _lag_utbetalingsaar(a, o=None):
    """«Utbyttet gjennom året» — bare for aksjer som betaler flere ganger.

    Betinget seksjon. For en årlig betaler sier en månedsoversikt ingenting,
    så den vises ikke der. For en kvartalsvis eller månedlig betaler er det
    nettopp dette som skiller den fra resten av katalogen.
    """
    o = o or NB
    mnd = a.get("utbetalingsmaaneder") or []
    if len(mnd) < 2:
        return ""
    # «Betaler ut fire ganger i året» sto på ENH og ARCH etter at utdelingene
    # var satt på pause (eierens valg 30.11.2026: bort, ikke fortid).
    if utdelinger_paa_pause(a):
        return ""

    navn = o.navn(a)
    upa = a.get("utbytte_per_aksje") or 0

    # Månedslisten er observert, frekvensen er utledet et helt annet sted, og
    # for 17 aksjer er de uenige: DOF står som kvartalsvis med to gjenkjente
    # måneder. Da kan vi verken påstå antall utbetalinger eller dele årsbeløpet
    # på lengden av listen — begge deler ville motsagt nøkkeltalltabellen på
    # samme side. Vi sier i stedet bare hvilke måneder vi faktisk har sett.
    forventet = UTBETALINGER_PR_AAR.get(a.get("frekvens"))
    stemmer = forventet == len(mnd)

    if stemmer:
        per_gang = (
            o(" Grovt regnet blir det {upa} kroner per aksje hver gang.", upa=o.nf(upa / len(mnd), 2))
            if upa
            else ""
        )
        innledning = (
            o("{navn} betaler ut {len} i året, med ex-dato i {mnd}.{per_gang}",
              navn=navn, len=o.ganger(len(mnd)), mnd=o.maaneder(mnd), per_gang=per_gang)
        )
    kilde, kilde_ar, meldt = maaneder_kilde(a, mnd)
    if not stemmer:
        # Kortere liste enn frekvensen: bare noen av månedene går igjen.
        blant = o(" blant annet") if forventet and len(mnd) < forventet else ""
        if kilde == "aar":
            innledning = (o("I {kilde_ar} har ex-datoene til {navn}{blant} ligget i {mnd}.",
                            kilde_ar=kilde_ar, navn=navn, blant=blant, mnd=o.maaneder(mnd)))
        else:
            innledning = (o("Ex-datoene til {navn} har de siste årene{blant} ligget i {mnd}.",
                            navn=navn, blant=blant, mnd=o.maaneder(mnd)))

    if kilde == "aar":
        hvor = o("Månedene er ex-datoene i {kilde_ar}", kilde_ar=kilde_ar)
        if meldt:
            hvor += o(", der {meldt} er meldt, men ikke passert ennå", meldt=o.maaned(meldt))
        hvor += "."
    else:
        hvor = (o("Månedene er ex-datoer utledet av hvilke måneder som går igjen over flere år, "
                  "ikke av en enkelt utbetaling."))
    tekst = (
        o("{innledning} {hvor} Selve pengene kommer som regel én til to uker etter ex-datoen, så "
          "en ex-dato sent i måneden betales ut i den neste.", innledning=innledning, hvor=hvor)
    )

    return (
        o('<div class="utbetalingsaar-seksjon"><h2>Utbyttet gjennom året</h2><p>{tekst}</p></div>',
          tekst=tekst)
    )


def _driver_selskapsledd(a, sektor, o=None):
    """Andre avsnitt i «Hva driver utbyttet i X?» — bygget av radens egne tall.

    Sektoravsnittet over er identisk for alle i sektoren, mens overskriften
    lover noe om denne aksjen. Dette leddet innfrir det løftet, og skiller
    samtidig sider som ellers ville stått med ordrett samme tekst.
    """
    o = o or NB
    navn = o.navn(a)
    vekst = vekst_5ar_vist(a)
    payout = a.get("payout_ratio") or 0
    ar = a.get("ar_med_utbytte") or 0
    rekke = utbytterekke(a)
    frekvens = (a.get("frekvens") or "").lower()
    mnd = a.get("utbetalingsmaaneder") or []
    setninger = []

    # Hvor lenge, og hvor jevnt. «På rad» krever rekken, ikke antallet.
    if rekke and rekke["rad"] >= 15 and rekke["fra"] <= 2008:
        setninger.append(
            o("{navn} har betalt utbytte {rad} år på rad, altså gjennom både finanskrisen og "
              "pandemien — det sier mer om utbyttepolitikken enn noe enkeltår gjør",
              navn=navn, rad=rekke['rad'])
        )
    elif rekke and rekke["rad"] >= 8:
        # «Nok til å dekke en hel konjunktursyklus» ble skrevet fra 8 år, også
        # for SOGN med brudd før 2019 (tallkontrollen 2026-10-12). Nå bare året.
        setninger.append(
            o("{navn} har betalt utbytte {rad} år på rad, siden {fra}",
              navn=navn, rad=rekke['rad'], fra=rekke['fra'])
            + (o(", og hadde år uten utbytte før det") if rekke["brutt"] else "")
        )
    elif rekke and rekke["brutt"] and rekke["totalt"] >= 5:
        if rekke["rad"] == 0:
            setninger.append(
                o("{navn} har betalt utbytte i {totalt} av årene vi har tall for, men ikke siden "
                  "{siste}", navn=navn, totalt=rekke['totalt'], siste=rekke['siste'])
            )
        else:
            setninger.append(
                o("{navn} har betalt utbytte i {totalt} av årene vi har tall for, men rekken er "
                  "brutt — den nåværende går tilbake til {fra}",
                  navn=navn, totalt=rekke['totalt'], fra=rekke['fra'])
            )
    elif 0 < ar < 8:
        setninger.append(
            o("Med {ar} år med utbytte er historikken hos {navn} fortsatt kort, så "
              "utbyttepolitikken er ikke ferdig prøvd", ar=ar, navn=navn)
        )

    # Retningen på utbyttet. Femårsveksten kan bare nevnes når det faktisk
    # finnes fem år å regne over — SATS har to år med utbytte og en beregnet
    # femårsvekst på 120 %, som er en artefakt av en kort serie. Å skrive
    # «historikken er kort» og «vokst 120 % over fem år» i samme avsnitt er
    # den samme selvmotsigelsen som WAWI hadde i utbyttehistorikk-teksten.
    # Har utbyttet falt fra en topp i perioden, sies det i samme setning, så
    # veksttallet ikke leses som at utbyttet stiger nå (EQNR, se vekst_fra_topp).
    topp = vekst_fra_topp(a)
    topp_ledd = o(", men det høyeste året i perioden var {topp}", topp=topp[0]) if topp else ""
    if vekst is not None and ar >= 5:
        if vekst >= 10:
            setninger.append(
                o("Utbyttet har vokst {vekst} i året de siste fem årene{topp_ledd}",
                  vekst=o.pst(vekst, 1), topp_ledd=topp_ledd)
            )
        elif vekst > 0:
            setninger.append(
                o("Veksten i utbyttet har ligget på {vekst} i året over fem år{topp_ledd}",
                  vekst=o.pst(vekst, 1), topp_ledd=topp_ledd)
            )
        elif vekst < 0:
            # En årlig rate er ikke en samlet endring (tallkontrollen
            # 2026-12-21): si hvor mye lavere siste år var, med årstallene.
            periode = vekst_periode(a)
            if periode:
                setninger.append(
                    o("Utbyttet for {periode} var {samlet_endring} lavere enn for {periode2}",
                      periode=periode[2], samlet_endring=o.pst(abs(_samlet_endring(periode)), 1), periode2=periode[0])
                )

    # Hva payout sier om rommet framover. 0 betyr ukjent — ikke lav.
    if payout > 0:
        if payout < 40:
            # Ikke «rom for å øke» om et utbytte som nettopp er satt ned (JIN,
            # HGSB, tallkontrollen 2026-12-21), samme regel som vurderingen.
            kuttet = utbyttekutt(a) or aarets_nedgang(a, grense=KUTT_ANDEL)
            setninger.append(
                o("Payout ratio på {payout} lar mesteparten av inntjeningen bli igjen i selskapet",
                  payout=o.pst(payout, 0))
                + ("" if kuttet else o(", så det er rom for å øke"))
            )
        elif payout <= 75:
            setninger.append(
                o("Payout ratio på {payout} er et nivå som pleier å kunne holdes over tid", payout=o.pst(payout, 0))
            )

    # Når pengene faktisk kommer. Månedslisten kan bare stå sammen med
    # frekvensen når de to er enige: utbetalingsdatoer glir mellom år, så en
    # halvårlig betaler kan fint ha tre typiske måneder — og «halvårlig, typisk
    # i april, mai og november» leser som en feil selv når begge delene er
    # riktige hver for seg.
    _VENTET = {"årlig": 1, "halvårlig": 2, "kvartalsvis": 4, "månedlig": 12}
    if mnd and frekvens and _VENTET.get(frekvens) == len(mnd):
        setninger.append(
            o("Utbyttet går ex {frekvens}, i {mnd}", frekvens=o.frekvens(frekvens), mnd=o.maaneder(mnd))
        )
    elif mnd and len(mnd) <= 4:
        kilde, kilde_ar, _ = maaneder_kilde(a, mnd)
        blant = (o(" blant annet") if _VENTET.get(frekvens) and len(mnd) < _VENTET[frekvens]
                 else "")
        setninger.append(
            o("I {kilde_ar} har ex-datoene{blant} ligget i {mnd}",
              kilde_ar=kilde_ar, blant=blant, mnd=o.maaneder(mnd))
            if kilde == "aar" else
            o("Ex-datoene har de siste årene{blant} ligget i {mnd}", blant=blant, mnd=o.maaneder(mnd))
        )
    elif frekvens:
        setninger.append(o("Utbyttet utbetales {frekvens}", frekvens=o.frekvens(frekvens)))

    if not setninger:
        return ""
    return ". ".join(s.rstrip(".") for s in setninger) + "."


def _lag_risikofaktorer(a, o=None):
    """Risiko for utbyttet: selskapets egne tall først, sektor som utfylling."""
    o = o or NB
    sektor = a.get("sektor") or ""
    egne = _selskapsrisikoer(a, o)
    sektorrisiko = list(BRANSJE_RISIKOER.get(BRANSJE.get(a.get("ticker")))
                        or SEKTOR_RISIKOER.get(sektor, STANDARD_RISIKOER))
    if a.get("ticker") in EIER_RISIKOER:
        sektorrisiko.append(EIER_RISIKOER[a["ticker"]])

    # Fyll opp til fire punkter med sektorteksten. Har selskapet mange egne,
    # slipper sektorteksten helt til — da er den bare støy ved siden av noe
    # konkret.
    risikoer = egne + [o(r) for r in sektorrisiko]
    risikoer = risikoer[:4]

    punkter = "\n".join(f"<li>{r}</li>" for r in risikoer)
    return (
        o('<div class="risiko-seksjon"><h2>Risiko for utbyttet</h2><ul '
          'class="risiko-liste">{punkter}</ul></div>', punkter=punkter)
    )


# Brukes foran sektorteksten når tickers.json gir aksjen en bransje. Ingen tall
# som kan drive, samme regel som sektortekstene.
_BRANSJE_DRIVER_UTDYPET = {
    # Tallkontrollen 2026-10-26: WAWI og HAUTO fikk «Fraktrater bestemmer
    # inntjeningen nesten alene», mens begge selger mye av kapasiteten på
    # flerårige avtaler. VEND fikk tekst om abonnement og digitale medier.
    "roro": (
        "Rederiet frakter biler, anleggsmaskiner og annen rullende last med "
        "rorofartøy på faste linjer mellom kontinentene. Mye av volumet går på "
        "flerårige avtaler med bil- og maskinprodusenter, så nye rater slår inn "
        "gradvis etter hvert som avtalene fornyes. Inntjeningen følger handelen "
        "med biler og maskiner, og drivstoffet betales delvis tilbake gjennom et "
        "tillegg som kommer med forsinkelse. Følg volumene, nye avtaler og "
        "hvor mange nye skip som kommer i markedet."
    ),
    "markedsplass": (
        "Inntektene kommer i hovedsak fra annonser på digitale markedsplasser "
        "for bil, bolig, jobb og brukte varer, og fra transaksjoner der "
        "markedsplassen tar en andel. Annonsevolumet følger aktiviteten i "
        "bolig-, bil- og arbeidsmarkedet. En ledende markedsplass samler flest "
        "kjøpere og selgere, og kostnadene øker lite når inntektene vokser. "
        "Følg annonsevolum, pris per annonse og veksten i transaksjonsinntektene."
    ),
    "forsikring": (
        "Resultatet har to kilder: forsikringsdriften, der premiene skal dekke "
        "erstatninger og kostnader, og avkastningen på pengene selskapet "
        "forvalter for kundene. Store skadeår med storm og flom presser "
        "forsikringsresultatet, mens høyere renter gir bedre avkastning på "
        "porteføljen. For pensjon og sparing er det forvaltet kapital og "
        "gebyrer som teller. Solvenskravene setter grensen for hva som kan "
        "deles ut, så følg solvensgraden i kvartalsrapportene."
    ),
    "inkasso": (
        "Selskapet kjøper porteføljer av misligholdte lån og lever av det som "
        "kreves inn over mange år. Inntjeningen avhenger av hvor mye som betales "
        "tilbake sammenlignet med prisen porteføljen ble kjøpt for, og av "
        "rentekostnaden på gjelden som finansierer kjøpene. Høyere renter gjør "
        "nye porteføljer dyrere å finansiere. Følg innkrevingen mot prognosen "
        "og hvor høyt belånt selskapet er."
    ),
    "meglerhus": (
        "Inntektene kommer fra aksjemegling, rådgivning ved oppkjøp og "
        "børsnoteringer, og tilrettelegging av emisjoner og obligasjonslån. "
        "Aktiviteten følger kapitalmarkedene: i gode markeder er det mange "
        "transaksjoner, i svake faller inntektene raskt. En stor del av "
        "kostnadene er bonuser som følger inntektene, så selskapet kan dele ut "
        "mye av overskuddet, men beløpet svinger med markedet."
    ),
    "seismikk": (
        "Inntektene kommer fra salg av seismiske data og fra innsamling på "
        "oppdrag. Data som allerede er samlet inn, kan selges til flere "
        "oljeselskaper over mange år, så inntjeningen følger lete- og "
        "lisensaktiviteten, særlig når myndighetene åpner nye områder. "
        "Oljeprisen avgjør hvor mye kundene vil bruke på leting. Følg salget "
        "fra databiblioteket og ordreboken for innsamling."
    ),
    "prosjekt": (
        "Inntektene kommer fra prosjekter og oppdrag for energiselskaper, innen "
        "både olje og gass og havvind. Ordreinngangen gir sikt på inntektene "
        "noen kvartaler fram, mens marginen avhenger av hvor godt prosjektene "
        "gjennomføres. Store kontrakter med fast pris kan gi tap om kostnadene "
        "løper. Følg ordrereserven og nye tildelinger."
    ),
    "investeringsselskap": (
        "Selskapet er et investeringsselskap med eierposter i andre selskaper, "
        "ikke et driftsselskap. Utbyttet kommer når en eierpost selges eller selv "
        "deler ut, og derfor ujevnt. Følg verdien av eierpostene og salg av dem."
    ),
    # Tallkontrollen 2026-11-30: Cadeler (CDLR) fikk «Aktivitetsnivå i olje- og
    # gassektoren styrer etterspørselen» og tekst om sokkelen og oljeprisen.
    # Cadeler installerer havvindturbiner og fundamenter (NewsWeb 687131), IWS
    # leier ut serviceskip til havvind (687336).
    "havvind": (
        "Inntektene kommer fra skip og tjenester til havvind, enten til å bygge "
        "nye vindparker eller til service på parker som allerede er i drift. "
        "Oppdragene med utbygging følger hvor mange parker som får en "
        "investeringsbeslutning, og det avhenger av strømpriser, renter, statlig "
        "støtte og byggekostnader. Service på parker i drift gir jevnere arbeid. "
        "Skipene leies ofte ut på kontrakter over flere år, så ordrereserven gir "
        "sikt på inntektene. Følg nye kontrakter, ordrereserven og "
        "investeringsbeslutningene for nye parker."
    ),
    # Status 2026-12-08: Elopak (ELO) fikk Industri-teksten om ordreinngang og
    # backlog, mens selskapet selger kartonger kundene kjøper hver dag. Det er
    # selskapsteksten som sier det, og de fleste av pengene kommer derfra.
    "emballasje": (
        "Inntektene kommer i hovedsak fra emballasje som kundene kjøper løpende, "
        "ikke fra store enkeltordrer. Etterspørselen følger forbruket av mat og "
        "drikke, og svinger mindre med konjunkturene enn hos industriselskaper "
        "som lever av ordrer. Marginen avhenger av prisene på kartong, plast og "
        "energi, og av hvor raskt høyere kostnader kan sendes videre til kundene "
        "gjennom prisavtalene. Regler for plast og gjenvinning kan flytte "
        "etterspørsel mellom materialer. Følg volumene, råvareprisene og "
        "investeringene i nye fabrikker."
    ),
    "holding": (
        "Selskapet eier store poster i andre selskaper, børsnoterte og unoterte, "
        "og mye av pengene det deler ut, kommer fra utbyttene det selv mottar fra "
        "dem. Utbyttet følger derfor hva de største eierpostene betaler og hvordan "
        "de går. Følg utbyttene og resultatene i de største postene."
    ),
}

BRANSJE_RISIKOER = {
    "roro": [
        "Lavere eksport av biler og maskiner gir færre laster",
        "Avtalene fornyes til nye rater, som kan være lavere",
        "Mange nye skip i markedet kan presse ratene",
    ],
    "markedsplass": [
        "Færre bolig- og bilsalg gir lavere annonsevolum",
        "Et svakere arbeidsmarked gir færre stillingsannonser",
        "Konkurranse om annonsørene kan presse prisene",
    ],
    "forsikring": [
        "Store skadeår med storm og flom kan presse forsikringsresultatet",
        "Svake finansmarkeder gir lavere avkastning på kundenes og selskapets midler",
        "Solvenskravene begrenser hva som kan deles ut",
    ],
    "inkasso": [
        "Svakere betalingsevne hos skyldnerne gir lavere innkreving enn beregnet",
        "Høyere renter gjør det dyrere å finansiere nye porteføljer",
        "Høy gjeld gjør utbyttet avhengig av lånevilkårene",
    ],
    "meglerhus": [
        "Inntektene faller raskt når kapitalmarkedene er svake",
        "Konkurranse om nøkkelpersoner og kunder",
        "Utbyttet følger årets transaksjonsvolum og kan svinge mye",
    ],
    "seismikk": [
        "Oljeselskapenes letebudsjetter styrer etterspørselen etter data",
        "Nye data krever store investeringer før salget er sikret",
        "Syklisk inntjening gjør utbyttet konjunkturavhengig",
    ],
    "prosjekt": [
        "Fastpriskontrakter kan gi tap om kostnadene øker",
        "Ordreinngangen avhenger av kundenes investeringsbeslutninger",
        "Syklisk inntjening gjør utbyttet konjunkturavhengig",
    ],
    "investeringsselskap": [
        "Utbyttet avhenger av salg av eierposter og kommer ujevnt",
        "Verdien av eierpostene følger markedene de er i",
    ],
    "havvind": [
        "Utsatte eller avlyste vindparker gir færre oppdrag og kan gi ledige skip",
        "Strømpriser, renter og statlig støtte avgjør hvor mange nye parker som bygges",
        "Nye skip krever store investeringer som binder kontanter",
    ],
    "emballasje": [
        "Høyere priser på kartong, plast og energi presser marginene til prisene er justert",
        "Nye fabrikker binder kontanter før de gir inntekter",
        "Valutakurser påvirker resultatet og utbyttet målt i kroner",
    ],
    "holding": [
        "Utbyttet avhenger av hva de største eierpostene deler ut",
        "Verdien av eierpostene følger markedene og bransjene de er i",
    ],
}


_SEKTOR_DRIVER_UTDYPET = {
    "Energi": (
        "Utbyttet drives primært av olje- og gasspriser. Høye råvarepriser gir "
        "rom for ekstraordinære utbetalinger, mens lave priser raskt kan presse "
        "kontantstrømmen. Produksjonsvolum, feltutvikling og investeringsprogram "
        "er viktige sekundærfaktorer. Følg med på selskapets guiding for fri "
        "kontantstrøm — det er det som finansierer utbyttet."
    ),
    "Finans": (
        "Netto renteinntekter — differansen mellom utlåns- og innskuddsrenter — "
        "er den viktigste inntektskilden. Norges Banks styringsrente påvirker "
        "marginene direkte. Kredittap og myndighetenes kapitalkrav (CET1-ratio) "
        "setter øvre grense for hva som kan deles ut. Følg kvartalsmeldingene "
        "for utlånsvekst og mislighold."
    ),
    "Havbruk": (
        "Laksepris er den suverent viktigste faktoren. En sterk laksekvart kan "
        "mer enn doble utbyttekapasiteten fra et svakt år. Biologisk risiko — "
        "lakselus, sykdom, smolt-overlevelse — er umulig å planlegge fullt ut "
        "og kan gi overraskende svake kvartal. Følg spotprisene på laks og "
        "selskapets biologiske driftsrapporter."
    ),
    "Shipping": (
        "Fraktrater bestemmer inntjeningen nesten alene. Ratene svinger kraftig "
        "med balansen mellom tilbud av tonnasje og etterspørsel fra global handel. "
        "Ny tonnasje fra ordreboken, skraping av eldre skip og geopolitikk "
        "(Rødehavet, Suezkanalen) er viktige drivere. Mange shippingselskaper "
        "deler ut det meste av overskuddet — hyppig utbytte er vanlig, men høy yield "
        "kan forsvinne like fort som den kom."
    ),
    "Eiendom": (
        "Leieinntekter fra kontrakter gir forutsigbar kontantstrøm, men "
        "refinansieringsrisiko og eiendomsverdi påvirkes sterkt av rentenivået. "
        "Ledighet og kontraktsfornyelse i porteføljen er nøkkeltall å følge. "
        "I perioder med høye renter stiger finansieringskostnadene og kan "
        "presse utbyttet selv om leieinntektene er stabile."
    ),
    "Telekommunikasjon": (
        "Stabil abonnementsbase gir høy forutsigbarhet. Konkurranse om "
        "abonnenter, investeringer i 5G-infrastruktur og regulatoriske "
        "beslutninger om frekvenstildelinger påvirker langsiktig kapasitet "
        "til utbyttevekst. Sektoren er defensiv, men vekstpotensialet er "
        "begrenset av markedsmetning."
    ),
    "Industri": (
        "Ordreinngangen gir 6–18 måneders forutsikt på inntjening. "
        "Backlog-størrelse og book-to-bill-ratio er de viktigste "
        "ledende indikatorene. Konjunktursensitivitet varierer — selskaper "
        "med langsiktige forsvars- eller infrastrukturkontrakter er mer "
        "defensive enn de som lever av korte industrioppdrag."
    ),
    "Fornybar energi": (
        "Strømprisene i Nordic-markedet og tilgang på konsesjon er "
        "avgjørende. Høye strømpriser gir ekstraordinær inntjening og "
        "rom for sjenerøse utbytter, mens lave priser — særlig i fuktige "
        "år med mye vannkraft — kan halvere utbyttekapasiteten. Følg med "
        "på terminkurver for kraft og selskapets produksjonsveiledning."
    ),
    "Sjømat": (
        "Eksportpriser, biologisk driftsresultat og markedsadgang "
        "er de tre nøkkelvariablene. EU-tollsatser og handelsavtaler "
        "kan påvirke marginen betydelig. Biologisk risiko gir store "
        "kvartalsvise svingninger — gode biologiår gir rom for "
        "ekstraordinære utbytter."
    ),
    "Kommunikasjonstjenester": (
        "Inntektene kommer fra abonnement, annonsering eller innhold, og "
        "forutsigbarheten avhenger sterkt av hvilken av delene som dominerer. "
        "Abonnementsbaserte selskaper har stabil kontantstrøm og tåler "
        "utbytte godt, mens annonsefinansierte er konjunkturutsatte — "
        "annonsebudsjetter kuttes tidlig i en nedtur. Følg utviklingen i "
        "abonnenttall og annonseinntekter hver for seg."
    ),
    "Materialer": (
        "Råvarepriser (aluminium, gjødsel, trevirke m.m.) og "
        "valutakurser driver marginen. Sektoren er sensitiv for "
        "globale makrotrend og Kinas etterspørsel. Kapasitetsutnyttelse "
        "og energikostnader er operasjonelle nøkkeltall."
    ),
    "Helsevern": (
        "Produktgodkjenninger, patentstatus og refusjonsbeslutninger "
        "fra helsemyndigheter er de viktigste hendelsene. Marginen er "
        "relativt stabil, men ett negativt regulatorisk vedtak kan "
        "endre bildet raskt. Utbyttet er typisk lavere og mer stabilt "
        "enn i sykliske sektorer."
    ),
    "Forbruksvarer": (
        "Kjøpekraft og forbrukertillit driver volum. Konkurranse fra "
        "netthandel og private labels presser marginene i detaljhandel. "
        "Merkevarestyrke og distribusjonsnett er varige konkurransefortrinn "
        "som gir stabil kontantstrøm over tid."
    ),
    "Forsyning": (
        "Regulerte tariffer fra myndighetene gir svært forutsigbar "
        "inntjening — det gjør sektoren defensiv og rentesensitiv. "
        "Renteoppgang øker finansieringskostnadene og gjør aksjen "
        "relativt mindre attraktiv enn obligasjoner. Utbytteveksten "
        "er typisk lav og stabil."
    ),
    "Energitjenester": (
        "Aktivitetsnivået på norsk sokkel og internasjonalt offshore "
        "er den primære driveren. Oljepris påvirker kundenes vilje til "
        "å sette i gang nye prosjekter. Kontraktsdekning og dag-rater "
        "for rigger og fartøy gir direkte innsikt i inntjeningsutsiktene."
    ),
    "Informasjonsteknologi": (
        "Omsetningsvekst og marginer drives av kontrakter, "
        "konsulentkapasitet og produktlisenser. IT-sektoren er "
        "generelt mindre syklisk enn energi og shipping, men "
        "utbyttet er sjelden høyt — selskaper foretrekker å "
        "reinvestere i vekst."
    ),
}

def _lag_investor_vurdering(a, sektor_snitt, o=None):
    """To seksjoner: vurdering som utbytteaksje, og hva som driver utbyttet."""
    o = o or NB
    ticker  = a["ticker"]
    navn    = o.navn(a)
    sektor  = a.get("sektor") or "Annet"
    yield_  = a.get("utbytte_yield") or 0
    snitt5  = a.get("snitt_yield_5ar") or 0
    ar_med  = a.get("ar_med_utbytte") or 0
    payout  = a.get("payout_ratio") or 0
    vekst   = vekst_5ar_vist(a)
    sn      = (sektor_snitt or {}).get(sektor, 0)

    if not yield_:
        return ""

    # ── Vurdering ──────────────────────────────────────────────────────────
    vurdering_deler = []

    # Stabilitetsvurdering
    rekke = utbytterekke(a)
    rad = rekke["rad"] if rekke else 0
    if rad >= 15:
        vurdering_deler.append(
            o("{navn} er en av de mest rutinerte utbyttebetalerne på Oslo Børs med {rad} "
              "sammenhengende år med utbytte.", navn=navn, rad=rad)
        )
    elif rad >= 7:
        # «Konsistent utbytteevne» sa noe om nivået som rekken ikke viser: OET
        # fikk det med to kutt og åttedobling mellom laveste og høyeste år.
        vurdering_deler.append(o("{navn} har betalt utbytte {rad} år på rad.", navn=navn, rad=rad))
    elif rad >= 3 and rekke["brutt"]:
        # «Historikken er begrenset» sto om STB med 17 år og SPOG med 25 år,
        # fordi bare den nåværende rekken ble lest (tallkontrollen 2026-10-19).
        vurdering_deler.append(
            o("{navn} har betalt utbytte de siste {rad} årene. Medregnet årene før bruddet har "
              "selskapet betalt i {totalt} av årene vi har tall for.",
              navn=navn, rad=rad, totalt=rekke['totalt'])
        )
    elif rad >= 3:
        # Samme ord som merket «Moderat utbyttehistorikk»; «begrenset» sto
        # ved siden av det på 14 sider (2026-10-19).
        vurdering_deler.append(
            o("{navn} har betalt utbytte de siste {rad} årene, en kortere rekke enn de mest "
              "etablerte utbyttebetalerne på børsen.", navn=navn, rad=rad)
        )

    # Yield-karakter relativt til sektor
    if sn > 0:
        if yield_ >= sn * 1.2:
            vurdering_deler.append(
                o("Yielden på {yld} er klart over sektorsnittet for {sektor} ({sn}), noe som "
                  "reflekterer enten høy utbyttekapasitet eller at markedet priser inn høyere "
                  "risiko.", yld=o.pst(yield_, 1), sektor=o.sektor(sektor), sn=o.pst(sn, 1))
            )
        elif yield_ <= sn * 0.8:
            # «Men X kompenserer typisk med høyere stabilitet eller sterkere
            # vekstutsikter» sto på 50 sider uten at noe i dataene bar den
            # (tallkontrollen 2026-10-12).
            vurdering_deler.append(
                o("Yielden på {yld} er under sektorsnittet for {sektor} ({sn}).",
                  yld=o.pst(yield_, 1), sektor=o.sektor(sektor), sn=o.pst(sn, 1))
            )
        else:
            vurdering_deler.append(
                o("Yielden på {yld} er nær sektorsnittet for {sektor} ({sn}).",
                  yld=o.pst(yield_, 1), sektor=o.sektor(sektor), sn=o.pst(sn, 1))
            )
    elif yield_ >= 7:
        vurdering_deler.append(
            o("Med en direkteavkastning på {yld} er {ticker} blant de høyest-yielding aksjene på "
              "Oslo Børs.", yld=o.pst(yield_, 1), ticker=ticker)
        )

    # Payout-vurdering
    if payout > 0:
        if payout < 45:
            vurdering_deler.append(
                o("Utbetalingsgraden på {payout} er lav, noe som gir solid buffer", payout=o.pst(payout, 0))
                + ("." if utbyttekutt(a) or aarets_nedgang(a, grense=KUTT_ANDEL)
                   else o(" og rom for utbytteøkninger fremover."))
            )
        elif over_hele_overskuddet(payout):
            # «De fleste av overskuddskronene deles ut» sto ved 441 % (AKAST),
            # 311 % (PUBLI) og 22 andre (tallkontrollen 2026-12-07).
            vurdering_deler.append(
                o("Utbetalingsgraden på {payout} betyr at selskapet deler ut mer enn det tjener, "
                  "og utbyttet er dermed sensitivt for inntjeningsfall.", payout=o.pst(payout, 0))
            )
        elif payout > 90:
            vurdering_deler.append(
                o("Utbetalingsgraden på {payout} er høy — de fleste av overskuddskronene deles "
                  "ut, og utbyttet er dermed sensitivt for inntjeningsfall.", payout=o.pst(payout, 0))
            )

    # Veksttendensen
    topp = vekst_fra_topp(a)
    if vekst is not None and vekst > 3 and topp:
        topp_ar, topp_belop, siste_ar, siste_belop = topp
        vurdering_deler.append(
            o("Målt fra første til siste hele år har utbyttet vokst med {vekst} per år, men "
              "toppen var {topp_belop} NOK i {topp_ar}, og ",
              vekst=o.pst(vekst, 1), topp_belop=o.nf(topp_belop, 2), topp_ar=topp_ar)
            + (o("for {siste_ar} er det betalt {siste_belop} NOK.",
                 siste_ar=siste_ar, siste_belop=o.nf(siste_belop, 2))
               if siste_ar >= datetime.date.today().year
               else o("{siste_ar} endte på {siste_belop} NOK.", siste_ar=siste_ar, siste_belop=o.nf(siste_belop, 2)))
        )
    elif vekst is not None and vekst > VEKST_FRAMSKRIV_MAKS:
        # «Attraktivt for langsiktige reinvesteringsstrategier» sto på ti sider
        # der «Passer for» sier at takten ikke kan regnes fram (WWI med
        # 60,7 %, tallkontrollen 2026-11-02).
        vurdering_deler.append(
            o("Utbyttet har vokst med {vekst} per år de siste fem årene, regnet fra et lavt "
              "utgangspunkt. Det sier lite om takten framover.", vekst=o.pst(vekst, 1))
        )
    elif vekst is not None and vekst > 3:
        vurdering_deler.append(
            o("Utbyttet har vokst med {vekst} per år de siste fem årene, noe som gjør det "
              "attraktivt for langsiktige reinvesteringsstrategier.", vekst=o.pst(vekst, 1))
        )
    elif vekst is not None and vekst < -5 and aarets_oppgang(a):
        opp_ar, opp_belop, fjor_ar, fjor_belop = aarets_oppgang(a)
        vurdering_deler.append(
            o("Målt fra første til siste hele år har utbyttet falt med {vekst} per år, men for "
              "{opp_ar} er det betalt {opp_belop} NOK, mot {fjor_belop} NOK for {fjor_ar}.",
              vekst=o.pst(abs(vekst), 1), opp_ar=opp_ar, opp_belop=o.nf(opp_belop, 2), fjor_belop=o.nf(fjor_belop, 2), fjor_ar=fjor_ar)
        )
    elif vekst is not None and vekst < -5:
        # Vinduet kan være fire år (HUNT 2022–2025), så årene står i setningen.
        periode = vekst_periode(a)
        if periode:
            vurdering_deler.append(
                o("Fra {periode} til {periode2} falt utbyttet med {vekst} per år, til sammen "
                  "{samlet_endring}. Det krever at investoren setter seg inn i hva som har "
                  "drevet nedgangen.",
                  periode=periode[0], periode2=periode[2], vekst=o.pst(abs(vekst), 1), samlet_endring=o.pst(abs(_samlet_endring(periode)), 1))
            )
        else:
            vurdering_deler.append(
                o("Målt fra første til siste hele år har utbyttet falt med {vekst} per år. Det "
                  "krever at investoren setter seg inn i hva som har drevet nedgangen.",
                  vekst=o.pst(abs(vekst), 1))
            )

    vurdering_html = (
        o('<div class="vurdering-seksjon"><h2>Vurdering som utbytteaksje</h2><p '
          'class="vurdering-tekst">{x}</p></div>', x=" ".join(vurdering_deler))
    ) if vurdering_deler else ""

    # ── Hva driver utbyttet ─────────────────────────────────────────────────
    driver_tekst = (_BRANSJE_DRIVER_UTDYPET.get(BRANSJE.get(ticker))
                    or _SEKTOR_DRIVER_UTDYPET.get(sektor, ""))
    # Sektorteksten alene ga 16 varianter på 155 sider. Overskriften lover noe
    # om denne aksjen, så avsnittet skal også si noe om den — det andre leddet
    # bygges av selskapets egne tall.
    eget_ledd = _driver_selskapsledd(a, sektor, o)
    driver_html = (
        o('<div class="driver-seksjon"><h2>Hva driver utbyttet i {ticker}?</h2><p '
          'class="driver-tekst">{driver_tekst}</p>', ticker=ticker, driver_tekst=o(driver_tekst))
        + (f'<p class="driver-tekst">{eget_ledd}</p>' if eget_ledd else "")
        + f'</div>'
    ) if driver_tekst else ""

    return vurdering_html + driver_html


_DEFENSIVE_SEKTORER_PY = {'Finans', 'Eiendom', 'Helse', 'Forsyning', 'Telekommunikasjon', 'Dagligvarer'}
_SYKLISKE_SEKTORER_PY  = {'Energi', 'Shipping', 'Sjømat', 'Materialer', 'Industri'}


def _beregn_risiko_py(a):
    poeng = 0
    sektor = a.get('sektor', '')
    if sektor in _SYKLISKE_SEKTORER_PY:
        poeng += 2
    elif sektor not in _DEFENSIVE_SEKTORER_PY:
        poeng += 1
    ar = _stabile_ar(a)
    if ar < 3:
        poeng += 2
    elif ar < 7:
        poeng += 1
    payout = a.get('payout_ratio') or 0
    if payout > 90:
        poeng += 2
    elif payout > 75:
        poeng += 1
    elif 0 < payout < 50:
        poeng -= 1
    # Registrert utenfor EØS. None er «uavklart», ikke «nei» — se ask_status().
    if a.get('ask_egnet', True) is False:
        poeng += 1
    mv = a.get('markedsverdi') or 0
    if 0 < mv < 1e9:
        poeng += 1
    elif mv > 10e9:
        poeng -= 1
    if (a.get('utbytte_yield') or 0) > 12:
        poeng += 1
    # En aksje som har satt ned utbyttet mellom to hele år, er ikke lav
    # utbytterisiko: «Lav risiko» sto ved «Utbyttet er kuttet før» på 18 sider
    # (tallkontrollen 2026-10-19). Kuttet løfter den til minst moderat.
    # Årets utbetaling teller også for årlige betalere: EIOF sto med «Lav
    # risiko» og «rom for utbytteøkninger» etter å ha gått fra 0,30 til 0,20 kr
    # (tallkontrollen 2026-12-07).
    if poeng <= 1 and not utbyttekutt(a) and not aarets_nedgang(a, grense=KUTT_ANDEL):
        return 'lav'
    if poeng <= 3:
        return 'moderat'
    return 'hoy'


# Over denne årlige veksten skrives ingen doblingstid (speiles i ui.js).
VEKST_FRAMSKRIV_MAKS = 25


# Siste hele år må ligge på minst 90 % av toppen for at femårsveksten skal
# kunne leses som vekst. Under det har utbyttet falt fra et høyere nivå.
VEKST_TOPP_ANDEL = 0.9


def vekst_fra_topp(a, i_dag=None):
    """(topp_ar, topp, siste_ar, siste) når siste hele år ligger klart under toppen.

    `utbytte_vekst_5ar` måler fra første til siste hele år og ser ikke hva som
    skjedde imellom. EQNR fikk «Utbyttevekst» og «dobles utbyttet på ca. 2 år»
    fra +40,1 % per år, fordi 2021 (4,97 kr) var et bunnår, mens utbyttet hadde
    falt fra 35,64 kr i 2023 til 19,16 kr i 2025 (2026-10-11). Tallet er riktig
    målt, tolkningen var det ikke.

    Første år i `utbytte_per_ar` regnes ikke som topp. Det er startpunktet, og
    for bankene i 2021 er det det utsatte utbyttet beregn_utbytte_vekst()
    hopper over. None når veksten ikke er brutt eller serien mangler.
    """
    # Ordinært, og med årets utbytte for årlige betalere som har betalt
    # (aarets_arsutbytte(): TINDE 9,00 → 4,90 i 2026).
    per_ar = ordinaer_per_ar(a)
    try:
        ar = sorted((int(k), float(v or 0)) for k, v in per_ar.items())
    except (TypeError, ValueError):
        return None
    aarets = aarets_arsutbytte(a, i_dag)
    hele = list(ar)
    if aarets and ar and aarets[0] > ar[-1][0]:
        ar.append(aarets)
    if len(ar) < 3:
        return None
    siste_ar, siste = ar[-1]
    topp_ar, topp = max(ar[1:], key=lambda x: x[1])
    if topp <= 0:
        return None
    # Femårsveksten er målt på hele år. EPR sto med «Utbyttevekst» og «vokst
    # 6,7 % per år» mens siste hele år (3,50) lå 12,5 % under toppen (4,00) og
    # siden sa «satt ned to ganger». Årets utbetaling (3,75) berget den fra
    # regelen, så det siste hele året teller også (tallkontrollen 2026-12-07).
    if len(hele) >= 3 and hele[-1][1] < VEKST_TOPP_ANDEL * max(v for _, v in hele[1:]):
        siste_ar, siste = hele[-1]
        topp_ar, topp = max(hele[1:], key=lambda x: x[1])
        return topp_ar, topp, siste_ar, siste
    if siste >= VEKST_TOPP_ANDEL * topp:
        return None
    return topp_ar, topp, siste_ar, siste


def _beregn_mal_py(a):
    mal = []
    # Også på pause når hendelsen ellers beholder målene: ENH (mulig_fusjon)
    # fikk «utbyttet kommer fire ganger i året» med utdelingene utsatt (02.12.2026).
    if hendelse_uten_mal(a) or utdelinger_paa_pause(a):
        return mal
    sektor = a.get('sektor', '')
    # Uten kutt: SRHA fikk «Stabil inntekt … uten store overraskelser» med
    # «kuttet før, fra 16,20 til 13,10 kroner i 2023» på samme side (2026-10-19).
    if (sektor in _DEFENSIVE_SEKTORER_PY
            and _stabile_ar(a) >= 7
            and 0 < (a.get('payout_ratio') or 0) < 80
            and not utbyttekutt(a)
            and not aarets_nedgang(a, grense=KUTT_ANDEL)):
        mal.append('stabil')
    if (vekst_5ar_vist(a) or 0) > 3 and not vekst_fra_topp(a):
        mal.append('vekst')
    # Ikke for utdeling fra salg: AKAST fikk «Passer investorer som prioriterer
    # løpende inntekt» med 45,1 % mens meta sa «ikke løpende utbytte»
    # (tallkontrollen 2026-12-07).
    if (a.get('utbytte_yield') or 0) >= 6 and not a.get('utenfor_rangering'):
        mal.append('hoy_yield')
    if a.get('frekvens') in ('Kvartalsvis', 'Månedlig'):
        mal.append('kvartalsvis')
    return mal


def _lag_investor_badges(a, o=None):
    """Badges med forklaringer for risikoprofil og investormål."""
    o = o or NB
    risiko = _beregn_risiko_py(a)
    mal    = _beregn_mal_py(a)

    sektor  = a.get('sektor', '')
    ar      = a.get('ar_med_utbytte') or 0
    payout  = a.get('payout_ratio') or 0
    mv      = a.get('markedsverdi') or 0
    yield_  = a.get('utbytte_yield') or 0
    vekst   = vekst_5ar_vist(a) or 0
    land    = a.get('inkorporeringsland', 'Norge')
    ask     = a.get('ask_egnet', True)
    frekvens = a.get('frekvens', '')

    # --- Risikoforklaring ---
    risiko_tekst  = {'lav': o("Lav risiko"), 'moderat': o("Moderat risiko"), 'hoy': o("Høy risiko")}
    risiko_klasse = {'lav': 'investor-risiko-lav', 'moderat': 'investor-risiko-moderat', 'hoy': 'investor-risiko-hoy'}

    risiko_punkter = []
    if sektor in _SYKLISKE_SEKTORER_PY:
        risiko_punkter.append(o("Syklisk sektor ({sektor}) — utbytte svinger med konjunkturer", sektor=o.sektor(sektor)))
    elif sektor not in _DEFENSIVE_SEKTORER_PY:
        risiko_punkter.append(o("Sektor ({sektor}) har en viss konjunktureksponering", sektor=o.sektor(sektor)))
    else:
        risiko_punkter.append(o("Defensiv sektor ({sektor}) — relativt stabile inntekter", sektor=o.sektor(sektor)))

    rekke = utbytterekke(a)
    # Et selskap som ikke har betalt på flere år, skal ikke få «Moderat
    # utbyttehistorikk (5 år)» — BINT sist i 2016 (2026-10-06). Og et brudd
    # nevnes uansett hvor lang den nåværende rekken er: SOGN fikk «Lang
    # utbyttehistorikk (17 år) — vist evne til stabil utbetaling» med 8 år på
    # rad (tallkontrollen 2026-10-12). Lengden bygger på rekken, ikke antallet.
    lengde = rekke["rad"] if rekke else ar
    if rekke and rekke["brutt"]:
        naa = (o("ingen utbytte siden {siste}", siste=rekke['siste']) if rekke["rad"] == 0
               else o("sammenhengende siden {fra}", fra=rekke['fra']))
        risiko_punkter.append(o("Utbytte i {totalt} år, men med brudd — {naa}", totalt=rekke["totalt"], naa=naa))
    elif lengde == 0:
        risiko_punkter.append(o("Ingen registrert utbyttehistorikk"))
    elif lengde < 3:
        risiko_punkter.append(o("Kort utbyttehistorikk ({lengde} år) — begrenset dokumentasjon", lengde=lengde))
    elif lengde < 7:
        risiko_punkter.append(o("Moderat utbyttehistorikk ({lengde} år)", lengde=lengde))
    else:
        risiko_punkter.append(o("Lang utbyttehistorikk ({lengde} år på rad)", lengde=lengde))

    kutt = utbyttekutt(a)
    if kutt:
        risiko_punkter.append(o("Utbyttet er satt ned før, sist i {kutt}", kutt=kutt[-1][1]["ar"])
                              + _pauser_etter_tekst(a, kutt[-1][1]["ar"], o))

    if utdelinger_paa_pause(a):
        # HSPG: «lite buffer ved inntjeningsfall» om et utbytte banken ikke betaler.
        pass
    elif payout > 90:
        risiko_punkter.append(o("Svært høy payout ratio ({payout}) — lite buffer ved "
                                "inntjeningsfall", payout=o.pst(payout, 0)))
    elif payout > 75:
        risiko_punkter.append(o("Høy payout ratio ({payout}) — begrenset reinvesteringsevne", payout=o.pst(payout, 0)))
    elif 0 < payout < 50:
        risiko_punkter.append(o("Sunn payout ratio ({payout}) — god buffer", payout=o.pst(payout, 0)))

    if 0 < mv < 1e9:
        risiko_punkter.append(o("Lav markedsverdi ({mv} mrd NOK) — økt kursvolatilitet", mv=o.tusen(mv/1e9, 1)))
    elif mv > 10e9:
        risiko_punkter.append(o("Stor markedsverdi ({mv} mrd NOK) — likvid og stabil", mv=o.tusen(mv/1e9, 0)))

    if yield_ > 12 and not a.get('utenfor_rangering'):
        risiko_punkter.append(o("Svært høy yield ({yld}) — kan indikere markedsskepsis til "
                                "bærekraft", yld=o.pst(yield_, 1)))

    status = ask_tekst(a, o=o)[0]
    if status == 'utenfor_eos':
        risiko_punkter.append(o("Registrert utenfor EØS ({land}) — kan ikke holdes i ASK", land=o.land(land)))
    elif status == 'growth':
        risiko_punkter.append(o("Handles på Euronext Growth og kan først holdes i ASK fra 1. "
                                "januar 2027"))

    li_risiko = ''.join(f'<li>{p}</li>' for p in risiko_punkter)

    risiko_html = (
        f'<div class="investor-forklaring risiko-{risiko}">'
        f'<div class="investor-forklaring-tittel">'
        f'<span class="investor-badge {risiko_klasse.get(risiko, "")}">{risiko_tekst.get(risiko)}</span>'
        f'</div>'
        f'<ul class="investor-forklaring-liste">{li_risiko}</ul>'
        f'</div>'
    )

    # --- Målforklaring ---
    mal_tekst = {
        'stabil':     o("Stabil inntekt"),
        'vekst':      o('Utbyttevekst'),
        'hoy_yield':  o("Høy yield"),
        'kvartalsvis': o.frekvens(frekvens if frekvens in ('Kvartalsvis', 'Månedlig') else 'Kvartalsvis'),
    }
    frekvens_forklaring = (
        o("utbyttet kommer tolv ganger i året, den jevneste profilen som finnes på Oslo Børs")
        if frekvens == 'Månedlig' else
        o("utbyttet kommer fire ganger i året")
    )
    # Doblingstiden er en framskriving og står derfor som en betingelse. Over
    # VEKST_FRAMSKRIV_MAKS regnes den ikke ut: SUBC fikk «dobles på ca. 1 år»
    # fra +59,7 % (tallkontrollen 2026-10-19). Så høy vekst over fem år sier
    # mest om hvor lavt utbyttet startet.
    doblingsar = (round(70 / vekst)
                  if 0 < vekst <= VEKST_FRAMSKRIV_MAKS else None)
    if doblingsar:
        vekst_suffix = (o(" Holder veksten på +{vekst} per år seg, dobles utbyttet på ca. "
                          "{doblingsar} år.", vekst=o.pst(vekst, 1), doblingsar=doblingsar))
    elif vekst > VEKST_FRAMSKRIV_MAKS:
        vekst_suffix = (o(" Historisk vekst +{vekst} per år. En så høy takt sier mest om hvor "
                          "lavt utbyttet startet, så vi regner den ikke fram.", vekst=o.pst(vekst, 1)))
    else:
        vekst_suffix = o(" Historisk vekst +{vekst} per år.", vekst=o.pst(vekst, 1))
    mal_forklaring = {
        'stabil':
            o("Passer investorer som vil ha forutsigbar utbytteinntekt uten store overraskelser. ")
            + (o("{rad} år med sammenhengende utbetaling i defensiv sektor gir god synlighet "
                 "fremover.", rad=rekke["rad"])
             if rekke else o("Lang utbyttehistorikk i defensiv sektor gir god synlighet fremover.")),
        'vekst':
            o("Passer investorer med lang horisont som vil at utbyttet skal vokse raskere enn "
              "inflasjonen.")
            + vekst_suffix,
        'hoy_yield':
            o("Passer investorer som prioriterer løpende inntekt fremfor kursvekst. {yld} "
              "direkteavkastning er vesentlig over markedssnittet — ", yld=o.pst(yield_, 1))
            # payout == 0 betyr «ukjent», ikke «lav». Uten dette skillet påsto
            # vi at utbyttet var håndterbart for aksjer vi mangler payout for.
            + (o("vurder om utbyttet er bærekraftig på sikt.") if payout > 80
               else o("payout ratio indikerer at utbyttet er håndterbart.") if payout > 0
               else o("vi mangler payout ratio for denne aksjen, så utbyttets dekning er ikke "
                      "vurdert.")),
        'kvartalsvis':
            o("Passer investorer som trenger jevn kontantstrøm — {frekvens_forklaring}.",
              frekvens_forklaring=frekvens_forklaring),
    }

    if not mal:
        mal_html = ''
    else:
        rader = ''.join(
            f'<div class="investor-mal-rad">'
            f'<span class="investor-badge investor-mal">{mal_tekst.get(m, m)}</span>'
            f'<span class="investor-mal-tekst">{mal_forklaring.get(m, "")}</span>'
            f'</div>'
            for m in mal
        )
        mal_html = o('<div class="investor-mal-seksjon"><p class="investor-mal-header">Passer '
                     'for</p>{rader}</div>', rader=rader)

    badges_rad = (
        f'<span class="investor-badge {risiko_klasse.get(risiko, "")}">{risiko_tekst.get(risiko)}</span>'
        + ''.join(f'<span class="investor-badge investor-mal">{mal_tekst.get(m, m)}</span>' for m in mal)
    )

    return (
        f'<div class="investor-profil-seksjon">'
        f'<div class="investor-badges-rad">{badges_rad}</div>'
        + risiko_html + mal_html +
        f'</div>'
    )


# ── Aksjesparekonto (ASK) ─────────────────────────────────────────────────────
#
# ASK krever to ting: at selskapet er hjemmehørende i EØS, og at aksjen er
# børsnotert eller, fra og med inntektsåret 2027, tatt opp til handel på en
# multilateral handelsfasilitet (skatteloven § 10-21 andre ledd).
# `ask_egnet` i tickers.json svarer bare på det første: true, false, eller
# null når selskapet er registrert utenfor EØS, men ledes fra et EØS-land, så
# det skattemessige hjemstedet ikke er avklart (OET og CAPT, begge
# Marshalløyene og Hellas). Børsen avgjør det andre. Euronext Growth er en
# multilateral handelsfasilitet, ikke et regulert marked, og alle 14
# Growth-aksjene sto som «kan holdes i ASK» fram til 2026-10-09.
#
# Stortinget vedtok 14.12.2026 å åpne ASK for aksjer på multilaterale
# handelsfasiliteter (Lovvedtak 20 (2026-2027)), «med virkning fra og med
# inntektsåret 2027». ASK_MHF_FRA er datoen, og ASK_MHF_FRA i ui.js må være
# den samme. Growth-aksjene skifter av seg selv den dagen.
ASK_MHF_FRA = "2027-01-01"

# «registrert på Bermuda», ikke «i Bermuda».
_LAND_MED_PAA = {"Bermuda", "Marshalløyene", "Kypros", "Færøyene", "Caymanøyene",
                 "Jersey", "Guernsey", "Isle of Man", "Island", "Malta", "Jomfruøyene"}


# Trekker ikke kildeskatt på utbytte til aksjonærer i Norge (PwC Worldwide Tax
# Summaries, kontrollert 2026-10-10).
UTEN_KILDESKATT = ("Norge", "Bermuda", "Singapore", "Kypros")


def _registrert_i(land):
    return f"{'på' if land in _LAND_MED_PAA else 'i'} {land}"


def ask_status(eos, bors, i_dag=None):
    """Kan aksjen holdes i ASK? 'ja', 'utenfor_eos', 'growth' eller 'uavklart'.

    `eos` er `ask_egnet` fra tickers.json. Registrert utenfor EØS vinner over
    Growth, for det er grunnen som ikke går bort 1. januar 2027.
    """
    if eos is False:
        return "utenfor_eos"
    if "growth" in (bors or "").lower():
        dag = str(i_dag or datetime.date.today())[:10]
        if dag < ASK_MHF_FRA:
            return "growth"
    if eos is None:
        return "uavklart"
    return "ja"


def sett_ask_felter(a, eos, land, i_dag=None):
    """Skriver ask_egnet, inkorporeringsland og ask_status på raden. Muterer `a`.

    `ask_egnet` beholder betydningen fra tickers.json (hjemstedet), og
    `ask_status` er svaret leseren får. Statusen regnes ut på hver kjøring,
    så den skifter av seg selv den dagen ASK_MHF_FRA nås.
    """
    a["ask_egnet"] = eos
    a["inkorporeringsland"] = land
    a["ask_status"] = ask_status(eos, a.get("bors"), i_dag)


def ask_tekst(a, i_dag=None, o=None):
    """(status, setning) om ASK for aksjesiden. Samme ordlyd som askTekst() i ui.js."""
    o = o or NB
    land = a.get("inkorporeringsland") or "Norge"
    status = a.get("ask_status") or ask_status(a.get("ask_egnet", True), a.get("bors"), i_dag)
    if status == "utenfor_eos":
        return status, (o("Selskapet er registrert {land}, utenfor EØS, og aksjen kan ikke "
                          "holdes i ASK.", land=o.registrert(land)))
    if status == "growth":
        return status, (o("Aksjen handles på Euronext Growth og kan ikke holdes i ASK i 2026. "
                          "Fra 1. januar 2027 åpnes ASK for slike aksjer. Det vedtok Stortinget "
                          "14. desember 2026."))
    if status == "uavklart":
        return status, (o("Selskapet er registrert {land}, utenfor EØS, men ledes fra et "
                          "EØS-land. ASK krever at selskapet er skattemessig hjemmehørende i "
                          "EØS, og det har vi ikke fått bekreftet. Spør banken eller megleren "
                          "din før du kjøper aksjen på ASK.", land=o.registrert(land)))
    marked = (o("handles på Euronext Growth") if "growth" in (a.get("bors") or "").lower()
              else o("er notert på Oslo Børs"))
    return status, (o("Selskapet er registrert {land} og aksjen {marked}, så den kan holdes i "
                      "ASK.", land=o.registrert(land), marked=marked))


def _lag_kontoer_seksjon(a, o=None):
    """Viser hvilke kontotyper aksjen kan handles på (ASK-eligibilitet)."""
    o = o or NB
    status, tekst = ask_tekst(a, o=o)
    if status == "ja":
        ask_badge = (
            o('<div class="konto-rad"><span '
              'class="konto-ok">✓</span><div><strong>Aksjesparekonto '
              '(ASK)</strong><p>{tekst}</p></div></div>', tekst=tekst)
        )
    elif status == "uavklart":
        ask_badge = (
            o('<div class="konto-rad konto-uavklart"><span '
              'class="konto-usikker">?</span><div><strong>Aksjesparekonto '
              '(ASK)</strong><p>{tekst}</p></div></div>', tekst=tekst)
        )
    else:
        ask_badge = (
            o('<div class="konto-rad konto-ikke"><span '
              'class="konto-nei">✗</span><div><strong>Aksjesparekonto (ASK)</strong><p>{tekst} '
              'Bruk aksje- og fondskonto.</p></div></div>', tekst=tekst)
        )

    # Aksje- og fondskonto og Zero var to egne rader med hver sin
    # forklaringssetning, begge ordrett like på alle 155 sider — til sammen 24
    # ord ren boilerplate per side, for å si noe som gjelder alle norske
    # aksjer. Slått sammen til én linje: informasjonen er beholdt, gjentakelsen
    # er borte. ASK-raden står igjen som egen rad, for den er den eneste som
    # faktisk varierer og den eneste leseren lurer på.
    # Lenken åpner kalkulatoren med denne aksjen valgt. Ankeret gir ingen ny adresse.
    skatt = ""
    if any(ex >= str(SKATT_FORSTE_AAR) for ex, _ in a.get("utbetalinger") or []):
        skatt = (o(' På aksje- og fondskonto skattlegges utbyttet hvert år. <a '
                   'href="/verktoy/utbytteskatt/#{html}">Regn ut skatten</a>.',
                   html=html.escape(a.get("ticker") or "")))
    af_badge = (
        o('<div class="konto-rad"><span class="konto-ok">✓</span><div><strong>Aksje- og '
          'fondskonto og Zero</strong><p>Ingen begrensning.{skatt}</p></div></div>', skatt=skatt)
    )

    zero_badge = ""

    return (
        o('<div class="kontoer-seksjon"><h2>Hvilke kontoer kan du handle denne aksjen på?</h2>')
        + af_badge
        + ask_badge
        + zero_badge +
        '</div>'
    )


def _hele_utbytteaar(a, i_aar):
    """[(år, kroner)] for de hele årene vi har, eldst først.

    Fra `utbytte_per_ar` (fem hele år, 0 for et år uten utbytte), uten årene
    før selskapets første utbytte. Mangler feltet, brukes
    `historiske_utbytter` uten inneværende år, som bare er betalt hittil.
    """
    per_ar = a.get("utbytte_per_ar") or {}
    forste = a.get("utbytte_forste_ar") or 0
    if per_ar:
        rader = []
        for y, v in per_ar.items():
            try:
                y, v = int(y), float(v or 0)
            except (TypeError, ValueError):
                continue
            if y < i_aar and y >= forste:
                rader.append((y, v))
        return sorted(rader)
    return sorted((h["ar"], h.get("utbytte") or 0) for h in a.get("historiske_utbytter") or []
                  if h.get("ar") and h["ar"] < i_aar)


def _lag_faq_seksjon(a, today, o=None):
    """FAQ-seksjon med 5-6 aksje-spesifikke spørsmål og JSON-LD FAQPage-schema."""
    o = o or NB
    ticker   = a["ticker"]
    navn     = o.navn(a)
    sektor   = a.get("sektor") or "Annet"
    yield_   = a.get("utbytte_yield") or 0
    snitt5   = a.get("snitt_yield_5ar") or 0
    upa      = a.get("utbytte_per_aksje") or 0
    ex       = a.get("ex_dato") or ""
    bet      = a.get("betaling_dato") or ""
    frekvens = a.get("frekvens") or ""
    ar_med   = a.get("ar_med_utbytte") or 0
    payout   = a.get("payout_ratio") or 0
    valuta   = a.get("valuta") or "NOK"
    hist     = a.get("historiske_utbytter") or []

    qas = []

    # 1. Ex-dato og kjøpsfrist
    if ex:
        try:
            ex_d    = datetime.date.fromisoformat(ex)
            today_d = datetime.date.fromisoformat(today)
            dager   = (ex_d - today_d).days
            kjop_d  = forrige_borsdag(ex_d)
            kjop_str = o.lang_dag(kjop_d)
            ex_str   = o.dato_lang(ex_d)
            if dager > 0:
                svar = (
                    o("Neste ex-dato for {navn} er {ex_str}. For å ha rett på utbyttet må du "
                      "kjøpe aksjen senest {kjop_str}, børsdagen før ex-datoen. Kjøper du på "
                      "ex-datoen eller senere, går utbyttet til den som solgte.",
                      navn=navn, ex_str=ex_str, kjop_str=kjop_str)
                )
                if _forbehold_tekst(a, o):
                    svar += (o(" Utbyttet er foreslått, ikke vedtatt — det utbetales "
                               "{forbehold_tekst}.", forbehold_tekst=_forbehold_tekst(a, o)))
            elif dager == 0:
                # Uten denne grenen falt selve ex-dagen ned i «else» og siden påsto at
                # datoen var passert og at neste ikke var bekreftet — samtidig som
                # analyse-blokken lenger opp på samme side sa «Ex-dato er i dag».
                # Teksten går også inn i FAQPage-schemaet, så feilen nådde Google.
                svar = (
                    o("Ex-dato for {navn} er i dag, {ex_str}. Aksjen handles fra i dag uten rett "
                      "til utbyttet — du måtte ha kjøpt senest {kjop_str} for å motta det. "
                      "Selger du i dag, beholder du likevel utbyttet, fordi retten ble låst ved "
                      "forrige børsdags slutt.", navn=navn, ex_str=ex_str, kjop_str=kjop_str)
                )
            else:
                svar = (
                    o("Siste registrerte ex-dato for {navn} var {ex_str}. Neste ex-dato er ennå "
                      "ikke bekreftet. exday.no oppdateres daglig med nye utbyttedatoer fra Oslo "
                      "Børs og DNB Markets så snart de er tilgjengelige.", navn=navn, ex_str=ex_str)
                )
            qas.append((o("Hva er ex-datoen for {navn} ({ticker})?", navn=navn, ticker=ticker), svar))
        except Exception:
            pass

    # 2. Utbyttefrekvens og kontinuitet
    freq_map = {
        "Kvartalsvis": o("fire ganger i året (kvartalsvis)"),
        "Halvårlig":   o("to ganger i året (halvårlig)"),
        "Månedlig":    o("månedlig — tolv ganger per år"),
        "Årlig":       o("én gang i året"),
    }
    freq_tekst = freq_map.get(frekvens, o.frekvens(frekvens.lower()) if frekvens else "")
    rekke = utbytterekke(a)
    if freq_tekst and ar_med > 0:
        rad = rekke["rad"] if rekke else 0
        # Rekken viser at det er betalt hvert år, ikke at nivået er stabilt.
        if rad >= 15:
            kontinuitet = o("Med {rad} år på rad har {ticker} en av de lengste sammenhengende "
                            "utbytterekkene på Oslo Børs.", rad=rad, ticker=ticker)
        elif rad >= 7:
            kontinuitet = o("Selskapet har utbetalt utbytte i {rad} år på rad.", rad=rad)
        elif rekke and rekke["brutt"] and rekke["rad"] == 0:
            kontinuitet = (o("Selskapet har betalt utbytte i {totalt} år, men ikke siden {siste}.",
                             totalt=rekke['totalt'], siste=rekke['siste']))
        elif rekke and rekke["brutt"]:
            kontinuitet = (o("Selskapet har betalt utbytte i {totalt} år, men ikke "
                             "sammenhengende — nåværende rekke går tilbake til {fra}.",
                             totalt=rekke['totalt'], fra=rekke['fra']))
        elif rad > 1:
            kontinuitet = o("Selskapet har betalt utbytte de siste {rad} årene.", rad=rad)
        else:
            kontinuitet = ""
        svar = o("{navn} betaler utbytte {freq_tekst}.", navn=navn, freq_tekst=freq_tekst) + (f" {kontinuitet}" if kontinuitet else "")
        if a.get("arsrate_kilde") == "ingen_lopende":
            # Ny virksomhet bak tickeren (se bruk_lopende_utbytte_fra()). «8 år
            # på rad … konsistent» beskrev selskapet som solgte skipene.
            # Grieg Seafood (2026-10-16) beholdt Rogaland og solgte resten, så
            # «virksomheten selskapet har solgt» passet bare for 2020 Bulkers.
            fra = LOPENDE_UTBYTTE_FRA.get(ticker, "")
            svar = (o("{navn} har ikke betalt utbytte etter {fra}. Selskapet hadde da solgt hele "
                      "eller deler av virksomheten, og utbetalingene før det sier lite om hva "
                      "det betaler framover.", navn=navn, fra=o.dato(fra) if fra else o("omleggingen")))
        if a.get("arsrate_kilde") == "kun_engangs":
            # Borgestad (22.11.2026): alt som er betalt siste 12 mnd, kaller
            # selskapet selv tilleggs- eller ekstraordinært utbytte.
            svar = (o("{navn} har ikke betalt ordinært utbytte de siste 12 månedene. Det som er "
                      "betalt i perioden, kaller selskapet selv tilleggsutbytte eller "
                      "ekstraordinært utbytte, så det er ikke regnet som en årlig rate.", navn=navn))
        if a.get("arsrate_kilde") == "pause":
            # Selskapet har meldt at utdelingene settes på pause (Archer,
            # 22.11.2026). «Betaler utbytte fire ganger i året» sier at det pågår.
            dato = (a.get("hendelse") or {}).get("dato")
            meldt = f" ({o.dato(dato)})" if dato else ""
            svar = (o("{navn} har satt utdelingene til aksjonærene på pause{meldt}, og det er "
                      "ikke kunngjort noen ny. Før pausen betalte selskapet ut {freq_tekst}.",
                      navn=navn, meldt=meldt, freq_tekst=freq_tekst))
            if (a.get("hendelse") or {}).get("type") == "mulig_fusjon":
                # SED Energy Holdings (02.12.2026): utdelingene for andre halvår er
                # utsatt til sammenslåingen, men den som alt er kunngjort, står.
                # «Ikke kunngjort noen ny» ville sagt at den også er stanset.
                ex = a.get("ex_dato") or ""
                fast = (o(" Utdelingen som alt er kunngjort, med ex-dato {ex}, står fast.", ex=o.dato(ex))
                        if ex and ex >= str(today)[:10] else "")
                svar = (o("{navn} har utsatt utdelingene til sammenslåingen er "
                          "gjennomført.{fast} Til nå har selskapet betalt ut {freq_tekst}.",
                          navn=navn, fast=fast, freq_tekst=freq_tekst))
            if (a.get("hendelse") or {}).get("type") == "fusjon":
                # BlueNord (24.11.2026): datoen er fusjonsvedtaket, ikke en pause.
                # Selskapet har sagt at det ikke vedtar flere utbytter før
                # fusjonen er gjennomført (`ingen_utbytte` i tickers.json).
                svar = (o("{navn} har sagt at selskapet ikke vedtar flere utbytter før fusjonen "
                          "er gjennomført. Til nå har selskapet betalt ut {freq_tekst}.",
                          navn=navn, freq_tekst=freq_tekst))
        qas.append((o("Betaler {navn} utbytte hvert år, og hvor ofte?", navn=navn), svar))

    # 3. Direkteavkastning i kontekst
    if yield_ > 0:
        if snitt5 > 0:
            # Relativ grense: 1,5 prosentpoeng kalte SOFFs 0,70 % «på linje med»
            # 1,99 %. Begge tall er regnet mot dagens kurs, så avviket sier noe
            # om utbyttet, aldri om en «attraktiv inngangskurs» (2026-10-12).
            diff = yield_ - snitt5
            navn_s = o.snitt(a)
            if diff > snitt5 * 0.2:
                snitt_k = (o("Det er {diff} prosentpoeng over {navn_s}et på {snitt5}. Begge er "
                             "regnet mot dagens kurs, så forskjellen betyr at årsraten nå er "
                             "høyere enn det selskapet i snitt har betalt per år.",
                             diff=o.nf(diff, 1), navn_s=navn_s, snitt5=o.pst(snitt5, 1)))
            elif diff < -snitt5 * 0.2:
                snitt_k = (o("Det er {diff} prosentpoeng under {navn_s}et på {snitt5}. Begge er "
                             "regnet mot dagens kurs, så årsraten nå er lavere enn det selskapet "
                             "i snitt har betalt per år.",
                             diff=o.nf(abs(diff), 1), navn_s=navn_s, snitt5=o.pst(snitt5, 1)))
            else:
                snitt_k = o("Det er på linje med {navn_s}et på {snitt5}.", navn_s=navn_s, snitt5=o.pst(snitt5, 1))
        else:
            snitt_k = ""
        svar = (
            o("Direkteavkastningen (yield) for {ticker} er {yld}, beregnet som {upa} {valuta} i "
              "{faq_arsrate_ledd} per aksje delt på aksjekursen. {snitt_k} Yield endres daglig "
              "fordi den er koblet til kursen: stiger kursen, faller yielden.",
              ticker=ticker, yld=o.pst(yield_, 2), upa=o.nf(upa, 2), valuta=valuta, faq_arsrate_ledd=_faq_arsrate_ledd(a, o), snitt_k=snitt_k)
        ).strip()
        qas.append((o("Hva er direkteavkastningen (yield) til {ticker}?", ticker=ticker), svar))

    # 4. Skatt og ASK
    kap = kapital_andel(a)
    if yield_ > 0 and kap >= 0.999:
        # Selskapet sier selv at utbetalingen ikke er utbytte i skattemessig
        # forstand. «Beskattes med 37,84 %» ville vært feil — se
        # hent_kapitaltilbake().
        svar = (
            o("Ifølge siste utbyttemelding fra {navn} til Oslo Børs er utbetalingen "
              "tilbakebetaling av innbetalt kapital, ikke utbytte i skattemessig forstand. For "
              "personlige aksjonærer er den ikke skattepliktig når den utbetales; den reduserer "
              "i stedet inngangsverdien, slik at gevinsten — og skatten — blir tilsvarende "
              "høyere når du selger. Det gjelder også om tilbakebetalingen overstiger "
              "inngangsverdien, som da blir negativ. Klassifiseringen gjelder hver utbetaling "
              "for seg og står i hver utbyttemelding.", navn=navn)
        )
        qas.append((o("Hva er skatten på utbytte fra {ticker}?", ticker=ticker), svar))
    elif yield_ > 0:
        netto = yield_ * (1 - 0.3784 * (1 - kap))
        delvis = (
            o("Ifølge siste utbyttemelding var om lag {kap} av utbetalingen tilbakebetaling av "
              "innbetalt kapital, som ikke beskattes ved utbetaling men reduserer "
              "inngangsverdien. Resten beskattes som utbytte. ", kap=o.pst(kap * 100, 0))
        ) if kap else ""
        # Setningen om ASK sto på alle sider, også der aksjen ikke kan stå på
        # ASK (2026-10-09).
        status, ask_setning = ask_tekst(a, today, o)
        ask_faq = (
            o("Eier du aksjen via aksjesparekonto (ASK), utsettes skatten til du tar ut midler, "
              "og utbyttet kan reinvesteres innen kontoen uten skatt underveis.")
            if status == "ja" else ask_setning
        )
        # Kildeskatt i hjemlandet kommer i tillegg for utenlandske selskaper.
        # Bermuda, Singapore og Kypros trekker ikke kildeskatt på utbytte til
        # utlendinger (PwC Worldwide Tax Summaries, kontrollert 2026-10-10);
        # for de andre sier vi bare at landet kan trekke det.
        land = a.get("inkorporeringsland") or "Norge"
        kildeskatt = (
            o("Selskapet er registrert {land}, som kan trekke kildeskatt på utbyttet. Den kan gi "
              "fradrag i norsk skatt opp til satsen i skatteavtalen, og det som er trukket for "
              "mye, må søkes tilbake. ", land=o.registrert(land))
            if land not in UTEN_KILDESKATT else ""
        )
        svar = (
            o("Utbytte fra {navn} beskattes med 37,84\u00a0% av det som overstiger "
              "skjermingsfradraget, for personlige aksjonærer som eier aksjen på vanlig konto. "
              "{delvis}Med en yield på {yld} gir det en nettoyield på ca. {netto} etter skatt, "
              "før skjermingsfradraget. {kildeskatt}{ask_faq}",
              navn=navn, delvis=delvis, yld=o.pst(yield_, 2), netto=o.pst(netto, 2), kildeskatt=kildeskatt, ask_faq=ask_faq)
        )
        qas.append((o("Hva er skatten på utbytte fra {ticker}?", ticker=ticker), svar))

    # 5. Utbyttebærekraft — ikke når det ikke er noe løpende utbytte å bære.
    #    Heller ikke på pause: ENH fikk «anses bærekraftig» med 73 % (02.12.2026).
    if payout > 0 and a.get("arsrate_kilde") not in ("ingen_lopende", "kun_engangs", "pause"):
        if payout < 50:
            vurd = (o("En payout ratio under 50\u00a0% betyr at mer enn halvparten av overskuddet "
                      "beholdes i selskapet. Det gir {navn} god buffer til å opprettholde — "
                      "eller øke — utbyttet selv om inntjeningen svinger.", navn=navn))
        elif payout < 80:
            vurd = (o("En payout ratio mellom 50 og 80\u00a0% er vanlig for etablerte utbytteaksjer "
                      "og anses bærekraftig så lenge inntjeningen er stabil. Sjekk at "
                      "EPS-trenden er positiv."))
        else:
            # Grensen er 80 %, ikke aksjens eget tall: «over 110 %» for en aksje
            # med 110 % (tallkontrollen 2026-10-12).
            vurd = (o("En payout ratio over 80\u00a0% innebærer at {navn} deler ut en svært stor "
                      "andel av inntjeningen. Det kan holdes oppe med sterk kontantstrøm, men er "
                      "mer sårbart ved svakere kvartaler.", navn=navn))
        svar = o("Payout ratio for {navn} er {payout} — det vil si andelen av inntjeningen per "
                 "aksje som utbetales som utbytte. {vurd}",
                 navn=navn, payout=o.pst(payout, 0), vurd=vurd)
        qas.append((o("Er utbyttet fra {navn} bærekraftig?", navn=navn), svar))

    # 6. Historikk: bare hele år, de samme som tabellen «Faktisk betalt».
    #    Inneværende år er bare betalt hittil og ble regnet som det laveste
    #    året: «lavest 10,82 NOK i 2026» for Equinor (2026-10-22). «Høyest
    #    enkeltutbytte» var dessuten en årssum, ikke én utbetaling.
    i_aar = int(str(today)[:4])
    hele = _hele_utbytteaar(a, i_aar)
    if len(hele) >= 3:
        f_ar, s_ar = hele[0][0], hele[-1][0]
        total = sum(v for _, v in hele)
        hoy = max(hele, key=lambda x: x[1])
        lav = min(hele, key=lambda x: x[1])
        # Alle år uten utbytte, ikke bare det første: WEST har både 2024 og
        # 2025 (tallkontrollen 2026-10-26).
        null_ar = [y for y, v in hele if v <= 0]
        saer_ar = saerutbytte_per_ar(a)
        saer_hoy = (o(", hvorav {saer_ar} kroner i særutbytte", saer_ar=o.nf(saer_ar[hoy[0]], 2))
                    if saer_ar.get(hoy[0]) else "")
        if hoy[1] == lav[1]:
            spenn = o("Hvert av årene ga {hoy} kroner.", hoy=o.nf(hoy[1], 2))
        elif lav[1] <= 0:
            spenn = (o("Høyest var {hoy} med {hoy2} kroner{saer_hoy}. I {aar_liste} har vi ikke "
                       "registrert noe utbytte.",
                       hoy=hoy[0], hoy2=o.nf(hoy[1], 2), saer_hoy=saer_hoy, aar_liste=_aar_liste(null_ar, o)))
        else:
            spenn = (o("Høyest var {hoy} med {hoy2} kroner{saer_hoy}, lavest {lav} med {lav2} "
                       "kroner.",
                       hoy=hoy[0], hoy2=o.nf(hoy[1], 2), saer_hoy=saer_hoy, lav=lav[0], lav2=o.nf(lav[1], 2)))
        hittil = next((h.get("utbytte") or 0 for h in hist if h.get("ar") == i_aar), 0)
        hittil_tekst = (o(" Hittil i {i_aar} er det betalt {hittil} kroner per aksje.", i_aar=i_aar, hittil=o.nf(hittil, 2))
                        if hittil > 0 else "")
        if total <= 0:
            # Ingen utbytte i noe av årene: «til sammen 0,00 kroner … Hvert av
            # årene ga 0,00 kroner» sa ingenting (tallkontrollen 2026-12-21).
            tidligere = [y for y in (a.get("utbytteaar") or [])
                         if isinstance(y, int) and y < f_ar]
            siste_tekst = (o(" Det siste utbyttet før det har vi registrert i {max}.", max=max(tidligere))
                           if tidligere else "")
            svar = (
                o("{navn} betalte ikke utbytte i noen av de hele årene {f_ar}–{s_ar}, regnet "
                  "etter ex-dato.{siste_tekst}{hittil_tekst}",
                  navn=navn, f_ar=f_ar, s_ar=s_ar, siste_tekst=siste_tekst, hittil_tekst=hittil_tekst)
            )
        else:
            svar = (
                o("I de hele årene {f_ar}–{s_ar} betalte {navn} til sammen {total} kroner per "
                  "aksje, regnet etter ex-dato. {spenn}{hittil_tekst}",
                  f_ar=f_ar, s_ar=s_ar, navn=navn, total=o.nf(total, 2), spenn=spenn, hittil_tekst=hittil_tekst)
            )
        qas.append((o("Hva er utbyttehistorikken til {ticker} de siste årene?", ticker=ticker), svar))

    if not qas:
        return "", ""

    # HTML med <details>/<summary>
    items_html = ""
    for sp, sv in qas:
        items_html += (
            f'<div class="faq-item">'
            f'<details><summary class="faq-q">{sp}</summary>'
            f'<div class="faq-svar les">{sv}</div>'
            f'</details></div>\n'
        )
    faq_html = o('<div class="faq"><h2>Vanlige spørsmål om {ticker}</h2>{items_html}</div>',
                 ticker=ticker, items_html=items_html)

    # JSON-LD FAQPage
    entities = [
        {"@type": "Question", "name": sp,
         "acceptedAnswer": {"@type": "Answer", "text": sv}}
        for sp, sv in qas
    ]
    faq_jsonld = (
        '<script type="application/ld+json">'
        + json.dumps({"@context": "https://schema.org", "@type": "FAQPage",
                      "mainEntity": entities}, ensure_ascii=False)
        + '</script>'
    )
    return faq_html, faq_jsonld


MAANEDSNAVN = ["", "januar", "februar", "mars", "april", "mai", "juni",
               "juli", "august", "september", "oktober", "november", "desember"]


def _typiske_utbetalingsmaaneder(historiske, min_ar=2, vindu=3):
    """Månedene aksjen faktisk pleier å betale i.

    Bare 11 av 160 aksjer har en annonsert ex-dato på et gitt tidspunkt, så
    en kalender bygget på annonseringer er tom det meste av året. Mønsteret
    fra historikken dekker derimot alle som har betalt før, og svarer på det
    spørsmålet en utbytteinvestor faktisk stiller: når på året kommer pengene?

    En måned regnes som typisk når den går igjen i minst `min_ar` år. Ett
    enkelt år er tilfeldig — et ekstraordinært utbytte i august gjør ikke
    august til en utbetalingsmåned.

    **Bare de `vindu` nyeste årene teller (fikset 2026-09-17).** Uten et
    vindu vant gamle år over nye, og et selskap som la om utbytteplanen sto
    med den gamle i årevis. WAWI gikk ex i april og november i 2022–2023, men
    i mars og august både i 2025 og 2026 — vi viste fortsatt april/november,
    fordi de to gamle årene hadde to treff hver mens de to nye hadde ett hver
    så lenge inneværende år var utelatt. Fem aksjer var rammet.

    **Inneværende år er nå med, men kan bare bekrefte.** Det var utelatt fordi
    det er ufullstendig — en aksje som ennå ikke har betalt i år skulle ikke se
    ut som om den hadde endret mønster. Med `min_ar = 2` kan et ufullstendig år
    aldri gjøre en måned typisk alene; det kan bare støtte opp under året før.
    Og fordi år uten månedsdata filtreres bort først, forsvinner ikke et helt
    mønster fordi januar ikke har passert ennå.

    Faller tilbake på det nyeste året med data når ingen måned når terskelen —
    det skjer for en aksje som har lagt om planen hvert eneste år, og da er det
    siste vi vet mer verdt enn ingenting.
    """
    import collections
    if not historiske:
        return []
    ar_med_mnd = [h for h in historiske if h.get("maaneder")]
    if not ar_med_mnd:
        return []

    ar_sortert = sorted(ar_med_mnd, key=lambda h: h["ar"], reverse=True)[:vindu]
    teller = collections.Counter()
    for h in ar_sortert:
        for m in h["maaneder"]:
            teller[m] += 1
    if not teller:
        return []

    typiske = sorted(m for m, n in teller.items() if n >= min_ar)
    if typiske:
        return typiske
    return sorted(ar_sortert[0]["maaneder"])


def aarets_maaneder(a, i_dag=None):
    """Månedene i år når året er komplett etter frekvensen, ellers None.

    Betalte måneder i år pluss en meldt ex-dato senere i år. Vår Energi gikk
    ex i februar, juni og august 2026 og har meldt 17. november, men siden sa
    «februar, april og august» fordi mønsteret bare teller måneder som går
    igjen i to av tre år (tallkontrollen 2026-10-26). Når årets måneder er
    like mange som frekvensen sier, er året ikke ufullstendig lenger, og da
    er det det nyeste mønsteret vi har. Vistin gikk ex i mai i år, ikke juni.
    """
    forventet = {"Årlig": 1, **UTBETALINGER_PR_AAR}.get(a.get("frekvens"))
    if not forventet:
        return None
    i_dag = i_dag or datetime.date.today()
    iaar = i_dag.year
    rad = next((h for h in a.get("historiske_utbytter") or [] if h.get("ar") == iaar), None)
    mnd = set((rad or {}).get("maaneder") or [])
    ex = str(a.get("ex_dato") or "")
    if ex[:4] == str(iaar) and ex >= i_dag.isoformat():
        try:
            mnd.add(int(ex[5:7]))
        except ValueError:
            pass
    return sorted(mnd) if len(mnd) == forventet else None


def maaneder_kilde(a, mnd, i_dag=None):
    """Hvor `mnd` kommer fra: ("aar", år, meldt_mnd) eller ("monster", None, None).

    Teksten sa «utledet av hvilke måneder som går igjen over flere år» også
    når listen var årets ex-datoer (VAR) eller ett enkelt år fordi ingen måned
    gikk igjen (WEST betalte ikke i 2024 og 2025). Tallkontrollen 2026-10-26.
    """
    i_dag = i_dag or datetime.date.today()
    mnd = sorted(mnd or [])
    if aarets_maaneder(a, i_dag) == mnd:
        ex = str(a.get("ex_dato") or "")
        # «Meldt, men ikke passert ennå» gjelder bare en ex-dato etter i dag.
        # På selve ex-dagen sa BWO det om november, mens «Utbyttedatoer» på
        # samme side sa at aksjen handles uten utbytte fra i dag
        # (tallkontrollen 30.11.2026). aarets_maaneder() tar med ex-dagen med
        # vilje: måneden hører til årets ex-datoer uansett.
        meldt = (int(ex[5:7]) if ex[:4] == str(i_dag.year) and ex > i_dag.isoformat()
                 and ex[5:7].isdigit() else None)
        return "aar", i_dag.year, meldt
    rader = sorted((h for h in a.get("historiske_utbytter") or [] if h.get("maaneder")),
                   key=lambda h: h["ar"], reverse=True)[:3]
    if mnd and all(sum(m in r["maaneder"] for r in rader) >= 2 for m in mnd):
        return "monster", None, None
    for r in rader:
        if sorted(r["maaneder"]) == mnd:
            return "aar", r["ar"], None
    return "monster", None, None


def sett_utbetalingsmaaneder(a, i_dag=None):
    """Bygger `utbetalingsmaaneder`: årets måneder når året er komplett,
    ellers mønsteret fra de siste årene. Avledet; kalles på hver kjøring."""
    a["utbetalingsmaaneder"] = (aarets_maaneder(a, i_dag)
                                or _typiske_utbetalingsmaaneder(a.get("historiske_utbytter") or []))


def _maaneder_tekst(maaneder):
    """«mai og november» / «februar, mai og august». Tom streng uten data."""
    navn = [MAANEDSNAVN[m] for m in maaneder if 1 <= m <= 12]
    if not navn:
        return ""
    if len(navn) == 1:
        return navn[0]
    return ", ".join(navn[:-1]) + " og " + navn[-1]


_SELSKAPSFORM = re.compile(
    r"\s+(ASA|AS|ASA\.|Ltd\.?|Limited|PLC|plc|SE|NV|N\.V\.|AB|A/S|P/F|Corp\.?|"
    r"Corporation|Inc\.?|Group|Holding|Holdings|AG|SA|S\.A\.)(?=\s|$)", re.I)
# AG og SA kom med 2026-10-19: «SoftwareOne Holding AG» ble «SoftwareOne AG» i
# tittelen, et navn selskapet ikke har, og «Subsea 7 SA» beholdt formen.


def _kort_selskapsnavn(navn):
    """Selskapsnavnet uten selskapsform, til bruk i tittel.

    «Equinor ASA» → «Equinor». Folk søker på selskapsnavnet, ikke på
    juridisk form, og tittelen har bare rundt 60 tegn før Google klipper.

    Aksjeklasse beholdes: «Wilh. Wilhelmsen Holding B» må ikke bli identisk
    med A-aksjen — det er to forskjellige papirer.
    """
    if not navn:
        return ""
    kort = navn
    for _ in range(3):                      # «Group Holding ASA» tar tre runder
        ny = _SELSKAPSFORM.sub("", kort).strip()
        if ny == kort or not ny:
            break
        kort = ny
    # Etterlatt aksjeklasse-parentes gir ingen mening uten navnet foran.
    kort = re.sub(r"\s*\((A|B)-aksje\)\s*$", r" \1", kort).strip()
    return kort or navn


def _dager_til(iso, today):
    """Antall dager fra today til iso. None hvis en av dem mangler."""
    if not iso or not today:
        return None
    try:
        d1 = datetime.datetime.strptime(str(iso)[:10], "%Y-%m-%d").date()
        d0 = datetime.datetime.strptime(str(today)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None
    return (d1 - d0).days


# Hvor lenge før ex-datoen den skal stå i tittelen. Søketrafikken bygger seg
# opp noen uker i forkant — FRO steg 229 % tre uker før sin — så vinduet er
# satt der interessen faktisk starter, ikke på selve dagen.
DAGER_EX_DATO_I_TITTEL = 45


def aar_i_tittel(a, today):
    """Årstallet i «Telenor utbytte 2026», i tittel og H1 på begge språk.

    Året følger pengene, ikke kalenderen (22.12.2026). Ved nyttår ville rundt
    230 sider sagt «utbytte 2027: 18,00 kr» om det som ble betalt i 2026.

    - Kjent ex-dato fram i tid: året den ligger i.
    - Ellers fjoråret så lenge årsraten bygger på utbetalinger derfra og
      selskapet ikke har gått ex i år.
    - Uten løpende utbytte: inneværende år. Tittelen har da ikke noe beløp.
    """
    dag = str(today)[:10]
    iaar = int(dag[:4])
    ex = a.get("ex_dato") or ""
    if ex[:10] >= dag:
        return int(ex[:4])
    if (a.get("utbytte_per_aksje") or 0) <= 0:
        return iaar
    datoer = [str(u[0]) for u in (a.get("utbetalinger") or []) if u and u[0]]
    datoer.append(str(a.get("siste_utbytte_dato") or ""))
    siste = max((d for d in datoer if d and d[:10] <= dag), default="")
    return iaar - 1 if siste[:4] == str(iaar - 1) else iaar


def _lag_sidetittel(navn, ticker, yield_, ex, today, merke="", aar=None):
    """Tittel på en aksjeside, bygget for hvordan folk faktisk søker.

    Den gamle formen var «EQNR – Equinor ASA | Utbytte og ex-dato | exday.no».
    Den ledet med tickeren, som er det minst søkte ordet: folk skriver
    «Equinor utbytte», ikke «EQNR». Search Console viste 29 900 visninger mot
    601 klikk — 2,0 % CTR — så sidene rangerer, men treffet ble ikke kjent
    igjen i resultatlisten.

    Rekkefølgen er derfor: selskapsnavn, «utbytte», årstall, og deretter det
    konkrete svaret. Nærmer ex-datoen seg, er det datoen som er svaret; ellers
    er det direkteavkastningen. Tickeren står til slutt for de som søker på den.

    Google klipper rundt 60 tegn, så tillegget droppes hvis tittelen blir for
    lang. Da er navnet og «utbytte» uansett med.

    `merke` er en kort hendelse («oppkjøp», «fusjon») som står i stedet for
    yielden, se lag_aksje_tittel(). Ex-datoen går foran, for den er et faktum.
    """
    kort = _kort_selskapsnavn(navn)
    ar = aar or (today or "")[:4]
    base = f"{kort} utbytte {ar}".strip()
    # For 16 selskaper er kortnavnet identisk med tickeren («DNO utbytte 2026
    # | DNO»). Da er gjentakelsen bare bortkastet plass i en tittel som
    # allerede er trang.
    vis_ticker = kort.lower() != (ticker or "").lower()

    dager = _dager_til(ex, today)
    if dager is not None and 0 <= dager <= DAGER_EX_DATO_I_TITTEL:
        tillegg = f"ex-dato {_fmt_dato(ex)}"
    elif merke:
        tillegg = merke
    elif yield_ and yield_ > 0:
        tillegg = f"yield {_pst(yield_, 1)}"
    else:
        tillegg = ""

    # Google klipper rundt 60 tegn, og malen legger ikke på noe etterpå —
    # funksjonen eier hele tittelen. Merkenavnet er det første som ryker:
    # ex-datoen og yielden er det leseren kjenner igjen treffet sitt på.
    hale = f" | {ticker}" if vis_ticker else ""
    for kandidat in (f"{base} – {tillegg}{hale} | exday.no" if tillegg else "",
                     f"{base} – {tillegg}{hale}" if tillegg else "",
                     f"{base}{hale} | exday.no",
                     f"{base}{hale}",
                     base):
        if kandidat and len(kandidat) <= 60:
            return kandidat
    return f"{base}{hale}"


def _lag_meta_beskrivelse(navn, ticker, yield_, ex, upa, snitt5, valuta, today,
                          navn_snitt="5-årssnitt"):
    """Meta-beskrivelse under Googles grense på rundt 155 tegn.

    Den forrige var median 162 tegn og ble klippet midt i setningen, og den
    åpnet med sektoren i parentes — støy på den mest verdifulle plassen.
    Denne leder med svaret på spørsmålet folk stilte, og tar med ex-datoen
    tidlig når den er kjent.
    """
    kort = _kort_selskapsnavn(navn)
    deler = []
    if yield_ and yield_ > 0:
        deler.append(f"{kort} ({ticker}) har {_pst(yield_, 1)} direkteavkastning")
    else:
        deler.append(f"{kort} ({ticker}) — utbytte, nøkkeltall og historikk")

    dager = _dager_til(ex, today)
    if dager is not None and dager >= 0:
        deler.append(f"neste ex-dato er {_fmt_dato(ex)}")
    elif upa and upa > 0:
        # `upa` er årsraten, ikke siste utbetaling. OET sto med «siste utbytte
        # var 91,22 NOK» — summen av fire kvartaler (funnet ved sidelesing
        # 09.10.2026).
        deler.append(f"årlig utbytte er {_nf(upa, 2)} {valuta} per aksje")

    if snitt5 and snitt5 > 0 and len(". ".join(deler)) < 105:
        deler.append(f"{navn_snitt}et er {_pst(snitt5, 1)}")

    # Første setning står for seg; resten bindes med «og». Bindes alle tre med
    # komma, blir det komma mellom to hovedsetninger.
    def _stor_forbokstav(t):
        # .capitalize() ville små-bokstavert resten og gjort «NOK» til «nok».
        return t[:1].upper() + t[1:] if t else t

    if len(deler) > 2:
        tekst = f"{deler[0]}. {_stor_forbokstav(deler[1])}, og {deler[2]}"
    elif len(deler) == 2:
        tekst = f"{deler[0]}. {_stor_forbokstav(deler[1])}"
    else:
        tekst = deler[0]
    tekst += ". Oppdatert daglig."
    if len(tekst) > 155:
        tekst = deler[0] + ". Oppdatert daglig på exday.no."
    return tekst


# ── Beløp per aksje i tittel, meta og H1 (2026-11-18) ───────────────────────
# Search Console: søk med et konkret beløp har høy klikkrate («paratus energy
# utbytte» 12 %, «vår energi utbytte per aksje» 10 %), mens «frontline
# utbytte» hadde 1,1 % mot tittelen «Frontline utbytte 2026 – yield 11,6 %».
# Folk vil vite hvor mye de får per aksje og når de må eie den.
TITTEL_MAKS = 60
# Tittelen med ex-dato får gå hit før datoen ryker. Google klipper bakfra,
# så det er tickeren som går først, ikke ex-datoen. Yielden får ikke samme
# rom: den står i kurshodet, og med den ble 71 av 155 titler over 60 tegn.
TITTEL_TAK = 70
_MND_KORT = ["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"]


def _belop_tekst(belop, valuta="NOK"):
    """«2,15 kr», «0,40 USD», «0,0342 USD».

    To desimaler, men flere for små beløp der to ville rundet bort mer enn
    en halv prosent (ENH: USD 0,0342 ble ellers «0,03»).
    """
    enhet = "kr" if (valuta or "NOK") == "NOK" else valuta
    des = 2
    while des < 4 and belop and abs(round(belop, des) - belop) > abs(belop) * 0.005:
        des += 1
    return f"{_nf(belop, des)} {enhet}"


def _dato_kort(iso, today):
    """«17. nov», med år når datoen ligger i et annet år enn i dag."""
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
    except (ValueError, TypeError):
        return ""
    s = f"{d.day}. {_MND_KORT[d.month - 1]}"
    return s if str(today or "")[:4] == str(d.year) else f"{s} {d.year}"


def utbytte_i_tittel(a, today):
    """Beløpet en aksjeside kan sette i tittelen, eller None.

    Returnerer {"belop", "valuta", "ex", "art", "forbehold"}:

    - art «neste»: ex-datoen er kjent og har et kunngjort beløp, i kroner fra
      `annonsert_utbytte` eller i selskapets valuta fra `annonsert_utland`
      (DOF og OET kunngjør i USD, PUBLI i SEK). Beløpet hører til akkurat den
      ex-datoen.
    - art «arsrate»: ingen kommende ex-dato. Da er beløpet årsraten
      (`utbytte_per_aksje`), som er det yielden regnes fra, så de to tallene
      i samme tittel ikke kan motsi hverandre. `siste_utbytte` er ikke brukt:
      FRO hadde 33,13 der mot 52,27 i årsrate.

    None når beløpet ikke er kjent (en ex-dato uten kunngjort beløp), og når
    tallet ikke bør stå som et svar: en hendelse som stopper målene (oppkjøp,
    fusjon, avvikling), en årsrate som er et delår, eller et beløp over kursen.
    Da brukes dagens tittel.
    """
    if hendelse_uten_mal(a):
        return None
    pris = a.get("pris") or 0
    ex = a.get("ex_dato") or ""
    if ex and ex[:10] >= str(today)[:10]:
        forbehold = ex_forbehold_gjelder(a, datetime.date.fromisoformat(str(today)[:10]))
        utland = a.get("annonsert_utland") or {}
        if a.get("annonsert_ex") == ex and (a.get("annonsert_utbytte") or 0) > 0:
            belop, valuta = a["annonsert_utbytte"], "NOK"
            if pris and belop > pris:
                return None
        elif utland.get("ex") == ex and (utland.get("belop") or 0) > 0 and utland.get("valuta"):
            belop, valuta = utland["belop"], utland["valuta"]
        else:
            return None
        return {"belop": belop, "valuta": valuta, "ex": ex, "art": "neste",
                "forbehold": forbehold}
    if utenfor_rangering_grunn(a):
        # Årsraten er et tall om et løpende utbytte, og salgsproveny er ikke
        # det (Akastor, 05.12.2026). Et kunngjort beløp med ex-dato står over.
        return None
    if yield_er_delaar(a) and not delaar_motbevist(a):
        return None
    upa = a.get("utbytte_per_aksje") or 0
    if upa <= 0 or (pris and upa > pris):
        return None
    return {"belop": upa, "valuta": "NOK", "ex": "", "art": "arsrate", "forbehold": False}


def _arsrate_ledd(a):
    """« (siste 12 mnd)», « (annualisert)» eller «» etter årsraten."""
    merke = arsrate_merke(a) or (
        "annualisert" if a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig") else "")
    return f" ({merke})" if merke else ""


def _flere_i_aaret(a, t):
    """Er beløpet en årsrate for et selskap som betaler flere ganger i året?
    Da må det stå «i året», ellers leses det som én utbetaling. For en årlig
    betaler er de to det samme, og leddet ville bare gjort tittelen lang."""
    return t["art"] == "arsrate" and a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig")


# Merket i tittelen for en aksje med hendelse i HENDELSE_UTEN_MAL (2026-12-04).
# Står der yielden ellers ville stått. Ingen tall og ingen navn på motparten,
# så det kan ikke bli utdatert før hendelsen fjernes.
TITTEL_HENDELSE = {
    "oppkjop": "oppkjøp",
    "fusjon": "fusjon",
    "avvikling": "avvikling",
    "utbytte_pause": "på pause",
}


def hendelse_i_tittel(a):
    """Merket for tittelen, eller «» når aksjen ikke har en slik hendelse."""
    if not hendelse_uten_mal(a):
        return ""
    return TITTEL_HENDELSE.get(a["hendelse"]["type"], "")


# Merket i tittelen for en aksje med `utenfor_rangering` (2026-12-05). Samme
# ord som RANGERING_KORT i sektortabellen. Ingen tall.
TITTEL_UTENFOR_RANGERING = {"salgsproveny": "utdeling fra salg"}

# Forklaringen i meta og ingress. Sier hva utdelingen er, og lover ingen
# direkteavkastning eller årsrate.
UTENFOR_FORKLARING = {"salgsproveny": "Utdelingene er salgsproveny, ikke løpende utbytte."}


def utenfor_rangering_grunn(a):
    """Grunnen i `utenfor_rangering` for en aksje med utdeling som ikke gjentar seg, ellers «».

    En aksje med hendelse i HENDELSE_UTEN_MAL har sin egen regel
    (hendelse_i_tittel()), og den går foran.
    """
    if not isinstance(a, dict) or hendelse_uten_mal(a):
        return ""
    grunn = a.get("utenfor_rangering") or ""
    return grunn if grunn in TITTEL_UTENFOR_RANGERING else ""


def tittel_merke(a):
    """Merket som står i tittelen i stedet for yielden, eller «»."""
    return hendelse_i_tittel(a) or TITTEL_UTENFOR_RANGERING.get(utenfor_rangering_grunn(a), "")


def lag_aksje_tittel(a, today):
    """<title> for en aksjeside, med beløp per aksje når det er kjent.

    «Vår Energi utbytte 2026: 1,37 kr per aksje – ex-dato 17. nov | VAR», eller
    med yield når ingen ex-dato er kjent. «| exday.no» ryker først når
    tittelen blir lang; tickeren blir stående. Yielden ryker over
    TITTEL_MAKS, ex-datoen først over TITTEL_TAK, men aldri beløpet eller et
    forbehold om at utbyttet ikke er vedtatt. Uten beløp: _lag_sidetittel().

    En aksje med hendelse i HENDELSE_UTEN_MAL får aldri yield i tittelen
    (2026-12-04). AKVA, STST, SUBC, MULTI og ROMER sto med «yield 11,9 %» og
    lignende, et tall som lover en avkastning selskapet ikke kommer til å gi
    videre, samme grunn som at de er tatt ut av rangeringene (i_rangering()).
    Hendelsen står i stedet: «Stainless Tankers utbytte 2026 – avvikling».

    Det samme gjelder en aksje med `utenfor_rangering` (Akastor, 05.12.2026):
    «Akastor utbytte 2026: 4,50 kr per aksje» og 45 % yield lovet en årsrate
    av utdelinger som er salgsproveny. Merket er «utdeling fra salg». Et
    kunngjort beløp med ex-dato står fortsatt først.
    """
    navn, ticker = a["navn"], a["ticker"]
    yield_ = a.get("utbytte_yield") or 0
    t = utbytte_i_tittel(a, today)
    if not t:
        merke = tittel_merke(a)
        if hendelse_uten_mal(a) or utenfor_rangering_grunn(a):
            yield_ = 0
        return _lag_sidetittel(navn, ticker, yield_, a.get("ex_dato") or "", today, merke,
                               aar_i_tittel(a, today))
    kort = _kort_selskapsnavn(navn)
    aar = aar_i_tittel(a, today)
    base = f"{kort} utbytte {aar}"
    belop = _belop_tekst(t["belop"], t["valuta"])
    ledd = f"foreslått {belop} per aksje" if t["forbehold"] else f"{belop} per aksje"
    # Uten ex-dato er beløpet årsraten. «5,47 kr per aksje» for et selskap
    # som betaler kvartalsvis leses ellers som én utbetaling (1,37 kr for VAR).
    if _flere_i_aaret(a, t):
        ledd += " i året"
    if t["ex"]:
        # Året står alt i tittelen, så ex-datoen trenger det ikke.
        tillegg = f"ex-dato {_dato_kort(t['ex'], f'{aar}-01-01')}"
    elif yield_ > 0:
        tillegg = f"yield {_pst(yield_, 1)}"
    else:
        tillegg = ""
    hale = f" | {ticker}" if kort.lower() != (ticker or "").lower() else ""
    med = f"{base}: {ledd} – {tillegg}" if tillegg else f"{base}: {ledd}"
    if len(f"{med}{hale} | exday.no") <= TITTEL_MAKS:
        return f"{med}{hale} | exday.no"
    if len(f"{med}{hale}") <= (TITTEL_TAK if t["ex"] else TITTEL_MAKS):
        return f"{med}{hale}"
    if len(f"{base}: {ledd}{hale}") <= TITTEL_MAKS:
        return f"{base}: {ledd}{hale}"
    # Selv uten tillegg for lang (lange navn, foreslått beløp): beløpet er
    # det søkeren kjenner treffet igjen på, så det beholdes over grensen.
    return f"{base}: {ledd}{hale}"


def _kjop_setning(ex, today):
    """«Du må eie aksjen ved børsslutt 16. nov for å få utbyttet.»"""
    try:
        kjop = forrige_borsdag(datetime.date.fromisoformat(ex[:10]))
    except (ValueError, TypeError):
        return ""
    if kjop.isoformat() < str(today)[:10]:
        return f"Siste dag med rett til utbyttet var {_dato_kort(kjop.isoformat(), today)}."
    return f"Du må eie aksjen ved børsslutt {_dato_kort(kjop.isoformat(), today)} for å få utbyttet."


def lag_aksje_meta(a, today):
    """Meta-beskrivelse som starter med svaret: beløp per aksje og ex-dato.

    Maks 155 tegn. Uten beløp: _lag_meta_beskrivelse(), eller
    _lag_hendelse_meta() for en aksje med hendelse i HENDELSE_UTEN_MAL.
    """
    navn, ticker = a["navn"], a["ticker"]
    yield_ = a.get("utbytte_yield") or 0
    t = utbytte_i_tittel(a, today)
    if not t and hendelse_uten_mal(a):
        return _lag_hendelse_meta(a, today)
    if not t and utenfor_rangering_grunn(a):
        return _lag_utenfor_meta(a, today)
    if not t:
        return _lag_meta_beskrivelse(navn, ticker, yield_, a.get("ex_dato") or "",
                                     a.get("utbytte_per_aksje") or 0,
                                     a.get("snitt_yield_5ar") or 0, a.get("valuta") or "NOK",
                                     today, snitt_navn(a))
    kort = _kort_selskapsnavn(navn)
    belop = _belop_tekst(t["belop"], t["valuta"])
    ytekst = f"Yield {_pst(yield_, 1)}, historikk og neste betaling." if yield_ > 0 else \
        "Historikk og neste betaling."
    grunn = utenfor_rangering_grunn(a)
    if t["art"] == "neste":
        verb = "har foreslått" if t["forbehold"] else "betaler"
        setninger = [f"{kort} {verb} {belop} per aksje med ex-dato {_fmt_dato(t['ex'])}.",
                     _kjop_setning(t["ex"], today), ytekst]
        if grunn:
            # Ingen yield, og forklaringen går foran siste kjøpsdag når det blir trangt.
            setninger = [setninger[0], UTENFOR_FORKLARING[grunn], setninger[1]]
    else:
        setninger = [f"{kort} betaler {belop} per aksje i året{_arsrate_ledd(a)}.",
                     "Neste ex-dato er ikke kjent ennå.", ytekst]
    for n in (3, 2, 1):
        tekst = " ".join(s for s in setninger[:n] if s)
        if len(tekst) <= 155:
            return tekst
    return setninger[0][:155]


def _lag_utenfor_meta(a, today):
    """Meta-beskrivelse for en aksje med `utenfor_rangering` og uten kunngjort beløp.

    Sier hva utdelingen er. Ingen yield, ingen årsrate og ingen 5-årssnitt:
    alle tre leses som hva aksjen gir framover.
    """
    kort = _kort_selskapsnavn(a["navn"])
    n = kort if kort.lower() == (a["ticker"] or "").lower() else f"{kort} ({a['ticker']})"
    setninger = [f"Utdelingene fra {n} er salgsproveny, ikke løpende utbytte."]
    ex = a.get("ex_dato") or ""
    dager = _dager_til(ex, today)
    if dager is not None and dager >= 0:
        setninger.append(f"Neste ex-dato er {_fmt_dato(ex)}.")
    setninger.append("Se hva selskapet har betalt de siste årene.")
    for k in (3, 2, 1):
        tekst = " ".join(setninger[:k])
        if len(tekst) <= 155:
            return tekst
    return setninger[0][:155]


_HENDELSE_META = {
    "oppkjop": "{n} er i ferd med å bli kjøpt opp.",
    "fusjon": "{n} skal slås sammen med et annet selskap.",
    "avvikling": "Virksomheten i {n} skal avvikles.",
    "utbytte_pause": "{n} har satt utdelingene på pause.",
}


def _lag_hendelse_meta(a, today):
    """Meta-beskrivelse for en aksje med hendelse i HENDELSE_UTEN_MAL.

    Uten yield og uten årlig utbytte: begge leses som det aksjen gir framover,
    og det sier hendelsen at den ikke gjør. En kunngjort ex-dato står, for den
    er et faktum.
    """
    kort = _kort_selskapsnavn(a["navn"])
    n = kort if kort.lower() == (a["ticker"] or "").lower() else f"{kort} ({a['ticker']})"
    setninger = [_HENDELSE_META.get(a["hendelse"]["type"], "{n} har en meldt selskapshendelse.")
                 .format(n=n)]
    ex = a.get("ex_dato") or ""
    dager = _dager_til(ex, today)
    if dager is not None and dager >= 0:
        setninger.append(f"Neste ex-dato er {_fmt_dato(ex)}.")
    setninger.append("Se hva det betyr for utbyttet og hva selskapet har betalt før.")
    for k in (3, 2, 1):
        tekst = " ".join(setninger[:k])
        if len(tekst) <= 155:
            return tekst
    return setninger[0][:155]


def lag_aksje_h1(a, today):
    """H1 som matcher tittelen: «Vår Energi utbytte 2026: 1,37 kr per aksje»."""
    kort = _kort_selskapsnavn(a["navn"])
    t = utbytte_i_tittel(a, today)
    h1 = f"{kort} utbytte {aar_i_tittel(a, today)}"
    if t:
        belop = _belop_tekst(t["belop"], t["valuta"])
        h1 += f": {'foreslått ' if t['forbehold'] else ''}{belop} per aksje"
        if _flere_i_aaret(a, t):
            h1 += " i året"
    return h1


def lag_aksje_ingress(a, today):
    """Første avsnitt: beløp per aksje, ex-dato og siste kjøpsdag.

    Står rett under H1 og sier med ord det tittelen lover. Tom når vi ikke
    har noe sikkert å si (hendelse, delår, ingen utbytte); da forklarer
    boksene lenger ned hvorfor.
    """
    t = utbytte_i_tittel(a, today)
    ex = a.get("ex_dato") or ""
    kommende_ex = ex if ex and ex[:10] >= str(today)[:10] else ""
    if hendelse_uten_mal(a):
        return ""
    kort = _kort_selskapsnavn(a["navn"])
    upa = a.get("utbytte_per_aksje") or 0
    yield_ = a.get("utbytte_yield") or 0
    grunn = utenfor_rangering_grunn(a)
    # Salgsproveny har ingen årsrate å oppgi (Akastor, 05.12.2026).
    arsrate_ok = (upa > 0 and not (yield_er_delaar(a) and not delaar_motbevist(a))
                  and not grunn)
    deler = []
    if t and t["art"] == "neste":
        belop = _belop_tekst(t["belop"], t["valuta"])
        if t["forbehold"]:
            deler.append(f"{kort} har foreslått {belop} per aksje med ex-dato {_fmt_dato(ex)}. "
                         "Utbyttet er ikke vedtatt ennå.")
        else:
            deler.append(f"{kort} betaler {belop} per aksje med ex-dato {_fmt_dato(ex)}.")
        deler.append(_kjop_setning(ex, today))
        bet = a.get("betaling_dato") or ""
        if bet and bet >= ex:
            deler.append(f"Pengene utbetales {_fmt_dato(bet)}.")
        if t["valuta"] != "NOK":
            deler.append(f"Beløpet er kunngjort i {t['valuta']} og regnes om til kroner ved utbetaling.")
        # Er årsraten selve det kunngjorte beløpet (OKEA, merk_kunngjort_rate()),
        # står det alt i setningen over. «Årlig utbytte er 2,00 kr (kunngjort
        # utbetaling)» ville kalt én utbetaling et år.
        if (arsrate_ok and a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig")
                and a.get("arsrate_kilde") != "kunngjort"):
            deler.append(f"Årlig utbytte er {_belop_tekst(upa)} per aksje{_arsrate_ledd(a)}.")
    elif kommende_ex:
        deler.append(f"Neste ex-dato er {_fmt_dato(ex)}, og beløpet er ikke kunngjort ennå.")
        deler.append(_kjop_setning(ex, today))
        if arsrate_ok:
            deler.append(f"Årlig utbytte er {_belop_tekst(upa)} per aksje{_arsrate_ledd(a)}.")
    elif t:
        y = f", en direkteavkastning på {_pst(yield_, 2)} med dagens kurs" if yield_ > 0 else ""
        deler.append(f"{kort} betaler {_belop_tekst(upa)} per aksje i året{_arsrate_ledd(a)}{y}.")
        deler.append("Neste ex-dato er ikke kjent ennå.")
    else:
        return ""
    if grunn:
        deler.append(UTENFOR_FORKLARING[grunn])
    return f'<p class="ingress les">{" ".join(d for d in deler if d)}</p>'


def _pst(verdi, desimaler=2):
    """Prosent med desimalkomma og hardt mellomrom: «3,48 %» (STYLE.md).

    Bare til synlig tekst. Aldri i SVG-koordinater eller CSS, der et komma
    gjør verdien ugyldig.
    """
    return f"{_nf(verdi, desimaler)} %"


def _data_dato_kort():
    """«9. okt. 2026» fra DATA_SIST_OPPDATERT, eller tom streng uten dato."""
    try:
        return _fmt_dato(str(DATA_SIST_OPPDATERT)[:10]) if DATA_SIST_OPPDATERT else ""
    except Exception:
        return ""


_PRISER_CACHE = None


def _priser_fra_disk():
    """`aksjer` fra data/priser.json, lest én gang per kjøring. Tom ved feil."""
    global _PRISER_CACHE
    if _PRISER_CACHE is None:
        sti = os.path.join(os.path.dirname(__file__), "..", "data", "priser.json")
        try:
            with open(sti, encoding="utf-8") as f:
                _PRISER_CACHE = (json.load(f) or {}).get("aksjer") or {}
        except (OSError, ValueError):
            _PRISER_CACHE = {}
    return _PRISER_CACHE


def dagsendring(pris, kursdag, p):
    """Dagens endring for kursen siden viser, eller None når den ikke er kjent.

    Samme regel som slaaSammenKurs() i app.js. `p` er raden i priser.json.
    - Samme børsdag og samme kurs: endringen priser.json har regnet ut.
    - Samme børsdag, annen kurs (datajobben hentet senere): mot `forrige_kurs`.
    - priser.json gjelder børsdagen før: kursen der er gårsdagens sluttkurs.
    Alt annet gir None. En endring vi ikke kan regne for kursen som vises, er
    verre enn ingen (CLAUDE.md, Common Pitfalls 7).
    """
    if not p or not kursdag or not (pris and pris > 0):
        return None
    dato = str(p.get("dato") or "")
    mot = None
    if dato == kursdag.isoformat():
        ppris = p.get("pris") or 0
        if abs(ppris - pris) < 0.005 and p.get("endring_krs") is not None and p.get("endring_pct") is not None:
            return {"krs": float(p["endring_krs"]), "pct": float(p["endring_pct"])}
        mot = p.get("forrige_kurs")
    elif dato and dato == forrige_borsdag(kursdag).isoformat():
        mot = p.get("pris")
    if not mot or mot <= 0:
        return None
    return {"krs": pris - mot, "pct": (pris - mot) / mot * 100}


def _endring_html(e):
    """«−5,90 (−1,52 %)» med ekte minus. Grønt opp, rødt ned, grått uendret."""
    krs, pct = round(e["krs"], 2), round(e["pct"], 2)
    if krs > 0:
        tegn, klasse, ord_ = "+", "opp", "opp"
    elif krs < 0:
        tegn, klasse, ord_ = "−", "ned", "ned"
    else:
        tegn, klasse, ord_ = "", "flat", "uendret"
    tekst = f"{tegn}{_nf(abs(krs), 2)} ({tegn}{_pst(abs(pct), 2)})"
    return f'<span class="kh-endring kh-{klasse}" title="Endring fra forrige sluttkurs, {ord_}">{tekst}</span>'


AARSBAND_TEKST = {
    "nb": {"tittel": "Ex-utbytte siste 12 måneder", "neste": "Neste", "foreslaatt": "Foreslått",
           "siste": "Siste", "ingen": "ingen", "bokstaver": "JFMAMJJASOND"},
    "en": {"tittel": "Ex-dividend, last 12 months", "neste": "Next", "foreslaatt": "Proposed",
           "siste": "Latest", "ingen": "none", "bokstaver": "JFMAMJJASOND"},
}


def lag_aarsband(a, i_dag=None, sprak="nb", fmt_dato=None, maaneder_tekst=None):
    """Tolv ruter som viser når aksjen gikk ex siste 12 måneder, og neste ex-dato.

    Bygger på det som faktisk er betalt (`utbytte_12m_liste`), ikke på mønsteret
    i `utbetalingsmaaneder`: der er listen kortere enn frekvensen for mange
    aksjer, og et bånd med to ruter under «Kvartalsvis» ville sagt noe galt.
    Neste ex-dato er bare med når den er etter i dag. På ex-dagen er det for
    sent å kjøpe, og da hører datoen til de passerte. Tom uten datoer.
    """
    T = AARSBAND_TEKST[sprak]
    fmt_dato = fmt_dato or _fmt_dato
    maaneder_tekst = maaneder_tekst or _maaneder_tekst
    i_dag = str(i_dag or datetime.date.today())[:10]
    betalt = sorted(str(b.get("ex_dato") or "")[:10] for b in a.get("utbytte_12m_liste") or [])
    betalt = [d for d in betalt if len(d) == 10 and d <= i_dag]
    ex = str(a.get("ex_dato") or "")[:10]
    if ex == i_dag and ex not in betalt:
        betalt.append(ex)
    neste = ex if ex > i_dag else ""
    if not betalt and not neste:
        return ""
    mnd = sorted({int(d[5:7]) for d in betalt})
    neste_mnd = int(neste[5:7]) if neste else None
    if neste:
        merke = T["foreslaatt"] if ex_forbehold_gjelder(a, datetime.date.fromisoformat(i_dag)) else T["neste"]
        hoyre = f"{merke}: {fmt_dato(neste)}"
    else:
        hoyre = f"{T['siste']}: {fmt_dato(betalt[-1])}"
    ruter = "".join(
        f'<span class="{"ab-neste" if m == neste_mnd else "ab-ja" if m in mnd else "ab-nei"}">'
        f'<i></i>{T["bokstaver"][m - 1]}</span>' for m in range(1, 13))
    skjermleser = f'{T["tittel"]}: {maaneder_tekst(mnd) if mnd else T["ingen"]}. {hoyre}.'
    return (f'<div class="aarsband"><div class="ab-topp"><span class="ab-tittel">{T["tittel"]}</span>'
            f'<span>{hoyre}</span></div>'
            f'<div class="ab-ruter" role="img" aria-label="{skjermleser}">{ruter}</div></div>')


def _lag_kurshode(a, valuta, upa_merknad="", delaar_note="", priser=None, today=None, o=None):
    """Kurshodet øverst på aksjesiden: kurs, 52-ukers spenn og tre nøkkeltall.

    Erstatter de ni kortene som sto under selskapsteksten (STYLE.md, tiltak 3).
    Tallene er nøytrale. Grønt og rødt er forbeholdt retning: dagens endring,
    regnet fra priser.json for samme børsdag (dagsendring()), med datoen ved
    siden av (designrunden 22.11.2026).
    """
    o = o or NB
    pris   = a.get("pris") or 0
    yield_ = a.get("utbytte_yield") or 0
    upa    = a.get("utbytte_per_aksje") or 0
    ex     = a.get("ex_dato") or ""
    hoy52  = a.get("52u_hoy") or 0
    lav52  = a.get("52u_lav") or 0

    # Børsdagen kursen gjelder, fra radens egen hentetid: en rad gjenbrukt fra
    # en eldre kjøring har den gamle kursen, og sto med kjøringens dato. Samme
    # kilde som kursvarselet (lag_kursvarsel()), så de to ikke kan være uenige.
    kursdag = _kursdag(a.get("hentet") or DATA_SIST_OPPDATERT)
    dato = o.dato(kursdag.isoformat()) if kursdag else ""
    meta = o("Kurs {dato}", dato=dato) if dato else o("Kurs")
    if priser is None:
        priser = _priser_fra_disk()
    endring = dagsendring(pris, kursdag, priser.get(a.get("ticker") or ""))
    if endring and dato:
        meta = f"{o.endring(endring)} <span class=\"kh-meta-dato\">{meta}</span>"

    # Spennet vises bare når kursen ligger innenfor det, og toppen ikke er
    # mer enn 3× kursen. 2020 Bulkers hadde 52-ukers høy 152,00 på en kurs
    # rundt 4 kroner etter kapitalutdelingen (Sjekk 9 i valider_data.py).
    spenn = ""
    if 0 < lav52 <= pris <= hoy52 and hoy52 <= 3 * pris and hoy52 > lav52:
        # CSS-verdi: punktum, ikke _nf().
        pos = (pris - lav52) / (hoy52 - lav52) * 100
        fra, til = o.nf(lav52, 2), o.nf(hoy52, 2)
        spenn = (
            f'<div class="kh-spenn" aria-label="{o("52 ukers spenn fra {fra} til {til}", fra=fra, til=til)}">'
            f'<span class="kh-spenn-tekst">{o("52 uker")}</span>'
            f'<span class="kh-spenn-tall">{fra}</span>'
            f'<span class="kh-spenn-linje"><span class="kh-spenn-punkt" style="left:{pos:.1f}%"></span></span>'
            f'<span class="kh-spenn-tall">{til}</span>'
            f'</div>'
        )

    forbehold = o(" · foreslått") if ex_forbehold_gjelder(a) else ""
    ex_verdi = o.dato(ex) if ex else f'<span class="kh-ukjent">{o("Ikke kjent")}</span>'
    upa_note = f'<span class="kh-note">{upa_merknad.strip()}</span>' if upa_merknad else ""

    return (
        f'<div class="kurshode">'
        f'<div class="kh-topp">'
        f'<div><div class="kh-pris">{o.kurs(pris, valuta)}</div>'
        f'<div class="kh-meta">{meta}</div></div>'
        f'{spenn}'
        f'</div>'
        f'<dl class="kh-tall">'
        f'<div><dt>{o("Yield")}{delaar_note}</dt><dd>{o.pst(yield_) if yield_ else "—"}</dd></div>'
        f'<div><dt>{o("Utbytte/aksje")}{delaar_note}</dt><dd>{o.belop(upa, valuta)}{upa_note}</dd></div>'
        f'<div><dt>{o("Ex-dato")}{forbehold}</dt><dd>{ex_verdi}</dd></div>'
        f'</dl>'
        f'{o.aarsband(a, today)}'
        f'</div>'
    )


def _lag_korttall(a, valuta, o=None):
    """Resten av de gamle nøkkelkortene som en kompakt tabell. Tomme felt utelates.

    Kortet «Kvartalsrapport —» sto tomt på sider uten kjent rapportdato, og
    P/E sto alene på tredje rad (STYLE.md).
    """
    o = o or NB
    bet     = a.get("betaling_dato") or ""
    rapport = a.get("rapport_dato") or ""
    snitt5  = a.get("snitt_yield_5ar") or 0
    ar_med  = a.get("ar_med_utbytte") or 0
    pe      = a.get("pe_ratio") or 0
    payout  = a.get("payout_ratio") or 0
    mrd     = a.get("markedsverdi_mrd") or 0

    rader = []
    if bet:
        rader.append((o("Utbetalingsdato"), o.dato(bet)))
    if rapport:
        rader.append((o("Neste kvartalsrapport"), o.dato(rapport)))
    if snitt5:
        rader.append((o("{snitt} yield", snitt=o.snitt(a)), o.pst(snitt5)))
    if ar_med:
        rader.append((o("År med utbytte"), str(ar_med)))
    if pe and pe > 0:
        rader.append(("P/E", o.nf(pe, 1)))
    # 0 betyr ukjent, ikke lav.
    if payout > 0:
        rader.append((o("Payout ratio"), o.pst(payout, 0)))
    if mrd > 0:
        rader.append((o("Markedsverdi"), o("{mrd} mrd NOK", mrd=o.tusen(mrd, 1))))
    if not rader:
        return ""
    celler = "".join(f'<div><dt>{n}</dt><dd>{v}</dd></div>' for n, v in rader)
    return f'<dl class="korttall">{celler}</dl>'


# Aksjene som har en engelsk side under /en/stocks/. Begrenset lansering
# 2026-11-28 med en fast liste over de 30 største utbyttebetalerne; utvidet
# 2026-12-12 til en regel, så hele katalogen kommer med etter hvert som
# selskapstekstene oversettes. Bygges av scripts/engelsk.py.
EN_TEKSTER_FIL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "data", "tekster_en.json")
_EN_OVERSATT = None


def engelsk_oversatte():
    """Tickerne som har en engelsk selskapstekst i data/tekster_en.json.

    En utdatert oversettelse teller også: siden står, og «About the company»
    vises først når teksten er oversatt på nytt (oversett.gjeldende()). Ellers
    ville en engelsk side forsvunnet hver gang den norske teksten ble rettet.
    """
    global _EN_OVERSATT
    if _EN_OVERSATT is None:
        try:
            with open(EN_TEKSTER_FIL, encoding="utf-8") as f:
                _EN_OVERSATT = frozenset((json.load(f).get("selskap") or {}).keys())
        except (OSError, ValueError):
            _EN_OVERSATT = frozenset()
    return _EN_OVERSATT


def kan_faa_engelsk_side(a):
    """Om aksjen skal ha en engelsk side når selskapsteksten er oversatt.

    Ikke en B-aksje (WWIB og ODFB har samme selskap som A-aksjen), ikke en side
    uten utbyttebevis (de er noindex på norsk også), og ikke et selskap på vei ut
    av børsen (hendelse i HENDELSE_UTEN_MAL). Brukes også av oversettelseskøen,
    så det ikke oversettes tekster som aldri får en side.
    """
    if not isinstance(a, dict) or not a.get("ticker"):
        return False
    return (a["ticker"] not in _NEWSWEB_UTSTEDER_EKSTRA
            and not uten_utbyttebevis(a) and not hendelse_uten_mal(a))


def har_engelsk_side(a):
    """Om aksjen har en side under /en/stocks/: regelen over og en oversatt
    selskapstekst. Ingen engelsk side kommer ut med bare tall og maltekst, det
    er mønsteret AdSense avviste nettstedet for. Brukes av den norske malen
    (hreflang og «In English») og av engelsk.generer_engelske_sider(), så de
    to ikke kan peke på hverandre uten at begge sidene finnes."""
    return kan_faa_engelsk_side(a) and a["ticker"] in engelsk_oversatte()


_EN_SEKTORER = None


def engelsk_sektorside(sektor):
    """Om sektoren har en side under /en/stocks/sectors/: en oversatt
    sektortekst i data/tekster_en.json. Som for aksjene teller en utdatert
    oversettelse også; teksten vises bare når den hører til dagens norske."""
    global _EN_SEKTORER
    if _EN_SEKTORER is None:
        try:
            with open(EN_TEKSTER_FIL, encoding="utf-8") as f:
                _EN_SEKTORER = frozenset((json.load(f).get("sektor") or {}).keys())
        except (OSError, ValueError):
            _EN_SEKTORER = frozenset()
    return sektor in _EN_SEKTORER


def engelsk_sektor_sti(sektor):
    """/en/stocks/sectors/{slug}/ for sektoren, eller None uten engelsk side."""
    if not engelsk_sektorside(sektor):
        return None
    import engelsk
    return engelsk.url_sektor_en(sektor) if sektor in engelsk.SEKTOR_EN else None


def engelsk_hreflang(norsk_sti, engelsk_sti):
    """hreflang nb/en/x-default for en side som finnes på begge språk."""
    return (f'\n  <link rel="alternate" hreflang="nb" href="https://exday.no{norsk_sti}"/>'
            f'\n  <link rel="alternate" hreflang="en" href="https://exday.no{engelsk_sti}"/>'
            f'\n  <link rel="alternate" hreflang="x-default" href="https://exday.no{norsk_sti}"/>')


# Felles for den norske og den engelske aksjesiden (engelsk.py), så de to ser
# like ut. Flyttet ut av _aksje_side_html() 2026-11-28; vanlige parenteser,
# siden de settes inn som verdier og ikke er del av en f-streng.
AKSJE_SIDE_CSS = r"""
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Inter", system-ui, -apple-system, sans-serif; line-height: 1.6; }
    /* Lenker og knapper i green-700: roligere enn green-600, og grønt er
       ellers forbeholdt retning (kursgrafen) og aksenter (STYLE.md). */
    a { color: #275f45; text-decoration: none; }
    a:hover { text-decoration: underline; }
    .wrap { max-width: 48rem; margin: 0 auto; padding: 1.5rem 1rem 3rem; }
    h1 { margin-bottom: 0.25rem; }
    .sub { font-size: 0.95rem; margin-bottom: 1.5rem; }
    .ingress { font-size: 1rem; line-height: 1.6; margin: -0.75rem 0 1.25rem; color: #374151; }
    .badge { display: inline-block; font-size: 0.75rem; font-weight: 600; padding: 0.2rem 0.6rem;
              border-radius: 9999px; margin-bottom: 1.25rem; }
    /* Kurshodet: kurs, 52-ukers spenn og tre nøkkeltall, nøytrale farger. */
    .kurshode { margin: 0 0 1.25rem; }
    .kh-pris, .kh-spenn-tall, .kh-tall dd, .korttall dd { font-variant-numeric: tabular-nums; }
    .kh-topp { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 0.75rem 1.5rem; margin-bottom: 1rem; }
    .kh-pris { font-size: 2.25rem; font-weight: 700; line-height: 1.1; letter-spacing: -0.02em; color: #111827; }
    .kh-valuta { font-size: 1rem; font-weight: 500; letter-spacing: 0; color: #6b7280; margin-left: 0.35rem; }
    .kh-foran { margin: 0 0.35rem 0 0; }
    .kh-meta { font-size: 0.8rem; color: #6b7280; margin-top: 0.25rem; }
    .kh-endring { font-weight: 600; font-variant-numeric: tabular-nums; margin-right: 0.4rem; white-space: nowrap; }
    .kh-opp { color: #2f7352; } .kh-ned { color: #a8433b; } .kh-flat { color: #4b5563; }
    .kh-spenn { display: flex; align-items: center; gap: 0.5rem; font-size: 0.78rem; color: #6b7280; flex: 0 1 300px; min-width: 240px; }
    .kh-spenn-tekst { font-size: 0.68rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; white-space: nowrap; }
    .kh-spenn-linje { position: relative; flex: 1; height: 4px; min-width: 70px; border-radius: 2px; background: #e5e7eb; }
    .kh-spenn-punkt { position: absolute; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; background: #111827; box-shadow: 0 0 0 2px #f9fafb; }
    .kh-tall { display: grid; grid-template-columns: repeat(3, 1fr); border: 1px solid #e5e7eb; border-radius: 0.75rem; background: #fff; }
    .kh-tall > div { padding: 0.75rem 1rem; min-width: 0; }
    .kh-tall > div + div { border-left: 1px solid #e5e7eb; }
    .kh-tall dt { font-size: 0.68rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: #6b7280; }
    .kh-tall dd { font-size: 1.15rem; font-weight: 600; color: #111827; margin-top: 0.15rem; white-space: nowrap; }
    .kh-note { display: block; font-size: 0.72rem; font-weight: 400; white-space: normal; color: #6b7280; margin-top: 0.1rem; }
    .kh-ukjent { font-weight: 500; color: #6b7280; }
    .kcard-note { font-weight: 500; text-transform: none; letter-spacing: 0; opacity: 0.85; }
    .kh-note .kcard-note { opacity: 1; }
    @media (max-width: 480px) {
      .kh-pris { font-size: 1.9rem; }
      .kh-tall > div { padding: 0.6rem 0.65rem; }
      .kh-tall dd { font-size: 0.98rem; }
    }
    /* 320 px: «Utbytte/aksje» og ex-datoen gikk ut over ruten sin. */
    @media (max-width: 23rem) {
      .kh-tall { grid-template-columns: auto auto auto; }
      .kh-tall > div { padding: 0.6rem 0.4rem; }
      .kh-tall dt { font-size: 0.6rem; letter-spacing: 0; }
      .kh-tall dd { font-size: 0.85rem; }
    }
    .kurs-note { font-size: 0.78rem; color: #6b7280; margin-top: 0.4rem; }
    /* Årsbåndet: tolv måneder, grønn der aksjen gikk ex, og neste ex-dato i tekstfargen. */
    .aarsband { margin-top: 1.25rem; }
    .ab-topp { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 1rem; margin-bottom: 0.5rem; font-size: 0.8rem; color: #6b7280; }
    .ab-tittel { font-weight: 600; color: #111827; }
    .ab-ruter { display: grid; grid-template-columns: repeat(12, 1fr); gap: 4px; align-items: end; }
    .ab-ruter span { text-align: center; font-size: 0.7rem; line-height: 1.2; color: #6b7280; }
    .ab-ruter i { display: block; height: 4px; margin-bottom: 0.35rem; border-radius: 3px; background: #e5e7eb; }
    .ab-ruter .ab-ja, .ab-ruter .ab-neste { font-weight: 600; color: #111827; }
    .ab-ja i { height: 2rem; background: #3f8a63; }
    .ab-neste i { height: 2rem; background: #111827; }
    /* Resten av de gamle nøkkelkortene, som en kompakt tabell i to spalter. */
    .korttall { display: grid; grid-template-columns: 1fr 1fr; column-gap: 2rem; margin: 0 0 1.5rem; }
    .korttall > div { display: flex; justify-content: space-between; gap: 1rem; padding: 0.55rem 0; border-bottom: 1px solid #e5e7eb; font-size: 0.9rem; }
    .korttall dt { color: #6b7280; }
    .korttall dd { font-weight: 600; color: #111827; text-align: right; white-space: nowrap; }
    @media (max-width: 560px) { .korttall { grid-template-columns: 1fr; } }
    .hist-paagaar { font-size: 0.7rem; font-weight: 500; color: #6b7280; white-space: nowrap; }
    .dark .hist-paagaar { color: #9ca3af; }
    .desc { border-radius: 0.75rem; padding: 1rem 1.25rem; margin-bottom: 1.5rem; border: 1px solid; }
    .desc h2 { margin-bottom: 0.5rem; }
    .desc p + p { margin-top: 0.75rem; }
    .desc-fakta { font-size: 0.92em; opacity: 0.85; }
    .analyse { border-radius: 0.75rem; padding: 1rem 1.25rem; margin: 1rem 0 1.5rem; border: 1px solid; line-height: 1.75; }
    .analyse h2 { margin-bottom: 0.4rem; }
    .ai-oppsummering { border-radius: 0.75rem; padding: 1rem 1.25rem; margin: 1rem 0 1.5rem; border: 1px solid; line-height: 1.75; }
    .ai-oppsummering h2 { margin-bottom: 0.4rem; display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
    h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.75rem; }
    /* Tabellene er .data-tabell i .tett-ramme (style.css), samme stil som aksjetabellene
       (06.12.2026). Rammen ruller sideveis selv; `.tabell-ramme` trengs ikke her. */
    .tett-ramme { margin-bottom: 1.5rem; }
    .cta { text-align: center; margin-top: 2rem; padding: 1.5rem; border-radius: 0.75rem; border: 1px solid; }
    .cta a { display: inline-block; background: #275f45; color: #fff !important; font-weight: 600; padding: 0.65rem 1.5rem; border-radius: 0.5rem; text-decoration: none; }
    .cta a:hover { background: #214d39; }
    .updated { font-size: 0.78rem; text-align: right; margin-top: 1rem; }
    .kurs-varsel { font-size: 0.8rem; line-height: 1.5; color: #805a22; margin: 0.25rem 0 1rem; }
    .dark .kurs-varsel { color: #cfa65a; }
    .mini-nav { display: flex; flex-wrap: wrap; gap: 0.75rem; margin-top: 1.5rem; font-size: 0.85rem; }
    .utbytte-sep { display: flex; align-items: center; gap: 0.75rem; margin: 1.75rem 0 1.25rem; font-size: 0.8rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: #9ca3af; }
    .utbytte-sep::before, .utbytte-sep::after { content: ''; flex: 1; height: 1px; background: #e5e7eb; }
    .dark .utbytte-sep { color: #6b7280; }
    .dark .utbytte-sep::before, .dark .utbytte-sep::after { background: #1f2937; }
    .mini-nav a { color: #275f45; display: inline-flex; align-items: center; min-height: 44px; }
    .til-toppen { position: fixed; bottom: calc(1.5rem + env(safe-area-inset-bottom, 0px)); right: calc(1.25rem + env(safe-area-inset-right, 0px)); z-index: 40; background: #275f45; color: #fff; border: none; border-radius: 9999px; width: 2.75rem; height: 2.75rem; display: flex; align-items: center; justify-content: center; cursor: pointer; box-shadow: 0 2px 8px rgba(0,0,0,0.18); opacity: 0; pointer-events: none; transition: opacity 0.2s; }
    .til-toppen.synlig { opacity: 1; pointer-events: auto; }
    .til-toppen:hover { background: #214d39; }
    .profil-seksjon { margin: 1.5rem 0; }
    .profil-badges { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 0.75rem; }
    .profil-badge { font-size: 0.75rem; font-weight: 600; padding: 0.25rem 0.75rem; border-radius: 9999px; }
    /* Profilmerkene har én nøytral stil. Fem farger uten fast betydning
       konkurrerte med tallene (STYLE.md). */
    .profil-badge { background: #f3f4f6; color: #374151; border: 1px solid #e5e7eb; }
    .profil-tekst { font-size: 0.9rem; line-height: 1.65; }
    .historikk-prosa { margin: 1.5rem 0; }
    .historikk-prosa p { font-size: 0.9rem; line-height: 1.7; }
    .vurdering-seksjon { margin: 1.5rem 0; padding: 1.1rem 1.25rem; background: #f8fafc; border-radius: 0.75rem; border: 1px solid #e2e8f0; }
    .vurdering-seksjon h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.6rem; }
    .vurdering-tekst { font-size: 0.9rem; line-height: 1.75; color: #374151; margin: 0; }
    .dark .vurdering-seksjon { background: #0f172a; border-color: #1e293b; }
    .dark .vurdering-tekst { color: #cbd5e1; }
    /* Betingede seksjoner — vises bare på sider der de har noe å si. */
    .rekke-seksjon, .nedtur-seksjon, .utbetalingsaar-seksjon, .delaar-seksjon, .betalt-seksjon, .rapport-seksjon { margin: 1.5rem 0; padding: 1.1rem 1.25rem; background: #f8fafc; border-radius: 0.75rem; border: 1px solid #e2e8f0; }
    .rekke-seksjon h2, .nedtur-seksjon h2, .utbetalingsaar-seksjon h2, .delaar-seksjon h2, .betalt-seksjon h2, .rapport-seksjon h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.6rem; }
    .rekke-seksjon p, .nedtur-seksjon p, .utbetalingsaar-seksjon p, .delaar-seksjon p, .betalt-seksjon p, .rapport-seksjon p { font-size: 0.9rem; line-height: 1.75; color: #374151; margin: 0 0 0.6rem; }
    .rekke-seksjon p:last-child, .nedtur-seksjon p:last-child, .utbetalingsaar-seksjon p:last-child, .delaar-seksjon p:last-child { margin-bottom: 0; }
    .dark .rekke-seksjon, .dark .nedtur-seksjon, .dark .utbetalingsaar-seksjon, .dark .delaar-seksjon, .dark .betalt-seksjon, .dark .rapport-seksjon { background: #0f172a; border-color: #1e293b; }
    .dark .rekke-seksjon p, .dark .nedtur-seksjon p, .dark .utbetalingsaar-seksjon p, .dark .delaar-seksjon p, .dark .betalt-seksjon p, .dark .rapport-seksjon p { color: #cbd5e1; }
    .rapport-seksjon .rapport-meta { font-size: 0.78rem; color: #6b7280; margin-top: -0.4rem; }
    .rapport-seksjon .tett-ramme, .betalt-seksjon .tett-ramme { margin: 0.25rem 0 0.75rem; }
    .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0,0,0,0); }
    .dark .rapport-seksjon .rapport-meta { color: #94a3b8; }
    .rekke-seksjon { border-left: 3px solid #3f8a63; }
    .nedtur-seksjon { border-left: 3px solid #b98a3a; }
    .delaar-seksjon { border-left: 3px solid #b98a3a; }
    /* Den mørke regelen over setter border-color på alle sider og tok med seg
       den gule kanten; varselet så ut som en vanlig boks (2026-10-19). */
    .dark .delaar-seksjon { border-left-color: #b98a3a; }
    .betalt-seksjon p.betalt-fotnote { font-size: 0.75rem; color: #6b7280; }
    .betalt-seksjon .nowrap { white-space: nowrap; }
    .dark .betalt-seksjon p.betalt-fotnote { color: #94a3b8; }
    /* Nøytral variant: forklarer en observasjon, advarer ikke om en feil. */
    .delaar-seksjon.delaar-noytral { border-left-color: #94a3b8; }
    .dark .delaar-seksjon.delaar-noytral { border-left-color: #475569; }
    .hendelse-seksjon p.hendelse-kilde { font-size: 0.8rem; color: #6b7280; }
    .dark .hendelse-seksjon p.hendelse-kilde { color: #9ca3af; }
    .driver-seksjon { margin: 1.5rem 0; }
    .driver-seksjon h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.6rem; }
    .driver-tekst { font-size: 0.875rem; line-height: 1.75; color: #4b5563; margin: 0; }
    .dark .driver-tekst { color: #9ca3af; }
    .passer-seksjon { margin: 1.5rem 0; }
    .passer-seksjon h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.6rem; }
    .passer-liste { list-style: none; padding: 0; margin: 0; }
    .passer-liste li { font-size: 0.875rem; padding: 0.45rem 0.75rem; border-left: 3px solid #9cc2ad; margin-bottom: 0.4rem; line-height: 1.5; color: #374151; }
    .dark .passer-liste li { color: #d1d5db; border-left-color: #214d39; }
    .risiko-seksjon { margin: 1.5rem 0; }
    .risiko-liste { list-style: none; padding: 0; margin: 0; }
    .risiko-liste li { font-size: 0.875rem; padding: 0.5rem 0.75rem; border-left: 3px solid #dca19b; margin-bottom: 0.5rem; line-height: 1.5; }
    .kontoer-seksjon { margin: 1.5rem 0; }
    .kontoer-seksjon h2 { font-size: 1rem; font-weight: 700; margin-bottom: 0.75rem; }
    .konto-rad { display: flex; gap: 0.85rem; align-items: flex-start; padding: 0.85rem 1rem; border: 1px solid #e3eee8; border-radius: 0.65rem; margin-bottom: 0.5rem; background: #f3f7f5; }
    .konto-rad.konto-ikke { border-color: #dca19b; background: #fbf4f3; }
    .konto-rad strong { font-size: 0.875rem; }
    .konto-rad p { font-size: 0.8rem; color: #4b5563; margin: 0.2rem 0 0; line-height: 1.5; }
    .konto-ok { font-size: 1rem; color: #2f7352; flex-shrink: 0; margin-top: 0.1rem; }
    .dark .konto-ok { color: #6fa98a; }
    .konto-nei { font-size: 1rem; color: #a8433b; flex-shrink: 0; margin-top: 0.1rem; }
    .dark .konto-rad { background: #0f251b; border-color: #214d39; }
    .dark .konto-rad p { color: #9ca3af; }
    .dark .konto-rad.konto-ikke { background: #2d0a0a; border-color: #602a26; }
    .konto-rad.konto-uavklart { border-color: #ead9b0; background: #fbf8f0; }
    .konto-usikker { font-size: 1rem; font-weight: 700; color: #805a22; flex-shrink: 0; margin-top: 0.1rem; }
    .dark .konto-rad.konto-uavklart { background: #2a1f05; border-color: #573d1b; }
    .dark .konto-usikker { color: #cfa65a; }
    .investor-profil-seksjon { margin: 1rem 0; }
    .investor-badges-rad { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.75rem; }
    .investor-forklaring { border-radius: 0.6rem; padding: 0.75rem 1rem; margin-bottom: 0.6rem; border: 1px solid; }
    /* Boksen er nøytral; merket inni beholder fargen, for der betyr den noe. */
    .risiko-lav, .risiko-moderat, .risiko-hoy { background: #fff; border-color: #e5e7eb; }
    .dark .risiko-lav, .dark .risiko-moderat, .dark .risiko-hoy { background: #111827; border-color: #1f2937; }
    .investor-forklaring-tittel { margin-bottom: 0.5rem; }
    .investor-forklaring-liste { list-style: none; padding: 0; margin: 0; }
    .investor-forklaring-liste li { font-size: 0.8rem; line-height: 1.55; padding: 0.2rem 0; color: #374151; }
    .investor-forklaring-liste li::before { content: "· "; color: #9ca3af; }
    .dark .investor-forklaring-liste li { color: #d1d5db; }
    .investor-mal-seksjon { border: 1px solid #e5e7eb; border-radius: 0.6rem; padding: 0.75rem 1rem; }
    .dark .investor-mal-seksjon { border-color: #374151; }
    .investor-mal-header { font-size: 0.75rem; font-weight: 600; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 0.5rem; }
    .dark .investor-mal-header { color: #9ca3af; }
    .investor-mal-rad { display: flex; align-items: flex-start; gap: 0.6rem; padding: 0.35rem 0; border-bottom: 1px solid #f3f4f6; }
    .investor-mal-rad:last-child { border-bottom: none; }
    .dark .investor-mal-rad { border-color: #1f2937; }
    .investor-mal-tekst { font-size: 0.8rem; color: #4b5563; line-height: 1.45; margin-top: 0.15rem; }
    .dark .investor-mal-tekst { color: #9ca3af; }
    .investor-badge { display: inline-flex; align-items: center; padding: 0.2rem 0.7rem; border-radius: 9999px; font-size: 0.73rem; font-weight: 600; border: 1px solid; }
    .investor-risiko-lav { background: #e3eee8; color: #275f45; border-color: #9cc2ad; }
    .investor-risiko-moderat { background: #f5edd8; color: #69491e; border-color: #dcc183; }
    .investor-risiko-hoy { background: #f6e4e2; color: #74302b; border-color: #dca19b; }
    .investor-mal { background: #f3f4f6; color: #374151; border-color: #e5e7eb; }
    .dark .investor-risiko-lav { background: #0f251b; color: #9cc2ad; border-color: #214d39; }
    .dark .investor-risiko-moderat { background: #30210f; color: #dcc183; border-color: #69491e; }
    .dark .investor-risiko-hoy { background: #2d0a0a; color: #dca19b; border-color: #602a26; }
    .dark .investor-mal { background: #1f2937; color: #d1d5db; border-color: #374151; }
    .relaterte { margin: 1.5rem 0; }
    .relaterte h2 { margin-bottom: 0.75rem; }
    .rel-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 0.75rem; }
    .rel-kort { border-radius: 0.75rem; padding: 0.75rem 1rem; border: 1px solid; display: flex; flex-direction: column; gap: 0.2rem; text-decoration: none; transition: border-color 0.15s; }
    .rel-kort:hover { border-color: #2f7352; text-decoration: none; }
    .rel-ticker { font-weight: 700; font-size: 1rem; color: #111827; }
    .rel-navn { font-size: 0.75rem; }
    .rel-yield { font-size: 0.8rem; font-weight: 600; color: #374151; font-variant-numeric: tabular-nums; }

    /* Light mode */
    body { background: #f9fafb; color: #111827; }
    .desc { background: #fff; border-color: #e5e7eb; color: #374151; }
    .analyse, .ai-oppsummering { background: #fff; border-color: #e5e7eb; color: #374151; }
    h2 { color: #374151; }
    .cta { background: #fff; border-color: #e5e7eb; }
    .cta p { color: #374151; }
    .updated { color: #6b7280; }
    .sub { color: #6b7280; }
    .faq { margin: 2rem 0; }
    .faq h2 { font-size: 1.1rem; font-weight: 700; margin-bottom: 1rem; color: #374151; }
    .faq-item { border: 1px solid #e5e7eb; border-radius: 0.75rem; overflow: hidden; margin-bottom: 0.5rem; }
    .faq-item details summary { padding: 0.9rem 1.25rem; cursor: pointer; font-weight: 500; font-size: 0.875rem; color: #111827; list-style: none; display: flex; align-items: center; justify-content: space-between; }
    .faq-item details summary::-webkit-details-marker { display: none; }
    .faq-item details summary::after { content: '+'; font-size: 1.1rem; flex-shrink: 0; margin-left: 0.5rem; color: #9ca3af; }
    .faq-item details[open] summary::after { content: '−'; }
    .faq-item details summary:hover { background: #f9fafb; }
    .faq-item details[open] summary { background: #f9fafb; color: #111827; }
    .faq-svar { padding: 0.75rem 1.25rem 1rem; font-size: 0.85rem; color: #4b5563; line-height: 1.65; border-top: 1px solid #f3f4f6; }
    .rel-kort { background: #fff; border-color: #e5e7eb; }
    .rel-navn { color: #6b7280; }
    .badge { background: #e3eee8; color: #275f45; }
    .kurs-lenker { margin: 1.5rem 0; }
    .kurs-lenker h2 { margin-bottom: 0.75rem; }
    .kp-btn { font-size: 0.72rem; font-weight: 500; padding: 0.2rem 0.55rem; min-width: 44px; min-height: 44px; border: 9px solid transparent; border-left-width: 0; border-right-width: 0; border-radius: 6px / 15px; background-clip: padding-box; cursor: pointer; background-color: transparent; color: #6b7280; transition: background 0.12s, color 0.12s; }
    .kp-btn:hover, .kp-aktiv { background-color: #f3f4f6; color: #111827; font-weight: 600; }
    .dark .kp-btn { color: #9ca3af; }
    .dark .kp-btn:hover, .dark .kp-aktiv { background-color: #1f2937; color: #f3f4f6; }

    /* Dark mode */
    .dark body { background: #030712; color: #f3f4f6; }
    .dark .kurs-note, .dark .ab-topp, .dark .ab-ruter span { color: #9ca3af; }
    .dark .ab-tittel, .dark .ab-ruter .ab-ja, .dark .ab-ruter .ab-neste { color: #f3f4f6; }
    .dark .ab-nei i { background: #1f2937; } .dark .ab-neste i { background: #f3f7f5; }
    .dark .kh-pris, .dark .kh-tall dd, .dark .korttall dd { color: #f3f4f6; }
    .dark .kh-valuta, .dark .kh-meta, .dark .kh-spenn, .dark .kh-tall dt, .dark .kh-note, .dark .korttall dt { color: #9ca3af; }
    .dark .kh-opp { color: #6fa98a; } .dark .kh-ned { color: #cf7a72; } .dark .kh-flat { color: #d1d5db; }
    .dark .kh-tall { background: #111827; border-color: #1f2937; }
    .dark .kh-tall > div + div, .dark .korttall > div { border-color: #1f2937; }
    .dark .kh-spenn-linje { background: #374151; }
    .dark .kh-spenn-punkt { background: #f3f4f6; box-shadow: 0 0 0 2px #030712; }
    .dark .kh-ukjent { color: #9ca3af; }
    .dark .rel-ticker { color: #f3f4f6; }
    .dark .rel-yield { color: #d1d5db; }
    .dark .desc { background: #111827; border-color: #1f2937; color: #d1d5db; }
    .dark .analyse, .dark .ai-oppsummering { background: #111827; border-color: #1f2937; color: #d1d5db; }
    .dark h2 { color: #d1d5db; }
    .dark .cta { background: #111827; border-color: #1f2937; }
    .dark .cta p { color: #d1d5db; }
    .dark .updated { color: #9ca3af; }
    .dark .sub { color: #9ca3af; }
    .dark .ingress { color: #d1d5db; }
    .dark .badge { background: #1b3f2f; color: #9cc2ad; }
    .dark a { color: #6fa98a; }
    .dark .cta a { background: #275f45; color: #fff !important; }
    .dark .ytick { stroke: #1f2937; }
    .dark .hbar { fill: #3f8a63; }
    .dark .profil-badge { background: #1f2937; color: #d1d5db; border-color: #374151; }
    .dark .profil-tekst { color: #9ca3af; }
    .dark .historikk-prosa p { color: #9ca3af; }
    .dark .risiko-liste li { border-left-color: #602a26; color: #9ca3af; }
    .dark .rel-kort { background: #111827; border-color: #1f2937; }
    .dark .rel-navn { color: #9ca3af; }
    .dark .faq h2 { color: #d1d5db; }
    .dark .faq-item { border-color: #374151; }
    .dark .faq-item details summary { color: #e5e7eb; }
    .dark .faq-item details summary:hover { background: #1f2937; }
    .dark .faq-item details[open] summary { background: #1f2937; color: #f3f4f6; }
    .dark .faq-svar { color: #9ca3af; border-top-color: #1f2937; }
"""
AKSJE_SIDE_CSS = AKSJE_SIDE_CSS.strip("\n")

AKSJE_SIDE_SKRIPT = r"""<script>
  (function() {
    // Tab-navigasjon: smooth scroll med offset for sticky header
    var seksjoner = ['oversikt','utbytte','nokkeltall','faq']
      .map(function(id) { return document.getElementById(id); })
      .filter(Boolean);
    var tabLinker = document.querySelectorAll('.ak-tab');
    var OFFSET = 100; // ak-header + ak-tabnav høyde

    tabLinker.forEach(function(a) {
      a.addEventListener('click', function(e) {
        e.preventDefault();
        var maal = document.querySelector(a.getAttribute('href'));
        if (!maal) return;
        var topp = maal.getBoundingClientRect().top + window.scrollY - OFFSET;
        window.scrollTo({ top: topp, behavior: 'smooth' });
        // Oppdater URL uten hopp
        history.replaceState(null, '', a.getAttribute('href'));
      });
    });

    // Scroll-spy: marker aktiv fane basert på synlig seksjon
    var headerH = OFFSET;
    function oppdaterTab() {
      var aktiv = seksjoner[0] ? seksjoner[0].id : 'oversikt';
      for (var i = 0; i < seksjoner.length; i++) {
        if (seksjoner[i].getBoundingClientRect().top < headerH + 40) {
          aktiv = seksjoner[i].id;
        }
      }
      tabLinker.forEach(function(a) {
        a.classList.toggle('aktiv', a.getAttribute('href') === '#' + aktiv);
      });
    }
    window.addEventListener('scroll', oppdaterTab, {passive: true});
    oppdaterTab();

    // Til toppen-knapp
    var tilToppenBtn = document.getElementById('til-toppen');
    window.addEventListener('scroll', function() {
      tilToppenBtn.classList.toggle('synlig', window.scrollY > 300);
    }, {passive: true});
    tilToppenBtn.addEventListener('click', function() {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  })();
</script>"""

# Tekstene i kursgrafen per språk. Resten av grafen er lik.
KURSGRAF_TEKST = {
    "nb": {"tittel": "Kursgraf", "med_utbytte": "Kurs og utbytte",
           "note": "Sirklene er ex-datoene.", "belop": "Sirklene er ex-datoene, med utbytte i kroner under.", "1ar": "1 år", "2ar": "2 år", "3ar": "3 år", "5ar": "5 år",
           "perioder": "{'1ar':'Siste år','ytd':'Hittil i år','2ar':'Siste 2 år','3ar':'Siste 3 år','5ar':'Siste 5 år'}",
           "hele": "Hele perioden", "lokale": "nb-NO", "pst": "\u00a0%", "datoskille": "."},
    "en": {"tittel": "Price chart", "med_utbytte": "Price and dividends",
           "note": "The circles are ex-dividend dates.", "belop": "The circles are ex-dividend dates, with the dividend in NOK below.", "1ar": "1Y", "2ar": "2Y", "3ar": "3Y", "5ar": "5Y",
           "perioder": "{'1ar':'Last year','ytd':'Year to date','2ar':'Last 2 years','3ar':'Last 3 years','5ar':'Last 5 years'}",
           "hele": "Whole period", "lokale": "en-GB", "pst": "%", "datoskille": "/"},
}


def kursgraf_html(ticker, kurs_hist, valuta, sprak="nb", utbetalinger=None):
    """Kursgrafen på aksjesiden, på norsk eller engelsk. Tom uten kurshistorikk.

    `utbetalinger` er [[ex-dato, kroner], …] fra aksjer.json. Hver ex-dato i
    perioden får en sirkel på kurven. Beløpene står under når det er plass til
    alle; noen av dem ville sett ut som at resten manglet.
    """
    if not kurs_hist:
        return ""
    T = KURSGRAF_TEKST[sprak]
    utbytter = [[str(p[0])[:10], p[1]] for p in utbetalinger or []
                if len(p) == 2 and p[1] and p[1] > 0 and str(p[0])[:10] >= kurs_hist[0]["d"]]
    kurs_json_str = json.dumps(kurs_hist, ensure_ascii=False)
    return f"""
<div class="kurs-lenker">
  <h2>{T["med_utbytte"] if utbytter else T["tittel"]}</h2>
  <div style="display:flex;gap:4px;margin-bottom:8px;">
    <button class="kp-btn kp-aktiv" data-p="1ar">{T["1ar"]}</button>
    <button class="kp-btn" data-p="ytd">YTD</button>
    <button class="kp-btn" data-p="2ar">{T["2ar"]}</button>
    <button class="kp-btn" data-p="3ar">{T["3ar"]}</button>
    <button class="kp-btn" data-p="5ar">{T["5ar"]}</button>
  </div>
  <div id="kurs-header-{ticker}" style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px;"></div>
  <canvas id="kurs-canvas-{ticker}" style="display:block;border-radius:10px;width:100%;"></canvas>
  <p id="kurs-note-{ticker}" class="kurs-note" hidden></p>
  <script>
  (function() {{
    var UTB = {json.dumps(utbytter)};
    var ALLE = {kurs_json_str};
    var VAL = '{valuta}';
    function filtrer(p) {{
      var now = new Date(), ar = now.getFullYear();
      if (p === 'ytd') return ALLE.filter(function(x) {{ return x.d >= ar + '-01-01'; }});
      var years = (p==='2ar'?2:p==='3ar'?3:p==='5ar'?5:1);
      var d = new Date(now); d.setFullYear(d.getFullYear()-years);
      var s = d.toISOString().slice(0,10);
      return ALLE.filter(function(x) {{ return x.d >= s; }});
    }}
    // Samme funksjon som pentAkse() i assets/ui.js (TestEnGrafstil).
    function pentAkse(min, maks, maksTikk = 6) {{
      if (!Number.isFinite(min) || !Number.isFinite(maks)) return null;
      if (maks <= min) {{ const d = Math.abs(min) * 0.05 || 1; min -= d; maks += d; }}
      const span = maks - min;
      const tier0 = Math.pow(10, Math.floor(Math.log10(span)) - 1);
      let best = null;
      // Prøv steg 1–2–2,5–5 over to tierpotenser og velg den tetteste aksen
      // med 3 til maksTikk verdier, så kurven fyller mest mulig av høyden.
      for (const t of [tier0, tier0 * 10]) {{
        for (const f of [1, 2, 2.5, 5]) {{
          const steg = f * t;
          const fra = Math.floor(min / steg + 1e-9) * steg;
          const til = Math.ceil(maks / steg - 1e-9) * steg;
          const antall = Math.round((til - fra) / steg) + 1;
          if (antall < 3 || antall > maksTikk) continue;
          if (!best || til - fra < best.til - best.fra - 1e-12) best = {{ fra, til, steg, f }};
        }}
      }}
      if (!best) best = {{ fra: min, til: maks, steg: span / 4, f: 1 }};
      const desimaler = Math.max(0, -Math.floor(Math.log10(best.steg) + 1e-9) + (best.f === 2.5 ? 1 : 0));
      const verdier = [];
      for (let v = best.fra; v <= best.til + best.steg / 2; v += best.steg) verdier.push(+v.toFixed(desimaler));
      return {{ fra: +best.fra.toFixed(desimaler), til: +best.til.toFixed(desimaler), steg: best.steg, verdier, desimaler }};
    }}
    function tegn(periode) {{
      var data = filtrer(periode), hele = false; if (data.length<4) {{ data=ALLE; hele = true; }} if (data.length<4) return;
      var PERIODER = {T['perioder']};
      var pr = data.map(function(x){{return x.k;}}), da = data.map(function(x){{return x.d;}}), n=pr.length;
      var akse=pentAkse(Math.min.apply(null,pr), Math.max.apply(null,pr));
      var mn=akse.fra, mx=akse.til, rng=mx-mn||1;
      var opp=pr[n-1]>=pr[0], fg=opp?'#3f8a63':'#bd534a';
      var end=((pr[n-1]-pr[0])/pr[0]*100).toLocaleString('{T["lokale"]}',{{minimumFractionDigits:1,maximumFractionDigits:1}});
      var hdr=document.getElementById('kurs-header-{ticker}');
      var dkHdr=document.documentElement.classList.contains('dark');
      var tf=opp?(dkHdr?'#6fa98a':'#2f7352'):(dkHdr?'#cf7a72':'#a8433b');
      if(hdr) hdr.innerHTML='<span style="font-size:0.85rem;color:'+(dkHdr?'#9ca3af':'#6b7280')+'">'+(hele?'{T["hele"]}':PERIODER[periode])+'</span><span style="font-size:0.85rem;font-weight:600;font-variant-numeric:tabular-nums;color:'+tf+'">'+(opp?'▲ +':'▼ ')+end+'{T["pst"]}</span>';
      var cv=document.getElementById('kurs-canvas-{ticker}'); if(!cv) return;
      var dk=document.documentElement.classList.contains('dark');
      var DPR=Math.min(window.devicePixelRatio||1,2), CW=cv.parentElement.offsetWidth||680, CH=200;
      var ub=UTB.filter(function(u){{return u[0]>=da[0]&&u[0]<=da[n-1];}});
      var bel=ub.map(function(u){{return u[1].toLocaleString('{T["lokale"]}',{{minimumFractionDigits:2,maximumFractionDigits:2}});}});
      var pL=54,pR=12,pT=14,pB=30;
      // Plassen på linjen: mellom de to ukeskursene datoen ligger mellom.
      var px=ub.map(function(u){{
        var j=da.findIndex(function(d){{return d>=u[0];}});
        if(j<=0) return 0;
        var t0=Date.parse(da[j-1]), t1=Date.parse(da[j]);
        return j-1+(Date.parse(u[0])-t0)/(t1-t0);
      }});
      var mal=cv.getContext('2d'); mal.font='600 11px Inter, system-ui, sans-serif';
      var x0=function(i){{return pL+i/(n-1)*(CW-pL-pR);}};
      // Beløpet holdes innenfor kanten, så det første og siste ikke kuttes.
      var tx=bel.map(function(b,k){{var h=mal.measureText(b).width/2;return Math.min(CW-4-h,Math.max(pL-10+h,x0(px[k])));}});
      var plass=ub.length>0&&bel.every(function(b,k){{
        return !k||tx[k]-tx[k-1]>=(mal.measureText(b).width+mal.measureText(bel[k-1]).width)/2+5;
      }});
      if(plass) {{ pB+=20; CH+=20; }}
      var note=document.getElementById('kurs-note-{ticker}');
      if(note) {{ note.hidden=!ub.length; note.textContent=plass?'{T["belop"]}':'{T["note"]}'; }}
      cv.width=CW*DPR; cv.height=CH*DPR; cv.style.height=CH+'px';
      var ctx=cv.getContext('2d'); ctx.scale(DPR,DPR);
      var sx=function(i){{return pL+i/(n-1)*(CW-pL-pR);}};
      var sy=function(p){{return pT+(1-(p-mn)/rng)*(CH-pT-pB);}};
      ctx.fillStyle=dk?'#111827':'#f9fafb'; ctx.fillRect(0,0,CW,CH);
      ctx.strokeStyle=dk?'#1f2937':'#e5e7eb'; ctx.lineWidth=1; ctx.setLineDash([4,4]);
      akse.verdier.forEach(function(v){{ctx.beginPath();ctx.moveTo(pL,sy(v));ctx.lineTo(CW-pR,sy(v));ctx.stroke();}});
      ctx.setLineDash([]);
      ctx.fillStyle=dk?'#6b7280':'#9ca3af'; ctx.font='11px Inter, system-ui, sans-serif'; ctx.textAlign='right';
      akse.verdier.forEach(function(v){{ctx.fillText(v.toLocaleString('{T["lokale"]}',{{minimumFractionDigits:akse.desimaler,maximumFractionDigits:akse.desimaler}}),pL-4,sy(v)+4);}});
      var grad=ctx.createLinearGradient(0,pT,0,CH-pB);
      grad.addColorStop(0,opp?'rgba(63,138,99,0.12)':'rgba(189,83,74,0.1)'); grad.addColorStop(1,'rgba(0,0,0,0)');
      ctx.beginPath(); ctx.moveTo(sx(0),CH-pB);
      pr.forEach(function(p,i){{ctx.lineTo(sx(i),sy(p));}});
      ctx.lineTo(sx(n-1),CH-pB); ctx.closePath(); ctx.fillStyle=grad; ctx.fill();
      ctx.beginPath(); ctx.lineWidth=1.75; ctx.strokeStyle=fg; ctx.lineJoin='round';
      pr.forEach(function(p,i){{if(i===0)ctx.moveTo(sx(i),sy(p));else ctx.lineTo(sx(i),sy(p));}});
      ctx.stroke();
      ctx.beginPath(); ctx.arc(sx(n-1),sy(pr[n-1]),4,0,Math.PI*2); ctx.fillStyle=fg; ctx.fill();
      ctx.strokeStyle=dk?'#111827':'#fff'; ctx.lineWidth=2; ctx.stroke();
      var tett=ub.length>1&&(sx(px[ub.length-1])-sx(px[0]))/(ub.length-1)<13;
      ub.forEach(function(u,k){{
        var i=Math.floor(px[k]), y=sy(pr[i]+(pr[Math.min(i+1,n-1)]-pr[i])*(px[k]-i)), x=sx(px[k]), R=tett?2.5:4;
        if(plass) {{
          ctx.beginPath(); ctx.moveTo(x,y+R); ctx.lineTo(x,CH-pB+4); ctx.strokeStyle=dk?'#374151':'#d1d5db'; ctx.lineWidth=1; ctx.stroke();
          ctx.fillStyle=dk?'#f3f4f6':'#111827'; ctx.textAlign='center'; ctx.font='600 11px Inter, system-ui, sans-serif';
          ctx.fillText(bel[k],tx[k],CH-pB+17);
        }}
        ctx.beginPath(); ctx.arc(x,y,R,0,Math.PI*2); ctx.fillStyle=dk?'#111827':'#fff'; ctx.fill();
        ctx.strokeStyle=dk?'#f3f4f6':'#111827'; ctx.lineWidth=tett?1.25:1.75; ctx.stroke();
      }});
      ctx.font='11px Inter, system-ui, sans-serif';
      ctx.fillStyle=dk?'#6b7280':'#9ca3af'; ctx.textAlign='center';
      [0,Math.floor(n/3),Math.floor(2*n/3),n-1].forEach(function(i){{var d=da[i].slice(5);ctx.textAlign=i===0?'left':i===n-1?'right':'center';ctx.fillText(d.slice(3,5)+'{T["datoskille"]}'+d.slice(0,2),sx(i),CH-8);}});
    }}
    document.querySelectorAll('.kp-btn').forEach(function(btn){{
      btn.addEventListener('click',function(){{
        document.querySelectorAll('.kp-btn').forEach(function(b){{b.classList.remove('kp-aktiv');}});
        btn.classList.add('kp-aktiv'); tegn(btn.dataset.p);
      }});
    }});
    if(ALLE.length>0) tegn('1ar');
    // Tekstbredden måles, så grafen tegnes én gang til når Inter er lastet.
    if(UTB.length&&document.fonts&&document.fonts.status!=='loaded') document.fonts.ready.then(function(){{
      var b=document.querySelector('.kp-btn.kp-aktiv'); if(b) tegn(b.dataset.p);
    }});
  }})();
  </script>
</div>"""


def _nokkeltall_tabell(a, o=None):
    """Seksjonen «Nøkkeltall»: tallene fra denne kjøringen i én tabell."""
    o = o or NB
    valuta, frekvens = a.get("valuta") or "NOK", a.get("frekvens") or "—"
    yield_, snitt5 = a.get("utbytte_yield") or 0, a.get("snitt_yield_5ar") or 0
    payout, mrd = a.get("payout_ratio") or 0, a.get("markedsverdi_mrd") or 0
    pe, vekst = a.get("pe_ratio") or 0, vekst_5ar_vist(a)
    hoy52, lav52 = a.get("52u_hoy") or 0, a.get("52u_lav") or 0
    # Rytmen før pausen står her og i FAQ-svaret om frekvens. En aksje uten et
    # eneste utbytte har ingen frekvens (tallkontrollen 30.11.2026).
    if uten_utbyttebevis(a):
        frekvens_rad = "—"
    elif utdelinger_paa_pause(a) and frekvens != "—":
        frekvens_rad = o("{frekvens} før pausen", frekvens=o.frekvens(frekvens))
    else:
        frekvens_rad = o.frekvens(frekvens)
    rader = [
        (o("Sektor"), o.sektor(a.get("sektor") or "—")),
        (o("Frekvens"), frekvens_rad),
        (o("Utbytte per aksje"), o.belop(a.get("utbytte_per_aksje") or 0, valuta)),
        (o("Direkteavkastning"), o.pst(yield_, 2) if yield_ else "—"),
        (o("{snitt} yield", snitt=o.snitt(a)), o.pst(snitt5, 2) if snitt5 else "—"),
        (o("År med utbytte"), a.get("ar_med_utbytte") or 0),
    ]
    if pe and pe > 0:
        rader.append(("P/E", o.nf(pe, 1)))
    if payout > 0:
        rader.append((o("Payout ratio"), o.pst(payout, 0)))
    # 0 betyr «kunne ikke beregnes», som i appen. Med `is not None` sto
    # «+0,0 % p.a.» på sider for selskaper uten et eneste utbytte på fem år.
    if vekst:
        rader.append((o("Utbyttevekst 5 år"), o("{vekst} p.a.", vekst=("+" if vekst >= 0 else "") + o.pst(vekst, 1))))
    if mrd > 0:
        rader.append((o("Markedsverdi"), o("{mrd} mrd NOK", mrd=o.tusen(mrd, 1))))
    if hoy52 > 0 and lav52 > 0:
        rader.append((o("52-ukers kurs"), o.spenn(lav52, hoy52, valuta)))
    return (
        f'<h2>{o("Nøkkeltall")}</h2>'
        '<div class="tett-ramme"><table class="data-tabell">'
        f'<thead><tr><th>{o("Nøkkeltall")}</th><th>{o("Verdi")}</th></tr></thead>'
        "<tbody>" + "".join(f"<tr><td>{n}</td><td>{v}</td></tr>" for n, v in rader)
        + "</tbody></table></div>"
    )


def _historikk_seksjon(a, today, o=None):
    """«Historiske utbytter»: diagrammet og tabellen, nyeste år først."""
    o = o or NB
    hist, valuta = a.get("historiske_utbytter") or [], a.get("valuta") or "NOK"
    if not hist:
        return ""
    # Inneværende år er ikke ferdig. Uten merking sto «2026 — 3,75 NOK» rett
    # under stat-kortet «Utbytte/aksje 7,50 NOK» og så ut som en motsigelse:
    # kortet viser annualisert rate, tabellraden viser det som er utbetalt så
    # langt i år. Begge er riktige, men de måler ikke det samme.
    iaar = int(str(today)[:4]) if str(today or "")[:4].isdigit() else None
    rader = ""
    for h in sorted(hist, key=lambda x: x["ar"], reverse=True):
        ar = str(h["ar"])
        if iaar and h["ar"] == iaar:
            ar += f' <span class="hist-paagaar">{o("hittil i år")}</span>'
        rader += f"""
        <tr>
          <td>{ar}</td>
          <td>{o.belop(h["utbytte"], valuta)}</td>
          <td>{o.pst(h["yield"], 2) if h.get("yield") is not None else "—"}</td>
        </tr>"""
    return (
        f'<h2>{o("Historiske utbytter")}</h2>'
        + _generer_hist_chart(hist, valuta, o.kode)
        + '<div class="tett-ramme"><table class="data-tabell tall-kolonner">'
        f'<thead><tr><th>{o("År")}</th><th>{o("Utbytte")}</th><th>{o("Yield")}</th></tr></thead>'
        f"<tbody>{rader}</tbody>"
        "</table></div>"
    )


def aksjeside_innhold(a, today, relaterte=None, sektor_snitt=None, rapporter=None, o=None):
    """(alt mellom <main> og </main>, FAQPage-skjemaet) på aksjesiden.

    Den norske og den engelske siden bygges her, med ordene i `o` (Sprak), så de
    har de samme seksjonene i den samme rekkefølgen (eieren 26.12.2026).
    """
    import html as _html
    o = o or NB
    ticker, navn = a["ticker"], o.navn(a)
    valuta, frekvens = a.get("valuta") or "NOK", a.get("frekvens") or "—"
    # Betaler selskapet oftere enn årlig, er «Utbytte/aksje» en annualisert
    # rate — ikke det som er utbetalt hittil. Uten dette leste kortet som om
    # det motsa historikktabellen rett under.
    # Er årsraten et delår, er både Yield og Utbytte/aksje for lave. Merk
    # begge — det er de to tallene forbeholdet gjelder.
    # Motbevist av børsmeldingen betyr at tallet ikke er usikkert. Å merke
    # det likevel ville motsagt den nøytrale boksen lenger nede på siden.
    delaar = yield_er_delaar(a) and not delaar_motbevist(a)
    delaar_note = f' <span class="kcard-note">{o("usikker")}</span>' if delaar else ""
    # De to siste er gjensidig utelukkende: noten er tom når varselet gjelder.
    bokser = (lag_utdatert_boks(a, o) + lag_hendelse_boks(a, o) + lag_delaar_varsel(a, _nf, o)
              + lag_ekstraordinaer_note(a, _nf, o))
    betalt_boks = lag_betalt_boks(a, _nf, o) + lag_kapital_note(a, _nf, o)
    # «annualisert» påstår at tallet dekker et helt år. Er det et delår, er
    # nettopp den påstanden gal, så merket erstatter den framfor å stå ved
    # siden av — «annualisert usikker» sa to ting som ikke kan være sanne
    # samtidig.
    # Når årsraten er det som faktisk er betalt (se BETALT_MIN_AVVIK), er
    # «annualisert» feil ord: ingenting er ganget opp.
    # Med et engangsutbytte trukket fra står det, så tallet ikke ser ut til å
    # motsi «betalt siste 12 mnd» i tabellen lenger ned (FRO, WAWI).
    merke = arsrate_merke(a, o) or (
        "" if delaar or frekvens not in ("Kvartalsvis", "Halvårlig", "Månedlig") else o("annualisert"))
    upa_merknad = f' <span class="kcard-note">{merke}</span>' if merke else ""
    # «Kvartalsvis utbytte» i undertittelen sa at utbyttet går, på sider der
    # utdelingene er på pause (ARCH, BNOR, HSPG, ENH, 02.12.2026).
    # «Uregelmessig utbytte» sto på seks aksjer som aldri har betalt utbytte,
    # fordi etiketten er standardverdien når utbytteserien er tom
    # (tallkontrollen 30.11.2026).
    if uten_utbyttebevis(a):
        frekvens_sub = o("ingen registrert utbytte")
    elif utdelinger_paa_pause(a):
        frekvens_sub = o("utdelinger på pause")
    else:
        frekvens_sub = o("{frekvens} utbytte", frekvens=o.frekvens(frekvens))
    # Undertittelen sa «Oslo Børs» også om de 14 aksjene på Euronext Growth
    # (vedlikehold 2026-10-24). Markedet avgjør blant annet ASK.
    sub = f'{navn} ({ticker}) · {o.sektor(a.get("sektor") or "—")} · {frekvens_sub} · {_html.escape(a.get("bors") or "Oslo Børs")}'
    rapport_boks, rapport_url = o.rapport(a, rapporter)

    # Het tidligere «AI-oppsummering» og viste frosset prosa med tall støpt inn.
    # Teksten bygges nå fra levende tall ved hver kjøring. Den norske leses fra
    # aksjer.json når den finnes, siden appen viser den samme.
    hist_tekst = (a.get("utbyttehistorikk_tekst") if o.kode == "nb" else "") or _lag_utbyttehistorikk_tekst(
        a, int(str(today)[:4]) if str(today)[:4].isdigit() else None, o)
    hist_kort = (
        f'<div class="ai-oppsummering">'
        f'<h2>{o("Utbyttehistorikken kort fortalt")}</h2>'
        f'<p>{hist_tekst}</p>'
        f'</div>'
    ) if hist_tekst else ""

    # Overskriften må matche innholdet. Seksjonen inneholder datoer bare når
    # selskapet faktisk har annonsert dem — for 120 av 163 aksjer sto det
    # «Utbyttedatoer» over en ren yield-sammenligning uten en eneste dato.
    analyse_tekst = _lag_analyse_tekst(a, sektor_snitt, o)
    analyse_tittel = (o("Utbyttedatoer") if (a.get("ex_dato") or a.get("betaling_dato"))
                      else o("Yield mot sektoren"))
    analyse = (f'<div class="analyse"><h2>{analyse_tittel}</h2><p>{analyse_tekst}</p></div>'
               if analyse_tekst else "")
    # Alle aksjesider lenker til kalenderen med søkeordet som lenketekst.
    analyse += (
        '<p class="kalender-lenke">'
        + o('Alle ex-datoene på Oslo Børs står samlet i <a href="/utbyttekalender/">utbyttekalender {aar}</a>.',
            aar=o.kalenderaar())
        + (o(' Du kan også <a href="/utbyttekalender/#abonner">få dem i din egen kalender</a>.')
           if _har_kommende_ex(a, datetime.date.today()) else "") + '</p>'
    )

    # Betingede seksjoner vises bare der de har noe å si, slik at sidene får
    # ulik form og ikke bare ulike tall i samme fjorten bokser.
    faq_html, faq_jsonld = _lag_faq_seksjon(a, str(today)[:10], o)

    relaterte_html = ""
    if relaterte:
        kort = []
        for r in relaterte:
            href, attr, r_navn = o.lenke(r)
            kort.append(f'<a href="{href}"{attr} class="rel-kort">'
                        f'<span class="rel-ticker">{r["ticker"]}</span>'
                        f'<span class="rel-navn">{r_navn}</span>'
                        f'<span class="rel-yield">{o.pst(r.get("utbytte_yield") or 0, 1)}</span>'
                        f'</a>')
        relaterte_html = (
            f'<div class="relaterte"><h2>{o("Andre {sektor}-aksjer med utbytte", sektor=o.sektor(a.get("sektor") or "—").lower())}</h2>'
            f'<div class="rel-grid">{chr(10).join(kort)}</div></div>'
        )

    innhold = f"""  {o.brodsmule(a)}

  <h1 class="side-h1">{o.h1(a, today)}</h1>
  <p class="sub">{sub}</p>
  {o.ingress(a, today)}

  {_lag_kurshode(a, valuta, upa_merknad, delaar_note, today=today, o=o)}
  {lag_kursvarsel(a)}

  {o.faner(a, rapport_url)}

  <!-- ── OVERSIKT ── -->
  <!-- Tallene først, så grafen, så teksten (STYLE.md, tiltak 3). Kurshodet
       over fanene erstatter de ni nøkkelkortene. -->
  <section id="oversikt" class="les">

  {kursgraf_html(ticker, a.get("kurs_historikk") or [], valuta, o.kode, a.get("utbetalinger"))}

  {_lag_korttall(a, valuta, o)}

  {bokser}

  {betalt_boks}

  {o.om_selskapet(a)}

  {rapport_boks}

  {_lag_investor_badges(a, o)}

  {hist_kort}

  </section>

  <!-- ── UTBYTTE ── -->
  <section id="utbytte" class="les">

  {analyse}

  {_historikk_seksjon(a, today, o)}

  {_lag_utbytterekken(a, o)}

  {_lag_utbetalingsaar(a, o)}

  {_lag_investor_vurdering(a, sektor_snitt or {}, o)}

  {_lag_nedtur_test(a, o)}

  {_lag_risikofaktorer(a, o)}

  {_lag_kontoer_seksjon(a, o)}{o.skatt_utenfor_norge(a)}

  </section>

  <!-- ── NØKKELTALL ── -->
  <section id="nokkeltall">

  {_nokkeltall_tabell(a, o)}

  </section>

  <!-- ── FAQ ── -->
  <section id="faq">
  {faq_html}
  </section>

  {lag_les_mer(a, o)}

  {relaterte_html}

  <div class="mini-nav">
    {o.mininav(a)}
  </div>

  <div class="cta">
    <p style="margin-bottom:0.75rem;">{o("Se alle norske utbytteaksjer, bygg portefølje og spor ex-datoer")}</p>
    <a href="https://exday.no/app/?aksje={ticker}">{o("Åpne {ticker} i exday.no →", ticker=ticker)}</a>
  </div>

{o.sist_oppdatert(a)}"""
    return innhold, faq_jsonld


def lag_les_mer(a, o=None):
    """«Les mer»: artiklene som svarer på noe akkurat denne siden viser.

    Sto bare på den engelske siden fra 22.12.2026. Ex-datoen gjelder alle, og
    resten kommer bare når den passer, så listen er ikke lik på alle sidene.
    """
    o = o or NB
    valg = [("/artikler/hva-er-ex-dato/", o("Hva ex-datoen er, og siste dag å kjøpe"))]
    if (a.get("payout_ratio") or 0) >= 100 and not utdelinger_paa_pause(a):
        valg.append(("/artikler/hva-er-payout-ratio/", o("Hva en payout ratio over 100 % betyr")))
    if a.get("sektor") == "Finans" and "sparebank" in (a.get("navn") or "").lower():
        valg.append(("/artikler/sparebanker-oslo-bors/", o("Slik virker egenkapitalbevis i norske sparebanker")))
    if a.get("sektor") == "Shipping":
        valg.append(("/artikler/norske-shippingaksjer/", o("Hvorfor utbyttet fra rederiene svinger så mye")))
    if "growth" in (a.get("bors") or "").lower():
        valg.append(("/artikler/euronext-growth-ask/", o("Euronext Growth og aksjesparekontoen fra 2027")))
    li = "".join(f'<li><a href="{url}" class="inline-flex items-center min-h-11 py-1.5">{tekst}</a></li>'
                 for slug, tekst in valg if (url := o.artikkel(slug)))
    return f'<section id="les-mer" class="les"><h2>{o("Les mer")}</h2><ul>{li}</ul></section>' if li else ""


def _om_selskapet_html(a):
    """«Om selskapet» viste bare `beskrivelse_fakta or beskrivelse`. 153 av 160
    aksjer har et faktasammendrag fra Yahoo, så den redaksjonelle teksten
    tapte alltid or-uttrykket og sto usynlig.

    Siden 2026-10-07 vises Yahoos faktaavsnitt bare når selskapet mangler en
    egen tekst. Alle 154 har nå en kontrollert tekst på 180–280 ord, og
    avsnittet under den var det eneste på siden som ikke var vårt eget:
    oversatt Yahoo-tekst, det «Low value content» handler om. Selskapstekst-
    agenten fant i tillegg rundt 40 av dem utdaterte eller feil (Gjensidige
    med virksomhet i Baltikum, Europris som datterselskap av en tidligere
    eier) rett under en tekst som sa det riktige.

    Uten faktasammendrag falt teksten tilbake til hele `beskrivelse`, som
    *begynner* med innledningen — så KMAR, DOF, JAREN og BINT viste den samme
    teksten to ganger (2026-10-06). Hele beskrivelsen brukes nå bare når det
    ikke finnes noen innledning å vise; avsnitt 2–3 står uansett lenger ned.
    """
    besk = a.get("beskrivelse_fakta") or a.get("beskrivelse") or ""
    intro = (a.get("beskrivelse_intro") or "").strip()
    avsnitt = ""
    if intro:
        # Selskapsteksten kan ha flere avsnitt, skilt med blank linje.
        avsnitt = "".join(f"<p>{d.strip()}</p>" for d in re.split(r"\n\s*\n", intro) if d.strip())
    elif besk:
        avsnitt = f'<p class="desc-fakta">{besk}</p>'
    return f'<div class="desc"><h2>Om selskapet</h2>{avsnitt}</div>' if avsnitt else ""


def _aksje_side_html(a, today, relaterte=None, sektor_snitt=None, rapporter=None):
    import delingsbilder
    bilde_meta, bilde_url = delingsbilder.bilde_meta(a)
    ticker, navn, sektor = a["ticker"], a["navn"], a.get("sektor") or "—"
    besk = a.get("beskrivelse_fakta") or a.get("beskrivelse") or ""
    intro = (a.get("beskrivelse_intro") or "").strip()

    sidetittel = lag_aksje_tittel(a, today)
    meta_desc = lag_aksje_meta(a, today)
    innhold, faq_jsonld = aksjeside_innhold(a, today, relaterte, sektor_snitt, rapporter)
    # Tomme skall holdes ute av søkeindeksen, men blir liggende for
    # direktebesøk og for appen. «follow» slik at lenkene herfra fortsatt
    # teller — det er innholdet som er tynt, ikke lenkene.
    robots_meta = (
        '\n  <meta name="robots" content="noindex,follow"/>'
        if uten_utbyttebevis(a) else ""
    )

    # Brødsmulen og BreadcrumbList bygges av samme sti (se brodsmule()).
    ld_graph = [
        brodsmule(sti_aksje(sektor, ticker))[1],
        {
            "@type": "FinancialProduct",
            "name": f"{navn} ({ticker})",
            # Vår egen tekst først, av samme grunn som i «Om selskapet».
            "description": (" ".join(intro.split()) or besk or meta_desc)[:500],
            "url": f"https://exday.no/aksjer/{ticker}/",
            "provider": {"@type": "Organization", "name": "exday.no", "url": "https://exday.no/"},
        },
    ]
    json_ld = json.dumps({"@context": "https://schema.org", "@graph": ld_graph}, ensure_ascii=False, indent=2)

    return f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
{ADSENSE_HEAD}
  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>{sidetittel}</title>
  <meta name="description" content="{meta_desc}"/>{robots_meta}
  <link rel="canonical" href="https://exday.no/aksjer/{ticker}/"/>{engelsk_hreflang(f"/aksjer/{ticker}/", f"/en/stocks/{ticker}/") if har_engelsk_side(a) else ""}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{sidetittel}"/>
  <meta property="og:description" content="{meta_desc}"/>
  <meta property="og:url" content="https://exday.no/aksjer/{ticker}/"/>
  <meta property="og:type" content="website"/>
  {bilde_meta}
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{sidetittel}"/>
  <meta name="twitter:description" content="{meta_desc}"/>
  <meta name="twitter:image" content="{bilde_url}"/>
  <script type="application/ld+json">{json_ld}</script>
  {faq_jsonld}
  <link rel="preload" href="/assets/fonts/inter-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin/>
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <script>
    (function(){{
      var t = localStorage.getItem('tema');
      if (t !== 'light') {{
        document.documentElement.classList.add('dark');
      }}
    }})();
  </script>
  <style>
{AKSJE_SIDE_CSS}
  </style>
</head>
<body>

{_site_nav_html(f"/aksjer/{ticker}/")}

<div class="wrap">
<main>

{innhold}
</main>
{STANDARD_FOOTER}
</div>

<button class="til-toppen" id="til-toppen" aria-label="Til toppen">
  <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 15l7-7 7 7"/></svg>
</button>

{AKSJE_SIDE_SKRIPT}

</body>
</html>"""


def velg_relaterte(a, sektor_aksjer, maks=4):
    """Inntil `maks` aksjer fra samme sektor, høyest yield først, uten aksjen selv."""
    return [
        r for r in sorted(sektor_aksjer, key=lambda x: x.get("utbytte_yield", 0), reverse=True)
        if r["ticker"] != a["ticker"] and (r.get("utbytte_yield") or 0) > 0
        # BlueNord sto med 28,5 % under «Andre energi-aksjer» på Vår Energi-siden,
        # etter at det var vedtatt at den fusjoneres inn i Vår Energi og ikke
        # betaler mer utbytte (tallkontroll 2026-10-26).
        and not hendelse_uten_mal(r)
        # Akastor sto øverst med 45,1 % på 19 sider selv om den er tatt ut av
        # rangeringene (salgsproveny, 686167; tallkontroll 2026-12-07).
        and i_rangering(r)
    ][:maks]


# Ordene på /aksjer/. engelsk.OVERSIKT_EN har de samme nøklene, så de to sidene
# får de samme delene i samme rekkefølge fra oversikt_innhold() (26.12.2026).
OVERSIKT_NB = {
    "tabell": lambda: TETT_NB,
    "h1": "Norske utbytteaksjer",
    "ingress": ("Komplett oversikt over alle utbyttebetalere på Oslo Børs. Yield, ex-datoer, historikk og analyser. "
                "Oppdateres daglig på børsdager."),
    "ruter": ("Aksjer", "Med utbytte", "Snitt-yield", "Sektorer"), "ruter_navn": "Oversikten i tall",
    "snarveier": "Topplister og sektorer", "sektorer": "Sektorer",
    # (adresse, navn i snarveien, tittel på kortet, beskrivelse)
    "lister": (
        ("/aksjer/hoyest-utbytte/", "Høyest utbytte", "Høyest utbytte", "Aksjene med høyest direkteavkastning"),
        ("/aksjer/utbyttevekst/", "Utbyttevekst", "Sterkest utbyttevekst", "Selskaper som hever utbyttet hvert år"),
        ("/aksjer/konsistente-utbytteaksjer/", "Mest konsistente", "Mest konsistente",
         "Lengst sammenhengende utbyttehistorikk"),
        ("/aksjer/lavest-payout/", "Lavest payout", "Lavest payout", "Bærekraftig utbytte med stor margin"),
    ),
    "alle": lambda n: f"Alle {n} aksjer", "sortert": "Sortert etter yield", "alle_navn": "Alle aksjene",
    "topplister": "Topplister", "se_alle": "Se alle →",
    "hoyest": "Høyest direkteavkastning akkurat nå",
    "kalkulator": ("Beregn fremtidig utbytte",
                   "Hvor mye trenger du for å leve av utbytte? Bruk vår utbyttekalkulator for å regne ut.",
                   "/utbyttekalkulator/", "Åpne kalkulator →"),
    "stabile": "Konsistente utbyttebetalere", "hyppige": "Månedlig og kvartalsvis utbytte",
    "utforsk": "Utforsk etter sektor", "alle_sektorer": ("/aksjer/sektor/", "Alle sektorer →"),
    "pst": lambda x, d: _pst(x, d),
    "navn": lambda a: a["navn"],
    "frekvens": lambda a: a.get("frekvens") or "",
    "rekke": lambda n: f"{n} år på rad",
    "antall": lambda n: f"{n} aksjer",
    "merke": lambda a: rangering_merke(a),
    "oppdatert": lambda: sist_oppdatert_html(),
}

_TOPP_IKONER = (
    "M12 3c-4.4 0-8 1.6-8 3.5v11C4 19.4 7.6 21 12 21s8-1.6 8-3.5v-11C20 4.6 16.4 3 12 3zM4 6.5c0 1.9 3.6 3.5 8 3.5s8-1.6 8-3.5M4 12c0 1.9 3.6 3.5 8 3.5s8-1.6 8-3.5",
    "M3 17l6-6 4 4 8-8M21 7v5M21 7h-5",
    "M12 2.5l8 3v6c0 5-3.4 9.2-8 10.5-4.6-1.3-8-5.5-8-10.5v-6l8-3zM9 12l2 2 4-4",
    "M12 3.5v17.5M8 21h8M4 8h16M4 8l-2.5 5.5h5L4 8zM20 8l-2.5 5.5h5L20 8z",
)


def oversikt_utvalg(aksjer, n=6):
    """Aksjene på kortene og sektorene i rutenettet på oversikten.

    Rangeringene tar ikke med aksjer under oppkjøp, fusjon eller avvikling (se
    i_rangering()). Yield over 25 % er holdt utenfor «høyest».
    """
    rangerbare = [a for a in aksjer if (a.get("utbytte_yield") or 0) > 0 and i_rangering(a)]

    def yld(a):
        return a.get("utbytte_yield") or 0

    sektorer = {}
    for a in aksjer:
        sektorer.setdefault(a.get("sektor") or "Annet", []).append(a)
    return {
        "hoyest": sorted((a for a in rangerbare if yld(a) < 25), key=yld, reverse=True)[:n],
        "stabile": sorted(rangerbare, key=lambda a: (_stabile_ar(a), yld(a)), reverse=True)[:n],
        "hyppige": sorted((a for a in rangerbare if a.get("frekvens") in ("Månedlig", "Kvartalsvis")),
                          key=yld, reverse=True)[:n],
        "sektorer": sektorer,
        "topp_sektorer": sorted(sektorer.items(), key=lambda x: -len(x[1]))[:8],
    }


def oversikt_innhold(aksjer, i_dag, kurs, priser, brod_html, o):
    """Innholdet i <main> på /aksjer/ og /en/stocks/. `o` er OVERSIKT_NB eller
    engelsk.OVERSIKT_EN. Kortene under listen har hele katalogen som grunnlag."""
    tett = o["tabell"]()
    utvalg = oversikt_utvalg(aksjer)

    def kort(a):
        href, attr, _navn = tett["lenke"](a)
        navn = o["navn"](a)
        if len(navn) > 28:
            navn = navn[:26] + "…"
        sektor = tett["sektor"](a["sektor"])[1] if a.get("sektor") else ""
        # Kortet står under «Konsistente utbyttebetalere», så tallet er rekken.
        rekke = utbytterekke(a)
        ar = rekke["rad"] if rekke else 0
        return f"""
      <a href="{href}"{attr} class="ak-kort">
        <div class="ak-kort-topp">
          <span class="ak-kort-tk">{a["ticker"]}</span>
          <span class="ak-kort-yield">{o["pst"](a.get("utbytte_yield") or 0, 2)}</span>
        </div>
        <div class="ak-kort-navn">{navn}</div>
        <div class="ak-kort-meta">{sektor} · {o["frekvens"](a)}{f' · {o["rekke"](ar)}' if ar > 0 else ''}</div>
      </a>"""

    def rutenett(navn):
        return "".join(kort(a) for a in utvalg[navn])

    def sektorkort(s, stk):
        href, navn = tett["sektor"](s)
        return f"""<a href="{href}" class="sek-kort">
          {_sektor_ikon(s)}
          <span class="sek-info"><span class="sek-navn">{navn}</span><span class="sek-antall">{o["antall"](len(stk))}</span></span>
        </a>"""

    # Alle aksjene, sortert etter yield, de uten utbytte sist.
    tabell = tett_tabell([
        tett_rad(a, i_dag, (kurs or {}).get(a["ticker"]), priser, sektor=True, merke=o["merke"](a), ordbok=tett)
        for a in sorted(aksjer, key=lambda x: (-(x.get("utbytte_yield") or 0), x["ticker"]))
        if _TICKER_RE.match(a.get("ticker") or "")], o["alle_navn"], sektor=True, ordbok=tett)
    r = o["ruter"]
    ruter = tallruter_html([
        (r[0], str(antall_i_katalog(aksjer))),
        (r[1], str(sum(1 for a in aksjer if (a.get("utbytte_yield") or 0) > 0))),
        (r[2], o["pst"](sektor_snitt_yield(aksjer), 1)),
        (r[3], str(len(utvalg["sektorer"]))),
    ], o["ruter_navn"])
    snarveier = "\n".join(f'    <a href="{url}">{navn}</a>' for url, navn, _t, _b in o["lister"])
    toppkort = "".join(f"""
      <a href="{url}" class="topp-kort">
        <div class="topp-ikon topp-ikon-{i}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ikon}"/></svg></div>
        <div>
          <div class="topp-tittel">{tittel}</div>
          <div class="topp-beskr">{beskr}</div>
        </div>
      </a>""" for i, ((url, _n, tittel, beskr), ikon) in enumerate(zip(o["lister"], _TOPP_IKONER), 1))
    k_tittel, k_tekst, k_url, k_knapp = o["kalkulator"]
    alle_url, alle_navn = o["alle_sektorer"]
    return f"""  {brod_html}

  <!-- HERO -->
  <section class="hero">
    <h1 class="side-h1">{o["h1"]}</h1>
    <p>{o["ingress"]}</p>
    {ruter}
  </section>

  <!-- Listen er 7 000 px høy, så veien videre står over den også. -->
  <nav class="snarveier" aria-label="{o["snarveier"]}">
{snarveier}
    <a href="#sektorer">{o["sektorer"]}</a>
  </nav>

  <!-- ALLE AKSJER -->
  <section class="seksjon" aria-labelledby="alle-tittel">
    <div class="seksjon-tittel">
      <h2 id="alle-tittel">{o["alle"](antall_i_katalog(aksjer))}</h2>
      <span class="filter-info">{o["sortert"]}</span>
    </div>
{tabell}
    {tett["kilde"]}
  </section>

  <!-- TOPPLISTER -->
  <section class="seksjon">
    <div class="seksjon-tittel"><h2>{o["topplister"]}</h2></div>
    <div class="topplister">{toppkort}
    </div>
  </section>

  <!-- HØYEST YIELD -->
  <section class="seksjon">
    <div class="seksjon-tittel">
      <h2>{o["hoyest"]}</h2>
      <a href="{o["lister"][0][0]}" class="se-alle">{o["se_alle"]}</a>
    </div>
    <div class="ak-grid">{rutenett("hoyest")}</div>
  </section>

  <!-- KALKULATOR -->
  <div class="verktoy-bar">
    <div>
      <h3>{k_tittel}</h3>
      <p>{k_tekst}</p>
    </div>
    <a href="{k_url}">{k_knapp}</a>
  </div>

  <!-- STABILE -->
  <section class="seksjon">
    <div class="seksjon-tittel">
      <h2>{o["stabile"]}</h2>
      <a href="{o["lister"][2][0]}" class="se-alle">{o["se_alle"]}</a>
    </div>
    <div class="ak-grid">{rutenett("stabile")}</div>
  </section>

  <!-- HYPPIGE -->
  <section class="seksjon">
    <div class="seksjon-tittel">
      <h2>{o["hyppige"]}</h2>
    </div>
    <div class="ak-grid">{rutenett("hyppige")}</div>
  </section>

  <!-- SEKTORER -->
  <section class="seksjon" id="sektorer">
    <div class="seksjon-tittel">
      <h2>{o["utforsk"]}</h2>
      <a href="{alle_url}" class="se-alle">{alle_navn}</a>
    </div>
    <div class="sek-grid">{"".join(sektorkort(s, stk) for s, stk in utvalg["topp_sektorer"])}</div>
  </section>

{o["oppdatert"]()}"""


# Stilen til /aksjer/ og /en/stocks/.
OVERSIKT_CSS = """    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Inter", system-ui, -apple-system, 'Segoe UI', sans-serif; background: #f9fafb; color: #111827; line-height: 1.6; }
    a { color: #2f7352; text-decoration: none; }
    a:hover { text-decoration: underline; }
    .wrap { max-width: 1100px; margin: 0 auto; padding: 1rem 1rem 2rem; }
    .hero {
      background: #1c2631;
      border: 1px solid #2a3542;
      color: #fff;
      border-radius: 1rem;
      padding: 2rem 1.5rem;
      margin-bottom: 1rem;
    }
    .hero h1 { margin-bottom: 0.5rem; }
    .hero p { color: rgba(255,255,255,0.85); font-size: 1.05rem; max-width: 36rem; }
    .hero .tallruter { margin: 1.5rem 0 0; }
    @media (max-width: 540px) {
      .hero { padding: 1.5rem 1.1rem; }
      .hero p { font-size: 0.95rem; }
    }
    .seksjon { margin: 2.5rem 0; }
    .snarveier + .seksjon { margin-top: 0; }
    .seksjon-tittel { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 1rem; }
    .seksjon-tittel h2 { font-size: 1.25rem; font-weight: 700; color: #111827; }
    .seksjon-tittel .se-alle { font-size: 0.85rem; color: #2f7352; font-weight: 600; display: inline-flex; align-items: center; min-height: 44px; }
    .ak-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 0.75rem; }
    .ak-kort {
      display: block;
      background: #fff;
      border: 1px solid #e5e7eb;
      border-radius: 0.75rem;
      padding: 1rem;
      transition: all 0.15s;
      text-decoration: none !important;
      color: inherit;
    }
    .ak-kort:hover { border-color: #3f8a63; box-shadow: 0 4px 12px rgba(63,138,99,0.1); transform: translateY(-1px); }
    .ak-kort-topp { display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.4rem; }
    .ak-kort-tk { font-size: 0.95rem; font-weight: 600; color: #111827; }
    .ak-kort-yield { font-size: 0.95rem; font-weight: 600; color: #111827; font-variant-numeric: tabular-nums; }
    .ak-kort-navn { font-size: 0.85rem; font-weight: 500; color: #374151; line-height: 1.3; margin-bottom: 0.3rem; }
    .ak-kort-meta { font-size: 0.7rem; color: #6b7280; }
    .topplister { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.75rem; }
    .topp-kort {
      display: flex; align-items: center; gap: 0.85rem;
      background: #fff; border: 1px solid #e5e7eb; border-radius: 0.75rem;
      padding: 1rem; text-decoration: none !important; color: inherit;
      transition: all 0.15s;
    }
    .topp-kort:hover { border-color: #3f8a63; box-shadow: 0 4px 12px rgba(63,138,99,0.1); }
    .topp-ikon {
      width: 44px; height: 44px;
      border-radius: 0.6rem;
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
    }
    /* SVG, ikke emoji — arver fargen fra .topp-ikon-N under. */
    .topp-ikon svg { width: 22px; height: 22px; }
    .topp-ikon-1, .topp-ikon-2, .topp-ikon-3, .topp-ikon-4 { background: #f3f4f6; color: #4b5563; }
    .dark .topp-ikon-1, .dark .topp-ikon-2, .dark .topp-ikon-3, .dark .topp-ikon-4 { background: #273241; color: #d1d5db; }
    .topp-tittel { font-weight: 600; font-size: 0.95rem; color: #111827; margin-bottom: 0.15rem; }
    .topp-beskr { font-size: 0.75rem; color: #6b7280; }
    .sek-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 0.5rem; }
    .sek-kort {
      display: flex; align-items: center; gap: 0.6rem;
      background: #fff; border: 1px solid #e5e7eb; border-radius: 0.6rem;
      padding: 0.65rem 0.85rem; text-decoration: none !important; color: inherit;
      transition: all 0.15s;
    }
    .sek-kort:hover { border-color: #3f8a63; }
    /* SVG, ikke emoji — font-size gjør ingenting her. Grønnfargen er
       merkevarens; currentColor ville gitt tekstfarge og blitt for tung. */
    .sek-ikon { width: 1.35rem; height: 1.35rem; flex-shrink: 0; color: #2f7352; }
    .dark .sek-ikon { color: #6fa98a; }
    .sek-info { display: flex; flex-direction: column; min-width: 0; }
    .sek-navn { font-weight: 600; font-size: 0.85rem; color: #111827; }
    .sek-antall { font-size: 0.7rem; color: #6b7280; }
    .dark .ak-kort-meta, .dark .sek-antall, .dark .topp-beskr { color: #9ca3af; }
    .seksjon-tittel .filter-info { font-size: 0.78rem; color: #6b7280; }
    .dark .seksjon-tittel .filter-info { color: #9ca3af; }
    .verktoy-bar {
      background: #fff;
      border: 1px solid #e5e7eb;
      border-radius: 1rem;
      padding: 1.5rem;
      margin: 2rem 0;
      display: grid;
      grid-template-columns: 1fr auto;
      align-items: center;
      gap: 1rem;
    }
    .verktoy-bar h3 { font-size: 1.1rem; font-weight: 700; color: #111827; margin-bottom: 0.25rem; }
    .verktoy-bar p { font-size: 0.88rem; color: #4b5563; }
    .verktoy-bar a {
      background: #275f45; color: #fff !important; padding: 0.6rem 1.25rem;
      border-radius: 0.5rem; font-weight: 600; text-decoration: none !important;
      white-space: nowrap; box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    }
    @media (max-width: 540px) {
      .verktoy-bar { grid-template-columns: 1fr; text-align: center; }
    }
    .updated { font-size: 0.78rem; color: #6b7280; text-align: right; margin-top: 1rem; }
    .dark .updated { color: #9ca3af; }
    /* Mørk modus */
    .dark body { background: #030712; color: #f3f4f6; }
    .dark a { color: #6fa98a; }
    .dark .seksjon-tittel h2 { color: #f3f4f6; }
    .dark .seksjon-tittel .se-alle { color: #6fa98a; }
    .dark .ak-kort, .dark .topp-kort, .dark .sek-kort { background: #111827; border-color: #1f2937; }
    .dark .ak-kort:hover, .dark .topp-kort:hover, .dark .sek-kort:hover { border-color: #3f8a63; }
    .dark .ak-kort-tk { color: #f3f4f6; }
    .dark .ak-kort-navn { color: #d1d5db; }
    .dark .ak-kort-yield { color: #f3f4f6; }
    .dark .topp-tittel, .dark .sek-navn { color: #f3f4f6; }
    .dark .verktoy-bar { background: #111827; border-color: #1f2937; }
    .dark .verktoy-bar h3 { color: #f3f4f6; }
    .dark .verktoy-bar p { color: #d1d5db; }
    .dark .verktoy-bar a { background: #2f7352; color: #fff !important; }
"""


def generer_aksjesider(aksjer, root_dir):
    """Genererer én HTML-side per aksje under aksjer/TICKER/index.html."""
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    aksjer_dir = os.path.join(root_dir, "aksjer")
    os.makedirs(aksjer_dir, exist_ok=True)

    # Bygg sektor-indeks for relaterte aksjer og sektorsnitt
    sektor_map  = {}
    for a in aksjer:
        s = a.get("sektor") or "Annet"
        sektor_map.setdefault(s, []).append(a)
    sektor_snitt = sektorsnitt_per_sektor(sektor_map)
    import kvartalsrapport as kr
    rapporter = kr.les_rapporter(root_dir)
    # Før sidene, siden de lenker til bildet bare når det finnes.
    import delingsbilder
    n = delingsbilder.lag_bilder(aksjer, root_dir)
    print(f"Delingsbilder: {n} nye")

    for a in aksjer:
        ticker = a["ticker"]
        ticker_dir = os.path.join(aksjer_dir, ticker)
        os.makedirs(ticker_dir, exist_ok=True)
        # Finn inntil 4 relaterte aksjer fra samme sektor (ekskl. seg selv), sortert på yield
        sektor = a.get("sektor") or "Annet"
        relaterte = velg_relaterte(a, sektor_map.get(sektor, []))
        html = _aksje_side_html(a, today, relaterte=relaterte, sektor_snitt=sektor_snitt,
                                rapporter=rapporter)
        with open(os.path.join(ticker_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)

    # Oversiktsside: en landingsside med hele listen først. Innholdet bygges
    # av oversikt_innhold(), som den engelske /en/stocks/ også bruker.
    try:
        from zoneinfo import ZoneInfo
        i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
    except ImportError:
        i_dag = datetime.date.today()
    kurs, priser = tett_kursdata(aksjer, root_dir)

    brod_html, brod_ld = brodsmule(sti_aksjer())
    oversikt_html = f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
{ADSENSE_HEAD}
  <!-- Mørk modus init (før rendering for å unngå flimring) -->
  <script>(function(){{var t=localStorage.getItem('tema');if(t!=='light'){{document.documentElement.classList.add('dark');}}}})();</script>
  <!-- Favicon -->
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png">
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png">
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg">
  <link rel="shortcut icon" href="/favicon.png">
  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>Norske utbytteaksjer – oversikt | exday.no</title>
  <meta name="description" content="Oversikt over {antall_i_katalog(aksjer)} norske utbytteaksjer på Oslo Børs med yield, ex-dato og utbyttehistorikk. Oppdateres daglig."/>
  <link rel="canonical" href="https://exday.no/aksjer/"/>{engelsk_hreflang("/aksjer/", "/en/stocks/")}
  <meta property="og:title" content="Norske utbytteaksjer – oversikt | exday.no"/>
  <meta property="og:description" content="Oversikt over {antall_i_katalog(aksjer)} norske utbytteaksjer på Oslo Børs med yield, ex-dato og utbyttehistorikk. Oppdateres daglig."/>
  <meta property="og:url" content="https://exday.no/aksjer/"/>
  <meta property="og:type" content="website"/>
  <meta property="og:image" content="https://exday.no/assets/og-bilde.png"/>
  <meta property="og:image:width" content="1200"/>
  <meta property="og:image:height" content="630"/>
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="Norske utbytteaksjer – oversikt | exday.no"/>
  <meta name="twitter:description" content="Oversikt over {antall_i_katalog(aksjer)} norske utbytteaksjer på Oslo Børs med yield, ex-dato og utbyttehistorikk. Oppdateres daglig."/>
  <meta name="twitter:image" content="https://exday.no/assets/og-bilde.png"/>
  {brodsmule_ld_script(brod_ld)}
  <link rel="stylesheet" href="/assets/style.css"/>
  <style>
{OVERSIKT_CSS}  </style>
</head>
<body>
{_site_nav_html("/aksjer/")}
<div class="wrap">
<main>

{oversikt_innhold(aksjer, i_dag, kurs, priser, brod_html, OVERSIKT_NB)}
</main>
{STANDARD_FOOTER}
</div>
<script src="/assets/kurstabell.js" defer></script>
</body>
</html>"""

    with open(os.path.join(aksjer_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(oversikt_html)

    print(f"Genererte {len(aksjer)} aksjesider + oversiktsside under aksjer/")


# Menyen på begge språk, fra én liste, så den norske og den engelske siden
# har samme punkter i samme rekkefølge (2026-12-13). Hvert punkt er
# (nøkkel, norsk navn, norsk url, engelsk navn, engelsk url, undermeny), og
# undermenyen har samme form uten nøkkel. Engelsk url None betyr at siden bare
# finnes på norsk: lenken går dit, merket lang="nb", og i undermenyene står
# «(Norwegian)» bak navnet.
MENY = (
    ("aksjer", "Aksjer", "/aksjer/", "Stocks", "/en/stocks/", (
        ("Alle aksjer", "/aksjer/", "All stocks", "/en/stocks/"),
        ("Topplister", "/aksjer/hoyest-utbytte/", "Top lists", "/en/stocks/highest-yield/"),
        ("Kursbevegelser", "/bevegelser/", "Price movers", "/en/movers/"),
        ("Avnoterte aksjer", "/avnoteringer/", "Delisted stocks", "/en/delisted-stocks/"),
    )),
    ("kalender", "Kalender", "/utbyttekalender/", "Calendar", "/en/dividend-calendar/", (
        ("Utbyttekalender", "/utbyttekalender/", "Dividend calendar", "/en/dividend-calendar/"),
        ("Denne uka", "/uke/", "This week", "/en/this-week/"),
        ("Rapportkalender", "/rapportkalender/", "Report calendar", "/en/report-calendar/"),
    )),
    ("verktoy", "Verktøy", "/verktoy/", "Tools", "/en/tools/", (
        ("Kalkulator", "/verktoy/kalkulator/", "Dividend calculator", "/en/tools/dividend-calculator/"),
        ("Utbytteskatt", "/verktoy/utbytteskatt/", "Dividend tax calculator", "/en/tools/dividend-tax/"),
        ("Huslån vs. investering", "/verktoy/huslan-vs-investering/", "Mortgage vs. investing", "/en/tools/mortgage-vs-investing/"),
        ("FIRE-kalkulator", "/verktoy/fire-kalkulator/", "FIRE calculator", "/en/tools/fire-calculator/"),
        ("Bygg utbytteåret", "/verktoy/utbytteaar/", "Build your dividend year", "/en/tools/dividend-year/"),
        ("Sektorrebalansering", "/verktoy/sektorrebalansering/", "Sector rebalancing", "/en/tools/sector-rebalancing/"),
    )),
    ("sektor", "Sektorer", "/aksjer/sektor/", "Sectors", "/en/stocks/sectors/", ()),
    ("artikler", "Artikler", "/artikler/", "Articles", "/en/articles/", ()),
    ("faq", "FAQ", "/faq/", "FAQ", "/en/faq/", ()),
    ("om", "Om", "/om/", "About", "/en/about/", ()),
)

_SOL_MAANE = """          <svg class="sun-icon" width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/></svg>
          <svg class="moon-icon" width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="display:none;"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"/></svg>"""

# Språkknappen peker på samme side på det andre språket når siden har en
# hreflang-lenke til det, ellers på det andre språkets forside.
_SPRAK_SKRIPT = ('<script>(function(){var l=document.querySelector(\'link[rel="alternate"][hreflang="%s"]\'),'
                 'a=document.currentScript&&document.currentScript.previousElementSibling;'
                 'if(l&&a)a.setAttribute("href",new URL(l.href).pathname);})()</script>')


# Søket i menyen. En lenke til listen, så den virker også uten JavaScript;
# meny.js åpner søkefeltet i stedet.
_SOK_KNAPP = ('        <a href="%s" class="site-sok-btn" aria-label="%s">'
              '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
              'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg></a>\n')

# Sider som hører til et menypunkt uten selv å stå i menyen. Den lengste stien
# først, siden den første som passer vinner.
_MENY_OMRAADE = (
    ("/aksjer/sektor/", "sektor"), ("/aksjer/", "aksjer"),
    ("/verktoy/", "verktoy"), ("/utbyttekalkulator/", "verktoy"), ("/artikler/", "artikler"),
    ("/en/stocks/sectors/", "sektor"), ("/en/stocks/", "aksjer"), ("/en/tools/", "verktoy"),
    ("/en/how-to-calculate-dividends/", "verktoy"), ("/en/articles/", "artikler"),
)


def meny_nokkel(sti):
    """Hvilket menypunkt siden på `sti` hører under, eller ""."""
    for nokkel, _nb, nb_url, _en, en_url, under in MENY:
        if sti in (nb_url, en_url) or any(sti in (u[1], u[3]) for u in under):
            return nokkel
    return next((n for start, n in _MENY_OMRAADE if sti.startswith(start)), "")


def _meny_lenke(sprak, punkt, aktiv, her, under=False):
    """Én lenke. `aktiv` er området leseren er i, `her` siden selv."""
    nb_navn, nb_url, en_navn, en_url = punkt
    norsk_side = sprak == "en" and not en_url
    url, navn = (en_url or nb_url, en_navn) if sprak == "en" else (nb_url, nb_navn)
    attr = (' class="active"' if aktiv else "") + (' aria-current="page"' if her else "")
    if norsk_side:
        attr += ' hreflang="nb"'
        navn += " (Norwegian)" if under else ""
    return f'<a href="{url}"{attr}>{navn}</a>'


def _site_nav_html(sti="", sprak="nb"):
    """Menyen på siden med adressen `sti`. `sprak="en"` gir samme meny med
    engelske navn og lenker (MENY), uten app-knapp og med «NO» der den norske
    har «EN».

    De håndskrevne sidene har en kopi, og `scripts/synk_meny.py` skriver den.
    Knappene virker gjennom /assets/meny.js på alle sider."""
    en = sprak == "en"
    aktiv = meny_nokkel(sti)
    punkter = []
    for nokkel, nb_navn, nb_url, en_navn, en_url, under in MENY:
        barn = [((u[3] or u[1]) if en else u[1]) for u in under]
        topp_url = (en_url or nb_url) if en else nb_url
        topp = _meny_lenke(sprak, (nb_navn, nb_url, en_navn, en_url), aktiv == nokkel,
                           topp_url == sti and sti not in barn)
        if under:
            rader = "\n".join(
                f"            <li>{_meny_lenke(sprak, u, url == sti, url == sti, under=True)}</li>"
                for u, url in zip(under, barn))
            punkter.append(f"""        <li class="has-dropdown">
          {topp}
          <ul class="nav-dropdown">
{rader}
          </ul>
        </li>""")
        else:
            punkter.append(f"        <li>{topp}</li>")
    meny = "\n".join(punkter)
    if en:
        handlinger = (_SOK_KNAPP % ("/en/stocks/", "Search for a stock") +
                      '        <a href="/" class="site-sprak-btn" hreflang="nb" lang="nb" aria-label="NO, norsk versjon">NO</a>'
                      + _SPRAK_SKRIPT % "nb")
    else:
        handlinger = (_SOK_KNAPP % ("/aksjer/", "Søk etter aksje") +
                      '        <a href="/app/" class="site-app-btn" aria-label="Åpne app"><span>Åpne&nbsp;</span>app</a>\n'
                      '        <a href="/en/" class="site-sprak-btn" hreflang="en" lang="en" aria-label="EN, English version">EN</a>'
                      + _SPRAK_SKRIPT % "en")
    return f"""  <nav class="site-nav" aria-label="{'Main menu' if en else 'Hovedmeny'}">
    <a href="#etter-menyen" class="hopp-lenke">{'Skip to content' if en else 'Hopp til innholdet'}</a>
    <div class="site-nav-inner">
      <a href="{'/en/' if en else '/'}" class="site-logo" aria-label="{'exday.no home' if en else 'exday.no - hjem'}">
        <img src="/logo/exday_logo_meny_primary.svg" class="site-logo-bilde site-logo-lys" alt="" width="98" height="25"><img src="/logo/exday_logo_meny_inverse.svg" class="site-logo-bilde site-logo-mork" alt="" width="98" height="25">
      </a>
      <ul class="site-nav-menu" id="hovedmeny">
{meny}
      </ul>
      <div class="site-nav-actions">
{handlinger}
        <button id="dark-toggle" class="site-dark-btn" aria-label="{'Switch colour mode' if en else 'Bytt fargemodus'}">
{_SOL_MAANE}
        </button>
      </div>
      <button class="site-nav-burger" aria-label="{'Menu' if en else 'Meny'}" aria-expanded="false" aria-controls="hovedmeny">
        <span></span><span></span><span></span>
      </button>
    </div>
  </nav>
  <span id="etter-menyen" tabindex="-1"></span>
  <script src="/assets/meny.js" defer></script>"""

# Datoen dataene faktisk ble hentet, ikke datoen sidene ble bygget. De to er
# ikke det samme: en deploy uten datahenting bygger sidene på nytt fra gamle
# tall, og da skal leseren se hentedatoen.
#
# Settes én gang per kjøring — av fetch_stocks selv, og av regenerer_sider.py,
# som importerer generatorene herfra. Står den tom, utelates datoen helt.
# «Oppdateres daglig» uten dato er en påstand; en gjettet dato er verre.
DATA_SIST_OPPDATERT = ""

# AdSense-skriptet i <head> på alle genererte sider. Det sto bare i
# rapportkalenderen; de øvrige malene (aksje-, sektor-, oversikts- og
# topplistesider — 175 av 200 URL-er i sitemap) hadde det aldri, så
# annonser ville bare vist på 25 sider etter godkjenning. Én konstant, så
# publisher-ID-en bare står ett sted i generatoren.
ADSENSE_HEAD = """  <!-- Google AdSense (håndterer også CMP for EØS/UK) -->
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3981936786393038"
     crossorigin="anonymous"></script>"""


def sist_oppdatert_html(a=None):
    """Den synlige datolinja nederst i innholdet.

    Sto tidligere som «Sist oppdatert: {today}» — altså datoen *sidene* ble
    bygget. Det er ikke det samme som når tallene ble hentet, og de to lå
    tre dager fra hverandre da dette ble oppdaget: sida sa 14. september
    over en direkteavkastning fra 11. september.

    En deploy uten datahenting bygger alle sidene på nytt fra gamle tall, og
    det skjer ofte — datajobben kjører på timeplan, deployen på hver push.
    Derfor leses datoen fra dataene, ikke fra klokka.

    Uten dato utelates linja helt. En gjettet dato er verre enn ingen.

    På en aksjeside (`a`) med gamle tall gjelder radens egen dato: sida sa
    ellers «hentet 31. oktober» om tall fra 12. oktober.
    """
    gammel = tall_utdatert(a) if a is not None else None
    if gammel:
        return f'  <p class="updated">Tallene for denne aksjen er hentet {_dato_lang(gammel)}</p>'
    if not DATA_SIST_OPPDATERT:
        return ""
    try:
        d = datetime.datetime.strptime(str(DATA_SIST_OPPDATERT)[:10], "%Y-%m-%d")
    except (ValueError, TypeError):
        return ""
    return (f'  <p class="updated">Tallene er hentet '
            f'{d.day}. {MAANEDSNAVN[d.month]} {d.year}</p>')


# Vanlig streng, ikke f-streng: den settes inn i malene som en verdi, og
# Python tolker ikke krøllparentesene i en verdi. Med {{ }} her sto
# mørk-modus-regelen ordrett med doble parenteser i HTML-en på 176 sider,
# og nettleseren forkastet den (funnet 2026-10-11).
STANDARD_FOOTER = """  <footer style="margin-top:2rem;padding-top:1.5rem;border-top:1px solid #e5e7eb;font-size:0.78rem;text-align:center;color:#6b7280;line-height:1.6;" class="std-footer">
    <p>Kurs og utbyttedata hentes fra Yahoo Finance og Euronext. Oppdateres daglig på børsdager.</p>
    <p style="max-width:36rem;margin:0.4rem auto;">
      exday.no er ikke et verdipapirforetak og tilbyr ikke finansiell rådgivning.
      Data kan inneholde feil eller forsinkelser &#8212; verifiser alltid mot Oslo B&#248;rs eller selskapets egne rapporter.
      Historisk utbytte er ingen garanti for fremtidig utbytte.
      Gj&#248;r alltid din egen analyse f&#248;r du tar investeringsbeslutninger.
    </p>
    <p style="margin-top:0.5rem;">
      <a href="/om/" style="color:#6b7280;text-decoration:underline;">Om exday.no</a>
      <span style="margin:0 0.4rem;">&#183;</span>
      <a href="/metode/" style="color:#6b7280;text-decoration:underline;">Metode og datakilder</a>
      <span style="margin:0 0.4rem;">&#183;</span>
      <a href="/personvern/" style="color:#6b7280;text-decoration:underline;">Personvern og informasjonskapsler</a>
      <span style="margin:0 0.4rem;">&#183;</span>
      <a href="/vilkaar/" style="color:#6b7280;text-decoration:underline;">Vilk&#229;r for bruk</a>
      <span style="margin:0 0.4rem;">&#183;</span>
      <a href="/faq/" style="color:#6b7280;text-decoration:underline;">Vanlige sp&#248;rsm&#229;l (FAQ)</a>
    </p>
    <p style="margin-top:0.75rem;">
      <a href="https://www.facebook.com/share/17rMp8o9yF/?mibextid=wwXIfr" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:0.375rem;min-height:44px;color:#6b7280;">
        <svg width="14" height="14" fill="currentColor" viewBox="0 0 24 24"><path d="M22 12c0-5.523-4.477-10-10-10S2 6.477 2 12c0 4.991 3.657 9.128 8.438 9.878v-6.987h-2.54V12h2.54V9.797c0-2.506 1.492-3.89 3.777-3.89 1.094 0 2.238.195 2.238.195v2.46h-1.26c-1.243 0-1.63.771-1.63 1.562V12h2.773l-.443 2.89h-2.33v6.988C18.343 21.128 22 16.991 22 12z"/></svg>
        F&#248;lg exday.no p&#229; Facebook
      </a>
    </p>
  </footer>
  <style>.dark .std-footer { color:#9ca3af !important; border-color:#1f2937 !important; } .dark .std-footer a { color:#9ca3af !important; }</style>"""

# Sektorikoner som inline SVG, ikke emoji.
#
# Emoji tegnes av operativsystemet, ikke av oss: samme tegn er en detaljert
# miniatyrillustrasjon på iOS og noe helt annet på Android og Windows. De
# danner heller ikke et sett — 🏦 og 🏥 var detaljerte, ⚡ og 🐟 flate. Resten
# av nettstedet bruker allerede strek-SVG i menyen og på kortene, så emojiene
# var det eneste som stakk seg ut.
#
# Nøklene er de **faktiske** sektornavnene i aksjer.json. Den gamle tabellen
# hadde nøkler som «Teknologi» og «Kommunikasjon» som aldri traff, fordi
# kallstedene brukte eksakt oppslag — sju av seksten sektorer havnet derfor
# på samme reserveikon.
#
# Stil: 24×24 viewBox, stroke-width 2, runde ender, currentColor. Samme som
# SVG-ene i navigasjonen, slik at de arver farge i både lys og mørk modus.
SEKTOR_IKON_PATH = {
    # Bygning med vinduer
    "Eiendom": "M3 21h18M5 21V7l7-4 7 4v14M9 10h.01M9 14h.01M15 10h.01M15 14h.01",
    # Oljedråpe
    "Energi": "M12 3s6 6.5 6 10.5a6 6 0 01-12 0C6 9.5 12 3 12 3z",
    # Skiftenøkkel — tjenester til oljeselskapene, ikke olje selv
    "Energitjenester": "M15 3a5 5 0 00-4.6 7L3 17.4 5.6 20l7.4-7.4A5 5 0 1015 3z",
    # Bank med søyler
    "Finans": "M3 21h18M4 21V10M9 21V10M15 21V10M20 21V10M2 10h20L12 3 2 10z",
    # Handlepose
    "Forbruksvarer": "M5 8h14l1 13H4L5 8zM8.5 8V6a3.5 3.5 0 017 0v2",
    # Sol med stråler
    "Fornybar energi": "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    # Lyn
    "Forsyning": "M13 2L4 13h7l-1 9 9-11h-7l1-9z",
    # Fisk
    "Havbruk": "M7 12c0-3 3.6-5.5 8-5.5 3 0 5.6 1.6 7 5.5-1.4 3.9-4 5.5-7 5.5-4.4 0-8-2.5-8-5.5zM7 12L2.5 8.5v7L7 12zM17 11h.01",
    # Hjerte. Et pluss-i-sirkel ble prøvd først, men leste som en
    # «legg til»-knapp framfor som helse.
    "Helsevern": "M12 20.8l-1.6-1.5C4.8 14.2 1.5 11.2 1.5 7.5A5.4 5.4 0 016.9 2c1.8 0 3.5.9 4.6 2.3l.5.6.5-.6A5.9 5.9 0 0117.1 2a5.4 5.4 0 015.4 5.5c0 3.7-3.3 6.7-8.9 11.8l-1.6 1.5z",
    # Fabrikk med piper
    "Industri": "M3 21h18M3 21V11l6 3.5V11l6 3.5V8l6 3.5V21M7 17.5h.01M13 17.5h.01M19 17.5h.01",
    # Skjerm med kodeklammer
    "Informasjonsteknologi": "M3 5h18v11H3zM8 20h8M12 16v4M9.5 8.5L8 10.5l1.5 2M14.5 8.5l1.5 2-1.5 2",
    # Snakkeboble
    "Kommunikasjonstjenester": "M21 11.5a8 8 0 01-11.6 7.1L3 21l2.4-6.4A8 8 0 1121 11.5z",
    # Lagdelt kube
    "Materialer": "M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5",
    # Skip med bølger. Skroget må være bredest ØVERST — første forsøk gikk
    # motsatt vei og leste som en bøtte.
    "Shipping": "M2 18c1.5 1.4 3 1.4 4.5 0s3-1.4 4.5 0 3 1.4 4.5 0 3-1.4 4.5 0M5 9h14l-2 6H7L5 9zM12 9V3.5",
    # Antennemast med signalbuer
    "Telekommunikasjon": "M12 14a2 2 0 100-4 2 2 0 000 4zM12 14v7M7.8 7.8a6 6 0 000 8.4M16.2 7.8a6 6 0 010 8.4M4.9 4.9a10 10 0 000 14.2M19.1 4.9a10 10 0 010 14.2",
}

# Brukes når en ny sektor dukker opp uten eget ikon: et nøytralt diagram.
_SEKTOR_IKON_RESERVE = "M3 21h18M7 17V9M12 17V5M17 17v-6"


def _sektor_ikon(sektor, klasse="sek-ikon"):
    """SVG-ikonet for en sektor, ferdig innpakket.

    Delstreng-matchingen er beholdt som andre forsøk, slik at «Sjømat» treffer
    havbruksikonet og en framtidig «Offshore-tjenester» treffer
    energitjenester. Men eksakt treff går først — ellers ville «Energi» stjålet
    ikonet fra «Energitjenester», som er nettopp den typen feil den gamle
    tabellen inviterte til.
    """
    d = SEKTOR_IKON_PATH.get(sektor)
    if d is None:
        for navn, path in SEKTOR_IKON_PATH.items():
            if navn.lower() in (sektor or "").lower():
                d = path
                break
    if d is None:
        d = _SEKTOR_IKON_RESERVE
    return (
        f'<svg class="{klasse}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true"><path d="{d}"/></svg>'
    )


def _sektor_slug(sektor):
    return (sektor.lower()
            .replace('æ', 'ae').replace('ø', 'o').replace('å', 'a')
            .replace(' ', '-'))


# ── Sidetopp: brødsmule og tallruter (designrunde 2, 23.11.2026) ──────────
#
# Brødsmulen og BreadcrumbList i JSON-LD bygges av samme liste, så de kan ikke
# vise ulike stier. Regelen for stien:
#
#   exday.no › menyvalget siden hører under › … › siden selv
#
# «Aksjer» er menyvalget for aksjesidene, sektorene, topplistene og
# avnoteringene. Stien til en side er alltid stien til siden over pluss ett
# ledd: sektorsiden er «Aksjer › Sektorer › Energi», aksjesiden «Aksjer ›
# Sektorer › Energi › EQNR». Siste ledd er siden selv, uten lenke, med kort
# navn (menyens navn, tickeren eller artikkeltittelen), aldri med årstall.
# Lenkene er rotrelative, og «exday.no» er alltid første ledd.
BRODSMULE_SKILLETEGN = "›"
BRODSMULE_ROT = "exday.no"


def sti_aksjer():
    return [("Aksjer", "/aksjer/")]


def sti_sektorer():
    return sti_aksjer() + [("Sektorer", "/aksjer/sektor/")]


def sti_sektor(sektor):
    return sti_sektorer() + [(sektor, f"/aksjer/sektor/{_sektor_slug(sektor)}/")]


def sti_aksje(sektor, ticker):
    return sti_sektor(sektor) + [(ticker, f"/aksjer/{ticker}/")]


def brodsmule(sti):
    """(html, ld) for en sti. `sti` er en liste (navn, url) uten «exday.no»;
    siste ledd er siden selv og vises uten lenke. `ld` er BreadcrumbList som
    dict, med nøyaktig de samme navnene som den synlige brødsmulen."""
    ledd = [(BRODSMULE_ROT, "/")] + list(sti)
    skille = f' <span class="brodsmule-skille" aria-hidden="true">{BRODSMULE_SKILLETEGN}</span> '
    deler = []
    for i, (navn, url) in enumerate(ledd):
        n = html.escape(navn)
        if i == len(ledd) - 1:
            deler.append(f'<span aria-current="page">{n}</span>')
        else:
            deler.append(f'<a href="{url}">{n}</a>')
    nav = ('<nav class="brodsmule" aria-label="Brødsmulesti">'
           + skille.join(deler) + '</nav>')
    ld = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": navn, "item": f"https://exday.no{url}"}
            for i, (navn, url) in enumerate(ledd)
        ],
    }
    return nav, ld


def brodsmule_ld_script(ld):
    """BreadcrumbList som eget <script>, for sider som har sin øvrige JSON-LD
    som ett enkelt objekt (topplister, rapportkalender)."""
    data = {"@context": "https://schema.org", **ld}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + '</script>'


def tallruter_klasse(antall, tekst=False):
    """CSS-klassen som velger kolonner etter antall ruter (se .tallruter i
    assets/style.css): 2 og 4 gir to kolonner på telefon, 3 og 6 gir tre, og
    ellers én. Dermed står det aldri en enslig rute alene i siste rad.
    `tekst` er for ruter med lang tekst i stedet for tall: tre og seks ruter
    får da én kolonne under 640 px, siden tre kolonner er for smalt til
    «0,40 USD per aksje»."""
    return f"tallruter tallruter-n{antall}" + (" tallruter-tekst" if tekst else "")


def tallruter_html(ruter, merkelapp="Nøkkeltall", tekst=False):
    """Tallruter med etiketten over tallet. `ruter` er en liste (etikett,
    verdi) eller (etikett, verdi, merknad); verdi og merknad er ferdig HTML,
    etikett vanlig tekst."""
    celler = []
    for rute in ruter:
        etikett, verdi = rute[0], rute[1]
        merknad = f'<span class="tallrute-note">{rute[2]}</span>' if len(rute) > 2 and rute[2] else ""
        celler.append(f'<div class="tallrute"><dt>{html.escape(etikett)}</dt><dd>{verdi}{merknad}</dd></div>')
    return (f'<dl class="{tallruter_klasse(len(celler), tekst)}" aria-label="{html.escape(merkelapp)}">'
            + "".join(celler) + '</dl>')


def _ordtall(n):
    """Ett-tallet skrives med bokstav i løpende tekst, resten med siffer."""
    return "én" if n == 1 else str(n)


# Ankeret til sektorteksten. Tabellen står først på sektorsiden (designrunde 4),
# og lenken ved tabellen hopper hit.
SEKTOR_ANALYSE_ID = "sektoranalyse"


def sektor_hopp_lenke(tekst, analyse_html):
    """Lenken ved tabellen som hopper til sektorteksten. Tom når siden ikke har
    noen tekst å hoppe til, så lenken aldri peker på et anker som mangler."""
    if f'id="{SEKTOR_ANALYSE_ID}"' not in analyse_html:
        return ""
    return (f'<p class="sektor-hopp"><a href="#{SEKTOR_ANALYSE_ID}">{tekst}'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
            '</a></p>')


def sektor_fakta(i_sektor, alle):
    """Tallene bak analyseteksten på en sektorside, felles for norsk og engelsk
    (engelsk.sektor_analyse_en()). None når sektoren ikke har noen yield."""
    import statistics

    def yld(a):
        return a.get("utbytte_yield") or 0

    med_y = [yld(a) for a in i_sektor if yld(a) > 0]
    alle_y = [yld(a) for a in alle if yld(a) > 0]
    if not med_y or not alle_y:
        return None
    # Spennet følger rangeringsregelen: BlueNords 28,53 % kommer ikke igjen.
    spenn_y = [yld(a) for a in i_sektor if yld(a) > 0 and i_rangering(a)] or med_y
    # payout_ratio == 0 betyr UKJENT, ikke lavt. Se CLAUDE.md. Ukjente skal
    # aldri telle som «lav utbetalingsgrad».
    kjente = [p for p in (a.get("payout_ratio") or 0 for a in i_sektor) if p > 0]
    frek = [a.get("frekvens") or "Uregelmessig" for a in i_sektor if not uten_utbyttebevis(a)]
    median_sektor, median_bors = statistics.median(med_y), statistics.median(alle_y)
    return {
        "median_sektor": median_sektor, "median_bors": median_bors, "diff": median_sektor - median_bors,
        "lavest": min(spenn_y), "hoyest": max(spenn_y),
        "kjente": kjente, "ukjente": len(i_sektor) - len(kjente),
        "median_payout": statistics.median(kjente) if kjente else None,
        "over_100": sum(1 for p in kjente if p > 100),
        "flere_ganger": sum(1 for f in frek if f in ("Månedlig", "Kvartalsvis", "Halvårlig")),
        "en_gang": sum(1 for f in frek if f == "Årlig"),
        "lange": [a for a in i_sektor if (a.get("ar_med_utbytte") or 0) >= 10],
        "eldst": max(i_sektor, key=lambda a: a.get("ar_med_utbytte") or 0),
    }


def _sektor_analyse(sektor, i_sektor, alle):
    """Bygger analyseteksten på en sektorside fra denne kjøringens tall.

    Sektorsidene besto tidligere av en tabell og tre nøkkeltall — rundt 190
    ord, hvorav nesten alt var tabellinnhold. Det er akkurat den profilen
    «low value content» beskriver, og med 16 slike sider talte de tungt.

    Alt her regnes ut ved generering. Skriver man tallene inn i teksten én
    gang, fryses de — samme feil som `beskrivelse` og `ai_oppsummering` ble
    tatt av tidligere. Se «Never freeze live numbers into stored prose».
    """
    f = sektor_fakta(i_sektor, alle)
    if not f:
        return ""
    median_sektor, median_bors, diff = f["median_sektor"], f["median_bors"], f["diff"]
    lavest, hoyest = f["lavest"], f["hoyest"]
    kjente, ukjente, over_100 = f["kjente"], f["ukjente"], f["over_100"]
    flere_ganger, en_gang, lange, eldst = f["flere_ganger"], f["en_gang"], f["lange"], f["eldst"]

    # ── Avsnitt 1: hvor sektoren ligger mot børsen ────────────────────────
    if abs(diff) < 0.5:
        plassering = (f"ligger omtrent på linje med resten av børsen, der "
                      f"medianen er {_pst(median_bors, 2)}")
    elif diff > 0:
        plassering = (f"ligger {_nf(abs(diff), 1)} prosentpoeng over medianen for "
                      f"hele Oslo Børs på {_pst(median_bors, 2)}")
    else:
        plassering = (f"ligger {_nf(abs(diff), 1)} prosentpoeng under medianen for "
                      f"hele Oslo Børs på {_pst(median_bors, 2)}")

    # Én enkelt aksje er ikke en fordeling. «Medianen blant dem», «fra 7,10 %
    # til 7,10 %» og «blant de 1» er alle meningsløse da, så små sektorer får
    # egne formuleringer i stedet for tall som later som de beskriver et utvalg.
    en = len(i_sektor) == 1
    spenn = ""
    if not en and hoyest > 0 and lavest > 0:
        if hoyest / max(lavest, 0.01) >= 3:
            spenn = (f" Spennet er stort: fra {_pst(lavest, 2)} i bunn til "
                     f"{_pst(hoyest, 2)} på topp. Et snitt sier derfor lite om "
                     f"den enkelte aksjen her — forskjellene innad i sektoren er "
                     f"større enn forskjellen mot børsen samlet.")
        else:
            spenn = (f" Spredningen er moderat, fra {_pst(lavest, 2)} til "
                     f"{_pst(hoyest, 2)}, så snittet er rimelig representativt.")

    if en:
        avsnitt1 = (f"exday.no følger én utbyttebetalende aksje i {sektor}: "
                    f"{i_sektor[0]['navn']}. Direkteavkastningen er "
                    f"{_pst(median_sektor, 2)} og {plassering}. Med bare ett "
                    f"selskap er dette ingen sektorstatistikk — tallet beskriver "
                    f"denne aksjen, ikke en bransje.")
    else:
        avsnitt1 = (f"exday.no følger {len(i_sektor)} aksjer i {sektor}. Medianen blant dem "
                    f"som betaler utbytte, er {_pst(median_sektor, 2)} og "
                    f"{plassering}.{spenn}")

    # ── Avsnitt 2: utbetalingsgrad ────────────────────────────────────────
    deler = []
    if kjente and en:
        deler.append(f"Utbetalingsgraden er {_pst(kjente[0], 0)} av "
                     f"inntjeningen")
    elif len(kjente) == 1:
        deler.append(f"Bare én av aksjene har en kjent payout ratio, og den er {_pst(kjente[0], 0)}")
    elif kjente:
        deler.append(f"Median utbetalingsgrad blant de {len(kjente)} aksjene med "
                     f"kjent payout ratio er {_pst(f['median_payout'], 0)}")
        if over_100:
            deler.append(f"Av dem deler {_ordtall(over_100)} ut mer enn de tjener, noe som "
                         f"kan være holdbart en periode, men ikke varig uten at "
                         f"inntjeningen tar seg opp")
    if ukjente:
        # payout_ratio == 0 er UKJENT, aldri «lavt» — se CLAUDE.md.
        if not kjente:
            deler.append("Vi har ingen payout ratio for noen av dem, så "
                         "utbetalingsgraden kan ikke vurderes her")
        else:
            # «For 1 av aksjene» — tallordet skrives med bokstav når det står
            # alene i løpende tekst.
            antall = "én" if ukjente == 1 else str(ukjente)
            deler.append(f"For {antall} av aksjene viser vi ingen payout ratio, fordi selskapet ikke betaler "
                         f"utbytte nå, gikk med tap eller mangler inntjeningstall. Et blankt felt betyr "
                         f"altså ukjent, ikke lavt")
    avsnitt2 = ". ".join(deler) + "." if deler else ""

    # ── Avsnitt 3: frekvens og historikk ──────────────────────────────────
    if en:
        frek_tekst = ("Utbyttet utbetales flere ganger i året"
                      if flere_ganger else "Utbyttet utbetales én gang i året")
    elif en_gang == len(i_sektor):
        frek_tekst = (f"Samtlige betaler utbytte én gang i året. Bygger du "
                      f"kontantstrøm på denne sektoren alene, kommer hele "
                      f"årsinntekten i løpet av noen få uker")
    elif flere_ganger == len(i_sektor):
        frek_tekst = ("Alle betaler flere ganger i året, noe som gir jevnere "
                      "kontantstrøm enn børsen for øvrig")
    elif flere_ganger + en_gang == len(i_sektor):
        frek_tekst = (f"Av de {len(i_sektor)} aksjene betaler {_ordtall(flere_ganger)} "
                      f"flere ganger i året, og resten én gang i året")
    else:
        # «Resten én gang årlig» sto også der noen betaler uregelmessig eller
        # aldri har betalt (rettet 26.12.2026).
        rytme = [f"{_ordtall(n)} {naar}" for n, naar in
                 ((flere_ganger, "flere ganger i året"), (en_gang, "én gang i året")) if n]
        frek_tekst = ((f"Av de {len(i_sektor)} aksjene betaler {' og '.join(rytme)}. " if rytme else "")
                      + "Resten har ingen fast rytme, eller har ikke betalt utbytte")

    ar_eldst = eldst.get("ar_med_utbytte") or 0
    if en:
        hist_tekst = (f", og selskapet har betalt utbytte i {ar_eldst} år"
                      if ar_eldst else "")
        avsnitt3 = frek_tekst + hist_tekst + "."
    else:
        if lange:
            hist_tekst = (f" I alt har {_ordtall(len(lange))} av aksjene betalt utbytte i ti år eller "
                          f"mer, og lengst historikk har {eldst['navn']} med "
                          f"{ar_eldst} år.")
        else:
            hist_tekst = (" Ingen av dem har ti år med utbytte "
                          "ennå, så sektoren er ikke testet gjennom en full "
                          "nedtur i denne formen.")
        avsnitt3 = frek_tekst + "." + hist_tekst

    driver = _SEKTOR_DRIVER_UTDYPET.get(sektor, "")
    driver_blokk = (f'  <h2>Hva driver utbyttet i {sektor}?</h2>\n'
                    f'  <p>{driver}</p>\n') if driver else ""

    # Redaksjonell tekst — det eneste håndskrevne på siden. Sektorsidene besto
    # ellers utelukkende av avsnitt bygget av tall, og var dermed seksten flere
    # genererte sider på et nettsted som allerede har for mange av dem.
    redaksjonell = SEKTOR_REDAKSJONELL.get(sektor, "").strip()
    redaksjonell_blokk = (
        f'  <h2>Slik fungerer utbytte i {sektor.lower()}</h2>\n'
        f'{redaksjonell}\n'
    ) if redaksjonell else ""

    return f"""
  <div class="sektor-analyse les" id="{SEKTOR_ANALYSE_ID}">
  <h2>{sektor} som utbyttesektor</h2>
  <p>{avsnitt1}</p>
  {f'<p>{avsnitt2}</p>' if avsnitt2 else ''}
  <p>{avsnitt3}</p>
{redaksjonell_blokk}{driver_blokk}  <h2>Slik bruker du tabellen</h2>
  <p>Aksjene er sortert etter direkteavkastning, høyeste først. Husk at
  yield er utbytte delt på kurs — tallet stiger like gjerne fordi kursen
  faller som fordi utbyttet øker. En aksje som skiller seg kraftig fra
  resten av {sektor} er derfor et spørsmål verdt å undersøke, ikke
  automatisk et kupp. Klikk deg inn på den enkelte aksjen for å se hele
  utbyttehistorikken, utbetalingsgraden og hvor mange år selskapet har
  betalt sammenhengende.</p>
  </div>
"""


# Ordene på /aksjer/sektor/. engelsk.SEKTOROVERSIKT_EN har de samme nøklene.
SEKTOROVERSIKT_NB = {
    "sektor": lambda s: _tett_sektor(s),
    "h1": "Utforsk etter sektor",
    "ingress": lambda n: (f"Norske utbytteaksjer på Oslo Børs delt inn i {n} sektorer. Sammenlign yield, finn "
                          "favorittene og bygg en diversifisert portefølje."),
    "tips": ('<strong>Tips:</strong> Diversifisering på tvers av sektorer reduserer risikoen i utbytteporteføljen. '
             'Under Verktøy → Rebalansering i <a href="/app/" style="text-decoration:underline;">appen</a> kan du '
             'sette mål per sektor og se hvor mye porteføljen avviker.'),
    "antall": lambda n: f"{n} {'aksje' if n == 1 else 'aksjer'}",
    "snitt": lambda y: f"snitt {_pst(y, 1)}",
    "topp": "Topp",
    "om_tittel": "Sektorene betaler på ulike måter",
    "om": (
        "Bankene og forsikringsselskapene i Finans deler som regel ut én gang i året, etter årsoppgjøret. Mange "
        "shipping- og energiselskaper betaler hvert kvartal og lar beløpet følge resultatene, så utbyttet kan endre "
        "seg mye fra ett kvartal til det neste. I Havbruk og Materialer følger utbyttet prisene på laks, aluminium "
        "og gjødsel.",
        "Snittet på hvert kort gjelder aksjene som betaler utbytte i dag. Aksjer som skal fusjoneres, kjøpes opp "
        "eller avvikles, er holdt utenfor snittet og toppen, fordi utbyttet bak tallet ikke kommer igjen. Hver "
        "sektorside viser alle aksjene sortert etter direkteavkastning, kommende ex-datoer der de er kjent, og hva "
        "som driver utbyttet i akkurat den sektoren.",
    ),
    "oppdatert": lambda: sist_oppdatert_html(),
}


def sektoroversikt_innhold(sektorer, brod_html, o):
    """Innholdet i <main> på /aksjer/sektor/ og /en/stocks/sectors/.
    `sektorer` er {norsk sektornavn: [aksjer]}, flest aksjer først."""
    kort = ""
    for sektor, i_sektor in sorted(sorted(sektorer.items()), key=lambda x: -len(x[1])):
        href, navn = o["sektor"](sektor)
        snitt = sektor_snitt_yield(i_sektor)
        topp = ", ".join(a["ticker"] for a in sektor_topp(i_sektor))
        kort += f"""
    <a href="{href}" class="sektor-kort">
      <div class="sk-header">
        <span class="sk-ikon">{_sektor_ikon(sektor, klasse="sk-ikon")}</span>
        <div class="sk-tekst">
          <div class="sk-navn">{navn}</div>
          <div class="sk-antall">{o["antall"](len(i_sektor))}{f" · {o['snitt'](snitt)}" if snitt else ""}</div>
        </div>
        <span class="sk-arrow">→</span>
      </div>
      {f'<div class="sk-topp">{o["topp"]}: {topp}</div>' if topp else ''}
    </a>"""
    om = "\n".join(f"    <p>{avsnitt}</p>" for avsnitt in o["om"])
    return f"""  {brod_html}

  <section class="hero">
    <h1 class="side-h1">{o["h1"]}</h1>
    <p>{o["ingress"](len(sektorer))}</p>
  </section>

  <div class="info-bar">
    <svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>
    <div>
      {o["tips"]}
    </div>
  </div>

  <div class="grid">{kort}
  </div>

  <section class="sektor-om les">
    <h2>{o["om_tittel"]}</h2>
{om}
  </section>
{o["oppdatert"]()}"""


# Stilen til /aksjer/sektor/ og /en/stocks/sectors/.
SEKTOROVERSIKT_CSS = """    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Inter", system-ui, -apple-system, 'Segoe UI', sans-serif; line-height: 1.6; background: #f9fafb; color: #111827; }
    a { color: #2f7352; text-decoration: none; }
    a:hover { text-decoration: underline; }
    .wrap { max-width: 1100px; margin: 0 auto; padding: 1rem 1rem 2rem; }
    .hero {
      background: #1c2631;
      border: 1px solid #2a3542;
      color: #fff;
      border-radius: 1rem;
      padding: 2rem 1.5rem;
      margin-bottom: 2rem;
    }
    .hero h1 { margin-bottom: 0.5rem; }
    .hero p { color: rgba(255,255,255,0.85); font-size: 1rem; max-width: 36rem; }
    @media (max-width: 540px) {
      .hero { padding: 1.5rem 1.1rem; }
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 0.85rem; }
    .sektor-kort {
      display: block;
      background: #fff;
      border: 1px solid #e5e7eb;
      border-radius: 0.85rem;
      padding: 1rem 1.15rem;
      transition: all 0.15s;
      text-decoration: none !important;
      color: inherit;
    }
    .sektor-kort:hover {
      border-color: #3f8a63;
      box-shadow: 0 4px 14px rgba(63,138,99,0.1);
      transform: translateY(-2px);
    }
    .sk-header { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.5rem; }
    .sk-ikon { width: 1.5rem; height: 1.5rem; flex-shrink: 0; color: #2f7352; }
    .dark .sk-ikon { color: #6fa98a; }
    .sk-tekst { flex: 1; min-width: 0; }
    .sk-navn { font-weight: 700; font-size: 1rem; color: #111827; }
    .sk-antall { font-size: 0.78rem; color: #6b7280; margin-top: 0.1rem; }
    .sk-arrow { color: #9ca3af; font-size: 1.1rem; flex-shrink: 0; }
    .sektor-kort:hover .sk-arrow { color: #3f8a63; transform: translateX(2px); transition: all 0.15s; }
    .sk-topp { font-size: 0.72rem; color: #6b7280; padding-top: 0.4rem; border-top: 1px solid #f3f4f6; font-family: ui-monospace, monospace; }
    .info-bar {
      display: flex; align-items: flex-start; gap: 0.75rem;
      background: #f0fafb;
      border: 1px solid #ccebec;
      border-left: 4px solid #3f8a63;
      border-radius: 0.6rem;
      padding: 0.85rem 1rem;
      margin-bottom: 2rem;
      font-size: 0.85rem;
      color: #111827;
      line-height: 1.5;
    }
    .info-bar svg { flex-shrink: 0; margin-top: 2px; }
    .info-bar strong { color: #111827; }
    /* Dark mode */
    .dark body { background: #030712; color: #f3f4f6; }
    .dark a { color: #6fa98a; }
    .dark .sektor-kort { background: #111827; border-color: #1f2937; }
    .dark .sektor-kort:hover { border-color: #3f8a63; }
    .dark .sk-navn { color: #f3f4f6; }
    .dark .sk-antall, .dark .sk-topp { color: #9ca3af; }
    .dark .sk-topp { border-color: #1f2937; }
    .dark .info-bar { background: rgba(63,138,99,0.12); border-color: rgba(63,138,99,0.4); color: #6fa98a; }
    .dark .info-bar strong { color: #f3f4f6; }
    .sektor-om { margin: 2rem 0 0.5rem; }
    .sektor-om h2 { font-size: 1.1rem; font-weight: 700; color: #111827; margin: 0 0 0.6rem; }
    .sektor-om p { font-size: 0.92rem; line-height: 1.65; color: #374151; margin: 0 0 0.8rem; }
    .dark .sektor-om h2 { color: #f3f4f6; }
    .dark .sektor-om p { color: #d1d5db; }
    .updated { font-size: 0.78rem; color: #6b7280; text-align: right; margin-top: 1rem; }
    .dark .updated { color: #9ca3af; }
"""


# Ordene på en sektorside. engelsk.SEKTORSIDE_EN har de samme nøklene, så
# begge språk bygges av sektorside_innhold() (26.12.2026).
SEKTORSIDE_NB = {
    "tabell": lambda: TETT_NB,
    "h1": lambda s: f"{s}-aksjer med utbytte",
    "sub": lambda s, n: f"{n} norske {s.lower()}-aksjer på Oslo Børs. Sortert etter direkteavkastning.",
    "ruter": ("Aksjer", "Snitt yield", "Høyeste yield"), "ruter_navn": "Sektoren i tall",
    "hopp": lambda s: f"Les om hva som driver utbyttet i {s}",
    "tabellnavn": lambda s: f"{s}-aksjer",
    "analyse": lambda s, i_sektor, alle: _sektor_analyse(s, i_sektor, alle),
    "pst": lambda x: _pst(x, 1),
    "merke": lambda a: rangering_merke(a),
    "artikkel": lambda s: {
        "Finans": ('Les mer: <a href="/artikler/sparebanker-oslo-bors/">hvorfor utbyttet fra sparebankene er '
                   'stabilt</a>.'),
        "Shipping": ('Les mer: <a href="/artikler/norske-shippingaksjer/">hvorfor utbyttet fra shippingselskapene '
                     'svinger, og hva du kan se på i stedet for P/E</a>.'),
    }.get(s, ""),
    # Appen finnes bare på norsk.
    "cta": '  <div class="cta"><a href="/app/">Åpne full app med filtrering og porteføljekalkulator →</a></div>\n',
    "oppdatert": lambda: sist_oppdatert_html(),
}


def sektorside_innhold(sektor, i_sektor, alle, i_dag, kurs, priser, brod_html, o):
    """Innholdet i <main> på /aksjer/sektor/{slug}/ og /en/stocks/sectors/{slug}/.

    Tallrutene og hele tabellen først, så teksten (designrunde 4). Merket
    (rangering_merke()) forklarer hvorfor aksjen ikke teller i «Høyeste yield»
    og spennet (i_rangering()), og står der frekvensen står.
    """
    tett = o["tabell"]()
    aksjer = sorted(i_sektor, key=lambda a: a.get("utbytte_yield") or 0, reverse=True)
    snitt = sektor_snitt_yield(aksjer)
    hoyest = max([a.get("utbytte_yield") or 0 for a in aksjer if i_rangering(a)] or [0])
    analyse = o["analyse"](sektor, aksjer, alle)
    r = o["ruter"]
    ruter = tallruter_html([
        (r[0], str(len(aksjer))),
        (r[1], o["pst"](snitt) if snitt else "—"),
        (r[2], o["pst"](hoyest) if hoyest else "—"),
    ], o["ruter_navn"])
    tabell = tett_tabell(
        [tett_rad(a, i_dag, (kurs or {}).get(a["ticker"]), priser, merke=o["merke"](a), ordbok=tett)
         for a in aksjer if _TICKER_RE.match(a.get("ticker") or "")],
        o["tabellnavn"](sektor), klasse="tett-stablet", ordbok=tett)
    artikkel = o["artikkel"](sektor)
    return f"""  {brod_html}
  <h1 class="side-h1">{_sektor_ikon(sektor, klasse="h1-ikon")}{o["h1"](sektor)}</h1>
  <p class="sub">{o["sub"](sektor, len(aksjer))}</p>
  {ruter}
  {sektor_hopp_lenke(o["hopp"](sektor), analyse)}
{tabell}
  {tett["kilde"]}
{analyse}
{f'  <p class="les">{artikkel}</p>' if artikkel else ""}
{o["cta"]}{o["oppdatert"]()}"""


# Stilen til sektorsidene, på begge språk.
SEKTORSIDE_CSS = """    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Inter", system-ui, -apple-system, sans-serif; line-height: 1.6; }
    a { color: #2f7352; text-decoration: none; }
    a:hover { text-decoration: underline; }
    .wrap { max-width: 56rem; margin: 0 auto; padding: 1.5rem 1rem 3rem; }
    h1 { margin-bottom: 0.5rem; }
    /* Ikonet i overskriften er dekorativt (aria-hidden) og skal stå på samme
       linje som teksten uten å dra opp linjehøyden. */
    .h1-ikon { width: 1.5rem; height: 1.5rem; vertical-align: -0.18em;
                margin-right: 0.5rem; color: #2f7352; }
    .dark .h1-ikon { color: #6fa98a; }
    .sub { margin-bottom: 1.5rem; font-size: 0.95rem; }
    .sektor-analyse { margin: 0 0 2rem; }
    .sektor-analyse h2 { font-size: 1.15rem; font-weight: 700; margin: 1.75rem 0 0.6rem; }
    .sektor-analyse p { margin: 0 0 0.9rem; line-height: 1.75; font-size: 0.95rem; }
    /* Tabellen er den tette tabellen (tett_tabell(), .tett-* i style.css).
       Rammen ruller sideveis på mobil, og aksjen står fast til venstre. */
    .tett-kilde { margin-bottom: 1.5rem; }
    .cta { margin-top: 1.5rem; text-align: center; }
    .cta a { display: inline-block; background: #2f7352; color: #fff !important; font-weight: 600; padding: 0.65rem 1.5rem; border-radius: 0.5rem; text-decoration: none; }
    .cta a:hover { background: #275f45; }
    .updated { font-size: 0.78rem; text-align: right; margin-top: 1rem; }

    body { background: #f9fafb; color: #111827; }
    .sub { color: #6b7280; }
    .updated { color: #6b7280; }

    .dark body { background: #030712; color: #f3f4f6; }
    .dark .sub { color: #9ca3af; }
    .dark .updated { color: #9ca3af; }
    .dark a { color: #6fa98a; }
    .dark .cta a { background: #2f7352; color: #fff !important; }
"""


def generer_sektorsider(aksjer, root_dir):
    """Genererer én HTML-oversiktsside per sektor under aksjer/sektor/{slug}/index.html."""
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    sektor_dir = os.path.join(root_dir, "aksjer", "sektor")
    os.makedirs(sektor_dir, exist_ok=True)

    from collections import defaultdict
    sektorer = defaultdict(list)
    for a in aksjer:
        if a.get("sektor"):
            sektorer[a["sektor"]].append(a)

    try:
        from zoneinfo import ZoneInfo
        i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
    except ImportError:
        i_dag = datetime.date.today()
    kurs, priser = tett_kursdata(aksjer, root_dir)

    generert = []
    for sektor, aksjer_i_sektor in sorted(sektorer.items()):
        slug = _sektor_slug(sektor)
        aksjer_sortert = sorted(aksjer_i_sektor, key=lambda x: x.get("utbytte_yield", 0), reverse=True)
        snitt_yield = sektor_snitt_yield(aksjer_sortert)
        en_sti = engelsk_sektor_sti(sektor)

        meta_desc = (f"{len(aksjer_sortert)} norske {sektor.lower()}-aksjer på Oslo Børs. "
                     f"Snittyielden blant dem som betaler utbytte er {_pst(snitt_yield, 1)}. "
                     f"Se yield, ex-dato og historikk på exday.no."
                     if snitt_yield else
                     f"{len(aksjer_sortert)} norske {sektor.lower()}-aksjer på Oslo Børs. "
                     f"Se yield, ex-dato og historikk på exday.no.")

        brod_html, brod_ld = brodsmule(sti_sektor(sektor))
        json_ld = json.dumps({
            "@context": "https://schema.org",
            "@graph": [
                brod_ld,
                {
                    "@type": "ItemList",
                    "name": f"{sektor}-aksjer med utbytte på Oslo Børs",
                    "description": meta_desc,
                    "url": f"https://exday.no/aksjer/sektor/{slug}/",
                    "numberOfItems": len(aksjer_sortert),
                    "itemListElement": [
                        {"@type": "ListItem", "position": i + 1, "url": f"https://exday.no/aksjer/{a['ticker']}/"}
                        for i, a in enumerate(aksjer_sortert)
                    ]
                }
            ]
        }, ensure_ascii=False)

        html = f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
{ADSENSE_HEAD}
  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>{sektor}-aksjer med utbytte | Oslo Børs | exday.no</title>
  <meta name="description" content="{meta_desc}"/>
  <link rel="canonical" href="https://exday.no/aksjer/sektor/{slug}/"/>{engelsk_hreflang(f"/aksjer/sektor/{slug}/", en_sti) if en_sti else ""}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{sektor}-aksjer med utbytte – exday.no"/>
  <meta property="og:description" content="{meta_desc}"/>
  <meta property="og:url" content="https://exday.no/aksjer/sektor/{slug}/"/>
  <meta property="og:type" content="website"/>
  <meta property="og:image" content="https://exday.no/assets/og-bilde.png"/>
  <meta property="og:image:width" content="1200"/>
  <meta property="og:image:height" content="630"/>
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{sektor}-aksjer med utbytte – exday.no"/>
  <meta name="twitter:description" content="{meta_desc}"/>
  <meta name="twitter:image" content="https://exday.no/assets/og-bilde.png"/>
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <script>
    (function(){{
      var t = localStorage.getItem('tema');
      if (t !== 'light') {{
        document.documentElement.classList.add('dark');
      }}
    }})();
  </script>
  <style>
{SEKTORSIDE_CSS}  </style>
</head>
<body>
{_site_nav_html(f"/aksjer/sektor/{slug}/")}
<div class="wrap">
<main>
{sektorside_innhold(sektor, aksjer_i_sektor, aksjer, i_dag, kurs, priser, brod_html, SEKTORSIDE_NB)}
</main>
{STANDARD_FOOTER}
</div>
<script src="/assets/kurstabell.js" defer></script>
</body>
</html>"""

        slug_dir = os.path.join(sektor_dir, slug)
        os.makedirs(slug_dir, exist_ok=True)
        with open(os.path.join(slug_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)
        generert.append((slug, sektor, len(aksjer_sortert)))

    # Oversiktsside for alle sektorer, delt med /en/stocks/sectors/.
    brod_html, brod_ld = brodsmule(sti_sektorer())
    sektor_oversikt = f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
{ADSENSE_HEAD}
  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>Norske utbytteaksjer etter sektor | exday.no</title>
  <meta name="description" content="Finn norske utbytteaksjer på Oslo Børs sortert etter sektor — energi, finans, shipping, havbruk og mer."/>
  <link rel="canonical" href="https://exday.no/aksjer/sektor/"/>{engelsk_hreflang("/aksjer/sektor/", "/en/stocks/sectors/") if any(engelsk_sektorside(s) for s in sektorer) else ""}
  <meta property="og:title" content="Norske utbytteaksjer etter sektor | exday.no"/>
  <meta property="og:description" content="Finn norske utbytteaksjer på Oslo Børs sortert etter sektor — energi, finans, shipping, havbruk og mer."/>
  <meta property="og:url" content="https://exday.no/aksjer/sektor/"/>
  <meta property="og:type" content="website"/>
  <meta property="og:image" content="https://exday.no/assets/og-bilde.png"/>
  <meta property="og:image:width" content="1200"/>
  <meta property="og:image:height" content="630"/>
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  {brodsmule_ld_script(brod_ld)}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <script>
    (function(){{
      var t = localStorage.getItem('tema');
      if (t !== 'light') {{
        document.documentElement.classList.add('dark');
      }}
    }})();
  </script>
  <style>
{SEKTOROVERSIKT_CSS}  </style>
</head>
<body>

{_site_nav_html("/aksjer/sektor/")}

<div class="wrap">
<main>
{sektoroversikt_innhold(sektorer, brod_html, SEKTOROVERSIKT_NB)}
</main>
{STANDARD_FOOTER}
</div>

</body>
</html>"""

    with open(os.path.join(sektor_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(sektor_oversikt)

    print(f"Genererte {len(generert)} sektorsider under aksjer/sektor/")


def _toppliste_analyse(slug, topp, alle, o=NB):
    """Analysetekst for en toppliste, bygget fra denne kjøringens tall, på begge språk.

    En liste sortert på ett tall trenger forbeholdet som hører til: den høyeste
    yielden er ikke den beste aksjen, og en toppliste uten den konteksten er akkurat
    den «thin content» AdSense beskriver. Tall skrevet inn i teksten ville frosset ved
    neste kursendring, så alt regnes ut her.
    """
    import statistics

    def yld(a):
        return a.get("utbytte_yield") or 0

    n = len(topp)
    alle_y = [yld(a) for a in alle if yld(a) > 0]
    median = o.pst(statistics.median(alle_y) if alle_y else 0, 2)
    if slug == "hoyest-utbytte":
        # payout_ratio == 0 er UKJENT, ikke lavt; se CLAUDE.md.
        ukjent = sum(1 for a in topp if not a.get("payout_ratio"))
        over100 = sum(1 for a in topp if (a.get("payout_ratio") or 0) > 100)
        tittel = o("Hva en høy yield faktisk betyr")
        avsnitt = [
            o("Direkteavkastning er utbytte delt på kurs. Tallet stiger derfor like gjerne fordi kursen faller "
              "som fordi utbyttet øker, og en aksje som skiller seg kraftig fra medianen på Oslo Børs ({median}) "
              "er først og fremst et spørsmål: hva er det markedet priser inn som du ennå ikke har sett?",
              median=median),
            o("Av de {n} aksjene på denne listen deler {over100} ut mer enn de tjener, og for {ukjent} viser vi "
              "ingen payout ratio, fordi selskapet gikk med underskudd, tjente nesten ingenting eller mangler "
              "inntjeningstall. Til sammen er det {svake} av {n} der utbetalingsgraden ikke bekrefter at utbyttet "
              "er bærekraftig.", n=n, over100=over100, ukjent=ukjent, svake=ukjent + over100)
            if ukjent + over100 else
            o("Alle {n} aksjene på listen har kjent utbetalingsgrad under 100\u00a0%, noe som er uvanlig for en "
              "høy-yield-liste.", n=n),
            o("Av dem har {lange} betalt utbytte i ti år eller mer. Kort historikk er ikke i seg selv et "
              "faresignal, men det betyr at selskapet ikke er sett gjennom en nedtur ennå.",
              lange=sum(1 for a in topp if (a.get("ar_med_utbytte") or 0) >= 10)),
            o("Vær særlig oppmerksom på engangsutbetalinger. Et selskap som selger virksomheten sin og deler ut "
              "pengene, får en yield som ser spektakulær ut i tolv måneder og deretter forsvinner. Kjennetegnet "
              "er at ett år stikker kraftig opp i utbyttehistorikken mens de andre ligger flatt."),
        ]
        artikkel = o.artikkel("/artikler/hva-er-direkteavkastning/")
        if artikkel:
            avsnitt.append(o('Hvorfor nettsteder viser ulik yield for den samme aksjen, og hvordan exday.no regner: '
                             '<a href="{url}">hva er direkteavkastning?</a>', url=artikkel))
    elif slug == "utbyttevekst":
        topp_y = [yld(a) for a in topp if yld(a) > 0]
        tittel = o("Slik leser du utbyttevekst")
        avsnitt = [
            o("Tallet er årlig gjennomsnittlig vekst (CAGR) i utbetalt utbytte over fem hele år. Det måler hvor "
              "raskt utbetalingen har økt. Det sier ikke hvor mye du får i dag, og ikke om veksten kan fortsette."),
            o("Den viktigste fellen er utgangspunktet. Et selskap som kuttet utbyttet kraftig for fem år siden og "
              "siden har hentet seg inn, får en enorm CAGR uten å ha gjort annet enn å komme tilbake dit det var. "
              "Sjekk derfor alltid hele utbyttehistorikken, ikke bare vekstprosenten: en jevn stigning er noe helt "
              "annet enn en V-formet gjenoppretting."),
            o("Legg også merke til at høy vekst og høy yield sjelden opptrer sammen. Et selskap som allerede deler "
              "ut det meste av overskuddet, har lite igjen å øke med. Medianen i dagens yield på denne listen er "
              "{liste}, mot {median} for børsen samlet. Det er prisen for veksten.",
              liste=o.pst(statistics.median(topp_y) if topp_y else 0, 2), median=median),
            o("For en langsiktig portefølje er det ofte vekstlisten som betyr mest. En aksje som gir 3\u00a0% i dag "
              "og øker utbyttet 10\u00a0% i året, passerer en aksje som gir 7\u00a0% og står stille. Det tar bare "
              "tid."),
        ]
    elif slug == "konsistente-utbytteaksjer":
        sektorer = {}
        for a in topp:
            s = a.get("sektor") or "Ukjent"
            sektorer[s] = sektorer.get(s, 0) + 1
        storst, antall = max(sektorer.items(), key=lambda x: x[1])
        tittel = o("Hvorfor konsistens er verdt å måle")
        avsnitt = [
            o("Denne listen teller hvor mange år på rad selskapet har betalt utbytte. Ett år uten utbytte "
              "nullstiller rekken, også for et selskap med lang historikk ellers. Det er det enkleste målet på om "
              "et selskap prioriterer utbyttet gjennom både gode og dårlige år, og for en utbytteinvestor er det "
              "ofte mer relevant enn nivået på yielden akkurat nå."),
            o("Et selskap som har betalt utbytte tjue år på rad, har gjort det gjennom finanskrisen, oljeprisfallet "
              "i 2014–2016 og pandemien. Derfor står noen kjente utbyttenavn lavere enn man skulle tro: flere holdt "
              "igjen utbyttet i 2009 eller 2020. Det er ingen garanti for at det fortsetter, men det sier noe om "
              "hvordan styret prioriterer når det strammer seg til."),
            o("Legg merke til konsentrasjonen: {antall} av de {n} aksjene her hører til {sektor}. Det er ikke "
              "tilfeldig. Forretningsmodeller med jevn og forutsigbar inntjening tåler et fast utbytte, mens "
              "sykliske selskaper må justere. Bygger du portefølje ut fra denne listen alene, blir du derfor lite "
              "spredt.", antall=antall, n=n, sektor=o.sektor(storst)),
            o("Merk også at konsistens og høy yield er to forskjellige ting. {under} av de {n} aksjene her gir under "
              "børsmedianen på {median}. Du betaler for forutsigbarheten.",
              under=sum(1 for a in topp if 0 < yld(a) < (statistics.median(alle_y) if alle_y else 0)), n=n,
              median=median),
        ]
    else:  # lavest-payout
        tittel = o("Hva lav payout ratio forteller")
        avsnitt = [
            o("Payout ratio er utbytte delt på resultat per aksje. Lav utbetalingsgrad betyr at selskapet beholder "
              "mesteparten av overskuddet, og at det har rom til å opprettholde utbyttet selv om inntjeningen "
              "faller."),
            o("Et selskap som deler ut 30\u00a0% av overskuddet, kan halvere inntjeningen og fortsatt betale det "
              "samme. Et som deler ut 95\u00a0%, har ingen slik buffer. Det er hele poenget med å se på tallet."),
            o("Listen inneholder bare selskaper med kjent payout ratio mellom 0 og 100\u00a0%. Selskaper med "
              "underskudd eller uten inntjeningstall er holdt utenfor med vilje. Et blankt felt betyr ukjent, ikke "
              "lavt."),
            o("Baksiden er at lav payout og høy yield sjelden følges ad. Skal du bruke listen praktisk, se den "
              "sammen med dagens yield: en aksje med lav utbetalingsgrad og yield nær børsmedianen på {median} er "
              "som regel et mer holdbart utgangspunkt enn toppen av høy-yield-listen.", median=median),
        ]

    avsnitt_html = "\n  ".join(f"<p>{x}</p>" for x in avsnitt)
    return f"""
  <div class="liste-analyse les">
  <h2>{tittel}</h2>
  {avsnitt_html}
  </div>
"""


# Hvilke aksjer som står på hver toppliste, felles for de norske og de
# engelske topplistene (engelsk.py), så de to aldri viser forskjellige aksjer.
# (filter, sorteringsnøkkel, synkende)
TOPPLISTE_REGLER = {
    "hoyest-utbytte": (lambda a: a.get("utbytte_yield", 0) > 0,
                       lambda a: a.get("utbytte_yield", 0), True),
    "utbyttevekst": (lambda a: (vekst_5ar_vist(a) or 0) > 0,
                     lambda a: a.get("utbytte_vekst_5ar", 0), True),
    "konsistente-utbytteaksjer": (lambda a: _stabile_ar(a) > 0,
                                  lambda a: (_stabile_ar(a), a.get("utbytte_yield") or 0), True),
    "lavest-payout": (lambda a: 0 < a.get("payout_ratio", 0) < 100,
                      lambda a: a.get("payout_ratio", 0), False),
}
TOPPLISTE_ANTALL = 20


def toppliste_utvalg(aksjer, slug, n=TOPPLISTE_ANTALL):
    """De n første aksjene på topplisten `slug`, bare aksjer i_rangering()."""
    filt, nokkel, synkende = TOPPLISTE_REGLER[slug]
    return sorted([a for a in aksjer if filt(a) and i_rangering(a)],
                  key=nokkel, reverse=synkende)[:n]


def engelsk_toppliste_sti(slug):
    """/en/stocks/{engelsk slug}/ for topplisten."""
    import engelsk
    return engelsk.url_toppliste_en(slug)


# Overskrifter, målekolonne og ruter for hver liste. engelsk.TOPPLISTER_EN har de samme
# listene og nøklene.
TOPPLISTER_NB = {
    "hoyest-utbytte": {
        "tittel": "Aksjer med høyest utbytte på Oslo Børs", "h1": "Aksjer med høyest utbytte",
        "beskr": "De {n} norske aksjene med høyest utbytteyield på Oslo Børs akkurat nå. Oppdatert daglig.",
        "sub": "Sortert etter direkteavkastning (utbytteyield), høyest først.",
        "maal": None,
        "ruter": [("Snitt yield", lambda t: _pst(sum(a["utbytte_yield"] for a in t) / len(t), 1)),
                  ("Høyeste yield", lambda t: _pst(t[0]["utbytte_yield"], 2))],
    },
    "utbyttevekst": {
        "tittel": "Norske aksjer med best utbyttevekst siste 5 år", "h1": "Aksjer med best utbyttevekst",
        "beskr": "De {n} norske aksjene med sterkest utbyttevekst siste 5 år på Oslo Børs. CAGR beregnet fra "
                 "historiske utbyttedata.",
        "sub": "Sortert etter gjennomsnittlig årlig utbyttevekst siste 5 år (CAGR).",
        "maal": ("Vekst 5 år", lambda a: f'+{_pst(a["utbytte_vekst_5ar"], 1)}/år'),
        "ruter": [("Snitt vekst", lambda t: f'+{_pst(sum(a["utbytte_vekst_5ar"] for a in t) / len(t), 1)}/år'),
                  ("Høyeste vekst", lambda t: f'+{_pst(t[0]["utbytte_vekst_5ar"], 1)}/år')],
    },
    "konsistente-utbytteaksjer": {
        "tittel": "Mest konsistente utbytteaksjer på Oslo Børs", "h1": "Mest konsistente utbytteaksjer",
        "beskr": "De {n} norske aksjene som har betalt utbytte flest år på rad. Konsistens er et sentralt kriterium "
                 "for utbytteinvestorer.",
        "sub": "Sortert etter antall år på rad med utbytte, lengst rekke først. Et år uten utbytte bryter rekken.",
        "maal": ("År på rad", lambda a: f"{_stabile_ar(a)} år"),
        "ruter": [("Snitt år", lambda t: f"{_nf(sum(_stabile_ar(a) for a in t) / len(t), 0)} år"),
                  ("Lengst rekke", lambda t: f"{_stabile_ar(t[0])} år")],
    },
    "lavest-payout": {
        "tittel": "Aksjer med lavest payout ratio – bærekraftig utbytte", "h1": "Aksjer med lavest payout ratio",
        "beskr": "De {n} norske aksjene med lavest payout ratio på Oslo Børs. Lav payout betyr at selskapet beholder "
                 "mer av overskuddet og utbyttet er mer bærekraftig.",
        "sub": "Sortert etter payout ratio (andel av overskudd utbetalt som utbytte), lavest først.",
        "maal": ("Payout", lambda a: _pst(a["payout_ratio"], 0)),
        "ruter": [("Snitt payout", lambda t: _pst(sum(a["payout_ratio"] for a in t) / len(t), 0)),
                  ("Laveste payout", lambda t: _pst(t[0]["payout_ratio"], 0))],
    },
}

TOPPLISTE_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: "Inter", system-ui, -apple-system, sans-serif; line-height: 1.6; }
a { color: #2f7352; text-decoration: none; }
a:hover { text-decoration: underline; }
/* 1100 px som /aksjer/: den tette tabellen har en kolonne mer enn på
   sektorsidene. Teksten holdes til lesebredden av .les. */
.wrap { max-width: 1100px; margin: 0 auto; padding: 1.5rem 1rem 3rem; }
.tett-kilde { margin-bottom: 0.5rem; }
h1 { margin-bottom: 0.5rem; }
.sub { margin-bottom: 1.5rem; font-size: 0.95rem; }
.liste-analyse { margin: 0 0 1.75rem; }
.liste-analyse h2 { font-size: 1.15rem; font-weight: 700; margin: 1.75rem 0 0.6rem; }
.liste-analyse p { margin: 0 0 0.9rem; line-height: 1.75; font-size: 0.95rem; }
.cta { margin-top: 2rem; border-radius: 0.75rem; padding: 1.25rem; text-align: center; border: 1px solid; }
.cta a { display: inline-block; background: #2f7352; color: #fff !important; font-weight: 600; padding: 0.65rem 1.5rem; border-radius: 0.5rem; margin-top: 0.5rem; text-decoration: none; }
.cta a:hover { background: #275f45; }
.relatert { margin-top: 2rem; }
.relatert h2 { font-size: 1rem; font-weight: 600; margin-bottom: 0.75rem; }
.relatert ul { list-style: none; display: flex; flex-wrap: wrap; gap: 0.5rem; }
.relatert li a { display: flex; align-items: center; min-height: 2.75rem; border-radius: 0.5rem; padding: 0 0.85rem; font-size: 0.85rem; border: 1px solid; text-decoration: none; }
.updated { font-size: 0.78rem; text-align: right; margin-top: 1rem; }

body { background: #f9fafb; color: #111827; }
.sub { color: #6b7280; }
.cta { background: #f3f7f5; border-color: #c6dccf; }
.relatert h2 { color: #374151; }
.relatert li a { background: #fff; border-color: #e5e7eb; color: #374151; }
.relatert li a:hover { border-color: #2f7352; color: #275f45; }
.updated { color: #6b7280; }

.dark body { background: #030712; color: #f3f4f6; }
.dark .sub { color: #9ca3af; }
.dark a { color: #6fa98a; }
.dark .cta { background: #0f251b; border-color: #214d39; }
.dark .cta a { background: #2f7352; }
.dark .relatert h2 { color: #d1d5db; }
.dark .relatert li a { background: #111827; border-color: #1f2937; color: #d1d5db; }
.dark .relatert li a:hover { border-color: #6fa98a; color: #6fa98a; }
.dark .updated { color: #9ca3af; }
"""


def toppliste_innhold(slug, cfg, topp, alle, tabell, kilde, smule, andre, o=NB):
    """Alt i <main> på en toppliste, på begge språk. `andre` er [(adresse, navn)]."""
    ruter = [(o("Aksjer"), str(len(topp)))] + [(navn, f(topp)) for navn, f in cfg["ruter"]]
    lenker = "".join(f'<li><a href="{u}">{html.escape(n)}</a></li>' for u, n in andre)
    return f"""  {smule}
  <h1 class="side-h1">{html.escape(cfg["h1"])}</h1>
  <p class="sub">{html.escape(cfg["sub"])}</p>
  {tallruter_html(ruter, o("Listen i tall"))}
{_toppliste_analyse(slug, topp, alle, o)}
{tabell}
  {kilde}
  <div class="cta">
    <p>{o("Se yield, ex-dato og nøkkeltall for alle aksjer")}</p>
    {o('<a href="/">Åpne exday.no →</a>')}
  </div>
  <div class="relatert">
    <h2>{o("Andre topplister")}</h2>
    <ul>{lenker}</ul>
  </div>
{o.sist_oppdatert({})}"""


def generer_topplistesider(aksjer, root_dir):
    """Genererer 4 statiske SEO-sider for kuraterte topplister."""

    try:
        from zoneinfo import ZoneInfo
        i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
    except ImportError:
        i_dag = datetime.date.today()
    kurs, priser = tett_kursdata(aksjer, root_dir)
    for slug, cfg in TOPPLISTER_NB.items():
        topp = toppliste_utvalg(aksjer, slug)

        if not topp:
            continue

        n = len(topp)
        en_sti = engelsk_toppliste_sti(slug)
        desc = cfg["beskr"].format(n=n)
        # Den tette tabellen fra forsiden, /aksjer/ og sektorsidene (06.12.2026),
        # med plassering og listens egen målekolonne.
        maal = cfg["maal"]
        liste_tabell = tett_tabell(
            [tett_rad(a, i_dag, kurs.get(a["ticker"]), priser, rang=i,
                      maal=(maal[1](a) if maal else None))
             for i, a in enumerate(topp, 1)],
            cfg["h1"], maal=(maal[0] if maal else None))
        brod_html, brod_ld = brodsmule(sti_aksjer() + [(cfg["h1"], f"/aksjer/{slug}/")])
        innhold = toppliste_innhold(slug, cfg, topp, aksjer, liste_tabell, TETT_NB["kilde"], brod_html,
                                    [(f"/aksjer/{s}/", c["h1"]) for s, c in TOPPLISTER_NB.items() if s != slug])
        json_ld = json.dumps({
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": cfg["tittel"],
            "description": desc,
            "url": f"https://exday.no/aksjer/{slug}/",
            "numberOfItems": n,
        }, ensure_ascii=False)

        side = f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
{ADSENSE_HEAD}
  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>{cfg['tittel']} | exday.no</title>
  <meta name="description" content="{desc}"/>
  <link rel="canonical" href="https://exday.no/aksjer/{slug}/"/>{engelsk_hreflang(f"/aksjer/{slug}/", en_sti)}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{cfg['tittel']} | exday.no"/>
  <meta property="og:description" content="{desc}"/>
  <meta property="og:url" content="https://exday.no/aksjer/{slug}/"/>
  <meta property="og:type" content="website"/>
  <meta property="og:image" content="https://exday.no/assets/og-bilde.png"/>
  <meta property="og:image:width" content="1200"/>
  <meta property="og:image:height" content="630"/>
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{cfg['tittel']} | exday.no"/>
  <meta name="twitter:description" content="{desc}"/>
  <meta name="twitter:image" content="https://exday.no/assets/og-bilde.png"/>
  <script type="application/ld+json">{json_ld}</script>
  {brodsmule_ld_script(brod_ld)}
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <script>
    (function(){{
      var t = localStorage.getItem('tema');
      if (t !== 'light') {{
        document.documentElement.classList.add('dark');
      }}
    }})();
  </script>
  <style>{TOPPLISTE_CSS}</style>
</head>
<body>
{_site_nav_html(f"/aksjer/{slug}/")}
<div class="wrap">
<main>
{innhold}
</main>
{STANDARD_FOOTER}
</div>
<script src="/assets/kurstabell.js" defer></script>
</body>
</html>"""

        slug_dir = os.path.join(root_dir, "aksjer", slug)
        os.makedirs(slug_dir, exist_ok=True)
        with open(os.path.join(slug_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(side)

    print(f"Genererte {len(TOPPLISTER_NB)} topplistesider under aksjer/{{slug}}/")


# ─── Rapportkalender ────────────────────────────────────────────────────────
# Utbyttedatoer annonseres nesten alltid sammen med en kvartals- eller
# årsrapport, så rapportdatoen er den ledende indikatoren. Forskjellen i
# dekning er dramatisk: 141 selskaper har en kjent rapportdato mot 11 med en
# bekreftet ex-dato, så dette er en søkeflate vi kan fylle i dag, mens
# utbyttekalenderen står nesten tom elleve måneder i året.

def markedsplass_tekst(aksjer):
    """«Oslo Børs og Euronext Growth» når utvalget har aksjer på begge, ellers
    «Oslo Børs». Speiler markedsplassTekst() i assets/ui.js."""
    growth = any("growth" in str(a.get("bors") or "").lower() for a in aksjer)
    return "Oslo Børs og Euronext Growth" if growth else "Oslo Børs"


def _rapportkalender_analyse(kommende, per_maaned, aksjer, o=NB):
    """Teksten over tabellene, regnet ut fra denne kjøringens tall. Lagres aldri."""
    if not kommende:
        return ""
    ant = len(kommende)
    tickere = {h["ticker"] for h in kommende}
    travleste = max(per_maaned, key=lambda k: len(per_maaned[k]))
    topp_to = sorted(per_maaned.items(), key=lambda kv: len(kv[1]), reverse=True)[:2]
    i_topp_to = sum(len(v) for _, v in topp_to)
    # Månedene nevnes i kalenderrekkefølge. «november og oktober» leses som en feil
    # selv når tallene bak er riktige.
    if len(per_maaned) > 1:
        spredning = o("{antall} av dem ({andel}) faller i {maaneder}, og {travleste} alene har {n}.",
                      antall=i_topp_to, andel=o.pst(i_topp_to / ant * 100, 0),
                      maaneder=o.maaneder([m for _, m in sorted(k for k, _ in topp_to)]),
                      travleste=o.maaned(travleste[1]), n=len(per_maaned[travleste]))
    else:
        spredning = o("Alle faller i {maaned}.", maaned=o.maaned(travleste[1]))
    sekt = {}
    for h in per_maaned[travleste]:
        s = (h.get("_aksje") or {}).get("sektor")
        if s:
            sekt[s] = sekt.get(s, 0) + 1
    if sekt:
        s_navn, s_ant = max(sekt.items(), key=lambda kv: kv[1])
        if s_ant >= 3:
            spredning += " " + o("Den største enkeltgruppen den måneden er {sektor} med {n} rapporter.",
                                 sektor=o.sektor(s_navn), n=s_ant)
    deler = [
        (o("Rapportsesongen akkurat nå"), [
            o("Vi kjenner {antall} rapportdatoer for {selskaper} selskaper på {markedsplass}. {spredning} "
              "Rapportsesongen på Oslo Børs er kort og tett: børsen går fra nesten ingen meldinger til over hundre "
              "på noen uker, og så stille igjen.", antall=ant, selskaper=len(tickere), spredning=spredning,
              markedsplass=o.markedsplass([a for a in aksjer if a.get("ticker") in tickere]))]),
        (o("Hvorfor rapportdatoen betyr mer enn ex-datoen"), [
            o("Et selskap annonserer sjelden utbyttet sitt alene. Beløpet, ex-datoen og utbetalingsdatoen kommer som "
              "regel i samme melding som kvartals- eller årsresultatet. Derfor er rapportdatoen den datoen som "
              "forteller deg noe om <em>framtiden</em>, mens ex-datoen bare bekrefter noe som allerede er bestemt."),
            o('Forskjellen i dekning viser det tydelig: {betaler} selskaper i oversikten betaler utbytte, men bare '
              '{ex} har en bekreftet ex-dato akkurat nå. Resten venter på rapporten under. Vil du vite når neste '
              'utbytte sannsynligvis blir kjent, er det denne siden du skal følge, og ikke '
              '<a href="/utbyttekalender/">utbyttekalenderen</a>.',
              betaler=sum(1 for a in aksjer if (a.get("utbytte_yield") or 0) > 0),
              ex=sum(1 for a in aksjer if a.get("ex_dato")))]),
        (o("Hva du bør se etter"), [
            o('For en utbytteinvestor er det tre ting i en kvartalsrapport som avgjør om utbyttet holder: '
              'kontantstrømmen fra driften, gjeldsgraden, og hva selskapet selv sier om utbyttepolitikken. Et '
              'resultat som faller, er ikke i seg selv et faresignal, for mange norske selskaper betaler gjennom '
              'svake år. Men et selskap som betaler mer enn det tjener over tid, må enten låne eller kutte. '
              '<a href="/artikler/hva-er-payout-ratio/">Payout ratio</a> er det raskeste målet på hvor nær den '
              'grensen et selskap ligger.')]),
    ]
    return ('  <div class="liste-analyse les">\n'
            + "\n".join(f"    <h2>{h}</h2>\n" + "\n".join(f"    <p>{a}</p>" for a in av) for h, av in deler)
            + "\n  </div>")


def _rapport_faq(o=NB):
    """[(spørsmål, svar)], brukt både synlig og i FAQPage, ordrett likt. Ingen tall
    som kan drifte; de står i analysen over."""
    return [
        (o("Hva er en rapportkalender?"),
         o("En rapportkalender viser når selskapene på Oslo Børs legger fram kvartals- og årsresultater. Datoene "
           "kommer fra selskapenes egne finanskalendere, som meldes til børsen i forkant.")),
        (o("Når kommer kvartalsrapportene på Oslo Børs?"),
         o("Rapportsesongen er kort og tett. Fjerdekvartals- og årsresultatene kommer i februar, førstekvartal i "
           "april og mai, andrekvartal i juli og august, og tredjekvartal i oktober og november. Utenfor disse "
           "periodene er det svært få rapporter.")),
        (o("Hvorfor er rapportdatoen viktig for utbytte?"),
         o("Fordi utbyttet som regel annonseres i samme melding som resultatet. Beløp, ex-dato og utbetalingsdato "
           "blir kjent der. Rapportdatoen forteller deg derfor når neste utbytte sannsynligvis blir bestemt, mens "
           "ex-datoen bare bekrefter noe som allerede er vedtatt.")),
        (o("Er datoene bekreftet?"),
         o("Datoene er hentet fra selskapenes annonserte finanskalendere og er de samme som meldes til Oslo Børs. "
           "Selskapene kan likevel flytte en dato, og gjør det av og til. Er datoen kritisk for deg, bekreft mot "
           "selskapets egen investorside.")),
        (o("Betyr en svak kvartalsrapport at utbyttet kuttes?"),
         o("Ikke nødvendigvis. Mange norske selskaper betaler utbytte gjennom svake år, og et enkelt kvartal sier "
           "lite alene. Det som avgjør, er om selskapet over tid betaler mer enn det tjener, og hva det selv sier "
           "om utbyttepolitikken.")),
        (o("Hvor ofte oppdateres rapportkalenderen?"),
         o("Siden bygges på nytt hver gang datasettet oppdateres, flere ganger daglig på børsdager. Nye "
           "rapportdatoer kommer inn så snart selskapet har meldt dem.")),
    ]


def rapport_kommende(aksjer, i_dag):
    """(kommende, per_maaned) for rapportkalenderen, felles for den norske og
    den engelske (engelsk.py). Én gjeldende rapport_dato per selskap, i dag
    eller senere, sortert på dato og navn; per_maaned er {(år, mnd): [...]}."""
    i_dag_iso = i_dag.isoformat()
    kommende = sorted(
        ({"ticker": a["ticker"], "dato": a["rapport_dato"], "_aksje": a}
         for a in aksjer if a.get("rapport_dato") and a["rapport_dato"] >= i_dag_iso),
        key=lambda h: (h["dato"], h["_aksje"]["navn"]))
    per_maaned = {}
    for h in kommende:
        d = datetime.date.fromisoformat(h["dato"])
        per_maaned.setdefault((d.year, d.month), []).append(h)
    return kommende, per_maaned


RAPPORTKALENDER_EN = "/en/report-calendar/"


def rapportkalender_innhold(aksjer, i_dag, alle, smule, o=NB):
    """(innhold i <main>, FAQ-en) for rapportkalenderen på begge språk, eller None uten
    kommende datoer. `alle` er rapportoppsummeringene (kvartalsrapport.les_rapporter())."""
    kommende, per_maaned = rapport_kommende(aksjer, i_dag)
    if not kommende:
        return None
    seksjoner = ""
    for (y, m), hs in sorted(per_maaned.items()):
        rader = ""
        for h in hs:
            a, d = h["_aksje"], datetime.date.fromisoformat(h["dato"])
            yld, sektor = a.get("utbytte_yield") or 0, a.get("sektor") or ""
            rader += f"""
        <tr>
          {_liten_aksjecelle(a, o)}
          <td class="dag">{o.kort_dag(d)}</td>
          <td class="tall tett-yield">{o.pst(yld, 2) if yld > 0 else '—'}</td>
          <td>{o.dato(a.get('ex_dato'))}</td>
          <td{' class="tett-sektor"' if sektor else ''}>{o.sektorlenke(sektor) if sektor else '—'}</td>
        </tr>"""
        mnd = f"{o.maaned(m)} {y}"
        antall = o("én rapport") if len(hs) == 1 else o("{n} rapporter", n=len(hs))
        seksjoner += f"""
  <section id="mnd-{y}-{m:02d}">
    <h2>{mnd[0].upper() + mnd[1:]} <span class="antall">{antall}</span></h2>
    <div class="tabell-ramme tett-ramme">
    <table class="tett-tabell tabell-fast tett-stablet" aria-label="{o("Rapporter i {maaned}", maaned=mnd)}">
      <thead><tr><th scope="col">{o("Aksje")}</th><th scope="col" class="k-dato">{o("Rapport")}</th><th scope="col" class="tall k-yield">{o("Yield")}</th><th scope="col" class="k-ex">{o("Ex-dato")}</th><th scope="col" class="k-sektor">{o("Sektor")}</th></tr></thead>
      <tbody>{rader}
      </tbody>
    </table>
    </div>
  </section>"""
    hopp = "".join(f'<a href="#mnd-{y}-{m:02d}">{o.maaned(m)[:3]} {y}</a>' for y, m in sorted(per_maaned))
    faq = _rapport_faq(o)
    faq_html = "".join(f"""
    <details>
      <summary>{html.escape(sp)}</summary>
      <p>{html.escape(sv)}</p>
    </details>""" for sp, sv in faq)
    ruter = tallruter_html([
        (o("Kommende rapporter"), str(len(kommende))),
        (o("Selskaper"), str(len({h["ticker"] for h in kommende}))),
        (o("Måneder"), str(len(per_maaned)))], o("Rapportkalenderen i tall"))
    return f"""  {smule}
  <h1 class="side-h1">{o("Rapportkalender {aar}: kvartalsrapporter på Oslo Børs", aar=i_dag.year)}</h1>
  <p class="sub les">{o("Når legger selskapene fram tall? Alle kjente rapportdatoer for norske aksjer, måned for måned, med direkteavkastning og ex-dato ved siden av. Oppdateres daglig på børsdager.")}</p>
  {ruter}
  <nav class="hopp" aria-label="{o("Hopp til måned")}">{hopp}</nav>
{_rapportkalender_analyse(kommende, per_maaned, aksjer, o)}
{lag_nylig_framlagt(alle, aksjer, o=o)}
{seksjoner}
  <section id="faq" class="les">
    <h2>{o("Vanlige spørsmål om rapportkalenderen")}</h2>{faq_html}
  </section>
  <div class="cta">
    <p>{o("Se yield, utbyttehistorikk og nøkkeltall for hver aksje")}</p>
    {o('<a href="/">Åpne exday.no →</a>')}
  </div>
{o.sist_oppdatert({})}""", faq


RAPPORTKALENDER_CSS = """
*,*::before,*::after { box-sizing: border-box; }
body { margin:0; font-family: "Inter", system-ui,-apple-system,'Segoe UI',Roboto,sans-serif; line-height:1.6; background:#f9fafb; color:#111827; }
.wrap { max-width: 56rem; margin: 0 auto; padding: 1.25rem 1rem 2rem; }
h1 { margin:0 0 0.5rem; }
.sub { color:#6b7280; font-size:0.92rem; margin:0 0 1.25rem; }
.hopp { display:flex; flex-wrap:wrap; gap:0.4rem; margin-bottom:1.75rem; }
.hopp a { font-size:0.8rem; border:1px solid #e5e7eb; background:#fff; border-radius:9999px; padding:0.25rem 0.75rem; text-decoration:none; color:#374151; }
.hopp a:hover { border-color:#2f7352; color:#275f45; }
.liste-analyse h2 { font-size:1.15rem; font-weight:700; margin:1.75rem 0 0.6rem; }
.liste-analyse p { margin:0 0 0.9rem; line-height:1.75; font-size:0.95rem; }
section h2 { font-size:1.15rem; margin:2rem 0 0.6rem; }
.antall { font-size:0.78rem; font-weight:500; color:#6b7280; margin-left:0.4rem; }
/* Tabellene er tette aksjetabeller (.tett-tabell i style.css, 06.12.2026). */
details { border:1px solid #e5e7eb; background:#fff; border-radius:0.6rem; padding:0.85rem 1rem; margin-bottom:0.6rem; }
summary { font-weight:600; cursor:pointer; }
details p { margin:0.6rem 0 0; font-size:0.92rem; color:#4b5563; }
.cta { margin-top:2rem; border-radius:0.75rem; padding:1.25rem; text-align:center; border:1px solid #c6dccf; background:#f3f7f5; }
.cta a { display:inline-block; background:#2f7352; color:#fff !important; font-weight:600; padding:0.65rem 1.5rem; border-radius:0.5rem; margin-top:0.5rem; text-decoration:none; }
.cta a:hover { background:#275f45; }
.updated { font-size:0.78rem; text-align:right; margin-top:1rem; color:#6b7280; }
.nylig { list-style:none; padding:0; margin:0 0 1rem; border:1px solid #e5e7eb; background:#fff; border-radius:0.6rem; }
.nylig li { padding:0.5rem 0.75rem; border-top:1px solid #f3f4f6; font-size:0.9rem; }
.nylig li:first-child { border-top:0; }
.nylig .dag { display:inline-block; min-width:6.5rem; color:#6b7280; font-size:0.82rem; }
.alle-liste { list-style:none; padding:0; margin:0.75rem 0 0; columns:2 14rem; column-gap:1.5rem; font-size:0.9rem; }
.alle-liste li { break-inside:avoid; }
.alle-liste a { display:inline-flex; align-items:center; min-height:44px; }
a { color:#2f7352; }

.dark body { background:#030712; color:#f3f4f6; }
.dark .sub { color:#9ca3af; }
.dark a { color:#6fa98a; }
.dark .hopp a { background:#111827; border-color:#1f2937; color:#d1d5db; }
.dark .hopp a:hover { border-color:#6fa98a; color:#6fa98a; }
.hopp a { display:inline-flex; align-items:center; min-height:44px; border-width:7px 0; border-color:transparent; background-clip:padding-box; box-shadow:inset 0 0 0 1px #e5e7eb; }
.hopp a:hover { border-color:transparent; box-shadow:inset 0 0 0 1px #2f7352; }
.dark .hopp a { border-color:transparent; background-clip:padding-box; box-shadow:inset 0 0 0 1px #1f2937; }
.dark .hopp a:hover { border-color:transparent; box-shadow:inset 0 0 0 1px #6fa98a; }
details > summary { margin:-0.85rem -1rem; padding:0.85rem 1rem; }
.dark .antall, .dark .updated { color:#9ca3af; }
.dark details { background:#111827; border-color:#1f2937; }
.dark details p { color:#9ca3af; }
.dark .cta { background:#0f251b; border-color:#214d39; }
.dark .cta a { background:#2f7352; }
.dark .nylig { background:#111827; border-color:#1f2937; }
.dark .nylig li { border-color:#1f2937; }
.dark .nylig .dag { color:#9ca3af; }
"""


def generer_rapportkalender(aksjer, root_dir, i_dag=None):
    """Genererer /rapportkalender/ — statisk, ikke JS-bygget.

    Utbyttekalenderen fylles av JavaScript, og måtte derfor få et helt
    statisk forklaringsavsnitt for at søkemotorer skulle se noe annet enn
    «Laster kalender…». Denne siden slipper det problemet ved å bli skrevet
    ferdig av generatoren: radene er ekte HTML fra første byte.
    """
    i_dag = i_dag or datetime.date.today()
    # Kommende datoer kommer fra aksjer.json, som har én gjeldende rapport_dato per
    # selskap. hendelser.json samlet opp (ticker, dato)-par og ga Entra tolv rapporter
    # på tre måneder (05.09.2026).
    import kvartalsrapport as kr
    aar = i_dag.year
    brod_html, brod_ld = brodsmule([("Rapportkalender", "/rapportkalender/")])
    bygd = rapportkalender_innhold(aksjer, i_dag, kr.les_rapporter(root_dir), brod_html)
    if not bygd:
        print("  Rapportkalender: ingen kommende datoer, hopper over")
        return
    innhold, faq = bygd

    # Med « | exday.no» bak må dette holde seg innenfor ~60 tegn, ellers
    # klipper Google tittelen midt i domenenavnet.
    tittel = f"Rapportkalender {aar}: kvartalsrapporter Oslo Børs"
    desc = (f"Når legger selskapene på Oslo Børs fram kvartalstall? "
            f"Rapportkalender for norske utbytteaksjer, måned for måned. "
            f"Oppdateres daglig.")

    json_ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": tittel,
        "description": desc,
        "url": "https://exday.no/rapportkalender/",
        "publisher": {"@type": "Organization", "name": "exday.no", "url": "https://exday.no"},
    }, ensure_ascii=False)

    faq_ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": sp,
             "acceptedAnswer": {"@type": "Answer", "text": sv}}
            for sp, sv in faq
        ],
    }, ensure_ascii=False)


    html_ut = f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>

{ADSENSE_HEAD}

  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>{tittel} | exday.no</title>
  <meta name="description" content="{html.escape(desc, quote=True)}"/>
  <link rel="canonical" href="https://exday.no/rapportkalender/"/>{engelsk_hreflang("/rapportkalender/", RAPPORTKALENDER_EN)}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{tittel} | exday.no"/>
  <meta property="og:description" content="{html.escape(desc, quote=True)}"/>
  <meta property="og:url" content="https://exday.no/rapportkalender/"/>
  <meta property="og:type" content="website"/>
  <meta property="og:image" content="https://exday.no/assets/og-bilde.png"/>
  <meta property="og:image:width" content="1200"/>
  <meta property="og:image:height" content="630"/>
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{tittel} | exday.no"/>
  <meta name="twitter:description" content="{html.escape(desc, quote=True)}"/>
  <meta name="twitter:image" content="https://exday.no/assets/og-bilde.png"/>
  <script type="application/ld+json">{json_ld}</script>
  <script type="application/ld+json">{faq_ld}</script>
  {brodsmule_ld_script(brod_ld)}
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <script>
    (function(){{
      var t = localStorage.getItem('tema');
      if (t !== 'light') {{
        document.documentElement.classList.add('dark');
      }}
    }})();
  </script>
  <style>{RAPPORTKALENDER_CSS}</style>
</head>
<body>
{_site_nav_html("/rapportkalender/")}
<div class="wrap">
<main>
{innhold}
</main>
{STANDARD_FOOTER}
</div>
</body>
</html>"""

    mappe = os.path.join(root_dir, "rapportkalender")
    os.makedirs(mappe, exist_ok=True)
    with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_ut)
    print("Genererte rapportkalenderen")


# ── Kvartalsrapporter (2026-11-21) ──────────────────────────────────────────
# Rapport-agenten skriver en oppsummering av hver kvartalsrapport ut fra
# selskapets egen børsmelding, og `scripts/kvartalsrapport.py --skriv` lagrer
# den i data/rapporter/{TICKER}.json bare når hvert tall står i kilden. Her
# bygges sidene av dem:
#
# - /aksjer/{TICKER}/rapporter/ med alle oppsummerte rapporter for selskapet,
#   nyeste først. Én side per selskap, ikke per rapport: en side per rapport
#   ville vært tynne sider i hundrevis, mønsteret CLAUDE.md advarer mot under
#   «Breaking the template».
# - Boksen «Siste kvartalsrapport» på aksjesiden (lag_rapport_boks()).
# - «Nylig framlagt» på /rapportkalender/.
#
# Oppsummeringen er fast tekst om en rapport med dato. Den oppdateres ikke, og
# sier derfor alltid hvilken periode og hvilken dato den gjelder. Tallene på
# siden som endrer seg (neste ex-dato, kunngjort utbytte) hentes fra
# aksjer.json ved hver kjøring.

def _rapport_ord(periode):
    """«kvartalsrapport», «halvårsrapport» eller «årsrapport»."""
    p = periode or ""
    return "halvårsrapport" if "-H" in p else "årsrapport" if p.endswith("-AR") else "kvartalsrapport"


def rapporter_for(ticker, alle):
    """Oppsummeringene for tickeren, eller A-aksjens for en B-aksje (WWIB → WWI)."""
    return alle.get(ticker) or alle.get(_NEWSWEB_UTSTEDER_EKSTRA.get(ticker, "")) or []


def _rapport_side_ticker(ticker, alle):
    """Tickeren rapportsiden ligger under: A-aksjen for en B-aksje."""
    if alle.get(ticker):
        return ticker
    a = _NEWSWEB_UTSTEDER_EKSTRA.get(ticker)
    return a if a and alle.get(a) else None


AKSJE_FANER = (("oversikt", "Oversikt"), ("utbytte", "Utbytte"),
                ("nokkeltall", "Nøkkeltall"), ("faq", "FAQ"))


def lag_aksje_faner(ticker, rapportside=None, aktiv="oversikt"):
    """Fanemenyen på aksjesiden og på rapportsiden, så de to henger sammen.

    På aksjesiden (aktiv="oversikt") er fanene ankere på siden, og
    «Rapporter» lenker til /aksjer/{rapportside}/rapporter/ når selskapet har
    en oppsummering. På rapportsiden (aktiv="rapporter") går fanene tilbake
    til aksjesiden, og «Rapporter» er siden man står på.
    """
    paa_rapport = aktiv == "rapporter"
    lenker = []
    for sid, navn in AKSJE_FANER:
        href = f"/aksjer/{ticker}/#{sid}" if paa_rapport else f"#{sid}"
        kl = "ak-tab aktiv" if sid == aktiv else "ak-tab"
        lenker.append(f'<a href="{href}" class="{kl}">{navn}</a>')
    if rapportside:
        if paa_rapport:
            lenker.append('<a href="./" class="ak-tab aktiv" aria-current="page">Rapporter</a>')
        else:
            lenker.append(f'<a href="/aksjer/{rapportside}/rapporter/" class="ak-side">Rapporter</a>')
    return ('<nav class="ak-tabnav" id="ak-tabnav" aria-label="Sideseksjoner">\n    '
            + "\n    ".join(lenker) + "\n  </nav>")


_TUSEN_MELLOMROM = re.compile(r"\b(\d{1,3})((?: \d{3})+)\b")
_ENHET_MELLOMROM = re.compile(
    r"(?<=\d) (?=%|(?:mill|mrd)\.|(?:millioner|milliarder|kroner|kr|USD|NOK|EUR|SEK|DKK|"
    r"dollar|euro|tusen|prosent|prosentpoeng)\b)")


def _hardt_mellomrom(tekst):
    """«2 166 tusen» og «3,0 %» med hardt mellomrom, så tall og enhet ikke deles
    på to linjer. Agenten skriver vanlige mellomrom; siden ordner resten.

    Bare grupper som begynner med ett til tre sifre blir tusenskille, så
    «2026 120 millioner» (årstall foran et tall) står urørt.
    """
    t = _TUSEN_MELLOMROM.sub(lambda m: m.group(1) + m.group(2).replace(" ", "\u00a0"), tekst or "")
    return _ENHET_MELLOMROM.sub("\u00a0", t)


def _rt(tekst):
    """Tekst fra en oppsummering, klar for HTML: harde mellomrom, så escaping."""
    return html.escape(_hardt_mellomrom(tekst))


# Forklaringslinjen under overskriften på rapportsiden. Står bare på sider som
# viser «Forrige rapport» eller «Utvikling over tid», så sider med én rapport er
# uendret. Ingen tall, ingen yield, ingen kurs: teksten kan ikke gå ut på dato.
RAPPORT_FORKLARING = (
    "«Forrige rapport» er rapporten for perioden rett før. Endringen er regnet ut av oss, "
    "i prosentpoeng (pp) for prosent, og tar ikke hensyn til engangsposter. En strek i en "
    "celle betyr at tallet ikke står i oppsummeringen.")

# «Utvikling over tid» vises først når den har minst så mange rapporter. Med to
# rapporter står de samme tallene i «Forrige rapport»-kolonnen, og tabellen ville
# bare gjentatt dem (Q2-tallene sto tre ganger på MPCC, 25.11.2026).
SERIE_MIN_RAPPORTER = 3

# Kilden under rutene øverst på rapportsiden. Ingen tall, ingen dato: det er
# aksjesiden som sier når tallene sist ble hentet, og en dato her ville flyttet
# lastmod på alle rapportsidene ved hver datakjøring.
RAPPORT_RUTE_KILDE = (
    'Tallene i rutene kommer fra børsmeldinger til Oslo Børs og fra Yahoo Finance, '
    'og er beskrevet under <a href="/metode/">Metode og datakilder</a>. '
    '<a href="/aksjer/{ticker}/">Aksjesiden</a> viser når de sist ble hentet.')

# Stilen til kolonnene «Forrige rapport» og «Endring» og til «Utvikling over tid».
# Legges til sidens stilark bare når siden bruker dem. Alt er nøytralt: tall og
# endring står i tekstfarge, ingen grønn eller rød. Selve tabellene er
# `.data-tabell` i style.css (06.12.2026), med fast første kolonne.
RAPPORT_SAMMENLIGNING_CSS = """
    .tabell-forklaring { font-size:0.8rem !important; line-height:1.5 !important; color:#4b5563; margin:0.4rem 0 0.75rem !important; }
    .kol-rolle { display:block; }
    .kol-periode { display:block; font-weight:400; text-transform:none; letter-spacing:0; }
    /* position:relative er ikke pynt: `.sr-only` i endringen er position:absolute, og uten en plassert
       forelder i rammen står den ved den første plasserte forelderen utenfor, og siden får
       sideveis rulling når tabellen har flere kolonner enn skjermen (målt: 795 px ved 390). */
    .endring { display:block; position:relative; font-size:0.75rem; color:#4b5563; }
    .rapport-flere .endring { font-size:inherit; }
    .endring abbr { text-decoration:none; }
    .dark .endring { color:#9ca3af; }
    .dark .tabell-forklaring { color:#9ca3af; }
"""


def _rapport_endring_tekst(e):
    """«+30,2 %» eller «−1,6 pp» fra kr.endring(), eller "" uten endring.

    Norsk format: komma, tusenskille og pluss eller minus (U+2212) foran, og
    hardt mellomrom før enheten. 0 står uten fortegn. Aldri til SVG eller CSS.
    """
    if not e:
        return ""
    v = e["verdi"]
    tegn = "+" if v > 0 else "\u2212" if v < 0 else ""
    return f"{tegn}{_nf_tusen(abs(float(v)), e['desimaler'])}\u00a0" + ("pp" if e["type"] == "pp" else "%")


# Ordene på rapportsiden og i boksen på aksjesiden. engelsk.RAPPORT_EN har de
# samme nøklene (26.12.2026). Alt regnes ut fra den norske oppsummeringen; den
# engelske teksten ligger i r["vis"] med de samme feltene, og bare den vises.
RAPPORT_NB = {
    "periode_kort": lambda p: _kr().periode_kort(p),
    "periode": lambda p: _stor(_kr().periode_tekst(p)),
    "nokkeltall": "Nøkkeltall", "naa": "Nå", "endring": "Endring", "fra_forrige": "fra forrige rapport",
    "forrige": "Forrige rapport", "i_fjor": "Samme periode i fjor",
    "endring_sr": "Endring fra forrige rapport: ", "pp": "prosentpoeng",
    "endring_tekst": lambda e: _rapport_endring_tekst(e),
    "forklaring": RAPPORT_FORKLARING,
    "utvikling": "Utvikling over tid",
    "utvikling_tekst": ("Nøkkeltall som står med samme navn i flere rapporter, den nyeste til venstre. Under et tall "
                        "står endringen fra rapporten til høyre, når den er for perioden rett før."),
    "utvikling_navn": "Nøkkeltall rapport for rapport",
    "lagt_fram": lambda iso: f"Lagt fram {_fmt_dato(iso)}",
    "kilde": "Kilde: børsmeldingen på NewsWeb",
    "resultat": "Resultatet", "utbytte": "Utbyttet", "plan": "Utbytteplanen", "ellers": "Ellers i rapporten",
    # Siden rundt oppsummeringene
    "kort": lambda a: _kort_selskapsnavn(a["navn"]),
    "h1": lambda kort: f"{kort}: kvartalsrapporter og utbytte",
    "sub": lambda a: (f"Det viktigste fra rapportene {html.escape(a['navn'])} ({a['ticker']}) har lagt fram: resultatet, "
                      "utbyttet og utbytteplanen, rapport for rapport. Skrevet ut fra selskapets egne meldinger til "
                      "Oslo Børs."),
    "faner": lambda a: lag_aksje_faner(a["ticker"], a["ticker"], aktiv="rapporter"),
    "hopp": "Hopp til rapport",
    "om": ("<strong>Slik lager vi oppsummeringene.</strong> Teksten er skrevet ut fra børsmeldingen og rapporten "
           "selskapet la fram, med hjelp av en språkmodell. Hvert tall er kontrollert mot kilden før publisering. "
           "Oppsummeringen oppdateres ikke etter at den er skrevet, så les børsmeldingen for hele bildet. Dette er "
           "ikke investeringsråd."),
    "metode": '<a href="/metode/">Les mer om metoden</a>',
    "cta": lambda kort: f"Utbyttehistorikk, nøkkeltall og ex-datoer for {html.escape(kort)}",
    "cta_lenke": lambda t: f'<a href="/aksjer/{t}/">Gå til aksjesiden for {t}</a>',
    # Rutene øverst
    "ruter": "Utbyttet nå", "neste_ex": "Neste ex-dato", "ikke_kunngjort": "Ikke kunngjort",
    "kjop": lambda iso: f"Kjøp senest {_fmt_dato(iso)}", "dato": lambda iso: _fmt_dato(iso),
    "kunngjort": "Kunngjort utbytte", "foreslaatt": "per aksje, foreslått, ikke vedtatt",
    "for_neste": "per aksje, for neste ex-dato", "aarlig": "Årlig utbytte", "per_aksje": "per aksje",
    "belop": lambda b, valuta="NOK": _belop_tekst(b, valuta),
    "merke": lambda a: arsrate_merke(a) or (
        "annualisert" if a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig") else ""),
    "frekvens": lambda a: a["frekvens"].lower() if a.get("frekvens") and a["frekvens"] != "—" else "",
    "utbetales": "Utbetales", "rundt": "rundt",
    "rute_kilde": lambda t: RAPPORT_RUTE_KILDE.format(ticker=t),
}


def _kr():
    import kvartalsrapport
    return kvartalsrapport


def _stor(t):
    return t[:1].upper() + t[1:]


def _vis(r):
    """Feltene leseren ser: den engelske oversettelsen når den er lagt ved."""
    return r.get("vis") or r


def _vis_par(r):
    """[(raden det regnes på, raden som vises)] for nøkkeltallene."""
    return [(x, v) for x, v in zip(r.get("nokkeltall") or [], _vis(r).get("nokkeltall") or [])
            if isinstance(x, dict) and x.get("navn")]


def _vis_naa(r):
    """{normalisert norsk navn: tallet som vises}."""
    ut = {}
    for x, v in _vis_par(r or {}):
        ut.setdefault(_kr().normaliser_navn(x["navn"]), v.get("naa"))
    return ut


def _rapport_endring_html(e, o=RAPPORT_NB):
    """Endringen som liten linje under tallet, i nøytral farge: høyere kostnader
    er ikke «bra», så grønt og rødt (retning på kursen) brukes ikke her."""
    t = o["endring_tekst"](e)
    if not t:
        return ""
    if e["type"] == "pp":
        t = t[:-2] + f'<abbr title="{o["pp"]}">pp</abbr>'
    return f'<span class="endring"><span class="sr-only">{o["endring_sr"]}</span>{t}</span>'


def _rapport_tall_tabell(r, maks_rader=None, forrige=None, o=RAPPORT_NB):
    """Nøkkeltallene som tabell: navn, denne perioden og perioden den sammenlignes med.

    På en smal skjerm stables raden: navnet over, tallene side om side
    med perioden over hvert (data-p). To kolonner med «11,95 mrd. USD» fikk
    ikke plass ved 390 px.

    Med `forrige` (rapporten for perioden rett før, se kr.forrige_rapport())
    kommer det en kolonne «Forrige rapport» for radene som har et navn
    identisk med en rad i den, og en kolonne «Endring» når minst én endring
    lar seg regne. Kolonnen «Samme periode i fjor» får da en etikett. Uten
    `forrige`, eller uten rader med identisk navn, er tabellen som før.
    """
    import kvartalsrapport as kr
    rader = _vis_par(r)
    if maks_rader:
        rader = rader[:maks_rader]
    if not rader:
        return ""
    naa = o["periode_kort"](r.get("periode"))
    i_fjor = o["periode_kort"](r.get("forrige_periode") or kr.forrige_periode(r.get("periode")))
    har_forrige = any(x.get("forrige") for x, _v in rader)
    mot = kr.mot_forrige(r, forrige)
    if mot:
        return _rapport_tall_tabell_flere(rader, mot, naa, forrige, i_fjor, har_forrige, o)
    hode = f"<th>{html.escape(naa)}</th>" + (f"<th>{html.escape(i_fjor)}</th>" if har_forrige else "")
    kropp = "".join(
        f"<tr><td>{_rt(v['navn'])}</td><td data-p=\"{html.escape(naa)}\">{_rt(v.get('naa') or '')}</td>"
        + (f"<td data-p=\"{html.escape(i_fjor)}\">{_rt(v.get('forrige') or '—')}</td>" if har_forrige else "")
        + "</tr>"
        for _x, v in rader)
    return (f'<div class="tabell-ramme tett-ramme"><table class="rapport-tall data-tabell tall-kolonner tabell-fast">'
            f'<thead><tr><th><span class="sr-only">{o["nokkeltall"]}</span></th>{hode}</tr></thead>'
            f'<tbody>{kropp}</tbody></table></div>')


def _rapport_tall_tabell_flere(rader, mot, naa, forrige, i_fjor, har_i_fjor, o=RAPPORT_NB):
    """Tabellen med «Forrige rapport» og, når noe kan regnes, «Endring».

    Kolonnene: Nå, Endring, Forrige rapport, Samme periode i fjor. Hver kolonne
    har en etikett over perioden, så to kolonner med tall fra to ulike
    perioder aldri står uten å si hva de er. Første kolonne står stille når
    tabellen ruller (`.tabell-fast`). Under 30rem er den fortsatt en tabell som
    ruller sideveis (designrapporten 25.11.2026: stablet ble seks rader 982 px,
    og «Endring» sto ved siden av «Samme periode i fjor»). `data-p` er beholdt
    for dem som leser raden uten overskriften.
    """
    har_endring = any(m["endring"] for m in mot.values())
    # Endring står rett etter Nå, så den er synlig uten å rulle på en telefon (390 px viser to
    # tallkolonner). Overskriften sier hva den er regnet mot.
    kolonner = [(o["naa"], naa)]
    if har_endring:
        kolonner.append((o["endring"], o["fra_forrige"]))
    kolonner.append((o["forrige"], o["periode_kort"](forrige.get("periode"))))
    if har_i_fjor:
        kolonner.append((o["i_fjor"], i_fjor))

    def _p(rolle, periode):
        return f'data-p="{html.escape(rolle)}&#10;{html.escape(periode)}"'

    hode = "".join(
        f'<th><span class="kol-rolle">{html.escape(rolle)}</span>'
        f'<span class="kol-periode">{html.escape(periode)}</span></th>'
        for rolle, periode in kolonner)
    import kvartalsrapport as kr
    gamle = _vis_naa(forrige)
    kropp = []
    for x, v in rader:
        nokkel = kr.normaliser_navn(x["navn"])
        m = mot.get(nokkel)
        verdier = [_rt(v.get("naa") or "")]
        if har_endring:
            verdier.append((_rapport_endring_html(m["endring"], o) if m else "") or "—")
        verdier.append(_rt(gamle.get(nokkel) or m["tekst"]) if m else "—")
        if har_i_fjor:
            verdier.append(_rt(v.get("forrige") or "—"))
        celler = "".join(f"<td {_p(*k)}>{c}</td>" for k, c in zip(kolonner, verdier))
        kropp.append(f"<tr><td>{_rt(v['navn'])}</td>{celler}</tr>")
    return (f'<div class="tabell-ramme tett-ramme"><table class="rapport-tall rapport-flere data-tabell tall-kolonner tabell-fast">'
            f'<thead><tr><th><span class="sr-only">{o["nokkeltall"]}</span></th>{hode}</tr></thead>'
            f'<tbody>{"".join(kropp)}</tbody></table></div>')


def _rapport_serie_html(rapporter, o=RAPPORT_NB):
    """«Utvikling over tid»: nøkkeltallene som står med identisk navn i minst to
    av de seks nyeste rapportene, nyeste til venstre. "" når ingen gjør det, og
    når tabellen får færre enn `SERIE_MIN_RAPPORTER` kolonner (med to rapporter
    gjentar den bare «Forrige rapport»-kolonnen).

    Seksjonen mangler da helt, ikke tom: sider uten en slik rad skal ikke ha
    en overskrift uten innhold, og seksjoner som finnes på noen sider og ikke
    andre er det som bryter malen (se «Breaking the template»). Tabellen er
    ekte HTML, så Google ser den uten JavaScript. Tall uten verdi i en rapport
    står som «—». Endringen under et tall er endringen fra rapporten til
    høyre, regnet ut ved bygging og aldri lagret.
    """
    import kvartalsrapport as kr
    s = kr.serie(rapporter)
    if not s or len(s["kolonner"]) < SERIE_MIN_RAPPORTER:
        return ""
    hode = "".join(f'<th scope="col">{html.escape(o["periode_kort"](k["periode"]))}</th>' for k in s["kolonner"])
    vist = [_vis_naa(r) for r in rapporter]
    navn = {}
    for r in rapporter:
        for x, v in _vis_par(r):
            navn.setdefault(kr.normaliser_navn(x["navn"]), v["navn"])
    kropp = []
    for rad in s["rader"]:
        nokkel = kr.normaliser_navn(rad["navn"])
        celler = "".join(
            f"<td>{_rt(vist[i].get(nokkel) or c['tekst'])}{_rapport_endring_html(c['endring'], o)}</td>"
            if c["tekst"] else "<td>—</td>"
            for i, c in enumerate(rad["celler"]))
        kropp.append(f"<tr><td>{_rt(navn.get(nokkel) or rad['navn'])}</td>{celler}</tr>")
    return (
        '<section class="rapport utvikling" id="utvikling" aria-labelledby="utvikling-overskrift">\n'
        f'<h2 id="utvikling-overskrift">{o["utvikling"]}</h2>\n'
        f'<p class="les">{o["utvikling_tekst"]}</p>\n'
        '<div class="tabell-ramme tett-ramme"><table class="rapport-serie data-tabell tall-kolonner tabell-fast" '
        f'aria-label="{o["utvikling_navn"]}">'
        f'<thead><tr><th scope="col"><span class="sr-only">{o["nokkeltall"]}</span></th>{hode}</tr></thead>'
        f'<tbody>{"".join(kropp)}</tbody></table></div>\n'
        '</section>')


def _rapport_artikkel(r, ticker, forrige=None, o=RAPPORT_NB):
    """Én oppsummert rapport på rapportsiden. `forrige` er rapporten for perioden
    rett før, og gis bare til den nyeste (se `_rapport_tall_tabell()`)."""
    import kvartalsrapport as kr
    p = r.get("periode") or ""
    v = _vis(r)
    a_id = kr.anker(p)
    melding = str(r.get("melding") or "")
    # Egen linje: ved 390 px ble «Børsmeldingen på NewsWeb» brutt over to linjer og var 15 px høy.
    kilde = (f'<p class="rapport-meta rapport-kilde"><a href="https://newsweb.oslobors.no/message/'
             f'{html.escape(melding)}" rel="noopener">{o["kilde"]}</a></p>'
             ) if melding.isdigit() else ""
    # Forklaringen står som fotnote rett under tabellen den handler om (designsjekk 26.11.2026:
    # over tabellen var den 254 px grå tekst før første tall).
    forklaring = (f'<p class="tabell-forklaring">{o["forklaring"]}</p>'
                  if forrige is not None and kr.mot_forrige(r, forrige) else "")
    deler = [
        f'<article class="rapport les" id="{html.escape(a_id)}">',
        f'<h2><a class="rapport-anker" href="#{html.escape(a_id)}">{html.escape(o["periode"](p))}</a></h2>',
        f'<p class="rapport-meta">{o["lagt_fram"](r.get("dato"))}</p>',
        kilde,
        f"<h3>{o['resultat']}</h3>",
        f"<p>{_rt(v.get('resultat'))}</p>",
        _rapport_tall_tabell(r, forrige=forrige, o=o),
        forklaring,
        f"<h3>{o['utbytte']}</h3>",
        f"<p>{_rt(v.get('utbytte'))}</p>",
    ]
    if v.get("plan"):
        deler += [f"<h3>{o['plan']}</h3>", f"<p>{_rt(v['plan'])}</p>"]
    ellers = [x for x in (v.get("ellers") or []) if x]
    if ellers:
        deler += [f"<h3>{o['ellers']}</h3>",
                  "<ul>" + "".join(f"<li>{_rt(x)}</li>" for x in ellers) + "</ul>"]
    deler.append("</article>")
    return "\n".join(d for d in deler if d)


def lag_rapport_boks(a, alle):
    """«Siste kvartalsrapport» på aksjesiden, eller "" uten oppsummering.

    Boksen står bare på sider der det finnes en oppsummering, så den gjør
    sidene ulike i form, ikke bare i tall (se «Breaking the template»).
    """
    import kvartalsrapport as kr
    rapporter = rapporter_for(a["ticker"], alle)
    side = _rapport_side_ticker(a["ticker"], alle)
    if not rapporter or not side:
        return ""
    r = rapporter[0]
    p = r.get("periode") or ""
    tidligere = len(rapporter) - 1
    lenketekst = "Hele oppsummeringen" + (
        f" og {'én tidligere rapport' if tidligere == 1 else f'{_antall_ord(tidligere)} tidligere rapporter'}"
        if tidligere else "")
    return (
        f'<div class="rapport-seksjon" id="kvartalsrapport">'
        f'<h2>Siste {_rapport_ord(p)}: {html.escape(kr.periode_tekst(p))}</h2>'
        f'<p class="rapport-meta">Lagt fram {_fmt_dato(r.get("dato"))}</p>'
        f'<p>{_rt(r.get("resultat"))}</p>'
        f'{_rapport_tall_tabell(r, maks_rader=3)}'
        f'<p class="rapport-lenke"><a href="/aksjer/{html.escape(side)}/rapporter/#{html.escape(kr.anker(p))}">'
        f'{lenketekst}</a></p>'
        f'</div>')


def _periode_kode(periode):
    """«2026-Q3» → «Q3 2026», «2026-H1» → «H1 2026», «2026-AR» → «2026». Slik folk søker."""
    p = periode or ""
    if len(p) >= 7 and p[5] in "QH":
        return f"{p[5:]} {p[:4]}"
    return p[:4]


def rapportside_tittel(a, r):
    """<title> for rapportsiden, bygget på den nyeste rapporten.

    «DNB Bank Q3 2026: kvartalsrapport, resultat og utbytte». Kvartalskoden er
    det folk skriver («equinor q3»), og ordet «kvartalsrapport» det de ellers
    søker på. Halen ryker først når navnet er langt.
    """
    kort = _kort_selskapsnavn(a["navn"])
    kode = _periode_kode(r.get("periode"))
    ord_ = _rapport_ord(r.get("periode"))
    for kandidat in (f"{kort} {kode}: {ord_}, resultat og utbytte",
                     f"{kort} {kode}: {ord_} og utbytte",
                     f"{kort} {kode}: {ord_}"):
        if len(kandidat) <= 60:
            return kandidat
    return f"{kort} {kode}: {ord_}"


def rapportside_meta(a, r):
    """Meta-beskrivelse under 155 tegn som sier hva leseren finner."""
    import kvartalsrapport as kr
    kort = _kort_selskapsnavn(a["navn"])
    start = (f"{kort} la fram {_rapport_ord(r.get('periode'))}en for "
             f"{kr.periode_tekst(r.get('periode'))} den {_fmt_dato(r.get('dato'))}.")
    for hale in (" Resultatet, nøkkeltallene, utbyttet og utbytteplanen, skrevet ut fra "
                 "selskapets egen børsmelding.",
                 " Resultat, nøkkeltall og utbytte fra selskapets egen børsmelding.",
                 ""):
        if len(start + hale) <= 155:
            return start + hale
    return start[:155]


def _rapport_utbytte_naa(a, today, o=RAPPORT_NB):
    """Rutene øverst på rapportsiden: det som gjelder utbyttet i dag.

    Bare tall som endrer seg sjelden (ex-dato, kunngjort beløp, årsrate), ikke
    yield og kurs. Da flytter sitemapens lastmod seg når noe faktisk skjer.
    """
    ex = a.get("ex_dato") or ""
    t = utbytte_i_tittel(a, today)
    ruter = []
    if ex and ex >= today:
        kjop = forrige_borsdag(datetime.date.fromisoformat(ex[:10]))
        ruter.append((o["neste_ex"], o["dato"](ex), o["kjop"](kjop.isoformat())))
    else:
        # Ingen forklaring: for en årlig betaler som DNB kommer ex-datoen med
        # årsresultatet, ikke med kvartalsrapporten (agenttesten 21.11.2026).
        ruter.append((o["neste_ex"], o["ikke_kunngjort"], ""))
    if t and t["art"] == "neste":
        ruter.append((o["kunngjort"], o["belop"](t["belop"], t["valuta"]),
                      o["foreslaatt"] if t["forbehold"] else o["for_neste"]))
    upa = a.get("utbytte_per_aksje") or 0
    if upa > 0 and not hendelse_uten_mal(a) and not (
            t and t["art"] == "neste" and a.get("arsrate_kilde") == "kunngjort"):
        merke = o["merke"](a)
        ruter.append((o["aarlig"], o["belop"](upa), f"{o['per_aksje']}, {merke}" if merke else o["per_aksje"]))
    frek = o["frekvens"](a)
    bet = a.get("betaling_dato") or ""
    if bet and bet >= today and ex and ex >= today:
        # Datoen leseren leter etter. «Rundt»: selskapene oppgir den som omtrentlig.
        ruter.append((o["utbetales"], o["dato"](bet), f"{o['rundt']}, {frek}" if frek else o["rundt"]))
    elif frek:
        ruter.append((o["utbetales"], frek, ""))
    return (tallruter_html(
        [(n, html.escape(v), html.escape(note)) for n, v, note in ruter],
        o["ruter"], tekst=True)
        + f'\n  <p class="tallruter-kilde les">{o["rute_kilde"](a["ticker"])}</p>')


# Stilen til rapportsidene på begge språk.
RAPPORTSIDE_CSS = """    *,*::before,*::after { box-sizing: border-box; }
    body { margin:0; font-family: "Inter", system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; line-height:1.6; background:#f9fafb; color:#111827; }
    .wrap { max-width: 48rem; margin: 0 auto; padding: 1.25rem 1rem 2rem; }
    h1 { margin:0 0 0.5rem; }
    .sub { color:#4b5563; font-size:0.95rem; margin:0 0 1.25rem; }
    .hopp { display:flex; flex-wrap:wrap; gap:0.4rem; margin:0 0 1.25rem; }
    .hopp a { font-size:0.8rem; border:1px solid #e5e7eb; background:#fff; border-radius:9999px; padding:0.25rem 0.75rem; text-decoration:none; color:#374151; }
    .rapport { background:#fff; border:1px solid #e5e7eb; border-radius:0.75rem; padding:1.1rem 1.25rem; margin-bottom:1.25rem; }
    .rapport h2 { font-size:1.25rem; margin:0 0 0.15rem; }
    .rapport h2 a { color:inherit; text-decoration:none; }
    .rapport h3 { font-size:0.95rem; margin:1.1rem 0 0.35rem; color:#374151; }
    .rapport p, .rapport li { font-size:0.95rem; line-height:1.7; margin:0 0 0.5rem; }
    .rapport ul { list-style:disc; padding-left:1.2rem; margin:0; }
    .rapport-meta { font-size:0.8rem !important; color:#6b7280; margin:0 0 0.5rem !important; }
    .rapport-kilde { margin:-0.3rem 0 0.3rem !important; }
    .rapport-kilde a { display:inline-flex; align-items:center; min-height:44px; }
    .tallruter-kilde { font-size:0.8rem; color:#6b7280; margin:0.6rem 0 1.25rem; }
    .tabell-ramme { overflow-x:auto; -webkit-overflow-scrolling:touch; margin:0.75rem 0 0.25rem; }
    /* Tabellene er .data-tabell i style.css, samme stil som aksjetabellene (06.12.2026). */
    .sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0,0,0,0); }
    .om-oppsummeringene { border-left:3px solid #d1d5db; background:#f3f4f6; border-radius:0.4rem; padding:0.8rem 1rem; font-size:0.85rem; color:#4b5563; margin:1.5rem 0; }
    .om-oppsummeringene p { margin:0 0 0.4rem; }
    .cta { margin-top:1.5rem; border-radius:0.75rem; padding:1.1rem; text-align:center; border:1px solid #c6dccf; background:#f3f7f5; }
    .cta a { display:inline-block; background:#2f7352; color:#fff !important; font-weight:600; padding:0.6rem 1.3rem; border-radius:0.5rem; margin-top:0.4rem; text-decoration:none; }
    .cta a:hover { background:#275f45; }
    a { color:#275f45; }

    .dark body { background:#030712; color:#f3f4f6; }
    .dark .rapport-meta, .dark .tallruter-kilde { color:#9ca3af; }
    .dark .sub, .dark .rapport h3 { color:#d1d5db; }
    .dark .rapport, .dark .hopp a { background:#111827; border-color:#1f2937; }
    .dark .hopp a { color:#d1d5db; }
    .hopp a { display:inline-flex; align-items:center; min-height:44px; border-width:7px 0; border-color:transparent; background-clip:padding-box; box-shadow:inset 0 0 0 1px #e5e7eb; }
    .hopp a:hover { border-color:transparent; box-shadow:inset 0 0 0 1px #2f7352; }
    .dark .hopp a { border-color:transparent; background-clip:padding-box; box-shadow:inset 0 0 0 1px #1f2937; }
    .dark .hopp a:hover { border-color:transparent; box-shadow:inset 0 0 0 1px #6fa98a; }
    .dark .om-oppsummeringene { background:#111827; border-color:#374151; color:#9ca3af; }
    .dark .cta { background:#0f251b; border-color:#214d39; }
    .dark a { color:#6fa98a; }
"""


def rapportside_innhold(a, rapporter, today, brod_html, o=RAPPORT_NB):
    """(innholdet i <main>, stilen) på /aksjer/{TICKER}/rapporter/ og
    /en/stocks/{TICKER}/reports/.

    Siste rapport øverst, med forrige rapports tall ved siden av når en rad har
    identisk navn i den. «Utvikling over tid» står rett etter den siste rapporten
    og finnes bare når en rad står i mange nok rapporter. Uten noen av delene er
    siden uten dem, også i stilarket.
    """
    import kvartalsrapport as kr
    ticker = a["ticker"]
    kort = o["kort"](a)
    nyeste = rapporter[0]
    forrige = kr.forrige_rapport(rapporter, nyeste)
    serie_html = _rapport_serie_html(rapporter, o)
    deler = [_rapport_artikkel(r, ticker, forrige if i == 0 else None, o) for i, r in enumerate(rapporter)]
    if serie_html:
        deler.insert(1, serie_html)
    pils = [f'<a href="#{html.escape(kr.anker(r.get("periode")))}">{html.escape(o["periode_kort"](r.get("periode")))}</a>'
            for r in rapporter]
    if serie_html:
        pils.insert(1, f'<a href="#utvikling">{o["utvikling"]}</a>')
    hopp = (f'<nav class="hopp" aria-label="{o["hopp"]}">{"".join(pils)}</nav>' if len(rapporter) > 1 else "")
    artikler = "\n".join(deler)
    stil = RAPPORTSIDE_CSS
    if kr.mot_forrige(nyeste, forrige) or serie_html:
        stil += RAPPORT_SAMMENLIGNING_CSS
    return f"""  {brod_html}
  <h1 class="side-h1">{html.escape(o["h1"](kort))}</h1>
  <p class="sub les">{o["sub"](a)}</p>
  {o["faner"](a)}
  {_rapport_utbytte_naa(a, today, o)}
  {hopp}
{artikler}
  <div class="om-oppsummeringene les">
    <p>{o["om"]}</p>
    <p>{o["metode"]}</p>
  </div>
  <div class="cta">
    <p>{o["cta"](kort)}</p>
    {o["cta_lenke"](ticker)}
  </div>""", stil


def _rapportside_html(a, rapporter, today):
    import delingsbilder
    import kvartalsrapport as kr
    bilde_meta, bilde_url = delingsbilder.bilde_meta(a)
    ticker = a["ticker"]
    kort = _kort_selskapsnavn(a["navn"])
    nyeste = rapporter[0]
    url = f"https://exday.no/aksjer/{ticker}/rapporter/"
    tittel = rapportside_tittel(a, nyeste)
    desc = rapportside_meta(a, nyeste)
    sektor = a.get("sektor") or "—"
    sist_skrevet = max((r.get("skrevet") or r.get("dato") or "") for r in rapporter)
    brod_html, brod_ld = brodsmule(sti_aksje(sektor, ticker) + [("Rapporter", f"/aksjer/{ticker}/rapporter/")])
    # hreflang til /en/stocks/{TICKER}/reports/ når den finnes (engelsk.rapporter_en()).
    import engelsk
    hreflang = (engelsk_hreflang(f"/aksjer/{ticker}/rapporter/", engelsk.url_rapporter_en(ticker))
                if har_engelsk_side(a) and engelsk.rapporter_en(ticker, {ticker: rapporter}) else "")

    json_ld = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": tittel, "description": desc, "url": url,
             "inLanguage": "nb-NO", "dateModified": sist_skrevet,
             "about": {"@type": "Corporation", "name": a["navn"], "tickerSymbol": ticker},
             "publisher": {"@id": "https://exday.no/#organisasjon"}},
            brod_ld,
        ],
    }, ensure_ascii=False)

    innhold, stil = rapportside_innhold(a, rapporter, today, brod_html)
    return f"""<!DOCTYPE html>
<html lang="nb">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <script>(function(){{if(localStorage.getItem('tema')!=='light')document.documentElement.classList.add('dark');}})()</script>

{ADSENSE_HEAD}

  <!-- Google Analytics med Consent Mode v2 -->
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    }});
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>
  <title>{html.escape(tittel)}</title>
  <meta name="description" content="{html.escape(desc, quote=True)}"/>
  <link rel="canonical" href="{url}"/>{hreflang}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/png" sizes="180x180" href="/logo/apple_touch_icon_180.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="shortcut icon" href="/favicon.png"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{html.escape(tittel, quote=True)}"/>
  <meta property="og:description" content="{html.escape(desc, quote=True)}"/>
  <meta property="og:url" content="{url}"/>
  <meta property="og:type" content="article"/>
  {bilde_meta}
  <meta property="og:locale" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{html.escape(tittel, quote=True)}"/>
  <meta name="twitter:description" content="{html.escape(desc, quote=True)}"/>
  <meta name="twitter:image" content="{bilde_url}"/>
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <style>{stil}</style>
</head>
<body>
{_site_nav_html(f"/aksjer/{ticker}/rapporter/")}
<div class="wrap">
<main>
{innhold}
</main>
{STANDARD_FOOTER}
</div>
</body>
</html>"""


def generer_rapportsider(aksjer, root_dir, alle=None, today=None):
    """Skriver /aksjer/{TICKER}/rapporter/ for hvert selskap med oppsummeringer.

    Et selskap uten oppsummering får ingen side, og en side som ikke lenger
    har noen oppsummering bak seg, fjernes, så sitemapen aldri peker på en
    tom side.
    """
    import kvartalsrapport as kr
    alle = kr.les_rapporter(root_dir) if alle is None else alle
    today = today or datetime.date.today().isoformat()
    per_ticker = {a["ticker"]: a for a in aksjer}
    skrevet = []
    for ticker, rapporter in sorted(alle.items()):
        a = per_ticker.get(ticker)
        if not a or not rapporter:
            continue
        mappe = os.path.join(root_dir, "aksjer", ticker, "rapporter")
        os.makedirs(mappe, exist_ok=True)
        with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
            f.write(_rapportside_html(a, rapporter, today))
        skrevet.append(ticker)
    aksjer_dir = os.path.join(root_dir, "aksjer")
    for ticker in os.listdir(aksjer_dir) if os.path.isdir(aksjer_dir) else []:
        side = os.path.join(aksjer_dir, ticker, "rapporter", "index.html")
        if ticker not in skrevet and os.path.isfile(side):
            os.remove(side)
            try:
                os.rmdir(os.path.dirname(side))
            except OSError:
                pass
    if skrevet:
        print(f"Rapportsider: {len(skrevet)} ({', '.join(skrevet)})")
    return skrevet


def lag_nylig_framlagt(alle, aksjer, maks=8, o=NB):
    """«Nylig framlagt» på rapportkalenderen: de nyeste oppsummeringene, og lenke til alle.

    De `maks` nyeste rapportene står synlig. Under dem lenker en <details> til
    rapportsiden for hvert selskap som har en oppsummering, med den nyeste perioden
    (SEO 26.11.2026: rapportsidene hadde i median én lenke inn, fra aksjesiden).
    Innholdet i en <details> står i HTML-en og leses av søkemotorer uten JavaScript.
    """
    per = {a["ticker"]: a for a in aksjer}
    rader = sorted(((r.get("dato") or "", t, r) for t, liste in (alle or {}).items() for r in liste if t in per),
                   key=lambda x: x[0], reverse=True)
    if not rader:
        return ""
    li = "".join(f'<li><span class="dag">{o.dato(d)}</span> {o.rapport_lenke(per[t], r)}</li>'
                 for d, t, r in rader[:maks])
    nyeste = {}
    for _, t, r in rader:
        nyeste.setdefault(t, r)
    alle_html = ""
    if len(nyeste) > maks:
        alle_li = "".join(f"<li>{o.rapport_lenke(per[t], nyeste[t])}</li>"
                          for t in sorted(nyeste, key=lambda t: _kort_selskapsnavn(per[t]["navn"]).casefold()))
        tekst = o("Alle {n} selskaper med oppsummert rapport", n=len(nyeste))
        alle_html = (f'<details class="alle-rapporter"><summary>{tekst}</summary>'
                     f'<ul class="alle-liste">{alle_li}</ul></details>')
    return (f'<section id="nylig-framlagt"><h2>{o("Nylig framlagt, med oppsummering")}</h2>'
            f'<p class="sub">'
            + o("Resultatet, nøkkeltallene og utbyttet fra rapporten, skrevet ut fra selskapets egen børsmelding.")
            + f'</p><ul class="nylig">{li}</ul>{alle_html}</section>')


# ── lastmod i sitemap: datoen siden sist ble endret, ikke byggedatoen ──────
# Alle URL-er fikk «i dag» ved hver kjøring, også FAQ, personvern og
# artikler som ikke var rørt på uker (vedlikehold 2026-10-23). Google bruker
# lastmod bare når den er «consistently and verifiably accurate», så en dato
# som alltid er i dag, blir ignorert for hele nettstedet. Vi lagrer en
# innholdshash per side og flytter datoen bare når innholdet faktisk endrer
# seg. Aksjesidene endres ved hver datakjøring og får derfor dagens dato som
# før; de håndskrevne sidene beholder datoen for siste endring.
SITEMAP_LASTMOD_FIL = os.path.join("data", "sitemap_lastmod.json")


def _sitemap_side(root_dir, loc):
    sti = loc.replace("https://exday.no/", "", 1).strip("/")
    return os.path.join(root_dir, sti, "index.html") if sti else os.path.join(root_dir, "index.html")


def sitemap_innhold(side):
    """Det leseren kom for: tittel, beskrivelse og teksten i <main>.

    Menyen, bunnteksten, stilene og skriptene står på alle sidene. Regnet av hele
    filen flyttet en ny menylenke datoen på alle 680 (desember 2026), og da sier
    datoen ingenting.
    """
    hode = re.findall(r"<title>.*?</title>|<meta name=\"description\"[^>]*>", side, re.S)
    main = re.search(r"<main\b.*</main>", side, re.S)
    kropp = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", " ", main.group(0) if main else side, flags=re.S)
    return re.sub(r"\s+", " ", " ".join(hode) + " " + re.sub(r"<[^>]+>", " ", kropp)).strip()


def sitemap_lastmod(locs, root_dir, today, lagret):
    """{loc: {"sha", "dato"}}: datoen flyttes til today bare når sidens innhold er endret.

    En side som ikke finnes (eller ikke kan leses) får today, slik som før. En
    lagret sha av hele filen, slik de var til 01.01.2027, godtas også: ellers
    ville overgangen flyttet datoen på alle sidene.
    """
    import hashlib

    def _sha(b):
        return hashlib.sha256(b).hexdigest()[:16]
    ut = {}
    for loc in locs:
        try:
            with open(_sitemap_side(root_dir, loc), "rb") as f:
                raa = f.read()
            sha = _sha(sitemap_innhold(raa.decode("utf-8", "replace")).encode("utf-8"))
        except OSError:
            sha, raa = None, b""
        gml = lagret.get(loc) if isinstance(lagret, dict) else None
        if sha and isinstance(gml, dict) and gml.get("sha") in (sha, _sha(raa)) and gml.get("dato"):
            ut[loc] = {"sha": sha, "dato": gml["dato"]}
        else:
            ut[loc] = {"sha": sha, "dato": today}
    return ut


def _sett_lastmod(urls_tekst, datoer):
    """Bytter lastmod i hver <url> med datoen fra sitemap_lastmod()."""
    def _bytt(m):
        d = datoer.get(m.group(1))
        return m.group(0) if not d else f"{m.group(1)}</loc>\n    <lastmod>{d['dato']}</lastmod>"
    return re.sub(r"(https://exday\.no/[^<]*)</loc>\s*<lastmod>[^<]*</lastmod>", _bytt, urls_tekst)


def generer_sitemap(aksjer, root_dir, today, alle_tickers=None):
    """Genererer sitemap.xml med alle sider inkludert individuelle aksjesider og sektorsider."""
    from collections import defaultdict
    sektorer = defaultdict(list)
    for a in aksjer:
        if a.get("sektor"):
            sektorer[a["sektor"]].append(a)
    # Bruk alle_tickers for aksje-URL-er slik at sider ikke forsvinner ved midlertidige hente-feil.
    # Krev likevel at siden faktisk finnes på disk: ved en forbigående feil ligger gårsdagens
    # side der fortsatt, mens en permanent død ticker aldri har fått en side — og skal ikke
    # ligge igjen i sitemap som en 404. (FKRAFT, HDLG, NOFI m.fl. lå slik i over tre år.)
    ticker_liste = alle_tickers if alle_tickers else aksjer
    # Sider som er satt til noindex skal ikke stå i sitemap heller — å be
    # Google hente noe man samtidig ber den la være å indeksere er et
    # motsigende signal. Samme regel som i malen, slik at de to ikke kan
    # komme i utakt.
    _uten_bevis = {a["ticker"] for a in aksjer if uten_utbyttebevis(a)}
    if _uten_bevis:
        ticker_liste = [t for t in ticker_liste if t.get("ticker") not in _uten_bevis]
        print(f"  Sitemap: holder {len(_uten_bevis)} sider uten utbyttedata utenfor "
              f"({', '.join(sorted(_uten_bevis))})")
    ticker_liste = [
        t for t in ticker_liste
        if os.path.isdir(os.path.join(root_dir, "aksjer", t["ticker"]))
    ]

    urls = [
        f"""  <url>
    <loc>https://exday.no/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/uke/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/sektor/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/utbyttekalender/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/rapportkalender/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/utbyttekalkulator/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.3</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/bevegelser/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/hoyest-utbytte/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/utbyttevekst/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/konsistente-utbytteaksjer/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/aksjer/lavest-payout/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/personvern/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.3</priority>
  </url>""",
        # /vilkaar/ er lenket fra footeren på ~200 sider, men manglet her og
        # lå derfor aldri i sitemap.xml.
        f"""  <url>
    <loc>https://exday.no/vilkaar/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.3</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/metode/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.5</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/om/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.5</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/faq/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/avnoteringer/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/slik-vedtas-utbytte/</loc>
    <lastmod>2026-11-17</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/hva-er-direkteavkastning/</loc>
    <lastmod>2026-10-21</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/nedbetale-boliglan-eller-investere/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/utforsk/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/beste-utbytteaksjer-2027/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/hva-er-ex-dato/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/utbytte-og-skatt/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/euronext-growth-ask/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/aksjesparekonto-ask/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/utbytteportefolje-sektorvekting/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/reinvestering-av-utbytte/</loc>
    <lastmod>2026-05-24</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/norske-shippingaksjer/</loc>
    <lastmod>2026-06-06</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/slik-leser-du-utbyttekalenderen/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/sparebanker-oslo-bors/</loc>
    <lastmod>2026-08-08</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/artikler/hva-er-payout-ratio/</loc>
    <lastmod>2026-08-15</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/kalkulator/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/huslan-vs-investering/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/fire-kalkulator/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/sektorrebalansering/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/utbytteskatt/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>""",
        f"""  <url>
    <loc>https://exday.no/verktoy/utbytteaar/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""",
    ]
    for sektor in sorted(sektorer.keys()):
        slug = _sektor_slug(sektor)
        urls.append(f"""  <url>
    <loc>https://exday.no/aksjer/sektor/{slug}/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.75</priority>
  </url>""")
    for a in ticker_liste:
        urls.append(f"""  <url>
    <loc>https://exday.no/aksjer/{a["ticker"]}/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.7</priority>
  </url>""")
    # Rapportsidene finnes bare for selskaper med en oppsummering, og bare
    # siden på disk teller (generer_rapportsider() fjerner en tom).
    aksjer_dir = os.path.join(root_dir, "aksjer")
    for t in sorted(os.listdir(aksjer_dir)) if os.path.isdir(aksjer_dir) else []:
        if os.path.isfile(os.path.join(aksjer_dir, t, "rapporter", "index.html")):
            urls.append(f"""  <url>
    <loc>https://exday.no/aksjer/{t}/rapporter/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.7</priority>
  </url>""")

    # Engelske sider: bare de som finnes på disk (engelsk.py fjerner de som
    # ikke lenger har en engelsk side, se har_engelsk_side()).
    # Alle index.html under en/ (aksjesidene, oversikten og sektorsidene).
    en_dir = os.path.join(root_dir, "en")
    if os.path.isdir(en_dir):
        en_sider = []
        for mappe, _, filer in os.walk(en_dir):
            if "index.html" in filer:
                rel = os.path.relpath(mappe, root_dir).replace(os.sep, "/")
                en_sider.append(f"/{rel}/")
        for sti in sorted(en_sider):
            urls.append(f"""  <url>
    <loc>https://exday.no{sti}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.6</priority>
  </url>""")

    urls_tekst = "\n".join(urls)
    lastmod_sti = os.path.join(root_dir, SITEMAP_LASTMOD_FIL)
    try:
        with open(lastmod_sti, encoding="utf-8") as f:
            lagret = json.load(f)
    except (OSError, ValueError):
        lagret = {}
    locs = re.findall(r"<loc>(https://exday\.no/[^<]*)</loc>", urls_tekst)
    datoer = sitemap_lastmod(locs, root_dir, today, lagret)
    urls_tekst = _sett_lastmod(urls_tekst, datoer)
    try:
        with open(lastmod_sti, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(datoer.items())), f, ensure_ascii=False, indent=1)
            f.write("\n")
    except OSError as e:
        print(f"  Advarsel: kunne ikke lagre {SITEMAP_LASTMOD_FIL}: {e}")

    sitemap_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    sitemap_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap_content += urls_tekst
    sitemap_content += "\n</urlset>"

    sitemap_path = os.path.join(root_dir, "sitemap.xml")
    with open(sitemap_path, "w", encoding="utf-8") as f:
        f.write(sitemap_content)
    total = len(urls)
    print(f"Sitemap oppdatert med {total} URL-er: {sitemap_path}")


# Yahoo sluttet å svare på «^OSEAX» (og «^OSEBX») — «No data found, symbol
# may be delisted». `osebx_historikk` sto derfor tom i aksjer.json, og «Din
# portefølje vs. OSEBX» hadde ingenting å tegne. «OSEBX.OL» svarer med full
# historikk (1 168 i oktober 2021, 2 063 i oktober 2026). OSEBX er en
# totalavkastningsindeks — utbytte reinvestert — så den er riktig målestokk
# for «kurs + utbytte». Funnet 03.10.2026.
OSEBX_SYMBOL = "OSEBX.OL"


def hent_osebx_historikk():
    """OSEBX: (daglig siste 2 år, ukentlig siste 5 år).

    Den daglige serien går i aksjer.json som før (porteføljegrafen). Den
    ukentlige skrives til data/kurs/OSEBX.json, i samme format som aksjenes
    kurshistorikk, for «Hva om jeg hadde kjøpt?» i appen — den lastes bare når
    verktøyet brukes. Ett kall dekker begge.
    """
    import pandas as pd
    try:
        hist = yf.Ticker(OSEBX_SYMBOL).history(period="5y", auto_adjust=False)
        serie = _datoindeksert(hist["Close"]).dropna() if not hist.empty else None
        if serie is None or serie.empty:
            print("  OSEBX: Ingen data returnert")
            return {}, []
        # Yahoo har av og til et punkt på en dag børsen er stengt (24.12.2026).
        serie = serie[[er_borsdag(d.date()) for d in serie.index]]
        grense = serie.index.max() - pd.Timedelta(days=731)
        daglig = {str(d.date()): round(float(v), 2) for d, v in serie.items() if d >= grense}
        iso = serie.index.isocalendar()
        uke = serie.groupby([iso.year.values, iso.week.values]).tail(1)
        ukentlig = [{"d": str(d.date()), "k": round(float(v), 2)} for d, v in uke.tail(260).items()]
        print(f"  OSEBX: {len(daglig)} daglige og {len(ukentlig)} ukentlige punkter")
        return daglig, ukentlig
    except Exception as e:
        print(f"  Kunne ikke hente OSEBX: {e}")
        return {}, []


def skriv_kurshistorikk(aksjer, kurs_dir):
    """
    Skriver kurs_historikk til data/kurs/{TICKER}.json — én fil per ticker.

    Filene lastes etterspørselsdrevet av frontend når brukeren åpner en
    aksjemodal, i stedet for å ligge i aksjer.json som alle laster ved hver
    sidelast. Tickere uten historikk hoppes over (ingen tom fil).
    """
    os.makedirs(kurs_dir, exist_ok=True)
    skrevet = 0
    for a in aksjer:
        hist = a.get("kurs_historikk") or []
        if not hist:
            continue
        ticker = _valider_ticker(a["ticker"])
        with open(os.path.join(kurs_dir, f"{ticker}.json"), "w", encoding="utf-8") as f:
            json.dump(hist, f, ensure_ascii=False, separators=(",", ":"))
        skrevet += 1
    print(f"  Kurshistorikk: {skrevet} filer skrevet til {kurs_dir}")


def _last_kurshistorikk_fra_disk(ticker, kurs_dir):
    """
    Leser tilbake en tidligere skrevet kursfil.

    Brukes for tickere der hentingen feilet og vi faller tilbake til forrige
    kjørings rad: den raden inneholder ikke lenger kurs_historikk (feltet ble
    skilt ut), så uten dette ville SEO-siden mistet kursgrafen sin den dagen.
    """
    try:
        sti = os.path.join(kurs_dir, f"{_valider_ticker(ticker)}.json")
        if os.path.exists(sti):
            with open(sti, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError, json.JSONDecodeError):
        pass
    return []


def hentet_fra_status(ticker, sti=None):
    """Siste vellykkede henting for `ticker` fra data/ticker_status.json.

    sjekk_utdaterte.py skriver `sist_ok` som en dato. Den gjøres om til kl. 12
    UTC samme dag, som er etter børsåpning i Oslo, så kursdagen blir den dagen.
    Ukjent gir None.
    """
    sti = sti or os.path.join(os.path.dirname(__file__), "..", "data", "ticker_status.json")
    try:
        with open(sti, encoding="utf-8") as f:
            status = json.load(f)
        dato = (status.get("tickere") or {}).get(ticker, {}).get("sist_ok")
        datetime.date.fromisoformat(str(dato))
    except (OSError, ValueError, TypeError, AttributeError, json.JSONDecodeError):
        return None
    return f"{dato}T12:00:00Z"


def main():
    if yf is None:
        print("FEIL: yfinance er ikke installert eller kunne ikke importeres.")
        print("Kjør: pip install 'yfinance>=0.2.36,<1.0.0'")
        raise SystemExit(1)

    print("Starter henting av aksjedata fra Yahoo Finance...")
    output_path = os.path.join(os.path.dirname(__file__), "..", "data", "aksjer.json")

    # Last eksisterende data som fallback
    fallback = {}
    if os.path.exists(output_path):
        with open(output_path, "r", encoding="utf-8") as f:
            existing = json.load(f)
            existing_aksjer = existing if isinstance(existing, list) else existing.get("aksjer", [])
            fallback = {a["ticker"]: a for a in existing_aksjer}
    FORRIGE_SUPPLERT.update({t: a["utbytte_supplert"] for t, a in fallback.items()
                             if a.get("utbytte_supplert")})

    resultater = []
    feil = []          # Henting feilet, brukte fallback
    ingen_data = []    # Henting feilet, ingen fallback

    print("\nForhenter Euronext-priser...")
    euronext_priser = hent_euronext_priser()

    for meta in AKSJER:
        aksje = hent_aksje(meta)
        if aksje:
            aksje["hentet"] = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            # Berik med Euronext-pris hvis Yahoo-pris mangler
            if aksje.get("pris", 0) == 0 and meta["ticker"] in euronext_priser:
                aksje["pris"] = euronext_priser[meta["ticker"]]
                aksje["data_kilde"] = "euronext"
            # Bevar ai_oppsummering fra forrige kjøring
            if meta["ticker"] in fallback:
                prev = fallback[meta["ticker"]]
                if prev.get("ai_oppsummering"):
                    aksje["ai_oppsummering"] = prev["ai_oppsummering"]
                if prev.get("ai_oppsummering_dato"):
                    aksje["ai_oppsummering_dato"] = prev["ai_oppsummering_dato"]
            resultater.append(aksje)
        elif meta["ticker"] in fallback:
            fb = dict(fallback[meta["ticker"]])
            # Sett data_kilde — behold "yahoo" hvis kjent, sett "euronext" hvis vi oppdaterer pris
            if not fb.get("data_kilde"):
                fb["data_kilde"] = "yahoo"
            if fb.get("pris", 0) == 0 and meta["ticker"] in euronext_priser:
                fb["pris"] = euronext_priser[meta["ticker"]]
                fb["data_kilde"] = "euronext"
            # aksjer.json inneholder ikke lenger kurs_historikk — hent forrige
            # kjørings kursfil fra disk, ellers mister SEO-siden grafen i dag.
            if not fb.get("kurs_historikk"):
                fb["kurs_historikk"] = _last_kurshistorikk_fra_disk(
                    meta["ticker"], os.path.join(os.path.dirname(output_path), "kurs"))
            # `hentet` følger raden. Mangler den (raden er eldre enn feltet),
            # tas siste vellykkede dag fra sjekk_utdaterte.py sin tilstand.
            if not fb.get("hentet"):
                fra_status = hentet_fra_status(meta["ticker"])
                if fra_status:
                    fb["hentet"] = fra_status
            print(f"    Bruker fallback-data for {meta['ticker']}")
            resultater.append(fb)
            feil.append(meta["ticker"])
        elif meta["ticker"] in FALLBACK_DATA:
            fb = dict(FALLBACK_DATA[meta["ticker"]])
            # Berik statisk data med Euronext-pris
            if meta["ticker"] in euronext_priser:
                fb["pris"] = euronext_priser[meta["ticker"]]
                fb["data_kilde"] = "euronext"
            print(f"    Bruker statisk fallback for {meta['ticker']}")
            resultater.append(fb)
            ingen_data.append(meta["ticker"])
        else:
            print(f"    KRITISK: Ingen data for {meta['ticker']} og ingen fallback.")
            ingen_data.append(meta["ticker"])

    # ── DNB-datoer: berik ex_dato og betaling_dato ───────────────────────────
    print("\nHenter utbyttedatoer fra DNB Markets...")
    dnb_datoer = hent_dnb_datoer()
    if dnb_datoer:
        dnb_treff = 0
        for aksje in resultater:
            t = aksje["ticker"]
            navn_dnb = DNB_NAVN.get(t)
            if not navn_dnb:
                continue
            # Normaliser navn for oppslag (samme logikk som _processer_dnb_rader)
            oppslag = _normaliser_dnb_navn(navn_dnb)
            if oppslag in dnb_datoer:
                dnb = dnb_datoer[oppslag]
                if dnb.get("ex_dato"):
                    dnb_ex = dnb["ex_dato"]
                    # DNB Markets publiserer offisielle ex-datoer fra Oslo Børs — ingen +1-korreksjon.
                    if not aksje.get("ex_dato"):
                        # Yahoo manglet ex_dato — bruk DNB-dato direkte
                        aksje["ex_dato"] = dnb_ex
                        dnb_treff += 1
                    elif dnb_ex > aksje.get("ex_dato", ""):
                        # DNB har en nyere dato enn Yahoo — bruk DNB
                        aksje["ex_dato"] = dnb_ex
                        dnb_treff += 1
                if dnb.get("betaling_dato") and not aksje.get("betaling_dato"):
                    aksje["betaling_dato"] = dnb["betaling_dato"]
                # Bruk DNBs annonserte utbyttebeløp som primærkilde.
                # NB: Pris og lagrede utbyttefelter er alltid i NOK for .OL-tickere.
                # aksje["valuta"] er selskapets RAPPORTERINGSvaluta (kan være USD for
                # GOGL/FLNG o.l.) og kan derfor ikke brukes som sammenligningsgrunnlag.
                # DNB-beløpet brukes kun når det er deklarert i NOK (tomt = antatt NOK);
                # for USD-deklarerte utbytter beholdes Yahoos NOK-konverterte tall.
                dnb_belop = dnb.get("utbytte", 0)
                dnb_valuta = dnb.get("valuta", "")
                if dnb_belop and dnb_belop > 0 and dnb_valuta in ("NOK", ""):
                    # Annonsert, ikke betalt: `siste_utbytte` er det som faktisk
                    # ble utbetalt, og appen viser det som «Siste utbytte». GOD
                    # sto med 2,00 der — et forslag generalforsamlingen ennå
                    # ikke hadde stemt over — mens siste utbetaling var 0,50.
                    aksje["annonsert_utbytte"] = dnb_belop
                    aksje["annonsert_ex"] = dnb.get("ex_dato")
                    # Tallene før overstyringen, så NewsWeb-steget kan legge dem
                    # tilbake om utbyttet viser seg å ikke være vedtatt.
                    aksje["_for_dnb"] = {"utbytte_per_aksje": aksje.get("utbytte_per_aksje"),
                                         "utbytte_yield": aksje.get("utbytte_yield")}
                    dnb_annual = dnb_arsrate(aksje, dnb_belop, dnb.get("ex_dato"))
                    # Et engangsutbytte er ikke en rate. Goodtech meldte 2,00 kr
                    # i tillegg til det ordinære utbyttet, og som «Halvårlig»
                    # ble det 4,00 kr og 26,32 % (16.10.2026). Kaller børsmeldingen
                    # utbetalingen ekstraordinær, beholdes tallet fra Yahoo.
                    if dnb_annual > 0 and annonsert_er_ekstraordinaer(t, dnb.get("ex_dato")):
                        print(f"    {t}: DNB-beløpet {dnb_belop} er et engangsutbytte, ikke ganget opp")
                        dnb_annual = 0
                    if dnb_annual > 0:
                        aksje["utbytte_per_aksje"] = dnb_annual
                        if aksje.get("pris", 0) > 0:
                            aksje["utbytte_yield"] = round(
                                (dnb_annual / aksje["pris"]) * 100, 2
                            )
        print(f"  DNB oppdaterte ex_dato for {dnb_treff} aksjer")

    # ── Oslo Børs' egen melding har siste ord om ex-datoen ───────────────────
    # Kjøres etter DNB med vilje. Yahoo og DNB skiller ikke mellom børsene, og
    # sammenslåingen over lar den seneste datoen vinne — ved dobbeltnotering
    # er det den utenlandske. Se kommentaren ved hent_newsweb_ex_dato().
    print("\nHenter ex-datoer fra Oslo Børs (NewsWeb)...")
    nw_rettet = 0
    for aksje in resultater:
        nw = hent_newsweb_ex_dato(aksje["ticker"])
        if not nw:
            continue
        if nw["ex_dato"] != aksje.get("ex_dato"):
            print(f"    {aksje['ticker']}: ex_dato {aksje.get('ex_dato')} → {nw['ex_dato']} (Oslo Børs)")
            aksje["ex_dato"] = nw["ex_dato"]
            nw_rettet += 1
        if nw.get("betaling_dato"):
            aksje["betaling_dato"] = nw["betaling_dato"]
        # Beløpet for *denne* utbetalingen, når meldingen oppgir det i NOK.
        # Appen regnet neste utbetaling som antall × `siste_utbytte` — for
        # Telenor 5,00 i mai, mens oktoberutbyttet er 4,70 (2026-10-06).
        # Et beløp i USD/EUR kan ikke ganges med en NOK-kurs. Står DNBs beløp
        # for samme ex-dato uten at meldingen bekrefter det i kroner, tas det
        # bort (DOF 15.11.2026, se bruk_newsweb_belop()).
        if bruk_newsweb_belop(aksje, nw):
            print(f"    {aksje['ticker']}: DNB-beløpet er ikke bekreftet i kroner av "
                  f"børsmeldingen ({nw.get('belop')} {nw.get('valuta') or 'uten valuta'}), fjernet")
        # Generalforsamlingsdatoen når utbyttet ennå ikke er vedtatt, ellers
        # fjernes feltet — det skal aldri henge igjen fra en tidligere kjøring.
        if nw.get("ex_forbehold"):
            aksje["ex_forbehold"] = nw["ex_forbehold"]
            # Et forslag skal ikke bli hovedtallet. DNB-overstyringen over
            # ganget GODs foreslåtte engangsutbytte med frekvensen og ga 14 %
            # yield, mot 3,5 % faktisk betalt. Til generalforsamlingen har
            # vedtatt det, står anslaget fra før overstyringen.
            for_dnb = aksje.get("_for_dnb")
            if for_dnb:
                aksje["utbytte_per_aksje"] = for_dnb["utbytte_per_aksje"]
                aksje["utbytte_yield"] = for_dnb["utbytte_yield"]
                print(f"    {aksje['ticker']}: foreslått utbytte holdt utenfor yield "
                      f"(generalforsamling {nw['ex_forbehold']})")
        else:
            aksje.pop("ex_forbehold", None)
    for aksje in resultater:
        aksje.pop("_for_dnb", None)
    print(f"  NewsWeb rettet ex_dato for {nw_rettet} aksjer")

    # ── Betalt siste 12 mnd som årsrate ──────────────────────────────────────
    # Sist av alle stegene som setter årsraten, så DNB-overstyringen over ikke
    # skriver tilbake over den. Se BETALT_MIN_AVVIK for regelen og hvorfor.
    print("\nBetalt siste 12 mnd som årsrate...")
    for aksje in resultater:
        aksje.pop("arsrate_kilde", None)
        aksje.pop("arsrate_ekstra_trukket", None)
        aksje.pop("arsrate_antall", None)
        # Regelen ser runden, ikke det strenge vinduet (se utbetalingsrunde()).
        kandidat = med_runde(aksje)
        merk_rate_lik_runden(aksje)
        # Når NewsWeb spørres, står i sporre_om_engangsutbytte(). WAWI viste
        # 8,97 % med to ekstraordinære deler inne, og summen var lik den viste
        # raten, så vilkåret om 30 % avvik alene slapp den aldri til. BEWI
        # sto med 6,24 % fra et engangsutbytte etter tre år uten utbytte
        # (gjenopptatt_etter_pause()).
        saer = saerutbytte_i_vindu(kandidat)
        if not sporre_om_engangsutbytte(aksje, kandidat, saer):
            continue
        funn = ekstraordinaere_i_vindu(aksje["ticker"])
        if funn is UKJENT:
            print(f"    {aksje['ticker']}: beholder {aksje.get('utbytte_yield')} % (meldingene kunne ikke leses)")
            continue
        funn = med_saerutbytte(funn, saer)
        # Et kommende engangsutbytte uten beløp og dato er ikke i vinduet
        # (HAFNI 3.12.2026, se uten_kommende_engangsfunn()).
        funn = uten_kommende_engangsfunn(kandidat, funn)
        fyll_total_fra_serie(kandidat, funn)
        ekstra = 0.0
        if funn:
            # Et engangsutbytte med kjent beløp trekkes fra; ellers står regelen
            # over.
            ekstra = ekstra_i_kroner(kandidat, funn)
            if ekstra is None:
                print(f"    {aksje['ticker']}: beholder {aksje.get('utbytte_yield')} % "
                      f"(ekstraordinær utbetaling i vinduet)")
                continue
        if bare_engangsutbytte(kandidat, funn, ekstra):
            print(f"    {aksje['ticker']}: {aksje.get('utbytte_yield')} % → 0 "
                  f"(bare engangsutbytte i vinduet, {_nf(ekstra, 2)} kr)")
            bruk_bare_engangsutbytte(aksje)
            continue
        uten = dict(kandidat, utbytte_12m=kandidat["utbytte_12m"] - ekstra,
                    utbytte_12m_antall=(kandidat.get("utbytte_12m_antall") or 0)
                    - (hele_engangsutbetalinger(funn) if ekstra else 0))
        if not betalt_kan_bli_arsrate(uten):
            continue
        for_ = aksje.get("utbytte_yield")
        bruk_betalt_som_arsrate(aksje, ekstra)
        merk = f", {_nf(ekstra, 2)} kr engangsutbytte trukket fra" if ekstra else ""
        print(f"    {aksje['ticker']}: {for_} % → {aksje['utbytte_yield']} % ({arsrate_merke(aksje)}{merk})")

    # Ny frekvens: utbetalingene etter skiftet, ganget opp til et år, så lenge
    # vinduet har utbetalinger fra før. Se bruk_frekvens_fra().
    for aksje in resultater:
        ff = FREKVENS_FRA.get(aksje["ticker"])
        if ff and bruk_frekvens_fra(aksje, ff["dato"]):
            print(f"    {aksje['ticker']}: {aksje['frekvens'].lower()} fra {ff['dato']} — "
                  f"årsrate {aksje['utbytte_per_aksje']} ({aksje['utbytte_yield']} %)")

    # Ny virksomhet bak tickeren: ingen løpende rate før den har betalt noe.
    for aksje in resultater:
        fra = LOPENDE_UTBYTTE_FRA.get(aksje["ticker"])
        if fra and bruk_lopende_utbytte_fra(aksje, fra):
            print(f"    {aksje['ticker']}: ingen utbetaling siden {fra} — årsrate 0")

    # En meldt pause i utdelingene: ingen løpende rate. Se bruk_utbytte_pause().
    for aksje in resultater:
        if bruk_utbytte_pause(aksje, HENDELSE.get(aksje["ticker"])):
            print(f"    {aksje['ticker']}: utdelingene er satt på pause — årsrate 0")

    # Utbyttet betales i aksjer i et annet selskap: årsraten er kontantene
    # betalt siste 12 mnd. Se bruk_aksjeutdeling().
    for aksje in resultater:
        if bruk_aksjeutdeling(aksje, HENDELSE.get(aksje["ticker"])):
            print(f"    {aksje['ticker']}: utbytte i aksjer — årsrate {aksje['utbytte_per_aksje']} "
                  f"({aksje['utbytte_yield']} %, kontanter siste 12 mnd)")

    # Et utbytte som har stoppet, er ikke en årsrate. Se utbytte_stoppet().
    for aksje in resultater:
        if utbytte_stoppet(aksje):
            print(f"    {aksje['ticker']}: ingen utbetaling siden {aksje['siste_utbytte_dato']} — årsrate 0")
            aksje["utbytte_per_aksje"] = 0.0
            aksje["utbytte_yield"] = 0.0
            aksje["arsrate_kilde"] = "stoppet"

    # Merkelappen skal si hva tallet er. Tallet endres ikke.
    for aksje in resultater:
        merk_kunngjort_rate(aksje) or merk_betalt_og_kunngjort(aksje) or merk_rate_lik_betalt(aksje)

    # Årsraten er endelig her, så payout kan regnes av tallet siden viser.
    for aksje in resultater:
        sett_payout(aksje)

    # ── Tilbakebetaling av innbetalt kapital ──────────────────────────────────
    # Leser den samme nyeste meldingen som ex-dato-steget (mellomlagret), så
    # dette koster ingen ekstra forespørsler for aksjer som alt har en. Se
    # kommentaren ved hent_kapitaltilbake().
    kt_antall = 0
    for aksje in resultater:
        kt = hent_kapitaltilbake(aksje["ticker"])
        if kt is UKJENT:
            # Behold forrige kjørings verdi. En fersk rad fra Yahoo har ikke
            # feltet, så det må hentes fra fallback-dataene.
            forrige = fallback.get(aksje["ticker"], {}).get("kapital_tilbake")
            if forrige:
                aksje["kapital_tilbake"] = forrige
            continue
        if kt:
            aksje["kapital_tilbake"] = kt
            kt_antall += 1
        else:
            aksje.pop("kapital_tilbake", None)
    print(f"  Tilbakebetaling av innbetalt kapital: {kt_antall} aksjer")

    # ── ASK ───────────────────────────────────────────────────────────────────
    # For alle rader, også fallback: hjemsted og børs kommer fra tickers.json,
    # ikke fra Yahoo, og en rettelse der skal slå inn uten en vellykket henting.
    for aksje in resultater:
        sett_ask_felter(aksje, ASK_EGNET.get(aksje["ticker"], True),
                        INKORPORERINGSLAND.get(aksje["ticker"], "Norge"))
        sett_hendelse(aksje, HENDELSE.get(aksje["ticker"]))
        sett_utenfor_rangering(aksje, UTENFOR_RANGERING.get(aksje["ticker"]))
        sett_snitt_fra_aar(aksje, SNITT_FRA_AAR.get(aksje["ticker"]))
        sett_utbyttevaluta(aksje, UTBYTTEVALUTA.get(aksje["ticker"]))
        sett_saerutbytte(aksje)
        # Etter frekvens og ex-dato er satt: årets måneder når året er komplett.
        sett_utbetalingsmaaneder(aksje)
        # Også reserveradene fra forrige kjøring, og kursen kan ha endret seg
        # etter hent_aksje(). Teksten bygges på nytt fordi den bruker snittet.
        sett_snitt_felter(aksje)
        aksje["utbyttehistorikk_tekst"] = _lag_utbyttehistorikk_tekst(aksje)

    # ── 5. Strukturert datakvalitetsrapport ───────────────────────────────────
    linje = "=" * 54
    print(f"\n{linje}")
    print("  DATAKVALITETSRAPPORT")
    print(linje)

    advarsel_map = {}   # ticker -> [advarsler]
    for a in resultater:
        advarsler = valider_aksje(a)
        if advarsler:
            advarsel_map[a["ticker"]] = advarsler

    antall_ok       = len(resultater) - len(advarsel_map)
    antall_advarsel = len(advarsel_map)
    antall_fallback = len(feil)
    antall_tapt     = len(ingen_data)

    print(f"  ✅ {antall_ok} aksjer OK")

    if advarsel_map:
        print(f"  ⚠️  {antall_advarsel} aksjer med advarsler:")
        for ticker, advarsler in advarsel_map.items():
            for advarsel in advarsler:
                print(f"     {ticker:6s} – {advarsel}")

    if feil:
        print(f"  🔄 {antall_fallback} aksjer brukte fallback-data:")
        print(f"     {', '.join(feil)}")

    if ingen_data:
        print(f"  ❌ {antall_tapt} aksjer uten data og uten fallback:")
        print(f"     {', '.join(ingen_data)}")

    print(linje)
    print(f"  Totalt: {len(AKSJER)} aksjer | {antall_ok} OK | "
          f"{antall_advarsel} advarsler | {antall_fallback} fallback | {antall_tapt} tapt")
    print(linje)

    if not resultater:
        print("\nKRITISK FEIL: Ingen aksjedata hentet og ingen fallback tilgjengelig.")
        sys.exit(1)

    if len(feil) + len(ingen_data) > len(AKSJER) // 2:
        print("\nADVARSEL: Over halvparten av aksjene feilet. Sjekk Yahoo Finance-tilkoblingen.")

    # ── T4b: Datakvalitets-terskel — stopp deploy hvis dataene er ubrukelige ──
    antall_null_pris   = sum(1 for a in resultater if a.get("pris", 0) <= 0)
    antall_hoy_yield   = sum(1 for a in resultater if a.get("utbytte_yield", 0) > 30)
    antall_mangler_felt = sum(
        1 for a in resultater
        if not a.get("navn") or not a.get("ticker") or a.get("pris") is None
    )

    kritiske_feil = []
    if antall_null_pris > len(resultater) // 2:
        kritiske_feil.append(f"{antall_null_pris}/{len(resultater)} aksjer har pris = 0")
    if antall_hoy_yield > len(resultater) // 2:
        kritiske_feil.append(f"{antall_hoy_yield}/{len(resultater)} aksjer har yield > 30\u00a0%")
    if antall_mangler_felt > len(resultater) // 2:
        kritiske_feil.append(f"{antall_mangler_felt}/{len(resultater)} aksjer mangler kritiske felt")

    if kritiske_feil:
        print("\n" + "!" * 54)
        print("  KRITISK DATAKVALITETSFEIL — deploy avbrutt")
        for f_melding in kritiske_feil:
            print(f"  ✗ {f_melding}")
        print("!" * 54)
        sys.exit(2)

    # Hent OSEBX-historikk
    print("\nHenter OSEBX-historikk...")
    osebx_data, osebx_ukentlig = hent_osebx_historikk()
    if osebx_ukentlig:
        kurs_dir = os.path.join(os.path.dirname(output_path), "kurs")
        os.makedirs(kurs_dir, exist_ok=True)
        with open(os.path.join(kurs_dir, "OSEBX.json"), "w", encoding="utf-8") as f:
            json.dump(osebx_ukentlig, f, ensure_ascii=False, separators=(",", ":"))

    # Lagre til JSON
    # antall_ok/antall_feil dupliseres fra hentelogg.json med vilje. Logga er
    # 31 kB og full av per-ticker-detaljer nettleseren ikke trenger; appen
    # laster aksjer.json uansett, så to heltall her koster ingen ekstra
    # forespørsel. Uten dem kan ingen side fortelle leseren at en henting
    # feilet — og ni tickere ble servert med 16 dager gamle tall i august
    # nettopp fordi ingenting sa fra.
    output = {
        "sist_oppdatert": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kilde": "Yahoo Finance (yfinance)",
        "antall_ok": sum(1 for d in HENTEDIAGNOSTIKK.values() if d.get("ok")),
        "antall_feil": sum(1 for d in HENTEDIAGNOSTIKK.values() if not d.get("ok")),
        "aksjer": resultater,
        "osebx_historikk": osebx_data,
    }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    # Erstatt Infinity/NaN med null — ugyldig JSON som brekker nettlesere
    import math
    def _sanitize(obj):
        if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
            return None
        if isinstance(obj, dict):
            return {k: _sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_sanitize(v) for v in obj]
        return obj

    # ── Kurshistorikk skrives til egne filer per ticker ──────────────────────
    # kurs_historikk utgjorde 1,18 MB av 1,54 MB i aksjer.json, men brukes kun
    # når brukeren åpner modalen for én enkelt aksje. Den lastes derfor nå
    # etterspørselsdrevet fra data/kurs/{TICKER}.json.
    #
    # NB: feltet fjernes kun ved serialisering av aksjer.json — objektene i
    # `resultater` beholder det i minnet, slik at SEO-sidegenereringen under
    # (_generer_kurs_chart_svg) fungerer uendret i samme kjøring.
    skriv_kurshistorikk(resultater, os.path.join(os.path.dirname(output_path), "kurs"))

    output_uten_kurs = dict(output)
    output_uten_kurs["aksjer"] = [
        {k: v for k, v in a.items() if k != "kurs_historikk"} for a in resultater
    ]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(_sanitize(output_uten_kurs), f, ensure_ascii=False, indent=2)

    print(f"\nFerdig! {len(resultater)} aksjer lagret til {output_path}")
    print(f"Sist oppdatert: {output['sist_oppdatert']}")

    # Hentelogg for scripts/sjekk_utdaterte.py — fanger avnoteringer og
    # navneendringer som ellers skjules av fallback-logikken over.
    hentelogg_path = os.path.join(os.path.dirname(__file__), "..", "data", "hentelogg.json")
    with open(hentelogg_path, "w", encoding="utf-8") as f:
        json.dump({
            "sist_oppdatert": output["sist_oppdatert"],
            "antall_ok": sum(1 for d in HENTEDIAGNOSTIKK.values() if d.get("ok")),
            "antall_feil": sum(1 for d in HENTEDIAGNOSTIKK.values() if not d.get("ok")),
            "tickere": HENTEDIAGNOSTIKK,
        }, f, ensure_ascii=False, indent=2)
    print(f"Hentelogg skrevet til {hentelogg_path}")

    # Generer individuelle aksjesider, sektorsider og sitemap
    root_dir = os.path.join(os.path.dirname(__file__), "..")

    # Må settes før generatorene kalles — standard_footer() leser den.
    global DATA_SIST_OPPDATERT
    DATA_SIST_OPPDATERT = output["sist_oppdatert"]

    generer_aksjesider(resultater, root_dir)
    generer_rapportsider(resultater, root_dir)
    generer_sektorsider(resultater, root_dir)
    generer_topplistesider(resultater, root_dir)
    generer_rapportkalender(resultater, root_dir)
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    oppdater_app_noscript_liste(resultater, root_dir)
    oppdater_antall_i_sider(resultater, root_dir)
    oppdater_rundet_antall_i_sider(resultater, root_dir)
    oppdater_aarstall_i_sider(root_dir)
    oppdater_forside_uka(resultater, root_dir)
    oppdater_uke_side(resultater, root_dir)
    oppdater_bevegelser(resultater, root_dir)
    oppdater_forside_liste(resultater, root_dir)
    oppdater_forside_topp(resultater, root_dir, osebx=output.get("osebx_historikk"))
    oppdater_sokefiler(resultater, root_dir)
    oppdater_utbytteskatt(resultater, root_dir)
    oppdater_bygg_utbytteaar(resultater, root_dir)
    oppdater_forside_artikler(root_dir)
    oppdater_kalender_maaneder(resultater, root_dir)
    oppdater_utbyttekalender(resultater, root_dir)
    oppdater_frekvensartikkel(resultater, root_dir)
    import engelsk
    engelsk.generer_engelske_sider(resultater, root_dir, today)
    # Sist: lastmod hasher sidene, så markørene må være fylt først.
    generer_sitemap(resultater, root_dir, today, AKSJER)


# ── Utbyttekalender for neste år (19.10.2026, desember fra 16.11.2026) ──────
# «Utbyttekalender 2026» er det sterkeste søket nettstedet har, og årstallet i
# tittelen byttet først 1. januar. Søkene etter neste års kalender kommer mot
# slutten av året. Fra 1. desember står derfor begge årene i tittelen og i
# lenketekstene. Månedsoversikten under svarer på «når går aksjene ex neste
# år» allerede fra november, så den har sin egen grense.
KALENDER_NESTE_AAR_FRA_MND = 12
EXMND_NESTE_AAR_FRA_MND = 11
# Fram til og med mai står også fjoråret i kalenderen (22.12.2026). Uten det gikk
# siden fra 277 ex-datoer til 2 ved nyttår, og tittelen mistet 2026 mens de
# fleste fortsatt søker på det. Fra juni er det meste av årets utbytte betalt.
KALENDER_FJORAAR_TIL_MND = 5
EXMND_VIS = 8   # selskaper per måned før «Vis alle»


def kalenderaar(i_dag):
    """Årene kalenderen dekker: [2026, 2027] fra desember 2026 til og med mai
    2027, ellers bare inneværende år. Tittelen er dermed den samme over nyttår."""
    if i_dag.month >= KALENDER_NESTE_AAR_FRA_MND:
        return [i_dag.year, i_dag.year + 1]
    if i_dag.month <= KALENDER_FJORAAR_TIL_MND:
        return [i_dag.year - 1, i_dag.year]
    return [i_dag.year]


def kalenderaar_tekst(i_dag):
    """«2026», eller «2026 og 2027» fra desember til og med mai."""
    return " og ".join(str(a) for a in kalenderaar(i_dag))


def tabellaar(i_dag):
    """Årene i hovedtabellen. Fjoråret har sin egen tabell lenger ned."""
    return [a for a in kalenderaar(i_dag) if a >= i_dag.year]


def ex_maaneder(aksjer):
    """{1..12: [rader]}: aksjer som betaler i dag, etter månedene de pleier å gå ex.

    Månedene er `utbetalingsmaaneder`, som tross navnet er ex-måneder: en måned
    teller når aksjen har gått ex i den i minst to av de siste årene. Aksjer
    der et oppkjøp, en fusjon eller en avvikling er meldt, er ikke med, siden
    de kanskje ikke finnes neste år. Største selskap først i hver måned.
    """
    ut = {m: [] for m in range(1, 13)}
    for a in aksjer:
        if not _TICKER_RE.match(a.get("ticker") or ""):
            continue
        if not (a.get("utbytte_yield") or 0) > 0 or hendelse_uten_mal(a):
            continue
        for m in set(a.get("utbetalingsmaaneder") or []):
            if isinstance(m, int) and 1 <= m <= 12:
                ut[m].append(a)
    for rader in ut.values():
        rader.sort(key=lambda a: (-(a.get("markedsverdi_mrd") or 0), a["ticker"]))
    return ut


def _travleste_maaneder(per_mnd, antall=3, navn=None, og=" og "):
    """«mars (38), april (29) og mai (49)»: de travleste, i kalenderrekkefølge."""
    navn = navn or MAANEDSNAVN.__getitem__
    topp = sorted(sorted(per_mnd, key=lambda m: -len(per_mnd[m]))[:antall])
    deler = [f"{navn(m)} ({len(per_mnd[m])})" for m in topp if per_mnd[m]]
    if not deler:
        return ""
    return deler[0] if len(deler) == 1 else ", ".join(deler[:-1]) + og + deler[-1]


def _exmnd_tittel(i_dag):
    """Årstallet i overskriften følger søket: neste år fra november, inneværende
    år fram til sommeren. Fra juli er det meste av året passert, og da er
    spørsmålet «når i året», ikke «når i år»."""
    if i_dag.month >= EXMND_NESTE_AAR_FRA_MND:
        return (f"Når går aksjene ex-utbytte i {i_dag.year + 1}?",
                f"De fleste selskapene har ikke annonsert ex-datoene for {i_dag.year + 1} ennå. "
                "Oversikten viser i hvilke måneder hver aksje har gått ex de siste årene, "
                "og er det beste anslaget til datoene kommer.")
    return (f"Når går aksjene ex-utbytte i {i_dag.year}?" if i_dag.month <= 6
            else "Når i året går aksjene ex-utbytte?",
            "Kalenderen over viser bare datoer selskapene har annonsert, og de fleste "
            "annonserer først med kvartalsrapporten. Oversikten viser i hvilke måneder "
            "hver aksje har gått ex de siste årene.")


EXMND_NB = {
    "tittel": _exmnd_tittel,
    "regel": (" En måned er med når aksjen har gått ex i den i minst to av de siste årene, "
              "og utbyttet kommer på kontoen én til to uker etter ex-datoen."),
    "travlest": lambda per_mnd: (f" Flest går ex i {t}." if (t := _travleste_maaneder(per_mnd)) else ""),
    "lenke": lambda a: _tett_lenke(a),
    "maaned": lambda m: MAANEDSNAVN[m].capitalize(),
    "antall": lambda n: f'{n} {"aksje" if n == 1 else "aksjer"}',
    "ingen": "Ingen aksjer har pleid å gå ex i denne måneden.",
    "vis_alle": lambda n: f"Vis alle {n}",
    "note": ("Selskaper der et oppkjøp, en fusjon eller en avvikling er meldt, er ikke med. Anslaget bygger "
             "på historikken og er ingen garanti for at selskapet betaler. Se hvilke måneder dine egne aksjer "
             'dekker i <a href="/verktoy/utbytteaar/" class="underline">Bygg utbytteåret</a>.'),
}


def lag_exmnd_blokk(aksjer, i_dag, ordbok=None):
    """Statisk månedsoversikt til utbyttekalenderen, på språket i `ordbok`
    (EXMND_NB, engelsk.EXMND_EN). Ren funksjon."""
    o = ordbok or EXMND_NB
    per_mnd = ex_maaneder(aksjer)
    tittel, intro = o["tittel"](i_dag)
    intro += o["regel"] + o["travlest"](per_mnd)

    def _lenke(a):
        href, attr, navn = o["lenke"](a)
        return (f'<a href="{href}"{attr} class="text-green-700 dark:text-green-400 '
                f'hover:underline">{navn}</a>')

    kort = []
    for m in range(1, 13):
        rader = per_mnd[m]
        n = len(rader)
        hode = (f'        <h3 class="font-semibold text-gray-900 dark:text-gray-100">'
                f'{o["maaned"](m)} <span class="text-xs font-normal text-gray-500 '
                f'dark:text-gray-400">· {o["antall"](n)}</span></h3>')
        if not rader:
            kropp = ('        <p class="text-sm text-gray-500 dark:text-gray-400 mt-1">'
                     f'{o["ingen"]}</p>')
        else:
            kropp = (f'        <p class="text-sm mt-1 leading-relaxed">'
                     f'{", ".join(_lenke(a) for a in rader[:EXMND_VIS])}</p>')
            if n > EXMND_VIS:
                kropp += (
                    '\n        <details class="text-sm mt-2">'
                    f'<summary class="cursor-pointer py-3 text-green-700 dark:text-green-400">{o["vis_alle"](n)}</summary>'
                    f'<p class="mt-1 leading-relaxed">{", ".join(_lenke(a) for a in rader[EXMND_VIS:])}</p>'
                    '</details>')
        kort.append('      <div class="rounded-xl border border-gray-200 dark:border-gray-800 '
                    'bg-white dark:bg-gray-900 p-4">\n' + hode + "\n" + kropp + "\n      </div>")
    return "\n".join([
        '    <section class="space-y-4" aria-labelledby="exmnd-tittel">',
        f'      <h2 id="exmnd-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">{tittel}</h2>',
        f'      <p class="text-sm text-gray-600 dark:text-gray-400 leading-relaxed les">{intro}</p>',
        '      <div class="grid gap-3 sm:grid-cols-2">',
        *kort,
        '      </div>',
        f'      <p class="text-xs text-gray-500 dark:text-gray-400 les">{o["note"]}</p>',
        '    </section>',
    ])


_EXMND_MONSTER = re.compile(r"<!--EXMND:START-->.*?<!--EXMND:SLUTT-->", re.S)


def oppdater_kalender_maaneder(aksjer, root_dir: str, i_dag=None):
    """Fyller månedsoversikten i /utbyttekalender/. True når filen ble endret."""
    if i_dag is None:
        try:
            from zoneinfo import ZoneInfo
            i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
        except ImportError:
            i_dag = datetime.date.today()
    sti = os.path.join(root_dir, "utbyttekalender", "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _EXMND_MONSTER.search(innhold):
        print("  Utbyttekalenderen mangler <!--EXMND:START-->-markøren; oversikten er ikke oppdatert.")
        return False
    blokk = lag_exmnd_blokk(aksjer, i_dag)
    nytt = _EXMND_MONSTER.sub(lambda m: "<!--EXMND:START-->\n" + blokk + "\n    <!--EXMND:SLUTT-->",
                              innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── Utbyttekalenderen som ferdig HTML (16.11.2026) ───────────────────────────
# «Utbyttekalender 2026» og «utbytte kalender 2026» ga 2 300 visninger på tre
# måneder og under 1 % klikk. Kalenderen ble tegnet av JavaScript fra
# aksjer.json, så HTML-en Google leste sa «Laster kalender…». Nå skriver
# datajobben hele tabellen: hver ex-dato i året, passerte og kommende, med
# selskap, beløp, kjøp senest og status. JavaScript legger søk, sortering og
# filtre oppå radene som finnes, og bygger aldri tabellen selv.
#
# Kildene er de samme som ellers på siden: `utbetalinger` (Yahoo-serien etter
# NewsWeb-utfyllingen) for passerte ex-datoer, og `ex_dato` med det annonserte
# beløpet for kommende. Et beløp i en annen valuta vises i den valutaen, og
# aldri regnet om.

KAL_BETALT_ETTER_DAGER = 31   # uten kjent betalingsdato: betalt når ex-datoen er så gammel
KAL_NESTE_DAGER = 7
# Rekkefølgen er det leseren trenger først: ex-datoen og kjøpsfristen synes ved
# 390 px uten å rulle (designrapporten 6.12.2026). Sektor står sist, som på /aksjer/.
_KAL_KOLONNER = ["selskap", "ex", "kjop", "utbytte", "yield", "betaling", "status", "frekvens", "sektor"]
_KAL_TALLKOLONNER = {"utbytte", "yield"}


def kalender_rader(aksjer, i_dag, aar=None):
    """Alle ex-datoer for kalenderen: årets passerte og alle kommende. Ren funksjon.

    Med `aar` gir den bare ex-datoene i det året (fjorårets tabell).

    Rekkefølgen er den siden viser uten JavaScript: kommende ex-datoer først,
    tidligste først, deretter passerte, nyeste først. En ex-dato i dag er
    kommende, siden den står i dagens kalender, men fristen for å kjøpe er ute.
    """
    rader = {}
    maal = aar or i_dag.year
    for a in aksjer:
        ticker = a.get("ticker") or ""
        if not _TICKER_RE.match(ticker):
            continue
        felles = {"ticker": ticker, "navn": _kort_selskapsnavn(a.get("navn") or ticker), "aksje": a,
                  "sektor": a.get("sektor") or "", "frekvens": a.get("frekvens") or "",
                  "yield": a.get("utbytte_yield") or 0, "mv": a.get("markedsverdi_mrd") or 0}
        utbetalinger = a.get("utbetalinger")
        if utbetalinger is None:
            utbetalinger = [[u.get("ex_dato"), u.get("belop")]
                            for u in (a.get("utbytte_12m_liste") or [])]
        for par in utbetalinger:
            ex = _iso_dato(par[0] if par else None)
            if not ex or ex.year != maal:
                continue
            belop = par[1] if len(par) > 1 else None
            rader[(ticker, ex)] = dict(felles, ex=ex, belop=belop or None,
                                       valuta="NOK" if belop else None)
        ex_d = _iso_dato(a.get("ex_dato"))
        if ex_d and (ex_d.year == maal or (aar is None and ex_d >= i_dag)):
            rad = rader.get((ticker, ex_d)) or dict(felles, ex=ex_d, belop=None, valuta=None)
            if not rad["belop"]:
                utland = a.get("annonsert_utland") or {}
                if a.get("annonsert_utbytte") and a.get("annonsert_ex") == a.get("ex_dato"):
                    rad["belop"], rad["valuta"] = a["annonsert_utbytte"], "NOK"
                elif utland.get("belop") and utland.get("ex") == a.get("ex_dato"):
                    rad["belop"], rad["valuta"] = utland["belop"], utland.get("valuta")
            rad["betaling"] = _iso_dato(a.get("betaling_dato"))
            rad["forslag"] = bool(ex_forbehold_gjelder(a, i_dag))
            rader[(ticker, ex_d)] = rad

    ut = []
    for rad in rader.values():
        rad.setdefault("betaling", None)
        rad.setdefault("forslag", False)
        rad["kjop"] = forrige_borsdag(rad["ex"])
        rad["kommende"] = rad["ex"] >= i_dag
        if rad["forslag"]:
            rad["status"] = "foreslatt"
        elif rad["betaling"]:
            rad["status"] = "betalt" if rad["betaling"] <= i_dag else "vedtatt"
        elif rad["ex"] <= i_dag - datetime.timedelta(days=KAL_BETALT_ETTER_DAGER):
            rad["status"] = "betalt"
        else:
            rad["status"] = "vedtatt"
        ut.append(rad)
    kommende = sorted((r for r in ut if r["kommende"]), key=lambda r: (r["ex"], -r["mv"], r["ticker"]))
    passerte = sorted((r for r in ut if not r["kommende"]),
                      key=lambda r: (-r["ex"].toordinal(), -r["mv"], r["ticker"]))
    return kommende + passerte


def kalender_fjorrader(aksjer, i_dag):
    """Fjorårets ex-datoer, nyeste først, til og med mai. Ellers en tom liste."""
    if i_dag.month > KALENDER_FJORAAR_TIL_MND:
        return []
    return kalender_rader(aksjer, i_dag, aar=i_dag.year - 1)


def _kal_belop(belop, valuta):
    """«3,55 NOK», «0,0342 USD». Små beløp får flere desimaler, så 0,0342 ikke blir 0,03."""
    if not belop:
        return "—"
    desimaler = 2
    while desimaler < 4 and round(belop, desimaler) != round(belop, 4):
        desimaler += 1
    return f"{_nf(belop, desimaler)} {valuta or ''}".rstrip(" ")


def _kal_dato(d):
    return f"{d.day:02d}.{d.month:02d}.{d.year}" if d else "—"


def kalender_tittel(i_dag):
    """«Utbyttekalender 2026: ex-datoer, beløp og siste kjøpsdag».

    Uten «| exday.no»: med den passerer tittelen 60 tegn, og Google viser
    nettstedsnavnet ved siden av adressen likevel."""
    return f"Utbyttekalender {kalenderaar_tekst(i_dag)}: ex-datoer, beløp og siste kjøpsdag"


def kalender_meta(i_dag):
    """Beskrivelsen: hva siden har, uten tall som flytter seg. Høyst 155 tegn.

    24.11.2026 viste Google «9 ex-datoer de neste 30 dagene – neste: Höegh
    Autoliners 23. nov.» da datoen var passert. En beskrivelse leses dager
    etter at den ble skrevet, så den bærer bare det som gjelder hele året."""
    aar = kalenderaar_tekst(i_dag)
    tekst = (f"Alle ex-datoer på Oslo Børs i {aar} med beløp per aksje, siste kjøpsdag "
             "og utbetalingsdato. Kontrollert mot børsmeldingene.")
    if len(tekst + " Oppdateres daglig.") <= 155:
        tekst += " Oppdateres daglig."
    return tekst if len(tekst) <= 155 else tekst[:152].rstrip() + "…"


KALENDER_STI = [("Utbyttekalender", "/utbyttekalender/")]


def lag_kalender_hode(rader, i_dag):
    """<title>, beskrivelser og JSON-LD mellom KAL-HODE-markørene. Ren funksjon."""
    import html as _html
    tittel = kalender_tittel(i_dag)
    meta = kalender_meta(i_dag)
    url = "https://exday.no/utbyttekalender/"
    # Samme sti som den synlige brødsmulen i lag_kalender_kropp(), uten årstall.
    _, brod_ld = brodsmule(KALENDER_STI)
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": tittel, "description": meta, "url": url,
             "inLanguage": "nb-NO",
             "publisher": {"@type": "Organization", "name": "exday.no", "url": "https://exday.no"}},
            brod_ld,
        ],
    }
    t, m = _html.escape(tittel), _html.escape(meta)
    return "\n".join([
        f"  <title>{t}</title>",
        f'  <meta name="description" content="{m}" />',
        f'  <meta property="og:title" content="{t}" />',
        f'  <meta property="og:description" content="{m}" />',
        f'  <meta name="twitter:title" content="{t}" />',
        f'  <meta name="twitter:description" content="{m}" />',
        '  <script type="application/ld+json">',
        json.dumps(ld, ensure_ascii=False, indent=2).replace("</", "<\\/"),
        "  </script>",
    ])


def _kal_oppsummering(antall, kommende):
    passerte = antall - kommende
    if passerte:
        return (f"{antall} ex-datoer: {kommende} kommende, tidligste først, "
                f"og {passerte} passerte, nyeste først.")
    # de første dagene i januar
    return "1 kommende ex-dato." if kommende == 1 else f"{kommende} kommende ex-datoer, tidligste først."


# Ordene på /utbyttekalender/. engelsk.KALENDER_EN har de samme nøklene, og
# funksjonene under bygger begge sidene (eieren 26.12.2026).
KALENDER_NB = {
    "kolonner": {"selskap": "Aksje", "ex": "Ex-dato", "kjop": "Kjøp senest", "utbytte": "Utbytte per aksje",
                 "yield": "Yield", "betaling": "Betaling", "status": "Status", "frekvens": "Frekvens",
                 "sektor": "Sektor"},
    "status": {"foreslatt": "Foreslått", "vedtatt": "Vedtatt", "betalt": "Betalt"},
    "lenke": lambda a: _tett_lenke(a),
    "sektor": lambda s: s,
    "frekvens": lambda f: f,
    "dato": lambda d: _kal_dato(d),
    "kort_dato": lambda d: _kort_dato(d),
    "belop": lambda b, v: _kal_belop(b, v),
    "pst": lambda x: _pst(x, 2),
    "brodsmule": lambda: brodsmule(KALENDER_STI)[0],
    "h1": lambda i_dag: f"Utbyttekalender {kalenderaar_tekst(i_dag)}",
    "ingress": ("Du må eie aksjen før ex-datoen for å få utbyttet, så siste dag å kjøpe er børsdagen før. "
                "Her er alle ex-datoene på Oslo Børs og Euronext Growth i år, med beløp, kjøpsfrist og "
                "betalingsdato."),
    "abonner": lambda: kalender_abonnement("https://exday.no/utbyttekalender/exday.ics"),
    "snarveier": lambda aar: (["Ex-datoer " + str(aar), "Måned for måned", "Ex-datoer " + str(aar - 1)],
                              "Snarveier i kalenderen"),
    "uke_tittel": "Ex-datoer de neste sju dagene",
    "per_aksje": "per aksje",
    "uten_belop": "beløpet er ikke meldt i kroner ennå",
    "forslag": " · foreslått, ikke vedtatt",
    "uke_rad": lambda ex, kjop: f"ex {ex} · kjøp senest {kjop}",
    "uke_tom": "Ingen ex-datoer de neste sju dagene.",
    "uke_neste": lambda lenke, dato: f" Neste er {lenke} {dato}.",
    "uke_videre": ('Se også <a href="/uke/" class="text-green-700 dark:text-green-400 hover:underline">'
                   "denne uka på Oslo Børs</a> med utbetalinger og rapporter."),
    "tabell_tittel": lambda aar: f"Alle ex-datoer {aar}",
    "tabell_navn": lambda aar: f"Ex-datoer på Oslo Børs {aar}",
    "og": " og ",
    "oppsummering": _kal_oppsummering,
    "hentet": lambda h: f" Tallene er hentet {t}." if (t := _hentet_oslo(h)) else "",
    "note": ("Beløpet er per aksje og står i valutaen selskapet har meldt. Passerte beløp er i kroner, slik de "
             "ble utbetalt. Yield er aksjens direkteavkastning på dagens kurs, ikke for den enkelte utbetalingen. "
             f"«Betalt» uten kjent betalingsdato betyr at ex-datoen er mer enn {KAL_BETALT_ETTER_DAGER} dager gammel."),
    "fjor_tittel": lambda aar: f"Ex-datoer og utbytte i {aar}",
    "fjor_intro": lambda aar: (f"Utbyttene som gikk ex i fjor. Datoene for {aar} kommer ofte på omtrent samme tid av "
                               "året, men beløpene kan bli andre. Yield er dagens direkteavkastning, ikke fjorårets."),
    "fjor_vis": lambda n, aar: f"Vis alle {n} ex-datoene i {aar}",
}


def _kal_rad_html(r, data=True, ordbok=None):
    """Én rad. `data` er attributtene assets/utbyttekalender.js leser; fjorårets
    tabell har ingen filtre og klarer seg uten."""
    import html as _html
    o = ordbok or KALENDER_NB
    href, hl, navn = o["lenke"](r["aksje"])
    sektor, frekvens = _html.escape(o["sektor"](r["sektor"])), _html.escape(o["frekvens"](r["frekvens"]))
    status = r["status"]
    attr = (f'data-ticker="{r["ticker"]}" data-navn="{_html.escape(r["navn"])}" data-sektor="{sektor}" '
            f'data-frekvens="{frekvens}" data-ex="{r["ex"].isoformat()}" '
            f'data-kjop="{r["kjop"].isoformat()}" '
            f'data-betaling="{r["betaling"].isoformat() if r["betaling"] else ""}" '
            f'data-belop="{r["belop"] or ""}" data-valuta="{r["valuta"] or ""}" '
            f'data-yield="{round(r["yield"], 2) if r["yield"] else 0}" data-status="{status}"')
    yield_ = o["pst"](r["yield"]) if r["yield"] else "—"
    bet = (f'<time datetime="{r["betaling"].isoformat()}">{o["dato"](r["betaling"])}</time>'
           if r["betaling"] else "—")
    return ((f"<tr {attr}>" if data else "<tr>") +
            f'<td class="kal-selskap"><a href="{href}"{hl}><span class="tett-ticker">{r["ticker"]}</span>'
            f'<span class="tett-navn">{navn}</span></a></td>'
            f'<td><time datetime="{r["ex"].isoformat()}">{o["dato"](r["ex"])}</time></td>'
            f'<td><time datetime="{r["kjop"].isoformat()}">{o["dato"](r["kjop"])}</time></td>'
            f'<td class="tall">{o["belop"](r["belop"], r["valuta"])}</td>'
            f'<td class="tall tett-yield">{yield_}</td>'
            f"<td>{bet}</td>"
            f'<td class="kal-status kal-status-{status}">{o["status"][status]}</td>'
            f'<td>{frekvens or "—"}</td>'
            f'<td class="kal-sektor">{sektor or "—"}</td>'
            "</tr>")


def _kal_hode(sortert=True, ordbok=None):
    o = ordbok or KALENDER_NB
    return "".join(
        f'<th scope="col"' + (f' data-kol="{k}"' if sortert else "")
        + (' class="tall"' if k in _KAL_TALLKOLONNER else "")
        + (' aria-sort="ascending"' if sortert and k == "ex" else "") + f">{o['kolonner'][k]}</th>"
        for k in _KAL_KOLONNER)


_KAL_PILLE = ("inline-flex items-center min-h-11 px-4 rounded-full border border-gray-200 dark:border-gray-800 "
              "bg-white dark:bg-gray-900 text-green-700 dark:text-green-400 hover:underline")


def kalender_snarveier(lenker, etikett):
    """Snarveiene mellom årene øverst i kalenderen. Delt med den engelske siden."""
    return (f'      <nav aria-label="{etikett}" class="flex flex-wrap gap-2 text-sm">'
            + "".join(f'<a href="#{anker}" class="{_KAL_PILLE}">{tekst}</a>' for anker, tekst in lenker)
            + "</nav>")


_ABONNER_TEKST = {
    "nb": ("Få ex-datoene i kalenderen din",
           "Nye ex-datoer kommer inn av seg selv når selskapene melder dem.",
           "iPhone, iPad og Mac", "Google Kalender",
           "Outlook og andre: velg å abonnere på en kalender fra nettet, og lim inn adressen",
           "Fila har en påminnelse klokka ni dagen før siste kjøpsdag. Google Kalender hopper "
           "ofte over slike påminnelser, så legg inn et eget varsel på kalenderen der."),
    "en": ("Get the ex-dividend dates in your calendar",
           "New dates come in by themselves when the companies announce them.",
           "iPhone, iPad and Mac", "Google Calendar",
           "Outlook and others: choose to subscribe to a calendar from the web, and paste the address",
           "The feed has a reminder at nine in the morning, the day before the last day to buy. "
           "Google Calendar often drops such reminders, so set a notification on the calendar there."),
}


def _har_kommende_ex(a, i_dag):
    """Ex-datoen ligger foran oss, så det er tid til å kjøpe eller bli varslet."""
    return str(a.get("ex_dato") or "") > i_dag.isoformat()


def kalender_abonnement(adresse, sprak="nb"):
    """Boksen med kalenderabonnementet, på begge språk. Ren funksjon.

    Fila har ligget der siden november uten at den norske kalenderen lenket til
    den (rettet 26.12.2026). webcal:// åpner kalenderen på Apple-enheter. Google
    har ingen dokumentert lenke, men denne formen brukes av andre og viser et
    spørsmål før noe legges til. Resten limer inn adressen.
    """
    tittel, hva, apple, google, andre, varsel = _ABONNER_TEKST[sprak]
    webcal = "webcal://" + adresse.split("://", 1)[1]
    google_url = ("https://calendar.google.com/calendar/render?cid="
                  + urllib.parse.quote(webcal, safe=""))
    return (f'      <details class="kal-abonner"><summary>{tittel}</summary>\n'
            f'        <div id="abonner" class="les"><p>{hva}</p>\n'
            f'        <p class="kal-abonner-valg"><a href="{webcal}">{apple}</a>'
            f'<a href="{google_url}" target="_blank" rel="noopener">{google}</a></p>\n'
            f'        <p>{andre} <code>{adresse}</code></p>\n'
            f'        <p>{varsel}</p></div>\n'
            '      </details>')


def lag_kalender_fjoraar(fjor, i_dag, ordbok=None):
    """Fjorårets ex-datoer i sin egen tabell under årets. Tom uten rader. Ren funksjon."""
    if not fjor:
        return ""
    o = ordbok or KALENDER_NB
    aar = i_dag.year - 1
    rader_html = "\n".join("        " + _kal_rad_html(r, data=False, ordbok=o) for r in fjor)
    return "\n".join([
        '    <section class="space-y-3" aria-labelledby="kal-fjor-tittel">',
        f'      <h2 id="kal-fjor-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">{o["fjor_tittel"](aar)}</h2>',
        f'      <p class="text-sm text-gray-600 dark:text-gray-400 les">{o["fjor_intro"](i_dag.year)}</p>',
        '      <details class="text-sm">'
        '<summary class="cursor-pointer py-3 text-green-700 dark:text-green-400">'
        f'{o["fjor_vis"](len(fjor), aar)}</summary>',
        '      <div class="kal-ramme tabell-ramme tett-ramme">',
        f'      <table class="kal-tabell tett-tabell tabell-fast tett-stablet" aria-label="{o["tabell_navn"](aar)}">',
        f"        <thead><tr>{_kal_hode(sortert=False, ordbok=o)}</tr></thead>",
        "        <tbody>",
        rader_html,
        "        </tbody>",
        "      </table>",
        "      </div>",
        "      </details>",
        "    </section>",
    ])


def lag_kalender_kropp(rader, i_dag, hentet=None, fjor=(), ordbok=None):
    """Overskrift, forklaring, neste ukes ex-datoer og hele tabellen. Ren funksjon.

    `fjor` er fjorårets rader; de står i en egen blokk, men gir snarveien hit.
    `ordbok` er ordene på språket siden har (KALENDER_NB, engelsk.KALENDER_EN)."""
    o = ordbok or KALENDER_NB
    tabell_aar = o["og"].join(str(a) for a in tabellaar(i_dag))
    slutt = i_dag + datetime.timedelta(days=KAL_NESTE_DAGER)
    uka = [r for r in rader if i_dag < r["ex"] <= slutt]
    kommende = [r for r in rader if r["kommende"]]

    if uka:
        linjer = []
        for r in uka:
            href, hl, navn = o["lenke"](r["aksje"])
            belop = (f'{o["belop"](r["belop"], r["valuta"])} {o["per_aksje"]}' if r["belop"]
                     else o["uten_belop"])
            forslag = o["forslag"] if r["status"] == "foreslatt" else ""
            linjer.append(
                '        <li class="kal-uke-rad">'
                f'<a href="{href}"{hl} class="font-semibold text-gray-900 dark:text-gray-100 hover:underline">'
                f'{navn}</a> <span class="text-gray-500 dark:text-gray-400">{r["ticker"]}</span>'
                f'<br><span class="text-xs text-gray-600 dark:text-gray-400">{belop} · '
                f'{o["uke_rad"](o["kort_dato"](r["ex"]), o["kort_dato"](r["kjop"]))}{forslag}</span></li>')
        uke_innhold = ('      <ul class="grid gap-3 sm:grid-cols-2 text-sm">\n'
                       + "\n".join(linjer) + "\n      </ul>")
    else:
        neste = next((r for r in rader if r["ex"] > slutt), None)
        neste_tekst = ""
        if neste:
            href, hl, navn = o["lenke"](neste["aksje"])
            neste_tekst = o["uke_neste"](
                f'<a href="{href}"{hl} class="text-green-700 dark:text-green-400 hover:underline">{navn}</a>',
                o["kort_dato"](neste["ex"]))
        uke_innhold = ('      <p class="text-sm text-gray-600 dark:text-gray-400">'
                       + o["uke_tom"] + neste_tekst + "</p>")

    snarvei = []
    if fjor:
        tekster, etikett = o["snarveier"](i_dag.year)
        snarvei = [kalender_snarveier(list(zip(("kal-tittel", "exmnd-tittel", "kal-fjor-tittel"), tekster)),
                                      etikett)]
    rader_html = "\n".join("        " + _kal_rad_html(r, ordbok=o) for r in rader)
    return "\n".join([
        '    <div class="space-y-3 max-w-3xl">',
        '      ' + o["brodsmule"](),
        f'      <h1 class="side-h1">{o["h1"](i_dag)}</h1>',
        '      <p class="text-sm sm:text-base text-gray-600 dark:text-gray-400 leading-relaxed les">'
        f'{o["ingress"]}</p>',
        o["abonner"](),
        *snarvei,
        '    </div>',
        '    <section class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 space-y-3" aria-labelledby="kal-uke-tittel">',
        f'      <h2 id="kal-uke-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">{o["uke_tittel"]}</h2>',
        uke_innhold,
        f'      <p class="text-xs text-gray-500 dark:text-gray-400">{o["uke_videre"]}</p>',
        '    </section>',
        '    <section class="space-y-3" aria-labelledby="kal-tittel">',
        f'      <h2 id="kal-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">{o["tabell_tittel"](tabell_aar)}</h2>',
        '      <p class="text-sm text-gray-600 dark:text-gray-400 les" id="kal-oppsummering">'
        f'{o["oppsummering"](len(rader), len(kommende))}{o["hentet"](hentet)}</p>',
        '      <div id="kal-kontroller" class="kal-kontroller" hidden></div>',
        '      <div class="kal-ramme tabell-ramme tett-ramme">',
        '      <table class="kal-tabell tett-tabell tabell-fast tett-stablet" id="kal-tabell">',
        f'        <caption class="sr-only">{o["tabell_navn"](tabell_aar)}</caption>',
        f"        <thead><tr>{_kal_hode(ordbok=o)}</tr></thead>",
        '        <tbody id="kal-rader">',
        rader_html,
        "        </tbody>",
        "      </table>",
        "      </div>",
        f'      <p class="text-xs text-gray-500 dark:text-gray-400 les">{o["note"]}</p>',
        "    </section>",
    ])


def _ics_tekst(s):
    return (str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\n", "\\n"))


def _ics_brett(linje):
    """Bretter en linje til høyst 75 byte, som RFC 5545 krever."""
    deler, del_, lengde = [], "", 0
    for tegn in linje:
        n = len(tegn.encode("utf-8"))
        if lengde + n > (75 if not deler else 74):
            deler.append(del_)
            del_, lengde = "", 0
        del_ += tegn
        lengde += n
    deler.append(del_)
    return "\r\n ".join(deler)


def lag_kalender_ics(rader, i_dag):
    """Abonnerbar kalender (/utbyttekalender/exday.ics). Ren funksjon.

    Én heldagshendelse per ex-dato med påminnelse kl. 09 dagen før siste
    kjøpsdag, samme form som knappene i assets/utbyttekalender.js lager.
    UID er ticker og ex-dato, så en kalender som abonnerer, oppdaterer
    hendelsen i stedet for å lage en ny. DTSTAMP er dagens dato, så filen
    bare endres når innholdet eller dagen gjør det.
    """
    stempel = f"{i_dag:%Y%m%d}T000000Z"
    linjer = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//exday.no//Utbyttekalender//NO",
              "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Utbyttekalender exday.no",
              "X-PUBLISHED-TTL:PT12H"]
    for r in sorted(rader, key=lambda r: (r["ex"], r["ticker"])):
        ex = r["ex"]
        dager_for = (ex - r["kjop"]).days + 1
        belop = _kal_belop(r["belop"], r["valuta"]).replace(" ", " ") if r["belop"] else ""
        beskr = "\n".join(x for x in [
            f"Siste dag å kjøpe med rett på utbyttet: {_kal_dato(r['kjop'])}.",
            f"Utbytte: {belop} per aksje." if belop else "",
            "Utbyttet er foreslått, ikke vedtatt." if r.get("status") == "foreslatt" else "",
            f"Betaling: {_kal_dato(r['betaling'])}." if r.get("betaling") else "",
            f"https://exday.no/aksjer/{r['ticker']}/"] if x)
        tittel = f"Ex-dato {r['navn']} ({r['ticker']})" + (f" {belop}" if belop else "")
        linjer += [
            "BEGIN:VEVENT", f"UID:{r['ticker']}-{ex:%Y%m%d}@exday.no", f"DTSTAMP:{stempel}",
            f"DTSTART;VALUE=DATE:{ex:%Y%m%d}",
            f"DTEND;VALUE=DATE:{ex + datetime.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_tekst(tittel)}", f"DESCRIPTION:{_ics_tekst(beskr)}",
            f"URL:https://exday.no/aksjer/{r['ticker']}/",
            "BEGIN:VALARM", "ACTION:DISPLAY",
            "DESCRIPTION:" + _ics_tekst(f"Kjøp {r['ticker']} senest i morgen for å få utbyttet"),
            f"TRIGGER:-PT{dager_for * 24 - 9}H", "END:VALARM", "END:VEVENT"]
    linjer.append("END:VCALENDAR")
    return "\r\n".join(_ics_brett(l) for l in linjer) + "\r\n"


_KAL_HODE_MONSTER = re.compile(r"<!--KAL-HODE:START-->.*?<!--KAL-HODE:SLUTT-->", re.S)
_KAL_FJOR_MONSTER = re.compile(r"<!--KAL-FJOR:START-->.*?<!--KAL-FJOR:SLUTT-->", re.S)
_KAL_MONSTER = re.compile(r"<!--KAL:START-->.*?<!--KAL:SLUTT-->", re.S)


def oppdater_utbyttekalender(aksjer, root_dir: str, i_dag=None, hentet=None):
    """Skriver hode og tabell i /utbyttekalender/. True når filen ble endret."""
    if i_dag is None:
        try:
            from zoneinfo import ZoneInfo
            i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
        except ImportError:
            i_dag = datetime.date.today()
    sti = os.path.join(root_dir, "utbyttekalender", "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not (_KAL_HODE_MONSTER.search(innhold) and _KAL_MONSTER.search(innhold)):
        print("  Utbyttekalenderen mangler KAL-markørene; tabellen er ikke oppdatert.")
        return False
    rader = kalender_rader(aksjer, i_dag)
    hode = lag_kalender_hode(rader, i_dag)
    fjor = kalender_fjorrader(aksjer, i_dag)
    if fjor and not _KAL_FJOR_MONSTER.search(innhold):
        print("  Utbyttekalenderen mangler <!--KAL-FJOR:START-->; fjoråret er ikke skrevet.")
        fjor = []
    kropp = lag_kalender_kropp(rader, i_dag, hentet if hentet is not None else DATA_SIST_OPPDATERT, fjor)
    nytt = _KAL_HODE_MONSTER.sub(lambda m: "<!--KAL-HODE:START-->\n" + hode + "\n  <!--KAL-HODE:SLUTT-->",
                                 innhold, count=1)
    nytt = _KAL_MONSTER.sub(lambda m: "<!--KAL:START-->\n" + kropp + "\n    <!--KAL:SLUTT-->",
                            nytt, count=1)
    fjor_html = lag_kalender_fjoraar(fjor, i_dag)
    nytt = _KAL_FJOR_MONSTER.sub(
        lambda m: "<!--KAL-FJOR:START-->" + (f"\n{fjor_html}\n    " if fjor_html else "") + "<!--KAL-FJOR:SLUTT-->",
        nytt, count=1)
    print(f"  Utbyttekalender: {len(rader)} ex-datoer skrevet"
          + (f", og {len(fjor)} fra {i_dag.year - 1}" if fjor else ""))
    # Abonnerbar kalender ved siden av siden. Skrives bare når den endres.
    ics_sti = os.path.join(root_dir, "utbyttekalender", "exday.ics")
    ics = lag_kalender_ics(rader, i_dag)
    try:
        with open(ics_sti, encoding="utf-8", newline="") as f:
            gammel_ics = f.read()
    except OSError:
        gammel_ics = None
    if ics != gammel_ics:
        with open(ics_sti, "w", encoding="utf-8", newline="") as f:
            f.write(ics)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── Frekvensfordelingen i «Slik leser du utbyttekalenderen» (30.10.2026) ─────
# Tabellen og setningene rundt den ble skrevet for hånd i august. To måneder
# senere summerte tabellen til 160 aksjer i en katalog på 155, teksten under
# sa 32 kvartalsvise mot tabellens 31, og HSHP sto med 3,5 % mot 10,9 %.
# «År på rad» var dessuten regnet fra antall år med utbytte, ikke rekken.
# Alt med tall i den delen av artikkelen fylles derfor fra dataene, mellom
# <!--FREKV:navn--> og <!--/FREKV-->, og setningene som trekker en slutning
# fra tallene, skrives bare når tallene bærer den.
FREKVENS_ARTIKKEL = os.path.join("artikler", "slik-leser-du-utbyttekalenderen", "index.html")
FREKVENS_REKKEFOLGE = ("Månedlig", "Kvartalsvis", "Halvårlig", "Årlig", "Uregelmessig")
SYKLISKE_SEKTORER = ("Shipping", "Energi", "Energitjenester", "Havbruk", "Materialer")
_FREKV_MONSTER = re.compile(r"<!--FREKV:(\w+)-->.*?<!--/FREKV-->", re.S)
_ANTALL_ORD = {1: "én", 2: "to", 3: "tre", 4: "fire", 5: "fem", 6: "seks",
               7: "sju", 8: "åtte", 9: "ni", 10: "ti"}


def _data_dato_lang():
    """«30. oktober 2026» fra DATA_SIST_OPPDATERT, eller tom streng uten dato."""
    try:
        d = datetime.datetime.strptime(str(DATA_SIST_OPPDATERT or "")[:10], "%Y-%m-%d")
    except (ValueError, TypeError):
        return ""
    return f"{d.day}. {MAANEDSNAVN[d.month]} {d.year}"


def _antall_ord(n):
    """«én», «to» … Tall under elleve skrives med ord."""
    return _ANTALL_ORD.get(n, str(n))


def _median_tekst(verdi):
    """Median år på rad: «4», «8,5», eller «—» uten tall."""
    if verdi is None:
        return "—"
    return str(int(verdi)) if float(verdi).is_integer() else _nf(verdi, 1)


def frekvensfordeling(aksjer, i_dag=None):
    """Antall, sykliske, median rekke og median yield per utbyttefrekvens.

    Median yield regnes over alle aksjene i gruppen, også dem som ikke betaler
    nå. Den gamle tabellen sa «blant aksjene med yield over null» og viste
    likevel 0,00 % for de uregelmessige.
    """
    import statistics
    grupper = {}
    for frekvens in FREKVENS_REKKEFOLGE:
        rader = [a for a in aksjer if a.get("frekvens") == frekvens]
        if not rader:
            continue
        rekker = [r["rad"] for r in (utbytterekke(a, i_dag) for a in rader) if r]
        yielder = [a.get("utbytte_yield") or 0 for a in rader]
        sektorer = {}
        for a in rader:
            sektorer[a.get("sektor") or ""] = sektorer.get(a.get("sektor") or "", 0) + 1
        grupper[frekvens] = {
            "antall": len(rader),
            "sykliske": sum(1 for a in rader if a.get("sektor") in SYKLISKE_SEKTORER),
            "rekke": statistics.median(rekker) if rekker else None,
            "yield": statistics.median(yielder),
            "betaler": sum(1 for y in yielder if y > 0),
            "aldri": sum(1 for a in rader if not a.get("ar_med_utbytte")),
            "sparebanker": sum(1 for a in rader if a.get("sektor") == "Finans"
                               and "sparebank" in (a.get("navn") or "").lower()),
            "sektorer": sorted(sektorer.items(), key=lambda kv: (-kv[1], kv[0])),
            "aksjer": sorted(rader, key=lambda a: a.get("ticker") or ""),
        }
    return grupper


def _syklisk_andel(gruppe):
    return 100 * gruppe["sykliske"] / gruppe["antall"]


def lag_frekvens_blokker(grupper, dato=""):
    """HTML til hver <!--FREKV:navn-->-blokk i artikkelen.

    «tabell» er tabellen med fotnote. De andre er tekst inne i et <p>:
    «analyse», «rekke», «uregelmessig», «manedlig» og «halvarlig».
    """
    import html as _html
    blokker = {}

    rader = []
    for frekvens, g in grupper.items():
        rader.append(
            f'          <tr><td><strong>{frekvens}</strong></td><td>{g["antall"]}</td>'
            f'<td>{_pst(_syklisk_andel(g), 0)}</td><td>{_median_tekst(g["rekke"])}</td>'
            f'<td>{_pst(g["yield"])}</td></tr>')
    sykliske = ", ".join(SYKLISKE_SEKTORER[:-1]) + " og " + SYKLISKE_SEKTORER[-1]
    fra = f"Tallene er fra {dato}. " if dato else ""
    blokker["tabell"] = "\n".join([
        "",
        "      <table>",
        "        <thead>",
        "          <tr>",
        "            <th>Frekvens</th>",
        "            <th>Antall</th>",
        "            <th>Sykliske</th>",
        "            <th>Median år på rad</th>",
        "            <th>Median yield</th>",
        "          </tr>",
        "        </thead>",
        "        <tbody>",
        *rader,
        "        </tbody>",
        "      </table>",
        "",
        '      <p class="text-xs text-gray-500 dark:text-gray-400 -mt-2">',
        f"        {fra}Sykliske sektorer er {sykliske}. «År på rad» er den sammenhengende "
        "rekken av år med utbytte fram til i dag. Median yield er regnet over alle aksjene "
        "i gruppen, også dem som ikke betaler nå.",
        "      </p>",
        "      "])

    kv, ar = grupper.get("Kvartalsvis"), grupper.get("Årlig")
    ha, ur, mnd = grupper.get("Halvårlig"), grupper.get("Uregelmessig"), grupper.get("Månedlig")

    if kv and ar:
        tekst = ("Legg merke til kolonnen for sykliske sektorer. "
                 f"<strong>{_pst(_syklisk_andel(kv), 0)} av de kvartalsvise betalerne er "
                 f"sykliske selskaper, mot {_pst(_syklisk_andel(ar), 0)} av de årlige.</strong>")
        topp = [(s, n) for s, n in kv["sektorer"] if s][:3]
        if len(topp) >= 2:
            # «8 energi» er ikke norsk. Sektornavnet står alene, så stor forbokstav.
            deler = [f"{n} til {s}" for s, n in topp]
            tekst += (f" Av de {kv['antall']} kvartalsvise hører "
                      + ", ".join(deler[:-1]) + " og " + deler[-1] + ".")
        finans = dict(ar["sektorer"]).get("Finans", 0)
        if finans:
            tekst += (f" På den andre siden er {finans} av de {ar['antall']} årlige "
                      "betalerne finansselskaper")
            tekst += ", de fleste av dem sparebanker." if ar["sparebanker"] * 2 > finans else "."
        blokker["analyse"] = tekst

    if kv and ar and ha and None not in (kv["rekke"], ar["rekke"], ha["rekke"]):
        k, a_, h = (_median_tekst(g["rekke"]) for g in (kv, ar, ha))
        if kv["rekke"] < min(ar["rekke"], ha["rekke"]):
            blokker["rekke"] = (
                f"Median antall år på rad forteller den samme historien: {k} år for de "
                f"kvartalsvise, mot {a_} for de årlige og {h} for de halvårlige. De aksjene som "
                "betaler oftest, har altså kortest historikk på å klare det.")
        else:
            blokker["rekke"] = (
                f"Median antall år på rad er {k} for de kvartalsvise, {a_} for de årlige og "
                f"{h} for de halvårlige.")

    if ur:
        n, k = ur["antall"], ur["betaler"]
        tekst = (f"De {n} aksjene merket <strong>«Uregelmessig»</strong> har ingen fast rytme. "
                 "Noen har betalt en gang iblant, ofte etter et enkeltstående godt år eller et salg")
        tekst += (", og noen har ikke betalt i det hele tatt i årene vi har tall for."
                  if ur["aldri"] else ".")
        if k == 0:
            tekst += " Ingen av dem har en løpende direkteavkastning i dag."
        elif k * 2 <= n:
            tekst += f" Bare {_antall_ord(k)} av dem har en løpende direkteavkastning i dag."
        else:
            tekst += f" {k} av dem har en løpende direkteavkastning i dag."
        if k * 2 <= n:
            tekst += (" Dette er i hovedsak ikke utbytteaksjer i praktisk forstand, og du bør "
                      "ikke bygge kontantstrømplaner på dem.")
        else:
            tekst += " Utbetalingene kommer likevel uten fast rytme, så ikke bygg kontantstrømplaner på dem."
        blokker["uregelmessig"] = tekst

    slutt = (" Skal du ha noe som ligner en månedslønn, må du sette den sammen selv av "
             "kvartalsvise og halvårlige betalere med forskjøvne utbetalingssykluser.")
    if not mnd:
        blokker["manedlig"] = ("Blant aksjene exday.no følger, er det nå "
                               "<strong>ingen som betaler månedlig</strong>." + slutt)
    else:
        lenker, yielder = [], []
        for a in mnd["aksjer"]:
            ticker = _html.escape(a.get("ticker") or "")
            navn = _html.escape(_kort_selskapsnavn(a.get("navn") or "") or ticker)
            lenker.append(f'<a href="/aksjer/{ticker}/" class="text-green-700 dark:text-green-400 '
                          f'underline">{navn} ({ticker})</a>')
            y = a.get("utbytte_yield") or 0
            if y > 0:
                yielder.append(f"{_pst(y)} for {ticker}")
        n = len(lenker)
        if n == 1:
            tekst = ("Blant aksjene exday.no følger, er det nå "
                     f"<strong>bare én som betaler månedlig</strong>: {lenker[0]}.")
        else:
            tekst = ("Blant aksjene exday.no følger, er det nå "
                     f"<strong>bare {_antall_ord(n)} som betaler månedlig</strong>: "
                     + ", ".join(lenker[:-1]) + " og " + lenker[-1] + ".")
        if yielder:
            # Yielden flytter seg, så den står med dato. Tabellens fotnote er langt oppe.
            liste = ", ".join(yielder[:-1]) + " og " + yielder[-1] if len(yielder) > 1 else yielder[0]
            tekst += (f" Direkteavkastningen var {liste} per {dato}." if dato
                      else f" Direkteavkastningen er nå {liste}.")
        if all(a.get("sektor") in SYKLISKE_SEKTORER for a in mnd["aksjer"]):
            tekst += {1: " Selskapet hører til en syklisk sektor.",
                      2: " Begge hører til sykliske sektorer."}.get(
                          n, " Alle hører til sykliske sektorer.")
        tekst += (" Én aksje er ikke en portefølje." if n == 1
                  else " Så få aksjer er ikke en portefølje.")
        blokker["manedlig"] = tekst + slutt

    if ha and kv:
        andeler = (f"{_pst(_syklisk_andel(ha), 0)} av dem er sykliske, mot "
                   f"{_pst(_syklisk_andel(kv), 0)} av de kvartalsvise")
        if _syklisk_andel(ha) < _syklisk_andel(kv):
            tekst = ("Vil du likevel sikte mot jevnere utbetalinger, er de "
                     f"<strong>halvårlige</strong> betalerne et interessant mellomsjikt: {andeler}")
        else:
            tekst = f"Se også på de <strong>halvårlige</strong> betalerne: {andeler}"
        lengst = max((g["rekke"] for g in grupper.values() if g["rekke"] is not None),
                     default=None)
        if ha["rekke"] is not None and ha["rekke"] == lengst:
            tekst += (f", og gruppen har den lengste historikken av alle, med median "
                      f"{_median_tekst(ha['rekke'])} år på rad.")
        elif ha["rekke"] is not None:
            tekst += f", og gruppen har median {_median_tekst(ha['rekke'])} år på rad."
        else:
            tekst += "."
        blokker["halvarlig"] = tekst

    return blokker


def oppdater_frekvensartikkel(aksjer, root_dir: str, i_dag=None):
    """Fyller tallene i «Slik leser du utbyttekalenderen». True når filen ble endret.

    En blokk uten innhold denne kjøringen, eller et ukjent navn, står urørt og
    meldes i loggen, slik oppdater_antall_i_sider() gjør med ukjente nøkler.
    """
    sti = os.path.join(root_dir, FREKVENS_ARTIKKEL)
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _FREKV_MONSTER.search(innhold):
        print("  Frekvensartikkelen mangler <!--FREKV:…-->-markører; tallene er ikke oppdatert.")
        return False
    blokker = lag_frekvens_blokker(frekvensfordeling(aksjer, i_dag), _data_dato_lang())

    def bytt(m):
        if m.group(1) not in blokker:
            print(f"  Frekvensartikkelen: ingen tekst for «{m.group(1)}», blokken står urørt.")
            return m.group(0)
        return f"<!--FREKV:{m.group(1)}-->{blokker[m.group(1)]}<!--/FREKV-->"

    nytt = _FREKV_MONSTER.sub(bytt, innhold)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


def oppdater_aarstall_i_sider(root_dir: str, i_dag=None):
    """Holder årstallet i utbyttekalenderens titler og beskrivelser à jour.

    «Utbyttekalender 2026» er sidens sterkeste søketreff — de tre
    kalendersøkene står for 2 340 visninger i Search Console — så årstallet
    skal stå i <title>, og:title, twitter:title og begge beskrivelsene.

    Men et årstall i en <title> er nøyaktig den feilen antallsmarkørene ble
    laget for å hindre: et tall skrevet inn i tekst, som blir stående når
    virkeligheten går videre. 1. januar ville siden reklamert for fjoråret.
    Markører kan ikke stå i attributter, så årstallet synkes i stedet på et
    tekstanker: sifrene som følger rett etter ordet «utbyttekalender».

    Bare filer som melder seg på med <!--AAR-SYNK--> røres, så funksjonen kan
    ikke rette et årstall som står der med vilje i en annen sammenheng.

    Fra desember til og med mai står to år der, se kalenderaar(). Mønsteret tar
    med et «og 2027» som allerede står, så funksjonen er idempotent og i juni
    blir det ett årstall igjen. <span id="aar"> i overskriften synkes også, så
    HTML-en Google leser sier det samme som JavaScript skriver i nettleseren.
    """
    aar = kalenderaar_tekst(i_dag or datetime.date.today())
    monster = re.compile(r"(utbyttekalender\s+)(\d{4})(?:\s+og\s+\d{4})?", re.IGNORECASE)
    span = re.compile(r'(<span id="aar">)[^<]*(</span>)')
    endret = []

    for mappe, _, filnavn in os.walk(root_dir):
        if any(d in mappe for d in (".git", "node_modules")):
            continue
        for navn in filnavn:
            if not navn.endswith(".html"):
                continue
            sti = os.path.join(mappe, navn)
            with open(sti, encoding="utf-8") as f:
                innhold = f.read()
            if "<!--AAR-SYNK-->" not in innhold:
                continue
            nytt = monster.sub(lambda m: f"{m.group(1)}{aar}", innhold)
            nytt = span.sub(lambda m: f"{m.group(1)}{aar}{m.group(2)}", nytt)
            if nytt != innhold:
                with open(sti, "w", encoding="utf-8") as f:
                    f.write(nytt)
                endret.append(os.path.relpath(sti, root_dir))

    if endret:
        print(f"  Årstall satt til {aar} i: {', '.join(sorted(endret))}")


# ── «Denne uka på Oslo Børs» på forsiden (19.10.2026) ────────────────────────
# Forsiden hadde ingen ferske tall: hver seksjon var den samme hver dag, og
# ingenting ga en grunn til å komme tilbake. Blokken viser ex-datoer med siste
# kjøpsdag, utbetalinger og rapporter de neste sju dagene. Den skrives som
# statisk HTML mellom markørene <!--UKA:START--> og <!--UKA:SLUTT--> av
# datajobben, så Google ser innholdet uten JavaScript.
#
# Datoene er absolutte («tor. 12. nov»), aldri «i dag» eller «i morgen»: siden
# bygges på hverdager og leses i helgen.

UKA_DAGER = 7
UKA_MAKS_RADER = 6
_UKEDAG_KORT = ["man.", "tir.", "ons.", "tor.", "fre.", "lør.", "søn."]
_MND_KORT = ["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"]


def _kort_dato(d):
    return f"{_UKEDAG_KORT[d.weekday()]} {d.day}. {_MND_KORT[d.month - 1]}"


def _iso_dato(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def uka_hendelser(aksjer, i_dag, dager=UKA_DAGER):
    """Ex-datoer, utbetalinger og rapporter fra `i_dag` og `dager` dager fram.

    Ex-datoer tas med bare når det fortsatt er mulig å kjøpe med rett på
    utbyttet, altså når ex-datoen er etter i dag. Beløpet vises bare når det
    er meldt for nettopp den ex-datoen (`annonsert_ex`), og bare i kroner.
    Rekkefølge: dato, så største selskap først.

    `neste` er første ex-dato og første rapport etter perioden, så en tom
    liste kan si når det skjer noe neste gang.
    """
    slutt = i_dag + datetime.timedelta(days=dager)
    ex, utbetaling, rapport = [], [], []
    neste = {"ex": None, "rapport": None}

    def _neste(nokkel, rad):
        if neste[nokkel] is None or (rad["dato"], -rad["mv"]) < (neste[nokkel]["dato"], -neste[nokkel]["mv"]):
            neste[nokkel] = rad

    for a in aksjer:
        ticker = a.get("ticker") or ""
        if not _TICKER_RE.match(ticker):
            continue
        felles = {"ticker": ticker, "navn": a.get("navn") or ticker,
                  "mv": a.get("markedsverdi_mrd") or 0}
        ex_d = _iso_dato(a.get("ex_dato"))
        belop = (a.get("annonsert_utbytte")
                 if a.get("annonsert_utbytte") and a.get("annonsert_ex") == a.get("ex_dato") else None)
        if ex_d and ex_d > i_dag:
            rad = dict(felles, dato=ex_d, kjop_senest=forrige_borsdag(ex_d), belop=belop,
                       forslag=ex_forbehold_gjelder(a, i_dag))
            if ex_d <= slutt:
                ex.append(rad)
            else:
                _neste("ex", rad)
        bet_d = _iso_dato(a.get("betaling_dato"))
        if bet_d and i_dag <= bet_d <= slutt:
            utbetaling.append(dict(felles, dato=bet_d, belop=belop))
        rap_d = _iso_dato(a.get("rapport_dato"))
        if rap_d and rap_d >= i_dag:
            if rap_d <= slutt:
                rapport.append(dict(felles, dato=rap_d))
            else:
                _neste("rapport", dict(felles, dato=rap_d))

    def _sorter(rader):
        return sorted(rader, key=lambda r: (r["dato"], -r["mv"], r["ticker"]))

    return {"ex": _sorter(ex), "utbetaling": _sorter(utbetaling),
            "rapport": _sorter(rapport), "neste": neste}


def _uka_kort(tittel, forklaring, rader, linje, tom, mer_lenke):
    import html as _html
    deler = [
        '      <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5">',
        f'        <h3 class="font-semibold text-gray-900 dark:text-gray-100 mb-1">{tittel}</h3>',
        f'        <p class="text-xs text-gray-500 dark:text-gray-400 mb-3">{forklaring}</p>',
    ]
    if rader:
        deler.append('        <ul class="space-y-2 text-sm">')
        for r in rader[:UKA_MAKS_RADER]:
            deler.append(
                '          <li>'
                f'<a href="/aksjer/{r["ticker"]}/" class="font-semibold text-gray-900 dark:text-gray-100 hover:underline">{r["ticker"]}</a> '
                f'<span class="text-gray-700 dark:text-gray-300">{_html.escape(r["navn"])}</span><br>'
                f'<span class="text-xs text-gray-500 dark:text-gray-400">{linje(r)}</span></li>')
        deler.append('        </ul>')
        if len(rader) > UKA_MAKS_RADER:
            deler.append(f'        <p class="text-xs mt-3"><a href="{mer_lenke}" class="text-green-700 dark:text-green-400 hover:underline">'
                         f'Se alle {len(rader)}</a></p>')
    else:
        deler.append(f'        <p class="text-sm text-gray-600 dark:text-gray-400">{tom}</p>')
    deler.append('      </div>')
    return "\n".join(deler)


def _hentet_oslo(hentet):
    """«tor. 26. nov kl. 20.57» i Oslo-tid, eller "" uten gyldig tidspunkt."""
    if not hentet:
        return ""
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.fromisoformat(str(hentet).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=datetime.timezone.utc)
        t = t.astimezone(ZoneInfo("Europe/Oslo"))
        return f"{_kort_dato(t.date())} kl. {t:%H.%M}"
    except (ValueError, TypeError, ImportError):
        return ""


def lag_uka_blokk(hendelser, i_dag, hentet=None):
    """HTML-en mellom markørene. Ren funksjon; `hentet` er når tallene ble hentet."""
    import html as _html

    def _kr(b):
        return f" · {_nf(b, 2)} kr" if b else ""

    def _ex_linje(r):
        tekst = f"Ex {_kort_dato(r['dato'])} · kjøp senest {_kort_dato(r['kjop_senest'])}{_kr(r['belop'])}"
        return tekst + (" · foreslått, ikke vedtatt" if r.get("forslag") else "")

    def _tom(nokkel, flertall, entall):
        n = hendelser["neste"].get(nokkel)
        if not n:
            return f"Ingen {flertall} de neste sju dagene."
        return (f"Ingen {flertall} de neste sju dagene. Neste {entall} er {_kort_dato(n['dato'])}, for "
                f'<a href="/aksjer/{n["ticker"]}/" class="text-green-700 dark:text-green-400 hover:underline">'
                f'{_html.escape(n["navn"])}</a>.')

    kort = [
        _uka_kort("Ex-dato", "Eier du aksjen ved børsslutt siste kjøpsdag, får du utbyttet.",
                  hendelser["ex"], _ex_linje, _tom("ex", "ex-datoer", "ex-dato"), "/utbyttekalender/"),
        _uka_kort("Utbetaling", "Utbyttet kommer på kontoen denne dagen.",
                  hendelser["utbetaling"], lambda r: f"{_kort_dato(r['dato'])}{_kr(r['belop'])}",
                  "Ingen kjente utbetalinger de neste sju dagene.", "/utbyttekalender/"),
        _uka_kort("Kvartalsrapport", "Utbytte meldes som regel sammen med rapporten.",
                  hendelser["rapport"], lambda r: _kort_dato(r["dato"]),
                  _tom("rapport", "rapporter", "rapport"), "/rapportkalender/"),
    ]
    hentet_tekst = ""
    if hentet:
        try:
            from zoneinfo import ZoneInfo
            t = datetime.datetime.fromisoformat(str(hentet).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
            t = t.astimezone(ZoneInfo("Europe/Oslo"))
            hentet_tekst = f" Tallene er hentet {_kort_dato(t.date())} kl. {t:%H.%M}."
        except (ValueError, TypeError, ImportError):
            hentet_tekst = ""
    return "\n".join([
        '  <section class="side-bred py-8 sm:py-10" aria-labelledby="uka-tittel">',
        '    <div class="flex items-center justify-between mb-2">',
        '      <h2 id="uka-tittel" class="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100">Denne uka på Oslo Børs</h2>',
        '      <a href="/uke/" class="inline-flex items-center min-h-11 text-sm hover:underline font-medium text-green-700 dark:text-green-400">Hele uka →</a>',
        '    </div>',
        f'    <p class="text-sm text-gray-500 dark:text-gray-400 mb-6">De neste sju dagene fra {_kort_dato(i_dag)}.{hentet_tekst}</p>',
        '    <div class="grid gap-4 sm:grid-cols-3">',
        *kort,
        '    </div>',
        '  </section>',
    ])


_UKA_MONSTER = re.compile(r"<!--UKA:START-->.*?<!--UKA:SLUTT-->", re.S)


def oppdater_forside_uka(aksjer, root_dir: str, i_dag=None, hentet=None):
    """Fyller blokken på forsiden. True når filen ble endret."""
    if i_dag is None:
        try:
            from zoneinfo import ZoneInfo
            i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
        except ImportError:
            i_dag = datetime.date.today()
    sti = os.path.join(root_dir, "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _UKA_MONSTER.search(innhold):
        print("  Forsiden mangler <!--UKA:START-->-markøren; blokken er ikke oppdatert.")
        return False
    blokk = lag_uka_blokk(uka_hendelser(aksjer, i_dag), i_dag,
                          hentet if hentet is not None else DATA_SIST_OPPDATERT)
    nytt = _UKA_MONSTER.sub(lambda m: "<!--UKA:START-->\n" + blokk + "\n  <!--UKA:SLUTT-->", innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── /uke/ og /bevegelser/ som ferdig HTML (26.12.2026) ───────────────────────
# Begge sidene tegnet listene med JavaScript fra /data/. robots.txt stenger
# /data/, og Google bruker den lengste regelen som treffer, så søkemotoren så
# «Laster data…» over tomme tabeller. De engelske utgavene var ferdige tabeller
# fra dag én. Nå skriver datajobben de norske også. Bare /bevegelser/ har et
# skript igjen (assets/bevegelser.js), som bytter tabellene når prisjobben har
# en nyere børsdag eller nyere kurser enn siden.

UKE_DAGER = 14
BEVEGELSER_TOPP = 10
_MND_LANG = ["januar", "februar", "mars", "april", "mai", "juni", "juli",
             "august", "september", "oktober", "november", "desember"]
_UKEDAG_LANG = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
_GRAA_LITEN = "text-xs text-gray-500 dark:text-gray-400"


def _fyll_side(root_dir, rel, navn, blokk):
    """Bytter det som står mellom <!--NAVN:START--> og <!--NAVN:SLUTT-->. True ved endring."""
    sti = os.path.join(root_dir, rel)
    monster = re.compile(rf"<!--{navn}:START-->.*?<!--{navn}:SLUTT-->", re.S)
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not monster.search(innhold):
        print(f"  {rel} mangler <!--{navn}:START-->-markøren; siden er ikke oppdatert.")
        return False
    nytt = monster.sub(lambda m: f"<!--{navn}:START-->\n{blokk}\n    <!--{navn}:SLUTT-->", innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


def _liten_aksjecelle(a, o):
    url, attr, navn = o.liste_lenke(a)
    return (f'<td><a href="{url}"{attr}><span class="tett-ticker">{a["ticker"]}</span>'
            f'<span class="tett-navn">{navn}</span></a></td>')


def _liten_yield(a, o, pris=None):
    rate = _arsrate_til_liste(a) if a else None
    pris = pris or (a or {}).get("pris") or 0
    return o.pst(rate / pris * 100, 2) if rate and pris > 0 else "–"


def _liten_tabell(etikett, hode, rader, idn=""):
    th = "".join(f'<th scope="col"{" class=" + chr(34) + "tall" + chr(34) if i else ""}>{h}</th>'
                 for i, h in enumerate(hode))
    attr = f' id="{idn}"' if idn else ""
    return "\n".join([
        f'      <div class="tabell-ramme tett-ramme"><table class="tett-tabell tabell-fast tett-stablet tett-auto" '
        f'aria-label="{etikett}">', f"        <thead><tr>{th}</tr></thead>", f"        <tbody{attr}>",
        *rader, "        </tbody>", "      </table></div>"])


def lag_uke_liste(aksjer, i_dag, hentet=None, o=NB):
    """Listene på /uke/ og /en/this-week/: de neste to ukene."""
    h = uka_hendelser(aksjer, i_dag, dager=UKE_DAGER)
    per = {a.get("ticker"): a for a in aksjer}
    slutt = i_dag + datetime.timedelta(days=UKE_DAGER)
    ex, bet, rap = (len(h[k]) for k in ("ex", "utbetaling", "rapport"))
    tid = o.hentet(hentet)
    deler = [
        '    <p class="text-sm text-gray-600 dark:text-gray-400 les">'
        + o("Fra {fra} til {til}: {ex}, {bet} og {rap} hos de norske utbytteaksjene.",
            fra=o.lang_dag(i_dag), til=o.lang_dag(slutt),
            ex=o("ingen ex-datoer") if not ex else o("én ex-dato") if ex == 1 else o("{n} ex-datoer", n=ex),
            bet=o("ingen utbetalinger") if not bet else o("én utbetaling") if bet == 1 else o("{n} utbetalinger", n=bet),
            rap=o("ingen rapporter") if not rap else o("én rapport") if rap == 1 else o("{n} rapporter", n=rap))
        + (" " + o("Tallene er hentet {tid}.", tid=tid) if tid else "") + "</p>"]

    def merk(s):
        return f'<br><span class="tett-merk">{s}</span>'

    def ex_dato(r):
        s = o.ukedag(r["dato"]) + merk(o("kjøp senest {dag}", dag=o.kort_dag(r["kjop_senest"])))
        if r.get("belop"):
            s += merk(o.kr(r["belop"]))
        return s + (merk(o("foreslått, ikke vedtatt")) if r.get("forslag") else "")

    def seksjon(idn, tittel, forklaring, rader, celle):
        if not rader:
            return
        linjer = [f'          <tr>{_liten_aksjecelle(per.get(r["ticker"]) or r, o)}'
                  f'<td class="tall"><time datetime="{r["dato"].isoformat()}">{celle(r)}</time></td>'
                  f'<td class="tall tett-yield">{_liten_yield(per.get(r["ticker"]), o)}</td></tr>' for r in rader]
        deler.extend([
            f'    <section id="{idn}" class="space-y-2">',
            f'      <h2 class="text-lg font-bold text-gray-900 dark:text-gray-100">{tittel}</h2>',
            f'      <p class="{_GRAA_LITEN}">{forklaring}</p>',
            _liten_tabell(tittel, [o("Aksje"), o("Dato"), o("Yield")], linjer), "    </section>"])

    seksjon("seksjon-ex", o("Ex-datoer"), o("Kjøp senest børsdagen før for å få utbyttet."), h["ex"], ex_dato)
    seksjon("seksjon-bet", o("Utbetalinger"), o("Pengene kommer på kontoen denne dagen."), h["utbetaling"],
            lambda r: o.ukedag(r["dato"]) + (merk(o.kr(r["belop"])) if r.get("belop") else ""))
    seksjon("seksjon-rap", o("Kvartalsrapporter"), o("Utbyttet meldes som regel sammen med rapporten."),
            h["rapport"], lambda r: o.ukedag(r["dato"]))
    if len(deler) == 1:
        deler.append('    <p class="text-sm text-gray-600 dark:text-gray-400 les">'
                     + o('Hele året står i <a href="/utbyttekalender/" class="text-green-700 dark:text-green-400 '
                         'underline">utbyttekalenderen</a>.') + "</p>")
    return "\n".join(deler)


def oppdater_uke_side(aksjer, root_dir, i_dag=None, hentet=None):
    return _fyll_side(root_dir, os.path.join("uke", "index.html"), "UKE-LISTE",
                      lag_uke_liste(aksjer, i_dag or datetime.date.today(),
                                    hentet if hentet is not None else DATA_SIST_OPPDATERT))


def bevegelser_utvalg(aksjer, priser):
    """(børsdag, rader, opp, ned, uendret). Bare den nyeste børsdagen i priser.json.

    En aksje Yahoo ikke har oppdatert, har gårsdagens endring og hører ikke
    hjemme blant dagens. Samme regel som bevGrupper() i assets/bevegelser.js.
    """
    per = {a["ticker"]: a for a in aksjer if _TICKER_RE.match(a.get("ticker") or "")}
    rader = [(per[t], p) for t, p in (priser or {}).items()
             if t in per and isinstance(p, dict) and p.get("dato") and (p.get("pris") or 0) > 0]
    dag = max((p["dato"] for _, p in rader), default="")
    rader = sorted(((a, p) for a, p in rader if p["dato"] == dag and p.get("endring_pct") is not None),
                   key=lambda x: (-x[1]["endring_pct"], x[0]["ticker"]))
    opp = [x for x in rader if round(x[1]["endring_pct"], 2) > 0]
    ned = [x for x in rader if round(x[1]["endring_pct"], 2) < 0][::-1]
    return dag, rader, opp, ned, len(rader) - len(opp) - len(ned)


def lag_bevegelser(aksjer, priser, oppdatert="", o=NB):
    """Listene på /bevegelser/ og /en/movers/, ferdig utfylt. `oppdatert` er tiden i priser.json."""
    dag, rader, opp, ned, flat = bevegelser_utvalg(aksjer, priser)
    d = _iso_dato(dag)
    if not rader or not d:
        return ('    <p id="undertittel" class="text-sm text-gray-600 dark:text-gray-400">'
                + o("Kursene er ikke hentet ennå. Prøv igjen etter børsåpning.") + "</p>")

    def rute(idn, tall, tekst, farge):
        return (f'      <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 text-center">'
                f'<div class="text-2xl font-bold {farge}" id="{idn}">{tall}</div>'
                f'<div class="{_GRAA_LITEN} mt-0.5">{tekst}</div></div>')

    def linjer(utvalg):
        return [f"          <tr>{_liten_aksjecelle(a, o)}"
                f'<td class="tall tett-idag">{o.dagsendring(p["endring_pct"])}</td>'
                f'<td class="tall">{o.tusen(p["pris"], 2)}</td>'
                f'<td class="tall tett-yield">{_liten_yield(a, o, p["pris"])}</td></tr>' for a, p in utvalg]

    def seksjon(idn, liste, tittel, utvalg):
        skjult = "" if utvalg else " hidden"
        return [f'    <section id="{idn}" class="space-y-3"{skjult}>',
                f'      <h2 class="text-lg font-bold text-gray-900 dark:text-gray-100">{tittel}</h2>',
                _liten_tabell(tittel, [o("Aksje"), o("Endring"), o("Kurs"), o("Yield")], linjer(utvalg), liste),
                "    </section>"]

    # Navn, årsrate og eventuelt egen adresse til skriptet, så det slipper å hente
    # hele aksjer.json. Adressen står bare når den ikke er den vanlige på språket.
    info = {}
    for a in aksjer:
        if not _TICKER_RE.match(a.get("ticker") or ""):
            continue
        url, attr, navn = o.liste_lenke(a)
        info[a["ticker"]] = [html.unescape(navn), round(_arsrate_til_liste(a) or 0, 4)] + ([url] if attr else [])
    data = json.dumps(info, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return "\n".join([
        f'    <p id="undertittel" class="text-sm text-gray-600 dark:text-gray-400" data-oppdatert="{oppdatert}" data-dag="{dag}">'
        + o("Endring fra forrige sluttkurs, {naar}.", naar=o.lang_ukedag(d)) + "</p>",
        '    <div class="grid grid-cols-3 gap-3">',
        rute("stat-vinnere", len(opp), o("Stiger"), "text-green-700 dark:text-green-400"),
        rute("stat-uendret", flat, o("Uendret"), "text-gray-600 dark:text-gray-300"),
        rute("stat-tapere", len(ned), o("Faller"), "text-red-600 dark:text-red-400"), "    </div>",
        *seksjon("seksjon-vinnere", "vinnere-liste", o("Steg mest"), opp[:BEVEGELSER_TOPP]),
        *seksjon("seksjon-tapere", "tapere-liste", o("Falt mest"), ned[:BEVEGELSER_TOPP]),
        *seksjon("seksjon-alle", "alle-liste", o("Alle bevegelser"), rader),
        f'    <script type="application/json" id="bev-data">{data}</script>'])


def _priser_med_tid(root_dir):
    """(priser per ticker, tiden de ble hentet) fra data/priser.json, eller (None, "")."""
    try:
        with open(os.path.join(root_dir, "data", "priser.json"), encoding="utf-8") as f:
            data = json.load(f) or {}
    except (OSError, ValueError):
        return None, ""
    tid = str(data.get("oppdatert") or "")
    return data.get("aksjer"), tid if re.fullmatch(r"[0-9T:.Z+-]*", tid) else ""


def oppdater_bevegelser(aksjer, root_dir):
    priser, oppdatert = _priser_med_tid(root_dir)
    if priser is None:
        return False
    return _fyll_side(root_dir, os.path.join("bevegelser", "index.html"), "BEV-LISTE",
                      lag_bevegelser(aksjer, priser, oppdatert))


# ── Utbytteaksjene på forsiden (SEO 26.11.2026) ──────────────────────────────
# Forsiden står på plass 13 for «utbytteaksjer» og beslektede søk, men hadde
# ingen liste over aksjer; listen sto på /aksjer/, som står langt lavere. Den
# som søker «utbytteaksjer», leter etter en liste. Utvalget er fast i den
# forstand at det følger regler, ikke besøk: de største selskapene endrer seg
# sjelden, og det er ingen besøkstall i repoet (det er offentlig).

FORSIDE_LISTE_STORST = 10
FORSIDE_LISTE_YIELD = 10


def _arsrate_til_liste(a):
    """Årsraten i kroner når den kan stå som et svar, ellers None.

    Samme vakter som tittelen: ingen hendelse som stopper målene, ingen
    årsrate som er et delår, og ikke over kursen.
    """
    upa = a.get("utbytte_per_aksje") or 0
    pris = a.get("pris") or 0
    if upa <= 0 or (pris and upa > pris):
        return None
    if yield_er_delaar(a) and not delaar_motbevist(a):
        return None
    return upa


def forside_grupper(aksjer, storst=FORSIDE_LISTE_STORST, hoyest=FORSIDE_LISTE_YIELD):
    """{"storst": …, "hoyest": …}: de `storst` største utbyttebetalerne etter
    markedsverdi, og de `hoyest` med høyest yield blant resten.

    Bare aksjer som kan stå i en rangering (`i_rangering`), med utbyttebevis og
    en årsrate som kan vises. En B-aksje tas ikke med når A-aksjen er med.
    Hver gruppe står i sin egen rekkefølge: største først, høyest yield først.
    """
    kandidater = [a for a in aksjer
                  if _TICKER_RE.match(a.get("ticker") or "") and i_rangering(a)
                  and not uten_utbyttebevis(a) and (a.get("utbytte_yield") or 0) > 0
                  and _arsrate_til_liste(a)]
    valgt, navn = [], set()

    def _ta(a):
        n = re.sub(r"\s+B$", "", a.get("navn") or "")
        if a["ticker"] in {v["ticker"] for v in valgt} or n in navn:
            return False
        valgt.append(a)
        navn.add(n)
        return True

    for a in sorted(kandidater, key=lambda a: (-(a.get("markedsverdi_mrd") or 0), a["ticker"])):
        if len(valgt) >= storst:
            break
        _ta(a)
    n_storst = len(valgt)
    for a in sorted(kandidater, key=lambda a: (-(a.get("utbytte_yield") or 0), a["ticker"])):
        if len(valgt) >= n_storst + hoyest:
            break
        _ta(a)
    return {"storst": valgt[:n_storst], "hoyest": valgt[n_storst:]}


def forside_utvalg(aksjer, storst=FORSIDE_LISTE_STORST, hoyest=FORSIDE_LISTE_YIELD):
    """Alle aksjene i de to listene, høyest yield først."""
    g = forside_grupper(aksjer, storst, hoyest)
    return sorted(g["storst"] + g["hoyest"], key=lambda a: (-(a.get("utbytte_yield") or 0), a["ticker"]))


def tett_ex_celle(a, i_dag):
    ex = _iso_dato(a.get("ex_dato"))
    if ex and ex >= i_dag:
        tekst = _dato_kort(ex.isoformat(), i_dag.isoformat())
        if ex_forbehold_gjelder(a, i_dag):
            tekst += ' <span class="tett-merk">foreslått</span>'
        return tekst
    mnd = [m for m in (a.get("utbetalingsmaaneder") or []) if 1 <= m <= 12]
    if len(set(mnd)) == 12:
        return "hver måned"
    if mnd:
        return ('<span class="tett-merk tett-for">vanligvis</span> '
                + ", ".join(_MND_KORT[m - 1] for m in mnd))
    return "—"


FORSIDE_LISTE_SYNLIG = 5

# Kurslinjen: siste års ukepunkter fra data/kurs/{TICKER}.json (ujustert
# sluttkurs, samme serie som kursgrafen på aksjesiden). En serie som slutter
# mer enn KURSLINJE_MAKS_ALDER dager før i dag, gir ingen linje: den viser ikke
# siste år.
KURSLINJE_PUNKTER = 53
KURSLINJE_MAKS_ALDER = 21
KURSLINJE_B, KURSLINJE_H = 84, 24


def kurslinje_svg(kurs_hist, i_dag, sprak="nb"):
    """SVG med kursen siste år, eller "" når serien er for kort eller gammel.

    Koordinatene skrives med punktum (aldri _nf()), ellers blir attributtet
    ugyldig og linjen borte. Grønn når kursen er høyere enn for et år siden,
    rød når den er lavere: farge betyr retning, som i kursgrafen.
    """
    pkt = []
    for p in (kurs_hist or [])[-KURSLINJE_PUNKTER:]:
        try:
            k = float(p.get("k"))
        except (TypeError, ValueError, AttributeError):
            continue
        if k > 0:
            pkt.append((str(p.get("d") or ""), k))
    if len(pkt) < 8:
        return ""
    siste = _iso_dato(pkt[-1][0])
    if not siste or (i_dag - siste).days > KURSLINJE_MAKS_ALDER:
        return ""
    v = [k for _, k in pkt]
    lo, hi = min(v), max(v)
    sp = (hi - lo) or 1.0
    b, h = KURSLINJE_B, KURSLINJE_H
    xy = [((i * (b - 4) / (len(v) - 1)) + 2, h - 3 - (k - lo) / sp * (h - 6)) for i, k in enumerate(v)]
    punkter = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    pct = (v[-1] - v[0]) / v[0] * 100
    klasse = "opp" if pct > 0 else "ned" if pct < 0 else "flat"
    ord_ = {"opp": "opp", "ned": "ned", "flat": "uendret"}[klasse]
    if sprak == "en":
        etikett = (f"Price over the past year: {'up' if klasse == 'opp' else 'down'} {abs(pct):.1f}%"
                   if klasse != "flat" else "Price over the past year: unchanged")
    else:
        etikett = f"Kursen siste år: {ord_} {_pst(abs(pct), 1)}" if klasse != "flat" else "Kursen siste år: uendret"
    ex, ey = xy[-1]
    return (f'<svg class="kurslinje kurslinje-{klasse}" viewBox="0 0 {b} {h}" width="{b}" height="{h}" '
            f'role="img" aria-label="{etikett}"><polyline points="{punkter}" fill="none" stroke="currentColor" '
            f'stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="2" fill="currentColor"/></svg>')


def tett_endring_celle(e):
    """«+1,23 %» med ekte minus, eller en strek når endringen ikke er kjent."""
    if not e:
        return '<span class="tett-ukjent">–</span>'
    pct = round(e["pct"], 2)
    if pct > 0:
        return f'<span class="tett-opp">+{_pst(pct, 2)}</span>'
    if pct < 0:
        return f'<span class="tett-ned">−{_pst(abs(pct), 2)}</span>'
    return f'<span class="tett-flat">{_pst(0, 2)}</span>'


def _tett_lenke(a):
    """(adresse, ekstra attributt, navn) for aksjecellen."""
    import html as _html
    return f'/aksjer/{a["ticker"]}/', "", _html.escape(_kort_selskapsnavn(a.get("navn") or a["ticker"]))


def _tett_sektor(s):
    """(adresse, navn) for sektorcellen."""
    return f"/aksjer/sektor/{_sektor_slug(s)}/", s


# Ordene og lenkene i en tett aksjetabell. engelsk.TETT_EN har de samme
# nøklene, så begge språkene får de samme kolonnene fra den samme koden
# (26.12.2026). Den engelske raden var en egen funksjon før det, og listene
# under /en/ sto uten kurs, dagens endring og kurslinje.
TETT_NB = {
    "sprak": "nb",
    "hode": {"aksje": "Aksje", "yield": "Yield", "idag": "I dag", "kurs": "Kurs", "linje": "1 år",
             "rate": "Årsrate", "ex": "Ex-dato", "sektor": "Sektor"},
    "lenke": _tett_lenke,
    "sektor": _tett_sektor,
    "frekvens": lambda a: a["frekvens"].lower(),
    "pst": lambda x: _pst(x, 2),
    "tall": lambda x: _nf(x, 2),
    "rate": lambda x: _belop_tekst(x),
    "endring": tett_endring_celle,
    "ex": tett_ex_celle,
    # Linjen under tabellen på listesidene.
    "kilde": ('<p class="tett-kilde">Yielden er årsraten målt mot dagens kurs, «I dag» er endringen fra forrige '
              'sluttkurs, og linjen viser kursen det siste året. <span data-kurstid></span>'
              '<a href="/metode/">Metode og datakilder</a>.</p>'),
}


def tett_rad(a, i_dag, kurs=None, priser=None, sektor=False, merke="", rang=None, maal=None, ordbok=None):
    """Én rad: Aksje, Yield, I dag, Kurs, 1 år, Årsrate, Ex-dato (og Sektor).

    `ordbok` er ordene og lenkene på språket siden har (TETT_NB, TETT_EN).

    Brukes av listen på forsiden og oversikten på /aksjer/. `data-*` holder det
    assets/kurstabell.js trenger for å bytte kurs, dagens endring og yield når
    priser.json har en nyere kurs enn datajobben: tickeren, børsdagen kursen
    gjelder, kursen og årsraten. Punktum i verdiene, de er for skriptet og
    leses aldri. En aksje uten årsrate som kan vises (`_arsrate_til_liste()`)
    får strek i Årsrate og Yield, og skriptet regner ingen yield for den.

    Topplistene gir `rang` (plasseringen, inne i aksjecellen så det fortsatt
    er én fast kolonne) og `maal` (HTML for listens egen målekolonne, som står
    rett etter aksjen).
    """
    import html as _html
    o = ordbok or TETT_NB
    t = a["ticker"]
    flere = a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig")
    rate = _arsrate_til_liste(a)
    pris = a.get("pris") or 0
    yld = a.get("utbytte_yield") or 0
    kursdag = _kursdag(a.get("hentet") or DATA_SIST_OPPDATERT)
    endring = dagsendring(pris, kursdag, (priser or {}).get(t))
    data = (f' data-t="{t}" data-kd="{kursdag.isoformat() if kursdag else ""}"'
            f' data-p="{pris:.4f}" data-r="{(rate or 0):.4f}"')
    # `merke` (rangering_merke()) står der frekvensen ellers står, i gult: en
    # aksje på vei ut eller med utdeling fra salg har ingen løpende rytme.
    if merke:
        frek = f' <span class="tett-merk tett-varsel">{_html.escape(merke)}</span>'
    else:
        frek = (f' <span class="tett-merk">{_html.escape(o["frekvens"](a))}</span>' if flere and rate else "")
    sektor_html = ""
    if sektor:
        s_href, s_navn = o["sektor"](a["sektor"]) if a.get("sektor") else (None, "—")
        sektor_html = (f'<td class="tett-sektor"><a href="{s_href}">{_html.escape(s_navn)}</a></td>'
                       if s_href else f"<td>{_html.escape(s_navn)}</td>")
    href, attr, navn = o["lenke"](a)
    if rang is not None:
        aksje = (f'<a href="{href}"{attr} class="tett-med-rang"><span class="tett-rang">{rang}</span>'
                 f'<span class="tett-id"><span class="tett-ticker">{t}</span><span class="tett-navn">{navn}</span></span></a>')
    else:
        aksje = f'<a href="{href}"{attr}><span class="tett-ticker">{t}</span><span class="tett-navn">{navn}</span></a>'
    maal_html = f'<td class="tall tett-maal">{maal}</td>' if maal is not None else ""
    return (f"        <tr{data}>"
            f"<td>{aksje}</td>{maal_html}"
            f'<td class="tall tett-yield">{o["pst"](yld) if yld > 0 and rate else "–"}</td>'
            f'<td class="tall tett-idag">{o["endring"](endring)}</td>'
            f'<td class="tall tett-kurs">{o["tall"](pris) if pris > 0 else "–"}</td>'
            f'<td class="tett-linje">{kurslinje_svg(kurs, i_dag, o["sprak"])}</td>'
            f'<td class="tall">{o["rate"](rate) if rate else "–"}{frek}</td>'
            f'<td>{o["ex"](a, i_dag)}</td>{sektor_html}</tr>')


def tett_tabell(rader, etikett, sektor=False, klasse="", maal=None, ordbok=None):
    """Tabellen rundt `tett_rad()`, i en ramme som ruller sideveis på mobil.

    Kolonnebreddene fra 64rem står på klassene `k-*` i style.css, så en
    ekstra målekolonne (`maal`, overskriften) ikke flytter de andre.
    """
    klasser = " ".join(k for k in ("tett-tabell tabell-fast", klasse, "tett-med-maal" if maal else "") if k)
    h = (ordbok or TETT_NB)["hode"]
    hode = [f'<th scope="col" class="k-aksje">{h["aksje"]}</th>']
    if maal:
        hode.append(f'<th scope="col" class="tall k-maal">{maal}</th>')
    hode += [f'<th scope="col" class="{"" if k == "linje" or k == "ex" else "tall "}k-{k}">{h[k]}</th>'
             for k in ("yield", "idag", "kurs", "linje", "rate", "ex")]
    if sektor:
        hode.append(f'<th scope="col" class="k-sektor">{h["sektor"]}</th>')
    return "\n".join([
        f'      <div class="tabell-ramme tett-ramme"><table class="{klasser}" aria-label="{etikett}">',
        "        <thead><tr>" + "".join(hode) + "</tr></thead>",
        "        <tbody>", *rader, "        </tbody>",
        "      </table></div>"])


def tett_kursdata(aksjer, root_dir):
    """({ticker: kurs_historikk}, aksjer i priser.json) for `tett_rad()`.

    Kurshistorikken står i data/kurs/{TICKER}.json, ikke i aksjer.json; en rad
    som fortsatt har den i minnet, bruker den.
    """
    kurs_dir = os.path.join(root_dir, "data", "kurs")
    kurs = {a["ticker"]: a.get("kurs_historikk") or _last_kurshistorikk_fra_disk(a["ticker"], kurs_dir)
            for a in aksjer if _TICKER_RE.match(a.get("ticker") or "")}
    priser = {}
    try:
        with open(os.path.join(root_dir, "data", "priser.json"), encoding="utf-8") as f:
            priser = (json.load(f) or {}).get("aksjer") or {}
    except (OSError, ValueError):
        pass
    return kurs, priser


def _forside_tabell(rader, etikett):
    return tett_tabell(rader, etikett)


def _forside_gruppe(tittel, aksjer, i_dag, kurs=None, priser=None):
    """Én liste: de første FORSIDE_LISTE_SYNLIG radene synlig, resten i <details>.

    Innholdet i en <details> står i HTML-en og leses uten JavaScript.
    """
    kurs = kurs or {}
    rader = [tett_rad(a, i_dag, kurs.get(a["ticker"]), priser) for a in aksjer]
    deler = ['    <div class="forside-gruppe">',
             f'      <h3 class="forside-gruppe-tittel">{tittel}</h3>',
             _forside_tabell(rader[:FORSIDE_LISTE_SYNLIG], tittel)]
    if len(rader) > FORSIDE_LISTE_SYNLIG:
        deler += [f'      <details class="forside-flere"><summary>Vis {_ganger(len(rader) - FORSIDE_LISTE_SYNLIG).split()[0]} til</summary>',
                  _forside_tabell(rader[FORSIDE_LISTE_SYNLIG:], f"{tittel}, resten"),
                  "      </details>"]
    deler.append("    </div>")
    return "\n".join(deler)


def lag_forside_liste(aksjer, i_dag, hentet=None, kurs=None, priser=None):
    """HTML-en mellom <!--LISTE:START--> og <!--LISTE:SLUTT-->. Ren funksjon.

    `kurs` er {ticker: kurs_historikk} for kurslinjene, `priser` er `aksjer` i
    priser.json for dagens endring. Uten dem står linjen tom og endringen som
    en strek.
    """
    g = forside_grupper(aksjer)
    if not g["storst"] and not g["hoyest"]:
        return ""
    grupper = []
    if g["storst"]:
        grupper.append(_forside_gruppe("Største selskaper", g["storst"], i_dag, kurs, priser))
    if g["hoyest"]:
        grupper.append(_forside_gruppe("Høyest yield blant resten", g["hoyest"], i_dag, kurs, priser))
    return "\n".join([
        '  <section class="forside-liste side-bred py-8 sm:py-10" aria-labelledby="liste-tittel">',
        '    <h2 id="liste-tittel" class="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100 mb-2">Utbytteaksjer på Oslo Børs</h2>',
        '    <p class="text-sm text-gray-500 dark:text-gray-400 mb-4 les">De største selskapene som betaler utbytte, '
        "og de med høyest direkteavkastning blant resten. Yielden er årsraten målt mot dagens kurs, «I dag» er "
        "endringen fra forrige sluttkurs, og linjen viser kursen det siste året. "
        "Aksjer som er på vei ut av børsen eller har stanset utbyttet, er ikke med.</p>",
        '    <div class="forside-grupper">',
        *grupper,
        "    </div>",
        f'    <p class="forside-liste-kilde">{("Tallene er hentet " + _hentet_oslo(hentet) + ". ") if _hentet_oslo(hentet) else ""}'
        '<span data-kurstid></span>'
        'Slik velger og regner vi: <a href="/metode/">Metode og datakilder</a>.</p>',
        '    <p class="forside-liste-videre text-sm"><a href="/aksjer/" class="text-green-700 dark:text-green-400 hover:underline font-medium">Alle aksjene</a>'
        '<a href="/aksjer/hoyest-utbytte/" class="text-green-700 dark:text-green-400 hover:underline font-medium">Høyest utbytte</a>'
        '<a href="/utbyttekalender/" class="text-green-700 dark:text-green-400 hover:underline font-medium">Utbyttekalender</a></p>',
        "  </section>",
    ])


_LISTE_MONSTER = re.compile(r"<!--LISTE:START-->.*?<!--LISTE:SLUTT-->", re.S)


def oppdater_forside_liste(aksjer, root_dir: str, i_dag=None):
    """Fyller listen på forsiden. True når filen ble endret."""
    if i_dag is None:
        try:
            from zoneinfo import ZoneInfo
            i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
        except ImportError:
            i_dag = datetime.date.today()
    sti = os.path.join(root_dir, "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _LISTE_MONSTER.search(innhold):
        print("  Forsiden mangler <!--LISTE:START-->-markøren; listen er ikke oppdatert.")
        return False
    kurs, priser = tett_kursdata(forside_utvalg(aksjer), root_dir)
    blokk = lag_forside_liste(aksjer, i_dag, DATA_SIST_OPPDATERT, kurs, priser)
    if not blokk:
        return False
    nytt = _LISTE_MONSTER.sub(lambda m: "<!--LISTE:START-->\n" + blokk + "\n  <!--LISTE:SLUTT-->", innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── Toppen på forsiden: søk og tre tall (05.12.2026) ─────────────────────────
# Eieren valgte forslag A fra prototypen: et søkefelt midt på og tre tall under.
# Tallene og søkedataene står mellom <!--TOPP:START--> og <!--TOPP:SLUTT--> og
# skrives av datajobben, så Google leser tallene og de kan ikke vise noe annet
# enn dataene. Selve søket gjøres av assets/forside-sok.js i nettleseren.

FORSIDE_EX_DAGER = 30
_TOPP_MONSTER = re.compile(r"<!--TOPP:START-->.*?<!--TOPP:SLUTT-->", re.S)


def forside_tall(aksjer, i_dag):
    """Tallene under søket. Ren funksjon.

    - `aksjer`: katalogstørrelsen, fra `antall_i_katalog()`;
    - `median_yield` og `betalere`: blant aksjene som betaler og står i
      rangeringene (`i_rangering()`), så BlueNord og andre som er på vei ut
      ikke drar medianen;
    - `ex_dager`: kunngjorte ex-datoer etter i dag og innen `FORSIDE_EX_DAGER`.
      Ex-dagen selv er ikke med: da er det for sent å kjøpe.
    """
    import statistics
    yields = [a["utbytte_yield"] for a in aksjer
              if (a.get("utbytte_yield") or 0) > 0 and i_rangering(a)]
    slutt = i_dag + datetime.timedelta(days=FORSIDE_EX_DAGER)
    ex = sum(1 for a in aksjer
             if (d := _iso_dato(a.get("ex_dato"))) and i_dag < d <= slutt)
    return {
        "aksjer": antall_i_katalog(aksjer),
        "median_yield": statistics.median(yields) if yields else None,
        "betalere": len(yields),
        "ex_dager": ex,
    }


# Børsen stenger 16.20, sluttauksjonen er ferdig 16.25, og Yahoo ligger om lag
# et kvarter etter. Er tallet hentet før dette, er det ikke sikkert sluttkursen.
SLUTTKURS_FRA = datetime.time(16, 45)


def osebx_hentet_underveis(dag, hentet=None):
    """Tidspunktet i Oslo når siste OSEBX-punkt er hentet i børstiden, ellers None.

    `dag` er datoen for punktet. En eldre dag er alltid en sluttkurs. Uten
    tidspunkt vet vi det ikke, og da sier siden sluttkurs som før.
    """
    t = _oslo_tidspunkt(hentet if hentet is not None else DATA_SIST_OPPDATERT)
    return t if t and t.date() == dag and t.time() < SLUTTKURS_FRA else None


def osebx_siste(osebx):
    """(dag, siste verdi, endring i prosent) fra de to siste børsdagene, ellers None.

    Endringen er rundet til to desimaler før fortegnet velges. 26.12.2026 sto det
    «−0,00 %» i rødt med «Sluttkurs tor. 24. des», en dag børsen var stengt.
    """
    try:
        punkter = sorted((_iso_dato(k), float(v)) for k, v in (osebx or {}).items()
                         if v and _iso_dato(k) and er_borsdag(_iso_dato(k)))
    except (TypeError, ValueError, AttributeError):
        return None
    if len(punkter) < 2 or punkter[-2][1] <= 0:
        return None
    dag, naa = punkter[-1]
    return dag, naa, round((naa / punkter[-2][1] - 1) * 100, 2) + 0.0


def _osebx_linje(osebx, hentet=None):
    """«OSEBX 2 127,27 +0,09 % · Sluttkurs fre. 4. des», eller "" uten to punkter.

    Datajobben går også mens børsen er åpen. Da står det «Hentet … kl. 14.47».
    """
    siste = osebx_siste(osebx)
    if not siste:
        return ""
    d, naa, pst = siste
    t = osebx_hentet_underveis(d, hentet)
    naar = f"Hentet {_kort_dato(d)} kl. {t:%H.%M}" if t else f"Sluttkurs {_kort_dato(d)}"
    retning = "opp" if pst > 0 else ("ned" if pst < 0 else "flat")
    fortegn = "+" if pst > 0 else ("−" if pst < 0 else "")
    return (f'<p class="topp-marked"><span>OSEBX <b>{_nf_tusen(naa, 2)}</b> '
            f'<span class="topp-{retning}">{fortegn}{_pst(abs(pst), 2)}</span></span>'
            f'<span>{naar}</span></p>')


def sokerader(aksjer):
    """[ticker, kortnavn, sektor, yield] for søket, største selskap først."""
    return [[a["ticker"], _kort_selskapsnavn(a.get("navn") or "") or a["ticker"],
             a.get("sektor") or "", round(a.get("utbytte_yield") or 0, 2)]
            for a in sorted(aksjer, key=lambda a: -(a.get("markedsverdi_mrd") or 0))
            if _TICKER_RE.match(a.get("ticker") or "")]


def oppdater_sokefiler(aksjer, root_dir: str):
    """Skriver data/sok.json og data/sok-en.json, som søket i menyen
    (assets/meny.js) henter når leseren åpner det. Samme rader som i søket på de
    to forsidene, omtrent 3 kB komprimert mot 1 MB for aksjer.json."""
    if not aksjer:
        return
    import engelsk
    for navn, rader in (("sok", sokerader(aksjer)), ("sok-en", engelsk.sokerader_en(aksjer))):
        with open(os.path.join(root_dir, "data", f"{navn}.json"), "w", encoding="utf-8") as f:
            json.dump(rader, f, ensure_ascii=False, separators=(",", ":"))


def lag_forside_topp(aksjer, i_dag, osebx=None):
    """HTML-en mellom TOPP-markørene: tallene, OSEBX-linjen og søkedataene."""
    import html as _html
    t = forside_tall(aksjer, i_dag)
    median = _pst(t["median_yield"], 1) if t["median_yield"] is not None else "—"
    tall = (
        '  <dl class="topp-tall">\n'
        f'    <div><dt>Aksjer</dt><dd>{t["aksjer"]}<small>{markedsplass_tekst(aksjer)}</small></dd></div>\n'
        f'    <div><dt>Median yield</dt><dd>{median}<small>{t["betalere"]} betaler utbytte</small></dd></div>\n'
        f'    <div><dt>Ex-datoer</dt><dd>{t["ex_dager"]}<small>kunngjort, neste {FORSIDE_EX_DAGER} dager</small></dd></div>\n'
        '  </dl>'
    )
    # «</» i JSON-en kunne avsluttet script-blokken; escapes som JSON-strengen «<\/».
    data = json.dumps(sokerader(aksjer), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    marked = _osebx_linje(osebx)
    return (tall + ("\n  " + marked if marked else "")
            + f'\n  <script type="application/json" id="sok-data">{data}</script>')


def oppdater_forside_topp(aksjer, root_dir: str, i_dag=None, osebx=None):
    """Fyller tallene og søkedataene øverst på forsiden. True når filen ble endret."""
    if i_dag is None:
        try:
            from zoneinfo import ZoneInfo
            i_dag = datetime.datetime.now(ZoneInfo("Europe/Oslo")).date()
        except ImportError:
            i_dag = datetime.date.today()
    sti = os.path.join(root_dir, "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _TOPP_MONSTER.search(innhold):
        print("  Forsiden mangler <!--TOPP:START-->-markøren; toppen er ikke oppdatert.")
        return False
    if not aksjer:
        return False
    blokk = lag_forside_topp(aksjer, i_dag, osebx)
    nytt = _TOPP_MONSTER.sub(lambda m: "<!--TOPP:START-->\n" + blokk + "\n  <!--TOPP:SLUTT-->", innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── Skattekalkulatoren /verktoy/utbytteskatt/ (24.12.2026) ────────────────────
# Siden bærer med seg utbyttene kalkulatoren trenger, så leseren slipper å laste
# hele aksjer.json på 1 MB. Regnestykket ligger i assets/utbytteskatt.js.

# Oppjusteringsfaktoren har vært 1,72 fra og med 2023. Tidligere år regnes ikke.
SKATT_FORSTE_AAR = 2023
# Meldingen kan komme noen dager etter ex-datoen når den fastsetter kronebeløpet
# (STST: ex 16.11, melding 23.11.2026).
KAPITAL_ETTER_EX_DAGER = 10
_SKATTEDATA_MONSTER = re.compile(r"<!--SKATTEDATA:START-->.*?<!--SKATTEDATA:SLUTT-->", re.S)


def kapital_per_utbetaling(a):
    """{ex-dato: andel} for utbetalingene den nyeste utbyttemeldingen gjelder.

    `kapital_tilbake` leses fra selskapets nyeste melding. Den gjelder derfor
    utbetalingene som kom etter den, og en melding kan dekke flere: Ateas fra
    31. mars 2026 gjelder både mai og november. Eldre utbetalinger vet vi ikke
    noe om, og de får ingen andel.
    """
    k = a.get("kapital_tilbake")
    if not isinstance(k, dict) or not k.get("andel") or not k.get("melding_dato"):
        return {}
    try:
        fra = datetime.date.fromisoformat(k["melding_dato"]) - datetime.timedelta(days=KAPITAL_ETTER_EX_DAGER)
    except ValueError:
        return {}
    return {ex: k["andel"] for ex, _ in a.get("utbetalinger") or [] if ex >= fra.isoformat()}


def skattedata(aksjer, registrert_i=None):
    """[ticker, navn, [[ex-dato, beløp, (kapitalandel)]], ({l, n})] for hver
    aksje som har betalt utbytte siden SKATT_FORSTE_AAR.

    `l` er landet når det kan trekke kildeskatt, og `n` er en kunngjort ex-dato
    i januar eller februar: den kan høre til året før (se usSkatteaar() i
    utbytteskatt.js), og da må kalkulatoren si at den mangler.
    """
    rader = []
    for a in sorted(aksjer, key=lambda x: x.get("ticker") or ""):
        if not _TICKER_RE.match(a.get("ticker") or ""):
            continue
        kapital = kapital_per_utbetaling(a)
        betalt = [[ex, belop] + ([round(kapital[ex], 4)] if kapital.get(ex) else [])
                  for ex, belop in a.get("utbetalinger") or [] if ex >= str(SKATT_FORSTE_AAR)]
        if not betalt:
            continue
        rad = [a["ticker"], _kort_selskapsnavn(a.get("navn") or "") or a["ticker"], betalt]
        ekstra = {}
        land = a.get("inkorporeringsland") or "Norge"
        if land not in UTEN_KILDESKATT:
            ekstra["l"] = (registrert_i or _registrert_i)(land)
        neste = a.get("ex_dato") or ""
        if neste[5:7] in ("01", "02") and neste > betalt[-1][0]:
            ekstra["n"] = neste
        rader.append(rad + ([ekstra] if ekstra else []))
    return rader


def oppdater_utbytteskatt(aksjer, root_dir: str):
    """Fyller utbyttene inn i skattekalkulatoren. True når filen ble endret."""
    sti = os.path.join(root_dir, "verktoy", "utbytteskatt", "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _SKATTEDATA_MONSTER.search(innhold):
        print("  Skattekalkulatoren mangler <!--SKATTEDATA:START-->; dataene er ikke oppdatert.")
        return False
    rader = skattedata(aksjer)
    if not rader:
        return False
    data = json.dumps(rader, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    blokk = ('<!--SKATTEDATA:START--><script type="application/json" id="us-data">' + data
             + "</script><!--SKATTEDATA:SLUTT-->")
    nytt = _SKATTEDATA_MONSTER.sub(lambda m: blokk, innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── «Bygg utbytteåret» /verktoy/utbytteaar/ (24.12.2026) ─────────────────────
# Månedene er de samme som i årsbåndet på aksjesiden: ex-datoene de siste tolv
# månedene (`utbytte_12m_liste`), ikke mønsteret i `utbetalingsmaaneder`, som er
# kortere enn frekvensen for mange aksjer.

_BYGG_DATA_MONSTER = re.compile(r"<!--BYGGDATA:START-->.*?<!--BYGGDATA:SLUTT-->", re.S)
_BYGG_MND_MONSTER = re.compile(r"<!--BYGGMND:START-->.*?<!--BYGGMND:SLUTT-->", re.S)


def bygg_aar_data(aksjer, i_dag=None):
    """[ticker, navn, sektor, [måneder], år på rad], største selskap først.

    Aksjer som er på vei ut av børsen, har stanset utbyttet, bare har betalt
    engangsutbytte eller deler ut salgsproveny, er ikke med: månedene deres sier
    ikke noe om året som kommer.
    """
    rader = []
    for a in sorted(aksjer, key=lambda x: -(x.get("markedsverdi_mrd") or 0)):
        if not _TICKER_RE.match(a.get("ticker") or ""):
            continue
        # Uten årsrate har aksjen ikke noe løpende utbytte: stanset, på pause,
        # bare engangsutbytte, eller fra en virksomhet som er solgt (AHTS, GSF).
        if not i_rangering(a) or not (a.get("utbytte_per_aksje") or 0) > 0:
            continue
        mnd = sorted({int(b["ex_dato"][5:7]) for b in a.get("utbytte_12m_liste") or [] if b.get("ex_dato")})
        if not mnd:
            continue
        rader.append([a["ticker"], _kort_selskapsnavn(a.get("navn") or "") or a["ticker"],
                      a.get("sektor") or "", mnd, (utbytterekke(a, i_dag) or {}).get("rad") or 0])
    return rader


# Ordene i avsnittet og tabellen. engelsk.BYGG_EN har de samme nøklene.
BYGG_NB = {
    "maaned": lambda m: MAANEDSNAVN[m], "liste": lambda deler: _aar_liste(deler),
    "lenke": lambda r: f'<a href="/aksjer/{r[0]}/">{html.escape(r[1])}</a>',
    "tekst": "Travlest de siste tolv månedene var {travlest}. Roligst var {roligst}. "
             "Tallet i parentes er antall selskaper som gikk ex-utbytte.",
    "hver": " {navn} hadde en ex-dato i alle tolv månedene.",
    "hode": ("Måned", "Selskaper", "Andel", "De største"),
}


def lag_bygg_maaneder(rader, o=BYGG_NB):
    """Setningene og tabellen som viser hvor mange selskaper som gikk ex hver måned."""
    per = [[r for r in rader if m in r[3]] for m in range(1, 13)]
    antall = [len(p) for p in per]
    stigende = sorted(range(12), key=lambda i: (antall[i], i))

    def ledd(nr):
        return o["liste"]([f"{o['maaned'](i + 1)} ({antall[i]})" for i in sorted(nr)])
    hver = [o["lenke"](r) for r in rader if len(r[3]) == 12]
    tekst = "<p>" + o["tekst"].format(travlest=ledd(stigende[-3:]), roligst=ledd(stigende[:3]))
    if hver:
        tekst += o["hver"].format(navn=o["liste"](hver))
    tekst += "</p>"
    maks = max(antall) or 1
    linjer = "".join(
        f'<tr><td>{o["maaned"](i + 1).capitalize()}</td><td class="tall">{antall[i]}</td>'
        f'<td class="by-stolpe"><i style="width:{antall[i] / maks * 100:.0f}%"></i></td>'
        f'<td>{", ".join(o["lenke"](r) for r in per[i][:3]) or "–"}</td></tr>'
        for i in range(12))
    maaned, selskaper, andel, storst = o["hode"]
    return (tekst + f'<div class="tett-ramme"><table class="data-tabell by-tabell"><thead><tr><th scope="col">{maaned}</th>'
            f'<th scope="col" class="tall">{selskaper}</th><th scope="col" class="by-stolpe" aria-label="{andel}"></th>'
            f'<th scope="col">{storst}</th></tr></thead><tbody>{linjer}</tbody></table></div>')


def oppdater_bygg_utbytteaar(aksjer, root_dir: str, i_dag=None):
    """Fyller dataene og månedstabellen på «Bygg utbytteåret». True når filen ble endret."""
    sti = os.path.join(root_dir, "verktoy", "utbytteaar", "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not (_BYGG_DATA_MONSTER.search(innhold) and _BYGG_MND_MONSTER.search(innhold)):
        print("  «Bygg utbytteåret» mangler en markør; siden er ikke oppdatert.")
        return False
    rader = bygg_aar_data(aksjer, i_dag)
    if not rader:
        return False
    data = json.dumps(rader, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    nytt = _BYGG_DATA_MONSTER.sub(lambda m: '<!--BYGGDATA:START--><script type="application/json" id="by-data">'
                                  + data + "</script><!--BYGGDATA:SLUTT-->", innhold, count=1)
    nytt = _BYGG_MND_MONSTER.sub(lambda m: "<!--BYGGMND:START-->" + lag_bygg_maaneder(rader)
                                 + "<!--BYGGMND:SLUTT-->", nytt, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


# ── «Siste artikler» på forsiden (20.10.2026) ─────────────────────────────────
# Fire håndskrevne kort fra april og mai sto på forsiden mens seks nyere
# artikler var publisert. Kortene hentes nå fra ARTIKLER i assets/ui.js, den
# samme listen appen viser, så en ny artikkel kommer på forsiden med neste
# kjøring. Blokken står mellom <!--ARTIKLER:START--> og <!--ARTIKLER:SLUTT-->.

FORSIDE_ARTIKLER = 4
_ARTIKLER_MONSTER = re.compile(r"<!--ARTIKLER:START-->.*?<!--ARTIKLER:SLUTT-->", re.S)
_JS_STRENG = r"'((?:[^'\\]|\\.)*)'"


def les_artikler(js_tekst):
    """Artiklene i ARTIKLER-konstanten i ui.js, i samme rekkefølge (nyeste først).

    Hvert element må ha slug, tittel, ingress og meta; mangler ett av dem,
    hoppes elementet over i stedet for å gi et halvt kort.
    """
    m = re.search(r"const ARTIKLER\s*=\s*\[(.*?)\n\];", js_tekst or "", re.S)
    if not m:
        return []
    ut = []
    for obj in re.findall(r"\{(.*?)\n\s*\}", m.group(1), re.S):
        felt = {}
        for navn in ("slug", "tittel", "ingress", "meta"):
            f = re.search(rf"\b{navn}\s*:\s*{_JS_STRENG}", obj)
            if f:
                felt[navn] = re.sub(r"\\(.)", r"\1", f.group(1))
        t = re.search(r"\btags\s*:\s*\[(.*?)\]", obj, re.S)
        felt["tags"] = [re.sub(r"\\(.)", r"\1", s) for s in re.findall(_JS_STRENG, t.group(1))] if t else []
        if all(felt.get(k) for k in ("slug", "tittel", "ingress", "meta")) \
                and re.fullmatch(r"/artikler/[a-z0-9-]+/", felt["slug"]):
            ut.append(felt)
    return ut


def lag_artikkel_kort(artikler):
    """Kortene i forsideblokken. Teksten er escapet; den kommer fra ui.js."""
    import html as _html
    kort = []
    for a in artikler:
        tag = (f'<span class="text-xs font-medium bg-gray-100 dark:bg-gray-800 '
               f'text-gray-600 dark:text-gray-300 px-2 py-0.5 rounded-full">{_html.escape(a["tags"][0])}</span>\n'
               if a.get("tags") else "")
        kort.append(
            f'      <a href="{_html.escape(a["slug"])}" class="artikel-kort group flex flex-col gap-3 p-5 bg-white '
            'rounded-xl border border-gray-200 hover:border-green-400 transition-colors no-underline">\n'
            '        <div class="flex items-center gap-2">\n'
            f'          {tag}'
            f'          <span class="text-xs text-gray-500 dark:text-gray-400">{_html.escape(a["meta"])}</span>\n'
            '        </div>\n'
            '        <div>\n'
            '          <h3 class="font-semibold text-gray-900 dark:text-gray-100 group-hover:text-green-700 '
            f'dark:group-hover:text-green-400 transition-colors mb-1">{_html.escape(a["tittel"])}</h3>\n'
            '          <p class="text-sm text-gray-600 dark:text-gray-400 leading-relaxed">'
            f'{_html.escape(a["ingress"])}</p>\n'
            '        </div>\n'
            '      </a>'
        )
    return "\n\n".join(kort)


def oppdater_forside_artikler(root_dir: str):
    """Fyller «Siste artikler» på forsiden fra ARTIKLER. True når filen ble endret.

    Bare artikler med en side på disk tas med, så en feilskrevet slug ikke gir
    en død lenke. Finnes ingen, står kortene som før.
    """
    try:
        with open(os.path.join(root_dir, "assets", "ui.js"), encoding="utf-8") as f:
            artikler = les_artikler(f.read())
        sti = os.path.join(root_dir, "index.html")
        with open(sti, encoding="utf-8") as f:
            innhold = f.read()
    except OSError:
        return False
    if not _ARTIKLER_MONSTER.search(innhold):
        print("  Forsiden mangler <!--ARTIKLER:START-->-markøren; artiklene er ikke oppdatert.")
        return False
    artikler = [a for a in artikler
                if os.path.isfile(os.path.join(root_dir, a["slug"].strip("/"), "index.html"))]
    if not artikler:
        print("  Fant ingen artikler i ARTIKLER; forsidekortene er ikke oppdatert.")
        return False
    blokk = lag_artikkel_kort(artikler[:FORSIDE_ARTIKLER])
    nytt = _ARTIKLER_MONSTER.sub(
        lambda m: "<!--ARTIKLER:START-->\n" + blokk + "\n      <!--ARTIKLER:SLUTT-->", innhold, count=1)
    if nytt == innhold:
        return False
    with open(sti, "w", encoding="utf-8") as f:
        f.write(nytt)
    return True


def antall_i_katalog(aksjer):
    """Antall aksjer exday.no følger. Den ene kilden for katalogstørrelsen.

    Markørene (`<!--N:aksjer-->`), /aksjer/-siden og de rundede tallene i
    meta-taggene leser alle herfra, så de kan ikke vise ulike tall.
    """
    return len(aksjer or [])


def rundet_antall(n):
    """Tierne under `n`, slik at «over N» er sant: 155 gir 150, 150 gir 140."""
    return max(0, (int(n) - 1) // 10 * 10)


# «over 150 norske utbytteaksjer» i <title>, <meta> og JSON-LD, der en
# HTML-kommentar ikke kan stå. Tallet ble skrevet for hånd og ville stått
# igjen hvis katalogen falt under 150. Bare tall i katalogintervallet røres.
_RUNDET_MONSTER = re.compile(
    r"(\b(?:over|mer enn)\s+)(\d{3})(\s+(?:norske\s+)?(?:utbytte)?aksjer\b)", re.I)


def oppdater_rundet_antall_i_sider(aksjer, root_dir: str):
    """Setter det rundede antallet («over 150 …») i de håndskrevne sidene.

    Genererte sider (`aksjer/**`) og artikler hoppes over. En artikkel kan
    si «over 100 aksjer» om noe annet enn katalogen.
    """
    n = rundet_antall(antall_i_katalog(aksjer))
    if n < 100:
        return []
    endret = []
    for mappe, undermapper, filnavn in os.walk(root_dir):
        undermapper[:] = [d for d in undermapper
                          if d not in (".git", "node_modules", "aksjer", "artikler", "promo")]
        for navn in filnavn:
            if not navn.endswith(".html"):
                continue
            sti = os.path.join(mappe, navn)
            with open(sti, encoding="utf-8") as f:
                innhold = f.read()

            def _bytt(m):
                return m.group(1) + str(n) + m.group(3) if 100 <= int(m.group(2)) <= 400 else m.group(0)

            nytt = _RUNDET_MONSTER.sub(_bytt, innhold)
            if nytt != innhold:
                with open(sti, "w", encoding="utf-8") as f:
                    f.write(nytt)
                endret.append(os.path.relpath(sti, root_dir))
    if endret:
        print(f"  Rundet antall («over {n}») oppdatert i {len(endret)} side(r)")
    return endret


def antall_verdier(aksjer):
    """Tallene bak markørene <!--N:nøkkel-->. Brukes av oppdater_antall_i_sider()
    og av de engelske faste sidene (engelsk.py), så begge språk har samme tall."""
    def _tall(a, felt):
        v = a.get(felt)
        return v if isinstance(v, (int, float)) else 0

    def _frekvens(etikett):
        return sum(1 for a in aksjer if a.get("frekvens") == etikett)

    return {
        "aksjer":    antall_i_katalog(aksjer),
        "utbytte":   sum(1 for a in aksjer if _tall(a, "utbytte_yield") > 0),
        "historikk": sum(1 for a in aksjer if _tall(a, "ar_med_utbytte") > 0),
        "exdato":    sum(1 for a in aksjer if a.get("ex_dato")),
        "sektorer":  len({a.get("sektor") for a in aksjer if a.get("sektor")}),
        # Utbyttekalenderen forklarer når på året pengene kommer, og det
        # svaret er en fordeling av betalingsfrekvens. Skrives tallene som
        # tekst, drifter de akkurat som aksjetellingen gjorde.
        "arlig":       _frekvens("Årlig"),
        "halvarlig":   _frekvens("Halvårlig"),
        "kvartalsvis": _frekvens("Kvartalsvis"),
        "manedlig":    _frekvens("Månedlig"),
        "rapportdato": sum(1 for a in aksjer if a.get("rapport_dato")),
    }


def oppdater_antall_i_sider(aksjer, root_dir: str):
    """Oppdaterer aksjetellingene som står i de håndskrevne sidene.

    Antallet aksjer sto hardkodet 28 steder — hero-teksten på forsiden,
    /om/, /utforsk/, verktøysidene, artikkelindeksen og to artikler. Hver
    gang en ticker gikk ut måtte alle rettes for hånd, og det ble glemt:
    tallet sa 191 da katalogen var 163, og 161 da den var 160. Tre runder
    med manuell retting på én uke.

    Tellingene står nå mellom markører som denne funksjonen fyller ut ved
    hver kjøring:

        <!--N:aksjer-->160<!--/N-->

    Markøren er en HTML-kommentar, ikke en mal-token. Kjører generatoren
    aldri, står forrige tall igjen som vanlig tekst — leseren ser aldri noe
    som `{{ANTALL}}`.

    Meta-beskrivelser og JSON-LD kan ikke inneholde kommentarer, og bruker
    derfor et rundet tall («over 150») som ikke drifter av at én aksje går
    ut. Se de aktuelle filene.
    """
    verdier = antall_verdier(aksjer)

    monster = re.compile(r"(<!--N:(\w+)-->)(.*?)(<!--/N-->)", re.S)
    ukjente = set()
    endret_totalt = 0
    filer_endret = []

    for mappe, _, filnavn in os.walk(root_dir):
        # Genererte sider har egne tall og skal ikke røres her.
        if any(d in mappe for d in (".git", "node_modules", os.path.join("aksjer", "sektor"))):
            continue
        for navn in filnavn:
            if not navn.endswith(".html"):
                continue
            sti = os.path.join(mappe, navn)
            with open(sti, encoding="utf-8") as f:
                innhold = f.read()
            if "<!--N:" not in innhold:
                continue

            def _bytt(m):
                nonlocal endret_totalt
                nokkel = m.group(2)
                if nokkel not in verdier:
                    ukjente.add(nokkel)
                    return m.group(0)
                ny = str(verdier[nokkel])
                if m.group(3) != ny:
                    endret_totalt += 1
                return f"{m.group(1)}{ny}{m.group(4)}"

            nytt = monster.sub(_bytt, innhold)
            if nytt != innhold:
                with open(sti, "w", encoding="utf-8") as f:
                    f.write(nytt)
                filer_endret.append(os.path.relpath(sti, root_dir))

    if ukjente:
        print(f"  Advarsel: ukjente antallsmarkører: {', '.join(sorted(ukjente))}")
    if endret_totalt:
        print(f"  Antall oppdatert {endret_totalt} steder i {len(filer_endret)} filer: "
              f"{', '.join(sorted(filer_endret))}")
    else:
        print("  Antall i sidene er allerede riktig")
    return verdier


def oppdater_app_noscript_liste(aksjer, root_dir: str):
    """
    Regenererer aksjelisten i <noscript>-blokken i app/index.html.

    Blokken er det søkemotorer ser av appen, siden alt annet der krever
    JavaScript. Den var håndvedlikeholdt og hadde drevet kraftig fra
    virkeligheten: 21 av 124 lenker pekte på avnoterte tickere (404), og 17
    hadde feil selskapsnavn — KOG sto som «Kjøtt og Grønt» (er Kongsberg
    Gruppen), MING som «MPC Container Ships» (er SpareBank 1 SMN). Altså
    feilinformasjon servert til indeksering.

    Genereres nå fra samme datasett som resten av siden, så den ikke kan
    drive fra virkeligheten igjen.
    """
    path = os.path.join(root_dir, "app", "index.html")
    if not os.path.exists(path):
        print("  Advarsel: app/index.html ikke funnet, hopper over noscript-liste")
        return
    # NB: ikke kall denne variabelen «html» — det skygger html-modulen under.
    with open(path, "r", encoding="utf-8") as f:
        innhold = f.read()

    start, slutt = "<!-- AKSJELISTE:START", "<!-- AKSJELISTE:SLUTT -->"
    i, j = innhold.find(start), innhold.find(slutt)
    if i == -1 or j == -1:
        print("  Advarsel: AKSJELISTE-markører mangler i app/index.html")
        return

    # Bare aksjer som faktisk har en generert side — ellers lager vi nye 404-er.
    med_side = [
        a for a in sorted(aksjer, key=lambda x: x["ticker"])
        if os.path.isdir(os.path.join(root_dir, "aksjer", a["ticker"]))
    ]
    lenker = "".join(
        f'<li><a href="/aksjer/{html.escape(a["ticker"])}/">{html.escape(a["navn"])}</a></li>'
        for a in med_side
    )
    ny_blokk = (
        f"{start} — autogenerert av fetch_stocks.py, ikke rediger for hånd -->\n"
        f"        {lenker}\n        "
    )
    oppdatert = innhold[:i] + ny_blokk + innhold[j:]

    if oppdatert == innhold:
        print(f"  app/index.html noscript-liste: ingen endring ({len(med_side)} aksjer)")
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write(oppdatert)
    print(f"  app/index.html noscript-liste regenerert → {len(med_side)} aksjer")


if __name__ == "__main__":
    # engelsk.py importerer fetch_stocks. Uten dette får den sin egen kopi av
    # modulen, der DATA_SIST_OPPDATERT er tom.
    sys.modules["fetch_stocks"] = sys.modules["__main__"]
    main()
